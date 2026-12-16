"""Deterministic parking bays. Coordinates and clearances are in metres."""
from __future__ import annotations

import sys
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import shapely as sh

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Smichov"))
from buildings import entrance_paths
from geometry import DATA, RES, elevation, samples
from street import tiles, triangles
from surfaces import layer, make_layers, polygon


@dataclass(frozen=True)
class Shape:
    half_length: float
    half_width: float    # sheet metal only
    roof: float
    wheel: float
    axle: float
    track: float
    style: str

    @property
    def tread(self):
        width = self.half_width - self.track - .003
        return -.67*width, .64*width

    @property
    def envelope(self):
        # A few extra centimetres for folded mirrors and bumper lips.
        return self.half_width + .075, self.half_length + .042


SHAPES = [
    Shape(1.87, .79, 1.45, .291, 1.163, .685, "hatch"),
    Shape(2.21, .871, 1.421, .314, 1.322, .76, "saloon"),
    Shape(2.303, .889, 1.532, .328, 1.347, .771, "estate"),
    Shape(2.13, .89, 1.649, .354, 1.296, .779, "crossover"),
    Shape(2.298, .926, 1.92, .336, 1.454, .808, "delivery"),
]
BOXFILE = DATA / "fleet-collisions.json"
RESOURCE = RES.parent / "Fleet"


def axes(yaw):
    a = math.radians(yaw)
    s, c = math.sin(a), math.cos(a)
    return np.array([[c, -s], [s, c]])


def footprint(x, z, w, d, yaw):
    points = np.array([[-w, d], [w, d], [w, -d], [-w, -d]])
    return sh.Polygon(points @ axes(yaw) + (x, z))


class Asphalt:
    """Use the exact vertex heights and triangulation that support the GT."""
    def __init__(self, layers, route):
        faces = []
        for tile in tiles():
            near = sh.distance(route, sh.box(*tile)) < 170
            tri = triangles(layers["asphalt"], tile, near)
            if tri is not None:
                faces.append(tri)
        self.points = a = np.vstack(faces).astype(float)
        self.tree = sh.STRtree(sh.polygons(a))
        heights = elevation(a[:, :, 0], a[:, :, 1]).astype("<f4").astype(float)
        self.y0 = heights[:, 0]
        self.grad = np.linalg.solve(a[:, 1:] - a[:, :1], (heights[:, 1:]-heights[:, :1])[:, :, None])[:, :, 0]

    def height(self, xz):
        p = np.asarray(xz).reshape(-1, 2)
        idx, faces = self.tree.query(sh.points(p), predicate="intersects")
        if len(np.unique(idx)) != len(p):
            raise ValueError("Point outside paved surface")
        h = np.empty(len(p))
        h[idx] = self.y0[faces] + np.sum((p[idx] - self.points[faces, 0]) * self.grad[faces], axis=1)
        return h


class Bay:
    def __init__(self, origin, yaw, model, station, street, road):
        self.xz = np.round(origin, 3)
        self.yaw = round(yaw, 3)
        self.model, self.station, self.street = model, station, street
        self.box = [*self.xz.tolist(), *map(lambda x: round(x, 3), model.envelope), self.yaw]
        self.outline = footprint(*self.box)
        self.road = road
        self.frame = axes(self.yaw)
        self.normal = None

    def suspend(self):
        m = self.model
        corners = np.array([[s*m.track, t*m.axle] for t in (-1, 1) for s in (-1, 1)])
        y = self.road.height(corners @ self.frame + self.xz)
        self.y = y.mean()
        side_grade, grade = np.mean(corners * y[:, None], axis=0) / np.array([m.track, m.axle])**2
        if abs(side_grade) > .058 or abs(grade) > .097:
            return False
        forward = np.array([self.frame[1, 0], grade, self.frame[1, 1]])
        forward /= np.linalg.norm(forward)
        right = np.array([self.frame[0, 0], side_grade, self.frame[0, 1]])
        up = np.cross(forward, right)
        up /= np.linalg.norm(up)
        self.normal = np.array([np.cross(up, forward), up, forward])
        self.hubs = {}
        for x, z in corners:
            # The four springs respond independently to small surface changes.
            h = m.wheel
            offsets = m.tread
            # Project both bottom tread edges onto the triangulated surface.
            # Allow about a millimetre of compression under the loaded edge.
            for _ in range(3):
                q = np.array([(x+d, h-m.wheel, z) for d in offsets]) @ self.normal
                floor = self.road.height(q[:, [0, 2]] + self.xz)
                h -= (min(q[:,1] + self.y - floor) + .0012) / up[1]
            if abs(h - m.wheel) > .035:
                return False
            self.hubs[(x, z)] = h
        return True


