"""Compare the OSM platforms, PG01 sidewalk, fitted inlays and tram sweep."""
import gzip
import json
import struct
import unittest

import numpy as np
from PIL import Image
import shapely as sh

import tactile as t


def batches(name, texture=None):
    """Read the final float32 triangles, including the other tracks at Anděl."""
    with gzip.open(t.RES/name, 'rb') as stream:
        magic, length = struct.unpack('<4sI', stream.read(8))
        if magic != b'PD01':
            raise ValueError(name)
        for item in json.loads(stream.read(length))['batches']:
            nv, ni = item['nv'], item['ni']
            xyz = np.frombuffer(stream.read(nv*12), '<f4').reshape(-1, 3)
            stream.read(nv*(12 + 8*item['hasUV'] + 4*item['hasColor']))
            idx = np.frombuffer(stream.read(ni*4), '<u4').reshape(-1, 3)
            if texture is None or item['texture'] == texture:
                yield item, xyz[idx].astype(float)


def sweep(s, margin=None):
    # StreetTram.AtBogieCenters interpolates by CSV row, not polyline length.
    # Distances here are 2D. The animated mirrors sit above the contact boxes.
    track = np.loadtxt(t.RES.parent/'Transit/Track.csv', skiprows=1, delimiter=',', usecols=(0,1))
    def at(station):
        i = station.astype(int)
        return track[i] + (station-i)[:, None]*(track[i+1]-track[i])
    a, b = at(s-3.35), at(s+3.35)
    forward = (b-a)/np.linalg.norm(b-a, axis=1)[:, None]
    right = forward[:, ::-1]*[1,-1]
    if margin is None:
        # Union of the three overlapping rectangles in StreetTram.Refresh.
        side = np.array([[.98, -7.23], [.98, -6.32], [1.27, -6.32],
                         [1.27, 6.32], [.98, 6.32], [.98, 7.23]])
    else:
        # StreetTram.Pose.Occupied uses the full rectangle for braking.
        side = np.array([[1.27+margin, -7.23-margin], [1.27+margin, 7.23+margin]])
    x, z = np.concatenate((side, -side)).T
    return sh.polygons((a+b)[:,None,:]*.5 + x[:,None]*right[:,None,:] + z[:,None]*forward[:,None,:])


class PlatformTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sites = t.platforms()
        groups, cls.obstacles = t.ground(cls.sites)
        cls.walk = np.concatenate([xyz for k, xyz in groups if k == 2])
        cls.faces = sh.polygons(cls.walk[:, :, [0, 2]])
        cls.sidewalk = sh.union_all(cls.faces)
        (cls.item, cls.mesh), = batches(t.PACK)
        cls.tris = sh.polygons(cls.mesh[:, :, [0, 2]])
        cls.paving = sh.union_all(cls.tris)

    def test_support(self):
        # A triangle's vertices must all be over the same sidewalk face.
        # Compare their heights to that face's plane after PD01 rounding.
        footprints = sh.STRtree(self.faces)
        owner = footprints.nearest(sh.centroid(self.tris))
        pts = sh.points(self.mesh[:, :, [0, 2]])
        self.assertLess(sh.distance(pts, self.faces[owner,None]).max(), 1e-5)
        a, b, c = self.walk[owner].transpose(1,0,2)
        n = np.cross(b-a, c-a)
        height = np.einsum('ijk,ik->ij', self.mesh-a[:,None,:], n)/n[:,1,None]
        np.testing.assert_allclose(height, .006, atol=.00001)
        self.assertLess(len(self.mesh), 250)
        self.assertAlmostEqual(self.paving.area, sh.area(self.tris).sum(), places=5)
        self.assertTrue(self.sites['A'].union(self.sites['B']).covers(self.paving))
        for ref in 'AB':
            self.assertGreater(self.paving.intersection(self.sites[ref]).area, 28)
        edge = self.paving.distance(self.sidewalk.boundary)
        gap = sh.distance(self.obstacles, self.paving).min()
        self.assertGreater(edge, .23)
        self.assertGreater(gap, .08)
        print(f'{len(self.mesh)} triangles, {self.paving.area:.2f} m², '
              f'{edge:.3f} m from sidewalk edge, {gap:.3f} m from posts')

    def test_surface(self):
        self.assertEqual(self.item['texture'], 'Smichov/TactilePaving')
        self.assertEqual(self.item['mode'], 'solid')
        self.assertTrue(self.item['hasUV'])
        rgba = np.asarray(Image.open(t.RES/t.TILE)).astype(float)
        self.assertEqual(rgba.shape, (256, 256, 4))
        # Maintain a light track-facing stripe and relief in the six stud rows.
        self.assertGreater(rgba[:,8:56,:3].mean() - rgba[:,72:248,:3].mean(), 85)
        self.assertGreater(rgba[16::32,80::32,3].min() - rgba[16::32,96::32,3].max(), 100)

    def test_sweep(self):
        s = np.arange(1025*40, 1255*40+1)/40
        poses = sweep(s)
        margin = sh.distance(sweep(s,.38), self.paving).min()
        self.assertGreater(margin, np.hypot(.28,.28))  # stationary walker on the inlay
        steel = np.concatenate([xyz for _, xyz in batches('Street.bytes', 'Smichov/Rail')])
        rails = sh.polygons(steel[:, :, [0, 2]])
        self.assertGreater(sh.distance(rails, self.paving).min(), 1.3)
        for ref, area in self.sites.items():
            walk = self.sidewalk.intersection(area)
            inlay = self.paving.intersection(area)
            gap = sh.distance(poses, area)
            curb_gap = sh.distance(poses, walk).min()
            steel_area = sh.area(sh.intersection(rails, area)).sum()
            print(f'{ref}    mapped {area.area:.2f} m², sidewalk {walk.area:.2f} m², '
                  f'rail overlap {steel_area:.3f} m², min contact gaps '
                  f'mapped {gap.min():.3f} m / sidewalk {curb_gap:.3f} m')
            self.assertGreater(curb_gap, .49)
            if ref in 'AB':
                clearance = sh.distance(poses, inlay).min()
                self.assertGreater(clearance, .95)
                print(f'     inlay {inlay.area:.2f} m², min contact gap {clearance:.3f} m')
            if gap.min() == 0:
                hit = gap == 0
                # A corner can lie inside the coach even if the centreline
                # stays more than a half-width away through the whole turn.
                corners = sh.points(sh.get_coordinates(area)[:-1])
                boxes = poses[hit, None]
                depth = sh.distance(corners, sh.boundary(boxes))
                depth[~sh.contains(boxes, corners)] = 0
                print(f'     {hit.sum()} samples enter mapped {ref} from station '
                      f'{s[hit].min():.3f} to {s[hit].max():.3f} m, '
                      f'deepest corner {depth.max():.3f} m inside a box')
        print(f'{len(s)} poses, min expanded braking box clearance {margin:.3f} m')


if __name__ == '__main__':
    unittest.main()
