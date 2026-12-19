"""Polygon bay placer for the OSM parking lots near K Závěrce.

Reads lots.json (OSM polygons in district metres, +X east, +Z north) and lays
out static parked cars with the rules that Fleet/parking.py and Fleet/check.py
already use for street cars. Nothing here writes Parked.bytes, Ground.bytes or
fleet-collisions.json. The bake step in HOOKS.md does that once #397 and #384
have merged. All coordinates and clearances are in metres.

    python3 unity/Tools/Fleet/Lots/lots.py            # print bays per lot
    python3 unity/Tools/Fleet/Lots/lots.py --write    # refresh bays.json
    python3 unity/Tools/Fleet/Lots/lots.py --check    # bays.json is current

Data (c) OpenStreetMap contributors, ODbL 1.0. See SOURCE.md.
"""
from __future__ import annotations

import json
import math
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from parking import SHAPES, Asphalt, Bay, axes, exclusion, footprint, layer, make_layers, polygon, samples  # noqa: E402
from lot_pad import extend, load, outline  # noqa: E402

BAYS = HERE / "bays.json"

# Same rules as Fleet/parking.py and check.py.
KERB = .04             # outline plus 4 cm must stay on paving (parking.fit)
END_GAP = .94          # bumper to bumper and any other street car (parking.fit)
SIDE_GAP = .70         # side by side in a bay row, as the south court (parking.court_bays)
ROUTE_GAP = 1.43       # Křížová and Pod Děvínem below station 2427 (parking.fit); check.py floor is 1.30
RAIL_GAP = 2.35        # check.py rail_gap (also in parking.exclusion)
AISLE_GAP = 1.30       # any other drivable centreline, same floor as the route
SCAN = .2              # candidate grid in the bay frame
TURNS = (0, 4, -4, 8, -8)   # yaw offsets for the follow-up passes, degrees
# Player spawn points that parking.plan() keeps clear: (station, radius).
BIRTHS = ((40, 22), (361, 17), (1271, 26), (1434, 19), (2148, 12), (2506, 11), (3182, 23))
DRIVABLE = ("residential", "service", "tertiary", "secondary", "primary", "trunk", "living_street", "unclassified")


class Context:
    """Static scene: asphalt triangulation with the lots paved, and everything a bay may not touch."""
    def __init__(self, existing_rows=None):
        self.route = sh.LineString(samples()[:, [1, 3]])
        self.layers = extend(make_layers())
        sh.prepare(self.layers["asphalt"])
        self.ground = Asphalt(self.layers, self.route)
        self.roads = [r for r in layer("roads")["features"] if not (r["bridge"] or r["tunnel"])]
        self.forbidden = sh.STRtree(list(exclusion(self.roads, self.layers["road"])))
        self.rail = sh.union_all([sh.LineString(r["xz"]) for r in self.roads if r["detail"] == "tram"])
        self.aisle = sh.union_all([sh.LineString(r["xz"]) for r in self.roads
                                   if r["detail"] in DRIVABLE and r["kind"] in ("major_road", "minor_road")])
        self.protect = sh.union_all([self.route.interpolate(s).buffer(g) for s, g in BIRTHS])
        rows = existing_cars() if existing_rows is None else existing_rows
        self.existing = sh.STRtree([footprint(*r) for r in rows])


def existing_cars():
    """Fleet collision rows on disk, less any row that is one of these lots' own bays."""
    own = set()
    if BAYS.exists():
        own = {tuple(b["box"]) for lot in json.loads(BAYS.read_text(encoding="utf-8"))["lots"] for b in lot["bays"]}
    return [r for r in layer("fleet-collisions") if tuple(round(v, 3) for v in r) not in own]


def nearest_road(ctx, area):
    cands = [(sh.LineString(r["xz"]).distance(area), i) for i, r in enumerate(ctx.roads)
             if r["name"] and r["detail"] in DRIVABLE]
    return ctx.roads[min(cands)[1]]


def lot_axes(area):
    """(long, short) unit vectors of the minimum rotated rectangle."""
    r = np.array(sh.minimum_rotated_rectangle(area).exterior.coords)
    e = sorted((r[1] - r[0], r[2] - r[1]), key=np.linalg.norm, reverse=True)
    return [v / np.linalg.norm(v) for v in e]


def yaw_of(v):
    return math.degrees(math.atan2(v[0], v[1]))


