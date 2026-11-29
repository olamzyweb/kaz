# KAZ AI

**An open-source, local-first desktop AI assistant built by TMB.**

> Press `Super + Space`, speak or type, and KAZ controls your desktop, reads your screen, searches the web, manages your calendar and tasks, controls music, and talks back in natural voice.

Currently built and tested for **Fedora Linux (GNOME + Wayland)**, with a modular platform layer (`app/platform/`) so anyone can port and extend KAZ for other Linux distributions, desktop environments, macOS, Windows, or edge devices.

---

## What KAZ Can Do

- **Voice & Natural Conversation**: Global `Super+Space` hotkey, Silero VAD voice activity detection, `faster-whisper` or Groq-hosted Whisper STT, Piper TTS with automatic music ducking, follow-up conversation mode, and persistent memory in SQLite.
- **Hold-to-Ask & Selection AI**: Highlight any text anywhere on screen and press `Super+Shift+E` (or hold `Right Ctrl` while selecting) to ask KAZ about it.
- **Desktop & System Control**: Open and close applications, manage windows (minimize, maximize, restore, close), read/write the clipboard, take Wayland-safe screenshots (XDG Portal), switch dark/light mode, control volume and MPRIS media, lock screen, suspend, or hibernate (with confirmation).
- **Screen Vision & OCR**: Capture and understand what is on your screen using multimodal vision (Gemini or local Ollama) and RapidOCR.
- **Web Search & Grounded Answers**: Open URLs, search the web or YouTube, or get spoken factual answers (`web_answer`) with optional Google Search grounding.
- **Productivity & Daily Tools**: Tasks and reminders, timers and alarms, calendar events, daily morning briefing, journal notes, weather, calculator, currency converter, voice dictation (`dictate_and_type`), and meeting recording (`record_meeting`).
- **Messaging & Email**: Pre-filled Gmail drafts and email sending (confirmation-gated), plus WhatsApp messaging and call initiation with contact disambiguation and confirmation.
- **Spotify Integration**: Search and play songs, artists, albums, or playlists on Spotify.
- **Electron HUD & System Monitor**: Floating status pill (`ui/`) plus proactive alerts for battery level, charger state, Wi-Fi, USB devices, and posture break reminders.
- **Phone Remote**: Localhost web remote (`kaz-ai remote`) with 6-digit pairing, voice/text commands, and Web Push notifications (works over `tailscale serve`).

---

## Requirements

