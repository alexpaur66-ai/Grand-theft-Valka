"""Offline safeguards for the skyline. No GIS libraries or map archives required."""
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ridge


class RadarTest(unittest.TestCase):
    def test_samples(self):
        profile = ridge.samples()
        self.assertEqual(len(profile), 1376)
        self.assertEqual(sha256(profile).hexdigest(), ridge.PROFILE_SHA)
        self.assertEqual((min(profile)+128, max(profile)+128), (168, 359))
        shader = ridge.SHADER.read_text(encoding="utf-8")
        for i, col in enumerate(ridge.COLUMNS):
            x = (col / 1200 - .403841)*71590
            self.assertIn(f"BankSlope({i}u, {x:.4f}, eye, ray)", shader)

    def test_rejects_replaced_or_truncated_samples(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'N50E014.hgt'
            p.write_bytes(ridge.samples())
            with self.assertRaises(ValueError):
                ridge.extract(p)


class TowerTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path(__file__).with_name('towers.json').read_text(encoding='utf-8'))
        self.sites = self.data['towers']

    def test_source_links_and_extent(self):
        self.assertEqual([len(x['parts']) for x in self.sites], [2, 3, 6, 1, 3])
        for site in self.sites:
            self.assertLessEqual(site['terrain']['p20_y'], site['base_y'])
            self.assertGreaterEqual(site['terrain']['p80_y'], site['base_y'])
            self.assertGreaterEqual(site['terrain']['posts'], 8)
            sources = {x['id']: x for x in site['sources']}
            self.assertEqual(max(x['top_y'] for x in site['parts']), site['top_y'])
            self.assertEqual(min(x['bottom_y'] for x in site['parts']), site['base_y'])
            for part in site['parts']:
                self.assertTrue(part['source_ids'])
                self.assertTrue(set(part['source_ids']) <= sources.keys())
                self.assertGreater(part['top_y'], part['bottom_y'])
                self.assertGreaterEqual(part['bottom_y'], site['base_y'])
                centre, axes = ridge.bounds(part)
                self.assertAlmostEqual(axes[0]*axes[2]+axes[1]*axes[3], 0)
                for u,v in (axes[:2], axes[2:]):
                    norm = math.hypot(u,v)
                    for x,z in part['outline']:
                        proj = (x-centre[0])*u + (z-centre[1])*v
                        self.assertLessEqual(abs(proj), norm*norm+1e-7)

    def test_packed_buildings_match(self):
        source = ridge.SHADER.read_text(encoding='utf-8')
        self.assertEqual(source.count(ridge.skyline()), 1)
        self.assertEqual(ridge.skyline().count('Slab('), 15)
        for site in self.sites:
            x,z = site['centre_xz']
            bearing = math.degrees(math.atan2(x-32, z+2095))
            expected = (61, 63) if site['id']=='grand-hotel-prague-towers' else (96, 103)
            self.assertTrue(expected[0] <= bearing <= expected[1], (site['name'], bearing))


if __name__ == '__main__':
    unittest.main()
