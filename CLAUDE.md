# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this project is

A fullscreen Pygame keyboard toy for toddlers. The window is intentionally black — it exists only to capture keyboard input. All interaction is audio. The child presses keys; sounds play.

## Commands

```bash
# Run the app (dev mode: windowed + text overlay already set in main.py)
uv run python3 main.py
# or with the existing venv:
source .venv/bin/activate && python3 main.py

# Run all tests
.venv/bin/python3 -m pytest tests/ -v

# Run a single test file
.venv/bin/python3 -m pytest tests/test_input.py -v

# Run a single test
.venv/bin/python3 -m pytest tests/test_input.py::test_debounce_suppresses_within_window -v

# Install deps (uv is available)
uv venv && uv pip install -r requirements-dev.txt

# Convert MP3s to WAV for an asset folder
python3 tools/convert_sounds.py <input_dir> assets/<mode> --trim 4 --normalize
```

## Architecture

Everything lives in `main.py`. The four classes wire together in `Game.__init__()`:

- **`SoundBank`** — loads all WAV/OGG files from `assets/` at startup into memory. Holds a dedicated `pygame.mixer.Channel(0)` for content sounds so a new keypress stops the previous sound (`OVERLAP_SOUNDS` config controls this). UI cues (`assets/ui/`) play on free channels and are never interrupted.

- **`ModeManager`** — tracks the active mode string (`"animals"`, `"birds"`, `"random"`). `"random"` is a meta-mode with no directory; `SoundBank.play_random("random")` concatenates all content pools at call time. Mode switches play a UI cue from `assets/ui/`.

- **`InputHandler`** — classifies every `KEYDOWN` event into `"play"` / `"mode_switch"` / `"quit"` / `"ignore"`. Enforces per-key debounce via a timestamp dict. A rejected keypress does NOT reset the debounce timer.

- **`Game`** — owns the Pygame lifecycle. Calls `pygame.mixer.pre_init()` before `pygame.init()` (required for low-latency audio). Runs a 60 fps event loop. `try/finally` in `main()` guarantees `pygame.quit()` on any exit path.

**Key design decisions:**
- `pygame.mixer.pre_init()` must precede `pygame.init()` — changing the order breaks audio latency.
- `SoundBank` bypasses `__init__` in tests (`SoundBank.__new__`) — always set `_channel` manually in test helpers.
- All configuration lives in the `CONFIGURATION` block at the top of `main.py`. Nothing is scattered elsewhere.

## Adding a new sound mode

1. Create `assets/<name>/` with WAV files inside.
2. Add to `MODE_DIRS` in the config block: `"name": "name"`.
3. Add to `MODE_KEY_MAP`: `pygame.K_4: "name"` (and remove `pygame.K_4` from `PLAYABLE_KEYS` if present).
4. Optionally add `assets/ui/<name>.wav` and an entry in `UI_CUES`.

No other code changes required — `SoundBank` iterates `MODE_DIRS` automatically and `"random"` picks up the new pool.

## Asset layout

```
assets/
  animals/   ← WAV files for animals mode
  birds/     ← WAV files for birds mode
  ui/        ← optional cues: startup.wav, animals.wav, birds.wav, random.wav, error.wav
```

Supported formats: `.wav` (preferred), `.ogg`, `.mp3`. Use `tools/convert_sounds.py` to batch-convert from MP3.

## Test structure

- `tests/conftest.py` — session-scoped `pygame_init` fixture (required for key constants)
- `tests/test_input.py` — parametrized `classify()` tests, debounce edge cases
- `tests/test_sound_bank.py` — `_load_dir()` with `tmp_path`, `play_random()` behaviour

`InputHandler.classify()` is a pure function and the primary test target. `Game`, `render()`, and anything touching `pygame.display` are not tested — validate those manually.
