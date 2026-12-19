"""Tasks 89-91: check the roof of hillside pick 35184422304309 on Na Konvářce against the game.

    python3 -I unity/Tools/HillHeights/roof_check.py --check     # offline; exit 1 if roof-check.csv is stale
    python3 -I unity/Tools/HillHeights/roof_check.py             # offline; rewrite roof-check.csv
    python3 -I unity/Tools/HillHeights/roof_check.py --model /path/BD3_Prah_7-3_shp.zip \
        --ground /path/PRAH73.zip --measure                       # rewrite roof-check.json from the archives

--measure reads the two archives named in README.md (SHA-256 checked, no network) and writes
roof-check.json: the model's roof faces over this outline, its ridge, its base slab and the lidar
ground on the outline and under each eye. The default and --check modes are offline. They combine
that file with the house that Smichov/buildings.py builds today (imported, never baked) and the
baked route and pavement in Resources/Smichov, and write roof-check.csv. See ROOF-CHECK.md.
Nothing here changes facades.json, the generator or a bake.
"""
import argparse
import csv
import io
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import picks  # noqa: E402  (shared generator and view helpers, same folder)

TARGET = '35184422304309'
MEASURED = HERE / 'roof-check.json'
TABLE = HERE / 'roof-check.csv'
MODEL_VERTICAL_DATUM = 'Unstated by the source. Comparisons assume Bpv.'
TRIAL_EAVE_M, TRIAL_TOP_M = 10.0, 14.3   # the eave and ridge in the brief, above the game's foundation
EYE_UP_M = 1.085                          # Survey/Views: driver's eye above the pavement
FIT_M = 0.5            # largest accepted height error at the eye, and between asked and built heights
AXIS_DEG = 10.0        # largest accepted difference between model and game ridge axes
RIDGE_BAND_M = 0.05                       # roof vertices this close to the top lie on the ridge
# Stations on the drive line, metres. Uphill: along the eastern leg towards the hairpin, the house
# ahead on the left. Downhill: down the south-eastern leg towards the hairpin, the house ahead.
APPROACHES = {'uphill': (2250.0, 2265.0, 2280.0, 2295.0), 'downhill': (2375.0, 2360.0, 2345.0, 2335.0)}
COLUMNS = ('approach', 'station_m', 'eye_x', 'eye_z', 'heading_deg', 'house_bearing_deg', 'relative_deg',
           'house_centre_in_horizontal_fov', 'road_scene_m', 'road_lidar_bpv_m',
           'distance_to_model_ridge_m', 'distance_to_model_roof_edge_m',
           'model_ridge_above_eye_m', 'game_ridge_above_eye_m', 'trial_ridge_above_eye_m',
           'model_eave_above_eye_m', 'game_eave_above_eye_m', 'trial_eave_above_eye_m',
           'game_ridge_error_m', 'trial_ridge_error_m', 'game_eave_error_m', 'trial_eave_error_m',
           'model_ridge_deg', 'game_ridge_deg', 'trial_ridge_deg')
ONE_DECIMAL = {'station_m', 'heading_deg', 'house_bearing_deg', 'relative_deg',
               'distance_to_model_ridge_m', 'distance_to_model_roof_edge_m',
               'model_ridge_deg', 'game_ridge_deg', 'trial_ridge_deg'}


def fmt(value, digits=2):
    text = f'{value:.{digits}f}'
    return text[1:] if text.startswith('-') and float(text) == 0 else text


def bearing(dx, dz):
    """Compass bearing in the game frame: +X east, +Z north."""
    return math.degrees(math.atan2(dx, dz)) % 360


def signed(angle):
    return (angle + 180) % 360 - 180


def axis(angle):
    """A line's direction folded to 0-180 degrees."""
    return angle % 180


def segment_distance(p, a, b):
    ax, az = b[0] - a[0], b[1] - a[1]
    t = 0.0 if not (ax or az) else max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * az) / (ax * ax + az * az)))
    return math.dist(p, (a[0] + t * ax, a[1] + t * az))


def ring_distance(p, ring):
    return min(segment_distance(p, ring[i], ring[(i + 1) % len(ring)]) for i in range(len(ring)))


# ---- the drive line ----------------------------------------------------------

