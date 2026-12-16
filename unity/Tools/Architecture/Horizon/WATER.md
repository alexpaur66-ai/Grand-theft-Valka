# Sampled Vltava shore profile

`river-profile.json` is a plan-only profile for Z +1100 to −3900 every 50 m. The reference X=900 is a wet/dry query in each row. Neither the sampled river polygons nor the shores are clipped at that reference X.

- `west_x` and `east_x` are the outer edges of retained channel ranges.
- `channel_x` lists all retained wet X intervals at the station.
- `intervening_land_x` lists dry breaks between intervals. A dry break may be an island or a peninsula at that Z.
- `excluded_marina_x` records water behind the breakwater that was explicitly omitted on five rows from Z−1150 through −1350. It is an arm of source polygon `941263` despite the local mapped marina POI `35185247164107`. At the open mouth a transect can meet continuous water, so no standalone basin interval is removed there. Other separate areas mapped as basins, canals, ponds, streams or pools were not selected.

Each X comes from intersecting the joined zoom-15 polygons with a horizontal line in the game's WGS 84 tangent frame. The underlying map resolution is approximately 0.19 m per vector tile unit, and banks can change over time. The 50 m spacing can miss short islands and narrow inlets between samples. These rows contain no water heights.

```sh
python3 unity/Tools/Architecture/Horizon/water_profile.py /path/to/prague.pmtiles --check
```

Remove `--check` to regenerate the JSON. The tool verifies the pinned Prague archive SHA-256 before reading any tiles and selects only river feature IDs `192210`, `192213`, `941260`, `941263` and `263270572`. It uses the repository's existing projection and pinned map dependencies.

Map geometry © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via [Protomaps](https://protomaps.com/), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The archived OSM snapshot is `2026-10-07T04:00:00Z`. See [the pinned archive and extractor notes](../../Smichov/data/SURROUNDINGS.md).
