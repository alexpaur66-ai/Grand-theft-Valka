"""Evening rooms behind the Smíchov apartment sashes (tasks 104–106).

Reads the baked façade packs and the route, then

* audits which street-facing apartment windows stay unlit or look alike at
  dusk under the original `Interior()` rule in PragueSurface.shader (104),
* mirrors the new `ApartmentRoom()` shader function in numpy, so the same
  per-window decisions and the traced room can be checked offline (105/106),
* lists sample windows and street-side viewing positions in Na Konvářce and
  around Anděl for visual checks.

Offline and read-only: numpy plus the standard library. No Unity, no network.

    python3 -I unity/Tools/EveningRooms/evening_rooms.py            # write CSVs
    python3 -I unity/Tools/EveningRooms/evening_rooms.py --check    # compare
"""
import argparse
import csv
import gzip
import io
import json
import math
import re
import struct
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
UNITY = HERE.parents[1]
RES = UNITY / "Assets/PragueDrive/Resources"
SHADER = RES / "Shaders/PragueSurface.shader"
PACKS = ("Smichov/Houses.bytes", "Smichov/Domovy.bytes")
ROUTE = RES / "Smichov/Route.csv"
BUILDINGS = UNITY / "Tools/Smichov/data/buildings.json"
TEXTURE = "Smichov/FacadeBays"

# Street-facing: within this horizontal distance of the route centreline,
# and the pane turned towards it.
NEAR_M, FACING = 45.0, .3
# GT seat eye height above the road (seat camera, rounded).
EYE_M = 1.1
ZONES = {
    # Route stations in metres from Route.csv. Anděl: Plzeňská up to the
    # Radlická turn. Na Konvářce: the whole street as named in Route.csv.
    "Andel": (0.0, 230.0),
    "Na Konvarce": (2068.0, 2421.0),
}

# --- Mirror of ApartmentRoom() in PragueSurface.shader ----------------------
ROOM_WALLS = ((.74, .66, .55), (.62, .66, .58), (.71, .58, .47),
              (.56, .62, .68), (.78, .74, .68), (.64, .50, .45))
ROOM_LAMPS = ((1, .62, .32), (1, .78, .55), (.80, .87, 1))
ROOM_CLOTH = ((.83, .36, .25), (.86, .78, .60), (.40, .55, .50), (.93, .90, .84))
LAMP_NAMES = ("warm", "neutral", "cool")
DRAPES = ("open", "side curtains", "sheer", "blind")
SPILL = np.array((.020, .026, .038))
FLOOR = np.array((.30, .20, .12))
CUPBOARD = np.array((.24, .17, .12))


def room_hash(a):
    """lowbias32, exactly as RoomHash() with 32-bit wrap-around."""
    a = np.asarray(a, dtype=np.uint64) & 0xFFFFFFFF
    a ^= a >> 16
    a = (a * 0x7feb352d) & 0xFFFFFFFF
    a ^= a >> 15
    a = (a * 0x846ca68b) & 0xFFFFFFFF
    return (a ^ (a >> 16)).astype(np.uint64)


def tile_index(u, v):
    """Atlas tile of a sash (0–31) or office bay (32–39) from a UV inside it."""
    u, v = np.asarray(u, float), np.asarray(v, float)
    office = v < .125
    window = np.floor(u*16).astype(int) + 16*(7-np.floor(v*8).astype(int))
    return np.where(office, 32+np.floor(u*8).astype(int), window)


def room_params(tint8, tile):
    """Per-window decisions of ApartmentRoom(). tint8 is the sRGB byte."""
    key = room_hash(np.asarray(tint8, np.uint64)*64 + np.asarray(tile, np.uint64))
    occupancy = (key & 1023) / 1024.0
    level = np.where(occupancy < .30, 1.0, np.where(occupancy < .40, .32, 0.0))
    return dict(
        key=key,
        occupancy=occupancy,
        level=level,
        screen=(occupancy >= .40) & (occupancy < .48),
        lamp=np.maximum((key >> 10) & 3, 1).astype(int) - 1,
        wall=(((key >> 12) & 7) % 6).astype(int),
        drape=((key >> 15) & 3).astype(int),
        cloth=((key >> 17) & 3).astype(int),
        g0=((key >> 19) & 31) / 31.0,
        g1=((key >> 24) & 31) / 31.0,
        g2=(key >> 29) / 7.0,
    )


