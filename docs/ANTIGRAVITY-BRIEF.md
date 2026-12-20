# Grand Theft Valka: project brief for Google Antigravity agents

As of 20 December 2026, `main` at `0d4a9f3`. A living copy of this brief is kept by the orchestrator; update this file in a PR when it drifts.

## How to use this brief

This brief lets several Google Antigravity agents work on the [Grand-theft-Valka repository](https://github.com/alexpaur66-ai/Grand-theft-Valka) at the same time without clashing. It describes the state of `main` at commit `0d4a9f3` (20 December 2026, 04:39 UTC). Anything marked *unknown* or *not verified* was not checked for this brief.

Antigravity reads the root `AGENTS.md` by itself (verified in the [Antigravity rules docs](https://antigravity.google/docs/rules/) on 19 December 2026). `GEMINI.md` and `CLAUDE.md` only point to it. `AGENTS.md` is the binding rulebook; this brief adds context and a work list. Where the two differ, `AGENTS.md` and the owner win.

### Read before editing

1. `AGENTS.md` (onboarding, locks, what to verify).
2. `CONTRIBUTING.md` (clean checkout, hand-off questions).
3. `unity/README.md`, section “Working on the game” (where each system lives, check commands).
4. `unity/Tools/Smichov/README.md` (how the street and ground bake works, rebuild order).
5. Your assigned GitHub issue, every open pull request touching your files, and the latest comments on [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7).

`docs/PLAN.md` was last changed on 17 December and is partly out of date: it still treats the period as an open question and the 1974 GT as the start car. The owner has since decided both (see the next section).

### Who is who

| Role | Who | What they may do |
| --- | --- | --- |
| Owner | GitHub `alexpaur66-ai` | Sets direction, plays builds on their Windows PC, approves deletions, repository and CI settings, and anything posted outside the repo |
| Orchestrator | The coordinating Claude session | Hands out tasks, keeps the overall lock list |
| Workers | You, and other Claude, Codex or Antigravity agents | Change the project on their own branch, open a draft PR, stop at review |
| Integration officer | One designated Claude thread | The only one who changes `main`. Reviews, runs the batched PC build and Smoke, merges ordinary work once that passes |

Hard rules from the owner: no invented facts (say what is measured, estimated or unknown), and nothing goes out of the repo (email, form, post on another site) without the owner reading the exact draft first. Never merge, delete branches or files, force-push, or change repository or CI settings yourself.

### Repository access

The owner decided on 20 December 2026 that Antigravity agents get direct access to this repository, not a fork. Push only your own branch (for example `agent/42-curb-contact`) and open a draft PR from it to `main`. Never push to `main`, never force-push, and never push to another agent's branch.

Recommended safety net: protect `main` on GitHub so a direct push is refused. The repo already has a ready ruleset in `.github/rulesets/prague-drive-main.json` (described in `CONTRIBUTING.md`, "Main branch protection"). Only the owner changes repository settings; agents must not try to.

## Goal and the owner’s priorities

The goal is an open-world, present-day Prague district in Unity, with streets and buildings as close to the real ones as the open data allows. The playable area is Smíchov: a continuous 3.2 km free drive from Anděl up about 92 m to Pod Děvínem and K Závěrce, plus side streets and walking.

The owner’s decisions, newest first:

| Date (UTC) | Decision |
| --- | --- |
| 2026-12-19 15:20 | Priority 1: Pod Závěrkou and Na Konvářce rich and true to life. Priority 2: Anděl much grittier (dirt, litter, homeless and junkie-looking people). Look target is “GTA 5 level” as a quality bar only; nothing is copied from any game. |
| 2026-12-19 15:35 and 15:38 | Standing rule: around streets being refined, add without asking the houses just past the game edge, side alleys, courtyards seen from the street, trees, lamps and signs round corners, parked cars, tram stops and lines, corner shopfronts, walls and garages behind houses, skyline, and people and traffic flowing in from neighbouring streets. |
| 2026-12-18 18:45 | Present day, not 1974. The start car is a modern crossover; the 1974 Vltava GT stays as an optional classic (F5). |
| 2026-12-17 17:44 | Refine Smíchov; do not grow into new districts. A growth design exists but is parked. |
| 2026-12-17 | Sandbox, no missions: random life anywhere. Pedestrians should react when hit instead of vanishing; shops and streets should not feel empty. |
| 2026-12-16 | IPR Budovy 3D may be used for house heights, with a credit line. |

Other settled points (from `docs/PLAN.md`): no paid assets, no private family material, licence and source notes next to every dataset. The Unity game is the main product. The browser game at the repo root (a fictional Malá Strana) is a separate older prototype; whether it is still the playability reference is an open question to the owner.

## Repository map and architecture

The Unity game builds the whole district at runtime from baked binary resources; there is no hand-edited scene. Python and Node generators in `unity/Tools/` turn open data into those resources, and .NET 8 console projects in `unity/Checks/` test the C# game code without a Unity licence.

| Path | What it is |
| --- | --- |
| `unity/` | Unity 6000.3.30f1 project, URP 17.3.0, Windows x64 Mono. `Packages/manifest.json` lists only URP and built-in modules |
| `unity/Assets/Scenes`, `unity/Assets/Editor/DesktopBuild.cs` | Empty start scene; build menu (**Prague Drive → Build Desktop**, **Check Project**) |
| `unity/Assets/PragueDrive/Runtime/PragueGame.cs` | Game entry point (about 1,290 lines). Creates the district at runtime. Features are added as `PragueGame.<Feature>.cs` partial files |
| `unity/Assets/PragueDrive/Runtime/DrivePanel*.cs`, `FlatView*.cs` | HUD, menus, walk-in interiors (flats, Fotografie print shop, café) |
| `unity/Assets/PragueDrive/Simulation` | Car handling (`DriveModel`), tyre contact, body motion |
| `unity/Assets/PragueDrive/Geography` | District queries over the baked ground |
| `unity/Assets/PragueDrive/Crowd`, `Traffic`, `Transit`, `Walking` | Residents (`StreetLife`), moving cars (`StreetTraffic`), tram, walk model |
| Other folders under `PragueDrive/` | One folder per feature: Atmosphere, Grit, Events, Jobs, Economy, Vehicles, Photo, Radio, Sound, Minimap, Navigation, Replay and more |
| `unity/Assets/PragueDrive/Resources/` | Baked data the game loads: `Smichov/*.bytes` (18 files incl. Ground, Street, Houses, Fixtures, Foliage), `Architecture/*.bytes` (Anděl, Distance, FarBand, Outer), textures and CSVs |
| `unity/Tools/` | About 60 generator and evidence folders. Key ones: `Smichov/` (street, ground, houses, fixtures, foliage, gardens), `Architecture/` (Anděl, distance ring, far band, landmarks), `Fleet/` (parked cars), `Traffic/`, `Crowd/`, `Survey/`, `KeyMap/` |
| `unity/Tools/Smichov/data/` | Source extracts: `buildings.json`, `roads.json`, `route.csv`, `*-collisions.json`, `model-heights.csv`, `model-roofs.csv`, with `SOURCES.md`, `ELEVATION.md`, `ROADS.md`, `SURROUNDINGS.md` |
| `unity/Checks/` | 78 standalone .NET 8 check projects. Each compiles game sources directly (for example `Compile Include="../../Assets/PragueDrive/Simulation/*.cs"`), warnings as errors |
| `unity/Tools/metadata.py` | Validates Unity resource names, GUIDs and `.meta` files; `--write` creates metadata for supported generated types |
| `unity/Notices/CREDITS.txt` | The only licence notice the Windows build copies |
| `scripts/windows/PragueDrive.ps1` | Windows helper: Inspect, Build, Smoke, Play |
| `scripts/lock-board.py` | Lists open PRs, the files each touches, and overlaps, including any PR touching a `.bytes` bake pack |
| `scripts/setup-cloud-checks.sh` | Installs the Python venv, pmtiles, Blender and fonts the generator checks need, under `/tmp` |
| `docs/` | Plan, Windows handoff, key sheet (generated from `unity/Tools/KeyMap/keymap.json`), films and stills |
| Repo root (`src/`, `test/`, `index.html`, `package.json`) | The older browser game, Node 24. `npm run check` tests and packages it |

Coordinates: metres from Anděl, +X east, +Y up, +Z north. Browser geometry faces −Z, so convert it once. A game building id is 2^45 + its OpenStreetMap way id.

The repository is public and about 1.4 GB on GitHub (local `.git` 384 MB packed for a single-branch clone). Big bakes add tens of MB per change, so keep rebakes to what you need.

## Data and bake pipeline

Generators read the extracts in `unity/Tools/Smichov/data/` and write the baked resources the game loads. A change upstream can force several downstream rebakes, and `street.py` runs three times in the full order because later stages add collision rows that the ground must include.

Full rebuild order, from `unity/Tools/Smichov/README.md` (run from the repo root, Node 24 plus Python 3.12 with numpy, shapely, Pillow, scipy, fonttools; the sign generator needs DejaVu Sans Condensed Bold). Rebuild only the smallest affected set.

1. `route_heights.py --check`, then `road-textures.mjs`
2. `buildings.py` (Houses), `Architecture/distance_art.py`
3. `foliage.py`, `fixtures.py`, `SouthCourt/court.py`
4. `street.py` (Street and Ground, first pass)
5. `Architecture/distance.py --linked` (Distance), `Fleet/build.py` (parked cars), `gardens.py`, `Terminal/build.py`
6. `street.py` (second pass)
7. `banks.py`, `details.py`, the Domovy and SouthGardens tools, `Konvarce/layer.py`
8. `street.py` (third pass)
9. `DomovyLife`, `SouthCourt --pack`, `drive_plan.py`, `tactile.py`, `lightmap.py`, `atlas.py`

Facts about the formats and ordering that bite:

- `Ground.bytes` is gzip-compressed PG01: groups of triangles, then oriented collision rectangles (X, Z, half width, half length, clockwise yaw in degrees). Kerbs rise 14 cm and have no blocking walls.
- Collision rows come from `data/*-collisions.json` (fixtures, foliage, fleet, garden, terminal, distance). Several checks pin these rows **by index** (`check_route_heights.py` survey prefix, Verge, LinkFurniture). `street.py` keeps the first `FIXTURE_ORIGINAL_COUNT = 442` fixture rows and `FOLIAGE_ORIGINAL_COUNT = 2136` foliage rows in place; later rows go last.
- `check_route_heights.py` also pins a SHA-256 of the whole wall stream (`*_WALLS_SHA`). Any change to the collision stream must update that hash in the same commit.
- Records in `buildings.json` also drive ground pads through `geometry.elevation()`. New records go at the end of the file; promoted distance blocks stay listed in `distance-sites.json`.
- Parked cars are one mesh (72 cars, 472,207 triangles); rebuilding them reruns `street.py`.
- Any change to `DriveModel` needs `unity/Checks/StreetFeel/make_prototype.py` and `unity/Tools/RideInterpolation/make_traced.py` regenerated (`*.g.cs`), or CI fails.
- Commit each generator together with the resources it baked, plus their `.meta` files.

## Locks and file ownership

Your lock is the “files I will touch” list on your draft PR. Stay inside it; to add a file, ask on the PR and wait. Before claiming, run `python3 scripts/lock-board.py --files` to see every open PR’s files and overlaps.

| Shared area | Rule |
| --- | --- |
| Street and ground bake (`Street.bytes`, `Ground.bytes`, `Fixtures.bytes`, `Foliage.bytes`, `Gardens.bytes`, `Konvarce.bytes`, `Terminal.bytes`, `Details.bytes` and the `data/*-collisions.json` they read) | One queue, one job at a time |
| House bake (`Houses.bytes`, `Distance.bytes`, `buildings.json`, `distance-sites.json`, `model-heights.csv`, `model-roofs.csv`) | Second queue, one job at a time |
| `Runtime/PragueGame.cs`, `Runtime/DrivePanel.cs` | Do not edit in feature work. Add `PragueGame.<Feature>.cs` and your own folder, and self-start with `[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]`. If you truly need a hook, ship it as a `.diff` file in your folder; one wiring PR applies all hooks |
| Scenes, shared atlases, `Packages/manifest.json`, `ProjectSettings/` | One change at a time, owner-approved |
| `.github/workflows/` and CI suite list | Owner approval only |
| `unity/Notices/CREDITS.txt` | Held by integration; put credits in a `SOURCE.md` beside your data and ask the officer to fold them in |
| Keys | No new F-keys without the officer; `unity/Tools/KeyMap/keymap.json` is the source and `docs/KEY-SHEET.md` is generated from it |

Safe without a lock: a new folder under `unity/Assets/PragueDrive/<Feature>/`, a new `unity/Checks/<Feature>/` project, a new `unity/Tools/<Feature>/` generator that writes only its own new resource file, and research notes.

## Checks, CI and the PC gate

A change is ready for review when its own checks pass locally, CI is green on the PR, and you have listed the commands and results on the PR. It reaches `main` only after the integration officer’s batched Windows build and Smoke pass.

### Local checks

- Unity metadata: `python3 unity/Tools/metadata.py`
- One C# check: `dotnet run -c Release --project unity/Checks/<Suite>` (needs .NET 8; in a fresh cloud container install it with Microsoft’s `dotnet-install.sh --channel 8.0`). All suites take about 10 minutes.
- Python tests: `python3 -I -B -m unittest discover -s <dir> -p 'test_*.py'`. Generator checks: `python3 -B -E -s <script> --check`.
- Generator dependencies: `scripts/setup-cloud-checks.sh all`, then `source /tmp/cloud-checks/env.sh`.
- Browser game: `npm ci`, `npm run check`, then `npm run check:drive` (Python Playwright and Chromium).
- The full list of commands CI runs is in `unity/README.md`, “Working on the game”. A one-command `run_checks.sh` exists only on draft PR #406.

### CI on GitHub (`.github/workflows/`)

| Workflow and job | What it runs |
| --- | --- |
| `prague-drive.yml`, *Check Unity assets and driving simulation* | `metadata.py`, terrain and input checks, landmark tests, about 80 standalone C# suites, ride and camera at 30–240 Hz, wet-road and crossover runs |
| `prague-drive.yml`, *Test, package and drive* | Street and building data checks, Python unit tests, `npm run check`, packaged browser drive to Kampa in Chrome |
| `windows-setup.yml`, *Inspect checkout on Windows* | Windows helper script tests; runs only when `scripts/windows/`, Resources or the Unity version change |

CI has no numpy or shapely, so it cannot see bake drift (a generator whose output no longer matches the committed resource). Run the generator’s `--check` yourself whenever you touch its inputs. CI does not compile the project in Unity, so a green CI does not prove the Unity build.

### The PC build and Smoke gate

There is no cloud Unity build. Unity runs only on the owner’s Windows PC (NVIDIA RTX 4060), from the owner's own build folder. Workers never edit or switch branches in that folder; on the PC, use your own separate folder.

The integration officer batches several PRs into one round: build the Windows player (**Prague Drive → Build Desktop**, or `scripts/windows/PragueDrive.ps1`), then run `./scripts/windows/PragueDrive.ps1 -Action Smoke -SmokeOutput '<local folder>'` (add `-CaptureViews` for the five view captures, and a second run with `-OriginalLook` for the old light). A pass needs exit code 0, a passing JSON report and the PNG captures. The owner asked that game launches on the PC stay infrequent and batched, never one launch per PR. A GameCI cloud build workflow exists only as draft PR #376 and is stopped by the owner’s choice.

### What Antigravity cloud agents can and cannot do

Antigravity agents work in the cloud with only a GitHub clone: no Unity, no access to the owner’s PCs. They cannot build, play or Smoke-test the game. They work on branches, run the checks that work in a plain Linux container, push draft PRs, and leave the Unity build and Smoke on the owner’s gaming PC as the merge gate.

What runs in a plain cloud container, all installed under `/tmp` so nothing lands in the repo:

- .NET 8 via Microsoft’s `dotnet-install.sh --channel 8.0`: every `unity/Checks/*` suite and the other C# checks.
- `scripts/setup-cloud-checks.sh all`, then `source /tmp/cloud-checks/env.sh`: a Python venv with numpy, shapely, scipy, Pillow, pmtiles and friends, plus Blender and fonts, for the generator `--check` runs.
- Node 24 with `npm ci`: `npm run check` and the `.mjs` tools.
- Unity-only behaviour (rendering, shaders, URP settings, input, frame times) cannot be verified in the cloud. Say so on the PR and list what the PC round should look at.

Not verified: which network hosts an Antigravity cloud container can reach. Earlier cloud sessions reached the OSM API, ČÚZK, geoportalpraha.cz, Panoramax and Commons, but not overpass-api.de, the Mapillary API or Geofabrik.

## Learned rules and pitfalls

Each rule below cost at least one failed build or check round.

1. **Hooks as patch files.** Never edit `PragueGame.cs` or `DrivePanel.cs` in a feature PR. Put the hook in your folder as a `.diff`; one wiring PR applies them together.
2. **Smoke flag.** `PragueSmokeChecks` is a player-only class. Use it only in `Runtime/PragueSmokeRun.cs`. Elsewhere test for the plain string `"--prague-smoke"` in `Environment.GetCommandLineArgs()`. `metadata.py` fails the build otherwise.
3. **Collision rows.** Append new collision rows at the end of their stream, never between existing rows, and update the whole-stream hash (`*_WALLS_SHA` in `check_route_heights.py`) in the same commit. New house walls go last in `street.py` (`EDGE_HOUSES` on PR #407).
4. **Buildings and distance sites.** Append new records at the end of `buildings.json`. Never remove a record from `distance-sites.json`; a block promoted to a full house stays listed and is skipped through `promoted.json`.
5. **Ground rebakes cascade.** Any `Ground.bytes` rebake that includes newer lamp or locker colliders can break FootRoute replays, PhotoWalk sightlines and pinned prefixes. Run FootRoute, Crowd and PhotoWalk checks after every Ground rebake.
6. **Colour grading.** Never switch URP `colorGradingMode` at runtime unless the pipeline asset itself is HDR; the build strips the HDR grading variants and the picture goes black or blown out. The SSAO renderer feature must stay active in `PragueRenderer.asset` or its shader variants are stripped.
7. **Generated C#.** `DriveModel` changes need `make_prototype.py` and `make_traced.py` rerun.
8. **Merges, not rebases.** Update a shared branch by merging `origin/main`; never force-push. Do not `git stash` with an uncommitted bake in the tree; it has swallowed a bake before.
9. **Third-party code.** Only MIT, Apache-2.0, CC0 or CC BY material, with the licence file seen. Add its notice to `CREDITS.txt` through the officer (soft-mesh from #416 and ActiveRagdoll from #434 are still missing there).
10. **Real places.** Never claim a specific house is matched from its footprint alone. Label every façade, shop or interior detail as measured, estimated or invented. Shop names and interiors are fictional.
11. **Private material.** Google Street View screenshots, personal photos, saves, logs and build output never go into Git.

## Open data sources and licences

Every source below is already in use or verified as open. Keep the credit line with any derived file, and add new credits to a `SOURCE.md` beside the data. Full credit text: `unity/Notices/CREDITS.txt`.

| Source | Used for | Licence and credit |
| --- | --- | --- |
| [OpenStreetMap](https://www.openstreetmap.org/copyright) (route extract and API map calls) | Streets, 633+ building outlines, shop categories, parking lots, address points | ODbL 1.0, “© OpenStreetMap contributors” |
| ČÚZK ZABAGED DMR 5G | Route heights and lidar ground (road within 0.61 m of lidar, RMS 0.10 m, measured 16 Dec) | CC BY 4.0, “ČÚZK, 2026” |
| IPR Praha Budovy 3D (sheets 7-1 to 8-3, model months 2009–2020) | House heights and roof shapes, far skyline | CC BY 4.0, “Datový podklad © IPR Praha” (owner-approved 16 Dec) |
| IPR Praha ArcGIS layers (storeys, building age, greenery, paid parking, technical-map points) | Storey counts, tree points, lamps, signals, drains | CC BY per the [catalogue feed](https://opendata.geoportalpraha.cz/api/feed/dcat-ap/2.1.1.json) |
| IPR Praha leaf-off orthophoto, March 2025, 5 cm | Roof and wall types on the hill | CC BY |
| IPR Praha photorealistic 3D viewer (summer 2023) | Visual reference only, no mesh download | CC BY per catalogue; viewer only |
| Wikimedia Commons photos | Façade references (Na Konvářce, Zlatý Anděl) | Per file: CC BY, CC BY-SA 2.5–4.0, CC0; BY-SA requires the same licence on adapted work |
| Panoramax | 14 street photos on Na Konvářce (Feb–Mar 2026) | CC BY-SA 4.0 |
| NASA/NGA SRTM | Radar terrain beyond the lidar area | Public domain |
| BigSoundBank | Tram and glass sounds | CC0 |
| ambientCG, Poly Haven, Kenney | Candidate materials and placeholder props | CC0 |
| Barlow and DejaVu fonts | HUD and signs | SIL OFL 1.1; DejaVu licence |
| Code ports: soft-mesh (car dents), ActiveRagdoll (knockdowns) | `Damage`, `Crowd/Ragdoll` | MIT (notices still to add to `CREDITS.txt`) |

Not allowed or not usable: Google Street View and Mapy.cz panoramas (private reference only, never stored in the repo), Mixamo raw files, GPL code (blosm, PhysAnim), repos without a licence file, Quaternius raw files in this public repo (licence not settled). Hosts that have failed from cloud sessions: overpass-api.de, the Mapillary API and Geofabrik.

## Current state, open work and known gaps

The last Windows build passed eight batched PC rounds on 19 December at `4609fe27`; about 50 PRs (#381–#447) went in that day. Only #450 (CI additions) has merged since. The build was not hands-on tested by the owner.

### Known gaps on main (`0d4a9f3`)

- **Ground not rebaked after the lamp and locker merges.** `Ground.bytes` was last baked in #384. #395 and #412 then grew `fixture-collisions.json` from 494 to 1,249 rows. A rebake gives 13,868 obstacles instead of 13,113 (+755, none removed). New lamps, signals and lockers are drawn but likely not solid in the game (inference, not seen on the PC). The fix is draft #407 (13,893 obstacles), waiting for a PC round.
- **11 generator checks fail on main.** First failing merge in brackets: `check_route_heights` (#395); `distance.py --check --linked`, Horizon test, Konvarce frontage, layer and `test_layer`, HillFurniture `test_hill` (807 vs 54), HillParking test (#412); Terminal check (#384); EveningRooms test (#373); PhotoWalk test (#379). #407 fixes route heights, distance, Horizon, frontage and PhotoWalk, but adds BenchStudy, HillLife and `check_konvarce_grade` failures.
- **TakeParked check fails** on main against the Fleet README counts, so it was left out of CI in #450; it needs an owner. The CI suite list also runs Radio twice.
- **Gardens and Details are stale**; draft #448 fixes Details, Gardens needs a street rebake.
- **MIT notices** for soft-mesh (#416) and ActiveRagdoll (#434) are missing from `CREDITS.txt`.
- **Docs out of date:** `docs/PLAN.md` (period question, old priorities), the README intro (still says “drive the 1974 GT”).

### Open pull requests

| PR | State | What it is | Blocked by |
| --- | --- | --- | --- |
| #407 | Draft, baked | Eight edge houses past the hill edge; full Ground, Houses, Distance, Foliage rebake (includes #449) | One PC round; then merge |
| #449 | Draft | Keeps city lamps off distance sites and resident walks | Ships inside #407 |
| #448 | Draft | Rebake Gardens and Details | Forces another Ground bake; held until after #407 |
| #440 | Draft | Parked cars on four of five OSM lots near K Závěrce (bays only, no bake) | Needs #407 merged, then a street bake |
| #411 | Draft | City trees from IPR greenery points | Ground/Foliage queue after #407 |
| #430 | Draft | Classify IPR poles and wall brackets (dry run) | Fixtures queue |
| #421 | Draft | Hill façade sheet to house roof rows | House queue |
| #401 | Draft | Outer heights from Budovy 3D (importer only) | House/Distance queue |
| #406 | Draft | `run_checks.sh`, every Unity check in one command | Review |
| #435, #443, #446 | Draft | Wiring branches for earlier PC rounds | Not for merge |
| #376 | Draft | GameCI cloud Windows build | Stopped by the owner |
| #356, #362, #360, #355 | Open | East bound at x 408, .NET Standard 2.1 compile check, plan note, Commons leads | Stale since 17 Dec |
| #324–#348 (14 PRs) | Open | Older “Anděl return loop” agent batch | Parked; a close note waits for the owner |

Open issues: [#3](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/3) (match hillside façades to footprints) and [#7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7) (team mailbox).

Bake queue: the order set on 19 December puts #407 first, then #401, then #440, #421 and #411 in that order. #430 and #448 have no recorded slot; #448 forces another Ground bake, so it goes after #407. Check the latest #7 comments and `scripts/lock-board.py` before you start a bake.

## Suggested parallel work packets

These packets come from recorded gaps and limits, not new scope. Each owns a disjoint set of files, so lane A packets can all run at once; lane B packets each wait for their bake queue. Claim one by opening a draft PR with its file list, then check `scripts/lock-board.py`. The orchestrator may reorder or replace them.

### Lane A: no bake files, run in parallel

| # | Goal | Files owned | Acceptance check |
| --- | --- | --- | --- |
| A1 | Make the TakeParked check pass against the current Fleet counts | `unity/Checks/TakeParked/`, `unity/Assets/PragueDrive/Vehicles/TakeParked/` | `dotnet run -c Release --project unity/Checks/TakeParked` passes; note on PR that the CI list change needs the owner |
| A2 | Bring `docs/PLAN.md` and the README intro in line with the owner’s decisions (present day, refine Smíchov, priorities) | `docs/PLAN.md`, `README.md` (intro only) | Diff reviewed; no new facts without a source |
| A3 | Draft the soft-mesh and ActiveRagdoll MIT notices | `unity/Notices/CREDITS.txt` only, nothing else | Licence text copied from each repo’s LICENSE file, link to it |
| A4 | Fix the EveningRooms test failure that began with #373 | `unity/Tools/EveningRooms/` | Its unittest passes; if a fix needs a rebake, stop and report |
| A5 | Anděl grit limits: shopping trolleys, bench sleepers, sitters knocked rather than hidden | `unity/Assets/PragueDrive/Grit/`, `unity/Checks/Grit/` | Grit check passes; off-switch keeps the crowd bit-identical |
| A6 | Residents in present-day clothing (item 9 of the period inventory) | `unity/Assets/PragueDrive/Crowd/` (one agent only), `unity/Checks/Crowd/` | Crowd suite passes; palette sources noted |
| A7 | Street events: sound for the five scenes | `unity/Assets/PragueDrive/Events/`, `unity/Checks/Events/` | Events check passes; CC0 sources in a `SOURCE.md` |
| A8 | Hooks owed by recent features, collected as `.diff` files for one wiring PR (TakeParked walk-model hook, photo hunt, knockdown ragdoll) | New `.diff` files in each feature folder | Each diff applies cleanly to `main`; standalone checks pass with it applied |
| A9 | Research: CC BY or CC0 present-day tram and bus 120 body references | A new `unity/Tools/Tram/RESEARCH.md` | Every lead has a licence seen on its page |

### Lane B: bake work, one job per queue

| # | Goal | Queue | Files owned | Waits for |
| --- | --- | --- | --- | --- |
| B1 | Make the Na Konvářce walls solid (`walls.py` collision hook into `street.py`) | Street/ground | `unity/Tools/Smichov/Konvarce/`, `street.py`, `Ground.bytes` | #407 merged |
| B2 | Fix the HillFurniture `test_hill` (807 vs 54) and HillParking failures from #412 | Street/ground | `unity/Tools/Smichov/HillFurniture/`, fixture rows | #407 merged |
| B3 | Move Pod Děvínem bus stops off the grass (Křížová road ends at z −2031) | Street/ground | HillFurniture stops data | B2 |
| B4 | Façade packets P3 and P4 for Pod Závěrkou and Na Konvářce from the survey sheets | House | `buildings.json` rows, `Houses.bytes` | #401, #421 |
| B5 | Real stairs on the hillside entrances | Street/ground | Per the stairs plan; ask for files first | B1 |

Any packet that would edit `PragueGame.cs`, `DrivePanel.cs`, a scene, `Packages/manifest.json`, `ProjectSettings/` or `.github/workflows/` is not in this list on purpose. Ask the orchestrator first.

## Unknowns

- Whether new lamps, signals and lockers are solid in the current build: inferred from the bake, not seen in the game.
- Whether the browser game is still the playability reference (`AGENTS.md` says so; the owner has not confirmed since the Unity work took over).
- Which hosts an Antigravity cloud container can reach.
- Whether Antigravity agents will post on issue #7 directly. Posting inside the repo is allowed; anything outside it needs the owner’s read of the exact draft.
- When the next PC round runs. It depends on the owner’s PC being available.
- The current lock list. This brief lists PRs as of 20 December 07:00 UTC; always re-run `scripts/lock-board.py`.

Sources for this brief: the repository at `0d4a9f3` (`AGENTS.md`, `CONTRIBUTING.md`, `docs/PLAN.md`, `unity/README.md`, `unity/Tools/Smichov/README.md`, `.github/workflows/`, `unity/Notices/CREDITS.txt`), the GitHub open PR and issue lists, and the project’s working notes from 16–20 December.
