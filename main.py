"""
soundgame — audio-first keyboard toy for toddlers.

The Pygame window is intentionally black and empty. It exists only so the OS
gives us a reliable keyboard event stream. All feedback to the child is audio.
"""

import os
import random
import sys
from pathlib import Path

import pygame

# ============================================================
# CONFIGURATION — edit this section to customise behaviour
# ============================================================

# Display
FULLSCREEN = False        # False = windowed (handy during development)
WINDOW_WIDTH = 800       # only used when FULLSCREEN = False
WINDOW_HEIGHT = 600

# Show a small text overlay with the current mode and last key pressed.
# Useful during development; leave False for actual child use.
DEV_TEXT = True

# Audio mixer settings. A small buffer reduces the delay between a key press
# and the sound playing — important for a responsive toy.
MIXER_FREQUENCY = 44100  # Hz
MIXER_SIZE = -16         # signed 16-bit samples
MIXER_CHANNELS = 2       # stereo
MIXER_BUFFER = 512       # frames per buffer; lower = less latency

# Minimum milliseconds between sound triggers for the same key.
# Prevents a flood of sounds when a key is held down.
DEBOUNCE_MS = 300

# When False (default), a new key press stops the currently playing sound
# before starting the next one — only one content sound at a time.
# Set True to allow sounds to overlap freely (original behaviour).
OVERLAP_SOUNDS = False

# The mode that is active when the app starts.
DEFAULT_MODE = "animals"

# Keys that switch modes. Values must match keys in MODE_DIRS or be "random".
# pygame key constants are resolved after pygame.init(), so we define them
# lazily — see Game.__init__() for the actual dict construction.
MODE_KEY_MAP = {
    pygame.K_1: "animals",
    pygame.K_2: "birds",
    pygame.K_3: "random",
}

# Quit shortcut. Default: Ctrl+Alt+Q.
QUIT_KEY = pygame.K_q
QUIT_MODS = pygame.KMOD_CTRL | pygame.KMOD_ALT

# Allow Esc to quit. Keep False for child use so the toy cannot be
# accidentally closed. Set True during development.
ESC_QUITS = False

# Asset directories, all relative to the directory containing main.py.
ASSET_DIR = "assets"
MODE_DIRS = {
    "animals": "animals",
    "birds":   "birds",
}
UI_DIR = "ui"

# Basenames (no extension) of optional UI audio cues in assets/ui/.
# The loader probes for .wav then .ogg; missing cues are silently skipped.
UI_CUES = {
    "startup": "startup",
    "animals": "animals",
    "birds":   "birds",
    "random":  "random",
    "error":   "error",
}

# Keys that trigger sounds ("play" action). Numbers 1/2/3 are intentionally
# absent — they are reserved for mode switching.
PLAYABLE_KEYS: frozenset[int] = frozenset(
    list(range(pygame.K_a, pygame.K_z + 1))  # a–z
    + [pygame.K_4, pygame.K_5, pygame.K_6,
       pygame.K_7, pygame.K_8, pygame.K_9, pygame.K_0]
    + [pygame.K_SPACE, pygame.K_RETURN,
       pygame.K_UP, pygame.K_DOWN,
       pygame.K_LEFT, pygame.K_RIGHT]
)

# Keys that are modifier-only and should never trigger sounds.
MODIFIER_KEYS: frozenset[int] = frozenset([
    pygame.K_LSHIFT, pygame.K_RSHIFT,
    pygame.K_LCTRL,  pygame.K_RCTRL,
    pygame.K_LALT,   pygame.K_RALT,
    pygame.K_LMETA,  pygame.K_RMETA,
])

# ============================================================
# EXCEPTIONS
# ============================================================

class SoundGameError(Exception):
    """Base class for all application-level errors."""


class AssetLoadError(SoundGameError):
    """A sound file could not be loaded."""
    def __init__(self, path: str, reason: str) -> None:
        super().__init__(f"Failed to load asset '{path}': {reason}")
        self.path = path


class MixerInitError(SoundGameError):
    """pygame.mixer could not be initialised."""


# ============================================================
# SOUND BANK — loads and plays all audio
# ============================================================

