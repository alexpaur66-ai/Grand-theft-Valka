"""Fit the evidenced openings to the existing shared road and pavement boundary."""
from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np
import shapely as sh
from shapely import Point

from geometry import elevation
from surfaces import CURB
from KerbRamps.kerb_ramps import CAP, CAP_WIDTH, FASCIA, TAPER, WIDTH

BEVEL = .028
# Below the representable width of a clipped edge at the measured sites.
MIN_PACKED_ALTITUDE = .00002
CAP_RELIEF = .002
# The snapped sidewalk and unsnapped kerb can disagree by a few millimetres.
# Lower the sidewalk up to the seam without changing any asphalt triangle.
SEAM_OVERLAP = .035
# Allow for the existing pavement grade in addition to the authored rise.
GRADE_ALLOWANCE = .12
EPSILON = 1e-9


def normalise(rows):
    return rows / np.linalg.norm(rows, axis=-1, keepdims=True)


def weights(point, triangle):
    a, b, c = triangle
    v = np.linalg.solve(np.column_stack((b-a, c-a)), (point-a).T).T
    return np.column_stack((1-v.sum(axis=1), v))


def triangulate(shape):
    if shape.is_empty or shape.area < EPSILON:
        return np.empty((0, 3, 2))
    faces = sh.get_parts(sh.constrained_delaunay_triangles(shape))
    vertices = sh.get_coordinates(faces).reshape(-1, 4, 2)[:, :3]
    packed = vertices.astype('<f4').astype(float)
    d, v = packed[:, 1]-packed[:, 0], packed[:, 2]-packed[:, 0]
    signed = d[:, 0]*v[:, 1]-d[:, 1]*v[:, 0]
    vertices[signed > 0] = vertices[signed > 0][:, [0, 2, 1]]
    longest = np.linalg.norm(np.roll(packed, -1, axis=1)-packed, axis=2).max(axis=1)
    return vertices[np.abs(signed) > np.maximum(1e-8, longest*MIN_PACKED_ALTITUDE)]


@dataclass
class Panel:
    xy: np.ndarray
    rise: np.ndarray
    depth: np.ndarray
    cap: np.ndarray
    chainage: np.ndarray
    strip: int


