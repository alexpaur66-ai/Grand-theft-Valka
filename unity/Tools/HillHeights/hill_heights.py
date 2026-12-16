"""Roof heights above lidar ground for the 104 hillside survey targets. Offline, no network.

Read README.md for sources, terms, method and limits. The table this script
writes is adapted from IPR Praha, Budovy 3D (data base © IPR Praha, CC BY 4.0)
and ČÚZK, 2026, ZABAGED® DMR 5G (CC BY 4.0). A row is a lead from two overlapping
maps. It does not verify a house, a façade or a floor count.
"""
import argparse
import csv
import hashlib
import io
import json
import struct
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from pyproj import Transformer, network
from shapely import STRtree, get_coordinates, get_parts, segmentize, union_all
from shapely.affinity import translate
from shapely.geometry import MultiPolygon, Point, Polygon

HERE = Path(__file__).resolve().parent
MODEL_ZIP, MODEL_STEM = 'BD3_Prah_7-3_shp.zip', 'BD3_Prah73'
GROUND_ZIP, GROUND_LAZ = 'PRAH73.zip', 'PRAH73.laz'
# Nominal 2.5 x 2 km sheet Praha 7-3 in EPSG:5514 (east, north). Used as a guard only.
SHEET = (-745000.0, -1048000.0, -742500.0, -1046000.0)
EDGE = 30.0          # every target outline stays this far inside the sheet
REACH = 150.0        # model features and lidar points are read this far around the targets
STEP = 2.5           # ground sample spacing on the outline, as in Smichov/buildings.py
OWN, WIDE = 0.5, 0.2  # a roof piece counts if it is half of its face or a fifth of the outline
COVER = 0.90         # share of the outline that must lie under counted roof pieces
SHIFT, DRIFT = 0.5, 0.5   # horizontal shift per axis and maximum change in roof height, metres
PLANAR = 0.10        # largest accepted distance of a roof vertex from its fitted plane
LOWEST = 2.0         # lowest height that Smichov/survey.py accepts as height_m
BASE = 3.0           # the model base may sit this far from the lowest lidar ground on the outline
LOW_SLOPE = 0.176    # tan 10 degrees. Flatter roof pieces count towards flat_share
COLUMNS = ('target_id', 'status', 'confidence', 'flags', 'top_m', 'eave_m', 'low_m', 'flat_share',
           'ground_bpv_m', 'ground_low_m', 'ground_high_m', 'base_gap_m', 'roof_cover', 'iou', 'spill',
           'buildings', 'shared', 'model_month')
HEIGHTS = COLUMNS[4:12]
MEASURED = COLUMNS[4:15]   # the only columns that --check compares with a tolerance
HOLDS = ('deleted_way', 'no_model_building', 'low_roof_cover', 'bent_roof_face', 'low_shifted_cover',
         'moves_with_outline', 'roof_under_2m', 'base_far_from_ground')
NOTES = ('shared_model_building', 'several_model_buildings', 'loose_outline', 'covers_other_outlines',
         'detail_above_roof', 'mixed_model_months')
HEADER = (
    '# Building heights adapted from IPR Praha • Budovy 3D • data base © IPR Praha • CC BY 4.0. '
    'IPR Prague data source. Datový podklad © IPR Praha. Sheet Prah 7-3, file dated 2023-04-06. '
    'https://opendata.geoportalpraha.cz/maps/7e6316e95cfe4f36ae06bbfb687bf34b',
    '# Ground adapted from ČÚZK, 2026 • ZABAGED® DMR 5G • CC BY 4.0. Sheet PRAH73, S-JTSK / Bpv, '
    'release 19 January 2026. https://atom.cuzk.gov.cz/DMR5G-SJTSK/DMR5G-SJTSK.xml',
    '# Model and terrain inputs under CC BY 4.0, https://creativecommons.org/licenses/by/4.0/ . '
    'Target ids and clipping outlines © OpenStreetMap contributors. Derived database under ODbL 1.0, '
    'https://opendatacommons.org/licenses/odbl/1-0/ .',
    '# Changes made: roof faces clipped to the project outlines, heights in metres above the median '
    'lidar ground on each outline. Leads from overlapping footprints, not verified houses. See README.md.',
    '# Not ready for height_m: audit facade styles, entrances and terrain for each row before use.',
)

