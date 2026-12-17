#!/usr/bin/env python3
"""
Retake every promotional screenshot from the running game.

Renders each scene through the game's own pipeline at 3840x2160 in a hidden
window and writes it to docs/images/screenshots, under the names the README,
wiki, press kit and store metadata link to. User data is sandboxed, so nothing
of the player's own progress is read or changed. Staging (which room, which
enemies) is shared with the trailer: see TrailerDriver in
capture_trailer_footage.py.

Run, then rebuild the press kit thumbnails with scripts/build_presskit.py:
    .venv/Scripts/python.exe scripts/capture_screenshots.py [--only NAME ...]
"""

import argparse
import logging
import os
import random
import shutil
import sys
import tempfile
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

SIZE = (3840, 2160)
TITLE_ART = REPO_ROOT / "graphics" / "main_menu" / "main_menu_01.png"  # also the trailer's end card
# A plausible early collection, so the screen shows both states
SHOWN_ACHIEVEMENTS = {"first_blood", "crowd_control", "silent_assassin", "massacre"}


class Photographer:
    """One window, one scene after another."""

    def __init__(self, out_dir: Path):
        self.out_dir = out_dir
        self.settings = GameSettings()
        self.settings.graphics_mode = "graphics"
        self.settings.show_achievement_popups = False
        self.context = open_window(self.settings, SIZE)
        self.console = tcod.console.Console(GameConfig.SCREEN_WIDTH, GameConfig.SCREEN_HEIGHT)
        self.tiles = TileManager(self.context, self.settings)
        self.clock = FrameClock()
        self.clock.install()
        self._frame = None
        self._keep_presented_frames()

    def _keep_presented_frames(self) -> None:
        """Copy each frame just before it is shown: afterwards the back buffer
        holds an older one."""
        renderer_class = tcod.sdl.render.Renderer
        present = renderer_class.present

        def keep_and_present(renderer):
            self._frame = np.asarray(renderer.read_pixels())[..., :3].copy()
            return present(renderer)

        renderer_class.present = keep_and_present

    # --- taking and saving ------------------------------------------------

    def _save(self, name: str) -> None:
        pixels = self._frame
        path = self.out_dir / f"{name}.png"
        Image.fromarray(pixels).save(path, optimize=True)
        print(f"  {path.name} {pixels.shape[1]}x{pixels.shape[0]}", flush=True)

    def _shoot_game(self, name: str, driver: TrailerDriver) -> None:
        driver.render_frames(1)
        if self.settings.graphics_mode != "graphics":
            self._draw_console()
        self._save(name)

    def _draw_console(self) -> None:
        renderer = self.context.sdl_renderer
        renderer.draw_color = (0, 0, 0, 255)
        renderer.clear()
        renderer.copy(self.context.console_render.render(self.console))
        renderer.present()

    def _start(self, seed: int, level: int = 1, in_blind_spot: bool = False) -> TrailerDriver:
        """A fresh run, standing in a good room of the given network."""
        random.seed(seed)
        np.random.seed(seed)
        self.settings.graphics_mode = "graphics"
        game = GameEngine(settings=self.settings, load_save=False)
        game.tile_manager = self.tiles
        renderer = GameRenderer(self.settings, tile_manager=self.tiles, context=self.context)
        driver = TrailerDriver(
            game, renderer, self.console, self.context, None, sys.maxsize, self.clock
        )
        if game.dialogue_state.is_active():
            game.dialogue_state.close()
        driver.enter_network(level)
        driver.take_position(in_blind_spot)
        return driver

    # --- scenes -----------------------------------------------------------

    def title(self) -> None:
        background = loop.MenuBackground(self.context, self.settings)
        background.reset_background_system()
        background._load_image_file(str(TITLE_ART))
        menus = loop.initialize_game_systems(
            self.settings, self.context, background, None, self.tiles
        )
        menus["main_menu"].render(self.console)
        loop.render_with_sdl_background(self.context, self.console, background)
        self._save("title-screen")

    def gameplay(self, seed: int) -> None:
        """The same moment in both modes: patrols with their arrows, one hunter
        on the way."""
        driver = self._start(seed)
        for enemy_type in ("patrol", "patrol", "scanner", "bot", "firewall"):
            driver.cast(enemy_type, 5, 9)
        hunter = driver.cast("hunter", 5, 8)
        driver.advance_turns(1, hold=1)
        driver._force_aware(hunter)
        driver.advance_turns(1, hold=1)
        self._shoot_game("gameplay-graphics", driver)
        self.settings.graphics_mode = "glyph"
        self._shoot_game("gameplay-ascii", driver)
        self.settings.graphics_mode = "graphics"

    def explosion(self, seed: int) -> None:
        """A Logic Bomb from a blind spot takes out five bots."""
        driver = self._start(seed, level=2, in_blind_spot=True)
        game = driver.game
        game.player.inventory_manager.equipped_exploits = [
            "logic_bomb",
            "system_hop",
            "threat_scan",
        ]
        target = driver._blast_centre()
        for dx, dy in ((0, 0), (1, 1), (-1, 1), (1, -1), (-1, -1)):
            driver.spawn(target.x + dx, target.y + dy, "bot")
        driver.cast("firewall", 6, 9)
        driver.cast("patrol", 6, 9)
        driver.render_frames(2)
        game.exploit_system.execute_exploit("logic_bomb", target)
        driver.render_frames(5)
        self._shoot_game("explosion", driver)

    def final_gateway(self, seed: int) -> None:
        """Two steps from the last gateway, with hunters behind."""
        driver = self._start(seed, level=3)
        game = driver.game
        gateway = game.game_map.gateway
        for enemy in list(game.enemies):
            if enemy.position.grid_distance_to(gateway) < 10:
                game.enemy_manager.remove_enemy(enemy)
        spots = [
            Position(gateway.x + dx, gateway.y + dy)
            for dx in range(-3, 4)
            for dy in range(-3, 4)
            if max(abs(dx), abs(dy)) == 3
        ]
        spots = [s for s in spots if game.game_map.is_valid_position(s)]
        spots = [s for s in spots if game.game_map.has_line_of_sight(s, gateway)]
        game.player.position = max(
            spots, key=lambda s: (game.game_map._compute_fov_cached(s.x, s.y, 10)).sum()
        )
        game.player.cpu, game.player.heat, game.player.trace_level = 45, 62, 78
        for enemy_type in ("hunter", "hunter", "patrol"):
            # Not between you and the exit
            driver._force_aware(driver.cast(enemy_type, 3, 8, away_from=gateway))
        driver.advance_turns(1, hold=1)
        driver.render_frames(40)  # let the hit numbers fade
        self._shoot_game("final-gateway", driver)

    def achievements(self) -> None:
        from rsp.systems.achievements import AchievementManager
        from rsp.ui.menu_achievements import AchievementsMenu

        AchievementManager.load_unlocked_achievements(SHOWN_ACHIEVEMENTS)
        AchievementsMenu().render(self.console)
        self._draw_console()
        self._save("achievements")

    def help(self) -> None:
        from rsp.ui.menu_help_graphics import GraphicalHelpMenu

        menu = GraphicalHelpMenu(self.context, self.tiles)
        menu.render(self.console)
        loop.render_with_sdl_background(self.context, self.console, None, menu.render_sprites)
        self._save("help-controls")


