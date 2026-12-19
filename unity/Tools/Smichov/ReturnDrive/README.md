# Three-car QA of the Anděl return loop (tasks 470–472)

Drives the GT, the crossover and the #305 saloon through the whole public return loop from #324, with the game's own compiled `DriveModel`, and checks the surface independently. New files only; nothing is installed, baked or run in Unity.

## Pinned inputs

| What | Source | Identity |
| --- | --- | --- |
| Route, surface polygons, lidar profile | PR #324 `unity/Tools/Smichov/AndelReturn/` | `9d8869cf7558a31d6b1a91f5b93f890b7fb83f3c`; (the join fix; these three files are byte-identical to the first head `9ee85cd`) SHA-256 of `prototype.geojson`, `profile.csv`, `study.json` in `pinned.py`. The fix itself (subtracting the stone extension, tile selection) lives in `study.py`/`partition.py` at bake time and is not exercised here: this check drives the `prototype.geojson` polygons |
| Saloon drive profile | PR #305 `unity/Tools/PlayerSaloon/Dynamics/` | `6d040ec0db00f1524cd6bed6ad4d144c632d6502`; installer applied to a scratch copy of main's `Simulation/` only |
| Saloon limits | #308 contract / issue #7 | 24° inner wheel lock (2.42 m wheelbase, 1.36 m track → 21.59° bicycle angle), 2.15 m half-length |
| Shipped ground, obstacles | main `cdf4b6a` | `Resources/Smichov/Ground.bytes`, `data/roads.json` |

Pinned files are read with `git show` / `git archive`; nothing from #305 or #324 is copied into this folder. If #324 is amended (the join fix), bump `ROUTE_SHA` and the hashes, then rerun.

## The loop (`loop.json`)

808.1 m, game metres (+X east, +Z north): shipped Na Bělidle eastbound (s 0–106.1, entered from feature 35184376719776), the 652.3 m legal return (s 106.1–757.6: Na Bělidle, Staropramenná, Vrázova, Svornosti, Jindřicha Plachty, Nádražní), then the shipped Nádražní carriageways northbound away from the join (s 757.6–807.5). Turns detected from the path (heading change ≥30° over ±8 m): right s7, right s185 (Na Bělidle → Staropramenná), **left s255 (Staropramenná → Vrázova)**, right s369 (→ Svornosti), right s436 (→ Jindřicha Plachty), right s705 (→ Nádražní). `wide` is an outside-inside-outside line (1.6 m swing) used as the main driven line; `path` is the plain centreline.

## Predicted vs compiled

- **Predicted** (`loop.py` → `predicted.json`): kinematic bicycle, pure pursuit from the rear axle, each car's wheelbase, lock and collision box (0.915 m half-width; 2.12 m half-length GT/crossover, 2.15 m saloon). Allowed area = #324 road + stone polygons plus the shipped entry/exit carriageways buffered with the `surfaces.py` width rule.
- **Compiled** (`Check/Program.cs` via `run_checks.py` → `compiled.json`): the real `Simulation/*.cs` + `DistrictGround.cs`, #305 installed in scratch. Ground = main's `Ground.bytes` inside the district; on the #324 polygons, lidar height shifted to the game datum (offset blended from the cut to the join), cobble/asphalt/footway (+0.12 m) by polygon; anything else is grass. Saloon steering input is capped so the inner front wheel stays at 24°. 42 runs: 3 cars × analog/keyboard × dry/wet × 30/60/144 Hz on the wide line, 3 centreline runs, 3 wet runs with a 0.25 s frame stall every 97 frames.

## Results (main `cdf4b6a`, `compiled.json`)

Gate checks (exit code): **all pass.** Every one of the 42 runs completes the loop in 100.9–104.0 s, never moves against the path on a one-way leg, never touches an obstacle (impact < 0.05); saloon inner wheel ≤ 24.02°. Parked at s550 on Jindřicha Plachty with the handbrake, all three cars drift 0.0 mm over 10 s, and the driver's exit square (0.28 m half-size; GT/crossover at the game exit spot (−1.635, 0), saloon at the #308 v3 exit point (−1.34, 0.02)) lands on road or footway.

