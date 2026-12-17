# Clear morning preset (tasks 440–442)

A fifth light preset for `PragueAtmosphere`: an early spring morning with a low easterly sun, long warm light, cooler sky fill in the shadows and a light river haze. The installer adds it as `Look.Morning`; nothing in this folder changes the game until `install.py --apply` is run.

![Afternoon and morning at three anchors](views.jpg)

`views.jpg` is an offline Lambert-and-fog approximation (`views.py`) over the baked packs from three PhotoWalk anchors. It is not a Unity frame and does not run the game's shaders; the image has no cast shadows (they are sampled for the numbers only).

## Run

From the repository root, Python 3 (NumPy and Pillow only for `views.py`):

```sh
python3 unity/Tools/Atmosphere/Morning/morning.py             # preset and the C# line it installs
python3 unity/Tools/Atmosphere/Morning/morning.py --check     # preset.json is current
python3 -I -B -m unittest discover -s unity/Tools/Atmosphere/Morning -p 'test_*.py'
python3 unity/Tools/Atmosphere/Morning/install.py             # dry run
python3 unity/Tools/Atmosphere/Morning/install.py --apply     # integration (not applied in this PR)
python3 -B unity/Tools/Atmosphere/Morning/views.py --write    # offline views, a few minutes
```

The compiled check (`Check/`) needs the .NET 8 SDK; the unit test skips it when `dotnet` is missing. It compiles the real `PragueAtmosphere.cs` (or a patched copy via `-p:AssetsRoot=<dir>/unity/Assets`) against a small UnityEngine stub (`Check/UnityStub.cs`) and prints every value each preset writes, floats as exact bit patterns.

## Sun: computed

`solar.py` implements the NOAA Global Monitoring Laboratory "General Solar Position Calculations" as used in the NOAA Solar Calculator spreadsheet (after Meeus, *Astronomical Algorithms*), with the spreadsheet's refraction correction.

| | Value |
| --- | ---: |
| Place (rounded, approximate for the district) | 50.07° N, 14.40° E |
| Instant | 20 April 2026, 07:00 CEST (05:00 UTC) |
| Azimuth (clockwise from north) | 82.29° |
| Apparent elevation | 8.69° |
| Towards the sun, game axes (+X east, +Y up, +Z north) | (0.980, 0.151, 0.133) |
| Unity light | `Quaternion.Euler(8.69f, -97.71f, 0)` |

The Euler convention is checked against the existing afternoon light: `Euler(31, 55)` puts the sun at azimuth 235° (south-west), and `solar.unity_light_euler(235, 31)` returns `(31, 55)`.

Self-checks of the algorithm (tests): equinox noon elevation at 50.07° N within 0.6° of 39.93°; June solstice declination within 0.05° of 23.44°. No comparison against an external almanac was made here.

## Light, ambient and haze: design values

None of these is a measurement. They are chosen relative to the existing afternoon (`PragueGame.cs`) and overcast presets.

| | Afternoon | Clear morning |
| --- | --- | --- |
| Sun colour | 255, 223, 177 | 255, 199, 146 |
| Sun intensity | 1.45 | 1.05 |
| Shadow strength | 0.90 | 0.72 |
| Ambient sky | 177, 201, 223 | 148, 179, 216 |
| Ambient equator | 184, 151, 124 | 176, 161, 149 |
| Ambient ground | 104, 83, 69 | 92, 83, 77 |
| Fog colour | 231, 199, 157 | 212, 204, 196 |
| Fog density (exp²) | 0.0040 | 0.0046 (overcast 0.0060) |

## How it plugs in

`install.py` makes 8 anchored edits, each of which must match exactly once; it refuses CRLF files and a second install, and is a dry run unless `--apply`:

- `Atmosphere/PragueAtmosphere.cs` (6): enum `Look { …, Night, Morning }` (appended, so the existing values 0–3 and every recorded replay byte keep their meaning); name "Clear morning"; cycle Night → Morning → Afternoon; the `Set(...)` line above; `_PragueWeather` is set to **0** for Morning; `UpdateLights` returns early for Morning as for Afternoon.
- `Runtime/PragueGame.cs` (2): changing weather into Morning stops rain, and switching rain on in Morning moves to Overcast, both as Afternoon does today.

