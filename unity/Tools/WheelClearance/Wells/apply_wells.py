"""Tasks 260-262: the wheel-well edit to the shared GT generator, as anchored
text replacements. Each anchor must occur exactly once in the named file, so
the script refuses to apply to a source that has drifted from the one measured.

    python3 -I unity/Tools/WheelClearance/Wells/apply_wells.py ROOT
    python3 -I unity/Tools/WheelClearance/Wells/apply_wells.py ROOT --reverse --check

ROOT points to a scratch copy for reproducing the original fit. --reverse
restores the pre-fit source. Browser coordinates place the front axle at
z = -1.24 m and x outward from the centre line.
"""
import argparse
import difflib
from pathlib import Path

COUPE = 'src/coupe.js'
TUB = 'unity/Tools/Car/door-aperture.mjs'

EDITS = [
    # 1. Front inner liner 10.3 cm inboard (outer face 0.5825 -> 0.4795 m) so
    #    the inner shoulder clears it at full lock. Rear liner unchanged.
    (COUPE, 'Front liner',
     "      trim.box(black,[side*.57,.41,axle*AXLE],[.025,.607,.739])\n",
     "      trim.box(black,[side*(axle<0?.467:.57),.41,axle*AXLE],[.025,.607,.739])\n"),
    # 2. Arch roof liner: meet the moved front liner, and rise 2 cm towards its
    #    inner edge (a well slightly larger than the lip) so a fully steered,
    #    fully compressed tyre stays under it. The lip itself keeps CUTOUT.
    (COUPE, 'Arch roof liner',
     "        const [x,y,z]=arc(samples[i],CUTOUT)\n"
     "        return [lerp(x+side*.008,side*.56,v),y,z]\n",
     "        const [,y,z]=arc(samples[i],CUTOUT+.02*v)\n"
     "        const [lip]=arc(samples[i],CUTOUT)\n"
     "        return [lerp(lip+side*.008,side*(axle<0?.455:.56),v),y,z]\n"),
    # 3. Underfloor: full-length undertray from |x| 0.612 to 0.48 m. The wide
    #    sill floor between the wells (1.577 m) and the end pans are unchanged.
    (COUPE, 'Undertray',
     "  trim.box(black,[0,.198,0],[1.224,.096,3.55])\n",
     "  trim.box(black,[0,.198,0],[.96,.096,3.55])\n"),
    # 4. Rear at-rest intrusion, part 1: the upholstered side panel ran to
    #    z 1.226, through the rear well. End it at the rear liner (z 0.8705),
    #    keeping its front end and its -0.031 rad lean exactly in place.
    (COUPE, 'Cabin side panel',
     "    trim.box(leather,[side*.728,.566,.24],[.048,.431,1.971],0,[-.031,0,0])\n",
     "    trim.box(leather,[side*.728,.5605,.0626],[.048,.431,1.616],0,[-.031,0,0])\n"),
    # 5. Front and rear at-rest intrusions: the baked cabin tub (floor plate and
    #    both end blocks, |x| 0.6905) reached into both wells. Inside each
    #    liner's z range keep it inboard of that liner's inner face.
    (TUB, 'Cabin tub',
     "  function tubSection(front, rear, bottom, top) {\n"
     "    box(black, [0, (bottom + top) / 2, (front + rear) / 2], [width, top - bottom, rear - front])\n"
     "  }\n",
     "  // Inside the wheel wells (axle +-0.3695 m) stay inboard of the arch liners.\n"
     "  const wells = [[-Infinity, -.8705, .452], [-.8705, .8705, width / 2], [.8705, Infinity, .555]]\n"
     "  function tubSection(front, rear, bottom, top) {\n"
     "    for (const [from, to, half] of wells) {\n"
     "      const a = Math.max(front, from), b = Math.min(rear, to)\n"
     "      if (b > a) box(black, [0, (bottom + top) / 2, (a + b) / 2], [2 * half, top - bottom, b - a])\n"
     "    }\n"
     "  }\n"),
]


def transformed(root, reverse=False):
    root = Path(root)
    texts = {}
    for path, name, old, new in EDITS:
        if reverse:
            old, new = new, old
        if path not in texts:
            texts[path] = (root / path).read_text(encoding='utf8')
        count = texts[path].count(old)
        if count != 1:
            raise SystemExit(f'{name}: anchor found {count} times in {path} (expected 1)')
        texts[path] = texts[path].replace(old, new)
    return texts


def apply(root, check=False, reverse=False):
    texts = transformed(root, reverse)
    if not check:
        for path, text in texts.items():
            (Path(root) / path).write_text(text, encoding='utf8')
    return [name for _, name, _, _ in EDITS]


def diff(root, fitted=False):
    # Forward zero-context diff between the original and the fitted source.
    root = Path(root)
    out = []
    for path, edited in transformed(root, reverse=fitted).items():
        original = (root / path).read_text(encoding='utf8')
        if fitted:
            original, edited = edited, original
        out.extend(difflib.unified_diff(original.splitlines(True), edited.splitlines(True),
                                       'a/' + path, 'b/' + path, n=0))
    return ''.join(out)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('root')
    ap.add_argument('--check', action='store_true', help='validate anchors only')
    ap.add_argument('--reverse', action='store_true', help='operate on the fitted source')
    ap.add_argument('--diff', action='store_true', help='print the forward zero-context diff')
    args = ap.parse_args()
    if args.diff:
        print(diff(args.root, fitted=args.reverse), end='')
    else:
        names = apply(args.root, args.check, args.reverse)
        status = 'anchors ok' if args.check else 'restored' if args.reverse else 'applied'
        print(status + ': ' + ', '.join(names))
