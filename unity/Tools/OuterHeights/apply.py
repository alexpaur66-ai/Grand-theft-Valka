"""Apply outer-heights.csv to Architecture/distance-sites.json, or show what that would change.

The default is a dry run: it patches the sites in memory, builds the Distance pack in memory
with the checked-out distance.py, and prints what would move. Nothing is written.
--write rewrites only the "height" values in distance-sites.json (byte-for-byte otherwise);
run Architecture/distance.py afterwards to rebake Distance.bytes. That bake belongs to the
Houses/Distance queue.

    python3 -I unity/Tools/OuterHeights/apply.py                       # dry run, summary
    python3 -I unity/Tools/OuterHeights/apply.py --diff diff.csv       # also one row per changed outline
"""
import argparse
import csv
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ARCH = HERE.parent / 'Architecture'
SITES = ARCH / 'distance-sites.json'
TABLE = HERE / 'outer-heights.csv'
BANDS = ((0, 140), (140, 300), (300, 500), (500, 10_000))


def read_table(path=TABLE):
    with path.open(encoding='utf-8', newline='') as source:
        return list(csv.DictReader(line for line in source if not line.startswith('#')))


def read_records(path=SITES):
    return json.loads(path.read_text(encoding='utf-8'))


def proposals(rows):
    return {r['id']: float(r['proposed_height_m']) for r in rows if r['proposed_height_m']}


def patched(records, wanted):
    """Copies of the records with the proposed heights. Raises if a proposal has no site."""
    unknown = set(wanted) - {r['id'] for r in records}
    if unknown:
        raise ValueError(f'{len(unknown)} proposals name no site, first {sorted(unknown)[0]}')
    return [dict(r, height=wanted.get(r['id'], r['height'])) for r in records]


def encode(records):
    return ('[\n' + ',\n'.join(json.dumps(r, separators=(',', ':')) for r in records) + '\n]\n').encode()


def build(records):
    """Triangles, batches and the heights District would use, with the checked-out distance.py."""
    sys.path[:0] = [str(ARCH), str(ARCH.parent / 'Smichov')]
    import distance
    from distance_map import Clearance, verified
    import distance_batches
    from Horizon import south
    state = Clearance()
    plots = verified(state, check=True)
    meshes, _ = distance.fringe(state.perimeter)
    scenery, cut, _ = south.build(meshes[2], plots)
    sides = [mesh['positions'][mesh['indices']] for i, mesh in enumerate(meshes) if i != 2]
    terrain = distance.Ground(np.concatenate([*sides, cut, state.terrain]))
    meshes.extend(scenery)
    district = distance.District(plots, terrain)
    used = {record['id']: district.height(record, site) for record, site in plots}
    meshes.extend(district.build())
    meshes = list(distance_batches.batch(meshes))
    distance.validate(meshes)
    return dict(batches=len(meshes), triangles=sum(np.size(m['indices']) for m in meshes) // 3), used, plots


def with_sites(records):
    """Run build() with distance_map reading these records instead of distance-sites.json."""
    import tempfile
    sys.path[:0] = [str(ARCH), str(ARCH.parent / 'Smichov')]
    import distance_map
    real = distance_map.SITES
    with tempfile.TemporaryDirectory() as folder:
        distance_map.SITES = Path(folder) / 'sites.json'
        distance_map.SITES.write_bytes(encode(records))
        try:
            return build(records)
        finally:
            distance_map.SITES = real


def report(rows, records, wanted):
    before, used_before, plots = with_sites(records)
    after, used_after, _ = with_sites(patched(records, wanted))
    from distance_map import ROAD
    by_id = {record['id']: site for record, site in plots}
    diffs = []
    for r in rows:
        key = r['id']
        old, new = used_before[key], used_after[key]
        if abs(new - old) > 1e-9:
            diffs.append(dict(id=key, distance_m=round(by_id[key].distance(ROAD), 1), area_m2=r['area_m2'],
                              tile_height_m=r['tile_height_m'], used_before_m=round(old, 1),
                              used_after_m=round(new, 1), rule=r['rule'] if key in wanted else 'neighbour estimate moved'))
    return before, after, diffs


def band_table(diffs):
    lines = ['| Distance from route | Outlines changed | Median before (m) | Median after (m) |', '| --- | ---: | ---: | ---: |']
    for low, high in BANDS:
        part = [d for d in diffs if low <= d['distance_m'] < high]
        if part:
            lines.append(f"| {low}-{high if high < 10_000 else 'end'} m | {len(part)} | "
                         f"{np.median([d['used_before_m'] for d in part]):.1f} | "
                         f"{np.median([d['used_after_m'] for d in part]):.1f} |")
    return '\n'.join(lines)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write', action='store_true', help='rewrite the heights in distance-sites.json')
    cli.add_argument('--diff', type=Path, help='write one row per changed outline to this csv')
    args = cli.parse_args()
    rows, records = read_table(), read_records()
    wanted = proposals(rows)
    if args.write:
        SITES.write_bytes(encode(patched(records, wanted)))
        print(f'{sum(abs(wanted[r["id"]] - r["height"]) > 1e-9 for r in records if r["id"] in wanted)} heights written.')
        return
    before, after, diffs = report(rows, records, wanted)
    print('Dry run: nothing written.')
    print(f'Proposals: {len(wanted)} of {len(rows)} outlines.')
    print(f'Distance pack with the checked-out distance.py: {before["batches"]} batches / {before["triangles"]:,} triangles '
          f'now, {after["batches"]} / {after["triangles"]:,} after ({after["triangles"] - before["triangles"]:+,}).')
    moved = [d for d in diffs if d['rule'] == 'neighbour estimate moved']
    print(f'Heights District would use that change: {len(diffs)} ({len(diffs) - len(moved)} measured, '
          f'{len(moved)} estimates that follow their measured neighbours).')
    print(band_table(diffs))
    if args.diff:
        with args.diff.open('w', encoding='utf-8', newline='') as out:
            writer = csv.DictWriter(out, list(diffs[0]), lineterminator='\n')
            writer.writeheader()
            writer.writerows(sorted(diffs, key=lambda d: d['id']))


if __name__ == '__main__':
    main()
