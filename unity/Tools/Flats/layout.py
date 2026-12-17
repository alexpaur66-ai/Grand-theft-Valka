"""Fictional floor plans in the frame of the game's street entrances.

The origin is the centre of each front door on the street wall. Positive
x runs right as you enter, +z runs into the house. Lighting is baked in
these small coordinates before the final rotation to district metres.
"""
from dataclasses import dataclass
from math import atan2, ceil, cos, degrees, radians, sin
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
RES = HERE.parents[1] / "Assets/PragueDrive/Resources/Flats"
sys.path.insert(0, str(HERE))
from mesh import Mesh

# Alpha is a material index on the indoor draws. RGB remains sRGB.
SWATCHES = ("paint", "wood", "metal", "fabric", "ceramic", "paper", "glass", "glow",
            "oak", "parquet", "plaster", "tile", "rug", "lamp", "record", "photo", "vinyl")
FRONT = .25


@dataclass(frozen=True)
class Flat:
    name: str
    door: tuple
    outward: tuple
    approach: float
    floor: float
    left: float
    right: float
    back: float
    height: float
    windows: tuple
    arrival: tuple

    @property
    def yaw(self):
        return degrees(atan2(-self.outward[0], -self.outward[1]))

    def world(self, x, z):
        a, b = self.outward
        return self.door[0] - x*b - z*a, self.door[1] + x*a - z*b


# Survey references and the distinction between measurements and
# interpretation are in README.md. Both apertures match the baked street.
HILL = Flat("Hill", (2.626735, -2081.719824), (.870975, .491327), 59.695,
            60.480, -4.85, 1.55, 7.75, 3.13,
            ((-3.39238, .71078, 2.84078, 1.70),), (0., .77, 0.))
CITY = Flat("City", (-16.572809, 16.570066), (.114324, -.993444), .456,
            4.427961, -3.95, 3.95, 8.75, 3.27,
            tuple((u, .820, 2.5775, 1.49) for u in (-2.73726, 0., 2.73726)),
            (2.67, 8.08, 180.))


def turn_vectors(vectors, yaw):
    c, s = cos(radians(yaw)), sin(radians(yaw))
    return np.asarray(vectors, float) @ np.array(((c, 0, -s), (0, 1, 0), (s, 0, c)))


class Room:
    """One draw of opaque geometry and one floor plan for the walker."""

    def __init__(self, flat):
        self.flat = flat
        self.mesh = Mesh()
        self.blocks = []
        self.actions = []
        self.rugs = []
        self.steps = []
        self.ceiling = []
        self.task = []
        self._pieces = []

    def block(self, label, x, z, width, depth, turn=0):
        self.blocks.append((label, x, z, width, depth, turn))

    def action(self, kind, x, z):
        self.actions.append((kind, x, z))

    def piece(self, model, x, z, turn=0, y=0, *, shade=True, glow="lamp"):
        self._pieces.append((model, (x, y, z), turn, shade, glow))

    def panel(self, origin, across, up, color, material="plaster", pitch=.084):
        """Planar grid. The spacing controls only the baked lighting."""
        a, b = np.asarray(across, float), np.asarray(up, float)
        normal = np.cross(a, b)
        assert np.linalg.norm(normal) > 1e-8
        normal /= np.linalg.norm(normal)
        nx = max(1, ceil(np.linalg.norm(a) / pitch))
        ny = max(1, ceil(np.linalg.norm(b) / pitch))
        i = len(self.mesh.vertices)
        xyz = (np.array(origin) + a * np.linspace(0, 1, nx+1)[None, :, None]
               + b * np.linspace(0, 1, ny+1)[:, None, None])
        self.mesh.vertices.extend(xyz.reshape(-1, 3).tolist())
        n = (nx+1) * (ny+1)
        self.mesh.normals.extend([tuple(normal)] * n)
        self.mesh.colors.extend([tuple(bytes.fromhex(color[1:]))] * n)
        self.mesh.materials.extend([material] * n)
        for row in range(ny):
            start = i + row * (nx+1)
            for k in range(start, start + nx):
                self.mesh.triangles.extend(((k, k+1, k+nx+2), (k, k+nx+2, k+nx+1)))

    def geometry(self):
        pieces = [(self.mesh, (0, 0, 0), 0, True, "glow"), *self._pieces]
        data = []
        base = 0
        for model, centre, turn, shade, glow in pieces:
            if not model.vertices:
                continue
            positions = turn_vectors(model.vertices, turn) + centre
            normals = turn_vectors(model.normals, turn)
            mats = np.fromiter((SWATCHES.index(glow if v == "glow" else v) for v in model.materials),
                               np.uint8, count=len(positions))
            colors = np.column_stack((np.array(model.colors, np.uint8), mats))
            indices = np.array(model.triangles, np.int32)
            shadow = shade & ~np.isin(mats[indices[:, 0]], [7, 13])
            data.append((positions, normals, indices + base, shadow, colors))
            base += len(positions)
        return tuple(np.concatenate(group) for group in zip(*data))

    def plan(self):
        f = self.flat
        rows = [("door", f.name, *f.door, *f.outward, f.approach, f.floor, *f.arrival)]
        rows += [("block", *row) for row in self.blocks]
        rows += [("tread", *row) for row in self.steps]
        rows += [("use", *row) for row in self.actions]
        rows += [("rug", *row) for row in self.rugs]
        return "".join(",".join(str(x) if isinstance(x, str) else f"{x:.6f}" for x in row) + "\n"
                       for row in rows)
