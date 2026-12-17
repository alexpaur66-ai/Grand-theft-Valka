"""Offline tests for the Plachty corner (tasks 458–460)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import corner  # noqa: E402
import corner_site  # noqa: E402
import checks  # noqa: E402
import install  # noqa: E402
from shapely.geometry import Polygon  # noqa: E402


class Corner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = corner.build()

    def test_site_and_id(self):
        self.assertEqual(corner_site.GAME_ID, str(2 ** 45 + 49353987))
        ring = corner_site.outline()
        self.assertTrue(Polygon(ring).exterior.is_ccw)
        self.assertGreater(Polygon(ring).area, 300)

    def test_snapshot_has_no_contributor_fields(self):
        text = (HERE / 'osm-snapshot.json').read_text(encoding='utf-8')
        for key in ('"user"', '"uid"', '"changeset"', '"version"', 'phone', 'email', 'website'):
            self.assertNotIn(key, text)

    def test_corner_json_current(self):
        expected = json.dumps(corner.summary(self.model), ensure_ascii=False, indent=1) + '\n'
        self.assertEqual((HERE / 'corner.json').read_text(encoding='utf-8'), expected)

    def test_measured_heights_used(self):
        self.assertEqual(corner.EAVE, 16.9)
        self.assertEqual(corner.TOP, 20.4)
        ys = [float(m['positions'][:, 1].max()) for m in self.model['meshes']]
        self.assertAlmostEqual(max(ys), corner.TOP, places=3)

    def test_streets_found(self):
        kinds = sorted(w['kind'] for w in self.model['walls'])
        self.assertEqual(kinds.count('shops'), 1)
        self.assertEqual(kinds.count('house'), 1)

    def test_street_walls_continuous(self):
        for w in self.model['walls']:
            if w['kind'] != 'back':
                share, empty = checks.coverage(self.model, w, cell=.05)
                self.assertEqual(empty, 0, w['kind'])

    def test_winding(self):
        reversed_, roof_down, _ = checks.winding(self.model, self.model['ring'])
        self.assertEqual((reversed_, roof_down), (0, 0))

    def test_low_projection_keeps_contacts(self):
        self.assertLessEqual(checks.projection_low(self.model, self.model['ring']), corner.PROJECT_LOW)

    def test_doors_fit_player(self):
        doors = [d for w in self.model['walls'] for d in w['doors']]
        self.assertEqual(len(doors), 2)
        self.assertTrue(all(d['width'] > 2 * checks.PLAYER for d in doors))

    def test_no_lettered_sign_tiles(self):
        tiles = (corner.SHOP_TILE, corner.DOOR_TILE, corner.WINDOW_TILE, corner.HOUSE_DOOR_TILE)
        self.assertNotIn('sign', [t[0] for t in tiles])

    def test_budget(self):
        self.assertLess(corner.summary(self.model)['triangles_total'], 6000)


class Installer(unittest.TestCase):
    def fake_root(self, crlf=False):
        root = Path(tempfile.mkdtemp())
        nl = '\r\n' if crlf else '\n'
        files = {
            'unity/Assets/PragueDrive/Packs/MeshPack.cs': '"Architecture/Andel", "Architecture/Distance", "Smichov/Street",' + nl,
            'unity/Assets/PragueDrive/Runtime/PragueGame.cs':
                'case 5:' + nl + '                            art.Load("Architecture/Distance", transform);' + nl,
            install.SITES: '[' + nl + '{"id":"1","outline":[]},' + nl + '{"id":"%s","outline":[]},' % install.ID + nl
                           + '{"id":"2","outline":[]}' + nl + ']' + nl,
        }
        for rel, text in files.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_bytes(text.encode())
        return root

    def test_plan_applies_once(self):
        root = self.fake_root()
        changes = dict(install.plan(root))
        self.assertIn('"Architecture/PlachtyCorner"', changes['unity/Assets/PragueDrive/Packs/MeshPack.cs'])
        self.assertEqual(changes[install.SITES].count('"id"'), 2)
        json.loads(changes[install.SITES])
        for rel, text in changes.items():
            (root / rel).write_text(text)
        with self.assertRaises(SystemExit):
            install.plan(root)

    def test_refuses_crlf(self):
        with self.assertRaises(SystemExit):
            install.plan(self.fake_root(crlf=True))


if __name__ == '__main__':
    unittest.main()
