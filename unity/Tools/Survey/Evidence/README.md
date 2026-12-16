# Building evidence (OSM tags for the 104 hillside targets)

`building-evidence.csv` has one row per target in `../targets.csv`. Join key: `target_id` = `id` in `targets.csv` = 2^45 + OSM way ID.

Columns: `target_id`, `way_id`, `source_url` (canonical https way URL), `status` (`alive` or `deleted`), `snapshot_date`, `building` (OSM `building=`), `levels` (`building:levels`), `roof_shape` (`roof:shape`), `roof_levels` (`roof:levels`), `review_note`. An empty field means the tag was absent (unknown), not zero.

Source: OpenStreetMap API 0.6 way reads (`/api/0.6/way/ID.json`), one per way, taken 2026-12-16 around 01:45 UTC. 102 ways alive, 2 deleted.

Review needed: ways 50215492 (target 35184422304324) and 50215485 (target 35184422304317) were deleted in OSM on 2026-11-04 (HTTP 410). Their rows have status `deleted`, no tags and a review note. Do not treat them as current buildings.

Garages: the 33 rows with `building=garage` are exactly the way IDs in `../garages.csv` on main (checked by the tests; the deleted way 50215485 is not among them).

Excluded on purpose: addresses, user names, edit histories, other tags, geometry. Tags are evidence of OSM mapping, not a verified match of a specific house.

Licence: © OpenStreetMap contributors, Open Database Licence (ODbL) 1.0, https://www.openstreetmap.org/copyright . Reuse needs this attribution; derived databases stay under ODbL.
