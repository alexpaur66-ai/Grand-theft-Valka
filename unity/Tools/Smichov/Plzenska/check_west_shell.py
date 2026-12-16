"""Checks for the set-back roof of Plzeňská 232/4 (tasks 86–88, issue #7).

    python3 unity/Tools/Smichov/Plzenska/check_west_shell.py          # report, prints OK
    python3 unity/Tools/Smichov/Plzenska/check_west_shell.py --json   # the same, machine readable

Bakes 232/4 (game id 35184401000471) with and without its upper shell.
Both cases keep the fitted 23/2 next door. Writes no files.

1. Scope: the four seeded streams, the entrance count, every bay (centre,
   width, ground, entry: the thresholds the paths use), every storey level
   below the new row and the exported shop and entry panes stay the same.
   Nothing below the shop-floor dado is removed.
2. Geometry: no roof tile is left; one flat main roof covers the outline;
   the top floor lies inside it, 1.6 m behind the Plzeňská front and flush
   with the party and courtyard walls; cap closure of every added wall.
3. Thresholds: street wall, rail and top inside the envelope and below the
   measured roof; the step at the party wall with 23/2 before and after.
4. Overlap: test vertices added by upper_shell.build against neighbouring
   footprints inset 2 cm below their nominal tops. This excludes seeded
   cornices and the neighbouring set-back storey above its nominal top.
5. Sight lines: per street eye (GT lane, Plzeňská zebra, tram stop), the
   share of the 232/4 front seen in plan past other footprints, the angles to
   the old eaves and ridge and to the new coping, rail and top floor, and ray
   tests against both baked blocks to the top-floor wall, the rail and the
   long balcony.

Game metres, +X east, +Y up, +Z north. Generator geometry, not a Unity
capture. Map data © OpenStreetMap contributors, ODbL 1.0.
"""
import argparse
import json
import math
import sys
from collections import defaultdict
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

import numpy as np
from shapely import Point

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import buildings as art  # noqa: E402
from check_plzenska import digest  # noqa: E402
import check_upper_shell as shell_check  # noqa: E402
import stefanikova  # noqa: E402
from Plzenska import upper_shell, west_shell  # noqa: E402

WEST, EAST = upper_shell.WEST, upper_shell.EAST
# IPR Praha "Budovy 3D" roof top minus median lidar ground on the outline,
# from the project's open-data analysis (data base © IPR Praha, CC BY 4.0).
MEASURED_TOP = 25.78
FRONT = ((-44.768, 13.437), (-23.838, 15.734))   # 232/4 south edge, OSM outline
EYES = ('lane, GT eye at 10 m', 'lane, GT eye at 15 m', 'lane, GT eye at 20 m', 'lane, GT eye at 30 m',
        'Plzeňská zebra, south kerb', 'tram stop U1040Z1 (Anděl)')
STREAMS = ('rng', 'layout', 'details', 'decor')


def bake(key=WEST, *, fitted=True, calls=None):
    args = shell_check.site(key)
    with nullcontext() if fitted else west_shell.without_west():
        return shell_check.bake(args, calls=calls), args


def bays(house):
    out = []
    for face, grade, direction in shell_check.descriptors(house):
        out += [(round(b.center, 6), round(b.width, 6), round(b.ground, 6), b.index, b.count, b.entry, b.shop)
                for b in house.bays(face, grade, direction, house.base, house.eaves)]
    return out


# ------------------------------------------------------------------ 1. scope

def low_panes(house):
    """The 232/4 shops and doorway use the bay atlas, including their signs."""
    mesh = house.batches[art.PANE].export((0, 0), art.PANE)
    triangles = mesh['indices'].reshape(-1, 3)
    below = mesh['positions'][triangles, 1].max(axis=1) <= house.level(1)-.05+1e-4
    return {k: mesh[k][triangles[below]] for k in ('positions', 'normals', 'uvs', 'colors')}


