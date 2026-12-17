# People in replay (tasks 413–415)

## Game integration

F9 and Xbox LB replay resident poses from the same clock as the car, fleet and platform displays. The crowd records after gait and attention are applied. Residency is stable while a person is visible. At capacity the tape favours residents nearer the car, with a distance margin before displacing a holder. A 5 m district grid counted up to 63 paths within 130 m, including the waiting group. The radius covers the live 120 m view, 3.54 m between a position and its nearest grid point, and less than 5 m for giving way. The game reserves 64 slots and about 8.4 MB of tape storage for 12 seconds at 30 Hz. The user-facing replay runs for up to 10 seconds.

The ring buffers and render-only rigs are allocated when the district loads. A replay frame reads fixed-point pose data into reused arrays. It does not step the crowd, edit its collision boxes or change live materials. The recorded umbrella visibility is stored explicitly so quantizing an arm joint cannot make a folded umbrella appear early. Reset and travel keep the earlier and later scenes in separate epochs. Nearby changes in visibility share the usual sample cadence, so rapidly alternating residents cannot erase the beginning of a clip.

```sh
dotnet run --project unity/Checks/Replay -c Release
python3 -B unity/Tools/Input/WalkPad/LiveCheck/run.py
```

The focused checks cover pose and wardrobe changes, dry and open umbrellas, same-time scene cuts, invalid poses, a full 12-second window under 144 Hz visibility churn and zero allocations while capturing and seeking. The controller fixture replayed 36 residents at Anděl, then completed the round trip via Nádražní and back to the original GT. The keyboard fixture sought between dry weather and nine umbrellas and recovered the original positions, contacts and weather. The platform check seeks across a real service transition and exits while showing the older panel. These checks exercise production pose and replay logic with headless view adapters. The Unity renderer still needs a player check.

## Original eight-resident study

The files below retain the initial proposal and its measurements. The installer applies to the historical checkout only. The game compiles its integrated source in `Assets/PragueDrive/Replay` directly.

Pinned anchor: #304 merged as a fast-forward, so its head `73f4963` is main `73f4963`. The installer was written and tested against that commit.

![Live (black rings) and replayed (red dots) joints for the eight recorded residents](views.png)

`views.png` is a side view (world X across, Y up) of one drawn 60 Hz frame that falls between two 30 Hz samples, made by `views.py` from `views.csv`. It is a joint plot, not a Unity frame.

## Run

```sh
dotnet run --project unity/Tools/Replay/StreetLife/Check -c Release      # writes results.csv and views.csv
python3 -I unity/Tools/Replay/StreetLife/views.py                        # views.png (Pillow)
python3 -I -B -m unittest discover -s unity/Tools/Replay/StreetLife -p 'test_*.py'
python3 -I unity/Tools/Replay/StreetLife/install.py                      # dry run; --apply to install
```

The check compiles the production crowd (`StreetLife.cs`, `Stride.cs`, `PavementGait.cs`, `Umbrellas.cs`), the production replay tapes (`LookBack.cs`, `StreetMotionTape.cs`, `StreetMotionCapture.cs`) and the fleet on the baked Smíchov ground, route, tram and promenade data. It takes about 10 s.

## How it works

- **Recording.** `StreetCrowd.Draw` stages the final pose of each drawn resident (after gait; in the game also after attention) with `StreetLifeCapture.Stage`. `RecordReplay` then calls `StreetLifeTape.Commit` with the same `LookBackTape` time and segment change as the fleet tape. Staging copies values already solved for drawing; it never steps or changes the crowd.
- **Selection and identity.** Eight slots. Each slot holds one person by `StreetLife.Residents` index. A holder keeps the slot while visible and no more than 10 % further than the eighth-nearest person; free slots go to the nearest unheld people, ties by index. Distance is the crowd's own `DistanceSquared` to its observer.
- **Cuts.** A slot starts a new epoch when its person changes, appears or disappears, jumps more than 6 m/s × gap + 0.25 m, when the recording gap exceeds 0.5 s, or on a `LookBackTape` segment change (reset, recovery). Sampling never blends across an epoch: it holds the earlier pose. `Clear()` (getting out, body or paint swap, via `ClearReplay`) drops everything.
- **Storage.** Thinned to 30 Hz like the fleet tape thins to its rate; frames with a cut are always kept. Per slot sample: id, epoch, wardrobe batch, umbrella style, arm, open (10 B), world origin as floats (12 B), and body-frame rotation, scale, umbrella grip and rotation plus 20 joints as 16-bit fixed point (0.1 mm, quaternions ×32767; 308 B). Total 330 B.
- **Playback.** `ShowReplay` draws recorded people on a separate pool of eight rigs under a separate root. The live rigs stay untouched under the hidden live root, so exiting shows exactly the pre-replay crowd with no stale or blank frame. Replay rigs have no colliders and the live `Boxes` are not touched, so there is no ghost collision. Footfall contact patches are not drawn in replay.

