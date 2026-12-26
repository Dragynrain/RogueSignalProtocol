#!/usr/bin/env python3
"""
Playtest captures for GUI review.

Stages scenes through the game's own rendering pipeline in a hidden window
(the screenshot and trailer staging: TrailerDriver in capture_trailer_footage.py)
and writes PNGs plus measurements, so map readability can be checked without
playing by hand. User data is sandboxed, so nothing of the player's own
progress is read or changed.

Scenes:
    crowded     a room with seven enemies, pickups and nodes moved next to the
                player, movement arrows; full frame, a zoom round the player
                and grayscale copies (also run at compact tile size)
    fog         remembered floor, unexplored and visible floor in networks 1-3,
                with their mean brightness (luma 0-255) in metrics.json
    targeting   a Logic Bomb aimed at a wall: range and blast zones, cursor
    conditions  every condition at once and critical CPU: halo, conditions row
    capacity    upgraded CPU and heat maximums: status bar colours
    explosion   explosions at the right and bottom edges of the map view
    help        every help page
    settings    the Settings menu
    perf        frame times: first crowded frame with an empty texture cache,
                warm frames, preload time, first frame after a cache clear

Run from the repo root:
    .venv/Scripts/python.exe scripts/playtest_captures.py [--out DIR] [--only SCENE ...]
"""

import argparse
import json
import logging
import os
import random
import shutil
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tcod  # noqa: E402
import tcod.sdl.render  # noqa: E402
from capture_trailer_footage import (  # noqa: E402
    REPO_ROOT,
    FrameClock,
    TrailerDriver,
    open_window,
)

from rsp.core import loop  # noqa: E402
from rsp.core.config import GameConfig, GameSettings  # noqa: E402
from rsp.core.engine import GameEngine  # noqa: E402
from rsp.core.file_paths import use_sandbox_data_directory  # noqa: E402
from rsp.entities.base import Position  # noqa: E402
from rsp.rendering.core import GameRenderer  # noqa: E402
from rsp.rendering.tiles import TileManager  # noqa: E402

SCENES = [
    "crowded",
    "compact",
    "fog",
    "targeting",
    "conditions",
    "capacity",
    "explosion",
    "help",
    "settings",
    "perf",
]


def luma(pixels: np.ndarray) -> float:
    """Mean brightness (Rec. 709 luma, 0-255) of an RGB block."""
    p = pixels.astype(float)
    return float((0.2126 * p[..., 0] + 0.7152 * p[..., 1] + 0.0722 * p[..., 2]).mean())


class Rig:
    """One hidden window and tile manager; keeps a copy of each presented frame."""

    def __init__(self, out: Path, size=(1920, 1080), ui_scale="normal"):
        self.out = out
        self.size = size
        self.settings = GameSettings()
        self.settings.graphics_mode = "graphics"
        self.settings.show_achievement_popups = False
        self.settings.ui_scale = ui_scale
        self.context = open_window(self.settings, size)
        self.console = tcod.console.Console(GameConfig.SCREEN_WIDTH, GameConfig.SCREEN_HEIGHT)
        self.tiles = TileManager(self.context, self.settings)
        self.clock = FrameClock()
        self.clock.install()
        self.frame = None
        self.capture = True  # off while timing, since reading pixels back is slow
        present = tcod.sdl.render.Renderer.present
        rig = self

        def keep_and_present(renderer):
            if rig.capture:
                rig.frame = np.asarray(renderer.read_pixels())[..., :3].copy()
            return present(renderer)

        tcod.sdl.render.Renderer.present = keep_and_present

    @property
    def tile(self) -> int:
        return self.tiles.tile_width

    def start(self, seed: int, level: int = 1) -> TrailerDriver:
        """A fresh run standing in a good room of the given network."""
        random.seed(seed)
        np.random.seed(seed)
        game = GameEngine(settings=self.settings, load_save=False)
        game.tile_manager = self.tiles
        renderer = GameRenderer(self.settings, tile_manager=self.tiles, context=self.context)
        driver = TrailerDriver(
            game, renderer, self.console, self.context, None, sys.maxsize, self.clock
        )
        if game.dialogue_state.is_active():
            game.dialogue_state.close()
        driver.enter_network(level)
        driver.take_position(False)
        return driver

    def save(self, name: str, crop=None) -> Image.Image:
        image = Image.fromarray(self.frame)
        if crop:
            image = image.crop(crop)
        image.save(self.out / f"{name}.png")
        return image


