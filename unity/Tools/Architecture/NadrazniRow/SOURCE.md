# Sources and credit: Nádražní south frontage

## Credit line (use as written wherever this data is shown)

Datový podklad © přispěvatelé OpenStreetMap, ODbL 1.0 (https://www.openstreetmap.org/copyright).
In English: Contains data © OpenStreetMap contributors, ODbL 1.0.

## What came from where

| Data | Source | Licence | Used for |
| --- | --- | --- | --- |
| Building footprint, ring edge 12 (69.6 m) | `../andel.json`: OSM ways 30636703, 30636704 and eight building:part ways, Protomaps extract 2026-10-07 | ODbL 1.0 | Edge length and direction; U and V in every table |
| Six OSM nodes (ids in `osm-snapshot.json`) | `https://api.openstreetmap.org/api/0.6/nodes?nodes=...`, fetched 2026-12-19 | ODbL 1.0 | Tenant category and cuisine, position along the edge |
| Tangent frame | `../../Smichov/data/projection.py`, origin 14.403841 E, 50.072006 N | repo code | Longitude/latitude to game X, Z |

The snapshot keeps `name` and `brand` only so the test can refuse them on signs. It keeps no user names,
phone numbers, websites or opening hours. The OSM nodes were found with one `api/0.6/map` call for the box
lon 14.4030–14.4050, lat 50.0698–50.0715, then filtered to nodes within 5 m of edge 12 that carry a
`shop`, `amenity`, `office` or `railway` tag (the four tenants and the office). The E7 stair node, 9.4 m
out on the pavement, was added by hand to explain why the first bay is a pier; the bank on edge 13
(Raiffeisenbank node 287757496) already belongs to edge 16 and is not used here.

## What is mapped, estimated, unknown

- **Mapped:** edge position and length; the four tenant categories and their positions along the edge
  (each sits 2.1–4.1 m behind the edge line, inside the footprint).
- **Estimated (chosen for the game):** every bay width, pier width, recess depth (0.35 m, the usual shop
  value), door placement, colours, and the three fictional names with their category lines.
- **Unknown:** which door belongs to which tenant, real frontage widths, whether the ground floor is
  recessed or flush, any house number on this edge, tenants on the last 11.6 m (kept as solid cladding),
  whether the OSM tenants are still open. No photo of this edge was used; none is in the repository.

## Brands

The OSM tenants carry real brand names. They are not shown anywhere in the game. The three new signs are
made-up names (Řízkárna, Křupka, Grilovna), and the test refuses any name or category that contains a
brand from the snapshot or a chain from its block list. Colour schemes were picked to differ from the
tenants' own; no logo, trade dress or menu is copied.
