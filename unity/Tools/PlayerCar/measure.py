"""Measure the five MotorPool cars against the Vltava GT and rank them.

    python3 unity/Tools/PlayerCar/measure.py          # print and rewrite measurements.json
    python3 unity/Tools/PlayerCar/measure.py --check  # fail if measurements.json is stale
"""
import argparse
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import playercar as pc  # noqa: E402

OUT = HERE / 'measurements.json'


def clean(v):
    if isinstance(v, dict):
        return {k: clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, float) or hasattr(v, 'dtype'):
        v = float(v)
        return None if math.isinf(v) else round(v, 4)
    return v


def result():
    gt, cars = pc.measure_all()
    return clean(dict(gt=gt, cars=cars, ranking=pc.rank(gt, cars)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    data = result()
    text = json.dumps(data, indent=1, ensure_ascii=False) + '\n'
    if args.check:
        if OUT.read_text(encoding='utf8') != text:
            sys.exit('measurements.json is stale: run measure.py')
        print('measurements.json is current')
        return
    OUT.write_text(text, encoding='utf8')
    g = data['gt']
    print(f"{'car':<13}{'hw':>7}{'hl':>7}{'roof':>7}{'hwb':>7}{'htrk':>7}{'tyre':>7}{'eye y':>7}"
          f"{'road>bump':>10}{'lock@liner':>11}{'R@36.5':>8}")
    print(f"{'Vltava GT':<13}{g['half_width']:>7}{g['half_length']:>7}{g['roof']:>7}{g['half_wheelbase']:>7}"
          f"{g['half_track']:>7}{g['tyre']:>7}{g['eye'][1]:>7}{g['road_seen_ahead_of_bumper']:>10}{'':>11}"
          f"{g['turn_radius_at_gt_lock']:>8}")
    for c in data['cars']:
        print(f"{c['name']:<13}{c['half_width']:>7}{c['half_length']:>7}{c['roof']:>7}{c['half_wheelbase']:>7}"
              f"{c['half_track']:>7}{c['tyre']:>7}{c['eye'][1]:>7}{c['road_seen_ahead_of_bumper']:>10}"
              f"{c['lock_before_liner']:>11}{c['turn_radius_at_gt_lock']:>8}")
    for r in data['ranking']:
        print(r['name'], 'fits' if r['fits'] else '; '.join(r['reasons']), f"distinct {r['distinct']}")


if __name__ == '__main__':
    main()
