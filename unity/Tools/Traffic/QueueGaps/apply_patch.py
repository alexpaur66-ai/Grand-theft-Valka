#!/usr/bin/env python3
"""Reproduce the traffic queue patch or restore the baseline for headless replay."""
import argparse
import difflib
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

RELATIVE = Path("unity/Assets/PragueDrive/Traffic/StreetTraffic.cs")
PATCH = Path(__file__).resolve().with_name("hooks.diff")


def baseline(source):
    """Restore the pre-queue source without touching the production tree."""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        copy = root / RELATIVE
        copy.parent.mkdir(parents=True)
        copy.write_text(source, encoding="utf-8")
        subprocess.run(["git", "apply", "--reverse", "--unidiff-zero", str(PATCH)],
                       cwd=root, check=True)
        return copy.read_text(encoding="utf-8")


def diff(before, after):
    return "".join(difflib.unified_diff(
        before.splitlines(keepends=True), after.splitlines(keepends=True),
        "a/" + RELATIVE.as_posix(), "b/" + RELATIVE.as_posix(), n=0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--scratch", type=Path, help="write the original and queue-only classes for replay")
    mode.add_argument("--diff", action="store_true")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write-diff", type=Path, metavar="BASELINE_CS",
                      help="rebuild hooks.diff from the supplied pre-queue StreetTraffic.cs")
    args = parser.parse_args()
    stepout = runpy.run_path(str(PATCH.parent.parent / "StepOut" / "apply_patch.py"))
    try:
        queued = stepout["baseline_sources"]()
    except stepout["SourceMoved"] as moved:
        # The post-QueueGaps sources come from reversing StepOut's hooks.diff.
        print("QueueGaps hooks.diff is already installed; " + stepout["MOVED"].split("; ", 1)[1])
        sys.exit(0 if args.check else 1)
    compare = stepout["comparison_source"]
    after = queued[RELATIVE]
    if args.write_diff:
        before = args.write_diff.read_text(encoding="utf-8")
        PATCH.write_text(diff(before, after), encoding="utf-8")
        return

    before = baseline(after)
    if args.scratch:
        args.scratch.mkdir(parents=True, exist_ok=True)
        versions = [("StreetTraffic", "Baseline", before), ("StreetTraffic", "Queued", after),
                    ("StreetTram", "Queue", queued[stepout["TRAM"]])]
        for name, suffix, source in versions:
            (args.scratch / f"{name}{suffix}.cs").write_text(compare(source, name, suffix), encoding="utf-8")
    elif args.diff:
        sys.stdout.write(diff(before, after))
    elif PATCH.read_text(encoding="utf-8") != diff(before, after):
        sys.exit("hooks.diff is stale. Run apply_patch.py --write-diff BASELINE_CS.")
    else:
        print("hooks.diff is current")


if __name__ == "__main__":
    main()