def vector(line, s, length=2.4):
    delta = (np.asarray(line.interpolate(min(s+length, line.length)).coords[0])
             - np.asarray(line.interpolate(max(0, s-length)).coords[0]))
    return delta / np.linalg.norm(delta)


def exclusion(roads, road):
    # Keep clear of unmarked side-street mouths as well as marked crossings.
    for f in roads:
        line = sh.LineString(f["xz"])
        kind = f["detail"]
        if kind == "tram":
            yield line.buffer(2.35)
        elif kind in ("crossing", "rail"):
            yield line.buffer(4.6)
        elif kind in ("sidewalk", "footway", "cycleway", "steps", "path", "pedestrian", "track"):
            yield line.buffer(.87 if kind != "pedestrian" else 2.8)
        elif f["kind"] in ("major_road", "minor_road"):
            for t in (0, line.length):
                yield line.interpolate(t).buffer(5.7)
    for item in layer("furniture"):
        gap = {"crossing": 5.2, "traffic_signals": 6, "bus_stop": 13, "tram_stop": 14,
               "parking_entrance": 4, "subway_entrance": 6, "shelter": 8,
               "tram_crossing": 4, "stop": 9}.get(item["kind"])
        if gap:
            yield sh.Point(item["x"], item["z"]).buffer(gap)
    for name in ("foliage-collisions", "distance-collisions", "fixture-collisions"):
        for row in layer(name):
            yield footprint(*row).buffer(.45, quad_segs=1)
    for item in layer("buildings") + layer("parts"):
        yield polygon(item).buffer(1.2, quad_segs=1)
    for driveway in entrance_paths(road):
        yield driveway.buffer(1.15, quad_segs=2)
    for part in layer("landuse"):
        if part["kind"] == "platform":
            yield polygon(part).buffer(2.2)


