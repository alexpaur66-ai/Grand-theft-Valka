"""Small regression suite for the map-to-art handoff, no network or Unity needed."""
import json
import unittest
from copy import deepcopy
from survey import validate, targets, checked_object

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
