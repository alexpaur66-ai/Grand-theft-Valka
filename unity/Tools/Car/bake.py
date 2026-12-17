"""Re-bake the GT from the original Three.js model, using a local DOM for its canvases."""
import argparse
import base64
import json
from math import hypot
from pathlib import Path
import shutil
import subprocess

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
ART = HERE.parents[1] / 'Assets/PragueDrive/Resources/Car'


def node(script, text=''):
    return subprocess.run(['node', '--input-type=module', '-e', script],
                          cwd=PROJECT, input=text, stdout=subprocess.PIPE,
                          text=True, check=True).stdout


def check_rig(meshes):
    """Check the moving parts before replacing the game asset."""
    def points(part):
        for m in meshes:
            if m['part'] == part:
                it = iter(m['positions'])
                yield from zip(it, it, it)

    for corner in ('FL', 'FR', 'RL', 'RR'):
        wheel = list(points('wheel' + corner))
        caliper = list(points('caliper' + corner))
        side = 1 if corner.endswith('R') else -1
        if not wheel or not caliper:
            raise ValueError(f'{corner} needs separate wheel and caliper meshes')
        radius = max(hypot(y, z) for x, y, z in wheel)
        if abs(radius - .309) > .0001 or max(abs(x) for x, y, z in wheel) > .13:
            raise ValueError(f'{corner} is no longer centred about its local X axle')
        if not all(.03 < x * side < .09 and z < 0 for x, y, z in caliper):
            raise ValueError(f'{corner} caliper should sit outboard and aft of its hub')
        if not all(max(sign * p[axis] for p in wheel) > .308
                   for axis in (1, 2) for sign in (-1, 1)):
            raise ValueError(f'{corner} has an asymmetric tyre')

    for signal, side in (('signalL', -1), ('signalR', 1)):
        lamps = list(points(signal))
        if not (all(x * side > .4 for x, y, z in lamps)
                and any(z > 2 for x, y, z in lamps)
                and any(z < -2 for x, y, z in lamps)
                and any(abs(x) > .8 for x, y, z in lamps)):
            raise ValueError(f'{signal} needs front, side and rear indicators on the same side')

    check_doors(meshes, points)

    patch = list(points('shadow'))
    if len(patch) != 11 * 21 or not all(abs(y - .019) < .0001 for x, y, z in patch):
        raise ValueError('Contact shadow must have a subdivided grid just above the road')


DOOR_NAMES = {'paint', 'chrome', 'trim', 'glass'}


def check_doors(meshes, points):
    """Both doors carry skin, glass, handle and trim, pivot at the A-pillar and stay mirrored."""
    for part, side in (('doorL', -1), ('doorR', 1)):
        names = {m['name'] for m in meshes if m['part'] == part}
        if names != DOOR_NAMES:
            raise ValueError(f'{part} needs paint, chrome, trim and glass, has {sorted(names)}')
        door = list(points(part))
        # Hinge-relative: the door runs rearward (-Z) and sits outboard on its side.
        if not all(z < .001 for x, y, z in door) or min(z for x, y, z in door) > -1.4:
            raise ValueError(f'{part} must extend aft of its A-pillar hinge')
        if not all(x * side > -.3 for x, y, z in door):
            raise ValueError(f'{part} reaches into the cabin')
    # Tube trim is swept with its own frames on each side, so compare extents.
    for name in DOOR_NAMES:
        def extent(part, side):
            box = [(side * x, y, z) for m in meshes if m['part'] == part and m['name'] == name
                   for x, y, z in zip(*[iter(m['positions'])] * 3)]
            return [f(v[i] for v in box) for i in range(3) for f in (min, max)]
        if max(abs(a - b) for a, b in zip(extent('doorL', -1), extent('doorR', 1))) > .005:
            raise ValueError(f'Left and right door {name} should mirror each other')


def check_door_report(doors):
    """Keep the original outer surfaces and verify the bake-specific interior changes."""
    for part in ('doorL', 'doorR'):
        if doors['mirrors'][part] != {'chrome': 3, 'trim': 1}:
            raise ValueError(f'{part} must carry the stalk, housing, gasket and mirror glass')
    if doors['replacedTubs'] != 1:
        raise ValueError('Expected to replace exactly one cabin tub')
    for name, tally in doors['area'].items():
        if abs(tally['body'] + tally['door'] - tally['closed']) > 1e-6 * max(1, tally['closed']):
            raise ValueError(f'{name} area changed when splitting the doors')
    if doors['windowDeviation'] > .002:
        raise ValueError(f"Window cut strays {doors['windowDeviation']:.4f} m from the modelled frame")
    for part, hit in doors['intrusion'].items():
        if hit['depth'] > .002:
            raise ValueError(f"{part} passes {hit['depth']:.4f} m through the body at {hit['angle']} degrees")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', action='store_true', help='Inspect the source vehicle only')
    parser.add_argument('--chromium', default=shutil.which('chromium'))
    args = parser.parse_args()
    # Bundle in memory. No game server, WebGL context, CDNs or browser profile needed.
    bundle = node("""
        import {build} from 'vite'
        const out = await build({configFile:false, publicDir:false, logLevel:'error', build:{
          write:false, lib:{entry:'unity/Tools/Car/coupe.mjs', formats:['iife'], name:'Coupe'}
        }})
        process.stdout.write(out[0].output.find(part=>part.type==='chunk').code)
    """)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium)
        page = browser.new_page()
        page.route('**/*', lambda route: route.abort())
        page.add_script_tag(content=bundle)
        if args.inventory:
            print(page.evaluate('Coupe.inventory()'))
            return
        data = json.loads(page.evaluate('JSON.stringify(Coupe.bake())'))
        browser.close()
    check_rig(data['meshes'])
    check_door_report(data['doors'])
    report = HERE / 'doors.json'
    def tidy(value):
        if isinstance(value, float):
            return round(value, 4)
        if isinstance(value, dict):
            return {k: tidy(v) for k, v in value.items()}
        return [tidy(v) for v in value] if isinstance(value, list) else value
    report.write_text(json.dumps(tidy(data['doors']), indent=1, sort_keys=True) + '\n')
    print(report.name, 'written')
    ART.mkdir(parents=True, exist_ok=True)
    for name, image in data['textures'].items():
        path = ART / (name + '.png')
        path.write_bytes(base64.b64decode(image, validate=True))
        print(path.name, path.stat().st_size)
    print(node("""
        import {readFileSync, statSync} from 'node:fs'
        import {writePack} from './unity/Tools/shared/pack.mjs'
        const meshes = JSON.parse(readFileSync(0,'utf8'))
        const output = 'unity/Assets/PragueDrive/Resources/Car/Vltava.bytes'
        writePack(output, meshes)
        console.log(output, statSync(output).size, 'bytes')
    """, json.dumps(data['meshes'], separators=(',', ':'))).strip())
    print(len(data['meshes']), 'batches,',
          sum(len(m['indices']) // 3 for m in data['meshes']), 'triangles')


if __name__ == '__main__':
    main()
