"""Read-only preview of the original dusk seam proposal (tasks 422–424).

For comparison with a shader from before the production integration.
The current shader already implements the fade using explicit weather values.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SHADER = ROOT / 'unity/Assets/PragueDrive/Resources/Shaders/PragueSky.shader'
OLD = '                float edge = smoothstep(.88, 1.015, -ray.y*775/clamp(above, 12, 94));\n'
NEW = ('                // Dusk and night: fade the painted valley into the far-clip haze over a\n'
       '                // wider band (Tools/Architecture/ValleyView).\n'
       '                float edge = smoothstep(_PragueWeather >= 2 ? .40 : .88, 1.015, -ray.y*775/clamp(above, 12, 94));\n')
EDITS = ((SHADER, OLD, NEW),)


def plan(root=ROOT):
    out = []
    for path, old, new in EDITS:
        path = root / path.relative_to(ROOT)
        text = path.read_bytes().decode('utf-8')
        if '\r\n' in text:
            raise SystemExit(f'{path}: CRLF line endings, refusing')
        if new in text:
            raise SystemExit(f'{path}: already installed')
        n = text.count(old)
        if n != 1:
            raise SystemExit(f'{path}: anchor matched {n} times, expected 1')
        out.append((path, text.replace(old, new, 1)))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root', type=Path, default=ROOT)
    a = ap.parse_args(argv)
    for path, _ in plan(a.root):
        print('Original proposal matched ' + str(path))
    return 0


if __name__ == '__main__':
    sys.exit(main())
