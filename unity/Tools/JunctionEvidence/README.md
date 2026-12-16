# Junction evidence (task 25)

OpenStreetMap evidence for traffic signals, signed crossings, lane counts and turn restrictions at four junctions of the Anděl to Pod Děvínem drive, compared with what the baked street mesh was built from. It is evidence for later work on the junction art and traffic. It changes no geometry, scene or runtime file, and it is **not navigation advice**: nothing here says how a vehicle may legally move.

**© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)**, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Every table and `osm-extract.json` is a derived database. Keep this credit and the licence link with any copy, and share alike if you redistribute a modified database.

## The four junctions

Positions are metres from Anděl (+X east, +Z north, same frame as `../Smichov/data/projection.py`). Each site is centred on a node of the game route and reports mapped features and ways within the radius.

| Site id | Where | Centre (x, z) | Radius |
| --- | --- | --- | ---: |
| `andel-turn` | Plzeňská turning into Radlická (route 208 to 231 m) | −208, −22 | 55 m |
| `krizova` | Radlická becoming Křížová, route node 21600009 (1271 m) | 109.2, −1008.2 | 60 m |
| `kroupova` | Kroupova meeting Pod Děvínem, route node 26782535 (2644 m) | −221.6, −1876.3 | 45 m |
| `top-pod-devinem` | Route end node 26782302 (3199 m), where K Závěrce and U Starého židovského hřbitova meet Pod Děvínem | −163.8, −1567.5 | 45 m |

"Top junction of Pod Děvínem" is read as the route's end node. The route has no junction beyond it. The Kroupova centre is the position stored in the game route; see the disagreement below.

## Files

| File | Contents |
| --- | --- |
| `osm-extract.json` | The OSM snapshot everything else is built from: 622 nodes, 100 highway ways and 4 restriction relations, each with its version and timestamp. Dropped on purpose: user names and ids, changesets, histories, addresses, railway ways, `source*`, `note*`, `name:*` and similar tags. |
| `signals-and-crossings.csv` | 43 rows. `highway=traffic_signals` nodes, `highway=crossing` nodes and `footway=crossing` ways, with signal direction, marking, button, island and tactile tags, position, and whether the mesh has the same feature. |
| `lanes-and-ways.csv` | 46 rows. Every vehicle way in range with `lanes`, `lanes:forward/backward`, `turn:lanes`, `oneway`, `maxspeed`, access tags and embedded tram lanes, whether it is a route way, the route's direction against its `oneway`, and the mesh carriageway it matches. |
| `turn-restrictions.csv` | 4 restriction relations with from, via and to ids, position, and whether the route uses that from and to. |
| `mesh-disagreements.csv` | 29 rows listing each place where OSM and the mesh differ, or where the mesh has no model for the OSM evidence. |
| `junction_geo.py`, `build_evidence.py`, `fetch_osm.py`, `test_junction_evidence.py` | Tools. Standard library only. |

## What the snapshot is

Live OpenStreetMap API 0.6 reads (`/map` once per site and `/relation/ID/full` once per restriction), served by `openstreetmap-cgimap 2.1.1` on **16 December 2026 between 04:16:46 and 04:17:07 UTC** (HTTP `Date` headers, in `osm-extract.json`). No replication sequence number was read, so the snapshot is identified by those times and by each element's version and timestamp. The newest element in the tables was last edited 2026-11-27.

The mesh was baked from the Protomaps build of 7 October 2026 (OSM replication time 2026-10-07T04:00:00Z). OSM edits made after that moment can show up below as differences. They are marked as such and are not mesh errors.

## Findings

**Anděl turn.** Four signal nodes: 1249876221 (−214.4, 0.0), 1825290979 (−229.2, −29.2), 1825290980 (−183.5, −13.5) and 5395820612 (−200.0, −43.0), all tagged `traffic_signals:direction=forward`. Ten signalled crossings (six nodes, four ways) and two marked crossings without signals (node 1431536509 and way 1425759652, `crossing=uncontrolled`). All twelve carry `crossing:markings=zebra`. Plzeňská on the approach has `lanes=3` with `turn:lanes=left|through;right|right` (ways 109084452 and 259732408). The route's own Plzeňská ways have `lanes=1`. Radlická has `lanes=2` and `turn:lanes=through|through`, or `through|through;right` (way 131584577) and `sharp_left|left;right` (way 963784893). Relation 7997940 (only_straight_on, except bicycle and psv, Radlická way 559451495 to way 559451494) has no via member, so it is not a valid restriction under the OSM schema and the table places it at the node its two ways share.

**Křížová.** Nine signal nodes, all `traffic_signals:direction=forward`, and sixteen signalled crossings (nine nodes, seven ways). Eleven of the sixteen have `button_operated=yes`. Eight carry `traffic_signals:sound=yes`, one `no`, and seven have no sound tag. One crossing node (4935314635) is tagged `crossing:markings=no`, `crossing:signals=no`. Radlická approaches with `lanes=2`, and `lanes=3` (`through|through|right`) on way 294629532. The route's Křížová way 4076985 has `lanes=2`. Three only_straight_on relations share via node 21600009; the route moves from Radlická way 294629531 to Křížová way 4076985, which is the movement relation 8335389 requires. The other two (8335390 and 8335391) are between ways the route does not use. The Mrázovka tunnel (ways 863265332 and 863265334, `layer=-2` and `-1`) passes below and is listed but not matched to the mesh.

