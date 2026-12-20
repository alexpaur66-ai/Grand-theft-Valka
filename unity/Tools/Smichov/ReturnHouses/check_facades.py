"""Bake the promoted return plots with the real Distance terrain and check every façade (tasks 455–457).

Runs on main without the installer: it builds the same terrain as
Architecture/distance.py `main()`, gives District the return band and the
measured heights the installer would, and renders only the promoted plots.
Each emitted wall must keep every window sill 0.12 m above its local grade
and every masonry foot 0.40 m below it (the distance_return_check rules).

  python3 -B unity/Tools/Smichov/ReturnHouses/check_facades.py
"""
import json
import math
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / 'Architecture'), str(HERE.parents[1] / 'Smichov')]
import distance  # noqa: E402
from distance_map import Clearance  # noqa: E402
from distance_return import OFFICE_SILL, SILL_CLEARANCE, WINDOW_SILL, frontage  # noqa: E402
from Horizon import south  # noqa: E402
from frontage import measured_height, return_frontage  # noqa: E402


def grade_between(profile, start, end):
    t, y = profile
    inner = y[(t > start) & (t < end)]
    ends = np.interp([start, end], t, y)
    return min(ends.min(), np.min(inner, initial=np.inf)), max(ends.max(), np.max(inner, initial=-np.inf))


def run():
    ledger = json.loads((HERE / 'ledger.json').read_text(encoding='utf-8'))['rows']
    promoted = {r['id'] for r in ledger if r['action'] == 'promote'}
    state = Clearance()
    plots = distance.verified(state, check=True)
    meshes, _ = distance.fringe(state.perimeter)
    _, cut, _ = south.build(meshes[2], plots)
    sides = [m['positions'][m['indices']] for i, m in enumerate(meshes) if i != 2]
    ground = distance.Ground(np.concatenate([*sides, cut, state.terrain]))
    district = distance.District(plots, ground)
    district.return_area = district.return_area.union(return_frontage())
    near = {r['id'] for r, s in plots if district.return_area.intersects(s)}
    for r in ledger:
        if r['pack'] == 'Distance' and (r['id'] in near) != (r['action'].startswith('keep') or r['action'] == 'promote'):
            raise SystemExit(f'Return band disagrees with the ledger for {r["id"]}')
    lots = [(r, s) for r, s in plots if r['id'] in promoted]
    if {r['id'] for r, _ in lots} != promoted:
        raise SystemExit('A promoted plot is missing from distance-sites.json')
    district.sites = lots
    original_height = district.height
    district.height = lambda record, site: measured_height(record['id'], original_height(record, site))
    stats = dict(plots=len(lots), walls=0, window_panels=0, worst_sill_margin=math.inf, worst_foot_margin=math.inf)

    def verify(batch, a, b, profile, width, *style):
        stats['walls'] += 1
        panels = []

        class Rec:
            def wall(self, p, q, foot, head, region, *args, **kw):
                panels.append((p, q, foot, head, region))
                batch.wall(p, q, foot, head, region, *args, **kw)
        frontage(Rec(), a, b, profile, width, *style)
        axis = np.asarray(b) - a
        soles = {}
        for p, q, foot, head, region in panels:
            span = (np.dot(np.asarray(p) - a, axis) / width ** 2, np.dot(np.asarray(q) - a, axis) / width ** 2)
            soles[span] = min(foot, soles.get(span, math.inf))
            if region in ('flats', 'office'):
                stats['window_panels'] += 1
                _, high = grade_between(profile, *span)
                sill = OFFICE_SILL if region == 'office' else WINDOW_SILL
                margin = foot + (head - foot) * sill - (high + SILL_CLEARANCE)
                stats['worst_sill_margin'] = min(stats['worst_sill_margin'], margin)
                if margin < -1e-5:
                    raise SystemExit(f'Window below grade at {a}')
        for span, foot in soles.items():
            low, _ = grade_between(profile, *span)
            stats['worst_foot_margin'] = min(stats['worst_foot_margin'], (low - .40) - foot)
            if foot >= low - .40:
                raise SystemExit(f'Foundation above grade at {a}')

    with patch.object(distance.distance_return, 'frontage', side_effect=verify):
        distance.validate(district.build())
    expected = sum(len(ring.coords) - 1 for _, lot in lots for ring in [lot.exterior, *lot.interiors])
    if stats['walls'] != expected:
        raise SystemExit(f'{stats["walls"]} façade walls, expected {expected}')
    stats['worst_sill_margin'] = round(stats['worst_sill_margin'], 3)
    stats['worst_foot_margin'] = round(stats['worst_foot_margin'], 3)
    return stats


if __name__ == '__main__':
    print(run())
