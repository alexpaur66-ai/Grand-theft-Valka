"""Shared site data for the Svornosti × Jindřicha Plachty corner (tasks 458–460).

Reads only osm-snapshot.json and the shipped projection; game axes are metres,
+X east, +Z north (Smichov/data/projection.py).
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'Smichov'))
from data.projection import xz  # noqa: E402

WAY = 49353987
GAME_ID = str(2 ** 45 + WAY)            # 35184421442819
SVORNOSTI, PLACHTY = 27889955, 25919746
OPPOSITE = (49354119, 49356960, 405090391)   # the other three corner houses


def snapshot():
    return json.loads((HERE / 'osm-snapshot.json').read_text(encoding='utf-8'))


def game(lonlat):
    e, n = xz(*lonlat)
    return (round(float(e), 3), round(float(n), 3))


def way_points(data, way_id):
    nodes = data['nodes']
    way = next(w for w in data['ways'] if w['id'] == way_id)
    return [game(nodes[str(r)]) for r in way['nodes']]


def outline(data=None):
    """Counter-clockwise ring (seen from above, +X east, +Z north), no repeated end point."""
    ring = way_points(data or snapshot(), WAY)
    if ring[0] == ring[-1]:
        ring = ring[:-1]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1]))
    return ring if area > 0 else ring[::-1]


def junction(data=None):
    data = data or snapshot()
    return game(data['nodes'][str(data['junction'])])