def room_box(width, height, office, p):
    floor_y = -.47*height - (.40 if office else .85)
    ceil_y = max(floor_y + 3.05, .47*height + .25)
    left = -.5*width - .6 - 1.6*p["g0"]
    right = .5*width + .6 + 1.6*p["g1"]
    depth = 3.2 + 2.6*p["g2"]
    return floor_y, ceil_y, left, right, depth


def trace(o, d, width, height, office, p):
    """Which room surface each ray meets: 'back', 'side', 'floor', 'ceiling'.

    o: (N, 2) pane point in metres from the tile centre (X across, Y up).
    d: (N, 3) ray in the tile frame, +Z into the room.
    """
    floor_y, ceil_y, left, right, depth = room_box(width, height, office, p)
    d = np.array(d, float)
    d[:, 2] = np.maximum(d[:, 2], .03)
    d[:, 0] = np.where(np.abs(d[:, 0]) < 1e-4, 1e-4, d[:, 0])
    d[:, 1] = np.where(np.abs(d[:, 1]) < 1e-4, 1e-4, d[:, 1])
    tx = (np.where(d[:, 0] > 0, right, left) - o[:, 0]) / d[:, 0]
    ty = (np.where(d[:, 1] > 0, ceil_y, floor_y) - o[:, 1]) / d[:, 1]
    tz = depth / d[:, 2]
    t = np.minimum(tz, np.minimum(tx, ty))
    hit = np.stack([o[:, 0], o[:, 1], np.zeros(len(o))], 1) + d*t[:, None]
    kind = np.where(t == ty, np.where(d[:, 1] > 0, "ceiling", "floor"),
                    np.where(t == tx, "side", "back"))
    return kind, hit, (floor_y, ceil_y, left, right, depth)


def shade(o, d, width, height, office, p, paint_value=.2, glass=1.0, far=0.0):
    """numpy mirror of ApartmentRoom() for one window, many rays. Returns RGB."""
    kind, h, (floor_y, ceil_y, left, right, depth) = trace(o, d, width, height, office, p)
    wall = np.array(ROOM_WALLS[p["wall"]])
    lamp = np.array(ROOM_LAMPS[p["lamp"]])
    surface = np.tile(wall, (len(o), 1))
    surface[kind == "ceiling"] = wall*1.12
    planks = .86 + .14*(np.mod(h[:, 0]*5.5, 1) >= .5)
    surface[kind == "floor"] = FLOOR*planks[kind == "floor", None]
    surface[kind == "side"] = wall*.78
    cup = left + .35 + (right - left - 1.6)*p["g1"]
    inside = (kind == "back") & (h[:, 0] > cup) & (h[:, 0] < cup+1.1) & (h[:, 1] < floor_y+2.05)
    surface[inside] = CUPBOARD
    bulb = np.array((.5*(left+right) + (p["g0"]-.5), ceil_y-.55, .45*depth))
    to = bulb - h
    glow = .15 + 1.2/(1 + .32*np.sum(to*to, 1))
    room = surface*lamp*(glow*p["level"])[:, None]
    if p["screen"]:
        room += surface*np.array((.20, .30, .62))*(.55 + .45*np.clip(1-np.abs(h[:, 0]-bulb[0])*.5, 0, 1))[:, None]
    room += surface*SPILL
    mean = wall*(lamp*(.45*p["level"]) + (np.array((.13, .20, .41)) if p["screen"] else 0) + SPILL)
    room = room*(1-far) + mean*far
    dd = np.array(d, float)
    dd[:, 2] = np.maximum(dd[:, 2], .03)
    c = o + dd[:, :2]*(.12/dd[:, 2:3])
    lit = lamp*(.15 + .85*p["level"]) + (np.array((.12, .18, .38)) if p["screen"] else 0)
    fold = .72 + .28*np.sin(c[:, 0]*57.1)
    cloth = np.array(ROOM_CLOTH[p["cloth"]])
    if p["drape"] == 1:
        reach = .5*width - (.10 + .22*p["g2"])*width
        cover = smoothstep(reach-.02, reach+.02, np.abs(c[:, 0]))*(1-.5*far)
        room = room*(1-cover[:, None]) + (cloth*lit*.45)*fold[:, None]*cover[:, None]
    elif p["drape"] == 2:
        k = .48*(1-.4*far)
        room = room*(1-k) + cloth*lit*.38*k
    elif p["drape"] == 3:
        blind = smoothstep(-.02, .02, c[:, 1] - (.47 - .55*p["g0"])*height)*(1-.5*far)
        room = room*(1-blind[:, None]) + (np.array((.86, .80, .68))*lit*.40)*blind[:, None]
    return room*glass*np.clip(.55 + 2.2*paint_value, 0, 1)*.7


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float)-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


