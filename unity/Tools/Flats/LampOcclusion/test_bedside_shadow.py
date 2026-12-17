"""Checks for the installed Anděl shadow mask and its shader layout."""
from pathlib import Path
import re
import unittest

import numpy as np
from PIL import Image

import bedside_shadow as shadow

RES = shadow.lamp.RES
ASSETS = RES.parent.parent


class Mask(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with Image.open(RES / shadow.FILE) as image:
            cls.png_info = (image.mode, image.size)
            cls.atlas = np.asarray(image)[::-1].copy()

    def tile(self, group):
        y, x = divmod(group, shadow.COLUMNS)
        return self.atlas[y * shadow.HEIGHT:(y + 1) * shadow.HEIGHT,
                          x * shadow.WIDTH:(x + 1) * shadow.WIDTH]

    def visibility(self, point, normal):
        # CPU reconstruction of the shader's XY filtering and Z blend.
        q = np.asarray(point) + .035 * np.asarray(normal) - shadow.lamp.BULB
        t = np.clip((q - shadow.LOWER) / np.subtract(shadow.UPPER, shadow.LOWER), 0, 1)
        x, y, z = t * (shadow.WIDTH - 1, shadow.HEIGHT - 1, shadow.SLICES - 1)
        z = min(z, shadow.SLICES - 1.0001)
        ix, iy, iz = int(x), int(y), int(z)
        group, channel = divmod(iz, 3)
        patch = self.tile(group)
        u, v, w = x - ix, y - iy, z - iz
        x1, y1 = min(ix + 1, shadow.WIDTH - 1), min(iy + 1, shadow.HEIGHT - 1)
        lo = (1 - u) * patch[iy, ix] + u * patch[iy, x1]
        hi = (1 - u) * patch[y1, ix] + u * patch[y1, x1]
        values = (1 - v) * lo + v * hi
        return ((1 - w) * values[channel] + w * values[channel + 1]) / 255

    def test_tiles_share_exact_boundary_values(self):
        self.assertEqual(self.png_info, ("RGBA", (784, 240)))
        self.assertEqual(1 + 3 * shadow.COLUMNS * shadow.ROWS, shadow.SLICES)
        for group in range(1, shadow.COLUMNS * shadow.ROWS):
            np.testing.assert_array_equal(self.tile(group - 1)[:, :, 3], self.tile(group)[:, :, 0])

    def test_sampling_stays_continuous_across_tile_rows(self):
        for index in (3, 21, 42, 60):
            z = shadow.lamp.BULB[2] + np.linspace(shadow.LOWER[2], shadow.UPPER[2], shadow.SLICES)[index]
            a = self.visibility((-1.12, .7, z - .00001), (0, 1, 0))
            b = self.visibility((-1.12, .7, z + .00001), (0, 1, 0))
            self.assertAlmostEqual(a, b, delta=.001)

    def test_andel_contact_and_lit_faces(self):
        self.assertLess(self.visibility((-.66, .654, 8.40), (0, 1, 0)), .06)
        self.assertGreater(self.visibility((-1.104, 1.0735, 8.462), (0, 1, 0)), .70)
        self.assertGreater(self.visibility((-.9, 1.02, 8.74), (0, 0, -1)), .95)
        self.assertGreater(self.visibility((-1, 0, 7), (0, 1, 0)), .95)
        self.assertLess(self.visibility((-2.69, 0, 7.60), (0, 1, 0)), .06)

    def test_map_binding_excludes_the_fixture_print_and_other_flats(self):
        city, print_mount = shadow.lamp.read_pack(RES / "City.bytes")
        self.assertEqual((city["name"], city["part"], city["texture"]), ("flat", "City", shadow.RESOURCE))
        self.assertNotIn(15, city["colors"][:, 3])
        self.assertEqual((print_mount["part"], print_mount["texture"]), ("print", ""))
        self.assertTrue(np.all(print_mount["colors"][:, 3] == 15))
        for name in ("CityLamp", "Hill", "PrintShop"):
            for batch in shadow.lamp.read_pack(RES / (name + ".bytes")):
                self.assertNotEqual(batch["texture"], shadow.RESOURCE)

    def test_bulb_position_matches_runtime(self):
        city_lamp = (ASSETS / "Flats/CityLamp.cs").read_text()
        xyz = [float(re.search(rf"Bulb{axis} = (-?[\d.]+)f", city_lamp)[1]) for axis in "XYZ"]
        np.testing.assert_allclose(xyz, shadow.lamp.BULB, atol=1e-6)


if __name__ == "__main__":
    unittest.main()
