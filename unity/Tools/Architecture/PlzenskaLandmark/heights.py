"""Measure the IPR Budovy 3D roof heights over each mapped part of the synagogue (task 179).

    python3 -I unity/Tools/Architecture/PlzenskaLandmark/heights.py \
        --model BD3_Prah_7-2_shp.zip --ground PRAH72.zip [--json | --check]

Offline. Reuses the readers and the pinned coordinate pipeline of
`Tools/HillHeights/hill_heights.py` (numpy, shapely, pyproj, scipy,
laspy + lazrs). Heights are the topmost roof surface of every model
building on the outline, sampled on a 0.5 m grid inside each region, minus
the median DMR 5G lidar ground on the outline (sampled every 2.5 m), which
is the generator's own height reference. Writes heights.json.
Data base © IPR Praha (Budovy 3D, CC BY 4.0); ground © ČÚZK (DMR 5G).
"""
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'HillHeights'))
sys.path.insert(0, str(HERE.parents[1] / 'Smichov'))
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
from shapely import Point, Polygon, segmentize, union_all  # noqa: E402

import hill_heights as H  # noqa: E402
import synagogue  # noqa: E402

OSM = {18.0: 'part 462553991 (height=18, gabled)', 20.0: 'part 462553992 (height=20)',
       23.0: 'part 462553993 (height=23, pyramidal)'}


def regions():
    from buildings import source
    outline = parts = None
    for record, shape in source('buildings'):
        if record['id'] == synagogue.KEY:
            outline = shape
    parts = {r['height']: s for r, s in source('parts')
             if s.intersection(outline).area > .85*s.area and r['height'] in OSM}
    czech = {h: Polygon(H.to_czech(list(s.exterior.coords))) for h, s in parts.items()}
    whole = Polygon(H.to_czech(list(outline.exterior.coords)))
    out = {OSM[h]: p for h, p in sorted(czech.items())}
    out['20 m part outside the 23 m part'] = czech[20.0].difference(czech[23.0])
    out['outline outside every part (OSM height=8)'] = whole.difference(union_all(list(czech.values())))
    return whole, out


def measure(model, ground_zip):
    whole, regs = regions()
    low_x, low_y, high_x, high_y = whole.bounds
    box = (low_x - 40, low_y - 40, high_x + 40, high_y + 40)
    with zipfile.ZipFile(model) as z:
        shp = [n for n in z.namelist() if n.lower().endswith('.shp')][0]
        feats = list(H.read_polygonz(z.read(shp), z.read(shp[:-4] + '.dbf'), box))
    blds = [b for b in H.model_buildings(feats) if b.plan.intersection(whole).area >= 1]
    with zipfile.ZipFile(ground_zip) as z:
        laz = [n for n in z.namelist() if n.lower().endswith(('.laz', '.las'))][0]
        ground, _ = H.lidar_ground(z.read(laz), box)
    ring = np.array(segmentize(whole.exterior, H.STEP).coords)
    g = float(np.median(ground(ring)))
    faces = [f for b in blds for f in b.roofs]
    out = {'model_buildings_on_outline': len(blds), 'model_months': sorted({m for b in blds for m in b.months}),
           'ground_median_lidar_m': round(g, 2), 'regions': {}}
    for name, reg in regs.items():
        x0, y0, x1, y1 = reg.bounds
        vals, total = [], 0
        for x in np.arange(x0 + .25, x1, .5):
            for y in np.arange(y0 + .25, y1, .5):
                p = Point(x, y)
                if not reg.contains(p):
                    continue
                total += 1
                zs = [float(f.heights([x, y])[0]) for f in faces if f.plan.contains(p)]
                if zs:
                    vals.append(max(zs) - g)
        v = np.array(vals)
        out['regions'][name] = {'area_m2': round(reg.area, 1), 'roof_cover': round(len(v)/total, 2),
                                'top_m': round(float(v.max()), 2), 'p90_m': round(float(np.percentile(v, 90)), 2),
                                'median_m': round(float(np.median(v)), 2), 'lowest_m': round(float(v.min()), 2)}
    # Roof faces over the outline (> 5 m2): vertex heights and slope, the
    # source of the eave and ridge values that synagogue.SPEC uses.
    rows = []
    for f in faces:
        part = f.plan.intersection(whole)
        if part.area <= 5:
            continue
        z = f.heights(np.array(f.plan.exterior.coords)) - g
        where = [n for n, r in regs.items() if r.contains(part.representative_point())]
        rows.append({'area_on_outline_m2': round(part.area, 1), 'lowest_m': round(float(z.min()), 2),
                     'highest_m': round(float(z.max()), 2), 'slope': round(f.slope, 2), 'region': where})
    out['roof_faces'] = sorted(rows, key=lambda r: (-r['highest_m'], -r['area_on_outline_m2']))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--model', required=True)
    parser.add_argument('--ground', required=True)
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    text = json.dumps(measure(args.model, args.ground), ensure_ascii=False, indent=1) + '\n'
    target = HERE / 'heights.json'
    if args.check and target.read_text(encoding='utf-8') != text:
        raise SystemExit('heights.json is stale')
    if args.json:
        target.write_text(text, encoding='utf-8')
    print(text, end='')


if __name__ == '__main__':
    main()
