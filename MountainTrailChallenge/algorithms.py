"""Pathfinding algorithms used by the AI and educational UI."""

from __future__ import annotations

from dataclasses import dataclass, field
from heapq import heappop, heappush
from time import perf_counter
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from graph import Edge, WeightedGraph
from utils import euclidean, manhattan


@dataclass(slots=True)
class SearchResult:
    """Result object returned by every pathfinding algorithm."""

    algorithm: str
    visited_nodes: list[int]
    final_path: list[int]
    execution_time: float
    total_path_cost: int
    expanded_nodes: int
    came_from: dict[int, int] = field(default_factory=dict)


Heuristic = Callable[[WeightedGraph, int, int], float]
CostFn = Callable[[Edge], float]


def _reconstruct(came_from: dict[int, int], goal: int) -> list[int]:
    path = [goal]
    while path[-1] in came_from:
        path.append(came_from[path[-1]])
    path.reverse()
    return path


def _effective_cost(edge: Edge, cost_fn: CostFn | None = None) -> int:
    """Return the effective cost for an edge."""

    if cost_fn is None:
        return edge.cost
    return int(round(cost_fn(edge)))


def _path_cost(graph: WeightedGraph, path: list[int], cost_fn: CostFn | None = None) -> int:
    cost = 0
    for start, end in zip(path, path[1:]):
        edge = graph.get_edge(start, end)
        if edge is None:
            continue
        cost += _effective_cost(edge, cost_fn)
    return cost


def breadth_first_search(graph: WeightedGraph, start: int, goal: int, cost_fn: CostFn | None = None) -> SearchResult:
    """Return the shortest-hop route between two nodes."""

    from collections import deque

    queue = deque([start])
    seen = {start}
    came_from: dict[int, int] = {}
    visited: list[int] = []
    begin = perf_counter()
    while queue:
        current = queue.popleft()
        visited.append(current)
        if current == goal:
            break
        for neighbor, edge in graph.neighbors(current):
            if edge.blocked or neighbor in seen:
                continue
            seen.add(neighbor)
            came_from[neighbor] = current
            queue.append(neighbor)
    path = _reconstruct(came_from, goal) if goal in came_from or start == goal else []
    return SearchResult("Breadth First Search", visited, path, perf_counter() - begin, _path_cost(graph, path, cost_fn), len(visited), came_from)


def uniform_cost_search(graph: WeightedGraph, start: int, goal: int, cost_fn: CostFn | None = None) -> SearchResult:
    """Return the lowest-cost route using uniform cost search."""

    begin = perf_counter()
    frontier: list[tuple[int, int]] = [(0, start)]
    came_from: dict[int, int] = {}
    best_cost: dict[int, int] = {start: 0}
    visited: list[int] = []
    expanded = 0

    while frontier:
        cost, current = heappop(frontier)
        if cost > best_cost.get(current, cost):
            continue
        visited.append(current)
        expanded += 1
        if current == goal:
            break
        for neighbor, edge in graph.neighbors(current):
            if edge.blocked:
                continue
            new_cost = cost + _effective_cost(edge, cost_fn)
            if new_cost < best_cost.get(neighbor, 10**9):
                best_cost[neighbor] = new_cost
                came_from[neighbor] = current
                heappush(frontier, (new_cost, neighbor))
    path = _reconstruct(came_from, goal) if goal in came_from or start == goal else []
    return SearchResult("Uniform Cost Search", visited, path, perf_counter() - begin, _path_cost(graph, path, cost_fn), expanded, came_from)


def greedy_best_first_search(graph: WeightedGraph, start: int, goal: int, cost_fn: CostFn | None = None) -> SearchResult:
    """Return a greedily selected route using only the heuristic."""

    begin = perf_counter()
    goal_node = graph.nodes[goal]
    start_heuristic = euclidean(graph.nodes[start].x, graph.nodes[start].y, goal_node.x, goal_node.y)
    frontier: list[tuple[float, int]] = [(start_heuristic, start)]
    came_from: dict[int, int] = {}
    visited: list[int] = []
    seen: set[int] = {start}
    while frontier:
        _, current = heappop(frontier)
        visited.append(current)
        if current == goal:
            break
        current_node = graph.nodes[current]
        for neighbor, edge in graph.neighbors(current):
            if edge.blocked or neighbor in seen:
                continue
            seen.add(neighbor)
            came_from[neighbor] = current
            heuristic = euclidean(graph.nodes[neighbor].x, graph.nodes[neighbor].y, goal_node.x, goal_node.y)
            heappush(frontier, (heuristic, neighbor))
    path = _reconstruct(came_from, goal) if goal in came_from or start == goal else []
    return SearchResult("Greedy Best First Search", visited, path, perf_counter() - begin, _path_cost(graph, path, cost_fn), len(visited), came_from)


def a_star(graph: WeightedGraph, start: int, goal: int, cost_fn: CostFn | None = None) -> SearchResult:
    """Return the A* route using an admissible heuristic."""

    return _a_star_search(graph, start, goal, cost_fn=cost_fn)


def _a_star_search(
    graph: WeightedGraph,
    start: int,
    goal: int,
    cost_fn: CostFn | None = None,
) -> SearchResult:
    """Run the internal A* search implementation."""

    begin = perf_counter()
    goal_node = graph.nodes[goal]
    frontier: list[tuple[float, int]] = [(0.0, start)]
    came_from: dict[int, int] = {}
    best_cost: dict[int, float] = {start: 0.0}
    visited: list[int] = []
    expanded = 0
    while frontier:
        current_score, current = heappop(frontier)
        current_node = graph.nodes[current]
        current_heuristic = euclidean(current_node.x, current_node.y, goal_node.x, goal_node.y)
        if current_score > best_cost.get(current, float("inf")) + current_heuristic:
            continue
        visited.append(current)
        expanded += 1
        if current == goal:
            break
        for neighbor, edge in graph.neighbors(current):
            if edge.blocked:
                continue
            tentative = best_cost[current] + _effective_cost(edge, cost_fn)
            heuristic = euclidean(graph.nodes[neighbor].x, graph.nodes[neighbor].y, goal_node.x, goal_node.y)
            score = tentative + heuristic
            if tentative < best_cost.get(neighbor, float("inf")):
                best_cost[neighbor] = tentative
                came_from[neighbor] = current
                heappush(frontier, (score, neighbor))
    path = _reconstruct(came_from, goal) if goal in came_from or start == goal else []
    return SearchResult("A*", visited, path, perf_counter() - begin, _path_cost(graph, path, cost_fn), expanded, came_from)


ALGORITHM_DISPATCH = {
    "Breadth First Search": breadth_first_search,
    "Uniform Cost Search": uniform_cost_search,
    "Greedy Best First Search": greedy_best_first_search,
    "A*": a_star,
}


def run_algorithm(graph: WeightedGraph, start: int, goal: int, algorithm_name: str, cost_fn: CostFn | None = None) -> SearchResult:
    """Execute one of the supported search algorithms."""

    algorithm = ALGORITHM_DISPATCH.get(algorithm_name, a_star)
    return algorithm(graph, start, goal, cost_fn=cost_fn)
