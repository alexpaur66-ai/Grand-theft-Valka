import copy
import io
import json
import os
from pathlib import Path
import re
import tempfile
import unittest
from contextlib import redirect_stdout

import player_report as pr


def sample(**over):
    doc = {
        "status": "pass", "reason": "", "width": 1280, "height": 720,
        "runtimeErrors": 0, "openingVisibleMeshes": 20, "drivingVisibleMeshes": 18,
        "opening": {"samples": 1296, "colorBins": 40, "luminanceSpread": 96, "errorPinkFraction": 0.0},
        "driving": {"samples": 1296, "colorBins": 38, "luminanceSpread": 88, "errorPinkFraction": 0.0},
        "drive": {"forwardMetres": 9.5, "lateralMetres": 0.1,
                  "speedMetresPerSecond": 6.2, "simulatedSeconds": 2.26},
        "timing": {"frames": 120, "medianMilliseconds": 16.7, "p95Milliseconds": 22.0,
                   "worstMilliseconds": 40.0, "framesOver50Milliseconds": 0},
    }
    doc.update(over)
    return doc


def raw(doc):
    return json.dumps(doc).encode()


class ParseTests(unittest.TestCase):
    def test_fixed_reason_codes_match_player(self):
        source = Path(__file__).resolve().parents[2] / 'Assets/PragueDrive/Runtime/PragueSmokeRun.cs'
        checks = source.read_text(encoding='utf-8').split('IEnumerator<object> Checks()', 1)[1]
        reasons = set(re.findall(r'Require\(.*?,\s*"([a-z0-9_]+)"\);', checks, re.S))
        self.assertEqual(reasons | {"runtime_errors"}, pr.FAILURE_REASONS)

    def test_saloon_and_previous_return_reports(self):
        for reason in ("crossover_return_failed", "saloon_switch_failed", "saloon_exit_failed",
                       "saloon_entry_failed", "saloon_drive_failed", "saloon_return_failed"):
            with self.subTest(reason=reason):
                report = pr.parse_report(raw(sample(status="fail", reason=reason)))
                self.assertEqual(report["reason"], reason)

    def test_valid_pass(self):
        s = pr.parse_report(raw(sample()))
        self.assertEqual(s["status"], "pass")
        self.assertEqual(s["missing"], [])
        self.assertEqual(s["timing"]["frames"], 120)
        self.assertEqual(pr.warnings_for(s), [])

    def test_fail_reason_kept_when_token(self):
        s = pr.parse_report(raw(sample(status="fail", reason="lost_focus")))
        self.assertEqual(s["reason"], "lost_focus")
        self.assertIn("run did not pass", pr.warnings_for(s))

    def test_seat_motion_failure_is_reported(self):
        data = pr.parse_report(raw(sample(status="fail", reason="moving_seat_out_of_sync")))
        self.assertEqual(data["reason"], "moving_seat_out_of_sync")

    def test_reason_with_path_is_sanitised(self):
        s = pr.parse_report(raw(sample(status="fail", reason="C:\\Users\\bob\\x")))
        text = pr.format_summary(s)
        self.assertNotIn("bob", text)
        self.assertNotIn("Users", text)

    def test_unknown_reason_token_is_sanitised(self):
        for reason in ("private_machine_42", "IOException"):
            with self.subTest(reason=reason):
                text = pr.format_summary(pr.parse_report(raw(sample(status="fail", reason=reason))))
                self.assertNotIn(reason, text)
                self.assertIn("(unrecognised reason)", text)

    def test_windows_bom_and_line_endings(self):
        data = json.dumps(sample(), indent=2).replace("\n", "\r\n").encode("utf-8-sig")
        self.assertEqual(pr.parse_report(data)["missing"], [])

    def test_empty_truncated_garbage(self):
        for data in (b"", b'{"status": "pa', b"not json", b"[1,2]", b"\xff\xfe",
                     b"null", b'{"status": NaN}'):
            with self.assertRaises(pr.ReportError, msg=data):
                pr.parse_report(data)

    def test_duplicate_fields_rejected(self):
        with self.assertRaises(pr.ReportError):
            pr.parse_report(b'{"status": "fail", "status": "pass"}')

    def test_too_large(self):
        with self.assertRaises(pr.ReportError):
            pr.parse_report(b" " * (pr.MAX_BYTES + 1))

    def test_bad_status(self):
        for status in ("PASS", "ok", 1, None):
            with self.assertRaises(pr.ReportError):
                pr.parse_report(raw(sample(status=status)))
        doc = sample()
        del doc["status"]
        with self.assertRaises(pr.ReportError):
            pr.parse_report(raw(doc))

    def test_missing_blocks_reported(self):
        doc = sample()
        del doc["timing"]
        del doc["drive"]
        s = pr.parse_report(raw(doc))
        self.assertIn("timing", s["missing"])
        self.assertIn("drive", s["missing"])
        text = pr.format_summary(s)
        self.assertIn("frames:      missing", text)
        self.assertIn("insufficient frames", text)

    def test_missing_field_and_wrong_types(self):
        doc = sample()
        del doc["timing"]["p95Milliseconds"]
        doc["width"] = "1280"
        doc["drive"]["forwardMetres"] = True
        s = pr.parse_report(raw(doc))
        self.assertIn("timing.p95Milliseconds", s["missing"])
        self.assertIn("width", s["missing"])
        self.assertIn("drive.forwardMetres", s["missing"])

    def test_numeric_overflow_is_sanitised(self):
        doc = sample()
        doc["drive"]["forwardMetres"] = 10**400
        doc["width"] = 10**400
        s = pr.parse_report(raw(doc))
        self.assertIn("width", s["missing"])
        self.assertIn("drive.forwardMetres", s["missing"])

    def test_zero_frames_is_missing(self):
        doc = sample()
        doc["timing"] = {k: 0 for k in doc["timing"]}
        s = pr.parse_report(raw(doc))
        self.assertTrue(any(m.startswith("timing.frames") for m in s["missing"]))

    def test_default_structs_are_missing(self):
        doc = sample(status="fail", reason="lost_focus")
        for block in ("opening", "driving", "drive", "timing"):
            doc[block] = dict.fromkeys(doc[block], 0)
        summary = pr.parse_report(raw(doc))
        for block in ("opening", "driving", "drive", "timing"):
            self.assertIsNone(summary[block])
        self.assertIn("distance:    missing", pr.format_summary(summary))

    def test_insufficient_frames_warning(self):
        doc = sample()
        doc["timing"]["frames"] = 5
        self.assertTrue(any("insufficient" in w for w in pr.warnings_for(pr.parse_report(raw(doc)))))

    def test_runtime_errors_warning(self):
        s = pr.parse_report(raw(sample(runtimeErrors=2)))
        self.assertIn("player logged runtime errors", pr.warnings_for(s))


