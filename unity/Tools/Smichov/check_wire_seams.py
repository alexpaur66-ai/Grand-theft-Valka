"""Check only the two reviewed Radlická joins, including their final PD01 rings."""
from collections import Counter
import gzip
import json
import struct
import unittest

import numpy as np
import shapely as sh

from data.projection import xz
from fixtures import WIRE_SEAMS
from geometry import HERE, RES


def wire_faces():
    # A join can cross a batch boundary. Match vertices by stored coordinates.
    groups = []
    with gzip.open(RES/'Fixtures.bytes', 'rb') as stream:
        magic, length = struct.unpack('<4sI', stream.read(8))
        if magic != b'PD01':
            raise ValueError('Fixture mesh format')
        for item in json.loads(stream.read(length))['batches']:
            n = item['nv']
            p = np.frombuffer(stream.read(12*n), '<f4').reshape(-1, 3)
            stream.read((12+8*item['hasUV'])*n)
            rgba = np.frombuffer(stream.read(4*n*item['hasColor']), 'u1').reshape(-1, 4)
            idx = np.frombuffer(stream.read(4*item['ni']), '<u4').reshape(-1, 3)
            if item['mode'] == 'solid' and item['hasColor']:
                wire = (rgba == [57,56,53,255]).all(axis=1)
                groups.append(p[idx[wire[idx].all(axis=1)]])
    return np.concatenate(groups)


def edges(faces):
    return Counter((tuple(a), tuple(b)) for tri in faces
                   for a,b in zip(tri, np.roll(tri, -1, axis=0)))


class WireTest(unittest.TestCase):
    def test_same_mapped_track(self):
        data = json.loads((HERE.parent/'OverheadEvidence/osm-overhead-extract.json').read_text(encoding='utf-8'))
        ways = {w['id']: w for w in data['ways']}
        for (a,b), key in zip(WIRE_SEAMS, [1201211346, 464921460], strict=True):
            w = ways[key]
            self.assertEqual(w['tags']['railway'], 'tram')
            self.assertEqual(w['tags']['electrified'], 'contact_line')
            line = sh.LineString([xz(*data['nodes'][str(n)]) for n in w['nodes']])
            for point in (sh.Point(a), sh.Point(b)):
                self.assertLess(point.distance(line), .10)
                self.assertGreater(point.distance(line.boundary), 2)

    def test_watertight_rings(self):
        triangles = wire_faces()
        xz = triangles[:, :, [0, 2]]
        for a,b in WIRE_SEAMS:
            with self.subTest(start=a, end=b):
                # Both rings have radius 16 mm. A bridge triangle must have
                # vertices on each of them and none outside the pair.
                lo = np.linalg.norm(xz-a, axis=2) < .017
                hi = np.linalg.norm(xz-b, axis=2) < .017
                bridge = lo.any(axis=1) & hi.any(axis=1) & (lo|hi).all(axis=1)
                self.assertEqual(int(bridge.sum()), 8)
                added = edges(triangles[bridge])
                self.assertEqual(len(added), 24)
                prior = edges(triangles[~bridge & (lo|hi).any(axis=1)])
                border = [(u,v) for u,v in added if not added[v,u]]
                self.assertEqual(len(border), 8)
                for u,v in border:
                    self.assertEqual(prior[v,u], 1)
                    self.assertEqual(prior[u,v], 0)
                print(f'Connected {a} to {b} at all eight original ring edges')


if __name__ == '__main__':
    unittest.main()
