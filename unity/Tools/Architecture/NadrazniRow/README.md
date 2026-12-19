# Nádražní south frontage (ring edge 12): fast-food row, prepared

Studio packet W5. Status: **prepared, not baked**. The bake takes the Anděl bake lock (`Andel.bytes`,
`AndelGlass.jpg`, `AndelShops.jpg`, `bake.py`, `andel.mjs`, `test_andel_bays.py`, `References/andel-bays.md`)
and waits for #404 and packet W4. Nothing outside this folder is changed. Not compiled in Unity; no
bake was run.

## Where the row is, and a correction to the brief

The brief points at the 22 `fast_food` rows in the Anděl list (`osm-shops-amenities.csv`). Those rows
lie 70–180 m from the footprint, on Štefánikova and Plzeňská; the list was cut at 200 m round the
station, and the southern Nádražní frontage is about 270 m from that centre. So the bays here come from a
fresh OSM call (see `SOURCE.md`), not from that file. In the footprint, **edge 12** is the long frontage
(69.6 m, from the E7 stair at its start to the bank on edge 13). It has no bays today.

Tenants OSM maps on it (positions measured on 2026-12-19):

| U along edge | Category | Becomes |
| --- | --- | --- |
| 9.3 m | restaurant, Austrian/Czech cuisine | shop 12 "Řízkárna" |
| 24.6 m | fast_food, chicken | shop 13 "Křupka" |
| 34.3 m | bank with cash machine | existing shop 9 "Lípa banka" |
| 44.4 m | fast_food, burger | shop 14 "Grilovna" |
| 55.9 m | office, named Zlatý Anděl | lobby, no house number |

Result: two quick-service shops, one table restaurant, one bank, one office door. Names, colours and
category lines are fictional (see `SOURCE.md`). OSM also says both fast-food places have outdoor seating on
the pedestrian zone; the plan records it (`outdoorSeating`) but adds no tables.

## Files

| File | Holds |
| --- | --- |
| `nadrazni-row.json` | The 10 bays and 3 fascias, with source ids per bay. Same schema as `../andel-bays.json`. |
| `osm-snapshot.json` | The six OSM nodes the bays rest on (ODbL). |
| `bay-table.md` | Generated bay table and fascia table in the layout of `../References/andel-bays.md`. |
| `build_row.py` | `--write-table`, `--fragment --first-shop N` (merge text), `--fetch` (refresh snapshot). |
| `test_nadrazni_row.py` | 10 checks: coverage, evidence, tenant inside its bay, rooms inside the footprint and clear of E6, ground height, neutral names, merged plan, table up to date. |
| `SOURCE.md` | ODbL credit, what is mapped, estimated, unknown. |

Run (repository root, needs `numpy` and `shapely` like the main bay test):

    python3 -I -m unittest discover -s unity/Tools/Architecture/NadrazniRow -p 'test_nadrazni_row.py'

## Taking it over at bake time

1. Count the rows in `shops` in `glass.mjs` after #404 and W4. Run
   `python3 -I unity/Tools/Architecture/NadrazniRow/build_row.py --fragment --first-shop N`.
2. Paste the `edges.12` entry into `andel-bays.json` and the three printed rows at the end of `shops`
   (the order must match `--first-shop`). Paste the bay and fascia rows from `bay-table.md` into
   `References/andel-bays.md` (the test there wants `| name | category |` in the sheet).
3. In `test_andel_bays.py` raise the two `12` limits (`range(12)` and `len(rows)`) to the new shop count,
   and add `'ŠNYCL'` to its brand list.
4. In `andel.mjs` make `address()` return when `bay.plaque` is null. The three plaque tiles read 344/1,
   344/25 and 344/27 and belong to other doors; edge 12 has no mapped house number.
5. Bake with the existing recipe (`bake.py --andel --chromium /opt/pw-browsers/chromium`), then
   `bake.py --andel --check`, `test_andel_bays.py`, `ShopSurvey/test_shop_survey.py` and the ShopGlass
   results. The `dining` interior is reused for all three fascias; a dedicated counter-and-menu-board
   interior is an optional extra, not needed for the bake.
6. Delete this folder in the same PR. `test_edge_12_is_still_free` fails once edge 12 is in
   `andel-bays.json`, on purpose.

## Checks run for this preparation (main f30888f)

- 10 of 10 checks pass. Four deliberate breakages (a gap in the bays, a brand in a name, a tenant moved out of
  its bay, the table edited) each made the suite fail.
- The base height formula used by the main bay test agrees with `Ground.bytes` along edge 12 to 0.010 m
  (limit 0.05 m).
- The room behind each shop (2.6 m deep) fits inside the footprint, and no shop enters the E6 arcade.

## Not checked

- Where wall collision for the recessed fronts is baked (the sheet says it follows edges 21 and 25–32).
  Edge 12 recesses are 0.35 m; check at bake time whether collision needs the same.
- How the new fronts look. No render was made, and no Unity player check was possible here.
- Whether any of the five OSM tenants is still open. The nodes were last edited between 2025-08 and 2026-08; only the bank carries a `check_date` (2026-06-13).
