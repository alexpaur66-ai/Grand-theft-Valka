"""Photometric guard for the installed straight-alpha bakery blend."""
from pathlib import Path
import unittest

import numpy as np


class BakeryBlend(unittest.TestCase):
    def test_display_response_precedes_unpremultiplication(self):
        path = Path(__file__).resolve().parents[3] / "Assets/PragueDrive/Resources/Shaders/PragueSurface.shader"
        shader = path.read_text(encoding="utf-8")
        method = shader.split("half4 BakeryGlass(", 1)[1].split("\n            }", 1)[0]
        self.assertIn("half3 street = Atmosphere(env *", method)
        self.assertIn("alpha += weight * max(gleam.r, max(gleam.g, gleam.b))", method)
        self.assertIn("return half4((mirror * street + weight * gleam) / alpha, alpha)", method)
        self.assertIn("return BakeryGlass(env, direct, n, v, sun.direction, fog);", shader)

    def test_glint_can_add_light_even_when_sky_is_bright(self):
        # A neutral reflection simplifies PragueSurface.Expose to one channel.
        # Sweep the brightest possible channel of the coloured glint. Other
        # channels always receive less energy at the same alpha.
        edge = np.linspace(0, 1, 181)[:, None, None]
        sky = np.array([0, .01, .1, .5, 1, 5, 50])[None, :, None]
        gleam = np.linspace(0, 1, 25)[None, None, :]
        street = np.clip(sky * (1.41 * sky + .046) / (sky * (1.33 * sky + .49) + .080)
                         + .0032 * (1 - np.clip(sky, 0, 1)), 0, 1)
        front = .04 + .96 * edge ** 5
        mirror = 1.88 * front / (1 + front)
        base = mirror + (.025 + .008 * edge) * (1 - mirror)
        highlight = np.minimum(.0966, 1 - base) * gleam
        opacity = base + highlight
        src = (mirror * street + highlight) / opacity
        self.assertTrue(np.all((0 < opacity) & (opacity <= 1)))
        self.assertTrue(np.all((0 <= src) & (src <= 1)))
        self.assertTrue(np.all(np.diff(base, axis=0) >= -1e-14))
        self.assertLess(base[0, 0, 0], .10)
        self.assertGreater(base[-1, 0, 0], .93)
        blended = src * opacity
        np.testing.assert_allclose(blended[0, :, -1] - blended[0, :, 0], .0966, atol=1e-12)
        self.assertGreater(blended[0, -1, -1], base[0, 0, 0])
        # A white room behind the glass cannot overrun the display.
        self.assertLessEqual((blended + 1 - opacity).max(), 1)


if __name__ == "__main__":
    unittest.main()
