"""Main menu and pause menu state helpers."""

from __future__ import annotations

from dataclasses import dataclass, field

import pygame

from constants import ALGORITHMS, DIFFICULTIES, SCREEN_WIDTH
from ui import Button, UIManager


@dataclass(slots=True)
class MenuState:
    """Menu selections used to configure a new game."""

    algorithm_index: int = 3
    difficulty_index: int = 1
    show_optimal_path: bool = True
    show_terrain_costs: bool = True
    show_node_labels: bool = True

    @property
    def algorithm(self) -> str:
        """Return the selected algorithm."""

        return ALGORITHMS[self.algorithm_index]

    @property
    def difficulty(self) -> str:
        """Return the selected difficulty."""

        return DIFFICULTIES[self.difficulty_index]


class MenuController:
    """Builds the interactive button layout for menus."""

    def __init__(self, ui: UIManager) -> None:
        self.ui = ui

    def build_main_menu(self, state: MenuState) -> list[Button]:
        """Return the menu buttons for the landing screen."""

        return [
            Button("Start Game", pygame.Rect(92, 224, 420, 52), "start", True),
            Button(f"Algorithm: {state.algorithm}", pygame.Rect(92, 290, 420, 50), "cycle_algorithm"),
            Button(f"Difficulty: {state.difficulty}", pygame.Rect(92, 354, 420, 50), "cycle_difficulty"),
            Button("Settings", pygame.Rect(92, 418, 420, 50), "settings"),
            Button("Exit", pygame.Rect(92, 482, 420, 50), "exit"),
        ]

    def build_settings_menu(self, state: MenuState) -> list[Button]:
        """Return settings buttons for the main-menu settings screen."""

        return [
            Button(f"Show Optimal Path: {'On' if state.show_optimal_path else 'Off'}", pygame.Rect(92, 236, 420, 48), "toggle_optimal_path", True),
            Button(f"Show Terrain Costs: {'On' if state.show_terrain_costs else 'Off'}", pygame.Rect(92, 296, 420, 48), "toggle_terrain_costs"),
            Button(f"Show Node Labels: {'On' if state.show_node_labels else 'Off'}", pygame.Rect(92, 356, 420, 48), "toggle_node_labels"),
            Button("Back", pygame.Rect(92, 416, 420, 48), "back_to_main"),
        ]

    def build_pause_menu(self) -> list[Button]:
        """Return the pause overlay buttons."""

        button_width = 280
        button_x = (SCREEN_WIDTH - button_width) // 2
        return [
            Button("Resume", pygame.Rect(button_x, 290, button_width, 50), "resume", True),
            Button("Restart", pygame.Rect(button_x, 352, button_width, 50), "restart"),
            Button("Settings", pygame.Rect(button_x, 414, button_width, 50), "settings"),
            Button("Return to Main Menu", pygame.Rect(button_x, 476, button_width, 50), "menu"),
            Button("Quit", pygame.Rect(button_x, 538, button_width, 50), "quit"),
        ]
