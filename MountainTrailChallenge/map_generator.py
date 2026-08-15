"""Procedural mountain map generation with fairness guarantees."""

from __future__ import annotations

from dataclasses import dataclass
from random import Random
from typing import Iterable

from algorithms import uniform_cost_search
from config import DifficultyProfile
from constants import MAP_HEIGHT, MAP_WIDTH
from graph import Edge, Node, WeightedGraph
from terrain import TERRAIN_CATALOG, TERRAIN_ORDER, TERRAIN_WEIGHTS, terrain_cost


@dataclass(slots=True)
class MapMetadata:
    """Describes the generated map for UI and save/load."""

    seed: int
    attempts: int
    optimal_cost_a: int
    optimal_cost_b: int
    summit_node: int
    base_a_node: int
    base_b_node: int


class MountainMapGenerator:
    """Create symmetric weighted mountain maps for balanced play."""

    def __init__(self, profile: DifficultyProfile, seed: int) -> None:
        self.profile = profile
        self.seed = seed

    def build(self) -> tuple[WeightedGraph, MapMetadata]:
        """Generate a balanced graph and return metadata."""

        attempts = 0
        current_seed = self.seed
        while True:
            attempts += 1
            graph, metadata = self._build_single(current_seed, attempts)
            result_a = uniform_cost_search(graph, metadata.base_a_node, metadata.summit_node)
            result_b = uniform_cost_search(graph, metadata.base_b_node, metadata.summit_node)
            if result_a.total_path_cost == result_b.total_path_cost and result_a.final_path and result_b.final_path:
                metadata.optimal_cost_a = result_a.total_path_cost
                metadata.optimal_cost_b = result_b.total_path_cost
                return graph, metadata
            current_seed += 1

    def _build_single(self, seed: int, attempts: int) -> tuple[WeightedGraph, MapMetadata]:
        rng = Random(seed)
        width = self.profile.map_width
        height = self.profile.map_height
        graph = WeightedGraph()
        node_lookup: dict[tuple[int, int], int] = {}
        center_x = width // 2
        summit_y = 0
        node_id = 0

        for y in range(height):
            for x in range(width):
                terrain = self._terrain_for_position(rng, x, y, width, height)
                elevation = height - y
                label = f"{x},{y}"
                node = Node(node_id, x, y, terrain, elevation, label)
                if x == 0 and y == height // 2:
                    node.is_base_a = True
                    node.label = "Base A"
                elif x == width - 1 and y == height // 2:
                    node.is_base_b = True
                    node.label = "Base B"
                elif x == center_x and y == summit_y:
                    node.is_summit = True
                    node.label = "Summit"
                graph.add_node(node)
                node_lookup[(x, y)] = node_id
                node_id += 1

        for y in range(height):
            for x in range(width):
                current = node_lookup[(x, y)]
                for dx, dy in ((1, 0), (0, 1)):
                    nx, ny = x + dx, y + dy
                    if nx >= width or ny >= height:
                        continue
                    neighbor = node_lookup[(nx, ny)]
                    edge = self._edge_for_nodes(graph, current, neighbor, rng)
                    graph.add_edge(edge)
        self._inject_rivers_and_bridges(graph, node_lookup, rng)
        self._inject_impassable_regions(graph, node_lookup, rng)
        self._inject_blocked_edges(graph, rng)
        self._set_entry_costs(graph)
        metadata = MapMetadata(seed, attempts, 0, 0, node_lookup[(center_x, summit_y)], node_lookup[(0, height // 2)], node_lookup[(width - 1, height // 2)])
        return graph, metadata

    def _set_entry_costs(self, graph: WeightedGraph) -> None:
        """Make movement cost match the terrain of the tile being entered.

        Edges are directional for cost purposes: walking into a Forest costs 3,
        even when the same connection costs a different amount in reverse.  A
        bridge remains a 2-cost crossing in both directions.
        """

        for edge in graph.all_edges():
            reverse = graph.get_edge(edge.end, edge.start)
            if reverse is None:
                continue
            start_info = TERRAIN_CATALOG[graph.nodes[edge.start].terrain]
            end_info = TERRAIN_CATALOG[graph.nodes[edge.end].terrain]
            if edge.blocked or reverse.blocked or not start_info.walkable or not end_info.walkable:
                edge.blocked = True
                reverse.blocked = True
                edge.cost = 999
                reverse.cost = 999
                continue
            if edge.terrain == "Bridge":
                edge.cost = terrain_cost("Bridge")
                reverse.cost = terrain_cost("Bridge")
                continue
            edge.cost = terrain_cost(graph.nodes[edge.end].terrain)
            reverse.cost = terrain_cost(graph.nodes[edge.start].terrain)

    def _terrain_for_position(self, rng: Random, x: int, y: int, width: int, height: int) -> str:
        """Pick a terrain type that follows a mountain silhouette."""

        mirrored_x = min(x, width - 1 - x)
        normalized_height = y / max(height - 1, 1)
        mountain_band = mirrored_x / max(width // 2, 1)
        if y == 0:
            return "Snow"
        if normalized_height < 0.2:
            return rng.choices(["Snow", "Rock", "Steep Hill"], weights=[5, 3, 2])[0]
        if normalized_height < 0.45:
            return rng.choices(["Grass", "Forest", "Rock", "Steep Hill"], weights=[4, 4, 3, 2])[0]
        if normalized_height < 0.7:
            return rng.choices(["Dirt Road", "Grass", "Forest", "Mud", "Rock"], weights=[4, 4, 3, 2, 2])[0]
        return rng.choices(["Paved Road", "Dirt Road", "Grass", "Forest", "Mud"], weights=[4, 4, 5, 3, 2])[0]

    def _edge_for_nodes(self, graph: WeightedGraph, start: int, end: int, rng: Random) -> Edge:
        """Create a terrain-aware edge between adjacent nodes."""

        start_node = graph.nodes[start]
        end_node = graph.nodes[end]
        terrains = {start_node.terrain, end_node.terrain}
        if "River" in terrains:
            terrain = "Bridge" if rng.random() < 0.55 else "River"
        elif "Steep Hill" in terrains:
            terrain = "Steep Hill"
        elif "Snow" in terrains:
            terrain = "Snow"
        elif "Forest" in terrains:
            terrain = rng.choice(["Forest", "Grass", "Dirt Road"])
        elif "Mud" in terrains:
            terrain = "Mud"
        else:
            terrain = rng.choice(["Paved Road", "Dirt Road", "Grass", "Bridge"])
        blocked = terrain == "River"
        cost = terrain_cost("Bridge") if terrain == "Bridge" else terrain_cost(terrain) if not blocked else 999
        distance = 1.0
        return Edge(start, end, terrain, cost, blocked, distance)

    def _inject_rivers_and_bridges(self, graph: WeightedGraph, node_lookup: dict[tuple[int, int], int], rng: Random) -> None:
        """Add a small number of blocked river edges and bridge crossings."""

        width = self.profile.map_width
        height = self.profile.map_height
        mid_y = height // 2
        river_columns = [width // 3, width - width // 3 - 1]
        for column in river_columns:
            for y in range(1, height - 1):
                node_a = node_lookup[(column, y)]
                node_b = node_lookup[(column + 1, y)]
                edge = graph.get_edge(node_a, node_b)
                if edge is None:
                    continue
                if rng.random() < 0.7:
                    edge.blocked = True
                    edge.terrain = "River"
                    edge.cost = 999
                    reverse = graph.get_edge(node_b, node_a)
                    if reverse is not None:
                        reverse.blocked = True
                        reverse.terrain = "River"
                        reverse.cost = 999
                if y == mid_y:
                    if edge is not None:
                        edge.blocked = False
                        edge.terrain = "Bridge"
                        edge.cost = terrain_cost("Bridge")
                    reverse = graph.get_edge(node_b, node_a)
                    if reverse is not None:
                        reverse.blocked = False
                        reverse.terrain = "Bridge"
                        reverse.cost = terrain_cost("Bridge")

    def _inject_blocked_edges(self, graph: WeightedGraph, rng: Random) -> None:
        """Randomly block a small set of edges while keeping the graph connected."""

        candidates = [edge for edge in graph.all_edges() if edge.terrain != "Bridge"]
        rng.shuffle(candidates)
        block_count = max(1, int(len(candidates) * self.profile.obstacle_density * 0.15))
        for edge in candidates[:block_count]:
            if edge.start in (0, 1) or edge.end in (0, 1):
                continue
            edge.blocked = rng.random() < self.profile.obstacle_density * 0.8
            reverse = graph.get_edge(edge.end, edge.start)
            if reverse is not None:
                reverse.blocked = edge.blocked
            if edge.blocked:
                edge.terrain = "River"
                edge.cost = 999
                if reverse is not None:
                    reverse.terrain = "River"
                    reverse.cost = 999

    def _inject_impassable_regions(self, graph: WeightedGraph, node_lookup: dict[tuple[int, int], int], rng: Random) -> None:
        """Create long obstacle regions that force rerouting around blocked nodes."""

        width = self.profile.map_width
        height = self.profile.map_height
        summit = node_lookup[(width // 2, 0)]
        base_a = node_lookup[(0, height // 2)]
        base_b = node_lookup[(width - 1, height // 2)]

        # Long river barrier with two gaps so both players can route around it.
        river_y = max(2, min(height - 3, height // 2 + rng.choice([-2, -1, 1, 2])))
        gap_left = max(1, width // 4)
        gap_right = min(width - 2, width - width // 4)
        for x in range(1, width - 1):
            if x in {gap_left, gap_right}:
                continue
            node_id = node_lookup[(x, river_y)]
            if node_id in {summit, base_a, base_b}:
                continue
            self._mark_node_impassable(graph, node_id, "River")

        # High-hill obstacle cluster near the upper-middle map with one pass-through edge lane.
        hill_start_x = max(2, width // 2 - 2)
        hill_end_x = min(width - 3, hill_start_x + 4)
        hill_start_y = max(2, height // 3)
        hill_end_y = min(height - 4, hill_start_y + 2)
        pass_x = max(hill_start_x, min(hill_end_x, width // 2))
        for y in range(hill_start_y, hill_end_y + 1):
            for x in range(hill_start_x, hill_end_x + 1):
                if x == pass_x and y == hill_start_y + 1:
                    continue
                node_id = node_lookup[(x, y)]
                if node_id in {summit, base_a, base_b}:
                    continue
                self._mark_node_impassable(graph, node_id, "High Hill")

    def _mark_node_impassable(self, graph: WeightedGraph, node_id: int, terrain_name: str) -> None:
        """Make a node non-traversable by blocking all of its incident edges."""

        node = graph.nodes[node_id]
        node.terrain = terrain_name
        for neighbor, edge in list(graph.neighbors(node_id)):
            edge.blocked = True
            edge.terrain = terrain_name
            edge.cost = 999
            reverse = graph.get_edge(neighbor, node_id)
            if reverse is not None:
                reverse.blocked = True
                reverse.terrain = terrain_name
                reverse.cost = 999
