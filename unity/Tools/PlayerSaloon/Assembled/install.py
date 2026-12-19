"""Bake or verify the three packs used by the assembled player saloon."""
import argparse
import gzip
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from assembly import batches, cw  # noqa: E402
from geometry import write_pack  # noqa: E402
sys.path.insert(0, str(HERE.parents[1]/'Cabin'/'DriverPose'))
from fitted import fitted_pack, saloon_fit  # noqa: E402

PACKS = ('Saloon.bytes', 'SaloonCabin.bytes', 'Drivers.bytes')
TARGET = HERE.parents[2]/'Assets/PragueDrive/Resources/Car'


def same_pack(sample, target):
    """Byte equality, except that Drivers.bytes is a gzip stream whose header OS byte
    depends on the Python that wrote it (3 before 3.11, 255 after): compare the payload."""
    a, b = sample.read_bytes(), target.read_bytes()
    if a == b:
        return True
    if sample.name != PACKS[2]:
        return False
    return gzip.decompress(a) == gzip.decompress(b)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=TARGET, help='directory for the three Car packs')
    parser.add_argument('--check', action='store_true', help='compare with a fresh deterministic bake')
    args = parser.parse_args()
    shell, cabin = batches()
    if not args.check:
        args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=None if args.check else args.out) as scratch:
        work = Path(scratch)
        write_pack(work/PACKS[0], shell)
        write_pack(work/PACKS[1], cabin)
        (work/PACKS[2]).write_bytes(fitted_pack(saloon_fit(cw.HERE/'contract.json')))
        for name in PACKS:
            sample, target = work/name, args.out/name
            if args.check:
                if not target.is_file() or not same_pack(sample, target):
                    parser.exit(1, f'{target} is missing or stale\n')
            else:
                sample.replace(target)
    print('Saloon, SaloonCabin and Drivers packs verified' if args.check else 'Installed the three saloon packs')


if __name__ == '__main__':
    main()
