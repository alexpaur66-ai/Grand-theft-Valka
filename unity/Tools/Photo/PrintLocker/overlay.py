"""Bake the compact retrofit in panel-local space. The Terminal pack is read-only."""
import argparse
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
UNITY = HERE.parents[2]
sys.path.insert(0, str(UNITY / 'Tools/Smichov'))
from fixtures import Scene
from geometry import write_pack

PACK = UNITY / 'Assets/PragueDrive/Resources/Flats/PrintLocker.bytes'


def piece(part, draw):
    scene = Scene(None)
    scene.origin(0, 0, 0, 0, 0)
    draw(scene)
    for mesh in scene.batches.values():
        yield dict(mesh, name=f'Print locker {part}', part=part, smoothness=.31, metallic=.10)


def housing(scene):
    # The existing control plate ends at Z=-.0385. All retrofit parts
    # stay in front of it and behind Z=0, the existing PG01 front limit.
    scene.box(0, .905, -.030, .178, .103, .007, '252e2c')
    for x in (-.085, .085):
        scene.box(x, .941, -.011, .015, .188, .014, '525f56')
    scene.box(0, .827, -.010, .156, .061, .013, '515f56')
    scene.box(0, .850, -.012, .156, .012, .017, '6b7770')
    scene.box(0, 1.000, -.0035, .155, .099, .003, '5d6b61')
    scene.box(0, .952, -.004, .153, .007, .004, '9a9d82')

    # A small framed photograph glyph on the cover, legible without text.
    for y in (.987, 1.015):
        scene.box(-.017, y, -.0018, .040, .0024, .0015, 'd0ceae')
    for x in (-.036, .002):
        scene.box(x, 1.001, -.0018, .0024, .028, .0015, 'd0ceae')
    scene.face([(-.032, .992, -.0007), (-.003, .992, -.0007), (-.016, 1.005, -.0007)], 'd0ceae')
    scene.box(-.027, 1.008, -.0018, .004, .004, .0015, 'd0ceae')


def shutter(scene):
    scene.box(0, .904, -.010, .150, .087, .006, '68776e')
    scene.box(0, .886, -.005, .085, .003, .002, 'a3a894')


def photo(scene):
    x, y, z = .050, .031, -.017
    scene.face([(-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)], 'ffffff')


def indicator(scene):
    scene.box(.044, 1.001, -.0013, .013, .008, .0016, 'a6b99d', 'unlit')


def meshes():
    yield from piece('housing', housing)
    yield from piece('cover', shutter)
    yield from piece('paper', lambda scene: scene.box(0, 0, -.020, .114, .072, .0014, 'eae2ca'))
    for mesh in piece('image', photo):
        yield dict(mesh, uvs=[(1, 0), (0, 0), (0, 1), (1, 1)], smoothness=.18, metallic=0)
    yield from piece('status', indicator)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.check:
        with tempfile.TemporaryDirectory(prefix='prague-locker-overlay-') as scratch:
            copy = Path(scratch) / PACK.name
            write_pack(copy, list(meshes()))
            if not PACK.exists() or PACK.read_bytes() != copy.read_bytes():
                raise SystemExit(f'{PACK.name} is missing or stale')
        print(f'{PACK.name} is current')
    else:
        write_pack(PACK, list(meshes()))


if __name__ == '__main__':
    main()