## Measured (`results.csv`, `dotnet run`, 120 s drive along the route from Anděl at 9 m/s)

| Drawn | Tape | Poses compared | Worst joint | 99th pct joint | Newest frame | Identity mismatches |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 30 Hz | 30 Hz | 28,845 | 0.14 mm | 0.10 mm | 0.14 mm | 0 |
| 60 Hz | 30 Hz | 57,624 | 41.6 mm | 10.3 mm | 0.14 mm | 0 |
| 144 Hz | 30 Hz | 138,193 | 40.5 mm | 10.3 mm | 0.14 mm | 0 |

Rain on and off give the same joint numbers; in rain the umbrella grip is within 9.3 mm and the arm value within 0.0000. Between 30 Hz samples the error is linear interpolation of a swinging limb (largest at feet and hands); at samples it is fixed-point error only. 100 different residents passed through the slots on each drive, with 103 slot epochs. No fixed-point value was clamped.

Other checks (all pass):

- Working memory 1,119,509 B fixed at construction: 8 slots × 395 samples × 330 B plus staging for 221 residents. 3,000 warm stage + commit + sample frames allocate 0 B.
- Pause and seek: 2,000 random seeks repeat bit-identically.
- Reverse scrub at 1/240 s over a 12 s window parked at Anděl: largest root step within an epoch 6.3 mm.
- Reset (marked cut, Anděl → Pod Děvínem): every slot starts a new epoch; largest root step per 1/960 s around the cut 1.6 mm, so no teleport is blended.
- Seated people: the table has 3 seated residents; parked beside each, 450 seated slot-frames replay within 0.096 mm.
- Weather: after 12 s of rain at Pod Děvínem, 2 of the 8 slots carry an umbrella.
- Exit and live state: after recording, scrubbing, reset, weather and a clear, the live crowd (positions, gait, facing, collision boxes, wetness) hashes equal to an identical twin crowd that was never recorded or replayed.
- Car and tram history: 40 s of GT, fleet and `LookBackTape` recording with and without the crowd tape give the same sample hash (`e7a4743ab3d5fd60`) over the whole window.

## Integration (`install.py`, not applied)

12 anchored edits, each matched exactly once or nothing is written; refuses CRLF files and a second run. Tested in a scratch copy of `73f4963`; `git diff --check` is clean there.

- `Crowd/StreetCrowd.cs`: `ReplayTape` field and creation, `BeginStage` at the top of `Draw`, `Stage` after `attention.Apply`, a replay root and rig pool, `SetReplayHidden` swaps the two roots, `ShowReplay`, and a `Rig.Present` overload for recorded poses.
- `Runtime/PragueGame.Replay.cs`: `ClearReplay` clears it, `RecordReplay` commits it after the fleet tape, `DrawReplayFrame` samples it and calls `ShowReplay` (null hides).
- Copies `StreetLifeTape.cs` and `StreetLifeCapture.cs` to `unity/Assets/PragueDrive/Replay/`. Then run `python3 unity/Tools/metadata.py --write` for their `.meta` files.

## Design values, not measured

Eight slots, 30 Hz, 12 s window, 10 % keep margin, 6 m/s walker reach and 0.25 m slack, 0.5 s gap limit.

## Still needed

- Unity editor or player: not run. The edited `StreetCrowd.cs` and `PragueGame.Replay.cs` were not compiled (they need UnityEngine); only the Unity-free tape and capture were compiled and run.
- `CrowdAttention` was not in the check (it needs the SightLine mesh). The tape records whatever pose is final, so attention turns are recorded, but that path is unexercised here.
- Hold-down "seat" changes are covered by `ClearReplay` (getting out clears all tapes); the on-foot and tram views do not record.
- No contact patches in replay; the residents at the Ženské domovy waiting stop (`DomovyWaiting`) are part of `StreetLife` and are recorded like others, but were not checked separately.
- 60–144 Hz drawn frames between 30 Hz samples show up to 42 mm limb error; raising the tape to 60 Hz doubles memory to about 2.1 MB.
