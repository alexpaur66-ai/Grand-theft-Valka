"""Derived numbers for moving the east bound from x 336 to x 408.

    python3 -I unity/Tools/Smichov/ReturnBounds/bounds.py [--repo .] [--write | --check]
    python3 -I unity/Tools/Smichov/ReturnBounds/bounds.py --compare-atlas OLD.png NEW.png --compare-mask OLD.png NEW.png

The first form reads the constants from the checkout's own sources (so it
follows install.py) and writes or checks report.json. The compare form
measures rehearsed images from a scratch bake; its results are recorded by
hand in README.md, not in report.json, because the scratch images are not
committed.
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEW_EAST = 408


def read(repo, rel, pattern):
    text = (repo / rel).read_text(encoding='utf-8')
    found = re.findall(pattern, text, flags=re.M)
    if len(found) != 1:
        raise SystemExit(f'{rel}: expected one match for {pattern!r}, found {len(found)}')
    return found[0]


def lattice(width, height, spacing, offset=0.0):
    # DistrictRoute.Tier: width = Ceiling((high-low)/spacing)+1 per axis.
    return (math.ceil((width - offset) / spacing - 1e-9) + 1) * (math.ceil((height - offset) / spacing - 1e-9) + 1)


def derive(repo, east=None):
    w, e, n, s = map(float, read(repo, 'unity/Assets/PragueDrive/Geography/FreeDriveMap.cs',
                                 r'public const float West = (-?\d+), East = (-?\d+), North = (-?\d+), South = (-?\d+);'))
    shader_w, shader_h = map(float, read(repo, 'unity/Assets/PragueDrive/Resources/Shaders/PragueSurface.shader',
                                         r'/ float2\((\d+), (\d+)\);'))
    cells = read(repo, 'unity/Assets/PragueDrive/FootRoute/DistrictRoute.cs', r'const int MaxCells = (\d+\*\d+),')
    mask_w, mask_h = map(int, read(repo, 'unity/Tools/Smichov/lightmap.py', r'^W, H = (\d+), (\d+)$'))
    spacing = float(read(repo, 'unity/Assets/PragueDrive/FootRoute/FootRoute.cs', r'public const float Spacing = ([\d.]+)f')) * 4
    max_cells = eval(cells, {})  # "a*b" from the source line, digits only
    width, height = e - w, n - s
    out = {
        'bounds_m': {'west': w, 'east': e, 'north': n, 'south': s, 'width': width, 'height': height},
        'atlas_px': [round(width * 1.5), round(height * 1.5)],
        'atlas_px_at_408': [round((NEW_EAST - w) * 1.5), round(height * 1.5)],
        'street_mask': {'px': [mask_w, mask_h], 'metres_per_px': [width / mask_w, height / mask_h],
                        'shader_span_m': [shader_w, shader_h],
                        'shader_matches_bounds': shader_w == width and shader_h == height},
        'district_route': {'coarse_spacing_m': spacing, 'max_cells': max_cells,
                           'tier0_cells': lattice(width, height, spacing),
                           'tier2_cells': lattice(width, height, spacing, spacing * .5)},
        'driving_recovery_x': e - 10,
    }
    dr = out['district_route']
    dr['tier0_fits'] = dr['tier0_cells'] <= max_cells
    dr['tier2_fits'] = dr['tier2_cells'] <= max_cells
    # If the mask were baked for 408 but the shader kept 768 m, texels drift east by this much.
    out['mask_shift_if_shader_unchanged_m'] = {str(x): round((x - w) * ((NEW_EAST - w) / 768 - 1), 2)
                                              for x in (-432, 0, 145, 336)}
    return out


def compare(old, new, mask=False):
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(old).convert('RGB')).astype(int)
    b = np.asarray(Image.open(new).convert('RGB')).astype(int)
    d = np.abs(b[:, :a.shape[1]] - a).max(2)
    cols = np.where((d > 0).any(0))[0]
    res = {'old_px': list(a.shape[1::-1]), 'new_px': list(b.shape[1::-1]),
           'old_area_identical_fraction': round(float((d == 0).mean()), 6),
           'old_area_differ_px': int((d > 0).sum()), 'differ_over_8': int((d > 8).sum()), 'max_step': int(d.max())}
    if len(cols):
        res['first_differing_x_m'] = round(-432 + cols.min() * (768 / a.shape[1]), 2)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default=str(HERE.parents[3]))
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--compare-atlas', nargs=2)
    ap.add_argument('--compare-mask', nargs=2)
    args = ap.parse_args(argv)
    if args.compare_atlas or args.compare_mask:
        if args.compare_atlas:
            print('atlas', json.dumps(compare(*args.compare_atlas)))
        if args.compare_mask:
            print('mask', json.dumps(compare(*args.compare_mask, mask=True)))
        return 0
    text = json.dumps(derive(Path(args.repo)), indent=1) + '\n'
    target = HERE / 'report.json'
    if args.write:
        target.write_text(text, encoding='utf-8')
    elif args.check:
        if target.read_text(encoding='utf-8') != text:
            print('report.json is stale', file=sys.stderr)
            return 1
        print('report.json current')
    else:
        print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
