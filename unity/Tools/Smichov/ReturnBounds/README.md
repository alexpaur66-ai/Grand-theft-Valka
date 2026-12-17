# ReturnBounds (tasks 473–475)

This packet covers the runtime, map and QA side of moving the district's east bound from x = 336 to x = 408 (issue #7, comments 7799739394 and 7799959806). The integrator makes the production `surfaces.OUTER` edit. This folder supplies the matching runtime and map patches as an anchored installer that has **not been applied**, plus the checks that show what the move needs. Every number below comes from a scratch copy of main `6f03d24` with #324's installer (`9d8869c`) and #336's installer (`4aa8b4a`) applied. Unity was not run.

## Run

```sh
python3 -I unity/Tools/Smichov/ReturnBounds/install.py --repo <scratch> --with-outer          # dry run
python3 -I unity/Tools/Smichov/ReturnBounds/install.py --repo <scratch> --with-outer --apply  # scratch only
python3 -I unity/Tools/Smichov/ReturnBounds/install.py --repo . --apply   # after the OUTER edit is on the branch
python3 -I -B -m unittest discover -s unity/Tools/Smichov/ReturnBounds -p 'test_*.py'
python3 -I unity/Tools/Smichov/ReturnBounds/bounds.py --check            # report.json from this checkout's sources
dotnet run -c Release --project unity/Tools/Smichov/ReturnBounds/Check -p:Repo=<checkout>
dotnet run -c Release --project unity/Tools/Smichov/ReturnBounds/Memory -p:Repo=<checkout>   # DistrictRoute memory
python3 -I unity/Tools/Smichov/ReturnBounds/run_checks.py --repo <checkout> --out out.json --dotnet <dotnet>
```

Expected results:
- **On main:** the boundary check reports `43 passed, 2 failed`. The two failures are Svornosti falling off screen when the map is centred on it at 1080×2400 and at 1024×768.
- **With the installer:** `45 passed, 0 failed`.
- **Installer, without the integrator's edit:** it refuses to run, because `OUTER` is still 336.
- **Installer, run twice:** the second run is refused.
- **Installer, CRLF files:** refused.

## What depends on the east bound

1. **Runtime constants.** `FreeDriveMap.cs:24` holds `East`; most other code reads it from there. These depend on it: driving recovery, which starts 10 m inside the edge (the "x 326"), `PragueGame.cs:1155`, `MapCamera`, the minimap and explore views in `DrivePanel`, saved parking bounds in `ParkingRecord.cs:108`, `DistrictRoute`, `Wayfinding`, `DrivePin`, `DistrictDirectory`, `PhotoWalk`, and `WalkModel`, which stops 2 m short of the edge.
2. **HUD map atlas** (`Hud/District.png`, from `atlas.py`). It is drawn at 3 px/m and halved. At 336 it is 1152×3528 px; at 408 it is **1260×3528**. The runtime UVs come from `FreeDriveMap`, so the atlas and the constant must land together. `maxTextureSize` 4096 still fits.
3. **StreetMask** (`Shaders/StreetMask.png`, from `lightmap.py`). The shader hard-codes the old span at `PragueSurface.shader:695`. If the mask is rebaked at 408 and the shader is not changed, every texel moves east by (x+432)·(840/768−1): 40.5 m at Anděl and 72 m at x 336.
4. **Map check.** `unity/Checks/MapView` uses 768×2352 as literal numbers.
5. **Python copies of the bounds:** `TramRide`, `ParkingMemory`, `BenchStudy`, `PhotoWalk`.
6. **Bakes owned by other packets or the integrator:** `street.py`, `fixtures.py`, `Architecture/distance*.py` (455) and `lightmap.py` facades.

## Installer (`install.py`)

It makes 17 anchored edits in 10 files. Each anchor must match exactly once, or nothing is written.