# --- Original Interior() rule for apartments, for the audit -----------------

def srgb_to_linear(c):
    c = np.asarray(c, float)
    return np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4)


def original_level(tint8, u):
    """Interior() before this change: lit level of an apartment pane at dusk."""
    tint = srgb_to_linear(np.asarray(tint8, float)/255)
    seed = np.mod(np.round(tint*255)*.38197 + np.floor(np.asarray(u)*8)*.7423, 1)
    return smoothstep(.58, .86, seed)


# --- Data ---------------------------------------------------------------------

def read_pack(path):
    data = gzip.decompress(Path(path).read_bytes())
    magic, length = struct.unpack_from("<4sI", data)
    if magic != b"PD01":
        raise ValueError(f"{path} is not PD01")
    offset = 8 + length
    out = []
    for item in json.loads(data[8:offset])["batches"]:
        nv, ni = item["nv"], item["ni"]
        p = np.frombuffer(data, "<f4", nv*3, offset).reshape(-1, 3); offset += nv*12
        n = np.frombuffer(data, "<f4", nv*3, offset).reshape(-1, 3); offset += nv*12
        uv = color = None
        if item["hasUV"]:
            uv = np.frombuffer(data, "<f4", nv*2, offset).reshape(-1, 2); offset += nv*8
        if item["hasColor"]:
            color = np.frombuffer(data, "u1", nv*4, offset).reshape(-1, 4); offset += nv*4
        idx = np.frombuffer(data, "<u4", ni, offset).reshape(-1, 3); offset += ni*4
        out.append(dict(item, positions=p, normals=n, uvs=uv, colors=color, indices=idx))
    if offset != len(data):
        raise ValueError(f"Trailing data in {path}")
    return out