network.set_network_enabled(False)
LOCAL = Transformer.from_pipeline(
    '+proj=pipeline +step +proj=cart +ellps=WGS84 '
    '+step +proj=topocentric +ellps=WGS84 +lat_0=50.072006 +lon_0=14.403841 +h_0=0'
)
# EPSG operation 5239, "S-JTSK to WGS 84 (5)", stated accuracy 1 m, then Krovak East North.
# Written out so that every PROJ installation takes the same path. See alignment() for the fit.
CZECH = Transformer.from_pipeline(
    '+proj=pipeline +step +proj=unitconvert +xy_in=deg +xy_out=rad +step +proj=push +v_3 '
    '+step +proj=cart +ellps=WGS84 +step +inv +proj=helmert +x=572.213 +y=85.334 +z=461.94 '
    '+rx=-4.9732 +ry=-1.529 +rz=-5.2484 +s=3.5378 +convention=coordinate_frame '
    '+step +inv +proj=cart +ellps=bessel +step +proj=pop +v_3 +step +proj=krovak +lat_0=49.5 '
    '+lon_0=24.8333333333333 +alpha=30.2881397527778 +k=0.9999 +x_0=0 +y_0=0 +ellps=bessel'
)


def check(value, reason):
    if not value:
        raise ValueError(reason)


# ---- inputs ----------------------------------------------------------------

def manifest(path=None):
    lines = (path or HERE / 'sha256.txt').read_text(encoding='utf-8').splitlines()
    return {name: digest for digest, name in (line.split() for line in lines if line.strip())}


def checked_members(archive, members, expected):
    """Return files from a hash-checked archive. Nothing is extracted to disk."""
    archive = Path(archive)
    check(archive.name in expected, f'No recorded hash for {archive.name}')
    digest = hashlib.sha256()
    with archive.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    check(digest.hexdigest() == expected[archive.name], f'SHA-256 mismatch for {archive.name}')
    found = []
    with zipfile.ZipFile(archive) as bundle:
        for member in members:
            raw = bundle.read(member)
            check(hashlib.sha256(raw).hexdigest() == expected.get(member), f'SHA-256 mismatch for {member}')
            found.append(raw)
    return found


