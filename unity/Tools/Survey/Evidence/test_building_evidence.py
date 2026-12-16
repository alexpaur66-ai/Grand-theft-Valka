import csv
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SURVEY = HERE.parent
BIAS = 2 ** 45
DELETED = {"50215492", "50215485"}


def rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


class BuildingEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ev = rows(HERE / "building-evidence.csv")
        cls.targets = rows(SURVEY / "targets.csv")
        cls.garages = rows(SURVEY / "garages.csv")

    def test_columns(self):
        self.assertEqual(list(self.ev[0]), ["target_id", "way_id", "source_url", "status", "snapshot_date",
                                            "building", "levels", "roof_shape", "roof_levels", "review_note"])

    def test_coverage_and_joins(self):
        self.assertEqual(len(self.targets), 104)
        self.assertEqual(len(self.ev), 104)
        self.assertEqual(sorted(r["target_id"] for r in self.ev), sorted(r["id"] for r in self.targets))
        for r in self.ev:
            self.assertEqual(int(r["target_id"]) - BIAS, int(r["way_id"]))

    def test_provenance(self):
        for r in self.ev:
            self.assertEqual(r["source_url"], "https://www.openstreetmap.org/way/" + r["way_id"])
            self.assertEqual(r["snapshot_date"], "2026-12-16")
            self.assertIn(r["status"], ("alive", "deleted"))
        self.assertIn("ODbL", (HERE / "README.md").read_text())

    def test_deleted_marked(self):
        dead = {r["way_id"] for r in self.ev if r["status"] == "deleted"}
        self.assertEqual(dead, DELETED)
        for r in self.ev:
            if r["way_id"] in DELETED:
                self.assertTrue(r["review_note"])
                self.assertEqual((r["building"], r["levels"], r["roof_shape"], r["roof_levels"]), ("",) * 4)
            else:
                self.assertEqual(r["review_note"], "")
                self.assertTrue(r["building"])

    def test_tags(self):
        alive = [r for r in self.ev if r["status"] == "alive"]
        for r in alive:
            for k in ("levels", "roof_levels"):
                self.assertTrue(r[k] == "" or re.fullmatch(r"\d+(\.\d+)?", r[k]), (r["way_id"], k))
            self.assertTrue(r["roof_shape"] == "" or re.fullmatch(r"[a-z_]+", r["roof_shape"]))
        self.assertEqual(len(alive), 102)
        self.assertEqual(sum(1 for r in alive if r["levels"]), 60)
        self.assertEqual(sum(1 for r in alive if r["roof_shape"]), 29)
        self.assertEqual(sum(1 for r in alive if r["roof_levels"]), 9)

    def test_garages_match_main(self):
        g = {r["way_id"] for r in self.garages}
        e = {r["way_id"] for r in self.ev if r["building"] == "garage"}
        self.assertEqual(len(e), 33)
        self.assertEqual(e, g)


if __name__ == "__main__":
    unittest.main()
