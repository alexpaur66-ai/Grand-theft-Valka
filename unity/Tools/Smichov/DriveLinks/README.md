# Drive links: Franty Kocourka to Pod Kesnerkou

Tasks 296–298. A standalone study. Nothing shared is changed; the shipped `Ground.bytes`, `roads.json` and the hill are read only.

## Finding

The district keeps roads within 150 m of the route. Between Křížová and the Pod Děvínem leg of the route that cut leaves a hole about 190 m wide. Two one-way streets end at its edge in the game:

- **Franty Kocourka** ends at (−9.56, −1357.52), 2.5 m past its mapped crossing. A player who follows it from Pod Kesnerkou (route station 2972) in its legal direction reaches a grass edge.
- **Pod Kesnerkou** starts again at (−16.97, −1257.39) and runs one way to Ke Koulce, which runs one way to the eastbound Radlická carriageway and back to the route junction near station 1271.

In OpenStreetMap (read 2026-12-17 from api.openstreetmap.org, [osm-snapshot.json](osm-snapshot.json)) Franty Kocourka (way 4672714 v12) continues to node 26781914, where it meets Pod Kesnerkou (way 4672705 v28). Pod Kesnerkou then runs east to the game's stub. Both ways are `highway=residential`, `oneway=yes`, `motor_vehicle=destination`, `maxspeed=30`, `surface=asphalt`. Neither carries `layer`, `bridge`, `tunnel`, `access` or a `barrier` node. The node order gives one legal direction: north-west on Franty Kocourka, then east on Pod Kesnerkou. Ke Koulce (ways 24041224, 30624702, 531935380) is also one way in the same sense. No turn-restriction relation was found on nodes 26231129 or 1576952141; other junctions were not checked for restrictions.

That makes a legal one-way return from the hill to Radlická without turning round on the route. It is the 310.8 m link that this folder designs. `motor_vehicle=destination` means access for traffic with business on these streets only; the game takes the same liberty elsewhere ([roads](../data/ROADS.md)).

[dead-ends.csv](dead-ends.csv) lists all 137 drivable ends in `roads.json` that join no other drivable line: 69 at the 150 m cut and 68 inside it (56 of them service roads). `inside_corridor` ends were not checked one by one; some are real dead ends and some may be extract gaps.

## Design

- Centreline: the OSM nodes, joined to the two game stub ends, with 6 m arcs at corners sharper than 20°. At node 26781914 the corner limits the arc to 3.2 m, so a 6 m paved disc stands where three mapped arms meet (the west arm of Pod Kesnerkou stays unpaved here).
- Width: 4.9 m (half width 2.45). `surfaces.width()` would give 5.8 m, which reaches 0.33 m into two distant-house wall boxes from `distance-collisions.json`. At 4.9 m the closest obstacle is 0.118 m from the carriageway edge. No building outline is crossed. The real carriageway width is not measured.
- Heights: the shape of the ČÚZK DMR 5G ground along the centreline ([profile.csv](profile.csv), TIN of 6,592 points from sheets Praha 7-2 and 7-3, transformed with `HillHeights.to_czech`), smoothed over 30 m and tilted to meet the shipped pavement at both ends. The game is 200.85 m below lidar at the Franty Kocourka end and 195.65 m below at the Pod Kesnerkou end, so the link falls 20.67 m where the lidar falls 25.87 m. Steepest 1 m step 9.0 %, mean 6.65 %.
- The shipped ground in the hole is the radar-based hill. The lidar-shaped road lies up to **10.26 m below it**. Draped over the shipped hill instead, the road would reach 29 % near the Pod Kesnerkou end, where the existing stub sits in a cut. `link.json` reports both.

## Checks

```sh
python3 unity/Tools/Smichov/DriveLinks/link.py --check
python3 -m unittest discover -s unity/Tools/Smichov/DriveLinks
python3 unity/Tools/Smichov/DriveLinks/link.py --scratch /tmp/LinkGround.bytes
dotnet run -c Release --project unity/Tools/Smichov/DriveLinks/Replay -- /tmp/LinkGround.bytes
dotnet run -c Release --project unity/Tools/Smichov/DriveLinks/Replay -- unity/Assets/PragueDrive/Resources/Smichov/Ground.bytes --expect-gap
```

`--scratch` writes a PG01 ground: the shipped file with 646 asphalt triangles put first (`DistrictGround.Sample` takes the first containing triangle) and no obstacle removed. The replay compiles the shipped `Simulation/*.cs` and `DistrictGround.cs` and drives the GT and the crossover from Franty Kocourka at (38.39, −1582.05) through the link, Pod Kesnerkou and Ke Koulce, turning right onto Radlická to (88.12, −1025.27). It uses the SideStreets pure-pursuit driver with the manoeuvre pedal at 30, 60 and 144 Hz, plus wet at 60 Hz. Every frame needs the body centre and all four wheels on asphalt or cobble, no impact, no stall, axle grade under 18 %, bank under 13 % and a body step under min(45 mm, 2.7/Hz m).

Results on main `408ad39`: all eight runs pass, 920 m at up to 15.6 km/h, peak grade 16.2 % (already reached on shipped Franty Kocourka before the gap), bank 7.5 %, largest frame step 27.8 mm (crossover, 30 Hz). On the shipped ground all eight runs stop at about (−11, −1357), the end of the stub.

`fetch_osm.py` refreshes the snapshot from the API. `link.py --lidar PRAH72.zip PRAH73.zip` rebuilds `profile.csv` (needs `laspy`, `lazrs`, `pyproj`, `scipy`); the zips are the ČÚZK originals listed in the HillHeights README.

## Sources

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/): `osm-snapshot.json`, `link.json`, `link-path.csv`, `dead-ends.csv` and the replay waypoints. Terrain: ČÚZK DMR 5G, sheets PRAH72 and PRAH73 (Atom feed, updated 2026-01-19). Measured: OSM centreline and tags, lidar ground. Approximate: carriageway width, the junction disc, the 30 m smoothing. Not checked: kerbs, footways, gates, driveways, parked cars, signs on the ground.

See [HOOKS.md](HOOKS.md) for integration.
