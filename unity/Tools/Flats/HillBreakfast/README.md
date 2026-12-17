# A morning kettle in the garden flat (tasks 497–499)

An original electric jug kettle, a cup and a steam plume on the existing pantry counter of the Na Konvářce garden flat. Walk up to the counter and press **E** (or **A** on an enabled controller). The rocker clicks down, an amber lamp lights and the water starts to rumble. After 40 seconds of game time the thermostat snaps the switch off, a plume rises from the spout and the water cools again. Press **E** early to switch it off; the water keeps the heat it has.

![Kettle and cup from the door landing and the counter, cold and at the boil](views.jpg)

`views.jpg` is an offline flat-shaded render made by `checks.py` from the room geometry in `../shell.py` and `../dressing.py`, without the baked light. The steam is composited with its own vertex alpha. It is not a Unity frame.

Nothing here is installed yet. `install.py` holds the integration and has only been run on a scratch copy.

## Where it is

The pantry counter is `counter(room, -1.30, 6.068, -90, 1.427)` in [dressing.py](../dressing.py): a 1.443 × 0.598 m worktop at 0.938 m, with three jars, a plant and a wall cabinet above. The kettle sits on the free end of the worktop, towards the fridge. Its spout points along the counter and its handle towards the jars. All values below are design choices in the Hill local frame (`../layout.py`, metres, +Z into the room). The flat interior is fictional, like the rest of the flat (see [../README.md](../README.md)).

| Item | Value |
| --- | --- |
| Power base centre | x −1.135, z 6.400, on the worktop at y 0.938 |
| Jug | radius 0.078 m, lid at y 1.135, spout tip (−1.135, 1.127, 6.518) |
| Rocker switch (E point) | (−1.147, 0.986, 6.287), at the foot of the handle; hinge y 0.980, travel 14° |
| Indicator lamp | on the base, (−1.195, 0.950, 6.340) |
| Cup | centre (−1.105, 6.655), radius 0.041 m, height 0.086 m |
| Steam plume | 12 ovals rising 0.42 m from the spout and leaning 0.20 m towards the room |

## How it behaves ([HillKettle.cs](Runtime/HillKettle.cs))

* **E.** The switch takes E within 0.85 m when it is the nearest interaction point and you are on the room floor, the same rule as the garden window cord. The prompt reads “Switch on the kettle”, “Switch off the kettle” or, while the water is above 80 °C, “Boil the kettle again”.
* **Heat.** Water starts at 18 °C and reaches 100 °C in 40 s while switched on. Real kettles take minutes; 40 s is a game-time design value. At 100 °C the kettle switches itself off with a louder thermostat click.
* **Cool.** Switched off, the water cools towards 18 °C with a 300 s time constant (design value).
* **Steam.** None below 70 °C, full at the boil. After the click the plume drops to 60 % and thins as the water cools. The runtime scales the plume about the spout and hides it below 2 %.
* **Pause.** A zero step, which is what pause passes, freezes the water, the steam and any pending click. Steps are capped at 0.25 s.
* **Leave.** On exit, travel or reset the kettle switches off silently and the water returns to room temperature. It is never left heating while you are away. Time away is not simulated.

### Sound

All procedural, no samples. Three clicks are rendered once when the room loads. A two-second simmer loop (low rumble, hiss and small bubble taps) plays while the kettle heats. Its level follows the water temperature and fades over about half a second after the click.

| Cue | Peak | Down 60 dB after (48 kHz) |
| --- | --- | --- |
| Switch on | −25.0 dBFS | 103 ms |
| Switch off | −26.9 dBFS | 31 ms |
| Thermostat click at the boil | −21.0 dBFS | 126 ms |
| Simmer loop | −28.0 dBFS | loops without a step: seam 1.6 × 10⁻⁴ against a median sample step of 3.3 × 10⁻³ |

The kettle's two audio sources use the vent latch's taper with the Master and Ambience faders. They pause with the game and stop on exit.

## Fit (`checks.py`, `report.json`)

The Hill room is rebuilt from `shell.py` and `dressing.py`, without the light bake.

* The base and cup stand exactly on the worktop (0 mm gap) and inside its outline.
* Kettle to the nearest room surface above the worktop: 0.214 m (a jar). Cup: 0.434 m. Cup to kettle: 0.093 m in plan.
* Steam ovals at full size: at least 0.145 m from any room surface. The nearest is the wall cabinet. As a conservative box the plume is 0.017 m from a cabinet handle.
* Reach: the pantry front is at x −1.0005. A walker's centre can come to x −0.7205, 0.426 m from the switch. From an assumed 1.43 m shoulder the switch is 0.616 m away (the same assumed values as the garden window cord).
* The other E points are 4.5 m (frame) to 6.3 m (reading lamp) away.
* Visibility: from the door landing (eye 1.62 m at local (0, 1.35)) the kettle and cup cover 133 pixels of a 560 × 380 view; it is small but not hidden. From the counter they cover 3,864 pixels.
* Triangles: kettle 976, cup 480, switch 168, lamp 12, steam 2,688. Five batches in their own 35,918-byte pack. The room-shaded parts borrow baked light from the nearest room vertex facing the same way, at most 0.356 m away. The steam uses the glass finish.