def read_polygonz(shp, dbf, bounds, encoding='utf-8'):
    """Yield (attributes, rings) for each PolygonZ record whose box meets bounds.

    Each ring is an (n, 3) array of x, y, z. Reads the ESRI shapefile layout
    directly, so the archive needs no extraction and no extra library.
    """
    check(len(shp) >= 100 and struct.unpack('>i', shp[:4])[0] == 9994, 'Not a shapefile')
    check(struct.unpack('>i', shp[24:28])[0] * 2 == len(shp), 'Truncated .shp')
    check(struct.unpack('<2i', shp[28:36]) == (1000, 15), 'Expected a PolygonZ shapefile')
    count, head, size = struct.unpack('<IHH', dbf[4:12])
    columns, offset = [], 1
    for at in range(32, head - 1, 32):
        if dbf[at] == 0x0D:
            break
        columns.append((dbf[at:at + 11].split(b'\0')[0].decode('ascii'), offset, dbf[at + 16]))
        offset += dbf[at + 16]
    check(offset == size and len(dbf) >= head + count * size, 'Bad .dbf layout')
    at = 100
    for number in range(1, count + 1):
        check(at + 8 <= len(shp), 'Fewer shapes than attribute rows')
        index, words = struct.unpack('>2i', shp[at:at + 8])
        body = shp[at + 8:at + 8 + words * 2]
        at += 8 + words * 2
        check(index == number and len(body) == words * 2 and len(body) >= 4, 'Bad .shp record')
        kind = struct.unpack('<i', body[:4])[0]
        if kind == 0:
            continue
        check(kind == 15, 'Unexpected shape type')
        low_x, low_y, high_x, high_y = struct.unpack('<4d', body[4:36])
        if high_x < bounds[0] or low_x > bounds[2] or high_y < bounds[1] or low_y > bounds[3]:
            continue
        parts, points = struct.unpack('<2i', body[36:44])
        start = 44 + 4 * parts
        check(parts > 0 and points > 0 and len(body) >= start + 24 * points + 16, 'Short PolygonZ record')
        first = np.frombuffer(body, '<i4', parts, 44)
        xy = np.frombuffer(body, '<f8', 2 * points, start).reshape(-1, 2)
        z = np.frombuffer(body, '<f8', points, start + 16 * points + 16)
        check(np.isfinite(xy).all() and np.isfinite(z).all() and (z > -1e30).all(), 'Missing coordinate')
        row = dbf[head + (number - 1) * size:head + number * size]
        check(row[:1] == b' ', 'Deleted attribute row')
        attributes = {name: row[o:o + n].decode(encoding).strip() for name, o, n in columns}
        xyz = np.column_stack((xy, z))
        ends = [*first[1:], points]
        check(first[0] == 0 and all(a < b for a, b in zip(first, ends)), 'Bad ring index')
        yield attributes, [xyz[a:b] for a, b in zip(first, ends)]
    check(at == len(shp), 'More shapes than attribute rows')


def ring_plan(rings):
    """Plan outline of one feature. Clockwise rings are shells, the others are holes."""
    shells, holes = [], []
    for ring in rings:
        if len(ring) < 4:
            continue
        x, y = ring[:, 0], ring[:, 1]
        signed = float(np.dot(x[:-1], y[1:]) - np.dot(x[1:], y[:-1])) / 2
        shape = Polygon(ring[:, :2])
        if not shape.is_valid:
            shape = shape.buffer(0)
        (shells if signed < 0 else holes).append(shape)
    if not shells:
        shells, holes = holes, []
    plan = union_all(shells) if shells else Polygon()
    return plan.difference(union_all(holes)) if holes else plan


@dataclass(frozen=True)
class Face:
    """One planar roof face: its plan outline and the plane z = a (x - x0) + b (y - y0) + c."""
    plan: Polygon
    origin: tuple
    plane: tuple
    misfit: float

    @property
    def slope(self):
        return float(np.hypot(self.plane[0], self.plane[1]))

    def heights(self, xy):
        xy = np.asarray(xy, dtype=float).reshape(-1, 2)
        return (xy - self.origin) @ np.array(self.plane[:2]) + self.plane[2]


def make_face(rings):
    plan = ring_plan(rings)
    if plan.area < 0.01:
        return None   # vertical or degenerate in plan
    points = np.vstack(rings)
    origin = points[:, :2].mean(axis=0)
    matrix = np.column_stack((points[:, :2] - origin, np.ones(len(points))))
    plane = np.linalg.lstsq(matrix, points[:, 2], rcond=None)[0]
    misfit = float(np.abs(matrix @ plane - points[:, 2]).max())
    return Face(plan, tuple(origin), tuple(float(v) for v in plane), misfit)


@dataclass
class Building:
    slabs: list = field(default_factory=list)
    roofs: list = field(default_factory=list)
    details: list = field(default_factory=list)
    months: set = field(default_factory=set)
    plan: Polygon = None


