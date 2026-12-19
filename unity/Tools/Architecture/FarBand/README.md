# Far band of the skyline

[FarBand.bytes](../../../Assets/PragueDrive/Resources/Architecture/FarBand.bytes) adds 625 mapped buildings that the camera can reach but the game did not draw. Every outline lies outside the playable rectangle (`surfaces.OUTER`, X −432 to 336 m, Z −2,160 to 192 m) and within 780 m of the route line, the camera's far plane in `PragueGame.cs`. The pack is scenery only. It adds no collisions, paths or drivable ground, and the district does not grow.

[Before and after, offline preview](../../../docs/unity/Far-band.jpg)

`PragueGame` loads it right after `Architecture/Distance`, at the world origin with identity rotation. X points east, Z north and Y up.

## What changed

Share of mapped building area that the game draws, by distance from the route. Outlines from the pinned 7 October 2026 map archive below.

| Distance | Outlines | Before | After |
| --- | ---: | ---: | ---: |
| 0–140 m | 598 | 100 % | 100 % |
| 140–300 m | 517 | 91 % | 92 % |
| 300–500 m | 690 | 96 % | 100 % |
| 500–780 m | 767 | 23 % | 100 % |

The 140–300 m gap stays. 58 missing outlines touch the playable rectangle and would need collision walls in `Ground.bytes`, which belongs to the street and ground bake. They are left out here.

How much a player sees depends on the view. In 128 offline renders from 3.2 m above the route (16 points, 8 headings), the pack changed at most 0.11 % of the pixels, with or without fog: nearer houses hide it. From 25 m above the route the change reached 2.3 % of the frame, mostly as a fuller horizon to the north and west. Unity has not rendered this pack yet.

## Heights and roofs

| Source | Outlines | Meaning |
| --- | ---: | --- |
| `budovy3d` | 556 | Roof faces from IPR Praha Budovy 3D, clipped to the map outline. Heights are above the model's base slab (median of its points). At least 60 % of the outline lies under counted roof pieces. |
| `map tile` | 11 | No matching model roof. Flat at the map tile height, which Protomaps may infer from storeys. |
| `estimate` | 58 | Neither. Flat at the median eave of the seven nearest measured outlines of similar size, as `distance.py` does. Not a measurement. |

Model matching uses `HillHeights/hill_heights.py` (`assigned`, `roof_pieces`, the written-out S-JTSK transformation). The median offset between 479 clean outline and model pairs is 0.07 m east, 0.05 m south. 518 of the 556 measured outlines use model buildings from August 2009 only. The other 38 include a later model month, up to March 2020. A building that changed after its model month keeps the older roof. A map outline with no model building gets one of the two flat heights above.

The baker places each building on the game's outer terrain as `Distance.bytes` draws it. That terrain beyond the playable rectangle is smoothed and clamped SRTM, not the real slope, so the buildings keep their measured height above the model base, not their altitude. Each roof piece becomes a prism from 0.65 m below the lowest terrain under the outline up to its roof plane. Parts of an outline wider than 1.5 m that no roof piece covers become a flat prism at the measured eave. If the highest terrain under an outline would reach the eave, the whole building rises until the eave clears it by 2.36 m. Walls on the outside use the outer ring's window atlas with the same storey height, palette and random choices as `distance.py`, seeded by the outline ID. Steps between roof pieces and the wall above the eave are plain. Window positions, colours and roof finishes are artistic. Pitched pieces (slope of 10° or more) use the roof tile texture.

## Rebuild

`far-band.json` holds the selected outlines and roof rings in game metres. `build.py` needs only the repository. `extract.py` also needs the map archive and the six model sheets. [sha256.txt](sha256.txt) pins every input.

```sh
python3 -I unity/Tools/Architecture/FarBand/build.py            # rewrite FarBand.bytes
python3 -I unity/Tools/Architecture/FarBand/build.py --check    # compare without writing
python3 -I -B -m unittest discover -s unity/Tools/Architecture/FarBand -p 'test_*.py'
python3 -I unity/Tools/Architecture/FarBand/extract.py prague.pmtiles <folder with BD3_Prah_*_shp.zip> [--check]
```

Use the Python packages listed in [SURROUNDINGS.md](../../Smichov/data/SURROUNDINGS.md) plus `pyproj`. Rerun `build.py` after `Distance.bytes` changes its outer terrain. The test fails if the pack no longer matches.

## Sources and licences

- Outlines: **© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via [Protomaps](https://protomaps.com/)**, replication timestamp 2026-10-07T04:00:00Z, zoom-15 tiles columns 17693–17696 and rows 11101–11106 of the archive named in [SURROUNDINGS.md](../../Smichov/data/SURROUNDINGS.md). `far-band.json` is a derived database under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
- Roofs: **Datový podklad © IPR Praha.** [Budovy 3D](https://opendata.geoportalpraha.cz/maps/7e6316e95cfe4f36ae06bbfb687bf34b), sheets Prah 7-1, 7-2, 7-3, 8-1, 8-2 and 8-3 (shapefile items `BD3_Prah_<sheet>_shp`, files dated 2023-04-06), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes made: roof faces clipped to the map outlines, heights taken above the model base, and set on the game's terrain.
- Download: `https://www.arcgis.com/sharing/rest/content/items/<item>/data`. Items 7-1 `bd7430489e404729b49b1f549fc3a323`, 7-2 `3e50ef0f460e4ee7a0e86b62af303875`, 7-3 `0ba3a3b307d146438c672f588ea36a25`, 8-1 `14d6e8bc7bde460bb7b96bf8c9b35e93`, 8-2 `a8978dd720fb4d6f91892083b5af9fcc`, 8-3 `7dd336c1bf51436ab7ec5b4ca5f53ef7`. Fetched 2026-12-16 (7-2, 7-3) and 2026-12-18 (the others).
