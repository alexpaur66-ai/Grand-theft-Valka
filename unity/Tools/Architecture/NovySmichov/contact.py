"""Update the two fitted entrance walls in an installed PG01 ground pack.

The ground triangles already supply continuous pavement into the recess.
Replace only the mapped mouth's two collision boxes. The full street bake
uses the same recess outline when it writes new ground.
"""
import argparse
import gzip
from pathlib import Path
import struct
import sys
from tempfile import NamedTemporaryFile

import numpy as np

if __name__ == '__main__':
    here = Path(__file__).resolve().parent
    sys.path[:0] = [str(here.parents[1] / 'Smichov'), str(here.parent)]

from geometry import RES

GROUND = RES / 'Ground.bytes'


def read_ground(path=GROUND):
    """Read the payload, surface groups and offset of the PG01 wall table."""
    payload = gzip.decompress(path.read_bytes())
    magic, count, walls = struct.unpack_from('<4sII', payload)
    if magic != b'PG01':
        raise ValueError('Expected PG01 street ground')
    offset = 12
    groups = []
    for _ in range(count):
        kind, n = struct.unpack_from('<BI', payload, offset)
        offset += 5
        xyz = np.frombuffer(payload, '<f4', n * 9, offset).reshape(n, 3, 3)
        groups.append((kind, xyz))
        offset += n * 36
    if len(payload) != offset + walls * 20:
        raise ValueError('Invalid PG01 wall table length')
    return payload, groups, offset


def pavement_height(points, path=GROUND):
    """Sample the installed pavement at each point, in input order."""
    from foliage import surface_samples

    points = np.asarray(points, dtype=float)
    low, high = points.min(axis=0), points.max(axis=0)
    _, groups, _ = read_ground(path)
    pieces = []
    for kind, xyz in groups:
        if kind == 2:
            xz = xyz[:, :, [0, 2]]
            nearby = ((xz.max(axis=1) >= low) & (xz.min(axis=1) <= high)).all(axis=1)
            pieces.append(xyz[nearby])
    road = np.concatenate(pieces).astype(float)
    order, heights, _, _ = surface_samples(points, road[:, :, [0, 2]], road[:, :, 1])
    return heights[np.unique(order, return_index=True)[1]]


def contact_rows():
    """Original and fitted boxes as serialized by the full street bake."""
    from NovySmichov import entrance
    from street import layer, wall_boxes

    building, = (record for record in layer('buildings') if record['id'] == entrance.KEY)
    ring = list(np.asarray(building['outline']).reshape(-1, 2))
    _, edges = entrance.frontage(ring)
    front = [*edges['west'], edges['east'][1]]
    recess = entrance.vestibule_run(edges)
    return tuple(np.asarray(wall_boxes(run, closed=False), dtype='<f4')
                 for run in (front, recess))


def run_location(table, run):
    matches = (table[:, None, :] == run[None, :, :]).all(axis=2)
    indices = np.flatnonzero(matches.any(axis=1))
    if not len(indices):
        return None
    start = indices[0]
    if (len(indices) != len(run) or not np.array_equal(table[start:start + len(run)], run)
            or not np.all(matches.sum(axis=0) == 1)):
        raise ValueError('Incomplete or duplicated Nový Smíchov collision run')
    return start


def updated_payload(path):
    """Replace exactly the two mouth boxes, or verify the installed recess."""
    payload, _, offset = read_ground(path)
    table = np.frombuffer(payload, '<f4', offset=offset).reshape(-1, 5)
    front, recess = contact_rows()
    old, fitted = run_location(table, front), run_location(table, recess)
    if old is None and fitted is not None:
        return payload, False
    if old is None or fitted is not None:
        raise ValueError('Cannot identify the original or fitted Nový Smíchov walls')
    boxes = np.concatenate((table[:old], recess, table[old + len(front):]))
    result = payload[:8] + struct.pack('<I', len(boxes)) + payload[12:offset] + boxes.tobytes()
    return result, True


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--check', action='store_true', help='Verify the installed wall run')
    parser.add_argument('--ground', type=Path, default=GROUND)
    args = parser.parse_args()
    payload, changed = updated_payload(args.ground)
    if args.check and changed:
        parser.exit(1, 'Ground.bytes still contains the original mall frontage walls\n')
    if changed:
        with NamedTemporaryFile(dir=args.ground.parent, delete=False) as tmp:
            with gzip.GzipFile(fileobj=tmp, filename='', mode='wb', mtime=0, compresslevel=5) as packed:
                packed.write(payload)
        Path(tmp.name).replace(args.ground)
    print('Nový Smíchov vestibule walls match the entrance geometry')


if __name__ == '__main__':
    main()
