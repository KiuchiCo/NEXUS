"""Provider-agnostic chat with tool calling.

Normalized messages:
  {"role": "user", "content": str}
  {"role": "assistant", "content": str, "tool_calls": [{"id", "name", "args"}], "raw": <provider-native>}
  {"role": "tool", "tool_call_id": str, "name": str, "content": str}
`raw` lets an adapter replay its own assistant turns unchanged (Anthropic thinking blocks,
Gemini thought signatures). Adapters: anthropic (official SDK), openai / openai_compatible /
ollama (Chat Completions over HTTP), google (Gemini REST)."""
import json
import random
import time
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import datetime, timezone

import anthropic
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Agent, Provider
from ..security import decrypt
from . import settings_svc

KINDS = {
    "anthropic": {"base_url": "https://api.anthropic.com", "local": False, "suggested": ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]},
    "openai": {"base_url": "https://api.openai.com/v1", "local": False, "suggested": []},
    "google": {"base_url": "https://generativelanguage.googleapis.com", "local": False, "suggested": []},
    "openai_compatible": {"base_url": "", "local": False, "suggested": []},
    "ollama": {"base_url": "http://127.0.0.1:11434/v1", "local": True, "suggested": ["qwen2.5:7b"]},
}
NEEDS_KEY = {"anthropic", "openai", "google"}
# Claude models that accept server-side refusal fallbacks.
_FALLBACK_MODELS = {"claude-fable-5-2", "claude-fable-5-1", "claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5"}


class ProviderError(Exception):
    pass


def base_url(p: Provider) -> str:
    return (p.base_url or KINDS[p.kind]["base_url"]).rstrip("/")


def _key(p: Provider) -> str | None:
    key = decrypt(p.api_key_enc)
    if p.kind in NEEDS_KEY and not key:
        raise ProviderError(f"Provider '{p.name}' has no API key configured (Settings → AI providers).")
    return key


class _RequestFence:
    """Hold dispatch admission from the start of the header write until it returns."""

    def __init__(self, admit: Callable[[], AbstractContextManager[None]]):
        self.admit = admit
        self.guard: AbstractContextManager[None] | None = None

    def attach(self, request: httpx.Request) -> None:
        # HTTPX's default transport forwards this documented HTTPCore extension.
        request.extensions["trace"] = self.trace

    def trace(self, name: str, _info: dict) -> None:
        if name in ("http11.send_request_headers.started", "http2.send_request_headers.started"):
            guard = self.admit()
            guard.__enter__()
            self.guard = guard
        elif name.endswith(("send_request_headers.complete", "send_request_headers.failed")):
            self.close()

    def close(self) -> None:
        if self.guard is not None:
            guard, self.guard = self.guard, None
            guard.__exit__(None, None, None)


def _http(method: str, url: str, *, headers: dict | None = None, json_body: dict | None = None,
          timeout: float = 120, retry_transport: bool = True, before_request: Callable[[], AbstractContextManager[None]] | None = None) -> dict:
    """HTTP with optional retries on 429/5xx/network errors, honouring retry-after."""
    last = None
    attempts = 3 if retry_transport else 1
    for attempt in range(attempts):
        can_retry = attempt + 1 < attempts
        try:
            if before_request is None:
                r = httpx.request(method, url, headers=headers, json=json_body, timeout=timeout)
            else:
                fence = _RequestFence(before_request)
                try:
                    with httpx.Client(event_hooks={"request": [fence.attach]}) as client:
                        r = client.request(method, url, headers=headers, json=json_body, timeout=timeout)
                finally:
                    fence.close()
        except httpx.HTTPError as e:
            last = ProviderError(f"Cannot reach {url.split('?')[0]}: {e}")
        else:
            if r.status_code < 400:
                return r.json()
            msg = r.text[:400]
            if r.status_code == 429 or r.status_code >= 500:
                last = ProviderError(f"HTTP {r.status_code}: {msg}")
                if can_retry:
                    wait = float(r.headers.get("retry-after", 0) or 0) or (2 ** attempt + random.random())
                    time.sleep(min(wait, 20))
                continue
            raise ProviderError(f"HTTP {r.status_code}: {msg}")
        if can_retry:
            time.sleep(2 ** attempt)
    raise last or ProviderError("request failed")


