# Converting MP3 files to WAV for soundgame

This app works best with WAV files. This guide shows how to convert your MP3s
using **ffmpeg** — a free, open-source command-line tool.

---

## 1. Install ffmpeg

### macOS (recommended: Homebrew)

```bash
brew install ffmpeg
```

If you don't have Homebrew:
```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

### Windows

Download a pre-built binary from https://ffmpeg.org/download.html
(choose "Windows builds from gyan.dev" → `ffmpeg-release-essentials.zip`)

Unzip it, then add the `bin/` folder to your system PATH, or run ffmpeg
by its full path (e.g. `C:\ffmpeg\bin\ffmpeg.exe`).

### Linux (Debian / Ubuntu)

```bash
sudo apt install ffmpeg
```

---

## 2. Verify the installation

```bash
ffmpeg -version
```

You should see version info. If you get "command not found", revisit step 1.

---

## 3. Convert a single file

```bash
ffmpeg -i cat.mp3 -ar 44100 -sample_fmt s16 -ac 1 cat.wav
```

| Flag | What it does |
|------|-------------|
| `-i cat.mp3` | Input file |
| `-ar 44100` | Sample rate — matches `MIXER_FREQUENCY` in `main.py` |
| `-sample_fmt s16` | 16-bit signed samples — matches `MIXER_SIZE = -16` |
| `-ac 1` | Mono — fine for short animal sounds, smaller file size |
| `cat.wav` | Output file |

---

## 4. Batch convert a whole folder

### macOS / Linux

Run this from inside the folder that contains your MP3s:

```bash
for f in *.mp3; do
    ffmpeg -i "$f" -ar 44100 -sample_fmt s16 -ac 1 "${f%.mp3}.wav"
done
```

This creates a matching `.wav` file next to each `.mp3`. The originals are
left untouched.

### Windows (Command Prompt)

```bat
for %f in (*.mp3) do ffmpeg -i "%f" -ar 44100 -sample_fmt s16 -ac 1 "%~nf.wav"
```

### Windows (PowerShell)

```powershell
Get-ChildItem *.mp3 | ForEach-Object {
    ffmpeg -i $_.FullName -ar 44100 -sample_fmt s16 -ac 1 "$($_.BaseName).wav"
}
```

---

## 5. Convert directly into the assets folders

From the project root, run one command per mode:

```bash
# Animals
for f in ~/Downloads/animals/*.mp3; do
    ffmpeg -i "$f" -ar 44100 -sample_fmt s16 -ac 1 \
        "assets/animals/$(basename "${f%.mp3}.wav")"
done

# Birds
for f in ~/Downloads/birds/*.mp3; do
    ffmpeg -i "$f" -ar 44100 -sample_fmt s16 -ac 1 \
        "assets/birds/$(basename "${f%.mp3}.wav")"
done
```

Adjust the source paths (`~/Downloads/animals/`) to wherever your MP3s are.

---

## 6. Trim long files (optional)

Animal sounds from the internet are sometimes longer recordings. You can
trim to the first few seconds so they feel snappy:

```bash
# Keep only the first 3 seconds
ffmpeg -i elephant.mp3 -ar 44100 -sample_fmt s16 -ac 1 -t 3 elephant.wav
```

---

## 7. Normalise volume (optional)

If some sounds are much louder or quieter than others, normalise them:

```bash
ffmpeg -i quiet_bird.mp3 -ar 44100 -sample_fmt s16 -ac 1 \
    -filter:a loudnorm quiet_bird.wav
```

`loudnorm` targets the EBU R128 broadcast standard — a reasonable default
for consistent playback volume across files.

---

## 8. Verify a converted file

Quick sanity check — should print duration, sample rate, and channel info:

```bash
ffprobe -v quiet -show_entries format=duration -of default=noprint_wrappers=1 cat.wav
ffprobe -v quiet -show_streams -select_streams a cat.wav | grep -E "sample_rate|channels|codec_name"
```

Expected output:
```
duration=1.234000
sample_rate=44100
channels=1
codec_name=pcm_s16le
```

---

## Quick reference

```bash
# Single file
ffmpeg -i input.mp3 -ar 44100 -sample_fmt s16 -ac 1 output.wav

# Batch (macOS/Linux, current directory)
for f in *.mp3; do ffmpeg -i "$f" -ar 44100 -sample_fmt s16 -ac 1 "${f%.mp3}.wav"; done

# With trim (keep first 3 seconds)
ffmpeg -i input.mp3 -ar 44100 -sample_fmt s16 -ac 1 -t 3 output.wav

# With volume normalisation
ffmpeg -i input.mp3 -ar 44100 -sample_fmt s16 -ac 1 -filter:a loudnorm output.wav
```
