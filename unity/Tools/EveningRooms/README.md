# Evening rooms (tasks 104–106)

Apartment windows from Anděl to Pod Děvínem after dusk: an audit of the windows the driver passes, a cheap interior-depth room in `PragueSurface.shader`, and offline checks against the real bake. The tool reads only files in this repository: the PD01 packs `Smichov/Houses.bytes` and `Smichov/Domovy.bytes`, `Smichov/Route.csv`, `Tools/Smichov/data/buildings.json` and the shader itself. It uses numpy and the standard library. It needs no Unity and no network.

```sh
python3 -I unity/Tools/EveningRooms/evening_rooms.py           # rewrite the three outputs
python3 -I unity/Tools/EveningRooms/evening_rooms.py --check   # exit 1 if any output is stale
python3 -I -B -m unittest discover -s unity/Tools/EveningRooms -p 'test_*.py'
```

`glslangValidator` (Ubuntu package `glslang-tools`) is optional. When it is installed, one test compiles `ApartmentRoom()` with stub URP helpers through the glslang HLSL front end. Without it, that test is skipped. Neither replaces a Unity import.

## Outputs

| File | One row per | Contents |
| --- | --- | --- |
| `summary.json` | route | Street-facing apartment windows, lit/unlit shares before and after, share of identical neighbours before and after |
| `buildings.csv` | building with street-facing apartment windows | Building id from `buildings.json`, area (`Andel`, `Na Konvarce` or blank), route stations, nearest distance, windows, distinct atlas tiles, unlit before, lit/dark after, alike neighbour pairs before/after, `unlit_score` (unlit windows weighted by 20 m / max(distance, 8 m)). Sorted by score |
| `samples.csv` | sample window | Six per priority area: lit warm, lit cool, lit neutral, dim, screen glow and dark rooms, with the eye position for a visual check |

A window is *street-facing* when its centre is within 45 m of the route centreline (horizontal) and the pane turns towards it (cosine > 0.3). The areas are route stations 0–230 m (Plzeňská up to the Radlická turn, `Andel`) and 2068–2421 m (all of Na Konvářce in `Route.csv`). Window ids are `pack:batch:q<n>`, the n-th quad of that batch in `Batch.face()` order. They refer to the current bake and change if `buildings.py` is rebaked. Arched sashes are several quads cut from one tile. They are merged into one window under the id of their first quad.

Sample eye positions are on the route centreline at the nearest station, 1.1 m above the road (the GT seat camera height, rounded). `yaw_deg` is `atan2(dx, dz)` towards the window. `back`, `side`, `floor` and `ceiling` are the shares of a 9 × 9 grid of rays through the glass that reach each surface of the traced room from that eye. `mean_rgb` is the linear light leaving the glass before fog and exposure.

## 104 · What the driver saw before

Measured on the current bake with the original `Interior()` rule (`summary.json`):

- 4,665 street-facing windows, including office bays at Palác Anděl. 58.9 % stayed completely unlit at dusk and 14.8 % reached full brightness. The seed came from the per-window glass tint and the atlas column pair, so 13.7 % of horizontally adjacent windows on one storey looked identical (same tile and same light).
- Lit windows only multiplied the flat sash picture by the bulb colour. There was no depth. The same four sash pictures repeat across each house: most houses use four tiles (`distinct_tiles`), the most common picture covers a median 33 % and up to 55 % of a house's street-facing windows (houses with 10 or more).

Most conspicuous, by unlit windows close to the drive (`buildings.csv`):

| Area | Building id | Route stations | Nearest | Windows | Unlit before |
| --- | --- | --- | --- | --- | --- |
| Anděl, Plzeňská | 35184754932174 | 47–199 m | 4.7 m | 191 | 94 (49 %) |
| Anděl, Radlická corner | 35184402724386 | 145–284 m | 11.6 m | 435 | 312 (72 %) |
| Anděl, Plzeňská | 35184402724387 | 98–143 m | 14.7 m | 226 | 110 (49 %) |
| Na Konvářce | 35184422304213 | 2251–2275 m | 12.0 m | 58 | 36 (62 %) |
| Na Konvářce | 35184422304275 | 2334–2361 m | 17.1 m | 55 | 43 (78 %) |
| Na Konvářce | 35184422304212 | 2349–2363 m | 11.8 m | 21 | 16 (76 %) |

The [stepped Radlická corner](../Architecture/RadlickaCorner/README.md) is now the largest single group of street-facing panes under the original lighting rule. The next three groups are the Plzeňská façade of Nový Smíchov, the second Radlická block at 331–428 m and Palác Anděl. Four Křížová buildings and two other Radlická buildings fill out the top ten. For building ids beginning with 35184, subtract 2^45 for the OSM way id.

## 105 · The room behind the glass

`ApartmentRoom()` runs only when `_PragueWeather >= BlueHour` (2), which includes `Night` (3, moonlight), only for `_Finish == 10` (the `Smichov/FacadeBays` atlas) and only for the sash rows (UV v ≥ 0.75) and office bays (v < 0.125). It is multiplied by the pane mask from the atlas alpha, so frames, sills and walls get nothing. Afternoon (0) and after rain (1) are byte-for-byte the original paths. Shop windows, fascias, doors, garages, the hand-furnished Anděl shops (`_Finish == 13`), glass, vehicles and every other finish keep the original `Interior()` or nothing.

