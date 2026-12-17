"""
The player stands out as "you": a larger sprite, and a white ring on the floor
that nothing else on the map has.
"""

import json
from unittest.mock import Mock

import numpy as np
import pytest
from PIL import Image

from rsp.core.config import GameConfig, GameSettings
from rsp.entities.base import Colors, Position
from rsp.rendering.graphics import GraphicsMapRenderer
from rsp.rendering.player_ring import ring_alpha, ring_pixels, ring_rect, ring_size

with open("graphics_tiles.json", encoding="utf-8") as f:
    CONFIG = json.load(f)
RING = CONFIG["overlays"]["player_ring"]


def _mask(path):
    return np.asarray(Image.open(f"graphics/{path}").convert("RGBA"))[..., 3] > 128


def _other_sprites(key):
    for category in ("enemies", "items", "special"):
        for name, entry in CONFIG[category].items():
            if isinstance(entry, dict) and key in entry:
                yield name, entry[key]


class TestSprite:
    @pytest.mark.parametrize("key,size", [("file", 64), ("file_compact", 48)])
    def test_player_is_among_the_bigger_figures(self, key, size):
        """It covered 23% of its tile, as little as the smallest enemy."""
        mask = _mask(CONFIG["player"][key])
        assert mask.shape == (size, size)
        assert mask.mean() >= 0.38
        columns = np.nonzero(mask.any(axis=0))[0]
        assert columns[-1] - columns[0] + 1 >= size * 0.7

    @pytest.mark.parametrize("key", ["file", "file_compact"])
    def test_no_other_sprite_has_its_silhouette(self, key):
        """The style sheet's rule: no pair at 0.8 overlap or more."""
        player = _mask(CONFIG["player"][key])
        for name, path in _other_sprites(key):
            other = _mask(path)
            if other.shape != player.shape:
                continue  # old large art, not part of this set
            overlap = (player & other).sum() / (player | other).sum()
            assert overlap < 0.8, (name, overlap)

    @pytest.mark.parametrize("key,size", [("frames", 64), ("frames_compact", 48)])
    def test_idle_frames_share_the_outline_and_differ_inside(self, key, size):
        still = _mask(CONFIG["player"]["file" if size == 64 else "file_compact"])
        frames = [np.asarray(Image.open(f"graphics/{p}")) for p in CONFIG["player"][key]]
        assert all(((f[..., 3] > 128) == still).all() for f in frames)
        assert len({f.tobytes() for f in frames}) == 4

    @pytest.mark.parametrize("key", ["file", "file_compact"])
    def test_only_palette_colours(self, key):
        with open("docs/art/palette.json", encoding="utf-8") as f:
            ramps = [r for r in json.load(f).values() if isinstance(r, list)]
        allowed = {tuple(int(c[i : i + 2], 16) for i in (1, 3, 5)) for ramp in ramps for c in ramp}
        pixels = np.asarray(Image.open(f"graphics/{CONFIG['player'][key]}").convert("RGBA"))
        used = {tuple(int(v) for v in p[:3]) for p in pixels[pixels[..., 3] > 0]}
        assert used <= allowed


class TestRing:
    def test_ring_is_hollow_white_and_outlined(self):
        px = ring_pixels(64, RING)
        height, width = px.shape[:2]
        assert px[height // 2, width // 2, 3] == 0  # hollow
        white = (px[..., :3] == 255).all(axis=2) & (px[..., 3] == 255)
        dark = (px[..., :3].sum(axis=2) < 120) & (px[..., 3] > 0)
        assert white.any() and dark.any()
        rows = np.nonzero(white.any(axis=1))[0]
        assert width > 2 * (rows[-1] - rows[0])  # lies flat on the floor

    def test_ring_scales_in_whole_pixels(self):
        small, large = ring_pixels(64, RING), ring_pixels(128, RING)
        assert large.shape[0] == 2 * small.shape[0]
        assert (large == small.repeat(2, axis=0).repeat(2, axis=1)).all()

    @pytest.mark.parametrize("tile", [48, 64, 96, 128])
    def test_size_is_that_of_the_pixels(self, tile):
        height, width = ring_pixels(tile, RING).shape[:2]
        assert ring_size(tile, RING) == (width, height)

    def test_ring_is_centred_under_the_feet(self):
        x, y, w, h = ring_rect((640, 320, 64, 64), (90, 30), RING)
        assert x + w / 2 == 640 + 32
        assert 320 + 32 < y + h / 2 < 320 + 64

    def test_pulse_stays_bright_and_stops_with_reduced_motion(self):
        values = [ring_alpha(t / 10, RING, still=False) for t in range(40)]
        assert max(values) == 255 and 150 <= min(values) < 230
        assert {ring_alpha(t, RING, still=True) for t in range(5)} == {255}


@pytest.fixture
def drawn():
    """What the sprites layer draws, in order, for a player with an enemy beside."""
    from rsp.core.engine import GameEngine

    settings = GameSettings()
    settings.graphics_mode = "graphics"
    game = GameEngine(sound_manager=Mock(), settings=settings)
    game.enemy_manager.enemies.clear()
    p = game.player.position
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        spot = Position(p.x + dx, p.y + dy)
        if game.game_map.is_valid_position(spot):
            game.enemy_manager.spawn_enemy(spot, "hunter")
            break
    tm = Mock()
    tm.tile_width = tm.tile_height = 64
    tm.glow_margin = Mock(return_value=8)
    tm.tile_mappings = CONFIG
    tm.mood = lambda name: CONFIG["moods"][name]
    tm.is_tintable = Mock(return_value=False)
    names = {}
    tm.get_tile = lambda name, fail_silently=False: names.setdefault(name, Mock())
    tm.get_animated_tile = lambda name, t, x, y: tm.get_tile(name)
    tm.get_glow = lambda name, white=False: names.setdefault(f"glow {name}", Mock())
    ring = Mock()
    tm.get_player_ring = lambda: ring
    names["ring"] = ring
    context = Mock()
    context.sdl_renderer.output_size = (1920, 1080)
    renderer = GraphicsMapRenderer(tile_manager=tm, context=context, settings=settings)
    renderer.render_sprites_layer(game)
    labels = {id(v): k for k, v in names.items()}
    return [labels.get(id(c.args[0])) for c in context.sdl_renderer.copy.call_args_list]


def test_ring_lies_on_the_floor_under_every_figure(drawn):
    assert drawn.count("ring") == 1
    assert drawn.index("ring") < drawn.index("Hunter") < drawn.index("player")


def test_help_explains_the_ring():
    from rsp.ui.menu_help_graphics import GraphicalHelpMenu

    menu = GraphicalHelpMenu(Mock(), Mock())
    import tcod

    menu.render(tcod.console.Console(GameConfig.SCREEN_WIDTH, GameConfig.SCREEN_HEIGHT))
    lines = [t for page in menu.pages for _, _, t, _ in page["text_lines"]]
    assert any("White ring" in t and "you" in t.lower() for t in lines)


def test_ring_is_the_players_alone():
    assert tuple(RING["color"]) == tuple(Colors.PURE_WHITE)
