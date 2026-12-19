# Hill facades 2026, from the city 3D views

One row per address (49 rows: 26 Pod Závěrkou, 23 Na Konvářce) in `hill-facades-2026.csv`. Fields: storeys, window bays, roof form, colour, door side, fence and garden. Each has a `<field>_label` of `seen`, `estimated` or `unknown`, and `evidence_files` lists the image used with its match confidence.

## Honest limits
- Several addresses share one building (corner houses carry a number on each street), so there are 43 distinct building ids, one of them (Na Konvářce 22, `2917`) a node with no building. 47 of 49 rows are in game; Na Konvářce 1/2 are outside the game area.
- Labels were set by wording: `unknown` when the source note says so, `estimated` when it says about/roughly/probably, otherwise `seen`. Treat `seen` as "read off a 2023 mesh view or the March 2025 aerial photo", not as a measurement.
- Colour is read off a mesh texture (summer 2023), so it is `estimated`. Door side is mostly `unknown`: doors and gates are not readable in the mesh. 19 rows are flagged as still needing a Street View look, see `needs_street_view`.
- Match confidence is per image. Low-confidence images are not listed as evidence.
- One spot check against the aerial overlay (Na Konvářce 16: hip roof, flat box at north end) agreed. The rest are not re-verified.

## Sources
Observations were first made on 2026-12-19 in the project's private survey sheets from: IPR Praha aerial orthophoto of March 2025 (CC BY, credit "Datový podklad © IPR Praha") and the IPR Praha 3D mesh viewer (summer 2023, CC BY per catalogue, credit © IPR Praha, © ČÚZK). No images are in this repo.

Check: `python3 -I unity/Tools/Survey/HillFacades2026/validate.py`
