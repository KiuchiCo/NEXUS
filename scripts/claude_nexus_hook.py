#!/usr/bin/env python3
"""Claude Code → NEXUS gateway hook (installed in ~/.claude/settings.json).

UserPromptSubmit: adds the most relevant NEXUS context (memories, project, decisions, past sessions) to the prompt.
Stop:             records the finished exchange (your prompt and Claude's answer, as one memory) in NEXUS.

It never blocks or breaks Claude: if NEXUS is down, slow or the token is missing, it exits quietly.
Token: ~/.config/nexus/claude-gateway-token (chmod 600). Set NEXUS_GATEWAY=off to skip a session."""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.request

URL = os.environ.get("NEXUS_URL", "http://127.0.0.1:8000")
TOKEN_FILE = os.path.expanduser(os.environ.get("NEXUS_GATEWAY_TOKEN_FILE", "~/.config/nexus/claude-gateway-token"))
NOISE = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)


def post(path: str, body: dict, timeout: float) -> dict:
    with open(TOKEN_FILE) as f:
        token = f.read().strip()
    req = urllib.request.Request(URL + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def _text(content) -> str | None:
    """A user entry's typed text, or None for tool results and other non-typed entries."""
    if isinstance(content, str):
        return content
    if isinstance(content, list) and not any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return None


def _prompt(text: str) -> str | None:
    """What the user did in this entry, or None if the entry is not a new turn (e.g. command output)."""
    text = NOISE.sub("", text).strip()
    if not text or text.startswith(("<local-command", "<bash-stdout", "<bash-stderr")):
        return None
    shell = re.search(r"<bash-input>(.*?)</bash-input>", text, re.S)
    if shell:  # a "!" shell command typed by the user
        return "$ " + shell.group(1).strip()
    cmd = re.search(r"<command-name>(.*?)</command-name>", text, re.S)
    if cmd:  # a slash command
        args = re.search(r"<command-args>(.*?)</command-args>", text, re.S)
        return (cmd.group(1).strip() + " " + (args.group(1).strip() if args else "")).strip()
    if text.startswith("<"):  # other wrapped entries (notifications, events) are not the user typing
        return None
    return text


def last_exchange(path: str) -> tuple[str, str, str | None]:
    """The last thing the user did, every text block Claude wrote after it (tool calls left out), and the turn's id."""
    user, answer, turn = "", [], None
    with open(path) as f:
        for line in f:
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("isSidechain") or e.get("isMeta"):
                continue
            msg = e.get("message") or {}
            if e.get("type") == "user":
                t = _text(msg.get("content"))
                p = _prompt(t) if t is not None else None
                if p:
                    user, answer, turn = p, [], e.get("promptId") or e.get("uuid")
            elif e.get("type") == "assistant" and user:
                answer += [b["text"] for b in msg.get("content") or [] if isinstance(b, dict) and b.get("type") == "text" and b.get("text", "").strip()]
    return user, "\n\n".join(answer), turn


def main() -> None:
    if os.environ.get("NEXUS_GATEWAY", "on").lower() == "off":
        return
    ev = json.load(sys.stdin)
    base = {"source": "claude-code", "session_id": ev.get("session_id", "unknown"), "cwd": ev.get("cwd")}
    if ev.get("hook_event_name") == "UserPromptSubmit":
        prompt = (ev.get("prompt") or "").strip()
        if len(prompt) < 12 or prompt.startswith("/"):
            return
        out = post("/api/gateway/recall", {**base, "query": prompt[:4000]}, timeout=4)
        if out.get("text"):
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext":
                  "Relevant context from NEXUS, the user's memory (cite as [type#id]; use only if it helps):\n" + out["text"]}}))
    elif ev.get("hook_event_name") == "Stop" and ev.get("transcript_path"):
        user, answer, turn = last_exchange(ev["transcript_path"])
        if user or answer:
            post("/api/gateway/exchange", {**base, "user_message": user, "assistant_message": answer, "turn_id": turn}, timeout=5)


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001 — memory is best-effort; Claude must never be blocked by it
        pass
