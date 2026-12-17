"""Low Stroupežnického sash details, inferred from the block's material palette.

Keep the existing openings and use the garden, blind and curtain artwork
already in FacadeBays. All dimensions are estimates.
"""
from pathlib import Path
import random
import sys

import domovy as D

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from EveningRooms.evening_rooms import room_params  # noqa: E402

FACES = (1, 3, 5)                     # the three long walls on Stroupežnického
INTERIOR_TILES = (16, 17, 18, 19)    # pale painted timber, with the common toplight


def fit(mesh, face, a, b, low, high, first):
    """Chamfered plaster returns, a stone sill and the main sash members."""
    n = (face.n[0], 0, face.n[1])
    outer = [face.at(u, y, D.INFILL) for u, y in ((a, low), (a, high), (b, high), (b, low))]
    inner = [face.at(u, y, D.PANE + .002) for u, y in (
        (a + .051, low + .042), (a + .051, high - .042),
        (b - .051, high - .042), (b - .051, low + .042))]
    for i, tone in enumerate(('adb2b0', '9da3a2', 'bcc0be', 'c2c5c2')):
        j = (i + 1) % 4
        mesh.polygon([outer[i], outer[j], inner[j], inner[i]], tone,
                     [(0, 0), (0, 1), (.035, 1), (.035, 0)], facing=n)

    # A fall across the top and a bevel beneath the nose make the thin
    # artificial-stone sill read against a blue wall even in diffuse light.
    reach = .154 if first else .171
    profile = ((low - .064, D.INFILL - .004), (low - .054, reach),
               (low - .016, reach), (low - .001, D.PANE + .006))
    left, right = a - .062, b + .062
    down, up = (0, -1, 0), (0, 1, 0)
    for p, q, tone, direction in zip(profile, profile[1:],
                                     ('969b99', 'bbc0ba', 'd1d5d2'), (down, n, up)):
        mesh.polygon([face.at(left, *p), face.at(right, *p), face.at(right, *q), face.at(left, *q)],
                     tone, [(left/4, p[0]/4), (right/4, p[0]/4),
                            (right/4, q[0]/4), (left/4, q[0]/4)], facing=direction)
    tangent = (face.t[0], 0, face.t[1])
    for u, sign in ((left, -1), (right, 1)):
        mesh.polygon([face.at(u, *p) for p in profile], 'b0b4af',
                     facing=tuple(sign * component for component in tangent))

    centre = (a + b) * .5
    transom = high - (high - low) * .286
    D.box(mesh, face, a + .047, b - .047, transom - .025, transom + .025,
          D.PANE, .099, 'd4d6d4')
    D.box(mesh, face, centre - .034, centre + .034, low + .037, high - .038,
          D.PANE, .107, 'd7dad6')


def interiors(glazing, sashes):
    """Fit a mix of existing room tiles without changing the occupancy state."""
    fitted = 0
    for opening, tile, face, a, b, low, high, mesh in sashes:
        centre = (a + b) * .5
        rng = random.Random(117_260 + 10000 * face.index + round(centre * 20) * 20 + round(high))
        if rng.random() >= .67:
            continue
        choices = rng.sample(INTERIOR_TILES, len(INTERIOR_TILES))
        states = room_params(opening.tint, [tile, *choices])
        match = (states['level'][1:] == states['level'][0]) & (states['screen'][1:] == states['screen'][0])
        replacement = next((i for i, same in zip(choices, match) if same), None)
        if replacement is None:
            continue
        glazing.uvs[opening.start:opening.end] = D.tile_uv('window', replacement)
        fitted += 1
        if replacement == 16:
            continue
        # The other interior tiles share the toplight and central stile.
        # Retain the two slender lower rails of these east-wing sashes.
        for fraction in (.536, .779):
            y = high - (high - low) * fraction
            D.rect(mesh, face, a + .047, b - .047, y - .012, y + .012, .087, 'cbd0ca')
    return fitted
