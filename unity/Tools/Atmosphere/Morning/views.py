"""Offline comparison views: afternoon vs clear morning at three PhotoWalk
anchors (Anděl, Na Konvářce, the valley from the hill).

This is NOT a Unity frame and not the PragueSurface/PragueSky shaders. It ray
casts the baked packs with PhotoWalk's World, shades a neutral grey albedo with
Lambert sun (with cast shadows), the preset's trilight ambient and exp2 fog
with the preset's colour and density. It shows where light and shadow fall
and how the haze changes, nothing more.

    python3 -B unity/Tools/Atmosphere/Morning/views.py [--write]
Needs numpy and Pillow. A few minutes.
"""
import csv, json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(TOOLS, "PhotoWalk"))
sys.path.insert(0, HERE)
import world as W  # noqa: E402
import morning  # noqa: E402

ANCHORS = ("andel-golden-corner", "konvarce-vysehrad", "konvarce-pankrac-dusk")
LABELS = {"andel-golden-corner": "Andel", "konvarce-vysehrad": "Na Konvarce", "konvarce-pankrac-dusk": "Valley from the hill"}  # ASCII: PIL default font
SIZE = (128, 80)
VFOV = 50.0
REACH = 900.0
SHADOW_SAMPLES = 150

def rgb(c): return np.array(c[:3], float) / 255.0

AFTERNOON = dict(euler=(31.0, 55.0), tint=rgb((255, 223, 177)), power=1.45, shadow=.9,
                 sky=rgb((177, 201, 223)), equator=rgb((184, 151, 124)), ground=rgb((104, 83, 69)),
                 fog=rgb((231, 199, 157)), density=.004)

def morning_look():
    p = morning.build(); d = p["design"]
    return dict(euler=tuple(p["light_euler"][:2]), tint=rgb(d["tint"]), power=d["intensity"], shadow=d["shadow_strength"],
                sky=rgb(d["ambient_sky"]), equator=rgb(d["ambient_equator"]), ground=rgb(d["ambient_ground"]),
                fog=rgb(d["fog"]), density=d["fog_density"])

def anchors():
    with open(os.path.join(TOOLS, "PhotoWalk", "views.csv"), encoding="utf-8") as fh:
        rows = {r["id"]: r for r in csv.DictReader(fh)}
    return [rows[a] for a in ANCHORS]

def rays(row):
    eye = np.array([float(row["eye_x"]), float(row["eye_y"]), float(row["eye_z"])])
    yaw, pitch = float(row["yaw_deg"]), float(row["pitch_deg"])
    f = W.forward(yaw, pitch)
    right = np.cross([0, 1, 0], f); right /= np.linalg.norm(right)
    up = np.cross(f, right)
    w, h = SIZE
    t = math.tan(math.radians(VFOV) / 2)
    xs = (np.arange(w) + .5) / w * 2 - 1
    ys = 1 - (np.arange(h) + .5) / h * 2
    X, Y = np.meshgrid(xs * t * w / h, ys * t)
    d = f[None, None] + X[..., None] * right + Y[..., None] * up
    d /= np.linalg.norm(d, axis=2, keepdims=True)
    return eye, d.reshape(-1, 3)

def cast(wd, eye, dirs, reach, chunk=1200):
    t = np.full(len(dirs), np.inf); which = np.full(len(dirs), -1)
    ids_all = np.arange(len(wd.tri))
    for s in range(0, len(dirs), chunk):
        ends = eye + dirs[s:s + chunk] * reach
        tt, ww, _ = wd.first_hit(eye, ends, ids_all)
        t[s:s + chunk] = tt * reach; which[s:s + chunk] = ww
    return t, which

def shadowed(wd, points, sun, reach=300.0):
    out = np.zeros(len(points), bool)
    ids_all = np.arange(len(wd.tri))
    for i, p in enumerate(points):
        o = p + sun * .05
        ids = wd.near_segment(o, o + sun * reach, pad=2.0)
        tt, _, _ = wd.first_hit(o, (o + sun * reach)[None], ids)
        out[i] = np.isfinite(tt[0])
    return out

