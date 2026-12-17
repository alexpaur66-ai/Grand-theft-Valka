"""Regression checks of the baked Smíchov kerb openings."""
import json
from pathlib import Path
import sys
import unittest

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from geometry import RES
from HillGarage.ground import Ground, box_corners
from KerbRamps.integration import CAP, CURB, Openings
from Konvarce.layer import read_pack
from surfaces import make_layers
from tactile import SETBACK, platforms, strip


class ProductionKerbs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        specs = json.loads((HERE/'ramps.json').read_text(encoding='utf-8'))
        cls.sites = [r for way in specs['sites'] if way['chosen'] for r in way['ramps'] if r['usable']]
        cls.ground = Ground(RES/'Ground.bytes')
        cls.road = make_layers()['road']
        cls.openings = Openings(cls.road)
        packs = read_pack(RES/'Street.bytes')
        cls.cap, = [mesh for mesh in packs if mesh['name'] == 'Granite ramp caps']

    def test_four_openings_keep_the_paved_approach(self):
        self.assertEqual({r['node'] for r in self.sites}, {5204179842, 13089007926, 10348380304, 8914931307})
        for r in self.sites:
            with self.subTest(node=r['node']):
                origin = np.array([r['x'], r['z']])
                inward, along = np.array(r['normal']), np.array(r['tangent'])
                d = np.arange(-.15, r['depth_m']+.20, .005)
                for lateral in (-.8, 0., .8):
                    coords = origin + lateral*along + d[:, None]*inward
                    samples = [self.ground.sample(*q) for q in coords]
                    heights = np.array([y for y, _ in samples])
                    self.assertEqual(samples[0][1], 'asphalt')
                    self.assertEqual(samples[np.argmax(d>.30)][1], 'sidewalk')
                    seam = (d>.0) & (d<.15)
                    before = heights[d<-.06].mean()
                    self.assertLess(abs(heights[seam]-before).max(), r['lip_m']+.005)
                    # The full 28 mm transition, including the snap overlap,
                    # must remain below the GT's 58 mm rigid lip.
                    neck = (d>=-.07)&(d<=.20)
                    self.assertLess(np.abs(np.diff(heights[neck])).max(), .031)
                    rise = heights[(d>=.23)&(d<r['depth_m']-.03)]
                    self.assertGreater(rise[-1]-rise[0], .045)
                    self.assertLessEqual(np.diff(rise).max()/.005, 1/12+.00015)
                path = sh.LineString([origin, origin+inward*r['depth_m']]).buffer(.25)
                for row in self.ground.near_obstacles(*origin, r['depth_m']):
                    self.assertFalse(path.intersects(sh.Polygon(box_corners(*row))))

    def test_visible_granite_meets_the_wheel_mesh(self):
        # The fascia is vertical. Only the upward cap can share the top of a
        # sidewalk triangle; the back seam is level or has the original 8 mm lip.
        cap = self.cap
        face = cap['indices'].reshape(-1, 3)
        upward = cap['normals'][face[:, 0], 1] > .2
        points = cap['positions'][face[upward]].reshape(-1, 3)
        self.assertGreater(len(points), 100)
        self.assertTrue(np.isfinite(points).all())
        contact = {}
        walk = self.ground.t[self.ground.kind == 2]
        xz = walk[:, :, [0, 2]]
        hit = sh.intersects(sh.polygons(xz), self.openings.footprint.buffer(.001))
        for x, y, z in walk[hit].reshape(-1, 3):
            contact.setdefault((x, z), []).append(y)
        delta = np.array([y-min(contact[x, z], key=lambda ground: abs(y-ground)) for x, y, z in points])
        self.assertGreaterEqual(delta.min(), -.00010)
        self.assertLessEqual(delta.max(), CAP-CURB+.00010)
        self.assertGreater(np.count_nonzero(np.abs(delta) <= .00010), 40)

    def test_fascia_faces_the_street(self):
        cap = self.cap
        face = cap['indices'].reshape(-1, 3)
        normal = cap['normals'][face[:, 0]]
        vertical = np.abs(normal[:, 1]) < 1e-6
        self.assertGreater(np.count_nonzero(vertical), 30)
        xyz = cap['positions'][face[vertical]]
        xz = xyz[:, :, [0, 2]]
        # Each side strip is two vertical triangles. Cover the complete arc
        # removed from the old kerb even where pavement rounding pulled back.
        extent = np.linalg.norm(np.roll(xz, -1, axis=1)-xz, axis=2).max(axis=1).sum()/2
        removed = sum(np.linalg.norm(np.subtract(edge[2:], edge[:2]))*(hi-lo)
                      for edge, trims in self.openings.trim.items() for lo, hi in trims)
        self.assertAlmostEqual(float(extent), removed, delta=.0001)
        centre = xyz.mean(axis=1)
        street = sh.points(centre[:, [0, 2]] + .01*normal[vertical][:, [0, 2]])
        self.assertTrue(sh.contains_xy(self.road, *sh.get_coordinates(street).T).all())

    def test_existing_tram_tactile_strips_remain_clear(self):
        sites = platforms()
        for ref, setback in SETBACK.items():
            band, *_ = strip(sites[ref], setback)
            self.assertGreater(band.distance(self.openings.footprint), .5)


if __name__ == '__main__':
    unittest.main()
