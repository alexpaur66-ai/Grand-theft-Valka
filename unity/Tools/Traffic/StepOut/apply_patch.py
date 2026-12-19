#!/usr/bin/env python3
"""Restore the pre-StepOut queue sources for the offline replay."""
import argparse
import difflib
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
ASSETS = Path("unity/Assets/PragueDrive")
TRAFFIC = ASSETS / "Traffic/StreetTraffic.cs"
TRAM = ASSETS / "Transit/StreetTram.cs"
OBSERVER = ASSETS / "Geography/WalkingObserver.cs"
FILES = (TRAFFIC, TRAM, OBSERVER)
PATCH = HERE / "hooks.diff"


class SourceMoved(Exception):
    """hooks.diff no longer reverses: later commits edited the same lines."""


MOVED = ("StepOut hooks.diff is already installed; later edits to the same lines of "
         "StreetTraffic.cs mean it can no longer be reversed, so nothing was compared")


def read_sources(root):
    return {rel: (root / rel).read_text(encoding="utf-8") for rel in FILES}


def baseline_sources():
    """Recover the exact post-QueueGaps sources, including the tram."""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for rel in FILES:
            dest = root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes((ROOT / rel).read_bytes())
        done = subprocess.run(["git", "apply", "--reverse", "--unidiff-zero", str(PATCH)],
                              cwd=root, capture_output=True, text=True)
        if done.returncode:
            raise SourceMoved(done.stderr.strip().splitlines()[0] if done.stderr.strip() else "")
        return read_sources(root)


def diff(before, after):
    return "".join(line for rel in FILES for line in difflib.unified_diff(
        before[rel].splitlines(keepends=True), after[rel].splitlines(keepends=True),
        f"a/{rel.as_posix()}", f"b/{rel.as_posix()}", n=0))


def comparison_source(text, name, suffix):
    if name == "StreetTram":
        begin = text.index("    // Where the coach stands")
        end = text.index("    // A right-hand service", begin)
        text = text[:begin] + text[end:]
    return re.sub(rf"\b{name}\b", name + suffix, text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--scratch", type=Path, help="write renamed queue traffic and transit classes")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write-diff", type=Path, metavar="BASELINE_ROOT",
                      help="regenerate hooks.diff against the supplied pre-StepOut source tree")
    args = parser.parse_args()
    after = read_sources(ROOT)
    try:
        before = read_sources(args.write_diff) if args.write_diff else baseline_sources()
    except SourceMoved as moved:
        print(MOVED + (f" ({moved})" if str(moved) else ""))
        sys.exit(0 if args.check else 1)
    if args.write_diff:
        PATCH.write_text(diff(before, after), encoding="utf-8")
    elif args.scratch:
        args.scratch.mkdir(parents=True, exist_ok=True)
        for rel in (TRAFFIC, TRAM):
            name = rel.stem
            (args.scratch / f"{name}Queue.cs").write_text(comparison_source(before[rel], name, "Queue"), encoding="utf-8")
    elif PATCH.read_text(encoding="utf-8") != diff(before, after):
        sys.exit("hooks.diff is stale. Run apply_patch.py --write-diff BASELINE_ROOT.")
    else:
        print("StepOut hooks.diff is current")


if __name__ == "__main__":
    main()
