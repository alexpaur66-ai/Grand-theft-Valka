"""Offline checks for district reflection packing and station alignment."""

import csv
from pathlib import Path
import re
import tempfile
import unittest

import numpy as np
from PIL import Image

import reflections

HERE = Path(__file__).resolve().parent
RESOURCES = HERE.parents[1] / "Assets/PragueDrive/Resources"


class ReflectionTests(unittest.TestCase):
    def test_stations_match_route_and_shader(self):
        with (RESOURCES / "Smichov/Route.csv").open(encoding="utf-8") as f:
            rows = np.array([[float(row[k]) for k in ("s", "x", "y", "z")] for row in csv.DictReader(f)])
        stations = (40, 168, 361, 760, 1410, 2148, 2506, 3000)
        expected = np.column_stack([np.interp(stations, rows[:, 0], col) for col in rows[:, 1:].T])
        expected[:, 1] += 1.55
        for path, kind in ((HERE / "ReflectionCapture.cs", "Vector3"),
                           (RESOURCES / "Shaders/PragueSurface.shader", "float3")):
            text = path.read_text(encoding="utf-8").split("places", 1)[1].split("};", 1)[0]
            coords = re.findall(kind + r"\(([-0-9.f, ]+)\)", text)
            actual = [[float(value.strip().rstrip("f")) for value in row.split(",")] for row in coords]
            np.testing.assert_allclose(actual, expected, atol=0.001, err_msg=str(path))

    def test_face_orientation_and_probe_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            size, tile = 64, 128
            y, x = (np.mgrid[:size, :size] + 0.5) * (2 / size) - 1
            for probe in range(8):
                for side, (forward, up) in enumerate(reflections.FRAMES):
                    # Probe zero encodes the ray direction as colour. The other
                    # probes are solid swatches to catch swapped cells or rows.
                    if probe == 0:
                        rays = forward + x[..., None] * np.cross(up, forward) - y[..., None] * up
                        rays /= np.linalg.norm(rays, axis=2, keepdims=True)
                        face = Image.fromarray(np.rint(127.5 * (rays + 1)).astype(np.uint8))
                    else:
                        face = Image.new("RGB", (size, size), (probe, 20, 60))
                    face.save(root / f"probe-{probe}-{side}.png")
            atlas = np.array(reflections.pack(root, size, tile))
            for probe in range(1, 8):
                y0, x0 = (3 - probe // 2) * tile, (probe % 2) * tile
                self.assertTrue((atlas[y0:y0 + tile, x0:x0 + tile] == (probe, 20, 60)).all())

            # Exercise the same fold used by ProbeUV, including diagonal rays.
            rng = np.random.default_rng(18)
            rays = np.vstack((np.eye(3), -np.eye(3), rng.normal(size=(2000, 3))))
            q = rays[:, [0, 2]] / np.sum(np.abs(rays), axis=1, keepdims=True)
            down = rays[:, 1] < 0
            q[down] = (1 - np.abs(q[down, ::-1])) * np.where(q[down] >= 0, 1, -1)
            i, j = np.clip(((q * (1, -1) + 1) * (tile / 2)).astype(int), 0, tile - 1).T
            expected = rays / np.linalg.norm(rays, axis=1, keepdims=True)
            np.testing.assert_allclose(atlas[3 * tile + j, i] / 127.5 - 1, expected, atol=0.045)

    def test_linear_light_filtering(self):
        np.testing.assert_array_equal(reflections.encode_srgb(reflections.LINEAR), np.arange(256))
        self.assertEqual(reflections.encode_srgb(np.array([0.5]))[0], 188)

    def test_invalid_faces_leave_atlas_intact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "Reflections.jpg"
            out.write_bytes(b"old")
            Image.new("RGB", (32, 16), "green").save(root / "probe-0-0.png")
            with self.assertRaisesRegex(ValueError, "512"):
                reflections.write_atlas(root, out)
            self.assertEqual(out.read_bytes(), b"old")


if __name__ == "__main__":
    unittest.main()
