"""Offline checks on the recorded snapshots and the published plan."""
import math
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_kroupova as check
import kroupova_plan


class Geometry(unittest.TestCase):
    def test_clip_winding_and_tangency(self):
        face = ((0, 0), (2, 0), (0, 2))
        for triangle in (face, face[::-1]):
            self.assertEqual(check.clip((-1, 1), (3, 1), triangle), (.25, .5))
            self.assertIsNone(check.clip((-1, 2), (2, 2), triangle))

    def test_shared_edge_is_counted_once(self):
        faces = [((0, 0), (1, 0), (0, 1)), ((1, 0), (1, 1), (0, 1))]
        self.assertEqual(check.spans([(0, 1), (1, 0)], faces), [(0, math.sqrt(2))])
        self.assertEqual(len(check.boundary(faces)), 4)

    def test_closest_points_within_segments(self):
        path = [(0, 0), (4, 0)]
        self.assertEqual(check.separation(path, [((1, 3), (1, 1))]), 1)
        self.assertEqual(check.separation(path, [((1, -2), (1, 1))]), 0)


class PavingPartitions(unittest.TestCase):
    def test_separate_asphalt_keeps_faces_winding_and_sector(self):
        a, b, c, d = (bytes([i]) * 36 for i in range(1, 5))
        data = a + b + c + d

        def matches(first=a+c, second=b+d, *, sector="1 2", texture="Smichov/Footway"):
            batches = iter([("sidewalk 1 2", "Smichov/Mosaic", first),
                            ("hill footway " + sector, texture, second)])
            return check.matches_paving("sidewalk", data, batches)

        self.assertTrue(matches())
        self.assertFalse(matches(second=b))
        self.assertFalse(matches(second=b+b))
        self.assertFalse(matches(second=d+b))
        self.assertFalse(matches(first=c+a))
        self.assertFalse(matches(second=b+d[:-1]+a[0:1]))
        self.assertFalse(matches(sector="1 3"))
        self.assertFalse(matches(texture="Smichov/Asphalt"))
        self.assertFalse(check.matches_paving("asphalt", data, iter([("asphalt 1 2", "", a+c+b+d)])))


class Junction(unittest.TestCase):
    def test_published_surface_and_december_overlay(self):
        old, new, start, lane, _ = check.traces()
        materials, _ = check.ground()
        game = check.measure(list(old.values()), materials, lane)
        osm = check.measure(list(new.values()), materials, lane)
        self.assertAlmostEqual(game.off_asphalt, 0, places=5)
        self.assertAlmostEqual(start + game.to_junction, 2644.123, places=3)
        self.assertAlmostEqual(start + osm.to_junction, 2659.163, places=3)
        self.assertAlmostEqual(osm.length - game.length, 6.513, places=3)
        self.assertAlmostEqual(osm.off_asphalt, 7.207, places=3)
        self.assertAlmostEqual(osm.covered["sidewalk"], 5.213, places=3)
        self.assertAlmostEqual(osm.covered["grass"], 1.993, places=3)
        self.assertAlmostEqual(game.van_gap, 8.751, places=3)
        self.assertAlmostEqual(osm.van_gap, 1.158, places=3)
        (_, leave), (resume, _) = osm.paved
        self.assertAlmostEqual(leave - osm.to_junction, 2.866, places=3)
        self.assertAlmostEqual(resume - osm.to_junction, 10.073, places=3)

    def test_plan_is_current(self):
        saved = (HERE / "Kroupova.svg").read_text(encoding="utf-8")
        ElementTree.fromstring(saved)
        self.assertEqual(saved, kroupova_plan.plan() + "\n")


if __name__ == "__main__":
    unittest.main()
