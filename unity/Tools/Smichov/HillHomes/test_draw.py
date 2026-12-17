"""Checks for the HillHomes drawing code (tasks 242-244)."""
import json
import sys
import unittest
from pathlib import Path

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import draw as D       # noqa: E402
import hillhomes as H  # noqa: E402
from Konvarce.layer import read_pack  # noqa: E402


class Drawing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = H.World()
        cls.layer = json.loads(D.LAYER.read_text(encoding='utf-8'))
        cls.meshes, cls.report = D.report()

    def test_report_is_current_and_deterministic(self):
        text = json.dumps(self.report, indent=1, ensure_ascii=False) + '\n'
        self.assertEqual(D.REPORT.read_text(encoding='utf-8'), text)
        again = D.meshes()
        for a, b in zip(self.meshes, again):
            self.assertTrue(np.array_equal(a['positions'], b['positions']))
            self.assertTrue(np.array_equal(a['colors'], b['colors']))

    def test_existing_batches_and_budget(self):
        self.assertEqual([m['texture'] for m in self.meshes], ['Smichov/FacadeLime', 'Smichov/Ironwork'])
        self.assertLessEqual(self.report['added_triangles'], D.BUDGET)
        self.assertEqual(self.report['konvarce_triangles_after'] - self.report['konvarce_triangles_before'],
                         self.report['added_triangles'])

    def test_letter_slots_face_out_of_each_door(self):
        iron = self.meshes[1]
        tris = iron['indices'].reshape(-1, 3)
        for door in self.layer['doors']:
            slot = next(it for it in door['items'] if it['kind'] == 'mail_slot')
            out = np.array((np.sin(np.radians(slot['yaw'])), 0, np.cos(np.radians(slot['yaw']))))
            dark = [t for t in tris if (iron['colors'][t][:, :3] == (0x1c, 0x1b, 0x19)).all()
                    and np.linalg.norm(iron['positions'][t].mean(0)[[0, 2]] - (door['door_x'], door['door_z'])) < .5]
            self.assertEqual(len(dark), 2, door['id'])
            for t in dark:
                self.assertGreater(iron['normals'][t[0]] @ out, .999)
            corners = iron['positions'][np.unique(np.concatenate(dark))]
            self.assertAlmostEqual(float(corners[:, 1].mean()), slot['y'], places=3)

    def test_letter_slots_are_mounted_on_the_baked_leaves(self):
        packs = read_pack(D.RES/'Smichov/Houses.bytes')
        faces = np.concatenate([m['positions'][m['indices'].reshape(-1, 3)]
                                for m in packs if m['texture'] == 'Smichov/FacadeBays'])
        for door in self.layer['doors']:
            slot = next(it for it in door['items'] if it['kind'] == 'mail_slot')
            f = D.Frame([door['door_x'], door['door_z'], 0, 0, slot['yaw']])
            points = faces[np.linalg.norm(faces[:, 0][:, [0, 2]]-f.o[[0, 2]], axis=1) < 5] - f.o
            depth = points @ f.n
            possible = (np.abs(depth) < .12).all(axis=1)
            depth = depth[possible]
            points = points[possible]
            projected = np.stack((points @ f.t, points[:, :, 1]), axis=-1)
            leaf = sh.intersects_xy(sh.polygons(projected), slot['offset'], slot['y'])
            self.assertTrue(leaf.any(), door['way'])
            mount = float(depth[leaf].mean(axis=1).max())
            self.assertAlmostEqual(mount, H.LEAF_DEPTH, delta=.001)
            plate_face = np.array([slot['x'], 0, slot['z']]) - f.o
            self.assertAlmostEqual(float(plate_face @ f.n)-mount, H.PLATE_PROJECTION+H.SLOT_RELIEF, delta=.002)

    def test_boards_have_a_nosing_over_each_riser(self):
        lime = self.meshes[0]
        for door in self.layer['doors']:
            for it in door['items']:
                if it['kind'] not in ('landing', 'tread'):
                    continue
                f = D.Frame(it['box'])
                p = lime['positions'] - f.o
                b = p @ f.n
                near = np.abs(p @ f.t) <= it['box'][2] + 1e-3
                top = near & (np.abs(lime['positions'][:, 1] - it['top']) < 1e-3)
                self.assertTrue(np.any(np.abs(b[top] - (it['box'][3] + D.NOSING)) < 1e-3), it)

    def test_blocks_reach_below_the_ground(self):
        lime = self.meshes[0]
        for door in self.layer['doors']:
            for it in door['items']:
                if it['kind'] in ('landing', 'tread'):
                    low = H.terrain_low(self.world, it) - D.SINK
                    self.assertTrue(np.any(np.abs(lime['positions'][:, 1] - low) < 1e-3))

    def test_collision_rows_are_the_cheeks(self):
        rows = json.loads(D.COLLISIONS.read_text(encoding='utf-8'))['cheek']
        self.assertEqual(rows, [it['box'] for d in self.layer['doors'] for it in d['items'] if it['kind'] == 'cheek'])
        self.assertTrue(rows)     # street.py refuses an empty group

    def test_walk_rows_hook_matches_layer(self):
        self.assertEqual(D.walk_rows(self.layer), [r for d in self.layer['doors'] for r in d['walk_steps']])


if __name__ == '__main__':
    unittest.main()
