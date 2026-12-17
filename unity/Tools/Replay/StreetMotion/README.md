# StreetMotion: replayed street traffic and trams (tasks 365–367)

The instant replay from #256 / #277 currently hides the lane traffic, both trams and the crowd
(`PragueGame.SetReplayActors`). This folder adds a bounded tape of the live street fleet so the
ten-second replay shows every lane car and both tram services where they really were. The crowd
stays hidden (separate pass, as asked).

Base: main `5c8d8d539053fc4e5dd195199067801d12b811a5`. Only new files here; nothing shared is changed by this PR.

## Files

| File | What |
|---|---|
| `StreetMotionTape.cs` | Fixed ring of per-frame fleet states, keyed by the LookBackTape time. No Unity dependency. |
| `StreetMotionCapture.cs` | Reads `StreetVehicles` (11 lane cars, Anděl tram, return tram) into the tape. Read-only. |
| `hooks.diff` | Zero-context integration diff against `5c8d8d5` (three runtime files + two `.meta`). |
| `Replay/` | Offline .NET check against the real `StreetTraffic`, `StreetTram` and pack data. |
| `results.csv` | Accuracy table written by the check. |

## Design

* **Stable ids**: the slot is the simulation's own index (`StreetTraffic` lane driver 0–10, tram 0 = Anděl service,
  tram 1 = return service).
* **Bounded history**: 12 s window (the player's clip is 10 s), design rate 60 Hz. A frame closer than 1/60 s to the
  one before it replaces it, so the newest frame is always exact. 32 extra slots hold frames that are kept because
  something cut there. 755 frames, **263,861 bytes** for 11 cars + 2 trams, allocated once (30 Hz: 395 frames, 138,221 bytes).
* **Never blended across a discontinuity**: each slot carries an epoch that changes when the car leaves the stage,
  respawns, moves further than 40 m/s (car) or 25 m/s (tram) allows, after a `Clear()`, or across a recording gap over
  0.5 s. Across a change the earlier state is held, the same rule `LookBackTape` uses for the player's car. A frame
  where any slot changes epoch is never thinned away.
* **Interpolation**: cars lerp position, yaw the short way, cumulative travel (wheel roll stays forwards) and steer;
  brake light and indicator come from the earlier frame. Trams store their track station and door opening, so a
  recorded tram is redrawn on its own rails by the existing `StreetTram.Place` code, including bogies, pantograph
  and contact shadow.
* **Never advances live state**: replay only reads the tape and moves view transforms. On exit the views are re-synced
  to the live fleet (`TrafficView.Sync`, `StreetTram.PlaceLive`). Traffic sound is not touched by this change.

## Integration (`hooks.diff`)

```sh
cp unity/Tools/Replay/StreetMotion/StreetMotionTape.cs unity/Tools/Replay/StreetMotion/StreetMotionCapture.cs \
   unity/Assets/PragueDrive/Replay/
git apply --unidiff-zero unity/Tools/Replay/StreetMotion/hooks.diff
python3 unity/Tools/metadata.py
```

* `PragueGame.Replay.cs`: record the fleet after each `replayTape.Record` with `replayTape.Newest`; clear it when
  `replayTape.Count == 1` (the tape was just cleared: getting out, vehicle or paint change), so none of the three
  `replayTape.Clear()` call sites need editing. Draw from the tape in `DrawReplayFrame`; if the tape has no sample,
  hide traffic and trams as today. `SetReplayActors` now hides only the crowd and re-syncs traffic and trams on exit.
* `TrafficView.cs`: `ShowReplay(poses, clock)` places each rig from a recorded pose (flasher phase from the replayed
  world clock).
* `StreetTram.cs` (Unity part only, outside `TRAM_CHECK`): `Place()` now takes station, doors, brake, reverse,
  out-of-service and pose as arguments; `PlaceReplay` and `PlaceLive` call it. Live behaviour passes the same values
  as before.

Verified in a scratch checkout of `5c8d8d5`: the diff applies with `git apply --unidiff-zero`, `git diff --check` is clean,
`metadata.py` reports 298 GUIDs (0 added after the two new metas), and `Checks/Tram`, `Checks/Traffic`,
`Checks/Replay` and `Checks/FootTraffic` pass with it applied.

## Checks

```sh
cd unity/Tools/Replay/StreetMotion
dotnet run --project Replay -c Release          # ~5 s; all render rates 30/60/144 Hz × tape 30/60 Hz
dotnet run --project Replay -c Release -- 144 60 600
```

Results (600 s simulated per row, the GT parked at the six free-drive starts in turn, `MakeRoom` at each move;
every drawn frame inside the 10 s window compared with the live fleet once per simulated 10 s):

| Drawn Hz | Tape Hz | Frames compared | Worst car (m) | Worst yaw (°) | Worst tram (m) | Visibility mismatches |
|---|---|---|---|---|---|---|
| 30 | 60 | 18,031 | 0.000 | 0.00 | 0.000 | 0 |
| 60 | 60 | 36,044 | 0.000 | 0.00 | 0.000 | 0 |
| 60 | 30 | 36,044 | 0.016 | 0.10 | 0.007 | 0 |
| 144 | 60 | 86,411 | 0.073 | 0.22 | 0.064 | 0 |
| 144 | 30 | 86,411 | 0.088 | 0.26 | 0.077 | 0 |

132 offstage events and 133 respawns per run, none blended. At 144 Hz the lane model and tram move in 120 Hz ticks,
so some live frames repeat the previous position; the thinned tape blends through those steps. That is my reading of
where the 0.07 m comes from (it is below one tick of travel at the lane limits); it was not isolated separately.

Behaviour checks (60 Hz):
* **Moving backwards across a stop**: the Anděl tram leaves its stop at 9.47 s; sweeping the tape backwards at
  1/240 s steps, its station never moves forwards, the doors reopen to 1.000, largest step 0.0175 m.
* **Pause and seek**: 2,000 random seeks, each repeated after an unrelated seek, are bit-identical.
* **No live advance**: after recording and all replay sampling, the fleet hashes the same as a twin fleet that was
  never replayed, and again 60 s later.
* **Reset**: parking the GT on lane car 0 and calling `MakeRoom` hides it; the tape shows it 0.5 s before and hidden
  0.05 s after, with no ghost between. Within an epoch the largest step per 1/240 s is 0.055 m.
* **Scene transition**: `Clear()`, 30 s unrecorded (on foot or riding), then 3 s of driving: nothing before the clear
  can be sampled and the tape starts 30.02 s after it.
* **Warm allocations**: 6,000 record + sample frames allocate 0 B.

## Limits

* The Unity-side edits (`TrafficView.ShowReplay`, `StreetTram.PlaceReplay/PlaceLive`, `PragueGame.Replay.cs`) were
  **not compiled** here: no Unity editor, and no existing check compiles those files. Nothing ran in Unity.
* The return tram is recorded and sampled, but in these runs it only moved between stations 10 and 20 of its track
  (it waits for a rider), so its full run is not exercised by the accuracy table.
* Traffic headlights and the tram head-lamp shader globals follow the replayed tram pose; the light preset itself
  comes from the existing replay code. Brake/indicator states hold the earlier frame (up to 1/60 s late).
* Crowd, cyclists and walkers are not replayed (separate pass). Skid marks are handled by the existing replay.
* While a replay plays the live fleet is frozen, as before; this change does not alter that.