def bring_pickups_close(driver: TrailerDriver, per_kind: int = 2) -> None:
    """Move a few of the level's pickups and nodes onto free tiles in view."""
    game_map = driver.game.game_map
    px, py = driver._player_pos()
    spots = [
        (px + dx, py + dy)
        for r in range(1, 5)
        for dx in range(-r, r + 1)
        for dy in range(-r, r + 1)
        if max(abs(dx), abs(dy)) == r
        and abs(dy) <= 4
        and driver.walkable(px + dx, py + dy)
        and not driver._occupied(px + dx, py + dy)
        and driver._player_sees(px + dx, py + dy)
    ]
    stores = (
        game_map.cpu_recovery_nodes,
        game_map.permanent_upgrades,
        game_map.code_hacks,
        game_map.exploit_pickups,
        game_map.cooling_nodes,
    )
    for store in stores:
        for key in list(store)[:per_kind]:
            if not spots:
                return
            store[spots.pop(0)] = store.pop(key)


def crowd(driver: TrailerDriver) -> list:
    kinds = ("patrol", "patrol", "patrol", "hunter", "inhibitor", "admin", "scanner")
    return [e for e in (driver.cast(kind, 2, 6) for kind in kinds) if e]


def crowded(rig: Rig, metrics: dict, tag: str) -> None:
    driver = rig.start(1)
    bring_pickups_close(driver)
    enemies = crowd(driver)
    driver.advance_turns(1, hold=1)
    for enemy in enemies[:2]:
        driver._force_aware(enemy)
    driver.render_frames(2)
    t = rig.tile
    rig.save(f"crowded_{tag}").convert("L").save(rig.out / f"crowded_{tag}_gray.png")
    game = driver.game
    camera = driver.renderer.graphics_renderer._calculate_camera_offset(game.player, game)
    cx, cy = (game.player.x - camera.x) * t, (game.player.y - camera.y + 1) * t
    zoom = rig.save(
        f"crowded_{tag}_zoom", (max(0, cx - 6 * t), max(0, cy - 4 * t), cx + 7 * t, cy + 5 * t)
    )
    zoom.convert("L").save(rig.out / f"crowded_{tag}_zoom_gray.png")
    metrics[f"crowded_{tag}"] = {"tile": t, "enemies": len(enemies)}


def fog(rig: Rig, metrics: dict) -> None:
    results = {}
    for level in (1, 2, 3):
        driver = rig.start(3, level=level)
        game, game_map = driver.game, driver.game.game_map
        px, py = driver._player_pos()
        # Explore a wide area around the player, but see only the near part
        for x in range(game_map.width):
            for y in range(game_map.height):
                if abs(x - px) < 12 and abs(y - py) < 9 and (x + y) % 3:
                    game_map.explored_tiles.add((x, y))
        driver.render_frames(1)
        t = rig.tile
        width, height = driver.renderer.graphics_renderer.viewport_size()
        camera = driver.renderer.graphics_renderer._calculate_camera_offset(game.player, game)
        groups = {"visible_floor": [], "remembered_floor": [], "unexplored": []}
        for vx in range(width):
            for vy in range(height):
                pos = Position(vx + camera.x, vy + camera.y)
                if not pos.is_valid(game_map.width, game_map.height):
                    continue
                if game_map.is_wall(pos) or game_map.is_blind_spot(pos):
                    continue
                if pos == game.player.position or any(e.position == pos for e in game.enemies):
                    continue
                block = rig.frame[(vy + 1) * t : (vy + 2) * t, vx * t : (vx + 1) * t]
                key = (pos.x, pos.y)
                if key in game.visible_tiles:
                    groups["visible_floor"].append(luma(block))
                elif key in game_map.explored_tiles:
                    groups["remembered_floor"].append(luma(block))
                else:
                    groups["unexplored"].append(luma(block))
        rig.save(f"fog_level{level}")
        results[level] = {
            name: round(float(np.median(values)), 1) if values else None
            for name, values in groups.items()
        }
    metrics["fog_median_luma"] = results


def targeting(rig: Rig, metrics: dict) -> None:
    driver = rig.start(5, level=2)
    game = driver.game
    game.player.inventory_manager.equipped_exploits = ["logic_bomb", "system_hop"]
    game.targeting_mode, game.targeting_exploit = True, "logic_bomb"
    p = game.player.position
    walls = [
        Position(p.x + dx, p.y + dy)
        for dx in range(-4, 5)
        for dy in range(-4, 5)
        if game.game_map.is_wall(Position(p.x + dx, p.y + dy))
    ]
    game.cursor_position = walls[0] if walls else p
    driver.render_frames(1)
    rig.save("targeting_logic_bomb")
    game.cursor_position = p  # the blast would hit the player: red cursor
    driver.render_frames(1)
    rig.save("targeting_logic_bomb_on_self")


