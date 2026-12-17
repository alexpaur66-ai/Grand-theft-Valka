"""Offline before/after views of the display window (not a Unity frame).

    python3 render.py --before <clean checkout> --after <installed checkout> [--out views.jpg]

Flat software raster of the Stroupežnického house only, with the real
FacadeBays atlas on painted panes, vertex colours elsewhere, Lambert sun on
FacadeLime and no light on the unlit Showcase batch. Glass is drawn as a
35 % tinted overlay. No shadows, fog, reflections, neighbours or ground
detail. Dusk panels darken lit materials to 22 % and keep both the painted
shop tile and the Showcase batch at full brightness, so they do not show
the production blue-hour shader.
"""

import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

CHILD = r'''
import sys, math
from collections import defaultdict
root, out = sys.argv[1], sys.argv[2]
sys.path[:0] = [root + '/unity/Tools/Smichov', root + '/unity/Tools/Architecture', root + '/unity/Tools']
import numpy as np
from PIL import Image
import buildings as art
from AndelFronts import streetfront
city = art.City()
i, (rec, shape) = next((i, p) for i, p in enumerate(city.parcels) if p[0]['id'] == streetfront.KEY)
house = art.Building(rec, shape, city.parts[i], city, defaultdict(art.Batch))
house.bake()
atlas = np.asarray(Image.open(root + '/unity/Assets/PragueDrive/Resources/Smichov/FacadeBays.png').convert('RGB'), dtype=np.float32)
A = atlas.shape[0]
a, b = (-87.397, -86.327), (-90.469, -66.795)
face = art.Wall(a, b, {art.LIME: None})
n = np.array([face.tz, 0, -face.tx])
sun = np.array([.45, .75, .48]); sun /= np.linalg.norm(sun)
W, H = 560, 360
def view(u, d, y, tu, ty, fov):
    eye = np.array(face.at(u, y, d)); tgt = np.array(face.at(tu, ty, -.3))
    f = tgt-eye; f /= np.linalg.norm(f)
    r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r); up = np.cross(r, f)
    return eye, f, r, up, 1/math.tan(math.radians(fov)/2)
G = 1.84
VIEWS = [view(20.4, 2.6, G+1.6, 18.6, 3.1, 50), view(25.0, 9.0, G+1.1, 18.6, 3.0, 40)]
tris = []
for name, bt in house.batches.items():
    if not bt.indices: continue
    P = np.asarray(bt.points, float); C = np.asarray(bt.colors, float)[:, :3]; U = np.asarray(bt.uv, float)
    for t in bt.indices:
        tris.append((name, P[list(t)], C[list(t)], U[list(t)]))
def render(cam, dusk):
    eye, f, r, up, k = cam
    img = np.zeros((H, W, 3), np.float32); img[:] = (40, 44, 52) if dusk else (176, 196, 214)
    img[H//2:] = (52, 50, 48) if dusk else (128, 124, 118)
    zb = np.full((H, W), np.inf)
    glass = []
    for name, P, C, U in tris:
        rel = P-eye; z = rel @ f
        if (z < .1).any(): continue
        sx = W/2 + (rel @ r)/z*k*H/2; sy = H/2 - (rel @ up)/z*k*H/2
        x0, x1 = int(max(0, sx.min())), int(min(W-1, sx.max())+1)
        y0, y1 = int(max(0, sy.min())), int(min(H-1, sy.max())+1)
        if x0 >= x1 or y0 >= y1: continue
        nrm = np.cross(P[1]-P[0], P[2]-P[0]); ln = np.linalg.norm(nrm)
        if ln < 1e-9: continue
        nrm /= ln
        if nrm @ (eye-P[0]) <= 0: continue
        if name == 'ShopGlass': glass.append((sx, sy, z, P, nrm)); continue
        xs, ys = np.meshgrid(np.arange(x0, x1)+.5, np.arange(y0, y1)+.5)
        d = (sy[1]-sy[2])*(sx[0]-sx[2])+(sx[2]-sx[1])*(sy[0]-sy[2])
        if abs(d) < 1e-9: continue
        w0 = ((sy[1]-sy[2])*(xs-sx[2])+(sx[2]-sx[1])*(ys-sy[2]))/d
        w1 = ((sy[2]-sy[0])*(xs-sx[2])+(sx[0]-sx[2])*(ys-sy[2]))/d
        w2 = 1-w0-w1
        m = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
        if not m.any(): continue
        iz = w0/z[0]+w1/z[1]+w2/z[2]; zz = 1/iz
        sub = zb[y0:y1, x0:x1]; m &= zz < sub
        if not m.any(): continue
        col = (w0[..., None]*C[0]+w1[..., None]*C[1]+w2[..., None]*C[2])
        if name == 'FacadeBays':
            uv = ((w0/z[0])[..., None]*U[0]+(w1/z[1])[..., None]*U[1]+(w2/z[2])[..., None]*U[2])*zz[..., None]
            tx = np.clip((uv[..., 0]*A).astype(int), 0, A-1); ty = np.clip(((1-uv[..., 1])*A).astype(int), 0, A-1)
            col = col/255*atlas[ty, tx]
            shade = 1.0 if dusk else .55+.45*max(0, nrm @ sun)
        elif name == 'Showcase':
            shade = 1.0
        else:
            shade = .22*(.6+.4*max(0, nrm @ sun)) if dusk else .5+.55*max(0, nrm @ sun)
        sub[m] = zz[m]
        img[y0:y1, x0:x1][m] = (col*shade)[m]
    for sx, sy, z, P, nrm in glass:
        x0, x1 = int(max(0, sx.min())), int(min(W-1, sx.max())+1)
        y0, y1 = int(max(0, sy.min())), int(min(H-1, sy.max())+1)
        xs, ys = np.meshgrid(np.arange(x0, x1)+.5, np.arange(y0, y1)+.5)
        d = (sy[1]-sy[2])*(sx[0]-sx[2])+(sx[2]-sx[1])*(sy[0]-sy[2])
        if abs(d) < 1e-9: continue
        w0 = ((sy[1]-sy[2])*(xs-sx[2])+(sx[2]-sx[1])*(ys-sy[2]))/d
        w1 = ((sy[2]-sy[0])*(xs-sx[2])+(sx[0]-sx[2])*(ys-sy[2]))/d
        w2 = 1-w0-w1
        zz = 1/(w0/z[0]+w1/z[1]+w2/z[2])
        m = (w0 >= 0) & (w1 >= 0) & (w2 >= 0) & (zz < zb[y0:y1, x0:x1])
        tint = np.array((64, 87, 99), np.float32)*(0.3 if dusk else 1)
        img[y0:y1, x0:x1][m] = img[y0:y1, x0:x1][m]*.65+tint*.35
    return np.clip(img, 0, 255).astype(np.uint8)
rows = [np.concatenate([render(c, dusk) for c in VIEWS], 1) for dusk in (False, True)]
Image.fromarray(np.concatenate(rows, 0)).save(out)
'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--before', type=Path, required=True)
    p.add_argument('--after', type=Path, required=True)
    p.add_argument('--out', type=Path, default=HERE / 'views.jpg')
    a = p.parse_args()
    from PIL import Image, ImageDraw
    parts = []
    for tag, root in (('before', a.before), ('after', a.after)):
        tmp = Path(f'/tmp/andel-glazing-{tag}.png')
        subprocess.run([sys.executable, '-B', '-c', CHILD, str(root), str(tmp)], check=True)
        parts.append(Image.open(tmp))
    w, h = parts[0].size
    sheet = Image.new('RGB', (w, h*2+48), (20, 20, 20))
    pen = ImageDraw.Draw(sheet)
    for i, (img, tag) in enumerate(zip(parts, ('Before: flat painted KNIHY pane', 'After: 0.95 m display, shelves, table, gilt lettering'))):
        y = i*(h+24)
        pen.text((8, y+6), tag + '  |  columns: on foot 2.6 m out, car 9 m out  |  rows: day, dusk (simplified)', fill=(235, 235, 235))
        sheet.paste(img, (0, y+24))
    sheet.save(a.out, quality=84)
    print(a.out)


if __name__ == '__main__':
    main()
