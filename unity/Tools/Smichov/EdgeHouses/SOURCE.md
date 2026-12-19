# Sources and credit lines

Nothing in this folder is a photograph or a copy of a third-party model. Credit text for `unity/Notices/CREDITS.txt` is listed here for the integration officer to merge (the credits file is held by other pull requests).

| Data | Where | Licence | Exact credit line |
| --- | --- | --- | --- |
| Building outlines, ids and tags in `osm-ways.json`, `edge-houses.json`, `targets.csv` | OpenStreetMap API 0.6 (`ways.json`, `nodes.json`), fetched 2026-12-19 by `edge_houses.py fetch`. Each way's version and timestamp are in the file | ODbL 1.0, https://opendatacommons.org/licenses/odbl/1-0/ | © OpenStreetMap contributors |
| Roof tops and eaves in `edge-tops.csv` | IPR Praha, Budovy 3D, sheet Prah 7-3 (file dated 2023-04-06). https://opendata.geoportalpraha.cz/maps/7e6316e95cfe4f36ae06bbfb687bf34b | CC BY 4.0, https://creativecommons.org/licenses/by/4.0/ | Building heights adapted from IPR Praha • Budovy 3D • data base © IPR Praha • CC BY 4.0. IPR Prague data source. Datový podklad © IPR Praha. |
| Ground under those roofs | ČÚZK, ZABAGED® DMR 5G, sheet PRAH73, release 19 January 2026. https://atom.cuzk.gov.cz/DMR5G-SJTSK/DMR5G-SJTSK.xml | CC BY 4.0 | Ground adapted from ČÚZK, 2026 • ZABAGED® DMR 5G • CC BY 4.0. |
| House numbers (Na Konvářce 1/1753, 2/1732) | OSM address points through `/mnt/project-files/street-survey/houses.csv` (RUIAN address data as mapped in OSM) | ODbL 1.0 | © OpenStreetMap contributors |

The two downloaded sheets stay outside the repository. Their SHA-256 values are the ones in `../../HillHeights/sha256.txt`; `edge_tops.py` refuses any other file.

Changes made: outlines projected to game metres (+X east, +Z north) and rounded to 1 mm; roof faces clipped to the outlines; heights in metres above the median lidar ground on each outline.

## What is measured, estimated, unknown

- **Measured by others, read here:** outlines (OSM), roof tops and eaves (Budovy 3D photogrammetry; every lead here has `model_month` 200908, so the model of these houses is from August 2009 although the sheet file is dated 2023), lidar ground.
- **Estimated here:** tile heights (three metres per mapped level plus two, 0 where no level is mapped, the rule of the building tiles). They only choose the generator's style and pad; a measured top then replaces the height.
- **Unknown:** storey counts, façade colours, doors, roof shapes of every house in `edge-houses.json`. The generator draws them from its seeded rules and they are illustrative. No house is matched to a real property from its footprint alone.
