#!/usr/bin/env python3
"""Bake the Anděl bedside lamp's visibility from the installed City room mesh."""
import argparse
import os
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import zlib

import numpy as np

HERE = Path(__file__).resolve().parent
if __name__ == "__main__" and "--" in sys.argv:
    sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
from occlusion import bulb_samples, light

lamp = light.lamp
RESOURCE = "Flats/CityBedsideShadow"
FILE = Path(RESOURCE).name + ".png"

# Metres in the flat's local frame relative to the bulb. Keep these values
# and the atlas layout in sync with BedsideVisibility in PragueRoom.hlsl.
LOWER = (-2.08, -1.44, -3.445)
UPPER = (2.47, 1.87, .225)
WIDTH, HEIGHT, SLICES = 112, 80, 64
COLUMNS = 7
ROWS = 3


def _chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def _png(pixels):
    """Write linear RGBA8. Alpha is a visibility value like the other channels."""
    height, width, channels = pixels.shape
    scanlines = np.empty((height, 1 + width * channels), dtype=np.uint8)
    scanlines[:, 0] = 1  # PNG Sub filter
    scanlines[:, 1:1 + channels] = pixels[:, 0]
    scanlines[:, 1 + channels:] = np.diff(pixels, axis=1).reshape(height, -1)
    return (b"\x89PNG\r\n\x1a\n"
            + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + _chunk(b"IDAT", zlib.compress(scanlines.tobytes(), 9))
            + _chunk(b"IEND", b""))


def _trace(tree):
    """Fraction of the frosted bulb visible at each grid vertex."""
    axes = [np.linspace(lo, hi, count) for lo, hi, count in
            zip(LOWER, UPPER, (WIDTH, HEIGHT, SLICES))]
    points = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1).reshape(-1, 3) + lamp.BULB
    # Include one interpolation cell beyond the shader's 3.6 m reach.
    active = np.linalg.norm(points - lamp.BULB, axis=1) < 3.69
    receivers = points[active]
    samples = bulb_samples(24)
    visible = np.zeros(len(receivers), dtype=np.uint8)
    for source in samples:
        delta = receivers - source
        distance = np.linalg.norm(delta, axis=1)
        direction = delta / np.maximum(distance, 1e-9)[:, None]
        origin = tuple(source)
        rays = zip(direction.tolist(), np.maximum(0, distance - .002).tolist())
        visible += np.fromiter(
            (tree.ray_cast(origin, ray, reach)[2] is None for ray, reach in rays),
            dtype=bool, count=len(receivers),
        )
    grid = np.full(len(points), 255, dtype=np.uint8)
    grid[active] = np.rint(visible * (255.0 / len(samples))).astype(np.uint8)
    return grid.reshape(WIDTH, HEIGHT, SLICES).transpose(1, 0, 2)


def _atlas(grid):
    """Adjacent groups share a slice, so interpolation stays inside one tile."""
    pixels = np.empty((ROWS * HEIGHT, COLUMNS * WIDTH, 4), dtype=np.uint8)
    for group in range(COLUMNS * ROWS):
        row, col = divmod(group, COLUMNS)
        pixels[row * HEIGHT:(row + 1) * HEIGHT, col * WIDTH:(col + 1) * WIDTH] = grid[:, :, 3 * group:3 * group + 4]
    return pixels[::-1]  # PNG rows run opposite the texture V axis.


def _worker(source, output):
    from mathutils.bvhtree import BVHTree

    with np.load(source, allow_pickle=False) as mesh:
        positions = lamp.to_local(mesh["positions"])
        triangles = mesh["indices"].reshape(-1, 3)
    # CityLamp itself is a separate draw. Its shade is already accounted for
    # analytically by BedsideLamp and must not occlude the bulb here.
    tree = BVHTree.FromPolygons(positions.tolist(), triangles.tolist(), all_triangles=True)
    Path(output).write_bytes(_png(_atlas(_trace(tree))))


def bake(positions, indices):
    """Trace the same float32 positions and index order written to City.bytes."""
    with TemporaryDirectory(prefix="prague-bedside-shadow-") as work:
        source = Path(work) / "room.npz"
        output = Path(work) / "shadow.png"
        np.savez(source, positions=np.asarray(positions, dtype="<f4"),
                 indices=np.asarray(indices, dtype="<u4"))
        command = [
            os.environ.get("BLENDER", "blender"), "--background", "--factory-startup",
            "--disable-autoexec", "--threads", "1", "--python-exit-code", "1",
            "--python", str(HERE / "bedside_shadow.py"), "--", str(source), str(output),
        ]
        env = dict(os.environ, BLENDER_USER_RESOURCES=work, PYTHONDONTWRITEBYTECODE="1",
                   OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
        try:
            subprocess.run(command, env=env, check=True, text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        except subprocess.CalledProcessError as error:
            raise RuntimeError(f"Blender bedside shadow bake failed\n{error.stdout}") from error
        return output.read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="verify the stored mask against City.bytes")
    mode.add_argument("--write", action="store_true", help="rebake the mask from City.bytes")
    args = parser.parse_args()
    room, = [mesh for mesh in lamp.read_pack(lamp.RES / "City.bytes") if mesh["part"] == "City"]
    if room["texture"] != RESOURCE:
        raise SystemExit(f"City.bytes must bind {RESOURCE} on the main City batch")
    fresh = bake(room["positions"], room["indices"])
    output = lamp.RES / FILE
    if args.write:
        output.write_bytes(fresh)
        print(f"Wrote {output.name} ({len(fresh):,} bytes)")
    elif output.read_bytes() != fresh:
        raise SystemExit(f"Regenerate {output.name}")
    else:
        print(f"{output.name} matches the shipped Anděl room.")


if __name__ == "__main__":
    if "--" in sys.argv:
        _worker(*sys.argv[sys.argv.index("--") + 1:])
    else:
        main()