def scope(fitted, plain):
    new, old = shell_check.triangles(fitted), shell_check.triangles(plain)
    panes, original = low_panes(fitted), low_panes(plain)
    dado = plain.level(1)-.05
    low_removed = sum(1 for m in old for t in old[m]-new.get(m, set()) if max(p[1] for p in t) <= dado+1e-4)
    low_added = sum(1 for m in new for t in new[m]-old.get(m, set()) if max(p[1] for p in t) <= dado+1e-4)
    return dict(
        streams_equal=all(getattr(fitted, s).getstate() == getattr(plain, s).getstate() for s in STREAMS),
        entrances=[fitted.entrances, plain.entrances],
        bays_equal=bays(fitted) == bays(plain),
        entries=sorted({e for *_, e, _ in bays(fitted) if e}),
        levels_equal=all(math.isclose(fitted.level(f), plain.level(f)) for f in range(plain.stories+1)),
        shop_triangles=len(panes['positions']),
        shop_equal={k: np.array_equal(panes[k], original[k]) for k in panes},
        ground_removed=low_removed, ground_added=low_added,
        render=[fitted.walls, plain.walls])


# --------------------------------------------------------------- 2. geometry

def geometry(house, plain, calls):
    spec, shape, attic = house.shell, house.shape, house.attic_outline
    caps = shell_check.closure(house, calls)
    front = house.primary
    others = [art.Wall(a, b, defaultdict(art.Batch)) for a, b in art.edges(shape)
              if not (math.dist(a, (front.x, front.z)) < 1e-6)]
    flush = [round(min(abs(shell_check.dist(w, p)) for p in attic.exterior.coords), 3) for w in others]
    tiles = (len(house.batches[art.TILE].indices) if art.TILE in house.batches else 0,
             len(plain.batches[art.TILE].indices) if art.TILE in plain.batches else 0)
    return dict(caps, tiles_after=tiles[0], tiles_before=tiles[1],
                attic_inside=bool(shape.buffer(1e-6).contains(attic)),
                setback_front=round(min(-shell_check.dist(front, p) for p in attic.exterior.coords), 3),
                flush=flush,
                long_balconies=len(upper_shell.balcony_runs(house, spec)))


# ------------------------------------------------------------- 3. thresholds

def thresholds(house, plain, east):
    h = west_shell.heights(house)
    top = max(p[1] for m in shell_check.triangles(house).values() for t in m for p in t)
    return dict(
        **h, envelope=house.shell['envelope'], measured_top=MEASURED_TOP,
        highest_point=round(top-house.base, 3),
        old_eaves=round(plain.eaves-plain.base, 3), old_ridge=round(plain.eaves+plain.rise-plain.base, 3),
        ground=[round(house.base, 3), round(east.base, 3)],
        # Absolute steps at the party wall, 232/4 minus 23/2 (m).
        coping_step_before=round((plain.eaves+.047)-(east.eaves+.047), 3),
        coping_step_after=round((house.eaves+.047)-(east.eaves+.047), 3),
        top_step_after=round(house.attic_top-east.attic_top, 3),
        fifth_row_step=round(house.level(house.stories)-east.level(east.stories), 3))


# ---------------------------------------------------------------- 4. overlap

def overlap(house, record_id):
    with patch.object(upper_shell, 'build', lambda *a: None):
        bare, _ = bake()
    new, old = shell_check.triangles(house), shell_check.triangles(bare)
    city = house.city
    tops, hits, count = {}, set(), 0
    for m in new:
        for tri in new[m]-old.get(m, set()):
            count += 1
            for x, y, z in tri:
                for i in city.tree.query(Point(x, z), predicate='intersects'):
                    key, other = city.parcels[i][0]['id'], city.parcels[i][1]
                    if key == record_id or not other.buffer(-.02).contains(Point(x, z)):
                        continue
                    if key not in tops:
                        tops[key] = art.Building(*shell_check.site(key), defaultdict(art.Batch)).top
                    if y < tops[key]:
                        hits.add(key)
    return dict(shell_triangles=count, neighbours_touched=sorted(hits))


# ------------------------------------------------------------- 5. sight lines

