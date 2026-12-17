"""Measured roof of the Na Konvářce block, OSM way 50215443, from IPR Budovy 3D (task 419).

    python3 -I measure.py --model BD3_Prah_7-3_shp.zip --ground PRAH73.zip           # print
    python3 -I measure.py --model ... --ground ... --write                            # roof.json
    python3 -I measure.py --model ... --ground ... --check                            # fail if stale

Reuses the hash-checked offline readers of HillHeights/hill_heights.py
(imported read-only, same sheet 7-3 and lidar PRAH73 as heights.csv). Each roof
face of the one model building over this outline is clipped to the OSM outline
and stored in game metres (+X east, +Z north) with its plane, so the roof can be
rebuilt as measured. Heights are above the median DMR 5G lidar ground on the
outline, sampled every 2.5 m, which is how the generator places a pad.

OSM tags roof:shape=mansard. Faces steeper than STEEP would be lower mansard
slopes and are reported as 'lower'; break_m is the lowest edge of the flatter
roof when both kinds exist. The eave is the lowest roof edge. Needs numpy, shapely 2, pyproj, scipy, laspy and lazrs, like HillHeights.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
sys.path.insert(0, str(TOOLS / 'HillHeights'))

KEY = '35184422304275'          # 2**45 + OSM way 50215443
STEEP = 45.0                    # degrees; steeper roof faces are the lower mansard slopes
MIN_PIECE = 0.5                 # m²; smaller clipped pieces are dropped
OUT = HERE / 'roof.json'
SHA = TOOLS / 'HillHeights/sha256.txt'
MEMBERS = {'model': ('BD3_Prah73.shp', 'BD3_Prah73.dbf'), 'ground': ('PRAH73.laz',)}


def load_outline(key=KEY):
    import numpy as np
    for record in json.loads((TOOLS / 'Smichov/data/buildings.json').read_text(encoding='utf-8')):
        if record['id'] == key:
            return np.reshape(record['outline'], (-1, 2)), record
    raise SystemExit(f'Outline {key} missing from buildings.json')


def measure(model, ground_zip):
    import numpy as np
    from shapely import Polygon, STRtree, get_coordinates, union_all

    import hill_heights as H

    expected = H.manifest(SHA)
    shp, dbf = H.checked_members(model, MEMBERS['model'], expected)
    (laz,) = H.checked_members(ground_zip, MEMBERS['ground'], expected)
    flat, record = load_outline()
    outline = Polygon(H.to_czech(flat))
    bounds = outline.buffer(60).bounds
    buildings = H.model_buildings(H.read_polygonz(shp, dbf, bounds))
    tree = STRtree([b.plan for b in buildings])
    ground, _ = H.lidar_ground(laz, bounds)
    chosen = H.assigned(outline, buildings, tree)
    H.check(len(chosen) == 1, f'Expected one model building over the outline, found {len(chosen)}')
    building = buildings[chosen[0]]
    pieces = H.roof_pieces(outline, building.roofs)
    samples, level = H.ground_samples(outline, ground)
    cover = union_all([p for p, *_ in pieces]).area / outline.area

    def game(xy):
        lon, lat = H.CZECH.transform(xy[:, 0], xy[:, 1], direction='INVERSE')
        e, n, _ = H.LOCAL.transform(lon, lat, np.zeros(len(xy)))
        return np.column_stack((e, n))

    faces = []
    for piece, face, low, high in pieces:
        for part in getattr(piece, 'geoms', [piece]):
            if part.area < MIN_PIECE:
                continue
            ring = get_coordinates(part.exterior)[:-1]
            z = face.heights(ring) - level
            xz = game(ring)
            pitch = math.degrees(math.atan(face.slope))
            # downhill direction of the face in S-JTSK, turned into a game bearing via two points
            a, b = face.plane[0], face.plane[1]
            c = np.array(face.origin)
            d = c - np.array([a, b]) / max(face.slope, 1e-9)
            g = game(np.vstack([c, d]))
            fall = g[1] - g[0]
            faces.append({
                'area_m2': round(part.area, 2),
                'pitch_deg': round(pitch, 1),
                'kind': 'lower' if pitch >= STEEP else 'upper',
                'fall_bearing_deg': round(math.degrees(math.atan2(fall[0], fall[1])) % 360, 1) if face.slope > 1e-6 else None,
                'xz': [[round(float(p), 3), round(float(q), 3)] for p, q in xz],
                'y': [round(float(v), 3) for v in z],
            })
    faces.sort(key=lambda f: (f['kind'], -f['area_m2']))
    lower = [f for f in faces if f['kind'] == 'lower']
    upper = [f for f in faces if f['kind'] == 'upper']
    slab = min(float(p[:, 2].min()) for _, p in building.slabs)
    details = [high - level for _, _, _, high in H.roof_pieces(outline, building.details)]
    others = []
    for rec in json.loads((TOOLS / 'Smichov/data/buildings.json').read_text(encoding='utf-8')):
        if rec['id'] != KEY:
            shape = Polygon(H.to_czech(np.reshape(rec['outline'], (-1, 2))))
            if shape.intersects(building.plan):
                others.append(rec['id'])
    return {
        'target_id': KEY,
        'osm_way': KEY and int(KEY) - 2**45,
        'model_month': sorted(building.months),
        'roof_cover': round(cover, 3),
        'model_building_also_covers': sorted(others),
        'ground_median_m_asl': round(level, 2),
        'ground_range_on_outline_m': [round(float(samples.min()) - level, 2), round(float(samples.max()) - level, 2)],
        'model_base_gap_m': round(slab - float(samples.min()), 2),
        'eave_m': round(min(min(f['y']) for f in faces), 2),
        'break_m': round(min(min(f['y']) for f in upper), 2) if upper and lower else None,
        'top_m': round(max(max(f['y']) for f in faces), 2),
        'detail_top_m': round(max(details), 2) if details else None,
        'lower_area_m2': round(sum(f['area_m2'] for f in lower), 1),
        'upper_area_m2': round(sum(f['area_m2'] for f in upper), 1),
        'lower_pitch_deg': sorted({f['pitch_deg'] for f in lower}),
        'upper_pitch_deg': sorted({f['pitch_deg'] for f in upper}),
        'faces': faces,
    }


def text(result):
    return json.dumps(result, indent=1, ensure_ascii=False) + '\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--model', required=True)
    parser.add_argument('--ground', required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--check', action='store_true')
    args = parser.parse_args(argv)
    result = measure(args.model, args.ground)
    body = text(result)
    if args.write:
        OUT.write_text(body, encoding='utf-8')
    elif args.check:
        if json.loads(OUT.read_text(encoding='utf-8')) != json.loads(body):
            raise SystemExit('roof.json is stale; rerun with --write')
        print('roof.json current')
    short = {k: v for k, v in result.items() if k != 'faces'}
    print(json.dumps(short, ensure_ascii=False))
    for f in result['faces']:
        print(f['kind'], f['area_m2'], f['pitch_deg'], f['fall_bearing_deg'], min(f['y']), max(f['y']))


if __name__ == '__main__':
    main()