def eye(route, station, approach):
    """Driver's eye in ground plan at a station. Downhill drives the same line in reverse."""
    views = picks.load_views()
    x, _, z, heading = route.pose(station)
    if approach == 'downhill':
        heading = (heading + 180) % 360
    h = math.radians(heading)
    x -= views.EYE_LEFT_M * math.cos(h) + views.EYE_BACK_M * math.sin(h)
    z += views.EYE_LEFT_M * math.sin(h) - views.EYE_BACK_M * math.cos(h)
    return x, z, heading


def eyes():
    views = picks.load_views()
    route = views.Route(views.read_csv(views.ROUTE), None)
    return [(approach, station, *eye(route, station, approach))
            for approach, stations in APPROACHES.items() for station in stations]


# ---- measurement from the archives -------------------------------------------

def measure(model_zip, ground_zip):
    import numpy as np
    from shapely import Polygon, STRtree, get_coordinates, union_all
    import hill_heights as hh

    record = next(r for r in json.loads((picks.SMICHOV / 'data' / 'buildings.json').read_text(encoding='utf-8'))
                  if str(r['id']) == TARGET)
    outline = Polygon(hh.to_czech(record['outline']))
    expected = hh.manifest()
    shp, dbf = hh.checked_members(model_zip, (hh.MODEL_STEM + '.shp', hh.MODEL_STEM + '.dbf'), expected)
    stations = eyes()
    points = hh.to_czech([(x, z) for _, _, x, z, _ in stations])
    low_x, low_y, high_x, high_y = union_all([outline.buffer(1), *[Polygon.from_bounds(px - 1, py - 1, px + 1, py + 1)
                                                                   for px, py in points]]).bounds
    bounds = (low_x - 40, low_y - 40, high_x + 40, high_y + 40)
    buildings = hh.model_buildings(hh.read_polygonz(shp, dbf, bounds))
    ground, _ = hh.lidar_ground(*hh.checked_members(ground_zip, (hh.GROUND_LAZ,), expected), bounds)
    tree = STRtree([b.plan for b in buildings])
    chosen = hh.assigned(outline, buildings, tree)
    hh.check(len(chosen) == 1, 'Expected one model building on the outline')
    building = buildings[chosen[0]]
    samples, level = hh.ground_samples(outline, ground)

    def to_game(xy):
        xy = np.asarray(xy, dtype=float).reshape(-1, 2)
        lon, lat = hh.CZECH.transform(xy[:, 0], xy[:, 1], direction='INVERSE')
        east, north, _ = hh.LOCAL.transform(lon, lat, np.zeros(len(xy)))
        return np.column_stack((east, north))

    pieces = hh.roof_pieces(outline, building.roofs)
    top = max(high for *_, high in pieces)
    faces, ridge_points = [], []
    for _, plane_face, low, high in pieces:
        plan = get_coordinates(plane_face.plan)
        heights = plane_face.heights(plan)
        game = to_game(plan)
        # Refit the plane in the game frame, so that slope and aspect are true-north based.
        matrix = np.column_stack((game - game.mean(axis=0), np.ones(len(game))))
        gx, gz, _ = np.linalg.lstsq(matrix, heights, rcond=None)[0]
        slope = math.degrees(math.atan(math.hypot(gx, gz)))
        faces.append({'area_m2': round(float(plane_face.plan.area), 1), 'slope_deg': round(slope, 1),
                      'aspect_deg': round(bearing(-gx, -gz), 1) if slope > 1 else None,
                      'model_low_m': round(low, 2), 'model_high_m': round(high, 2),
                      'centre': [round(float(v), 2) for v in game.mean(axis=0)]})
        ridge_points += [tuple(p) for p, z in zip(game, heights) if z >= top - RIDGE_BAND_M]
    pair = max(((a, b) for a in ridge_points for b in ridge_points), key=lambda ab: math.dist(*ab))
    roof_plan = to_game(get_coordinates(union_all([f.plan for f in building.roofs]).exterior))
    slab = min(float(p[:, 2].min()) for _, p in building.slabs)
    eye_ground = ground(np.asarray(points))
    lows = sorted((f['model_low_m'], f['area_m2']) for f in faces)
    half, running = sum(a for _, a in lows) / 2, 0.0
    for eave, area in lows:
        running += area
        if running >= half:
            break
    return {
        'target_id': TARGET,
        'source': 'IPR Praha Budovy 3D sheet Prah 7-3 (model month ' + '|'.join(sorted(building.months)) + ') and '
                  'ČÚZK DMR 5G PRAH73 (2026). Both CC BY 4.0. IPR Prague data source. Datový podklad © IPR Praha. '
                  'Heights are in metres as stored. Plan positions are game metres (+X east, +Z north).',
        'model_vertical_datum': MODEL_VERTICAL_DATUM,
        'ground_bpv_m': round(level, 2), 'ground_low_bpv_m': round(float(samples.min()), 2),
        'ground_high_bpv_m': round(float(samples.max()), 2), 'model_slab_low_m': round(slab, 2),
        'model_top_m': round(top, 2), 'model_eave_m': round(eave, 2),
        'ridge': [[round(v, 2) for v in p] for p in pair],
        'roof_plan': [[round(float(x), 2), round(float(z), 2)] for x, z in roof_plan[:-1]],
        'faces': sorted(faces, key=lambda f: -f['area_m2']),
        'eye_ground_bpv_m': {f'{a}:{s:g}': round(float(g), 2) for (a, s, *_), g in zip(stations, eye_ground)},
    }


