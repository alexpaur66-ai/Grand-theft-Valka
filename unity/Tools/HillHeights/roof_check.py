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
TRIAL_EAVE_M, TRIAL_TOP_M = 10.0, 14.3   # the eave and ridge in the brief, above the game's foundation
EYE_UP_M = 1.085                          # Survey/Views: driver's eye above the pavement
FIT_M = 0.5            # largest accepted height error at the eye, and between asked and built heights
AXIS_DEG = 10.0        # largest accepted difference between model and game ridge axes
RIDGE_BAND_M = 0.05                       # roof vertices this close to the top lie on the ridge
# Stations on the drive line, metres. Uphill: along the eastern leg towards the hairpin, the house
# ahead on the left. Downhill: down the south-eastern leg towards the hairpin, the house ahead.
APPROACHES = {'uphill': (2250.0, 2265.0, 2280.0, 2295.0), 'downhill': (2375.0, 2360.0, 2345.0, 2335.0)}
COLUMNS = ('approach', 'station_m', 'eye_x', 'eye_z', 'heading_deg', 'house_bearing_deg', 'relative_deg', 'in_seat_view',
           'road_scene_m', 'road_lidar_m', 'ridge_m', 'eave_m',
           'real_ridge_above_eye_m', 'game_ridge_above_eye_m', 'trial_ridge_above_eye_m',
           'real_eave_above_eye_m', 'game_eave_above_eye_m', 'trial_eave_above_eye_m',
           'game_ridge_error_m', 'trial_ridge_error_m', 'game_eave_error_m', 'trial_eave_error_m',
           'real_ridge_deg', 'game_ridge_deg', 'trial_ridge_deg')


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
                      'low_bpv_m': round(low, 2), 'high_bpv_m': round(high, 2),
                      'centre': [round(float(v), 2) for v in game.mean(axis=0)]})
        ridge_points += [tuple(p) for p, z in zip(game, heights) if z >= top - RIDGE_BAND_M]
    pair = max(((a, b) for a in ridge_points for b in ridge_points), key=lambda ab: math.dist(*ab))
    roof_plan = to_game(get_coordinates(union_all([f.plan for f in building.roofs]).exterior))
    slab = min(float(p[:, 2].min()) for _, p in building.slabs)
    eye_ground = ground(np.asarray(points))
    lows = sorted((f['low_bpv_m'], f['area_m2']) for f in faces)
    half, running = sum(a for _, a in lows) / 2, 0.0
    for eave, area in lows:
        running += area
        if running >= half:
            break
    return {
        'target_id': TARGET,
        'source': 'IPR Praha Budovy 3D sheet Prah 7-3 (model month ' + '|'.join(sorted(building.months)) + ') and '
                  'ČÚZK DMR 5G PRAH73 (2026). Both CC BY 4.0. IPR Prague data source. Datový podklad © IPR Praha. '
                  'Heights are Bpv metres as stored in the archives. Plan positions are game metres (+X east, +Z north).',
        'ground_bpv_m': round(level, 2), 'ground_low_bpv_m': round(float(samples.min()), 2),
        'ground_high_bpv_m': round(float(samples.max()), 2), 'slab_low_bpv_m': round(slab, 2),
        'top_bpv_m': round(top, 2), 'eave_bpv_m': round(eave, 2),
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
    original = gen.style_for
    if height is not None:
        gen.style_for = lambda key: {**original(key), 'height_m': height}
    try:
        built = gen.Building(record, shape, city.parts[index[TARGET]], city, defaultdict(gen.Batch))
    finally:
        gen.style_for = original
    a, b, _, world = gen.roof_frame(shape)
    hip = min(b * .82, a * .72)
    ridge = (world(-(a - hip), 0), world(a - hip, 0))
    return built, shape, ridge, (a, b)


def compare(measured):
    views = picks.load_views()
    road = views.RoadSurface(views.GROUND)
    built, shape, game_ridge, (half_long, half_short) = game_house()
    ring = list(shape.exterior.coords)[:-1]
    level = measured['ground_bpv_m']
    real_top, real_eave = measured['top_bpv_m'], measured['eave_bpv_m']
    ridge = measured['ridge']
    rows = []
    for approach, station, x, z, heading in eyes():
        scene_road = road.height(x, z)
        lidar_road = measured['eye_ground_bpv_m'][f'{approach}:{station:g}']
        eye_scene, eye_real = scene_road + EYE_UP_M, lidar_road + EYE_UP_M
        d_ridge = segment_distance((x, z), *ridge)
        d_game_ridge = segment_distance((x, z), *game_ridge)
        d_eave = ring_distance((x, z), [tuple(p) for p in measured['roof_plan']])
        cx, cz = shape.centroid.coords[0]
        real = {'ridge': real_top - eye_real, 'eave': real_eave - eye_real}
        game = {'ridge': built.base + built.height - eye_scene, 'eave': built.eaves - eye_scene}
        trial = {'ridge': built.base + TRIAL_TOP_M - eye_scene, 'eave': built.base + TRIAL_EAVE_M - eye_scene}
        rows.append({
            'approach': approach, 'station_m': fmt(station, 1), 'eye_x': fmt(x), 'eye_z': fmt(z),
            'heading_deg': fmt(heading, 1), 'house_bearing_deg': fmt(bearing(cx - x, cz - z), 1),
            'relative_deg': fmt(signed(bearing(cx - x, cz - z) - heading), 1),
            # Centre of the house within the seat's horizontal view when looking straight ahead.
            'in_seat_view': 'yes' if abs(signed(bearing(cx - x, cz - z) - heading)) <= views.SEAT_HFOV / 2 else 'no',
            'road_scene_m': fmt(scene_road), 'road_lidar_m': fmt(lidar_road),
            'ridge_m': fmt(d_ridge, 1), 'eave_m': fmt(d_eave, 1),
            'real_ridge_above_eye_m': fmt(real['ridge']), 'game_ridge_above_eye_m': fmt(game['ridge']),
            'trial_ridge_above_eye_m': fmt(trial['ridge']),
            'real_eave_above_eye_m': fmt(real['eave']), 'game_eave_above_eye_m': fmt(game['eave']),
            'trial_eave_above_eye_m': fmt(trial['eave']),
            'game_ridge_error_m': fmt(game['ridge'] - real['ridge']), 'trial_ridge_error_m': fmt(trial['ridge'] - real['ridge']),
            'game_eave_error_m': fmt(game['eave'] - real['eave']), 'trial_eave_error_m': fmt(trial['eave'] - real['eave']),
            'real_ridge_deg': fmt(math.degrees(math.atan2(real['ridge'], d_ridge)), 1),
            'game_ridge_deg': fmt(math.degrees(math.atan2(game['ridge'], d_game_ridge)), 1),
            'trial_ridge_deg': fmt(math.degrees(math.atan2(trial['ridge'], d_game_ridge)), 1),
        })
    (rx0, rz0), (rx1, rz1) = ridge
    (gx0, gz0), (gx1, gz1) = game_ridge
    summary = {
        'model_ridge_axis_deg': axis(bearing(rx1 - rx0, rz1 - rz0)),
        'model_ridge_length_m': math.dist(*ridge),
        'game_ridge_axis_deg': axis(bearing(gx1 - gx0, gz1 - gz0)),
        'game_ridge_length_m': math.dist(*game_ridge),
        'game_footprint_m': (2 * half_long, 2 * half_short),
        'game_base': built.base, 'game_height': built.height, 'game_eave': built.eaves - built.base,
        'game_style': built.style, 'game_stories': built.stories, 'game_rise': built.rise,
        'game_pitch_deg': math.degrees(math.atan2(built.rise, half_short)) if built.rise else 0.0,
        'model_top': real_top - level, 'model_eave': real_eave - level,
        'slab_gap': measured['slab_low_bpv_m'] - measured['ground_low_bpv_m'],
        'model_rise': real_top - real_eave,
        'foundation_offset': level - built.base,
        'road_offsets': [float(r['road_lidar_m']) - float(r['road_scene_m']) for r in rows],
    }
    what, *_ = game_house(TRIAL_TOP_M)
    summary.update(whatif_style=what.style, whatif_stories=what.stories, whatif_top=what.height,
                   whatif_eave=what.eaves - what.base, whatif_rise=what.rise)
    summary['checks'] = verdict(rows, summary)
    return rows, summary


def verdict(rows, s):
    """The three conditions for accepting 10.0 / 14.3 m above the game's foundation."""
    errors = [abs(float(r[c])) for r in rows for c in ('trial_ridge_error_m', 'trial_eave_error_m')]
    sides = {r['approach'] for r in rows}
    turn = abs(signed(s['model_ridge_axis_deg'] - s['game_ridge_axis_deg']))
    turn = min(turn, 180 - turn)
    return {
        'fit_both_approaches': sides == set(APPROACHES) and max(errors) <= FIT_M,
        'ridge_orientation': turn <= AXIS_DEG,
        'reachable_with_height_m': abs(s['whatif_top'] - TRIAL_TOP_M) <= FIT_M and abs(s['whatif_eave'] - TRIAL_EAVE_M) <= FIT_M,
    }


def render(rows, summary):
    s = summary
    out = io.StringIO()
    out.write(f'# Tasks 89-91 roof check of {TARGET}. Not production heights: nothing here enters facades.json or a bake. '
              'See ROOF-CHECK.md.\n')
    out.write(f'# Model: top {s["model_top"]:.2f} m, eave {s["model_eave"]:.2f} m above median lidar ground; ridge axis '
              f'{s["model_ridge_axis_deg"]:.1f} deg, {s["model_ridge_length_m"]:.1f} m long. Game: {s["game_style"]}, '
              f'{s["game_stories"]} storeys, top {s["game_height"]:.2f} m, eave {s["game_eave"]:.2f} m above the foundation, '
              f'rise {s["game_rise"]:.2f} m ({s["game_pitch_deg"]:.1f} deg), ridge axis {s["game_ridge_axis_deg"]:.1f} deg, '
              f'{s["game_ridge_length_m"]:.1f} m long.\n')
    out.write(f'# Datum: median lidar ground minus game foundation {s["foundation_offset"]:.2f} m; lidar minus game road at the eyes '
              f'{min(s["road_offsets"]):.2f} to {max(s["road_offsets"]):.2f} m. Model base slab {s["slab_gap"]:.2f} m from the lowest lidar ground.\n')
    out.write(f'# height_m {TRIAL_TOP_M} alone builds {s["whatif_style"]}, {s["whatif_stories"]} storeys, top {s["whatif_top"]:.2f} m, '
              f'eave {s["whatif_eave"]:.2f} m, rise {s["whatif_rise"]:.2f} m. Model rise {s["model_rise"]:.2f} m.\n')
    checks = s['checks']
    out.write('# Checks: ' + ', '.join(f'{k} {"pass" if v else "fail"}' for k, v in checks.items())
              + f'. Verdict: {"accept" if all(checks.values()) else "hold"}.\n')
    out.write('# Real heights: IPR Praha Budovy 3D over ČÚZK DMR 5G (2026), CC BY 4.0. IPR Prague data source. '
              'Datový podklad © IPR Praha. Game heights: Smichov/buildings.py and Resources/Smichov/Ground.bytes. '
              'Errors are game minus real, metres above the driver\'s eye.\n')
    writer = csv.DictWriter(out, fieldnames=COLUMNS, lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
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
