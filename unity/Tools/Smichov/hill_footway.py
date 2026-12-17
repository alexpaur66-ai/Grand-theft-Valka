"""Assign hill asphalt to connected, already baked sidewalk triangles."""
from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np
import shapely as sh


HERE = Path(__file__).resolve().parent
BASE = 'Smichov/Mosaic'
FINISH = 'Smichov/Footway'
# The existing .95 m sidewalk ribbon is simplified at 6 cm and rounded
# on a 5 mm grid. The additional margin absorbs those operations.
HALF_WIDTH = 1.026
MAP_TOLERANCE = .32


@dataclass(frozen=True)
class Stretch:
    way: int
    version: int
    feature: int
    probe: tuple[float, float]
    northings: tuple[float, float]


# Each pair of northings ends on existing 6 m tessellation lines. The
# transverse edges avoid accidental triangular patches at the material joins.
STRETCHES = (
    Stretch(141708285, 5, 35184500821330, (-18.50, -1984.00), (-1998, -1974)),
    Stretch(743436349, 4, 35184500821330, (85.40, -1814.20), (-1836, -1800)),
)


def evidence(stretch, source, archive):
    raw = source[stretch.way]
    if (raw['version'] != stretch.version or raw['tags'].get('highway') != 'footway'
            or raw['tags'].get('footway') != 'sidewalk' or raw['tags'].get('surface') != 'asphalt'):
        raise ValueError(f'Footway evidence changed for OSM {stretch.way}')
    probe = sh.Point(stretch.probe)
    osm = sh.LineString(raw['xz'])
    matched, = [line for feature, line in archive if feature == stretch.feature
                and sh.dwithin(line, probe, MAP_TOLERANCE)]
    pieces = sh.get_parts(sh.intersection(matched, osm.buffer(MAP_TOLERANCE)))
    centre, = [piece for piece in pieces if piece.geom_type == 'LineString'
               and sh.dwithin(piece, probe, MAP_TOLERANCE)]
    permitted = centre.buffer(HALF_WIDTH, quad_segs=5).intersection(
        osm.buffer(HALF_WIDTH + MAP_TOLERANCE, quad_segs=5))
    west, _, east, _ = permitted.bounds
    south, north = stretch.northings
    return centre, permitted.intersection(sh.box(west, south, east, north))


def inside_stretch(meshes, stretch, centre, permitted):
    """Collect one complete component from triangles wholly inside the survey ribbon."""
    west, south, east, north = permitted.bounds
    candidates = []
    for i, mesh in enumerate(meshes):
        if mesh.get('texture') != BASE or not mesh['name'].startswith('sidewalk '):
            continue
        pos = mesh['positions']
        if (pos[:, 0].min() > east or pos[:, 0].max() < west or
                pos[:, 2].min() > north or pos[:, 2].max() < south):
            continue
        xyz = pos[np.asarray(mesh['indices']).reshape(-1, 3)]
        near = np.flatnonzero((xyz[:, :, 0].min(1) >= west) & (xyz[:, :, 0].max(1) <= east)
                              & (xyz[:, :, 2].min(1) >= south) & (xyz[:, :, 2].max(1) <= north))
        polys = sh.polygons(xyz[near][:, :, [0, 2]])
        mask = sh.covers(permitted, polys)
        if np.any(mask):
            candidates.append((i, near[mask], polys[mask]))
    if not candidates:
        raise ValueError(f'No existing sidewalk triangles for OSM {stretch.way}')
    union = sh.union_all(np.concatenate([polys for _, _, polys in candidates]))
    stretch_shape, = [part for part in sh.get_parts(union) if part.covers(sh.Point(stretch.probe))]
    if stretch_shape.interiors or centre.intersection(stretch_shape).length < 24:
        raise ValueError(f'Footway OSM {stretch.way} lost its continuous sidewalk strip')
    return {i: faces[sh.covers(stretch_shape, polys)] for i, faces, polys in candidates}, stretch_shape


def split(mesh, faces, name=None):
    """Remap a batch's vertices without changing any triangle attributes or winding."""
    selected = np.asarray(mesh['indices']).reshape(-1, 3)[faces]
    vertices, indices = np.unique(selected.ravel(), return_inverse=True)
    data = {key: mesh[key][vertices] for key in ('positions', 'normals', 'uvs', 'colors')}
    style = {'name': name, 'texture': FINISH} if name else {}
    return dict(mesh, **data, **style, indices=indices)


def assign(meshes):
    """Partition rendering batches. Keep PG01, markings and kerb work independent."""
    raw = json.loads((HERE / 'SouthGardens/osm-extract.json').read_text(encoding='utf-8'))
    source = {way['id']: way for way in raw['ways']}
    roads = json.loads((HERE / 'data/roads.json').read_text(encoding='utf-8'))['features']
    ids = {stretch.feature for stretch in STRETCHES}
    archive = [(f['id'], sh.LineString(f['xz'])) for f in roads if f['id'] in ids
               and f['detail'] == 'sidewalk' and not f['bridge'] and not f['tunnel']]
    selected = {}
    for stretch in STRETCHES:
        centre, permitted = evidence(stretch, source, archive)
        groups, _ = inside_stretch(meshes, stretch, centre, permitted)
        for i, faces in groups.items():
            if len(faces):
                selected.setdefault(i, []).extend(faces)
    for i, mesh in enumerate(meshes):
        if i not in selected:
            yield mesh
            continue
        faces = np.zeros(np.size(mesh['indices']) // 3, dtype=bool)
        faces[selected[i]] = True
        if np.any(~faces):
            yield split(mesh, ~faces)
        name = mesh['name'].replace('sidewalk ', 'hill footway ', 1)
        yield split(mesh, faces, name)