def main():
    parser = argparse.ArgumentParser(description="Retake the promotional screenshots.")
    parser.add_argument("--out", default=str(REPO_ROOT / "docs" / "images" / "screenshots"))
    parser.add_argument(
        "--only",
        nargs="+",
        choices=["title", "gameplay", "explosion", "final_gateway", "achievements", "help"],
        help="Scenes to take (default: all)",
    )
    parser.add_argument("--seed", type=int, default=None, help="Try another map for game scenes")
    args = parser.parse_args()
    logging.basicConfig(level=logging.ERROR, format="%(message)s")

    sandbox = Path(tempfile.mkdtemp(prefix="rsp_screenshots_"))
    if not use_sandbox_data_directory(sandbox):
        sys.exit(f"Could not use sandbox data directory {sandbox}.")
    GameConfig.load_from_json()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    photographer = Photographer(out_dir)
    seeds = {"gameplay": 1, "explosion": 5, "final_gateway": 4}
    for scene in args.only or ["title", *seeds, "achievements", "help"]:
        shoot = getattr(photographer, scene)
        if scene in seeds:
            shoot(seeds[scene] if args.seed is None else args.seed)
        else:
            shoot()
    shutil.rmtree(sandbox, ignore_errors=True)
    # Force-exit past any lingering SDL/audio threads that block a clean return.
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
