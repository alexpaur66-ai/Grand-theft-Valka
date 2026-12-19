#!/usr/bin/env python3
"""Summarise a locally produced Prague Drive smoke report (offline, stdlib only).

Input: the ``prague-smoke-<32 hex>-result.json`` file written by
unity/Assets/PragueDrive/Runtime/PragueSmokeRun.cs (``--prague-smoke <dir>``).
The parser follows that writer's ``Result`` class (status, reason, width,
height, runtimeErrors, openingVisibleMeshes, drivingVisibleMeshes, opening,
driving, drive, timing) and the evidence structs in PragueSmokeChecks.cs.

Printable output never contains file names, paths, machine identifiers or any
free-form text from the report: strings are reduced to known tokens.

Usage:
    python3 -I player_report.py REPORT.json [--compare OTHER.json]
"""
import json
import sys

MAX_BYTES = 64 * 1024  # same cap the Windows launcher applies
# Heuristic of this tool, not of the writer: fewer drive frames than this make
# median and p95 unreliable (the drive lasts 2.25 simulated seconds).
MIN_FRAMES = 30
INT32_MAX = 2**31 - 1
FLOAT32_MAX = 3.4028234663852886e38
FRAME_SAMPLES = 48 * 27

# Fixed failure codes written to Result.reason in PragueSmokeRun.cs. The
# exception fallback and unknown strings are never copied from the input.
FAILURE_REASONS = frozenset({
    "bootstrap_or_focus_timeout", "camera_image_blank_or_flat",
    "camera_unavailable", "controls_interrupted", "district_load_error",
    "crossover_interrupted", "crossover_timeout", "crossover_setup_failed",
    "crossover_switch_failed", "crossover_eye_failed", "crossover_walk_failed",
    "crossover_reentry_failed", "crossover_pause_failed", "crossover_photo_failed",
    "crossover_drive_failed", "crossover_recovery_failed",
    "saloon_switch_failed", "saloon_exit_failed", "saloon_entry_failed",
    "saloon_drive_failed", "saloon_return_failed",
    "drive_did_not_resume", "drive_interrupted", "drive_timeout",
    "driver_view_failed", "entry_failed", "error_pink_visible", "exit_failed",
    "explorer_open_failed", "explorer_pin_failed", "explorer_resume_failed",
    "gt_did_not_drive_forward", "gt_not_at_andel_start", "lost_focus",
    "map_advanced", "map_pause_failed", "map_return_failed", "moving_seat_out_of_sync",
    "opening_interrupted", "pedal_did_not_resume", "photo_composition_failed",
    "photo_restore_failed", "recovery_failed", "runtime_errors",
    "screenshot_encoding_failed", "screenshot_unavailable",
    "street_meshes_not_visible", "transition_timeout", "unexpected_opening_state",
    "visible_shader_unsupported", "walk_failed", "walking_input_moved_gt",
    "view_interrupted", "view_timeout", "view_setup_failed", "view_rain_unavailable",
    "view_rain_failed", "view_hill_failed", "view_night_failed", "view_morning_failed", "view_andel_failed", "view_layout_changed",
})

_INT = "int"
_NUM = "num"
FRAME_FIELDS = {"samples": _INT, "colorBins": _INT, "luminanceSpread": _INT,
                "errorPinkFraction": _NUM}
DRIVE_FIELDS = {"forwardMetres": _NUM, "lateralMetres": _NUM,
                "speedMetresPerSecond": _NUM, "simulatedSeconds": _NUM}
TIMING_FIELDS = {"frames": _INT, "medianMilliseconds": _NUM, "p95Milliseconds": _NUM,
                 "worstMilliseconds": _NUM, "framesOver50Milliseconds": _INT}
TOP_INTS = ("width", "height", "runtimeErrors", "openingVisibleMeshes",
            "drivingVisibleMeshes")
BLOCKS = {"opening": FRAME_FIELDS, "driving": FRAME_FIELDS,
          "drive": DRIVE_FIELDS, "timing": TIMING_FIELDS}


class ReportError(Exception):
    """The report cannot be used. The message never quotes report content."""


def _is_int(v):
    return type(v) is int and -INT32_MAX - 1 <= v <= INT32_MAX


def _is_num(v):
    return type(v) in (int, float) and -FLOAT32_MAX <= v <= FLOAT32_MAX


def _reject_constant(_name):
    raise ValueError("non-finite number")


def _unique_object(pairs):
    doc = dict(pairs)
    if len(doc) != len(pairs):
        raise ValueError("duplicate object key")
    return doc


