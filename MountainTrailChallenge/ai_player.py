"""AI-controlled mountaineer logic."""

from __future__ import annotations

from dataclasses import dataclass, field

from algorithms import SearchResult, run_algorithm
from graph import WeightedGraph
from player import PlayerState


@dataclass(slots=True)
class AIPlayer(PlayerState):
    """AI agent that chooses routes via search algorithms."""

    algorithm: str = "A*"
    last_plan: list[int] = field(default_factory=list)
    last_result: SearchResult | None = None

    def plan_route(self, graph: WeightedGraph, summit_node: int, cost_fn=None) -> SearchResult:
        """Compute a new route to the summit."""

        result = run_algorithm(graph, self.node_id, summit_node, self.algorithm, cost_fn=cost_fn)
        self.thinking_time = result.execution_time
        self.last_plan = result.final_path[:]
        self.last_result = result
        if result.final_path:
            self.reset_route(result.final_path)
        return result
