# Hillside garages (tasks #3, #7)

`garages.csv` lists the targets in `targets.csv` whose matched OpenStreetMap way carries the explicit tag `building=garage` or `building=garages`. Columns: `id` (target string ID), `way_id` (numeric OSM way), `building` (exact tag value), `source_url` (`https://www.openstreetmap.org/way/<way_id>`), `checked_on` (ISO date the evidence was inspected).

## Result

33 of 104 targets: zone A 15, zone B 6, zone C 12. All 33 carry `building=garage`. No way carries `building=garages`. Examples: `35184538896345` (way 166807513, A), `35184422304258` (way 50215426, B), `35184422304287` (way 50215455, C).

## Source and licence

- Spatial data and tags are (c) OpenStreetMap contributors, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The rows are derived records and stay under ODbL.
- Snapshot: the one OpenStreetMap API download (bounding box 14.4000,50.0538,14.4054,50.0585) taken 2026-12-16 and recorded in `NOTES.md` (survey for #3, PR #6). That download is not committed. This task did not reach openstreetmap.org (the survey proxy refuses the host), so it did not re-download the tags. It used the published notes, which list `building=` for every way without a usable roof or level tag.
- `checked_on` is 2026-12-16, the date of the snapshot and of this inspection of the notes.

## Matching method

1. Each row was read from the "Targets with no usable tag" list in `NOTES.md`, keeping entries whose value is `garage` or `garages`.
2. Every ID satisfies ID = 2^45 + way ID (the rule tested in `NOTES.md`).
3. Each ID exists once in `targets.csv`, and its zone and distance match the notes.
4. The cited-ways table in `NOTES.md` has no garage entries (those are house, residential, terrace).

## Not classified

- 71 targets are not listed. In the notes their `building` value is `house`, `residential`, `terrace`, `yes` or `industrial`, or the notes give none (the 12 doubtful-levels ways). Only explicit `garage`/`garages` tags count, so they were skipped without guessing.
- Two deleted ways (`35184422304324`, `35184422304317`) have no current tag and are skipped.
- `building=garage` is a mapped tag only. No photograph was checked, so how a given garage looks (door position, whether it fronts the road) is unverified.
