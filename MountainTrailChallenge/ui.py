"""UI drawing helpers for the menu, HUD, and panels."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Iterable

import pygame

from constants import (
    ACCENT,
    BLACK,
    BLUE,
    DARK,
    GOLD,
    GRAY,
    GREEN,
    LIGHT,
    MID,
    PANEL_WIDTH,
    PATH_AI,
    PATH_BLOCKED,
    PATH_DESTINATION,
    PATH_HOVER,
    PATH_OPTIMAL,
    PATH_PLAYER,
    RED,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    WHITE,
)
from utils import RectHitbox


@dataclass(slots=True)
class Button:
    """Clickable text button."""

    text: str
    rect: pygame.Rect
    action: str
    active: bool = False

    def draw(self, surface: pygame.Surface, font: pygame.font.Font, hovered: bool) -> None:
        """Render the button."""

        color = ACCENT if self.active else (LIGHT if hovered else MID)
        pygame.draw.rect(surface, color, self.rect, border_radius=10)
        pygame.draw.rect(surface, WHITE, self.rect, width=2, border_radius=10)
        label = font.render(self.text, True, BLACK if hovered or self.active else WHITE)
        label_rect = label.get_rect(center=self.rect.center)
        surface.blit(label, label_rect)


class UIManager:
    """Draws the game's HUD, menus, and overlays."""

    def __init__(self) -> None:
        self.font_small = pygame.font.SysFont("georgia", 18)
        self.font_body = pygame.font.SysFont("georgia", 22)
        self.font_title = pygame.font.SysFont("georgia", 42, bold=True)
        self.font_huge = pygame.font.SysFont("georgia", 56, bold=True)

    def panel(self, surface: pygame.Surface, rect: pygame.Rect, title: str) -> None:
        """Draw a panel container."""

        pygame.draw.rect(surface, DARK, rect, border_radius=16)
        pygame.draw.rect(surface, LIGHT, rect, width=2, border_radius=16)
        header = self.font_body.render(title, True, WHITE)
        surface.blit(header, (rect.x + 14, rect.y + 12))

    def draw_text_block(self, surface: pygame.Surface, x: int, y: int, lines: Iterable[str], color: tuple[int, int, int] = WHITE, gap: int = 22) -> None:
        """Draw stacked text lines."""

        current_y = y
        for line in lines:
            text = self.font_small.render(line, True, color)
            surface.blit(text, (x, current_y))
            current_y += gap

    def draw_button_list(self, surface: pygame.Surface, buttons: list[Button], hover_pos: tuple[int, int]) -> None:
        """Draw a column of buttons."""

        for button in buttons:
            button.draw(surface, self.font_body, button.rect.collidepoint(hover_pos))

    def draw_gradient_background(self, surface: pygame.Surface) -> None:
        """Draw an alpine menu backdrop inspired by the supplied hill photo."""

        width, height = surface.get_size()
        for y in range(height):
            ratio = y / max(1, height - 1)
            color = (
                int(80 - 38 * ratio),
                int(174 - 76 * ratio),
                int(235 - 86 * ratio),
            )
            pygame.draw.line(surface, color, (0, y), (width, y))

        # Distant, snow-covered alpine ridge.
        horizon = int(height * 0.54)
        distant = [
            (0, horizon + 58), (int(width * 0.08), horizon + 22),
            (int(width * 0.18), horizon + 46), (int(width * 0.31), horizon - 8),
            (int(width * 0.40), horizon + 38), (int(width * 0.50), horizon - 26),
            (int(width * 0.61), horizon + 32), (int(width * 0.74), horizon - 12),
            (int(width * 0.86), horizon + 36), (width, horizon + 12), (width, height), (0, height),
        ]
        pygame.draw.polygon(surface, (89, 131, 164), distant)
        snow = [
            (int(width * 0.24), horizon + 26), (int(width * 0.31), horizon - 8),
            (int(width * 0.36), horizon + 24), (int(width * 0.41), horizon + 5),
            (int(width * 0.50), horizon - 26), (int(width * 0.56), horizon + 17),
            (int(width * 0.61), horizon + 32), (int(width * 0.50), horizon + 1),
            (int(width * 0.43), horizon + 34), (int(width * 0.33), horizon + 16),
        ]
        pygame.draw.polygon(surface, (235, 246, 250), snow)

        # Dark near mountain and sunlit green foothills.
        near_mountain = [
            (int(width * 0.46), height), (int(width * 0.62), horizon + 4),
            (int(width * 0.73), horizon + 76), (int(width * 0.88), horizon - 18),
            (width, horizon + 52), (width, height),
        ]
        pygame.draw.polygon(surface, (27, 67, 88), near_mountain)
        hills = [
            (0, int(height * 0.72)), (int(width * 0.18), int(height * 0.66)),
            (int(width * 0.39), int(height * 0.76)), (int(width * 0.57), int(height * 0.67)),
            (int(width * 0.76), int(height * 0.78)), (width, int(height * 0.66)),
            (width, height), (0, height),
        ]
        pygame.draw.polygon(surface, (85, 109, 54), hills)
        pygame.draw.polygon(surface, (57, 82, 41), [(0, int(height * 0.82)), (int(width * 0.29), int(height * 0.73)), (int(width * 0.52), height), (0, height)])

        # A pale winding trail gives the scene the same hiking focus as the photo.
        trail = [
            (int(width * 0.42), height), (int(width * 0.50), int(height * 0.88)),
            (int(width * 0.46), int(height * 0.80)), (int(width * 0.57), int(height * 0.72)),
            (int(width * 0.53), int(height * 0.64)),
        ]
        pygame.draw.lines(surface, (228, 211, 164), False, trail, 9)
        pygame.draw.lines(surface, (164, 139, 88), False, trail, 3)

        # Preserve contrast for the title, menu buttons, and overview panel.
        overlay = pygame.Surface((int(width * 0.52), height), pygame.SRCALPHA)
        overlay.fill((7, 17, 28, 154))
        surface.blit(overlay, (0, 0))

    def draw_mountain_scene(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        """Draw a stylized mountain illustration for the menu screen."""

        scene = pygame.Surface(rect.size, pygame.SRCALPHA)
        w, h = rect.width, rect.height
        sky_top = (18, 28, 46)
        sky_bottom = (35, 54, 86)
        for idx in range(h):
            shade = idx / max(1, h - 1)
            color = (
                int(sky_top[0] + (sky_bottom[0] - sky_top[0]) * shade),
                int(sky_top[1] + (sky_bottom[1] - sky_top[1]) * shade),
                int(sky_top[2] + (sky_bottom[2] - sky_top[2]) * shade),
            )
            pygame.draw.line(scene, color, (0, idx), (w, idx))

        # Distant mountain range.
        far_peaks = [
            (0, int(h * 0.62)),
            (int(w * 0.12), int(h * 0.44)),
            (int(w * 0.26), int(h * 0.52)),
            (int(w * 0.40), int(h * 0.36)),
            (int(w * 0.58), int(h * 0.50)),
            (int(w * 0.76), int(h * 0.40)),
            (w, int(h * 0.58)),
            (w, h),
            (0, h),
        ]
        pygame.draw.polygon(scene, (52, 77, 112), far_peaks)

        near_peaks = [
            (0, int(h * 0.78)),
            (int(w * 0.14), int(h * 0.54)),
            (int(w * 0.28), int(h * 0.68)),
            (int(w * 0.46), int(h * 0.41)),
            (int(w * 0.62), int(h * 0.60)),
            (int(w * 0.80), int(h * 0.48)),
            (w, int(h * 0.70)),
            (w, h),
            (0, h),
        ]
        pygame.draw.polygon(scene, (36, 52, 77), near_peaks)

        main_mountain = [
            (int(w * 0.18), h),
            (int(w * 0.42), int(h * 0.28)),
            (int(w * 0.65), h),
        ]
        pygame.draw.polygon(scene, (30, 44, 66), main_mountain)
        snow_cap = [
            (int(w * 0.36), int(h * 0.42)),
            (int(w * 0.42), int(h * 0.28)),
            (int(w * 0.50), int(h * 0.42)),
            (int(w * 0.42), int(h * 0.36)),
        ]
        pygame.draw.polygon(scene, (233, 239, 247), snow_cap)
        pygame.draw.polygon(scene, (255, 255, 255), snow_cap, width=2)

        # Trail and summit marker.
        trail_points = [
            (int(w * 0.28), int(h * 0.86)),
            (int(w * 0.33), int(h * 0.76)),
            (int(w * 0.38), int(h * 0.70)),
            (int(w * 0.45), int(h * 0.60)),
            (int(w * 0.49), int(h * 0.52)),
            (int(w * 0.55), int(h * 0.44)),
        ]
        pygame.draw.lines(scene, (244, 208, 77), False, trail_points, 5)
        pygame.draw.lines(scene, (130, 135, 145), False, trail_points, 2)
        summit = (int(w * 0.42), int(h * 0.28))
        pygame.draw.circle(scene, (244, 208, 77), summit, 8)
        pygame.draw.circle(scene, (255, 255, 255), summit, 12, 2)

        # Foreground forest silhouettes.
        for index, x_pos in enumerate(range(int(w * 0.08), int(w * 0.56), 26)):
            tree_height = 36 + (index % 3) * 8
            base_y = int(h * 0.90) + (index % 2) * 4
            trunk = pygame.Rect(x_pos, base_y - 8, 4, 12)
            pygame.draw.rect(scene, (76, 58, 44), trunk)
            crown = [(x_pos - 10, base_y), (x_pos + 2, base_y - tree_height), (x_pos + 14, base_y)]
            pygame.draw.polygon(scene, (46, 84, 58), crown)

        # Light atmospheric circles to give the page depth.
        for radius, pos, color in ((88, (int(w * 0.78), int(h * 0.18)), (91, 124, 170)), (48, (int(w * 0.88), int(h * 0.34)), (122, 150, 194))):
            pygame.draw.circle(scene, color, pos, radius)

        surface.blit(scene, rect.topleft)

    def draw_info_panel(self, surface: pygame.Surface, x: int, y: int, width: int, title: str, lines: list[str]) -> pygame.Rect:
        """Draw a compact info panel."""

        height = 32 + 24 * len(lines) + 18
        rect = pygame.Rect(x, y, width, height)
        self.panel(surface, rect, title)
        self.draw_text_block(surface, x + 14, y + 38, lines)
        return rect

    def draw_hud_value(self, surface: pygame.Surface, x: int, y: int, label: str, value: str, color: tuple[int, int, int] = WHITE) -> None:
        """Draw a label/value pair."""

        text = self.font_small.render(f"{label}: {value}", True, color)
        surface.blit(text, (x, y))

    def draw_footer_chip(self, surface: pygame.Surface, rect: pygame.Rect, text: str, color: tuple[int, int, int]) -> None:
        """Draw a small status chip."""

        pygame.draw.rect(surface, color, rect, border_radius=999)
        label = self.font_small.render(text, True, BLACK)
        surface.blit(label, label.get_rect(center=rect.center))
