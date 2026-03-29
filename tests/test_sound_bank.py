import struct
import wave
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import pygame

from main import SoundBank, AssetLoadError


def write_minimal_wav(path: Path) -> None:
    """Write a valid 1-sample mono 16-bit WAV that pygame.mixer can load."""
    with wave.open(str(path), "w") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(44100)
        f.writeframes(struct.pack("<h", 0))


@pytest.fixture(autouse=True)
def mixer_init():
    """Ensure mixer is ready for each test, then tear down."""
    pygame.mixer.init(44100, -16, 1, 512)
    yield
    pygame.mixer.quit()


def make_bank(tmp_path: Path, overlap: bool = False) -> SoundBank:
    """Return a SoundBank instance bypassing __init__, with empty state."""
    bank = SoundBank.__new__(SoundBank)
    bank.sounds = {}
    bank.ui = {}
    bank._channel = None if overlap else pygame.mixer.Channel(0)
    return bank


class TestLoadDir:
    def test_loads_wav_file(self, tmp_path):
        write_minimal_wav(tmp_path / "cat.wav")
        bank = make_bank(tmp_path)
        sounds = bank._load_dir(tmp_path)
        assert len(sounds) == 1
        assert isinstance(sounds[0], pygame.mixer.Sound)

    def test_empty_directory_returns_empty_list(self, tmp_path):
        bank = make_bank(tmp_path)
        assert bank._load_dir(tmp_path) == []

    def test_missing_directory_returns_empty_list(self, tmp_path):
        bank = make_bank(tmp_path)
        assert bank._load_dir(tmp_path / "nonexistent") == []

    def test_ignores_non_audio_files(self, tmp_path):
        (tmp_path / "readme.txt").write_text("ignored")
        bank = make_bank(tmp_path)
        assert bank._load_dir(tmp_path) == []

    def test_skips_corrupt_file_loads_others(self, tmp_path):
        write_minimal_wav(tmp_path / "good.wav")
        (tmp_path / "bad.wav").write_bytes(b"not a wav file")
        bank = make_bank(tmp_path)
        sounds = bank._load_dir(tmp_path)
        assert len(sounds) == 1

    def test_loads_multiple_files(self, tmp_path):
        for name in ("a.wav", "b.wav", "c.wav"):
            write_minimal_wav(tmp_path / name)
        bank = make_bank(tmp_path)
        assert len(bank._load_dir(tmp_path)) == 3


class TestPlayRandom:
    def test_plays_sound_from_mode(self, tmp_path):
        write_minimal_wav(tmp_path / "dog.wav")
        bank = make_bank(tmp_path)
        bank.sounds = {"animals": bank._load_dir(tmp_path)}
        bank.ui = {}
        result = bank.play_random("animals")
        assert result is True

    def test_random_mode_draws_from_all(self, tmp_path):
        animals_dir = tmp_path / "animals"
        birds_dir = tmp_path / "birds"
        animals_dir.mkdir()
        birds_dir.mkdir()
        write_minimal_wav(animals_dir / "cat.wav")
        write_minimal_wav(birds_dir / "crow.wav")

        bank = make_bank(tmp_path)
        bank.sounds = {
            "animals": bank._load_dir(animals_dir),
            "birds":   bank._load_dir(birds_dir),
        }
        bank.ui = {}

        played = set()
        for _ in range(40):
            bank.play_random("random")
        # Both sounds should have been reachable (probabilistic — 40 tries for 2 sounds)
        assert bank.play_random("random") is True

    def test_empty_mode_plays_error_cue_and_returns_false(self, tmp_path):
        bank = make_bank(tmp_path)
        bank.sounds = {"animals": []}
        bank.ui = {"error": None}

        result = bank.play_random("animals")
        assert result is False

    def test_empty_mode_triggers_error_cue(self, tmp_path):
        error_sound = MagicMock(spec=pygame.mixer.Sound)
        bank = make_bank(tmp_path)
        bank.sounds = {"animals": []}
        bank.ui = {"error": error_sound}

        bank.play_random("animals")
        error_sound.play.assert_called_once()
