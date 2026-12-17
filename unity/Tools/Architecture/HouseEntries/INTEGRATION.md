# HouseEntries integration

[integration.diff](integration.diff) is a zero-context diff (`git diff -U0`) against main `9be6478`. It touches three generators:

- `Smichov/buildings.py`: `ENTRY_WINDOWS` lists one generated window, bay 1 on the north wall of way 50215594 (building id `35184422304426`, wall start (−6.367, −1936.794)). The window loop skips it below 2.35 m, mirroring the existing door rule.
- `Smichov/Konvarce/layer.py`: `write_all` appends `house_entries.meshes()` (two PD01 records, 512 triangles) after the HillHomes records.
- `Smichov/SouthGardens/build.py`: appends `house_entries.walk_rows()` (18 rows) after the HillHomes rows in `WalkSteps.csv`.

Apply and rebuild from the repository root:

```sh
git apply --unidiff-zero unity/Tools/Architecture/HouseEntries/integration.diff
python3 -I unity/Tools/Architecture/HouseEntries/house_entries.py --check   # unchanged by the recipe
python3 -I unity/Tools/Smichov/Konvarce/layer.py
python3 -I unity/Tools/Smichov/SouthGardens/build.py
python3 unity/Tools/Smichov/street.py        # the street bake that prints the facades
```

Verified in a scratch checkout of `9be6478`: the diff applies with `git apply --unidiff-zero` and passes `git diff --check`. `house_entries.py --check` and the 9 unit tests pass with the diff applied and without it. Both hooks return their records (`layer.house_entries()` gives 400 + 112 triangles; 18 walk rows).

A before/after bake of houses 50215594 and 50215591 removed exactly the window's 4 `FacadeBays` and 8 `FacadeLime` vertices, with no other geometry change. The vertex colours of 50215594 also changed: 8 other window tiles and its roof tint, because the skipped window no longer draws from that house's random stream. House 50215591 was byte-identical. The full district bakes, `Resources` packs and Unity were **not** run.
