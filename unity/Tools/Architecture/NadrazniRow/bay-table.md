<!-- Written by build_row.py --write-table. Do not edit by hand. -->
# Nádražní south frontage, ring edge 12: bay table

Rows follow the layout of the bay sheet in `../References/andel-bays.md`, so they can be pasted there
when the bake lock is free. Every number is an estimate unless it says mapped. U runs along the edge
in the ring direction (from the E7 end towards the bank on edge 13).

| Edge | Street | U from–to (m) | Kind | Lettering | Recess (m) | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 12 | Nádražní | 0–3.2 | pier | — | 0 | footprint; OSM subway_entrance node 4789030269 at U 2.8, 9.4 m in front of the edge, on the pavement | estimate |
| 12 | Nádražní | 3.2–15.0 | shop | Řízkárna | 0.35 | footprint; OSM restaurant node 13435954548 at U 9.3, 3.4 m behind the edge | estimate |
| 12 | Nádražní | 15.0–16.4 | pier | — | 0 | footprint | estimate |
| 12 | Nádražní | 16.4–29.4 | shop | Křupka | 0.35 | footprint; OSM fast_food node 12445455750 at U 24.6, 2.8 m behind the edge | estimate |
| 12 | Nádražní | 29.4–30.4 | pier | — | 0 | footprint | estimate |
| 12 | Nádražní | 30.4–38.4 | shop | Lípa banka | 0.35 | footprint; OSM bank node 287757494 at U 34.3, 2.6 m behind the edge | estimate |
| 12 | Nádražní | 38.4–39.4 | pier | — | 0 | footprint | estimate |
| 12 | Nádražní | 39.4–50.0 | shop | Grilovna | 0.35 | footprint; OSM fast_food node 12445455749 at U 44.4, 2.1 m behind the edge | estimate |
| 12 | Nádražní | 50.0–58.0 | lobby | — | 0 | footprint; OSM office node 10996704397 at U 55.9, 4.1 m behind the edge | estimate |
| 12 | Nádražní | 58.0–69.6 | pier | — | 0 | footprint | estimate |

## Fictional fascias

Every name below is made up for the game. None is a real tenant, brand or logo. The category line
follows the OSM category and cuisine only. Shop numbers assume the next free index is 12; change `--first-shop` if #404 or W4 have added shops.

| Shop | Fictional name | Category line | Category from |
| --- | --- | --- | --- |
| 12 | Řízkárna | ČESKÁ · RAKOUSKÁ KUCHYNĚ | OSM node 13435954548 (amenity=restaurant, cuisine=austrian;czech) |
| 13 | Křupka | KUŘE · TAKE-AWAY | OSM node 12445455750 (amenity=fast_food, cuisine=chicken, takeaway=yes) |
| 14 | Grilovna | BULKY · TAKE-AWAY | OSM node 12445455749 (amenity=fast_food, cuisine=burger, takeaway=yes) |
| 9 | Lípa banka (existing) | BANKA · BANKOMAT | OSM bank node 287757494 (atm=yes) |

## Tenants and where they fall

| OSM node | Category | U (m) | V (m, negative = inside) | Falls in bay |
| --- | --- | --- | --- | --- |
| 13435954548 | restaurant / austrian;czech | 9.3 | -3.4 | shop 3.2–15.0 |
| 12445455750 | fast_food / chicken | 24.6 | -2.8 | shop 16.4–29.4 |
| 287757494 | bank | 34.3 | -2.6 | shop 30.4–38.4 |
| 12445455749 | fast_food / burger | 44.4 | -2.1 | shop 39.4–50.0 |
| 10996704397 | office | 55.9 | -4.1 | lobby 50.0–58.0 |
| 4789030269 | subway_entrance | 2.8 | 9.4 | pier 0–3.2 |
