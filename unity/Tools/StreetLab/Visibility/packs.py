"""Read PD01 mesh packs (format: Assets/PragueDrive/Packs/MeshPack.cs).

Standard library plus numpy. Read-only: nothing here writes a pack.
"""
import gzip
import json
import os
import struct
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
RESOURCES = Path(os.environ.get("STREETLAB_RESOURCES", ROOT / "unity/Assets/PragueDrive/Resources"))

# The street packs PragueGame.cs loads into the free drive (Progress 2-8),
# in load order. Cars, cabins, flats, crowd and traffic templates are
# instanced elsewhere and are not part of the static street.
DISTRICT = [
    "Smichov/Street", "Smichov/Details", "Smichov/Tactile", "Architecture/Andel",
    "Smichov/Houses", "Smichov/Domovy", "Smichov/DomovyEdge", "Smichov/DomovyLife",
    "Smichov/SouthCourt", "Architecture/Distance", "Smichov/Fixtures", "Smichov/Gardens",
    "Smichov/Konvarce", "Smichov/GardenWindow", "Smichov/SouthGardens", "Smichov/Terminal",
    "Smichov/Foliage", "Smichov/Bank", "Fleet/Parked",
]


class Batch:
    __slots__ = ("pack", "index", "info", "positions", "indices", "payload")

    def __init__(self, pack, index, info, positions, indices, payload):
        self.pack, self.index, self.info = pack, index, info
        self.positions, self.indices = positions, indices
        self.payload = payload

    @property
    def name(self):
        return self.info["name"]

    @property
    def triangles(self):
        return len(self.indices) // 3

    @property
    def casts(self):
        # MeshLibrary: solid and cutout batches cast shadows.
        return self.info["mode"] in ("solid", "cutout")

    def bounds(self):
        return self.positions.min(axis=0), self.positions.max(axis=0)

    def gpu_bytes(self):
        i = self.info
        per_vertex = 24 + (8 if i.get("hasUV") else 0) + (4 if i.get("hasColor") else 0)
        index = 2 if i["nv"] <= 65535 else 4
        return i["nv"] * per_vertex + i["ni"] * index


def read(key, resources=RESOURCES):
    data = gzip.decompress((Path(resources) / (key + ".bytes")).read_bytes())
    if data[:4] != b"PD01":
        raise ValueError(f"{key}: not a PD01 pack")
    size = struct.unpack_from("<i", data, 4)[0]
    manifest = json.loads(data[8:8 + size].decode("utf-8"))
    offset = 8 + size
    batches = []
    for index, info in enumerate(manifest["batches"]):
        start = offset
        n, ni = info["nv"], info["ni"]
        pos = np.frombuffer(data, "<f4", 3 * n, offset).reshape(n, 3)
        offset += 24 * n + (8 * n if info.get("hasUV") else 0) + (4 * n if info.get("hasColor") else 0)
        idx = np.frombuffer(data, "<i4", ni, offset)
        offset += 4 * ni
        batches.append(Batch(key, index, info, pos, idx, memoryview(data)[start:offset]))
    if offset != len(data):
        raise ValueError(f"{key}: {len(data) - offset} trailing bytes")
    return batches


def district(resources=RESOURCES):
    out = []
    for key in DISTRICT:
        out.extend(read(key, resources))
    return out
