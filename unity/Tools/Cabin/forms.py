"""Small parts in millimetres. Right, up, forward in the GT's Unity frame."""
from math import cos, radians, sin, tau

import numpy as np
import shapely as sh


# Finish name is also the key for the project's special paint and chrome shaders.
FINISHES = {
    'chrome': (.85, .94, '', 'solid'),
    'alloy': (.53, .51, '', 'solid'),
    'ebonite': (.27, .03, '', 'solid'),
    'paint': (.82, .14, '', 'solid'),
    'wood': (.49, .06, 'Walnut', 'solid'),
    'hide': (.28, 0, 'Hide', 'solid'),
    'print': (.25, 0, 'Transfers', 'unlit'),
    'bulb': (.25, 0, '', 'unlit'),
    'lens': (.77, 0, '', 'glass'),
}


def turn(x=0, y=0, z=0):
    # Column vectors. Rotate local Z first so a wheel turns on its own shaft.
    matrix = np.eye(3)
    for axis, angle in enumerate([x, y, z]):
        i, j = (axis+1) % 3, (axis+2) % 3
        rot = np.eye(3)
        c, s = cos(radians(angle)), sin(radians(angle))
        rot[i, i] = rot[j, j] = c
        rot[j, i], rot[i, j] = s, -s
        matrix = matrix @ rot
    return matrix


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def grid_indices(rows, cols):
    a = np.arange(rows*cols).reshape(rows, cols)[:-1, :-1].reshape(-1, 1)
    return a + [0, 1, cols, cols, 1, cols+1]


def swatch(color):
    if isinstance(color, str):
        return tuple(bytes.fromhex(color + ('ff' if len(color) == 6 else '')))
    return color


class Model:
    def __init__(self):
        self.batches = {}

    def frame(self, part='fixed'):
        return Frame(self, part, np.zeros(3), np.eye(3))

    def meshes(self):
        for (part, name), shapes in self.batches.items():
            gloss, metal, texture, mode = FINISHES[name]
            keep_uv = bool(texture) or part == "rearGlass"
            points, normals, colors, indices, uvs = [], [], [], [], []
            offset = 0
            for p, n, c, tri, uv in shapes:
                points.append(p)
                normals.append(n)
                colors.append(c)
                indices.append(tri + offset)
                offset += len(p)
                if keep_uv:
                    assert uv is not None, name
                    uvs.append(uv)
            p = np.concatenate(points).astype('f4') * .001
            n = np.concatenate(normals).astype('f4')
            t = np.concatenate(indices).reshape(-1, 3)
            # Mirror-safe winding, checked after final float32 conversion.
            a, b, c = p[t].transpose(1, 0, 2)
            cross = np.cross(b-a, c-a)
            facing = np.sum(cross * n[t].sum(axis=1), axis=1)
            t[facing < 0] = t[facing < 0, ::-1]
            t = t[np.abs(facing) > 1e-13]
            yield dict(name=name, part=part, smoothness=gloss, metallic=metal,
                       texture='Cabin/' + texture if texture else '', mode=mode,
                       positions=p, normals=n, colors=np.concatenate(colors), indices=t,
                       uvs=np.concatenate(uvs) if keep_uv else None)


