"""Reproject 48 Prague Drive cubemap faces into a mipmapped district atlas.

The input is eight sets of 512 px sRGB PNG files. See Reflections.md for
capture instructions and the coordinate conventions shared with the shader.
"""

import argparse
from pathlib import Path
import tempfile

import numpy as np
from PIL import Image

FACE_SIZE = 512
TILE_SIZE = 1024
# Interpolate radiance in linear light to preserve bright rails and fine
# highlights next to dark masonry. The generated JPEG is still sRGB.
_srgb = np.arange(256, dtype=np.float32) / 255
LINEAR = np.where(_srgb <= 0.04045, _srgb / 12.92, ((_srgb + 0.055) / 1.055) ** 2.4)
# World +X is east, +Z is north and +Y is up. Columns give forward and up.
FRAMES = (
    ((0, 0, 1), (0, 1, 0)),
    ((1, 0, 0), (0, 1, 0)),
    ((0, 0, -1), (0, 1, 0)),
    ((-1, 0, 0), (0, 1, 0)),
    ((0, 1, 0), (0, 0, -1)),
    ((0, -1, 0), (0, 0, 1)),
)


def projection(face_size, tile_size):
    """Build one bilinear remap, reusable for every probe."""
    y, x = np.mgrid[:tile_size, :tile_size].astype(np.float32) + 0.5
    x, z = 2 * x / tile_size - 1, 1 - 2 * y / tile_size
    y = 1 - np.abs(x) - np.abs(z)
    fold = np.maximum(-y, 0)
    rays = np.stack((x - np.sign(x) * fold, y, z - np.sign(z) * fold), axis=-1)
    extent = np.max(np.abs(rays), axis=-1)
    result = []
    for forward, up in FRAMES:
        right = np.cross(up, forward)
        mask = np.einsum("ijk,k->ij", rays, forward) == extent
        local = rays[mask] / extent[mask, None]
        u = ((0.5 + 0.5 * (local @ right)) * face_size - 0.5).clip(0, face_size - 1)
        v = ((0.5 - 0.5 * (local @ up)) * face_size - 0.5).clip(0, face_size - 1)
        i = np.minimum(u.astype(np.int32), face_size - 2)
        j = np.minimum(v.astype(np.int32), face_size - 2)
        result.append((mask, i, j, (u - i)[:, None], (v - j)[:, None]))
    return result


def read_face(path, size):
    with Image.open(path) as face:
        if face.format != "PNG" or face.size != (size, size):
            raise ValueError(f"Expected a {size} × {size} PNG at {path}")
        rgb = np.asarray(face.convert("RGB"))
        if not rgb.any() or np.all(rgb == (255, 0, 255)):
            raise ValueError(f"Empty or failed render at {path}")
        return LINEAR[rgb]


def encode_srgb(light):
    srgb = np.where(light <= 0.0031308, 12.92 * light, 1.055 * light ** (1 / 2.4) - 0.055)
    return np.rint(255 * srgb.clip(0, 1)).astype(np.uint8)


def pack(directory, face_size=FACE_SIZE, tile_size=TILE_SIZE):
    atlas = Image.new("RGB", (tile_size * 2, tile_size * 4))
    mapping = projection(face_size, tile_size)
    for probe in range(8):
        tile = np.zeros((tile_size, tile_size, 3), dtype=np.uint8)
        for side, (mask, i, j, du, dv) in enumerate(mapping):
            face = read_face(directory / f"probe-{probe}-{side}.png", face_size)
            above = (1 - du) * face[j, i] + du * face[j, i + 1]
            below = (1 - du) * face[j + 1, i] + du * face[j + 1, i + 1]
            tile[mask] = encode_srgb((1 - dv) * above + dv * below)
        # PIL row zero is the top. In Unity UV space, probe zero is bottom left.
        atlas.paste(Image.fromarray(tile), ((probe % 2) * tile_size, (3 - probe // 2) * tile_size))
    return atlas


def write_atlas(directory, output):
    if output.suffix.lower() != ".jpg":
        raise ValueError("Output must be a .jpg file")
    atlas = pack(directory)
    with tempfile.TemporaryDirectory(prefix=".pd-capture-", dir=output.parent) as folder:
        temp = Path(folder) / output.name
        atlas.save(temp, quality=95, subsampling=0, optimize=True)
        temp.replace(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("faces", type=Path, help="Directory containing probe-0-0.png through probe-7-5.png")
    parser.add_argument("output", type=Path, help="Destination Reflections.jpg, replaced after successful packing")
    args = parser.parse_args()
    write_atlas(args.faces, args.output)
    print(f"Wrote {args.output} ({TILE_SIZE * 2} × {TILE_SIZE * 4})")


if __name__ == "__main__":
    main()
