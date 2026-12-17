# Return route markings (tasks 461–463)

![Plan: grey carriageway and pale footway of the pinned 652 m return, white zebra footprints, red street plates, blue one-way entry and dark red no-entry posts (optional layer), black the corner sweep path](plan.png)

A small, evidence-led sign and marking layer for the legal Anděl return of #324 (Na Bělidle → Staropramenná → Vrázova → Svornosti → Jindřicha Plachty → Nádražní). It reads the route contract from the pinned #324 head and adds only what open data supports. New files only; nothing is installed, baked or run in Unity.

## What it places

| Item | Count | Evidence | Design choices |
| --- | ---: | --- | --- |
| Street name plates | 5 | OSM `name` of each leg the driver turns into: Staropramenná, Vrázova, Svornosti, Jindřicha Plachty, Nádražní | The existing red enamel plate of `fixtures.py` on a post 0.75 m beyond the carriageway edge, ≥7 m into the new street, facing traffic on it |
| Zebra crossings | 9 | OSM nodes on a route leg with `highway=crossing` and `crossing=zebra` or `crossing:markings=zebra` | Bars exactly as `markings.crossing_stripes` (0.51 m × 3.60 m, about 1 m pitch) across the pinned carriageway |
| Stop lines | 0 | No `highway=stop`, `give_way` or `traffic_signals` node is mapped on the legs | A stop line would assert a rule the data does not show |
| One-way entry (IP 4b) and no-entry (B 2) | 5 + 5 | `oneway=yes` on every leg | **Off by default** (`install.py --regulatory`). They rest on OSM tags alone, not on a sign survey |
| Lidická busway (992638337) and destination-only way (992638336) | — | #324 `routes.json` | No sign and no item; listed as navigation exclusions in `layout.json` |

Also recorded, not marked: two tram level crossings on Nádražní (nodes 7806115604, 7806115605; rails are drawn by `markings.py` from the tram layer), `maxspeed=30` zones and `parking:both=separate` (no parking-limit signs, as the limits are not mapped). `lit=yes` is mapped on Na Bělidle, Svornosti, Jindřicha Plachty and Nádražní, not on Staropramenná or Vrázova.

Positions are a search: from the design station the post moves along the leg in 0.5 m steps until it is on the pinned footway, ≥0.5 m from the carriageway, outside every zebra landing (zebra + 1.5 m onto the footway) and ≥2 m from other posts.

## Checks (`results.json`)

`checks.py` (about 1 s). Plan geometry, pinned DMR 5G profile, OSM building outlines (geometry only) within 40 m.

