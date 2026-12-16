"""Tests for view_audit.py. Every image here is synthetic."""
import contextlib
import io
import json
import os
import shutil
import struct
import sys
import tempfile
import unittest
from unittest import mock
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import view_audit as va  # noqa: E402

RUN = "0123456789abcdef0123456789abcdef"
OTHER = "fedcba9876543210fedcba9876543210"


def chunk(kind, body):
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)


def paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else (b if pb <= pc else c)


def encode(rows, width, channels, filters=(0,)):
    """Encode raw rows as a PNG, cycling through the given filter types."""
    stride = width * channels
    prior = bytes(stride)
    out = bytearray()
    for y, row in enumerate(rows):
        kind = filters[y % len(filters)]
        line = bytearray()
        for i, value in enumerate(row):
            a = row[i - channels] if i >= channels else 0
            b = prior[i]
            c = prior[i - channels] if i >= channels else 0
            pred = (0, a, b, (a + b) >> 1, paeth(a, b, c))[kind]
            line.append((value - pred) & 255)
        out += bytes([kind]) + line
        prior = row
    header = struct.pack(">IIBBBBB", width, len(rows), 8, 6 if channels == 4 else 2, 0, 0, 0)
    return va.SIGNATURE + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(bytes(out))) + chunk(b"IEND", b"")


def scene(width, height, seed, channels=4):
    """A deterministic gradient that differs clearly between seeds."""
    rows = []
    for y in range(height):
        row = bytearray()
        for x in range(width):
            r = (x * 7 + seed * 53) & 255
            g = (y * 11 + seed * 97) & 255
            b = (x * y + seed * 29) & 255
            row += bytes((r, g, b, 255)[:channels])
        rows.append(bytes(row))
    return rows


class RunFolder:
    def __init__(self, width=48, height=27):
        self.root = tempfile.mkdtemp(prefix="view audit ")
        self.width, self.height = width, height

    def report(self, run=RUN, **values):
        result = {"status": "pass", "width": self.width, "height": self.height}
        result.update(values)
        self.put(f"prague-smoke-{run}-result.json", json.dumps(result).encode())

    def view(self, name, data=None, run=RUN, seed=None):
        if data is None:
            seed = va.VIEWS.index(name) + 1 if seed is None else seed
            data = encode(scene(self.width, self.height, seed), self.width, 4, (0, 1, 2, 3, 4))
        self.put(f"prague-smoke-{run}-{name}.png", data)

    def complete(self):
        self.report()
        for name in va.VIEWS:
            self.view(name)
        return self

    def put(self, name, data):
        with open(os.path.join(self.root, name), "wb") as f:
            f.write(data)

    def checks(self, status="error"):
        return {(f["subject"], f["check"]) for f in va.audit(self.root).findings if f["status"] == status}

    def remove(self):
        shutil.rmtree(self.root)


class Filters(unittest.TestCase):
    def test_every_filter_round_trips(self):
        for channels in (3, 4):
            rows = scene(13, 9, 5, channels)
            for kind in range(5):
                with self.subTest(channels=channels, filter=kind):
                    w, h, c, raw = va.parse_png(encode(rows, 13, channels, (kind,)))
                    self.assertEqual(va.unfilter(w, h, c, raw), rows)

    def test_alpha_is_ignored_for_identity(self):
        rgb = scene(8, 8, 3, 3)
        rgba = [bytes(v for p in range(8) for v in row[p * 3:p * 3 + 3] + bytes([p * 30])) for row in rgb]
        a = va.fingerprint(8, 8, 3, rgb)
        b = va.fingerprint(8, 8, 4, rgba)
        self.assertEqual(a[0], b[0])


