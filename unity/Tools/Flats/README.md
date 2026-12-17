# Two flats above the street

[Garden flat](../../../docs/unity/Na-Konvarce-flat.jpg) · [Photographer’s flat](../../../docs/unity/Andel-flat.jpg) · [Take a print home](../../../docs/unity/Smichov-prints.jpg) · [Controls](../../README.md#visit-the-flats)

## Where to try them

On the map, press Tab and type `byt` or `flat`. Select a destination in the GT and follow the mint line. Park clear of traffic. Press F, then follow the new on-foot target to the entrance.

| Place | From the road pin | Things to find |
| --- | --- | --- |
| Na Konvářce | Allow about 22 m on foot. Cross to the bank when clear, go through the white arch and approach the red door. | Five steps to an oak floor, a record deck by the stair rail, a reading chair facing the room, a print over the sofa and the river through the window. |
| Anděl | Allow about 9 m on foot. Walk to the arch on the north pavement of Plzeňská. | The entrance takes you upstairs to the hall. Find a camera desk, parquet, a portable radio by the bed and a print in the hall. |

**E** enters at the street door and returns you to the same landing at the inside door. Elsewhere the prompt follows the nearest available interaction. Try **L** for the pendant lights, **E** by the reading or desk lamp, **T** for music and **N** for another track. Change the weather with **Y** and compare the room with both lights off. **U** opens photo mode. Save the exposure with **Space** and press **U** to go back. At the picture frame, **E** puts up a print of the latest successful shot. Each flat can keep a different picture until you close the game.

After you order a print at Fotografie, press **Shift+E** by either home frame. **T** previews each shop print and the original linocut. **E** hangs your choice. **Esc** or walking away restores the previous picture. [Bring a print home](../Photo/WallPrint/README.md)

## How the buildings fit

The entrances and four window openings line up with the existing game façades in [Houses.bytes](../../Assets/PragueDrive/Resources/Smichov). The skyline, traffic and weather outside come from the same world. Furniture, floor plans, entrances and curtains are fictional. No private floor plans or resident data were used. For map and terrain sources see [district provenance](../Smichov/data/SOURCES.md).

- [layout.py](layout.py) defines each door centre, outward normal, sill, head, window width, floor and arrival. Local +Z runs into the room. One unit is one metre. [shell.py](shell.py) builds the openings, steps, walls and trim.
- [dressing.py](dressing.py) places the two furniture collections and their contact footprints. [mesh.py](mesh.py) supplies bevels and lighting subdivisions. All movable interactions and rug bounds are written in that same frame. The CSV and geometry must be regenerated together.
- [light_bake.py](light_bake.py) traces against the finished local mesh in Blender. It stores occlusion, diffuse window light, ceiling and task lighting separately as four bytes per vertex. A vertex shader unpacks them before interpolation. [PragueRoom.hlsl](../../Assets/PragueDrive/Resources/Shaders/PragueRoom.hlsl) mixes the channels for each switch and weather setting, with procedural floors and materials. The street-facing wall is clipped for the interior view only. Window views and shutter shots stay in district coordinates.
- [FlatPlan.cs](../../Assets/PragueDrive/Flats/FlatPlan.cs) reads the contacts and actions. Each visit uses the walking controller with its own closed boundary. The door reserves your street position while the district runs. Residents and vehicles keep clear of the return point. Leaving restores the same parked GT and street pose.
- [FlatView.cs](../../Assets/PragueDrive/Runtime/FlatView.cs) loads each furnished pack on first visit, with one room batch and an optional photo mount. The longest side of a landscape print is at most 960 pixels. The mount fits the whole image, including credits, and both frames can share the same texture in memory.

## Reproduce

From the repository root, with the district Python environment (NumPy and Shapely), Blender 4.3.2 and .NET 8 available, run the following. Set `BLENDER` to an executable path if needed. Players use the committed data and do not need Blender.

```sh
python3 -B -m unittest discover -s unity/Tools/Flats
python3 -B unity/Tools/Flats/build.py --check
dotnet run -c Release --project unity/Checks/DistrictMap
dotnet run -c Release --project unity/Checks/FootTraffic
dotnet run -c Release --project unity/Checks/Sound -- --floors-wav floors.wav
```

For a fast lighting experiment, run `python3 -B unity/Tools/Flats/build.py --flat Hill --quick --out /tmp/flat-preview`. A full build with no arguments regenerates both production packs and plans. Check before committing. A different Blender BVH implementation or floating-point library may perturb the baked lighting. Compare the geometry, light channels and views when upgrading.

The [floor demo](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Footsteps.mp3) isolates the generated contacts at a steady walk. It crosses pavement, oak, a woven rug and parquet. The isolated sound is raised sixfold so you can hear it without the rest of the mix.

## What to check on Windows

The gallery uses the game's packs and shaders in an offline Vulkan renderer. The camera checks cover an active room, a credited test print seen straight on and obliquely, and an unchanged street view before and after the visit. They do not measure Unity frame rate, the on-screen controls or actual audio device latency.

1. With the GT near each entrance, follow the path above in both directions. Check the E prompt, every step, a visit in a shower, the hush on entry and the return to traffic sounds outside.
2. Keep the ceiling light off and switch the local lamp on. In the garden flat, watch the record spin and pause. Check that the GT radio does not play over it.
3. Save a genuine photo, put it up in one flat, take another shot and frame it in the other flat. Revisit and verify orientation, colour, borders, the two distinct images and the album files.
4. Try pause, photo mode, a weather change, travel and recovery from indoors. Confirm the room and cutaway are gone when you return to driving.
