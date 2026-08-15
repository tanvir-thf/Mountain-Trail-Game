"""Dynamic environmental event system."""

from __future__ import annotations

from dataclasses import dataclass
from random import Random

from constants import EVENTS
from graph import WeightedGraph


@dataclass(slots=True)
class GameEvent:
    """A single map-changing environmental event."""

    name: str
    description: str
    turn: int
    affected_edge: tuple[int, int] | None = None
    cost_delta: int = 0
    blocked: bool = False


class EventSystem:
    """Triggers events and mutates the graph in response."""

    def __init__(self, seed: int = 0) -> None:
        self.random = Random(seed)
        self.active_event: GameEvent | None = None
        self.events_triggered = 0

    def maybe_trigger(self, graph: WeightedGraph, frequency: float, turn: int) -> GameEvent | None:
        """Maybe apply a random event to the graph."""

        if self.random.random() > frequency:
            return None
        event_name = self.random.choice(EVENTS)
        event = self._build_event(graph, event_name, turn)
        self.active_event = event
        self.events_triggered += 1
        return event

    def _build_event(self, graph: WeightedGraph, name: str, turn: int) -> GameEvent:
        """Create and apply a specific event type."""

        edges = [edge for edge in graph.all_edges() if edge.terrain != "Bridge"]
        target = self.random.choice(edges) if edges else None
        event = GameEvent(name, f"{name} changed the route conditions.", turn)
        if target is None:
            return event
        event.affected_edge = (target.start, target.end)
        if name == "Bridge Collapse":
            event.blocked = True
            target.blocked = True
            target.cost = 999
            reverse = graph.get_edge(target.end, target.start)
            if reverse is not None:
                reverse.blocked = True
                reverse.cost = 999
        elif name == "Landslide":
            event.cost_delta = 3
            target.cost += 3
            reverse = graph.get_edge(target.end, target.start)
            if reverse is not None:
                reverse.cost += 3
        elif name == "Heavy Rain":
            event.cost_delta = 1
            target.cost += 1
            reverse = graph.get_edge(target.end, target.start)
            if reverse is not None:
                reverse.cost += 1
        elif name == "Snowfall":
            event.cost_delta = 2
            target.cost += 2
            reverse = graph.get_edge(target.end, target.start)
            if reverse is not None:
                reverse.cost += 2
        elif name == "Fog":
            event.cost_delta = 0
        elif name == "Earthquake":
            event.blocked = self.random.random() < 0.55
            target.blocked = event.blocked
            if event.blocked:
                target.cost = 999
            reverse = graph.get_edge(target.end, target.start)
            if reverse is not None:
                reverse.blocked = event.blocked
                if event.blocked:
                    reverse.cost = 999
        elif name == "Fallen Trees":
            event.blocked = True
            target.blocked = True
            target.cost = 999
            reverse = graph.get_edge(target.end, target.start)
            if reverse is not None:
                reverse.blocked = True
                reverse.cost = 999
        return event
