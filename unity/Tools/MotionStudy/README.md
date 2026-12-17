# Motion study (tasks 173–175)

Can open animation tools improve how our pedestrians plant their feet? This folder holds a review of four open repositories, an offline measurement of the game's own crowd rig on the real Smíchov ground, and a small original post-pass, `FootPlant.cs`, that fixes the measured cases without touching `Crowd/Stride.cs`.

The offline `FootPlant` experiment combines Lock and Ground, called `Both` below. In this study it cuts planted-foot slide by about 4–6× at 60 and 144 Hz and removes the measured instances of sunk planted feet. The game uses a smaller [pavement correction](#production-pavement-correction).

```sh
dotnet run -c Release --project unity/Tools/MotionStudy -- 10   # seconds per start; prints the tables, then PASS
```

It needs the .NET 8 SDK only. It reads `Ground.bytes`, `Route.csv`, `Track.csv` and `Promenades.csv` from `Assets/PragueDrive/Resources` and compiles the production `Crowd/Stride.cs` and `Crowd/StreetLife.cs` unchanged. No Unity editor or player ran for this study. [`results.txt`](results.txt) is the full output of the command above (the COST line is machine-dependent).

## 173 · Repositories

Checked on 2026-12-17 at the pinned commit of each default branch (shallow clone, files read, nothing built or run). The table with dependencies, security notes and overlap is [`repos.csv`](repos.csv).

| Repository | Pinned commit | Code licence | Data | Decision |
| --- | --- | --- | --- | --- |
| [orangeduck/Motion-Matching](https://github.com/orangeduck/Motion-Matching/tree/57b7250e0d34a4e456a34d47e24c2f05fdcc711e) | `57b7250` 2025-02-05 | MIT | Database built from LaFAN1, CC BY-NC-ND 4.0 (README) | reference: its `contact_update` foot lock with unlock radius and blended release, and `ik_two_bone`, are the ideas `FootPlant` re-implements from scratch |
| [Unity-Technologies/animation-jobs-samples](https://github.com/Unity-Technologies/animation-jobs-samples/tree/8345d25a8e4898b9d10415eda1cdb64faa5a9fdf) | `8345d25` 2020-12-22 | Unity Companion License | none | exclude: `TwoBoneIKJob` needs an Animator per resident; our crowd writes Transforms straight from `Stride.Joints`; project is Unity 2018.2 |
| [sebastianstarke/AI4Animation](https://github.com/sebastianstarke/AI4Animation/tree/98aff6c87d73e4af0cbf50df2586f58532475662) | `98aff6c` 2026-04-17 | none at root; README says research/education only | CC BY-NC 4.0 | exclude: non-commercial |
| [ubisoft/ubisoft-laforge-animation-dataset](https://github.com/ubisoft/ubisoft-laforge-animation-dataset/tree/94084601bacdf9cc3764b5c73daaeccae6035fac) | `9408460` 2021-11-22 | — | CC BY-NC-ND 4.0 | exclude: licensed motion data |

Unity's Animation Rigging package repository asked for credentials from this container, so it was not reviewed; it would also be a new package.

## 174 · Measurements on our rig

Each run resets the district at all six `FreeDriveMap.Starts`, steps `StreetLife` with the GT parked there, and solves `Stride` for every visible walker (role 0). "Detail" is the near mesh (within 20 m, `Resident.Batch`), "far" is the far mesh. `Stride.FitShoe` only runs within 48 m, so the far band mixes fitted and unfitted feet. A foot is planted when `Stride.Contact` > 0.98; slide is the horizontal travel of the lower sole end (heel or toe) over one stance. "Uneven" means the heel and toe pavement heights differ by more than 3 cm, or the pavement under the sole is more than 3 cm off the root height (kerb edges, steps, grade). A knee is "straight" when hip-to-ankle reaches 2 × 0.432 m less 2.5 mm.

60 Hz, 10 s per start (10 and 144 Hz in `results.txt`):

| Pass | Band | Stances | Slide p95 / max (cm) | Sunk >1 cm | Floating >2 cm | Straight knee | Pelvis drop mean / max (cm) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Stride | detail | 249 | 27.8 / 46.7 | 0.00% | 0.00% | 6.30% | 0 / 0 |
| Stride | far | 869 | 23.5 / 48.7 | 10.54% | 0.99% | 6.91% | 0 / 0 |
| Lock | detail | 249 | 4.3 / 20.5 | 0.23% | 0.00% | 0.76% | 0.1 / 2.2 |
| Ground | far | 869 | 23.5 / 48.7 | 0.00% | 0.00% | 0.53% | 0.3 / 6.0 |
| **Both** | detail | 249 | **4.3** / 20.5 | **0.00%** | 0.00% | 0.61% | 0.3 / 3.5 |
| **Both** | far | 869 | **4.0** / 37.3 | **0.00%** | 0.00% | 0.39% | 0.3 / 6.0 |

At 144 Hz the current slide p95 is 28.5 cm (detail) and 24.6 cm (far); Both gives 5.4 and 3.5 cm. At 10 Hz contact sampling is coarse and Both only reaches 14.1 / 10.8 cm. Every pass keeps both leg bones at exactly 0.432 m (error < 0.0001 m). No swinging sole went below the pavement in any run.

- All 31 near stances that slid more than 5 cm at 60 Hz contained a planted sample while the resident was yielding or had a `Walk` weight below 0.99. At 144 Hz, 34 of 57 did. The counter tracks each foot separately from touchdown to lift-off. `Stride.Foot` already moves the stance foot backwards at the walking speed.
- Beyond 48 m, where `FitShoe` is skipped, a shoe uses the root's pavement height. In the full far band, 10.5% of planted samples sank more than 1 cm. In the near band, where each shoe is fitted, the parked-route test had zero instances.
- The original leg reaches full extension in about 6–7% of leg samples. In the prototype, the pelvis drops a few millimetres on most corrected frames to keep some knee bend. The largest measured drops were 3.5 cm nearby and 6 cm in the far band.

## 175 · `FootPlant.cs`

An original, Unity-independent post-pass (about 170 lines) over `Stride.Joints`:
1. **Lock:** on touchdown remember the world position of the lower sole end; carry it across the heel-to-toe roll; while planted, shift the ankle back onto it. Release when the foot lifts or the anchor falls more than 0.15 m behind (turning on the spot, giving way); the offset then halves every 0.06 s.
2. **Ground:** sample the pavement under heel and toe; a planted sole's lower end goes onto it, a swinging sole is lifted to clear the higher end by 3 cm. Corrections are clamped to ±0.22 m.
3. **Re-solve:** if an ankle is now out of reach the whole body above the ankles drops (max 0.25 m), then each leg is solved as two 0.432 m bones in its original bend plane, rotating the thigh and shin by the shortest arc so their twist is kept.

`Mode.None` returns the pose bit for bit, a paused frame (dt = 0) holds the corrected pose exactly, and two runs give the same hash. The timed pass allocates zero bytes per pose after warm-up. See the COST line in [the results](results.txt).

## Production pavement correction

[See both stances](../../../docs/unity/gait-detail.jpg) · [Anděl walk-by](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/gait-yield-ab.mp4) · [Plzeňská turn](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/gait-turn-ab.mp4)

The split-screen videos compare the same people, clock and camera using the actual skinned meshes, shader and street packs in offline Vulkan. In the 60 Hz test across six starts, the 95th percentile of ground travel during a planted step fell from 27.8 cm to 10.8 cm. The unconstrained experiment reached 4.3 cm but moved the ankle abruptly by as much as 10.5 cm between frames in a separate stress test. The integrated version reduced that sudden change to 3.8 cm while preserving the walker's reach. Some slide remains, especially when a resident yields and turns around.

[StreetCrowd](../../Assets/PragueDrive/Crowd/StreetCrowd.cs) applies [PavementGait](../../Assets/PragueDrive/Crowd/PavementGait.cs) to the freshly solved pose, before drawing the resident and its shoe shadows. The correction follows walkers within 20 m and fades from 15 to 20 m. It holds the planted sole with a bounded horizontal offset and releases that offset during swing. Seated, standing and locker poses continue to use `Stride` directly.

The full experiment can abruptly change ankle position after a turn, when the anchor relocks, or when a foot crosses a ground discontinuity. The production pass limits lateral correction to 18 cm and checks the pavement under both sole ends. It limits how fast the offset changes, carries the reachable offset into the next frame, and lowers the body by up to 2.6 cm in the rig frame when the legs need more reach. The hands and umbrella follow the same body translation. A resident's correction is cleared when they leave the near band, become invisible or reset. It uses the existing ground and clothing data. The study references above supplied ideas and no imported motion data or code.

The [Crowd checks](../../Checks/Crowd/GaitChecks.cs) cover stance travel, bone lengths, shoe grade and kerb crossing at 10 and 60 Hz. They also check umbrella grip alignment, pause, culling, reset and per-frame allocation. The offline study remains available for comparing the original four modes and their full-body effects.
