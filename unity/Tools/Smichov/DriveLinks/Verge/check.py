"""Check visible stone, sidewalk clearance and tall-camera bounds against PG01."""
import argparse
import json
from pathlib import Path

import numpy as np
import shapely as sh

import build
from domovy import read_pack
from HillGarage.ground import Ground, box_corners
from geometry import RES


def verify(ground, top_path=None, street_path=None):
    meshes = build.meshes(ground)
    regenerated = build.meshes(ground)
    rows = np.asarray(build.contacts(), '<f4')
    tops = np.asarray(build.camera_tops(ground), '<f4')
    np.testing.assert_array_equal(tops[:, :5], rows)
    hulls = sh.polygons([box_corners(*row) for row in rows])
    lookup = sh.STRtree(hulls)
    facets = 0
    for batch, other in zip(meshes, regenerated, strict=True):
        assert (RES / (batch['texture'].partition('/')[2] + '.png')).is_file()
        for attr in ('positions','normals','uvs','colors','indices'):
            np.testing.assert_array_equal(batch[attr], other[attr])
        xyz, idx, n = batch['positions'], batch['indices'], batch['normals']
        faces = xyz[idx].astype(float)
        cross = np.cross(faces[:, 1]-faces[:, 0], faces[:, 2]-faces[:, 0])
        assert np.all(np.einsum('ij,ij->i', cross, n[idx].sum(axis=1)) > 0), batch['name']
        facets += len(faces)
        if batch['name'].endswith('gravel verges'):
            p = faces.mean(axis=1)
            supports = [ground.sample(x,z) for x,_,z in p]
            assert all(kind in ('grass','gravel') for _,kind in supports)
            separation = p[:, 1]-[height for height,_ in supports]
            assert np.min(separation) > -.003 and np.max(separation) < .032
        else:
            points, adjacent = lookup.query(sh.points(xyz[:, [0,2]]), predicate='intersects')
            covered = tops[adjacent, 5] + 1e-5 >= xyz[points, 1]
            assert len(np.unique(points[covered])) == len(xyz), batch['name']

    if top_path:
        header = Path(top_path).read_text(encoding='utf-8-sig').splitlines()[0]
        assert header == 'x,z,halfWidth,halfLength,yaw,top', header
        installed = np.loadtxt(top_path, delimiter=',', skiprows=1, dtype='<f4')
        start = 113  # After the HillHomes cheek, before the Na Konvářce gate.
        np.testing.assert_array_equal(installed[start:start+len(rows), :5], rows)
        np.testing.assert_array_equal(installed[start:start+len(rows), 5], tops[:, 5])
        # The street lamps and stop bin follow these wall contacts.
        np.testing.assert_array_equal(ground.obstacles[12931:12931+len(rows)].astype('<f4'), rows)
        print(f'PASS {start} earlier camera tops and {len(rows)} new tops match the wall contacts')
    if street_path:
        names = {batch['name'] for batch in meshes}
        installed = [batch for batch in read_pack(street_path) if batch['name'] in names]
        for batch, packed in zip(meshes, installed, strict=True):
            for attr in ('name', 'part', 'texture', 'mode', 'smoothness', 'metallic',
                         'positions', 'normals', 'uvs', 'colors', 'indices'):
                np.testing.assert_array_equal(batch[attr], packed[attr])
        print('PASS installed Street batches match the verified geometry and material')
    print('PASS deterministic meshes, winding, footings, clear walkable verge and camera cap heights')
    print(f'{len(meshes)} batches, {facets} triangles')
    print(json.dumps(build.inventory(ground), indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ground', type=Path)
    parser.add_argument('--camera-tops', type=Path)
    parser.add_argument('--street', type=Path)
    args = parser.parse_args()
    verify(Ground(args.ground), args.camera_tops, args.street)
