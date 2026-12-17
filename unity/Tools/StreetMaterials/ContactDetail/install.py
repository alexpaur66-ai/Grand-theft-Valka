"""Bake or verify the decoded production asphalt detail tile."""
import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
TILE = 'unity/Assets/PragueDrive/Resources/Smichov/ContactDetail.png'

sys.path.insert(0, str(HERE))
import contact


def pixels():
    tone, height = contact.detail()
    return np.stack([tone, height, np.full_like(tone, 128), np.full_like(tone, 255)], axis=-1)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args(argv)
    path = args.root / TILE
    expected = pixels()
    if args.check:
        try:
            with Image.open(path) as tile:
                current = tile.mode == 'RGBA' and np.array_equal(tile, expected)
        except OSError:
            current = False
        print(f'{TILE} is {"current" if current else "missing or stale"}')
        return 0 if current else 1
    Image.fromarray(expected).save(path)
    print(f'wrote {TILE}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
