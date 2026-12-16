# Vltava east foreground

[`vltava.json`](vltava.json) contains four radar profiles for the view across the Vltava. In format 1, each `values` row corresponds to one `x_m` entry in metres east of Anděl. Within each row the 128 posts run south from Z +1180 to −3900 m. Post `i` lies at `z_start_m + i * z_step_m`.

For each unsigned byte `v`, game Y is `(v & 127) - 16` metres. The flag `(v & 128) != 0` means mapped building outlines cover at least 56 m² of the 140 × 40 m window centred on the post. This 1% threshold drops incidental slivers. The flag conveys presence only. It gives no building height, density or street-level identification.

| X (m) | Rounded Y (m) | Posts flagged |
| ---: | ---: | ---: |
| 1150 | 1–68 | 112 |
| 1390 | 1–74 | 121 |
| 1620 | 5–75 | 123 |
| 1850 | 9–75 | 118 |

The extractor inverts the project's local WGS 84 tangent frame, bilinearly interpolates the four enclosing HGT posts, subtracts the 195.6539727 m game datum and rounds to the nearest metre. All 512 samples fit without clipping or void replacement. The 40 m spacing oversamples the roughly 60 × 93 m native grid. Radar can include roofs and trees, and the riverbank can look smoothed. No roof height is added.

For the flag, the extractor intersects zoom 15 building polygons with each window, unions the clipped pieces and measures the area in local metres. It respects holes and counts buffered tile overlaps once. Building parts and height tags are ignored. The sampled windows lie in columns 17696–17697 and rows 11101–11107.

## Rebuild offline

Use the [surroundings dependencies and pinned map archive](../../Smichov/data/SURROUNDINGS.md) and [pinned HGT tile](../../Smichov/data/ELEVATION.md). Both inputs are SHA-256 checked. Run from the repository root and omit `--check` to rewrite the file.

```sh
python3 unity/Tools/Architecture/Horizon/vltava.py /path/to/prague.pmtiles /path/to/N50E014.hgt --check
```

- The geometry flags derive from © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via [Protomaps](https://protomaps.com/), replication timestamp 2026-10-07T04:00:00Z. The derived database is available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
- The radar surface uses NASA/NGA SRTM3 from February 2000, distributed by USGS in the public domain. The mirror's exact product revision is uncertain.
