# Moving local traffic on the Anděl return (tasks 476–478)

One civilian car (lane 12, `@Na Bělidle return`, hatchback model 0) drives the public return from #324: shipped Na Bělidle east from its west end, through the old cut, Staropramenná south, Vrázova east, Svornosti south, Jindřicha Plachty west, then Nádražní north to the end of OSM way 57403672. Every leg is OSM `oneway=yes` in the driving direction; the Lidická busway and destination-only roads are never used. It is an ordinary `StreetTraffic` lane, so yielding, zebra holds, walker braking, hidden arrivals and departures, F9 capture slots and the 120 Hz world step are the production ones. Nothing here changes runtime code beyond the anchored lane and voice count edits below. New files only; not applied; not run in Unity.

Pinned inputs (read in temporary space, never edited): #324 `9d8869c` (route contract v1), #336 `4aa8b4a` (grade, for the rebake), #334 `f3c67f2` (`layout.json` zebras). Base: main `6f03d24`. The east bound is X = 408 in scratch only, as decided on issue #7; the production `OUTER` edit is the integrator's.

## Run

Needs Python 3 with NumPy, Shapely ≥ 2.1 and SciPy (street bake), and the .NET 8 SDK.

```sh
python3 unity/Tools/Traffic/AndelReturn/pinned.py          # fetch the pinned files into ./pinned (git-ignored)
python3 -m unittest discover -s unity/Tools/Traffic/AndelReturn -p 'test_*.py'
python3 unity/Tools/Traffic/AndelReturn/run_check.py         # ~55 s; scratch in /tmp/andel-return-traffic
```

`run_check.py` copies the checkout's `unity/` tree, applies #324's street installer, sets X = 408 in `surfaces.py` and `AndelReturn/study.py`, applies #336 and this installer, rebakes `street.py` and `Traffic/bake.py`, then runs `geometry_check.py`, `unity/Checks/Traffic` and `Check/` (output in `check-output.txt`, geometry in `geometry.json`).

## Integration (`install.py`, not applied)

Eight anchored edits, each matching exactly once, in 7 files; dry run by default, refuses CRLF and a second run:

- `Traffic/bake.py`: append this lane after the eleven shipped lanes (indices, voices and replay slots of lanes 0–10 keep their meaning). It refuses a padded body (1.04 × 2.26 m) that leaves asphalt ∪ stone, because Na Bělidle east of the cut is sett.
- Sound: `DriveSynth.TrafficVoices` 11 → 12, field `Car11`, `Listen(11, …)` in `PassingCar.cs`, `frame.Car11 = Hear(11)` in `DriveSound.cs`.
- Checks: `Checks/Traffic` lane count 12 and cobble allowed under lane 11 only; `Checks/Sound/TramRide.cs` hears lane 11; `Checks/RecoveryStress` expects twelve lanes.

Order: #324 installer, X = 408, #336 installer, this installer, then `python3 unity/Tools/Smichov/street.py`, `python3 unity/Tools/Traffic/bake.py`. Until #324 and #334 are on main, run `pinned.py` first; afterwards `lane.py` reads `Smichov/AndelReturn/contract.json` and `Smichov/ReturnMarkings/layout.json` in place. Expected: `Lanes.csv` keeps its first 115,734 bytes and grows by 20,777 bytes (731 samples).

## Lane data

| | Value | Kind |
| --- | --- | --- |
| Length | 730 m (lane station = route station + about 72–91 m; rounding shortens corners) | measured from the fitted line |
| Lane centre | the OSM centreline of each one-way, one-lane street | design: `lanes=1` in OSM; widths from the #324 contract (half-width 2.9 m, Svornosti 3.52 m) |
| Corner rounding | Gaussian radius 7 m, plus 0.6 m left at the Nádražní right turn | design, fitted so the padded body stays on paving |
| Tightest radius | 5.65 m (24° lock needs 5.57 m at the 1.24 m half wheelbase) | measured |
| Cruise | 8.3 m/s (OSM `maxspeed=30` on every leg) | from OSM; corners use bake.py's 1.85 m/s² rule |
| Turns signalled | right at 167, left 232, right 342, right 404, right 670 | from the #324 junctions |
| Zebras | lane slows to ≤ 5.4 m/s within 3.25 m of all nine #334 zebras (stations 160–166, 170–175, 224–230, 237–242, 334–339, 406–411, 509–515, 521–527, 659–664) | OSM zebra nodes via #334 |

