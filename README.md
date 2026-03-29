# soundgame

An audio-first keyboard toy for toddlers, built with Pygame.

Press any key → hear a sound. That's it.

The screen stays black. There is nothing to look at. The child mashes the keyboard; the computer makes animal noises.

---

## Modes

| Key | Mode | What plays |
|-----|------|-----------|
| `1` | Animals | Random sound from `assets/animals/` |
| `2` | Birds | Random sound from `assets/birds/` |
| `3` | Random | Random sound from all modes combined |

Default mode on startup: **animals**.

---

## Setup

**Requirements:** Python 3.9+, [uv](https://github.com/astral-sh/uv) or pip, [ffmpeg](https://ffmpeg.org) (for audio conversion)

```bash
git clone <repo>
cd soundgame

uv venv
uv pip install -r requirements.txt
```

### Add sounds

Put WAV files into the asset folders:

```
assets/animals/   ← animal sounds
assets/birds/     ← bird sounds
assets/ui/        ← optional: startup.wav, animals.wav, birds.wav, random.wav, error.wav
```

If your sounds are MP3s, convert them first:

```bash
python3 tools/convert_sounds.py ~/Downloads/my-animals assets/animals --trim 4 --normalize
python3 tools/convert_sounds.py ~/Downloads/my-birds   assets/birds   --trim 4 --normalize
```

See `docs/converting-audio.md` for full ffmpeg install and conversion options.

---

## Run

```bash
# Production (fullscreen, no text overlay)
uv run python3 main.py

# Development (windowed, shows current mode and last key)
# Set FULLSCREEN = False and DEV_TEXT = True in the CONFIGURATION block in main.py
uv run python3 main.py
```

**Quit:** `Ctrl+Alt+Q`

---

## Configuration

All settings are in the `CONFIGURATION` block at the top of `main.py`:

| Setting | Default | Description |
|---------|---------|-------------|
| `FULLSCREEN` | `True` | Set `False` for windowed mode during development |
| `DEV_TEXT` | `False` | Show mode name and last key on screen |
| `DEBOUNCE_MS` | `300` | Min ms between sounds per key (prevents hold-key floods) |
| `OVERLAP_SOUNDS` | `False` | `True` allows sounds to layer; `False` cuts the current sound on each keypress |
| `DEFAULT_MODE` | `"animals"` | Mode active on startup |
| `ESC_QUITS` | `False` | Set `True` during development for easy exit |

---

## Adding a new mode

1. Create `assets/<name>/` and add WAV files.
2. Register it in `MODE_DIRS` in `main.py`: `"name": "name"`
3. Assign a switch key in `MODE_KEY_MAP`: `pygame.K_4: "name"`
4. Optionally add `assets/ui/<name>.wav` for a mode-switch audio cue.

The `random` mode will automatically include the new pool.

---

## Tests

```bash
uv pip install -r requirements-dev.txt
python3 -m pytest tests/ -v
```

---

## Project layout

```
main.py                  — entire application
assets/
  animals/               — WAV files for animals mode
  birds/                 — WAV files for birds mode
  ui/                    — optional UI audio cues
tools/
  convert_sounds.py      — batch MP3 → WAV converter
docs/
  converting-audio.md    — ffmpeg install and usage guide
tests/
  test_input.py          — input classification and debounce tests
  test_sound_bank.py     — sound loading and playback tests
```
