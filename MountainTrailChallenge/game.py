"""Primary game loop and rendering orchestration."""

from __future__ import annotations

from dataclasses import dataclass
import math
from random import Random
from typing import Iterable

import pygame

from ai_player import AIPlayer
from algorithms import run_algorithm
from animation import CharacterAnimationSet
from camera import Camera
from config import GameConfig
from constants import (
    ACCENT,
    ALGORITHMS,
    DIFFICULTIES,
    BLACK,
    BLUE,
    DARK,
    FPS,
    GOLD,
    GREEN,
    GRAY,
    LIGHT,
    MARGIN,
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
    TILE_HEIGHT,
    TILE_WIDTH,
    WHITE,
)
from events import EventSystem, GameEvent
from graph import Node, WeightedGraph
from map_generator import MapMetadata, MountainMapGenerator
from menu import MenuController, MenuState
from effects import EffectManager
from player import PlayerState
from save_load import SaveSnapshot, load_game, save_game
from terrain import TERRAIN_CATALOG, terrain_cost
from ui import Button, UIManager
from utils import clamp, iso_to_screen, round_path_cost, save_directory
from weather import WeatherSystem


@dataclass(slots=True)
class GameplayStats:
    """Aggregated statistics displayed on the game-over screen."""

    events_triggered: int = 0
    wrong_decisions: int = 0
    recalculations: int = 0
    average_movement_cost: float = 0.0
    algorithm_execution_time: float = 0.0
    turns: int = 0


