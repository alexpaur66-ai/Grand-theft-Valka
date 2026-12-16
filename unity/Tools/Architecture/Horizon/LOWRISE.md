# Building outlines across the Vltava

[lowrise.json](lowrise.json) adds 1,713 whole exterior rings to the four [Vltava profile](VLTAVA.md) sections. In format 1, `sections[i]` corresponds to `x_m[i]`. Each section runs from Z −3650 to +850 m and includes centroids within 70 m east or west of its X. X increases east and Z north from Anděl. Rings may extend outside their section.

| X (m) | Outlines | Unknown height |
| ---: | ---: | ---: |
| 1150 | 358 | 32 |
| 1390 | 442 | 62 |
| 1620 | 487 | 77 |
| 1850 | 426 | 64 |

Rows sort by centroid X, then Z and source ID. Decode one row into game metres with

```python
x, z, ident, width, depth, yaw, height, box_x, box_z, offsets = row
outline = [(x + dx / 10, z + dz / 10) for dx, dz in zip(offsets[::2], offsets[1::2])]
```

- `x,z` is the footprint centroid. Each ring runs counterclockwise in X,Z with implicit closure. The export omits interior rings. Decimetre quantization keeps the file small.
- `ident` is the Protomaps feature ID string. One multipart building produces two records with the same ID.
- The minimum-area rectangle centres on `box_x,box_z`. The longer side is `depth`, pointing at `yaw` degrees clockwise from +Z modulo 180°. The shorter side is `width`.
- `height` gives metres above local ground or JSON `null` if unknown. Protomaps can infer values from storey counts. Radar profiles may already include roofs and trees. Neither source establishes precise foundation levels.

## Rebuild offline

Use the [pinned map archive and Python environment](../../Smichov/data/SURROUNDINGS.md). From the repository root, omit `--check` to rewrite the file.

```sh
python3 unity/Tools/Architecture/Horizon/lowrise.py /path/to/prague.pmtiles --check
```

The script verifies the archive SHA-256 and joins buffered copies by ID on the native grid of zoom 15 tiles, columns 17696–17697 and rows 11101–11107. It selects buildings only, omitting building parts, known heights above 50 m, net footprints below 50 m² and rectangles narrower than 2 m.

© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via [Protomaps](https://protomaps.com/), replication timestamp 2026-10-07T04:00:00Z. This derived database is available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
