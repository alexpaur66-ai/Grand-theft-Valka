"""Shared inputs for the south gardens of Na Konvářce (tasks 59-61).

© OpenStreetMap contributors via Protomaps, ODbL 1.0, see ../data/SURROUNDINGS.md.
Everything here reads committed, installed data. Nothing is written.

Stations run along the original south way 35184408235286 and the spur in
konvarce_grade.SPUR, starting at 0 m at the Pod Děvínem junction and facing
south, exactly as in the task-35 survey (Konvarce/frontage.py). Offsets are
metres from that centre line: positive to the west (the right of a driver
heading south, the uphill bank), negative to the east (the downhill side
with the pavement).
"""
from __future__ import annotations

from functools import cached_property
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parent
sys.path.insert(0, str(SMICHOV))

import numpy as np  # noqa: E402
import shapely as sh  # noqa: E402

from geometry import RES  # noqa: E402
from surfaces import layer, make_layers, polygon, south_hill_links  # noqa: E402
from Terminal.hillplots import PATHS  # noqa: E402
from Terminal.hillposts import centreline, movement_paths  # noqa: E402
from Konvarce.layer import read_pack, read_pg01, rectangles, Surface  # noqa: E402

# The task boundary (Astra, issue #7 comment 7774398172).
NORTH_Z = -1976.0
SOUTH_Z = -2135.0
AREA = sh.box(-45, SOUTH_Z, 65, NORTH_Z)

# The two survey windows (task 35, gaps.csv): left 29-81 plus 83-94 m split
# by one sample at 82 m, so 66 samples; right 94-150 m, 57 samples. Left of
# a driver facing south is east.
WINDOWS = {'east': (29.0, 94.0), 'west': (94.0, 150.0)}
SIDE = {'west': 1, 'east': -1}

# Clearances, the same values as the task 36-38 layer where one exists.
CLEAR = .3            # any footprint to a paving triangle (Konvarce CLEAR)
HOUSE_GAP = .9        # to mapped building footprints (Konvarce HOUSE_GAP)
OBSTACLE_GAP = .6     # any geometry to an installed collision box
BODY = .56            # player's body (Astra, issue #7 comment 7772614788)
PASSAGE = BODY + 2*.17  # 0.9 m, estimated turning allowance as in Konvarce
WALKER_GAP = .70      # to the walking lines of residents (as Terminal/hillposts.py)
LANE_GAP = 2.40       # to the moving-car lanes (as Terminal/hillposts.py)
APPROACH_GAP = .35    # to #111 links, slab walks and inferred approaches
FOREIGN_GAP = .10     # no vertex of another pack within this of a new footprint
SLAB_HALF = .46       # half width of the hillplots slab walks (Terminal/hillplots.py)
OTHER_PACKS = ('Smichov/Terminal', 'Smichov/Gardens', 'Smichov/Konvarce', 'Smichov/Fixtures',
               'Smichov/Foliage', 'Smichov/Bank', 'Smichov/Details', 'Smichov/Houses',
               'Smichov/Street', 'Smichov/Tactile', 'Architecture/Distance')

# The rendered copy of Ground.bytes in Street.bytes is the surface itself.
GROUND_BATCHES = ('grass', 'asphalt', 'sidewalk', 'gravel', 'setts', 'stone')

# Sight and turning space that Terminal/hillplots.py keeps clear: the turn
# to garage 35184422304182 and the view from the door of 35184422304126.
KEEP_CLEAR = ((((10, -2049), (14, -2041), (18.56, -2046.11)), 2.6),
              (((-23.61, -2029.49), (-10.89, -2023.62)), 1.13))


