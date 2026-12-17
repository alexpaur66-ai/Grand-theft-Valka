#!/usr/bin/env python3
"""Tasks 242-244: draw the fitted HillHomes entrances as PD01 batches.

Reads ``layer.json`` (written by ``hillhomes.py``) and builds two batches in
the same convention as the Konvarce pack: one ``FacadeLime`` batch for stone
and rendered blocks, timber-tinted boards and cheeks, one ``Ironwork`` batch
for steel tread plates and the letter-slot plates. Vertex colours carry the
tints, as everywhere in ``Tools/Smichov``.

``meshes()`` is the deterministic hook for ``Konvarce/layer.py`` (see
HOOKS.md). ``walk_rows()`` is the hook for the WalkSteps generation.
``python3 -I draw.py`` writes ``draw-report.json`` (triangle cost, batch
summary, SHA-256 of the scratch pack); ``--check`` fails if it is stale and
``--pack PATH`` also writes a scratch PD01 pack for inspection. Nothing is
written to Resources.

Finishes, sizes and colours are original design choices, not surveyed.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import random
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SMICHOV_TOOLS = HERE.parent
UNITY = HERE.parents[2]
RES = UNITY / 'Assets/PragueDrive/Resources'
sys.path[:0] = [str(SMICHOV_TOOLS), str(HERE)]

from buildings import LIME, Batch, tint  # noqa: E402
from geometry import write_pack          # noqa: E402
from HillHomes.hillhomes import LEAF_DEPTH, PLATE_PROJECTION, SLOT_RELIEF  # noqa: E402

IRON = 'Ironwork'
LAYER = HERE / 'layer.json'
REPORT = HERE / 'draw-report.json'
COLLISIONS = HERE / 'proposed-collisions.json'
BUDGET = 1500                   # triangles for the whole layer

NOSING = .025                   # riser nosing: the tread board overhangs the riser by this
BOARD = .04                     # thickness of the tread board or plate
SINK = .12                      # blocks run this far below the lowest ground under them
COPING = .02                    # cheek coping overhang on each side

# Three original finishes, chosen per house from its id so they are stable.
FINISHES = {
    'stone': {'board': (LIME, ('b7ae9c', 'aaa190', 'bfb6a3')), 'riser': (LIME, ('a59c8a', '9d9483'))},
    'timber': {'board': (LIME, ('7b5a3f', '6d5039', '86654a')), 'riser': (LIME, ('cdc3ad', 'd6cdb8'))},
    'steel': {'board': (IRON, ('4a504c', '3c4441')), 'riser': (LIME, ('b9b4aa', 'aea99f'))},
}
CHEEK = ('a49a86', '9a8f7b', 'b1a58e')
COPE = ('cdc5b3', 'bdb6a8')
SLOT_PLATE = ('b08d45', '9c7b3a', '6f6a60')      # brass, bronze, dark steel
SLOT_DARK = '1c1b19'


def finish_of(house_id):
    return random.Random(f'hillhomes finish {house_id}').choice(sorted(FINISHES))


class Frame:
    """Door frame: t along the wall, n out of the door, y up."""

    def __init__(self, box):
        x, z, _, _, yaw = box
        s, c = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
        self.o = np.array((x, 0., z))
        self.t = np.array((c, 0., -s))
        self.n = np.array((s, 0., c))

    def at(self, a, y, b):
        p = self.o + a*self.t + b*self.n
        return (float(p[0]), float(y), float(p[2]))


def quad(batch, pts, color, normal):
    """One quad wound so its face normal points along `normal`."""
    a, b, c = (np.asarray(p) for p in pts[:3])
    if np.dot(np.cross(b-a, c-a), normal) < 0:
        pts = pts[::-1]
    batch.face(tuple(pts), color)


def block(batch, f, a0, a1, b0, b1, y0, y1, color, sides=(True, True, True, True)):
    """Box in a door frame without its bottom. Sides: -t, +t, -n, +n."""
    up = np.array((0., 1., 0.))
    quad(batch, [f.at(a0, y1, b0), f.at(a1, y1, b0), f.at(a1, y1, b1), f.at(a0, y1, b1)], tint(color, 1.05), up)
    faces = ((a0, b0, a0, b1, -f.t), (a1, b0, a1, b1, f.t), (a0, b0, a1, b0, -f.n), (a0, b1, a1, b1, f.n))
    for keep, (pa, pb, qa, qb, normal) in zip(sides, faces):
        if keep:
            quad(batch, [f.at(pa, y0, pb), f.at(qa, y0, qb), f.at(qa, y1, qb), f.at(pa, y1, pb)], color, normal)


def draw_door(batches, door, rng):
    """Landing and treads with nosed boards, cheeks with coping, letter plate."""
    fin = FINISHES[finish_of(door['id'])]
    steps = [it for it in door['items'] if it['kind'] in ('landing', 'tread')]
    down = door['direction'] == 'down'
    for k, it in enumerate(steps):
        f = Frame(it['box'])
        hw, hl, top = it['box'][2], it['box'][3], it['top']
        base = it['ground_low'] - SINK      # lowest baked ground under it, from hillhomes.py
        mat, colours = fin['riser']
        riser = tint(rng.choice(colours), rng.uniform(.95, 1.03))
        # Body under the board; the front riser is drawn only where the next step is lower.
        block(batches[mat], f, -hw, hw, -hl, hl, base, top - BOARD, riser)
        bmat, bcol = fin['board']
        board = tint(rng.choice(bcol), rng.uniform(.94, 1.04))
        front = hl + (NOSING if down else 0.)
        block(batches[bmat], f, -hw, hw, -hl, front, top - BOARD, top, board)
    for it in door['items']:
        if it['kind'] != 'cheek':
            continue
        f = Frame(it['box'])
        hw, hl = it['box'][2], it['box'][3]
        stone = tint(rng.choice(CHEEK), rng.uniform(.93, 1.04))
        block(batches[LIME], f, -hw, hw, -hl, hl, it['bottom'], it['top'] - .05, stone)
        block(batches[LIME], f, -hw - COPING, hw + COPING, -hl - COPING, hl + COPING, it['top'] - .05, it['top'],
              rng.choice(COPE))
    slot = next(it for it in door['items'] if it['kind'] == 'mail_slot')
    f = Frame([door['door_x'], door['door_z'], 0, 0, slot['yaw']])
    y = slot['y']
    side, w, h = slot['offset'], slot['width']/2, slot['height']/2
    front = LEAF_DEPTH + PLATE_PROJECTION
    plate = SLOT_PLATE[rng.randrange(len(SLOT_PLATE))]
    block(batches[IRON], f, side-w, side+w, LEAF_DEPTH-.001, front, y-h, y+h, plate,
          sides=(True, True, False, True))
    sw, sh_ = w-.038, h*.43
    face = front + SLOT_RELIEF
    quad(batches[IRON], [f.at(side-sw, y-sh_, face), f.at(side+sw, y-sh_, face),
                         f.at(side+sw, y+sh_, face), f.at(side-sw, y+sh_, face)], SLOT_DARK, f.n)


def meshes(layer=None):
    """PD01 records for the HillHomes entrances, in a fixed order. Reads only
    layer.json, so Konvarce/layer.py can call it without the baked ground."""
    layer = layer or json.loads(LAYER.read_text(encoding='utf-8'))
    batches = defaultdict(Batch)
    for door in layer['doors']:
        draw_door(batches, door, random.Random(f"hillhomes {door['id']} {door['door']}"))
    out = []
    for material, name in ((LIME, 'Konvářce HillHomes entrances'), (IRON, 'Konvářce HillHomes metal')):
        if batches[material].indices:
            record = batches[material].export(('hillhomes', 0), material)
            record['name'] = name
            out.append(record)
    return out


def walk_rows(layer=None):
    """WalkSteps.csv rows (x, z, halfWidth, halfLength, yaw, height) in door order."""
    layer = layer or json.loads(LAYER.read_text(encoding='utf-8'))
    return [row for door in layer['doors'] for row in door['walk_steps']]


def camera_rows(layer=None):
    # Match each low solid cheek to the top of its actual coping.
    layer = layer or json.loads(LAYER.read_text(encoding='utf-8'))
    return [[*it['box'], it['top']] for door in layer['doors']
            for it in door['items'] if it['kind'] == 'cheek']


def collisions(layer=None):
    """Solid cheek boxes for street.py, as Konvarce/proposed-collisions.json."""
    layer = layer or json.loads(LAYER.read_text(encoding='utf-8'))
    rows = [it['box'] for door in layer['doors'] for it in door['items'] if it['kind'] == 'cheek']
    return json.dumps({'note': 'Read by street.py for Ground.bytes. x, z, half width, half length, '
                               'yaw degrees. Solid retaining cheeks of the HillHomes entrances.', 'cheek': rows},
                      separators=(',', ':')) + '\n'


def triangles(path, excluding):
    import struct
    data = gzip.decompress(Path(path).read_bytes())
    _, size = struct.unpack_from('<4sI', data)
    return sum(b['ni']//3 for b in json.loads(data[8:8+size])['batches'] if b['name'] not in excluding)


def report():
    ms = meshes()
    count = sum(len(m['indices'])//3 for m in ms)
    if count > BUDGET:
        raise ValueError(f'HillHomes entrances over budget: {count} triangles')
    with tempfile.TemporaryDirectory() as folder:
        pack = Path(folder)/'HillHomes.bytes'
        write_pack(pack, ms)
        digest = hashlib.sha256(gzip.decompress(pack.read_bytes())).hexdigest()
    before = triangles(RES/'Smichov/Konvarce.bytes', {m['name'] for m in ms})
    layer = json.loads(LAYER.read_text(encoding='utf-8'))
    return ms, {
        'note': 'Triangle cost of the HillHomes entrances if appended to Konvarce.bytes. '
                'Original design, not surveyed.',
        'finishes': {d['id']: finish_of(d['id']) for d in layer['doors']},
        'batches': [{'name': m['name'], 'texture': m['texture'], 'triangles': len(m['indices'])//3,
                     'vertices': len(m['positions'])} for m in ms],
        'konvarce_triangles_before': before,
        'konvarce_triangles_after': before + count,
        'added_triangles': count,
        'walk_rows': len(walk_rows(layer)),
        'pack_sha256': digest,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--check', action='store_true', help='fail if draw-report.json is stale')
    ap.add_argument('--pack', type=Path, help='also write a scratch PD01 pack here')
    args = ap.parse_args()
    ms, rep = report()
    text = json.dumps(rep, indent=1, ensure_ascii=False) + '\n'
    if args.pack:
        write_pack(args.pack, ms)
    outputs = {REPORT: text, COLLISIONS: collisions()}
    if args.check:
        stale = [p.name for p, t in outputs.items() if not p.is_file() or p.read_text(encoding='utf-8') != t]
        if stale:
            raise SystemExit(f'Stale: {", ".join(stale)}. Run draw.py.')
        print('draw-report.json and proposed-collisions.json match')
        return
    for p, t in outputs.items():
        p.write_text(t, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