For 479–481: their zebra, OSM node 1511563738 (route s 450.6–454.2), is lane stations 521–527; the lane is the only traffic on that westbound leg, so a walker there meets one car from the east.

For 485–487: the lane runs on the street centreline. The padded traffic body is 1.04 m half-width, so a parked row needs to stay outside 1.04 m + margin of the centreline on 5.8 m streets; tell 476 if a parking row forces an offset.

## Checks (scratch, `check-output.txt`)

- Geometry (`geometry.json`): padded body on asphalt ∪ stone at every 0.25 m (0.0 m² off); heading within 6.6° of each OSM way direction (min cos 0.9933); reversed lane gives cos −1 (negative control); nearest shipped lane 126.6 m (Ostrovského), tram line 9.98 m, GT line 73.8 m.
- `unity/Checks/Traffic` with 12 lanes: all pass; 20,733 moving poses (main 16,974), 61 arrivals and 60 departures out of the near field (main 59 / 58), same crossfall 5.1 %, grade 15.3 %, twist 15.5 mm. Includes the Anděl junction lane, tram holds, walker-then-parked-GT on all 12 lanes at 4/30/144 Hz.
- `Check/` (production `StreetTraffic`, `StreetTram`, `DriveModel` on the rebaked Ground):
  - 11 shipped lanes identical frame by frame with and without lane 12 over 240 s at 60 Hz.
  - Free run: 730 m in 101.93 / 101.95 / 101.97 s at 30 / 60 / 144 Hz, never backwards, largest frame step 0.28 m at 30 Hz, yaw rate ≤ 47°/s.
  - Parked player in the lane at stations 160, 300, 520, 700: the car waits 7.0–14.4 m behind (centres), no contact, then finishes after the player leaves.
  - Player 7 m beside the lane every 25 m (60 placements × 200 s): 69 arrivals/departures, nearest 125.6 m from the player.
  - Walker in the lane at 120, 400, 610: car stops 5.1 m short, passes once the walker steps 4.2 m aside.
  - Player backing up towards the queued car (kinematic, 1.5 m/s): the car never moves into it; the player can drive into a stopped car (player-caused overlap), as on every lane.
  - Detector controls: a 5 m jump, an instant 180° turn, a backwards step and a spawn 10 m from the player are all flagged.
  - Budget: `Step` 1.8 → 2.0 µs per frame in this container (noisy), 0 B over 10,000 steps; one more `TrafficView` rig and one passing voice.
- `unity/Checks/Sound` 14 PASS and `unity/Checks/RecoveryStress` all pass on the scratch install.

## Still open

- Not run in Unity: wheel heights, mirrors, the passing voice by ear, F9 frames (capture slots size from `Traffic.Count`, read from code only).
- The reverse case moves the GT kinematically. With `DriveModel.Step` in this harness the GT jumped to (5.9, −84.8) on the new street; I did not trace why. 473–475 owns the runtime bounds and recovery side.
- Occlusion: the new streets have no building walls in `Ground.bytes` yet, so hidden arrivals rely on distance (≥ 125 m) and the shipped walls; once 455–457 adds collisions, arrivals should get rarer, not closer.
- One car only. A second would need a second lane (another voice and replay slot) or a runtime queue; not done.
- The Nádražní tram level crossing in OSM (nodes 7806115604, 7806115605) has no game track within 9.98 m of the lane; if a track is added there, `RailTraffic` will hold the car as on Radlická.
- Lane offsets, speeds and rounding are game design values. OSM tags were read, not surveyed signs.

Map data © OpenStreetMap contributors, ODbL 1.0 (via #324 and #334). Elevation for the scratch rebake: ČÚZK DMR 5G via #324/#336.