class Openings:
    def __init__(self, road):
        specs = json.loads(Path(__file__).with_name('ramps.json').read_text(encoding='utf-8'))
        sites = [r for way in specs['sites'] if way['chosen'] for r in way['ramps'] if r['usable']]
        polygons = sh.get_parts(sh.orient_polygons(road, exterior_cw=True))
        rings = sh.segmentize(sh.get_rings(polygons), 1.05)
        picked = [[] for _ in rings]
        for site in sites:
            point = Point(site['x'], site['z'])
            index = int(np.argmin(sh.distance(rings, point)))
            ring = rings[index]
            if ring.distance(point) > .02:
                raise ValueError(f"Mapped ramp {site['node']} has moved off its kerb")
            picked[index].append((ring.project(point), site))
        self.trim = {}
        self.panels = []
        self.areas = []
        self.caps = []
        self.fascias = []
        for ring, local_sites in zip(rings, picked):
            if local_sites:
                self._fit_ring(np.asarray(ring.coords), sorted(local_sites))
        self.footprint = sh.union_all(self.areas)
        self.polys = sh.polygons(np.asarray([p.xy for p in self.panels]))
        self.index = sh.STRtree(self.polys)
        left, right = self.index.query(self.polys, predicate='intersects')
        other = left < right
        overlap = sh.intersection(self.polys[left[other]], self.polys[right[other]])
        if np.any(sh.area(overlap) > EPSILON):
            raise ValueError('Ramp panels cover the same pavement')

    def _fit_ring(self, boundary, sites):
        edges = np.diff(boundary, axis=0)
        lengths = np.linalg.norm(edges, axis=1)
        chain = np.r_[0., np.cumsum(lengths)]
        normal = normalise(edges[:, ::-1] * [-1, 1])
        # Meet at the exact offset-lines intersection when the actual kerb turns.
        mitres = np.vstack((normal[0], (normal[:-1]+normal[1:]) /
                            (1+np.sum(normal[:-1]*normal[1:], axis=1))[:, None], normal[-1]))
        half, span = WIDTH/2, WIDTH/2+TAPER
        intervals = []
        for centre, row in sites:
            start, end = centre-span, centre+span
            if not 0 < start < end < chain[-1]:
                raise ValueError('A ramp crosses the road ring origin')
            if intervals and start < intervals[-1][1]:
                before, _, group = intervals[-1]
                if row['depth_m'] != group[0][1]['depth_m'] or row['lip_m'] != group[0][1]['lip_m']:
                    raise ValueError('Overlapping openings use different profiles')
                intervals[-1] = before, end, [*group, (centre, row)]
            else:
                intervals.append((start, end, [(centre, row)]))
        for start, end, group in intervals:
            thresholds = [start, end]
            for centre, _ in group:
                thresholds.extend((centre-half, centre+half))
            thresholds.extend((a[0]+b[0])*.5 for a, b in zip(group, group[1:]))
            units = np.unique(np.r_[thresholds, chain[(chain>start)&(chain<end)]])
            distance = np.minimum.reduce([np.abs(units-centre) for centre, _ in group])
            lip = group[0][1]['lip_m']
            depth = group[0][1]['depth_m'] + GRADE_ALLOWANCE
            cap = lip + (CAP-lip)*np.clip((distance-half) / TAPER, 0, 1)
            fascia = np.maximum(0., cap-(CAP-FASCIA))
            idx = np.searchsorted(chain, units, side='right') - 1
            miter_at_vertex = np.isin(units, chain[idx])
            offset = normal[idx].copy()
            offset[miter_at_vertex] = mitres[idx[miter_at_vertex]]
            q = boundary[idx] + edges[idx]*((units-chain[idx])/lengths[idx])[:, None]
            width = np.array([-SEAM_OVERLAP, 0., BEVEL, CAP_WIDTH, depth])
            grid = q[:, None, :] + offset[:, None, :]*width[None, :, None]
            # Follow the exact stone edge through bends. Behind the stone use
            # a common approach direction so tiny inner edges cannot fold over.
            direction = np.mean([row['normal'] for _, row in group], axis=0)
            direction /= np.linalg.norm(direction)
            grid[:, -1] = grid[:, -2] + direction*(depth-CAP_WIDTH)
            back = np.full(len(cap), CURB)
            cap_contact = np.minimum(cap, CURB)
            bevel = cap + CAP_RELIEF*np.minimum((CAP-cap)/.01, 1)
            base = np.column_stack((fascia, fascia, cap_contact, cap_contact, back))
            decorative = np.column_stack((fascia, fascia, bevel, cap, back))
            outline = np.vstack((grid[:, 0], grid[-1, 1:], grid[-2::-1, -1], grid[0, -2:0:-1]))
            area = sh.Polygon(outline)
            if not area.is_valid:
                raise ValueError('Ramp offset folds behind the granite edge')
            self.areas.append(area)
            self._fascia(q, fascia, units/5.05)
            for i in range(len(q)-1):
                for j in range(len(width)-1):
                    a, b, c, d = (i, j), (i+1, j), (i+1, j+1), (i, j+1)
                    for corner in ((a, b, c), (a, c, d)):
                        u, v = map(np.asarray, zip(*corner))
                        self.panels.append(Panel(grid[u, v], base[u, v], width[v],
                                                 decorative[u, v], units[u], j))
            for i in np.flatnonzero((chain[:-1]<end)&(chain[1:]>start)):
                frac = np.clip((np.array([start,end])-chain[i])/lengths[i],0,1)
                key = tuple(boundary[i:i+2].ravel())
                self.trim.setdefault(key,[]).append(frac)

    def unchanged_kerbs(self, edges, order):
        """Retain the exact ordinary kerb outside the longitudinal taper limits."""
        if not any(tuple(edge.ravel()) in self.trim for edge in edges):
            return edges, order, np.zeros(len(order)), np.ones(len(order)), np.linalg.norm(np.diff(edges,axis=1)[:,0],axis=1)
        segments, keep, start, end, length = [], [], [], [], []
        for edge, k in zip(edges,order):
            cuts = self.trim.get(tuple(edge.ravel()),[])
            a,b = edge
            whole = np.linalg.norm(b-a)
            cursor = 0.
            for lo,hi in [*cuts,(1.,1.)]:
                if lo>cursor:
                    segments.append([a if cursor==0 else a+(b-a)*cursor,b if lo==1 else a+(b-a)*lo])
                    keep.append(k)
                    start.append(cursor)
                    end.append(lo)
                    length.append(whole)
                cursor=hi
        return np.asarray(segments),np.asarray(keep),np.asarray(start),np.asarray(end),np.asarray(length)

    def grade(self, tri, terrain):
        """Cut only affected triangles and keep the original plane as the local datum."""
        envelope = sh.box(*np.r_[tri.min((0, 1)), tri.max((0, 1))])
        if not self.footprint.intersects(envelope):
            return None
        shapes = sh.polygons(tri)
        left, right = self.index.query(shapes, predicate='intersects')
        if not len(left):
            return None
        groups = {}
        for i,j in zip(left,right):
            groups.setdefault(i,[]).append(j)
        result, elevations = [], []
        last=0
        for i, panels in sorted(groups.items()):
            patch = []
            for j in panels:
                clipped=sh.intersection(shapes[i],self.polys[j])
                if clipped.area > EPSILON:
                    patch.append((j, clipped))
            if not patch:
                continue
            if i>last:
                result.append(tri[last:i])
                elevations.append(terrain[last:i]+CURB)
            clipped_away=triangulate(sh.difference(shapes[i], self.footprint))
            if len(clipped_away):
                result.append(clipped_away)
                elevations.append((weights(clipped_away.reshape(-1,2),tri[i])@terrain[i]).reshape(-1,3)+CURB)
            for j,shape in patch:
                pieces=triangulate(shape)
                if not len(pieces): continue
                flat=pieces.reshape(-1,2)
                datum=weights(flat,tri[i])@terrain[i]
                panel=self.panels[j]
                w=weights(flat,panel.xy)
                h=datum+w@panel.rise
                result.append(pieces)
                elevations.append(h.reshape(-1, 3))
                if panel.strip in (1, 2):
                    self._cap(pieces,datum,w,panel)
            last=i+1
        if not result: return None
        if last<len(tri):
            result.append(tri[last:])
            elevations.append(terrain[last:]+CURB)
        return np.concatenate(result), np.concatenate(elevations)

    def _cap(self,pieces,datum,w,panel):
        xy=pieces.reshape(-1,2)
        height=datum+w@panel.cap
        u=w@panel.depth
        chain=w@panel.chainage
        p=np.column_stack((xy[:,0],height,xy[:,1])).reshape(-1,3,3)
        if panel.strip == 1:
            granite_u = np.interp(u, [0, BEVEL], [.78, .94])
            tint = (241, 240, 233, 255)
        else:
            granite_u = np.interp(u, [BEVEL, CAP_WIDTH], [.01, .99])
            tint = (228, 226, 218, 255)
        station = (chain/5.05).reshape(-1, 3)
        uv = np.column_stack((granite_u, station.ravel())).reshape(-1, 3, 2)
        self.caps.append((p, uv, tint))
    def _fascia(self, edge, offset, station):
        # The sidewalk is rounded before it is triangulated. It can stop just
        # behind this unsnapped edge, so the exposed road face must span the
        # mapped ring instead of relying on shared vertices in the cap mesh.
        x, z = edge.T
        datum = elevation(x, z)
        top = np.column_stack((x, datum+offset, z))
        bottom = np.column_stack((x, datum-.06, z))
        pos = np.stack((top[:-1], top[1:], bottom[1:], bottom[:-1]), axis=1)
        uv = np.stack((np.full((len(edge)-1, 4), [.96, .96, .015, .015]),
                       np.column_stack((station[:-1], station[1:], station[1:], station[:-1]))),
                      axis=-1)
        order = [0, 1, 2, 0, 2, 3]
        self.fascias.append((pos[:, order].reshape(-1, 3, 3),
                             uv[:, order].reshape(-1, 3, 2), (200, 198, 195, 255)))

    def finish(self, meshes):
        parts = self.caps + self.fascias
        if not parts:
            return
        pos = np.concatenate([part[0] for part in parts])
        uv = np.concatenate([part[1] for part in parts])
        colors = np.concatenate([np.tile(tint, (3*len(faces), 1)) for faces, _, tint in parts])
        norm = normalise(np.cross(pos[:, 1]-pos[:, 0], pos[:, 2]-pos[:, 0]))
        meshes.append(dict(name='Granite ramp caps', texture='Smichov/Granite', positions=pos.reshape(-1, 3),
                           normals=np.repeat(norm, 3, axis=0), uvs=uv.reshape(-1, 2), colors=colors,
                           indices=np.arange(len(pos)*3), doubleSided=True, smoothness=.23))
