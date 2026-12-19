# Parking lots near K Závěrce (studio packet W11)

A polygon bay placer for five OpenStreetMap parking areas that [Fleet](../README.md) does not cover. `parking.py` only places street cars along a kerb. This folder lays cars out inside a mapped polygon and checks them with the same rules `parking.py` and `check.py` use. **Nothing is baked yet.** `Parked.bytes`, `fleet-collisions.json`, `Ground.bytes` and `Street.bytes` are untouched. [HOOKS.md](HOOKS.md) says how and when to bake.

Not compiled in Unity, not run on the PC. Everything below was run with Python 3.13, NumPy and Shapely 2.x in the cloud.

## What was placed

| OSM way | Street | Mapped as | Layout (source) | Bays | Ground slope in game |
| --- | --- | --- | --- | ---: | --- |
| [691407480](https://www.openstreetmap.org/way/691407480) | K Závěrce | `parking=surface` | parallel; the denser of the two is taken (design: no orientation tag) | 4 | 10.7 % |
| [931718299](https://www.openstreetmap.org/way/931718299) | K Závěrce | `street_side`, `access=customers`, `capacity=6` | nose-in (estimated: 6 bays on a 15 m edge) | **0** | **18.2 %** |
| [1361268404](https://www.openstreetmap.org/way/1361268404) | Pod Děvínem | `street_side`, `orientation=perpendicular` | nose-in (measured tag) | 7 | 1.9 % |
| [1477394989](https://www.openstreetmap.org/way/1477394989) | Křížová | `amenity=parking` only | parallel (design: strip is 2.3 m wide) | 13 | 4.6 % |
| [237686866](https://www.openstreetmap.org/way/237686866) | Křížová | `street_side`, `access=private` | nose-in (estimated: 5 m width matches the 4.8 m perpendicular strip, not the 2.3 m parallel one) | 18 | 1.9 % |

42 bays: 18 hatchbacks, 8 saloons, 6 estates, 6 crossovers, 4 vans. **Body style is design**; the real cars are not known. The tags, node ids and version of every way are in [lots.json](lots.json). Cars are static, like all Fleet cars.

If the layout guess for 237686866 is wrong: parallel gives 14 instead of 18. For 691407480 nose-in gives 0 and parallel 4. Change `plan.layout` in `lots.json` and run `lots.py --write`.

## Why two lots are small or empty

The limit is the game's terrain, not the polygon. Fleet cars must stand on at most 9.7 % grade and 5.8 % camber (`Bay.suspend`). The ground under 931718299 rises 18 % and under the east half of 691407480 about 11 %, because the game ground is the smoothed height field and has no levelled pad there. A real lot would be level. Getting cars into them needs a benched pad in the terrain, like the Pod Děvínem garage floor. That touches `geometry.py` grading and every tile around it, so it is not in this packet. **Open for Saša or the officer: bench those two lots, or leave them empty?** The ground slope is a plane fit over the mapped polygon in the game triangulation (measured in the model, not on the street).

## Rules used

Same numbers as the street cars, each with its source in `lots.py`:

- The car outline plus 4 cm lies on asphalt (`parking.fit`). The lot polygon is paved by `lot_pad.extend`, less existing buildings.
- 0.94 m between any two cars end to end and to every street car (`parking.fit`); 0.70 m side by side in a nose-in row (`court_bays`). Parallel strips take one row only.
- At least 1.43 m from the GT route and 2.35 m from tram lines (`check.py` floors are 1.30 and 2.35). 1.30 m from any other drivable centreline, so an aisle stays.
- Clear of everything in `parking.exclusion`: buildings (1.2 m), mapped footways and sidewalks, crossings, stops, entrance paths, tree, fixture and far-building collision boxes, side-street mouths, and the seven player spawn zones.
- Grade, camber and tyre travel pass `Bay.suspend()` on the same triangulation `street.py` uses.

Facing is data driven: nose-in bays face away from the nearest carriageway, parallel bays face the lane's travel direction (right-hand traffic, digitised direction on one-way streets). The placer scans in four orders and two nose directions and keeps the most bays. Later passes turn the yaw by up to 8° so a curved strip is followed.

## Commands

```sh
python3 -B unity/Tools/Fleet/Lots/lots.py            # print bays per lot, about 70 s
python3 -B unity/Tools/Fleet/Lots/lots.py --write    # refresh bays.json
python3 -B unity/Tools/Fleet/Lots/lots.py --check    # bays.json matches a fresh placement
python3 -B -m unittest discover -s unity/Tools/Fleet/Lots   # rule tests, about 6 s
LOTS_REPLAY=1 python3 -B -m unittest discover -s unity/Tools/Fleet/Lots   # also reruns the placer
python3 -I unity/Tools/Fleet/Lots/fetch.py           # re-download the OSM ways (network), keeps the plan notes
```

`bays.json` was made on current `main` (72 street cars). After #397 merges the Křížová "design" cars take one bay from 1477394989, so `--check` then reports it out of date until `--write` is run again. That is expected: bays also depend on the tree, fixture and house collisions that #384 and #407 change, so the bake step reruns the placer last.

## Follow-ups

- #397 places four "design" cars on the east Křížová kerb at x 137–147, z −1731…−1703. OSM maps real parking on that strip, so the design cars are probably redundant. With the strip paved, the kerb moves out and one of them fails its edge rule and drops on its own (found in the dry run). Dropping all four design rows from `survey_rows.py` would give 1477394989 its full strip.
- Parked.bytes grows by about 4 MB (8.4 MB to 12.5 MB) with 41 more cars in the dry run. Check the memory on the PC build.

Data (c) OpenStreetMap contributors, ODbL 1.0. See [SOURCE.md](SOURCE.md).
