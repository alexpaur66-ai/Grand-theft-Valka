"""Anchored scratch installer: move the runtime, map and QA side of the east bound from x 336 to x 408.

Not applied in this PR. The production edit of ``surfaces.OUTER`` is the
integrator's; this installer refuses to run unless OUTER is already 408 (or
``--with-outer`` is given, for a scratch rehearsal only).

Every edit replaces one exact line (or block of lines) that must occur exactly once. Nothing is
written unless every anchor matches. A second run, CRLF files and missing
anchors are refused. Default is a dry run.

    python3 -I unity/Tools/Smichov/ReturnBounds/install.py --repo <checkout> [--apply] [--with-outer]
"""
import argparse
import sys
from pathlib import Path

OLD_OUTER = 'OUTER = (-432, -2160, 336, 192)'
NEW_OUTER = 'OUTER = (-432, -2160, 408, 192)'

# (group, path, old line, new line). Each old line must occur exactly once.
EDITS = [
    ('runtime', 'unity/Assets/PragueDrive/Geography/FreeDriveMap.cs',
     '        public const float West = -432, East = 336, North = 192, South = -2160;',
     '        public const float West = -432, East = 408, North = 192, South = -2160;'),
    ('runtime', 'unity/Assets/PragueDrive/Resources/Shaders/PragueSurface.shader',
     '                    float2 uv = (pos.xz + float2(432, 2160)) / float2(768, 2352);',
     '                    float2 uv = (pos.xz + float2(432, 2160)) / float2(840, 2352);'),
    # 3.6 m coarse lattice over 840 x 2352 m is 235 x 655 = 153,925 cells.
    ('runtime', 'unity/Assets/PragueDrive/FootRoute/DistrictRoute.cs',
     '        const int MaxCells = 220*660, MaxPoints = 384;',
     '        const int MaxCells = 240*660, MaxPoints = 384;'),
    # Keep 0.5 m per texel so every old StreetMask texel centre stays where it was.
    ('bake', 'unity/Tools/Smichov/lightmap.py',
     'W, H = 1536, 4096',
     'W, H = 1680, 4096'),
    # The noise fields were drawn at the full map shape, so any width change
    # reshuffled wear and moisture over the whole district. Draw the original
    # 768 m block first from the same stream, and the east strip separately.
    ('bake', 'unity/Tools/Smichov/lightmap.py',
     '    def field(metres):\n'
     '        return expand(rng.standard_normal((int((NORTH-SOUTH)/metres),int((EAST-WEST)/metres)),dtype=np.float32))',
     '    east=np.random.default_rng(74237)\n'
     '    def field(metres):\n'
     '        # Original 768 m block from the original stream, then the strip east of x 336.\n'
     '        rows=int((NORTH-SOUTH)/metres)\n'
     '        block=expand(rng.standard_normal((rows,int(768/metres)),dtype=np.float32),(1536,H))\n'
     '        strip=expand(east.standard_normal((rows,max(1,int((EAST-336)/metres))),dtype=np.float32),(W-1536,H))\n'
     '        return np.hstack([block,strip])'),
    ('tools', 'unity/Tools/TramRide/tram_ride.py',
     'WEST, EAST, NORTH, SOUTH = -432, 336, 192, -2160',
     'WEST, EAST, NORTH, SOUTH = -432, 408, 192, -2160'),
    ('tools', 'unity/Tools/ParkingMemory/parking_memory.py',
     'WEST, EAST, NORTH, SOUTH = -432.0, 336.0, 192.0, -2160.0',
     'WEST, EAST, NORTH, SOUTH = -432.0, 408.0, 192.0, -2160.0'),
    ('tools', 'unity/Tools/BenchStudy/bench_study.py',
     'WEST, EAST, NORTH, SOUTH = -432., 336., 192., -2160.   # FreeDriveMap.cs',
     'WEST, EAST, NORTH, SOUTH = -432., 408., 192., -2160.   # FreeDriveMap.cs'),
    ('tools', 'unity/Tools/PhotoWalk/photowalk.py',
     'WEST, EAST, NORTH, SOUTH = -432., 336., 192., -2160.',
     'WEST, EAST, NORTH, SOUTH = -432., 408., 192., -2160.'),
    ('checks', 'unity/Checks/MapView/Program.cs',
     '        var c = Make(768, 2352); // exactly the map size',
     '        var c = Make(840, 2352); // exactly the map size'),
    ('checks', 'unity/Checks/MapView/Program.cs',
     '        Near(c.PixelsPerMetre, 200f / 768, 1e-5f);',
     '        Near(c.PixelsPerMetre, 200f / 840, 1e-5f);'),
    ('checks', 'unity/Checks/MapView/Program.cs',
     '        var c = Make(768, 2352);',
     '        var c = Make(840, 2352);'),
    ('checks', 'unity/Checks/MapView/Program.cs',
     '        Near(px, 768); Near(py, 2352); // south-east is bottom-right',
     '        Near(px, 840); Near(py, 2352); // south-east is bottom-right'),
    ('checks', 'unity/Checks/MapView/Program.cs',
     '        Near(px, 768); Near(py, 0);',
     '        Near(px, 840); Near(py, 0);'),
    ('checks', 'unity/Checks/MapView/Program.cs',
     '        Check(c.IsFitted, "stays fitted"); Near(c.PixelsPerMetre, Math.Min(400f / 768, 1200f / 2352), 1e-5f);',
     '        Check(c.IsFitted, "stays fitted"); Near(c.PixelsPerMetre, Math.Min(400f / 840, 1200f / 2352), 1e-5f);'),
    ('checks', 'unity/Checks/MapView/Program.cs',
     '        float atlasWidth = 601f * 768 / 2352;',
     '        float atlasWidth = 601f * 840 / 2352;'),
]
SURFACES = 'unity/Tools/Smichov/surfaces.py'


