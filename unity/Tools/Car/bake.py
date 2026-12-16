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

    patch = list(points('shadow'))
    if len(patch) != 11 * 21 or not all(abs(y - .019) < .0001 for x, y, z in patch):
        raise ValueError('Contact shadow must have a subdivided grid just above the road')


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
