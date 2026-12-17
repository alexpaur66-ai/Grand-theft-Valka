#!/usr/bin/env python3
"""Offline before/after renders of the bank path (not Unity captures).

Uses the painter's renderer of Konvarce/views.py through SouthGardens/views.py
on the installed packs, plus the path mesh from bank_path.piece(). No
textures, shadows, sky or post-processing. The pictures are for review only
and are not committed.

    python3 -I unity/Tools/Smichov/BankPath/views.py --out /tmp/bank-path
"""
import argparse
import importlib.util
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402

import bank_path as B  # noqa: E402

spec = importlib.util.spec_from_file_location('south_views', B.SOUTH/'views.py')
sv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sv)

# (label, station, direction +1 south / -1 north, look degrees, lane offset, eye height, pitch)
SHOTS = [('west road edge, foot of the path', 111.5, 1, 62, 4.0, 1.74, .16),
         ('southbound driver, bank and arch', 100, 1, 30, sv.LANE, sv.EYE, .08),
         ('northbound driver, bank and arch', 128, -1, -34, -sv.LANE, sv.EYE, .08)]


def looking_down(site):
    """Standing on the landing below the arch, looking down the path."""
    treads = B.layout(site)[0]
    f, a, b, top = treads[-1]
    eye = np.array([*f.xz(b - .2, 0)])
    foot = np.array(treads[0][0].xz(treads[0][1], 0))
    d = foot - eye
    return np.array([eye[0], top + 1.65, eye[1]]), float(np.arctan2(d[0], d[1])), -.32


def main():
    cli = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    cli.add_argument('--out', type=Path, required=True)
    args = cli.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    site = B.Site()
    mesh = B.piece(site).mesh.export('BP')
    tri = mesh['positions'][mesh['indices'].reshape(-1, 3)].astype(float)
    col = mesh['colors'][mesh['indices'].reshape(-1, 3), :3].astype(float).mean(1)*.93
    extra = (tri, col, True)
    for with_path in (False, True):
        tiles = []
        views = [sv.camera(site, s, d, look, lane, h, p) + (label,)
                 for label, s, d, look, lane, h, p in SHOTS]
        views.append(looking_down(site) + ('landing below the arch, looking down',))
        for eye, yaw, pitch, label in views:
            parts = sv.scene(site, eye, True) + ([extra] if with_path else [])
            tag = '' if with_path else 'before · '
            tiles.append(sv.kv.render(parts, eye, yaw, pitch, tag + label))
        name = 'bank-path.jpg' if with_path else 'bank-path-before.jpg'
        sv.sheet(tiles).save(args.out/name, quality=84)
        print(args.out/name, flush=True)


if __name__ == '__main__':
    main()