def model_buildings(features):
    """Group the sheet's features by their building key. The key stays inside this process."""
    groups = defaultdict(Building)
    for attributes, rings in features:
        group = groups[attributes['ID_BUD']]
        group.months.add(attributes['AKTUALIZAC'])
        kind = attributes['TYP']
        if kind == 'Zakladova deska':
            group.slabs.append((ring_plan(rings), np.vstack(rings)))
        elif kind in ('Strecha', 'Detail'):
            face = make_face(rings)
            if face is not None:
                (group.roofs if kind == 'Strecha' else group.details).append(face)
        else:
            check(kind == 'Stena', f'Unknown feature type {kind!r}')
    result = []
    for key in sorted(groups, key=int):
        group = groups[key]
        plans = [plan for plan, _ in group.slabs if plan.area > 0]
        if plans and group.roofs:
            group.plan = union_all(plans)
            result.append(group)
    return result


def to_czech(flat):
    """Game metres (east, north) to EPSG:5514 through WGS 84, at zero local up."""
    p = np.asarray(flat, dtype=float).reshape(-1, 2)
    lon, lat, _ = LOCAL.transform(p[:, 0], p[:, 1], np.zeros(len(p)), direction='INVERSE')
    return np.column_stack(CZECH.transform(lon, lat))


def project_data(repo):
    tools = Path(repo) / 'unity/Tools'
    with (tools / 'Survey/targets.csv').open(encoding='utf-8', newline='') as source:
        targets = list(csv.DictReader(source))
    with (tools / 'Survey/Evidence/building-evidence.csv').open(encoding='utf-8', newline='') as source:
        alive = {row['target_id']: row['status'] == 'alive' for row in csv.DictReader(source)}
    outlines = {}
    for record in json.loads((tools / 'Smichov/data/buildings.json').read_text(encoding='utf-8')):
        shape = Polygon(to_czech(record['outline']), [to_czech(ring) for ring in record['holes']])
        check(record['id'] not in outlines and shape.is_valid and shape.area > 0,
              f'Invalid or duplicate outline {record["id"]}')
        outlines[record['id']] = shape
    ids = [row['id'] for row in targets]
    check(len(ids) == len(set(ids)) == 104, 'Expected exactly 104 distinct targets')
    for row in targets:
        key = row['id']
        check(key in outlines and key in alive, f'Target {key} lacks an outline or an evidence row')
        wall = Point(CZECH.transform(float(row['longitude']), float(row['latitude'])))
        check(outlines[key].boundary.distance(wall) < 0.10, f'Misaligned target wall {key}')
        low_x, low_y, high_x, high_y = outlines[key].bounds
        check(low_x > SHEET[0] + EDGE and low_y > SHEET[1] + EDGE and high_x < SHEET[2] - EDGE
              and high_y < SHEET[3] - EDGE, f'Target {key} is too close to the sheet edge')
    return ids, alive, outlines


def lidar_ground(raw, bounds):
    """Linear TIN over the bare-earth points inside bounds. Outside the TIN it raises."""
    import laspy
    from scipy.interpolate import LinearNDInterpolator
    cloud = laspy.read(io.BytesIO(raw))
    points = np.column_stack((np.asarray(cloud.x), np.asarray(cloud.y), np.asarray(cloud.z)))
    keep = ((points[:, 0] >= bounds[0]) & (points[:, 0] <= bounds[2])
            & (points[:, 1] >= bounds[1]) & (points[:, 1] <= bounds[3]))
    points = points[keep]
    check(len(points) >= 3, 'No lidar points around the targets')
    order = np.lexsort((points[:, 2], points[:, 1], points[:, 0]))
    surface = LinearNDInterpolator(points[order, :2], points[order, 2])

    def ground(xy):
        values = surface(np.asarray(xy, dtype=float).reshape(-1, 2))
        check(np.isfinite(values).all(), 'Ground sample outside the lidar TIN')
        return values
    return ground, len(points)


# ---- measurement -----------------------------------------------------------

def assigned(outline, buildings, tree):
    """Model buildings that mostly lie on the outline, or that mostly cover it."""
    chosen = []
    for index in sorted(tree.query(outline, predicate='intersects')):
        overlap = outline.intersection(buildings[index].plan).area
        if overlap > 0.5 * buildings[index].plan.area or overlap > 0.5 * outline.area:
            chosen.append(int(index))
    return chosen