class SoundBank:
    """
    Loads every sound file at startup and keeps them in memory.

    Calling .play() on a pre-loaded pygame.mixer.Sound is near-instant.
    Loading on demand during the main loop would cause noticeable delay.
    """

    def __init__(
        self,
        asset_dir: Path,
        mode_dirs: dict[str, str],
        ui_dir: str,
        overlap: bool = False,
    ) -> None:
        # sounds["animals"] = [Sound, Sound, ...]
        self.sounds: dict[str, list[pygame.mixer.Sound]] = {}
        for mode, subdir in mode_dirs.items():
            path = asset_dir / subdir
            loaded = self._load_dir(path)
            self.sounds[mode] = loaded
            print(f"[SoundBank] mode '{mode}': {len(loaded)} sound(s) loaded from {path}")

        # UI cues are optional; missing ones are stored as None
        self.ui: dict[str, pygame.mixer.Sound | None] = {}
        self._load_ui_cues(asset_dir / ui_dir)

        # Dedicated channel for content sounds.
        # When overlap=False, channel.play() stops any current sound automatically
        # so only one content sound plays at a time.
        self._channel: Optional[pygame.mixer.Channel] = (
            None if overlap else pygame.mixer.Channel(0)
        )

    def _load_dir(self, path: Path) -> list[pygame.mixer.Sound]:
        """Load all .wav/.ogg/.mp3 files from a directory. Skips missing or corrupt files."""
        if not path.is_dir():
            print(f"[SoundBank] WARNING: directory not found: {path}")
            return []

        sounds: list[pygame.mixer.Sound] = []
        for filepath in sorted(path.iterdir()):
            if filepath.suffix.lower() not in (".wav", ".ogg", ".mp3"):
                continue
            try:
                sound = pygame.mixer.Sound(str(filepath))
                sounds.append(sound)
            except Exception as exc:
                # Wrap in our own type so callers can distinguish asset failures
                # from unexpected bugs, then log and continue.
                err = AssetLoadError(str(filepath), str(exc))
                print(f"[SoundBank] WARNING: {err}")
        return sounds

    def _load_ui_cues(self, ui_path: Path) -> None:
        """Load optional UI cue files. Probes .wav then .ogg for each cue name."""
        for cue_key, basename in UI_CUES.items():
            sound = None
            for ext in (".wav", ".ogg"):
                candidate = ui_path / f"{basename}{ext}"
                if candidate.is_file():
                    try:
                        sound = pygame.mixer.Sound(str(candidate))
                        break
                    except Exception as exc:
                        err = AssetLoadError(str(candidate), str(exc))
                        print(f"[SoundBank] WARNING: {err}")
            self.ui[cue_key] = sound
            if sound:
                print(f"[SoundBank] UI cue '{cue_key}': loaded")
            else:
                print(f"[SoundBank] UI cue '{cue_key}': not found (silent)")

    def play_random(self, mode: str) -> bool:
        """
        Play a random sound for the given mode.

        For the "random" meta-mode, picks from the combined pool of all
        content modes. Returns True if a sound was played, False otherwise.
        """
        if mode == "random":
            # Flatten all content mode pools into one list at call time.
            # This means any new mode added to MODE_DIRS appears here automatically.
            pool: list[pygame.mixer.Sound] = [
                s for sounds in self.sounds.values() for s in sounds
            ]
        else:
            pool = self.sounds.get(mode, [])

        if not pool:
            print(f"[SoundBank] WARNING: no sounds available for mode '{mode}'")
            self.play_ui("error")
            return False

        sound = random.choice(pool)
        if self._channel is not None:
            # Stops the current sound and immediately starts the new one.
            self._channel.play(sound)
        else:
            sound.play()
        return True

    def play_ui(self, cue: str) -> None:
        """Play a UI cue sound if it was loaded. Silently skips missing cues."""
        sound = self.ui.get(cue)
        if sound is not None:
            sound.play()


# ============================================================
# MODE MANAGER — tracks the active mode
# ============================================================

class ModeManager:
    """
    Tracks the current mode and handles transitions.

    Valid content modes are the keys of MODE_DIRS. "random" is also valid
    as a meta-mode even though it has no directory.
    """

    VALID_MODES: frozenset[str] = frozenset(list(MODE_DIRS.keys()) + ["random"])

    def __init__(self, default_mode: str, sound_bank: SoundBank) -> None:
        self.current: str = default_mode
        self._sound_bank = sound_bank

    def switch(self, new_mode: str) -> None:
        """Switch to a new mode and play its UI cue. No-ops if already in that mode."""
        if new_mode not in self.VALID_MODES:
            print(f"[ModeManager] WARNING: unknown mode '{new_mode}', ignoring")
            return
        if new_mode == self.current:
            return
        print(f"[ModeManager] switching {self.current} → {new_mode}")
        self.current = new_mode
        self._sound_bank.play_ui(new_mode)

    def get_current(self) -> str:
        return self.current


# ============================================================
# INPUT HANDLER — classifies key events, enforces debounce
# ============================================================

class InputHandler:
    """
    Classifies every KEYDOWN event into one of four actions:
      "play"        — trigger a sound in the current mode
      "mode_switch" — switch to a different mode
      "quit"        — exit the application
      "ignore"      — do nothing

    Also enforces a per-key debounce so holding a key down doesn't
    flood the mixer with sounds.
    """

    def __init__(
        self,
        mode_keys: dict[int, str],
        quit_key: int,
        quit_mods: int,
        debounce_ms: int,
        esc_quits: bool,
    ) -> None:
        self._mode_keys = mode_keys
        self._quit_key = quit_key
        self._quit_mods = quit_mods
        self._debounce_ms = debounce_ms
        self._esc_quits = esc_quits
        # Maps pygame key constant → timestamp (ms) of last accepted play event
        self._last_played: dict[int, int] = {}

    def classify(self, event: pygame.event.Event) -> str:
        """Return the action string for a KEYDOWN event."""
        mods = pygame.key.get_mods()

        # Quit shortcut is highest priority
        if event.key == self._quit_key and (mods & self._quit_mods) == self._quit_mods:
            return "quit"

        if self._esc_quits and event.key == pygame.K_ESCAPE:
            return "quit"

        if event.key in self._mode_keys:
            return "mode_switch"

        if event.key in MODIFIER_KEYS:
            return "ignore"

        if event.key in PLAYABLE_KEYS:
            return "play"

        return "ignore"

    def should_debounce(self, key: int) -> bool:
        """
        Return True if the key was played too recently and should be suppressed.

        Importantly, a rejected press does NOT reset the timer — the next valid
        press must still be DEBOUNCE_MS after the last *accepted* press.
        """
        elapsed = pygame.time.get_ticks() - self._last_played.get(key, 0)
        return elapsed < self._debounce_ms

    def record_play(self, key: int) -> None:
        """Record that a sound was played for this key right now."""
        self._last_played[key] = pygame.time.get_ticks()