def load_report(path):
    """Read and validate a report file. Raises ReportError."""
    try:
        with open(path, "rb") as handle:
            data = handle.read(MAX_BYTES + 1)
    except OSError:
        raise ReportError("report could not be read")
    return parse_report(data)


def parse_report(data):
    """Validate report bytes and return a plain summary dict."""
    if len(data) == 0:
        raise ReportError("report is empty")
    if len(data) > MAX_BYTES:
        raise ReportError("report is larger than 64 KB")
    try:
        doc = json.loads(data.decode("utf-8-sig"), parse_constant=_reject_constant,
                         object_pairs_hook=_unique_object)
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise ReportError("report is not valid JSON (possibly truncated)")
    if not isinstance(doc, dict):
        raise ReportError("report is not a JSON object")

    status = doc.get("status")
    if status not in ("pass", "fail"):
        raise ReportError("status is missing or not pass/fail")
    reason = doc.get("reason", "")
    if not isinstance(reason, str):
        raise ReportError("reason is not text")
    if reason == "":
        reason_token = None
    # Older two-car reports returned directly from the crossover to the GT.
    elif reason in FAILURE_REASONS or reason == "crossover_return_failed":
        reason_token = reason
    else:
        reason_token = "(unrecognised reason)"

    missing = [] if "reason" in doc else ["reason"]
    out = {"status": status, "reason": reason_token}

    for key in TOP_INTS:
        v = doc.get(key)
        if _is_int(v) and v >= 0:
            out[key] = v
        else:
            out[key] = None
            missing.append(key)

    for block, fields in BLOCKS.items():
        raw = doc.get(block)
        if not isinstance(raw, dict):
            out[block] = None
            missing.append(block)
            continue
        clean = {}
        bad = False
        for name, kind in fields.items():
            v = raw.get(name)
            ok = _is_int(v) if kind == _INT else _is_num(v)
            if not ok or (v < 0 and name not in ("lateralMetres", "forwardMetres",
                                                  "speedMetresPerSecond")):
                bad = True
                missing.append(block + "." + name)
            else:
                clean[name] = v
        out[block] = None if bad and not clean else clean
    # Unity serializes default structs when a check stops before collecting
    # this evidence. Keep those defaults out of the reported measurements.
    for block, indicator in (("opening", "samples"), ("driving", "samples"),
                             ("drive", "simulatedSeconds"), ("timing", "frames")):
        if _get(out, block, indicator) == 0:
            out[block] = None
            missing.append(block + "." + indicator + " (none recorded)")
    out["missing"] = missing
    out["pass_issues"] = _pass_issues(out)
    return out


def _fmt(value, spec="{}", unit=""):
    return "missing" if value is None else spec.format(value) + unit


def _get(summary, block, name):
    section = summary.get(block)
    return None if section is None else section.get(name)


def _pass_issues(summary):
    if summary["status"] != "pass" or summary["missing"]:
        return []
    issues = []
    if summary["reason"] is not None:
        issues.append("a passing report has a failure reason")
    if min(summary["width"], summary["height"]) < 64:
        issues.append("resolution is below the player check minimum")
    if summary["runtimeErrors"] != 0:
        issues.append("a passing run cannot have runtime errors")
    for name in ("opening", "driving"):
        frame = summary[name]
        if not (summary[name + "VisibleMeshes"] >= 8
                and frame["samples"] == FRAME_SAMPLES
                and 12 <= frame["colorBins"] <= 512
                and 24 <= frame["luminanceSpread"] <= 248
                and frame["errorPinkFraction"] < .01):
            issues.append(name + " frame does not meet the player checks")
    drive = summary["drive"]
    if not (3 <= drive["forwardMetres"] < 25 and abs(drive["lateralMetres"]) < 2
            and drive["speedMetresPerSecond"] >= 2 and drive["simulatedSeconds"] >= 2.25):
        issues.append("drive evidence does not meet the player checks")
    timing = summary["timing"]
    if not (timing["medianMilliseconds"] <= timing["p95Milliseconds"] <= timing["worstMilliseconds"]
            and timing["framesOver50Milliseconds"] <= timing["frames"]):
        issues.append("timing measurements disagree")
    return issues


def _passed(summary):
    return summary["status"] == "pass" and not (summary["missing"] or summary["pass_issues"])


def warnings_for(summary):
    notes = []
    if summary["status"] != "pass":
        notes.append("run did not pass")
    if summary["runtimeErrors"]:
        notes.append("player logged runtime errors")
    frames = _get(summary, "timing", "frames")
    if frames is None or frames < MIN_FRAMES:
        notes.append("insufficient frames for timing (need at least %d)" % MIN_FRAMES)
    if summary["missing"]:
        notes.append("evidence missing from report")
    notes.extend(summary["pass_issues"])
    return notes


