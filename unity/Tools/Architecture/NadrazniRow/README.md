# Nádražní south frontage (ring edge 12): fast-food row

Studio packet W5. Status: **baked** into `Andel.bytes` and `AndelShops.jpg` (PR #418, after #404 and W4
merged). This folder stays as the source record: the OSM snapshot, the generator, the credit and the test
that keeps `../andel-bays.json` and `../glass.mjs` in step with it. Not compiled in Unity; no PC check yet.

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

## What the bake changed

- `andel-bays.json`: new `edges.12` (from `build_row.py --fragment --first-shop 12`).
- `glass.mjs`: shops 12–14 appended. The AndelShops sheet had no free room for three more labels, so it grew
  from 2048×2048 to **2560×2048**: a 512 px strip on the right holds the three label cells. No existing
  pixel row moved, so the shader's V 0.367 interior threshold is unchanged; U values scale by 0.8 and the
  main test's literal U numbers were updated. The new shops borrow the dining back wall of shop 6.
- `andel.mjs`: `address()` skips a null plaque (the edge-12 office door has no mapped house number).
- `test_andel_bays.py`: shop count 12→15, triangle counts (aluminium 3170→3890, steel 420→500, shop glass
  58→68), U values for the 2560 sheet. `References/andel-bays.md`: edge 12 row and shops 12–14.
- `Andel.bytes` 760,287→824,128 bytes (56,560→60,474 triangles); `AndelShops.jpg` grows to 1.16 MB;
  `AndelGlass.jpg` is unchanged. The `.meta` allows 4096 px, so 2560 wide is imported as is.

## Checks run for this preparation (main c5c36fa)

- 10 of 10 checks pass. Four deliberate breakages (a gap in the bays, a brand in a name, a tenant moved out of
  its bay, the table edited) each made the suite fail.
- After the bake: `bake.py --andel --check` rebuild matches; `test_andel_bays.py` 14/14; `ShopSurvey` 14/14;
  `ShopGlass/test_bakery.py` 2/2; `Horizon/test_horizon.py` 6/6; `metadata.py` clean. `EveningRooms`
  has one failure (`test_tile_frames_are_upright_rectangles`) that also fails on main without this change.
- The base height formula used by the main bay test agrees with `Ground.bytes` along edge 12 to 0.010 m
  (limit 0.05 m).
- The room behind each shop (2.6 m deep) fits inside the footprint, and no shop enters the E6 arcade.

## Not checked

- Rendered with the bake's offline three.js previews only (`/mnt/project-files/studio/nadrazni-row/`), not a Unity player.
- Where wall collision for the recessed fronts is baked (the sheet says it follows edges 21 and 25–32).
  Edge 12 recesses are 0.35 m; check at bake time whether collision needs the same.
- How the new fronts look. No render was made, and no Unity player check was possible here.
- Whether any of the five OSM tenants is still open. The nodes were last edited between 2025-08 and 2026-08; only the bank carries a `check_date` (2026-06-13).
