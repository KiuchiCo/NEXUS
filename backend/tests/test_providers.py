from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import httpx
import pytest

from nexus.models import Provider
from nexus.services import providers


def test_anthropic_message_conversion_groups_tool_results():
    msgs = [{"role": "user", "content": "hi"},
            {"role": "assistant", "content": "", "tool_calls": [{"id": "a", "name": "x", "args": {}}, {"id": "b", "name": "y", "args": {}}]},
            {"role": "tool", "tool_call_id": "a", "name": "x", "content": "1"},
            {"role": "tool", "tool_call_id": "b", "name": "y", "content": "2"}]
    out = providers._to_anthropic(msgs)
    assert [m["role"] for m in out] == ["user", "assistant", "user"]
    assert [b["tool_use_id"] for b in out[2]["content"]] == ["a", "b"]
    raw = [{"type": "thinking", "thinking": "", "signature": "s"}, {"type": "text", "text": "x"}]
    assert providers._to_anthropic([{"role": "assistant", "content": "x", "raw": raw, "raw_kind": "anthropic"}])[0]["content"] == raw


def test_openai_adapter_parses_tool_calls(monkeypatch):
    sent = {}

    def fake_http(method, url, headers=None, json_body=None, timeout=0, *, retry_transport=True, before_request=None):
        sent.update(url=url, body=json_body, headers=headers)
        return {"choices": [{"message": {"content": None, "tool_calls": [
            {"id": "t1", "function": {"name": "search_knowledge", "arguments": '{"query": "x"}'}}]}}],
            "usage": {"prompt_tokens": 7, "completion_tokens": 3}}
    monkeypatch.setattr(providers, "_http", fake_http)
    p = Provider(name="o", kind="ollama", base_url="http://localhost:11434/v1", enabled=True, is_local=True)
    r = providers.chat(p, "m", "sys", [{"role": "user", "content": "q"}],
                       [{"name": "search_knowledge", "description": "d", "schema": {"type": "object"}}])
    assert r["tool_calls"] == [{"id": "t1", "name": "search_knowledge", "args": {"query": "x"}}]
    assert sent["url"].endswith("/chat/completions") and sent["body"]["messages"][0]["role"] == "system"
    assert sent["headers"] is None  # no key → no Authorization header


def test_missing_key_is_a_clear_error():
    p = Provider(name="a", kind="anthropic", enabled=True)
    try:
        providers.chat(p, "claude-opus-5-5", "s", [{"role": "user", "content": "x"}])
    except providers.ProviderError as e:
        assert "no API key" in str(e)
    else:
        raise AssertionError("expected ProviderError")


def test_gemini_schema_strips_unsupported_keys():
    s = providers._gemini_schema({"type": "object", "additionalProperties": False,
                                  "properties": {"a": {"type": "string", "default": "x"}}})
    assert s == {"type": "object", "properties": {"a": {"type": "string"}}}


def test_ambiguous_transport_failure_can_be_limited_to_one_request(monkeypatch):
    responses = iter([httpx.Response(503, text="Unavailable"), httpx.Response(200, json={"ok": True})])
    requests = []

    def request(*args, **kwargs):
        requests.append(args)
        return next(responses)

    monkeypatch.setattr(providers.httpx, "request", request)
    monkeypatch.setattr(providers.time, "sleep", lambda seconds: None)
    with pytest.raises(providers.ProviderError, match="HTTP 503"):
        providers._http("POST", "https://model.invalid", retry_transport=False)
    assert len(requests) == 1
    assert providers._http("POST", "https://model.invalid") == {"ok": True}


@pytest.mark.parametrize("kind", ["openai_compatible", "google", "anthropic"])
def test_provider_cannot_write_request_headers_when_admission_is_denied(kind, monkeypatch):
    requests = []
    admissions = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            requests.append(self.path)
            self.send_error(500)

    class DispatchDenied(providers.ProviderError):
        pass

    @contextmanager
    def deny_request():
        admissions.append(True)
        raise DispatchDenied("dispatch closed")
        yield

    monkeypatch.setattr(providers, "_key", lambda _provider: "fake-key")
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        serving = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        serving.start()
        try:
            provider = Provider(name=kind, kind=kind, enabled=True, base_url=f"http://127.0.0.1:{server.server_port}")
            with pytest.raises(DispatchDenied):
                providers.chat(provider, "fake-model", "Test", [{"role": "user", "content": "hello"}],
                               retry_transport=False, before_request=deny_request)
        finally:
            server.shutdown()
            serving.join(timeout=5)

    assert admissions == [True] and requests == []