class MountainTrailGame:
    """Owns the main loop, map generation, simulation, and UI rendering."""

    def __init__(self, config: GameConfig | None = None) -> None:
        pygame.init()
        pygame.font.init()
        self.config = config or GameConfig()
        self.display = pygame.display.set_mode((self.config.screen_width, self.config.screen_height))
        pygame.display.set_caption(self.config.title)
        self.clock = pygame.time.Clock()
        self.running = True
        self.state = "menu"
        self.ui = UIManager()
        self.menu = MenuController(self.ui)
        self.menu_state = MenuState()
        self.menu_view = "main"
        self.camera = Camera()
        self.weather = WeatherSystem(self.config.seed)
        self.events = EventSystem(self.config.seed + 99)
        self.animations = CharacterAnimationSet()
        self.effects = EffectManager(self.config.seed + 271)
        self.random = Random(self.config.seed)
        self.graph: WeightedGraph | None = None
        self.map_metadata: MapMetadata | None = None
        self.player: PlayerState | None = None
        self.ai: AIPlayer | None = None
        self.turn_number = 1
        self.current_player = "player"
        self.selected_algorithm = self.config.algorithm
        self.selected_difficulty = self.config.difficulty
        self.hovered_node: int | None = None
        self.selected_node: int | None = None
        self.active_event: GameEvent | None = None
        self.stats = GameplayStats()
        self.show_debug = False
        self.paused = False
        self.game_over = False
        self.winner = ""
        self.last_result_text = ""
        self.elapsed_time = 0.0
        self.ai_finish_timer = 0.0
        self.nodes_screen_cache: dict[int, tuple[float, float]] = {}
        self.optimal_path: list[int] = []
        self.ai_path: list[int] = []
        self.preview_path: list[int] = []
        self.preview_signature: tuple[int, int, str, str, float] | None = None
        self.node_font = pygame.font.SysFont("georgia", 14, bold=True)
        self.info_font = pygame.font.SysFont("georgia", 18)
        self.hud_font = pygame.font.SysFont("georgia", 15, bold=True)
        self.title_font = pygame.font.SysFont("georgia", 42, bold=True)
        self.footprint: list[str] = []
        self.start_new_game()

    def start_new_game(self) -> None:
        """Generate a new balanced map and reset the match state."""

        self.config.difficulty = self.selected_difficulty
        self.config.algorithm = self.selected_algorithm
        profile = self.config.difficulty_profile()
        self.config.map_width = profile.map_width
        self.config.map_height = profile.map_height
        generator = MountainMapGenerator(profile, self.config.seed + profile.map_seed_bias)
        self.graph, self.map_metadata = generator.build()
        self.player = PlayerState("Player", self.map_metadata.base_a_node)
        self.ai = AIPlayer("AI", self.map_metadata.base_b_node, algorithm=self.selected_algorithm)
        self.turn_number = 1
        self.current_player = "player"
        self.selected_node = self.player.node_id
        self.hovered_node = None
        self.active_event = None
        self.show_debug = self.config.show_debug
        self.paused = False
        self.game_over = False
        self.winner = ""
        self.elapsed_time = 0.0
        self.ai_finish_timer = 0.0
        self.optimal_path = []
        self.ai_path = []
        self.nodes_screen_cache.clear()
        self.weather = WeatherSystem(self.config.seed)
        self.events = EventSystem(self.config.seed + 99)
        self.stats = GameplayStats()
        self._refresh_optimal_costs()
        self._plan_ai_route()
        self.effects.reset()
        self.center_on_map()

    def _refresh_optimal_costs(self) -> None:
        """Compute the optimal cost to the summit for both players."""

        if self.graph is None or self.map_metadata is None or self.player is None or self.ai is None:
            return
        result_a = run_algorithm(self.graph, self.player.node_id, self.map_metadata.summit_node, "Uniform Cost Search", cost_fn=self._effective_edge_cost)
        result_b = run_algorithm(self.graph, self.ai.node_id, self.map_metadata.summit_node, "Uniform Cost Search", cost_fn=self._effective_edge_cost)
        self.player.optimal_cost = result_a.total_path_cost
        self.ai.optimal_cost = result_b.total_path_cost
        self.map_metadata.optimal_cost_a = result_a.total_path_cost
        self.map_metadata.optimal_cost_b = result_b.total_path_cost
        self.optimal_path = result_a.final_path[:]

    def center_on_node(self, node_id: int) -> None:
        """Move the camera to a node position."""

        if self.graph is None:
            return
        node = self.graph.nodes[node_id]
        origin_x = self.config.screen_width / 2
        origin_y = 120
        x, y = iso_to_screen(node.x, node.y, origin_x, origin_y)
        self.camera.follow(self.config.screen_width / 2 - x, self.config.screen_height / 2 - y)

    def center_on_map(self) -> None:
        """Center the complete mountain map in the playable viewport."""

        if self.graph is None:
            return
        center_x = (self.config.map_width - 1) / 2
        center_y = (self.config.map_height - 1) / 2
        origin_x = self.config.screen_width / 2
        origin_y = 120
        x, y = iso_to_screen(center_x, center_y, origin_x, origin_y)
        # Leave clear space for the left-hand player and AI panels.
        self.camera.follow(self.config.screen_width / 2 + 60 - x, self.config.screen_height / 2 - y + 34)
        self.camera.x = self.camera.target_x
        self.camera.y = self.camera.target_y

    def _plan_ai_route(self) -> None:
        """Ask the AI to compute a route to the summit."""

        if self.graph is None or self.ai is None or self.map_metadata is None:
            return
        result = self.ai.plan_route(self.graph, self.map_metadata.summit_node, cost_fn=self._effective_edge_cost)
        self.stats.algorithm_execution_time += result.execution_time
        self.ai_path = result.final_path[:]

    def _effective_edge_cost(self, edge) -> int:
        """Return the terrain-based movement cost for an edge."""

        return edge.cost

    def handle_event(self, event: pygame.event.Event) -> None:
        """Handle a pygame event."""

        if event.type == pygame.QUIT:
            self.running = False
            return
        if event.type == pygame.KEYDOWN:
            self._handle_keydown(event.key)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            self._handle_mouse_button(event.pos, event.button)

    def _handle_keydown(self, key: int) -> None:
        """Handle keyboard controls for camera, menus, and movement."""

        if key == pygame.K_ESCAPE:
            if self.state == "menu" and self.menu_view == "settings":
                self.menu_view = "main"
                return
            if self.state == "game_over":
                self.state = "menu"
                self.menu_view = "main"
                self.paused = False
                self.game_over = False
                return
            if self.state == "playing":
                self.paused = True
                self.state = "pause"
                return
            if self.state == "pause":
                self.paused = False
                self.state = "playing"
                return
        if key == pygame.K_g:
            self.show_debug = not self.show_debug
        if key == pygame.K_F5:
            self.save_current_game()
        if key == pygame.K_F9:
            self.load_latest_save()
        if self.state == "menu":
            if self.menu_view == "settings":
                return
            if key == pygame.K_RETURN:
                self._begin_selected_match()
            elif key == pygame.K_LEFT:
                self.menu_state.algorithm_index = (self.menu_state.algorithm_index - 1) % len(ALGORITHMS)
                self.selected_algorithm = self.menu_state.algorithm
            elif key == pygame.K_RIGHT:
                self.menu_state.algorithm_index = (self.menu_state.algorithm_index + 1) % len(ALGORITHMS)
                self.selected_algorithm = self.menu_state.algorithm
            elif key == pygame.K_UP:
                self.menu_state.difficulty_index = (self.menu_state.difficulty_index - 1) % len(DIFFICULTIES)
                self.selected_difficulty = self.menu_state.difficulty
            elif key == pygame.K_DOWN:
                self.menu_state.difficulty_index = (self.menu_state.difficulty_index + 1) % len(DIFFICULTIES)
                self.selected_difficulty = self.menu_state.difficulty
            return
        if self.state == "game_over" and key == pygame.K_RETURN:
            self._begin_selected_match()
            return
        if key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
            self.camera.set_zoom(self.camera.target_zoom + 0.05)
        if key in (pygame.K_MINUS, pygame.K_KP_MINUS):
            self.camera.set_zoom(self.camera.target_zoom - 0.05)
        if self.state == "playing" and not self.paused and self.player and self.graph:
            self._handle_turn_controls(key)

    def _begin_selected_match(self) -> None:
        """Apply the current menu selections and start a new game."""

        self.selected_algorithm = self.menu_state.algorithm
        self.selected_difficulty = self.menu_state.difficulty
        self.start_new_game()
        self.state = "playing"
        self.paused = False
        self.menu_view = "main"

    def _handle_turn_controls(self, key: int) -> None:
        """Handle movement commands for the human player."""

        if self.graph is None or self.player is None:
            return
        node = self.graph.nodes[self.player.node_id]
        candidate = None
        if key in (pygame.K_UP, pygame.K_w):
            candidate = self._neighbor_in_direction(node, 0, -1)
        elif key in (pygame.K_DOWN, pygame.K_s):
            candidate = self._neighbor_in_direction(node, 0, 1)
        elif key in (pygame.K_LEFT, pygame.K_a):
            candidate = self._neighbor_in_direction(node, -1, 0)
        elif key in (pygame.K_RIGHT, pygame.K_d):
            candidate = self._neighbor_in_direction(node, 1, 0)
        elif key == pygame.K_SPACE:
            self.confirm_selected_move()
            return
        if candidate is not None:
            self.selected_node = candidate

    def _neighbor_in_direction(self, node: Node, dx: int, dy: int) -> int | None:
        """Find a reachable neighboring node in a grid direction."""

        if self.graph is None:
            return None
        best = None
        for neighbor, edge in self.graph.neighbors(node.node_id):
            if edge.blocked:
                continue
            neighbor_node = self.graph.nodes[neighbor]
            if (neighbor_node.x - node.x, neighbor_node.y - node.y) == (dx, dy):
                best = neighbor
                break
        return best

    def _handle_mouse_button(self, position: tuple[int, int], button: int) -> None:
        """Handle clicks on the map and UI buttons."""

        if self.state == "menu":
            self._handle_menu_click(position)
            return
        if self.state == "pause":
            self._handle_pause_click(position)
            return
        if self.state == "game_over":
            self._handle_game_over_click(position)
            return
        if self.state != "playing" or self.paused:
            return
        if button == 1:
            node_id = self.node_at_screen_position(position)
            if node_id is not None:
                self.selected_node = node_id
                self.confirm_selected_move()
        elif button == 4:
            self.camera.set_zoom(self.camera.target_zoom + 0.05)
        elif button == 5:
            self.camera.set_zoom(self.camera.target_zoom - 0.05)

    def _handle_menu_click(self, position: tuple[int, int]) -> None:
        """Handle interactions in the main menu."""

        buttons = self.menu.build_settings_menu(self.menu_state) if self.menu_view == "settings" else self.menu.build_main_menu(self.menu_state)
        for button in buttons:
            if not button.rect.collidepoint(position):
                continue
            if button.action == "start":
                self._begin_selected_match()
            elif button.action == "cycle_algorithm":
                self.menu_state.algorithm_index = (self.menu_state.algorithm_index + 1) % len(ALGORITHMS)
                self.selected_algorithm = self.menu_state.algorithm
            elif button.action == "cycle_difficulty":
                self.menu_state.difficulty_index = (self.menu_state.difficulty_index + 1) % len(DIFFICULTIES)
                self.selected_difficulty = self.menu_state.difficulty
            elif button.action == "settings":
                self.menu_view = "settings"
            elif button.action == "toggle_optimal_path":
                self.menu_state.show_optimal_path = not self.menu_state.show_optimal_path
            elif button.action == "toggle_terrain_costs":
                self.menu_state.show_terrain_costs = not self.menu_state.show_terrain_costs
            elif button.action == "toggle_node_labels":
                self.menu_state.show_node_labels = not self.menu_state.show_node_labels
            elif button.action == "back_to_main":
                self.menu_view = "main"
            elif button.action == "exit":
                self.running = False

    def _handle_pause_click(self, position: tuple[int, int]) -> None:
        """Handle interactions in the pause menu."""

        buttons = self.menu.build_pause_menu()
        for button in buttons:
            if not button.rect.collidepoint(position):
                continue
            if button.action == "resume":
                self.paused = False
                self.state = "playing"
            elif button.action == "restart":
                self._begin_selected_match()
            elif button.action == "settings":
                self.state = "menu"
                self.paused = False
                self.menu_view = "settings"
            elif button.action == "menu":
                self.state = "menu"
                self.paused = False
                self.menu_view = "main"
            elif button.action == "quit":
                self.running = False

    def _handle_game_over_click(self, position: tuple[int, int]) -> None:
        """Handle interactions on the game-over screen."""

        for button in self._build_game_over_buttons():
            if not button.rect.collidepoint(position):
                continue
            if button.action == "restart":
                self._begin_selected_match()
            elif button.action == "menu":
                self.state = "menu"
                self.menu_view = "main"
                self.paused = False
                self.game_over = False
            elif button.action == "quit":
                self.running = False

    def node_at_screen_position(self, position: tuple[int, int]) -> int | None:
        """Translate a mouse click into a node selection."""

        if self.graph is None:
            return None
        for node_id, coords in self.nodes_screen_cache.items():
            x, y = coords
            rect = pygame.Rect(x - 18, y - 10, 36, 24)
            if rect.collidepoint(position):
                return node_id
        return None

    def update(self, dt: float) -> None:
        """Advance the simulation by a delta time."""

        if self.paused or self.state != "playing":
            self.camera.update(dt)
            return
        self._update_hover_state()
        weather_changed = self.weather.maybe_change(self.config.difficulty_profile().weather_frequency)
        if weather_changed:
            self.preview_signature = None
            self._plan_ai_route()
        self.effects.update(dt, self.weather.state, self.config.screen_width, self.config.screen_height)
        if self.graph is not None and self.turn_number % 3 == 0:
            event = self.events.maybe_trigger(self.graph, self.config.difficulty_profile().event_frequency, self.turn_number)
            if event:
                self.active_event = event
                self.stats.events_triggered += 1
                self._plan_ai_route()
                self.effects.mark_path(self.ai.chosen_path if self.ai else [], PATH_AI)
                if self.player:
                    self.player.recalculations += 1
                if self.ai:
                    self.ai.recalculations += 1
        self.animations.update(dt)
        self.elapsed_time += dt
        self.camera.update(dt)
        self._maybe_complete_turns(dt)
        self._check_victory()
        self.stats.turns = self.turn_number
        self.stats.wrong_decisions = (self.player.wrong_decisions if self.player else 0) + (self.ai.wrong_decisions if self.ai else 0)
        self.stats.recalculations = (self.player.recalculations if self.player else 0) + (self.ai.recalculations if self.ai else 0)

    def _update_hover_state(self) -> None:
        """Track the node under the mouse cursor and refresh route preview."""

        if self.graph is None or self.player is None:
            self.hovered_node = None
            self.preview_path = []
            self.preview_signature = None
            return
        hovered = self.node_at_screen_position(pygame.mouse.get_pos())
        signature = (self.player.node_id, hovered if hovered is not None else -1, self.selected_algorithm, self.weather.state.name, self.weather.state.cost_modifier)
        if signature == self.preview_signature:
            return
        self.hovered_node = hovered
        self._refresh_preview_path(signature)

    def _refresh_preview_path(self, signature: tuple[int, int, str, str, float]) -> None:
        """Recalculate the route preview for the current hover target."""

        if self.graph is None or self.player is None or self.hovered_node is None:
            self.preview_path = []
            self.preview_signature = None
            return
        result = run_algorithm(self.graph, self.player.node_id, self.hovered_node, self.selected_algorithm, cost_fn=self._effective_edge_cost)
        self.preview_path = result.final_path
        self.preview_signature = signature

    def _maybe_complete_turns(self, dt: float) -> None:
        """Advance the AI or the human depending on the active turn."""

        if self.player is not None and self.ai is not None and self.player.finished and not self.ai.finished:
            self.current_player = "ai"
            self.ai_finish_timer -= dt
            if self.ai_finish_timer <= 0.0:
                self.ai_take_turn()
                self.ai_finish_timer = 0.35
            return
        if self.player is not None and self.ai is not None and self.ai.finished:
            self.current_player = "player"
            return
        if self.current_player == "ai":
            self.ai_take_turn()

    def confirm_selected_move(self) -> None:
        """Commit the currently selected node as the player's move."""

        if self.graph is None or self.player is None or self.selected_node is None or self.player.finished:
            return
        if self.selected_node == self.player.node_id:
            return
        target_info = TERRAIN_CATALOG.get(self.graph.nodes[self.selected_node].terrain)
        if target_info is not None and not target_info.walkable:
            self.player.wrong_decisions += 1
            return
        next_node = self.selected_node
        edge = self.graph.get_edge(self.player.node_id, next_node)
        if edge is None:
            if self.preview_path and self.preview_path[0] == self.player.node_id and self.preview_path[-1] == self.selected_node and len(self.preview_path) > 1:
                next_node = self.preview_path[1]
                edge = self.graph.get_edge(self.player.node_id, next_node)
            else:
                self.player.wrong_decisions += 1
                return
        try:
            self.player.step_to(self.graph, next_node, cost_override=self._effective_edge_cost(edge))
            self.turn_number += 1
            self.current_player = "ai"
            self.selected_node = next_node
            self.effects.mark_path(self.player.visited_nodes[-8:], PATH_PLAYER)
            self._plan_ai_route()
        except ValueError:
            self.player.wrong_decisions += 1

    def ai_take_turn(self) -> None:
        """Advance the AI one step along its planned route."""

        if self.graph is None or self.ai is None or self.map_metadata is None:
            return
        if self.ai.node_id == self.map_metadata.summit_node:
            return
        if not self.ai.chosen_path or self.ai.current_route_index >= len(self.ai.chosen_path) - 1:
            self._plan_ai_route()
        if not self.ai.chosen_path:
            return
        next_index = min(self.ai.current_route_index + 1, len(self.ai.chosen_path) - 1)
        next_node = self.ai.chosen_path[next_index]
        edge = self.graph.get_edge(self.ai.node_id, next_node)
        if edge is None:
            self.ai.recalculations += 1
            self._plan_ai_route()
            return
        try:
            self.ai.step_to(self.graph, next_node, cost_override=self._effective_edge_cost(edge))
            self.ai.current_route_index = next_index
            self.turn_number += 1
            self.current_player = "player"
            self.effects.mark_path(self.ai.visited_nodes[-8:], PATH_AI)
            self._plan_ai_route()
        except ValueError:
            self.ai.recalculations += 1
            self._plan_ai_route()

    def _check_victory(self) -> None:
        """Finish only after both climbers reach the summit, by lower cost."""

        if self.graph is None or self.map_metadata is None or self.player is None or self.ai is None:
            return
        self.player.finished = self.player.node_id == self.map_metadata.summit_node
        self.ai.finished = self.ai.node_id == self.map_metadata.summit_node
        if not (self.player.finished and self.ai.finished):
            return
        if self.player.travel_cost < self.ai.travel_cost:
            self._finish_game("Player")
        elif self.ai.travel_cost < self.player.travel_cost:
            self._finish_game("AI")
        else:
            self._finish_game("Draw")

    def _finish_game(self, winner: str) -> None:
        """Freeze the game and populate final statistics."""

        self.winner = winner
        self.game_over = True
        self.state = "game_over"
        self.player.finished = True
        self.ai.finished = True
        self.player.victory = winner == "Player"
        self.ai.victory = winner == "AI"
        self.player.final_cost = self.player.travel_cost
        self.ai.final_cost = self.ai.travel_cost
        avg = (self.player.travel_cost + self.ai.travel_cost) / max(1, self.turn_number)
        self.stats.average_movement_cost = avg
        self.last_result_text = "Both climbers reached the summit; the lowest travel cost wins."

    def draw(self) -> None:
        """Render the current frame."""

        if self.state == "menu":
            self._draw_menu()
        elif self.state == "playing":
            self._draw_gameplay()
        elif self.state == "pause":
            self._draw_gameplay()
            self._draw_pause_overlay()
        elif self.state == "game_over":
            self._draw_gameplay()
            self._draw_game_over()
        pygame.display.flip()

    def _draw_menu(self) -> None:
        """Draw the main menu."""

        self.ui.draw_gradient_background(self.display)
        title = self.title_font.render(self.config.title, True, WHITE)
        self.display.blit(title, (96, 76))
        subtitle = self.ui.font_body.render("Strategy, AI, Graph Theory, and Dynamic Route Planning", True, GOLD)
        self.display.blit(subtitle, (98, 132))
        if self.menu_view == "settings":
            buttons = self.menu.build_settings_menu(self.menu_state)
        else:
            buttons = self.menu.build_main_menu(self.menu_state)
        self.ui.draw_button_list(self.display, buttons, pygame.mouse.get_pos())
        if self.menu_view == "settings":
            self.ui.draw_info_panel(self.display, 92, 548, 560, "Settings", [
                "Show Optimal Path (On/Off)",
                "Show Terrain Costs (On/Off)",
                "Show Node Labels (On/Off)",
                "Press Esc or Back to return",
            ])
        else:
            self.ui.draw_info_panel(self.display, 92, 548, 560, "Project Overview", [
                "Balanced human vs AI summit race",
                "Weighted graph with dynamic weather and events",
                f"Selected algorithm: {self.menu_state.algorithm}",
                f"Selected difficulty: {self.menu_state.difficulty}",
            ])

    def _draw_gameplay(self) -> None:
        """Draw the in-game isometric view and panels."""

        self.display.fill((20, 26, 36))
        self.effects.draw_background(self.display)
        self._draw_world()
        self._draw_path_overlays()
        self.effects.draw_trails(self.display, self.nodes_screen_cache)
        self._draw_side_panels()
        self._draw_hud()
        self._draw_hover_details()
        self.effects.draw_foreground(self.display)
        if self.show_debug:
            self._draw_debug_overlay()

    def _draw_world(self) -> None:
        """Draw the isometric terrain, edges, and characters."""

        if self.graph is None:
            return
        origin_x = self.config.screen_width / 2 + self.camera.x
        origin_y = 120 + self.camera.y
        self.nodes_screen_cache.clear()
        for edge in self.graph.all_edges():
            if edge.start > edge.end:
                continue
            start = self.graph.nodes[edge.start]
            end = self.graph.nodes[edge.end]
            sx, sy = iso_to_screen(start.x, start.y, origin_x, origin_y)
            ex, ey = iso_to_screen(end.x, end.y, origin_x, origin_y)
            self._draw_edge((sx, sy), (ex, ey), edge)
        nodes = sorted(self.graph.nodes.values(), key=lambda node: node.x + node.y)
        for node in nodes:
            sx, sy = iso_to_screen(node.x, node.y, origin_x, origin_y)
            self.nodes_screen_cache[node.node_id] = (sx, sy)
            self._draw_tile(node, sx, sy)
        self._draw_route_preview(origin_x, origin_y)
        self._draw_players(origin_x, origin_y)

    def _draw_path_overlays(self) -> None:
        """Render the player path, AI path, and optimal route overlays."""

        if self.graph is None:
            return
        origin_x = self.config.screen_width / 2 + self.camera.x
        origin_y = 120 + self.camera.y
        overlays: list[tuple[list[int], tuple[int, int, int], int, int]] = []
        if self.player and len(self.player.visited_nodes) > 1:
            overlays.append((self.player.visited_nodes, PATH_PLAYER, 180, 4))
        if self.ai and len(self.ai.visited_nodes) > 1:
            overlays.append((self.ai.visited_nodes, PATH_AI, 170, 4))
        if self.menu_state.show_optimal_path and self.optimal_path and len(self.optimal_path) > 1:
            overlays.append((self.optimal_path, PATH_OPTIMAL, 140, 5))
        if self.ai_path and len(self.ai_path) > 1:
            overlays.append((self.ai_path, PATH_DESTINATION, 130, 4))
        if self.preview_path and len(self.preview_path) > 1:
            overlays.append((self.preview_path, GOLD, 220, 4))
        for node_path, color, alpha, width in overlays:
            points = []
            for node_id in node_path:
                node = self.graph.nodes[node_id]
                sx, sy = iso_to_screen(node.x, node.y, origin_x, origin_y)
                points.append((int(sx), int(sy - 12)))
            if len(points) < 2:
                continue
            overlay = pygame.Surface(self.display.get_size(), pygame.SRCALPHA)
            pygame.draw.lines(overlay, (*color, alpha), False, points, width)
            for point in points:
                pygame.draw.circle(overlay, (*color, alpha), point, 4)
            self.display.blit(overlay, (0, 0))

    def _draw_route_preview(self, origin_x: float, origin_y: float) -> None:
        """Draw the live path preview for the hovered node."""

        if self.graph is None or len(self.preview_path) < 2:
            return
        points: list[tuple[int, int]] = []
        for node_id in self.preview_path:
            node = self.graph.nodes[node_id]
            sx, sy = iso_to_screen(node.x, node.y, origin_x, origin_y)
            points.append((int(sx), int(sy - 14)))
        if len(points) >= 2:
            pygame.draw.lines(self.display, PATH_OPTIMAL, False, points, 5)
            for point in points:
                pygame.draw.circle(self.display, GOLD, point, 5)

    def _draw_edge(self, start: tuple[float, float], end: tuple[float, float], edge) -> None:
        """Draw a graph edge with blocked and active styling."""

        color = PATH_BLOCKED if edge.blocked else LIGHT
        width = 6 if edge.terrain == "Bridge" else 4
        shadow = (12, 14, 18)
        pygame.draw.line(self.display, shadow, (start[0] + 2, start[1] + 2), (end[0] + 2, end[1] + 2), width + 1)
        pygame.draw.line(self.display, color, start, end, width)

    def _draw_tile(self, node: Node, sx: float, sy: float) -> None:
        """Draw a diamond-shaped tile for a graph node."""

        info = TERRAIN_CATALOG[node.terrain]
        height = 10 + min(24, max(0, node.elevation) * 2)
        points = [
            (sx, sy - TILE_HEIGHT / 2),
            (sx + TILE_WIDTH / 2, sy),
            (sx, sy + TILE_HEIGHT / 2),
            (sx - TILE_WIDTH / 2, sy),
        ]
        bottom_points = [(x, y + height) for x, y in points]
        fill = info.color
        if node.is_summit:
            fill = GOLD
        elif node.is_base_a or node.is_base_b:
            fill = BLUE if node.is_base_a else RED
        left_face = [points[3], points[0], bottom_points[0], bottom_points[3]]
        right_face = [points[0], points[1], bottom_points[1], bottom_points[0]]
        top_face = points
        shadow = tuple(max(0, channel - 48) for channel in fill)
        highlight = tuple(min(255, int(channel * 1.15) + 10) for channel in fill)
        pygame.draw.polygon(self.display, shadow, left_face)
        pygame.draw.polygon(self.display, tuple(max(0, c - 32) for c in fill), right_face)
        pygame.draw.polygon(self.display, fill, top_face)
        pygame.draw.polygon(self.display, highlight, top_face, width=2)
        pygame.draw.polygon(self.display, (255, 255, 255), top_face, width=1)
        if node.node_id == self.selected_node:
            pygame.draw.polygon(self.display, PATH_HOVER, points, width=3)
        if node.node_id == self.hovered_node:
            pygame.draw.polygon(self.display, (255, 238, 120), points, width=3)
        if self.menu_state.show_terrain_costs:
            cost_text = self.node_font.render(str(info.cost) if info.cost is not None else "X", True, BLACK)
            text_rect = cost_text.get_rect(center=(sx, sy - 3))
            self.display.blit(cost_text, text_rect)
        if self.menu_state.show_node_labels:
            if node.is_summit:
                label = self.info_font.render("Summit", True, BLACK)
                self.display.blit(label, label.get_rect(center=(sx, sy + 16)))
            elif node.is_base_a or node.is_base_b or node.node_id in {self.selected_node, self.hovered_node}:
                label = self.node_font.render(node.label, True, BLACK)
                self.display.blit(label, label.get_rect(center=(sx, sy + 14)))
        elif node.terrain in {"Forest", "River", "Snow"}:
            tint = tuple(min(255, c + 20) for c in fill)
            pygame.draw.circle(self.display, tint, (int(sx), int(sy - 2)), 2)
        if node.is_summit:
            self._draw_summit_flag(sx, sy)

    def _draw_summit_flag(self, sx: float, sy: float) -> None:
        """Draw a visible flag on the summit node."""

        pole_bottom = (int(sx), int(sy - 20))
        pole_top = (int(sx), int(sy - 58))
        pygame.draw.line(self.display, (80, 60, 44), pole_bottom, pole_top, 3)
        flag_points = [
            (pole_top[0], pole_top[1]),
            (pole_top[0] + 20, pole_top[1] + 6),
            (pole_top[0], pole_top[1] + 12),
        ]
        pygame.draw.polygon(self.display, (230, 74, 62), flag_points)
        pygame.draw.polygon(self.display, WHITE, flag_points, 1)

    def _draw_players(self, origin_x: float, origin_y: float) -> None:
        """Draw the player and AI markers."""

        if self.graph is None or self.player is None or self.ai is None:
            return
        for node_id, color, radius in ((self.player.node_id, PATH_PLAYER, 14), (self.ai.node_id, PATH_AI, 14)):
            node = self.graph.nodes[node_id]
            sx, sy = iso_to_screen(node.x, node.y, origin_x, origin_y)
            bob = int(4 * math.sin(self.elapsed_time * 5.2 + node_id * 0.7))
            pulse = int(2 * (1 + math.sin(self.elapsed_time * 8.0 + node_id)))
            pygame.draw.circle(self.display, tuple(max(0, c - 50) for c in color), (int(sx), int(sy - 16 + bob)), radius + 4 + pulse, 1)
            pygame.draw.circle(self.display, color, (int(sx), int(sy - 18 + bob)), radius)
            pygame.draw.circle(self.display, (255, 255, 255), (int(sx), int(sy - 18 + bob)), radius + 2, 1)
            pygame.draw.circle(self.display, WHITE, (int(sx), int(sy - 18 + bob)), radius, 2)

    def _draw_side_panels(self) -> None:
        """Draw player and AI information panels."""

        if self.player is None or self.ai is None or self.graph is None or self.map_metadata is None:
            return
        left = pygame.Rect(MARGIN, 88, PANEL_WIDTH, 250)
        right = pygame.Rect(MARGIN, 352, PANEL_WIDTH, 250)
        self.ui.panel(self.display, left, "Player Panel")
        self.ui.panel(self.display, right, "AI Panel")
        player_lines = [
            f"Position: {self.player.node_id}",
            f"Visited: {len(self.player.visited_nodes)}",
            f"Travel Cost: {self.player.travel_cost}",
            f"Remaining Estimate: {max(0, self.player.optimal_cost - self.player.travel_cost)}",
            f"Energy: {self.player.energy}",
            f"Current Terrain: {self.graph.nodes[self.player.node_id].terrain}",
        ]
        ai_lines = [
            f"Position: {self.ai.node_id}",
            f"Visited: {len(self.ai.visited_nodes)}",
            f"Current Cost: {self.ai.travel_cost}",
            f"Estimated Remaining: {max(0, self.ai.optimal_cost - self.ai.travel_cost)}",
            f"Algorithm: {self._short_algorithm_name(self.ai.algorithm)}",
            f"Thinking Time: {self.ai.thinking_time:.4f}s",
        ]
        self.ui.draw_text_block(self.display, left.x + 14, left.y + 42, player_lines)
        self.ui.draw_text_block(self.display, right.x + 14, right.y + 42, ai_lines)

    def _preview_path_cost(self) -> int | None:
        """Return the current preview path cost if one exists."""

        if self.graph is None or len(self.preview_path) < 2:
            return None
        total = 0
        for start, end in zip(self.preview_path, self.preview_path[1:]):
            edge = self.graph.get_edge(start, end)
            if edge is None:
                return None
            total += self._effective_edge_cost(edge)
        return round_path_cost(total)

    def _draw_hover_details(self) -> None:
        """Show the terrain and exact movement cost for the hovered tile."""

        if self.graph is None or self.hovered_node is None:
            return
        node = self.graph.nodes[self.hovered_node]
        info = TERRAIN_CATALOG[node.terrain]
        lines = [
            f"Node: {node.label} ({node.node_id})",
            f"Terrain: {info.name}",
            f"Terrain cost: {info.cost if info.cost is not None else 'Blocked'}",
        ]
        if self.player is not None:
            edge = self.graph.get_edge(self.player.node_id, node.node_id)
            if edge is None:
                lines.append("Move from player: use highlighted route")
            elif edge.blocked:
                lines.append("Move from player: blocked")
            else:
                lines.append(f"Move from player: {self._effective_edge_cost(edge)}")

        mouse_x, mouse_y = pygame.mouse.get_pos()
        width = 260
        height = 32 + 24 * len(lines) + 18
        x = int(clamp(mouse_x + 18, MARGIN, self.config.screen_width - width - MARGIN))
        y = int(clamp(mouse_y + 18, MARGIN, self.config.screen_height - height - MARGIN))
        self.ui.draw_info_panel(self.display, x, y, width, "Tile Details", lines)

    def _preview_next_step_text(self) -> str:
        """Summarize the next step in the preview path."""

        if self.graph is None or len(self.preview_path) < 2:
            return "-"
        return self.graph.nodes[self.preview_path[1]].terrain

    def _draw_hud(self) -> None:
        """Draw the top and bottom HUD strips."""

        if self.player is None or self.ai is None or self.map_metadata is None:
            return
        hud_x = PANEL_WIDTH + MARGIN
        hud_width = self.config.screen_width - (2 * PANEL_WIDTH) - (4 * MARGIN)
        hud_rect = pygame.Rect(hud_x, MARGIN, hud_width, 88)
        self.ui.panel(self.display, hud_rect, "HUD")
        top_line = self.ui.font_body.render(
            f"Weather: {self.weather.state.name}   |   Algorithm: {self._short_algorithm_name(self.selected_algorithm)}   |   Turn: {self.turn_number}",
            True,
            WHITE,
        )
        self.display.blit(top_line, (hud_rect.x + 16, hud_rect.y + 32))
        second_line = self.ui.font_small.render(
            f"Goal: Reach Summit   |   Player Cost: {self.player.travel_cost}   |   AI Cost: {self.ai.travel_cost}",
            True,
            GOLD,
        )
        self.display.blit(second_line, (hud_rect.x + 16, hud_rect.y + 58))
        footer = pygame.Rect(hud_x, self.config.screen_height - 42, hud_width, 26)
        pygame.draw.rect(self.display, MID, footer, border_radius=9)
        footer_text = self.ui.font_small.render(
            f"Optimal costs balanced at start: A={self.map_metadata.optimal_cost_a} B={self.map_metadata.optimal_cost_b}",
            True,
            WHITE,
        )
        self.display.blit(footer_text, footer_text.get_rect(center=footer.center))

    def _short_algorithm_name(self, algorithm: str) -> str:
        """Return a compact algorithm label for the HUD."""

        mapping = {
            "Breadth First Search": "BFS",
            "Uniform Cost Search": "UCS",
            "Greedy Best First Search": "Greedy",
            "A*": "A*",
        }
        return mapping.get(algorithm, algorithm)

    def _draw_hud_chip(self, center_x: int, y: int, label: str, value: str, color: tuple[int, int, int] = WHITE) -> None:
        """Draw a compact two-line HUD field centered on a column."""

        label_surface = self.hud_font.render(label, True, color)
        value_surface = self.ui.font_small.render(value, True, WHITE)
        self.display.blit(label_surface, label_surface.get_rect(center=(center_x, y)))
        self.display.blit(value_surface, value_surface.get_rect(center=(center_x, y + 18)))

    def _draw_debug_overlay(self) -> None:
        """Draw graph diagnostics when debug mode is enabled."""

        if self.graph is None:
            return
        panel = pygame.Rect(self.config.screen_width - PANEL_WIDTH - MARGIN, 278, PANEL_WIDTH, 240)
        self.ui.panel(self.display, panel, "Debug Graph")
        lines = [
            f"Nodes: {len(self.graph.nodes)}",
            f"Edges: {sum(1 for _ in self.graph.all_edges())}",
            f"Weather Modifier: {self.weather.state.cost_modifier:.2f}",
            f"Visibility: {self.weather.state.visibility_modifier:.2f}",
            f"Active Event: {self.active_event.name if self.active_event else 'None'}",
        ]
        self.ui.draw_text_block(self.display, panel.x + 14, panel.y + 42, lines)
        if self.map_metadata is not None:
            extra = [
                f"Optimal A: {self.map_metadata.optimal_cost_a}",
                f"Optimal B: {self.map_metadata.optimal_cost_b}",
                f"Current AI Route: {len(self.ai.chosen_path) if self.ai else 0} nodes",
            ]
            self.ui.draw_text_block(self.display, panel.x + 14, panel.y + 152, extra)

    def _draw_pause_overlay(self) -> None:
        """Draw the pause menu overlay."""

        overlay = pygame.Surface((self.config.screen_width, self.config.screen_height), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        self.display.blit(overlay, (0, 0))
        title = self.title_font.render("Paused", True, WHITE)
        self.display.blit(title, title.get_rect(center=(self.config.screen_width // 2, 200)))
        buttons = self.menu.build_pause_menu()
        self.ui.draw_button_list(self.display, buttons, pygame.mouse.get_pos())

    def _draw_game_over(self) -> None:
        """Draw the post-game results screen."""

        overlay = pygame.Surface((self.config.screen_width, self.config.screen_height), pygame.SRCALPHA)
        overlay.fill((4, 8, 12, 224))
        self.display.blit(overlay, (0, 0))
        title = self.title_font.render(f"Winner: {self.winner}", True, GOLD)
        self.display.blit(title, title.get_rect(center=(self.config.screen_width // 2, 140)))
        if self.player and self.ai:
            margin = 36
            gap = 20
            top = 220
            button_band = 110
            panel_height = max(340, self.config.screen_height - top - button_band)
            total_width = self.config.screen_width - (margin * 2) - (gap * 2)
            side_width = max(240, int(total_width * 0.24))
            center_width = max(360, total_width - (side_width * 2))
            if side_width * 2 + center_width > total_width:
                center_width = max(320, total_width - (side_width * 2))
            left = pygame.Rect(margin, top, side_width, panel_height)
            center = pygame.Rect(left.right + gap, top, center_width, panel_height)
            right = pygame.Rect(center.right + gap, top, side_width, panel_height)
            self.ui.panel(self.display, left, "Player Results")
            self.ui.panel(self.display, center, "Route Comparison")
            self.ui.panel(self.display, right, "AI Results")

            player_opt_cost = self.player.optimal_cost
            player_actual_cost = self.player.travel_cost
            ai_opt_cost = self.ai.optimal_cost
            ai_actual_cost = self.ai.travel_cost
            player_efficiency = self._efficiency_percentage(player_actual_cost, player_opt_cost)
            ai_efficiency = self._efficiency_percentage(ai_actual_cost, ai_opt_cost)
            player_actual_nodes = len(self.player.visited_nodes)
            ai_actual_nodes = len(self.ai.visited_nodes)

            self.ui.draw_text_block(
                self.display,
                left.x + 16,
                left.y + 48,
                [
                    f"Actual travel cost: {player_actual_cost}",
                    f"Optimal travel cost: {player_opt_cost}",
                    f"Route nodes visited: {player_actual_nodes}",
                    f"Wrong decisions: {self.player.wrong_decisions}",
                    f"Energy remaining: {self.player.energy}",
                    f"Efficiency vs optimal: {player_efficiency}%",
                    f"Final terrain: {self.graph.nodes[self.player.node_id].terrain}",
                ],
                WHITE,
                24,
            )
            self.ui.draw_text_block(
                self.display,
                right.x + 16,
                right.y + 48,
                [
                    f"Actual travel cost: {ai_actual_cost}",
                    f"Optimal travel cost: {ai_opt_cost}",
                    f"Route nodes visited: {ai_actual_nodes}",
                    f"Algorithm: {self._short_algorithm_name(self.ai.algorithm)}",
                    f"Thinking time: {self.ai.thinking_time:.4f}s",
                    f"Recalculations: {self.ai.recalculations}",
                    f"AI efficiency vs optimal: {ai_efficiency}%",
                ],
                WHITE,
                24,
            )

            comparison_rows = [
                ("Player actual vs optimal", player_actual_cost, player_opt_cost, PATH_PLAYER, PATH_OPTIMAL),
                ("AI actual vs optimal", ai_actual_cost, ai_opt_cost, PATH_AI, PATH_DESTINATION),
            ]
            max_value = max(player_actual_cost, player_opt_cost, ai_actual_cost, ai_opt_cost, 1)
            bar_top = center.y + 58
            row_stride = 132
            for index, (label, actual, optimal, actual_color, optimal_color) in enumerate(comparison_rows):
                row_y = bar_top + index * row_stride
                self.ui.draw_text_block(self.display, center.x + 16, row_y, [label], GOLD, 20)
                self._draw_comparison_bar(center.x + 16, row_y + 30, center.width - 32, actual, optimal, max_value, actual_color, optimal_color)

        buttons = self._build_game_over_buttons()
        self.ui.draw_button_list(self.display, buttons, pygame.mouse.get_pos())
        hint = self.ui.font_small.render("Enter: Restart | Esc: Main Menu", True, WHITE)
        self.display.blit(hint, hint.get_rect(center=(self.config.screen_width // 2, self.config.screen_height - 18)))

    def _build_game_over_buttons(self) -> list[Button]:
        """Build action buttons shown on the game-over screen."""

        button_width = 220
        button_height = 44
        gap = 20
        total_width = button_width * 3 + gap * 2
        start_x = (self.config.screen_width - total_width) // 2
        y = self.config.screen_height - 74
        return [
            Button("Restart", pygame.Rect(start_x, y, button_width, button_height), "restart", True),
            Button("Main Menu", pygame.Rect(start_x + button_width + gap, y, button_width, button_height), "menu"),
            Button("Quit", pygame.Rect(start_x + (button_width + gap) * 2, y, button_width, button_height), "quit"),
        ]

    def _efficiency_percentage(self, actual_cost: int, optimal_cost: int) -> int:
        """Return a percentage score comparing actual route cost to optimal cost."""

        if actual_cost <= 0 or optimal_cost <= 0:
            return 0
        return max(0, min(100, round((optimal_cost / actual_cost) * 100)))

    def _draw_comparison_bar(
        self,
        x: int,
        y: int,
        width: int,
        actual_cost: int,
        optimal_cost: int,
        max_cost: int,
        actual_color: tuple[int, int, int],
        optimal_color: tuple[int, int, int],
    ) -> None:
        """Draw a compact two-bar comparison for actual and optimal costs."""

        bar_height = 18
        background = pygame.Rect(x, y, width, bar_height * 2 + 12)
        pygame.draw.rect(self.display, (24, 29, 38), background, border_radius=10)
        pygame.draw.rect(self.display, LIGHT, background, width=1, border_radius=10)
        actual_width = max(12, int(width * (actual_cost / max_cost)))
        optimal_width = max(12, int(width * (optimal_cost / max_cost)))
        pygame.draw.rect(self.display, actual_color, pygame.Rect(x, y, actual_width, bar_height), border_radius=8)
        pygame.draw.rect(self.display, optimal_color, pygame.Rect(x, y + bar_height + 8, optimal_width, bar_height), border_radius=8)
        labels = [
            (f"Actual {actual_cost}", WHITE, y + 1),
            (f"Optimal {optimal_cost}", WHITE, y + bar_height + 9),
        ]
        for text, color, text_y in labels:
            label = self.ui.font_small.render(text, True, color)
            self.display.blit(label, (x + 8, text_y))

    def save_current_game(self) -> None:
        """Persist the active match to disk."""

        if not self.player or not self.ai or not self.graph:
            return
        blocked = {f"{start}-{end}": edge.blocked for edge in self.graph.all_edges() for start, end in [(edge.start, edge.end)] if start < end}
        snapshot = SaveSnapshot(
            turn=self.turn_number,
            current_player=self.current_player,
            weather=self.weather.state,
            active_event=self.active_event,
            player=self.player,
            ai=self.ai,
            blocked_edges=blocked,
            difficulty=self.selected_difficulty,
            algorithm=self.selected_algorithm,
            seed=self.config.seed,
        )
        save_game("mountain_trail_save.json", snapshot)

    def load_latest_save(self) -> None:
        """Reload a previously saved match if present."""

        path = save_directory() / "mountain_trail_save.json"
        if not path.exists():
            return
        data = load_game(path)
        self.selected_difficulty = data.get("difficulty", self.selected_difficulty)
        self.selected_algorithm = data.get("algorithm", self.selected_algorithm)
        self.menu_state.algorithm_index = ALGORITHMS.index(self.selected_algorithm)
        self.menu_state.difficulty_index = DIFFICULTIES.index(self.selected_difficulty)
        self.start_new_game()
        self.turn_number = data.get("turn", self.turn_number)
        self.current_player = data.get("current_player", self.current_player)
        if self.player and self.ai and self.graph:
            player_data = data.get("player", {})
            ai_data = data.get("ai", {})
            self.player.node_id = player_data.get("node_id", self.player.node_id)
            self.ai.node_id = ai_data.get("node_id", self.ai.node_id)
            self.player.travel_cost = player_data.get("travel_cost", self.player.travel_cost)
            self.ai.travel_cost = ai_data.get("travel_cost", self.ai.travel_cost)
            self.player.visited_nodes = player_data.get("visited_nodes", self.player.visited_nodes)
            self.ai.visited_nodes = ai_data.get("visited_nodes", self.ai.visited_nodes)
            self.player.energy = player_data.get("energy", self.player.energy)
            self.ai.energy = ai_data.get("energy", self.ai.energy)
            self.player.recalculations = player_data.get("recalculations", self.player.recalculations)
            self.ai.recalculations = ai_data.get("recalculations", self.ai.recalculations)
            self.player.wrong_decisions = player_data.get("wrong_decisions", self.player.wrong_decisions)
            self.ai.wrong_decisions = ai_data.get("wrong_decisions", self.ai.wrong_decisions)
            self.player.optimal_cost = player_data.get("optimal_cost", self.player.optimal_cost)
            self.ai.optimal_cost = ai_data.get("optimal_cost", self.ai.optimal_cost)
            self.active_event = None
            blocked = data.get("blocked_edges", {})
            for key, is_blocked in blocked.items():
                start_str, end_str = key.split("-")
                edge = self.graph.get_edge(int(start_str), int(end_str))
                if edge is not None:
                    edge.blocked = bool(is_blocked)
                    edge.cost = 999 if is_blocked else edge.cost
                    reverse = self.graph.get_edge(edge.end, edge.start)
                    if reverse is not None:
                        reverse.blocked = bool(is_blocked)
                        reverse.cost = 999 if is_blocked else reverse.cost
            weather_data = data.get("weather", {})
            self.weather.state.name = weather_data.get("name", self.weather.state.name)
            self.weather.state.cost_modifier = weather_data.get("cost_modifier", self.weather.state.cost_modifier)
            self.weather.state.visibility_modifier = weather_data.get("visibility_modifier", self.weather.state.visibility_modifier)
            self.weather.state.event_bias = weather_data.get("event_bias", self.weather.state.event_bias)
        self.state = "playing"
        self.paused = False

    def run(self) -> None:
        """Start the game loop."""

        self.state = "menu"
        while self.running:
            dt = self.clock.tick(self.config.fps) / 1000.0
            for event in pygame.event.get():
                self.handle_event(event)
            keys = pygame.key.get_pressed()
            self._handle_continuous_input(keys, dt)
            self.update(dt)
            self.draw()
        pygame.quit()

    def _handle_continuous_input(self, keys: pygame.key.ScancodeWrapper, dt: float) -> None:
        """Support smooth camera movement and menu actions."""

        camera_speed = 420 * dt
        if self.state == "playing" and not self.paused:
            if keys[pygame.K_LEFT]:
                self.camera.x += camera_speed
            if keys[pygame.K_RIGHT]:
                self.camera.x -= camera_speed
            if keys[pygame.K_UP]:
                self.camera.y += camera_speed
            if keys[pygame.K_DOWN]:
                self.camera.y -= camera_speed
        self.camera.x = clamp(self.camera.x, -520, 520)
        self.camera.y = clamp(self.camera.y, -320, 320)
