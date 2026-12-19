"""Turn the IPR lamp and signal points into game placements with a dedupe report.

Source: Datový podklad © IPR Praha (CC BY), layer DTMP_CUR_TMISZNAK_B, see SOURCE.md.
Run from unity/Tools/Smichov:  python3 CityLamps/convert.py [--check]
Needs only shapely. Writes placements.json and report.md next to this file.
Nothing here changes a game resource; the Fixtures bake is a later step.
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

HERE = Path(__file__).resolve().parent
SMI = HERE.parent
sys.path.insert(0, str(SMI))
from data.projection import xz  # noqa: E402
from surfaces import OUTER, layer, polygon  # noqa: E402

LAMP, POLE, SIGNAL, FESTIVE, BRACKET = '606560', '606010', '605250', '606580', '606031'
MERGE_M = 1.0        # two IPR lamps this close are one mast with two heads
LAMP_DUP_M = 8.0     # an existing lamp this close already lights the same spot
SIGNAL_DUP_M = 12.0  # signal heads of one junction sit up to ~10 m apart
POLE_LAMP_M = 2.0    # a 606010 pole this close to a lamp point is that lamp's pole


def existing():
    """(kind, x, z, source) for every lamp or signal the repo places today."""
    out = []
    for k, x, z in json.loads((HERE / 'existing-fixtures.json').read_text()):
        out.append(('signal' if 'signal' in k else 'lamp', x, z, 'fixtures.py ' + k))
    link = json.loads((SMI / 'LinkFurniture/placements.json').read_text())['placed']
    out += [('lamp', p['x'], p['z'], 'LinkFurniture ' + p['id']) for p in link if 'lamp' in p['kind']]
    for name in ('terminal-collisions.json',):   # not fixture-collisions.json: after the bake it holds the city lamps themselves
        for x, z, w, d, _ in json.loads((SMI / 'data' / name).read_text()):
            if w == d and w in (.147, .173, .182):   # lamp-column footprints
                out.append(('lamp', x, z, name))
    return out


def pending():
    d = json.loads((HERE / 'pending-384-lamps.json').read_text())
    return [('lamp', l['x'], l['z'], 'PR384 ' + l['id']) for l in d['lamps']]


def nearest(pts, kind, x, z):
    best = (1e9, None)
    for k, px, pz, src in pts:
        if k == kind:
            dd = math.hypot(x - px, z - pz)
            if dd < best[0]:
                best = (dd, src)
    return best


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true', help='compute and verify, write nothing')
    args = ap.parse_args()

    rows = []
    for r in csv.DictReader(open(HERE / 'ipr-lamps-signals.csv', encoding='utf-8')):
        x, z = xz(float(r['lon']), float(r['lat']))
        rows.append({'row': int(r['row']), 'code': r['ctmtp_kod'], 'x': round(x, 2), 'z': round(z, 2)})
    lamps = [r for r in rows if r['code'] == LAMP]
    poles = [r for r in rows if r['code'] == POLE]
    signals = [r for r in rows if r['code'] == SIGNAL]

    buildings = sh.STRtree([polygon(b) for b in layer('buildings')])
    bpoly = buildings.geometries
    def in_building(x, z):
        return any(bpoly[i].contains(Point(x, z)) for i in buildings.query(Point(x, z)))

    have, soon = existing(), []   # #384 is on main, so its lamps are in existing-fixtures.json
    status = Counter()
    placements = []
    seen = []   # accepted lamps, for merging two heads on one mast
    for kind, group, dup_m in (('lamp', lamps, LAMP_DUP_M), ('signal', signals, SIGNAL_DUP_M)):
        accepted = []
        for r in sorted(group, key=lambda r: r['row']):
            x, z = r['x'], r['z']
            ex, exsrc = nearest(have, kind, x, z)
            pe, pesrc = nearest(soon, kind, x, z)
            if not (OUTER[0] <= x <= OUTER[2] and OUTER[1] <= z <= OUTER[3]):
                s = 'outside-play-area'
            elif in_building(x, z):
                s = 'inside-building-outline'
            elif ex < dup_m:
                s = 'duplicate-existing'
            elif pe < dup_m:
                s = 'duplicate-pending-384'
            elif kind == 'lamp' and any(math.hypot(x - a['x'], z - a['z']) < MERGE_M for a in accepted):
                s = 'merged-second-head'
            else:
                s = 'new'
                accepted.append(r)
            status[kind, s] += 1
            pole = kind == 'lamp' and any(math.hypot(x - p['x'], z - p['z']) < POLE_LAMP_M for p in poles)
            placements.append({'source': f'IPR {r["code"]} csv row {r["row"]}', 'kind': kind,
                               'x': x, 'z': z, 'status': s,
                               'nearest_existing_m': round(ex, 1), 'nearest_existing': exsrc,
                               'ipr_pole_at_point': pole, 'basis': 'measured in city data (archive DTM)'})
    # Poles without a lamp point: use unknown, listed but never placed.
    lone = [p for p in poles if not any(math.hypot(p['x'] - l['x'], p['z'] - l['z']) < POLE_LAMP_M for l in lamps)]

    report = ['# CityLamps dedupe report', '',
              'Datový podklad © IPR Praha (CC BY). Positions are the archive DTM state, not checked against photos.', '',
              f'Existing lamps/signals read: {len(have)} lamp-or-signal rows; pending PR #384: {len(soon)} lamps.', '',
              '| Kind | Status | Count |', '| --- | --- | ---: |']
    for (k, s), n in sorted(status.items()):
        report.append(f'| {k} | {s} | {n} |')
    report += ['', f'Poles (606010) with no lamp point within {POLE_LAMP_M} m: {len(lone)} of {len(poles)}. '
               'Their use is not stated in the data, so they are listed in placements.json under `poles_unknown_use` and not placed.',
               f'Festive plinth lights (606580): {sum(r["code"] == FESTIVE for r in rows)}; wall brackets (606031): '
               f'{sum(r["code"] == BRACKET for r in rows)}. Not placed (no mount or use stated).', '',
               '## Dedupe sensitivity (new lamps if the radius were different)', '']
    for m in (5, 8, 12):
        n = sum(1 for p in placements if p['kind'] == 'lamp' and p['status'] in ('new', 'duplicate-existing', 'duplicate-pending-384')
                and p['nearest_existing_m'] >= m and nearest(soon, 'lamp', p['x'], p['z'])[0] >= m)
        report.append(f'- {m} m: {n}')
    out = {'attribution': 'Datový podklad © IPR Praha, CC BY. Positions: measured in city data; fixture models: design.',
           'params': {'MERGE_M': MERGE_M, 'LAMP_DUP_M': LAMP_DUP_M, 'SIGNAL_DUP_M': SIGNAL_DUP_M, 'POLE_LAMP_M': POLE_LAMP_M},
           'counts': {f'{k}/{s}': n for (k, s), n in sorted(status.items())},
           'placements': placements,
           'poles_unknown_use': [{'source': f'IPR 606010 csv row {p["row"]}', 'x': p['x'], 'z': p['z']} for p in lone]}
    print('\n'.join(report))
    if not args.check:
        (HERE / 'placements.json').write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
        (HERE / 'report.md').write_text('\n'.join(report) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
