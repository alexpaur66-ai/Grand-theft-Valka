#!/usr/bin/env python3
"""Read-only audit of the six PNGs from one Prague Drive Smoke run.

Run it on the fresh run directory that `PragueDrive.ps1 -Action Smoke
-CaptureViews` creates. It checks that one report and six captures share one
run ID, that every PNG is complete and well formed, that all six have the
report's dimensions and that no two views are accidentally identical.

It never writes, never uses the network and never prints paths or pixel
values. Findings name the view (`opening`, `driving`, `andel`, `rain-seat`,
`hill-dusk`, `andel-night`) and the check only. It says nothing about artistic quality.
Python 3 standard library only.
"""
import argparse
import hashlib
import json
import os
import re
import stat
import struct
import sys
import zlib

VIEWS = ("opening", "driving", "andel", "rain-seat", "hill-dusk", "andel-night")
RUN = re.compile(r"prague-smoke-([0-9a-f]{32})-")
REPORT = re.compile(r"^prague-smoke-([0-9a-f]{32})-result\.json$")
PNG = re.compile(r"^prague-smoke-([0-9a-f]{32})-([a-z-]+)\.png$")
SIGNATURE = b"\x89PNG\r\n\x1a\n"
IEND = b"\x00\x00\x00\x00IEND\xaeB`\x82"

# Input limits. The report mirrors the 64 KB limit in scripts/windows/Smoke.ps1.
MAX_REPORT = 64 * 1024
MAX_PNG = 96 * 1024 * 1024
MAX_SIDE = 7680
MAX_PIXELS = 7680 * 4320
MAX_ENTRIES = 64
MAX_CHUNKS = 100_000

# Views whose block means differ by less than this (0-255 luminance) are
# reported as a warning: close enough to look the same, not proven identical.
NEAR = 1.5
GRID = (64, 36)


class Report:
    def __init__(self):
        self.findings = []

    def add(self, status, subject, check, evidence):
        self.findings.append({"status": status, "subject": subject,
                              "check": check, "evidence": evidence})

    def error(self, subject, check, evidence):
        self.add("error", subject, check, evidence)

    def warning(self, subject, check, evidence):
        self.add("warning", subject, check, evidence)

    def ok(self, subject, check, evidence):
        self.add("ok", subject, check, evidence)

    @property
    def errors(self):
        return sum(f["status"] == "error" for f in self.findings)

    @property
    def warnings(self):
        return sum(f["status"] == "warning" for f in self.findings)


class Bad(Exception):
    """A file failed a format check. The message never holds a path."""


def _read_regular(path, limit):
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        info = os.lstat(path)
    except OSError:
        raise Bad("cannot be accessed")
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise Bad("is not a regular file")
    if info.st_size > limit:
        raise Bad(f"is larger than the {limit} byte limit")
    try:
        fd = os.open(path, flags)
    except OSError:
        raise Bad("cannot be opened")
    try:
        with os.fdopen(fd, "rb") as f:
            data = f.read(limit + 1)
    except OSError:
        raise Bad("cannot be read")
    if len(data) > limit:
        raise Bad(f"is larger than the {limit} byte limit")
    return data


def parse_png(data):
    """Return (width, height, channels, filtered scanlines) or raise Bad."""
    if len(data) <= len(SIGNATURE) or not data.startswith(SIGNATURE):
        raise Bad("not a PNG")
    if not data.endswith(IEND):
        raise Bad("incomplete: no IEND chunk at the end")
    pos, header, idat, seen, chunks = 8, None, [], [], 0
    while pos < len(data):
        if len(data) - pos < 12:
            raise Bad("incomplete: truncated chunk")
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        end = pos + 12 + length
        if length > 0x7FFFFFFF or end > len(data):
            raise Bad("incomplete: chunk runs past the end of the file")
        body = data[pos + 8:pos + 8 + length]
        crc = struct.unpack(">I", data[end - 4:end])[0]
        if zlib.crc32(kind + body) & 0xFFFFFFFF != crc:
            raise Bad("damaged: chunk checksum mismatch")
        chunks += 1
        if chunks > MAX_CHUNKS:
            raise Bad("too many chunks")
        if not seen and kind != b"IHDR":
            raise Bad("first chunk is not IHDR")
        if kind == b"IHDR":
            if seen or length != 13:
                raise Bad("invalid IHDR")
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            if seen and seen[-1] != b"IDAT" and b"IDAT" in seen:
                raise Bad("IDAT chunks are not consecutive")
            idat.append(body)
        elif kind == b"IEND":
            if end != len(data):
                raise Bad("data after IEND")
        seen.append(kind)
        pos = end
    if not idat:
        raise Bad("incomplete: no image data")
    width, height, depth, color, method, filt, interlace = header
    if not (0 < width <= MAX_SIDE and 0 < height <= MAX_SIDE) or width * height > MAX_PIXELS:
        raise Bad(f"dimensions {width}x{height} are outside the {MAX_SIDE} px, {MAX_PIXELS} pixel limit")
    if depth != 8 or color not in (2, 6) or method or filt or interlace:
        raise Bad("unsupported format: expected 8-bit RGB or RGBA without interlace")
    channels = 3 if color == 2 else 4
    stride = width * channels
    expected = height * (stride + 1)
    inflater = zlib.decompressobj()
    try:
        raw = inflater.decompress(b"".join(idat), expected + 1)
        if len(raw) <= expected:
            raw += inflater.flush()
    except zlib.error:
        raise Bad("damaged: image data does not decompress")
    if len(raw) != expected or not inflater.eof or inflater.unconsumed_tail:
        raise Bad("incomplete: image data has the wrong length")
    return width, height, channels, raw


