"""Offline tests: python3 -B -m unittest discover -s unity/Tools/Flats/CityLamp"""
from pathlib import Path
import re
import sys
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import checks  # noqa: E402
import lamp  # noqa: E402
import light  # noqa: E402
from layout import CITY, turn_vectors  # noqa: E402


class Lamp(unittest.TestCase):
    def test_geometry_budget_and_winding(self):
        art, m = lamp.encode()
        self.assertLess(len(m.triangles), 1200)
        v, n, i = art["positions"].astype("<f4"), art["normals"], art["indices"].reshape(-1, 3)
        a, b, c = i.T
        facing = (np.cross(v[b] - v[a], v[c] - v[a]) * (n[a] + n[b] + n[c])).sum(1)
        self.assertTrue(np.all(facing > 0), "inverted or degenerate face")
        self.assertEqual(set(art["colors"][:, 3]) - {2, 4, 17}, set())

    def test_fixtures_hang_on_real_walls(self):
        p = np.asarray(lamp.build().vertices)
        sconce, switch = p[p[:, 2] > 7], p[p[:, 2] < 7]
        self.assertLessEqual(sconce[:, 2].max(), lamp.BACK + 1e-6)
        self.assertGreaterEqual(switch[:, 2].min(), lamp.PARTITION - 1e-6)
        self.assertLess(-1.165 - switch[:, 0].max(), .2)    # beside the opening
        self.assertGreater(-1.165 - switch[:, 0].max(), .05)
        _, dist = lamp.borrowed_transfer(p)
        self.assertLess(dist.max(), .1)

    def test_bulb_matches_runtime(self):
        src = (HERE / "Runtime/CityLamp.cs").read_text()
        val = {k: float(v) for k, v in re.findall(r"(\w+) = (-?[\d.]+)f", src)}
        self.assertEqual((val["BulbX"], val["BulbY"], val["BulbZ"]), lamp.BULB)
        self.assertEqual((val["SwitchX"], val["SwitchZ"]), tuple(round(x, 3) for x in lamp.ACTION))
        self.assertEqual(val["Partition"], lamp.PARTITION)
        self.assertEqual(val["Zone"], light.ZONE_Z)
        world = turn_vectors([lamp.BULB], CITY.yaw)[0] + [CITY.door[0], CITY.floor, CITY.door[1]]
        # Printed by check/Program.cs: bulb district (-19.4671, 5.8480, 24.8384)
        self.assertTrue(np.allclose(world, (-19.4671, 5.8480, 24.8384), atol=2e-4))

    def test_shader_constants_match_model(self):
        hlsl = "\n".join(l[1:] for l in (HERE / "hooks.diff").read_text().splitlines() if l.startswith("+"))
        cl, ch = light.COS_LOW, light.COS_HIGH
        self.assertIn(f"smoothstep({cl - .08:.3f}, {cl + .04:.3f}, l.y)".replace("0.", "."), hlsl)
        self.assertIn(f"smoothstep({ch - .08:.2f}, {ch + .04:.2f}, -l.y)".replace("0.", "."), hlsl)
        self.assertIn(f"({light.FABRIC} + {1 - light.FABRIC:.2f} * open) * {light.FALLOFF:.4f}".replace("0.", "."), hlsl)
        self.assertIn(f"smoothstep({light.REACH[1]}, {light.REACH[0]}, r)", hlsl)

    def test_light_stays_in_bedroom(self):
        pts = np.array([[-1.93, 1.0, 5.0], [-1.93, 1.0, 5.2], [-1.93, 1.0, 8.0]])
        nrm = np.tile([0, 0, 1.], (3, 1))
        t = light.transfer(pts, nrm)
        self.assertEqual(t[0], 0)
        self.assertGreater(t[2], .1)

    def test_switch_ownership(self):
        r = checks.run()
        for body in checks.BODY:
            row = r[body]
            self.assertGreater(row["lamp_owns_m2"], .5)
            self.assertEqual(row["music_m2_before_after"][0], row["music_m2_before_after"][1])
            self.assertEqual(row["exit_m2_before_after"][0], row["exit_m2_before_after"][1])
            self.assertLess(row["shoulder_to_switch_m"], .6)


if __name__ == "__main__":
    unittest.main()