def polygonal(geometry):
    """The areal part of an intersection. Isolated line and point touches are dropped."""
    parts = [part for part in get_parts(geometry) if not part.is_empty]
    if all(part.geom_type == 'Polygon' for part in parts):
        return geometry if len(parts) != 1 else parts[0]
    found = []
    for part in parts:
        if part.geom_type == 'Polygon':
            found.append(part)
        elif part.geom_type in ('MultiPolygon', 'GeometryCollection'):
            found += list(get_parts(polygonal(part)))
    return found[0] if len(found) == 1 else MultiPolygon(found) if found else Polygon()


def roof_pieces(outline, faces):
    """Clip roof faces to the outline. Drop slivers that belong to a neighbour's roof."""
    pieces = []
    for face in faces:
        piece = polygonal(face.plan.intersection(outline))
        if piece.area > 0 and (piece.area >= OWN * face.plan.area or piece.area >= WIDE * outline.area):
            values = face.heights(get_coordinates(piece))
            pieces.append((piece, face, float(values.min()), float(values.max())))
    return pieces


def alignment(outlines, buildings, tree):
    """Median offset from outline to model footprint centres over clean one-to-one pairs."""
    offsets = []
    for outline in outlines:
        chosen = assigned(outline, buildings, tree)
        if len(chosen) == 1:
            plan = buildings[chosen[0]].plan
            overlap = outline.intersection(plan).area
            if overlap > 0.7 * outline.area and overlap > 0.7 * plan.area:
                offsets.append((plan.centroid.x - outline.centroid.x, plan.centroid.y - outline.centroid.y))
    check(len(offsets) >= 3, 'Too few clean pairs to test the alignment')
    east, north = np.median(np.array(offsets), axis=0)
    check(np.hypot(east, north) < SHIFT, 'Outlines and model footprints are misaligned')
    return float(east), float(north), len(offsets)


def metres(value):
    text = f'{value:.1f}'
    return '0.0' if text == '-0.0' else text


def ground_samples(outline, ground):
    """Lidar ground every STEP metres along the outline, and their median."""
    samples = ground(get_coordinates(segmentize(outline.boundary, STEP)))
    return samples, float(np.median(samples))


def drift(outline, top, level, buildings, tree, ground):
    """Hold flags from shifting the outline by ±SHIFT on one axis or both.

    Each moved outline takes its own model buildings, roof pieces and ground samples.
    The row is held when the roof pieces no longer cover COVER of the area that the
    moved and the original outline share, or when the absolute top or the top above
    the moved outline's median ground changes by more than DRIFT.
    """
    flags = set()
    for dx in (-SHIFT, 0, SHIFT):
        for dy in (-SHIFT, 0, SHIFT):
            if dx == dy == 0:
                continue
            moved = translate(outline, dx, dy)
            faces = [face for index in assigned(moved, buildings, tree) for face in buildings[index].roofs]
            pieces = roof_pieces(moved, faces)
            common = moved.intersection(outline)
            covered = union_all([piece for piece, *_ in pieces]).intersection(common).area if pieces else 0.0
            # A disjoint outline or a line touch offers no common area to test.
            if common.area == 0 or covered < COVER * common.area:
                flags.add('low_shifted_cover')
            if not pieces:
                continue
            high = max(value for *_, value in pieces)
            _, moved_level = ground_samples(moved, ground)
            if abs(high - top) > DRIFT or abs((high - moved_level) - (top - level)) > DRIFT:
                flags.add('moves_with_outline')
    return [flag for flag in HOLDS if flag in flags]