def unfilter(width, height, channels, raw):
    """Undo PNG scanline filters. Returns one bytes object per row."""
    stride = width * channels
    prior = bytes(stride)
    rows = []
    pos = 0
    for _ in range(height):
        kind = raw[pos]
        line = bytearray(raw[pos + 1:pos + 1 + stride])
        pos += stride + 1
        if kind == 0:
            pass
        elif kind == 1:
            for i in range(channels, stride):
                line[i] = (line[i] + line[i - channels]) & 255
        elif kind == 2:
            line = bytearray(bytes(a + b & 255 for a, b in zip(line, prior)))
        elif kind == 3:
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                line[i] = (line[i] + ((left + prior[i]) >> 1)) & 255
        elif kind == 4:
            for i in range(stride):
                if i >= channels:
                    a, c = line[i - channels], prior[i - channels]
                else:
                    a = c = 0
                b = prior[i]
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                line[i] = (line[i] + pred) & 255
        else:
            raise Bad("damaged: unknown scanline filter")
        prior = bytes(line)
        rows.append(prior)
    return rows


def fingerprint(width, height, channels, rows):
    """Exact colour hash (alpha ignored) and a coarse luminance grid."""
    digest = hashlib.sha256(struct.pack(">II", width, height))
    gx, gy = GRID
    sums = [0] * (gx * gy)
    counts = [0] * (gx * gy)
    for y, row in enumerate(rows):
        if channels == 4:
            rgb = bytes(v for i, v in enumerate(row) if i % 4 != 3)
        else:
            rgb = row
        digest.update(rgb)
        by = y * gy // height
        r, g, b = rgb[0::3], rgb[1::3], rgb[2::3]
        for bx in range(gx):
            x0, x1 = bx * width // gx, (bx + 1) * width // gx
            if x1 <= x0:
                continue
            total = 54 * sum(r[x0:x1]) + 183 * sum(g[x0:x1]) + 19 * sum(b[x0:x1])
            sums[by * gx + bx] += total
            counts[by * gx + bx] += x1 - x0
    grid = [s / (256 * c) if c else 0.0 for s, c in zip(sums, counts)]
    return digest.hexdigest(), grid


def _listdir(report, directory):
    try:
        info = os.lstat(directory)
    except OSError:
        report.error("run", "directory", "cannot be accessed")
        return None
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        report.error("run", "directory", "is not a directory or is a link")
        return None
    try:
        names = sorted(os.listdir(directory))
    except OSError:
        report.error("run", "directory", "cannot be listed")
        return None
    if len(names) > MAX_ENTRIES:
        report.error("run", "directory", f"holds more than {MAX_ENTRIES} entries; use the run's own folder")
        return None
    return names