- **Placement:** all 15 posts on the footway, 0.746–0.755 m from the carriageway, outside zebra landings (closest 0.166 m), at least 1.999 m apart (search minimum 2 m). No failures in the default layer.
- **Zebras:** all 9 pass. 97.7–99.97 % of each footprint lies on the pinned carriageway (the rest is trimmed by `markings.py`'s road mask), no overlaps, nearest tram crossing 5.46 m (Nádražní, node 5216366052). The Na Bělidle zebra (7806104772) is 93.8 % on sett, as OSM maps it. Grades under the zebras −2.46 … +6.71 %.
- **Slope fit:** a straight 3.6 m bar would sag up to 30.96 mm from the lidar profile (339038077, 15.6 mm at Nádražní). `markings.py` projects paint onto the ground triangles (`PavedFaces`), so bars follow the ground; this number is the curvature the street mesh must carry.
- **Front face from the approach:** driver eye 0.361 m left of the centreline (saloon contract), at 30, 20 and 10 m before each plate along the route. Incidence ≤75° counts as readable. Every plate is readable and unblocked from 10 m (incidence 6.0–45.2°) and from 20 m (29.4–68.4°); at 30 m two are blocked by mapped buildings (Staropramenná, Nádražní) and Vrázova is edge-on (75.9°).
- **Night contrast:** relative luminance ratio white/red plate 6.23, IP 4b white/blue 7.82, B 2 white/red 5.84. Light scales both colours, so the ratio holds under lamps or headlights; retroreflection is not modelled.
- **Saloon at the corners:** kinematic bicycle (not DriveModel), pure pursuit on the pinned centreline, 4 m/s, wheelbase 2.42 m, 24° lock, traffic box 0.90 × 2.15 m half-sizes. Nearest plate post 0.926 m (Vrázova, s 154.5); nearest optional sign post 1.776 m. **Finding:** the lock saturates at 24° and the box runs up to 1.402 m beyond the pinned carriageway at s 84.8 (Na Bělidle → Staropramenná right turn), so that corner is tighter than this car can follow on the centreline. For 452–454 and 470–472.
- **Real markings bake (scratch):** on a copy of main `cdf4b6a` with #324's installer and this installer applied, `markings.markings()` keeps its 13 route crossings and shows all 9 return zebras (6 bars each, 98.59 m² of paint). Without #324's road surface the same run leaves 0 m² (the road mask clips them), so install after the route surface.

Not run: `fixtures.py` (the DejaVu Sans Condensed Bold font it needs is not in this container), a Unity editor or player, the production DriveModel replay, an occlusion test against trees, poles or parked cars.

## Run

Python 3 with NumPy and Shapely 2.x; Pillow for `plan.py`. The pinned #324 files are read from git (`git fetch origin 9ee85cdb84f1da1e83e0dce709e3aa67d7d9913d`); `PINNED.json` holds their SHA-256.

```sh
cd unity/Tools/Smichov/ReturnMarkings
python3 -B pinned.py                 # verify the pin
python3 -B return_markings.py --check
python3 -B checks.py --check
python3 -I -B -m unittest discover -s . -p 'test_*.py'
python3 -B plan.py
```

Refresh the evidence (optional): download the two API boxes named in `sample_osm.py`, then `python3 -I sample_osm.py south.osm north.osm`.

## Integration (`install.py`, not applied)

Two anchored edits, each must match exactly once; dry run by default; a second run and CRLF are refused.

- `Smichov/fixtures.py` `main()`: before `world.validate()`, `place_signs(world, regulatory=False)` puts the 5 plates (15 posts with `--regulatory`) at the pinned positions with `elevation()+CURB`, one 0.049 m collision row each, through the existing `Mesh.plate` and `Labels.street`.
- `Smichov/markings.py` `markings()`: after `lane_stripes(...)`, `add_return_zebras(paint)` adds the bars before `trim_overlaps()`, so they are clipped like every other crossing.

```sh
python3 -B unity/Tools/Smichov/ReturnMarkings/install.py --apply   # after #324 / 452–454 surfaces
python3 unity/Tools/Smichov/street.py                               # markings are baked with the street
python3 unity/Tools/Smichov/fixtures.py --font <DejaVuSansCondensed-Bold.ttf>
```

Expected: `markings` prints the same "13 route crossings" line; `Fixtures.bytes` gains 5 plate assemblies and `fixture-collisions.json` 5 rows; `Streets.txt` already has none of these names unless `StreetNames/build.py` is extended (not done here).

## Still needed

- Ground: plates use `elevation()`; until 452–454 regrades this area, posts stand on the old district terrain, which #314 measured up to 2.03 m above the lidar.
- If #324's contract moves (the join fixes in progress), refresh `PINNED.json`, rerun `return_markings.py` and `checks.py`.
- Field check of real plates, one-way signs, zebra positions and any signs at the Lidická busway.
- Street-name lookup (`StreetNames`) and navigation (464–466) are separate.

## Sources and licences

- Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/): `osm-evidence.json` (retrieved 2026-12-17 08:12 UTC, tag allowlist, no contributor fields) and everything derived from it (`layout.json`, `results.json`, `plan.png`).
- Route contract and DMR 5G profile: #324 (`agent/449-andel-return`, pinned `9ee85cd`), read via git, not copied. ČÚZK DMR 5G sheet PRAH72 as credited there.
- Sign drawings (IP 4b, B 2) are original simple drawings in `return_markings.py`; plates reuse `fixtures.py`'s original enamel design.
