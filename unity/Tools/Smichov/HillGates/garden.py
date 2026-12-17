"""The inferred garden inside the gate. Positive u is uphill, d is into the lawn.

Everything is either a flush surface detail or planting. Keep all hard objects
inside the nine established gate contacts and keep the mapped paths clear.
"""
import math
import random

import numpy as np
import shapely as sh

from buildings import tint
from Konvarce import layer as K

# Surveyed terrain, invented small garden. The lower house is off to the left.
# Stop short of the existing shrubs. Leave the open hillside beyond the beds.
RADIUS = 1.95
BEND = 1.78
BOWL = (-3.72, 4.22)
STONE = ('958e77', '7b7b67', '857c68', '90907b', '7a806f')
BLOSSOM = ('fff3d9', 'ffd4c4', 'ffe6aa', 'faba9d')
BEDS = (
    # centre u, d, radii u and d, angle, small plants
    (1.05, 2.36, .57, 1.32, .17, 16),
    (-1.91, 1.95, 1.14, .61, .15, 12),
    (-3.97, 4.32, .64, .99, -.28, 15),
)


def make_path():
    """Cross-sections between stepping stones. Each edge turns with the bend."""
    rows = [(0., d, 0.) for d in np.linspace(-.565, BEND, 7)]
    for a in np.linspace(0, math.pi/2, 9)[1:]:
        rows.append((RADIUS*(math.cos(a)-1), BEND+RADIUS*math.sin(a), a))
    rows.extend([(-2.27, 3.75, 1.49), (-2.58, 3.78, 1.44), (-2.91, 3.84, 1.41)])
    return rows


def skin(ctx, batch, shape, color, lift, *, skirt=True):
    """Split each convex top on the PG01 triangle edges, even across a grade break."""
    ground = ctx.ground
    for index in sorted(ground.tree.query(shape)):
        piece = ground.tree.geometries[index].intersection(shape)
        if piece.area < 1e-7:
            continue
        xy = sh.get_coordinates(sh.orient_polygons(piece, exterior_cw=True))[:-1]
        xyz = [(x, h+lift, z) for (x, z), h in zip(xy, ground(xy))]
        # World scale keeps the stone and soil textures continuous across cuts.
        uv = [(x*.48, -z*.48) for x, z in xy]
        for i in range(1, len(xy)-1):
            batch.face((xyz[0], xyz[i], xyz[i+1]), color, (uv[0], uv[i], uv[i+1]))
    if skirt:
        ring = sh.get_coordinates(sh.orient_polygons(shape, exterior_cw=True))[:-1]
        upper = [(x, h+lift, z) for (x, z), h in zip(ring, ground(ring))]
        for i, b in enumerate(upper):
            a = upper[i-1]
            # A narrow buried skirt keeps the sides closed at foot height.
            batch.face((a, (a[0], a[1]-.05, a[2]), (b[0], b[1]-.05, b[2]), b),
                       tint(color, .71))


def flags(ctx, face, xz, rng):
    rows = make_path()
    stones = []
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        w = rng.uniform(.36, .418) if i < 15 else (.465 if i == 15 else .52)
        # Chipped corners and slightly staggered joints. The mitred ends on
        # the bend share a radial boundary but keep a thin grass joint.
        def edge(row, along, side):
            u, d, angle = row
            c, s = math.cos(angle), math.sin(angle)
            return xz(u + side*c - along*s, d + side*s + along*c)
        ring = [edge(row, sign*depth, cross) for row, sign in ((a, 1), (b, -1))
                for depth, cross in ((.018, -w+.03), (.043, -w), (.029, w), (.014, w-.055))]
        shape = sh.MultiPoint(ring).convex_hull
        # The more weathered flags darken under the tree. No new tread or curb.
        skin(ctx, face.lime, shape, tint(rng.choice(STONE), 1-i*.008), .007)
        stones.append(shape)
    # Three fitted end stones flare to the edge of the bed. Keep the walk
    # target on the last full flag, clear of flowers even with stopping drift.
    for j in range(3):
        tip = []
        for k, trim in ((j, .013), (j+1, -.013)):
            tip.append(edge(rows[-1], .015, -.51 + .34*k + trim))
            t = math.radians((k-2)*20) + trim
            tip.append(xz(*bed_point(BEDS[-1], t, 1.056)))
        shape = sh.MultiPoint(tip).convex_hull
        skin(ctx, face.lime, shape, tint(STONE[j], .84), .007)
        stones.append(shape)
    return stones