class Audit(unittest.TestCase):
    def setUp(self):
        self.run = RunFolder()

    def tearDown(self):
        self.run.remove()

    def test_clean_run_passes(self):
        self.run.complete()
        report = va.audit(self.run.root)
        self.assertEqual((report.errors, report.warnings), (0, 0), va.format_text(report))
        self.assertIn(("views", "dimensions"), self.run.checks("ok"))

    def test_missing_view(self):
        self.run.complete()
        os.remove(os.path.join(self.run.root, f"prague-smoke-{RUN}-hill-dusk.png"))
        self.assertIn(("hill-dusk", "present"), self.run.checks())

    def test_night_pair_requires_both_lights(self):
        self.run.complete()
        os.remove(os.path.join(self.run.root, f"prague-smoke-{RUN}-andel-night.png"))
        self.assertIn(("andel-night", "present"), self.run.checks())

    def test_truncated_png(self):
        self.run.complete()
        data = encode(scene(48, 27, 9), 48, 4)
        self.run.view("andel", data[:len(data) // 2])
        self.assertIn(("andel", "png"), self.run.checks())

    def test_truncated_png_with_iend_tail(self):
        # A partial write that happens to end in IEND bytes still fails.
        self.run.complete()
        data = encode(scene(48, 27, 9), 48, 4)
        self.run.view("andel", data[:60] + va.IEND)
        self.assertIn(("andel", "png"), self.run.checks())

    def test_damaged_checksum(self):
        self.run.complete()
        data = bytearray(encode(scene(48, 27, 9), 48, 4))
        data[40] ^= 1
        self.run.view("driving", bytes(data))
        self.assertIn(("driving", "png"), self.run.checks())

    def test_not_a_png(self):
        self.run.complete()
        self.run.view("opening", b"GIF89a" + bytes(64))
        self.assertIn(("opening", "png"), self.run.checks())

    def test_short_image_data(self):
        self.run.complete()
        header = struct.pack(">IIBBBBB", 48, 27, 8, 6, 0, 0, 0)
        data = va.SIGNATURE + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(bytes(100))) + chunk(b"IEND", b"")
        self.run.view("rain-seat", data)
        self.assertIn(("rain-seat", "png"), self.run.checks())

    def test_oversized_dimensions_are_refused_before_decoding(self):
        self.run.complete()
        header = struct.pack(">IIBBBBB", 100000, 100000, 8, 6, 0, 0, 0)
        data = va.SIGNATURE + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(b"")) + chunk(b"IEND", b"")
        self.run.view("rain-seat", data)
        found = [f for f in va.audit(self.run.root).findings if f["subject"] == "rain-seat"]
        self.assertIn("limit", found[0]["evidence"])

    def test_decompression_bomb_is_bounded(self):
        self.run.complete()
        header = struct.pack(">IIBBBBB", 48, 27, 8, 6, 0, 0, 0)
        data = va.SIGNATURE + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(bytes(50_000_000))) + chunk(b"IEND", b"")
        self.run.view("rain-seat", data)
        self.assertIn(("rain-seat", "png"), self.run.checks())

    def test_mixed_run_ids(self):
        self.run.complete()
        os.remove(os.path.join(self.run.root, f"prague-smoke-{RUN}-andel.png"))
        self.run.view("andel", run=OTHER)
        errors = self.run.checks()
        self.assertIn(("run", "run id"), errors)
        self.assertIn(("andel", "run id"), errors)

    def test_two_reports(self):
        self.run.complete()
        self.run.report(run=OTHER)
        self.assertIn(("run", "report"), self.run.checks())

    def test_failed_report(self):
        self.run.complete()
        self.run.report(status="fail")
        self.assertIn(("report", "status"), self.run.checks())

    def test_deep_report_returns_json_without_traceback(self):
        self.run.complete()
        nested = b'{"a":' + b"[" * 20000 + b"]" * 20000 + b"}"
        self.run.put(f"prague-smoke-{RUN}-result.json", nested)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(va.main([self.run.root, "--json"]), 1)
        self.assertEqual(err.getvalue(), "")
        self.assertGreater(json.loads(out.getvalue())["errors"], 0)

    def test_read_error_is_sanitized(self):
        self.run.complete()
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(va.os, "open"), mock.patch.object(va.os, "fdopen") as stream:
            stream.return_value.__enter__.return_value.read.side_effect = OSError(self.run.root)
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertEqual(va.main([self.run.root, "--json"]), 1)
        self.assertEqual(err.getvalue(), "")
        self.assertNotIn(self.run.root, out.getvalue())
        self.assertEqual(json.loads(out.getvalue())["errors"], len(va.VIEWS) + 1)

    def test_size_differs_from_report(self):
        self.run.complete()
        self.run.report(width=1920, height=1080)
        errors = self.run.checks()
        for view in va.VIEWS:
            self.assertIn((view, "dimensions"), errors)

    def test_one_view_with_other_size(self):
        self.run.complete()
        self.run.view("driving", encode(scene(40, 27, 2), 40, 4))
        errors = self.run.checks()
        self.assertIn(("driving", "dimensions"), errors)
        self.assertIn(("views", "dimensions"), errors)

    def test_identical_views(self):
        self.run.complete()
        self.run.view("andel", seed=va.VIEWS.index("opening") + 1)
        self.assertIn(("opening+andel", "identical"), self.run.checks())

    def test_identical_pixels_with_different_encoding(self):
        self.run.complete()
        rows = scene(48, 27, 1)
        self.run.view("andel", encode(rows, 48, 4, (4,)))
        self.assertIn(("opening+andel", "identical"), self.run.checks())

    def test_nearly_identical_views_warn(self):
        self.run.complete()
        rows = [bytearray(r) for r in scene(48, 27, 1)]
        rows[5][0] ^= 1
        self.run.view("andel", encode([bytes(r) for r in rows], 48, 4))
        self.assertIn(("opening+andel", "near identical"), self.run.checks("warning"))
        self.assertNotIn(("opening+andel", "identical"), self.run.checks())

    def test_crowded_folder_is_refused(self):
        self.run.complete()
        for i in range(va.MAX_ENTRIES):
            self.run.put(f"other-{i}", b"")
        self.assertIn(("run", "directory"), self.run.checks())

    @unittest.skipIf(os.name == "nt", "symbolic links need privileges on Windows")
    def test_linked_capture_is_not_read(self):
        self.run.complete()
        target = os.path.join(self.run.root, f"prague-smoke-{RUN}-andel.png")
        outside = tempfile.NamedTemporaryFile(delete=False)
        outside.write(encode(scene(48, 27, 3), 48, 4))
        outside.close()
        try:
            os.remove(target)
            os.symlink(outside.name, target)
            self.assertIn(("andel", "png"), self.run.checks())
        finally:
            os.unlink(outside.name)

    def test_read_only_and_no_paths_or_pixels_in_output(self):
        self.run.complete()
        before = {n: os.stat(os.path.join(self.run.root, n)).st_mtime_ns for n in os.listdir(self.run.root)}
        for flags in ([], ["--json"]):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = va.main([self.run.root] + flags)
            self.assertEqual(code, 0)
            text = out.getvalue()
            self.assertNotIn(self.run.root, text)
            self.assertNotIn(os.path.basename(self.run.root), text)
            self.assertNotIn("prague-smoke-", text)
        after = {n: os.stat(os.path.join(self.run.root, n)).st_mtime_ns for n in os.listdir(self.run.root)}
        self.assertEqual(before, after)

    def test_exit_codes(self):
        self.run.complete()
        self.run.view("andel", seed=va.VIEWS.index("opening") + 1)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(va.main([self.run.root]), 1)

    def test_bad_arguments_do_not_echo_an_unquoted_path(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            with self.assertRaises(SystemExit) as failure:
                va.main([r"C:\Users\Private", r"Name\Prague", "Drive", "smoke", RUN])
        self.assertEqual(failure.exception.code, 2)
        for value in ("Private", "Name", RUN):
            self.assertNotIn(value, out.getvalue() + err.getvalue())

    def test_strict_fails_on_warning(self):
        self.run.complete()
        self.run.view("extra", seed=9)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(va.main([self.run.root]), 0)
            self.assertEqual(va.main([self.run.root, "--strict"]), 1)

    def test_unexpected_name_is_not_echoed(self):
        self.run.complete()
        extras = ("private-client-name", "opening (1)", "extra2")
        for name in extras:
            self.run.view(name, seed=9)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(va.main([self.run.root, "--json", "--strict"]), 1)
        self.assertEqual(json.loads(out.getvalue())["warnings"], len(extras))
        for name in extras:
            self.assertNotIn(name, out.getvalue())
        self.assertIn(("views", "name"), self.run.checks("warning"))

    def test_deterministic(self):
        self.run.complete()
        self.assertEqual(va.audit(self.run.root).findings, va.audit(self.run.root).findings)


if __name__ == "__main__":
    unittest.main()
