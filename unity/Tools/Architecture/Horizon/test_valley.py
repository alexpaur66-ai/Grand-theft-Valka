"""Regression checks for the installed Vltava atlas. No live map access needed."""
from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import valley


class Atlas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with Image.open(valley.ATLAS) as image:
            if image.mode != 'RGBA' or image.size != (4096, 512):
                raise ValueError('Expected linear RGBA data, 4096 × 512')
            cls.pixels = np.asarray(image)

    def test_numeric_rows(self):
        # The shader reads neighbouring samples from RG at integer texel
        # centres. Include the last tap at the southern edge.
        rows = np.loadtxt(HERE/'ridge.csv', delimiter=',', dtype=int)
        np.testing.assert_array_equal(self.pixels[:8,:172,0]+128., rows)
        np.testing.assert_array_equal(self.pixels[:8,:171,1]+128., rows[:,1:])
        np.testing.assert_array_equal(self.pixels[:8,171,1]+128., rows[:,-1])

    def test_river_crossings(self):
        profile = valley.read('river-profile.json')['rows']
        self.assertEqual(len(profile), 101)
        self.assertEqual(sum(bool(r['intervening_land_x']) for r in profile), 44)
        for k,r in enumerate(profile):
            banks = self.pixels[8:10, k, :].T*4.5
            channels = r['channel_x'][::-1]
            # Rounding to 4.5 m per bin. Unused intervals have zero width.
            np.testing.assert_allclose(banks[:len(channels)], channels, atol=2.25)
            self.assertTrue(all(left == right for left,right in banks[len(channels):]))
            self.assertTrue(all(left <= right for left,right in banks))
            self.assertAlmostEqual(banks[0,1], r['east_x'], delta=2.25)
        # Verify the channel count around the two approach bearings.
        for z in (-2250, -1600):
            wet = self.pixels[8:10,(1100-z)//50,:]
            self.assertEqual(int((wet[1]>wet[0]).sum()), 3)

    def test_no_colour_outside_silhouettes(self):
        # All rows outside the numeric header are premultiplied.
        strips = self.pixels[10:]
        self.assertTrue((strips[:,:,:3] <= strips[:,:,3:]).all())
        self.assertEqual(int(strips[0].max()), 0)
        for y in range(32,512,120):
            self.assertEqual(int(self.pixels[y,:,3].max()),0)
            self.assertTrue((self.pixels[y+119,:,3] == 255).all())
            self.assertTrue(np.any(self.pixels[y:y+120,:,2] > 0))

    def test_projected_church(self):
        # The church lives in a separate range in the first layer, outside
        # the regular Z mask. Two spires at the top must remain distinct.
        eye_x, _, eye_z = valley.EYE
        scene = valley.read('vysehrad.json')['basilica']
        spires = [m for m in scene['masses'] if 'spire' in m['label']]
        self.assertEqual(len(spires), 2)
        centres = []
        for m in spires:
            x,z = m['centre_xz']
            u = (-674-eye_z-(z-eye_z)*(982-eye_x)/(x-eye_x))/1.5
            v = (128-m['top_y'])*.8
            col = round(u-.5)
            self.assertTrue(34 < col < 222)
            tip = np.where(self.pixels[32:152,col,3]>16)[0][0]
            self.assertAlmostEqual(tip, v, delta=2)
            centres.append(col)
        a,b = sorted(centres)
        self.assertGreater(b-a,5)
        self.assertEqual(int(self.pixels[64,(a+b)//2,3]),0)
        self.assertGreater((1180-850)*.8-.5, 255)

    def test_inputs(self):
        source = valley.read('lowrise.json')
        self.assertEqual([len(s) for s in source['sections']], [358,442,487,426])
        self.assertEqual(sum(b[6] is None for s in source['sections'] for b in s), 235)
        for x,section in zip(valley.X,source['sections'], strict=True):
            for record in section:
                self.assertLessEqual(abs(record[0]-x), 70.1)
                self.assertGreaterEqual(len(record[-1]), 6)
                self.assertEqual(len(record[-1]) % 2, 0)
                self.assertTrue(record[6] is None or 0 < record[6] <= 50)
        self.assertEqual(source['map_timestamp'], valley.read('vysehrad.json')['map_timestamp'])
        self.assertEqual(source['map_timestamp'], valley.read('river-profile.json')['replication_timestamp'])


if __name__ == '__main__':
    unittest.main()