def saucer(ctx, batch, xz):
    """A shallow terracotta water dish embedded at the end of the border."""
    x, z = xz(*BOWL)
    # Set the rim level. One edge is banked into the soil on this crossfall.
    unit = [(math.cos(i*math.pi/8), math.sin(i*math.pi/8)) for i in range(16)]
    surface = ctx.ground([(x+.20*c, z+.20*s) for c, s in unit])
    # On a steep bank the rim stays at most 0.07 m over the low side and the
    # uphill edge is banked into the soil instead.
    top = min(float(max(surface)) + .025, float(min(surface)) + .07)
    def ring(r, drop):
        return [(x+r*c, top-drop, z+r*s) for c, s in unit]
    last = ring(.132, top-min(surface)+.04)
    for radius, drop, color in ((.194, .019, '974e34'), (.19, 0, 'b86641'),
                                (.168, 0, 'e89b65'), (.15, .019, 'a75033')):
        row = ring(radius, drop)
        for i in range(len(row)):
            batch.face((last[i-1], row[i-1], row[i], last[i]), color)
        last = row
    for i in range(len(last)):
        batch.face(((x, top-.019, z), last[i], last[i-1]), '526e6d',
                   corners=('637a75', '465a5c', '465a5c'))
    # A pair of fallen leaves against the glazed rim.
    for dx, dz in ((.038, .064), (.075, -.08)):
        y = top-.017
        batch.face(((x+dx-.036, y, z+dz-.018), (x+dx-.005, y, z+dz+.02),
                    (x+dx+.033, y, z+dz+.027), (x+dx+.012, y, z+dz-.007)), 'a48640')


def bed_point(bed, t, r):
    u, d, a, b, angle, _ = bed
    c, s = math.cos(angle), math.sin(angle)
    du, dd = r*a*math.cos(t), r*b*math.sin(t)
    return u+c*du-s*dd, d+s*du+c*dd


def border(ctx, face, gate, xz, plants, bed, rng):
    u, d, _, _, _, count = bed
    def local(t, r):
        return bed_point(bed, t, r)
    shape = sh.Polygon([xz(*local(i*math.pi/9, 1.)) for i in range(18)])
    skin(ctx, face.lime, shape, '5d5443', .005, skirt=False)
    # Pieces of old roof tile laid flat along the front of the soil.
    for i in range(18):
        t = i*math.pi/9
        if math.cos(t)*u + math.sin(t)*(d-2.8) > .25:
            continue
        tile = sh.MultiPoint([xz(*local(t+v, r)) for v in (.017, .329) for r in (.89, 1.02)]).convex_hull
        skin(ctx, face.lime, tile, tint('9d6951', rng.uniform(.82, 1.12)), .016)

    # Root the plants 4 cm into the soil so leaf tips stay low over the
    # falling side of the lidar bank.
    class Sunk:
        def __call__(self, points):
            return ctx.ground(points) - .04

        def at(self, x, z):
            return ctx.ground.at(x, z) - .04
    sunk = Sunk()

    # Irregular rosettes with a few warm flowers. The sprays use the same
    # breeze and clip texture as the existing hedges, with a lower profile.
    for i in range(count):
        du, dd = local(i*2.4, .74*math.sqrt((i+.35)/count))
        if math.dist((du, dd), BOWL) < .39:
            continue
        room = sh.Point(xz(du, dd)).distance(shape.boundary) - .018
        K.clump(plants, sunk, face, gate+du, -dd, min(room, .32), rng, K.LEAVES, BLOSSOM)
    # Larger foliage toward the back of each bed, well below the eye line.
    for a in (1.4, 2.6, 3.65):
        du, dd = local(a, .49)
        if math.dist((du, dd), BOWL) > .43:
            K.shrub(plants, sunk, face, gate+du, -dd, .41, .32, rng, K.LEAVES)
    return shape


def fit(ctx, face, gate, plants):
    def xz(u, d):
        return face.xz(gate+u, -d)
    rng = random.Random('Konvarce herb bed')
    stones = flags(ctx, face, xz, rng)
    border_start = len(face.lime.points)
    plant_start = len(plants.positions)
    beds = [border(ctx, face, gate, xz, plants, bed, rng) for bed in BEDS]
    dish_start = len(face.lime.points)
    saucer(ctx, face.lime, xz)
    route = [xz(u, d) for u, d, _ in make_path()]
    return dict(stones=stones, beds=beds, route=route, border_start=border_start,
                plant_start=plant_start, dish_start=dish_start)
