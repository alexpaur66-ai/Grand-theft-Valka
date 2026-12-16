# Roof and height coverage of the hillside targets

Task 31 from [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7759293277). A reproducible shortlist of the most visible hillside buildings that lack height or roof evidence, so a later survey or source review can start with them.

```
python3 -I unity/Tools/RoofCoverage/roof_coverage.py           # rewrite coverage.csv
python3 -I unity/Tools/RoofCoverage/roof_coverage.py --check   # fail if coverage.csv is stale
python3 -I -m unittest discover -s unity/Tools/RoofCoverage
```

Standard library only. No network, no new dataset, no photos and no addresses.

## Inputs, all already in the repository

| File | Used for |
| --- | --- |
| `unity/Tools/Survey/targets.csv` | The 104 hillside targets, zone, route station, side and gap |
| `unity/Tools/Survey/Evidence/building-evidence.csv` | OSM `building`, `building:levels`, `roof:shape`, way status |
| `unity/Tools/Survey/facades.json` | Cited roof shapes (all are also OSM `roof:shape` tags) |
| `unity/Tools/Smichov/data/buildings.json` | Footprint outlines in game metres |
| `unity/Tools/Smichov/data/route.csv` | The drive line |

## What counts as evidence

- **Height**: an OSM `building:levels` tag. These come from the cadastral import and have not been checked against the street front (see [Survey notes](../Survey/NOTES.md)), so they are weak evidence. No target carries an explicit OSM `height` tag.
- The **tile height** in `buildings.json` is not counted. In all 60 targets that have `building:levels`, the tile height equals exactly 3 m per level plus 2 m, which is the rule the tile generator [may use to infer heights](../Smichov/data/SURROUNDINGS.md). The tile adds nothing beyond the levels tag here.
- **Roof**: an OSM `roof:shape` tag, or a roof shape in `facades.json`.

## Visibility proxy

For each footprint, from the closest point of the drive line:

- `angle_deg`: horizontal angle the footprint fills. Near and wide buildings score high. This is the ranking key.
- `alongside_m`: metres of the drive line within 30 m of the footprint, sampled every metre. Tie-break.
- `frontage_m`: footprint extent along the local road direction. Listed for reference.

Occlusion by other buildings, walls, trees or terrain is not modelled. Building height cannot enter the proxy because it is the missing value.

## Result

102 live targets. 42 lack both height and roof evidence, 31 more lack only roof evidence, 29 have both, and no target has a roof shape without a levels tag. The two ways deleted in OSM (50215492, 50215485) are listed but never ranked. The top 20:

| Rank | Target | OSM way | Zone | Station m | Side | Gap m | Angle ° | Alongside m | building | Missing |
| ---: | --- | --- | --- | ---: | --- | ---: | ---: | ---: | --- | --- |
| 1 | `35184753018197` | [380929365](https://www.openstreetmap.org/way/380929365) | C | 2705.1 | left | 5.0 | 114.4 | 71 | yes | height + roof |
| 2 | `35184422304318` | [50215486](https://www.openstreetmap.org/way/50215486) | C | 2821.9 | right | 7.2 | 81.6 | 71 | house | roof |
| 3 | `35184422304253` | [50215421](https://www.openstreetmap.org/way/50215421) | B | 2557.6 | right | 8.8 | 79.0 | 79 | residential | roof |
| 4 | `35184422304438` | [50215606](https://www.openstreetmap.org/way/50215606) | A | 2224.2 | right | 7.2 | 73.7 | 118 | garage | height + roof |
| 5 | `35184538896363` | [166807531](https://www.openstreetmap.org/way/166807531) | C | 2915.5 | right | 3.2 | 70.2 | 65 | garage | height + roof |
| 6 | `35184422304303` | [50215471](https://www.openstreetmap.org/way/50215471) | C | 2768.2 | right | 3.9 | 67.9 | 70 | garage | height + roof |
| 7 | `35184422304320` | [50215488](https://www.openstreetmap.org/way/50215488) | C | 2862.6 | right | 8.3 | 64.2 | 68 | house | roof |
| 8 | `35185747734297` | [1375645465](https://www.openstreetmap.org/way/1375645465) | A | 2393.5 | left | 5.5 | 62.9 | 81 | garage | height + roof |
| 9 | `35184422304316` | [50215484](https://www.openstreetmap.org/way/50215484) | C | 2860.0 | left | 7.3 | 61.9 | 70 | house | roof |
| 10 | `35184422304289` | [50215457](https://www.openstreetmap.org/way/50215457) | C | 2783.5 | left | 3.3 | 60.1 | 66 | garage | height + roof |
| 11 | `35184422304440` | [50215608](https://www.openstreetmap.org/way/50215608) | C | 2909.1 | right | 10.1 | 59.5 | 63 | house | roof |
| 12 | `35184422304274` | [50215442](https://www.openstreetmap.org/way/50215442) | B | 2502.3 | right | 8.1 | 58.6 | 73 | house | roof |
| 13 | `35184422304285` | [50215453](https://www.openstreetmap.org/way/50215453) | C | 2783.8 | right | 9.7 | 58.1 | 84 | house | roof |
| 14 | `35184422304214` | [50215382](https://www.openstreetmap.org/way/50215382) | C | 2879.6 | right | 5.3 | 51.8 | 63 | house | roof |
| 15 | `35184422304298` | [50215466](https://www.openstreetmap.org/way/50215466) | C | 2699.7 | right | 3.8 | 50.8 | 69 | garage | height + roof |
| 16 | `35184422304290` | [50215458](https://www.openstreetmap.org/way/50215458) | C | 2735.4 | right | 8.7 | 50.1 | 74 | house | roof |
| 17 | `35184422304273` | [50215441](https://www.openstreetmap.org/way/50215441) | B | 2480.2 | left | 13.2 | 49.2 | 63 | residential | roof |
| 18 | `35184422304286` | [50215454](https://www.openstreetmap.org/way/50215454) | C | 2788.1 | right | 3.1 | 49.2 | 63 | garage | height + roof |
| 19 | `35184422304300` | [50215468](https://www.openstreetmap.org/way/50215468) | C | 2662.8 | right | 4.4 | 48.7 | 72 | yes | height + roof |
| 20 | `35184760471952` | [388383120](https://www.openstreetmap.org/way/388383120) | C | 3191.7 | right | 4.8 | 47.7 | 35 | garage | height + roof |

Eight of the twenty are mapped as `building=garage`. They are close to the road, so they fill a wide angle. If the survey should focus on houses, filter by the `building` column.

`coverage.csv` lists all 104 targets with the measures, tags and a plain reason for each missing item.

## Relation to other work

- Task 24 (first-party catalogue and terms for heights) can use the `target_id` and `way_id` columns as its list of buildings to look up. No numeric heights from any other model are used here.
- [#80](https://github.com/alexpaur66-ai/Grand-theft-Valka/pull/80) checks hillside shapes against a second model. It matches outlines and does not rank visibility, so the two do not overlap.

## Licence

Derived from OpenStreetMap data, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). `coverage.csv` is a derived database under the same licence. Tags are evidence of OSM mapping, not a verified match of a specific house.