def format_summary(summary, label="Run"):
    status = summary["status"].upper()
    if status == "PASS" and not _passed(summary):
        status = "INVALID (reported PASS)"
    lines = ["%s: %s" % (label, status)]
    lines.append("  reason:      %s" % (summary["reason"] or "none given"))
    lines.append("  resolution:  %s" % (
        "missing" if not (summary["width"] and summary["height"])
        else "%dx%d" % (summary["width"], summary["height"])))
    lines.append("  distance:    %s" % _fmt(_get(summary, "drive", "forwardMetres"), "{:.2f}", " m forward"))
    lines.append("  lateral:     %s" % _fmt(_get(summary, "drive", "lateralMetres"), "{:.2f}", " m"))
    lines.append("  speed:       %s" % _fmt(_get(summary, "drive", "speedMetresPerSecond"), "{:.2f}", " m/s"))
    lines.append("  frames:      %s" % _fmt(_get(summary, "timing", "frames")))
    lines.append("  median:      %s" % _fmt(_get(summary, "timing", "medianMilliseconds"), "{:.2f}", " ms"))
    lines.append("  p95:         %s" % _fmt(_get(summary, "timing", "p95Milliseconds"), "{:.2f}", " ms"))
    lines.append("  worst:       %s" % _fmt(_get(summary, "timing", "worstMilliseconds"), "{:.2f}", " ms"))
    lines.append("  slow frames: %s" % _fmt(_get(summary, "timing", "framesOver50Milliseconds"), "{}", " over 50 ms"))
    lines.append("  runtime errors: %s" % _fmt(summary["runtimeErrors"]))
    lines.append("  missing evidence: %s" % (", ".join(summary["missing"]) or "none"))
    for note in warnings_for(summary):
        lines.append("  WARNING: " + note)
    return "\n".join(lines)


def compare(a, b):
    """Return comparison lines (warnings first) for two summaries."""
    lines = ["Comparison (Run A vs Run B):"]
    res_a = (a["width"], a["height"])
    res_b = (b["width"], b["height"])
    timing_comparable = False
    if None in res_a or None in res_b:
        lines.append("  WARNING: resolution missing in at least one run; timings are not comparable")
    elif res_a != res_b:
        lines.append("  WARNING: different resolutions (%dx%d vs %dx%d); "
                     "timings are not comparable" % (res_a + res_b))
    else:
        timing_comparable = True
    for label, s in (("A", a), ("B", b)):
        if s["status"] != "pass":
            lines.append("  WARNING: Run %s failed; its numbers may be partial" % label)
        elif not _passed(s):
            lines.append("  WARNING: Run %s has incomplete or inconsistent evidence" % label)
        frames = _get(s, "timing", "frames")
        if frames is None or frames < MIN_FRAMES:
            lines.append("  WARNING: Run %s has insufficient frames (need at least %d)"
                         % (label, MIN_FRAMES))
            timing_comparable = False
    if not (_passed(a) and _passed(b)):
        return "\n".join(lines)
    for title, block, name, unit in (
            ("median", "timing", "medianMilliseconds", " ms"),
            ("p95", "timing", "p95Milliseconds", " ms"),
            ("slow frames", "timing", "framesOver50Milliseconds", ""),
            ("distance", "drive", "forwardMetres", " m"),
            ("speed", "drive", "speedMetresPerSecond", " m/s")):
        if block == "timing" and not timing_comparable:
            continue
        va, vb = a[block][name], b[block][name]
        lines.append("  %-12s %.2f -> %.2f%s (%+.2f)" % (title, va, vb, unit, vb - va))
    return "\n".join(lines)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    paths, other, i = [], None, 0
    while i < len(argv):
        if argv[i] == "--compare" and i + 1 < len(argv) and other is None:
            other = argv[i + 1]
            i += 2
        elif argv[i].startswith("-"):
            print("usage: player_report.py REPORT.json [--compare OTHER.json]", file=sys.stderr)
            return 2
        else:
            paths.append(argv[i])
            i += 1
    if len(paths) != 1:
        print("usage: player_report.py REPORT.json [--compare OTHER.json]", file=sys.stderr)
        return 2
    code = 0
    summaries = []
    for label, path in (("Run A", paths[0]), ("Run B", other)):
        if path is None:
            continue
        try:
            summary = load_report(path)
        except ReportError as error:
            print("%s: INVALID - %s" % (label, error))
            code = 1
            continue
        summaries.append(summary)
        print(format_summary(summary, label))
        if not _passed(summary):
            code = 1
    if other is not None and len(summaries) == 2:
        print(compare(*summaries))
    return code


if __name__ == "__main__":
    sys.exit(main())
