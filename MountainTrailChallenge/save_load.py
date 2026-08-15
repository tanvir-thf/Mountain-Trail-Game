"""JSON save and load support."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from json import dumps, loads
from pathlib import Path

from events import GameEvent
from graph import WeightedGraph
from player import PlayerState
from utils import save_directory
from weather import WeatherState


@dataclass(slots=True)
class SaveSnapshot:
    """Serializable state for a running match."""

    turn: int
    current_player: str
    weather: WeatherState
    active_event: GameEvent | None
    player: PlayerState
    ai: PlayerState
    blocked_edges: dict[str, bool]
    difficulty: str
    algorithm: str
    seed: int


def save_game(filename: str, snapshot: SaveSnapshot) -> Path:
    """Write a save file to disk."""

    path = save_directory() / filename
    payload = {
        "turn": snapshot.turn,
        "current_player": snapshot.current_player,
        "weather": asdict(snapshot.weather),
        "active_event": asdict(snapshot.active_event) if snapshot.active_event else None,
        "player": asdict(snapshot.player),
        "ai": asdict(snapshot.ai),
        "blocked_edges": snapshot.blocked_edges,
        "difficulty": snapshot.difficulty,
        "algorithm": snapshot.algorithm,
        "seed": snapshot.seed,
    }
    path.write_text(dumps(payload, indent=2), encoding="utf-8")
    return path


def load_game(path: str | Path) -> dict:
    """Load a save file from disk."""

    return loads(Path(path).read_text(encoding="utf-8"))
