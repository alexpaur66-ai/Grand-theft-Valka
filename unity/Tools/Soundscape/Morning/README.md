# Morning sounds (tasks 515–517)

During the dry Morning look only, sparrow-like chirps come from gardens on Na Konvářce, and a roller shutter or a delivery trolley can be heard now and then at the Zlatý Anděl shopfronts. All of it is synthesized in `MorningWakeSound.cs`: no downloaded, recorded or copied audio. In the four existing looks the layer is off and the mix is bit-identical to main (see Checks).

Nothing here is installed. `install.py --apply` wires it in, and [HOOKS.md](HOOKS.md) has the one game line that waits for #331's `Look.Morning`.

## Run

From the repository root. .NET 8 SDK at `/tmp/dn/sdk/dotnet` (or set `DOTNET`) and `ffmpeg` for the clips.

```sh
python3 -I unity/Tools/Soundscape/Morning/morning_sites.py --check     # sites.json and MorningSites.g.cs are current
python3 -I -B -m unittest discover -s unity/Tools/Soundscape/Morning -p 'test_*.py'
python3 -I unity/Tools/Soundscape/Morning/install.py                   # dry run
python3 -I unity/Tools/Soundscape/Morning/run_check.py [--clips]       # about 3 minutes, writes check-output.txt
```

`run_check.py` extracts `unity/` from HEAD twice into a temporary folder, applies the installer to one copy, builds `Check/Program.cs` against both and runs `unity/Checks/Sound` and `unity/Checks/MixTransitions` on both. It changes nothing in the repository.

To install in a checkout:

```sh
python3 -I unity/Tools/Soundscape/Morning/install.py --apply
python3 unity/Tools/metadata.py --write      # .meta for the two new files
```

## Where the sounds come from

Positions come from data already in the repository (`morning_sites.py`, input hashes in `sites.json`). Coordinates are game metres, +X east, +Z north.

| Source | Count | From |
| --- | ---: | --- |
| Sparrow perches at the bend hedge and gate thicket near the hill flat | 2 | The two points `GardenBirdSound.cs` already uses (planted by `Terminal/hillplots.py`) |
| Sparrow perches on the Na Konvářce climb | 4 | Longest garden fence runs in `Smichov/data/garden-collisions.json` within x −100…120, z −2000…−1800, at least 25 m apart |
| Shutter or trolley points | 3 | Widest shop bay on edges 32 (Plzeňská), 21 and 16 (Nádražní) of `Architecture/andel-bays.json`, 1 m out from the wall of `andel.json` |

The garden runs and shop bays are derived from OSM (ODbL 1.0, see `Smichov/Gardens.md` and `Architecture/andel.json`). The bay widths are marked `estimate` in their source.

**Design values, not measurements:** every sound, level, timing and filter. Sparrow bouts have 3–7 chirps of 42–76 ms sweeping from about 4.3–5.3 kHz down to 2.7–3.5 kHz, 85–160 ms apart, every 2.4–7.2 s. Each perch has its own register. Shop events start 7 s after arrival and then every 26–56 s: 60 % a roller shutter (slat clicks at 16–22 per second for 2.6–3.8 s over a low drum rumble), 40 % a trolley (low rumble with joint thumps every 0.55–0.8 s for 3.2–5 s). Reach is 70 m for perches and 85 m for shops. None of this is matched to recordings of real sparrows or real shutters.

## How it behaves

- **Only in a dry Morning:** `MorningListener.At` returns nothing unless the flag is set and rain is under 0.02. If rain starts, the layer fades out over about a quarter second.
- **Deterministic:** its own xorshift generator, reset to a fixed seed whenever the layer is cleared, so the same inputs always give the same sound. It shares no state with the existing birds.
- **Stereo:** each source is panned by the listener's right vector, like the existing garden birds.
- **Through windows and the car:** the `closed` value that `HillCourtsAcoustics.Enclosure` already works out (flat indoors with the window state, car cockpit and doors) lowers the level by up to 78 % and the low-pass from 9 kHz to 1.1 kHz.
- **Surroundings fader and master:** scaled by the Surroundings bus; silent when it or the master is at zero.
- **Pause, mute, travel:** no new chirp or event starts while paused or muted. When the shared output gate reaches zero, or a district change is published, the layer is cleared and starts again from its seed.