Negative controls (must fail, and do): no throttle → stopped by the 20 s no-progress rule; driving the loop backwards → 1,179 wrong-way frames; a 8 × 0.8 m barrier across Vrázova at s320 → impact 0.96 and the run does not complete.

**Findings — body corner off the carriageway away from the joins** (36 of 42 runs; only GT and crossover on keyboard in the dry stay on). Margin is the distance from the worst footprint corner to non-asphalt/cobble ground, in 5 cm steps, capped at ±0.5 m.

| Turn (station) | GT wide / centre | Crossover wide / centre | Saloon wide / centre | Predicted saloon wide / centre |
| --- | ---: | ---: | ---: | ---: |
| right Na Bělidle → Staropramenná (s185) | −0.50 / −0.50 | −0.50 / −0.50 | −0.50 / −0.50 | −0.82 / −2.42 |
| **left Staropramenná → Vrázova (s255)** | 0.50 / −0.05 | 0.50 / −0.05 | 0.15 / −0.50 | 0.44 / −0.68 |
| right → Svornosti (s369) | 0.35 / 0.50 | 0.30 / 0.50 | 0.50 / 0.25 | 0.47 / 0.05 |
| right → Jindřicha Plachty (s436) | −0.50 / −0.50 | −0.40 / −0.50 | −0.50 / −0.50 | −0.40 / −1.58 |
| right → Nádražní (s705) | 0.20 / 0.50 | 0.15 / 0.50 | 0.30 / 0.50 | 0.41 / 0.49 |

(Compiled values are the minimum over all runs of that line; wet runs are the worst.) The two right turns into Staropramenná and Jindřicha Plachty are the tight ones: the #324 road polygon is a plain buffered centreline with no corner fillet, and with a 24° lock the saloon cannot stay inside it even on the wide line. The only left turn (s255) is fine on the wide line and marginal on the centreline. There are no kerbs or obstacles out there yet, so running wide costs no contact today; after a kerb or building rebake these are the places to watch.

**Joins:** every run also leaves the carriageway for about 0.35 s at the Na Bělidle cut (s100–110) and at the Nádražní join (s750–760), the two seams Astra asked #324 to fix.

**Height datum:** the shipped ground at the cut is 187.06 m below the lidar there, at the join 193.43 m below: the game terrain and DMR 5G disagree by 6.37 m between the two ends (game: join 4.1 m lower than the cut; lidar: 2.2 m higher). This check blends the offset linearly over the new street (≈1 % extra grade); the terrain work in 452–454 has to settle it.

**Camera:** a 6 m / 2.2 m chase-camera proxy stays above the ground except in two saloon wet runs (59 and 30 frames), not localised further.

## Run

NumPy and Shapely; the .NET 8 SDK on `PATH` for the compiled replay. From the repository root, with both pinned commits fetched (`run_checks.py` fetches them):

```sh
python3 -B unity/Tools/Smichov/ReturnDrive/loop.py --check          # loop.json + predicted.json current
python3 -B unity/Tools/Smichov/ReturnDrive/run_checks.py            # ~75 s; --write refreshes compiled.json
python3 -I -B -m unittest discover -s unity/Tools/Smichov/ReturnDrive -p 'test_*.py'
```

## Handoff for integration

No shared file needs to change for this check. After #305 and #324 (with its join fix) are on main, set `SimDir` back to main's folder (drop the scratch install in `run_checks.py`), bump the pins, and run it again on the rebaked ground; the corner and join findings should then be re-measured against real kerbs and buildings.

## Not covered or not verified

- No Unity editor or player run; door animation, foot walking and the chase camera are proxies, not the game's components.
- Traffic, trams and pedestrians are not on the new street (it is outside the district); only district obstacles are loaded.
- Driver logic is this check's own (pure pursuit with the HillRun corner-speed law), not a human; keyboard is emulated as full/zero inputs with deadbands.
- Saloon lock is enforced through the input, because #305 as pinned does not cap the wheel at 24° itself.