Because the shaders receive weather 0, every shader path stays the dry-daylight one: no new shader code, no sky texture, no renderer setting. The sky's sun glow, disc and valley haze already follow `_MainLightPosition`, so they move east with the sun.

### Every place that reads the preset

`sites.json` lists every file under `unity/Assets` that matches the preset regex (`_PragueWeather`, `PragueAtmosphere.Look`, `LightPreset`, `atmosphere.Apply/Cycle/Current/…`, `.Weather`) with its exact match count at `bc47eca`, and what Morning does there. The test fails if any file gains or loses a match. In short:

- **F9 replay** (`PragueGame.Replay.cs`, `LookBack.cs`): records `(byte)LightPreset`; byte 4 round-trips, no edit.
- **Photo sky**: photo mode renders the same `RenderSettings.skybox`; `PhotoWalk.cs` marks suggest afternoon/blue hour/night only, so no edit. A future morning mark needs a `"morning"` case.
- **Lit rooms** (`PragueRoom.hlsl`): weather 0 → afternoon daylight level.
- **Cloud colours** (`PragueSky.shader`, `Coverage`): dry daylight cloud field, coverage .43.
- **Traffic lights** (`SignalDaylight` in `PragueGame.cs`): default 1, full daylight.
- **Road wetness** (`PragueSurface.shader`): weather 0 → dry, no film or gloss; rain cannot be on in Morning.
- **Smoke run** (`PragueSmokeRun.cs`): asserts the four existing looks by name; unaffected.
- `unity/Tools/PhotoWalk/world.py` mirrors the presets offline; not edited (shared tool).

## Measured checks

- Compiled check, before vs after install on a scratch copy: the four existing presets print **bit-identical** values (sun Euler and direction, tint, intensity, shadow strength, three ambient colours, fog colour and density, `_PragueWeather`, names, cloud coverage). Morning prints weather 0 and Euler (8.69, −97.71). Cycle: Afternoon > Overcast > BlueHour > Night > Morning > Afternoon; `Dispose` returns to Afternoon with weather 0.
- Installer tests: dry run writes nothing, applies once, second run refused, CRLF refused, missing anchor refused, every existing `Set(...)`/`Rgb(...)` line kept verbatim.
- `unity/Tools/PhotoWalk` tests still pass (they read the existing preset lines).
- `python3 unity/Tools/metadata.py`: 0 GUIDs added.
- Offline views (`views.json`, 128×80 rays per view; cast shadows from 150 sampled hit points per view; approximation, not Unity):

| Anchor (PhotoWalk `views.csv`) | Sunlit samples, afternoon → morning | Surfaces facing the sun | Mean luma |
| --- | ---: | ---: | ---: |
| `andel-golden-corner` | 19.3% → 24.7% | 43.2% → 42.6% | 0.537 → 0.477 |
| `konvarce-vysehrad` | 98.7% → 23.3% | 98.8% → 63.4% | 0.672 → 0.540 |
| `konvarce-pankrac-dusk` (valley, looking east) | 72.7% → 55.3% | 94.3% → 69.9% | 0.671 → 0.592 |

  The Na Konvářce anchor faces east-north-east, so the low morning sun is behind the houses it looks at and most of that view goes into shade. The speckle on the Anděl facades in `views.jpg` comes from the summed per-triangle normals the offline caster uses, not from the preset.

## Not done / unknown

- Unity editor or player not run; the edited C# was compiled only against the stub, not UnityEngine.
- At 8.7° the sun is low: URP shadow cascades, long shadows across Plzeňská and the hill, and bloom on the low sun disc need a look in Unity. 07:30 CEST (13.5°) is the obvious fallback (`morning.py` INSTANT).
- The painted east-bank valley layers and the sky's eastern tower silhouettes were drawn for afternoon/dusk light; with the sun now behind them they may read too bright or flat. No shader change was made.
- No morning-specific sky gradient, river mist layer or cooler shadow tint in the shaders: all morning character comes from the light, ambient and fog values. A `_PragueMorning` uniform would be the small next step if more is wanted.
- Lit rooms use the afternoon daylight level; street lamps stay off.
- The colours have not been compared with photographs of a Prague morning.
