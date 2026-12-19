"""Write the fixture positions the current generator places (existing-fixtures.json).

Run from unity/Tools/Smichov:  python3 CityLamps/dump_existing.py [font.ttf]
Positions do not depend on the font, so any TrueType file works for this dump.
Reads only; touches no game resource.
"""
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import fixtures as F  # noqa: E402

font = sys.argv[1] if len(sys.argv) > 1 else 'DejaVuSansCondensed-Bold.ttf'
labels = F.Labels(font)
labels.common()
w = F.Placement(F.Scene(labels))
w.furniture(); w.crossing_signs(); w.street_plates(); w.lighting(); w.bollards()
w.domovy_light(); w.walk_signal_poles()
hill = F.Scene(labels, cells='Hill')
w.hill_furniture(hill); w.corner_shops(hill)   # everything fixtures.py places before city_lamps
out = [[k, round(x, 2), round(z, 2)] for k, x, z, _, _ in w.placed if 'lamp' in k or 'signal' in k]
(HERE / 'existing-fixtures.json').write_text(json.dumps(out, separators=(',', ':')) + '\n', encoding='utf-8')
print(Counter(k for k, *_ in out))
