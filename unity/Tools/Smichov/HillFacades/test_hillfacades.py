"""Checks for the hill façade mapping. Standard library only. Run: python3 -m unittest discover -s unity/Tools/Smichov/HillFacades"""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hillfacades as H  # noqa: E402


class Rules(unittest.TestCase):
    def setUp(self):
        self.rows = H.sheet_buildings()
        self.table = H.decisions()

    def test_decisions_pass_their_own_rules(self):
        H.validate(self.rows, self.table)

    def test_every_allowed_field_has_a_decision(self):
        keys = {(d["building_id"], d["field"]) for d in self.table}
        for building, rows in self.rows.items():
            for field in H.SHEET_FIELD:
                if H.eligible(rows, field) is None:
                    self.assertIn((building, field), keys)

    def test_estimated_and_unknown_are_never_applied(self):
        for d in self.table:
            if d["decision"] == "apply":
                labels = {r[H.SHEET_FIELD[d["field"]] + "_label"] for r in self.rows[d["building_id"]]}
                self.assertEqual(labels, {"seen"}, d)

    def test_street_view_flag_blocks_floors_and_bays(self):
        for d in self.table:
            if d["decision"] == "apply" and d["field"] in H.STREET_VIEW_FIELDS:
                self.assertFalse(any(r["needs_street_view"] == "True" for r in self.rows[d["building_id"]]), d)

    def test_rule_violation_is_caught(self):
        estimated = next(b for b, rows in self.rows.items()
                         if {r["roof_form_label"] for r in rows} != {"seen"})
        bad = copy.deepcopy(self.table) + [{"building_id": estimated, "field": "roof_shape", "decision": "apply",
                                            "value": "hip", "face": "", "basis": "x", "skip_reason": ""}]
        with self.assertRaises(ValueError):
            H.validate(self.rows, bad)

    def test_missing_decision_is_caught(self):
        with self.assertRaises(ValueError):
            H.validate(self.rows, self.table[1:])

    def test_shared_buildings_need_every_address_seen(self):
        shared = [b for b, rows in self.rows.items() if len(rows) > 1]
        self.assertTrue(shared)
        for b in shared:
            for d in self.table:
                if d["building_id"] == b and d["decision"] == "apply":
                    self.assertEqual({r[H.SHEET_FIELD[d["field"]] + "_label"] for r in self.rows[b]}, {"seen"})

    def test_roof_rows_are_plain_forms(self):
        for d in self.table:
            if d["field"] == "roof_shape" and d["decision"] == "apply":
                self.assertIn(d["value"], ("hip", "gable", "flat"))
                row = self.rows[d["building_id"]][0]
                self.assertIn(d["value"], row["roof_form"].lower()[:45], row["address"])


class Outputs(unittest.TestCase):
    def test_proposal_is_valid_for_the_generator(self):
        import json
        rows, table = H.sheet_buildings(), H.decisions()
        facades = json.loads(H.FACADES.read_text(encoding="utf-8"))
        records, _ = H.facade_proposal(table, facades)
        H.check_records(records)

    def test_roof_rows_never_overwrite(self):
        import json
        table = H.decisions()
        facades = json.loads(H.FACADES.read_text(encoding="utf-8"))
        surveyed = {r["id"] for r in facades if "roof_shape" in r}
        taken = next(d for d in table if d["field"] == "roof_shape" and d["decision"] == "apply"
                     and d["building_id"] not in surveyed)
        other = "gable" if taken["value"] == "hip" else "hip"
        add, notes = H.roof_proposal(table, facades, {taken["building_id"]: other})
        self.assertIn((taken["building_id"], "roof_shape", "conflict in model-roofs.csv"), notes)
        self.assertNotIn(taken["building_id"], {r["id"] for r in add})

    def test_report_covers_every_building_and_field(self):
        rows, table = H.sheet_buildings(), H.decisions()
        out = H.report(rows, table, [], [], [])
        self.assertEqual(len(out), len(rows)*len(H.SHEET_FIELD))
        self.assertFalse([r for r in out if r["status"] == "no decision"])


if __name__ == "__main__":
    unittest.main()
