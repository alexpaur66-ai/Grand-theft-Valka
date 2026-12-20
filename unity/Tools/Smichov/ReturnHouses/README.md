# Houses along the Anděl return (tasks 455–457)

![Plan: grey pinned road and footway; green promoted Distance plots; blue kept (Houses generator); orange coarse plots outside the 15 m view band; red mapped outlines that no pack draws](plan.png)

The 652 m legal return from the Na Bělidle cut (AndelReturn route 1) runs outside the district that `Houses.bytes` is built for. Every wall along it today comes from the low-detail Distance pack (`Architecture/distance-sites.json`): plain storey bands at estimated heights. This folder audits those walls in route order, measures their real roof tops, and promotes the street-facing plots to the existing return-street façade rule of the Distance pack, with measured heights. New files only; nothing is installed, baked or run in Unity.

## Pinned route

`path.geojson` is a byte copy of `unity/Tools/Smichov/AndelReturn/prototype.geojson` from `agent/449-andel-return` at `9ee85cd` (PR #324), SHA-256 `5f1cb193…d5320e7`; `ledger.py` refuses any other copy. It is read, never edited. If #324's join fix changes the road or footway polygons, copy the new file, update `PIN` in `ledger.py`, and rerun the commands below.

## Street ledger (`ledger.csv`, `ledger.json`)

A building is listed when one of its walls of at least 2 m faces the centreline (the 0.07 facing test of `Smichov/buildings.py` `visible()`), lies within 40 m of it, and the line from that wall to the centreline crosses no other footprint. Rows are ordered by station along the path, with leg and side.

| Action | Plots | What it means |
| --- | ---: | --- |
| keep | 8 | Drawn by the detailed `Houses.bytes` generator, at the two ends (stations 0 and 652.3). Untouched. |
| promote | 49 | Distance plots inside the 15 m view band: get the return façade and, where measured, their roof top. |
| leave to 458–460 PlachtyCorner | 1 | `35184421442819` (OSM way 49353987), chosen by that packet ([issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7799629694)). Excluded from the band and from height changes. |
| outside view band | 8 | Coarse Distance plots facing the path from 20–40 m back; unchanged. |
| report | 5 | Mapped OSM outlines that no shipped pack draws (below). Not built here. |

Promoted façades face the path along 1,163 m of wall in total (sum of `facing_m`).

**Missing from both packs** (OSM ways, station, street-facing length): 30657154 Na Bělidle 6.0 m, 28.3 m; 30657152 Na Bělidle 19.1 m, 6.8 m; 49353989 Vrázova 242.9 m, 35.5 m (measured top 22.0 m); 486227757 Nádražní 619.3 m, 8.6 m; 30656869 Nádražní 633.8 m, 48.6 m (measured top 21.7 m). Each needs a new Distance site and its wall collision rows, which change `distance-collisions.json` and `Ground.bytes`; that is a shared rebake, so it is left to integration.

## Heights (`heights.json`)

Measured with `HillHeights/hill_heights.py` (read only), as `Architecture/AndelFronts/heights.py` does: IPR Praha Budovy 3D sheet Prah 7-2 and ČÚZK DMR 5G sheet PRAH72, both hash-checked against `sha256.txt`. 378 model buildings were read; outline alignment over 54 pairs is −0.16 m east, −0.04 m north. Of the 63 non-Houses rows, 55 are `lead` and 8 `hold` (5 `low_roof_cover`, 2 `low_shifted_cover`, 1 `no_model_building`).

**Finding:** the Distance pack's heights along this path are mostly too low. For the 52 rows with both values, the median measured top is 7.6 m above the game height and 44 differ by more than 3 m; several plots on Na Bělidle and Staropramenná are drawn 5 m tall where the measured top is 22–24 m (for example `35184402745977`: 5.0 vs 23.9 m). The installer uses the measured top for the 45 promoted `lead` rows (changes from −3.0 to +18.9 m) and keeps the Distance estimate for the 4 promoted `hold` rows.

**Confirmed vs inferred:** confirmed here are outline position (OSM), roof top above median lidar ground (model + lidar, `lead` rows), and the facing walls. Window rows, basement openings, stonework and palette come from `distance_return.frontage()` and are design estimates, not observations of these houses. No photograph was compared.

## Integration (`install.py`, not applied)

Two anchored one-line edits in `unity/Tools/Architecture/distance.py`; each anchor must match exactly once, CRLF and a second run are refused, dry run by default:

1. `District.__init__`: `self.return_area = distance_return.frontage_area().union(return_frontage())`. `distance_return.frontage_area()` itself is unchanged, so `distance_return_check.py` still tests only the Franty Kocourka link.
2. `District.house()`: `height = measured_height(record['id'], self.height(record, site))`.

Plot outlines, `distance-sites.json`, `distance-collisions.json` and `Ground.bytes` are untouched, so wall contacts stay exactly as shipped.

```sh
python3 -B unity/Tools/Smichov/ReturnHouses/install.py            # dry run: would write distance.py
python3 -B unity/Tools/Smichov/ReturnHouses/install.py --apply
python3 -B unity/Tools/Architecture/distance.py --linked
python3 -B unity/Tools/Architecture/distance.py --linked --check
python3 unity/Tools/metadata.py
```

Expected, as run on a scratch copy of main `cdf4b6a`: `git diff --check` clean; `Distance.bytes` 51 batches / 190,805 triangles / 2,927,477 bytes → 55 batches / 236,123 triangles / 3,335,170 bytes (SHA-256 `63514c56…3fd339c`); `--linked --check` passes (collisions still in `Ground.bytes`); `distance_return_check` 5/5 OK; `metadata.py` 0 GUIDs added.

## Checks

```sh
python3 -B unity/Tools/Smichov/ReturnHouses/ledger.py --check
python3 -B unity/Tools/Smichov/ReturnHouses/check_facades.py
python3 -B -m unittest discover -s unity/Tools/Smichov/ReturnHouses -p 'test_*.py'
python3 -B unity/Tools/Smichov/ReturnHouses/heights.py --model BD3_Prah_7-2_shp.zip --ground PRAH72.zip --check   # numpy shapely pyproj scipy laspy lazrs
python3 -B unity/Tools/Smichov/ReturnHouses/plan.py   # Pillow
```

`check_facades.py` runs on main without the installer: it builds the same terrain as `distance.py main()`, gives `District` the band and heights, renders only the 49 promoted plots and checks every wall against the `distance_return_check` rules. Result: 407 walls, 7,395 window panels; worst sill 0.002 m above the required 0.12 m grade clearance; worst masonry foot 0.08 m below the required 0.40 m embedment; band membership matches the ledger for every Distance row.

## Still needed

- Terrain: the façades follow the Distance terrain, which outside the district is the coarse fringe. 452–454 ReturnGrade's adjusted ground will change the profiles; rerun `check_facades.py` after it lands.
- Entrances, lit evening windows and roof shapes: not added. The rule only re-lays walls with the existing DistanceWalls tiles; roofs keep the Distance pitched/flat rule at the new heights. Whether those tiles light up in the evening was not checked.
- `Smichov/lightmap.py` reads heights straight from `distance-sites.json`, so baked shadows would still use the old, lower heights unless that file's heights are updated too.
- The five missing outlines need new sites and collisions (shared rebake).
- Matched views: only the plan is committed; no in-game or offline street views were rendered. Unity editor or player: not run.

## Sources and licences

- Outlines: © OpenStreetMap contributors, ODbL 1.0 (`osm-buildings.json`, API 0.6 extract 2026-12-17 08:12 UTC, tags limited to building form; no names, addresses or contributor data). Shipped `distance-sites.json` and `buildings.json` are also OSM-derived (see `Smichov/Houses.md`).
- Datový podklad © IPR Praha: Budovy 3D, CC BY 4.0.
- ČÚZK, ZABAGED® DMR 5G, CC BY 4.0.
