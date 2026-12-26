"""
Halos are built the first time each sprite needs one, and a tile-size change
rebuilds them all. The silhouette fill was a PIL flood fill, about 10 ms a
sprite (most of a 200 ms first frame in a crowded room). The NumPy fill must
give exactly the same silhouettes, much faster.
"""

import glob
import time

import numpy as np
from PIL import Image, ImageDraw

from rsp.rendering.sprite_glow import filled_silhouette


def _pil_fill(mask):
    padded = np.pad(mask.astype(np.uint8) * 255, 1)
    image = Image.fromarray(padded).copy()
    ImageDraw.floodfill(image, (0, 0), 128)
    return (np.asarray(image) != 128)[1:-1, 1:-1]


def _sprites():
    files = sorted(glob.glob("graphics/rsp/*.png"))
    assert files
    for f in files:
        with Image.open(f) as im:
            yield f, np.asarray(im.convert("RGBA"))[..., 3] > 0


def test_same_silhouettes_as_the_flood_fill_on_every_sprite():
    for name, mask in _sprites():
        assert np.array_equal(filled_silhouette(mask), _pil_fill(mask)), name


def test_same_on_shapes_with_holes_and_diagonal_gaps():
    rng = np.random.default_rng(3)
    for _ in range(200):
        mask = rng.random((24, 24)) < rng.uniform(0.2, 0.7)
        assert np.array_equal(filled_silhouette(mask), _pil_fill(mask))
    ring = np.zeros((9, 9), bool)
    ring[2:7, 2:7] = True
    ring[3:6, 3:6] = False
    assert filled_silhouette(ring)[4, 4]  # enclosed hole is filled
    ring[2, 4] = False  # a gap lets the outside in
    assert not filled_silhouette(ring)[4, 4]


def test_faster_than_the_flood_fill():
    masks = [m for _, m in _sprites()][:20]
    t0 = time.perf_counter()
    for m in masks:
        _pil_fill(m)
    pil = time.perf_counter() - t0
    t0 = time.perf_counter()
    for m in masks:
        filled_silhouette(m)
    fast = time.perf_counter() - t0
    assert fast * 3 < pil


def test_startup_preloads_every_enemy_and_pickup_with_its_halo():
    """Only player, floor and wall were preloaded, so the first crowded room
    built a dozen sprites and halos in one frame."""
    import json
    from types import SimpleNamespace
    from unittest.mock import Mock

    from rsp.rendering.tiles import TileManager

    tm = TileManager.__new__(TileManager)
    with open("graphics_tiles.json", encoding="utf-8") as f:
        tm.tile_mappings = json.load(f)
    tm.settings = SimpleNamespace(graphics_mode="graphics")
    tm.get_tile = Mock(return_value=object())
    tm.get_glow = Mock(return_value=object())
    tm.preload_common_tiles()
    tiles = {c.args[0] for c in tm.get_tile.call_args_list}
    glows = {(c.args[0], c.kwargs.get("white", False)) for c in tm.get_glow.call_args_list}
    for enemy in tm.tile_mappings["enemies"]:
        if enemy.startswith("_"):
            continue
        assert enemy in tiles and (enemy, False) in glows and (enemy, True) in glows
    for item in tm.tile_mappings["items"]:
        if item.startswith("_"):
            continue
        assert item in tiles and (item, True) in glows
    assert {"player", "floor", "wall"} <= tiles and ("player", True) in glows