| Area | Edit | Why |
| --- | --- | --- |
| `FreeDriveMap.cs` | `East = 408` | Recovery, map, pins, parking and routing all follow it. |
| `PragueSurface.shader:695` | span `840, 2352` | Keeps the StreetMask lined up with the world. |
| `DistrictRoute.cs` | `MaxCells = 240*660` | On-foot routing across the whole district needs a 3.6 m lattice. At 840 m wide that is 235 × 655 = 153,925 cells (tier 2: 153,036). This is over the shipped 145,200, so tier 0 returns `OverBudget` at once. The new limit is 158,400 cells, adding 211,200 B across the four arrays. |
| `lightmap.py` | `W = 1680` and the noise drawn in two blocks | Keeps 0.5 m per texel and every old texel centre in place, and keeps the old wear and moisture pattern (see below). |
| 4 Python tools | `EAST = 408` | Keeps their copies in step. |
| `Checks/MapView` | 7 literal lines `768 → 840` | The check's own fixed sizes. |

It does **not** change `surfaces.OUTER`. It requires that edit to be present already, unless `--with-outer` is given for a scratch rehearsal.

## Measured in scratch

**Boundary check (`Check/`).** It compiles the player's own `Geography`, `MapView`, `Wayfinding`, `Walking`, `Simulation` and `Parking` sources. The points are on Vrázova and Svornosti, from the #324 contract. Outputs: `boundary-main.txt` and `boundary-408.txt`.
- **Recovery:**
  - With 408, driving recovers from x 399 and not at x 398. On foot, recovery happens only past 408.
  - NaN and infinite positions recover to the Anděl start.
  - The other three edges are unchanged.
- **Map projection:** at 1.5 px/m, `MapCamera` and the drawing maths of `atlas.py` agree within 0.0001 px. The probes are Anděl, the Na Bělidle cut, the Nádražní join, Svornosti (350.2, −111.69) and the south-west corner, and each round-trips within 0.01 m.
- **Screen sizes:** 1080×2400, 2400×1080, 1024×768, 1920×1080 and 3440×1440 all fit the whole 840 m width. Svornosti stays on screen when the map is centred on it. On main, it is off screen at 1080×2400 and 1024×768.
- **Pins:** a pin at Svornosti is accepted at 408 and refused at 336. Pins past the bound and NaN pins are refused.
- **Old saves stay valid:** a parking record at x 300 decodes `Ok` under both bounds. One at x 380 is `InvalidRecord` at 336 and `Ok` at 408, so moving the bound only accepts more records.

**DistrictRoute budget and memory (`Memory/`).** It compiles the production `FootRoute`, `Walking`, `Simulation` and `Geography` sources of the given checkout and reads its `Ground.bytes`. Outputs: `memory-main.txt` (scratch base, bound 336) and `memory-408.txt` (scratch base plus this installer with `--with-outer`).

| | Bound 336, `MaxCells` 220×660 | Bound 408, `MaxCells` 240×660 |
| --- | ---: | ---: |
| `MaxCells` | 145,200 | 158,400 |
| Whole-district coarse grid (3.6 m) | 215 × 655 = 140,825 | 235 × 655 = 153,925 |
| Fits the budget | yes | yes (would not fit 145,200) |
| Bytes per cell (8 arrays: 7 × 4 B, 1 × 1 B) | 29 | 29 |
| Cell arrays | 4,210,800 B | 4,593,600 B |
| `new DistrictRoute()` allocates (measured) | 4,271,256 B | 4,654,056 B |
| Warm `Plan()` allocation | 0 B | 0 B |

So the budget increase costs 382,800 B per `DistrictRoute`, allocated once in its constructor; every plan reuses the arrays.

**Walk across x 336 (same check).** Car parked on Vrázova, walker placed by the production `WalkModel.Arrive`:
- Inside the old bound (car x 250, walker x 330): `Staged`, 7 points, 80.3 m, under both bounds.
- Across the seam (car x 300, walker on Svornosti at 350.2, −111.69): `StartBlocked` at 336, `Exhausted` at 408 (9,914 cells expanded, fine lattice tried). There is no ground east of 336 in the scratch `Ground.bytes`, so no path is found. This case must be re-run once Ground is baked to 408; it is not a pass yet.