def quads(batch):
    """Quads written by Batch.face(): triangles (n, n+1, n+2) and (n, n+2, n+3)."""
    idx = batch["indices"]
    out, i = [], 0
    while i < len(idx):
        a = idx[i]
        if i+1 < len(idx) and idx[i+1][0] == a[0] and idx[i+1][1] == a[2] and idx[i+1][2] == a[2]+1:
            out.append((i//1, (a[0], a[1], a[2], a[2]+1)))
            i += 2
        else:
            i += 1
    return [q for _, q in out]


def apartment_panes(res=RES):
    """Every façade quad that samples the sash or office rows of the atlas."""
    rows = []
    for pack in PACKS:
        for batch in read_pack(res / pack):
            if batch["texture"] != TEXTURE:
                continue
            for number, q in enumerate(quads(batch)):
                q = list(q)
                uv = batch["uvs"][q].astype(float)
                if not (np.all(uv[:, 1] >= .75) or np.all(uv[:, 1] < .125)):
                    continue
                pos = batch["positions"][q].astype(float)
                rows.append(dict(pack=pack.split("/")[-1].removesuffix(".bytes"), batch=batch["name"],
                                 quad=number, pos=pos, uv=uv, color=batch["colors"][q],
                                 normal=batch["normals"][q[0]].astype(float)))
    return rows


def pane_frame(pos, uv):
    """Metres per atlas cell along U and V, fitted to the four corners."""
    office = uv[0, 1] < .125
    cell = uv*np.array((8 if office else 16, 8))
    a = np.column_stack([np.ones(4), cell])
    coef, *_ = np.linalg.lstsq(a, pos, rcond=None)
    return coef[1], coef[2], office


def read_route(path=ROUTE):
    with path.open(encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    s = np.array([float(r["s"]) for r in rows])
    p = np.array([[float(r["x"]), float(r["y"]), float(r["z"])] for r in rows])
    return s, p, [r["street"] for r in rows]


def nearest_on_route(points_xz, s, p):
    """Nearest point on the route polyline: (station, distance, xyz)."""
    a, b = p[:-1], p[1:]
    ab = (b-a)[:, [0, 2]]
    ap = points_xz[:, None, :] - a[None, :, [0, 2]]
    t = np.clip(np.sum(ap*ab, 2) / np.maximum(np.sum(ab*ab, 1), 1e-9), 0, 1)
    proj = a[None, :, [0, 2]] + t[..., None]*ab
    d = np.linalg.norm(points_xz[:, None, :]-proj, axis=2)
    k = np.argmin(d, 1)
    i = np.arange(len(points_xz))
    tk = t[i, k]
    station = s[k] + tk*(s[k+1]-s[k])
    xyz = a[k] + tk[:, None]*(b[k]-a[k])
    return station, d[i, k], xyz


def assign_buildings(centres_xz, buildings):
    ids = np.array([""]*len(centres_xz), dtype=object)
    for b in buildings:
        poly = np.array(b["outline"], float).reshape(-1, 2)
        lo, hi = poly.min(0)-.5, poly.max(0)+.5
        m = np.all((centres_xz >= lo) & (centres_xz <= hi), 1)
        if not m.any():
            continue
        q = centres_xz[m]
        x, y = poly[:, 0], poly[:, 1]
        x2, y2 = np.roll(x, -1), np.roll(y, -1)
        qx, qy = q[:, :1], q[:, 1:]
        cross = ((y > qy) != (y2 > qy)) & (qx < (x2-x)*(qy-y)/np.where(y2 == y, 1e-12, y2-y) + x)
        hit = np.sum(cross, 1) % 2 == 1
        where = np.flatnonzero(m)[hit]
        ids[where] = b["id"]
    return ids


def survey(res=RES):
    """One row per apartment window with its frame, route relation and both rules.

    The id names the window's first quad: pack, batch name, quad number in
    that batch (Batch.face() order of the current bake)."""
    panes = apartment_panes(res)
    s, p, streets = read_route()
    buildings = json.loads(BUILDINGS.read_text(encoding="utf-8"))
    centre = np.array([q["pos"].mean(0) for q in panes])
    normal = np.array([q["normal"] for q in panes])
    nxz = normal[:, [0, 2]] / np.maximum(np.linalg.norm(normal[:, [0, 2]], axis=1, keepdims=True), 1e-9)
    inner = centre[:, [0, 2]] - .35*nxz
    building = assign_buildings(inner, buildings)
    station, dist, on_route = nearest_on_route(centre[:, [0, 2]], s, p)
    to_route = on_route[:, [0, 2]] - centre[:, [0, 2]]
    facing = np.sum(nxz*to_route, 1) / np.maximum(np.linalg.norm(to_route, axis=1), 1e-9)
    # The green-tinted office glass includes all sill-to-head gradients.
    # Select a room by tile for this group, independent of screen resolution.
    base = np.array([int(q["color"][0, 0]) if np.ptp(q["color"][:, 0]) == 0 else 0 for q in panes])
    coloured = np.array([q["uv"][0, 1] < .125 and q["color"][0, 1] > q["color"][0, 0] for q in panes])
    tint8 = np.where(coloured, 0, base)
    mid_uv = np.array([q["uv"].mean(0) for q in panes])
    tile = tile_index(mid_uv[:, 0], mid_uv[:, 1])
    params = room_params(tint8, tile)
    old = original_level(base, mid_uv[:, 0])
    rows, windows = [], {}
    for i, q in enumerate(panes):
        eu, ev, office = pane_frame(q["pos"], q["uv"])
        # Arched sashes are several quads cut from one tile. They share the
        # tile centre, so they trace one room: count them as one window.
        cell = q["uv"].mean(0)*np.array((8 if office else 16, 8))
        middle = centre[i] + eu*(np.floor(cell[0])+.5-cell[0]) + ev*(np.floor(cell[1])+.5-cell[1])
        merge = (q["pack"], q["batch"], int(tile[i]), *np.round(middle/.05).astype(int))
        if merge in windows:
            windows[merge]["pieces"] += 1
            continue
        street = streets[min(np.searchsorted(s, station[i]), len(streets)-1)]
        row = dict(
            id=f"{q['pack']}:{q['batch']}:q{q['quad']}", building=building[i], pieces=1,
            x=middle[0], y=middle[1], z=middle[2],
            nx=normal[i, 0], nz=normal[i, 2], width=float(np.linalg.norm(eu)), height=float(np.linalg.norm(ev)),
            office=bool(office), tile=int(tile[i]), tint=int(tint8[i]),
            station=float(station[i]), dist=float(dist[i]), facing=float(facing[i]), street=street,
            route_y=float(on_route[i, 1]), rx=float(on_route[i, 0]), rz=float(on_route[i, 2]),
            old_level=float(old[i]), key=int(params["key"][i]), level=float(params["level"][i]),
            screen=bool(params["screen"][i]), lamp=int(params["lamp"][i]), wall=int(params["wall"][i]),
            drape=int(params["drape"][i]), cloth=int(params["cloth"][i]),
            g0=float(params["g0"][i]), g1=float(params["g1"][i]), g2=float(params["g2"][i]),
            eu=eu, ev=ev)
        windows[merge] = row
        rows.append(row)
    return rows


def street_facing(rows):
    return [r for r in rows if r["dist"] <= NEAR_M and r["facing"] > FACING]


def zone_of(station):
    for name, (a, b) in ZONES.items():
        if a <= station <= b:
            return name
    return ""


def look_old(r):
    return (r["tile"], round(r["old_level"], 2))


def look_new(r):
    kind = "lit" if r["level"] == 1 else "dim" if r["level"] > 0 else "screen" if r["screen"] else "dark"
    return (r["tile"], kind, r["lamp"], r["wall"], r["drape"], r["cloth"], round(r["g2"]*7))


def neighbours(rows):
    """Horizontally adjacent panes on one façade plane and storey."""
    groups = {}
    for r in rows:
        key = (r["building"], round(math.degrees(math.atan2(r["nz"], r["nx"]))/5), round(r["y"]/.6))
        groups.setdefault(key, []).append(r)
    pairs = []
    for group in groups.values():
        if len(group) < 2:
            continue
        tx, tz = -group[0]["nz"], group[0]["nx"]
        group.sort(key=lambda r: r["x"]*tx + r["z"]*tz)
        for a, b in zip(group, group[1:]):
            gap = abs((b["x"]-a["x"])*tx + (b["z"]-a["z"])*tz)
            if gap < 4.5:
                pairs.append((a, b))
    return pairs


def building_table(rows):
    facing = street_facing(rows)
    pairs = neighbours(facing)
    by = {}
    for r in facing:
        if r["building"]:
            by.setdefault(r["building"], []).append(r)
    same_old, same_new = {}, {}
    for a, b in pairs:
        same_old[a["building"]] = same_old.get(a["building"], 0) + (look_old(a) == look_old(b))
        same_new[a["building"]] = same_new.get(a["building"], 0) + (look_new(a) == look_new(b))
    count = {}
    for a, _ in pairs:
        count[a["building"]] = count.get(a["building"], 0) + 1
    table = []
    for bid, group in by.items():
        n = len(group)
        dark_old = sum(r["old_level"] == 0 for r in group)
        lit_new = sum(r["level"] == 1 for r in group)
        dark_new = sum(r["level"] == 0 and not r["screen"] for r in group)
        near = min(r["dist"] for r in group)
        # Unlit panes weigh more the closer they are to the drive.
        score = sum((r["old_level"] == 0) * 20/max(r["dist"], 8) for r in group)
        tiles = {}
        for r in group:
            tiles[r["tile"]] = tiles.get(r["tile"], 0) + 1
        st = [r["station"] for r in group]
        table.append(dict(
            building=bid, zone=zone_of(float(np.median(st))), street=group[0]["street"],
            station_from=round(min(st)), station_to=round(max(st)), nearest_m=round(near, 1),
            panes=n, distinct_tiles=len(tiles), top_tile_share=round(max(tiles.values())/n, 2),
            unlit_before=dark_old, unlit_share_before=round(dark_old/n, 2),
            lit_after=lit_new, dark_after=dark_new,
            neighbour_pairs=count.get(bid, 0), alike_pairs_before=same_old.get(bid, 0),
            alike_pairs_after=same_new.get(bid, 0), unlit_score=round(score, 2)))
    table.sort(key=lambda t: (-t["unlit_score"], t["building"]))
    return table


def classify(r):
    if r["level"] == 1:
        name = f"lit {LAMP_NAMES[r['lamp']]}"
    elif r["level"] > 0:
        name = f"dim {LAMP_NAMES[r['lamp']]}"
    elif r["screen"]:
        name = "screen glow"
    else:
        name = "dark"
    return f"{name}, {DRAPES[r['drape']]}"


def view_of(r, eye):
    """Trace a 9 x 9 grid of glass points from one eye. Share of rays per surface."""
    centre = np.array((r["x"], r["y"], r["z"]))
    eu, ev = r["eu"], r["ev"]
    width, height = np.linalg.norm(eu), np.linalg.norm(ev)
    uhat, vhat = eu/width, ev/height
    n = np.cross(uhat, vhat)
    n /= np.linalg.norm(n)
    if np.dot(n, eye-centre) < 0:
        n = -n
    up = 1 if vhat[1] >= 0 else -1
    g = (np.arange(9)+.5)/9 - .5
    gx, gy = np.meshgrid(g*.80*width, g*.80*height)
    o = np.column_stack([gx.ravel(), gy.ravel()])
    world = centre + o[:, :1]*uhat + o[:, 1:]*vhat*up
    ray = world - eye
    ray /= np.linalg.norm(ray, axis=1, keepdims=True)
    d = np.column_stack([ray@uhat, up*(ray@vhat), -(ray@n)])
    kind, _, _ = trace(o, d, width, height, r["office"], room_params(r["tint"], r["tile"]))
    p = room_params(r["tint"], r["tile"])
    rgb = shade(o, d, width, height, r["office"], {k: (v.item() if hasattr(v, "item") else v) for k, v in p.items()})
    shares = {k: round(float(np.mean(kind == k)), 2) for k in ("back", "side", "floor", "ceiling")}
    return shares, rgb.mean(0), float(np.degrees(np.arccos(np.clip(np.mean(d[:, 2]), -1, 1))))


def samples(rows, per_zone=6):
    """A spread of lit, dim, screen and dark panes near the drive in each zone."""
    out = []
    facing = street_facing(rows)
    for zone in ZONES:
        pool = [r for r in facing if zone_of(r["station"]) == zone and r["building"]]
        # Close to the drive and not far above the eye, so the room shows.
        pool.sort(key=lambda r: (r["dist"] + abs(r["y"] - r["route_y"] - EYE_M), r["id"]))
        chosen, seen = [], set()
        for want in ("lit warm", "lit cool", "lit neutral", "dim", "screen glow", "dark"):
            for r in pool:
                if r["id"] in seen or not classify(r).startswith(want):
                    continue
                chosen.append(r)
                seen.add(r["id"])
                break
        for r in chosen[:per_zone]:
            eye = np.array((r["rx"], r["route_y"] + EYE_M, r["rz"]))
            shares, rgb, angle = view_of(r, eye)
            p = room_params(r["tint"], r["tile"])
            q = {k: (v.item() if hasattr(v, "item") else v) for k, v in p.items()}
            floor_y, ceil_y, left, right, depth = room_box(r["width"], r["height"], r["office"], q)
            dx, dz = r["x"]-eye[0], r["z"]-eye[2]
            out.append(dict(
                zone=zone, window=r["id"], building=r["building"], street=r["street"],
                x=round(r["x"], 2), y=round(r["y"], 2), z=round(r["z"], 2),
                pane_w=round(r["width"], 2), pane_h=round(r["height"], 2), tile=r["tile"], tint=r["tint"],
                room=classify(r), room_w=round(right-left, 2), room_d=round(depth, 2), room_h=round(ceil_y-floor_y, 2),
                eye_x=round(eye[0], 2), eye_y=round(eye[1], 2), eye_z=round(eye[2], 2),
                eye_station=round(r["station"], 1), yaw_deg=round(math.degrees(math.atan2(dx, dz)), 1),
                distance_m=round(float(np.linalg.norm(np.array((r["x"], r["y"], r["z"]))-eye)), 1),
                incidence_deg=round(angle, 1),
                back=shares["back"], side=shares["side"], floor=shares["floor"], ceiling=shares["ceiling"],
                mean_rgb=" ".join(f"{c:.3f}" for c in rgb)))
    return out


def table_csv(rows):
    if not rows:
        return ""
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def summary(rows):
    facing = street_facing(rows)
    pairs = neighbours(facing)
    n = len(facing)
    return dict(
        apartment_windows=len(rows),
        street_facing=n,
        unlit_before=round(sum(r["old_level"] == 0 for r in facing)/n, 3),
        full_before=round(sum(r["old_level"] == 1 for r in facing)/n, 3),
        lit_after=round(sum(r["level"] == 1 for r in facing)/n, 3),
        dim_after=round(sum(0 < r["level"] < 1 for r in facing)/n, 3),
        screen_after=round(sum(r["screen"] for r in facing)/n, 3),
        neighbour_pairs=len(pairs),
        alike_neighbours_before=round(sum(look_old(a) == look_old(b) for a, b in pairs)/max(len(pairs), 1), 3),
        alike_neighbours_after=round(sum(look_new(a) == look_new(b) for a, b in pairs)/max(len(pairs), 1), 3),
    )


def shader_constants(text):
    """Pull the mirrored arrays out of the shader so tests can compare them."""
    out = {}
    for name in ("RoomWalls", "RoomLamps", "RoomCloth"):
        block = re.search(name + r"\[\d+\] = \{(.*?)\};", text, re.S).group(1)
        out[name] = tuple(tuple(float(x) for x in m.split(","))
                          for m in re.findall(r"half3\(([^)]*)\)", block))
    return out


OUTPUTS = {"buildings.csv": lambda rows: table_csv(building_table(rows)),
           "samples.csv": lambda rows: table_csv(samples(rows)),
           "summary.json": lambda rows: json.dumps(summary(rows), indent=2) + "\n"}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="compare with the committed outputs")
    args = ap.parse_args(argv)
    rows = survey()
    bad = 0
    for name, make in OUTPUTS.items():
        text = make(rows)
        path = HERE / name
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != text:
                print(f"stale: {name}")
                bad += 1
        else:
            path.write_text(text, encoding="utf-8")
    print(json.dumps(summary(rows), indent=2))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
