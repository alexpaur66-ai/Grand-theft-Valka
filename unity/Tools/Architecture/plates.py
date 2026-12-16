"""Rebuild the ODbL Anděl floor plates from the project's OSM surroundings."""
import argparse
import json
from pathlib import Path

from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

# Protomaps encodes ways with bit 45 set.
WAYS = {30636703, 30636704, 462553983, 462553984, 462553985, 462553986,
        462553987, 462553989, 462553990, 517700005}


def extract(source):
    shapes = {}
    for filename in ['buildings.json', 'parts.json']:
        data = json.loads((source / filename).read_text(encoding='utf-8'))
        for item in data:
            way = int(item['id']) - 2**45
            if way not in WAYS:
                continue
            assert not item['holes'] and item['minHeight'] == 0
            xy = item['outline']
            shapes[way] = (Polygon(zip(xy[::2], xy[1::2])), int(item['height']))
    assert set(shapes) == WAYS
    levels = []
    for top in sorted({h for _, h in shapes.values()}):
        # Merge overlapping volumes at each height. This eliminates the
        # shared internal walls and any coincident skins on stepped corners.
        merged = unary_union([p for p, h in shapes.values() if h >= top]).simplify(.05)
        pieces = [merged] if merged.geom_type == 'Polygon' else list(merged.geoms)
        rings = []
        for shape in sorted(pieces, key=lambda p: p.bounds):
            assert shape.is_valid and not shape.interiors
            ring = orient(shape, sign=1).exterior.coords[:-1]
            first = min(range(len(ring)), key=lambda i: ring[i])
            rings.append([[round(x, 3), round(z, 3)] for x, z in ring[first:] + ring[:first]])
        levels.append({'top': top, 'rings': rings})
    return {
        'source': '© OpenStreetMap contributors via Protomaps, 2026-10-07T04:00:00Z',
        'attribution': 'https://www.openstreetmap.org/copyright',
        'licence': 'https://opendatacommons.org/licenses/odbl/1-0/',
        'ways': sorted(WAYS),
        'axes': 'X east and Z north, metres relative to 14.403841 E 50.072006 N',
        'levels': levels,
    }


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source', type=Path, help='Directory containing buildings.json and parts.json')
    result = extract(cli.parse_args().source)
    Path(__file__).with_name('andel.json').write_text(
        json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
