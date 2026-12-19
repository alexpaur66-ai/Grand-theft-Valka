# Hill façades into the houses (packet W8)

Reads the [hill façade sheet](../../Survey/HillFacades2026/README.md) (49 addresses, 40 buildings in the game) and works out what may reach the house generator. Only fields the sheet marks **seen** may change a house. **Estimated** fields are flagged and left alone, **unknown** fields stay as they are. Not compiled in Unity, nothing baked.

## Result

| Field | Applied | Why not more |
| --- | ---: | --- |
| Roof form | 24 rows → [`model-roofs-add.csv`](model-roofs-add.csv) (12 new, 12 already in `model-roofs.csv` or `facades.json`) | 9 buildings are only *estimated*; 7 are seen but complex (mansard, skirt, pyramid, multi-hip) and the generator has no such shape |
| Storeys | 0 | See [`storey-leads.csv`](storey-leads.csv): 8 of 15 counted houses already match the generator, 3 need a height import first, 2 contradict the measured eave, 2 have no measured eave |
| Window bays | 0 | The only clean counts (3 or 4 axes) are on the east elevation; the generator's street wall on those houses faces about 335°, so the count would land on the wrong wall |
| Colour | 0 | 45 of 49 are *estimated*; the one *seen* row (Pod Závěrkou 2442/7) says "white to light grey" and has no colour value |
| Door side | 0 | 7 rows are *seen*, but `facades.json` has no door field |

Dry run on the generator of PR #379 ([`dry-run.csv`](dry-run.csv)): 24 roof rows, 23 leave the picture unchanged (the sheet agrees with what is drawn today) and **1 changes it**: Pod Závěrkou 2268/23 goes from a gable to a hip. No later random draw of any house moves.

The roof rows go to `model-roofs.csv` and not to `facades.json`. A `roof_shape` in `facades.json` skips the generator's hip-or-gable random draw and shifts every later draw of that house (windows, colours, doors). `model-roofs.csv` keeps the draw, so the rows cost nothing and keep the shapes fixed if the random stream changes later.

## Rules (enforced by `hillfacades.py` and the test)

1. A field is applied only when its label is `seen` on every sheet row of that building (corner houses carry two or three addresses).
2. `floors` and `bays` also need `needs_street_view` = False on every row.
3. Every field the rules allow needs a row in [`decisions.csv`](decisions.csv): `apply` with the value and a quote, or `skip` with the reason.
4. A floors or bays row is kept only if the dry run shows it changes something and does not fail in the generator. A roof row only needs the draws to stay put.

## What the sheet showed about storeys

[`storey-leads.csv`](storey-leads.csv) sets the sheet's floor count beside what the generator draws and the Budovy 3D eave HillHeights measured (approximate: eave ÷ floors, no ground-storey rule).

- Agrees already: 8 houses (Na Konvářce 1733/4, 3141/26; Pod Závěrkou 3134/3b, 3230/3c, 3231/3d, 2249/15, 2177/17, 2268/23).
- Needs a height import first, then 3 floors fit (3 houses): Na Konvářce 1743/15 + Pod Závěrkou 1743/4 (tile height 17.5 m, Budovy 3D top 13.9 m, eave 10.0 m, mansard roof), Pod Závěrkou 2178/19 (drawn as one storey of 3.85 m; lead top 13.3 m, eave 9.4 m), Pod Závěrkou 3139/3e (imported eave 7.4 m gives 2.47 m a floor, but if `retop` keeps a ground storey of up to 3.98 m, about 1.7 m is left per upper floor (my estimate, not run), so it probably also needs a change in `retop`).
- Contradicts the measured eave: Na Konvářce 1734/6 (6.8 m for 3 floors) and 1748/11 (lead eave 5.9 m).
- No measured eave, drawn as one low storey: Na Konvářce 1737/12, Pod Závěrkou 2269/21.
- `floors` cannot be used on a house that has a model eave: `buildings.py` applies it before the eave and keeps one storey when the tile height is below 7.05 m (3 × 2.35 m). That is why those rows are skipped, not forced.

## Using it

```sh
python3 unity/Tools/Smichov/HillFacades/hillfacades.py --check
python3 -I -B -m unittest discover -s unity/Tools/Smichov/HillFacades
# needs numpy, shapely, Pillow and a checkout that has PR #379:
python3 unity/Tools/Smichov/HillFacades/hillfacades.py --dry-run --tree /path/to/checkout --out /tmp/out
# at bake time, in the checkout that has #379 and #401 merged:
python3 unity/Tools/Smichov/HillFacades/hillfacades.py --apply   # appends the roof rows to data/model-roofs.csv
```

`report.csv` lists every building and field with its label and what happened. `report.csv` and `dry-run.csv` in this folder were made against the #379 tree; run `--dry-run` again after #379 and the other height PRs merge, because the baseline moves with them.

## Bake plan

`--apply` touches only `unity/Tools/Smichov/data/model-roofs.csv` (12 rows) and then `Houses.bytes` is rebaked with `buildings.py`. Only one house changes its look, so this bake can ride with the next Houses bake instead of taking its own slot in the queue. Run `buildings.py --check` and `check_model_heights.py` afterwards.

## Sources

Sheet fields come from the IPR Praha aerial orthophoto of March 2025 (CC BY, Datový podklad © IPR Praha) and the IPR Praha 3D mesh viewer of summer 2023 (CC BY per catalogue, © IPR Praha, © ČÚZK). `--apply` adds a credit comment line to `model-roofs.csv`. Height leads are from `HillHeights` (Budovy 3D, CC BY 4.0). Building ids © OpenStreetMap contributors, ODbL 1.0.
