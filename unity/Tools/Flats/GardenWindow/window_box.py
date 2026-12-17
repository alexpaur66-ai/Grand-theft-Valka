#!/usr/bin/env python3
"""Tasks 311-313: a planted window box outside the Na Konvářce garden flat.

Original geometry. Builds the box in the flat's local frame (Tools/Flats/
layout.py: origin at the front-door centre on the street wall, +X right as
you enter, +Y up from the flat floor, +Z into the house, so the street is at
Z < 0) and checks it against the installed district packs and the room.

    python3 -B unity/Tools/Flats/GardenWindow/window_box.py          # write box.json, box.obj, report.json
    python3 -B unity/Tools/Flats/GardenWindow/window_box.py --check  # rebuild in memory and compare

Use --pack to write the district resource. See README.md for the measured
fit and HOOKS.md for the integration point.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import random
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(TOOLS / 'PhotoWalk'))
from layout import HILL, turn_vectors  # noqa: E402
from mesh import Mesh  # noqa: E402

SEED = 311
# Exterior opening, measured from the installed Smichov/Houses.bytes in this
# frame (see measure_opening): stone sill top, sill nose, inner faces of the
# reveal, glass plane. FlatView clips street scenery inward of Z = -0.055.
SILL_TOP = .717
SILL_NOSE = -.194
REVEAL = (-4.236, -2.548)
GLASS_Z = -.039
CLIP_Z = -.055
WALL_FACE_Z = -.009
U, SILL, HEAD, WIDTH = HILL.windows[0]

TRAY = dict(x=(U-.80, U+.80), y=(SILL_TOP, SILL_TOP+.02), z=(-.262, -.080))
BOX = dict(x=(U-.77, U+.77), y=(SILL_TOP+.02, SILL_TOP+.18), z=(-.252, -.090))
WALL = .009
SOIL_Y = .884
PACK = 'Smichov/GardenWindow'
PLANT_TOP = 1.00            # local Y; 0.28 m above the sill top
COLORS = dict(tray='#3b443a', box='#9d5a3c', rim='#b06a48', soil='#3a2a1e', steel='#2e2f30',
              leaf=('#3f6b2e', '#4f7c35', '#35592a', '#5b8a3c'), trail=('#46723a', '#3a6131'),
              flower=('#b8323a', '#c94b4f', '#ece5d6'))


def solid_boxes():
    """Bounds of the tray and planter for checks against existing scenery."""
    t, b = TRAY, BOX
    return [('tray', (t['x'][0], t['y'][0], t['z'][0]), (t['x'][1], t['y'][1], t['z'][1])),
            ('box', (b['x'][0], b['y'][0], b['z'][0]), (b['x'][1], b['y'][1], b['z'][1]))]


def _planter(mesh):
    """An open clay shell with inward walls, a base and soil below the lip."""
    x0, x1 = BOX['x']
    y0, y1 = BOX['y']
    z0, z1 = BOX['z']

    def ring(y, inset=0.):
        return [(x0+inset, y, z0+inset), (x1-inset, y, z0+inset),
                (x1-inset, y, z1-inset), (x0+inset, y, z1-inset)]

    outer_base, outer_lip = ring(y0), ring(y1)
    inner_base, inner_lip = ring(y0+WALL, WALL), ring(y1, WALL)
    for i in range(4):
        j = (i + 1) % 4
        mesh.face([outer_base[i], outer_lip[i], outer_lip[j], outer_base[j]], COLORS['box'])
        mesh.face([inner_base[i], inner_base[j], inner_lip[j], inner_lip[i]], COLORS['box'])
        mesh.face([outer_lip[i], inner_lip[i], inner_lip[j], outer_lip[j]], COLORS['rim'])
    mesh.face(outer_base, COLORS['box'])
    mesh.face(inner_base[::-1], COLORS['box'])
    mesh.face(ring(SOIL_Y, WALL+.0003)[::-1], COLORS['soil'])


def _leaf(m, base, direction, side, length, width, color):
    """A pointed leaf: four vertices, drawn on both sides (four triangles)."""
    base, d, s = (np.asarray(v, float) for v in (base, direction, side))
    d /= np.linalg.norm(d)
    s -= d*np.dot(s, d)
    s /= np.linalg.norm(s)
    tip = base + d*length
    mid = base + d*length*.45
    pts = [tuple(base), tuple(mid + s*width*.5), tuple(tip), tuple(mid - s*width*.5)]
    for tri in ((pts[0], pts[1], pts[2]), (pts[0], pts[2], pts[3])):
        m.face(tri, color, 'paint')
        m.face(tri[::-1], color, 'paint')


def _stem(mesh, base, tip, width, color):
    direction = np.asarray(tip) - base
    _leaf(mesh, base, direction, (1, 0, 0), np.linalg.norm(direction), width, color)


def build():
    """Return (solid Mesh, leaf Mesh, anchors) in the flat's local frame."""
    rng = random.Random(SEED)
    hard, soft = Mesh(), Mesh()
    t, b = TRAY, BOX
    centre = lambda r: (sum(r['x'])/2, sum(r['y'])/2, sum(r['z'])/2)
    size = lambda r: (r['x'][1]-r['x'][0], r['y'][1]-r['y'][0], r['z'][1]-r['z'][0])
    hard.box(centre(t), size(t), COLORS['tray'], 'paint')
    # Drainage lip on the open front of the tray, 1 cm proud of the box.
    hard.box((U, SILL_TOP+.03, t['z'][0]+.005), (1.60, .02, .01), COLORS['tray'], 'paint')
    _planter(hard)
    hard.box((U, b['y'][1]-.006, b['z'][0]-.006), (1.56, .012, .012), COLORS['rim'], 'paint')
    # Two steel stays from the wall face below the sill to the tray front.
    for dx in (-.55, .55):
        x = U+dx
        hard.box((x, .529, WALL_FACE_Z-.004), (.020, .118, .009), COLORS['steel'], 'metal')
        hard.rod((x, .477, WALL_FACE_Z-.009), (x, SILL_TOP-.002, t['z'][0]+.012),
                 .008, COLORS['steel'], 'metal', 6)
    # Three upright clumps with small flower heads.
    clumps = []
    for k, cx in enumerate((U-.50, U, U+.50)):
        cz = sum(b['z'])/2 + rng.uniform(-.015, .015)
        top = PLANT_TOP - rng.uniform(0, .06)
        clumps.append((round(cx, 4), round(cz, 4), round(top, 4)))
        for i in range(34):
            a = rng.uniform(0, 2*math.pi)
            r = rng.uniform(0, .17)
            base = (cx + r*math.cos(a)*.9, SOIL_Y-rng.uniform(.0005, .004),
                    np.clip(cz + r*math.sin(a)*.35, b['z'][0]+WALL+.007, b['z'][1]-WALL-.007))
            lift = rng.uniform(.35, 1.1)
            d = (math.cos(a), lift, math.sin(a)*.6)
            length = min(rng.uniform(.07, .11), (top-base[1])*np.linalg.norm(d)/lift)
            _leaf(soft, base, d, (-math.sin(a), 0, math.cos(a)), length,
                  rng.uniform(.045, .065), rng.choice(COLORS['leaf']))
        for i in range(7):
            a = rng.uniform(0, 2*math.pi)
            p = (cx + .09*math.cos(a), top - rng.uniform(0, .05), cz + .03*math.sin(a))
            color = COLORS['flower'][k % 2 if i < 5 else 2]
            _stem(soft, (cx, SOIL_Y-.001, cz), p, .007, COLORS['leaf'][2])
            _leaf(soft, p, (math.cos(a), .25, math.sin(a)), (0, 1, 0), .035, .035, color)
    # Trailing strands over the front edge of the box.
    for k in range(6):
        x = U - .66 + k*.264 + rng.uniform(-.03, .03)
        y, z = b['y'][1], b['z'][0] - .012
        crest = (x, y+.019, z-.005)
        _stem(soft, (x, SOIL_Y-.001, -.222), crest, .010, COLORS['trail'][1])
        for i in range(8):
            y -= rng.uniform(.035, .05)
            zz = z - .012 - .008*math.sin(i)
            _leaf(soft, (x + .02*math.sin(i*1.7), y, zz), (rng.uniform(-.6, .6), -1, -.15), (1, 0, 0),
                  rng.uniform(.045, .06), rng.uniform(.035, .045), rng.choice(COLORS['trail']))
        _stem(soft, crest, (x, y, z-.014), .009, COLORS['trail'][1])
    # The glazing remains clear. The supports meet the wall below the sill.
    v = np.asarray(soft.vertices)
    v[:, 2] = np.minimum(v[:, 2], CLIP_Z-.008)
    v[:, 0] = np.clip(v[:, 0], REVEAL[0]+.01, REVEAL[1]-.01)
    soft.vertices[:] = [tuple(p) for p in v]
    anchors = dict(window_centre_u=U, sill_top=SILL_TOP, clumps=clumps)
    return hard, soft, anchors


