"""Tasks 71-73: audit the Na Konvářce rows of heights.csv and pick houses whose measured roof
differs by several metres from the height the house generator builds today.

    python3 -I unity/Tools/HillHeights/picks.py            # rewrite picks.csv
    python3 -I unity/Tools/HillHeights/picks.py --check    # exit 1 if picks.csv is stale
    python3 -I unity/Tools/HillHeights/picks.py --fetch    # network: refresh osm-ways.json

The default and --check modes are offline. They read heights.csv, the survey tables, the
building outlines, the generator in Smichov/buildings.py (imported, never run as a bake), the
baked route and ground in Resources/Smichov, and the OSM snapshot osm-ways.json. Nothing
outside this folder is written. No height enters the game from here. See PICKS.md.
"""
import argparse
import csv
import hashlib
import importlib.util
import io
import json
import math
import sys
import urllib.request
from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
SMICHOV = TOOLS / 'Smichov'
SURVEY = TOOLS / 'Survey'
HEIGHTS = HERE / 'heights.csv'
OSM = HERE / 'osm-ways.json'
PICKS = HERE / 'picks.csv'
API = 'https://api.openstreetmap.org/api/0.6/way/{}/full.json'
WAY_BASE = 1 << 45

ZONE = 'A'               # Na Konvářce, route 2,068 to 2,427 m (docs/CLAUDE-TONIGHT.md)
SEVERAL_M = 3.0          # smallest |measured - generated| that counts as several metres
GROUND_M = 2.0           # largest accepted mismatch between scene and lidar ground, see ground_mismatch()
OUTLINE_IOU = 0.80       # current OSM way against the game outline, as loose_outline in heights.csv
TOUCH_M = 0.05           # outlines closer than this share a wall
MOST = 5
RESIDENTIAL = {'house', 'residential', 'detached', 'semidetached_house', 'apartments', 'terrace'}
SEAT_HALF_VFOV = 34.0    # Survey/Views: 68 degree vertical seat field of view
TAGS = ('building', 'building:levels', 'building:flats', 'roof:shape', 'roof:levels')

COLUMNS = (
    'target_id', 's_m', 'side', 'gap_m', 'decision', 'reasons',
    'osm_building', 'osm_levels', 'osm_flats', 'osm_roof', 'osm_version', 'osm_timestamp', 'osm_outline_iou',
    'status', 'confidence', 'model_month', 'iou', 'top_m', 'eave_m', 'tile_m',
    'generated_m', 'generated_eave_m', 'generated_style', 'generated_stories', 'diff_m',
    'ground_offset_m', 'ground_mismatch_m',
    'whatif_style', 'whatif_stories', 'whatif_eave_m', 'doors_kept', 'raised_pad',
    'steps_m', 'path_m', 'eye_station_m', 'eye_x', 'eye_y', 'eye_z', 'yaw_deg', 'relative_yaw_deg',
    'look_reachable', 'wall_m', 'centre_m', 'base_above_eye_m', 'top_angle_generated_deg', 'top_angle_measured_deg',
)


def fail(reason):
    raise ValueError(reason)


def header_hash(text):
    """SHA-256 of a CSV from its column header onward. Comment lines above it do not count."""
    lines = text.splitlines(keepends=True)
    start = next((i for i, line in enumerate(lines) if not line.startswith('#')), None)
    if start is None:
        fail('No column header')
    return hashlib.sha256(''.join(lines[start:]).encode('utf-8')).hexdigest()


def read_rows(path):
    with path.open(encoding='utf-8', newline='') as source:
        return list(csv.DictReader(source))


def heights_table(text):
    rows = list(csv.DictReader(io.StringIO(''.join(l for l in text.splitlines(True) if not l.startswith('#')))))
    if len(rows) != 104 or len({r['target_id'] for r in rows}) != 104:
        fail('heights.csv must keep its 104 distinct rows')
    return {r['target_id']: r for r in rows}


def number(text):
    return float(text) if text not in ('', None) else None


def fmt(value, digits=1):
    if value is None or value == '':
        return ''
    if isinstance(value, bool):
        return 'yes' if value else 'no'
    if isinstance(value, (int, str)):
        return str(value)
    text = f'{value:.{digits}f}'
    return text[1:] if text.startswith('-') and float(text) == 0 else text


# ---- OSM snapshot -----------------------------------------------------------

