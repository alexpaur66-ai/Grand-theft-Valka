# Source and licence

**Geometry:** the outlines of OpenStreetMap ways 691407480, 931718299, 1361268404, 1477394989 and 237686866 (`amenity=parking`), downloaded on 2026-12-19 from `https://api.openstreetmap.org/api/0.6/way/<id>/full.json`. Versions and timestamps are in `lots.json` (way 1477394989 was last edited 2026-12-11). Coordinates are converted to district metres with `Smichov/data/projection.py`.

**Licence:** Open Database Licence 1.0, **(c) OpenStreetMap contributors**, <https://www.openstreetmap.org/copyright>. This derived data (`lots.json`, `bays.json`) keeps that attribution. The repository already carries the OpenStreetMap credit in `unity/Notices/CREDITS.txt` for the street network; no new credit line is needed there (CREDITS.txt is held by #382 and #384, so it is not edited here).

**What is measured, estimated and design**

| Item | Label |
| --- | --- |
| Lot outlines, `capacity`, `orientation`, `access` tags | measured (as mapped by OSM contributors; positions are a few metres at best) |
| Layout of 931718299 (nose-in) | estimated, from capacity 6 on a 15 m edge |
| Layout of 237686866 (nose-in) | estimated, from its width compared with two mapped strips |
| Layout of 691407480 and 1477394989 | design |
| Which way each car faces | design, from a stated rule |
| Body style of every car | design |
| Whether the area is really paved, or its surface in the real world | unknown. OSM only says `parking=surface` for one lot |
| Terrain slope under the lots | game model (smoothed height field), not measured on the street |