- **OS (current reference target)**: Fedora Linux (tested on Fedora 43, GNOME 49, Wayland)
- **Python**: 3.12 or newer
- **System tools (Fedora)**: `ffmpeg`, `wl-clipboard`, `xdg-desktop-portal`, `xdg-desktop-portal-gnome`, `playerctl`, `pactl`/`wpctl`, `ydotool` (optional, for selection grab)
- **Local AI (optional / offline fallback)**: [Ollama](https://ollama.com/)
- **Electron HUD (optional)**: Node.js + `pnpm`

---

## Setup Guide

### 1. Clone and Install Python Dependencies

```bash
git clone https://github.com/toluwanibakare/kaz.git
cd kaz
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt
pip install -e .
```

Install optional speech/vision extras if you want local STT, TTS, and OCR:

```bash
pip install -e ".[stt,tts,vision,remote]"
```

### 2. Install Fedora System Packages & Local Models

```bash
sudo dnf install -y ffmpeg wl-clipboard xdg-desktop-portal xdg-desktop-portal-gnome \
  python3-gobject gtk4 libadwaita playerctl
```

#### Local LLM via Ollama (recommended as offline fallback or for 100% local mode)

```bash
sudo dnf install -y ollama
sudo systemctl enable --now ollama
ollama pull qwen2.5:1.5b
ollama pull gemma3:4b
```

#### Local STT / TTS

- **Whisper (`faster-whisper`)**: downloads the `base.en` model automatically on first run.
- **Piper TTS**: downloads the configured voice (default `en_GB-cori-high`) to `~/.local/share/kaz-ai/voices/` on first run.

### 3. Add Your API Keys (`.env`)

Copy the example environment file and add your own keys:

```bash
cp .env.example .env
```

Edit `.env` and fill in the providers you want to use (never commit `.env`):

```env
# Optional: what KAZ calls you (default: Boss)
KAZ_USER_NAME=YourName

# Fast routing & Groq Whisper STT (https://console.groq.com/)
GROQ_API_KEY=your_groq_key

# Vision, screen reading, & Search grounding (https://aistudio.google.com/)
GEMINI_API_KEY=your_gemini_key

# General reasoning & open/free models (https://openrouter.ai/)
OPENROUTER_API_KEY=your_openrouter_key

# Optional Spotify Web API (https://developer.spotify.com/dashboard)
SPOTIFY_CLIENT_ID=
SPOTIFY_CLIENT_SECRET=
```

**Want 100% local / no cloud APIs?** Leave the cloud keys blank and set `privacy.cloud_ai: false` and `speech.stt.provider: "local"` in `~/.config/kaz-ai/config.yaml`. KAZ will run purely on Ollama, local Whisper, and Piper.

### 4. Personalize KAZ (`~/.config/kaz-ai/config.yaml`)

Create `~/.config/kaz-ai/config.yaml` to override any defaults from `config/config.yaml` without modifying tracked files:

```yaml
assistant:
  user_name: "Alex"   # KAZ addresses you by this name, while still knowing TMB built it

location:
  city: "London"      # Optional: pin your city/country if IP geolocation is inaccurate
  country: "United Kingdom"

browser:
  default: "google-chrome"
```

### 5. Set Up Global Hotkeys (Wayland)

**Option A - XDG Portal `GlobalShortcuts` (automatic):**
On first `kaz-ai start`, GNOME asks to allow `Super+Space`. Approve it in **Settings -> Privacy -> Global Shortcuts**.

**Option B - GNOME Custom Shortcut (reliable fallback):**
Open **Settings -> Keyboard -> View and Customize Shortcuts -> Custom Shortcuts** and add:

- **Toggle KAZ Voice**: Command `/path/to/kaz/.venv/bin/kaz-ai toggle`, Shortcut `Super+Space`
- **Ask KAZ About Highlighted Text**: Command `/path/to/kaz/.venv/bin/kaz-ai ask`, Shortcut `Super+Shift+E`
- **Type to KAZ**: Command `/path/to/kaz/.venv/bin/kaz-ai type`, Shortcut `Super+Shift+K` (optional)

### 6. Run Diagnostics and Start KAZ

```bash
kaz-ai doctor
kaz-ai start
```

### 7. Optional: Electron HUD & Systemd Autostart

To run the floating Electron HUD pill:

```bash
cd ui
pnpm install
pnpm start
```

To run KAZ as a background systemd user service:

```bash
mkdir -p ~/.config/systemd/user
cp systemd/kaz-ai.service ~/.config/systemd/user/
# Optional: edit WorkingDirectory/ExecStart in systemd/kaz-ui.service to match your clone path, then copy it too
systemctl --user daemon-reload
systemctl --user enable --now kaz-ai
```

### 8. Optional: Phone Remote

```bash
kaz-ai remote          # shows the pairing URL and 6-digit code
kaz-ai remote --code   # print a fresh 6-digit pairing code
```

Pair with `tailscale serve` so you can talk to KAZ from your phone securely.

---

## How to Use KAZ

### CLI Commands

| Command | Description |
|---------|-------------|
| `kaz-ai doctor` | Check Python, platform adapter, Ollama, mic, portal, hotkey, DB, and browser |
| `kaz-ai start` | Start KAZ in interactive REPL + voice mode (`--daemon` for background service) |
| `kaz-ai stop` / `status` | Stop or inspect a running KAZ daemon |
| `kaz-ai toggle` | Trigger a voice listen/respond cycle (bind to `Super+Space`) |
| `kaz-ai ask` | Grab highlighted text and ask KAZ about it |
| `kaz-ai type` | Open typed input prompt to KAZ |
| `kaz-ai hide` | Toggle HUD privacy visibility |
| `kaz-ai remote [--code]` | Manage phone remote pairing |
| `kaz-ai test-microphone` | Record a short microphone test |
| `kaz-ai test-model` | Test AI model connectivity |
| `kaz-ai test-hotkey` | Test global shortcut registration |
| `kaz-ai config --show` | Print the merged effective configuration |

### Example Prompts & Commands

- *"Who built you?"* or *"Who are you?"*
- *"Open Brave"* / *"Close Spotify"*
- *"Play Starboy on Spotify"* / *"Pause music"* / *"Set volume to 40%"*
- *"What is on my screen?"* / *"Take a screenshot"*
- *"Remind me to push the release at 5 PM"*
- *"What's on my calendar today?"*
- *"What is the weather today?"*
- *"Convert 100 USD to EUR"*
- *"Remember that I prefer dark mode and concise answers"*
- *"Shut down KAZ"* (enters standby until you press `Super+Space`)

---

## Architecture & Porting to Any Device

```
kaz/
├── app/
│   ├── main.py              CLI, daemon, voice/text command loop, tool registration
│   ├── platform/            OS/device abstraction (PlatformAdapter, detect_platform)
│   ├── core/                Config, logging, permissions, location, events
│   ├── ai/                  Model router (Groq, Gemini, OpenRouter, Ollama), persona, prompts
│   ├── audio/               Microphone, Silero VAD, faster-whisper STT, Piper TTS, ducking
│   ├── desktop/             Wayland/GNOME integrations (portal screenshots, hotkeys, clipboard, monitor)
│   ├── browser/             Browser control & web search
│   ├── tools/               20+ ToolRegistry modules with permission levels
│   ├── agents/              Planner, executor, and research agents
│   ├── memory/              SQLite storage (conversations, tasks, calendar, journal)
│   ├── remote/              Phone remote web server and Web Push
│   └── ui/                  HUD bridge, tray, overlay
├── config/                  Default config.yaml and applications.yaml
├── systemd/                 User service units
├── ui/                      Electron HUD pill
└── tests/                   Unit and integration tests
```

KAZ is designed so contributors can add support for **other Linux distros (Ubuntu, Arch, KDE, Sway, Hyprland, X11), macOS, Windows, or ARM/Raspberry Pi devices** without rewriting core AI or tool logic. See [CONTRIBUTING.md](CONTRIBUTING.md) for how to implement and register a new `PlatformAdapter` in `app/platform/`.

---

## Safety & Privacy

- **No raw shell execution by the LLM**: Every tool call goes through `ToolRegistry.call()` and `permission_for()` (`SAFE`, `CONFIRMATION_REQUIRED`, or `BLOCKED`).
- **Local-first defaults**: Conversations, tasks, calendar, and journal stay in local SQLite (`~/.local/share/kaz-ai/kaz-ai.db`). Cloud providers are only used when their API keys are present in `.env` and `privacy.cloud_ai` is enabled.

---

## Testing

```bash
pytest tests/ -v
```

---

## License

MIT License - see [LICENSE](LICENSE).

Built with care by **TMB** and open-sourced for the community.