# ---------------- Anthropic ----------------

def _anthropic_client(p: Provider, *, retry_transport: bool = True, fence: _RequestFence | None = None) -> anthropic.Anthropic:
    # Explicit base_url/api_key so the SDK never picks up ANTHROPIC_* env vars from the host.
    key = _key(p)
    client = (anthropic.DefaultHttpxClient(event_hooks={"request": [fence.attach]}, follow_redirects=False)
              if fence is not None else None)
    return anthropic.Anthropic(api_key=key, base_url=base_url(p), max_retries=3 if retry_transport else 0,
                               timeout=300, http_client=client)


def _to_anthropic(messages: list[dict]) -> list[dict]:
    out: list[dict] = []
    for m in messages:
        if m["role"] == "user":
            out.append({"role": "user", "content": m["content"]})
        elif m["role"] == "assistant":
            if m.get("raw") and m.get("raw_kind") == "anthropic":
                out.append({"role": "assistant", "content": m["raw"]})
            else:
                blocks = [{"type": "text", "text": m["content"]}] if m.get("content") else []
                blocks += [{"type": "tool_use", "id": t["id"], "name": t["name"], "input": t["args"]} for t in m.get("tool_calls", [])]
                out.append({"role": "assistant", "content": blocks or [{"type": "text", "text": "…"}]})
        elif m["role"] == "tool":
            block = {"type": "tool_result", "tool_use_id": m["tool_call_id"], "content": m["content"]}
            # all results for one assistant turn go back in a single user message
            if out and out[-1]["role"] == "user" and isinstance(out[-1]["content"], list):
                out[-1]["content"].append(block)
            else:
                out.append({"role": "user", "content": [block]})
    return out


