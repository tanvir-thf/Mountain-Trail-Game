"""Weighted graph structures for Mountain Trail Challenge."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, Iterator, List, Optional


@dataclass(slots=True)
class Node:
    """Graph node used for map intersections and summits."""

    node_id: int
    x: int
    y: int
    terrain: str
    elevation: int
    label: str = ""
    is_base_a: bool = False
    is_base_b: bool = False
    is_summit: bool = False


@dataclass(slots=True)
class Edge:
    """Weighted edge between two graph nodes."""

    start: int
    end: int
    terrain: str
    cost: int
    blocked: bool = False
    distance: float = 1.0


@dataclass
class WeightedGraph:
    """Adjacency-list based weighted graph."""

    nodes: Dict[int, Node] = field(default_factory=dict)
    adjacency: Dict[int, Dict[int, Edge]] = field(default_factory=dict)

    def add_node(self, node: Node) -> None:
        """Insert a node into the graph."""

        self.nodes[node.node_id] = node
        self.adjacency.setdefault(node.node_id, {})

    def add_edge(self, edge: Edge) -> None:
        """Add a bidirectional edge to the graph."""

        self.adjacency.setdefault(edge.start, {})[edge.end] = edge
        reverse = Edge(edge.end, edge.start, edge.terrain, edge.cost, edge.blocked, edge.distance)
        self.adjacency.setdefault(edge.end, {})[edge.start] = reverse

    def neighbors(self, node_id: int) -> Iterator[tuple[int, Edge]]:
        """Yield neighboring node ids and edges."""

        yield from self.adjacency.get(node_id, {}).items()

    def get_edge(self, start: int, end: int) -> Optional[Edge]:
        """Return an edge if one exists."""

        return self.adjacency.get(start, {}).get(end)

    def clone_block_state(self) -> dict[tuple[int, int], bool]:
        """Snapshot the blocked state for save/load and testing."""

        blocked: dict[tuple[int, int], bool] = {}
        for start, edges in self.adjacency.items():
            for end, edge in edges.items():
                if start < end:
                    blocked[(start, end)] = edge.blocked
        return blocked

    def all_edges(self) -> Iterator[Edge]:
        """Iterate over each undirected edge once."""

        seen: set[tuple[int, int]] = set()
        for start, edges in self.adjacency.items():
            for end, edge in edges.items():
                key = (min(start, end), max(start, end))
                if key in seen:
                    continue
                seen.add(key)
                yield edge