**Kroupova.** No signals, crossings, signs or restrictions are mapped within 45 m. Ways 27112775, 591282879 (Pod Děvínem) and 1475113266 (Kroupova) are `highway=residential`, `oneway=yes`, `maxspeed=30`, with no `lanes` tag.

**Top of Pod Děvínem.** No signals, signs or restrictions. One crossing node (3914275274, 37 m from the centre) is tagged `crossing:markings=no`, `crossing:signals=no`. The six ways are `highway=residential` and none has a `lanes` tag. Most are `oneway=yes` and `motor_vehicle=destination`.

Absence of a tag is not evidence that the street has no signal, marking or restriction: it only means nobody mapped it, or mapped it elsewhere.

[See how both Kroupova alignments fit the rendered street and the tyre contact model.](Kroupova.md) The newer line would cross about seven metres of pavement and grass. This comparison is separate from the van stopping farther along Kroupova, near K Závěrce.

## Differences from the inputs used to build the streets

All 43 mapped signal and crossing features have a counterpart in the road or furniture data. The largest offset in this comparison is 0.09 m. The comparison matches nodes by ID and crossing ways within a metre of an input crossing line. It cannot verify the placement of an individual pole or a road marking in the player.

The [differences table](mesh-disagreements.csv) also checks the route, lane counts and restrictions.

| Kind | Rows | Meaning |
| --- | ---: | --- |
| `route_node_moved` | 3 | At Kroupova the live OSM positions of three route nodes differ from the positions baked into `route.csv`: node 26782535 by **15.04 m**, node 1997004989 by 5.04 m and node 638320958 by 0.83 m. All three were edited 2026-11-04, after the mesh snapshot. The route's own Kroupova junction node is therefore about 15 m from where OSM places it today. Which position matches the street on the ground is not verified. |
| `way_geometry_differs` | 2 | The same change seen from the ways (27112775 and 591282879), up to 8.82 m from the mesh road line. |
| `lane_count_vs_mesh_width` | 16 | Mesh carriageway width comes from road class only (`width()` in `../Smichov/surfaces.py`). Where OSM gives `lanes`, width per lane falls outside the screening range of 2.5 to 4.5 m: 2.35 m per lane where `lanes=3` on a 7.04 m carriageway, and 5.8 to 7.04 m per lane where `lanes=1`. These two numbers are screening values chosen for this table, not a standard. |
| `restriction_not_modelled` | 4 | The mesh and traffic data contain no turn restrictions. |
| `restriction_without_via` | 1 | Relation 7997940, see above. |
| `route_runs_against_oneway` | 3 | The route follows ways 27112775 (Kroupova), 27112773 and 531935381 (top) opposite to their `oneway=yes`. This is the known behaviour described in `../Smichov/data/ROADS.md`. |

Three ways in range were edited after the snapshot: 1475113266 and 27112775 (both 2026-11-04, Kroupova) and 620366128 (Křížová, 2026-11-27). Way 591282879 was not itself edited after the snapshot but shares the moved node 26782535, so it also sits 8.82 m from the mesh road line.

## Uncertainties

- OSM is community data. Positions are stored to about 1 cm but their accuracy on the ground is not measured here, and no ground survey or photograph was used.
- A `highway=traffic_signals` node marks a signal on a way, often near the stop line. It is not a pole position, and no phases, timings or lamp counts are known. `traffic_signals:direction=forward` says which way along the OSM way the signal faces.
- Lane counts and `turn:lanes` are only what a mapper typed. Where `lanes` is empty the table leaves it empty and does not guess. Parked cars, tram lanes and painted widths are not counted.
- Turn restrictions are those mapped as relations. Signed bans without a relation, conditional restrictions and time-limited rules were not searched for. The restriction relations seen in the wider first read but outside 1.5 times the site radius (18257712 and 18257714 about 120 m north of the Anděl centre, and 7413746, 8513580 and 8513581 about 118 m south of Křížová) are not in the table.
- Tram signals, tram level crossings, switches and overhead fittings (`railway=*`) are task 26 and are excluded here.
- The mesh comparison uses `furniture.json`, `roads.json` and `route.csv` as they are on this branch. It does not read the baked `.bytes` files, so a change made after those inputs, such as the grading or ground bakes, is not seen.
- The offline Python checks run in CI. They compare the tables and their inputs without starting Unity or making network requests.

## Run

```sh
python3 -I unity/Tools/JunctionEvidence/test_junction_evidence.py
python3 -I unity/Tools/JunctionEvidence/build_evidence.py --check   # CSVs match osm-extract.json and the mesh inputs
python3 -I unity/Tools/JunctionEvidence/build_evidence.py --summary # route nodes moved, per site
python3 -I unity/Tools/JunctionEvidence/fetch_osm.py --out /tmp/new.json  # needs network; refreshes the snapshot
```

To refresh, run `fetch_osm.py` without `--out`, then `build_evidence.py`, and review the new `mesh-disagreements.csv` before committing. Reads are polite: one `/map` call per site and one call per restriction relation, one second apart, with a generic user-agent and no account.