def to_world(points):
    org = np.array([HILL.door[0], HILL.floor, HILL.door[1]])
    return turn_vectors(np.atleast_2d(points), HILL.yaw) + org


def batches(hard, soft):
    """PD01 batch dicts in district metres, same layout as Tools/Smichov/geometry.write_pack."""
    out = []
    for name, m, smooth in (('Garden flat window box', hard, .22), ('Garden flat window box planting', soft, .15)):
        p = to_world(m.vertices).astype('<f4')
        n = turn_vectors(np.asarray(m.normals), HILL.yaw).astype('<f4')
        c = np.column_stack([np.asarray(m.colors, np.uint8), np.full(len(p), 255, np.uint8)])
        out.append(dict(name=name, part='static', texture='', mode='solid', doubleSided=False,
                        smoothness=smooth, metallic=0., positions=p, normals=n, colors=c,
                        indices=np.asarray(m.triangles, np.uint32).reshape(-1)))
    return out


def obj_text(hard, soft):
    lines = ['# Garden flat window box, local frame of Tools/Flats/layout.py HILL (metres)']
    base = 1
    for name, m in (('box', hard), ('planting', soft)):
        lines.append(f'o {name}')
        lines += [f'v {x:.5f} {y:.5f} {z:.5f}' for x, y, z in m.vertices]
        lines += [f'f {a+base} {b+base} {c+base}' for a, b, c in m.triangles]
        base += len(m.vertices)
    return '\n'.join(lines) + '\n'


