"""Audit the baked asphalt strips and, with --baseline, the exact mesh partition."""
import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np
from PIL import Image
import shapely as sh

from geometry import RES
from hill_footway import BASE, FINISH, STRETCHES, evidence
from Konvarce.layer import read_pack
from surfaces import DATA


VERTEX_STREAMS = ('positions', 'normals', 'uvs', 'colors')
MATERIAL = ('part', 'mode', 'doubleSided', 'smoothness', 'metallic')


def indices(mesh):
    return mesh['indices'].reshape(-1, 3)


def face_streams(mesh):
    faces = indices(mesh)
    return Counter(b''.join(field.tobytes() for field in vertex_data)
                   for vertex_data in zip(*(mesh[key][faces] for key in VERTEX_STREAMS)))


def validate(packs, folder):
    with Image.open(folder/'Footway.png') as tile:
        assert tile.mode == 'RGBA' and tile.size == (512, 512)
        assert tile.getextrema()[3] == (0, 255), 'Lost the relief channel'
    new = [m for m in packs if m['texture'] == FINISH]
    assert new and len(new) <= 4 and all(m['name'].startswith('hill footway ') for m in new)
    polygons = []
    for batch in new:
        xz = batch['positions'][:, [0, 2]]
        assert np.array_equal(batch['uvs'], (xz.astype(float) / 2.85).astype('<f4')), 'Footway UV scale or origin'
        polygons.extend(sh.polygons(xz[indices(batch)]))
    components = list(sh.get_parts(sh.union_all(polygons)))
    assert len(components) == len(STRETCHES), 'Disconnected material patches'
    raw = json.loads((DATA.parent/'SouthGardens/osm-extract.json').read_text(encoding='utf-8'))
    source = {way['id']: way for way in raw['ways']}
    roads = json.loads((DATA/'roads.json').read_text(encoding='utf-8'))['features']
    archive = [(f['id'], sh.LineString(f['xz'])) for f in roads if f['detail'] == 'sidewalk'
               and not f['bridge'] and not f['tunnel']]
    for stretch in STRETCHES:
        centre, permitted = evidence(stretch, source, archive)
        part, = [part for part in components if part.covers(sh.Point(stretch.probe))]
        length = centre.intersection(part).length
        assert permitted.covers(part) and not part.interiors and length >= 24
        print(f'OSM {stretch.way}: {length:.2f} m centreline, {part.area:.2f} m²')
    print(f'PASS {sum(len(indices(m)) for m in new)} pavement triangles in {len(new)} material batches at 2.85 m per tile')


def compare(before, after):
    named = {m['name']: m for m in after}
    assert len(named) == len(after)
    for old in before:
        name = old['name']
        new = named.pop(name, None)
        extra = named.pop(name.replace('sidewalk ', 'hill footway ', 1), None) if old['texture'] == BASE else None
        if extra is None:
            assert new is not None and new['texture'] == old['texture'], name
            assert all(np.array_equal(old[key], new[key]) for key in (*VERTEX_STREAMS, 'indices')), name
        else:
            assert extra['texture'] == FINISH and (new is None or new['texture'] == BASE), name
            expected = face_streams(old)
            actual = face_streams(extra)
            if new is not None:
                actual.update(face_streams(new))
            assert expected == actual, f'Triangle geometry, normal, tint, UV, or winding changed in {name}'
        assert all(m[key] == old[key] for m in (new, extra) if m for key in MATERIAL), name
    assert not named, named.keys()
    print('PASS exact triangle streams and winding, with original batches preserved outside the two strips')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=RES)
    parser.add_argument('--baseline', type=Path, help='Smichov resources directory holding the original bake')
    args = parser.parse_args()
    final = read_pack(args.assets/'Street.bytes')
    validate(final, args.assets)
    if args.baseline is not None:
        compare(read_pack(args.baseline/'Street.bytes'), final)
        for name in ('Ground.bytes', 'Overhangs.csv'):
            assert (args.assets/name).read_bytes() == (args.baseline/name).read_bytes(), name
        print('PASS Ground.bytes and Overhangs.csv match the original bake byte for byte')


if __name__ == '__main__':
    main()
