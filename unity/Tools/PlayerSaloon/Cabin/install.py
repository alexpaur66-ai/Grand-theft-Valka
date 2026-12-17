"""Optional integration step for the integrator: write the cabin pack as a new resource.

    python3 -B unity/Tools/PlayerSaloon/Cabin/install.py            # dry run: prints what it would write
    python3 -B unity/Tools/PlayerSaloon/Cabin/install.py --apply    # writes Resources/Car/SaloonCabin.bytes
    python3 unity/Tools/metadata.py                                 # then create its .meta

It creates one new file and edits nothing else. It refuses to overwrite an
existing SaloonCabin.bytes unless --force is given. The runtime hook is in HOOKS.md.
"""
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cabin as cb  # noqa: E402

TARGET = HERE.parents[2]/'Assets/PragueDrive/Resources/Car/SaloonCabin.bytes'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--force', action='store_true')
    args = ap.parse_args()
    if TARGET.exists() and not args.force:
        sys.exit(f'{TARGET} exists; pass --force to replace it')
    if not args.apply:
        print(f'would write {TARGET}')
        return
    sys.path.insert(0, str(cb.TOOLS/'Smichov'))
    from geometry import write_pack
    write_pack(str(TARGET), cb.batches())


if __name__ == '__main__':
    main()
