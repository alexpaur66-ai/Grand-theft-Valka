#!/usr/bin/env python3
"""Reproduce the traffic queue patch or restore the baseline for headless replay."""
import argparse
import difflib
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[4]
RELATIVE = Path("unity/Assets/PragueDrive/Traffic/StreetTraffic.cs")
SOURCE = ROOT / RELATIVE
PATCH = Path(__file__).with_name("hooks.diff")


def baseline(path):
    """Restore the pre-queue source without touching the production tree."""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        copy = root / RELATIVE
        copy.parent.mkdir(parents=True)
        copy.write_bytes(path.read_bytes())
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
    mode.add_argument("--scratch", type=Path, help="write StreetTrafficBaseline.cs for replay")
    mode.add_argument("--diff", action="store_true")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write-diff", type=Path, metavar="BASELINE_CS",
                      help="rebuild hooks.diff from the supplied pre-queue StreetTraffic.cs")
    args = parser.parse_args()
    after = SOURCE.read_text(encoding="utf-8")
    if args.write_diff:
        before = args.write_diff.read_text(encoding="utf-8")
        PATCH.write_text(diff(before, after), encoding="utf-8")
        return

    before = baseline(SOURCE)
    if args.scratch:
        name, count = "StreetTrafficBaseline", before.count("sealed class StreetTraffic\n")
        if count != 1 or before.count("public StreetTraffic(") != 1:
            sys.exit("Cannot rename the restored traffic class.")
        restored = before.replace("sealed class StreetTraffic\n", f"sealed class {name}\n").replace(
            "public StreetTraffic(", f"public {name}(")
        args.scratch.mkdir(parents=True, exist_ok=True)
        (args.scratch / f"{name}.cs").write_text(restored, encoding="utf-8")
    elif args.diff:
        sys.stdout.write(diff(before, after))
    elif PATCH.read_text(encoding="utf-8") != diff(before, after):
        sys.exit("hooks.diff is stale. Run apply_patch.py --write-diff BASELINE_CS.")
    else:
        print("hooks.diff is current")


if __name__ == "__main__":
    main()
