"""Small regression suite for the map-to-art handoff, no network or Unity needed."""
import csv
import json
import re
from collections import Counter
import unittest
from copy import deepcopy
from survey import SURVEY, checked_object, garage_ids, garages, targets, validate

SOURCE = dict(url="https://www.openstreetmap.org/copyright", date="2026-10-07",
              license="ODbL-1.0", credit="OpenStreetMap contributors",
              supports=["floors", "height_m", "roof_shape", "wall", "roof", "bays"])
SAMPLE = dict(id="test", floors=2, height_m=8, roof_shape="gable",
              wall="#E7caA4", roof="#934234", bays=4, sources=[SOURCE])


class SurveyTest(unittest.TestCase):
    def test_consumed_data(self):
        self.assertEqual(len(targets()), 104)
        styles = validate([SAMPLE], {"test": "A"})
        self.assertEqual(styles["test"], {k: SAMPLE[k] for k in SOURCE["supports"]})
        self.assertEqual(validate([], {}), {})

    def test_garage_evidence(self):
        # Cross-check the original survey notes independently of CSV order.
        with (SURVEY / "targets.csv").open(encoding="utf-8", newline="") as src:
            rows = list(csv.DictReader(src))
        by_id = {r["id"]: (r["zone"], r["s_m"]) for r in rows}
        self.assertEqual(len(rows), len(by_id))
        notes = (SURVEY / "NOTES.md").read_text(encoding="utf-8")
        cited = re.findall(r"^- ([ABC]) ([0-9.]+) m: `([0-9]+)`, way ([0-9]+), "
                           r"building=(garages?)$", notes, re.MULTILINE)
        self.assertEqual(Counter(zone for zone, *_ in cited), {"A": 15, "B": 6, "C": 12})
        self.assertEqual(garages(), {key for _, _, key, _, _ in cited})
        with (SURVEY / "garages.csv").open(encoding="utf-8", newline="") as src:
            records = {r["id"]: r for r in csv.DictReader(src)}
        for zone, distance, key, way, tag in cited:
            with self.subTest(key=key):
                self.assertEqual(by_id[key], (zone, distance))
                self.assertEqual(records[key]["way_id"], way)
                self.assertEqual(records[key]["building"], tag)
                # Test the documented offset separately from the string joins.
                self.assertEqual(key, str((1 << 45) + int(way)))

    def test_bad_garage(self):
        with (SURVEY / "garages.csv").open(encoding="utf-8", newline="") as src:
            sample = next(csv.DictReader(src))
        zones = targets()
        for key, value in [("id", int(sample["id"])), ("id", "0" + sample["id"]),
                           ("way_id", "1.2"), ("building", "yes"), ("source_url", ""),
                           ("checked_on", "2026-12-17")]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                garage_ids([dict(sample, **{key: value})], zones)
        with self.assertRaises(ValueError):
            garage_ids([sample, sample], zones)
        # A well-formed URL must refer to the same mapped building.
        way = str(int(sample["way_id"]) + 1)
        wrong = dict(sample, way_id=way, source_url=f"https://www.openstreetmap.org/way/{way}")
        with self.assertRaises(ValueError):
            garage_ids([wrong], zones)

    def test_bad_evidence(self):
        for key, value in [("url", "http://insecure.test"), ("url", "https://a@b.c"),
                           ("credit", " "), ("license", ""), ("date", "2026-02-31"),
                           ("supports", ["floors"]), ("supports", ["extra"])]:
            row = deepcopy(SAMPLE)
            row["sources"][0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                validate([row], {"test": "A"})

    def test_bad_fields(self):
        for key, value in [("id", "other"), ("floors", True), ("bays", 0), ("roof", "blue"),
                           ("height_m", float("nan")), ("wall", "#FFFFFF00"),
                           ("roof_shape", "onion"), ("new", 1), ("sources", [])]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                validate([dict(SAMPLE, **{key: value})], {"test": "B"})

    def test_duplicates(self):
        with self.assertRaises(ValueError):
            json.loads('{"id": 1, "id": 2}', object_pairs_hook=checked_object)
        with self.assertRaises(ValueError):
            validate([SAMPLE, SAMPLE], {"test": "C"})


if __name__ == "__main__":
    unittest.main()
