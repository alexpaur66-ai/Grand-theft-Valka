"""Classify the IPR poles (606010), wall brackets (606031) and plinth lights (606580).

Source: Datový podklad © IPR Praha (CC BY), layer DTMP_CUR_TMISZNAK_B, see SOURCE.md.
Run from unity/Tools/Smichov:  python3 CityPoles/classify.py [--check]
Needs shapely. Writes placements.json and report.md next to this file.
A dry run only: nothing here changes a game resource; the Fixtures bake is a later step.
Rules (all thresholds are choices, listed in PARAMS and in report.md):
  see classify() below.  Use of a point is never guessed: what the data does not
  state and what the surroundings do not support stays class 'unknown' and is not placed.
"""
import argparse
import csv
import json
import math
import sys
from collections import Counter
from pathlib import Path

import shapely as sh
from shapely import Point
from shapely.ops import nearest_points

HERE = Path(__file__).resolve().parent
SMI = HERE.parent
sys.path.insert(0, str(SMI))
from data.projection import xz  # noqa: E402
from surfaces import OUTER, layer, polygon  # noqa: E402

POLE, BRACKET, PLINTH, LAMP, SIGNAL = '606010', '606031', '606580', '606560', '605250'
PARAMS = {
    'POLE_LAMP_M': 3.0,       # pole this close to a mast lamp point is that lamp's mast
    'POLE_SIGNAL_M': 3.0,     # pole this close to a signal head carries that signal
    'TRAM_POLE_M': 6.0,       # pole this close to a mapped tram track: likely traction/wire pole
    'WALL_M': 1.0,            # bracket this close to a facade line is fixed to that wall
    'LAMP_STREET_M': 40.0,    # no mast lamp within this: wall bracket may be the only light
    'PLINTH_WALL_M': 6.0,     # plinth light this close to a facade lights that facade
}
# Estimated model sizes (design choices, not measured): triangles per piece.
TRIS = {'wire-anchor': 12, 'tram-pole': 28, 'facade-uplight': 12}