**Existing checks** (`run_checks.py`; `checks-main.json`, `checks-408.json`):
- 16 projects. All pass on the scratch base.
- With the installer, 15 pass. MapView, DrivePin, ParkingMemory, Parking, ParkingPlaces, Route, RecoveryStress, Wayfinding, StreetSearch, DistrictMap, FootRoute, Walking, DestinationReach, Navigation and PhotoWalk all pass.
- **PedestrianAccess fails** at "Edge east". It walks out at x 394, z ≈ −984, but the scratch ground has no tiles east of 336 there, so the walk falls back to on-foot recovery. It passes once ground covers the whole 336–408 strip.

**Ground still has to cover the strip.** Recovery also fires when `!ground.Contains(x, z)` (`PragueGame.cs:1155`). With today's `Ground.bytes`, every point east of 336 has no ground cell: the end of Vrázova, Svornosti, the Plachty corner, and x 398 and 408. So the patch is safe, because nobody can fall through, but a driver is still recovered at x 336 until Ground is baked out to 408. The bound covers the **whole height of the map**, 72 × 2352 m, not only the route block. #336's scratch hook adds only x 336–432 at z −240…144.

**The street bake fails at 408.** With `OUTER = 408` on top of the #324 and #336 installers, `street.py` stops with `GEOSException: Overlay input is mixed-dimension`. That happens in the **old** tile (144, −240, 336, −48): the clipped layer carries zero-width LineStrings along x = 336, at z −150.5…−141.9 and −84.2…−82.8. They come from the #324 paving, which is still clipped at the old edge. Either clip that paving to the new `OUTER`, or keep only the polygon parts before `intersection` in `triangles()`. That decision belongs to 449 or the integrator; this packet does not edit `street.py`.

**HUD atlas.** `atlas.py` ran with `OUTER = 408` and rendered 1260×3528 (1,334,977 B, against 1,305,060 B on main).
- Compared with main's `District.png`, 99.64 % of the old area is identical. Every difference over 8 lies in x 70…335, z −187…−21, where the #324 return is drawn.
- At Vrázova (290, −86.2) the pixel is road grey (144, 161, 161); on main it is the dark background.
- East of 336 (the Vrázova end, Svornosti, the Plachty corner) the pixel stays dark, because #324's paving stops at 336.
- `bounds.py --compare-atlas` reproduces these figures.

**StreetMask, three choices:**
- **Extend at 1680×4096, the installer's choice:** 0.5 m per texel, the same origin, and the old texel grid unchanged. The original `lightmap.py` draws its noise at the full map shape, so changing the width alone reshuffled wear and moisture across the whole district: G changed by 9.05 on average and B by 50.9, while only 113,811 of 6.29 M old texels stayed identical. With the two-block noise in the installer, 98.83 % of the old area is identical. The 73,594 texels that differ lie in x 272.5–336 and are all ambient occlusion from buildings east of 336, which is real new geometry. 27,890 of them are west of x 318, with a largest step of 9.
- **Extend while keeping 1536 px:** 0.547 m per texel, and every old texel is resampled. Not recommended.
- **Keep the old mask and shader:** `Reflections.jpg.meta` has `wrapU: 1` (clamp), and StreetMask is sampled through `sampler_CityMap`. So x > 336 would repeat the edge column for 72 m, with no misregistration elsewhere.
- **Cost:** 6,291,456 → 6,881,280 px (+9.4 %), about +2.36 MB at 4 B/px before mips (mipmaps are on). Unity's actual import format was not checked.

## Still needed

- Ground and Street bakes out to x 408 along the whole height of the map. The bake fails at the shared x = 336 seam (see above). `PedestrianAccess` and real crossings of the strip depend on it.
- A routed walk across x 336 (the `Memory/` case gives `Exhausted` until Ground covers the strip).
- None of the following was run, because they need Unity or a working 408 bake:
  - on-foot door reach east of 336
  - a parking restore east of 336 on real ground
  - minimap and controller input in the player
  - lightmap and terrain shading in Unity
- Distant terrain (`Architecture/Distance`) still starts at its own edge. Whether its first ring overlaps the new strip was not checked.
- The own tests of the four patched Python tools (TramRide, ParkingMemory, BenchStudy, PhotoWalk) were not re-run with 408; some may compare against outputs baked at 336.

Sources: route points from the #324 route contract v1 (`9d8869c`), derived from OpenStreetMap (ODbL 1.0). No new data or art.
