# HANDOVER: KAZ AI

Written 2026-11-09 from a read-only audit. Unverified items are marked "unknown, check <where>".

## 1. What this is and who it is for
KAZ AI (also named TMB AI in some files, CLI alias `tmb-ai`) is a local-first Linux desktop voice assistant for one user (TMB) on Fedora 43, GNOME 49, Wayland. Press `Super+Space` (or hold-to-ask), speak, and it opens apps, controls browser and media, takes screenshots, reads the screen, manages tasks, calendar, timers, email and WhatsApp actions. It also has a phone remote and an Electron HUD. Personal project, not a company product.

## 2. Stack and repo map
- Python 3.12+ package `kaz-ai` (host runs 3.14.7). Entry point `app/main.py` (`kaz-ai = app.main:main`). Deps: pydantic, pyyaml, httpx, python-dotenv, evdev-binary. Code also imports `aiohttp` (`app/remote/server.py`), which is NOT in `requirements.txt` or `pyproject.toml`: unknown, check the venv or add it.
- `app/ai/` providers (Ollama, OpenAI-compatible cloud, router, conversation, net fallback). `app/audio/` mic, VAD, STT (faster-whisper), TTS (Piper), ducking. `app/desktop/` hotkey, key_hold, clipboard, screenshot, windows, system monitor, power. `app/tools/` ~20 tool modules behind `registry.py`. `app/agents/` planner, executor, research. `app/memory/` SQLite (conversations, tasks, calendar, journal). `app/remote/` phone web app (aiohttp, localhost only, behind `tailscale serve`). `app/ui/` GTK overlay, tray, bridge to HUD. `app/skills/registry.py`.
- `ui/`: Electron HUD pill (`main.js`, `preload.js`, `renderer/`, `debug/` harness scripts). `config/config.yaml`, `config/applications.yaml`. `systemd/` three user units (`kaz-ai.service`, `kaz-ui.service`, `tmb-ai.service`). `scripts/probe_models.py` ranks models. `assets/silero_vad.onnx`. `tests/` 27 test files.
- Docs: `README.md` (stale: says Phase 1, see section 5), `KAZ AI Local Linux AI.md` (1921-line original spec), `COMPATIBILITY_REPORT.md` (host check from 2026-09-25: Fedora/GNOME/Wayland/audio/portal PASS; then missing Ollama, Whisper, Piper, VS Code; GPU is CPU-only Iris Xe), `docs/CURRENT_SYSTEM_AUDIT.md` and `docs/VOICE_PIPELINE_AUDIT.md` (2026-09-26 CPU and latency root causes and streaming-VAD migration plan).

## 3. Run, build, test
```
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt        # or: pip install -e .
kaz-ai doctor | config --show | test-microphone | test-model | test-hotkey | start [--daemon] | stop | status
kaz-ai toggle | type | ask | hide | remote [--code] | benchmark-stt | audio-test | voice-debug | screen-test
pytest tests/ -v
cd ui && pnpm install && pnpm start    # Electron HUD (needs --ozone-platform=x11, already in the script)
```
Service install: copy `systemd/*.service` to `~/.config/systemd/user/`, then `systemctl --user daemon-reload` and `enable --now kaz-ai`. `kaz-ui.service` has a hard-coded `WorkingDirectory=%h/Documents/GitHub/kaz/ui`. I did not run tests. On this machine `ollama` and `~/.local/bin/kaz-ai` exist.

## 4. Git state and release flow
This folder is NOT a git repository (no `.git`, no remote, no history). Everything is untracked and backed up nowhere I can verify. First action: `git init`, review `.gitignore` (ignores `.env`, `__pycache__`, `*.egg-info`, `ui/node_modules`, `.pytest_cache`), commit, create a remote, then follow the house flow: push to `staging`, PR staging into main, never push main directly, owner applies production.

## 5. Current state
- Code is far ahead of the README. `config/config.yaml` is version 0.2.0 and uses cloud model routing (Groq, Gemini, OpenRouter tiers: simple, general, research, vision) with local Ollama as last resort and for private screenshots. README still describes only local Ollama plus Phases 1 to 6.
- Features present in code: hold-to-ask key listener, VAD (Silero ONNX), conversation mode, Spotify, weather, calculator, timers and alarms, calendar, WhatsApp disambiguation, meeting recording, dictation, system monitor alerts (charger, battery, Wi-Fi), standby mode, phone push notifications, phone remote.
- Latest file changes are from 2026-10-15; AGENTS.md was added 2026-11-09. `.claude/` is empty.
- Known problems from the audits (2026-09-26, may be fixed since, unknown, re-verify with `kaz-ai benchmark-stt` and `voice-debug`): CPU spikes from unbounded thread use, fixed 4.5s recording block before streaming VAD, large screenshot payloads. Config now sets `stt_threads: 2`, `vad_threads: 1`, `local_threads: 6`, so partly addressed.
- Network quirk: `config.yaml` routes Gemini through `via_hosts: www.google.com` because the home network black-holes Gemini's default IPs.

## 6. Env vars and external services (names only)
`.env` (exists, not read): SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET, OPENCODE_API_KEY, OPENROUTER_API_KEY, AGENTROUTER_API_KEY, GROQ_API_KEY, GEMINI_API_KEY. Also read in code: OLLAMA_HOST, KAZ_AI_HOTKEY, TMB_AI_HOTKEY. README mentions GOOGLE_* and EMAIL_PROVIDER, unknown, check `app/tools/email.py`. Runtime data in `~/.local/share/kaz-ai/` (kaz-ai.db, logs, journals, push_subs.json, remote_token, vapid_private.pem, sounds, standby): sensitive, not in the repo, back up and never commit. Services: Ollama local, Groq, Google Gemini, OpenRouter, Spotify, Tailscale (phone remote), Chrome. Deployment: runs only on the owner's laptop via systemd user units.

## 7. Conventions
- Safety: the LLM never runs shell. Every action goes `ToolRegistry.call()` then `permission_for()` with SAFE, CONFIRMATION_REQUIRED or BLOCKED; destructive patterns are denied.
- Wayland only: no `xdotool` or `grim`; use portals. Local-first defaults, cloud only when a key is present in `.env`.
- Global rules in `AGENTS.md` apply: no em dashes, concise code, small slices, keep this file current.

## 8. Next steps
1. Put the project under git with a private remote (section 4) and rotate nothing yet, just confirm `.env` is ignored before the first commit.
2. Add `aiohttp` (and any other missing deps such as Pillow) to `requirements.txt` and `pyproject.toml`; test a clean venv.
3. Run `pytest tests/ -v` and `kaz-ai doctor`, record results.
4. Update the README to match the cloud-routing 0.2.0 reality; reconcile KAZ vs TMB naming and the duplicate `tmb-ai.service`.
5. Re-run the voice benchmarks to see which audit issues remain.

## 9. Open questions for the owner
- Is this staying with the owner personally or going to the company? It has the owner's personal accounts, calendar, WhatsApp and Spotify wired in.
- Which API keys are personal and need rotating before anyone else touches the machine?
- Where is the Whisper/Piper model setup documented? Unknown, check `app/audio/stt.py` and `tts.py`.
- Is the phone remote still in use, and which Tailscale account owns it?
