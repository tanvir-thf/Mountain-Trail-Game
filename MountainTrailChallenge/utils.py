"""Utility helpers for geometry, hashing, and rendering."""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil, floor
from pathlib import Path
from typing import Iterable

from constants import TILE_HEIGHT, TILE_WIDTH


@dataclass(slots=True)
class RectHitbox:
    """Lightweight hitbox helper used for UI layout."""

    x: int
    y: int
    width: int
    height: int

    def contains(self, px: float, py: float) -> bool:
        """Return True when the given point lies inside the hitbox."""

        return self.x <= px <= self.x + self.width and self.y <= py <= self.y + self.height



def clamp(value: float, minimum: float, maximum: float) -> float:
    """Clamp a value to a range."""

    return max(minimum, min(maximum, value))



def lerp(start: float, end: float, amount: float) -> float:
    """Linear interpolation."""

    return start + (end - start) * amount



def manhattan(ax: int, ay: int, bx: int, by: int) -> int:
    """Return the Manhattan distance between two grid points."""

    return abs(ax - bx) + abs(ay - by)



def euclidean(ax: float, ay: float, bx: float, by: float) -> float:
    """Return the Euclidean distance between two points."""

    return ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5



def iso_to_screen(grid_x: int, grid_y: int, origin_x: float, origin_y: float) -> tuple[float, float]:
    """Convert grid coordinates to isometric screen coordinates."""

    screen_x = (grid_x - grid_y) * (TILE_WIDTH / 2) + origin_x
    screen_y = (grid_x + grid_y) * (TILE_HEIGHT / 2) + origin_y
    return screen_x, screen_y



def screen_to_iso(screen_x: float, screen_y: float, origin_x: float, origin_y: float) -> tuple[int, int]:
    """Convert isometric screen coordinates to grid coordinates."""

    x = ((screen_x - origin_x) / (TILE_WIDTH / 2) + (screen_y - origin_y) / (TILE_HEIGHT / 2)) / 2
    y = ((screen_y - origin_y) / (TILE_HEIGHT / 2) - (screen_x - origin_x) / (TILE_WIDTH / 2)) / 2
    return int(round(x)), int(round(y))



def round_path_cost(cost: float) -> int:
    """Convert floating point path cost to a stable integer display value."""

    return int(round(cost))



def project_root() -> Path:
    """Return the project root directory."""

    return Path(__file__).resolve().parent



def save_directory() -> Path:
    """Return the save directory and ensure it exists."""

    directory = project_root() / "saves"
    directory.mkdir(exist_ok=True)
    return directory



def window_title(game_name: str, version: str) -> str:
    """Create the display title for the window."""

    return f"{game_name} v{version}"
