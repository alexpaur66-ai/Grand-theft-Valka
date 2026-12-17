"""Reference rules for one remembered parking spot (tasks 398–400).

This file mirrors Runtime/ParkingMemory.cs line for line. Both read the same
record and return the same verdicts; vectors.json pins the agreement.
District metres, +X east, +Z north, yaw clockwise from north (as DriveModel).
Pure functions only: nothing here reads or writes player files.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

VERSION_PREFIX = "P1"
MAX_LENGTH = 96
CARS = ("gt", "crossover")          # 0 Vltava GT, 1 crossover; the saloon (model 5) needs P2
# Map bounds and recovery inset copied from Geography/FreeDriveMap.cs.
WEST, EAST, NORTH, SOUTH = -432.0, 336.0, 192.0, -2160.0
DISTRICT_INSET = 10.0
# Shared collision envelope from Simulation/DriveModel.cs (both bodies).
HALF_WIDTH, HALF_LENGTH = 0.915, 2.12
# Hub offsets from DriveModel.cs: (half wheelbase, half track) per car.
HUBS = ((1.24, 0.766), (1.18584, 0.712785))
STOPPED = 0.05                      # DriveModel.Stopped, m/s
# Design values of this prototype, not measurements:
SETTLE_SECONDS = 1.0                # held still this long before a spot counts
TRAM_CLEARANCE = 1.4                # car box to track centreline, m (tram half-width plus margin)
OBSTACLE_GAP = 0.25                 # car box to any baked obstacle, m
MAX_STATION_SHIFT = 3.0             # allowed route-station drift after a map change, m
OBSTACLE_REACH = 9.0                # obstacles further than this are skipped

VERDICTS = (
    "ok", "no_record", "corrupt", "wrong_version", "stale_vehicle", "not_driving",
    "moving", "not_settled", "no_handbrake", "outside_district", "off_road",
    "on_rails", "occupied", "changed_roads",
)

_NUMBER = re.compile(r"-?[0-9]{1,5}\.[0-9]{1,2}\Z")
_HEX = re.compile(r"[0-9a-f]{8}\Z")


@dataclass(frozen=True)
class Spot:
    car: int
    x: float
    z: float
    yaw: float
    station: float
    map_key: int


def fnv1a(text: str) -> int:
    h = 0x811C9DC5
    for b in text.encode("utf-8"):
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


def map_key(route_csv: str) -> int:
    """Revision of the road table. Line endings do not count."""
    return fnv1a(route_csv.replace("\r", ""))


def _f(value: float, digits: int) -> str:
    text = f"{value:.{digits}f}"
    return "0." + "0" * digits if text == "-0." + "0" * digits else text


def encode(spot: Spot) -> str:
    body = ";".join((VERSION_PREFIX, str(spot.car), _f(spot.x, 2), _f(spot.z, 2),
                     _f(spot.yaw, 1), _f(spot.station, 1), f"{spot.map_key:08x}"))
    return f"{body};{fnv1a(body):08x}"


def decode(text) -> tuple[str, Spot | None]:
    if text is None or text == "":
        return "no_record", None
    if not isinstance(text, str) or len(text) > MAX_LENGTH or not text.isascii():
        return "corrupt", None
    fields = text.split(";")
    if fields[0] != VERSION_PREFIX:
        return ("wrong_version" if re.fullmatch(r"P[0-9]{1,3}", fields[0]) else "corrupt"), None
    if len(fields) != 8 or not _HEX.match(fields[6]) or not _HEX.match(fields[7]):
        return "corrupt", None
    if int(fields[7], 16) != fnv1a(";".join(fields[:7])):
        return "corrupt", None
    if not re.fullmatch(r"[0-9]{1,2}", fields[1]):
        return "corrupt", None
    for field in fields[2:6]:
        if not _NUMBER.match(field):
            return "corrupt", None
    x, z, yaw, station = (float(f) for f in fields[2:6])
    if not (WEST <= x <= EAST and SOUTH <= z <= NORTH and -360 <= yaw <= 360 and 0 <= station <= 10000):
        return "corrupt", None
    car = int(fields[1])
    spot = Spot(car, x, z, yaw, station, int(fields[6], 16))
    if car >= len(CARS):
        return "stale_vehicle", spot
    return "ok", spot


@dataclass(frozen=True)
class StopSample:
    driving: bool          # in the driver's seat; not on foot, tram, replay or photo
    car: int
    speed: float           # DriveModel.Speed, m/s, signed
    still_seconds: float   # unpaused time since |speed| last exceeded STOPPED
    handbrake: bool


def check_stop(s: StopSample) -> str:
    if not s.driving:
        return "not_driving"
    if not (0 <= s.car < len(CARS)):
        return "stale_vehicle"
    if not (abs(s.speed) <= STOPPED):
        return "moving"
    if not (s.still_seconds >= SETTLE_SECONDS):
        return "not_settled"
    if not s.handbrake:
        return "no_handbrake"
    return "ok"


@dataclass(frozen=True)
class PlaceSample:
    """What the caller measures at a pose with the current district data."""
    edge_distance: float   # FreeDriveMap.EdgeDistance
    wheels_on_road: int    # hubs whose DistrictGround.Sample is Asphalt or Cobble (0–4)
    rail_gap: float        # rail_gap(): car box to nearest track centreline
    obstacle_gap: float    # obstacle_gap(): car box to nearest baked obstacle box
    station: float         # FreeDriveMap.Closest(x, z).Station


def check_place(p: PlaceSample) -> str:
    if not (p.edge_distance >= DISTRICT_INSET):
        return "outside_district"
    if p.wheels_on_road != 4:
        return "off_road"
    if not (p.rail_gap >= TRAM_CLEARANCE):
        return "on_rails"
    if not (p.obstacle_gap >= OBSTACLE_GAP):
        return "occupied"
    return "ok"


def check_restore(spot: Spot, current_map_key: int, available_cars: int, p: PlaceSample) -> str:
    """Recheck a decoded spot against the district as it is now."""
    if not (0 <= spot.car < len(CARS)) or not (available_cars >> spot.car) & 1:
        return "stale_vehicle"
    if spot.map_key != current_map_key and not (abs(p.station - spot.station) <= MAX_STATION_SHIFT):
        return "changed_roads"
    verdict = check_place(p)
    if verdict == "off_road" and spot.map_key != current_map_key:
        return "changed_roads"
    return verdict


# ---- Geometry shared by the caller and the checks ----

def _axes(yaw: float):
    r = math.radians(yaw)
    s, c = math.sin(r), math.cos(r)
    return (c, -s), (s, c)     # local +X (right), local +Z (forward)


def hubs(car: int, x: float, z: float, yaw: float):
    (rx, rz), (fx, fz) = _axes(yaw)
    a, t = HUBS[car]
    return [(x + fx * a * l + rx * t * r, z + fz * a * l + rz * t * r)
            for l, r in ((1, -1), (1, 1), (-1, -1), (-1, 1))]


def box_gap(ax, az, ahw, ahl, ayaw, bx, bz, bhw, bhl, byaw) -> float:
    """Separating-axis gap of two oriented boxes; negative when they overlap.
    A lower bound on the true distance, as Checks/Parking uses."""
    best = -math.inf
    a_axes, b_axes = _axes(ayaw), _axes(byaw)
    dx, dz = bx - ax, bz - az
    for (ux, uz) in a_axes + b_axes:
        ra = ahw * abs(a_axes[0][0] * ux + a_axes[0][1] * uz) + ahl * abs(a_axes[1][0] * ux + a_axes[1][1] * uz)
        rb = bhw * abs(b_axes[0][0] * ux + b_axes[0][1] * uz) + bhl * abs(b_axes[1][0] * ux + b_axes[1][1] * uz)
        best = max(best, abs(dx * ux + dz * uz) - ra - rb)
    return best


def obstacle_gap(x, z, yaw, obstacles) -> float:
    """obstacles: (x, z, half_width, half_length, yaw) like DriveObstacle."""
    gap = math.inf
    for ox, oz, hw, hl, oyaw in obstacles:
        if abs(ox - x) > OBSTACLE_REACH + hl + hw or abs(oz - z) > OBSTACLE_REACH + hl + hw:
            continue
        gap = min(gap, box_gap(x, z, HALF_WIDTH, HALF_LENGTH, yaw, ox, oz, hw, hl, oyaw))
    return gap


def _point_box(px, pz, x, z, yaw) -> float:
    (rx, rz), (fx, fz) = _axes(yaw)
    dx, dz = px - x, pz - z
    u = abs(dx * rx + dz * rz) - HALF_WIDTH
    v = abs(dx * fx + dz * fz) - HALF_LENGTH
    if u <= 0 and v <= 0:
        return max(u, v)
    return math.hypot(max(u, 0), max(v, 0))


def rail_gap(x, z, yaw, tracks, step: float = 0.25) -> float:
    """Distance from the car box to the nearest track centreline, sampled
    every `step` metres along segments that come within reach."""
    gap = math.inf
    reach = OBSTACLE_REACH + HALF_LENGTH
    for xs, zs in tracks:
        for i in range(len(xs) - 1):
            ax, az, bx, bz = xs[i], zs[i], xs[i + 1], zs[i + 1]
            if min(ax, bx) > x + reach or max(ax, bx) < x - reach or min(az, bz) > z + reach or max(az, bz) < z - reach:
                continue
            n = max(1, int(math.ceil(math.hypot(bx - ax, bz - az) / step)))
            for k in range(n + 1):
                t = k / n
                gap = min(gap, _point_box(ax + (bx - ax) * t, az + (bz - az) * t, x, z, yaw))
    return gap
