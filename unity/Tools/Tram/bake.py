"""Bake the Prague Drive tram and its right-hand running line in Smíchov.

The source coach is our original src/tram.js model. This coach already faces
+Z, with the three entrances on +X. Only the text needs mirroring for Unity.
Track positions © OpenStreetMap contributors, ODbL 1.0. See README.md.
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import LineString, Point, get_coordinates, line_interpolate_point

from finishes import curvature, enamel, lenses, optics, panels

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'Smichov'))
from geometry import DATA, RES, elevation, write_pack
from markings import tram_lines

ART = RES.parent / 'Transit'


def timetable():
    # Pick branches by their junctions instead of feature array positions.
    # Use the same endpoint welding and turnout splitting as the rail painter.
    runs = {tuple(tuple(round(n, 2) for n in line.coords[i]) for i in (0, -1)): line
            for line in tram_lines()}
    keys = [(-20.32, -1086.88), (-125.81, -426.03), (-201.26, -42.86), (-176.88, -20.64),
            (-13.09, -5.52), (19.17, -26.2), (62.62, -136.22)]
    vertices = []
    for key in zip(keys, keys[1:]):
        section = list(runs[key].coords)
        if not vertices:
            vertices.extend(section[section.index((55.09, -902.89)):])
        else:
            if vertices[-1] != section[0]:
                raise ValueError(f'Rail discontinuity at {section[0]}')
            vertices.extend(section[1:])
    path = LineString(vertices)
    stops = json.loads((DATA / 'transit.json').read_text(encoding='utf8'))['stops']
    andel = next(s for s in stops if s['stop_id'] == 'U1040Z1')
    # Place the leading end of the car beside the historic stop marker.
    platform = round(path.project(Point(andel['x'], andel['z'])) - 7)
    s = np.arange(int(path.length) + 1)
    p = get_coordinates(line_interpolate_point(path, s))
    wire = elevation(p[:, 0], p[:, 1]) + 5.55

    # Approximate curvature over the wheelbase. Slow down before turnouts.
    tangent = np.gradient(p, axis=0)
    angle = np.unwrap(np.arctan2(tangent[:, 0], tangent[:, 1]))
    curvature = np.abs(np.convolve(np.gradient(angle), np.ones(7) / 7, 'same'))
    limit = np.clip(np.sqrt(1.16 / np.maximum(.001, curvature)), 3.7, 11.6)
    for i in range(len(limit)-2, -1, -1):
        limit[i] = min(limit[i], np.sqrt(limit[i+1]**2 + 2 * 1.22))
    np.savetxt(ART / 'Track.csv', np.column_stack((p, wire, limit, s == platform)),
               fmt='%.4f,%.4f,%.4f,%.3f,%d', header='x,z,wire,limit,andel', comments='')
    print(f'Track.csv: {len(s) - 1} m, Anděl at {platform} m')


def source(chromium):
    from playwright.sync_api import sync_playwright

    bundle = subprocess.check_output(['node', '--input-type=module', '-e', """
        import {build} from 'vite'
        const out = await build({configFile:false, publicDir:false, logLevel:'error',
          build:{write:false, lib:{entry:'src/tram.js', formats:['iife'], name:'Transit'}}})
        process.stdout.write(out[0].output.find(v=>v.type==='chunk').code)
    """], cwd=HERE.parents[2], text=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chromium)
        page = browser.new_page()
        page.route('**/*', lambda route: route.abort())
        page.add_script_tag(content=bundle)
        raw = page.evaluate("""() => {
          const {tram}=Transit.line22({splitInterior:true,splitPassengers:true})
          const pieces={}
          tram.traverseVisible(m=>{
            if(!m.isMesh)return
            const g=m.geometry, mesh={indices:Array.from(g.index.array)}
            for(const [key,a] of Object.entries(g.attributes))mesh[key]=Array.from(a.array)
            pieces[m.name]=mesh
          })
          return JSON.stringify(pieces)
        }""")
        browser.close()
    return json.loads(raw)


def signs():
    # Retain the original sign layout so text sits inside the cast surrounds.
    image = Image.new('RGB', (1024, 512), '#222622')
    draw = ImageDraw.Draw(image)
    font = RES.parent / 'Hud/BarlowCondensed-SemiBold.ttf'

    def line(text, x, y, size, color):
        face = ImageFont.truetype(str(font), size)
        a, b, c, d = draw.textbbox((0, 0), text, font=face)
        draw.text((x - (a + c) / 2, y - (b + d) / 2), text, color, face)

    line('7', 119, 101, 211, '#ffde9a')
    draw.rectangle((225, 23, 232, 177), '#806f54')
    line('NÁDRAŽNÍ', 631, 100, 148, '#ffe6af')
    draw.rectangle((0, 201, 512, 511), '#bd2228')
    line('7246', 256, 290, 166, '#ffecca')
    line('P R A H A', 256, 445, 101, '#ffecca')
    draw.rectangle((513, 201, 1023, 511), '#ffedc8')
    line('7', 768, 352, 337, '#ac2129')
    image.save(ART / 'Boards.png')


def coach(pieces):
    result = []

    def add(key, part='coach', name=None, mode='solid', *, pick=None,
            pivot=(0, 0, 0), metallic=.04, smoothness=.44, alpha=255):
        mesh = pieces[key]
        p = np.array(mesh['position'], dtype='f4').reshape(-1, 3)
        n = np.array(mesh['normal'], dtype='f4').reshape(-1, 3)
        ix = np.array(mesh['indices']).reshape(-1, 3)
        if pick:
            ix = ix[pick(*p[ix].mean(axis=1).T)]
        selected, inverse = np.unique(ix, return_inverse=True)
        ix = inverse.reshape(-1, 3)
        p = p[selected] - np.array(pivot, 'f4')
        n = n[selected]
        # Rounded-box seams can be coincident. The PD01 reader expects every
        # retained face to have positive area relative to its shading normals.
        a, b, c = p[ix].transpose(1, 0, 2)
        dot = (np.cross(b-a, c-a) * n[ix].sum(axis=1)).sum(axis=1)
        ix[dot < 0] = ix[dot < 0, ::-1]
        ix = ix[np.abs(dot) > 1e-10]
        batch = dict(name=name or key, part=part, mode=mode, positions=p, normals=n,
                     indices=ix, doubleSided=True, smoothness=smoothness, metallic=metallic)
        if 'color' in mesh:
            linear = np.clip(np.array(mesh['color']).reshape(-1, 3)[selected], 0, 1)
            rgb = np.where(linear <= .0031308, linear * 12.92, 1.055 * linear**(1/2.4)-.055)
            batch['colors'] = np.column_stack((np.rint(rgb*255), np.full(len(rgb), alpha)))
        if part == 'passengers':
            # Rider index and joint region from the original mesh primitives.
            # These channels are read only at bind time, never as texture UVs.
            batch['uvs'] = np.array(mesh['uv']).reshape(-1, 2)[selected]
        elif 'uv' in mesh:
            uv = np.array(mesh['uv']).reshape(-1, 4, 2)
            u = uv[:, :, 0]
            u[:] = u.min(axis=1, keepdims=True) + u.max(axis=1, keepdims=True) - u
            batch.update(texture='Transit/Boards', uvs=uv.reshape(-1, 2)[selected])
        result.append(batch)

    add('Ivory and red body', name='Coach enamel', metallic=.085, smoothness=.69)
    panels(result[-1])
    curvature(result[-1])
    add('Saloon floor and ceiling', metallic=0, smoothness=.26)
    saloon = result[-1]
    panels(saloon)
    curvature(saloon)
    # Project the atlas across the floor, sampling above its sill grime.
    x, y, z = saloon['positions'].T
    floor_top = (y < 1) & (saloon['normals'][:, 1] > .9)
    saloon['uvs'][floor_top] = np.column_stack((.5 + z[floor_top]/16.8, (2.2 + .33*x[floor_top])/3.4))
    add('Saloon windows', name='glass', mode='glass', alpha=94, smoothness=.87)
    curvature(result[-1])
    add('Driver and passengers', smoothness=.21)
    add('Seated riders', part='passengers', smoothness=.21)
    add('Cab wipers')
    add('Route and fleet numbers', name='Destination blinds', mode='unlit', pick=lambda x, y, z: y > 1.8)
    add('Route and fleet numbers', name='Fleet numbers', smoothness=.65, pick=lambda x, y, z: y <= 1.8)

    gear = 'Running gear'

    def truck(x, y, z):
        return (y < .68) & (np.abs(np.abs(z) - 3.35) < 1.3) & (np.abs(x) < 1.1)

    def collector(x, y, z):
        return y > 3.445

    add(gear, name='Cast fittings', metallic=.41, smoothness=.5,
        pick=lambda x, y, z: ~(truck(x, y, z) | collector(x, y, z)))
    for side, part in [(-1, 'rear'), (1, 'front')]:
        add(gear, part, name='Bogie', metallic=.45, pivot=(0, 0, side*3.35),
            pick=lambda x, y, z: truck(x, y, z) & (side*z > 0))
    add(gear, 'collector', 'Pantograph', pick=collector, pivot=(0, 3.421, 3), metallic=.45)
    lights = 'Headlamps and interior lights'
    add(lights, 'brakes', 'Tail lamps', 'unlit', pick=lambda x, y, z: z < -6.86)
    add(lights, 'lamps', 'Cab lamps', 'unlit', pick=lambda x, y, z: z >= -6.86)
    for batch in result[-2:]:
        optics(batch)
    for i in range(12):
        add('Folding tram doors', f'leaf{i}', 'Folding panel', smoothness=.66)
        add('Door windows', f'leaf{i}', 'glass', 'glass', alpha=94, smoothness=.87)

    # Reuse the GT's existing contact texture. The player reshapes this mesh
    # over the actual street at runtime, independently of cab pitch.
    u, v = np.meshgrid(np.linspace(0, 1, 5), np.linspace(0, 1, 17))
    p = np.stack(((u-.5)*3.72, np.zeros_like(v)+.021, (v-.5)*17.8), axis=2)
    base = np.arange(u.size).reshape(u.shape)[:-1, :-1].reshape(-1, 1)
    result.append(dict(name='Underframe', part='shadow', mode='glass', texture='Car/Contact',
                       positions=p, normals=np.broadcast_to([0, 1, 0], p.shape),
                       uvs=np.stack((u, v), axis=2), indices=base+[0, 5, 1, 1, 5, 6]))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium', default=shutil.which('chromium'))
    parser.add_argument('--signs-only', action='store_true', help='Regenerate the outbound coach board atlas')
    parser.add_argument('--coach-only', action='store_true', help='Regenerate only the coach mesh pack')
    args = parser.parse_args()
    ART.mkdir(parents=True, exist_ok=True)
    if args.signs_only:
        signs()
        return
    if not args.coach_only:
        timetable()
        signs()
        enamel(ART / 'Enamel.jpg')
        lenses(ART / 'Lenses.png')
    write_pack(ART / 'Tram.bytes', coach(source(args.chromium)))


if __name__ == '__main__':
    main()