def fetch(ids):
    """Read the current version, tags and node positions of each way. No user or changeset data is kept."""
    ways = {}
    for key in ids:
        way_id = int(key) - WAY_BASE
        request = urllib.request.Request(API.format(way_id), headers={'User-Agent': 'hillheights-picks/1'})
        with urllib.request.urlopen(request, timeout=60) as response:
            elements = json.load(response)['elements']
        nodes = {e['id']: (e['lon'], e['lat']) for e in elements if e['type'] == 'node'}
        way = next(e for e in elements if e['type'] == 'way' and e['id'] == way_id)
        ways[key] = {
            'way_id': way_id, 'version': way['version'], 'timestamp': way['timestamp'],
            'tags': {k: way.get('tags', {})[k] for k in TAGS if k in way.get('tags', {})},
            'nodes': [list(nodes[n]) for n in way['nodes']],
        }
    return ways


def osm_outline(nodes):
    sys.path.insert(0, str(SMICHOV / 'data'))
    try:
        from projection import xz
    finally:
        sys.path.pop(0)
    from shapely import Polygon
    return Polygon([xz(lon, lat) for lon, lat in nodes])


# ---- scene and generator ------------------------------------------------------

@contextmanager
def generator_path():
    sys.path.insert(0, str(SMICHOV))
    try:
        yield
    finally:
        sys.path.remove(str(SMICHOV))