class Frame:
    def __init__(self, model, part, origin, rot):
        self.model, self.part = model, part
        self.origin, self.rot = origin, rot

    def separate(self, part):
        return Frame(self.model, part, self.origin, self.rot)

    def at(self, xyz=(0, 0, 0), **angles):
        return Frame(self.model, self.part, self.origin + self.rot @ xyz, self.rot @ turn(**angles))

    def add(self, mat, color, pts, normals, indices, uv=None):
        p = np.asarray(pts).reshape(-1, 3) @ self.rot.T + self.origin
        n = np.broadcast_to(np.asarray(normals).reshape(-1, 3), p.shape) @ self.rot.T
        rgba = np.broadcast_to(np.asarray(swatch(color)).reshape(-1, 4), (len(p), 4))
        st = None if uv is None else np.asarray(uv).reshape(-1, 2)
        shapes = self.model.batches.setdefault((self.part, mat), [])
        shapes.append((p, n, rgba, np.asarray(indices).reshape(-1, 3), st))

    def grid(self, mat, color, pts, normals, uv=None):
        rows, cols, _ = pts.shape
        self.add(mat, color, pts, normals, grid_indices(rows, cols), uv)

    def box(self, mat, color, xyz, size, r=0):
        """Rounded pad. Each individual face maps the entire texture."""
        half = np.array(size) / 2
        r = min(r, min(half)*.99)
        for axis in range(3):
            i, j = (axis+1) % 3, (axis+2) % 3
            def steps(extent):
                return [-extent, -extent+r, extent-r, extent] if r else [-extent, extent]
            x, y = np.meshgrid(steps(half[i]), steps(half[j]))
            for sign in [-1, 1]:
                p = np.empty((*x.shape, 3))
                p[..., i], p[..., j], p[..., axis] = x, y, sign*half[axis]
                if r > 0:
                    core = p.clip(-half+r, half-r)
                    n = unit(p - core)
                    p = core + r*n
                else:
                    n = sign*np.eye(3)[axis]
                uv = None
                if mat in ('wood', 'hide'):
                    scale = p / size + .5
                    uv = scale[..., ([2, 1], [0, 2], [0, 1])[axis]]
                self.grid(mat, color, p+xyz, n, uv)

    def disc(self, mat, color, xyz, radius, depth, segments=36):
        rim = self.at(xyz)
        t = np.linspace(0, tau, segments+1)
        circle = np.stack([np.cos(t), np.sin(t), 0*t], axis=-1)
        z = np.array([[0, 0, -.5], [0, 0, .5]])[:, None] * depth
        p = radius*circle + z
        rim.grid(mat, color, p, np.broadcast_to(circle, p.shape))
        for side in range(2):
            tri = [[segments+1, i, i+1] for i in range(segments)]
            rim.add(mat, color, np.vstack((p[side], z[side])), (0, 0, -1+2*side), tri)

    def ring(self, mat, color, xyz, radius, wire, segments=60, radial=8):
        a, b = np.meshgrid(np.linspace(0, tau, segments+1), np.linspace(0, tau, radial+1))
        radial_dir = np.stack((np.cos(a), np.sin(a), 0*a), axis=-1)
        n = radial_dir*np.cos(b)[..., None]
        n[..., 2] = np.sin(b)
        uv = np.stack((a/tau, b/tau), axis=-1)
        self.grid(mat, color, xyz + radius*radial_dir + wire*n, n, uv)

    def pipe(self, mat, color, path, radius, segments=8):
        path = np.asarray(path)
        tangent = unit(np.gradient(path, axis=0))
        # Transport the section frame even round a bent tube.
        basis = np.eye(3)[np.argmin(abs(tangent[0]))]
        sections = []
        a = np.linspace(0, tau, segments+1)[:, None]
        for direction in tangent:
            normal = np.cross(direction, basis)
            basis = unit(np.cross(normal, direction))
            sections.append(np.cos(a)*basis + np.sin(a)*unit(normal))
        n = np.array(sections)
        self.grid(mat, color, path[:, None] + radius*n, n)

    def plate(self, mat, color, outline, depth, holes=()):
        """Punched metal, with actual bores and inner walls."""
        shape = sh.Polygon(outline, holes)
        faces = sh.get_parts(sh.constrained_delaunay_triangles(shape))
        xy = sh.get_coordinates(faces).reshape(-1, 4, 2)[:, :3].reshape(-1, 2)
        for z, sign in [(0, -1), (depth, 1)]:
            self.add(mat, color, np.column_stack([xy, np.full(len(xy), z)]), (0, 0, sign), np.arange(len(xy)))
        for loop in sh.get_rings(sh.orient_polygons(shape)):
            p = sh.get_coordinates(loop)
            for a, b in zip(p, p[1:]):
                x, y = b-a
                self.add(mat, color, [[*a, 0], [*b, 0], [*a, depth], [*b, depth]],
                         unit(np.array([y, -x, 0])), [0, 1, 2, 2, 1, 3])

    def label(self, xyz, size, rect, circular=False):
        """Opaque decal from a 1024-square transfer sheet, measured from top left."""
        if circular:
            t = np.linspace(0, tau, 81)
            xy = np.vstack(([0, 0], np.column_stack([np.cos(t), np.sin(t)]))) * .5
            tri = [[0, i+1, i+2] for i in range(80)]
        else:
            xy = np.array([[-1, -1], [1, -1], [-1, 1], [1, 1]]) * .5
            tri = [[0, 1, 2], [2, 1, 3]]
        x, y, w, h = rect
        uv = (xy * (w, h) + (x+w/2, 1024-y-h/2)) / 1024
        self.add('print', 'ffffff', xyz + np.column_stack([xy*size, np.zeros(len(xy))]),
                 (0, 0, -1), tri, uv)