def shade(wd, eye, dirs, t, which, look, shadows):
    pitch, yaw = look["euler"]
    sun = -W.forward(yaw, pitch)
    hit = np.isfinite(t)
    col = np.tile(look["fog"], (len(dirs), 1))
    p = eye + dirs[hit] * t[hit, None]
    n = wd.normal[which[hit]].copy()
    flip = (n * dirs[hit]).sum(1) > 0
    n[flip] *= -1
    ndl = np.clip(n @ sun, 0, 1)
    lit = 1 - look["shadow"] * shadows[hit] if shadows is not None else np.ones(int(hit.sum()))
    up = n[:, 1:2]
    amb = np.where(up > 0, look["equator"] + (look["sky"] - look["equator"]) * up,
                   look["equator"] + (look["equator"] - look["ground"]) * up)
    c = .6 * (look["tint"] * look["power"] * (ndl * lit)[:, None] + .55 * amb)
    fogf = np.exp(-(look["density"] * t[hit]) ** 2)[:, None]
    col[hit] = c * fogf + look["fog"] * (1 - fogf)
    col = col / (1 + col)  * 1.6  # simple tone curve for viewing
    return np.clip(col, 0, 1), sun, ndl

def main(argv):
    from PIL import Image, ImageDraw
    wd = W.World()
    looks = {"afternoon": AFTERNOON, "morning": morning_look()}
    w, h = SIZE
    sheet = Image.new("RGB", (w * 2 * 2 + 6, (h * 2 + 14) * len(ANCHORS)), (20, 20, 20))
    stats = {}
    for r, row in enumerate(anchors()):
        eye, dirs = rays(row)
        t, which = cast(wd, eye, dirs, REACH)
        hit = np.isfinite(t)
        pts = eye + dirs[hit] * t[hit, None]
        for c, (name, look) in enumerate(looks.items()):
            pitch, yaw = look["euler"]
            sun = -W.forward(yaw, pitch)
            # Cast shadows only on a fixed sample of hit points (stats); the
            # image itself is Lambert without cast shadows.
            rng = np.random.default_rng(440)
            sample = rng.choice(len(pts), min(SHADOW_SAMPLES, len(pts)), replace=False)
            sample_shadow = shadowed(wd, pts[sample], sun)
            col, _, ndl = shade(wd, eye, dirs, t, which, look, None)
            img = Image.fromarray((col.reshape(h, w, 3) * 255).astype(np.uint8)).resize((w * 2, h * 2), Image.NEAREST)
            x0, y0 = c * (w * 2 + 6), r * (h * 2 + 14) + 14
            sheet.paste(img, (x0, y0))
            ImageDraw.Draw(sheet).text((x0 + 2, y0 - 13), "%s - %s" % (LABELS[row["id"]], name), fill=(230, 230, 230))
            facing = ndl > 0
            sunlit = facing[sample] & ~sample_shadow
            stats.setdefault(row["id"], {})[name] = {
                "geometry_pixels": int(hit.sum()),
                "facing_sun_fraction": round(float(facing.mean()), 4),
                "shadow_samples": int(len(sample)),
                "sunlit_fraction_of_samples": round(float(sunlit.mean()), 4),
                "mean_luma": round(float((col @ [.2126, .7152, .0722]).mean()), 4),
            }
    out = {"note": "Offline Lambert + fog approximation from PhotoWalk anchors; not Unity.", "size": SIZE,
           "vfov": VFOV, "anchors": stats}
    print(json.dumps(out, indent=1, ensure_ascii=False))
    if "--write" in argv:
        sheet.save(os.path.join(HERE, "views.jpg"), quality=86)
        with open(os.path.join(HERE, "views.json"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")

if __name__ == "__main__":
    main(sys.argv[1:])
