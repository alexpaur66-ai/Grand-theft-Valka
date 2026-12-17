"""Original lobed broadleaf crown for the mid (20-53 m) and far (>53 m) tiers.

The study prototype keeps the production trunk, materials, atlas cells and
per-tree budget of `foliage.Tree`. It replaces only the leaf arrangement of
tier 0 and tier 1 lindens and black locusts:

* the crown is split into a seeded number of separate leaf lobes, each carried
  by its own scaffold limb, so light shows between them;
* the lobes sit at different heights and distances from the stem, so two
  trees with the same size no longer share one outline;
* total leaf card area is scaled to the production tree for the same plant, so
  the overdraw and opacity budget stay the same.

Tier 2 (within 20 m) and spruces, shrubs and grass are unchanged.
"""
from math import pi, tau, sqrt
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import foliage  # noqa: E402
from foliage import UP, add, scale, direction, spray, timber, shade  # noqa: E402


def card_area(mesh, start=0):
    """Sum of leaf triangle areas in square metres (one side)."""
    total = 0.
    idx = mesh.indices
    p = mesh.positions
    for k in range(start, len(idx), 3):
        a, b, c = p[idx[k]], p[idx[k+1]], p[idx[k+2]]
        u, v = add(b, a, -1), add(c, a, -1)
        total += .5 * foliage.length(foliage.cross(u, v))
    return total


class LobedTree(foliage.Tree):
    """foliage.Tree with an original lobed crown for tiers 0 and 1."""

    def __init__(self, plant, wood, leaves, leaf_scale=1.):
        self.leaf_scale = leaf_scale
        super().__init__(plant, wood, leaves)

    def broadleaf(self):
        if self.tier == 2:
            return super().broadleaf()
        r, h, w = self.r, self.height, self.width
        tile = 0 if self.p.species == 'linden' else 2
        trimmed = self.p.zone == 'mapped' or self.p.distance < 10
        fork = max(2.47 if trimmed else 1.33,
                   h*r.uniform(.23, .31) if trimmed else h*r.uniform(.18, .31))
        stem = self.trunk(.76*h, fork)
        k = self.leaf_scale
        if not self.tier:
            self.far_crown(stem, fork, tile, k)
        else:
            self.mid_crown(stem, fork, tile, k)

    def lobes(self, count, fork):
        """Seeded lobe centres: azimuth, height in the crown and reach."""
        r, h, w = self.r, self.height, self.width
        offset = r.uniform(0, tau)
        out = []
        for j in range(count):
            # Irregular angular spacing leaves one or two wide gaps per crown.
            theta = offset + tau*j/count + r.uniform(-.55, .55)
            level = r.uniform(.15, 1.)
            y = fork + .25*(h - fork) + level*.62*(h - fork)
            reach = w*r.uniform(.30, .78)*(1 - .35*level)
            size = w*r.uniform(.55, .95)*(1.1 - .3*level)
            out.append((theta, y, reach, size))
        out.sort(key=lambda lobe: lobe[1])
        return out

    def far_crown(self, stem, fork, tile, k):
        """Two or three separate lobes from four leaf cards (eight triangles)."""
        r = self.r
        count = r.choice((2, 2, 3))
        lobes = self.lobes(count, fork)
        # Four cards: one crossed pair on the largest lobe, single cards on the rest.
        big = max(range(count), key=lambda j: lobes[j][3])
        cards = [2 if j == big else 1 for j in range(count)]
        if sum(cards) < 4:
            cards[min(range(count), key=lambda j: lobes[j][3])] += 4 - sum(cards)
        for (theta, y, reach, size), n in zip(lobes, cards):
            radial = direction(theta)
            centre = add(stem(min(y, .76*self.height - .01)), radial, reach)
            base = add(centre, UP, -.45*size*k)
            rise = add(scale(UP, .95*size*k), radial, .18*size*k)
            twist = theta + pi/2 + r.uniform(-.3, .3)
            for c in range(n):
                spray(self.leaves, 4+tile+r.randrange(2), base, rise, 1.9*size*k,
                      twist + c*pi/n, shade(self.tint, r.uniform(.9, 1.05)), False)

    def mid_crown(self, stem, fork, tile, k):
        """Five lobes on scaffold limbs, 28 leaf cards, production bark budget."""
        r, h, w = self.r, self.height, self.width
        lobes = self.lobes(5, fork)
        quads = 28
        weights = [lobe[3]**2 for lobe in lobes]
        share = [max(3, round(quads*x/sum(weights))) for x in weights]
        while sum(share) > quads:
            share[share.index(max(share))] -= 1
        while sum(share) < quads:
            share[share.index(min(share))] += 1
        arm = self.p.radius*.5
        for (theta, y, reach, size), n in zip(lobes, share):
            radial, side = direction(theta), direction(theta + pi/2)
            origin = stem(min(fork + .55*(y - fork), .7*h))
            centre = add(add(stem(min(y, .76*h - .01)), radial, reach), UP, .0)
            # A gentle upward bow, never sharper than the limb is long.
            span = foliage.length(add(centre, origin, -1))
            elbow = add(add(origin, add(centre, origin, -1), .5), UP, min(.06*h, .2*span))
            timber(self.wood, [origin, elbow, centre], [arm, arm*.62, .014], 4,
                   self.bark, r.random())
            twig_end = add(add(centre, side, r.choice((-1, 1))*.35*size), UP, .15*size)
            timber(self.wood, [centre, twig_end], [arm*.4, .009], 3, self.bark, r.random())
            tint = shade(self.tint, r.uniform(.9, 1.04))
            for j in range(n):
                # Sprays radiate from inside the lobe; most point up and out,
                # a few hang to break the underside.
                a = theta + r.uniform(-1.3, 1.3)
                lift = r.uniform(-.25, .9)
                d = add(scale(direction(a), r.uniform(.35, .8)), UP, lift)
                anchor = add(add(centre, direction(a), r.uniform(0, .25)*size),
                             UP, r.uniform(-.25, .15)*size)
                length = size*k*r.uniform(.55, .85)
                d = scale(foliage.unit(d), length)
                spray(self.leaves, tile+r.randrange(2), anchor, d, length*r.uniform(.9, 1.2),
                      r.uniform(0, pi), shade(tint, r.uniform(.9, 1.05)), False)


def build(plant, prototype):
    """Return (wood, leaves) meshes for one plant, production or prototype.

    The prototype is grown twice: once at unit leaf scale to measure its card
    area, then scaled so its leaf area equals the production tree's.
    """
    wood, leaves = foliage.Mesh(0, 'LeafBark'), foliage.Mesh(0, 'LeafCanopy')
    foliage.Tree(plant, wood, leaves)
    if not prototype or plant.tier == 2 or plant.species not in ('linden', 'acacia'):
        return wood, leaves
    target = card_area(leaves)
    probe_w, probe_l = foliage.Mesh(0, 'LeafBark'), foliage.Mesh(0, 'LeafCanopy')
    LobedTree(plant, probe_w, probe_l, 1.)
    k = sqrt(target/card_area(probe_l))
    wood, leaves = foliage.Mesh(0, 'LeafBark'), foliage.Mesh(0, 'LeafCanopy')
    LobedTree(plant, wood, leaves, k)
    return wood, leaves
