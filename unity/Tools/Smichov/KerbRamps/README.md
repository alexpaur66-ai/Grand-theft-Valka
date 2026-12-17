# Lowered kerbs (tasks 200–202)

A study of where the playable streets really have a lowered or flush kerb, and one consistent transition for those places. Nothing here writes to `Resources` or changes the shared street bake. The bake hook is described under [Integration](#integration).

```sh
python3 unity/Tools/Smichov/KerbRamps/fetch_osm.py                 # refresh osm-kerbs.json from the OSM API
python3 unity/Tools/Smichov/KerbRamps/kerb_ramps.py                # evidence.csv and ramps.json
python3 unity/Tools/Smichov/KerbRamps/kerb_ramps.py --check        # both are current
python3 unity/Tools/Smichov/KerbRamps/kerb_ramps.py --bake /tmp/kr # scratch kerb and pavement triangles
python3 -m unittest unity/Tools/Smichov/KerbRamps/test_kerb_ramps.py
dotnet run -c Release --project unity/Tools/Smichov/KerbRamps/Ride # GT before/after, about 2 s
```

## Evidence

[`osm-kerbs.json`](osm-kerbs.json) holds every kerb and crossing node, the crossing footways that join them and the service roads on the Na Konvářce climb, from two OpenStreetMap API map calls (© OpenStreetMap contributors, ODbL 1.0). Each element keeps its version and timestamp. [`evidence.csv`](evidence.csv) lists every crossing footway that meets the game's road edge.

- **A**: every point where the mapped crossing meets the game kerb has a `barrier=kerb` node with `kerb=flush` or `kerb=lowered` within 2.5 m.
- **B**: only some of those points are tagged. Usually the other end falls inside the game's widened carriageway, where the tram track is merged into the road.
- **C**: no kerb tag. Nothing is built from a C row.

Heights follow the OSM wiki [Key:kerb](https://wiki.openstreetmap.org/wiki/Key:kerb) table: flush "~0 cm", lowered "≲3 cm". These are the tag's convention, not a measurement of these kerbs.

**Na Konvářce.** The climb has no kerb-tagged node in the extract. Its only crossing, the zebra at the Křížová corner (way 1418295991), has no kerb tags, and the five service roads that leave the street carry no `service=driveway` or kerb tag. They are listed in `ramps.json` under `konvarce_service_roads_not_built` and are not built. A street-level survey would be needed before any curb cut is drawn there.

## Chosen openings

`kerb_ramps.py` keeps tagged ends that sit on a real game kerb within 30 m of the gold line, have room for the ramp and a level landing behind it, and have no contact box in the opening. Of these it chooses the four crossings nearest the drive.

| OSM crossing way | route s | kerb node, tag | notes |
|---|---|---|---|
| 1128784136 (Nádražní) | 0.2 m | 10348380304, lowered | start of the drive |
| 1128784138 (Nádražní) | 0.0 m | 13089007926, lowered | other three ends inside the game road |
| 963787299 (Plzeňská zebra) | 98.0 m | 8914931307, flush | the route's own zebra; the south end, 1550989776 flush, lies inside the merged tram carriageway |
| 539012086 (side street) | 90.1 m | 5204179842, lowered | its west end, 13089007923 flush, has a street fixture contact box in the opening |

Skipped: the Radlická zebras (ways 539012089 and 963784894) have a fixture box in the opening or only 1.38 m of pavement, which would need a 1:3.4 ramp. Way 1424102770 and 1131684296 are further from the drive than the first four. All tagged ends also carry `tactile_paving=yes` (see below).

## Transition

Assumptions, labelled as estimates where they are not from the evidence:

- Opening width 3.60 m, the length of the game's own zebra bar (`markings.ZEBRA_LENGTH`).
- Lip at the centre: 0 cm (flush) or 3 cm (lowered), from the tag.
- The granite cap drops linearly over a 1.0 m taper on each side (estimate). Outside the taper the fascia and cap are the production 12 cm and 14.8 cm.
- The 19 cm granite cap keeps the lowered height across its width. Behind it the pavement starts at the cap's height and rises back to 14 cm at 1:12 (8.3 %), a common accessibility limit used here as an assumption, over 1.32 m (lowered) or 1.68 m (flush), so each ramp is 1.51 m or 1.87 m deep including the cap. At least 0.90 m of level pavement remains behind (estimate).
- Where the cap is above 14 cm (the outer part of the taper and beyond) the pavement stays at 14 cm, as in production, where the 14.8 cm cap stands 8 mm proud of the pavement.

## Checks

`test_kerb_ramps.py` (13 tests, about 4 s):

- outputs current; two to four openings, each from a `barrier=kerb` node whose `kerb` tag matches; nothing at Na Konvářce;
- grade ≤ 1:12, landing kept, fall along the kerb line under 5 % (largest chosen 0.86 %);
- **tape seams**: outside the taper the kerb equals production exactly, steps inside the taper under 2 mm per cm, fascia never above the cap;
- the pavement meets 14 cm at every footprint edge and rises monotonically;
- **GT and walking**: lip ≤ 3 cm, below the 5.8 cm rigid stop;
- **drainage**: the opening is not a low point along the kerb (±5.8 m);
- **tactile**: footprints stay more than 0.5 m from the tram platform strips in `tactile.py`;
- no baked wall from `Ground.bytes` in any opening; all openings are more than 1.4 km from the hill garage and its driveway (#204);
- scratch bake ends meet the production kerb heights on the terrain to 0.1 mm;
- **cap seam** (review follow-up): at all four openings the cap's back row and the first pavement row share x, z and height to 0.1 mm (measured 0.00–0.02 mm; 15.83 mm before the fix), only the production 8 mm cap upstand remains beside the opening, and the far row and both wings sit at 14 cm on the terrain. `--bake DIR` prints the same figures.

`Ride/` drives the production `DriveModel` through the StreetFeel harness (`Checks/StreetFeel/Cars.cs` and `Feel.cs`, read-only) over the same lane as `Kerbs.Cross`, with and without an opening centred on the path. The lane models the cap at the lowered height and the 1:12 rise behind it, as `pavement_height` does. 120 Hz input, 60 Hz measurement clock, peak body-corner vertical acceleration:

| up and down, 90°/45°/20°, 5/15/30 km/h | production 14 cm kerb | flush opening | lowered opening |
|---|---|---|---|
| worst corner vertical, m/s² | 220 | 14.2 | 39.8 |
| worst pitch rate, °/s | 21.8 | 15.8 | 15.1 |
| arch intrusion past 5.8 cm | 0 | 0 | 0 |

The 39.8 m/s² case is the lowered opening climbed at 20° and 30 km/h: at that angle the GT's 2.48 m wheelbase spans about 6.8 m of kerb, so the rear wheels meet the taper. The study does not change the driving model or general physics. As with StreetFeel, these numbers compare surfaces in a simplified model and are not passenger accelerations.

## Integration

Not done here, for the integrator:

1. In `street.kerbs()`, scale each edge's fascia and cap offsets by `kerb_heights(along, lip)` for edges within 2.8 m of a chosen ramp's `x, z` along its `tangent`.
2. In `street.build_ground()`, replace the flat `+ CURB` for sidewalk vertices with `pavement_height(ramp, x, z)` inside each footprint, and cut the 6 m cells at the footprint so the slope is not averaged away.
3. Rebake the ground, then refit the details (drains are seeded randomly and may land in an opening), tactile and lightmap as `../README.md` describes. Tactile warning paving at these openings (all tagged `tactile_paving=yes`) is not drawn by `tactile.py`, which covers only the tram platforms.

## Unknowns

- No lip height is measured; the tag convention stands in for it.
- Footway and kerb positions differ from the game road by up to 2.3 m (`node_to_game_edge_m`). The opening is placed where the mapped crossing line meets the game kerb.
- Street fixture contact boxes beside some openings come from the generated fixtures, not from a survey of the real posts.