def rule_direction(road, centre, parallel):
    """Which way the rule says a car faces.

    Parallel: with the travel direction of the nearest lane (right-hand
    traffic; the digitised direction on one-way streets). Nose-in: away from
    the carriageway.
    """
    line = sh.LineString(road["xz"])
    s = line.project(sh.Point(centre))
    a = np.asarray(line.interpolate(max(s - 2, 0)).coords[0])
    b = np.asarray(line.interpolate(min(s + 2, line.length)).coords[0])
    t = (b - a) / np.linalg.norm(b - a)
    away = np.asarray(centre) - np.asarray(line.interpolate(s).coords[0])
    if not parallel:
        return away / np.linalg.norm(away)
    if road.get("oneway"):
        return -t if road.get("onewayTag") == "-1" else t
    right = np.array([t[1], -t[0]])
    return t if away @ right > 0 else -t


def side_by_side(p, q, fwd):
    """Outlines whose spans along the car axis overlap stand next to each other, not nose to tail."""
    pa, qa = np.array(p.exterior.coords) @ fwd, np.array(q.exterior.coords) @ fwd
    return min(pa.max(), qa.max()) - max(pa.min(), qa.min()) > .5


def pack(lot, ctx, area, allowed, yaw, long_axis, short_axis, order, parallel, index):
    """First-fit packing of one lot in one nose direction and scan order.

    The first pass lines cars up with the lot's axis. Later passes fill what
    is left with the yaw turned a few degrees, so a curved strip is followed.
    """
    placed = []
    for turn_by in TURNS:
        placed += pack_pass(lot, ctx, area, allowed, yaw + turn_by, long_axis, short_axis, order, parallel, index,
                            placed)
    return placed


def pack_pass(lot, ctx, area, allowed, yaw, long_axis, short_axis, order, parallel, index, prior):
    frame = axes(yaw)
    right, fwd = frame[:, 0], frame[:, 1]
    corner = np.array(sh.box(*area.bounds).exterior.coords)[:4]
    grid_a = np.arange((corner @ right).min(), (corner @ right).max() + SCAN, SCAN)
    grid_b = np.arange((corner @ fwd).min(), (corner @ fwd).max() + SCAN, SCAN)
    A, B = np.meshgrid(grid_a, grid_b)
    centres = A.ravel()[:, None] * right + B.ravel()[:, None] * fwd
    centres = centres[sh.contains_xy(area, centres[:, 0], centres[:, 1])]
    # Fill along the short axis first (edge rows), then along the long axis.
    centres = centres[np.lexsort((centres @ long_axis, centres @ short_axis * order))]
    # Distances to the long route, rail and road lines are taken against the part near the lot.
    zone = sh.box(*area.bounds).buffer(12)
    near = {name: sh.intersection(getattr(ctx, name), zone) for name in ("route", "rail", "aisle")}

    def clear(name, polys, gap):
        # An empty zone means nothing is near, and sh.distance would return nan.
        return np.ones(len(polys), bool) if sh.is_empty(near[name]) else sh.distance(near[name], polys) >= gap

    static = []
    for m in SHAPES:
        w, d = m.envelope
        polys = sh.polygons(centres[:, None, :] + np.array([[-w, d], [w, d], [w, -d], [-w, -d]]) @ frame)
        ok = sh.contains(allowed, polys) & ~sh.intersects(ctx.protect, polys)
        ok &= clear("route", polys, ROUTE_GAP) & clear("rail", polys, RAIL_GAP) & clear("aisle", polys, AISLE_GAP)
        trees = [(ctx.forbidden, dict(predicate="intersects")),
                 (ctx.existing, dict(predicate="dwithin", distance=END_GAP))]
        if prior:
            trees.append((sh.STRtree([b.outline for b in prior]), dict(predicate="dwithin", distance=END_GAP)))
        for tree, kw in trees:
            idx = np.flatnonzero(ok)
            ok[idx[np.unique(tree.query(polys[idx], **kw)[0])]] = False
        if parallel:
            # One row only: a car whose span along the strip overlaps an earlier car would be a second row.
            c_along = centres @ long_axis
            for b in prior:
                lo, hi = np.sort(np.array(b.outline.exterior.coords) @ long_axis)[[0, -1]]
                ok &= (np.minimum(hi, c_along + m.envelope[1]) - np.maximum(lo, c_along - m.envelope[1])) <= .5
        static.append((ok, polys))
    placed = []
    turn = (index + lot["id"] + len(prior)) % len(SHAPES)
    along = centres @ fwd
    # Side by side is a nose-in row. In a parallel strip it would mean a second row that blocks the first.
    side = SIDE_GAP if not parallel else 1e3
    while True:
        # The next body in the rotation takes its own first free spot, so
        # a roomy van is not crowded out by a hatchback fitting earlier.
        for step in range(len(SHAPES)):
            k = (turn + step) % len(SHAPES)
            ok = static[k][0]
            i = int(np.argmax(ok)) if ok.any() else -1
            if i < 0:
                continue
            m = SHAPES[k]
            bay = Bay(tuple(centres[i]), yaw, m, ctx.route.project(sh.Point(*centres[i])), lot["street"],
                      ctx.ground, section=lot["plan"]["section"])
            if not bay.suspend():
                ok[i] = False
                break
            bay.lot = lot["id"]
            placed.append(bay)
            turn = k + 1
            # Close every candidate (any body) that now sits too near this car.
            for (ok2, polys2), m2 in zip(static, SHAPES):
                gap = sh.distance(polys2, bay.outline)
                span = m.envelope[1] + m2.envelope[1] - np.abs(along - along[i])
                ok2 &= gap >= np.where(span > .5, side, END_GAP)
            break
        else:
            return placed


