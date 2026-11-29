# Contributing to KAZ AI

KAZ AI is an open-source desktop AI assistant built by **TMB**. The current reference implementation targets **Fedora Linux (GNOME / Wayland)**, and the codebase includes a modular platform layer (`app/platform/`) so anyone can port KAZ to other Linux distributions, desktop environments, macOS, Windows, or edge devices.

## Porting KAZ AI to Another OS or Device

All OS- and desktop-specific capabilities are abstracted behind `PlatformAdapter` in `app/platform/base.py`:

- `app/platform/base.py`: `PlatformInfo`, `PlatformCapabilities`, `detect_platform()`, and the `PlatformAdapter` interface.
- `app/platform/fedora_gnome.py`: Reference implementation for Fedora / GNOME / Wayland.
- `app/platform/__init__.py`: Adapter registry (`register_platform_adapter(key, factory)` and `get_platform_adapter()`).

### How to Add a New Platform Adapter

1. Create a new module under `app/platform/`, for example `app/platform/ubuntu_x11.py` or `app/platform/macos.py`.
2. Subclass `PlatformAdapter` and implement the methods your target platform supports:
   - `capabilities()`
   - `get_clipboard()` / `set_clipboard()`
   - `get_active_app()` / `get_window_title()`
   - `notify()`
   - `take_screenshot()`
   - `open_application()`
   - `set_volume()` / `media_control()`
   - `lock_screen()`
3. Register your adapter in `app/platform/__init__.py` using `register_platform_adapter(...)`. Matching keys are checked from most specific to least specific:
   - `<os>:<distro>:<desktop_env>:<display_server>` (e.g. `linux:fedora:gnome:wayland`)
   - `<os>:<desktop_env>:<display_server>` (e.g. `linux:kde:wayland`)
   - `<os>:<desktop_env>` (e.g. `linux:sway`, `darwin:aqua`)
   - `<os>:<distro>`
   - `<os>` (e.g. `darwin`, `windows`)
4. Run `kaz-ai doctor` to confirm your platform and adapter are detected, and add unit tests in `tests/`.

## Adding New Tools

1. Add a tool module under `app/tools/` with a Pydantic `BaseModel` argument schema and an `async` handler returning `(ok: bool, message: str)`.
2. Register the tool in `_ensure_tools_registered` in `app/main.py` with the appropriate `PermissionLevel` (`SAFE`, `CONFIRMATION_REQUIRED`, or `BLOCKED`).
3. Add tests in `tests/`.

## Running Tests

```bash
pytest tests/ -v
```

Unit tests mock external services where appropriate. Keep changes focused, avoid committing `.env` or personal data, and follow the repository's safety rules (the LLM never executes raw shell commands; every action goes through `ToolRegistry`).