class CompareTests(unittest.TestCase):
    def test_different_resolution(self):
        a = pr.parse_report(raw(sample()))
        b = pr.parse_report(raw(sample(width=1920, height=1080)))
        text = pr.compare(a, b)
        self.assertIn("different resolutions (1280x720 vs 1920x1080)", text)
        self.assertNotIn("median", text)
        self.assertIn("distance", text)

    def test_short_run_omits_timing_deltas(self):
        a = pr.parse_report(raw(sample()))
        doc = sample()
        doc["timing"]["frames"] = 3
        text = pr.compare(a, pr.parse_report(raw(doc)))
        self.assertIn("Run B has insufficient frames", text)
        self.assertNotIn("median", text)
        self.assertIn("distance", text)

    def test_same_resolution_no_warning(self):
        a = pr.parse_report(raw(sample()))
        text = pr.compare(a, copy.deepcopy(a))
        self.assertNotIn("WARNING", text)
        self.assertIn("(+0.00)", text)

    def test_failed_and_short_runs(self):
        a = pr.parse_report(raw(sample()))
        doc = sample(status="fail", reason="lost_focus")
        doc["timing"]["frames"] = 3
        b = pr.parse_report(raw(doc))
        text = pr.compare(a, b)
        self.assertIn("Run B failed", text)
        self.assertIn("Run B has insufficient frames", text)
        self.assertNotIn("Run A failed", text)
        self.assertNotIn("distance", text)


