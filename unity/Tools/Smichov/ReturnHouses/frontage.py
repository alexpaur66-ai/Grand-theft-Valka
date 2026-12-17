"""View band of the 652 m Anděl return for the Distance return-façade rule (tasks 455–457).

`Architecture/distance_return.py` gives every Distance-pack plot that touches
its frontage area the return-street façade: level storeys, windows only where
the sill clears the local grade, a masonry foot that follows the slope, and a
daylight basement on the downhill side. The installer unions this band into
that area, so the same tested rule reaches the plots along the new return.
Plot outlines, heights and wall collision rows are not changed.

The band is the pinned road and footway of AndelReturn route 1 (`path.geojson`,
commit 9ee85cd) widened by the same 15 m VIEW_DEPTH.
"""
import json
from pathlib import Path

from shapely import union_all
from shapely.geometry import shape

HERE = Path(__file__).resolve().parent
VIEW_DEPTH = 15.0
# Left to their own packets, so this band never restyles them.
# 35184421442819: OSM way 49353987, the Svornosti / Jindřicha Plachty corner,
# chosen by 458–460 PlachtyCorner (issue #7 comment 7799629694).
LEAVE = {'35184421442819': '458–460 PlachtyCorner'}


def return_frontage():
    data = json.loads((HERE / 'path.geojson').read_text(encoding='utf-8'))
    paved = [shape(f['geometry']) for f in data['features'] if f['properties']['kind'] in ('road', 'footway', 'stone')]
    band = union_all(paved).buffer(VIEW_DEPTH)
    sites = json.loads((HERE.parents[1] / 'Architecture/distance-sites.json').read_text(encoding='utf-8'))
    from shapely.geometry import Polygon
    for r in sites:
        if r['id'] in LEAVE:
            band = band.difference(Polygon([r['outline'][i:i + 2] for i in range(0, len(r['outline']), 2)]).buffer(.05))
    return band


def measured_tops():
    """Measured roof tops (heights.json `lead` rows) for the plots the band promotes."""
    from shapely.geometry import Polygon
    ledger = json.loads((HERE / 'ledger.json').read_text(encoding='utf-8'))['rows']
    rows = json.loads((HERE / 'heights.json').read_text(encoding='utf-8'))['rows']
    promoted = {r['id'] for r in ledger if r['action'] == 'promote'}
    return {r['target_id']: float(r['top_m']) for r in rows
            if r['target_id'] in promoted and r['status'] == 'lead' and r['top_m']}


_TOPS = None


def measured_height(ident, fallback):
    """Use the measured roof top for a promoted plot; otherwise keep the Distance estimate."""
    global _TOPS
    if _TOPS is None:
        _TOPS = measured_tops()
    return _TOPS.get(ident, fallback)
