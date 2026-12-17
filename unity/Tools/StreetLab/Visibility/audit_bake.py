"""Compare the baked Distance partitions with the original Distance pack."""
import argparse
from bisect import bisect_right
from collections import defaultdict
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import packs
import trace

KEY = 'Architecture/Distance'


def triangle_records(batch):
    n = batch.info['nv']
    widths = (12, 12, 8 * batch.info['hasUV'], 4 * batch.info['hasColor'])
    streams = [np.frombuffer(batch.payload, 'u1', width*n, n*sum(widths[:i])).reshape(n, width)
               for i, width in enumerate(widths) if width]
    vertices = np.concatenate(streams, axis=1)
    width = 3 * vertices.shape[1]
    return vertices[batch.indices].reshape(-1, width).view(f'V{width}').ravel()


def verify_batches(original, baked):
    def metadata(batch):
        return {key: value for key, value in batch.info.items() if key not in ('name', 'nv', 'ni')}

    remaining = iter(baked)
    child = next(remaining, None)
    for source in original:
        records = triangle_records(source)
        indices = defaultdict(list)
        for i, record in enumerate(records):
            indices[record.tobytes()].append(i)
        batches = []
        while child is not None and (child.name == source.name or child.name.startswith(source.name + ' · ')):
            if metadata(source) != metadata(child):
                raise ValueError('Changed material or shadow mode in ' + child.name)
            lo, hi = child.bounds()
            box_lo, box_hi = source.bounds()
            if np.any(lo < box_lo) or np.any(hi > box_hi):
                raise ValueError('Bounds grew in ' + child.name)
            part = triangle_records(child)
            cursor = -1
            for record in part:
                choices = indices.get(record.tobytes(), ())
                i = bisect_right(choices, cursor)
                if i == len(choices):
                    raise ValueError('Triangle data or source order changed in ' + child.name)
                cursor = choices[i]
            batches.append(part)
            child = next(remaining, None)
        if not batches or not np.array_equal(np.sort(records), np.sort(np.concatenate(batches))):
            raise ValueError('Missing, extra or reordered batch: ' + source.name)
    if child is not None:
        raise ValueError('Unexpected batch: ' + child.name)


def evaluate(original, baked):
    before, after = trace.Scene(original), trace.Scene(baked)
    output = {}
    for name, cameras in [('drive', trace.poses(10, end=trace.route()[0][-1])), ('foot', trace.foot_poses(10))]:
        a, b = trace.run(before, cameras), trace.run(after, cameras)
        if any(p['needed'] != q['needed'] or q['submitted'] > p['submitted'] for p, q in zip(a, b, strict=True)):
            raise ValueError('Culling lost a triangle or submitted more in ' + name)
        output[name] = {
            'views': len(a),
            'mean_triangles': [round(float(np.mean([r['submitted'] for r in rows])), 1) for rows in (a, b)],
            'mean_draws': [round(float(np.mean([r['batches'] for r in rows])), 2) for rows in (a, b)],
            'max_added_draws': max(q['batches'] - p['batches'] for p, q in zip(a, b)),
            'max_triangles_saved': max(p['submitted'] - q['submitted'] for p, q in zip(a, b)),
        }
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original_resources', type=Path)
    parser.add_argument('baked_resources', type=Path, nargs='?', default=packs.RESOURCES)
    args = parser.parse_args()
    original, baked = (packs.read(KEY, root) for root in (args.original_resources, args.baked_resources))
    verify_batches(original, baked)
    print(json.dumps({
        'batches': [len(original), len(baked)],
        'triangles': sum(b.triangles for b in baked),
        'vertices': [sum(b.info['nv'] for b in rows) for rows in (original, baked)],
        'mesh_stream_bytes': [sum(b.gpu_bytes() for b in rows) for rows in (original, baked)],
        'max_decode_buffer_bytes': [max(len(b.payload) for b in rows) for rows in (original, baked)],
        'geometry': 'all triangles and attributes match; source order within each partition',
        **evaluate(original, baked),
    }, indent=2))


if __name__ == '__main__':
    main()
