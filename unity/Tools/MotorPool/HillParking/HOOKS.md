# Integration point (not applied)

The shared Fleet planner, the PG01 fleet pack and the traffic checks belong to the integrator. Nothing here rebakes them. This is the narrowest hook found, written against main `fdf18c1`.

## Where

`unity/Tools/Fleet/parking.py`, function `plan()`, after the South court block and before `return parked, bad`. Appending after the 62 street poses and the 6 court poses leaves those 68 rows, their order and the `STREET_FLEET_COUNT` check unchanged.

```python
    hill = Path(__file__).resolve().parents[1] / "MotorPool/HillParking/picks.csv"
    if hill.exists():
        section = max(b.section for b in parked) + 1
        with hill.open(encoding="utf-8", newline="") as fp:
            for row in csv.DictReader(fp):
                model = next(m for m in SHAPES if m.style == row["model"])
                bay = Bay((float(row["x"]), float(row["z"])), float(row["yaw"]), model,
                          float(row["station"]), "Na Konvářce", ground, section=section)
                if not bay.suspend() or any(bay.outline.distance(b.outline) < .94 for b in parked):
                    raise ValueError(f"HillParking pick at {row['station']} no longer fits")
                parked.append(bay)
```

`Bay.box` rounds to millimetres, so the PG01 rows equal `report.json` → `fleet_rows_pg01`.

## Then

1. Rebuild the Fleet pack and collisions (`fleet-collisions.json` gains four rows) with the Fleet tools.
2. Re-run the traffic `Passing` check and the GT recovery check on the climb: the GT keeps about 0.40 m on the line, the same margin the planner already allows on Pod Děvínem.
3. In the editor, drive up and down Na Konvářce at night and check the four hatches against the #209 porches and the #218 house-row view.

If the line rule should stay 1.43 m on Na Konvářce, drop this hook: no Fleet body fits at that margin (largest measured line gap for any fit is 1.371 m).