def sightlines(house, plain, east):
    rows = {r['name']: r for r in stefanikova.sightlines()}
    sv = stefanikova._survey_views()
    buildings = json.loads((stefanikova.DATA / 'buildings.json').read_text(encoding='utf-8'))
    trees = [(f['x'], f['z']) for f in json.loads((stefanikova.DATA / 'furniture.json').read_text(encoding='utf-8'))
             if f['kind'] == 'tree']
    scene = sv.Scene(buildings, trees)
    scene.crosses, scene.angular_extent = sv.crosses, sv.angular_extent
    both = np.concatenate([shell_check.mesh(house), shell_check.mesh(east)])
    before = np.concatenate([shell_check.mesh(plain), shell_check.mesh(east)])
    spec, front = house.shell, house.primary
    y5 = house.level(house.stories)
    run = upper_shell.balcony_runs(house, spec)[0]
    # The old hipped roof has a short ridge, offset from the street front.
    # Its highest exported tile vertices are the ends of the actual segment.
    roof = plain.batches[art.TILE].export((0, 0), art.TILE)['positions']
    a, b = np.unique(roof[roof[:, 1] == roof[:, 1].max()], axis=0).astype(float)
    ridge = b-a
    out = []
    for name in EYES:
        r = rows[name]
        eye = np.array(r['eye'], dtype=float)
        ex, ez = eye[0], eye[2]
        with patch.object(stefanikova, 'ID', WEST):
            plan = stefanikova.sight(scene, (ex, ez), FRONT)
        u = min(max((ex-front.x)*front.tx+(ez-front.z)*front.tz, 1.0), front.length-1.0)
        wx, wz = front.xz(u)
        sx, sz = front.xz(u, -spec['setback'])
        ang = lambda x, y, z: round(math.degrees(math.atan2(y-eye[1], math.hypot(x-ex, z-ez))), 1)  # noqa: E731
        nearest = a + ridge*np.clip((eye-a) @ ridge / (ridge @ ridge), 0., 1.)
        rail = ang(*front.at(u, house.eaves+spec['rail'], -.03))
        t = math.tan(math.radians(rail))
        hidden = eye[1]+t*math.hypot(sx-ex, sz-ez)
        bu = min(max(u, run[1]+.5), run[2]-.5)
        probes = {
            'top-floor wall': np.array(front.at(u, (house.eaves+house.attic_top)/2, -spec['setback'])),
            'terrace rail': np.array(front.at(u, house.eaves+spec['rail']-.03, -.03)),
            'long balcony front': np.array(front.at(bu, y5-.03, .75)),
        }
        seen = {k: bool(shell_check.covered(both, eye, p) and not shell_check.blocked(both, eye, p))
                for k, p in probes.items()}
        old_eave = np.array(front.at(u, plain.eaves-.03, .25))
        out.append(dict(
            name=name, eye=[round(v, 2) for v in eye], plan_fraction=plan['fraction'], plan_span=plan['span'],
            u=round(u, 2),
            before=dict(eaves_deg=ang(wx, plain.eaves, wz), ridge_deg=ang(*nearest),
                        eaves_seen=shell_check.covered(before, eye, old_eave)
                        and not shell_check.blocked(before, eye, old_eave)),
            after=dict(coping_deg=ang(wx, house.eaves+.047, wz), rail_deg=rail,
                       top_deg=ang(sx, house.attic_top+.04, sz),
                       top_shown_m=round(max(0, min(spec['attic']+.04, house.attic_top+.04-hidden)), 2),
                       **{k.replace(' ', '_')+'_seen': v for k, v in seen.items()})))
    return out


def run():
    calls = defaultdict(list)
    house, _ = bake(calls=calls)
    plain, _ = bake(fitted=False)
    east, _ = bake(EAST)
    report = dict(scope=scope(house, plain), geometry=geometry(house, plain, calls),
                  thresholds=thresholds(house, plain, east), overlap=overlap(house, WEST),
                  sightlines=sightlines(house, plain, east))
    east_plain, _ = bake(EAST, fitted=False)
    report['east_unchanged'] = digest(east) == digest(east_plain)
    return report


