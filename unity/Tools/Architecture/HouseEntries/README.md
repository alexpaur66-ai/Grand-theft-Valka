# Two entrances above Na Konvářce

The oak-coloured door faces the mapped stair east of Na Konvářce. The green door faces Pod Děvínem near the turn. Each is a **closed exterior** with a walkable approach, sheltered landing and small light. The game gives these places original doors, colours, paving and lighting. The source data establish the building outlines and nearby ways. They tell us nothing about the position or appearance of a real door, or a resident's identity.

## Walk up from the street

| | Stair | Pod Děvínem |
| --- | --- | --- |
| Building way / approach way | 50215594 / 743436343 | 50215591 / 27113002 |
| Wall | 8.26 m facing north | 6.66 m facing northeast |
| Door centre in game metres (east, north) | −10.497, −1936.794 | −47.570, −1968.975 |
| Sill elevation | 53.325 m | 57.382 m |
| Nearest point on the drive line | 2,408.23 m along, 22.33 m away | 2,444.92 m along, 7.21 m away |
| Paving beyond the landing | 6.25 m, five slabs and seven shallow treads | 2.82 m, four slabs |
| Largest rise between blocks | 58 mm | 48 mm |
| Last block above the public pavement 30 cm farther on | 204 mm | 105 mm |
| Awning width × projection | 1.52 × 1.10 m | 1.20 × 1.10 m |

The mapped stair has a handrail tag. Its existing in-game surface is a sloping paved strip. The path meets that strip partway along the climb, an inferred connection. Each approach is a metre wide. A sloping stone apron fills the angle where the last level block meets the pavement. The 1.22 × 0.92 m landing holds a ribbed mat.

Both doors have an 850 × 2,010 mm panelled leaf, separate fanlight, letter plate, lever, kick plate and unmarked bell. Slender brackets carry a folded metal cap and warm diffuser. The two frames differ in finish and fanlight divisions. The green surround fits between two projecting sills. The oak surround takes the place of one generated window.

## Matched street views

[Before in daylight](street-before.jpg) · [After in daylight](street-after.jpg) · [Before at night](night-before.jpg) · [After at night](night-after.jpg)

![Two parked driver views, then the paths, door details and side views](street-after.jpg)

![The same approaches and doors at night](night-after.jpg)

The stair house is at left and the junction house at right. The first daylight row shows the GT seat at drive stations 2,367 and 2,436 m, looking 33° left. The hill and frontage hide the first door there. That frame is identical to the earlier view. At the turn the green door appears through the side glass. The walking views use eyes 1.65 m above the installed support height. The night rows repeat the pavement and close views.

These are static offline Vulkan renders using the game packs and shader sources. The original 832 × 468 frames are reduced in the sheets. Each pair uses the same camera, clock, exposure and scene resources apart from Houses, Konvarce, WalkSteps and Overhangs. They omit moving traffic and the HUD. They do not demonstrate Unity play mode.

## Why here

[Tasks 350–352](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7796263753) asked for two public-facing entrances. [The survey](entries.json) considers game styles villa, flats and period within 40 m of drive stations 2,068–2,560. It skips plots under 60 m², garage sites, the HillHomes group and the gated frontage. A candidate wall must be at least 3 m long and face a mapped public way within 20 m, with at most 53° deviation from the outward normal and a clear line on the plan.

Of 41 candidate walls, 23 on nine footprints lacked a generated door. That count includes way 166807515, an industrial building with a residential game style. We excluded it from the choice. Both selected ways are tagged `building=house` in the [building evidence](../../Survey/Evidence/building-evidence.csv). Each offers direct access to a paved public route. Plan visibility ignores height, vegetation and other street furniture.

[Build and test notes](INTEGRATION.md) · [World-space mesh](preview.obj) · [Public ways excerpt](sources/osm-ways.json)

Building and way data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), including extracts via Protomaps and the OSM API. Derived spatial records are under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The installed terrain uses ČÚZK DMR 5G under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
