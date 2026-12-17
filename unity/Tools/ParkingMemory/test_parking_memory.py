"""Tests for the parking-memory rules. They read repository data and write only to temp dirs."""
import json
import math
import random
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import gen_vectors          # noqa: E402
import install              # noqa: E402
import parking_memory as pm  # noqa: E402


class Record(unittest.TestCase):
    def test_round_trip_is_bounded(self):
        rng = random.Random(398)
        for _ in range(2000):
            spot = pm.Spot(rng.randrange(2), round(rng.uniform(pm.WEST, pm.EAST), 2),
                           round(rng.uniform(pm.SOUTH, pm.NORTH), 2), round(rng.uniform(-360, 360), 1),
                           round(rng.uniform(0, 9999), 1), rng.getrandbits(32))
            text = pm.encode(spot)
            self.assertLessEqual(len(text), pm.MAX_LENGTH)
            verdict, back = pm.decode(text)
            self.assertEqual(verdict, "ok")
            self.assertEqual(pm.encode(back), text)

    def test_single_character_edits_never_pass(self):
        good = pm.encode(pm.Spot(0, -200.07, -101.12, 171.3, 305.5, 0x6C2EADEC))
        alphabet = "0123456789abcdef.-;P NaInf\u00e1"
        rng = random.Random(7)
        accepted = 0
        for _ in range(5000):
            i = rng.randrange(len(good))
            text = good[:i] + rng.choice(alphabet) + good[i + 1:]
            if text == good:
                continue
            verdict, _ = pm.decode(text)
            self.assertIn(verdict, pm.VERDICTS)
            accepted += verdict == "ok"
        self.assertEqual(accepted, 0)

    def test_non_string_and_none(self):
        self.assertEqual(pm.decode(None)[0], "no_record")
        self.assertEqual(pm.decode(12)[0], "corrupt")


class Rules(unittest.TestCase):
    def test_nan_never_accepted(self):
        nan = float("nan")
        self.assertNotEqual(pm.check_stop(pm.StopSample(True, 0, nan, 5, True)), "ok")
        self.assertNotEqual(pm.check_stop(pm.StopSample(True, 0, 0, nan, True)), "ok")
        for field in (0, 2, 3):     # edge, rail gap, obstacle gap; station is not a place rule
            values = [100.0, 4, 5.0, 5.0, 100.0]
            values[field] = nan
            self.assertNotEqual(pm.check_place(pm.PlaceSample(*values)), "ok", field)
        spot = pm.Spot(0, 0.0, 0.0, 0.0, 100.0, 1)
        self.assertEqual(pm.check_restore(spot, 2, 3, pm.PlaceSample(100.0, 4, 5.0, 5.0, nan)), "changed_roads")

    def test_box_gap_matches_hand_values(self):
        self.assertAlmostEqual(pm.box_gap(0, 0, .9, 2, 0, 3, 0, .9, 2, 0), 1.2)
        self.assertAlmostEqual(pm.box_gap(0, 0, .9, 2, 0, 0, 5, .9, 2, 0), 1.0)
        self.assertAlmostEqual(pm.box_gap(0, 0, .9, 2, 90, 5, 0, .9, 2, 90), 1.0)


class Vectors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.built = gen_vectors.build()
        cls.stored = json.loads((HERE / "vectors.json").read_text(encoding="utf-8"))

    def test_vectors_current(self):
        self.assertEqual(json.loads(json.dumps(self.built, ensure_ascii=False)), self.stored)

    def test_real_spots(self):
        verdicts = {s["name"]: {c["verdict"] for c in s["cars"]} for s in self.stored["spots"]}
        self.assertEqual(verdicts["andel-radlicka-kerb"], {"ok"})
        self.assertEqual(verdicts["konvarce-right-2216"], {"ok"})
        self.assertEqual(verdicts["devin-kerb"], {"ok"})
        self.assertEqual(verdicts["domovy-sc03"], {"ok"})
        self.assertEqual(verdicts["andel-plzenska-on-track"], {"on_rails"})
        self.assertEqual(verdicts["konvarce-pick-2211"], {"occupied"})
        self.assertEqual(verdicts["radlicka-kerb-3m-kerbside"], {"off_road"})
        self.assertEqual(verdicts["east-edge"], {"outside_district"})

    def test_radlicka_gap_matches_checks_parking(self):
        # Checks/Parking/README.md: the target leaves 1.5 m to the parked car ahead.
        spot = next(s for s in self.stored["spots"] if s["name"] == "andel-radlicka-kerb")
        self.assertAlmostEqual(spot["cars"][0]["sample"]["obstacle_gap"], 1.5, delta=.01)

    def test_restore_cases(self):
        got = {c["label"]: c["verdict"] for c in self.stored["restore"]}
        self.assertEqual(got["route re-based: stations shift"], "changed_roads")
        self.assertEqual(got["route renamed elsewhere: same stations"], "ok")
        self.assertEqual(got["crossover saved but unavailable now"], "stale_vehicle")
        self.assertEqual(got["Na Konvářce spot now taken by another car"], "occupied")
        self.assertEqual(got["record on a tram track"], "on_rails")


class Installer(unittest.TestCase):
    def test_applies_once_in_a_temp_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            game = tmp / install.GAME
            game.parent.mkdir(parents=True)
            # The study installer targeted these three members before the
            # production implementation changed them.
            game.write_text("""                            ResetTo(Map.Starts[0]);
                            rig.Opening(Ride);

                Trip += Mathf.Abs(Car.Speed) * dt;

                PlaceCar(false, false);
                ChallengeExit();
""", encoding="utf-8")
            (tmp / "unity/Assets/PragueDrive/Parking").mkdir(parents=True)
            self.assertEqual(install.main(["--root", str(tmp)]), 0)
            self.assertEqual(install.main(["--root", str(tmp), "--apply"]), 0)
            text = (tmp / install.GAME).read_text(encoding="utf-8")
            for name in ("RestoreParkedCar()", "TrackParkedStill(dt)", "RememberParkedCar()"):
                self.assertEqual(text.count(name), 1, name)
            # A second run finds the anchors changed and refuses.
            self.assertEqual(install.main(["--root", str(tmp), "--apply"]), 1)

    def test_study_installer_refuses_current_production(self):
        _, anchors, clashes = install.plan(HERE.parents[2])
        self.assertIn("unity/Assets/PragueDrive/Parking/ParkingMemory.cs", clashes)
        self.assertIn(("restore the remembered spot at start", 0), anchors)


if __name__ == "__main__":
    unittest.main()