# ============================================================
# GAME — owns the Pygame lifecycle
# ============================================================

class Game:
    """
    Initialises Pygame, wires together SoundBank / ModeManager / InputHandler,
    and runs the main event loop.

    The window is deliberately black with no content. It exists only so
    Pygame can receive keyboard events from the OS.
    """

    def __init__(self) -> None:
        # pre_init must be called before pygame.init() so the mixer uses
        # our preferred settings (especially the small buffer for low latency).
        pygame.mixer.pre_init(MIXER_FREQUENCY, MIXER_SIZE, MIXER_CHANNELS, MIXER_BUFFER)
        pygame.init()

        # Initialise the mixer separately so we can catch failure gracefully.
        try:
            pygame.mixer.init()
            print("[Game] mixer initialised")
        except pygame.error as exc:
            raise MixerInitError(f"pygame.mixer.init() failed: {exc}") from exc

        # Set up the display. The window is just an event sink.
        flags = pygame.FULLSCREEN if FULLSCREEN else 0
        size = (0, 0) if FULLSCREEN else (WINDOW_WIDTH, WINDOW_HEIGHT)
        self._screen = pygame.display.set_mode(size, flags)
        pygame.display.set_caption("soundgame")
        pygame.mouse.set_visible(False)

        # Asset root is the directory that contains this script.
        asset_root = Path(__file__).parent / ASSET_DIR

        self._sound_bank = SoundBank(asset_root, MODE_DIRS, UI_DIR, overlap=OVERLAP_SOUNDS)
        self._mode_manager = ModeManager(DEFAULT_MODE, self._sound_bank)
        self._input_handler = InputHandler(
            mode_keys=MODE_KEY_MAP,
            quit_key=QUIT_KEY,
            quit_mods=QUIT_MODS,
            debounce_ms=DEBOUNCE_MS,
            esc_quits=ESC_QUITS,
        )

        self._clock = pygame.time.Clock()
        self._running = False

        # Only used when DEV_TEXT is True
        self._dev_font: pygame.font.Font | None = None
        self._last_key_name: str = ""
        if DEV_TEXT:
            pygame.font.init()
            self._dev_font = pygame.font.SysFont("monospace", 28)

    def run(self) -> None:
        """Start the main loop. Returns when the user quits."""
        self._sound_bank.play_ui("startup")
        self._running = True
        print(f"[Game] running — mode: {self._mode_manager.get_current()}")

        while self._running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self._running = False
                elif event.type == pygame.KEYDOWN:
                    self._handle_keydown(event)

            self._render()
            self._clock.tick(60)

    def _handle_keydown(self, event: pygame.event.Event) -> None:
        action = self._input_handler.classify(event)

        if action == "quit":
            print("[Game] quit triggered")
            self._running = False

        elif action == "mode_switch":
            new_mode = MODE_KEY_MAP[event.key]
            self._mode_manager.switch(new_mode)
            if DEV_TEXT:
                self._last_key_name = f"MODE → {new_mode}"

        elif action == "play":
            if not self._input_handler.should_debounce(event.key):
                self._sound_bank.play_random(self._mode_manager.get_current())
                self._input_handler.record_play(event.key)
                if DEV_TEXT:
                    self._last_key_name = pygame.key.name(event.key)

        # "ignore" — do nothing

    def _render(self) -> None:
        self._screen.fill((0, 0, 0))

        if DEV_TEXT and self._dev_font:
            mode_surf = self._dev_font.render(
                f"mode: {self._mode_manager.get_current()}", True, (80, 80, 80)
            )
            key_surf = self._dev_font.render(
                f"key: {self._last_key_name}", True, (80, 80, 80)
            )
            self._screen.blit(mode_surf, (20, 20))
            self._screen.blit(key_surf, (20, 60))

        pygame.display.flip()

    def teardown(self) -> None:
        """Clean up Pygame resources."""
        pygame.mixer.quit()
        pygame.quit()


# ============================================================
# ENTRY POINT
# ============================================================

def main() -> None:
    game = Game()
    try:
        game.run()
    except MixerInitError as exc:
        # Mixer failure is recoverable in the sense that we can still show
        # the window, but there's no point running a sound toy without audio.
        print(f"[main] FATAL: {exc}")
        sys.exit(1)
    finally:
        game.teardown()


if __name__ == "__main__":
    main()