def measure(key, outline, buildings, tree, others, ground, claims):
    """One table row. Blank measurements unless the roof over the outline is known and stable."""
    row = dict(target_id=key, status='hold', confidence='', flags='')
    chosen = assigned(outline, buildings, tree)
    if not chosen:
        row['flags'] = 'no_model_building'
        return row
    footprint = union_all([buildings[i].plan for i in chosen])
    pieces = roof_pieces(outline, [face for i in chosen for face in buildings[i].roofs])
    covered = union_all([p for p, *_ in pieces]) if pieces else Polygon()
    cover = covered.area / outline.area
    iou = outline.intersection(footprint).area / outline.union(footprint).area
    spill = footprint.intersection(union_all(others)).area / footprint.area if others else 0.0
    shared = max(claims[i] for i in chosen)
    row.update(roof_cover=f'{cover:.2f}', iou=f'{iou:.2f}', spill=f'{spill:.2f}',
               buildings=str(len(chosen)), shared=str(shared))
    holds = []
    if cover < COVER:
        holds.append('low_roof_cover')
    if any(face.misfit > PLANAR for _, face, *_ in pieces):
        holds.append('bent_roof_face')
    if holds:
        row['flags'] = '|'.join(holds)
        return row
    top = max(high for *_, high in pieces)
    samples, level = ground_samples(outline, ground)
    holds = drift(outline, top, level, buildings, tree, ground)
    if holds:
        row['flags'] = '|'.join(holds)
        return row
    slab = min(float(points[:, 2].min()) for i in chosen for _, points in buildings[i].slabs)
    gap = slab - float(samples.min())
    if top - level < LOWEST:
        holds.append('roof_under_2m')
    if abs(gap) > BASE:
        holds.append('base_far_from_ground')
    if holds:
        row['flags'] = '|'.join(holds)
        return row
    lows = sorted((low, piece.area) for piece, _, low, _ in pieces)
    half, running = sum(area for _, area in lows) / 2, 0.0
    for eave, area in lows:
        running += area
        if running >= half:
            break
    flat = sum(piece.area for piece, face, *_ in pieces if face.slope < LOW_SLOPE) / sum(a for _, a in lows)
    months = sorted({month for i in chosen for month in buildings[i].months})
    notes = []
    if shared > 1:
        notes.append('shared_model_building')
    if len(chosen) > 1:
        notes.append('several_model_buildings')
    if iou < 0.80:
        notes.append('loose_outline')
    if spill > 0.05:
        notes.append('covers_other_outlines')
    detail = [high for i in chosen for _, _, _, high in roof_pieces(outline, buildings[i].details)]
    if detail and max(detail) > top + 0.3:
        notes.append('detail_above_roof')
    if len(months) > 1:
        notes.append('mixed_model_months')
    row.update(status='lead', confidence='medium' if set(notes) - {'detail_above_roof'} else 'high',
               flags='|'.join(notes), top_m=metres(top - level), eave_m=metres(eave - level),
               low_m=metres(lows[0][0] - level), flat_share=f'{flat:.2f}', ground_bpv_m=metres(level),
               ground_low_m=metres(float(samples.min()) - level),
               ground_high_m=metres(float(samples.max()) - level),
               base_gap_m=metres(gap), model_month='|'.join(months))
    return row


def survey_rows(ids, alive, outlines, buildings, ground, tree=None):
    tree = tree or STRtree([b.plan for b in buildings])
    keys = list(outlines)
    near = STRtree([outlines[k] for k in keys])
    claims = Counter(i for k in keys for i in assigned(outlines[k], buildings, tree))
    rows = []
    for key in ids:
        if not alive[key]:
            rows.append(dict(target_id=key, status='hold', confidence='', flags='deleted_way'))
            continue
        outline = outlines[key]
        reach = outline.buffer(REACH / 2)
        others = [outlines[keys[j]] for j in sorted(near.query(reach, predicate='intersects')) if keys[j] != key]
        rows.append(measure(key, outline, buildings, tree, others, ground, claims))
    return rows


# ---- output ----------------------------------------------------------------

