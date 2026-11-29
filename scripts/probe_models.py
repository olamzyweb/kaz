"""Probe free LLM models (OpenRouter by default, or OpenCode Zen) for tool-calling quality + latency on KAZ-style commands.

Usage (from project root):
    python scripts/probe_opencode.py                          # OpenRouter, all free tool-capable models
    python scripts/probe_opencode.py google/gemma-4-31b-it:free openrouter/free
    PROBE_PROVIDER=opencode python scripts/probe_opencode.py  # OpenCode Zen

Reads OPENROUTER_API_KEY (or OPENCODE_API_KEY) from .env. Makes real API calls (free models only unless you name others).
Nothing is executed on your machine: tools are only *declared*, never run.
"""
from __future__ import annotations
import asyncio
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from app.ai.openai_compat import OpenAICompatProvider  # noqa: E402

PROVIDERS = {
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", []),
    "opencode": ("https://opencode.ai/zen/v1", "OPENCODE_API_KEY", []),
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY", []),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY", ["www.google.com"]),
}

def tool(name, desc, props, required=()):
    return {"name": name, "description": desc,
            "parameters": {"type": "object", "properties": props, "required": list(required)}}

S = {"type": "string"}
TOOLS = [
    tool("play_spotify", "Play a song, artist or album on Spotify", {"song": S}, ["song"]),
    tool("open_application", "Open an application by name", {"name": S}, ["name"]),
    tool("hibernate_system", "Hibernate the computer", {}),
    tool("get_weather", "Get the weather for a location (blank = current location)", {"location": S}),
    tool("set_timer", "Set a countdown timer", {"duration_str": S}, ["duration_str"]),
    tool("create_reminder", "Create a reminder", {"title": S}, ["title"]),
    tool("send_email", "Draft and send an email", {"to": S, "subject": S, "body": S}, ["to", "subject", "body"]),
    tool("set_volume", "Set system volume 0-100", {"level": {"type": "integer"}}, ["level"]),
    tool("search_web", "Search the web", {"query": S}, ["query"]),
]

# (utterance, expected tool or None for plain chat)
CASES = [
    ("play Starboy by The Weeknd", "play_spotify"),
    ("open Brave for me", "open_application"),
    ("could you hibernate my PC please", "hibernate_system"),
    ("what's the weather like today", "get_weather"),
    ("set a timer for ten minutes", "set_timer"),
    ("remind me to call the bank tomorrow", "create_reminder"),
    ("draft an email to ade@example.com saying I'll be late", "send_email"),
    ("turn the volume down to 30", "set_volume"),
    ("search the web for fedora 43 release notes", "search_web"),
    ("who are you?", None),
    ("tell me a quick joke", None),
]

SYSTEM = ("You are KAZ, a concise voice assistant for TMB on a Fedora Linux PC. "
          "Use a tool when the request is an action; otherwise answer in one or two short spoken sentences.")

async def probe(prov: OpenAICompatProvider, model: str):
    ok = 0
    lat = []
    errs = []
    for utter, expect in CASES:
        t0 = time.perf_counter()
        try:
            r = await prov.chat(
                [{"role": "system", "content": SYSTEM}, {"role": "user", "content": utter}],
                model=model, tools=TOOLS, max_tokens=300,
            )
        except Exception as e:
            errs.append(f"{utter!r}: {str(e)[:120]}")
            continue
        dt = time.perf_counter() - t0
        await asyncio.sleep(0.4)  # stay under per-minute limits
        lat.append(dt)
        got = r.tool_calls[0]["tool"] if r.tool_calls else None
        good = got == expect and (expect is not None or bool(r.text))
        ok += good
        print(f"  {'OK ' if good else 'BAD'} {dt:4.1f}s  {utter[:44]:44} -> {got or 'chat: ' + r.text[:40]!r}  args={r.tool_calls[0]['arguments'] if r.tool_calls else ''}")
    avg = sum(lat) / len(lat) if lat else float("nan")
    print(f"=> {model}: {ok}/{len(CASES)} correct, avg {avg:.1f}s, errors {len(errs)}")
    for e in errs[:3]:
        print("   err:", e)
    return ok, avg

async def free_tool_models(prov: OpenAICompatProvider) -> list[str]:
    r = await prov.client.get(f"{prov.base_url}/models", headers=prov._headers())
    r.raise_for_status()
    out = []
    for m in r.json().get("data", []):
        pr = m.get("pricing") or {}
        free = str(pr.get("prompt")) == "0" and str(pr.get("completion")) == "0"
        if free and "tools" in (m.get("supported_parameters") or []):
            out.append(m["id"])
    return out

async def main():
    # args: "provider:model" pairs, e.g. groq:openai/gpt-oss-20b gemini:gemini-3.8-flash
    specs = [a.split(":", 1) for a in sys.argv[1:] if ":" in a and a.split(":", 1)[0] in PROVIDERS]
    if not specs:
        name = os.getenv("PROBE_PROVIDER", "openrouter")
        base_url, key_var, via = PROVIDERS[name]
        prov = OpenAICompatProvider(base_url, os.environ[key_var], via_hosts=via)
        try:
            specs = [(name, m) for m in (sys.argv[1:] or await free_tool_models(prov))]
        finally:
            await prov.close()
    provs = {}
    try:
        for name, model in specs:
            if name not in provs:
                base_url, key_var, via = PROVIDERS[name]
                key = os.getenv(key_var)
                if not key:
                    sys.exit(f"{key_var} not set. Put it in .env (never in chat or git).")
                provs[name] = OpenAICompatProvider(base_url, key, via_hosts=via, name=name)
            print(f"\n[{name}:{model}]")
            await probe(provs[name], model)
    finally:
        for pr in provs.values():
            await pr.close()

asyncio.run(main())