# ---- comparison with the game --------------------------------------------------

def game_house(height=None):
    """The generator's house without baking: today's, or with height_m set as facades.json would."""
    from collections import defaultdict
    with picks.generator_path():
        import buildings as gen
    city = gen.City()
    index = {record['id']: i for i, (record, _) in enumerate(city.parcels)}
    record, shape = city.parcels[index[TARGET]]
    original, imported = gen.style_for, gen.model_heights
    if height is not None:
        gen.style_for = lambda key: {**original(key), 'height_m': height}
    # The comparison uses the tile-height house, without the import in Smichov/data/model-heights.csv.
    gen.model_heights = lambda: {}
    try:
        built = gen.Building(record, shape, city.parts[index[TARGET]], city, defaultdict(gen.Batch))
    finally:
        gen.style_for, gen.model_heights = original, imported
    a, b, _, world = gen.roof_frame(shape)
    hip = min(b * .82, a * .72)
    ridge = (world(-(a - hip), 0), world(a - hip, 0))
    return built, shape, ridge, (b, hip)


def compare(measured):
    views = picks.load_views()
    road = views.RoadSurface(views.GROUND)
    built, shape, game_ridge, (half_short, hip) = game_house()
    level = measured['ground_bpv_m']
    model_top, model_eave = measured['model_top_m'], measured['model_eave_m']
    ridge = measured['ridge']
    model_roof_edge = [tuple(p) for p in measured['roof_plan']]
    cx, cz = shape.centroid.coords[0]
    rows = []
    for approach, station, x, z, heading in eyes():
        scene_road = road.height(x, z)
        lidar_road = measured['eye_ground_bpv_m'][f'{approach}:{station:g}']
        eye_scene, eye_lidar = scene_road + EYE_UP_M, lidar_road + EYE_UP_M
        d_ridge = segment_distance((x, z), *ridge)
        d_game_ridge = segment_distance((x, z), *game_ridge)
        house_bearing = bearing(cx - x, cz - z)
        relative = signed(house_bearing - heading)
        # Compare the source model heights on the assumption that they are in Bpv.
        model = {'ridge': model_top - eye_lidar, 'eave': model_eave - eye_lidar}
        game = {'ridge': built.top - eye_scene, 'eave': built.eaves - eye_scene}
        trial = {'ridge': built.base + TRIAL_TOP_M - eye_scene, 'eave': built.base + TRIAL_EAVE_M - eye_scene}
        rows.append({
            'approach': approach, 'station_m': station, 'eye_x': x, 'eye_z': z,
            'heading_deg': heading, 'house_bearing_deg': house_bearing, 'relative_deg': relative,
            # Plan-angle test at the reference aspect ratio. It says nothing about roof visibility.
            'house_centre_in_horizontal_fov': 'yes' if abs(relative) <= views.SEAT_HFOV / 2 else 'no',
            'road_scene_m': scene_road, 'road_lidar_bpv_m': lidar_road,
            'distance_to_model_ridge_m': d_ridge,
            'distance_to_model_roof_edge_m': ring_distance((x, z), model_roof_edge),
            'model_ridge_above_eye_m': model['ridge'], 'game_ridge_above_eye_m': game['ridge'],
            'trial_ridge_above_eye_m': trial['ridge'], 'model_eave_above_eye_m': model['eave'],
            'game_eave_above_eye_m': game['eave'], 'trial_eave_above_eye_m': trial['eave'],
            'game_ridge_error_m': game['ridge'] - model['ridge'],
            'trial_ridge_error_m': trial['ridge'] - model['ridge'],
            'game_eave_error_m': game['eave'] - model['eave'],
            'trial_eave_error_m': trial['eave'] - model['eave'],
            'model_ridge_deg': math.degrees(math.atan2(model['ridge'], d_ridge)),
            'game_ridge_deg': math.degrees(math.atan2(game['ridge'], d_game_ridge)),
            'trial_ridge_deg': math.degrees(math.atan2(trial['ridge'], d_game_ridge)),
        })
    (rx0, rz0), (rx1, rz1) = ridge
    (gx0, gz0), (gx1, gz1) = game_ridge
    summary = {
        'model_ridge_axis_deg': axis(bearing(rx1 - rx0, rz1 - rz0)),
        'model_ridge_length_m': math.dist(*ridge),
        'game_ridge_axis_deg': axis(bearing(gx1 - gx0, gz1 - gz0)),
        'game_ridge_length_m': math.dist(*game_ridge),
        'game_base': built.base, 'game_height': built.height, 'game_eave': built.eaves - built.base,
        'game_style': built.style, 'game_stories': built.stories, 'game_rise': built.rise,
        'game_long_pitch_deg': math.degrees(math.atan2(built.rise, half_short)),
        'game_end_pitch_deg': math.degrees(math.atan2(built.rise, hip)),
        'model_top': model_top - level, 'model_eave': model_eave - level,
        'slab_gap': measured['model_slab_low_m'] - measured['ground_low_bpv_m'],
        'model_rise': model_top - model_eave,
        'foundation_offset': level - built.base,
        'road_offsets': [r['road_lidar_bpv_m'] - r['road_scene_m'] for r in rows],
    }
    what, *_ = game_house(TRIAL_TOP_M)
    summary.update(whatif_style=what.style, whatif_stories=what.stories, whatif_top=what.height,
                   whatif_eave=what.eaves - what.base, whatif_rise=what.rise)
    summary['trial_model_shift_m'] = trial_model_shift(rows)
    summary['checks'] = verdict(rows, summary)
    return rows, summary


