"""
The FreeType font loader builds the glyph tileset without opening a window.

Every character the game draws must come out of the bundled font as a non-empty
tile of the requested size, or it shows up blank in glyph mode.
"""

import numpy as np
import pytest

from rsp.rendering.font_loader import load_truetype_font_custom
from rsp.utils.unicode import GameGlyphs

FONT = "KreativeSquare.ttf"


def _game_glyphs():
    """Single-character glyph constants the renderer uses."""
    return sorted(
        {
            value
            for name, value in vars(GameGlyphs).items()
            if name.isupper() and isinstance(value, str) and len(value) == 1 and value != " "
        }
    )


@pytest.fixture(scope="module")
def tileset():
    """The full default character set at the normal 64x64 tile size."""
    return load_truetype_font_custom(FONT, 64, 64)


def _ink(tileset, char):
    return int(tileset.get_tile(ord(char))[:, :, 3].sum())


def test_tiles_have_the_requested_size(tileset):
    assert tileset.tile_shape == (64, 64)
    small = load_truetype_font_custom(FONT, 16, 24, chars="@")
    assert small.tile_shape == (24, 16)
    assert small.get_tile(ord("@")).shape == (24, 16, 4)


def test_glyphs_are_white_with_alpha_from_the_font(tileset):
    tile = tileset.get_tile(ord("@"))
    inked = tile[:, :, 3] > 0
    assert inked.any()
    assert (tile[:, :, :3][inked] == 255).all()


def test_space_is_blank(tileset):
    assert _ink(tileset, " ") == 0


@pytest.mark.parametrize("char", list("ABCDEFGHIJKLMNOPQRSTUVWXYZ"))
def test_enemy_letters_are_drawn(tileset, char):
    assert _ink(tileset, char) > 0


def test_every_game_glyph_is_in_the_font(tileset):
    glyphs = _game_glyphs()
    assert len(glyphs) > 20
    missing = [f"U+{ord(c):04X}" for c in glyphs if _ink(tileset, c) == 0]
    assert missing == []


def test_movement_arrows_are_in_the_font(tileset):
    missing = [c for c in "→↘↓↙←↖↑↗·" if _ink(tileset, c) == 0]
    assert missing == []


def test_different_glyphs_look_different(tileset):
    a = tileset.get_tile(ord("A"))[:, :, 3]
    b = tileset.get_tile(ord("B"))[:, :, 3]
    assert not np.array_equal(a, b)
