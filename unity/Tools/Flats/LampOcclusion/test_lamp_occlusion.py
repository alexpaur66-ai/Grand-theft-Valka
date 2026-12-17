"""Offline checks for the bedside-lamp box shadows (tasks 416–418)."""
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import install  # noqa: E402
import occlusion as occ  # noqa: E402
from occlusion import light  # noqa: E402

ROOM = light.room()


class Boxes(unittest.TestCase):
    def test_bulb_and_shade_clear_of_every_box(self):
        lo, hi = occ.boxes_relative()
        # Bulb oval (.031, .055, .031) and the shade (radius .092, 0.06 m below the bulb).
        reach = np.array((.092, .065, .092))
        for a, b, box in zip(lo, hi, occ.OCCLUDERS):
            gap = np.maximum(a - reach, -b - reach).max()
            self.assertGreater(gap, 0, box[0])

    def test_boxes_match_the_real_furniture(self):
        """Each box's faces are within 2 cm of the furniture's own vertices
        in it (the AABB of the room vertices inside the box grown by 2 cm)."""
        p = ROOM[0]
        for name, c, size in occ.OCCLUDERS:
            c, h = np.array(c), np.array(size) / 2
            inside = np.all(np.abs(p - c) <= h + .02, 1)
            self.assertGreater(inside.sum(), 20, name)
            got_lo, got_hi = p[inside].min(0), p[inside].max(0)
            if name == "right pillow":      # turned 6° in the bed, box keeps the unturned size
                continue
            np.testing.assert_allclose(got_lo, c - h, atol=.021, err_msg=name)
            np.testing.assert_allclose(got_hi, c + h, atol=.021, err_msg=name)

    def test_boxes_stay_on_the_bedroom_side(self):
        for name, c, size in occ.OCCLUDERS:
            self.assertGreater(c[2] - size[2] / 2, light.ZONE_Z + .16, name)   # past the partition
            self.assertLess(c[0] + size[0] / 2, .395, name)                   # left of the hall wall
            self.assertLess(c[2] + size[2] / 2, light.lamp.BACK, name)          # in front of the back wall


class Term(unittest.TestCase):
    def test_never_brighter_than_installed(self):
        p, n, _ = ROOM
        base = light.transfer(p, n)
        new = occ.model(p, n)
        self.assertTrue(np.all(new <= base + 1e-12))
        self.assertTrue(np.all(new >= 0))

    def test_unlit_and_living_room_unchanged(self):
        p, n, _ = ROOM
        base = light.transfer(p, n)
        new = occ.model(p, n)
        np.testing.assert_array_equal(new[base == 0], base[base == 0])
        living = p[:, 2] < light.ZONE_Z
        np.testing.assert_array_equal(new[living], base[living])

    def test_lamp_off_is_bitwise_unchanged(self):
        # The shader only calls BedsideLamp when the switch is on; with it off
        # the bedside weight is zero, so radiance is the same expression.
        t = np.array((.5, .3, .2, .1))
        off = light.radiance(np.array((.8, .7, .6)), t, .4, "night", 0, 0, 0, 1)
        off2 = light.radiance(np.array((.8, .7, .6)), t, .4 * .5, "night", 0, 0, 0, 1)
        np.testing.assert_array_equal(off, off2)

    def test_points_on_a_box_are_not_shadowed_by_it(self):
        _, c, size = occ.OCCLUDERS[3]      # radio top, facing up
        top = np.array([[c[0], c[1] + size[1] / 2, c[2]]])
        self.assertEqual(occ.shadow(top, np.array([[0, 1., 0]]))[0], 1)

    def test_console_top_behind_radio_is_dark(self):
        # Console top just right of the radio, as seen from the bulb behind it.
        q = np.array([[-.66, .654, 8.40]])
        self.assertLess(occ.shadow(q, np.array([[0, 1., 0]]))[0], .05)


class Files(unittest.TestCase):
    def test_hlsl_is_generated(self):
        self.assertEqual((HERE / "occlusion.hlsl").read_text(), occ.hlsl())

    def test_installer_anchors_once_and_refuses_twice(self):
        src = install.BEFORE + "half2 BedsideLamp(float3 p, half3 n)\n{\n" + install.RETURN + "}\n"
        out = install.patched(src, occ.hlsl())
        self.assertEqual(out.count("half BedsideShadow("), 1)
        self.assertEqual(out.count(install.SHADE), 1)
        self.assertLess(out.index("half BedsideShadow("), out.index("half2 BedsideLamp("))
        with self.assertRaises(SystemExit):
            install.patched(out, occ.hlsl())
        with self.assertRaises(SystemExit):
            install.patched(src.replace("\n", "\r\n"), occ.hlsl())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / install.SHADER
            path.parent.mkdir(parents=True)
            path.write_text(src)
            install.main(["--root", tmp])          # dry run writes nothing
            self.assertEqual(path.read_text(), src)

    def test_installer_refuses_the_current_shader(self):
        src = (HERE.parents[3] / install.SHADER).read_text()
        with self.assertRaisesRegex(SystemExit, "uses the baked bedside shadow mask"):
            install.patched(src, occ.hlsl())


if __name__ == "__main__":
    unittest.main()
