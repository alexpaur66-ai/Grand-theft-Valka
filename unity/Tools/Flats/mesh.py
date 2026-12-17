"""Generate apartment meshes in local XYZ metres with +Y up."""

from itertools import product
from math import cos, hypot, isfinite, pi, radians, sin, tau
import re


MATERIALS = frozenset("paint wood metal fabric ceramic paper glass glow".split())
HEX_COLOR = re.compile(r"#[0-9a-fA-F]{6}")


def _xyz(values):
    value = tuple(float(part) for part in values)
    if len(value) != 3 or not all(isfinite(part) for part in value):
        raise ValueError("Expected three finite XYZ components")
    return value


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _cross(a, b):
    x, y, z = a
    u, v, w = b
    return y * w - z * v, z * u - x * w, x * v - y * u


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _unit(vector):
    length = hypot(*vector)
    if length == 0:
        raise ValueError("Cannot normalize a zero-length vector")
    return tuple(part / length for part in vector)


def _direction(angle):
    return tuple(0.0 if abs(part) < 1e-15 else part for part in (cos(angle), sin(angle)))


def _placed(vertices, center, turn):
    if not isfinite(turn):
        raise ValueError("Turn must be finite")
    if turn % 360:
        c, s = _direction(radians(turn % 360))

        def rotate(vector):
            x, y, z = vector
            return c * x + s * z, y, -s * x + c * z

        vertices = ((rotate(point), rotate(normal)) for point, normal in vertices)
    return [
        (tuple(x + offset for x, offset in zip(point, center)), normal)
        for point, normal in vertices
    ]


def _box_geometry(half, radius):
    """Cover the inset box with plane, cylinder and sphere patches."""
    core = tuple(part - radius for part in half)
    steps = 3
    vertices, triangles = [], []
    indices = {}

    def vertex(signs, weights):
        normal = _unit(tuple(s * weight for s, weight in zip(signs, weights)))
        point = tuple(s * h + radius * n for s, h, n in zip(signs, core, normal))
        pair = point, normal
        if pair not in indices:
            indices[pair] = len(vertices)
            vertices.append(pair)
        return indices[pair]

    def patch(*polygon):
        first = polygon[0]
        a, normal = vertices[first]
        for j in range(1, len(polygon) - 1):
            second, third = polygon[j:j + 2]
            ab = _sub(vertices[second][0], a)
            ac = _sub(vertices[third][0], a)
            if _dot(_cross(ab, ac), normal) < 0:
                second, third = third, second
            triangles.append((first, second, third))

    for axis in range(3):
        u, v = (axis + 1) % 3, (axis + 2) % 3
        weights = [0, 0, 0]
        weights[axis] = 1
        if core[u] > 0 and core[v] > 0:
            for side in (-1, 1):
                signs = [0, 0, 0]
                signs[axis] = side
                polygon = []
                for du, dv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    signs[u], signs[v] = du, dv
                    polygon.append(vertex(signs, weights))
                patch(*polygon)

        if radius and core[axis] > 0:
            for du, dv in product((-1, 1), repeat=2):
                signs = [0, 0, 0]
                signs[u], signs[v] = du, dv
                strip = []
                weights[axis] = 0
                for step in range(steps + 1):
                    weights[u], weights[v] = steps - step, step
                    signs[axis] = -1
                    start = vertex(signs, weights)
                    signs[axis] = 1
                    strip.append((start, vertex(signs, weights)))
                for (a, b), (c, d) in zip(strip, strip[1:]):
                    patch(a, b, d, c)

    if radius:
        for signs in product((-1, 1), repeat=3):
            # The octant samples the same normal directions as the edge strips.
            grid = {
                (i, j): vertex(signs, (i, j, steps - i - j))
                for i in range(steps + 1)
                for j in range(steps + 1 - i)
            }
            for i in range(steps):
                for j in range(steps - i):
                    patch(grid[i, j], grid[i + 1, j], grid[i, j + 1])
                    if i + j < steps - 1:
                        patch(grid[i + 1, j], grid[i + 1, j + 1], grid[i, j + 1])
    return vertices, triangles