def trial_model_shift(rows):
    """Range of uniform shifts to model roof heights that keep all trial errors within FIT_M."""
    if {r['approach'] for r in rows} != set(APPROACHES):
        return None
    errors = [r[c] for r in rows for c in ('trial_ridge_error_m', 'trial_eave_error_m')]
    if not all(map(math.isfinite, errors)):
        return None
    # Adding a shift to the source roof heights subtracts it from each error.
    low, high = max(errors) - FIT_M, min(errors) + FIT_M
    return (low, high) if low <= high else None


def verdict(rows, s):
    """Check the nominal comparison, ridge orientation, and height-only trial."""
    shift = trial_model_shift(rows)
    turn = abs(signed(s['model_ridge_axis_deg'] - s['game_ridge_axis_deg']))
    turn = min(turn, 180 - turn)
    return {
        'nominal_height_fit': shift is not None and shift[0] <= 0 <= shift[1],
        'ridge_orientation': turn <= AXIS_DEG,
        'reachable_with_height_m': abs(s['whatif_top'] - TRIAL_TOP_M) <= FIT_M and abs(s['whatif_eave'] - TRIAL_EAVE_M) <= FIT_M,
    }


def render(rows, summary):
    s = summary
    out = io.StringIO()
    out.write(f'# Tasks 89-91 roof check of {TARGET}. Not production heights: nothing here enters facades.json or a bake. '
              'See ROOF-CHECK.md.\n')
    out.write(f'# Model vertical datum: {MODEL_VERTICAL_DATUM} Lidar heights are Bpv.\n')
    out.write(f'# Model (assuming Bpv): top {s["model_top"]:.2f} m, eave {s["model_eave"]:.2f} m above median lidar ground; ridge axis '
              f'{s["model_ridge_axis_deg"]:.1f} deg, {s["model_ridge_length_m"]:.1f} m long. Game: {s["game_style"]}, '
              f'{s["game_stories"]} storeys, top {s["game_height"]:.2f} m, eave {s["game_eave"]:.2f} m above the foundation, '
              f'rise {s["game_rise"]:.2f} m (long faces {s["game_long_pitch_deg"]:.1f} deg, '
              f'hip ends {s["game_end_pitch_deg"]:.1f} deg), ridge axis {s["game_ridge_axis_deg"]:.1f} deg, '
              f'{s["game_ridge_length_m"]:.1f} m long.\n')
    out.write(f'# Datum: median lidar ground minus game foundation {s["foundation_offset"]:.2f} m; lidar minus game road at the eyes '
              f'{min(s["road_offsets"]):.2f} to {max(s["road_offsets"]):.2f} m. Under the Bpv assumption, '
              f'the model slab offset from the lowest lidar ground is {s["slab_gap"]:+.2f} m.\n')
    shift = s['trial_model_shift_m']
    if shift is None:
        out.write(f'# Datum sensitivity: no uniform model height shift fits every trial error within {FIT_M:.2f} m.\n')
    else:
        out.write(f'# Datum sensitivity: the approximate allowable model roof shift is {shift[0]:+.2f} '
                  f'to {shift[1]:+.2f} m for every trial error to stay within {FIT_M:.2f} m.\n')
    out.write('# The horizontal FOV flag tests the house centre in plan at 16:9. Actual roof visibility '
              'depends on vertical framing, camera pitch and occlusion.\n')
    out.write(f'# height_m {TRIAL_TOP_M} alone builds {s["whatif_style"]}, {s["whatif_stories"]} storeys, top {s["whatif_top"]:.2f} m, '
              f'eave {s["whatif_eave"]:.2f} m, rise {s["whatif_rise"]:.2f} m. Model rise {s["model_rise"]:.2f} m.\n')
    checks = s['checks']
    out.write('# Checks: ' + ', '.join(f'{k} {"pass" if v else "fail"}' for k, v in checks.items())
              + f'. Verdict: {"accept" if all(checks.values()) else "hold"}.\n')
    out.write('# Source heights: IPR Praha Budovy 3D and ČÚZK DMR 5G (2026), CC BY 4.0. IPR Prague data source. '
              'Datový podklad © IPR Praha. Game heights: Smichov/buildings.py and Resources/Smichov/Ground.bytes. '
              'Errors are game or trial minus model under the stated datum assumption, in metres above the modeled eye.\n')
    writer = csv.DictWriter(out, fieldnames=COLUMNS, lineterminator='\n')
    writer.writeheader()
    writer.writerows({key: value if isinstance(value, str) else fmt(value, 1 if key in ONE_DECIMAL else 2)
                      for key, value in row.items()} for row in rows)
    return out.getvalue()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--check', action='store_true', help='Fail if roof-check.csv is stale')
    parser.add_argument('--measure', action='store_true', help='Rewrite roof-check.json from the two archives')
    parser.add_argument('--model', type=Path, help='Local copy of BD3_Prah_7-3_shp.zip')
    parser.add_argument('--ground', type=Path, help='Local copy of PRAH73.zip')
    args = parser.parse_args(argv)
    if args.measure:
        if not (args.model and args.ground):
            parser.error('--measure needs --model and --ground')
        data = measure(args.model, args.ground)
        MEASURED.write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
        print(f'wrote {MEASURED.name}')
    rows, summary = compare(json.loads(MEASURED.read_text(encoding='utf-8')))
    text = render(rows, summary)
    if args.check:
        if not TABLE.exists() or TABLE.read_text(encoding='utf-8') != text:
            print('roof-check.csv is stale; rerun roof_check.py')
            return 1
        print(f'roof-check.csv is current: {len(rows)} rows')
        return 0
    TABLE.write_text(text, encoding='utf-8', newline='')
    print(text)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
