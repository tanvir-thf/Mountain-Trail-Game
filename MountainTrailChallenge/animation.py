"""Simple animation helpers for characters and effects."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class AnimationTrack:
    """Advances a looping animation at a fixed rate."""

    frames: list[str]
    frame_duration: float = 0.12
    current_time: float = 0.0
    current_index: int = 0

    def update(self, dt: float) -> None:
        """Advance to the next frame when needed."""

        self.current_time += dt
        if self.frames and self.current_time >= self.frame_duration:
            self.current_time = 0.0
            self.current_index = (self.current_index + 1) % len(self.frames)

    def current_frame(self) -> str:
        """Return the current frame token."""

        if not self.frames:
            return ""
        return self.frames[self.current_index]


@dataclass(slots=True)
class CharacterAnimationSet:
    """Container for state-based animations."""

    idle: AnimationTrack = field(default_factory=lambda: AnimationTrack(["idle_0", "idle_1"]))
    walk: AnimationTrack = field(default_factory=lambda: AnimationTrack(["walk_0", "walk_1", "walk_2"]))
    turn: AnimationTrack = field(default_factory=lambda: AnimationTrack(["turn_0", "turn_1"]))
    victory: AnimationTrack = field(default_factory=lambda: AnimationTrack(["victory_0", "victory_1"]))
    defeat: AnimationTrack = field(default_factory=lambda: AnimationTrack(["defeat_0", "defeat_1"]))

    def update(self, dt: float) -> None:
        """Update every animation track."""

        for track in (self.idle, self.walk, self.turn, self.victory, self.defeat):
            track.update(dt)
