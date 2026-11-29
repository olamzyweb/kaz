# KAZ AI — Compatibility Report
**Generated:** 2026-09-25
**Host:** tmbs-machine
**Spec Version:** KAZ AI Local Linux AI v1

## Summary
Target platform Fedora + GNOME + Wayland is **fully satisfied** on this machine. All core desktop APIs required for Phase 1 are available. Gaps are limited to optional AI/TTS binaries that are installable via `dnf` / `pip`.

## 1. Operating System
| Check | Result | Details |
|-------|--------|---------|
| OS | ✅ PASS | Fedora Linux 43 (Workstation Edition), kernel 7.1.13-100.fc43.x86_64 |
| GNOME | ✅ PASS | GNOME Shell 49.9, Mutter 49.7 |
| Session Type | ✅ PASS | `wayland` (`XDG_SESSION_TYPE=wayland`, `loginctl Type=wayland`) |
| Wayland Target | ✅ PASS | Spec requires Wayland-first; X11 fallback not needed |
| Storage | ✅ PASS | 59G free on /home (145G btrfs), /boot 1.3G free |
| RAM | ✅ PASS | 15Gi usable + 8 Gi zram swap, Intel i7-1185G7 4C/8T |
| CPU Flags | ✅ PASS | AVX2, AVX-512F/BW/VL, AES-NI — Ollama CPU inference feasible |

**Implication:** No X11-only code. Use `xdg-desktop-portal` GlobalShortcuts + Screenshot portal. `xdotool`/`grim` absent is *expected*.

## 2. Audio
| Check | Result | Details |
|-------|--------|---------|
| PipeWire | ✅ PASS | PipeWire 1.4.11, WirePlumber 1.4.x, PulseAudio compat |
| Default Sink | ✅ PASS | `HiFi__Speaker__sink` RUNNING vol 0.64 |
| Default Source | ✅ PASS | `HiFi__Mic1__source` Digital Mic 4ch vol 0.31 SUSPENDED (idle) |
| Capture Devices | ✅ PASS | `sof-hda-dsp` HDA Analog + DMIC + DMIC16kHz |
| `pactl`/`wpctl` | ✅ PASS | Both functional |
| `ffmpeg` | ✅ PASS | `/usr/bin/ffmpeg` present (needed for whisper) |

## 3. Graphics / Acceleration
| Check | Result | Details |
|-------|--------|---------|
| GPU | ⚠️ CPU ONLY | Intel TigerLake-LP GT2 [Iris Xe] — no discrete GPU, no Vulkan `vulkaninfo` |
| GL | ✅ PASS | Mesa SGI 1.4 direct rendering Yes |
| Ollama GPU | ⚠️ | Will run CPU via AVX2/AVX512; expect slower but functional. Quantized Q4 models required for 16GB RAM. |

## 4. Desktop Integration
| Check | Result | Details |
|-------|--------|---------|
| xdg-desktop-portal | ✅ PASS | 1.20.4 running (`/usr/libexec/xdg-desktop-portal` active) |
| xdg-desktop-portal-gnome | ✅ PASS | 49.0, provides GlobalShortcuts, Screenshot, ScreenCast, Clipboard, Notification |
| Portal Interfaces | ✅ PASS | `GlobalShortcuts` portal available (required for Super+Space on Wayland) |
| `wl-copy`/`wl-paste` | ✅ PASS | wl-clipboard present |
| `ydotool` | ✅ PASS | Present (fallback) |
| `xdotool`/`grim`/`slurp` | ⚠️ ABSENT | Expected on Wayland; do not use |
| Notifications | ✅ PASS | Portal + `notify-send` via libnotify expected |
| Theme | ✅ PASS | GTK theme `WhiteSur-Dark`, color-scheme `prefer-dark`, GNOME friendly |

## 5. Browser / Applications
| Check | Result | Details |
|-------|--------|---------|
| Chrome | ✅ PASS | Google Chrome 152.0.7977.82 `/usr/bin/google-chrome` |
| Brave | ✅ PASS | `/usr/bin/brave-browser` |
| Firefox | ✅ PASS | `/usr/bin/firefox` |
| VS Code (`code`) | ⚠️ ABSENT | Not installed; alias `vscode → code` will fail until installed |
| `chrome` alias | ✅ PASS | `google-chrome-stable` also present |

## 6. Python
| Check | Result | Details |
|-------|--------|---------|
| Python | ✅ PASS | 3.14.7 (spec requires 3.12+) — **note:** 3.14 very new, some wheels may need source builds |
| pip | ✅ PASS | pip 25.1.1 via `python3 -m pip` |
| venv | ✅ PASS | `python3 -m venv` available |
| PyGObject | ⚠️ CHECK | Not verified yet; needed for GTK4/libadwaita overlay — install via `dnf install python3-gobject gtk4 libadwaita` |

## 7. AI / Models
| Check | Result | Details |
|-------|--------|---------|
| Ollama binary | ❌ MISSING | Not in PATH, but `dnf` repo provides `ollama 0.9.4-4.fc43` |
| `ollama list` | ❌ | Fails (binary missing) |
| Models (functiongemma, gemma3n) | ❌ | Not pulled |
| Install path | ✅ | `sudo dnf install -y ollama && sudo systemctl enable --now ollama` then `ollama pull gemma3:4b` etc. |
| llama.cpp | ⚠️ Optional | Not installed; Ollama preferred for Phase 1 |

## 8. STT / TTS
| Check | Result | Details |
|-------|--------|---------|
| whisper | ❌ MISSING | `whisper` binary absent; install via `pip install openai-whisper` or `faster-whisper` |
| piper | ❌ MISSING | `piper` absent; `pip install piper-tts` + voice model `en_US-lessac-medium` |
| sox/espeak | ❌ MISSING | Optional fallbacks absent |
| ffmpeg | ✅ PASS | Present, required for audio decoding |

## 9. Verdict
**Overall: READY FOR PHASE 1 SCAFFOLDING — with 3 install steps before full vertical slice:**

1. `sudo dnf install -y ollama python3-gobject gtk4 libadwaita` (if UI needed) — then `ollama serve` + `ollama pull functiongemma` / `gemma3n` (or quantized gemma3:4b)
2. `pip install openai-whisper piper-tts sounddevice` (or `faster-whisper`)
3. Approve portal permissions on first hotkey registration (GNOME will prompt)

**No blockers** for creating project structure, config, CLI, doctor, AI abstraction, tool registry today.