def table_text(rows):
    stream = io.StringIO()
    for line in HEADER:
        stream.write(line + '\n')
    writer = csv.DictWriter(stream, fieldnames=COLUMNS, lineterminator='\n', restval='')
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def read_table(text):
    lines = text.splitlines()
    check(tuple(lines[:len(HEADER)]) == HEADER, 'Check the source credits and method in heights.csv')
    reader = csv.DictReader(lines[len(HEADER):])
    check(tuple(reader.fieldnames or ()) == COLUMNS, 'Unexpected columns in heights.csv')
    rows = list(reader)
    check(all(None not in row and None not in row.values() for row in rows),
          'Wrong number of fields in heights.csv')
    return rows


def differences(expected, actual):
    """Compare two tables. Measured numbers may differ by one unit of their last printed digit.

    Every other cell must match exactly, including the integer counts `buildings` and `shared`.
    """
    problems = []
    check(len(expected) == len(actual), 'Different row count')
    for old, new in zip(expected, actual):
        for column in COLUMNS:
            a, b = old.get(column) or '', new.get(column) or ''
            if a == b:
                continue
            try:
                digits = max(len(v.partition('.')[2]) for v in (a, b))
                close = abs(float(a) - float(b)) <= 10 ** -digits + 1e-9
            except ValueError:
                close = False
            if column in MEASURED and close:
                continue
            problems.append(f'{old["target_id"]} {column}: {a!r} became {b!r}')
    return problems


def summary(rows):
    leads = [row for row in rows if row['status'] == 'lead']
    lines = [f'{len(rows)} targets: {len(leads)} leads '
             f'({sum(r["confidence"] == "high" for r in leads)} high, '
             f'{sum(r["confidence"] == "medium" for r in leads)} medium), {len(rows) - len(leads)} held']
    held = Counter(flag for row in rows if row['status'] == 'hold' for flag in row['flags'].split('|'))
    lines.append('Held for: ' + ', '.join(f'{name} {n}' for name, n in sorted(held.items())))
    if leads:
        for column in ('top_m', 'eave_m', 'base_gap_m'):
            values = np.array([float(row[column]) for row in leads])
            lines.append(f'{column}: median {np.median(values):.1f}, range {values.min():.1f} to {values.max():.1f}')
    return lines


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--repo', type=Path, default=HERE.parents[2], help='Grand-theft-Valka checkout')
    parser.add_argument('--model', type=Path, required=True, help=f'Local copy of {MODEL_ZIP}')
    parser.add_argument('--ground', type=Path, required=True, help=f'Local copy of {GROUND_ZIP}')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--out', type=Path, help='New CSV to write. An existing file is never replaced')
    group.add_argument('--check', action='store_true', help='Compare with heights.csv beside this script')
    args = parser.parse_args(argv)
    try:
        if args.check:
            baseline = read_table((HERE / 'heights.csv').read_text(encoding='utf-8'))
        expected = manifest()
        ids, alive, outlines = project_data(args.repo)
        low_x, low_y, high_x, high_y = union_all([outlines[key] for key in ids]).bounds
        bounds = (low_x - REACH, low_y - REACH, high_x + REACH, high_y + REACH)
        shp, dbf = checked_members(args.model, (MODEL_STEM + '.shp', MODEL_STEM + '.dbf'), expected)
        buildings = model_buildings(read_polygonz(shp, dbf, bounds))
        ground, points = lidar_ground(*checked_members(args.ground, (GROUND_LAZ,), expected), bounds)
        tree = STRtree([b.plan for b in buildings])
        east, north, pairs = alignment(outlines.values(), buildings, tree)
        rows = survey_rows(ids, alive, outlines, buildings, ground, tree)
        if args.check:
            problems = differences(baseline, rows)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        parser.error(str(error))
    print(f'{len(buildings)} model buildings and {points} lidar points around the targets')
    print(f'Model footprints sit {east:+.2f} m east and {north:+.2f} m north of the outlines, median of {pairs} pairs')
    print('\n'.join(summary(rows)))
    if args.check:
        print('\n'.join(problems) if problems else 'heights.csv matches')
        return 1 if problems else 0
    with args.out.open('x', encoding='utf-8', newline='') as output:
        output.write(table_text(rows))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