## Runtime check (`Check/`, .NET 8)

`dotnet run -c Release --project unity/Tools/Flats/HillBreakfast/Check` compiles `HillKettle.cs` with the production `FlatPlan.cs`, walking model and `GardenVent.cs`, and reads the shipped `HillPlan.csv`. 38 checks pass ([check-output.txt](check-output.txt)):

* E at the nearest standing point and beside the cup, not from 0.89 m, the turntable, the reading lamp, the stair or the Anděl flat. On a 2 cm grid the kettle owns 0.41 m² where a walker fits, and no cell is shared with the vent, lamp, record player, frame or exit.
* One on-click and one thermostat click at 40.000 / 40.016 / 39.999 s at 30 / 60 / 144 Hz.
* Steam 0.99 at the click, 0.60 five seconds later; 48.2 °C after 300 s as expected.
* Pause holds the pending click; early cancel at 10 s keeps 38.5 °C; leaving mid-boil resets silently; NaN, infinite and negative steps change nothing; a 5 s stall counts as 0.25 s.
* The rocker turns 14.00° about its own hinge and the steam scales about the spout, both in district metres.
* Click peaks, zero start and decay at 44.1 and 48 kHz. DC of the thermostat click is 1.0 × 10⁻⁴ (limit 2 × 10⁻⁴).
* 0 bytes allocated over 100,000 frames of Owns, Toggle, Step, the two poses and the prompt.

## Integration (`install.py`, not applied)

```sh
python3 -B unity/Tools/Flats/HillBreakfast/install.py            # dry run: every anchor must match once
python3 -B unity/Tools/Flats/HillBreakfast/install.py --apply
python3 -B unity/Tools/metadata.py --write                       # three new .meta files
dotnet run -c Release --project unity/Checks/PhotoLoop
```

It copies `HillKettle.cs` to `Assets/PragueDrive/Flats/` and `FlatView.HillKettle.cs` to `Assets/PragueDrive/Runtime/`, writes `Resources/Flats/HillBreakfast.bytes` with `kettle.py`, and makes ten anchored edits. Each anchor is a whole line and must match exactly once, or nothing is written. CRLF files and a second run are refused.

* `FlatView.cs` (7): prompt and use after the vent, the Hill hint text, loading the kettle before the vent, stepping it after the vent, stopping it on exit and disposing its clips.
* `FlatView.GardenVent.cs` (1): `MixVent` also mixes the kettle.
* `unity/Checks/PhotoLoop/PhotoLoop.csproj` (1): compiles the two kettle files.
* `unity/Checks/PhotoLoop/UnityShim.cs` (1): adds `AudioSource.loop`, `clip` and `Play()` to the check's Unity stand-in.

The kettle loads before the vent so that `AudioSource.Last`, which PhotoLoop reads as the latch, is still the latch.

Tried on a scratch copy of main `d314c1a`: all anchors matched once, `git diff --check` was clean, `metadata.py --write` added 3 GUIDs and then passed, and a second run was refused. With it applied:

* PhotoLoop: the same 7 PASS lines as main, exit 0.
* Packs: 42 PASS (main 41). The new one decodes `Flats/HillBreakfast.bytes` and checks its winding: 5 batches, 2,996 vertices, 4,324 triangles.
* FootTraffic (40 PASS) and PrintShop (92 PASS), which compile every file in `Flats/`, pass as on main.

## Reproduce

```sh
python3 -B -m unittest discover -s unity/Tools/Flats/HillBreakfast
python3 -B unity/Tools/Flats/HillBreakfast/kettle.py --check
python3 -B unity/Tools/Flats/HillBreakfast/checks.py --write --views   # about 80 s with the views
dotnet run -c Release --project unity/Tools/Flats/HillBreakfast/Check
```

Python needs NumPy, and Pillow for `--views`.

## Not done or not checked

* Not run in Unity. `FlatView.HillKettle.cs` is compiled only against the PhotoLoop Unity stand-in, and the PhotoLoop walk does not use the kettle.
* The PhotoLoop stand-in plays nothing, so the simmer loop, its looping and the spatial blend were not heard in an engine. Nobody has listened to the sounds on a speaker.
* The cup is static: no pouring and no steam from the cup.
* The steam is 12 translucent ovals scaled as one part. How the glass finish lights them in the room was not seen in Unity.
* The indicator lamp uses the room's `glow` material kind, but nothing ties it to the room light; it is simply shown or hidden.
* The kettle's light is borrowed from nearby room vertices up to 0.356 m away, so its shading is approximate.
* The existing stovetop kettle on the hob (`kitchen.py`) stays as it is; the flat now has two kettles.
