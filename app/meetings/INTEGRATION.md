# Meeting Notes: integration guide

For the integration agent. This feature is self contained in `app/meetings/`
plus `tests/test_meetings.py`. Nothing in it is wired into `app/main.py` yet.
Do not change the feature code to wire it; only add the wiring described here.

## What it does

`app/meetings/notes.py` takes a meeting recording (audio file, transcript
`.txt` file, or a folder produced by the `record_meeting` flow), transcribes
it with the existing `SpeechRecognizer` (`app/audio/stt.py`, Groq Whisper
first, local faster-whisper fallback), extracts decisions, action items with
an owner each where one is stated, and open questions, saves them as
markdown, and stores them in the existing memory store (`MemoryStore.add_note`,
`notes` table, tag `meeting`). Extraction is rule based by default, so
nothing is invented. An optional AI provider only refines wording, and its
items are checked word by word against the transcript before they are kept.
An empty transcript, or one shorter than `meetings.min_words`, yields an
honest empty result and is not stored in memory.

## Files owned by this feature

- `app/meetings/__init__.py` - light exports only (extraction helpers).
- `app/meetings/extract.py` - `extract_notes`, `parse_provider_notes`,
  `refine_with_provider`, `to_markdown`, `MeetingNotes`, `ActionItem`.
- `app/meetings/notes.py` - pipeline and CLI (`build_notes`,
  `process_recording`, `process_audio`, `transcribe_audio`,
  `save_notes_markdown`, `store_notes`, `run_cli`).
- `tests/test_meetings.py` - 14 tests, all passing, mock transcript and
  mock provider only.

## Config block

Add this to `config/config.yaml` under the top level keys. Defaults are
already in code, so the block is only needed to change them. User overrides
go in `~/.config/kaz-ai/config.yaml` and are merged by `app/core/config.py`.

```yaml
meetings:
  notes_dir: "~/Documents/KAZ Meetings"  # where notes markdown is saved
  min_words: 10                          # transcripts shorter than this are reported as too short, not summarised
```

No new config keys are read anywhere else, and no API key is needed by
this feature itself. Transcription uses the existing `speech.stt` settings
and `GROQ_API_KEY` from the environment when `speech.stt.provider` is
`groq`; the optional AI refinement uses the existing `ai.routing` chain.

## Wiring into app/main.py

Two options, in order of preference. Either is fine; do not do both.

1. Voice command (preferred). In `process_user_command`, next to the
   existing meeting recording branch that calls the `record_meeting` tool,
   add a fast handler before the LLM fallback:

   ```python
   # "summarise the meeting" after a recording has stopped, or
   # "make notes from <folder>" for a finished recording folder.
   if re.search(r"\b(notes|summary|summarise|summarize)\b.*\b(meeting|recording)\b", low):
       folder = ...  # the most recent folder under ~/Documents/KAZ Meetings
       notes, _ = await process_recording(folder)
       path = save_notes_markdown(notes)
       store_notes(notes)
       # reply with to_markdown(notes) and the saved path
   ```

   The folder to use is the most recent directory under
   `~/Documents/KAZ Meetings`. If none exists, reply that no meeting
   recording was found instead of inventing one.

2. CLI only (no voice wiring). Nothing to change in `app/main.py`. The
   feature is already usable as:

   ```bash
   python -m app.meetings.notes <audio-file-or-folder> [--title ...] [--out-dir ...] [--use-ai] [--no-store]
   ```

   A `.txt` transcript file may be passed instead of audio to skip
   transcription. A folder prefers its saved `transcript.txt` when present.

Optional follow-up, not required: after `record_meeting` stops and
`_write_notes` in `app/tools/meeting.py` finishes, it could call
`store_notes` so its notes are searchable in memory too. That is a change
to a shared file, so do it as a separate small step and keep the existing
`notes.md` behaviour unchanged.

## Dependencies

None new. Uses only the standard library plus modules already in the repo:
`app.audio.stt`, `app.ai.router` (only when `--use-ai` is passed or a
provider is supplied to `build_notes`), `app.memory.store`,
`app.core.config`. Do not add anything to `requirements.txt` for this feature.

## Verification

```bash
cd ~/workspace/kaz && .venv/bin/python -m pytest tests/test_meetings.py -v
```

Expected: 14 passed. Live transcription (real audio plus a Groq key) is
unverified: no Groq key and no real audio were available in this environment,
so verify that path on a machine that has both before calling it done.