## Checks (`check-output.txt`)

Run on 2026-12-17 from main `d314c1a` in scratch copies; nothing ran in Unity.

- **Existing looks unchanged:** 12 render hashes (garden walk, Anděl walk and a real `DriveModel` idling then pulling away at Anděl, each dry and at rain 0.6, at 44.1 and 48 kHz) are identical between main and the installed copy. `unity/Checks/Sound` (67 non-timing lines) and `unity/Checks/MixTransitions` (71) give identical output on both.
- **Morning checks, 22 PASS:**
  - Outside the flat garden both nearest perches are heard (levels 0.53 and 0.50). Turning around mirrors the stereo balance (−0.520 / +0.520).
  - Garden chirps: −63.6 dBFS RMS over 12 s, peaks −39.0 dBFS, against the existing mix at −51.4 dBFS RMS on that spot.
  - Anděl pavement: only the shopfront is heard (level 0.99). Silent for the first 6 s, then −57.3 dBFS RMS with peaks −32.6 dBFS; the existing mix there is −52.8 dBFS RMS.
  - Closed window or cabin: −23.8 dB against open.
  - Surroundings fader and master at zero: exactly silent.
  - Pause reaches digital silence; after resuming, the layer matches a fresh start within 3.7e-9.
  - Rain: the layer is gone (exactly zero) within 2 s.
  - Sample rates 22.05, 44.1 and 96 kHz are within 0.28 dB of 48 kHz.
  - A real `DriveModel` idling and pulling away, outside and in the cabin: full-mix peak −10.7 / −11.3 dBFS, 0 B allocated over 600 callbacks.
  - Mono output is the exact fold-down; the mailbox carries the listener.
- **Python:** 5 tests (sites current and traced to repository data, dry run writes nothing, applies once then refuses, refuses Windows line endings and a missing anchor).

## Clips (`clips/`)

Four MP3s at 64 kb/s, 738 KB together, rendered from the installed scratch copy at 48 kHz. Each plays the same inputs twice: first with the layer off, then on.

- `garden-walk-ab.mp3`: standing outside the hill flat, 10 s + 10 s
- `garden-car-idle-ab.mp3`: a real `DriveModel` idling at the same spot, outside the car, 10 s + 10 s
- `andel-walk-ab.mp3`: on the Plzeňská pavement at Anděl, 14 s + 14 s
- `andel-car-moving-ab.mp3`: a real `DriveModel` waiting 3 s at (−2, −40), yaw 0, then pulling away under light throttle, outside the car, 12 s + 12 s

Nobody has listened to them on a speaker or headphones.

## Integration (`install.py`)

Dry run by default. Every anchor must match exactly once; it refuses Windows line endings and a second run.

- `Sound/DriveSynth.cs`: 4 edits. A `Morning` property on `DriveFrame` (it has to be in the main declaration, because a field in another part of a partial struct trips CS0282), `MixMorning` after `GardenBirds` in the sample loop, and `ClearMorning` beside both `ClearGardenBirds` calls.
- `Sound/DriveSound.cs`: 2 edits. A `public bool Morning` flag and `frame.Morning = MorningListener.At(...)` after the walk-signal line, reusing its `closed` value.
- Copies `MorningWakeSound.cs` and `MorningSites.g.cs` into `Assets/PragueDrive/Sound/`.
- Adds both files to the 6 check projects that compile `GardenBirdSound.cs` (`Checks/Sound`, `Checks/MixTransitions`, RailTyres and Traction replays, PassBy, SaloonEngine check). `Flats/GardenListening/check` picks them up through its `Sound/*.cs` glob.

## Still needed

- The game line in [HOOKS.md](HOOKS.md), once #331's `Look.Morning` is on main. #331 (head `6752f41`) is not on main at `d314c1a`, so its installer was not applied here; the checks drive the flag directly.
- Not run: Unity, `DriveSound.cs` compiled against UnityEngine, the photo mode and the F9 replay. The layer follows whatever frame is published, so it pauses with the existing pause path (checked); whether replay frames carry the flag was not checked.
- Not listened to.
- The Anděl shopfront points come from bay positions marked `estimate` in their source. No real shop opening times, shutters or deliveries were researched.
