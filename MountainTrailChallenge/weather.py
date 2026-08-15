"""Weather system for dynamic terrain modifiers."""

from __future__ import annotations

from dataclasses import dataclass
from random import Random

from constants import WEATHERS


@dataclass(slots=True)
class WeatherState:
    """Current weather conditions and movement modifier."""

    name: str = "Sunny"
    cost_modifier: float = 1.0
    visibility_modifier: float = 1.0
    event_bias: float = 0.0


class WeatherSystem:
    """Owns weather transitions and terrain adjustments."""

    def __init__(self, seed: int = 0) -> None:
        self.random = Random(seed)
        self.state = WeatherState()

    def maybe_change(self, frequency: float) -> bool:
        """Advance to a new weather state when the random check passes."""

        if self.random.random() > frequency:
            return False
        choice = self.random.choice(WEATHERS)
        self.state = self._make_state(choice)
        return True

    def _make_state(self, name: str) -> WeatherState:
        """Build a weather state from a name."""

        table = {
            "Sunny": WeatherState("Sunny", 1.0, 1.0, 0.0),
            "Rain": WeatherState("Rain", 1.1, 0.92, 0.12),
            "Snow": WeatherState("Snow", 1.2, 0.86, 0.18),
            "Fog": WeatherState("Fog", 1.05, 0.72, 0.1),
            "Storm": WeatherState("Storm", 1.28, 0.68, 0.22),
        }
        return table[name]