def plan(repo, with_outer):
    edits = list(EDITS)
    outer = (repo / SURFACES).read_text(encoding='utf-8')
    if with_outer:
        edits.insert(0, ('outer', SURFACES, OLD_OUTER, NEW_OUTER))
    elif outer.splitlines().count(NEW_OUTER) != 1:
        raise SystemExit(f'{SURFACES}: OUTER is not 408 yet; apply the integrator edit first '
                         '(or pass --with-outer in a scratch copy)')
    texts = {}
    for _, path, old, new in edits:
        if path not in texts:
            raw = (repo / path).read_bytes()
            if b'\r\n' in raw:
                raise SystemExit(f'{path}: CRLF line endings refused')
            texts[path] = raw.decode('utf-8')
        lines = texts[path].split('\n')
        if '\n' in old:
            n = texts[path].count(old)
            if n == 0 and new in texts[path]:
                raise SystemExit(f'{path}: already installed')
            if n != 1:
                raise SystemExit(f'{path}: anchor block found {n} times, expected 1')
            texts[path] = texts[path].replace(old, new)
            continue
        if lines.count(new) and not lines.count(old):
            raise SystemExit(f'{path}: already installed')
        if lines.count(old) != 1:
            raise SystemExit(f'{path}: anchor found {lines.count(old)} times, expected 1: {old.strip()}')
        lines[lines.index(old)] = new
        texts[path] = '\n'.join(lines)
    return edits, texts


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default='.')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--with-outer', action='store_true')
    args = ap.parse_args(argv)
    repo = Path(args.repo).resolve()
    edits, texts = plan(repo, args.with_outer)
    for path, text in texts.items():
        print(('write ' if args.apply else 'would write ') + path)
        if args.apply:
            (repo / path).write_bytes(text.encode('utf-8'))
    print(f'{len(edits)} anchored edits in {len(texts)} files')
    return 0


if __name__ == '__main__':
    sys.exit(main())
