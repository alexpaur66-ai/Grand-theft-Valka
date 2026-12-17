"""Street-level collision for the two recessed Zlatý Anděl frontages."""
import json

import numpy as np


def arcade_outline(architecture, points, boxes, ceilings):
    """Replace only the colonnade and bakery runs in the original site ring."""
    ring = json.loads((architecture/'andel.json').read_text(encoding='utf-8'))
    plan = json.loads((architecture/'andel-bays.json').read_text(encoding='utf-8'))
    p = np.array(ring['levels'][0]['rings'][0])
    delta = np.roll(p, -1, axis=0) - p
    tangent = delta / np.linalg.norm(delta, axis=1)[:, None]
    normal = tangent[:, ::-1] * [1, -1]
    canopy = plan['bakeryTrim']['canopy']
    # The renderer joins offset walls on the angle bisector, even where
    # a shallow room meets a deeper one at the corner of the bakery.
    previous = np.roll(normal, 1, axis=0)
    mitre = (previous+normal) / np.maximum(.54, 1 + (previous*normal).sum(axis=1))[:, None]

    # The raw footprint omits vertex 30, which comes from a building part.
    # Fail on a new footprint until the changed edge numbering is checked.
    for run in ([25, 26, 27, 28, 29, 31, 32, 33], [21, 22]):
        start, end = run[0], run[-1]
        i, = np.flatnonzero((points == p[start]).all(axis=1))
        if not np.array_equal(points[i:i+len(run)], p[run]):
            raise ValueError('Recheck the Anděl arcade against the footprint')
        chain = []
        for k in range(start, end):
            bays = plan['edges'][str(k)]['bays']
            recessed = [b for b in bays if b.get('depth', 0) >= 1]
            if not recessed or recessed != bays[:len(recessed)]:
                raise ValueError(f'Expected a continuous recess on Anděl edge {k}')
            depth, = {b['depth'] for b in recessed}
            chain.append(p[k] - depth*(normal[k] if k == start else mitre[k]))
            # Cover the full width of the projecting belt and its mitres.
            # Clear the bottom of the soffit downlights (4.19 + .17 - .012).
            length = np.linalg.norm(delta[k]) if len(recessed) == len(bays) else recessed[-1]['to']
            yaw = np.degrees(np.arctan2(*tangent[k]))

            def roof(lip, height):
                low = min(0, lip*(mitre[k] @ tangent[k]))
                high = length + max(0, lip*(mitre[k+1] @ tangent[k]))
                centre = p[k] + (low+high)*.5*tangent[k] + (lip-depth)*.5*normal[k]
                ceilings.append([*centre, (depth+lip)*.5, (high-low)*.5, yaw, height])

            roof(.713, 4.348)
            if k == canopy['edge']:
                front = canopy['projection']
                back = canopy['attachment']
                start, end = canopy['from'], canopy['to']
                centre = p[k] + (start+end)*.5*tangent[k] + ((front+back)*.5-depth)*normal[k]
                # Use the lowest fabric edge in world Y before the plaza grade.
                height = canopy['top'] - canopy['drop'] - canopy['valance'] + .17
                ceilings.append([*centre, (front-back)*.5, (end-start)*.5, yaw, height])
            if len(recessed) == len(bays):
                chain.append(p[k+1] - depth*mitre[k+1])
            else:
                lip = p[k] + recessed[-1]['to']*tangent[k]
                chain.extend((lip - depth*normal[k], lip))
        points = np.vstack((points[:i+1], chain, points[i+len(run)-1:]))

    posts = plan['columns']
    centres = []
    for key, offsets in posts['edges'].items():
        k = int(key)
        centres.extend(p[k] + u*tangent[k] - posts['inset']*normal[k] for u in offsets)
    centres.extend(p[k] - posts['inset']*mitre[k] for k in posts['vertices'])
    # Six diametric strips cover exactly the twelve-sided plinth in column().
    radius = posts['radius'] + .03
    w, h = radius*np.sin(np.pi/12), radius*np.cos(np.pi/12)
    for x, z in centres:
        boxes.extend([x, z, w, h, angle] for angle in range(15, 180, 30))
    return points
