"""Integration step for the saloon finish (not applied by this PR).

Run it after the Coachwork (#308) and Cabin (#311) folders are on the branch.
It writes one new texture and makes two one-line edits, each anchored to text
that must occur exactly once, or nothing is written:

* `Resources/PlayerSaloon/Finish.png`: the atlas (new file; refuses to replace).
* `PlayerSaloon/Cabin/install.py`: the cabin pack is written through `finish_cabin`.
* `PlayerSaloon/Coachwork/install.py`: the wheel batches go through `finish_wheels`.

    python3 -B unity/Tools/PlayerSaloon/Finish/install.py            # dry run
    python3 -B unity/Tools/PlayerSaloon/Finish/install.py --apply
    python3 unity/Tools/metadata.py --write                          # Finish.png.meta (sRGB, clamp, mips)

Then rerun the two install scripts so the packs pick up the finish. A second
run is refused, as are files with Windows line endings.
"""
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
UNITY = HERE.parents[2]
ATLAS = UNITY/'Assets/PragueDrive/Resources/PlayerSaloon/Finish.png'
MARK = '# PlayerSaloon Finish (tasks 431-433)'

EDITS = [
    (UNITY/'Tools/PlayerSaloon/Cabin/install.py',
     "    write_pack(str(TARGET), cb.batches())\n",
     "    sys.path.insert(0, str(HERE.parent/'Finish')); import finish  # " + MARK[2:] + "\n"
     "    write_pack(str(TARGET), finish.finish_cabin(cb.batches())[0])\n"),
    (UNITY/'Tools/PlayerSaloon/Coachwork/install.py',
     "    body, door = cw.build(paint)\n",
     "    body, door = cw.build(paint)\n"
     "    sys.path.insert(0, str(HERE.parent/'Finish')); import finish; body = finish.finish_wheels(body)[0]  # "
     + MARK[2:] + "\n"),
]


def plan(root=UNITY):
    """Return [(path, old text, new text)] or raise with the reason nothing can be written."""
    out = []
    for path, anchor, repl in EDITS:
        path = root/path.relative_to(UNITY)
        if not path.is_file():
            raise SystemExit(f'missing {path}; land #308 and #311 first')
        raw = path.read_bytes()
        if b'\r\n' in raw:
            raise SystemExit(f'{path} has Windows line endings')
        text = raw.decode()
        if MARK[2:] in text:
            raise SystemExit(f'{path} already has the finish')
        n = text.count(anchor)
        if n != 1:
            raise SystemExit(f'{path}: anchor found {n} times, expected 1')
        out.append((path, text, text.replace(anchor, repl)))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--root', type=Path, default=UNITY, help='unity/ folder of the tree to change')
    a = ap.parse_args(argv)
    edits = plan(a.root)
    atlas = a.root/ATLAS.relative_to(UNITY)
    if atlas.exists():
        raise SystemExit(f'{atlas} exists')
    for path, _, _ in edits:
        print(('edit ' if a.apply else 'would edit ')+str(path))
    print(('write ' if a.apply else 'would write ')+str(atlas))
    if not a.apply:
        return 0
    sys.path.insert(0, str(HERE))
    import finish
    atlas.parent.mkdir(parents=True, exist_ok=True)
    finish.write_png(finish.atlas(), atlas)
    for path, _, new in edits:
        path.write_text(new)
    return 0


if __name__ == '__main__':
    sys.exit(main())
