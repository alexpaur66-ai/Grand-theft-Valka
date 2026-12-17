"""Anchored installer: add the ReturnParking row to the Fleet parking plan.

Dry run by default; --apply writes. Two edits to unity/Tools/Fleet/parking.py,
each anchor must match exactly once, or nothing is written. Refuses CRLF and a
second install. Apply after the AndelReturn (#324) installer, because the row
must sit on that street's asphalt.

  python3 -I unity/Tools/Smichov/ReturnParking/install.py [--repo PATH] [--apply]

Then, in the bake order of Fleet/README.md:
  python3 unity/Tools/Fleet/parking.py        # expect 11 more placements, "Jindřicha Plachty"
  python3 unity/Tools/Fleet/build.py          # rebakes the parked pack (shared; integrator)
"""
import argparse
import sys
from pathlib import Path

REL = 'unity/Tools/Fleet/parking.py'
MARK = 'def return_bays('
FUNC = '''def return_bays(parked, layers, ground, forbidden):
    """ReturnParking (tasks 485–487): a parallel row on Jindřicha Plachty, own mesh section."""
    picks_csv = DATA.parent / 'ReturnParking/picks.csv'
    if not picks_csv.exists():
        return []
    section = max(b.section for b in parked) + 1
    models = {m.style: m for m in SHAPES}
    with picks_csv.open(encoding='utf-8', newline='') as fp:
        picks = list(csv.DictReader(fp))
    bays = []
    for pick in picks:
        bay = Bay((float(pick['x']), float(pick['z'])), float(pick['yaw']), models[pick['model']],
                  float(pick['station']), pick['street'], ground, section=section)
        area = bay.outline
        if (not layers['asphalt'].contains(area.buffer(.04, quad_segs=1))
                or len(forbidden.query(area, predicate='intersects'))
                or any(area.distance(b.outline) < .94 for b in parked + bays)
                or not bay.suspend()):
            raise ValueError(f"ReturnParking pick at {pick['station']} m no longer fits")
        bays.append(bay)
    return bays


def plan():
'''
EDITS = [
    ('def plan():\n', FUNC),
    ('    parked.extend(hill_bays(parked, layers, ground, route, forbidden))\n',
     '    parked.extend(hill_bays(parked, layers, ground, route, forbidden))\n'
     '    parked.extend(return_bays(parked, layers, ground, forbidden))\n'),
]


def patched(text):
    if '\r\n' in text:
        raise SystemExit(f'{REL}: CRLF line endings, refusing')
    if MARK in text:
        raise SystemExit(f'{REL}: already installed')
    for old, new in EDITS:
        n = text.count(old)
        if n != 1:
            raise SystemExit(f'{REL}: anchor {old.strip()!r} matched {n} times, expected 1')
        text = text.replace(old, new)
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default=str(Path(__file__).resolve().parents[4]))
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()
    path = Path(args.repo) / REL
    text = path.read_bytes().decode('utf-8')
    out = patched(text)
    if args.apply:
        path.write_bytes(out.encode('utf-8'))
        print(f'{REL}: 2 edits applied')
    else:
        print(f'{REL}: dry run, 2 anchors match once each')


if __name__ == '__main__':
    sys.exit(main())
