#!/usr/bin/env python3
"""Apply the archived box study to a checkout of the original lamp shader.

Two text anchors, each must match exactly once, or nothing is written:
the comment line above ``BedsideLamp`` (the shadow function goes before
it) and the term's return line (the shadow multiplies the lit term).
A second run is refused. Default is a dry run; add ``--apply`` to write.

    python3 -B unity/Tools/Flats/LampOcclusion/install.py [--root DIR] [--apply]
"""
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SHADER = Path("unity/Assets/PragueDrive/Resources/Shaders/PragueRoom.hlsl")
BEFORE = "// Bedside lamp of the Anděl flat (Tools/Flats/CityLamp/light.py). Same\n"
RETURN = "    return half2(light * zone, zone);\n"
SHADE = "    light *= light > 0 ? BedsideShadow(p, n) : 1;\n"


def patched(text, block):
    if "BedsideVisibility" in text:
        raise SystemExit("refused: this checkout uses the baked bedside shadow mask")
    if "BedsideShadow" in text:
        raise SystemExit("already installed: BedsideShadow is present")
    if "\r\n" in text:
        raise SystemExit("refused: CRLF line endings")
    for anchor in (BEFORE, RETURN):
        count = text.count(anchor)
        if count != 1:
            raise SystemExit(f"anchor matched {count} times, expected 1: {anchor.strip()!r}")
    text = text.replace(BEFORE, block + "\n" + BEFORE)
    return text.replace(RETURN, SHADE + RETURN)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    cli.add_argument("--root", type=Path, default=HERE.parents[3])
    cli.add_argument("--apply", action="store_true")
    args = cli.parse_args(argv)
    path = args.root / SHADER
    block = (HERE / "occlusion.hlsl").read_text()
    new = patched(path.read_text(), block)
    if args.apply:
        path.write_text(new)
        print(f"wrote {path}")
    else:
        print(f"dry run: both anchors found once in {path}; {new.count(chr(10)) - path.read_text().count(chr(10))} lines would be added")
    return 0


if __name__ == "__main__":
    sys.exit(main())