def _chat_anthropic(p: Provider, model: str, system: str, messages: list[dict], tools: list[dict],
                     max_output_tokens: int = 4096, *, retry_transport: bool = True,
                     before_request: Callable[[], AbstractContextManager[None]] | None = None) -> dict:
    kw: dict = dict(model=model, max_tokens=max_output_tokens, system=system, messages=_to_anthropic(messages))
    if tools:
        kw["tools"] = [{"name": t["name"], "description": t["description"], "input_schema": t["schema"]} for t in tools]
    if model in _FALLBACK_MODELS:
        kw.update(betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    fence = _RequestFence(before_request) if before_request is not None else None
    try:
        with _anthropic_client(p, retry_transport=retry_transport, fence=fence) as client:
            r = client.beta.messages.create(**kw)
    except anthropic.AuthenticationError:
        raise ProviderError("Anthropic rejected the API key.")
    except anthropic.NotFoundError:
        raise ProviderError(f"Model '{model}' not found for this Anthropic key.")
    except anthropic.RateLimitError:
        raise ProviderError("Anthropic rate limit reached; try again shortly.")
    except anthropic.APIStatusError as e:
        raise ProviderError(f"Anthropic error {e.status_code}: {e.message}")
    except anthropic.APIConnectionError as e:
        if isinstance(e.__cause__, ProviderError):
            raise e.__cause__
        raise ProviderError(f"Cannot reach Anthropic: {e}")
    finally:
        if fence is not None:
            fence.close()
    if r.stop_reason == "refusal":
        cat = getattr(r.stop_details, "category", None) if r.stop_details else None
        raise ProviderError(f"The model declined this request{f' ({cat})' if cat else ''}.")
    text = "".join(b.text for b in r.content if b.type == "text")
    calls = [{"id": b.id, "name": b.name, "args": b.input} for b in r.content if b.type == "tool_use"]
    return {"text": text, "tool_calls": calls, "raw": [b.to_dict() for b in r.content], "raw_kind": "anthropic",
            "usage": {"in": r.usage.input_tokens, "out": r.usage.output_tokens}}


# ---------------- OpenAI-compatible (OpenAI, Ollama, vLLM, LM Studio, ...) ----------------

def _chat_openai(p: Provider, model: str, system: str, messages: list[dict], tools: list[dict],
                     max_output_tokens: int = 4096, *, retry_transport: bool = True,
                     before_request: Callable[[], AbstractContextManager[None]] | None = None) -> dict:
    msgs: list[dict] = [{"role": "system", "content": system}]
    for m in messages:
        if m["role"] == "assistant":
            a: dict = {"role": "assistant", "content": m.get("content") or ""}
            if m.get("tool_calls"):
                a["tool_calls"] = [{"id": t["id"], "type": "function",
                                    "function": {"name": t["name"], "arguments": json.dumps(t["args"])}} for t in m["tool_calls"]]
            msgs.append(a)
        elif m["role"] == "tool":
            msgs.append({"role": "tool", "tool_call_id": m["tool_call_id"], "content": m["content"]})
        else:
            msgs.append({"role": "user", "content": m["content"]})
    body: dict = {"model": model, "messages": msgs, "max_tokens": max_output_tokens}
    if tools:
        body["tools"] = [{"type": "function", "function": {"name": t["name"], "description": t["description"],
                                                           "parameters": t["schema"]}} for t in tools]
    key = _key(p)
    data = _http("POST", f"{base_url(p)}/chat/completions", json_body=body, timeout=300,
                 headers={"Authorization": f"Bearer {key}"} if key else None,
                 retry_transport=retry_transport, before_request=before_request)
    msg = data["choices"][0]["message"]
    calls = []
    for i, t in enumerate(msg.get("tool_calls") or []):
        args = t["function"].get("arguments") or "{}"
        try:
            args = json.loads(args) if isinstance(args, str) else args
        except json.JSONDecodeError:
            args = {"_invalid_json": args}
        calls.append({"id": t.get("id") or f"call_{i}", "name": t["function"]["name"], "args": args})
    u = data.get("usage") or {}
    return {"text": msg.get("content") or "", "tool_calls": calls, "raw": None, "raw_kind": None,
            "usage": {"in": u.get("prompt_tokens", 0), "out": u.get("completion_tokens", 0)}}


# ---------------- Google Gemini ----------------

def _gemini_schema(s):
    if isinstance(s, dict):
        return {k: _gemini_schema(v) for k, v in s.items() if k not in ("additionalProperties", "$schema", "default")}
    if isinstance(s, list):
        return [_gemini_schema(x) for x in s]
    return s


def _chat_google(p: Provider, model: str, system: str, messages: list[dict], tools: list[dict],
                     max_output_tokens: int = 4096, *, retry_transport: bool = True,
                     before_request: Callable[[], AbstractContextManager[None]] | None = None) -> dict:
    contents: list[dict] = []
    for m in messages:
        if m["role"] == "user":
            contents.append({"role": "user", "parts": [{"text": m["content"]}]})
        elif m["role"] == "assistant":
            parts = m["raw"] if m.get("raw_kind") == "google" else (
                ([{"text": m["content"]}] if m.get("content") else []) +
                [{"functionCall": {"name": t["name"], "args": t["args"]}} for t in m.get("tool_calls", [])])
            contents.append({"role": "model", "parts": parts})
        elif m["role"] == "tool":
            part = {"functionResponse": {"name": m["name"], "response": {"content": m["content"]}}}
            if contents and contents[-1]["role"] == "user" and "functionResponse" in contents[-1]["parts"][0]:
                contents[-1]["parts"].append(part)
            else:
                contents.append({"role": "user", "parts": [part]})
    body: dict = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents,
                  "generationConfig": {"maxOutputTokens": max_output_tokens}}
    if tools:
        body["tools"] = [{"functionDeclarations": [{"name": t["name"], "description": t["description"],
                                                    "parameters": _gemini_schema(t["schema"])} for t in tools]}]
    data = _http("POST", f"{base_url(p)}/v1beta/models/{model}:generateContent", json_body=body, timeout=300,
                 headers={"x-goog-api-key": _key(p) or ""}, retry_transport=retry_transport, before_request=before_request)
    cands = data.get("candidates") or []
    if not cands:
        raise ProviderError(f"Gemini returned no candidates: {json.dumps(data.get('promptFeedback', {}))[:300]}")
    parts = cands[0].get("content", {}).get("parts", [])
    calls = [{"id": f"call_{i}", "name": x["functionCall"]["name"], "args": x["functionCall"].get("args", {})}
             for i, x in enumerate(parts) if "functionCall" in x]
    u = data.get("usageMetadata", {})
    return {"text": "".join(x.get("text", "") for x in parts if not x.get("thought")), "tool_calls": calls,
            "raw": parts, "raw_kind": "google",
            "usage": {"in": u.get("promptTokenCount", 0), "out": u.get("candidatesTokenCount", 0)}}


