"""Bake four linear light-transfer channels for apartment meshes."""

import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np


AO_RADIUS = 0.6
RAY_BIAS = 0.002
WINDOW_PLANE = -0.02
GOLDEN_ANGLE = math.pi * (3 - math.sqrt(5))


def _vectors(values, width, name):
    values = np.asarray(values, dtype=np.float32)
    if values.shape == (0,):
        values = values.reshape(0, width)
    if values.ndim != 2 or values.shape[1] != width or not np.isfinite(values).all():
        raise ValueError(f"{name} must have {width} finite components per row")
    return values


def bake(positions, normals, triangles, occluders, windows, ceiling, task, *, quick=False):
    """Return one uint8 RGBA light-transfer value per vertex, in input order.

    Divide the bytes by 255 to recover the linear weights. R is local ambient
    visibility with a 0.6 m reach. G integrates diffuse daylight through window
    apertures on the z=0 facade facing +Z. B and A sum diffuse transfer from
    ceiling and task lights, with respective falloff distances of 1.5 and 0.85 m.
    Each channel saturates at 1. Apply light intensity and colour separately.

    Positions, source locations and window sizes are in metres. Windows have
    (center X, sill Y, top Y, width) rows. Ceiling lights and task lights have
    XYZ rows. Supply outward vertex normals and an occluder mask with one entry
    per triangle. Exclude glass and source fixtures from the occluder mask.
    Quick mode reduces the sampling density while keeping the channel scale.
    Set BLENDER to the executable path if Blender is outside PATH.
    """
    positions = _vectors(positions, 3, "positions")
    normals = _vectors(normals, 3, "normals")
    if positions.shape != normals.shape or np.any(np.linalg.norm(normals, axis=1) < 1e-8):
        raise ValueError("Provide one nonzero normal per position")

    triangles = np.asarray(triangles)
    if triangles.shape == (0,):
        triangles = np.empty((0, 3), dtype=np.int32)
    if (triangles.ndim != 2 or triangles.shape[1] != 3 or triangles.dtype.kind not in "iu"
            or (triangles.size and (triangles.min() < 0 or triangles.max() >= len(positions)))):
        raise ValueError("triangles must contain three valid vertex indices per row")
    occluders = np.asarray(occluders, dtype=bool)
    if occluders.shape != (len(triangles),):
        raise ValueError("Provide one occluder flag per triangle")

    windows = _vectors(windows, 4, "windows")
    if np.any((windows[:, 2] <= windows[:, 1]) | (windows[:, 3] <= 0)):
        raise ValueError("Each window must have a positive width and height")
    ceiling = _vectors(ceiling, 3, "ceiling lights")
    task = _vectors(task, 3, "task lights")
    if not len(positions):
        return np.empty((0, 4), dtype=np.uint8)

    with tempfile.TemporaryDirectory(prefix="prague-flat-light-") as directory:
        folder = Path(directory)
        input_path = folder / "scene.npz"
        output_path = folder / "transfer.npy"
        np.savez(input_path, positions=positions, normals=normals,
                 triangles=triangles[occluders], windows=windows, ceiling=ceiling, task=task)
        command = [
            os.environ.get("BLENDER", "blender"),
            "--background", "--factory-startup", "--disable-autoexec",
            "--python-exit-code", "1", "--python", str(Path(__file__).resolve()),
            "--", str(input_path), str(output_path), "quick" if quick else "full",
        ]
        environment = dict(os.environ, BLENDER_USER_RESOURCES=directory, PYTHONDONTWRITEBYTECODE="1")
        try:
            subprocess.run(command, env=environment, check=True, text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        except FileNotFoundError as error:
            raise RuntimeError(f"Could not run Blender executable {command[0]!r}") from error
        except subprocess.CalledProcessError as error:
            raise RuntimeError(f"Blender light bake failed\n{error.stdout}") from error
        return np.load(output_path, allow_pickle=False)


def _ambient(tree, origins, normals, count):
    if tree is None:
        return np.ones(len(origins), dtype=np.float32)
    # Construct an orthonormal frame using the sign of Z to stay stable at both poles.
    x, y, z = normals.T
    sign = np.where(z >= 0, np.float32(1), np.float32(-1))
    inverse = -1 / (sign + z)
    xy = x * y * inverse
    tangent = np.column_stack((1 + sign * x * x * inverse, sign * xy, -sign * x))
    bitangent = np.column_stack((xy, sign + y * y * inverse, -y))

    cast = tree.ray_cast
    ray_origins = origins.tolist()
    blocked = np.zeros(len(origins), dtype=np.float32)
    for i in range(count):
        radius_squared = (i + 0.5) / count
        radius = math.sqrt(radius_squared)
        angle = GOLDEN_ANGLE * i
        directions = (tangent * (radius * math.cos(angle)) +
                      bitangent * (radius * math.sin(angle)) +
                      normals * math.sqrt(1 - radius_squared))
        distances = np.fromiter(
            (cast(origin, direction, AO_RADIUS)[3] for origin, direction in
             zip(ray_origins, directions.tolist())),
            dtype=np.float32, count=len(ray_origins),
        )
        distance = np.nan_to_num(distances / AO_RADIUS, nan=1.0)
        # Occlusion fades smoothly to zero so the radius leaves no edge in the bake.
        blocked += (1 - distance) ** 2 * (1 + 2 * distance)
    return 1 - blocked / count


def _window_samples(window, quick):
    center, sill, top, width = window
    height = top - sill
    spacing = 0.52 if quick else 0.21
    max_steps = 6 if quick else 14
    across = min(max_steps, max(2, math.ceil(width / spacing)))
    up = min(max_steps, max(2, math.ceil(height / spacing)))
    columns, rows = np.meshgrid(np.arange(across), np.arange(up))
    # Offset adjacent rows and columns within their strata to smooth grazing shadows.
    x = center + width * ((columns + 0.5 + 0.35 * np.sin(rows * GOLDEN_ANGLE)) / across - 0.5)
    y = sill + height * (rows + 0.5 + 0.35 * np.sin(columns * GOLDEN_ANGLE)) / up
    samples = np.column_stack((x.ravel(), y.ravel(), np.full(x.size, WINDOW_PLANE)))
    return samples.astype(np.float32), (width * height) / (math.pi * x.size)


def _lamp_offsets(quick, ceiling):
    count = 4 if quick else 24
    fraction = (np.arange(count) + 0.5) / count
    angles = GOLDEN_ANGLE * np.arange(count)
    if ceiling:
        radius = 0.19 * np.sqrt(fraction)
        y = np.zeros(count)
    else:
        y = 0.12 * (1 - 2 * fraction)
        radius = np.sqrt(0.12 ** 2 - y ** 2)
    return np.column_stack((radius * np.cos(angles), y, radius * np.sin(angles))).astype(np.float32)


def _direct(tree, positions, origins, normals, sources, quick, kind):
    result = np.zeros(len(positions), dtype=np.float32)
    if not len(sources):
        return result

    window = kind == "window"
    if not window:
        ceiling = kind == "ceiling"
        offsets = _lamp_offsets(quick, ceiling)
        falloff = (1.5 if ceiling else 0.85) ** 2
    cast = tree.ray_cast if tree is not None else None
    for source in sources:
        if window:
            samples, weight = _window_samples(source, quick)
        else:
            samples = source + offsets
            weight = 1 / len(offsets)
        for sample in samples:
            delta = sample - positions
            distance_squared = np.einsum("ni,ni->n", delta, delta)
            distance = np.sqrt(np.maximum(distance_squared, 1e-12))
            facing = np.maximum(0, np.einsum("ni,ni->n", normals, delta)) / distance
            if window:
                emitter_facing = np.maximum(0, -delta[:, 2]) / distance
                transfer = facing * emitter_facing * weight / np.maximum(distance_squared, 0.16 ** 2)
            else:
                transfer = facing * weight * falloff / (falloff + distance_squared)

            if cast is not None:
                # Trace from the offset origin to the actual emitter sample.
                active = np.flatnonzero((transfer > 0) & (result < 1))
                ray_origins = origins[active]
                directions = sample - ray_origins
                lengths = np.linalg.norm(directions, axis=1)
                directions /= np.maximum(lengths[:, None], 1e-12)
                visible = np.fromiter(
                    (length <= RAY_BIAS or cast(origin, direction, length - RAY_BIAS)[2] is None
                     for origin, direction, length in
                     zip(ray_origins.tolist(), directions.tolist(), lengths.tolist())),
                    dtype=bool, count=len(active),
                )
                transfer[active[~visible]] = 0
            result += transfer
    return result


def _worker(input_path, output_path, mode):
    from mathutils.bvhtree import BVHTree

    with np.load(input_path, allow_pickle=False) as scene:
        positions = scene["positions"]
        triangles = scene["triangles"]
        surfaces, inverse = np.unique(
            np.column_stack((positions, scene["normals"])), axis=0, return_inverse=True,
        )
        if len(triangles):
            blocker_indices, lookup = np.unique(triangles, return_inverse=True)
            # Ray casts are double sided. Canonical winding also gives identical
            # rounding for opposite input winding on shared edges and vertices.
            blocker_faces = np.sort(lookup.reshape(-1, 3), axis=1)
            tree = BVHTree.FromPolygons(
                positions[blocker_indices].tolist(), blocker_faces.tolist(), all_triangles=True,
            )
        else:
            tree = None

        points, normals = surfaces[:, :3], surfaces[:, 3:]
        normals /= np.linalg.norm(normals, axis=1)[:, None]
        origins = points + RAY_BIAS * normals
        quick = mode == "quick"
        channels = [_ambient(tree, origins, normals, 8 if quick else 64)]
        for kind in ("window", "ceiling", "task"):
            sources = scene["windows" if kind == "window" else kind]
            channels.append(_direct(tree, points, origins, normals, sources, quick, kind))
    transfer = np.rint(255 * np.clip(np.column_stack(channels), 0, 1)).astype(np.uint8)
    np.save(output_path, transfer[inverse.reshape(-1)], allow_pickle=False)


if __name__ == "__main__":
    _worker(*sys.argv[sys.argv.index("--") + 1:])
