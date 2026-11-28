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


def _http(method: str, url: str, *, headers: dict | None = None, json_body: dict | None = None, timeout: float = 120) -> dict:
    """HTTP with retries on 429/5xx/network errors, honouring retry-after."""
    last = None
    for attempt in range(3):
        try:
            r = httpx.request(method, url, headers=headers, json=json_body, timeout=timeout)
        except httpx.HTTPError as e:
            last = ProviderError(f"Cannot reach {url.split('?')[0]}: {e}")
        else:
            if r.status_code < 400:
                return r.json()
            msg = r.text[:400]
            if r.status_code == 429 or r.status_code >= 500:
                last = ProviderError(f"HTTP {r.status_code}: {msg}")
                wait = float(r.headers.get("retry-after", 0) or 0) or (2 ** attempt + random.random())
                time.sleep(min(wait, 20))
                continue
            raise ProviderError(f"HTTP {r.status_code}: {msg}")
        time.sleep(2 ** attempt)
    raise last or ProviderError("request failed")


# ---------------- Anthropic ----------------

def _anthropic_client(p: Provider) -> anthropic.Anthropic:
    # Explicit base_url/api_key so the SDK never picks up ANTHROPIC_* env vars from the host.
    return anthropic.Anthropic(api_key=_key(p), base_url=base_url(p), max_retries=3, timeout=300)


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


def _chat_anthropic(p: Provider, model: str, system: str, messages: list[dict], tools: list[dict]) -> dict:
    kw: dict = dict(model=model, max_tokens=16000, system=system, messages=_to_anthropic(messages))
    if tools:
        kw["tools"] = [{"name": t["name"], "description": t["description"], "input_schema": t["schema"]} for t in tools]
    if model in _FALLBACK_MODELS:
        kw.update(betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    try:
        r = _anthropic_client(p).beta.messages.create(**kw)
    except anthropic.AuthenticationError:
        raise ProviderError("Anthropic rejected the API key.")
    except anthropic.NotFoundError:
        raise ProviderError(f"Model '{model}' not found for this Anthropic key.")
    except anthropic.RateLimitError:
        raise ProviderError("Anthropic rate limit reached; try again shortly.")
    except anthropic.APIStatusError as e:
        raise ProviderError(f"Anthropic error {e.status_code}: {e.message}")
    except anthropic.APIConnectionError as e:
        raise ProviderError(f"Cannot reach Anthropic: {e}")
    if r.stop_reason == "refusal":
        cat = getattr(r.stop_details, "category", None) if r.stop_details else None
        raise ProviderError(f"The model declined this request{f' ({cat})' if cat else ''}.")
    text = "".join(b.text for b in r.content if b.type == "text")
    calls = [{"id": b.id, "name": b.name, "args": b.input} for b in r.content if b.type == "tool_use"]
    return {"text": text, "tool_calls": calls, "raw": [b.to_dict() for b in r.content], "raw_kind": "anthropic",
            "usage": {"in": r.usage.input_tokens, "out": r.usage.output_tokens}}


# ---------------- OpenAI-compatible (OpenAI, Ollama, vLLM, LM Studio, ...) ----------------

def _chat_openai(p: Provider, model: str, system: str, messages: list[dict], tools: list[dict]) -> dict:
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
    body: dict = {"model": model, "messages": msgs}
    if tools:
        body["tools"] = [{"type": "function", "function": {"name": t["name"], "description": t["description"],
                                                           "parameters": t["schema"]}} for t in tools]
    key = _key(p)
    data = _http("POST", f"{base_url(p)}/chat/completions", json_body=body, timeout=300,
                 headers={"Authorization": f"Bearer {key}"} if key else None)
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


def _chat_google(p: Provider, model: str, system: str, messages: list[dict], tools: list[dict]) -> dict:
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
    body: dict = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents}
    if tools:
        body["tools"] = [{"functionDeclarations": [{"name": t["name"], "description": t["description"],
                                                    "parameters": _gemini_schema(t["schema"])} for t in tools]}]
    data = _http("POST", f"{base_url(p)}/v1beta/models/{model}:generateContent", json_body=body, timeout=300,
                 headers={"x-goog-api-key": _key(p) or ""})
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


def chat(p: Provider, model: str, system: str, messages: list[dict], tools: list[dict] | None = None) -> dict:
    if not p.enabled:
        raise ProviderError(f"Provider '{p.name}' is disabled.")
    return _ADAPTERS[p.kind](p, model, system, messages, tools or [])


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

def route(db: Session, agent: Agent | None, request: str) -> tuple[Provider, str]:
    """Pick provider + model: agent override → routing rules → default provider."""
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
        complex_ = len(request) > cfg["complex_threshold_chars"] or any(
            w in request.lower() for w in ("analy", "plan", "compare", "report", "research", "strategy"))
        model = (cfg["complex_model"] if complex_ else cfg["fast_model"]) or p.default_model
    if not model:
        raise ProviderError(f"Provider '{p.name}' has no default model set.")
    return p, model


def is_external(p: Provider) -> bool:
    return not p.is_local
