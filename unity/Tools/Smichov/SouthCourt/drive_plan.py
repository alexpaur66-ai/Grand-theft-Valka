"""Draw an original north-up player guide from the local court plan and GT test routes."""
from argparse import ArgumentParser
from html import escape
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
parser = ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=Path, default=HERE.parents[3])
parser.add_argument('--out', type=Path, default=HERE.parents[3] / 'docs/unity/Domovy-parking.svg')
args = parser.parse_args()
smichov = args.repo / 'unity/Tools/Smichov'
court = json.loads((smichov / 'SouthCourt/court.json').read_text(encoding='utf-8'))
source = json.loads((smichov / 'DomovyEdge/sources.json').read_text(encoding='utf-8'))
roads = json.loads((smichov / 'data/roads.json').read_text(encoding='utf-8'))['features']
buildings = json.loads((smichov / 'data/buildings.json').read_text(encoding='utf-8'))
code = (args.repo / 'unity/Checks/SideStreets/SouthCourt.cs').read_text(encoding='utf-8')
coords = re.compile(r'new\((-?[\d.]+)f?, (-?[\d.]+)f?\)')


def points(text):
    return [(float(x), float(z)) for x, z in coords.findall(text)]


def nodes(name):
    return next(node['xz'] for node in source['nodes'] if node['role'] == name)


def way(name):
    return next(way['xz'] for way in source['ways'] if way['role'] == name)


entrance = nodes('E2 subway entrance')
gate = nodes('lift gate')
housing = (-63.078, -419.272)
approach_all = points(code.split('Vector2[] StreetApproach = {')[1].split('};')[0])
car_models = {'SC01': '#394a61', 'SC02': '#526e70', 'SC04': '#e8e1cf',
              'SC06': '#a7b3b0', 'SC08': '#586372', 'SC09': '#8d8780'}
occupied = json.loads((smichov / 'SouthCourt/fleet.json').read_text(encoding='utf-8'))
if set(occupied) != set(car_models):
    raise ValueError('Update occupied bays in the player guide')
turns = {}
for key in ('SC03', 'SC07'):
    bay = code.split(f'new("{key}",')[1].split('}),')[0] + '}'
    local = re.findall(r'new Vector2\[\] \{([^}]+)}', bay)
    turns[key] = [points(leg) for leg in local]

svg = ['''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="586" viewBox="0 0 1200 586"
    role="img" aria-labelledby="title description">
  <title id="title">Ženské domovy parking practice</title>
  <desc id="description">Two north-up plans of the south court. Both approaches turn north off Za Ženskými domovy. The left plan reverses into SC03 across the aisle. The right reverses farther along the grass edge into SC07.</desc>
  <defs>
    <marker id="enter" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="4.2" markerHeight="4.2" orient="auto-start-reverse"><path d="M0 0 10 5 0 10z" fill="#24516f"/></marker>
    <marker id="reverse" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="4.2" markerHeight="4.2" orient="auto-start-reverse"><path d="M0 0 10 5 0 10z" fill="#a24825"/></marker>
    <style>
      text{font-family:Arial,sans-serif;fill:#253334} .header{font-weight:700;font-size:30px}
      .sub{font-size:15px;fill:#586768} .label{font-weight:700;font-size:15px}
      .small{font-size:13px;fill:#3e4d4e} .legend{font-size:12px;fill:#304144}
      .halo{paint-order:stroke;stroke:#f9f8f2;stroke-width:4;stroke-linejoin:round}
    </style>
  </defs>
  <rect width="1200" height="586" fill="#f7f6f0"/>
  <text x="30" y="46" class="header">Park behind Ženské domovy</text>
  <text x="30" y="72" class="sub">South court · approach from the Na Knížecí end of Za Ženskými domovy</text>
''']
scale = 8.18


def add(s):
    svg.append(s)