The Pod Děvínem garage lamp uses a warm diffuser from the shop row. The synagogue arches and both sides of the Nový Smíchov canopy use reflective parts of glazed door tiles. These surfaces stay outside the room rows. The upright office windows above the mall entrance still receive room lighting.

What is visible through the glass, per window:

- A box room traced in metres from the pane: a back wall 3.2–5.8 m deep with one tall dark cupboard, two side walls extending 0.6–2.2 m past each jamb, a plank floor 0.85 m below the sill (0.40 m for office bays) and a ceiling about 3.05 m above the floor. Looking up from the street, the ceiling and the lamp's pool of light dominate. At eye level, the back wall and floor show.
- A ceiling lamp at a per-room position with inverse-square falloff: warm (½ of lit rooms), neutral (¼) or cool (¼).
- 30 % of rooms fully lit, 10 % dimly lit from a hallway, 8 % lit only by a cool screen glow, and the rest dark with a faint street spill so they keep some depth.
- Curtains 12 cm inside the glass: none, side curtains with folds, a drawn sheer, or a half-lowered blind (¼ each). Lit cloth glows through. Four fabric colours.
- The painted sash, curtains and glazing-bead shading from the atlas still modulate the result.
- Beyond 55–110 m the trace fades to the room's mean colour, which avoids shimmer.

These fictional interiors are a lighting effect for blue hour and moonlight. They have no geometry or collision. The two playable flats use separate geometry. A window keeps the same room while driving because its key comes from attributes that are constant across the quad (the exact atlas tile and the baked 8-bit glass tint, `RoomHash(tint × 64 + tile)`). The tint is converted back to its sRGB byte before hashing, so half-precision interpolation cannot flip it.

The added lighting uses `ddx`/`ddy` of the position and UV in uniform control flow, three plane intersections and a few multiply-adds. It adds no texture samples, loops, shader properties, keywords, uniforms or interpolators.

The 135 green office quads include 17 with a vertical colour gradient. Green exceeds red by more than 0.005 at all four vertices in both colour spaces. These panes use the tile as their only key. A tint derivative was unreliable in photo mode. At 5120 × 2880 and 135 mm it broke a single window into horizontal bands. The colour rule kept that pane dark at both test distances.

## 106 · Checks on real samples

`test_evening_rooms.py` (18 tests) checks:

- **Interface.** The 16 shader properties include both rain-glass inputs, all original includes, pragmas and weather/lamp declarations are present, there are no new `multi_compile` lines, and `ApartmentRoom()` contains no texture sample, loop, derivative, `discard` or lamp array. It is called once, inside the `>= BlueHour` block, after the derivatives. The rain call to `Interior()` is unchanged. The function compiles in glslang when available.
- **Material.** `MeshLibrary.SurfaceKind` maps only `Smichov/FacadeBays` to finish 10, and only `Houses.bytes` and `Domovy.bytes` use that texture.
- **UV.** The survey groups 30,986 quads into 30,601 windows. All quads keep their four corners inside one tile, clear of the edge. No triangle mixes apartment rows with the shop, sign, accent, garage or door rows (more than 1,000 such vertices exist). The fitted tile frames are horizontal along U and vertical along V, except 14 sloped sashes on tiles 24–27 (which generator places them was not traced). The test verifies the colour rule on all 17 graded office bays and the constant tint elsewhere.
- **Rooms.** The numpy mirror matches the shader's constants and hash. A straight ray reaches the back wall, a steep one the ceiling or floor. Opaque texels give zero. Dark rooms are dim but not black. Far rooms are uniform.
- **Street.** 25–35 % of street-facing windows are lit. Identical neighbours fall from 13.7 % to 2.8 %. The mean evening light from the glass stays within 0.5–2× an estimate of the original (the original rule with the atlas's median glass luminance, 0.12 linear).
- **Outputs.** The samples cover both areas, including lit and dark rooms and at least one view into the back wall, and the committed outputs are current.

## Limits and handoff

- [Three matched views](../../../docs/unity/Evening-rooms.jpg) compare the actual assets and shaders in an offline Vulkan renderer. Brightness, the 0.7 gain and fade distances are tuned against the original light budget. Confirm the result in Unity on Windows, especially with post-processing enabled.
- [Ženské domovy](../Smichov/Domovy/README.md) now gives 1,120 openings individual glass tints. With the same room shader, identical neighbours among the 160 street-facing openings fell from 37 pairs to zero. The 17 graded office bays at Na Konvářce 35184422304438 still vary only by tile and come out dark.
- The 14 sloped sashes (tiles 24–27) trace their room in the sloped pane's frame.
- The "before" figures assume Unity linear colour space, as the project uses.
- Window ids and eye positions depend on the current bake. Regenerate the three outputs after changing a façade and run `--check`.