_ADAPTERS = {"anthropic": _chat_anthropic, "google": _chat_google, "openai": _chat_openai,
             "openai_compatible": _chat_openai, "ollama": _chat_openai}


def chat(p: Provider, model: str, system: str, messages: list[dict], tools: list[dict] | None = None,
         *, max_output_tokens: int = 4096, retry_transport: bool = True,
         before_request: Callable[[], AbstractContextManager[None]] | None = None) -> dict:
    if not p.enabled:
        raise ProviderError(f"Provider '{p.name}' is disabled.")
    return _ADAPTERS[p.kind](p, model, system, messages, tools or [], max_output_tokens,
                             retry_transport=retry_transport, before_request=before_request)


def list_models(p: Provider) -> list[str]:
    if p.kind == "anthropic":
        try:
            return [m.id for m in _anthropic_client(p).models.list()]
        except anthropic.APIError as e:
            raise ProviderError(f"Anthropic: {getattr(e, 'message', e)}")
    if p.kind == "google":
        data = _http("GET", f"{base_url(p)}/v1beta/models", headers={"x-goog-api-key": _key(p) or ""}, timeout=20)
        return [m["name"].removeprefix("models/") for m in data.get("models", [])
                if "generateContent" in m.get("supportedGenerationMethods", [])]
    key = _key(p)
    data = _http("GET", f"{base_url(p)}/models", headers={"Authorization": f"Bearer {key}"} if key else None, timeout=20)
    return sorted(m["id"] for m in data.get("data", []))


def check(db: Session, p: Provider) -> Provider:
    """Validate connection + model availability and persist the status."""
    p.last_checked_at = datetime.now(timezone.utc)
    try:
        p.models = list_models(p)
        if p.default_model and p.models and p.default_model not in p.models:
            raise ProviderError(f"Default model '{p.default_model}' is not offered by this provider.")
        p.status, p.last_error = "connected", None
    except ProviderError as e:
        p.status, p.last_error = "error", str(e)
    return p


# ---------------- routing ----------------

_EASY_SIGNALS = ("summarize", "summarise", "format", "classify", "extract", "rewrite", "translate", "tag", "short answer")
_STANDARD_SIGNALS = ("analy", "plan", "compare", "research", "report", "strategy", "recommend", "debug", "implement", "design")
_HARD_SIGNALS = ("architecture", "security audit", "threat model", "production deploy", "data migration", "migrate ",
                 "system-wide", "complex debugging", "high stakes", "major refactor", "incident response", "payment",
                 "purchase", "production", "credentials", "delete all", "destructive")
_STEP_SIGNALS = ("then", "after that", "and then", "first", "second", "finally", "dependency", "multi-step")
_SCOPE_SIGNALS = ("multiple files", "multiple systems", "across the repo", "end-to-end", "whole platform")
_AMBIGUITY_SIGNALS = ("best approach", "trade-off", "tradeoff", "options", "recommend", "strategy", "design")
_VERIFY_SIGNALS = ("verify", "validate", "test", "audit", "prove", "acceptance criteria")
_NOVELTY_SIGNALS = ("unfamiliar", "new system", "from scratch", "novel", "first time", "unknown codebase")


