"""Contact-sheet layout on the Anděl flat desk (tasks 500–502).

Reads the shipped desk geometry (Tools/Flats/city.py, placed as in
dressing.py) and the shipped floor plan (Resources/Flats/CityPlan.csv), then
writes ``layout.json`` and the C# constants ``CityDeskLayout.g.cs``.

Flat-local metres as in layout.py: +X across the room, +Z into the room, +Y up
from the finished floor. The visitor reads the sheet facing -Z (toward the
street wall), so the viewer's right is -X.

    python3 -B unity/Tools/Flats/CityDesk/desk_layout.py          # write
    python3 -B unity/Tools/Flats/CityDesk/desk_layout.py --check  # compare
"""
import argparse
import csv
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FLATS = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
PLAN = os.path.join(ROOT, 'unity', 'Assets', 'PragueDrive', 'Resources', 'Flats', 'CityPlan.csv')
sys.path.insert(0, FLATS)

import city  # noqa: E402
from layout import turn_vectors  # noqa: E402
from mesh import Mesh  # noqa: E402

# Placement of the desk group, copied from dressing.city_flat; a test checks
# that dressing.py still contains this exact call.
DESK_CALL = 'desk = item(room, city, "desk", -2.74, .884, 180)'
DESK_X, DESK_Z, DESK_TURN = -2.74, .884, 180

# Design values (not measurements): one 8 x 10 in style sheet, six square
# slots in two columns and three rows, a print fitted inside each slot.
SHEET_X, SHEET_Z = -3.33, 1.00          # centre on the desk top
SHEET_W, SHEET_D = .22, .28             # across X, along Z
SLOT = .090                             # square slot side
COL_DX, ROW_DZ = .050, .095             # slot centre spacing from the sheet centre
LIFT = .0015                            # paper above the desk top
STAND_X, STAND_Z = -3.20, 1.62          # where a visitor reads the sheet
EYE_DROP = .47                          # inspect camera: height above the sheet
WALKER_HALF = .28                       # WalkContacts.Half
REACH = 1.43                            # FlatPlan.Near default
CLEAR = .020                            # free margin around the sheet on the desk top


def desk_vertices():
    m = Mesh()
    marks = city.build('desk', m)
    v = turn_vectors(np.asarray(m.vertices, float), DESK_TURN) + (DESK_X, 0, DESK_Z)
    top = marks['desk_top'][1]
    return v, top


def read_plan(path=PLAN):
    blocks, uses = [], {}
    with open(path, newline='') as f:
        for row in csv.reader(f):
            if row[0] == 'block':
                blocks.append((row[1], *map(float, row[2:7])))
            elif row[0] == 'use':
                uses[row[1]] = (float(row[2]), float(row[3]))
    return blocks, uses


def box_gap(px, pz, half, b):
    """Gap between an axis-aligned square and a rotated block (separating axes)."""
    _, bx, bz, w, d, rot = b
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    axes = [(1, 0), (0, 1), (c, -s), (s, c)]
    corners_b = [(bx + u * c * w / 2 + v * s * d / 2, bz - u * s * w / 2 + v * c * d / 2)
                 for u in (-1, 1) for v in (-1, 1)]
    corners_a = [(px + u * half, pz + v * half) for u in (-1, 1) for v in (-1, 1)]
    gap = -1e9
    for ax, az in axes:
        pa = [x * ax + z * az for x, z in corners_a]
        pb = [x * ax + z * az for x, z in corners_b]
        gap = max(gap, min(pb) - max(pa), min(pa) - max(pb))
    return gap


def slots():
    out = []
    for row in range(3):
        for col in range(2):
            # Slot 0 is top-left as read: far row (smaller Z), viewer's left (+X).
            out.append({'index': row * 2 + col,
                        'x': round(SHEET_X + (COL_DX if col == 0 else -COL_DX), 4),
                        'z': round(SHEET_Z + (row - 1) * ROW_DZ, 4)})
    return out


