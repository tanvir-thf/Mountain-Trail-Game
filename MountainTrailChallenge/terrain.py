"""Terrain definitions and movement costs."""

from __future__ import annotations

from dataclasses import dataclass

from constants import BLUE, GOLD, GRAY, GREEN, LIGHT, MID, PATH_AI, PATH_BLOCKED


@dataclass(frozen=True, slots=True)
class TerrainInfo:
    """Metadata describing a terrain type."""

    name: str
    cost: int | None
    color: tuple[int, int, int]
    walkable: bool = True


TERRAIN_CATALOG: dict[str, TerrainInfo] = {
    "Paved Road": TerrainInfo("Paved Road", 1, (174, 176, 181)),
    "Dirt Road": TerrainInfo("Dirt Road", 2, (176, 145, 94)),
    "Bridge": TerrainInfo("Bridge", 2, (161, 104, 62)),
    "Grass": TerrainInfo("Grass", 3, (84, 156, 79)),
    "Forest": TerrainInfo("Forest", 3, (52, 108, 63)),
    "Rock": TerrainInfo("Rock", 4, (123, 128, 140)),
    "Snow": TerrainInfo("Snow", 4, (236, 241, 247)),
    "Steep Hill": TerrainInfo("Steep Hill", 5, (147, 101, 76)),
    "High Hill": TerrainInfo("High Hill", None, (95, 76, 62), walkable=False),
    "Mud": TerrainInfo("Mud", 6, (102, 72, 49)),
    "River": TerrainInfo("River", None, (60, 116, 214), walkable=False),
}

TERRAIN_ORDER = [
    "Paved Road",
    "Dirt Road",
    "Grass",
    "Forest",
    "Bridge",
    "Rock",
    "Snow",
    "Steep Hill",
    "High Hill",
    "Mud",
    "River",
]

TERRAIN_WEIGHTS = {
    "Paved Road": 2,
    "Dirt Road": 3,
    "Bridge": 2,
    "Grass": 4,
    "Forest": 4,
    "Rock": 2,
    "Snow": 2,
    "Steep Hill": 2,
    "High Hill": 1,
    "Mud": 2,
    "River": 1,
}

WALKABLE_TERRAINS = {name for name, info in TERRAIN_CATALOG.items() if info.walkable}

TERRAIN_TO_PATH_COLOR = {
    "player": BLUE,
    "ai": PATH_AI,
    "optimal": GREEN,
    "blocked": PATH_BLOCKED,
    "destination": GOLD,
    "hover": (255, 236, 126),
    "node": LIGHT,
    "panel": MID,
}


def terrain_cost(name: str) -> int:
    """Return the movement cost for a terrain name."""

    info = TERRAIN_CATALOG[name]
    if info.cost is None:
        raise ValueError(f"Terrain {name} is blocked")
    return info.cost
