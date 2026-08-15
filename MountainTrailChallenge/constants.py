"""Core constants for Mountain Trail Challenge.

This module centralizes shared values used by rendering, simulation, and UI.
"""

from __future__ import annotations

from dataclasses import dataclass

SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
FPS = 60

MAP_WIDTH = 13
MAP_HEIGHT = 13
# Sized so the complete 13×13 board remains visible beside the HUD panels.
TILE_WIDTH = 60
TILE_HEIGHT = 30

PANEL_WIDTH = 300
MINIMAP_SIZE = 220
MARGIN = 16

WHITE = (245, 246, 250)
BLACK = (12, 14, 18)
DARK = (24, 28, 36)
MID = (40, 47, 58)
LIGHT = (78, 88, 108)
ACCENT = (80, 174, 255)
GREEN = (77, 200, 122)
RED = (232, 96, 96)
GOLD = (244, 208, 77)
BLUE = (73, 132, 255)
YELLOW = (240, 220, 90)
GRAY = (140, 145, 154)

PATH_PLAYER = (70, 150, 255)
PATH_AI = (240, 92, 92)
PATH_OPTIMAL = (84, 208, 118)
PATH_BLOCKED = (130, 135, 145)
PATH_DESTINATION = (255, 206, 74)
PATH_HOVER = (255, 234, 110)

SCREEN_CENTER = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)

ALGORITHMS = [
    "Breadth First Search",
    "Uniform Cost Search",
    "Greedy Best First Search",
    "A*",
]

DIFFICULTIES = ["Easy", "Medium", "Hard", "Expert"]
WEATHERS = ["Sunny", "Rain", "Snow", "Fog", "Storm"]
EVENTS = [
    "Landslide",
    "Bridge Collapse",
    "Heavy Rain",
    "Snowfall",
    "Fog",
    "Earthquake",
    "Fallen Trees",
]


@dataclass(frozen=True)
class PanelLayout:
    """Basic panel positioning information."""

    x: int
    y: int
    width: int
    height: int
