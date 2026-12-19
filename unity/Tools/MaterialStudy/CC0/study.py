#!/usr/bin/env python3
"""CC0 material shortlist: fetch 1K colour+normal maps to a scratch dir (never into git),
measure them against the game's existing textures, draw a sheet, test-bake a scratch atlas.
  python3 -I study.py fetch  <scratch>      download the sets in sets.csv
  python3 -I study.py sheet  <scratch> <out_dir>   metrics.csv, sheet.jpg, scratch_atlas.png
Needs numpy + Pillow. Nothing it writes belongs in Git."""
import csv, io, json, sys, os, urllib.request, zipfile
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "..", "..", "Assets", "PragueDrive", "Resources", "Smichov")
REF = {"plaster": "FacadeLime.png", "asphalt": "Asphalt.png", "setts": "Setts.png", "roof": None}
TILE = {"plaster": 512, "asphalt": 512, "setts": 512, "roof": 512}  # px per role in the test atlas
PICK = {"plaster": "Plaster003", "asphalt": "Asphalt031", "setts": "PavingStones119", "roof": "RoofingTiles012A"}
UA = {"User-Agent": "gtv-material-study"}

def rows():
    return list(csv.DictReader(open(os.path.join(HERE, "sets.csv"))))

def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA)).read()

def fetch(d):
    os.makedirs(d, exist_ok=True)
    for r in rows():
        i = r["id"]
        if r["source"] == "ambientcg":
            z = zipfile.ZipFile(io.BytesIO(get(f"https://ambientcg.com/get?file={i}_1K-JPG.zip")))
            for n in z.namelist():
                if n.endswith(("_Color.jpg", "_NormalGL.jpg")):
                    open(os.path.join(d, f"{i}_" + n.rsplit("_", 1)[1]), "wb").write(z.read(n))
        else:
            f = json.loads(get(f"https://api.polyhaven.com/files/{i}"))
            open(os.path.join(d, f"{i}_Color.jpg"), "wb").write(get(f["Diffuse"]["1k"]["jpg"]["url"]))
            open(os.path.join(d, f"{i}_NormalGL.jpg"), "wb").write(get(f["nor_gl"]["1k"]["jpg"]["url"]))
        print("fetched", i)

def lum(a):
    return a[..., :3] @ np.array([0.2126, 0.7152, 0.0722])

def seam(a):
    """wrap-edge step / mean interior step; 1 = seamless, >>1 = visible seam."""
    l = lum(a)
    e = (np.abs(l[:, 0] - l[:, -1]).mean() + np.abs(l[0] - l[-1]).mean()) / 2
    i = (np.abs(np.diff(l, axis=1)).mean() + np.abs(np.diff(l, axis=0)).mean()) / 2
    return e / max(i, 1e-6)

def repeat(a):
    """distant repetition: share of 0.5-tile block contrast vs full contrast."""
    l = lum(a); n = l.shape[0] // 2
    b = l[: n * 2, : n * 2].reshape(2, n, 2, n).mean((1, 3))
    return float(b.std() / max(l.std(), 1e-6))

def load(p, size):
    return np.asarray(Image.open(p).convert("RGB").resize((size, size), Image.LANCZOS))

def metrics(a, nrm=None):
    m = a.reshape(-1, 3).mean(0)
    out = {"mean_rgb": "%d/%d/%d" % tuple(m), "lum_std": round(float(lum(a).std()), 2),
           "seam": round(float(seam(a)), 2), "block_contrast": round(repeat(a), 3)}
    if nrm is not None:
        n = nrm.astype(float) / 127.5 - 1
        out["normal_mean_z"] = round(float(n[..., 2].mean()), 3)
    return out

def sheet(d, out):
    os.makedirs(out, exist_ok=True)
    R = rows(); T = 256
    cols = {k: [r for r in R if r["role"] == k] for k in REF}
    W = max(len(v) for v in cols.values()) + 1
    im = Image.new("RGB", (W * T, 4 * (T + 18)), (30, 30, 30)); dr = ImageDraw.Draw(im)
    csvo = csv.writer(open(os.path.join(out, "metrics.csv"), "w", newline=""))
    csvo.writerow(["role", "id", "source", "mean_rgb", "lum_std", "seam", "block_contrast", "normal_mean_z"])
    atlas = Image.new("RGB", (4 * 512, 512)); best = {}
    for y, (role, lst) in enumerate(cols.items()):
        ref = REF[role]
        items = ([("existing " + ref, os.path.join(RES, ref))] if ref else [("(no roof texture)", None)])
        for r in lst:
            items.append((r["id"], os.path.join(d, r["id"] + "_Color.jpg")))
        for x, (name, p) in enumerate(items):
            dr.text((x * T + 3, y * (T + 18) + 2), name[:34], fill=(255, 255, 255))
            if p is None: continue
            a = load(p, 512)
            # 2x2 tiling shows the seam and repetition; shrink to cell
            t = np.tile(a, (2, 2, 1))
            im.paste(Image.fromarray(t).resize((T, T), Image.LANCZOS), (x * T, y * (T + 18) + 16))
            if name.startswith("existing"):
                continue
            nrm = load(p.replace("_Color", "_NormalGL"), 512)
            mt = metrics(a, nrm)
            csvo.writerow([role, name, next(r["source"] for r in lst if r["id"] == name)] + list(mt.values()))
            if name == PICK[role]: best[role] = (name, a)  # the shortlist pick goes in the scratch atlas
    for x, role in enumerate(REF):
        if role in best: atlas.paste(Image.fromarray(best[role][1]), (x * 512, 0))
    im.convert("RGB").save(os.path.join(out, "sheet.jpg"), quality=85)
    atlas.save(os.path.join(out, "scratch_atlas.png"))
    json.dump({r: best[r][0] for r in best}, open(os.path.join(out, "atlas_contents.json"), "w"))
    print("wrote sheet.jpg, metrics.csv, scratch_atlas.png (2048x512, colour only, outside the shared atlas)")

if __name__ == "__main__":
    c = sys.argv[1]
    fetch(sys.argv[2]) if c == "fetch" else sheet(sys.argv[2], sys.argv[3])
