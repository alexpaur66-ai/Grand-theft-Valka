"""Read-only access to the baked district for the parking-memory checks.

Reads Resources/Smichov/Ground.bytes (PG01, as Geography/DistrictGround.cs),
Resources/Smichov/Route.csv (as FreeDriveMap) and the three tram track
tables that DriveSound gives to RailCrossings. Nothing is written.
"""
from __future__ import annotations

import gzip
import math
import struct
from pathlib import Path

import parking_memory as pm

ROOT = Path(__file__).resolve().parents[3]
RES = ROOT / "unity/Assets/PragueDrive/Resources"
SURFACES = ("Asphalt", "Cobble", "Sidewalk", "Grass", "Gravel")   # DriveSurfaceKind
ROAD = {0, 1}
CELL = 10.0


class Ground:
    def __init__(self, path: Path = RES / "Smichov/Ground.bytes"):
        data = gzip.decompress(path.read_bytes())
        magic, groups, count = struct.unpack_from("<Iii", data, 0)
        if magic != 0x31304750:
            raise ValueError("Expected PG01 ground")
        off = 12
        self.tris = []
        self.grid: dict[tuple[int, int], list[int]] = {}
        for _ in range(groups):
            kind, n = struct.unpack_from("<Bi", data, off)
            off += 5
            vals = struct.unpack_from(f"<{9 * n}f", data, off)
            off += 36 * n
            for j in range(n):
                x0, y0, z0, x1, y1, z1, x2, y2, z2 = vals[9 * j: 9 * j + 9]
                ax, az, bx, bz = x1 - x0, z1 - z0, x2 - x0, z2 - z0
                area = ax * bz - az * bx
                if abs(area) < 1e-8:
                    continue
                idx = len(self.tris)
                self.tris.append((kind, x0, z0, ax, az, bx, bz, area))
                for cx in range(math.floor(min(x0, x1, x2) / CELL), math.floor(max(x0, x1, x2) / CELL) + 1):
                    for cz in range(math.floor(min(z0, z1, z2) / CELL), math.floor(max(z0, z1, z2) / CELL) + 1):
                        self.grid.setdefault((cx, cz), []).append(idx)
        self.obstacles = [struct.unpack_from("<5f", data, off + 20 * i) for i in range(count)]
        if off + 20 * count != len(data):
            raise ValueError("Unexpected ground data")

    def surface(self, x: float, z: float) -> int:
        """Same rule as DistrictGround.Sample, surface kind only."""
        cell = self.grid.get((math.floor(x / CELL), math.floor(z / CELL)))
        if not cell:
            return 3
        best, result = -math.inf, 3
        for i in cell:
            kind, x0, z0, ax, az, bx, bz, area = self.tris[i]
            dx, dz = x - x0, z - z0
            u = (dx * bz - dz * bx) / area
            v = (dz * ax - dx * az) / area
            edge = min(1 - u - v, u, v)
            if edge < best:
                continue
            result = kind
            if edge >= -0.00002:
                return result
            best = edge
        return result


class Route:
    def __init__(self, path: Path = RES / "Smichov/Route.csv", text: str | None = None):
        self.text = path.read_text(encoding="utf-8") if text is None else text
        rows = [line.split(",") for line in self.text.replace("\r", "").splitlines()[1:] if line]
        self.points = [(float(r[0]), float(r[1]), float(r[3]), r[4]) for r in rows]

    def closest(self, x: float, z: float):
        """FreeDriveMap.Closest: (station, gap, street)."""
        best, station, name = math.inf, 0.0, ""
        for a, b in zip(self.points, self.points[1:]):
            dx, dz = b[1] - a[1], b[2] - a[2]
            t = ((x - a[1]) * dx + (z - a[2]) * dz) / (dx * dx + dz * dz)
            t = min(1, max(0, t))
            rx, rz = x - (a[1] + dx * t), z - (a[2] + dz * t)
            d = rx * rx + rz * rz
            if d >= best:
                continue
            best, station, name = d, a[0] + (b[0] - a[0]) * t, a[3]
        return station, math.sqrt(best), name


def tracks():
    out = []
    for name in ("Track", "ReturnTrack", "RadlickaOpposite"):
        lines = (RES / f"Transit/{name}.csv").read_text(encoding="utf-8").splitlines()[1:]
        xs, zs = [], []
        for line in lines:
            if not line or line.startswith("@"):
                continue
            f = line.split(",")
            xs.append(float(f[0]))
            zs.append(float(f[1]))
        out.append((xs, zs))
    return out


def edge_distance(x: float, z: float) -> float:
    return min(x - pm.WEST, pm.EAST - x, z - pm.SOUTH, pm.NORTH - z)


class District:
    def __init__(self, route: Route | None = None):
        self.ground = Ground()
        self.route = route or Route()
        self.tracks = tracks()
        self.key = pm.map_key(self.route.text)

    def sample(self, car: int, x: float, z: float, yaw: float, extra_obstacles=()) -> pm.PlaceSample:
        station = self.route.closest(x, z)[0]
        wheels = sum(self.ground.surface(hx, hz) in ROAD for hx, hz in pm.hubs(car, x, z, yaw))
        return pm.PlaceSample(
            edge_distance=edge_distance(x, z),
            wheels_on_road=wheels,
            rail_gap=pm.rail_gap(x, z, yaw, self.tracks),
            obstacle_gap=pm.obstacle_gap(x, z, yaw, list(self.ground.obstacles) + list(extra_obstacles)),
            station=station,
        )
