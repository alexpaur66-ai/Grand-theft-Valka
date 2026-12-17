"""Shared position and footprint for the recycling containers and sett pad."""
import json
from pathlib import Path

import numpy as np
import shapely as sh

SOURCES = Path(__file__).with_name('sources.json')
BOX = (1.45, 1.15, 1.30)  # along the street, across, height
PITCH = 1.60
COUNT = 4
MARGIN = .35
FACING = np.array([1., 0.])  # east, toward the pavement
ALONG = np.array([-FACING[1], FACING[0]])  # north along Stroupežnického


def node(role):
    matches = [n for n in json.loads(SOURCES.read_text(encoding='utf-8'))['nodes'] if n['role'] == role]
    if len(matches) != 1:
        raise ValueError(f'Expected one {role} node')
    return matches[0]


def centres():
    xz = np.asarray(node('recycling')['xz'], dtype=float)
    offsets = (np.arange(COUNT) - (COUNT - 1) / 2) * PITCH
    return xz + offsets[:, None] * ALONG


def strip():
    x, z = node('recycling')['xz']
    half_length = (COUNT - 1) / 2 * PITCH + BOX[0] / 2 + MARGIN
    # The east side reaches across the verge. Clipping it to grass shares the
    # exact slanted kerb-side pavement edge from the north end to the south.
    return sh.box(x - BOX[1] / 2 - MARGIN, z - half_length, x + 6, z + half_length)


def footprint(grass):
    x, z = node('recycling')['xz']
    pad = grass.intersection(strip())
    if pad.geom_type != 'Polygon' or not pad.covers(sh.Point(x, z)):
        raise ValueError('Recycling pad no longer fits the verge')
    return pad


def cut_grass(triangles, pad, paving, levels, ground_level):
    """Split only triangles that cross the sett pad. Retain other faces in order."""
    lo, hi = np.asarray(pad.bounds).reshape(2, 2)
    near = np.all((triangles.max(axis=1) > lo) & (triangles.min(axis=1) < hi), axis=1)
    if not near.any():
        return triangles
    cells = sh.polygons(triangles[near].astype(float))
    inside = sh.intersection(cells, pad)
    overlaps = sh.area(inside) > 1e-8
    if not overlaps.any():
        return triangles
    near[near] = overlaps
    cells = cells[overlaps]
    outside, outer_source = triangulate(sh.difference(cells, pad))
    inset, inner_source = triangulate(inside[overlaps])
    if abs(sh.area(cells).sum() - area(outside) - area(inset)) > .002:
        raise ValueError('Gap or overlap at the recycling pad')
    # Split the existing planes. Resampling the analytic terrain at the
    # new vertices would move the split grass and introduce small ridges.
    original = triangles[near]
    y = ground_level(original[:, :, 0].astype(float), original[:, :, 1].astype(float)).astype('<f4')
    planes = np.linalg.solve(homogeneous(original), y[..., None])[..., 0]
    for faces, sources in ((outside, outer_source), (inset, inner_source)):
        heights = np.einsum('nvi,ni->nv', homogeneous(faces), planes[sources])
        levels.update(zip(map(tuple, faces.reshape(-1, 2)), heights.ravel()))
    paving.append(inset)
    return np.concatenate([triangles[~near], outside])


def homogeneous(triangles):
    return np.concatenate([triangles, np.ones((*triangles.shape[:2], 1))], axis=2)


def triangulate(parts):
    faces, sources = sh.get_parts(sh.constrained_delaunay_triangles(parts), return_index=True)
    faces = sh.orient_polygons(faces, exterior_cw=True)
    return sh.get_coordinates(faces).reshape(-1, 4, 2)[:, :3].astype('<f4'), sources


def area(triangles):
    a, b = triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    return np.sum(a[:, 1] * b[:, 0] - a[:, 0] * b[:, 1], dtype=float) * .5
