# CarDoors (tasks 446–448)

Separate door sounds for the three cars. `CarDoorSound.cs` is `GtDoorSound` with its constants moved into a `CarDoorVoicing`, plus three voicings: the GT (unchanged), the crossover and the older city saloon. The events are the same as before: handle click, unlatch, hinge friction, check-strap ticks at half and full opening, and a two-stage latch on the shut. All of them come from the normalized door opening, so the game's existing swing drives every car. There are no recordings: every sound is synthesized.

Every voicing value is a design value chosen by ear and by the checks below. None is measured from a real car.

| | GT | Crossover | Saloon |
| --- | --- | --- | --- |
| Character | as on main | heavier, well-damped door, short tight latch, quiet hinge | thin ringing skin, chrome push-button handle, slow two-stage latch, dry squeaking hinge, clunky check strap, short glass and trim rattle after a shut |
| Gap between the two latch clacks (measured from the render) | 34 ms | 26 ms | 62 ms |
| Hinge level on a slow 2.5 s swing | −55.1 dB | −60.9 dB | −40.2 dB |
| Shut, 40 dB decay | 185 ms | 215 ms | 185 ms |
| Door geometry | GtDoorSwing hinge (±.87, .881), 60° | `DriveModel.CrossHinge`, 60° | #308 contract v3 at `2cbda45`: hinge (∓.81, .80), rear edge 1.003 m behind it, 68° (plan view; the 6.46° hinge lean is ignored) |

All figures are from `Check/` (`metrics.csv`), heard 1.3 m outside the left door unless stated.

The saloon's extras (stick-slip squeak and glass rattle) are switched off by a zero in the voicing, so the GT and crossover never draw the extra noise values.

## Listening

`clips/` holds six 7 s MP3s, one per car at 44.1 kHz and at 48 kHz. Each is the same history: the player presses E by the left door, holds it open, releases it at 1.8 s; the first half is heard on foot outside, the second half from the driver's seat. Every clip is matched to −27 LUFS (−27.5 LUFS after MP3 encoding, all six within 0.1 LU) with true peaks between −8.2 and −1.0 dBTP; see `clips/loudness.csv`. 336 KB in all.

## Run

The check builds against a checkout where `install.py` has been applied, because the saloon listener needs one word changed in `GtDoorSound.cs`.

```sh
cp -r . /tmp/scratch && cd /tmp/scratch                       # any scratch copy of the repository
python3 unity/Tools/Soundscape/CarDoors/install.py --apply
cd unity/Tools/Soundscape/CarDoors/Check
dotnet run -c Release -p:Root=/tmp/scratch/unity -- /tmp/clips  # the argument writes the WAV clips
python3 -I -B -m unittest discover -s unity/Tools/Soundscape/CarDoors -p 'test_*.py'   # from the repo root
```

Door openings in the check come from the production `GtDoorMotion` stepped at 30, 60 or 144 Hz and read by audio blocks of another length, as in the game. Six histories: step-out auto swing, E-hold and release, a kerb that leaves 38 % of the arc, a passer-by who takes the arc mid-swing, a reversal (released while opening, grabbed while closing) and walking away followed by re-entry.

## Checks (`check-output.txt`, 40 pass)

- **GT reference:** `CarDoorSound` with the GT voicing is bit-identical to production `GtDoorSound` over 41,997,600 samples (6 histories × 30/60/144 Hz × 44.1/48 kHz × 256/1024-frame blocks × outside/inside, with a mute blip and a pause). GT and crossover listeners are identical to `GtDoorListener.At` over 2,000 random poses.
- **In the mixer:** with the installer applied to a scratch copy, `unity/Checks/Sound` prints exactly the same 14 PASS lines and figures as main (timing lines aside), and `unity/Checks/MixTransitions` output is identical to main. `PassBy`, `RailTyres/Replay` and `Traction/Replay` build with 0 warnings and 0 errors.
- **Identities:** the latch spacing is ordered saloon 62 ms > GT 34 ms > crossover 26 ms; the saloon hinge is 14.9 dB over the GT on a slow swing.
- **Swing histories:** all 18 car × history renders are finite and repeat exactly. A door held open stays silent (RMS 0) for each car, so there are no stale repeats; re-entry unlatches again for each car.
- **Mute and pause:** silent while muted or paused; the largest sample step at resume is 2.99e-4 to 5.39e-4 against 1.32e-2 to 3.23e-2 within an uninterrupted render.
- **Car swap:** a swap during the saloon's latch ring adds no step (largest 2.92e-3) and lets the old ring finish; the new voicing is applied once every voice is quiet, and at once when the doors are silent.
- **Seat vs outside:** every shut is duller from the seat (GT 102 vs 236 Hz, crossover 70 vs 101 Hz, saloon 290 vs 523 Hz by a first-difference brightness measure; see `metrics.csv`).
- **Sample rate:** 44.1 vs 48 kHz level over 12 renders: GT −0.13 dB, crossover +0.04 dB, saloon +0.33 dB.
- **Allocation:** 0 B over 937 blocks (10 s) with swings and car swaps every 300 blocks.
- **Peaks:** at the mixer's door gain of 1.65, raw peaks are −8.8 to −3.7 dBFS (saloon re-entry is the loudest).
- **Installer** (`test_car_doors.py`, 8 tests): every anchor matches once on this checkout; a dry run writes nothing; it applies once on a scratch copy and refuses a second run, CRLF files and a missing anchor; `git diff --check` is clean; the GT voicing repeats the production constants; clips stay under 1 MB.

## Integration (`install.py`, not applied)

11 anchored edits in 8 files, each must match exactly once or nothing is written:

- `GtDoorSound.cs`: the `GtDoorListener` constructor becomes `internal` (one word), so the saloon listener can build one.
- `DriveSynth.cs`: `DriveFrame.DoorBody` (a property, so the sound check's warnings-as-errors build does not trip on CS0649); `gtDoors` becomes a `CarDoorSound`; the mix call passes `frame.DoorBody`.
- `DriveSound.cs`: sets `DoorBody` from `car.IsCrossover` and builds the listener with `CarDoorListener.At`. A comment marks where the saloon packet sets `CarDoorBody.Saloon`.
- The five check projects that compile `DriveSynth.cs` get a `CarDoorSound.cs` line.
- Copies `CarDoorSound.cs` to `unity/Assets/PragueDrive/Sound/`. Then run `python3 unity/Tools/metadata.py --write` for its `.meta`.

With the installer applied, the crossover sounds different from today (its own voicing); the GT does not change.

## Not done or unverified

- Unity editor or player: not run. Nobody has listened on a device; the clips are offline renders.
- Selecting the saloon needs the dynamics work (#305's `VehicleBody.Saloon`) and a saloon door state from #308's door; until then `DoorBody` is only GT or crossover.
- The right-hand and rear doors of the saloon do not open (#308), so only the front doors are voiced; the saloon's 68° normalized opening is assumed to be published like the GT's.
- The obstructed history uses `GtDoorMotion`'s room limit; the door stops without a bump sound against the kerb or the passer-by (as on main).
- The 0.28 m player square and door collision are not part of this packet.