def panel(offset, key, heading):
    def screen(p):
        x, z = p
        return offset + 17 + (x + 93) * scale, 151 + (-393 - z) * scale

    def px(p):
        return ','.join(f'{v:.1f}' for v in screen(p))

    def geo(ring):
        return ' '.join(px(p) for p in ring)

    def line(route, style):
        add(f'<polyline points="{geo(route)}" fill="none" stroke-linecap="round" stroke-linejoin="round" {style}/>')

    def draw_shape(outline, holes, style):
        ring = lambda coords: 'M'+geo(coords)+'Z'
        d = ' '.join(ring(r) for r in [outline, *holes])
        add(f'<path d="{d}" fill-rule="evenodd" {style}/>')

    def mark(p, next_p, symbol):
        add(f'<path d="M{px(p)} {px(next_p)}" stroke-width="3.4" stroke="#{"24516f" if symbol == "enter" else "a24825"}" marker-end="url(#{symbol})"/>')

    def label(p, value, css='small', anchor='start'):
        x, y = screen(p)
        add(f'<text x="{x:.1f}" y="{y:.1f}" class="{css}" text-anchor="{anchor}">{escape(value)}</text>')

    def dot(p, r, style):
        x, y = screen(p)
        add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" {style}/>')

    add(f'<rect x="{offset}" y="91" width="557" height="437" rx="8" fill="#eef0e5" stroke="#d0d5c7"/>')
    add(f'<clipPath id="{key}"><rect x="{offset+1}" y="132" width="555" height="396" rx="6"/></clipPath>')
    add(f'<text x="{offset+17}" y="119" class="label">{escape(heading)}</text>')
    add(f'<g clip-path="url(#{key})">')
    for building in buildings:
        flat = building['outline']
        if isinstance(flat[0], list):
            outline = flat
        else:
            outline = list(zip(flat[::2], flat[1::2]))
        if min(x for x, _ in outline) <= -28 and max(x for x, _ in outline) >= -95 and min(z for _, z in outline) <= -390 and max(z for _, z in outline) >= -441:
            draw_shape(outline, (), 'fill="#ddd8ca" stroke="#c2bdad" stroke-width=".7"')
    for road in roads:
        if road['name'] == 'Za Ženskými domovy' and any(-99 < p[0] < -22 and -443 < p[1] < -418 for p in road['xz']):
            line(road['xz'], 'stroke="#b9c0b9" stroke-width="49"')
    line(way('Za Ženskými domovy sidewalk')[-4:], 'stroke="#e3e3d6" stroke-width="17"')
    line(way('south drive'), 'stroke="#dcded0" stroke-width="57"')
    line(way('south drive'), 'stroke="#b9c0b9" stroke-width="35"')
    draw_shape(court['apron']['outline'], court['apron']['holes'], 'fill="#bcc4ba" stroke="#a0aa9f" stroke-width="1"')
    for island in court['report']['trunks']:
        dot(island['xz'], 6.1, 'fill="#688461" stroke="#f7f6f0" stroke-width="1.3"')
    for segment in court['paint_lines']:
        line(segment, 'stroke="#fffdf5" stroke-width="1.9"')
    draw_shape(way('E2 stairhead wall'), (), 'fill="#d3d4c7" stroke="#688078" stroke-width="1.4"')
    for bay in court['bays']:
        if bay['id'] == key:
            draw_shape(bay['corners'], (), 'fill="#fff0c8" stroke="#a24825" stroke-width="1.5"')
        if bay['id'] not in car_models:
            continue
        x, y = screen((bay['x'], bay['z']))
        yaw = bay['yaw']
        add(f'<g transform="translate({x:.1f},{y:.1f}) rotate({yaw:.2f})">'
            f'<rect x="-6.7" y="-15.5" width="13.4" height="31" rx="3" fill="{car_models[bay["id"]]}" stroke="#354a4d" stroke-width=".9"/>'
            '<rect x="-4.9" y="-8.4" width="9.8" height="4.8" rx=".9" fill="#92a5a4"/></g>')

    internal, reverse, _ = turns[key]
    approach = approach_all + internal
    stage = approach[-1]
    line(approach, 'stroke="#f9f8ef" stroke-width="7"')
    line(approach, 'stroke="#24516f" stroke-width="3.5"')
    mark(approach[2], approach[3], 'enter')
    mark(approach[5], (-59.59, -417), 'enter')
    line([stage,*reverse], 'stroke="#fbf6e8" stroke-width="6.4"')
    line([stage,*reverse], 'stroke="#a24825" stroke-width="3.5" stroke-dasharray="5.2 4.5" marker-end="url(#reverse)"')
    dot(stage, 4.3, 'fill="#f9f8f2" stroke="#24516f" stroke-width="2.3"')
    label((-60.6, stage[1]+1.6), 'Stop here', 'small halo')
    dest=next(b['x'] for b in court['bays'] if b['id']==key)
    label((dest, -412.8), key, 'label halo', 'middle')
    label((-71.0, -417.0), 'Grass', 'small halo', 'middle')
    dot(housing, 4, 'fill="#b74936" stroke="#fcf8ee" stroke-width="1.4"')
    line([(-67, -422), housing], 'stroke="#394b48" stroke-width=".9"')
    label((-67.6, -422.5), 'Raised gate', 'small halo', 'end')
    dot(entrance, 3.5, 'fill="#3d7469" stroke="#f9f8f2" stroke-width="1.3"')
    label((-42.1, -419.4), 'Metro E2', 'small halo', 'end')
    label((-50.7, -434.9), 'Za Ženskými domovy', 'small halo', 'middle')
    add('</g>')
    label((-31.3, -394.6), 'N', 'label', 'middle')
    line([(-31.3, -398.8), (-31.3, -395.7)], 'stroke="#3c5150" stroke-width="1.7"')
    line([(-31.62, -396.1), (-31.3, -395.7), (-30.98, -396.1)], 'stroke="#3c5150" stroke-width="1.45"')
    a, b = screen((-90.2, -435.9)), screen((-85.2, -435.9))
    add(f'<path d="M{a[0]:.1f} {a[1]:.1f}H{b[0]:.1f}" stroke="#344b49" stroke-width="2"/>')
    label((-87.7, -437.65), '5 m', 'legend', 'middle')


panel(30, 'SC03', 'SC03 · Perpendicular bay')
panel(613, 'SC07', 'SC07 · Parallel bay')
add('''<path d="M32 553h32" stroke="#24516f" stroke-width="3.5" marker-end="url(#enter)"/>
<text x="74" y="558" class="legend">Drive in · leave by the same gate</text>
<path d="M302 553h30" stroke="#a24825" stroke-width="3.5" stroke-dasharray="5 4" marker-end="url(#reverse)"/>
<text x="343" y="558" class="legend">Reverse into the highlighted bay</text>
<rect x="566" y="546" width="23" height="13" rx="2" fill="#566973"/>
<text x="598" y="558" class="legend">Parked car</text>
<text x="1169" y="558" class="legend" text-anchor="end">Map data © OpenStreetMap contributors · ODbL 1.0</text>
</svg>''')
args.out.write_text('\n'.join(svg), encoding='utf-8')
