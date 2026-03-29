import pytest
import pygame
from unittest.mock import MagicMock, patch

from main import InputHandler, MODE_KEY_MAP, QUIT_KEY, QUIT_MODS, DEBOUNCE_MS


@pytest.fixture
def handler():
    return InputHandler(
        mode_keys=MODE_KEY_MAP,
        quit_key=QUIT_KEY,
        quit_mods=QUIT_MODS,
        debounce_ms=DEBOUNCE_MS,
        esc_quits=False,
    )


@pytest.fixture
def handler_esc_quits():
    return InputHandler(
        mode_keys=MODE_KEY_MAP,
        quit_key=QUIT_KEY,
        quit_mods=QUIT_MODS,
        debounce_ms=DEBOUNCE_MS,
        esc_quits=True,
    )


def make_event(key: int) -> MagicMock:
    event = MagicMock(spec=pygame.event.Event)
    event.key = key
    return event


@pytest.mark.parametrize("key,mods,expected", [
    # Playable keys
    (pygame.K_a,      0,                                   "play"),
    (pygame.K_z,      0,                                   "play"),
    (pygame.K_SPACE,  0,                                   "play"),
    (pygame.K_RETURN, 0,                                   "play"),
    (pygame.K_UP,     0,                                   "play"),
    (pygame.K_4,      0,                                   "play"),
    # Mode switch keys
    (pygame.K_1,      0,                                   "mode_switch"),
    (pygame.K_2,      0,                                   "mode_switch"),
    (pygame.K_3,      0,                                   "mode_switch"),
    # Modifier-only keys
    (pygame.K_LSHIFT, 0,                                   "ignore"),
    (pygame.K_LCTRL,  0,                                   "ignore"),
    (pygame.K_LALT,   0,                                   "ignore"),
    # Esc with ESC_QUITS=False
    (pygame.K_ESCAPE, 0,                                   "ignore"),
    # Quit shortcut
    (pygame.K_q,      pygame.KMOD_CTRL | pygame.KMOD_ALT, "quit"),
])
def test_classify(handler, key, mods, expected):
    with patch("pygame.key.get_mods", return_value=mods):
        assert handler.classify(make_event(key)) == expected


def test_esc_quits_when_enabled(handler_esc_quits):
    with patch("pygame.key.get_mods", return_value=0):
        assert handler_esc_quits.classify(make_event(pygame.K_ESCAPE)) == "quit"


def test_quit_requires_all_modifiers(handler):
    # Ctrl alone should NOT quit
    with patch("pygame.key.get_mods", return_value=pygame.KMOD_CTRL):
        assert handler.classify(make_event(pygame.K_q)) != "quit"

    # Alt alone should NOT quit
    with patch("pygame.key.get_mods", return_value=pygame.KMOD_ALT):
        assert handler.classify(make_event(pygame.K_q)) != "quit"


def test_debounce_suppresses_within_window(handler, monkeypatch):
    tick = 0
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: tick)

    handler.record_play(pygame.K_a)
    assert handler.should_debounce(pygame.K_a) is True


def test_debounce_allows_after_window(handler, monkeypatch):
    tick = 0
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: tick)
    handler.record_play(pygame.K_a)

    tick = DEBOUNCE_MS + 1
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: tick)
    assert handler.should_debounce(pygame.K_a) is False


def test_debounce_does_not_reset_on_rejection(handler, monkeypatch):
    """A rejected press must not push the cooldown window forward."""
    tick = 0
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: tick)
    handler.record_play(pygame.K_a)

    # Still within window — rejected, timer should NOT update
    tick = DEBOUNCE_MS // 2
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: tick)
    assert handler.should_debounce(pygame.K_a) is True
    # (caller would not call record_play here because should_debounce returned True)

    # Advance past the original window — should now be allowed
    tick = DEBOUNCE_MS + 1
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: tick)
    assert handler.should_debounce(pygame.K_a) is False


def test_unknown_key_is_ignored(handler):
    """Keys not in PLAYABLE_KEYS and not mode/quit keys should be ignored."""
    with patch("pygame.key.get_mods", return_value=0):
        # K_F1 is not in any of our sets
        assert handler.classify(make_event(pygame.K_F1)) == "ignore"
