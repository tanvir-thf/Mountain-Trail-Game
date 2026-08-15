"""Camera helpers for smooth isometric navigation."""

from __future__ import annotations

from dataclasses import dataclass

from utils import clamp, lerp


@dataclass(slots=True)
class Camera:
    """A smooth 2.5D camera with zoom support."""

    x: float = 0.0
    y: float = 0.0
    zoom: float = 1.0
    target_x: float = 0.0
    target_y: float = 0.0
    target_zoom: float = 1.0

    def follow(self, x: float, y: float) -> None:
        """Set the camera target center."""

        self.target_x = x
        self.target_y = y

    def set_zoom(self, zoom: float) -> None:
        """Set the desired zoom level."""

        self.target_zoom = clamp(zoom, 0.7, 1.45)

    def update(self, dt: float) -> None:
        """Smoothly move towards the target center and zoom."""

        smooth = min(1.0, 7.0 * dt)
        self.x = lerp(self.x, self.target_x, smooth)
        self.y = lerp(self.y, self.target_y, smooth)
        self.zoom = lerp(self.zoom, self.target_zoom, smooth)