def existing_lamps():
    return [(x, z) for k, x, z in json.loads((HERE / 'existing-fixtures.json').read_text()) if 'lamp' in k or 'light' in k]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()

    pts = {}
    for r in csv.DictReader(open(HERE / 'ipr-poles-brackets.csv', encoding='utf-8')):
        x, z = xz(float(r['lon']), float(r['lat']))
        pts.setdefault(r['ctmtp_kod'], []).append({'row': int(r['row']), 'x': round(x, 2), 'z': round(z, 2)})
    mast = sh.MultiPoint([(p['x'], p['z']) for p in pts[LAMP]] + existing_lamps())
    sig = sh.MultiPoint([(p['x'], p['z']) for p in pts[SIGNAL]])
    blds = sh.unary_union([polygon(b) for b in layer('buildings')])
    walls = blds.boundary
    tram = sh.unary_union([sh.LineString(f['xz']) for f in layer('roads')['features'] if f['detail'] == 'tram' and len(f['xz']) > 1])
    P = PARAMS

    out, counts = [], Counter()
    for code, name in ((POLE, 'pole'), (BRACKET, 'bracket'), (PLINTH, 'plinth')):
        for r in pts[code]:
            x, z = r['x'], r['z']
            q = Point(x, z)
            d = {'source': f'IPR {code} csv row {r["row"]}', 'type': name, 'x': x, 'z': z}
            if not (OUTER[0] <= x <= OUTER[2] and OUTER[1] <= z <= OUTER[3]):
                cls, why = 'outside-play-area', 'outside OUTER'
            elif blds.contains(q):
                cls, why = 'inside-building-outline', 'point falls inside a building outline'
            elif name == 'pole':
                dl, ds, dt = q.distance(mast), q.distance(sig), q.distance(tram)
                if dl < P['POLE_LAMP_M']:
                    cls, why = 'duplicate-of-lamp', f'mast lamp {dl:.1f} m away'
                elif ds < P['POLE_SIGNAL_M']:
                    cls, why = 'duplicate-of-signal', f'signal head {ds:.1f} m away'
                elif dt < P['TRAM_POLE_M']:
                    cls, why = 'tram-pole', f'{dt:.1f} m from a mapped tram track'
                else:
                    cls, why = 'unknown', 'no lamp, signal or tram track near; use not stated'
            elif name == 'bracket':
                dw, dl = q.distance(walls), q.distance(mast)
                if dw > P['WALL_M']:
                    cls, why = 'unknown', f'{dw:.1f} m from any mapped facade; not on a wall'
                elif dl < P['LAMP_STREET_M']:
                    cls, why = 'wire-anchor', f'on a facade ({dw:.1f} m); layer says overhead line; mast lamp {dl:.0f} m away'
                else:
                    cls, why = 'wire-anchor-or-lamp', f'on a facade; layer says overhead line; no mast lamp within {P["LAMP_STREET_M"]:.0f} m (a lamp is possible, unconfirmed)'
            else:
                dw = q.distance(walls)
                if dw < P['PLINTH_WALL_M']:
                    cls, why = 'facade-uplight', f'plinth light {dw:.1f} m from a facade'
                else:
                    cls, why = 'unknown', f'{dw:.1f} m from any mapped facade'
            if cls in ('wire-anchor', 'wire-anchor-or-lamp', 'facade-uplight'):
                np_ = nearest_points(walls, q)[0]
                nx, nz = x - np_.x, z - np_.y
                n = math.hypot(nx, nz) or 1
                # outward = away from the building; a bracket on the line points along the street side
                if blds.contains(Point(np_.x + nx / n * .05, np_.y + nz / n * .05)) and cls != 'facade-uplight':
                    nx, nz = -nx, -nz
                d['facing_xz'] = [round(nx / n, 2), round(nz / n, 2)] if n > .05 else None
                d['wall_xz'] = [round(np_.x, 2), round(np_.y, 2)]
            d.update(cls=cls, rule=why,
                     placed=cls in ('wire-anchor', 'tram-pole', 'facade-uplight'),
                     basis='position measured (archive DTM 2024 state); ' + (
                         'use stated by layer name' if cls in ('wire-anchor', 'facade-uplight', 'wire-anchor-or-lamp') else
                         'use ESTIMATED from the neighbouring tram track' if cls == 'tram-pole' else 'use unknown'))
            counts[name, cls] += 1
            out.append(d)

    placed = Counter(d['cls'] for d in out if d['placed'])
    tris = sum(TRIS[c] * n for c, n in placed.items())
    res = {'attribution': 'Datový podklad © IPR Praha (CC BY)', 'params': PARAMS, 'tris_per_piece_estimate': TRIS,
           'triangles_added_estimate': tris,
           'counts': {f'{t}/{c}': n for (t, c), n in sorted(counts.items())}, 'placements': out}
    rep = ['# CityPoles classification (dry run)', '',
           'Datový podklad © IPR Praha (CC BY). Positions: archive DTM, state 30 Jun 2024 per the audit; not checked against photos.', '',
           '| Type | Class | Count | Placed |', '| --- | --- | ---: | :-: |']
    for (t, c), n in sorted(counts.items()):
        rep.append(f'| {t} | {c} | {n} | {"yes" if c in ("wire-anchor", "tram-pole", "facade-uplight") else "no"} |')
    rep += ['', f'Estimated triangles added if all placed pieces are baked: {tris} (design-choice model sizes {TRIS}). '
            'Fixtures cap is 200,000; PR #412 projects about 153,000.', '', '## Rules', '']
    rep += [f'- {k} = {v}' for k, v in PARAMS.items()]
    if not args.check:
        (HERE / 'placements.json').write_text(json.dumps(res, ensure_ascii=False, indent=1))
        (HERE / 'report.md').write_text('\n'.join(rep) + '\n')
    print('\n'.join(rep))


if __name__ == '__main__':
    main()