class Mesh:
    """Indexed geometry with parallel position, normal, sRGB8 and material buffers.

    Triangle indices have outward right-hand winding. Each primitive returns
    the axis-aligned bounds of its emitted vertices. The bounds attribute covers
    all vertices and starts at None.
    """

    def __init__(self):
        self.vertices = []
        self.normals = []
        self.colors = []
        self.materials = []
        self.triangles = []
        self.bounds = None

    def _append(self, vertices, triangles, color, material):
        if not isinstance(color, str) or not HEX_COLOR.fullmatch(color):
            raise ValueError("Expected a color in #rrggbb format")
        if material not in MATERIALS:
            raise ValueError(f"Unknown apartment material: {material!r}")
        rgb = tuple(bytes.fromhex(color[1:]))
        positions, normals = zip(*vertices)
        axes = tuple(zip(*positions))
        low = tuple(min(axis) for axis in axes)
        high = tuple(max(axis) for axis in axes)

        offset = len(self.vertices)
        self.vertices.extend(positions)
        self.normals.extend(normals)
        self.colors.extend([rgb] * len(positions))
        self.materials.extend([material] * len(positions))
        self.triangles.extend((a + offset, b + offset, c + offset) for a, b, c in triangles)
        if self.bounds is None:
            self.bounds = low, high
        else:
            old_low, old_high = self.bounds
            self.bounds = (
                tuple(map(min, low, old_low)),
                tuple(map(max, high, old_high)),
            )
        return low, high

    def box(self, center, size, color, material="paint", turn=0, radius=0):
        """Add a box with full XYZ size and a bevel limited by its shortest side."""
        center, size = _xyz(center), _xyz(size)
        if min(size) <= 0 or not isfinite(radius) or radius < 0:
            raise ValueError("Box size must be positive and bevel radius nonnegative")
        half = tuple(part / 2 for part in size)
        vertices, triangles = _box_geometry(half, min(radius, *half))
        return self._append(_placed(vertices, center, turn), triangles, color, material)

    def rod(self, a, b, r, color, material="metal", sides=12, top=None):
        """Add a capped cylinder, frustum or cone from a to b."""
        a, b = _xyz(a), _xyz(b)
        top = r if top is None else top
        if (not all(isfinite(radius) and radius >= 0 for radius in (r, top))
                or max(r, top) == 0):
            raise ValueError("Rod needs nonnegative radii and at least one positive end")
        if not isinstance(sides, int) or sides < 3:
            raise ValueError("Rod needs at least three sides")

        delta = _sub(b, a)
        length = hypot(*delta)
        axis = _unit(delta)
        ref_axis = min(range(3), key=lambda k: abs(axis[k]))
        ref = tuple(float(k == ref_axis) for k in range(3))
        u = _unit(_cross(ref, axis))
        v = _cross(axis, u)

        def radial(angle):
            c, s = _direction(angle)
            return tuple(c * x + s * y for x, y in zip(u, v))

        def side_normal(direction):
            return _unit(tuple(length * d + (r - top) * n for d, n in zip(direction, axis)))

        def rim(center, radius, direction):
            return tuple(p + radius * d for p, d in zip(center, direction))

        angle = tau / sides
        directions = [radial(i * angle) for i in range(sides)]
        normals = [side_normal(direction) for direction in directions]
        vertices, triangles = [], []
        for center, radius in ((a, r), (b, top)):
            # An apex has a different limiting normal at each wedge.
            if radius:
                vertices.extend(
                    (rim(center, radius, direction), normal)
                    for direction, normal in zip(directions, normals)
                )
            else:
                vertices.extend(
                    (center, side_normal(radial((i + 0.5) * angle))) for i in range(sides)
                )

        for i in range(sides):
            j = (i + 1) % sides
            if r:
                triangles.append((i, j, sides + (j if top else i)))
            if top:
                triangles.append((i, sides + j, sides + i))

        for center, radius, normal in ((a, r, tuple(-n for n in axis)), (b, top, axis)):
            if radius:
                hub = len(vertices)
                vertices.append((center, normal))
                vertices.extend((rim(center, radius, direction), normal) for direction in directions)
                for i in range(sides):
                    first = hub + 1 + i
                    second = hub + 1 + (i + 1) % sides
                    triangles.append(
                        (hub, second, first) if center == a else (hub, first, second)
                    )
        return self._append(vertices, triangles, color, material)

    def oval(self, center, radii, color, material="fabric", turn=0):
        """Add an ellipsoid with smooth normals and XYZ half lengths."""
        center, radii = _xyz(center), _xyz(radii)
        if min(radii) <= 0:
            raise ValueError("Oval radii must be positive")
        sides, bands = 16, 8
        directions = [_direction(j * tau / sides) for j in range(sides)]
        vertices = [((0, -radii[1], 0), (0, -1, 0))]
        for i in range(1, bands):
            width, y = _direction(pi * (i / bands - 0.5))
            for x, z in directions:
                unit = width * x, y, width * z
                point = tuple(p * radius for p, radius in zip(unit, radii))
                normal = _unit(tuple(p / radius for p, radius in zip(unit, radii)))
                vertices.append((point, normal))
        north = len(vertices)
        vertices.append(((0, radii[1], 0), (0, 1, 0)))

        triangles = []
        for i in range(sides):
            j = (i + 1) % sides
            triangles.append((0, 1 + i, 1 + j))
            for band in range(bands - 2):
                start = 1 + band * sides
                a, b = start + i, start + j
                triangles.extend(((a, a + sides, b + sides), (a, b + sides, b)))
            last_ring = north - sides
            triangles.append((last_ring + i, north, last_ring + j))
        return self._append(_placed(vertices, center, turn), triangles, color, material)

    def face(self, points, color, material="paint"):
        """Add a flat triangle or convex planar quad in outward winding."""
        points = tuple(_xyz(point) for point in points)
        if len(points) not in (3, 4):
            raise ValueError("Face needs three or four XYZ points")
        a, b, c = points[:3]
        normal = _unit(_cross(_sub(b, a), _sub(c, a)))
        if len(points) == 4:
            scale = max(hypot(*_sub(p, a)) for p in points[1:])
            if abs(_dot(_sub(points[3], a), normal)) > 1e-7 * scale:
                raise ValueError("Quad must be planar")
            for i in range(4):
                ab = _sub(points[(i + 1) % 4], points[i])
                bc = _sub(points[(i + 2) % 4], points[(i + 1) % 4])
                if _dot(_cross(ab, bc), normal) <= 0:
                    raise ValueError("Quad must be convex and consistently wound")
        triangles = [(0, 1, 2), (0, 2, 3)] if len(points) == 4 else [(0, 1, 2)]
        return self._append([(point, normal) for point in points], triangles, color, material)