class CliTests(unittest.TestCase):
    def run_cli(self, argv):
        out = io.StringIO()
        with redirect_stdout(out):
            code = pr.main(argv)
        return code, out.getvalue()

    def write(self, directory, name, data):
        path = os.path.join(directory, name)
        with open(path, "wb") as f:
            f.write(data)
        return path

    def test_output_has_no_paths(self):
        with tempfile.TemporaryDirectory(prefix="secretmachine") as d:
            a = self.write(d, "prague-smoke-" + "0" * 32 + "-result.json", raw(sample()))
            b = self.write(d, "second.json", raw(sample(width=800, height=600)))
            code, text = self.run_cli([a, "--compare", b])
            self.assertEqual(code, 0)
            self.assertNotIn(d, text)
            self.assertNotIn("secretmachine", text)
            self.assertNotIn("prague-smoke-", text)
            self.assertIn("different resolutions", text)

    def test_invalid_and_missing_files(self):
        with tempfile.TemporaryDirectory() as d:
            bad = self.write(d, "bad.json", b'{"status": "pass"')
            code, text = self.run_cli([bad])
            self.assertEqual(code, 1)
            self.assertIn("INVALID", text)
            self.assertNotIn(d, text)
            code, text = self.run_cli([os.path.join(d, "nope.json")])
            self.assertEqual(code, 1)
            self.assertNotIn(d, text)

    def test_failed_run_exit_code(self):
        with tempfile.TemporaryDirectory() as d:
            f = self.write(d, "f.json", raw(sample(status="fail", reason="drive_timeout")))
            code, text = self.run_cli([f])
            self.assertEqual(code, 1)
            self.assertIn("drive_timeout", text)

    def test_partial_pass_exit_code(self):
        with tempfile.TemporaryDirectory() as d:
            f = self.write(d, "f.json", b'{"status":"pass"}')
            code, text = self.run_cli([f])
            self.assertEqual(code, 1)
            self.assertIn("INVALID (reported PASS)", text)
            self.assertIn("evidence missing from report", text)

    def test_inconsistent_pass_exit_code(self):
        insufficient_drive = sample()
        insufficient_drive["drive"]["simulatedSeconds"] = 1.0
        bad_capture = sample()
        bad_capture["driving"]["errorPinkFraction"] = 0.25
        bad_timing = sample()
        bad_timing["timing"]["framesOver50Milliseconds"] = 121
        for doc, note in ((sample(runtimeErrors=1), "runtime errors"),
                          (sample(reason="lost_focus"), "failure reason"),
                          (sample(openingVisibleMeshes=0), "opening frame"),
                          (sample(width=0), "resolution"),
                          (insufficient_drive, "drive evidence"),
                          (bad_capture, "driving frame"),
                          (bad_timing, "timing measurements")):
            with self.subTest(note=note), tempfile.TemporaryDirectory() as d:
                f = self.write(d, "f.json", raw(doc))
                code, text = self.run_cli([f])
                self.assertEqual(code, 1)
                self.assertIn("INVALID (reported PASS)", text)
                self.assertIn(note, text)

    def test_usage(self):
        self.assertEqual(self.run_cli([])[0], 2)
        self.assertEqual(self.run_cli(["--bogus"])[0], 2)


if __name__ == "__main__":
    unittest.main()
