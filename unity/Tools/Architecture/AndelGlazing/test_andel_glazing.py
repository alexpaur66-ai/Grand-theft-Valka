"""Offline checks for the bookshop display window. No scipy or Unity needed."""

import json
import subprocess
import sys
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
sys.path[:0] = [str(TOOLS / 'Smichov'), str(TOOLS / 'Architecture'), str(HERE)]
import buildings as art  # noqa: E402
import bookwindow  # noqa: E402
import install  # noqa: E402

RECESS = -.28


def build():
    batches = defaultdict(art.Batch)
    face = art.Wall((-87.397, -86.327), (-90.469, -66.795), batches)
    w = bookwindow.BookWindow(face, art)
    counts = w.build(17.645, 19.527, 2.18, 4.32, RECESS)
    return face, batches, counts


def local(face, pts):
    rel = pts[:, [0, 2]] - (face.x, face.z)
    return rel @ (face.tx, face.tz), rel @ (face.tz, -face.tx)


class Geometry(unittest.TestCase):
    def setUp(self):
        self.face, self.batches, self.counts = build()

    def test_only_batches_the_zone_already_draws(self):
        self.assertEqual(set(k for k, b in self.batches.items() if b.indices),
                         {'FacadeLime', 'ShopGlass', 'Showcase'})

    def test_stays_behind_the_wall_and_inside_the_opening(self):
        pts = np.concatenate([np.asarray(b.points) for b in self.batches.values() if b.points])
        u, d = local(self.face, pts)
        self.assertGreaterEqual(d.min(), RECESS-bookwindow.ROOM-1e-9)
        self.assertLessEqual(d.max(), RECESS+.0041)   # only the gilt strokes, 4 mm in front of the glass
        self.assertGreaterEqual(u.min(), 17.645-1e-9)
        self.assertLessEqual(u.max(), 19.527+1e-9)
        self.assertGreaterEqual(pts[:, 1].min(), 2.18-1e-9)
        self.assertLessEqual(pts[:, 1].max(), 4.32+1e-9)

    def test_room_shell_faces_inward_and_glass_faces_the_street(self):
        out = np.array([self.face.tz, 0, -self.face.tx])
        g = self.batches['ShopGlass']
        P = np.asarray(g.points)
        for a, b, c in g.indices:
            n = np.cross(P[b]-P[a], P[c]-P[a])
            self.assertGreater(n @ out, 0)
        # The first 16×6 Showcase quads are the back lining: they face the street.
        s = self.batches['Showcase']
        P = np.asarray(s.points)
        for a, b, c in s.indices[:16*6*2]:
            n = np.cross(P[b]-P[a], P[c]-P[a])
            self.assertGreater(n @ out, 0)

    def test_deterministic_and_matches_results(self):
        _, _, again = build()
        self.assertEqual(self.counts, again)
        res = json.loads((HERE / 'results.json').read_text(encoding='utf-8'))
        for key in ('spines', 'table_books', 'lettering_strokes'):
            self.assertEqual(res['window'][key], self.counts[key])
        tris = {k: len(b.indices) for k, b in self.batches.items() if b.indices}
        self.assertEqual(res['window']['triangles'], tris)
        self.assertEqual(res['window']['vertices_inside_footprint'], res['window']['vertices'])

    def test_lettering_reads_left_to_right_from_the_street(self):
        # The first glyph (K) must sit at the higher U, the viewer's left.
        lime = self.batches['FacadeLime']
        P = np.asarray(lime.points)
        u, _ = local(self.face, P)
        first = u[:4*6].mean()     # 6 strokes of K
        last = u[-4*5:].mean()     # 5 strokes of Y
        self.assertGreater(first, last)


class Target(unittest.TestCase):
    def test_target_is_the_window_next_to_the_mapped_bookshop(self):
        t = bookwindow.TARGET
        front = json.loads((HERE.parent / 'AndelFronts' / 'front.json').read_text(encoding='utf-8'))
        [door] = [d for d in front['approximate']['doors'] if d.get('node') == t['evidence']['osm_node']]
        self.assertEqual(door['use'], 'shop=books')
        self.assertEqual(door['edge'], t['module']['edge'])
        self.assertAlmostEqual(door['u'], t['module']['neighbour_door_u'])
        self.assertTrue(bookwindow.is_target(15, 17.4, 19.77210681743349))
        self.assertFalse(bookwindow.is_target(15, 14.92, 17.4))
        self.assertFalse(bookwindow.is_target(11, 17.4, 19.772))


class Installer(unittest.TestCase):
    SRC = TOOLS / 'Architecture' / 'AndelFronts' / 'streetfront.py'

    def scratch(self, text=None):
        root = Path(tempfile.mkdtemp())
        p = root / install.TARGET
        p.parent.mkdir(parents=True)
        p.write_bytes((text if text is not None else self.SRC.read_text(encoding='utf-8')).encode())
        return root, p

    def run_install(self, root, *extra):
        return subprocess.run([sys.executable, '-I', str(HERE / 'install.py'), '--root', str(root), *extra],
                              capture_output=True, text=True)

    def test_dry_run_writes_nothing(self):
        root, p = self.scratch()
        before = p.read_bytes()
        r = self.run_install(root)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(p.read_bytes(), before)

    def test_applies_once_and_refuses_a_second_run(self):
        root, p = self.scratch()
        self.assertEqual(self.run_install(root, '--apply').returncode, 0)
        text = p.read_text(encoding='utf-8')
        self.assertEqual(text.count(install.MARK), 1)
        self.assertEqual(text.count('glazing.claim('), 1)
        r = self.run_install(root, '--apply')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('Already installed', r.stdout + r.stderr)

    def test_refuses_crlf_and_missing_anchor(self):
        src = self.SRC.read_text(encoding='utf-8')
        root, _ = self.scratch(src.replace('\n', '\r\n'))
        self.assertNotEqual(self.run_install(root).returncode, 0)
        root, _ = self.scratch(src.replace('from . import front\n', ''))
        self.assertNotEqual(self.run_install(root).returncode, 0)


if __name__ == '__main__':
    unittest.main()