def load_views():
    spec = importlib.util.spec_from_file_location('survey_views', SURVEY / 'Views' / 'views.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ground_mismatch(scene, lidar, reference):
    """Largest difference between scene and lidar ground at the low point, median and high point.

    scene and lidar are (low, median, high) in their own datums. reference is the typical
    lidar-minus-scene offset on this street. Lows and highs are compared after the same shift.
    """
    return max(abs((l - s) - reference) for s, l in zip(scene, lidar))


def decide(row, ground_limit=GROUND_M, several=SEVERAL_M):
    """Reasons that keep a row out of the picks. An empty list means it is eligible.

    Held rows, garages and non-residential ways stop at that reason: they have no
    measurement to weigh, or the brief excludes them outright.
    """
    reasons = []
    if row['status'] != 'lead':
        reasons.append('held')
    if row['garage']:
        reasons.append('garage')
    if row['osm_building'] not in RESIDENTIAL:
        reasons.append('not_residential')
    if reasons:
        return reasons
    if row['shared'] or row['touches']:
        reasons.append('shared_block')
    if row['confidence'] != 'high' or row['osm_iou'] is None or not OUTLINE_IOU <= row['osm_iou'] <= 1.0:
        reasons.append('disputed_footprint')
    if row['mismatch'] is None or row['mismatch'] > ground_limit:
        reasons.append('ground_mismatch')
    if row['diff'] is None or abs(row['diff']) < several:
        reasons.append('small_difference')
    return reasons


def audit(repo_tools=TOOLS, osm=None):
    import numpy as np
    from shapely import Polygon, STRtree, LineString, get_parts, segmentize

    with generator_path():
        import buildings as gen
        from geometry import elevation
    views = load_views()

    text = HEIGHTS.read_text(encoding='utf-8')
    table = heights_table(text)
    targets = [r for r in read_rows(SURVEY / 'targets.csv') if r['zone'] == ZONE]
    targets.sort(key=lambda r: float(r['s_m']))
    garages = {r['id'] for r in read_rows(SURVEY / 'garages.csv')}
    evidence = {r['target_id']: r for r in read_rows(SURVEY / 'Evidence' / 'building-evidence.csv')}
    osm = json.loads(OSM.read_text(encoding='utf-8')) if osm is None else osm
    ways = osm['ways']

    city = gen.City()
    index = {record['id']: i for i, (record, _) in enumerate(city.parcels)}
    shapes = {record['id']: shape for record, shape in city.parcels}
    keys = list(shapes)
    tree = STRtree([shapes[k] for k in keys])

    def scene_ground(shape):
        points = np.array([p for ring in get_parts(segmentize(shape.boundary, 2.5)) for p in ring.coords])
        values = elevation(*points.T)
        return float(values.min()), float(np.median(values)), float(values.max())

    def house(key, height=None):
        record, shape = city.parcels[index[key]]
        original, imported = gen.style_for, gen.model_heights
        if height is not None:
            gen.style_for = lambda k: {**original(k), 'height_m': height}
        # The audit compares the tile-height house, without the import in Smichov/data/model-heights.csv.
        gen.model_heights = lambda: {}
        try:
            built = gen.Building(record, shape, city.parts[index[key]], city, defaultdict(gen.Batch))
            doors = [(i, round(bay.center, 3), bay.entry, round(float(bay.ground), 3))
                     for i, (face, grade, direction) in enumerate(built.descriptors())
                     for bay in built.bays(face, grade, direction, built.base, built.eaves) if bay.entry]
        finally:
            gen.style_for, gen.model_heights = original, imported
        return built, doors

    # The street's own datum: median lidar-minus-scene offset over the leads on this street.
    rows, offsets = [], []
    for target in targets:
        key = target['id']
        h = table[key]
        lidar = None
        if h['status'] == 'lead':
            level = float(h['ground_bpv_m'])
            lidar = (level + float(h['ground_low_m']), level, level + float(h['ground_high_m']))
            scene = scene_ground(shapes[key])
            offsets.append(lidar[1] - scene[1])
        rows.append((target, h, lidar))
    reference = float(np.median(offsets))

    route_line = city.route
    road = json.loads((SMICHOV / 'data' / 'roads.json').read_text(encoding='utf-8'))['features']
    steps = [LineString(f['xz']) for f in road if f['kind'] == 'path' and f['detail'] == 'steps']
    paths = [LineString(f['xz']) for f in road if f['kind'] == 'path' and f['detail'] != 'steps']
    outlines = json.loads(views.BUILDINGS.read_text(encoding='utf-8'))
    trees = [(f['x'], f['z']) for f in json.loads(views.FURNITURE.read_text(encoding='utf-8')) if f['kind'] == 'tree']
    sight = views.Scene(outlines, trees)
    drive = views.Route(views.read_csv(views.ROUTE), views.RoadSurface(views.GROUND).height)

    out = []
    for target, h, lidar in rows:
        key = target['id']
        shape = shapes[key]
        way = ways.get(key)
        ev = evidence[key]
        tags = way['tags'] if way else {}
        osm_iou = None
        if way and ev['status'] == 'alive' and str(way['way_id']) == ev['way_id']:
            current = osm_outline(way['nodes'])
            osm_iou = current.intersection(shape).area / current.union(shape).area
        built, doors = house(key)
        top, tile = number(h['top_m']), number(target['tile_height_m'])
        touches = any(keys[i] != key and shape.distance(shapes[keys[i]]) < TOUCH_M
                      for i in tree.query(shape.buffer(1)))
        mismatch = (ground_mismatch(scene_ground(shape), lidar, reference) if lidar else None)
        info = {
            'status': h['status'], 'confidence': h['confidence'],
            'garage': key in garages or ev['building'] in ('garage', 'garages') or built.garage,
            'osm_building': tags.get('building', ev['building'] if not way else ''),
            'shared': 'shared_model_building' in h['flags'] or (h['shared'] not in ('', '1')),
            'touches': touches, 'osm_iou': osm_iou, 'mismatch': mismatch,
            'diff': None if top is None else top - built.height,
        }
        reasons = decide(info)
        if h['status'] != 'lead':
            reasons[0] = 'held:' + h['flags'].replace('|', '+')
        line = {
            'target_id': key, 's_m': target['s_m'], 'side': target['side'], 'gap_m': target['gap_m'],
            'reasons': '|'.join(reasons),
            'osm_building': tags.get('building', ''), 'osm_levels': tags.get('building:levels', ''),
            'osm_flats': tags.get('building:flats', ''), 'osm_roof': tags.get('roof:shape', ''),
            'osm_version': way['version'] if way else '', 'osm_timestamp': way['timestamp'] if way else '',
            'osm_outline_iou': fmt(osm_iou, 2), 'status': h['status'], 'confidence': h['confidence'],
            'model_month': h['model_month'], 'iou': h['iou'], 'top_m': h['top_m'], 'eave_m': h['eave_m'],
            'tile_m': target['tile_height_m'], 'generated_m': fmt(built.height),
            'generated_eave_m': fmt(built.eaves - built.base), 'generated_style': built.style,
            'generated_stories': built.stories, 'diff_m': fmt(info['diff']),
            'ground_offset_m': fmt(None if lidar is None else (lidar[1] - scene_ground(shape)[1]) - reference),
            'ground_mismatch_m': fmt(mismatch),
        }
        if top is not None and not info['garage']:
            what, moved = house(key, top)
            line.update(whatif_style=what.style, whatif_stories=what.stories,
                        whatif_eave_m=fmt(what.eaves - what.base), doors_kept=fmt(moved == doors),
                        raised_pad=fmt(abs(built.base - scene_ground(shape)[1]) > 1e-6),
                        steps_m=fmt(min(shape.distance(s) for s in steps)),
                        path_m=fmt(min(shape.distance(p) for p in paths)))
        out.append((line, reasons, info, built))

    picks = sorted((item for item in out if not item[1]), key=lambda item: -abs(item[2]['diff']))[:MOST]
    chosen = {item[0]['target_id'] for item in picks}
    for line, reasons, info, built in out:
        key = line['target_id']
        if key in chosen:
            line['decision'] = 'pick'
            view = views.best_view(sight, drive, key, float(line['s_m']))
            if view:
                ex, ey, ez = view['eye']
                wall = view['distance']
                # The highest roof point is not located. Aim at the outline centroid.
                centre = math.dist((ex, ez), shapes[key].centroid.coords[0])
                line.update(eye_station_m=fmt(view['station']), eye_x=fmt(ex, 2), eye_y=fmt(ey, 2),
                            eye_z=fmt(ez, 2), yaw_deg=fmt(view['yaw']), relative_yaw_deg=fmt(view['relative']),
                            look_reachable=fmt(view['reachable']), wall_m=fmt(wall),
                            base_above_eye_m=fmt(built.base - ey),
                            centre_m=fmt(centre),
                            top_angle_generated_deg=fmt(math.degrees(math.atan2(built.base + built.height - ey, centre))),
                            top_angle_measured_deg=fmt(math.degrees(math.atan2(built.base + float(line['top_m']) - ey, centre))))
        else:
            line['decision'] = 'skip' if reasons else 'spare'
    summary = {
        'heights_sha256': header_hash(text), 'osm_snapshot': osm['read'], 'reference_offset_m': reference,
        'leads': len(offsets),
    }
    return [line for line, *_ in out], summary


def render(lines, summary):
    buffer = io.StringIO()
    buffer.write('# Tasks 71-73 audit of heights.csv on Na Konvářce. Not production heights: nothing here enters '
                 'Survey/facades.json or the bake. See PICKS.md.\n')
    buffer.write(f'# heights.csv SHA-256 from its column header onward: {summary["heights_sha256"]}\n')
    buffer.write(f'# OSM ways read {summary["osm_snapshot"]} (osm-ways.json). Scene ground offset reference: '
                 f'{summary["reference_offset_m"]:.2f} m, median lidar-minus-scene over {summary["leads"]} leads.\n')
    buffer.write('# Measured: top_m, eave_m, iou, model_month (IPR Praha Budovy 3D over ČÚZK DMR 5G, 2026, CC BY 4.0). '
                 'IPR Prague data source. Datový podklad © IPR Praha. '
                 'OSM columns © OpenStreetMap contributors, ODbL 1.0. Everything else is computed from the '
                 'repository scene and generator.\n')
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS, lineterminator='\n')
    writer.writeheader()
    for line in lines:
        writer.writerow({c: line.get(c, '') for c in COLUMNS})
    return buffer.getvalue()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--check', action='store_true', help='Fail if picks.csv is stale')
    group.add_argument('--fetch', action='store_true', help='Network: refresh osm-ways.json from the OSM API')
    args = parser.parse_args(argv)
    if args.fetch:
        from datetime import datetime, timezone
        ids = [r['id'] for r in read_rows(SURVEY / 'targets.csv') if r['zone'] == ZONE]
        alive = {r['target_id'] for r in read_rows(SURVEY / 'Evidence' / 'building-evidence.csv')
                 if r['status'] == 'alive'}
        snapshot = {
            'source': 'OpenStreetMap API 0.6, /way/ID/full.json. Tags kept: ' + ', '.join(TAGS),
            'license': '© OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright',
            'read': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%MZ'),
            'ways': fetch([k for k in ids if k in alive]),
        }
        OSM.write_text(json.dumps(snapshot, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
        print(f'wrote {len(snapshot["ways"])} ways to {OSM.name}')
        return 0
    lines, summary = audit()
    text = render(lines, summary)
    picks = [l['target_id'] for l in lines if l['decision'] == 'pick']
    if args.check:
        if not PICKS.exists() or PICKS.read_text(encoding='utf-8') != text:
            print('picks.csv is stale; rerun picks.py')
            return 1
        print(f'picks.csv is current: {len(lines)} rows, picks {", ".join(picks) or "none"}')
        return 0
    PICKS.write_text(text, encoding='utf-8', newline='')
    print(f'wrote {len(lines)} rows, picks {", ".join(picks) or "none"}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