def place_lot(lot, ctx, index, layout=None):
    area = outline(lot)
    sh.prepare(area)
    road = nearest_road(ctx, area)
    lot["street"] = road["name"]
    allowed = sh.intersection(area, ctx.layers["asphalt"]).buffer(-KERB, quad_segs=1)
    long_axis, short_axis = lot_axes(area)
    centre = area.representative_point().coords[0]
    layout = layout or lot["plan"]["layout"]
    best, best_key = [], (-1,)
    for parallel in {"parallel": (True,), "perpendicular": (False,), "auto": (True, False)}[layout]:
        base = long_axis if parallel else short_axis
        want = rule_direction(road, centre, parallel)
        want = base if want @ base > 0 else -base
        for sign in (1, -1):
            for order in (1, -1):
                found = pack(lot, ctx, area, allowed, yaw_of(sign * want), long_axis, short_axis, order, parallel, index)
                key = (len(found), sign == 1, parallel)
                if key > best_key:
                    best, best_key = found, key
    return best


def slope(lot, ctx):
    """Plane fit of the game ground over the lot: (gradient %, bearing the ground rises toward, rise range m)."""
    area = outline(lot)
    x0, z0, x1, z1 = area.bounds
    g = np.array([(x, z) for x in np.arange(x0, x1, 1.) for z in np.arange(z0, z1, 1.)])
    g = g[sh.contains_xy(area.buffer(-.15), g[:, 0], g[:, 1]) & sh.contains_xy(ctx.layers["asphalt"], g[:, 0], g[:, 1])]
    y = ctx.ground.height(g)
    fit, *_ = np.linalg.lstsq(np.c_[g - g.mean(axis=0), np.ones(len(g))], y, rcond=None)
    return {"gradient_percent": round(float(100 * np.hypot(fit[0], fit[1])), 1),
            "rises_toward_bearing": round(float(math.degrees(math.atan2(fit[0], fit[1])) % 360)),
            "height_range_m": round(float(y.max() - y.min()), 2)}


def plan(ctx=None, layouts=None):
    ctx = ctx or Context()
    result = []
    for i, lot in enumerate(load()):
        bays = place_lot(lot, ctx, i, (layouts or {}).get(lot["id"]))
        lot["slope"] = slope(lot, ctx)
        result.append((lot, bays))
        # later lots must see the cars already placed here
        if bays:
            ctx.existing = sh.STRtree([*ctx.existing.geometries, *[b.outline for b in bays]])
    return result


def record(result):
    out = []
    for lot, bays in result:
        out.append({
            "id": lot["id"], "street": lot["street"], "osm_tags": lot["tags"], "osm_version": lot["version"],
            "layout": lot["plan"]["layout"], "layout_source": lot["plan"]["layout_source"],
            "section": lot["plan"]["section"], "count": len(bays), "ground_slope": lot["slope"],
            "bays": [{"model": b.model.style, "x": round(b.xz[0], 3), "z": round(b.xz[1], 3), "yaw": b.yaw,
                      "y": round(float(b.y), 3), "box": b.box} for b in bays],
        })
    return {"note": "Static parked cars on the OSM parking polygons. Positions are placed by lots.py; the "
                    "layout rule and its source are per lot. Body style is design.",
            "lots": out}


def main(argv):
    result = plan()
    data = record(result)
    for lot in data["lots"]:
        print(f"{lot['id']:>11} {lot['street']:12} {lot['layout']:13} {lot['count']:2} bays  "
              + " ".join(Counter(b['model'] for b in lot['bays']).keys()))
    print("Total", sum(lot["count"] for lot in data["lots"]))
    text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    if "--write" in argv:
        BAYS.write_text(text, encoding="utf-8")
    elif "--check" in argv:
        if not BAYS.exists() or BAYS.read_text(encoding="utf-8") != text:
            raise SystemExit("bays.json is out of date: run lots.py --write")
        print("bays.json is current")


if __name__ == "__main__":
    main(sys.argv[1:])
