"""Player model and turn-based movement logic."""

from __future__ import annotations

from dataclasses import dataclass, field

from graph import WeightedGraph


@dataclass(slots=True)
class PlayerState:
    """Represents a participant in the mountain challenge."""

    name: str
    node_id: int
    travel_cost: int = 0
    energy: int = 100
    visited_nodes: list[int] = field(default_factory=list)
    chosen_path: list[int] = field(default_factory=list)
    current_route_index: int = 0
    thinking_time: float = 0.0
    wrong_decisions: int = 0
    recalculations: int = 0
    finished: bool = False
    victory: bool = False
    final_cost: int = 0
    optimal_cost: int = 0

    def reset_route(self, path: list[int]) -> None:
        """Replace the current planned route."""

        self.chosen_path = path[:]
        self.current_route_index = 0
        self.recalculations += 1

    def current_node(self) -> int:
        """Return the current node id."""

        return self.node_id

    def step_to(self, graph: WeightedGraph, next_node: int, cost_override: int | None = None) -> int:
        """Move to the next node and update travel cost."""

        edge = graph.get_edge(self.node_id, next_node)
        if edge is None or edge.blocked:
            raise ValueError("Attempted to move across a blocked or missing edge")
        self.node_id = next_node
        applied_cost = edge.cost if cost_override is None else cost_override
        self.travel_cost += applied_cost
        self.visited_nodes.append(next_node)
        self.energy = max(0, self.energy - applied_cost)
        return applied_cost
