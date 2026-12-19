# Source and credit

- **Data:** City of Prague open data, layer `OPK_CUR_OPK_SMZ_VP_B` (shared greenery data, points), catalogue item 802a43db41474d4db5789ef5a47f2985, catalogue licence CC BY. Credit line: „Datový podklad © IPR Praha“.
- **Fetched:** 2026-12-19 (packet 24 research), box lon 14.3978–14.4085, lat 50.0526–50.0737. `ipr_greenery_points.csv` is that extract: `lon, lat, kod_vp`, 1,822 rows.
- **Measured:** the positions, and the type code. Code 71 (1,756 rows) is a tree. Codes 51 (53) and 101 (13) are not decoded, so they are not planted.
- **Unknown:** species, height, crown size, planting year. None is in the data. The sizes and species in `placements.csv` are marked `design` (the generator in `foliage.py` chooses them at bake time).
- **Estimated:** the 2 m duplicate radius against OSM trees and the clearances (copied from `foliage.siting()`), which are design choices, not measurements.
- OSM trees (188, ODbL) keep priority; an IPR point within 2 m of one is a duplicate and is skipped.
