"""Scratch-only ground hooks used by rehearse.py (not part of install.py).

They model the two street-bake changes the return needs besides heights:

* tiles(): an east column of ground tiles, x 336…432, for the two tile rows
  the route crosses. surfaces.OUTER stops at x 336, and about 96 m of the
  route (Vrázova east end, Svornosti) lies beyond it.
* uses_layers(tile): build every tile the return touches from the extended
  layers (make_layers) instead of the district-only layers, as the
  DriveLinks tiles already are. Without it the bake's area audit fails.
* extend(layers): grass for the east tiles outside the paving.

They are one way to close the hole; the #324 join fix may choose another.
"""
from functools import lru_cache

import numpy as np

EAST_TILES = [(336, -240, 432, -48), (336, -48, 432, 144)]


def tiles():
    return list(EAST_TILES)


@lru_cache(maxsize=1)
def _area():
    import json
    import shapely as sh
    from . import terrain
    m = terrain.mask_geojson()['features'][0]['geometry']
    return sh.from_geojson(json.dumps(m))


def uses_layers(tile):
    import shapely as sh
    return bool(sh.intersects(sh.box(*tile), _area()))


def extend(layers):
    import shapely as sh
    from surfaces import STEP
    east = sh.union_all([sh.box(*t) for t in EAST_TILES])
    hard = sh.union(layers['road'], layers['sidewalk'], grid_size=STEP)
    extra = sh.difference(sh.set_precision(east, STEP), hard, grid_size=STEP)
    out = dict(layers)
    out['grass'] = sh.union(layers['grass'], extra, grid_size=STEP)
    return out
