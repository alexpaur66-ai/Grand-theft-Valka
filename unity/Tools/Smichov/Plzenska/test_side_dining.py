"""Check the four new Štefánikova interiors in the full 23/2 bake."""
import sys
import unittest
from pathlib import Path

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import buildings as art
import stefanikova
from tactile import ground


class DiningTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        args = stefanikova.site()
        cls.before = stefanikova.bake(args, dining=False)
        cls.house = stefanikova.bake(args)

    def test_scoped_to_ground_floor_return(self):
        old, new = self.before, self.house
        for stream in ('rng', 'layout', 'details', 'decor'):
            self.assertEqual(getattr(old, stream).getstate(), getattr(new, stream).getstate())
        self.assertEqual((old.primary.openings, old.entrances), (new.primary.openings, new.entrances))
        def count(h):
            return sum(len(m.indices) for m in h.batches.values())
        self.assertLess(count(new)-count(old), 7000)
        a, b = stefanikova.triangles(old), stefanikova.triangles(new)
        for key in ('Showcase', 'ShopGlass'):
            self.assertTrue(a[key] <= b[key], 'Changed the Plzeňská dining room')
        f = new.turn
        for k in a:
            for tri in a[k] ^ b[k]:
                for x, y, z, *_ in tri:
                    u = (x-f.x)*f.tx + (z-f.z)*f.tz
                    d = (x-f.x)*f.tz - (z-f.z)*f.tx
                    self.assertTrue(-.001 <= u <= f.length+.001 and -2.401 <= d <= .141)
                    self.assertLess(y, new.level(1))

    def test_panes_clear_of_cladding(self):
        house = self.house
        f = house.turn
        self.assertEqual(len(f.openings), 4)
        mesh = f.batches['ShopGlass'].export((0, 0), 'ShopGlass')
        front = mesh['normals'] @ [f.tz, 0, -f.tx] > .999
        self.assertEqual(front.sum(), 4*4)
        self.assertTrue((mesh['colors'][front, 3] == 61).all())
        # Check all exterior plaster, stone and opaque window tiles. Jambs
        # and thresholds overlap the perimeter of each opening by up to 3 cm.
        for key in (art.LIME, art.PANE):
            batch = house.batches[key]
            p = np.asarray(batch.points)[batch.indices]
            x = (p[..., 0]-f.x)*f.tx + (p[..., 2]-f.z)*f.tz
            y = p[..., 1]
            d = (p[..., 0]-f.x)*f.tz - (p[..., 2]-f.z)*f.tx
            for a, b, low, high in f.openings:
                overlap = ((x.max(1) > a+.031) & (x.min(1) < b-.031)
                           & (y.max(1) > low+.031) & (y.min(1) < high-.031)
                           & (d.max(1) > -.001) & (d.min(1) < .15))
                self.assertFalse(overlap.any(), key)

    def test_separation_and_pavement_clearance(self):
        h = self.house
        def footprint(face, a, b):
            return sh.Polygon([face.xz(x, d) for x, d in
                               ((a, .05), (b, .05), (b, -2.4), (a, -2.4))])

        front = sh.union_all([footprint(h.primary, a, b) for a, b, *_ in h.primary.openings])
        groups, _ = ground({'return': h.shape})
        q = np.concatenate([p for _, p in groups])
        polys = sh.polygons(q[:, :, (0, 2)])
        for a, b, sill, _ in h.turn.openings:
            floor = footprint(h.turn, a, b)
            self.assertTrue(h.shape.buffer(.051).covers(floor))
            self.assertGreater(floor.distance(front), .70)
            # Height above each PG01 triangle is affine, so its maximum is
            # attained at a vertex of the clipped triangle.
            touched = sh.intersects(polys, floor)
            pts, ids = sh.get_coordinates(sh.intersection(polys[touched], floor), return_index=True)
            tri = q[touched][ids]
            n = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
            dy = ((pts-tri[:, 0, (0, 2)]) * n[:, (0, 2)]).sum(1)/n[:, 1]
            self.assertGreater(sill-.30 + art.SideDining.PLINTH - max(tri[:, 0, 1]-dy), .02)


if __name__ == '__main__':
    unittest.main()
