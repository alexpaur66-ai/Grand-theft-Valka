# Two-car assumptions in the game code (main `a845ffa`)

This is a historical inventory for the #305 study. File and line numbers refer to the two-car baseline. The [live simulation](README.md) now supports three vehicle profiles. The non-simulation items below are follow-up integration work before exposing the saloon to players.

## Original installer experiment

| Where | Assumption | With the installer |
| --- | --- | --- |
| `Simulation/DriveModel.cs:17` | `IsCrossover` is the only body state, with a private setter | `VehicleBody body`; `IsCrossover`, `IsSaloon`, `Body` read from it |
| `DriveModel.cs:20–22` | hub geometry is GT or crossover | saloon hubs from #280: 1.21 / 0.68 / 0.285 m |
| `DriveModel.cs:96` | swap is a toggle `IsCrossover = !IsCrossover` | toggle kept for F5 (saloon → GT); new `TrySwitchVehicle(VehicleBody)` |
| `DriveModel.cs:151` | full-throttle pull 5.1 or 5.79 m/s², independent of gear | saloon pull per gear 4.3 / 3.9 / 3.5 / 3.15 |
| `DriveModel.cs:181` | friction brake 9.6 m/s², no engine braking | saloon 8.4 m/s²; lift-off engine braking by gear and rpm; rear-axle traction cap |
| `DriveModel.cs:194–196, 202` | tyre stiffness 90/94, caps 5.65/6.1, yaw inertia 1.65 shared | saloon 80/82, 5.0/5.35, 1.85 |
| `DriveModel.cs:62–64, 246–250` | one shift table for both bodies | saloon table: up at 6.4 / 11.1 / 15.6 m/s, own rpm ratios |
| `Simulation/DriveRide.cs:92` | tread reach .30 or .29 | saloon .28 |
| `DriveRide.cs:224–229` | one pitch and roll response for both bodies | saloon roll gain .0085, cap .078 rad, spring 150, damping 15; more squat and dive |
| `DriveRide.cs:240–252` | crossover rubber stops, else GT 58 mm rigid stop | saloon rigid stop at 75 mm (#280 bump travel) |

## Production changes beyond the installer

- `DriveModel.Body` and `RidePose.Body` carry `VehicleBody`. The existing crossover queries remain available. Selection rejects invalid, unchanged, rolling and blocked choices. Body changes cut interpolation, including on sub-tick frames.
- `DriveModel.ContactHalfLength` is 2.15 m on the saloon and 2.12 m otherwise. Static and moving contacts use it. The default width covers the full mirror span. When adding a saloon to non-simulation features, audit `DriveModel.HalfLength` uses in Traffic, Walking, Crowd, Parking, Signals and Transit. Pass the car's actual length to any player-specific box.
- The inner tyre sets the 24° steering limit. Rear-axle load limits drive on the two rear surfaces in both directions. The service brake and manoeuvre controller share the selected profile's brake constant.
- The rigid 75 mm compression stop accounts for pitch and roll about the shell pivot. Extension stops at 90 mm of droop.
- The generated StreetFeel, RideInterpolation and HillBump models all include the new production partial class. The LookBack reference driver and RideInterpolation trace now capture the body enum.

## Cameras and cabin

- `Runtime/DriveCamera.cs:91, 127, 141` — seat eye, chase lift (+0.22 m) and look height (1.07 / 0.9 m) by bool.
- `Cabin/GtCabin.cs:205, 207` — eye point and pitch (13° / 8°) by `pose.Crossover`.
- `Runtime/GtView.cs:15, 38, 62, 128, 144–261` — one view class loads `Car/Crossover` or `Car/Vltava` and owns either cabin; wipers and seat only for the crossover.
- `Replay/LookBack.cs:104, 115, 211, 397, 414` — replay cut on bool change; wheel radius `.32391` or GT `.309`, so saloon replays would spin wheels about 8 % slow (0.285 vs 0.309 m); camera lift and aim by bool.

## Doors and walking

- `Walking/WalkDoors.cs:59, 60, 79, 114` — door outline, hinge, door centre (.51 / .735 m) and height by bool.
- `FootRoute/WalkBackGuide.cs:17, 44, 63` — remembers a bool; a swap to the saloon would not be noticed as a change.
- `Sound/GtDoorSound.cs:55–83`, `DriveModel.CrossHingeX/Z` — two hinge and latch positions.

## Sound

- `Sound/DriveSound.cs:179`, `Sound/DriveSynth.cs:36, 46, 437, 646, 659` — engine voice is GT or `CrossoverVoice`, mixed by bool. The saloon voice belongs to 395–397.
- `Sound/RailTyreSound.cs:85–169` — rail strike pitch scales by GT/crossover tyre radius ratio.

## Game, HUD and modes

- `Runtime/PragueGame.cs:119–120, 573–592` — two `GtView` fields, swap loads the crossover view lazily and calls `TrySwitchVehicle()`.
- `PragueGame.cs:525, 606`, `Runtime/DrivePanel.cs:107, 325, 484, 493, 556`, `Runtime/PhotoMode.cs:29, 49, 253` — names and labels by bool ("CROSSOVER" / "VLTAVA GT"); F5 help says "Swap GT and crossover".
- `PragueGame.cs:988` — preferences stored only when not crossover; `PragueGame.cs:1009` crossover-only keys; `PragueGame.cs:1146` live mirror only when not crossover (would be on for the saloon).
- `Runtime/GtPaint.cs:19, 43` — two palettes.
- `Atmosphere/ShowerField.cs:167` — rain pane midpoint for the crossover.
- `Runtime/PragueSmokeRun.cs`, `PragueSmokeChecks.cs` — smoke run knows `--prague-crossover` only.
