"""Regression checks for AndelFronts (tasks 401–403). NumPy and Shapely; no network, no archives."""
import json
import math
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import front  # noqa: E402
import install  # noqa: E402
import survey  # noqa: E402


class Survey(unittest.TestCase):
    def test_survey_reproduces(self):
        text = json.dumps(survey.survey(), ensure_ascii=False, indent=1) + '\n'
        self.assertEqual(text, (HERE / 'survey.json').read_text(encoding='utf-8'))

    def test_chosen_is_longest_generic_public_front(self):
        data = json.loads((HERE / 'survey.json').read_text(encoding='utf-8'))
        self.assertEqual(data['chosen'], front.KEY)
        row = next(r for r in data['rows'] if r['id'] == front.KEY)
        self.assertEqual(row['owner'], 'generic')
        self.assertGreater(row['facing_length'], 80)
        others = [r['facing_length'] for r in data['rows'] if r['id'] != front.KEY and r['owner'] == 'generic']
        self.assertGreater(row['facing_length'], max(others))

    def test_snapshot_has_no_names_or_contacts(self):
        osm = json.loads((HERE / 'osm-snapshot.json').read_text(encoding='utf-8'))
        for item in osm['points'] + osm['ways']:
            for key in item['tags']:
                self.assertFalse(key.startswith(('name', 'brand', 'operator', 'contact', 'phone', 'website',
                                                 'email', 'opening_hours')), key)


class Front(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record, cls.walls, cls.doors, cls.mesh, cls.lit = front.build()

    def test_summary_reproduces(self):
        text = json.dumps(front.summary(self.record, self.walls, self.doors, self.mesh, self.lit),
                          ensure_ascii=False, indent=1) + '\n'
        self.assertEqual(text, (HERE / 'front.json').read_text(encoding='utf-8'))

    def test_height_matches_measured_top(self):
        heights = json.loads((HERE / 'heights.json').read_text(encoding='utf-8'))
        row = next(r for r in heights['rows'] if r['target_id'] == front.KEY)
        self.assertEqual(float(row['top_m']), front.TOP)
        ys = [v[1] for v in self.mesh.v]
        self.assertAlmostEqual(min(ys), 0.0)
        self.assertLessEqual(max(ys), front.TOP + 0.05)

    def test_nothing_at_body_height_leaves_the_wall_line(self):
        # Doors and collisions stay as they are: below 2.5 m nothing stands more than OUT_LOW outside.
        for wall in self.walls:
            length, _, (tx, tz), (nx, nz) = front.wall_frame(wall)
            ax, az = wall['a']
            for x, y, z in self.mesh.v:
                if y >= 2.5:
                    continue
                u = (x - ax) * tx + (z - az) * tz
                if -0.01 <= u <= length + 0.01 and abs((x - ax) * nx + (z - az) * nz) < 2:
                    self.assertLessEqual((x - ax) * nx + (z - az) * nz, front.OUT_LOW + 1e-6)

    def test_canopy_clears_head_height(self):
        self.assertGreaterEqual(front.CANOPY['low'] - 0.03, 2.5)

    def test_doors_fit_their_walls(self):
        for door in self.doors:
            wall = next(w for w in self.walls if w['edge'] == door['edge'])
            self.assertGreaterEqual(door['u'] - door['width'] / 2, 0.4 - 1e-6)
            self.assertLessEqual(door['u'] + door['width'] / 2, wall['length'] - 0.4 + 1e-6)
            if door['basis'] != 'design':
                self.assertLess(door['projection_gap'], 5.0)

    def test_storeys_and_budget(self):
        self.assertAlmostEqual(front.GROUND_FLOOR + 5 * front.STOREY + front.PARAPET, front.TOP)
        self.assertGreater(front.STOREY, 2.9)
        self.assertLess(self.mesh.triangles(), 18000)

    def test_triangles_not_degenerate(self):
        for faces in self.mesh.f.values():
            for a, b, c in faces:
                pa, pb, pc = self.mesh.v[a], self.mesh.v[b], self.mesh.v[c]
                ux, uy, uz = (pb[i] - pa[i] for i in range(3))
                vx, vy, vz = (pc[i] - pa[i] for i in range(3))
                area = math.dist((0, 0, 0), (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx))
                self.assertGreater(area, 1e-6)

    def test_faces_point_out(self):
        # Every box face points away from its box; shell walls away from the outline; roof up.
        mesh = front.Mesh()
        _, frame, _, _ = front.wall_frame(self.walls[1])
        mesh.box('Stone', frame, 1, 2, 1, 2, -0.5, 0.5)
        centre = [sum(v[k] for v in mesh.v) / len(mesh.v) for k in range(3)]
        for a, b, c in mesh.f['Stone']:
            n = normal(mesh.v[a], mesh.v[b], mesh.v[c])
            mid = [(mesh.v[a][k] + mesh.v[b][k] + mesh.v[c][k]) / 3 - centre[k] for k in range(3)]
            self.assertGreater(sum(n[k] * mid[k] for k in range(3)), 0)
        roof = [t for t in self.mesh.f['Stone'] if all(abs(self.mesh.v[i][1] - front.TOP) < 1e-9 for i in t)]
        self.assertTrue(roof)
        for a, b, c in roof:
            self.assertGreater(normal(self.mesh.v[a], self.mesh.v[b], self.mesh.v[c])[1], 0)


def normal(pa, pb, pc):
    u = [pb[k] - pa[k] for k in range(3)]
    v = [pc[k] - pa[k] for k in range(3)]
    return (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])


class Installer(unittest.TestCase):
    def test_anchor_once_and_idempotent(self):
        text = (HERE.parents[1] / 'Smichov/buildings.py').read_text(encoding='utf-8')
        new = install.apply(text)
        self.assertEqual(new.count(install.REPLACEMENT), 1)
        self.assertEqual(len(new.splitlines()), len(text.splitlines()) + 1)
        with self.assertRaises(SystemExit):
            install.apply(new)
        with self.assertRaises(SystemExit):
            install.apply(text.replace(install.ANCHOR, ''))


if __name__ == '__main__':
    unittest.main()
