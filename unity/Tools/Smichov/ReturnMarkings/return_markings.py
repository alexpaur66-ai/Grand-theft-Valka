"""Street plates, zebra crossings and (optional) one-way signs for the Anděl return.

Tasks 461-463. Reads the pinned route contract of #324 (pinned.py) and the
clipped OSM evidence (osm-evidence.json), and writes layout.json: one row
per item with its position in project metres (+X east, +Z north), yaw
(0 = facing north, 90 = facing east, as fixtures.py), lidar ground height
and the OSM evidence behind it.

What is placed, and why only this:

* street plates: one red enamel plate per new street name on the route,
  showing the OSM `name` of the leg the driver turns into. Names are mapped
  data; the plate design, post and position are design choices.
* zebra crossings: only at nodes on a route leg tagged highway=crossing with
  crossing=zebra or crossing:markings=zebra (9 nodes).
* stop lines: none. No highway=stop, give_way or traffic_signals node is
  mapped on the route legs, so a stop line would assert an unverified rule.
* one-way entry (IP 4b) and no-entry (B 2) signs: built only with
  regulatory=True. They rest on OSM oneway=yes alone; nobody has checked the
  real signs, so they stay off by default.
* busway and destination-only ways at Lidická: no sign and no navigation
  through them; they are listed as navigation exclusions only.

  python3 -B return_markings.py           # writes layout.json
  python3 -B return_markings.py --check   # recomputes and compares

Map data (c) OpenStreetMap contributors, ODbL 1.0.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point, Polygon, shape

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
import pinned  # noqa: E402

ZEBRA_LENGTH = 3.60      # along the road, as markings.py
ZEBRA_BAR = .51          # bar width across the road, as markings.py
PLATE_Y = 2.39           # plate centre above the kerb, as fixtures.street_plates
PLATE_AFTER = 7.0        # m past the junction node along the new leg (design)
POST_FROM_KERB = .75     # m from the carriageway edge to the post (design)
SIGN_BEFORE = 4.0        # m before the far end for a no-entry sign (design)
POST_CLEAR_MIN = .5      # m, post to carriageway edge (design)
SIGN_INTO = 11.0         # m into the leg for an entry sign (design)
POST_RADIUS = .049       # collision half-size used for plates in fixtures.py
NAV_EXCLUDED = (992638337, 992638336)  # Lidická busway and destination-only way (#324)


def plate_width(name):
    return 1.42 if len(name) > 13 else 1.15  # fixtures.street_plates rule


def heading(dx, dz):
    return math.degrees(math.atan2(dx, dz)) % 360


def polar(yaw):
    a = math.radians(yaw)
    return math.sin(a), math.cos(a)


class Route:
    def __init__(self):
        self.best, shapes = pinned.route()
        self.line = LineString(shapes['centreline']['coordinates'])
        self.road = shape(shapes['road'])
        self.footway = shape(shapes['footway'])
        self.stone = shape(shapes['stone'])
        prof = np.array(pinned.profile())
        self.prof_s, self.prof_h = prof[:, 0], prof[:, 3]
        # Leg boundaries as stations on the pinned centreline.
        # Consecutive legs with one name (Nádražní is two OSM ways) form one street.
        s, self.legs = 0.0, []
        for leg in self.best['legs']:
            if self.legs and self.legs[-1][2]['name'] == leg['name']:
                a, b, first = self.legs[-1]
                self.legs[-1] = (a, b + leg['length_m'], dict(first, ways=first['ways'] + [leg['way']]))
            else:
                self.legs.append((s, s + leg['length_m'], dict(leg, ways=[leg['way']])))
            s += leg['length_m']

    def ground(self, x, z):
        s = self.line.project(Point(x, z))
        return float(np.interp(s, self.prof_s, self.prof_h))

    def direction(self, s):
        a = self.line.interpolate(max(s - 1.6, 0))
        b = self.line.interpolate(min(s + 1.6, self.line.length))
        return heading(b.x - a.x, b.y - a.y)

    def half_width(self, s, side):
        """Distance from the centreline to the carriageway edge, side +1 right."""
        p = self.line.interpolate(s)
        a, b = polar(self.direction(s))
        right = np.array([b, -a]) * side
        probe = LineString([(p.x, p.y), (p.x + right[0] * 15, p.y + right[1] * 15)])
        cut = probe.intersection(self.road)
        if cut.is_empty:
            return 0.0
        parts = getattr(cut, 'geoms', [cut])
        for g in parts:  # the piece that starts on the centreline
            if Point(p.x, p.y).distance(g) < .05:
                return g.length
        return 0.0

    def kerb_offset(self, start, end, side):
        """Median centreline-to-edge distance over the leg, away from its junctions."""
        ss = np.arange(start + 8, end - 8, 2.0)
        if len(ss) == 0:
            ss = [0.5 * (start + end)]
        vals = [self.half_width(s, side) for s in ss]
        return float(np.median([v for v in vals if v > 0] or [3.0]))

    def leg_at(self, s):
        for a, b, leg in self.legs:
            if a - 1e-6 <= s <= b + 1e-6:
                return a, b, leg
        return self.legs[-1]


def item(kind, x, z, yaw, route, **extra):
    row = {'kind': kind, 'x': round(x, 3), 'z': round(z, 3), 'yaw': round(yaw % 360, 3),
           'ground_lidar_m': round(route.ground(x, z), 3),
           's_m': round(route.line.project(Point(x, z)), 2)}
    row.update(extra)
    return row


def post_point(route, s, side=1):
    """A post POST_FROM_KERB beyond the carriageway edge on the given side."""
    p = route.line.interpolate(s)
    a, b = polar(route.direction(s))
    start, end, _ = route.leg_at(s)
    d = route.kerb_offset(start, end, side) + POST_FROM_KERB
    return p.x + b * d * side, p.y - a * d * side


def zebra_nodes(evidence):
    return [n for n in evidence['nodes'] if n['on_leg'] and n['tags'].get('highway') == 'crossing'
            and 'zebra' in (n['tags'].get('crossing'), n['tags'].get('crossing:markings'))]


def landing(route, s):
    """Zebra footprint extended 1.5 m onto both footways."""
    p = route.line.interpolate(s)
    a, b = polar(route.direction(s))
    right = np.array([b, -a])
    l, r = route.half_width(s, -1) + 1.5, route.half_width(s, +1) + 1.5
    c = np.array([p.x, p.y])
    return LineString([tuple(c - right * l), tuple(c + right * r)]).buffer(ZEBRA_LENGTH / 2, cap_style=2)


def search_post(route, s0, side, step, landings, taken, limit=14.0):
    """First station from s0 (stepping 0.5 m by `step` sign) with a clear post spot."""
    for k in range(int(limit / .5) + 1):
        s = s0 + step * .5 * k
        if not 0 < s < route.line.length:
            break
        x, z = post_point(route, s, side)
        p = Point(x, z)
        if not route.footway.contains(p) or route.road.contains(p):
            continue
        if p.distance(route.road.boundary) < POST_CLEAR_MIN:
            continue
        if any(l.contains(p) for l in landings) or any(p.distance(t) < 2.0 for t in taken):
            continue
        taken.append(p)
        return s, x, z
    raise ValueError(f'No post spot near s={s0:.1f}')


def layout():
    route = Route()
    evidence = json.loads((HERE / 'osm-evidence.json').read_text(encoding='utf-8'))
    items = []
    landings = [landing(route, n['route_s_m']) for n in zebra_nodes(evidence)]
    taken = []
    # Street plates: each name the driver turns into, after the first leg.
    seen = set()
    for start, end, leg in route.legs[1:]:
        name = leg['name']
        if name in seen:
            continue
        seen.add(name)
        s, x, z = search_post(route, start + PLATE_AFTER, +1, +1, landings, taken)
        travel = route.direction(s)
        items.append(item('street_plate', x, z, travel + 180, route, label=name,
                          width=plate_width(name), height=.395 if plate_width(name) < 1.3 else .477,
                          y_above_kerb=PLATE_Y, faces='approaching traffic on the new leg',
                          travel_yaw=round(travel, 3),
                          evidence={'osm_ways': leg['ways'], 'tag': f'name={name}'}))
    # Zebras: only nodes on a leg with zebra markings mapped.
    for n in zebra_nodes(evidence):
        t = n['tags']
        s = n['route_s_m']
        p = route.line.interpolate(s)
        travel = route.direction(s)
        left, right = route.half_width(s, -1), route.half_width(s, +1)
        items.append(item('zebra', p.x, p.y, travel, route, osm_node=n['id'],
                          span_left=round(left, 3), span_right=round(right, 3),
                          evidence={'osm_node': n['id'],
                                    'tag': ', '.join(f'{k}={v}' for k, v in sorted(t.items()))}))
    # Optional regulatory signs from oneway=yes (off unless regulatory=True).
    for start, end, leg in route.legs:
        tags = [next(w for w in evidence['ways'] if w['id'] == wid)['tags'] for wid in leg['ways']]
        if any(t.get('oneway') != 'yes' for t in tags):
            continue
        if start > 0:  # the Na Bělidle entry is in the shipped district already
            s, x, z = search_post(route, start + SIGN_INTO, +1, +1, landings, taken)
            travel = route.direction(s)
            items.append(item('one_way_entry', x, z, travel + 180, route, label='IP 4b',
                              regulatory=True, travel_yaw=round(travel, 3),
                              evidence={'osm_ways': leg['ways'], 'tag': 'oneway=yes'}))
        if end < route.line.length - 1:
            s, x, z = search_post(route, end - SIGN_BEFORE, -1, -1, landings, taken)
            travel = route.direction(s)
            items.append(item('no_entry', x, z, travel, route, label='B 2', regulatory=True,
                              travel_yaw=round((travel + 180) % 360, 3),
                              evidence={'osm_ways': leg['ways'], 'tag': 'oneway=yes'}))
    rails = [n['id'] for n in evidence['nodes'] if n['on_leg'] and
             n['tags'].get('railway') in ('tram_level_crossing', 'level_crossing')]
    stops = [n['id'] for n in evidence['nodes'] if n['on_leg'] and
             n['tags'].get('highway') in ('stop', 'give_way', 'traffic_signals')]
    return {'route_pin': pinned.PINNED['commit'], 'osm_retrieved': evidence['retrieved'],
            'licence': 'Derived from OpenStreetMap data (c) OpenStreetMap contributors, ODbL 1.0',
            'frame': '+X east, +Z north, metres; yaw 0 = sign face looks north, 90 = east',
            'route_length_m': round(route.line.length, 2),
            'stop_lines': {'count': 0, 'stop_give_way_signal_nodes_on_legs': stops},
            'tram_level_crossings_on_legs': rails,
            'navigation_excluded_ways': list(NAV_EXCLUDED),
            'items': items}


def write_or_check(check):
    doc = layout()
    text = json.dumps(doc, ensure_ascii=False, indent=1) + '\n'
    path = HERE / 'layout.json'
    if check:
        if path.read_text(encoding='utf-8') != text:
            raise SystemExit('layout.json is stale; run return_markings.py')
        print('layout.json current')
    else:
        path.write_text(text, encoding='utf-8')
    kinds = {}
    for r in doc['items']:
        kinds[r['kind']] = kinds.get(r['kind'], 0) + 1
    print(kinds)


# --- Integration hooks (called from fixtures.py and markings.py once installed) ---

def _rows(kinds):
    doc = json.loads((HERE / 'layout.json').read_text(encoding='utf-8'))
    return [r for r in doc['items'] if r['kind'] in kinds]


def add_return_zebras(paint):
    """Append zebra bars to markings.Strips, like markings.crossing_stripes."""
    added = 0
    for r in _rows({'zebra'}):
        a, b = polar(r['travel_yaw'] if 'travel_yaw' in r else r['yaw'])
        along = np.array([a, b])
        right = np.array([b, -a])
        c = np.array([r['x'], r['z']])
        start, end = c - right * r['span_left'], c + right * r['span_right']
        length = float(np.linalg.norm(end - start))
        count = max(3, round(length))
        for j in range(count):
            centre = start + (end - start) * (j + .5) / count
            paint.stripe(centre, (along[0], along[1]), ZEBRA_BAR, ZEBRA_LENGTH,
                         f'return crossing {r["osm_node"]}', (j * .277 + r['x'] * .019 + r['z'] * .036) % 1)
            added += 1
    return added


def _sign_tiles(labels):
    def one_way(d, text):  # IP 4b: white arrow on blue, original drawing
        w, h = d.im.size
        d.rectangle((6, 6, w - 7, h - 7), outline='white', width=6)
        d.rectangle((w * .44, h * .34, w * .56, h * .86), fill='white')
        d.polygon([(w * .5, h * .12), (w * .26, h * .40), (w * .74, h * .40)], fill='white')

    def no_entry(d, text):  # B 2: white bar on a red disc with white rim
        w, h = d.im.size
        d.ellipse((2, 2, w - 3, h - 3), fill='white')
        d.ellipse((10, 10, w - 11, h - 11), fill='#c1272d')
        d.rectangle((w * .2, h * .42, w * .8, h * .58), fill='white')
    return (labels.tile('return one way', 96, 96, '#1f4fa0', one_way),
            labels.tile('return no entry', 96, 96, '#ffffff', no_entry))


def place_signs(world, regulatory=False):
    """Place the pinned plates (and optionally IP 4b / B 2) in fixtures.Placement."""
    g = sys.modules[type(world).__module__]
    kinds = {'street_plate'} | ({'one_way_entry', 'no_entry'} if regulatory else set())
    tiles = _sign_tiles(world.mesh.labels) if regulatory else None
    placed = 0
    for r in _rows(kinds):
        x, z = r['x'], r['z']
        y = g.elevation(x, z) + g.CURB
        world.mesh.origin(x, y, z, r['yaw'], world.path.project(g.Point(x, z)))
        if r['kind'] == 'street_plate':
            world.mesh.plate(world.mesh.labels.street(r['label']), r['width'], r['height'],
                             r['y_above_kerb'], g.RED)
        else:
            key = tiles[0] if r['kind'] == 'one_way_entry' else tiles[1]
            world.mesh.plate(key, .5, .5, 2.2)
        world.collision(POST_RADIUS, POST_RADIUS)
        world.placed.append(('return_' + r['kind'], x, z, r['yaw'], 0.0))
        placed += 1
    print('Return route signs', placed)
    return placed


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true')
    write_or_check(ap.parse_args().check)
