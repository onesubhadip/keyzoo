#!/usr/bin/env python3
"""
convert_sounds.py — convert MP3s to WAV for use in soundgame.

Usage:
    python3 tools/convert_sounds.py <input_folder> <output_folder> [options]

Examples:
    # Basic conversion
    python3 tools/convert_sounds.py ~/Downloads/animals assets/animals

    # Trim to 3 seconds and normalise volume
    python3 tools/convert_sounds.py ~/Downloads/birds assets/birds --trim 3 --normalize

    # Dry run — see what would happen without doing anything
    python3 tools/convert_sounds.py ~/Downloads/animals assets/animals --dry-run
"""

import argparse
import subprocess
import sys
from pathlib import Path
from typing import Optional

# ============================================================
# DEFAULTS (edit here or override with CLI flags)
# ============================================================

DEFAULT_SAMPLE_RATE = 44100   # Hz — must match MIXER_FREQUENCY in main.py
DEFAULT_BIT_DEPTH = "s16"     # 16-bit signed — matches MIXER_SIZE = -16
DEFAULT_CHANNELS = 1          # mono — fine for short clips, smaller files
DEFAULT_TRIM_SECONDS = None   # None = no trim; set e.g. 4 to keep first 4s
DEFAULT_NORMALIZE = False     # True = apply EBU R128 loudness normalisation

SUPPORTED_INPUT_EXTENSIONS = (".mp3", ".ogg", ".m4a", ".flac", ".aac", ".wav")


# ============================================================
# CONVERSION
# ============================================================

def build_ffmpeg_command(
    input_path: Path,
    output_path: Path,
    sample_rate: int,
    bit_depth: str,
    channels: int,
    trim_seconds: Optional[float],
    normalize: bool,
) -> list[str]:
    cmd = [
        "ffmpeg",
        "-y",                          # overwrite output without asking
        "-i", str(input_path),
        "-ar", str(sample_rate),
        "-sample_fmt", bit_depth,
        "-ac", str(channels),
    ]

    if trim_seconds is not None:
        cmd += ["-t", str(trim_seconds)]

    if normalize:
        cmd += ["-filter:a", "loudnorm"]

    cmd += [str(output_path)]
    return cmd


def convert_file(
    input_path: Path,
    output_path: Path,
    sample_rate: int,
    bit_depth: str,
    channels: int,
    trim_seconds: Optional[float],
    normalize: bool,
    dry_run: bool,
) -> bool:
    """
    Convert a single file. Returns True on success, False on failure.
    """
    cmd = build_ffmpeg_command(
        input_path, output_path, sample_rate, bit_depth, channels,
        trim_seconds, normalize,
    )

    print(f"  {input_path.name}  →  {output_path.name}")

    if dry_run:
        print(f"    [dry-run] would run: {' '.join(cmd)}")
        return True

    result = subprocess.run(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )

    if result.returncode != 0:
        print(f"    ERROR: ffmpeg exited {result.returncode}")
        # Print last few lines of stderr so the user knows what went wrong
        error_lines = [l for l in result.stderr.splitlines() if l.strip()]
        for line in error_lines[-3:]:
            print(f"    {line}")
        return False

    return True


def convert_folder(
    input_dir: Path,
    output_dir: Path,
    sample_rate: int,
    bit_depth: str,
    channels: int,
    trim_seconds: Optional[float],
    normalize: bool,
    dry_run: bool,
) -> tuple[int, int]:
    """
    Convert all supported audio files in input_dir to output_dir.
    Returns (success_count, failure_count).
    """
    candidates = sorted(
        f for f in input_dir.iterdir()
        if f.is_file() and f.suffix.lower() in SUPPORTED_INPUT_EXTENSIONS
    )

    if not candidates:
        print(f"No supported audio files found in: {input_dir}")
        print(f"Supported formats: {', '.join(SUPPORTED_INPUT_EXTENSIONS)}")
        return 0, 0

    if not dry_run:
        output_dir.mkdir(parents=True, exist_ok=True)

    ok = 0
    fail = 0

    for input_path in candidates:
        output_path = output_dir / (input_path.stem + ".wav")
        success = convert_file(
            input_path, output_path,
            sample_rate, bit_depth, channels,
            trim_seconds, normalize, dry_run,
        )
        if success:
            ok += 1
        else:
            fail += 1

    return ok, fail


# ============================================================
# CLI
# ============================================================

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert MP3/audio files to WAV for soundgame.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("input",  type=Path, help="Folder containing input audio files")
    parser.add_argument("output", type=Path, help="Folder to write WAV files into")

    parser.add_argument(
        "--trim", type=float, default=DEFAULT_TRIM_SECONDS, metavar="SECONDS",
        help="Trim output to this many seconds (e.g. --trim 3). Default: no trim.",
    )
    parser.add_argument(
        "--normalize", action="store_true", default=DEFAULT_NORMALIZE,
        help="Normalise volume using EBU R128 loudnorm filter.",
    )
    parser.add_argument(
        "--sample-rate", type=int, default=DEFAULT_SAMPLE_RATE, metavar="HZ",
        help=f"Output sample rate in Hz (default: {DEFAULT_SAMPLE_RATE}).",
    )
    parser.add_argument(
        "--channels", type=int, default=DEFAULT_CHANNELS, choices=[1, 2],
        help="1 = mono, 2 = stereo (default: 1).",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Print what would be done without actually converting anything.",
    )
    return parser.parse_args()


def check_ffmpeg() -> None:
    result = subprocess.run(
        ["ffmpeg", "-version"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if result.returncode != 0:
        print("ERROR: ffmpeg not found. Install it with:  brew install ffmpeg")
        sys.exit(1)


def main() -> None:
    args = parse_args()

    check_ffmpeg()

    if not args.input.is_dir():
        print(f"ERROR: input folder does not exist: {args.input}")
        sys.exit(1)

    # Summarise what we're about to do
    print()
    print(f"Input  : {args.input.resolve()}")
    print(f"Output : {args.output.resolve()}")
    print(f"Format : {args.sample_rate} Hz, {DEFAULT_BIT_DEPTH}, "
          f"{'mono' if args.channels == 1 else 'stereo'}")
    if args.trim:
        print(f"Trim   : {args.trim}s")
    if args.normalize:
        print(f"Normalize: yes (EBU R128 loudnorm)")
    if args.dry_run:
        print("Mode   : DRY RUN — no files will be written")
    print()

    ok, fail = convert_folder(
        input_dir=args.input,
        output_dir=args.output,
        sample_rate=args.sample_rate,
        bit_depth=DEFAULT_BIT_DEPTH,
        channels=args.channels,
        trim_seconds=args.trim,
        normalize=args.normalize,
        dry_run=args.dry_run,
    )

    print()
    print(f"Done — {ok} converted, {fail} failed.")
    if fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