def build():
    v, top = desk_vertices()
    blocks, uses = read_plan()
    above = v[v[:, 1] > top + .001]
    x0, x1 = SHEET_X - SHEET_W / 2 - CLEAR, SHEET_X + SHEET_W / 2 + CLEAR
    z0, z1 = SHEET_Z - SHEET_D / 2 - CLEAR, SHEET_Z + SHEET_D / 2 + CLEAR
    inside = above[(above[:, 0] >= x0) & (above[:, 0] <= x1) & (above[:, 2] >= z0) & (above[:, 2] <= z1)]
    desk = next(b for b in blocks if b[0] == 'desk')
    dx = desk[3] / 2 - abs(SHEET_X - desk[1]) - SHEET_W / 2
    dz = desk[4] / 2 - abs(SHEET_Z - desk[2]) - SHEET_D / 2
    # Nearest free distance from desk-top objects to the sheet outline.
    others = above[(np.abs(above[:, 0] - SHEET_X) < .5) & (np.abs(above[:, 2] - SHEET_Z) < .5)]
    ex = np.maximum(np.abs(others[:, 0] - SHEET_X) - SHEET_W / 2, 0)
    ez = np.maximum(np.abs(others[:, 2] - SHEET_Z) - SHEET_D / 2, 0)
    nearest_object = float(np.min(np.hypot(ex, ez))) if len(others) else None
    lamp = uses['lamp']
    stand_gaps = sorted((box_gap(STAND_X, STAND_Z, WALKER_HALF, b), b[0]) for b in blocks)
    distances = {k: round(math.dist((SHEET_X, SHEET_Z), p), 3) for k, p in sorted(uses.items())}
    stand_to = {k: round(math.dist((STAND_X, STAND_Z), p), 3) for k, p in sorted(uses.items())}
    stand_to['desk'] = round(math.dist((STAND_X, STAND_Z), (SHEET_X, SHEET_Z)), 3)
    # Points within reach of the sheet where the reading lamp is nearer:
    # there the existing lamp prompt keeps E (FlatPlan order, CityLamp rule).
    bisector_x = (SHEET_X + lamp[0]) / 2
    return {
        'source': {'desk_call': DESK_CALL, 'plan': 'unity/Assets/PragueDrive/Resources/Flats/CityPlan.csv',
                   'desk_vertices': int(len(v))},
        'design_values': {'sheet_centre': [SHEET_X, round(top + LIFT, 4), SHEET_Z],
                          'sheet_size': [SHEET_W, SHEET_D], 'slot': SLOT,
                          'stand': [STAND_X, STAND_Z], 'eye_above_sheet': EYE_DROP,
                          'image_up': [0, 0, -1], 'image_right': [-1, 0, 0]},
        'slots': slots(),
        'measured': {
            'desk_top_y': top,
            'objects_on_sheet_area': int(len(inside)),
            'nearest_desk_object_m': None if nearest_object is None else round(nearest_object, 4),
            'sheet_inside_desk_margin_x_m': round(dx, 4),
            'sheet_inside_desk_margin_z_m': round(dz, 4),
            'stand_clearance_m': round(stand_gaps[0][0], 4),
            'stand_nearest_block': stand_gaps[0][1],
            'sheet_to_use_points_m': distances,
            'stand_to_use_points_m': stand_to,
            'lamp_desk_bisector_x': round(bisector_x, 4),
        },
    }


def csharp(data):
    d = data['design_values']
    rows = ',\n'.join('            ({0}f, {1}f)'.format(s['x'], s['z']) for s in data['slots'])
    return ('// Generated by unity/Tools/Flats/CityDesk/desk_layout.py. Do not edit.\n'
            'namespace PragueDrive\n{\n'
            '    internal static class CityDeskLayout\n    {\n'
            '        internal const float SheetX = %sf, SheetY = %sf, SheetZ = %sf;\n'
            '        internal const float SheetWidth = %sf, SheetDepth = %sf, Slot = %sf;\n'
            '        internal const float StandX = %sf, StandZ = %sf, EyeAboveSheet = %sf;\n'
            '        // Slot centres, flat-local X and Z. Image up is -Z, image right is -X.\n'
            '        internal static readonly (float X, float Z)[] Slots =\n        {\n%s\n        };\n'
            '    }\n}\n') % (d['sheet_centre'][0], d['sheet_centre'][1], d['sheet_centre'][2],
                           SHEET_W, SHEET_D, SLOT, STAND_X, STAND_Z, EYE_DROP, rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    data = build()
    outs = {os.path.join(HERE, 'layout.json'): json.dumps(data, indent=1, ensure_ascii=False) + '\n',
            os.path.join(HERE, 'Runtime', 'CityDeskLayout.g.cs'): csharp(data)}
    bad = 0
    for path, text in outs.items():
        if a.check:
            ok = os.path.exists(path) and open(path, encoding='utf-8').read() == text
            print(('current ' if ok else 'STALE   ') + os.path.relpath(path, ROOT))
            bad += not ok
        else:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w', encoding='utf-8', newline='\n') as f:
                f.write(text)
    print(json.dumps(data['measured'], ensure_ascii=False))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
