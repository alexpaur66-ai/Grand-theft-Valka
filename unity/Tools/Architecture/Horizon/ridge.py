"""Verify the Prague sky's eight east-bank profiles or rebuild from N50E014.hgt."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

SHADER = Path(__file__).resolve().parents[3] / 'Assets/PragueDrive/Resources/Shaders/PragueSky.shader'
TILE_SHA = 'd0f5378bae428b0772aa2fcabc3ac020bc142a69193c3245474d8e244f285444'
PROFILE_SHA = '09eda38c06e697c9bbabb7dfe8aa2808a773f5e54657c38d1af4c1da3e120d8c'
COLUMNS = (518, 523, 527, 532, 540, 549, 556, 568)
ROWS = range(1015, 1187)
INDENT = ' ' * 12
SKYLINE = INDENT + '    // Begin eastern skyline'
LAST = INDENT + '    // End eastern skyline'
RADAR = Path(__file__).with_name('ridge.csv')


def extract(path):
    data = path.read_bytes()
    if sha256(data).hexdigest() != TILE_SHA:
        raise ValueError('Expected the documented N50E014.hgt tile')
    return bytes(struct.unpack_from('>h', data, 2*(1201*r+c))[0]-128 for c in COLUMNS for r in ROWS)


def samples():
    rows = RADAR.read_text(encoding="ascii").splitlines()
    if len(rows) != len(COLUMNS) or any(len(row.split(',')) != len(ROWS) for row in rows):
        raise ValueError('Check the radar profile dimensions')
    profile = bytes(int(value)-128 for row in rows for value in row.split(','))
    if sha256(profile).hexdigest() != PROFILE_SHA:
        raise ValueError('Unexpected elevation samples')
    return profile


def bounds(part):
    """Oriented plan bounds based on the long mapped axis and quantised outline."""
    angle = math.radians(part['yaw_deg'])
    sx, sz = math.sin(angle), math.cos(angle)
    def span(tx, tz):
        dots = [x*tx+z*tz for x, z in part['outline']]
        return (max(dots)+min(dots))*.5, (max(dots)-min(dots))*.5
    along, depth = span(sx, sz)
    across, width = span(sz, -sx)
    if min(depth, width) <= 0 or part['top_y'] <= part['bottom_y']:
        raise ValueError('Empty skyline part')
    return ((along*sx+across*sz, along*sz-across*sx), (depth*sx, depth*sz, width*sz, -width*sx))


def skyline():
    sites = json.loads(Path(__file__).with_name('towers.json').read_text(encoding='utf-8'))['towers']
    if len(sites) != 5 or sum(len(s['parts']) for s in sites) != 15:
        raise ValueError('Check the skyline figures against the five mapped groups')

    def slabs(site, layer, inset=''):
        lines = [inset + '// ' + site['name'], inset + f'float2 {layer} = 0;']
        for part in site['parts']:
            (x, z), axes = bounds(part)
            # Sink each bottom band behind the terrain mask. The source
            # base and ridge use different sampling around large roofs.
            bottom = part['bottom_y'] - (30 if part['bottom_y'] == site['base_y'] else 0)
            box = ', '.join(f'{v:.1f}' for v in (x, z, bottom, part['top_y']))
            sides = ', '.join(f'{a:.2f}' for a in axes)
            finish = layer + 'Finish'
            if layer in ('cityTower', 'cityEmpiria') and part['bottom_y'] > site['base_y']:
                finish = 'roofFinish'
            align = inset + ' ' * (2 * len(layer) + 13)
            lines.append(f'{inset}{layer} = max({layer}, Slab(eye, slope, pixel, panelContrast,')
            lines.append(f'{align}float4({box}),')
            lines.append(f'{align}float4({sides}), {finish}));')
        return lines

    layers = {
        'city-tower': 'cityTower',
        'city-empiria': 'cityEmpiria',
        'pankrac-v': 'pankracV',
        'panorama': 'panorama',
    }
    lines = [SKYLINE, '// © OpenStreetMap contributors via Protomaps, ODbL 1.0. See Horizon/towers.json.',
             # One exit point: FXC flags an early return inside a dynamic
             # branch as a potentially uninitialized result.
             'float2 skyline = 0;', 'UNITY_BRANCH if (showPankrac)', '{']
    for site in sites[:-1]:
        lines.extend(slabs(site, layers[site['id']], '    '))
    lines.extend(['    skyline = PankracLayers(cityTower, cityEmpiria, pankracV, panorama);', '}', 'else', '{'])
    if sites[-1]['id'] != 'grand-hotel-prague-towers':
        raise ValueError('Expected Grand Hotel Prague Towers in the northern sector')
    lines.extend(slabs(sites[-1], 'grandHotel', '    '))
    lines.extend(['    skyline = grandHotel;', '}', 'return skyline;'])
    return ('\n'+INDENT+'    ').join(lines) + '\n' + LAST


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tile', type=Path, nargs='?')
    parser.add_argument('--write', action='store_true', help='Rebuild the elevation table and projected tower bounds')
    args = parser.parse_args()
    if args.write and args.tile is None:
        parser.error('Provide the HGT source to rebuild the table')
    shader = SHADER.read_text(encoding='utf-8')
    if shader.count(SKYLINE) != 1 or shader.count(LAST) != 1 or shader.index(SKYLINE) > shader.index(LAST):
        raise ValueError('Expected exactly one skyline section')
    a, b = shader.index(SKYLINE), shader.index(LAST)+len(LAST)
    expected = shader[:a]+skyline()+shader[b:]
    if args.write:
        data = extract(args.tile)
        rows = [','.join(str(h+128) for h in data[k:k+len(ROWS)]) for k in range(0, len(data), len(ROWS))]
        RADAR.write_text('\n'.join(rows)+'\n', encoding='ascii', newline='\n')
        SHADER.write_text(expected, encoding='utf-8')
    elif shader != expected:
        raise ValueError('The skyline geometry differs from the map')
    profile = samples()
    if args.tile and extract(args.tile) != profile:
        raise ValueError('The sky profiles differ from the source')
    print(f'Eight SRTM sections, {len(profile)} samples, {min(profile)+128}–{max(profile)+128} m')


if __name__ == '__main__':
    main()