def classify_difficulty(request: str, *, threshold: int = 600) -> dict:
    """Classify a request with explainable signals; uncertain work stays on the standard lane."""
    text = request.lower()
    words = len(text.split())
    hard = [signal for signal in _HARD_SIGNALS if signal in text]
    standard = [signal for signal in _STANDARD_SIGNALS if signal in text]
    easy = [signal for signal in _EASY_SIGNALS if signal in text]
    steps = [signal for signal in _STEP_SIGNALS if signal in text]
    scope = [signal for signal in _SCOPE_SIGNALS if signal in text]
    ambiguity = [signal for signal in _AMBIGUITY_SIGNALS if signal in text]
    verification = [signal for signal in _VERIFY_SIGNALS if signal in text]
    novelty = [signal for signal in _NOVELTY_SIGNALS if signal in text]
    long_request = threshold > 0 and len(request) > threshold
    score = min(10, len(standard) + min(len(steps), 2) + 2 * bool(scope) + bool(ambiguity)
                + bool(verification) + bool(novelty) + 3 * bool(hard) + 2 * long_request)
    factors = {"reasoning_depth": len(standard), "dependent_steps": len(steps), "scope": len(scope) > 0,
               "ambiguity": len(ambiguity) > 0, "verification_effort": len(verification) > 0,
               "novelty_markers": novelty, "consequence_markers": hard, "request_length": len(request)}

    if hard or long_request or score >= 5:
        reason = (f"High-impact or specialist work: {hard[0]}." if hard else
                  f"Request exceeds the configured {threshold}-character complexity threshold." if long_request else
                  "Combined reasoning depth, scope and verification effort exceed the hard-lane threshold.")
        confidence = 0.92 if hard else 0.78 if long_request else 0.72
        return {"class": "hard", "confidence": confidence, "score": score, "reason": reason, "factors": factors}
    if easy and len(request) <= 240 and words <= 45 and score <= 1:
        return {"class": "easy", "confidence": 0.82, "score": score,
                "reason": f"Short, bounded task: {easy[0]}.", "factors": factors}
    if score:
        confidence = 0.76 if score >= 2 else 0.68
        reason = "Several standard-lane factors are present." if score >= 2 else f"Reasoning task: {standard[0] if standard else 'additional context'}."
        return {"class": "standard", "confidence": confidence, "score": score, "reason": reason, "factors": factors}
    return {"class": "standard", "confidence": 0.55, "score": 0,
            "reason": "Uncertain or general request; use the standard lane.", "factors": factors}


def route_details(agent: Agent | None, request: str, provider: Provider, model: str, *, threshold: int = 600) -> dict:
    assessment = classify_difficulty(request, threshold=threshold)
    selected_by = "agent override" if agent and agent.model else f"{assessment['class']} route"
    reason = "The agent's configured model takes precedence over automatic routing." if agent and agent.model else assessment["reason"]
    return {**assessment, "reason": reason, "selected_by": selected_by,
            "provider": provider.name, "model": model, "local": provider.is_local}


def route(db: Session, agent: Agent | None, request: str) -> tuple[Provider, str]:
    """Pick provider + model: agent override → explainable difficulty lane → provider default."""
    cfg = settings_svc.get(db, "routing")
    p = db.get(Provider, agent.provider_id) if agent and agent.provider_id else None
    if not p and cfg["default_provider_id"]:
        p = db.get(Provider, cfg["default_provider_id"])
    if not p:
        p = db.scalar(select(Provider).where(Provider.enabled, Provider.is_default)) or \
            db.scalar(select(Provider).where(Provider.enabled).order_by((Provider.status == "connected").desc(), Provider.id))
    if not p or not p.enabled:
        raise ProviderError("No AI provider is configured. Add one in Settings → AI providers "
                            "(Anthropic, OpenAI, Google, or a local Ollama server).")
    model = agent.model if agent and agent.model else None
    if not model:
        assessment = classify_difficulty(request, threshold=cfg["complex_threshold_chars"])
        if assessment["class"] == "easy":
            model = cfg.get("easy_model") or cfg.get("fast_model") or p.default_model
        elif assessment["class"] == "hard":
            model = cfg.get("complex_model") or p.default_model
        else:
            model = cfg.get("standard_model") or p.default_model
    if not model:
        raise ProviderError(f"Provider '{p.name}' has no default model set.")
    return p, model


def is_external(p: Provider) -> bool:
    return not p.is_local
