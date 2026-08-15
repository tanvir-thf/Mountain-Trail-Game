"""Game configuration and difficulty tuning."""

from __future__ import annotations

from dataclasses import dataclass, field

from constants import FPS, MAP_HEIGHT, MAP_WIDTH, SCREEN_HEIGHT, SCREEN_WIDTH


@dataclass(slots=True)
class DifficultyProfile:
    """Difficulty-dependent simulation parameters."""

    name: str
    map_width: int
    map_height: int
    obstacle_density: float
    weather_frequency: float
    event_frequency: float
    ai_depth: int
    map_seed_bias: int = 0


DIFFICULTY_PRESETS: dict[str, DifficultyProfile] = {
    "Easy": DifficultyProfile("Easy", 11, 11, 0.05, 0.06, 0.05, 1),
    "Medium": DifficultyProfile("Medium", 13, 13, 0.08, 0.08, 0.08, 2),
    "Hard": DifficultyProfile("Hard", 15, 15, 0.11, 0.11, 0.11, 3),
    "Expert": DifficultyProfile("Expert", 17, 17, 0.14, 0.14, 0.15, 4),
}


@dataclass(slots=True)
class GameConfig:
    """Global runtime configuration for the game."""

    screen_width: int = SCREEN_WIDTH
    screen_height: int = SCREEN_HEIGHT
    fps: int = FPS
    map_width: int = MAP_WIDTH
    map_height: int = MAP_HEIGHT
    seed: int = 42
    difficulty: str = "Medium"
    algorithm: str = "A*"
    show_debug: bool = False
    fullscreen: bool = False
    max_event_turns: int = 999
    title: str = "Mountain Trail Challenge"
    version: str = "1.0"
    extra: dict[str, str] = field(default_factory=dict)

    def difficulty_profile(self) -> DifficultyProfile:
        """Return the active difficulty profile."""

        return DIFFICULTY_PRESETS[self.difficulty]
