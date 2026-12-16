# Anděl to Pod Děvínem

A geographic reference for a free drive in Smíchov, Prague 5. The route follows 3,198.88 metres of connected mapped ways. It starts at the east end of Plzeňská near Anděl, turns onto Radlická, carries on down Křížová, climbs Na Konvářce and follows Pod Děvínem to K Závěrce. The route ends on the **street** Pod Děvínem. The transit stop of the same name lies farther south on Křížová.

## Street data and attribution

**© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)**. The spatial extracts and route tables are available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Keep this credit and a link to the openly accessible route data with any public map or game based on it. If distributing a modified database, include the corresponding ODbL notice and an accessible machine-readable copy or the changes needed to recreate it. The game code, audio and artwork are separate works.

The source is [Prague Street Tracker's public extract](https://github.com/krystofskala/prague-tracking/blob/7d57d4bb87211c3514802fc505affb4e7d49e40a/App/Resources/prague_streets.json) from [14 October 2026](https://github.com/krystofskala/prague-tracking/commit/9b165c6e18a0ff8432250db5b39ff46f94799817). The [extraction procedure](https://github.com/krystofskala/prague-tracking/blob/7d57d4bb87211c3514802fc505affb4e7d49e40a/Scripts/fetch_prague_streets.sh) identifies named OpenStreetMap ways, reduces their tags to names, and rounds longitude and latitude to six decimals. Only OSM data was used. Source file SHA-256 is `1b625b3b3d8f214cf67908ea8b9ad533c3fddb53cad6edc7ca98920d43a4d0f8`.

The selected sequence uses 33 ways. Endpoint IDs match exactly at every join. Numbered points run from OSM node [10265505192](https://www.openstreetmap.org/node/10265505192) through [26730724](https://www.openstreetmap.org/node/26730724) to [26782302](https://www.openstreetmap.org/node/26782302). The route retains all 183 unique nodes in traversal order. Czech names preserve diacritics. Nonbreaking spaces in names are normalized to regular spaces.

| File | Contents |
| --- | --- |
| `route.csv` | One row per node. `s_m` records distance along the unsmoothed line. `osm_way_id` and `street` refer to the outgoing segment, except at the last node where they refer to the incoming segment. Heading is clockwise from north. |
| `route.geojson` | The 33 original way polylines in route order, WGS 84 longitude and latitude. A reversed flag records changes in traversal order. |
| `junctions.json` | Eighteen records including endpoints, changes of street and named connections. Twenty-two outgoing arms include bearings and points in metres. Only arms sharing an actual OSM node were counted. Each follows up to the next way end or the first node beyond 80 m. |
| `branches.geojson` | Arms from the junction table in WGS 84. |
| `corridor.geojson` | Named ways in the route bounding box plus a 120 m apron. One point may lie outside at each clipped end. Footways and steps may be included. |

The local plane is tangent to WGS 84 at **14.403841° E, 50.072006° N**. Convert both coordinates and the origin to Earth-centred Cartesian coordinates at zero ellipsoid height, subtract the origin, then take dot products with the local east and north unit vectors. Unity X is east, Z is north, in metres. The OSM extract has **no elevations**. In the unmodified horizontal CSV, `y` is a zero placeholder. If terrain is added separately, document its source and vertical convention.

## What the alignments establish

| Distance from Anděl | Mapped feature |
| --- | --- |
| 0–215 m | Westbound along the northern side of Plzeňská at Anděl, crossing the vicinity of Stroupežnického. |
| 215–1,271 m | Left at Radlická, past Ostrovského and Bieblova. The selected line follows one side of a divided road. |
| 1,271–2,068 m | Křížová heading south, with a gentle curve. |
| 2,068–2,427 m | Right into Na Konvářce, including the tight return bend around 2,300 m. |
| 2,427–2,644 m | Right into Pod Děvínem, crossing Pod Závěrkou and approaching Kroupova. |
| 2,644–3,199 m | Follow Pod Děvínem past Pod Kesnerkou, Kesnerka and Koulka to K Závěrce and U Starého židovského hřbitova. |

This is a **game route**. Travel permissions, one-way signs, curb widths, gradients, building lines, grade separations and traffic signals are absent from this extract. The Anděl approach includes the tram and pedestrian area, and the uphill section includes streets with directional restrictions. The route should never be offered as real-world driving instructions. The street data is modern and does not establish a historic alignment for the game's 1970s setting.

## Independent transit check

The [Prague public transport extract](https://github.com/scabodi/thesis/tree/dc0eec23a778821f9c2af440c0dc43a0c8ddd5b8/data/prague) by Rainer Kujala, Christoffer Weckström and Richard Darst carries a [CC0 1.0 dedication](https://github.com/scabodi/thesis/blob/dc0eec23a778821f9c2af440c0dc43a0c8ddd5b8/data/prague/license.txt). The archived timetable is for December 2016. GTFS positions are nominal service locations. They do not measure track gauge, platform edges or sign positions.

The 52 consecutive points at indices 4–55 on bus 231, GTFS shape 922, fall within 8.25 m of the selected line from approximately 662 m to 2,638 m. This checks most of the southern approach and the first part of Pod Děvínem. The bus then turned onto Kroupova. It traversed the final stretch of Pod Děvínem from K Závěrce to Kesnerka in the opposite direction. Tram shapes 103 and 147 corroborate the Plzeňská and southern Radlická corridors. Distinct from the OSM line, dated stop data and route checks are supplied in `transit.json` when included. In that file, `s_m` and lateral offsets are derived from the OSM alignment. A positive offset is to the right in route order.
