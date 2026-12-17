"""Install the saloon rear-view lens (not applied in this PR).

    python3 -B unity/Tools/PlayerSaloon/RearView/install.py            # dry run: report anchors
    python3 -B unity/Tools/PlayerSaloon/RearView/install.py --apply    # edit and copy
    python3 -B unity/Tools/metadata.py --write                         # then add the two .meta files

Copies Runtime/PlanarMirrorLens.cs and Runtime/SaloonRearMirror.cs into
unity/Assets/PragueDrive/Cabin/ (refuses to overwrite) and makes four anchored
edits to CabinMirror.cs so its existing single-camera pass can take a lens
object, plus one line in each of the two check projects that compile
CabinMirror.cs (unity/Checks/Cabin, Tools/Cabin/ReverseView/fixture). The GT and crossover paths are unchanged: `lens` stays null for them.
Each anchor must match exactly once, or nothing is written. A second run and
CRLF files are refused. Base: main bc47eca.
"""
import argparse
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
CABIN = Path('unity/Assets/PragueDrive/Cabin')
TARGET = CABIN / 'CabinMirror.cs'
COPIES = ('PlanarMirrorLens.cs', 'SaloonRearMirror.cs')

CABIN_EDITS = [
    ("""            showFrustum = new Plane[6];
        }
""", """            showFrustum = new Plane[6];
        }

        // Saloon and any later flat interior mirror: same pass, own lens.
        PlanarMirrorLens lens;

        internal void ConfigureLens(MeshRenderer face, MeshRenderer bezel, MeshRenderer bodyWindows, PlanarMirrorLens mirrorLens)
        {
            ConfigureCrossover(face, bezel, bodyWindows);
            lens = mirrorLens;
        }
"""),
    ("""            int width = Crossover ? ReverseMirrorShape.Width : Width;
""", """            int width = lens != null ? lens.Width : Crossover ? ReverseMirrorShape.Width : Width;
"""),
    ("""            int height = Crossover ? ReverseMirrorShape.Height : Height;
""", """            int height = lens != null ? lens.Height : Crossover ? ReverseMirrorShape.Height : Height;
"""),
    ("""            if (Crossover)
            {
                ReverseMirrorShape.LensBasis(out var ahead, out _, out var up);
""", """            if (lens != null)
            {
                rear.fieldOfView = lens.VerticalFov;
                rear.nearClipPlane = lens.Near;
                mount.transform.SetLocalPositionAndRotation(Point(lens.VirtualEye),
                                                             Quaternion.LookRotation(Point(lens.Forward), Point(lens.Up)));
                var plane = lens.CameraClipPlane;
                rear.projectionMatrix = rear.CalculateObliqueMatrix(new Vector4(plane.X, plane.Y, plane.Z, plane.W));
            }
            else if (Crossover)
            {
                ReverseMirrorShape.LensBasis(out var ahead, out _, out var up);
"""),
]
PROJECTS = {
    Path('unity/Checks/Cabin/Cabin.csproj'): '../../Assets/PragueDrive/Cabin/',
    Path('unity/Tools/Cabin/ReverseView/fixture/Fixture.csproj'): '../../../../Assets/PragueDrive/Cabin/',
}
EDITS = {TARGET: CABIN_EDITS}
for _proj, _rel in PROJECTS.items():
    _line = f'    <Compile Include="{_rel}ReverseMirrorShape.cs" />\n'
    EDITS[_proj] = [(_line, _line + f'    <Compile Include="{_rel}PlanarMirrorLens.cs" />\n')]
MARK = 'PlanarMirrorLens'


def plan(root):
    out = {}
    for rel, edits in EDITS.items():
        data = (root / rel).read_bytes()
        if b'\r\n' in data:
            raise SystemExit(f'{rel}: CRLF line endings, refusing')
        text = data.decode('utf-8')
        if MARK in text:
            raise SystemExit(f'{rel}: already installed, refusing a second run')
        for old, _ in edits:
            n = text.count(old)
            if n != 1:
                raise SystemExit(f'{rel}: anchor matched {n} times, expected 1:\n{old}')
        for old, new in edits:
            text = text.replace(old, new, 1)
        out[rel] = text
    for name in COPIES:
        if (root / CABIN / name).exists():
            raise SystemExit(f'{CABIN / name} exists, refusing to overwrite')
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--root', default=str(ROOT))
    a = ap.parse_args()
    root = Path(a.root)
    texts = plan(root)
    for rel, edits in EDITS.items():
        print(f'{rel}: {len(edits)} anchor(s), each matched once')
    for name in COPIES:
        print(f'copy Runtime/{name} -> {CABIN / name}')
    if not a.apply:
        print('dry run: nothing written')
        return 0
    for rel, text in texts.items():
        (root / rel).write_text(text, encoding='utf-8', newline='\n')
    for name in COPIES:
        shutil.copyfile(HERE / 'Runtime' / name, root / CABIN / name)
    print('applied; run unity/Tools/metadata.py --write next')
    return 0


if __name__ == '__main__':
    sys.exit(main())
