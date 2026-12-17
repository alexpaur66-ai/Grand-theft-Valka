"""Compare the historical #263 proposal with the installed side entrance.

Use the default command to verify the archived patch and mesh and compare
their geometry with the installed bake. Use --diff to print the archived
source changes. On the pre-integration source and placement table, the
original scratch comparison below measures the two proposed wall edits.

    python3 -I unity/Tools/Smichov/DomovyThreshold/recipe.py
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
DOMOVY = HERE.parent / 'Domovy'
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(DOMOVY))

ANCHOR_SKIP = """                if face is main_face and first and abs(c-main_u) < 1.4+ww/2:
                    continue
"""
ANCHOR_CUT = """        openings[main_face.index].append((main_u-1.15, main_u+1.15, 0., ground+3.1))
"""


def settings(cfg=None):
    data = cfg or json.loads((HERE / 'cluster.json').read_text(encoding='utf-8'))['recipe']
    return data['face'], data['u'], data['half'], data['head']


def patched_source(cfg=None):
    face, u, half, head = settings(cfg)
    text = (DOMOVY / 'domovy.py').read_text(encoding='utf-8')
    assert text.count(ANCHOR_SKIP) == 1 and text.count(ANCHOR_CUT) == 1, 'Domovy anchors moved'
    skip = ANCHOR_SKIP + (
        f"                # DomovyThreshold: this window becomes the Stroupežnického entrance.\n"
        f"                # Draw its tile anyway so every later curtain keeps its choice.\n"
        f"                if face.index == {face} and first and abs(c-{u}) < .01:\n"
        f"                    self.rng.choice(SASH_TILES)\n"
        f"                    continue\n")
    cut = ANCHOR_CUT + (
        f"        openings[{face}].append(({u}-{half}, {u}+{half}, 0., {head}))  # DomovyThreshold\n")
    return text, text.replace(ANCHOR_SKIP, skip).replace(ANCHOR_CUT, cut)


def patched_batches(cfg=None):
    """Bake the patched Domovy layer in a scratch directory and return its batches."""
    _, text = patched_source(cfg)
    with tempfile.TemporaryDirectory() as directory:
        scratch = Path(directory) / 'Domovy'
        shutil.copytree(DOMOVY, scratch, ignore=shutil.ignore_patterns('views', '__pycache__'))
        (scratch / 'domovy.py').write_text(text, encoding='utf-8')
        saved = {k: sys.modules.pop(k) for k in ('domovy', 'portal', 'upper', 'tints') if k in sys.modules}
        sys.path.insert(0, str(scratch))
        try:
            spec = importlib.util.spec_from_file_location('domovy_patched', scratch / 'domovy.py')
            module = importlib.util.module_from_spec(spec)
            sys.modules['domovy'] = module
            spec.loader.exec_module(module)
            batches, layer = module.generate()
        finally:
            sys.path.remove(str(scratch))
            for k in ('domovy', 'portal', 'upper', 'tints'):
                sys.modules.pop(k, None)
            sys.modules.update(saved)
    return batches


def keyed(batch):
    """Triangle corners (rounded to 0.1 mm) -> vertex colours."""
    tri = np.asarray(batch['indices']).reshape(-1, 3)
    pos = np.asarray(batch['positions'], np.float64)[tri]
    col = None if batch.get('colors') is None else np.asarray(batch['colors'])[tri]
    return {tuple(np.round(pos[i], 4).ravel()): (None if col is None else tuple(col[i].ravel()))
            for i in range(len(tri))}


def compare(cfg=None):
    """Per batch: triangles before/after, removed/added, recoloured, and how
    many changed triangles lie neither on the wall's plaster plane nor
    within 1.2 m of the entrance axis."""
    import domovy as D
    face, u, half, head = settings(cfg)
    f = D.faces_of(D.outline('buildings.json', D.COMPLEX))[face]
    old = {b['name']: b for b in D.read_pack(D.PACK)}
    new = {b['name']: b for b in patched_batches(cfg)}
    report = {}
    for name in old:
        ka, kb = keyed(old[name]), keyed(new[name])
        common = ka.keys() & kb.keys()
        recoloured = [k for k in common if ka[k] != kb[k]]
        changed = (ka.keys() ^ kb.keys())
        elsewhere, where = 0, []
        for k in list(changed) + recoloured:
            c = np.asarray(k).reshape(3, 3)
            uu, dd = f.local(c[:, 0], c[:, 2])
            on_plaster = np.all(np.abs(dd - D.INFILL) < .002) and np.all(np.abs(dd) < 1)
            if not (on_plaster or (np.abs(uu - u) < 1.2).all()):
                elsewhere += 1
                where.append([round(float(v), 2) for v in c.mean(0)])
        report[name] = dict(triangles=[len(ka), len(kb)], removed=len(ka.keys() - kb.keys()),
                            added=len(kb.keys() - ka.keys()), recoloured=len(recoloured),
                            elsewhere=elsewhere, elsewhere_centroids=sorted(where)[:8])
    return report


def compare_installed():
    import domovy as D

    archived = HERE / 'DomovyThreshold.bytes'
    for path, sha in (
        (archived, 'd65bbb19c28bb58b5ddb06e33bc7d650acb8126c44c0bdd290fb84f16be1cd73'),
        (HERE / 'recipe.diff', '2186288f9f3ed3ebfcf01a1fe0474d66bf3955dd48b99615364a1ff17db3b48a'),
    ):
        if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            raise ValueError(f'The archived #263 reference changed: {path.name}')

    _, layer = D.generate()
    door = layer.side_door
    preview = {b['name'].split(' · ')[-1]: b for b in D.read_pack(archived)}
    packed = {b['name']: b for b in D.read_pack(D.PACK)}
    report = {}
    for old_name, mesh, packed_name in (
        ('stone', door.stone, layer.lime(door.face).name),
        ('glazing', door.glass, layer.glazing.name),
        ('metal', door.metal, layer.metal.name),
        ('threshold', door.paving, layer.paving.name),
        ('lamp', door.lamp, door.lamp.name),
    ):
        original = preview[old_name]['positions']
        live = packed[packed_name]['positions'][-len(mesh.points):]
        np.testing.assert_array_equal(live, np.asarray(mesh.points, dtype=np.float32), err_msg=old_name)
        np.testing.assert_allclose([live.min(0), live.max(0)], [original.min(0), original.max(0)],
                                   atol=.025, rtol=0, err_msg=old_name)
        report[old_name] = dict(proposal=len(preview[old_name]['indices']), installed=mesh.triangles())
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--diff', action='store_true', help='print the archived source diff')
    args = parser.parse_args()
    if args.diff:
        print((HERE / 'recipe.diff').read_text(encoding='utf-8'), end='')
        return
    historical_inputs = 'recipe' in json.loads((HERE / 'cluster.json').read_text(encoding='utf-8'))
    report = compare() if historical_inputs else compare_installed()
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