def audit(directory):
    report = Report()
    names = _listdir(report, directory)
    if names is None:
        return report

    reports = [n for n in names if REPORT.match(n)]
    runs = {m.group(1) for m in (RUN.match(n) for n in names) if m}
    if len(reports) != 1:
        report.error("run", "report", f"expected one smoke report, found {len(reports)}")
    if len(runs) > 1:
        report.error("run", "run id", f"files from {len(runs)} different runs are mixed in one folder")
    run = REPORT.match(reports[0]).group(1) if len(reports) == 1 else None
    if run and len(runs) == 1:
        report.ok("run", "run id", "the report and all prague-smoke files share one run ID")

    expected = None
    if run:
        try:
            body = _read_regular(os.path.join(directory, reports[0]), MAX_REPORT)
            result = json.loads(body.decode("utf-8-sig"))
            if not isinstance(result, dict):
                raise ValueError
        except Bad as bad:
            report.error("report", "file", str(bad))
            result = None
        except (ValueError, RecursionError):
            report.error("report", "json", "not a JSON object")
            result = None
        if result is not None:
            status = result.get("status")
            if status == "pass":
                report.ok("report", "status", "pass")
            else:
                report.error("report", "status", "the player did not report a pass")
            w, h = result.get("width"), result.get("height")
            if (isinstance(w, int) and isinstance(h, int) and not isinstance(w, bool)
                    and not isinstance(h, bool) and w > 0 and h > 0):
                expected = (w, h)
            else:
                report.error("report", "dimensions", "width and height are missing or invalid")

    known = set()
    for name in names:
        m = PNG.match(name)
        if m and m.group(2) in VIEWS:
            known.add(name)
        elif name.lower().startswith("prague-smoke-") and name.lower().endswith(".png"):
            # Never echo the unexpected suffix: it is untrusted and may be private.
            report.warning("views", "name", "a capture with an unexpected view name; not audited")

    prints = {}
    for view in VIEWS:
        matches = sorted(n for n in known if PNG.match(n).group(2) == view)
        if not matches:
            report.error(view, "present", "missing")
            continue
        if len(matches) > 1:
            report.error(view, "present", f"{len(matches)} files with this view name")
            continue
        if run and PNG.match(matches[0]).group(1) != run:
            report.error(view, "run id", "does not match the report's run ID")
        try:
            data = _read_regular(os.path.join(directory, matches[0]), MAX_PNG)
            width, height, channels, raw = parse_png(data)
            rows = unfilter(width, height, channels, raw)
        except Bad as bad:
            report.error(view, "png", str(bad))
            continue
        report.ok(view, "png", f"complete, {width}x{height}, {'RGBA' if channels == 4 else 'RGB'}")
        if expected and (width, height) != expected:
            report.error(view, "dimensions",
                         f"{width}x{height} differs from the report's {expected[0]}x{expected[1]}")
        prints[view] = (width, height) + fingerprint(width, height, channels, rows)

    sizes = {(w, h) for w, h, _, _ in prints.values()}
    if len(sizes) > 1:
        report.error("views", "dimensions", "the captures do not share one size")
    elif sizes and len(prints) == len(VIEWS):
        report.ok("views", "dimensions", "all six share one size")

    done = list(prints)
    for i, a in enumerate(done):
        for b in done[i + 1:]:
            wa, ha, da, ga = prints[a]
            wb, hb, db, gb = prints[b]
            if (wa, ha) != (wb, hb):
                continue
            if da == db:
                report.error(f"{a}+{b}", "identical", "the two views have identical pixels")
                continue
            diff = sum(abs(x - y) for x, y in zip(ga, gb)) / len(ga)
            if diff < NEAR:
                report.warning(f"{a}+{b}", "near identical",
                               f"mean block luminance difference {diff:.2f} is below {NEAR}")
    return report


def format_text(report):
    lines = [f"{f['status']:<7} {f['subject']:<20} {f['check']:<15} {f['evidence']}"
             for f in report.findings]
    lines.append(f"{report.errors} error(s), {report.warnings} warning(s)")
    return "\n".join(lines)


class AuditParser(argparse.ArgumentParser):
    def error(self, message):
        # argparse's default error can include parts of an unquoted private path.
        self.print_usage(sys.stderr)
        self.exit(2, "Invalid arguments. Quote the run directory if it contains spaces.\n")


def main(argv=None):
    parser = AuditParser(prog="view_audit.py", description=__doc__.split("\n")[0])
    parser.add_argument("run_directory", help="one 'Prague Drive smoke <id>' folder")
    parser.add_argument("--json", action="store_true", help="print findings as JSON")
    parser.add_argument("--strict", action="store_true", help="fail on warnings too")
    args = parser.parse_args(argv)
    report = audit(args.run_directory)
    if args.json:
        print(json.dumps({"findings": report.findings, "errors": report.errors,
                          "warnings": report.warnings}, indent=2))
    else:
        print(format_text(report))
    return 1 if report.errors or (args.strict and report.warnings) else 0


if __name__ == "__main__":
    sys.exit(main())