def plan():
    route = sh.LineString(samples()[:, [1, 3]])
    layers = make_layers()
    asphalt = layers["asphalt"]
    sh.prepare(asphalt)
    ground = Asphalt(layers, route)
    roads = [r for r in layer("roads")["features"] if not (r["bridge"] or r["tunnel"])]
    forbidden = sh.STRtree(list(exclusion(roads, layers["road"])))
    parked = []
    births = [route.interpolate(s) for s in (40, 361, 1271, 1434, 2148, 2506, 3182)]
    protect = sh.union_all([p.buffer(gap) for p, gap in zip(births, (22, 17, 26, 19, 12, 11, 23))])
    bad = Counter()

    def discard(reason):
        bad[reason] += 1
        return False

    def fit(line, s, side, model, street, parallel):
        p = np.array(line.interpolate(s).coords[0])
        here = sh.Point(p)
        chain = route.project(here)
        if parallel:
            if route.distance(here) > 43 or route.distance(here) < 6:
                return discard("range")
        elif not (98 < s < 3170):
            return discard("station")
        forward = vector(line, s)
        r = np.array([forward[1], -forward[0]]) * side
        ray = sh.LineString([p, p + r * (15 if not parallel and side < 0 and s < 1150 else 5)])
        # From the mapped lane centre find the last real curb *before* the
        # reserved crossing or intersection. Roads can have a raised median.
        cuts = [cut for cut in sh.get_parts(ray.intersection(asphalt))
                if cut.geom_type == "LineString" and cut.length > 2.47]
        if not cuts:
            return discard("asphalt")
        edge = max(np.dot(np.array(point) - p, r) for cut in cuts for point in cut.coords)
        if edge >= ray.length - .005:
            return discard("junction")
        if parallel and not (2.68 <= edge <= 4.36):
            return discard("edge")
        # Avoid parking in front of a driver who is just leaving a start.
        if not parallel and side == 1 and (337 <= s <= 535 or 1400 <= s <= 1580):
            return discard("start")
        if not parallel:
            # Limit variation of the sightline through the whole parking bay.
            v0, v1 = vector(line, s - 7), vector(line, s + 7)
            if np.dot(v0, v1) < .993:
                return discard("bend")
        car_direction = forward * side
        yaw = math.degrees(math.atan2(*car_direction))
        # Tuck uphill hatchbacks closer to the curb on the 6.2 m street.
        # The entire envelope must still clear the curb by 4 cm.
        inset = .06 if not parallel and chain >= 2427 and side == 1 else .115
        center = p + (edge - model.envelope[0] - inset) * r
        bay = Bay(center, yaw, model, chain, street, ground)
        area = bay.outline
        if not asphalt.contains(area.buffer(.04, quad_segs=1)):
            return discard("curb")
        # Reserve at least 1.43 m through the Na Konvářce bends. On the
        # narrower Pod Děvínem, 1.30 m gives a centred GT 38.5 cm of room.
        low = 1.30 if chain >= 2427 else 1.43
        if route.distance(area) < (6 if parallel else low):
            return discard("line")
        if protect.intersects(area):
            return discard("start")
        if len(forbidden.query(area, predicate="intersects")):
            return discard("access")
        if any(area.distance(b.outline) < .94 for b in parked):
            return discard("spacing")
        if not parallel and any(abs(b.station-chain) < 9 and b.outline.distance(area) < 6
                                and np.dot(b.frame[1], bay.frame[1]) < 0 for b in parked):
            return discard("narrow")
        if not bay.suspend():
            return discard("grade")
        parked.append(bay)
        return True

    # Art-directed groups. Positive stations park on the right of the spine,
    # negative stations on the opposite side. A group shrinks if a bay is busy.
    banks = [
        (-123, "0120"), (147, "00"), (-157, "31"),
        (-273, "210"), (311, "01"), (-341, "03"), (-385, "123"),
        (-414, "00"), (-468, "124"), (-510, "302"), (597, "12"),
        (-614, "300"), (680, "10"), (-735, "20"), (778, "04"),
        (-946, "3"), (992, "30"), (-1082, "41"),
        (1194, "2"), (-1340, "10"), (-1451, "02"), (-1524, "320"),
        (1610, "01"), (-1660, "03"), (1762, "02"), (-1810, "20"),
        (1950, "01"), (-2016, "30"),
        # Use the wider curb before the turn. At station 2334 the returning
        # GT could clip the nose of the parked hatchback.
        (2045, "0"), (2168, "0"),
        (2539, "0"), (2598, "0"), (2684, "0"), (2761, "0"), (2836, "0"),
        (2921, "0"), (3104, "0"), (3149, "0")
    ]
    for signed, group in banks:
        station = abs(signed)
        side = 1 if signed > 0 else -1
        for j, k in enumerate(group):
            found = False
            for idx in (int(k), 0) if int(k) else (0,):
                for add in (0, 1, -1, 2, -2, 3.5, -3.5, 5.8, -5.8, 9, -9):
                    if fit(route, station + j * 6.15 + add, side, SHAPES[idx], "spine", False):
                        found = True
                        break
                if found:
                    break
    # Side streets are read in source order. Keep both the junction mouth and
    # the pedestrian approaches clear, with cars parked on one side only.
    for i, f in enumerate(roads):
        if not f["name"] or f["name"] in ("Plzeňská", "Radlická", "Pod Děvínem", "Křížová", "Na Konvářce"):
            continue
        if f["detail"] not in ("residential", "tertiary", "living_street"):
            continue
        line = sh.LineString(f["xz"])
        if line.length < 24 or line.distance(route) > 24:
            continue
        for station in sorted(np.arange(10, line.length - 9, 3.1),
                              key=lambda s: route.distance(line.interpolate(s))):
            if fit(line, station, 1, SHAPES[i % 5], f["name"], True):
                for shift in (6.1, -6.1):
                    if fit(line, station + shift, 1, SHAPES[(i+2) % 5], f["name"], True):
                        break
                break
    return sorted(parked, key=lambda p: p.station), bad


if __name__ == "__main__":
    sites, exclusions = plan()
    for b in sites:
        print(f"{b.station:7.1f} {b.street:18} {b.model.style:10} {b.xz[0]:7.2f}, {b.xz[1]:8.2f}, {b.yaw:6.2f}°")
    print("Placements:", len(sites), Counter(b.model.style for b in sites))
    print("Candidate exclusions:", exclusions)
