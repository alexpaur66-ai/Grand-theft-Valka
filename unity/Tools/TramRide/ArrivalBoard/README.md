# Know when to board · stop displays for both tram services (tasks 374–376)

This is the original #293 study. [Production displays, route timing and tests](PRODUCTION.md)

A small two-sided display on the stop pole tells a walker what the tram at that platform is doing. It reads only the `StreetTram` it belongs to, in simulation time, and uses the existing service names (`TramVisit.Destination` "Nádražní" at Anděl, `TramVisit.ReturnDestination` "Anděl" at Nádražní). Everything here is new; no shared runtime file, pack or bake changes. `hooks.diff` is the integration (two zero-context hunks, three lines).

| File | What it is |
| --- | --- |
| `Runtime/ArrivalBoard.cs` | Engine-free display logic. Compiles in the `TRAM_CHECK` build. |
| `Runtime/ArrivalBoardView.cs` | Unity view: housing and two `TextMesh` faces; text only changes when `Revision` does. |
| `Runtime/ArrivalBoards.cs` | Creates both displays at the measured poles and steps them. |
| `check/` | .NET replay through the real `StreetTram` and the baked ground. Output in `results.txt`. |
| `stop_poles.py` | Re-runs the fixture placement (writes nothing) and prints the placed stop poles. |
| `hooks.diff` | Zero-context diff against `5c8d8d5` for `PragueGame.cs` and `PragueGame.Tram.cs`. |

## What the display says

| Text | When |
| --- | --- |
| `board now` | Exactly when `SafeBoarding` is true, on the same frame, so it never disagrees with the "E Board the tram" prompt. |
| `at stop` | Coach standing at the platform with the doors opening or closing. |
| `arriving` | Coach moving toward the platform with a free-run estimate of 30 s or less. |
| `N min` | Coach moving toward the platform; minutes are the free-run estimate rounded up, refreshed once a second. |
| `delayed` | Coach standing short of the platform (signal, parked GT, walker, another coach). No number is shown, because nothing says when the hold ends. |
| `departed` | For 45 s after the doors close, and while the player rides that coach. |
| `on request` | Outbound only, once the coach is beyond Anděl. Pressing E at the platform then answers `Moved` (the covered call), so the display matches what E does. |

The free-run estimate integrates the coach's own rules (1.18 m/s² acceleration, 1.5 m/s² braking, per-metre track limits, 6 m/s reverse limit) from its current station and speed. It ignores anything that may stop it later, so it is a best case. The return coach's turnaround at Anděl is scheduled, not a hold, so that display counts it down; it assumes a full 7.8 s dwell plus 3 s turnaround, an upper bound because the remaining dwell is private to `StreetTram`.

## Results (`results.txt`, main `5c8d8d5`)

- **Outbound cycle, GT away:** 9 changes: arriving, at stop, board now, at stop, departed, 2 min, 1 min, arriving, at stop. Over 107 one-second samples on the run in from the south end the coach arrived at most 1.60 s later than shown (1.29 s at 30 Hz, 1.39 s at 144 Hz).
- **Frame rate:** 30 Hz and 144 Hz give the same 9 texts, within 0.262 s and 0.549 s of 60 Hz (the 1 s refresh lands on different frames).
- **Pause:** 600 frames of zero, NaN and infinite time changed nothing. 18,000 updates allocated 0 B. The free-run integral costs about 20 µs for the longest run (1,086 m), at most once a second.
- **Missed ride:** walker at the Anděl front door from the start: departed at 9.92 s, on request from 54.95 s; E then answers `Moved`. After the covered call: at stop, then board now 1.40 s later, held while the walker waits.
- **GT across the rails** (station 700, between the south end and Anděl): coach held 20.0 s, `delayed` for all 20.0 s with no countdown; minutes again once the GT moved.
- **Both services at once:** the return coach shown 5.0 s from its siding, arrived 5.30 s later. Riding it shows `departed`, never `board now`. After the drop-off at Anděl the Nádražní display showed 49.8 s; the coach took 48.8 s. Over 49 samples of the empty run back the coach was at most 11.08 s earlier than shown (the dwell upper bound); that is within the minute rounding.

## Mounting

- **Anděl (production pole):** the U1040Z1 tram-stop pole that `fixtures.py` places at (−14.675, −8.270), yaw 83.135°, 2.77 m from its source point (`stop_poles.py`). It stands 7.27 m ahead of the coach centre and 2.55 m out from its centreline, 1.88 m past the front-door landing.
- **Display:** 0.56 × 0.20 × 0.09 m, bottom 1.985 m and top 2.185 m above the pole foot, between the pole collar (top 1.92 m) and the stop flag (bottom 2.25 m), face parallel to the flag. The text height is 0.07 m. These dimensions are my design, not a survey of a real Prague display.
- **Clearances:** display edge to the stopped coach side 1.00 m; to the nearest static box 0.22 m (the pole's own 0.06 m collision box).
- **Sightlines from the three Anděl door landings (eye 1.60 m):** 12.67 m, 7.27 m and 1.88 m away; face 1–7° off-axis; looking up 2–14°; 70 mm letters subtend 19′, 33′ and 124′. The display sits under the flag in the same plane, so it hides none of the flag.
- **Nádražní (inferred):** no stop pole is placed there. `ArrivalBoards.cs` puts a plain pole and display at (57.558, −108.691), yaw 339.16°, the Anděl pole's coach-local offset copied onto the return coach's stop. Display edge to coach side 1.00 m, nearest static box 1.88 m; the same distances and angles from its three landings. The position is an estimate, not a mapped stop.

## Run

```sh
cd unity/Tools/TramRide/ArrivalBoard/check && dotnet run -c Release   # about 2 s after build; prints ALL PASS
python3 -I unity/Tools/TramRide/ArrivalBoard/stop_poles.py            # from the repo root, about 6 s; NumPy, Shapely, Pillow
```

## Limits

- Nothing ran in Unity. `ArrivalBoardView.cs` and `ArrivalBoards.cs` were not compiled (no editor here); `ArrivalBoard.cs` compiles and runs in the .NET check.
- The Nádražní pole has no walk or car collision. It needs a 0.06 m obstacle in the next pack bake, or it should be left out until a real pole is placed there.
- `TextMesh` with the built-in `LegacyRuntime.ttf` is a placeholder look; housing colour is set via `_BaseColor` on the default material.
- The traffic signal's own hold at the Radlická junction is also shown as `delayed`; there is no signal-aware estimate.
- The return coach's remaining dwell is not public, so its turnaround estimate can be up to 10.8 s long.