def conditions(rig: Rig, metrics: dict) -> None:
    driver = rig.start(1)
    player = driver.game.player
    for key in player.temporary_effects:
        player.temporary_effects[key] = 9
    player.cpu = 20
    driver.game.game_state.threat_scan_turns = 5
    driver.render_frames(1)
    height = rig.size[1]
    rig.save("conditions_full")
    rig.save("conditions_bottom", (0, height * 45 // 50, rig.size[0], height))


def capacity(rig: Rig, metrics: dict) -> None:
    driver = rig.start(1)
    player = driver.game.player
    player.max_cpu, player.cpu = 200, 70
    player.max_heat, player.heat = 200, 70
    driver.render_frames(1)
    rig.save("capacity_status", (0, 0, rig.size[0] * 55 // 80, rig.size[1] * 2 // 50 + 4))


def explosion(rig: Rig, metrics: dict) -> None:
    driver = rig.start(5, level=2)
    game = driver.game
    width, height = driver.renderer.graphics_renderer.viewport_size()
    camera = driver.renderer.graphics_renderer._calculate_camera_offset(game.player, game)
    colors = [(255, 60, 60), (255, 200, 40), (120, 255, 255)]
    game.particle_system.create_death_explosion(camera.x + width - 1, camera.y + 3, colors)
    game.particle_system.create_death_explosion(camera.x + 5, camera.y + height - 1, colors)
    for frames, name in ((2, "early"), (4, "mid"), (6, "late")):
        driver.render_frames(frames)
        rig.save(f"explosion_{name}")


def help_pages(rig: Rig, metrics: dict) -> None:
    from rsp.ui.menu_help_graphics import GraphicalHelpMenu

    menu = GraphicalHelpMenu(rig.context, rig.tiles)
    menu._build_pages()
    for i in range(len(menu.pages)):
        menu.current_page = i
        rig.console.clear()
        menu.render(rig.console)
        loop.render_with_sdl_background(rig.context, rig.console, None, menu.render_sprites)
        rig.save(f"help_page{i + 1}")


def settings_menu(rig: Rig, metrics: dict) -> None:
    from rsp.ui.menu_settings import SettingsMenu

    background = loop.MenuBackground(rig.context, rig.settings)
    background.reset_background_system()
    background._load_image_file(str(REPO_ROOT / "graphics" / "main_menu" / "main_menu_01.png"))
    menu = SettingsMenu(rig.settings, menu_background=background)
    rig.console.clear()
    menu.render(rig.console)
    loop.render_with_sdl_background(rig.context, rig.console, background)
    rig.save("settings")


def perf(rig: Rig, metrics: dict) -> None:
    driver = rig.start(1)
    bring_pickups_close(driver)
    crowd(driver)
    driver.advance_turns(1, hold=0)
    rig.capture = False
    times = {}

    def timed(name, action):
        t0 = time.perf_counter()
        action()
        times[name] = round((time.perf_counter() - t0) * 1000, 1)

    rig.tiles.texture_cache.clear()
    timed("cold_first_frame_ms", lambda: driver.render_frames(1))
    warm = []
    for _ in range(60):
        t0 = time.perf_counter()
        driver.render_frames(1)
        warm.append((time.perf_counter() - t0) * 1000)
    times["warm_frame_ms_median"] = round(float(np.median(warm)), 1)
    times["warm_frame_ms_max"] = round(float(np.max(warm)), 1)
    rig.tiles.texture_cache.clear()
    timed("preload_ms", rig.tiles.preload_common_tiles)
    timed("first_frame_after_preload_ms", lambda: driver.render_frames(1))
    rig.tiles.texture_cache.clear()
    timed("after_cache_clear_ms", lambda: driver.render_frames(1))
    rig.capture = True
    metrics["perf"] = times


def main():
    parser = argparse.ArgumentParser(description="Playtest captures for GUI review.")
    parser.add_argument("--out", default=str(REPO_ROOT / "playtest_captures"))
    parser.add_argument("--only", nargs="+", choices=SCENES, help="Scenes to take (default: all)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.ERROR, format="%(message)s")

    sandbox = Path(tempfile.mkdtemp(prefix="rsp_playtest_"))
    if not use_sandbox_data_directory(sandbox):
        sys.exit(f"Could not use sandbox data directory {sandbox}.")
    GameConfig.load_from_json()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    metrics: dict = {}
    rig = Rig(out)
    shoot = {
        "crowded": lambda: crowded(rig, metrics, "normal"),
        "compact": lambda: crowded(Rig(out, ui_scale="compact"), metrics, "compact"),
        "fog": lambda: fog(rig, metrics),
        "targeting": lambda: targeting(rig, metrics),
        "conditions": lambda: conditions(rig, metrics),
        "capacity": lambda: capacity(rig, metrics),
        "explosion": lambda: explosion(rig, metrics),
        "help": lambda: help_pages(rig, metrics),
        "settings": lambda: settings_menu(rig, metrics),
        "perf": lambda: perf(rig, metrics),
    }
    for scene in args.only or SCENES:
        shoot[scene]()
        print(f"  {scene}", flush=True)
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2))
    shutil.rmtree(sandbox, ignore_errors=True)
    # Force-exit past any lingering SDL/audio threads that block a clean return.
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
