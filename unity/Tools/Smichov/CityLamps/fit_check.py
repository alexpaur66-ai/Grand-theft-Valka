"""Dry run: would the generator find space for each new IPR lamp, and what would it cost?

Run from unity/Tools/Smichov after convert.py:
  python3 CityLamps/fit_check.py [font.ttf] [--full]
--full costs the existing full lamp model; the default costs the lite design lamp below
Re-places everything the generator places today, then tries each placement with
status "new" using the same search as OSM street lamps (verge within 5.4 m,
road, building, tree and route clearance). Writes fit.json. No game resource is touched.
"""
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import fixtures as F  # noqa: E402

LITE = '--full' not in sys.argv
args = [a for a in sys.argv[1:] if not a.startswith('--')]
font = args[0] if args else 'DejaVuSansCondensed-Bold.ttf'
labels = F.Labels(font)
labels.common()
scene = F.Scene(labels)
w = F.Placement(scene)
w.furniture(); w.crossing_signs(); w.street_plates(); w.lighting(); w.bollards()
w.domovy_light(); w.walk_signal_poles()

def lite_lamp(m):
    """Design: a 7.3 m mast, one arm and one head. About a fifth of the full lamp."""
    col = '596971'
    m.tube((0, -.20, 0), (0, 7.30, 0), .102, col, 6, end=.052, caps=True)
    m.tube((0, 7.17, 0), (0, 7.68, 1.72), .055, col, 5)
    m.box(0, 7.68, 1.72, .38, .14, .81, F.ALLOY)


def tris():
    return sum(len(m['indices']) // 3 for m in scene.batches.values()) if hasattr(scene, 'batches') else 0

data = json.loads((HERE / 'placements.json').read_text())
fit, nofit = [], []
before = tris()
for p in data['placements']:
    if p['status'] != 'new' or p['kind'] != 'lamp':
        continue
    along = w.orient(p['x'], p['z'])
    n = len(w.placed)
    if w.place('city_lamp', p['x'], p['z'], along - 90, .182, .182, 5.4, spacing=1.1):
        _, x, z, _, moved = w.placed[-1]
        lite_lamp(w.mesh) if LITE else w.mesh.lamp()
        w.collision(.147, .147)
        fit.append({'source': p['source'], 'x': round(x, 2), 'z': round(z, 2), 'moved_m': round(moved, 2)})
    else:
        nofit.append(p['source'])
added = tris() - before
res = {'model': 'full' if not LITE else 'lite','lamps_tried': len(fit) + len(nofit), 'fit': len(fit), 'no_space': len(nofit),
       'triangles_added': added, 'triangles_per_lamp': round(added / max(len(fit), 1)),
       'moved_median_m': sorted(f['moved_m'] for f in fit)[len(fit) // 2] if fit else None,
       'moved_max_m': max((f['moved_m'] for f in fit), default=None), 'no_space_sources': nofit}
(HERE / 'fit.json').write_text(json.dumps(res, indent=1) + '\n', encoding='utf-8')
print({k: v for k, v in res.items() if k != 'no_space_sources'})
