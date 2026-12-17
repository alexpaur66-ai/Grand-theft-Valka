"""Integration example for the PlayerSaloon coachwork (not applied by this PR).

Writes one new pack, `Resources/Car/Saloon.bytes`, with the body batches and the
three `doorFL*` batches (door vertices relative to the hinge point in
contract.json). It edits no existing file, so there are no anchors to match;
it refuses to overwrite an existing pack unless --force is given, and --check
compares the decompressed data with a fresh build.

    python3 unity/Tools/PlayerSaloon/Coachwork/install.py --paint pine   # write
    python3 unity/Tools/PlayerSaloon/Coachwork/install.py --check        # compare
    python3 unity/Tools/metadata.py                                      # adds Saloon.bytes.meta

Runtime wiring (which view loads the pack, the leaning hinge axis, the paint
override) belongs to the integration step; see README "What it still needs".
"""
import argparse
import gzip
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import coachwork as cw  # noqa: E402
sys.path.insert(0, str(cw.TOOLS/'Smichov'))
from geometry import write_pack  # noqa: E402  shared PD01 writer

OUTPUT = cw.TOOLS.parent/'Assets'/'PragueDrive'/'Resources'/'Car'/'Saloon.bytes'


def batches(paint):
    body, door = cw.build(paint)
    return body+door


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--paint', default='pine', choices=sorted(cw.PAINTS))
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--output', type=Path, default=OUTPUT)
    a = ap.parse_args(argv)
    if a.check:
        with tempfile.TemporaryDirectory() as d:
            trial = Path(d)/'Saloon.bytes'
            write_pack(trial, batches(a.paint))
            if not a.output.is_file() or gzip.decompress(a.output.read_bytes()) != gzip.decompress(trial.read_bytes()):
                sys.exit(f'{a.output.name} is missing or stale')
        print(f'{a.output.name} is current')
        return 0
    if a.output.exists() and not a.force:
        sys.exit(f'{a.output} exists; pass --force to replace it')
    write_pack(a.output, batches(a.paint))
    return 0


if __name__ == '__main__':
    sys.exit(main())
