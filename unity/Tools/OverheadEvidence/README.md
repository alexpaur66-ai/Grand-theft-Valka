# Tram hardware evidence (task 26)

Evidence only. No geometry, scene, runtime, CI or settings edits. Everything here was read from OpenStreetMap on 2026-12-16 at 04:17:49 UTC and compared with the tram path and rails already in this repository. Nothing was seen on site or in imagery, and nothing was measured in a Unity editor or player.

## What is here

| File | What it holds |
| --- | --- |
| [overhead-evidence.csv](overhead-evidence.csv) | 48 observed objects within 20 m of our tracks, in project metres: 3 catenary masts, 4 platform edges, 6 tram stop positions, 19 switches, 16 rail crossings. One row per object, with OSM id, version and edit time, evidence tags, distances to our tracks and a confidence class. |
| [overhead-wire-ways.csv](overhead-wire-ways.csv) | 53 mapped tram ways near the path, with their electrification tags (all `contact_line`, 600 V, frequency 0), and how many metres of each lie within 20 m of the path (3,024.84 m in total, both directions and sidings). |
| [osm-overhead-extract.json](osm-overhead-extract.json) | The small OSM extract both tables are built from: 54 objects, 73 tram ways, 491 node positions, a whitelist of tags, version and timestamp only. Also holds the whole-box counts of every class searched, including the ones that were absent. |
| [overhead.py](overhead.py) | Offline script (standard library) that builds both tables, and with `--check` verifies them and prints the distances to our tracks. |
| [fetch_osm.py](fetch_osm.py) | The one network step: a single `map.json` call for the corridor box that writes the extract. The raw answer (about 6 MB, mostly buildings) is not stored in Git. |
| [test_overhead.py](test_overhead.py) | 22 tests (synthetic geometry, selection, the extract builder, and checks on the committed data). |

## Sources, licence and attribution

- **OpenStreetMap**, API 0.6 `map.json`, one box (west 14.400188, south 50.063342, east 14.405554, north 50.072496), read 2026-12-16T04:17:49Z by `fetch_osm.py`. Data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The extract and both tables are derived from it: keep the attribution and the link to the data with anything distributed. The extract drops user names, user ids and change sets.
- **Our tracks**: [Track.csv](../../Assets/PragueDrive/Resources/Transit/Track.csv), the tram's own path (1,266 samples, 1 m apart), and [tram.json](../Smichov/data/tram.json), every baked tram rail section (75 sections). Both are ODbL-derived, as described in the [tram README](../Tram/README.md#evidence-and-licence).
- **Cross-check for stops**: the 2016 public transport extract in [transit.json](../Smichov/data/transit.json) (Kujala, Weckström, Darst, CC0 1.0). The tram contact box half-width of 1.27 m comes from `StreetTram.cs`; a test fails if that constant changes.
- OSM's own accuracy is not stated for any of these positions. The distances below are consistent with each other, not proof of where the objects stand.

## How to read the table

- `x_m`, `z_m`: metres, +X east, +Z north, origin at the first OSM point on Plzeňská (same plane as `projection.py`). Convert once for Unity. For a platform edge, `x_m,z_m` and `x2_m,z2_m` are the two ends of the edge that faces the track, `extent_m` is its length.
- `track_s_m`, `right_offset_m`: distance along Track.csv and the offset from it; positive offsets are to the right in the tram's travel order. Both are blank for objects whose nearest point on Track.csv is its first or last sample (they lie off its ends).
- `dist_track_m`: distance to the Track.csv path. `dist_baked_rail_m`: distance to the nearest rail in tram.json. `dist_osm_rail_m`: distance to the nearest `railway=tram` way in the extract. Most objects belong to a neighbouring track, not the tram's own path, which is why the first can be large while the others are about zero.
- `confidence`: `mapped-point` is a node someone tagged with that feature, `mapped-area-edge` is an edge of a mapped polygon picked by the script, `derived-topology` would be a junction found only by counting tram ways at a node. None of the 48 rows is the last kind: every node where three or more tram way segments meet is already a tagged switch.
- A row is in the table when it lies within 20 m of Track.csv or of a baked rail.

## What was found

