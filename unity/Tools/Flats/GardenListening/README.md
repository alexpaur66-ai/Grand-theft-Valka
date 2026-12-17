# The garden window at dusk

A reason to go back to the Na Konvářce flat at dusk. A cord hangs in front of the window. Pull it and the right-hand top light tilts in by 22°. The street and garden then sound brighter and closer. A soft brass catch and a timber knock mark the movement. Pull the cord again to close it. The vent stays as you left it until the game closes.

[Watch and listen for 16 seconds](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Na-Konvarce-window.mp4) · [Runtime and verification](HOOKS.md)

In the garden flat, approach the brass pull on the right of the window. Press **E** or **A** on an enabled controller. Wait for the stay to catch. Pull again to close it, or pull mid-travel to reverse. In the Anděl apartment the same key operates the reading lamp, bedside switch, radio or frame depending on where you stand.

## Where it is

The vent uses the only window of the existing garden flat (`HILL.windows[0]` in [layout.py](../layout.py)). It is the opening already baked into the street façade, the one that carries the #257 window box. The interior, the window joinery and this vent are fictional, like the rest of the flat (see [../README.md](../README.md)). No real address or resident data is used.

[shell.py](../shell.py) draws two lower casements with latches, a transom rail at 2.42 m and an empty top light on each side of the meeting stile. The new sash fills the right-hand top light.

| Item | Value (Hill local frame, metres) |
| --- | --- |
| Top light between existing members | x −3.347 to −2.616, y 2.459 to 2.758 |
| Sash | 0.724 × 0.287 m, 45 mm sections, z 0.100 to 0.145; 4 mm gaps, 8 mm at the head |
| Hinge | inner bottom edge, y 2.463, z 0.145; opens 22° |
| Top of the sash when open | 0.1075 m into the room |
| Pull cord and toggle | x −3.330, z 0.248; toggle bottom at 1.52 m, drops 0.1075 m when open |
| Brass cord guide | on the transom rail face, y 2.26 to 2.39 |

These dimensions are design choices fitted to the existing frame. A bottom-hinged top light drains rain outwards, so it can stay open in any weather. The link from the cord guide to the sash catch is not modelled.

## How it behaves ([GardenVent.cs](../../../Assets/PragueDrive/Flats/GardenVent.cs))

* **Approach and E.** The cord takes E within 0.85 m, when it is the nearest interaction point and you are on the room floor. The nearest standing point in front of the radiator is 0.456 m from the cord, measured horizontally. From an assumed 1.43 m shoulder, the toggle is 0.474 m away closed and 0.457 m open. The prompt reads “Pull cord · Open the window” or “Pull cord · Close the window”.
* **Who else wants E.** On a 2 cm grid, the vent owns 0.33 m² of floor where a walker fits. The reading lamp's standing area goes from 0.58 to 0.32 m². Its bulb point is 1.355 m from the cord. The exit, picture frame (#229) and turntable keep all of theirs.
* **Movement.** Smoothstep over 0.75 s. A press during travel reverses it. At 30, 60 and 144 Hz, opening gives exactly one release cue and one stay cue at 0.75 s (0.767 s at 30 Hz, one frame later). Reversing mid-travel gives no stay cue and one seat cue when shut. A zero step, which is what pause passes, freezes the sash and any queued cue.
* **Leave and return.** On exit, travel or reset, `Settle()` completes the movement silently. Open or closed, the state stays for the next visit until the game closes.
* **Pose.** The runtime rotation and offset reproduce `vent.py`'s open pose within 0.25 mm at all 10 sample points, in district metres about 2.08 km from the origin.
* **Allocation.** 100,000 frames of Owns, Toggle, Step, pose and sound values allocate 0 bytes. The latch clips are rendered once on the first visit.

## What you hear

A closed flat filters the street at 2,150 Hz and fully encloses the listener. The opening changes both the wall filter and the room’s contribution to the district mix.

| | Closed | Open |
| --- | --- | --- |
| Street-mix low-pass | 2150 Hz | 5200 Hz |
| Room enclosure passed to HillCourts | 1 | 0.45 |
| Garden layer with unobstructed sight in the control test | reference | +10.1 dB, corner 1649 → 3764 Hz, pan 0.34 → 0.52 |
| Garden layer at the cord with district obstructions | 0.01529 gain, 527 Hz | 0.04891 gain, 1204 Hz |

The listener stands at (−3.33, 0.79) m on the room floor with a 1.65 m ear height. The district sight test includes walls, camera tops and overhangs. The level ratio at this point is 3.20, about 10.1 dB. In rain and at night the existing layer reports `GardenQuiet`, so the change in the wall filter is more noticeable than the garden sounds. The cutoff and enclosure are artistic choices.

The latch is three procedural cues, with modal brass and timber hits and no samples. They are peak-normalised and deterministic. Measured at 48 kHz:

| Cue | When | Peak | RMS over 0.25 s | Down 60 dB after |
| --- | --- | --- | --- | --- |
| Release | the catch lets go | −26.0 dBFS | −50.1 dBFS | 123 ms |
| Stay | the sash lands on its stays | −29.9 dBFS | −48.8 dBFS | 180 ms |
| Seat | the sash closes, catch 28 ms later | −24.0 dBFS | −42.2 dBFS | 180 ms |

Every cue starts at zero with DC below 1×10⁻⁴. The 44.1 kHz renders pass the same limits. A positional source at the latch plays the three clips outside the low-pass on the street. Its level follows the volume taper and the Master and Ambience faders, including mute during playback. Pausing freezes an existing cue and the sash. Exiting stops the source and completes the motion silently.

## Fit (`checks.py`, `report.json`)

The Hill room is rebuilt from `shell.py` and `dressing.py`, without the light bake. The sash is then swept from 0° to 22° in 0.5° steps.

* The closest room surface stays at least 4.0 mm away throughout (wood, the existing frame). The top gap is 8 mm because the outer top corner rises 4.5 mm as it passes the hinge line.
* The curtains are at least 0.147 m away. The cord and toggle are 7 mm from the lower casement's latch lever.
* The radiator top is 0.96 m below the toggle.
* The #257 window box is outside the façade, 0.61 m from any interior part. The #229 print and the stereo are more than 2.3 m away. No footprint, contact row or plan row changes.
* Cost: 912 triangles in three batches (sash 764, cord 64, guide 84), and a 7,585-byte pack.
* Lighting: each vertex borrows the baked light of the nearest room vertex facing the same way. That vertex is at most 0.354 m away for the sash and 0.468 m for the toggle, whose nearest same-facing wall is below the sill. The moving parts keep that light when tilted.

## Reproduce

From the repository root, with NumPy (the district Python environment) and .NET 8:

```sh
python3 -B unity/Tools/Flats/GardenListening/vent.py --check
python3 -B unity/Tools/Flats/GardenListening/checks.py --write      # about 20 s; rewrites report.json and check/pose_samples.csv
python3 -B -m unittest discover -s unity/Tools/Flats/GardenListening
dotnet run -c Release --project unity/Tools/Flats/GardenListening/check
dotnet run -c Release --project unity/Checks/PhotoLoop
```

## Limits

* The sash has no glass indoors, like the existing casements. The façade pane at local z −0.039 is clipped while you are inside. From the street the baked pane still looks shut, and the room is not drawn from outside.
* The comparison uses an authored camera path and offline Vulkan rendering. The audio take models the wall filter and spatial source, with a fixed listener. Windows playback and the native room acoustics still require a licensed Unity run.
* The shoulder height of 1.43 m and the comfortable reach of 0.70 m are design estimates.