class Site:
    """Lazy views of the installed district around the two windows."""

    @cached_property
    def line(self):
        return centreline()

    def frame(self, station):
        """Point on the centre line, unit tangent (southwards) and unit west normal."""
        p = self.line.interpolate(station)
        a = self.line.interpolate(max(station-.75, 0))
        b = self.line.interpolate(min(station+.75, self.line.length))
        t = np.array([b.x-a.x, b.y-a.y])
        t /= np.linalg.norm(t)
        return np.array([p.x, p.y]), t, np.array([t[1], -t[0]])

    def point(self, station, offset):
        p, _, n = self.frame(station)
        return p + n*offset

    def station_offset(self, xz):
        xz = np.asarray(xz, float).reshape(-1, 2)
        s = sh.line_locate_point(self.line, sh.points(xz))
        out = []
        for st, q in zip(s, xz):
            p, _, n = self.frame(st)
            out.append((st, float((q-p) @ n)))
        return np.asarray(out)

    @cached_property
    def pg01(self):
        return read_pg01()

    @cached_property
    def ground(self):
        """Height of the installed ground (grass first, then paving) at plan points."""
        return Surface(np.concatenate([self.pg01[1], *self.pg01[0].values()]), AREA.buffer(10))

    @cached_property
    def paving(self):
        tri = np.concatenate(list(self.pg01[0].values())).astype(float)
        c = tri[:, :, [0, 2]].mean(1)
        x0, z0, x1, z1 = AREA.buffer(12).bounds
        tri = tri[(c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 1] > z0) & (c[:, 1] < z1)]
        polys = sh.polygons(tri[:, :, [0, 2]])
        return sh.union_all(polys[sh.area(polys) > 1e-9])

    @cached_property
    def walls(self):
        """Installed PG01 obstacle rows near the area (poles, trunks, plot edges)."""
        rows = self.pg01[2]
        shapes = rectangles(rows.tolist())
        keep = sh.intersects(shapes, AREA.buffer(15))
        return rows[keep], shapes[keep]

    @cached_property
    def installed(self):
        return sh.union_all(self.walls[1])

    @cached_property
    def buildings(self):
        return sh.union_all([polygon(f) for f in layer('buildings')+layer('parts')
                             if polygon(f).distance(AREA) < 20])

    @cached_property
    def movement(self):
        cars, walks = movement_paths()
        lines = [g for g in sh.get_parts(walks) if g.geom_type != 'Point']
        points = [g for g in sh.get_parts(walks) if g.geom_type == 'Point']
        return cars, sh.union_all(lines), sh.union_all(points) if points else sh.Point()

    @cached_property
    def links(self):
        """#111 paving links (two villa walks and one garage apron)."""
        return sh.union_all(list(south_hill_links()))

    @cached_property
    def slab_walks(self):
        return sh.union_all([sh.LineString(p).buffer(SLAB_HALF, cap_style='flat') for p in PATHS])

    @cached_property
    def keep_clear(self):
        return sh.union_all([sh.LineString(p).buffer(r) for p, r in KEEP_CLEAR])

    @cached_property
    def approaches(self):
        from buildings import City
        from gardens import plots
        return plots(City(), make_layers()['road'])[2].intersection(AREA.buffer(20))

    @cached_property
    def foreign(self):
        """Keep height and source for checking sill joints and overhead canopy."""
        pts, facade, canopy = [], [], []
        x0, z0, x1, z1 = AREA.buffer(5).bounds
        for name in OTHER_PACKS:
            for m in read_pack(RES.parent/f'{name}.bytes'):
                if name == 'Smichov/Street' and m['name'].split()[0] in GROUND_BATCHES:
                    continue
                v = m['positions']
                sel = (v[:, 0] > x0) & (v[:, 0] < x1) & (v[:, 2] > z0) & (v[:, 2] < z1)
                if sel.any():
                    pts.append(v[sel].astype(float))
                    trim = name == 'Smichov/Houses' and m['name'].endswith(' FacadeLime')
                    facade.append(np.full(len(pts[-1]), trim))
                    leaves = name == 'Smichov/Foliage' and m['name'].startswith('LeafCanopy_')
                    canopy.append(np.full(len(pts[-1]), leaves))
        return np.concatenate(pts), np.concatenate(facade), np.concatenate(canopy)

    @cached_property
    def foreign_tree(self):
        return sh.STRtree(sh.points(self.foreign[0][:, [0, 2]]))

    def foreign_inside(self, shape, gap=FOREIGN_GAP, *, doors=(), canopy_limit=None):
        ids = self.foreign_tree.query(shape, predicate='dwithin', distance=gap)
        pts, facade, canopy = self.foreign
        v = pts[ids]
        allowed = np.zeros(len(ids), bool)
        if canopy_limit is not None:
            allowed |= canopy[ids] & (v[:, 1] >= canopy_limit)
        for wall, normal, level in doors:
            delta = v[:, [0, 2]] - wall
            depth = delta @ normal
            side = np.abs(delta @ [normal[1], -normal[0]])
            h = v[:, 1] - level
            # Only the matching sill, side trim and overhead porch. No
            # exception for a post on the walking line or any other pack.
            sill = (abs(side-.68) < .002) & (abs(depth-.18) < .002) & (h <= .026) & (h >= -.256)
            jamb = (side > .51) & (depth <= .091)
            fittings = (side > .67) & (depth <= .176) & (h > 1.25)
            canopy = (depth <= .59) & (h > 2.25)
            allowed |= facade[ids] & (side < .75) & (depth > 0) & (sill | jamb | fittings | canopy)
        return int((~allowed).sum())

    @cached_property
    def scrub(self):
        """Mapped scrub and forest (game land cover). No new geometry may enter."""
        return sh.union_all([polygon(f) for f in layer('landuse')
                             if f['kind'] in ('forest', 'scrub', 'wood')
                             and polygon(f).distance(AREA) < 20])


    @cached_property
    def osm(self):
        """Residential land use and scrub from the reduced OSM extract (osm-extract.json)."""
        import json
        data = json.loads((HERE/'osm-extract.json').read_text(encoding='utf-8'))
        closed = [(w['tags'], sh.Polygon(w['xz'])) for w in data['ways']
                  if w['xz'][0] == w['xz'][-1] and len(w['xz']) > 3]
        residential = sh.union_all([g for t, g in closed if t.get('landuse') == 'residential'])
        scrub = sh.union_all([g for t, g in closed if t.get('natural') in ('scrub', 'wood')
                              or t.get('landuse') == 'forest'])
        return residential, scrub


def yaw_of(direction):
    """Degrees clockwise from north (+Z) for a plan direction (x, z)."""
    return math.degrees(math.atan2(direction[0], direction[1]))
