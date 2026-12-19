"""Hill photo stops: four compositions on the climb (tasks 236–238).

    python3 -I unity/Tools/PhotoWalk/HillStops/hillstops.py           # rewrite views.csv, guide.csv, summary.json
    python3 -I unity/Tools/PhotoWalk/HillStops/hillstops.py --check   # fail if any is stale

Reuses the PhotoWalk survey unchanged (photowalk.build: the same 17 packs,
eye search, occlusion rays, framing and tolerances) on a separate list of
views. The game table is exported separately by bake_guide.py.
"""
import argparse
import csv
import io
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import photowalk  # noqa: E402

VIEWS_CSV = HERE / 'views.csv'
GUIDE_CSV = HERE / 'guide.csv'
SUMMARY = HERE / 'summary.json'

# These album indices continue after the eight existing stops (0-7),
# so the bits already saved by players keep their meaning.
GUIDE = {
    'konvarce-house-row': (8, 'Na Konvářce houses'),
    'konvarce-stone-wall': (9, 'Konvářce stone wall'),
    'devinem-garden': (10, 'Pod Děvínem garden'),
    'devinem-hotel-towers': (11, 'Hill overlook'),
}

VIEWS = [
    dict(id='konvarce-house-row', district='Na Konvářce', look='blue_hour',
         landmark='Na Konvářce houses', detail='lit apartment windows on the slope',
         brief='From the grass below the apartments, frame the lit windows and the wedge of blue sky between the buildings.',
         target=dict(kind='mesh', batches=('Smichov/Houses:Smíchov 0 -12', 'Smichov/Houses:Smíchov 0 -11'),
                     box=((-95, 38, -1945), (-40, 80, -1870))),
         seed=(-30, -1868), radius=14, distance=(20, 80)),
    dict(id='konvarce-stone-wall', district='Na Konvářce', look='afternoon',
         landmark='Na Konvářce stone frontage', detail='the stone garden frontage along the street',
         brief='Use the long lens to pick out the red coping and the piers along the garden wall.',
         target=dict(kind='mesh', batches=('Smichov/Konvarce:Konvářce stone frontage',),
                     box=((5, 28, -1876), (35, 42, -1856))),
         seed=(20, -1872), radius=8, distance=(4, 25)),
    dict(id='devinem-garden', district='Pod Děvínem', look='afternoon',
         landmark='Pod Děvínem gardens', detail='planted front gardens and roofs above the valley',
         brief='From the verge near the hill kerb, frame the low garden walls and red roofs as the street drops toward Pankrác.',
         target=dict(kind='mesh', batches=('Smichov/Gardens:Pod Děvínem garden 26',),
                     box=((-124, 58, -1946), (-112, 70, -1934))),
         seed=(-140, -1950), radius=12, distance=(6, 30)),
    dict(id='devinem-hotel-towers', district='Pod Děvínem', look='blue_hour',
         landmark='Grand Hotel Prague Towers', detail='the Pankrác hotel towers across the valley',
         brief='From the hill at blue hour, use the long lens on the hotel towers across the valley.',
         target=dict(kind='sky', points=[(2020.0, y, -1027.0) for y in np.linspace(95.0, 124.3, 6).round(2)]),
         seed=(-94, -1941), radius=0, distance=(0, 1e9)),
]


def guide(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow('index,title,light,x,y,z,tx,ty,tz,radius,focal,tolerance'.split(','))
    for r in rows:
        index, title = GUIDE[r['id']]
        w.writerow([index, title, r['look']] + [r[k] for k in (
            'eye_x', 'eye_y', 'eye_z', 'target_x', 'target_y', 'target_z',
            'position_radius_m', 'focal_mm', 'angular_tolerance_deg')])
    return out.getvalue()


def summary(rows):
    return json.dumps(dict(
        views=len(rows), first_index=min(v[0] for v in GUIDE.values()),
        min_visible_fraction=min(r['visible_fraction'] for r in rows),
        looks={r['id']: r['look'] for r in rows},
        light_offset_deg={r['id']: r['light_offset_deg'] for r in rows}), indent=1, ensure_ascii=False) + '\n'


def build(only=None):
    return photowalk.build(only=only, views=VIEWS)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--only', help='comma-separated ids: print only')
    a = ap.parse_args(argv)
    print('Surveying the hill views (about 4 minutes on 6 cores, no output until it finishes)...', file=sys.stderr, flush=True)
    rows = build(a.only.split(',') if a.only else None)
    for r in rows:
        print(f"{r['id']:22} eye ({r['eye_x']}, {r['eye_y']}, {r['eye_z']}) {r['surface']:8} yaw {r['yaw_deg']} "
              f"pitch {r['pitch_deg']} d {r['distance_m']} f {r['focal_mm']} vis {r['visible_fraction']} "
              f"leaf {r['leaf_fraction']} r {r['position_radius_m']} tol {r['angular_tolerance_deg']} "
              f"light {r['light_offset_deg']}")
    if a.only:
        return 0
    out = {VIEWS_CSV: photowalk.table(rows), GUIDE_CSV: guide(rows), SUMMARY: summary(rows)}
    if a.check:
        stale = [p.name for p, t in out.items() if not p.exists() or p.read_text(encoding='utf-8') != t]
        if stale:
            print('Stale:', ', '.join(stale), '- run hillstops.py')
            return 1
        print(f'HillStops: {len(rows)} views current')
        return 0
    for p, t in out.items():
        p.write_text(t, encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