def summary(hard, soft, anchors):
    def stats(m):
        v = np.asarray(m.vertices)
        return dict(triangles=len(m.triangles), vertices=len(v),
                    lo=[round(float(x), 4) for x in v.min(0)], hi=[round(float(x), 4) for x in v.max(0)])
    world = to_world([(U, SILL_TOP, sum(BOX['z'])/2)])[0]
    return dict(flat='Hill', frame='Tools/Flats/layout.py local: +X right entering, +Y up from floor, +Z into house',
                seed=SEED, anchor_local=[U, SILL_TOP, round(sum(BOX['z'])/2, 4)],
                anchor_world=[round(float(x), 4) for x in world], yaw_deg=round(HILL.yaw, 6),
                solids={n: dict(lo=list(lo), hi=list(hi)) for n, lo, hi in solid_boxes()},
                box=stats(hard), planting=stats(soft), anchors=anchors,
                triangles=len(hard.triangles)+len(soft.triangles))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--pack', metavar='DIR', help='also write GardenWindow.bytes into this directory')
    args = ap.parse_args()
    hard, soft, anchors = build()
    if args.pack or args.check:
        sys.path.insert(0, str(TOOLS / 'Smichov'))
        from geometry import write_pack
    if args.pack:
        out = Path(args.pack) / 'GardenWindow.bytes'
        write_pack(out, batches(hard, soft))
        print('Wrote', out)
    files = {'box.json': json.dumps(summary(hard, soft, anchors), indent=1) + '\n',
             'box.obj': obj_text(hard, soft)}
    import checks
    files['report.json'] = json.dumps(checks.run(hard, soft), indent=1) + '\n'
    if args.check:
        stale = [k for k, v in files.items() if (HERE/k).read_text() != v]
        resource = TOOLS.parent / 'Assets/PragueDrive/Resources' / (PACK + '.bytes')
        with tempfile.TemporaryDirectory() as folder:
            trial = Path(folder) / resource.name
            write_pack(trial, batches(hard, soft))
            if not resource.is_file() or resource.read_bytes() != trial.read_bytes():
                stale.append(resource.name)
        if stale:
            raise SystemExit('Stale: ' + ', '.join(stale))
        print('GardenWindow.bytes, box.json, box.obj and report.json are current')
        return
    for k, v in files.items():
        (HERE/k).write_text(v)
    print(json.dumps(json.loads(files['report.json'])['summary'], indent=1))


if __name__ == '__main__':
    main()
