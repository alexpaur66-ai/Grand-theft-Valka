# Tactile paving at Anděl

On Plzeňská look for a pale edge and six rows of terracotta studs on each side of the tracks. Both strips use the existing pavement shader, including reflections after rain. One opaque mesh batch holds 285 vertices and 157 triangles. Its repeating 256 × 256 texture stores relief in alpha. The mesh sits 6 mm above the baked sidewalk faces to avoid drawing at the same depth. Walking, tyre contact, curbs and obstacles stay unchanged.

![Before and after the inlays on both platforms, followed by the view from the GT](../../../docs/unity/Andel-platforms.jpg)

Look across the tram tracks from each platform and through the side window. The right column shows the new paving. These are matched offscreen Vulkan views of the district geometry and shaders. Check real-time rendering on the target PC.

## Evidence and limits

The [16 December 2026 OpenStreetMap extract](../OverheadEvidence/osm-overhead-extract.json) records `tactile_paving=yes` on [A](https://www.openstreetmap.org/way/150818836) and [B](https://www.openstreetmap.org/way/150818802), and `no` on [C](https://www.openstreetmap.org/way/152460947) and [D](https://www.openstreetmap.org/way/491796845). [Source and selection notes](../OverheadEvidence/README.md) describe the imagery-traced outlines and their uncertainty. The tags establish presence only. The colours, pattern, width, setbacks and post cutouts are our own illustration. Actual paving details and accessible routes remain unverified.

The generator projects each ring into [project metres](data/projection.py) and uses its long edge nearest the tram path. Parts of the mapped platforms fall on the game's drivable surfaces. At A the game curb sits about 0.55–0.74 m inside the mapped edge, and at B about 0.12–0.34 m. To fit the existing sidewalk the 48 cm strips start 0.98 m inside A and 0.58 m inside B. They leave room for the granite caps, stop signs, overhead posts and bollards. The 11 bases along the strips have at least 8 cm of clearance to their collision boxes.

| Platform | Mapped area | On baked sidewalk | Inlay | Minimum tram box gap to mapped outline | To sidewalk inside outline | To inlay |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 192.28 m² | 147.78 m² | 30.72 m² | Overlap | 0.501 m | 0.963 m |
| B | 195.97 m² | 88.16 m² | 29.44 m² | 3.431 m | 3.773 m | 4.021 m |
| C | 459.41 m² | 296.30 m² | — | 3.285 m | 4.308 m | — |
| D | 407.45 m² | 371.60 m² | — | 0.248 m | 0.617 m | — |

[The check](check_tactile.py) samples 9,201 poses at 25 mm intervals from station 1025 to 1255 in [Track.csv](../../Assets/PragueDrive/Resources/Transit/Track.csv). It interpolates by row and uses both bogie centres and the three contact rectangles from [StreetTram](../../Assets/PragueDrive/Transit/StreetTram.cs). Review those constants together when changing the coach. Distances are horizontal samples of the game geometry. They exclude the elevated mirrors and do not establish physical clearances on the street.

As the tram turns away from A, the mapped corner enters the central box by up to 45 mm. The baked curb and both strips remain clear. C also covers 0.919 m² of rendered rail graphics on a neighbouring track. These are reasons to preserve the current ground when fitting the strips.

## Rebuild and check

Use the [street tool environment](README.md) from the repository root. The first command writes only `Smichov/Tactile.bytes` and `Smichov/TactilePaving.png` in Resources. Skip it for read-only asset checks.

```sh
python3 unity/Tools/Smichov/tactile.py
python3 unity/Tools/Smichov/tactile.py --check
python3 unity/Tools/Smichov/check_tactile.py
python3 unity/Tools/metadata.py
dotnet run --project unity/Checks/Packs -c Release
dotnet run --project unity/Checks/Tram -c Release
```

In Unity, inspect the post cutouts from both approaches on foot, the tram's departure and the left window view from the GT in daylight and after rain. Check for flicker as the strips recede.

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Preserve attribution and access to the [machine-readable extract](../OverheadEvidence/osm-overhead-extract.json) and [district sources](data/SOURCES.md) when distributing derivatives. Heights follow the [adapted terrain](data/ELEVATION.md) including ČÚZK DMR 5G, 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
