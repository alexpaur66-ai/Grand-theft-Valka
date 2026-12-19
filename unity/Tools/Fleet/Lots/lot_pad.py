"""Pavement for the OSM parking polygons, shaped like the other layer extensions.

Kept apart from lots.py so surfaces.make_layers can import it without pulling in
the Fleet placer (parking.py imports surfaces). Coordinates are district metres.
Data (c) OpenStreetMap contributors, ODbL 1.0. See SOURCE.md.
"""
import json
from functools import lru_cache
from pathlib import Path

import shapely as sh

HERE = Path(__file__).resolve().parent
LOTS = HERE / "lots.json"
STEP = .005   # same 5 mm plan grid as surfaces.py


def load():
    return json.loads(LOTS.read_text(encoding="utf-8"))["lots"]


def outline(lot):
    return sh.Polygon(lot["xz"])


@lru_cache(maxsize=1)
def _buildings():
    from surfaces import layer, polygon
    return sh.union_all([polygon(b) for b in layer("buildings") + layer("parts")])


def pavement(lot):
    """The mapped polygon, less anything already built on it."""
    return sh.difference(outline(lot), _buildings(), grid_size=STEP)


def extend(base):
    """Add the lot pavement to a make_layers() result.

    Same shape as DriveLinks.corridor.extend and surfaces.extend. Call it after
    them so the lots become asphalt in Ground.bytes. Lots that are not mapped
    inside the playable envelope are cut to it.
    """
    from surfaces import OUTER
    pad = sh.union_all([pavement(lot) for lot in load()], grid_size=STEP)
    pad = sh.intersection(pad, sh.set_precision(sh.box(*OUTER), STEP), grid_size=STEP)
    return dict(road=sh.union(base["road"], pad, grid_size=STEP),
                asphalt=sh.union(base["asphalt"], pad, grid_size=STEP),
                stone=base["stone"],
                sidewalk=sh.difference(base["sidewalk"], pad, grid_size=STEP),
                grass=sh.difference(base["grass"], pad, grid_size=STEP),
                gravel=sh.difference(base["gravel"], pad, grid_size=STEP))


@lru_cache(maxsize=None)
def active(tile):
    """True for ground tiles the lot pavement touches (street.tile_pieces must use the extended layers there)."""
    box = sh.box(*tile)
    return any(box.intersects(pavement(lot)) for lot in load())
