# WindowLife (tasks 512–514)

A few lit flats on the Ženské domovy block change while you watch at blue hour and night: a light goes off for half a minute, a dark room comes on, somebody crosses a lit room, side curtains are drawn and later opened, a sheer sways. Everything happens inside the existing traced rooms of [EveningRooms](../../EveningRooms/README.md) in `PragueSurface.shader`. There are no new scene objects, textures, keywords or passes.

![Static rooms, four drive-clock times and the largest change](views.jpg)

`views.jpg` is an offline numpy render of the mirrored shader on the real `Smichov/Domovy.bytes` panes (the outermost west-facing wall, 103 sashes, eye 16 m out at about 1.6 m). It uses a paint value of 0.2 and full pane glass, no atlas, fog or exposure. It is not a Unity frame.

## Run

Python 3 with NumPy (Pillow for `--views`). From the repository root:

```sh
python3 -I unity/Tools/Architecture/WindowLife/window_life.py           # rewrite results.json (about 1 min)
python3 -I unity/Tools/Architecture/WindowLife/window_life.py --check   # exit 1 if results.json is stale
python3 -I unity/Tools/Architecture/WindowLife/window_life.py --views   # also rewrite views.jpg
python3 -I -B -m unittest discover -s unity/Tools/Architecture/WindowLife -p 'test_*.py'
```

## How it works

- **Which windows.** `install.py` gives the one Ženské domovy batch that uses the `Smichov/FacadeBays` atlas (`Domovy · windows and doors`, 1,119 sash panes) its own material with `_WindowLife = 1`. Every other façade keeps the shared material with `_WindowLife = 0`, which returns the original room exactly. A world-space box would not do: 17 sashes of the neighbouring house in `Houses.bytes` stand 1.3–1.6 m from Domovy sashes inside the block's bounding box.
- **Which rooms.** Only sash rows (atlas v ≥ 0.75) after dusk, the existing `ApartmentRoom()` path. Shop rows, doors, office bays, the Anděl shops and the two playable flats (separate packs) are not touched. A second hash of each room's existing key picks the behaviour: 53 lights-off, 56 lights-on, 53 walker, 3 curtain, 4 sheer sway; 950 rooms stay as they were (`results.json`).
- **Clock.** `_PragueBreezeTime`, which `PragueGame` advances only in active play (frozen in photo mode and on the map) and replay sets from `frame.WorldTime`. So a photo or an F9 frame shows the same windows every time. Each room has its own 120–183 s cycle and phase, so changes are staggered.
- **Cost.** One extra `RoomHash`, a few comparisons and `smoothstep`s per sash pixel on one material, plus one `exp` for the walker. No texture read. One more material (same shader variant), no extra draw call: the Domovy batch already had its own renderer. Reflection-probe captures (`_ProbePass`) see the static rooms.
- **Fallback.** Set the Domovy material's `_WindowLife` back to 0 (or skip the two `MeshLibrary.cs` lines) and the block is the original EveningRooms result, bit for bit in the mirror. Beyond 55–110 m the room already fades to its mean light, which follows the switched level, so far away only the light switching remains.

All timings, shares and amplitudes are design values.

## Measured (`results.json`, offline mirror)

- With `_WindowLife` off, 400 panes (200 Domovy, 200 Houses) match the EveningRooms mirror exactly (max difference 0.0).
- Over 600 s in 0.5 s steps, 112 of the 169 animated panes visibly change (mean RGB moves more than 0.01 at a street-level look). At any moment 5–77 panes differ from the static rooms, mean 30.6. The largest luminance step between two half-second samples is 0.275 (a light switching, with a 0.3 s fade).
- In the view, 1.08 % and 1.52 % of window pixels change at drive clock 30 s and 150 s; at 70 s and 110 s none of these 103 sashes differs.
- Afternoon and after-rain do not call `ApartmentRoom()`, so daylight is untouched; the installer test checks that outside the room code only the property and the material constant change and the call site is the same.

## Integration (`install.py`)

Dry run by default. Eleven anchored edits, each must match exactly once; a second run and CRLF files are refused.

- `Resources/Shaders/PragueSurface.shader`: the `_WindowLife` property and `UnityPerMaterial` constant, the functions from `window_life.hlsl` above `ApartmentRoom()`, and four one-line hooks inside it (level, walker shadow, curtain reach, sheer fold phase).
- `Packs/MeshLibrary.cs`: the Domovy FacadeBays material gets its own cache key and `_WindowLife = 1`.
- `Tools/EveningRooms/test_evening_rooms.py`: its exact property list gains `_WindowLife`, and its optional glslang stub declares `_WindowLife, _ProbePass`.

```sh
python3 -I unity/Tools/Architecture/WindowLife/install.py --apply
python3 -I unity/Tools/metadata.py
python3 -I -B -m unittest discover -s unity/Tools/EveningRooms -p 'test_*.py'
```

Tried on a scratch checkout of `d314c1a`: applied cleanly (3 files, +78/−5), `git diff --check` clean, `metadata.py` 0 GUIDs added, EveningRooms 18 tests OK (1 skipped: glslang not installed), `unity/Checks/Atmosphere` passes.

## Not done or not checked

- Not run in Unity and the HLSL was not compiled (no glslang or Unity here). The mirror is float64; the shader is float/half.
- The walker shadow is a soft band on every room surface, not a figure; the curtain motion only affects rooms that already have side curtains (3 of the selection).
- No sound, no per-flat story, no link to the player's actions.
- The render ignores the atlas paint and fog, so absolute brightness is not comparable with the game.
