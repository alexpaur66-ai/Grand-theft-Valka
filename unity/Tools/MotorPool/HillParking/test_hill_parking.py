"""Run: python3 -m pytest unity/Tools/MotorPool/HillParking -q (about 15 s)."""
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hill_parking as H  # noqa: E402


@pytest.fixture(scope="module")
def result():
    return H.plan()


def test_picks_respect_limits(result):
    rows, picks, _ = result
    assert 1 <= len(picks) <= 4
    for rec, bay in picks:
        assert rec["result"] == "fits"
        assert rec["gt_room"] >= H.INPUTS["line_gap_min"] - H.GT["half_width"] - 1e-6
        assert abs(rec["grade"]) <= .097 and abs(rec["camber"]) <= .058
        assert rec["hub_travel_mm"] <= 35
        assert rec["bumper_min"] > 0
        assert rec["sweep_min"] > 0
        for item in H.INPUTS["protect"]:
            assert bay.outline.distance(sh.Point(item["x"], item["z"])) >= item["radius"]


def test_pick_spacing(result):
    _, picks, _ = result
    for i, (a, ba) in enumerate(picks):
        for b, bb in picks[i + 1:]:
            gap = 10 if a["side"] == b["side"] else 15
            assert abs(a["station"] - b["station"]) >= gap
            assert ba.outline.distance(bb.outline) >= .94


def test_outputs_current(result, tmp_path):
    rows, picks, reasons = result
    H.write(rows, picks, reasons, tmp_path)
    for name in ("candidates.csv", "picks.csv", "report.json"):
        assert (tmp_path / name).read_bytes() == (HERE / name).read_bytes(), name


def test_every_climb_station_has_a_reason():
    rows = list(csv.DictReader(open(HERE / "candidates.csv", encoding="utf-8")))
    assert all(r["result"] for r in rows)
    assert {r["side"] for r in rows} == {"left", "right"}


class _Bay:
    def __init__(self, x, z, yaw):
        self.model = H.P.SHAPES[0]
        self.xz = np.array([x, z])
        self.frame = H.P.axes(yaw)
        self.outline = H.P.footprint(x, z, *self.model.envelope, yaw)


def test_ray_blocked_synthetic():
    bay = _Bay(0, 0, 0)
    # Eye at 1.6 m looking across a 1.45 m roof: a level ray clears, a low one hits.
    assert not H.ray_blocked([-10, 1.6, 0], [10, 1.6, 0], bay, 0)
    assert H.ray_blocked([-10, 1.0, 0], [10, 1.0, 0], bay, 0)
    assert not H.ray_blocked([-10, 1.0, 5], [10, 1.0, 5], bay, 0)


def test_door_swing_sides():
    bay = _Bay(0, 0, 0)
    left, right = H.door_swing(bay, -1), H.door_swing(bay, 1)
    assert left.centroid.x < -bay.model.envelope[0] < 0 < bay.model.envelope[0] < right.centroid.x
    assert not left.intersects(bay.outline.buffer(-.01))
