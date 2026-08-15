"""Ambient particles and weather overlays for Mountain Trail Challenge."""

from __future__ import annotations

from dataclasses import dataclass, field
from random import Random

import pygame

from constants import SCREEN_HEIGHT, SCREEN_WIDTH, WHITE
from weather import WeatherState


@dataclass(slots=True)
class Particle:
    """A single screen-space visual effect particle."""

    x: float
    y: float
    vx: float
    vy: float
    radius: float
    life: float
    max_life: float
    color: tuple[int, int, int]
    kind: str

    def update(self, dt: float) -> None:
        """Advance the particle state."""

        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt

    def alive(self) -> bool:
        """Return True while the particle should remain visible."""

        return self.life > 0.0


@dataclass(slots=True)
class TrailMarker:
    """Persistent point used to visualize movement trails."""

    node_id: int
    life: float
    color: tuple[int, int, int]


class EffectManager:
    """Owns ambient particles, weather overlays, and movement trails."""

    def __init__(self, seed: int = 0) -> None:
        self.random = Random(seed)
        self.particles: list[Particle] = []
        self.trails: list[TrailMarker] = []
        self.cloud_offset = 0.0
        self.wind_sway = 0.0
        self._spawn_timer = 0.0

    def reset(self) -> None:
        """Clear all transient visual effects."""

        self.particles.clear()
        self.trails.clear()
        self.cloud_offset = 0.0
        self.wind_sway = 0.0
        self._spawn_timer = 0.0

    def mark_path(self, path: list[int], color: tuple[int, int, int]) -> None:
        """Store a short-lived trail for a path segment."""

        self.trails = [TrailMarker(node_id, 1.5, color) for node_id in path[:18]]

    def update(self, dt: float, weather: WeatherState, viewport_width: int = SCREEN_WIDTH, viewport_height: int = SCREEN_HEIGHT) -> None:
        """Update ambient particles based on the active weather."""

        self.cloud_offset = (self.cloud_offset + 12.0 * dt) % (viewport_width + 240)
        self.wind_sway = 18.0 * (1.0 - weather.visibility_modifier)
        self._spawn_timer += dt
        while self._spawn_timer >= 0.08:
            self._spawn_timer -= 0.08
            self._maybe_spawn_particle(weather, viewport_width, viewport_height)
        for particle in self.particles:
            particle.update(dt)
        self.particles = [particle for particle in self.particles if particle.alive() and -80 <= particle.x <= viewport_width + 80 and -80 <= particle.y <= viewport_height + 120]
        for trail in self.trails:
            trail.life -= dt
        self.trails = [trail for trail in self.trails if trail.life > 0.0]

    def _maybe_spawn_particle(self, weather: WeatherState, viewport_width: int, viewport_height: int) -> None:
        """Spawn a particle matching the current weather conditions."""

        chance = self.random.random()
        if weather.name == "Rain" and chance < 0.72:
            self.particles.append(Particle(
                x=self.random.uniform(-20, viewport_width + 20),
                y=self.random.uniform(-50, viewport_height * 0.7),
                vx=-24.0,
                vy=280.0,
                radius=1.6,
                life=self.random.uniform(0.8, 1.3),
                max_life=1.3,
                color=(92, 136, 202),
                kind="rain",
            ))
        elif weather.name == "Snow" and chance < 0.55:
            self.particles.append(Particle(
                x=self.random.uniform(-20, viewport_width + 20),
                y=self.random.uniform(-30, viewport_height * 0.8),
                vx=self.random.uniform(-28.0, 16.0),
                vy=self.random.uniform(34.0, 84.0),
                radius=self.random.uniform(1.8, 3.6),
                life=self.random.uniform(1.8, 3.0),
                max_life=3.0,
                color=(236, 242, 248),
                kind="snow",
            ))
        elif weather.name == "Fog" and chance < 0.34:
            self.particles.append(Particle(
                x=self.random.uniform(-80, viewport_width + 80),
                y=self.random.uniform(80, viewport_height - 120),
                vx=self.random.uniform(12.0, 26.0),
                vy=self.random.uniform(-2.0, 2.0),
                radius=self.random.uniform(20.0, 50.0),
                life=self.random.uniform(4.0, 7.5),
                max_life=7.5,
                color=(196, 203, 212),
                kind="fog",
            ))
        elif weather.name == "Storm" and chance < 0.62:
            self.particles.append(Particle(
                x=self.random.uniform(-30, viewport_width + 30),
                y=self.random.uniform(-60, viewport_height * 0.65),
                vx=-60.0,
                vy=320.0,
                radius=1.8,
                life=self.random.uniform(0.7, 1.1),
                max_life=1.1,
                color=(150, 182, 220),
                kind="storm",
            ))
        elif weather.name == "Sunny" and chance < 0.18:
            self.particles.append(Particle(
                x=self.random.uniform(0, viewport_width),
                y=self.random.uniform(0, viewport_height * 0.45),
                vx=self.random.uniform(14.0, 30.0),
                vy=self.random.uniform(2.0, 8.0),
                radius=self.random.uniform(1.0, 2.2),
                life=self.random.uniform(1.8, 3.8),
                max_life=3.8,
                color=(255, 248, 182),
                kind="dust",
            ))

    def draw_background(self, surface: pygame.Surface) -> None:
        """Draw drifting cloud shapes behind the world."""

        cloud_color = (246, 248, 252, 58)
        overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        base_y = 70
        for index in range(5):
            x = int((self.cloud_offset + index * 220) % (surface.get_width() + 260) - 120)
            y = base_y + (index % 2) * 20
            pygame.draw.ellipse(overlay, cloud_color, pygame.Rect(x, y, 180, 46))
            pygame.draw.ellipse(overlay, cloud_color, pygame.Rect(x + 38, y - 16, 92, 54))
            pygame.draw.ellipse(overlay, cloud_color, pygame.Rect(x + 92, y - 8, 120, 42))
        surface.blit(overlay, (0, 0))

    def draw_foreground(self, surface: pygame.Surface) -> None:
        """Draw weather particles and fog overlays on top of the world."""

        overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        for particle in self.particles:
            alpha = int(255 * max(0.15, particle.life / particle.max_life))
            color = (*particle.color[:3], alpha)
            if particle.kind == "fog":
                pygame.draw.circle(overlay, color, (int(particle.x), int(particle.y)), int(particle.radius))
            elif particle.kind in {"rain", "storm"}:
                pygame.draw.line(overlay, color, (int(particle.x), int(particle.y)), (int(particle.x + particle.vx * 0.08), int(particle.y + particle.vy * 0.08)), 2)
            else:
                pygame.draw.circle(overlay, color, (int(particle.x), int(particle.y)), max(1, int(particle.radius)))
        surface.blit(overlay, (0, 0))

    def draw_trails(self, surface: pygame.Surface, node_positions: dict[int, tuple[float, float]]) -> None:
        """Draw highlighted trail dots and short path segments for recent movement."""

        if not self.trails:
            return
        overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        previous: tuple[int, int] | None = None
        for trail in self.trails:
            if trail.node_id not in node_positions:
                continue
            x, y = node_positions[trail.node_id]
            point = (int(x), int(y - 12))
            alpha = int(220 * max(0.12, trail.life / 1.5))
            color = (*trail.color[:3], alpha)
            pygame.draw.circle(overlay, color, point, 6)
            pygame.draw.circle(overlay, (255, 255, 255, alpha), point, 2)
            if previous is not None:
                pygame.draw.line(overlay, color, previous, point, 3)
            previous = point
        surface.blit(overlay, (0, 0))
