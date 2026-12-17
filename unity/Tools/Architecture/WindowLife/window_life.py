#!/usr/bin/env python3
"""Windows in motion on Ženské domovy (tasks 512–514): numpy mirror, survey and views.

Reads only repository files: the PD01 pack Smichov/Domovy.bytes, the shader and
the EveningRooms mirror of ApartmentRoom(). Needs numpy (and Pillow for --views).

    python3 -I unity/Tools/Architecture/WindowLife/window_life.py           # rewrite results.json
    python3 -I unity/Tools/Architecture/WindowLife/window_life.py --check   # exit 1 if stale
    python3 -I unity/Tools/Architecture/WindowLife/window_life.py --views   # also views.jpg
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
sys.path.insert(0, str(TOOLS / "EveningRooms"))
import evening_rooms as er  # noqa: E402

RESULTS = HERE / "results.json"
VIEWS = HERE / "views.jpg"
DT = 0.5          # survey step, s
SPAN = 600.0      # survey length, s (longer than every cycle, 120–183 s)
CHANGED = 0.01    # a pane counts as changed when its mean RGB moves this much


def u32(x):
    return int(x) & 0xFFFFFFFF


def room_hash(a):
    return int(er.room_hash(np.array([u32(a)], np.uint64))[0])


def smoothstep(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def frac(x):
    return x - math.floor(x)


def life(key, level, screen, t, enabled=True, probe=False):
    """Mirror of WindowLife() in window_life.hlsl. Returns (level, close, walker, sway)."""
    out = [float(level), 0.0, 9.0, 0.0]
    if not enabled or probe:
        return tuple(out)
    key = int(key)
    k = room_hash(key ^ 0x5bd1e995)
    pick = k & 15
    period = 120 + ((k >> 4) & 63)
    t = max(float(t), 0.0)
    s = frac(t / period + ((k >> 10) & 1023) / 1024.0) * period
    drape = (key >> 15) & 3
    if pick < 2:
        if level > 0:
            off = 20 + ((k >> 20) & 31)
            out[0] = level * (1 - smoothstep(40, 40.3, s) * (1 - smoothstep(40 + off, 40.3 + off, s)))
        elif not screen:
            on = 25 + ((k >> 20) & 31)
            bright = 1.0 if (k >> 25) & 1 else .32
            out[0] = bright * smoothstep(30, 30.3, s) * (1 - smoothstep(30 + on, 30.3 + on, s))
    elif pick < 4 and level > 0:
        u = (s - 60) / 6
        if 0 < u < 1:
            out[2] = 2.4 * u - 1.2 if (k >> 20) & 1 else 1.2 - 2.4 * u
    elif pick == 4 and level > 0:
        if drape == 1:
            hold = 30 + ((k >> 20) & 31)
            out[1] = .30 * smoothstep(50, 54, s) * (1 - smoothstep(54 + hold, 58 + hold, s))
        elif drape == 2:
            out[3] = .9 * math.sin(.8 * t + 2 * math.pi * ((k >> 20) & 255) / 256.0)
    return tuple(out)


def behaviour(key, level, screen):
    """Which animation a room gets: lights-off, lights-on, walker, curtain, sway or none."""
    k = room_hash(int(key) ^ 0x5bd1e995)
    pick, drape = k & 15, (int(key) >> 15) & 3
    if pick < 2:
        return "lights-off" if level > 0 else ("none" if screen else "lights-on")
    if pick < 4:
        return "walker" if level > 0 else "none"
    if pick == 4 and level > 0:
        return {1: "curtain", 2: "sway"}.get(drape, "none")
    return "none"


def shade(o, d, width, height, office, p, t=0.0, enabled=True, paint_value=.2, glass=1.0, far=0.0):
    """ApartmentRoom() with the WindowLife hooks. With enabled=False it is er.shade()."""
    lv = life(p["key"], p["level"], p["screen"], t, enabled)
    q = dict(p, level=lv[0])
    kind, h, (floor_y, ceil_y, left, right, depth) = er.trace(o, d, width, height, office, q)
    wall = np.array(er.ROOM_WALLS[q["wall"]])
    lamp = np.array(er.ROOM_LAMPS[q["lamp"]])
    surface = np.tile(wall, (len(o), 1))
    surface[kind == "ceiling"] = wall * 1.12
    planks = .86 + .14 * (np.mod(h[:, 0] * 5.5, 1) >= .5)
    surface[kind == "floor"] = er.FLOOR * planks[kind == "floor", None]
    surface[kind == "side"] = wall * .78
    cup = left + .35 + (right - left - 1.6) * q["g1"]
    inside = (kind == "back") & (h[:, 0] > cup) & (h[:, 0] < cup + 1.1) & (h[:, 1] < floor_y + 2.05)
    surface[inside] = er.CUPBOARD
    bulb = np.array((.5 * (left + right) + (q["g0"] - .5), ceil_y - .55, .45 * depth))
    to = bulb - h
    glow = .15 + 1.2 / (1 + .32 * np.sum(to * to, 1))
    room = surface * lamp * (glow * q["level"])[:, None]
    if lv[2] <= 8:
        x = left + (right - left) * (.5 + .5 * lv[2])
        a = (h[:, 0] - x) / .28
        body = 1 - er.smoothstep(floor_y + 1.55, floor_y + 1.80, h[:, 1])
        room = room * (1 - .55 * np.exp(-a * a) * body)[:, None]
    if q["screen"]:
        room += surface * np.array((.20, .30, .62)) * (.55 + .45 * np.clip(1 - np.abs(h[:, 0] - bulb[0]) * .5, 0, 1))[:, None]
    room += surface * er.SPILL
    mean = wall * (lamp * (.45 * q["level"]) + (np.array((.13, .20, .41)) if q["screen"] else 0) + er.SPILL)
    room = room * (1 - far) + mean * far
    dd = np.array(d, float)
    dd[:, 2] = np.maximum(dd[:, 2], .03)
    c = o + dd[:, :2] * (.12 / dd[:, 2:3])
    lit = lamp * (.15 + .85 * q["level"]) + (np.array((.12, .18, .38)) if q["screen"] else 0)
    fold = .72 + .28 * np.sin(c[:, 0] * 57.1 + lv[3])
    cloth = np.array(er.ROOM_CLOTH[q["cloth"]])
    if q["drape"] == 1:
        reach = .5 * width - (.10 + .22 * q["g2"]) * width
        reach -= lv[1] * width
        cover = er.smoothstep(reach - .02, reach + .02, np.abs(c[:, 0])) * (1 - .5 * far)
        room = room * (1 - cover[:, None]) + (cloth * lit * .45) * fold[:, None] * cover[:, None]
    elif q["drape"] == 2:
        k = .48 * (1 - .4 * far)
        room = room * (1 - k) + cloth * lit * .38 * k
    elif q["drape"] == 3:
        blind = er.smoothstep(-.02, .02, c[:, 1] - (.47 - .55 * q["g0"]) * height) * (1 - .5 * far)
        room = room * (1 - blind[:, None]) + (np.array((.86, .80, .68)) * lit * .40) * blind[:, None]
    return room * glass * np.clip(.55 + 2.2 * paint_value, 0, 1) * .7


# --- Panes ------------------------------------------------------------------

def panes(pack="Domovy"):
    rows = [r for r in er.apartment_panes() if r["pack"] == pack]
    for r in rows:
        r["tint8"] = int(r["color"][0, 0])
        r["tile"] = int(er.tile_index(*r["uv"].mean(0)))
        p = er.room_params(np.array([r["tint8"]]), np.array([r["tile"]]))
        r["p"] = {k: (v[0].item() if hasattr(v[0], "item") else v[0]) for k, v in p.items()}
        r["p"]["screen"] = bool(r["p"]["screen"])
        for name in ("lamp", "wall", "drape", "cloth"):
            r["p"][name] = int(r["p"][name])
        eu, ev, office = er.pane_frame(r["pos"], r["uv"])
        r["eu"], r["ev"], r["office"] = eu, ev, office
        r["width"], r["height"] = float(np.linalg.norm(eu)), float(np.linalg.norm(ev))
        r["centre"] = r["pos"].mean(0)
    return rows


def straight_rays(r, n=5):
    """n x n rays through the pane from an eye 12 m out and 3 m below its centre."""
    s = np.linspace(-.4, .4, n)
    gx, gy = np.meshgrid(s, s)
    o = np.column_stack([gx.ravel() * r["width"], gy.ravel() * r["height"]])
    d = np.column_stack([o[:, 0], o[:, 1] + 3.0, np.full(len(o), 12.0)])
    d /= np.linalg.norm(d, axis=1)[:, None]
    return o, d


def pane_mean(r, t, enabled=True):
    o, d = straight_rays(r)
    return shade(o, d, r["width"], r["height"], r["office"], r["p"], t, enabled).mean(0)


def survey(rows):
    from collections import Counter
    kinds = Counter(behaviour(r["p"]["key"], r["p"]["level"], r["p"]["screen"]) for r in rows)
    lit = sum(1 for r in rows if r["p"]["level"] > 0)
    times = np.arange(0, SPAN, DT)
    animated = [r for r in rows if behaviour(r["p"]["key"], r["p"]["level"], r["p"]["screen"]) != "none"]
    base = {id(r): pane_mean(r, 0, enabled=False) for r in animated}
    changed_at = np.zeros(len(times), int)
    ever = set()
    lum = np.array((.2126, .7152, .0722))
    max_step = 0.0
    for r in animated:
        prev = None
        for i, t in enumerate(times):
            m = pane_mean(r, t)
            if np.abs(m - base[id(r)]).max() > CHANGED:
                changed_at[i] += 1
                ever.add(id(r))
            if prev is not None:
                max_step = max(max_step, float(abs((m - prev) @ lum)))
            prev = m
    return {
        "domovy_sash_panes": len(rows),
        "lit_or_dim_rooms": lit,
        "behaviour_counts": dict(sorted(kinds.items())),
        "animated_rooms": len(animated),
        "share_animated": round(len(animated) / len(rows), 4),
        "survey_seconds": SPAN,
        "survey_step_s": DT,
        "panes_changed_at_some_time": len(ever),
        "panes_changed_at_once": {"min": int(changed_at.min()), "mean": round(float(changed_at.mean()), 2),
                                  "max": int(changed_at.max())},
        "largest_luminance_step_per_half_second": round(max_step, 4),
    }


def disabled_identity(rows, count=200):
    """Life switched off (every other façade) equals the EveningRooms mirror exactly."""
    houses = panes("Houses")[:: max(1, len(panes("Houses")) // count)][:count]
    worst = 0.0
    for r in rows[:count] + houses:
        o, d = straight_rays(r)
        a = er.shade(o, d, r["width"], r["height"], r["office"], dict(r["p"], level=float(r["p"]["level"])))
        b = shade(o, d, r["width"], r["height"], r["office"], r["p"], t=123.4, enabled=False)
        worst = max(worst, float(np.abs(a - b).max()))
    return {"panes_compared": len(rows[:count]) + len(houses), "max_abs_difference": worst}


def results():
    rows = panes()
    out = survey(rows)
    out["disabled_equals_evening_rooms"] = disabled_identity(rows)
    out["note"] = ("Offline numpy mirror at a street-level look (12 m out, 3 m below the pane centre). "
                   "Paint value 0.2 and full pane glass; no atlas sampling, fog or exposure. Not a Unity frame.")
    return out


# --- Views --------------------------------------------------------------------

def render(rows, t, enabled, eye, target, size=(320, 200), fov=50.0):
    w, h = size
    fwd = target - eye
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, (0, 1, 0)); right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    f = 1 / math.tan(math.radians(fov) / 2)
    xs = (np.arange(w) + .5) / w * 2 - 1
    ys = 1 - (np.arange(h) + .5) / h * 2
    gx, gy = np.meshgrid(xs * w / h, ys)
    rays = gx[..., None] * right + gy[..., None] * up + f * fwd
    rays = rays.reshape(-1, 3)
    rays /= np.linalg.norm(rays, axis=1)[:, None]
    img = np.tile(np.array((.006, .006, .007)), (len(rays), 1))
    depth = np.full(len(rays), np.inf)
    for r in rows:
        n = np.cross(r["eu"], r["ev"]); n /= np.linalg.norm(n)
        if np.dot(n, eye - r["centre"]) < 0:
            n = -n
        if np.dot(n, eye - r["centre"]) <= 0:
            continue
        den = rays @ n
        tt = np.where(den < -1e-6, ((r["centre"] - eye) @ n) / np.where(den == 0, 1, den), np.inf)
        hit = eye + rays * tt[:, None]
        rel = hit - r["centre"]
        a = rel @ r["eu"] / (r["width"] ** 2)
        b = rel @ r["ev"] / (r["height"] ** 2)
        m = (np.abs(a) < .42) & (np.abs(b) < .42) & (tt < depth) & (tt > 0)
        if not m.any():
            continue
        idx = np.where(m)[0]
        up_sign = -1 if r["ev"][1] < 0 else 1
        o = np.column_stack([a[idx] * r["width"], up_sign * b[idx] * r["height"]])
        ray = rays[idx]
        eu = r["eu"] / r["width"]; ev = r["ev"] / r["height"]
        d = np.column_stack([ray @ eu, up_sign * (ray @ ev), np.maximum(-(ray @ n), .03)])
        img[idx] = shade(o, d, r["width"], r["height"], r["office"], r["p"], t, enabled, far=0.0)  # the eye stays inside 55 m
        depth[idx] = tt[idx]
    return img.reshape(h, w, 3)


def to_srgb8(img, exposure=2.2):
    x = np.clip(img * exposure, 0, 1)
    x = np.where(x <= .0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - .055)
    return (x * 255 + .5).astype(np.uint8)


def view_setup(rows):
    """The main street wall, seen from the pavement 16 m out at eye height."""
    angles = np.round(np.degrees([math.atan2(r["normal"][0], r["normal"][2]) for r in rows]))
    vals, counts = np.unique(angles, return_counts=True)
    main = vals[np.argmax(counts)]
    group = [r for r, a in zip(rows, angles) if abs(a - main) <= 2]
    n = np.mean([r["normal"] for r in group], 0); n[1] = 0; n /= np.linalg.norm(n)
    # Keep the outermost wall plane facing that way, so no other wing stands in front.
    offset = np.array([r["centre"] @ n for r in group])
    group = [r for r, o in zip(group, offset) if o > offset.max() - 1.0]
    moving = [r["centre"] for r in group if behaviour(r["p"]["key"], r["p"]["level"], r["p"]["screen"]) != "none"]
    c = np.median(moving, 0)
    base = min(r["pos"][:, 1].min() for r in group)
    eye = c + n * 16.0
    eye[1] = base - 1.0 + 1.6  # assumes the street lies about 1 m below the lowest sash
    target = c.copy(); target[1] = base + 7.0
    return group, eye, target, float(main)


def views(path=VIEWS, times=(30.0, 70.0, 110.0, 150.0)):
    from PIL import Image, ImageDraw
    rows = panes()
    group, eye, target, heading = view_setup(rows)
    size = (360, 240)
    frames = [to_srgb8(render(group, 0.0, False, eye, target, size, 62.0))]
    frames += [to_srgb8(render(group, t, True, eye, target, size, 62.0)) for t in times]
    labels = ["original rooms (static)"] + [f"WindowLife, drive clock {t:g} s" for t in times]
    h, w = frames[0].shape[:2]
    diff = np.max([np.abs(f.astype(int) - frames[0].astype(int)).max(2) for f in frames[1:]], 0)
    tiles = frames + [np.stack([np.clip(diff * 4, 0, 255).astype(np.uint8)] * 3, 2)]
    labels.append("largest change over the four times, x4")
    sheet = Image.new("RGB", (w * 3, (h + 14) * 2), (18, 18, 18))
    draw = ImageDraw.Draw(sheet)
    for i, (im, lab) in enumerate(zip(tiles, labels)):
        x, y = (i % 3) * w, (i // 3) * (h + 14)
        sheet.paste(Image.fromarray(im), (x, y + 14))
        draw.text((x + 4, y + 1), lab, fill=(220, 220, 220))
    sheet.save(path, quality=85)
    pane = frames[0].max(2) > 12
    changed = [float(((np.abs(f.astype(int) - frames[0].astype(int)).max(2) > 6) & pane).sum() / max(pane.sum(), 1))
               for f in frames[1:]]
    return {"facade_heading_deg": heading, "panes_in_view_group": len(group),
            "eye": [round(float(v), 2) for v in eye], "target": [round(float(v), 2) for v in target],
            "image_px": list(size), "times_s": list(times),
            "share_of_window_pixels_changed_vs_static": [round(c, 4) for c in changed]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--views", action="store_true")
    args = parser.parse_args(argv)
    out = results()
    if args.views or not args.check:
        old = json.loads(RESULTS.read_text()) if RESULTS.exists() else {}
        out["views"] = views() if args.views else old.get("views")
    else:
        out["views"] = json.loads(RESULTS.read_text()).get("views")
    text = json.dumps(out, indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if RESULTS.read_text(encoding="utf-8") != text:
            print("results.json is stale", file=sys.stderr)
            return 1
        print("results.json is current")
        return 0
    RESULTS.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