- **Support poles.** Only three nodes tagged `power=catenary_mast` exist in the whole box, all added 2025-09-26 at version 1, on Radlická at track s 498, 542 and 611 m. They stand 8.4 to 10.1 m from the nearest mapped rail and 10.1 to 15.0 m from our path (two to its right, one to its left). No type, height, owner or position source is tagged, so these are single mapped points of unknown accuracy, not a survey of the poles. The two other `support=*` nodes in the box are clocks, and are not tram hardware.
- **Platform edges.** Four tram platform polygons (refs A, B, C, D) are mapped at Anděl. The edge facing the track runs 64 to 89 m. The closest approach of each edge to our path is A 1.40 m, B 4.70 m, C 4.56 m and D 1.52 m. Beside the tram's 1.27 m half-width contact box that leaves 0.13 m at A and 0.25 m at D, against 3.4 m at B and 3.3 m at C. The polygons are drawn outlines (`source=Bing` or `Bing;cuzk`), and no platform height or kerb height is tagged, so treat the 0.13 m and 0.25 m clearances as a prompt to look in the game, not as a measured fact about the street.
- **Stops.** Six `railway=tram_stop` positions fall in the corridor. Four (`U1040Z1P` to `U1040Z4P`, Anděl) lie on or beside the path at s 1,042 to 1,240 m, within 3.6 m of Track.csv. The 2016 CC0 extract places `U1040Z1` 3.1 m and `U1040Z2` 4.0 m from the OSM positions; `U1040Z3` and `U1040Z4` are not in transit.json. The two Křížová positions lie beyond the start of the path (68 m and 102 m from Track.csv's first sample), and have no station number.
- **Rail junctions.** 19 `railway=switch` nodes and 16 `railway=railway_crossing` nodes fall in the corridor. All 19 switches have exactly three tram way segments meeting at them, 18 carry a `survey:date` of 2025-09-19 or 2025-09-20 (a mapper's claim, not checked), and eight are tagged `railway:switch:electric=yes`. That tag describes how the points are moved, not the overhead wire. Seven switches and one crossing sit within 1 m of Track.csv. Fifteen of the 16 crossings have four tram segments meeting; node 5638532603 (Radlická, s 496) has only two, so it is not a tram-on-tram crossing in this data. Nodes sit on mapped OSM ways to within 0.02 m, and within 0.38 m of the baked rails.
- **Overhead wire.** All 76 mapped `railway=tram` ways in the box are tagged `electrified=contact_line`. The 53 within reach of the path are all `voltage=600`, `frequency=0`. That is the only overhead information that is mapped.

## Gaps (searched and not found, or not mappable from this source)

Counts are for the whole box above, not only the corridor.

- No `power=pole`, `power=tower`, `man_made=pole` or `man_made=mast` nodes, and no `railway=buffer_stop`. The only object whose tags name catenary, line attachment, insulator, suspension, span wire, overhead, feeder or rosette is the three masts.
- No wall rosettes, span wires, section insulators, feeders, wire height, or wire stagger. The wire height in Track.csv is a project estimate, not a mapped observation.
- No pole on Plzeňská, around the Anděl stops or on the southern Radlická is mapped. A tram line of this length will have many more supports than three, so the table lists what has been mapped, not what stands there.
- No platform height, kerb height or tactile strip geometry; platform outlines come from imagery tracing and the mapper's own sources.
- No rail geometry finer than the OSM way: no frog, check rail or crossing angle, and no gauge other than the `gauge=1435` tag.
- Railway signals (`railway=signal`, 18 in the box) were counted but are not tram hardware in the sense of this task and are not in the table.
- No imagery, photographs or ground survey was consulted. Candidate Anděl photographs are listed in [view-references.csv](../Architecture/References/view-references.csv); their licence and viewing direction need separate checking before any is used for hardware detail.
- The 20 m corridor and the choice of the platform edge are decisions of this script. A different radius changes the row set.

## Rebuild and check

Python 3 standard library only. Run from the repository root.

```sh
python3 -I unity/Tools/OverheadEvidence/overhead.py --check      # verify the committed tables, print distances
python3 -I unity/Tools/OverheadEvidence/overhead.py              # rewrite the tables from the extract
python3 -I -B -m unittest discover -s unity/Tools/OverheadEvidence -p 'test_*.py'
```

To refresh the extract, run `python3 -I unity/Tools/OverheadEvidence/fetch_osm.py --raw-out /tmp/osm-map.json` once (set `SSL_CERT_FILE` if the environment needs its own CA file), then rebuild the tables. Keep the raw file outside Git. Mappers change OSM daily, so a refreshed extract will differ.

The continuous integration workflow does not run these tests; CI was out of scope for this task.
