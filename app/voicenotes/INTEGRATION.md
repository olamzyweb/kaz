# Voice Notes to Tasks: integration notes

Feature folder: `app/voicenotes/`. Tests: `tests/test_voicenotes.py`.
No shared files were changed by this feature. Nothing here is wired into
`app/main.py` yet; that is the integration agent's job.

## What it does

`VoiceNoteService` records a short voice note with the existing
`Microphone.record_with_vad`, transcribes it with the existing
`SpeechRecognizer` (Groq Whisper first, local faster-whisper fallback),
parses a due date from the spoken words when one was stated, and creates
the task with the existing `TaskStore.create`. The task title keeps the
speaker's own words: only command filler ("remind me to") and the stated
date/time phrase are removed. When no date is stated, `due_at` is `None`.

Due dates are stored as ISO 8601 text, matching `app/tools/tasks.py`:
date only as `YYYY-MM-DD`, date plus time as `YYYY-MM-DDTHH:MM:00`.

## Config block

Add under the existing top level keys in `config/config.yaml`. Defaults
are in code, so this block is optional; user overrides live in
`~/.config/kaz-ai/config.yaml` (deep merged over the repo config).

```yaml
voicenotes:
  enabled: true
  max_duration: 30        # seconds, cap for one voice note recording
  hotkey: "Super+N"       # suggested, only if no clash with existing hotkeys
  output_path: "/tmp/kaz-ai-voice-note.wav"
```

Notes:

- `max_duration` falls back to `speech.stt.max_duration` (30) when unset.
- No new config keys are read anywhere else. Do not add a provider or
  model key: transcription reuses `speech.stt` exactly as configured.

## Wiring into app/main.py

Suggested, not yet done:

1. Import at the top of the voice command handling, next to the other
   feature imports:
   `from app.voicenotes.service import capture_voice_note`
2. Voice command branch, alongside the existing "remind me" branch
   (around the `create_reminder` fast handler). Suggested triggers:
   "take a voice note", "voice note", "note to self". On trigger, run:
   `task = await capture_voice_note()` and speak back
   `Task added: {title}, due {due_at or 'no due date'}`.
3. Optional tool registration, next to `create_reminder`:
   `("create_voice_note_task", "Record a voice note and create a task", ...)`
   backed by `capture_voice_note`. Keep the existing `create_reminder`
   tool untouched; voice notes are a capture front end for it, not a
   replacement.
4. Optional hotkey: bind `voicenotes.hotkey` (suggested `Super+N`) to the
   same `capture_voice_note()` call. Check it does not clash with the
   Copilot hide hotkey (`Super+H`) or the main hotkey (`Super+Space`).
5. Do not wire the text fallback into the voice path. It exists for the
   CLI and tests only: `python -m app.voicenotes.capture --text "..."`.

## Dependencies

None new. Parsing is stdlib only (`re`, `datetime`, `calendar`). The
feature reuses `faster-whisper` / Groq Whisper through `app.audio.stt`
and the existing `TaskStore`, so `requirements.txt` needs no change.

## Known behaviour and limits

- Date parsing covers: today, tomorrow, tonight, day after tomorrow,
  weekdays ("Friday", "this Friday", "next Friday"), "next week"
  (Monday of next week), "next month", "in N days/weeks/hours/minutes",
  month names ("5 December", "December 5th", optional year), ISO dates,
  and times ("5pm", "5:30pm", "17:00", "noon", "midnight"). A bare hour
  after at/by ("at 5") is read as 5pm for hours 1 to 7 and as morning
  for 8 to 11; anything else is not guessed.
- A time with no date means today at that time, or tomorrow if that
  time already passed.
- A month date with no year that already passed this year rolls to
  next year.
- Ambiguous or unparseable dates are ignored (no due date) rather than
  guessed. Empty notes and notes with no task text raise `ValueError`.
- `TaskStore.create` fires a desktop notification on every task, so a
  voice note task notifies the same way a typed reminder does. That is
  existing behaviour, not something this feature added.
- Live microphone capture and live transcription were not verified in
  the build environment (no microphone, no Groq key, no faster-whisper
  model present). They are exercised in tests only with mocks. Verify
  on a real machine before calling the live path done: run
  `python -m app.voicenotes.capture` and confirm the printed task
  matches what was said, including the due date.