def failures(r):
    s, g, t, o, v = r['scope'], r['geometry'], r['thresholds'], r['overlap'], r['sightlines']
    checks = {
        'streams': s['streams_equal'],
        'entrances': s['entrances'][0] == s['entrances'][1],
        'bays and thresholds': s['bays_equal'],
        'storey levels': s['levels_equal'],
        'shop panes': s['shop_triangles'] > 0 and all(s['shop_equal'].values()),
        'shop floor kept': s['ground_removed'] == 0,
        'no tiles left': g['tiles_after'] == 0 and g['tiles_before'] > 0,
        'main roof covers outline': math.isclose(g['main_roof_m2'], g['footprint_m2'], rel_tol=1e-3),
        'attic roof covers attic': math.isclose(g['attic_roof_m2'], g['attic_outline_m2'], rel_tol=1e-3),
        'attic inside': g['attic_inside'],
        'flush party and courtyard walls': max(g['flush']) < .001,
        'setback': math.isclose(g['setback_front'], 1.6, abs_tol=1e-3),
        'attic walls closed': g['attic_walls_seen'] == g['attic_edges'],
        'closed trim': not g['open'] and g['closed']+g['wall_backed'] == g['boxes'] > 0,
        'one long balcony': g['long_balconies'] == 1,
        'envelope': t['street_wall'] <= t['envelope'],
        'below measured roof': t['highest_point'] < t['measured_top'],
        'party-wall step smaller': abs(t['coping_step_after']) < abs(t['coping_step_before']),
        'storeys line up': abs(t['fifth_row_step']-(t['ground'][0]-t['ground'][1])) < 1e-3,
        'no neighbour entered': not o['neighbours_touched'],
        '23/2 unchanged': r['east_unchanged'],
        'two street eyes see the top floor': sum(e['after']['top-floor_wall_seen'] for e in v) >= 2,
        'two street eyes see the rail': sum(e['after']['terrace_rail_seen'] for e in v) >= 2,
        'front seen in plan': all(e['plan_fraction'] > 0 for e in v),
    }
    return [k for k, ok in checks.items() if not ok]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--json', action='store_true')
    a = parser.parse_args()
    r = run()
    bad = failures(r)
    if a.json:
        print(json.dumps(dict(report=r, failures=bad), indent=1, ensure_ascii=False))
    else:
        s, g, t, o = r['scope'], r['geometry'], r['thresholds'], r['overlap']
        print('Plzeňská 232/4 set-back roof (upper_shell.py)')
        print(f"  scope: streams equal {s['streams_equal']}, entrances {s['entrances']}, bays equal "
              f"{s['bays_equal']} (entries {s['entries']}), levels equal {s['levels_equal']}, "
              f"{s['shop_triangles']} low bay triangles equal {s['shop_equal']}, shop-floor triangles removed {s['ground_removed']}, "
              f"added {s['ground_added']}, render {s['render'][1]} -> {s['render'][0]}")
        print(f"  geometry: tiles {g['tiles_before']} -> {g['tiles_after']}, main roof {g['main_roof_m2']} m² "
              f"of {g['footprint_m2']} m², top floor {g['attic_outline_m2']} m² (roof {g['attic_roof_m2']}), "
              f"setback {g['setback_front']} m, walls {g['attic_walls_seen']}/{g['attic_edges']}, "
              f"long balconies {g['long_balconies']}")
        print(f"  heights above own ground: eaves/ridge {t['old_eaves']}/{t['old_ridge']} -> street wall "
              f"{t['street_wall']}, rail {t['rail']}, top {t['top']} (highest {t['highest_point']}; "
              f"envelope {t['envelope']}, measured {t['measured_top']})")
        print(f"  party wall with 23/2: ground {t['ground'][0]} vs {t['ground'][1]}; coping step "
              f"{t['coping_step_before']} -> {t['coping_step_after']} m; top-floor step {t['top_step_after']} m")
        print(f"  overlap: {o['shell_triangles']} shell triangles, vertices inside nominal neighbours {o['neighbours_touched']}; "
              f"23/2 unchanged {r['east_unchanged']}")
        print('  sight lines (deg above the eye; seen = ray test against 232/4 and 23/2):')
        for e in r['sightlines']:
            b, f = e['before'], e['after']
            print(f"    {e['name']}: plan {e['plan_fraction']:.0%} ({e['plan_span']}°); before eaves "
                  f"{b['eaves_deg']} ridge {b['ridge_deg']}; after coping {f['coping_deg']} rail {f['rail_deg']} "
                  f"top {f['top_deg']} shown {f['top_shown_m']} m; seen top floor {f['top-floor_wall_seen']}, "
                  f"rail {f['terrace_rail_seen']}, balcony {f['long_balcony_front_seen']}")
        print('FAILED: ' + ', '.join(bad) if bad else 'OK')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
