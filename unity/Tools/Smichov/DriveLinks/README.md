# Franty Kocourka to Pod Kesnerkou

[Four approaches to the bend](../../../../docs/unity/Kesnerka-bend.jpg) · [How the 15 houses meet the ground](../../Architecture/distance-return.md)

The 310.8 m residential link joins Franty Kocourka at (−9.56, −1357.52) to Pod Kesnerkou at (−16.97, −1257.39). Drive north-west, take the right-hand bend and continue east. Ke Koulce leads on to the eastbound carriageway of Radlická. The west arm beyond the apron stays outside the playable street network.

## Source and access

[OpenStreetMap snapshot](osm-snapshot.json), retrieved 2026-12-17 from api.openstreetmap.org. Way 4672714 v12 meets 4672705 v28 at node 26781914. Both carry `highway=residential`, `oneway=yes`, `motor_vehicle=destination`, `maxspeed=30` and `surface=asphalt`. The direction follows the mapped node order. Real-world motor access is for destination traffic. The game allows free exploration here, as elsewhere in [the district](../data/ROADS.md).

The original 150 m route cut split this pair of streets. [The gap survey](link.json) and [dead ends](dead-ends.csv) describe that original extract. The latter lists 137 unconnected drivable ends, 69 on the boundary and 68 inside. It does not establish that all are missing roads. The historical ground is reconstructed from the original district polygons and spline for these measurements. The installed street has no such gap.

## Construction

- [Alignment](link-path.csv) follows the mapped points with 6 m fillets where space allows. At the junction a 3.2 m centreline turn opens into a 6 m radius asphalt apron. The 4.9 m carriageway blends into 5.8 m stubs. A 30 cm taper on one side leaves space for granite beside a close outbuilding. The two closest [existing wall rectangles](../../Architecture/distance-return.md) clear the finished asphalt by 0.421 and 0.468 m.
- The [survey profile](profile.csv) uses a triangulation of 6,592 ČÚZK DMR 5G points, smoothed over 30 m and tilted to join the original stub grades. The game falls 20.67 m over the link, while the source lidar falls 25.87 m. The target lies up to 10.26 m below the previous radar terrain. A local slope and curvature fit carries that change into the surrounding hill. The installed centre samples agree with the target to about 8 mm RMS.
- Asphalt, sidewalk and grass partition the same adaptive mesh. Its finest cells span 1.5 m. The raised 1.38 m sidewalk narrows beside two existing foundations. On the right in driving order there is a continuous 301 m footway around the bend. Two [low stone walls](Verge/README.md) have 24 solid contacts and matching camera limits. 43 pliable saplings with 40–50 mm stems and 72 shrubs form soft planting off the pavement. Their complete branch and leaf footprints stay over 3.5 m from paving.
- Kerbs, widths, footways, banks, walls, planting and smoothing are design estimates. No field survey of gates, driveways, parking or signs was used.

## Verification

Run from the repository root using the [district build dependencies](../README.md). See [the bake order](HOOKS.md) if changing geometry.

```sh
python3 -B unity/Tools/Smichov/DriveLinks/link.py --check --before /tmp/FrantyBefore.bytes
python3 -B -m unittest discover -s unity/Tools/Smichov/DriveLinks
dotnet run -c Release --project unity/Tools/Smichov/DriveLinks/Replay -- /tmp/FrantyBefore.bytes --expect-gap
dotnet run -c Release --project unity/Tools/Smichov/DriveLinks/Replay
```

The control recreates all 151 pre-link surface groups while retaining every current obstacle. The 12 slow control drives must encounter the old end cap near (−11, −1357). The historical `--scratch` option only reproduces the original overlapping proof ribbon for comparison. It cannot be used as production terrain.

The production replay compiles the game simulation, input and walking code. It drives 919–921 m from (38.39, −1582.05) to (88.12, −1025.27) in the GT and crossover, using manoeuvre, analogue and 100 ms keyboard controls on dry and wet pavement at 30, 60 and 144 Hz. All 36 drives keep four wheels and the body centre on pavement without impact, stall or recovery. Across the full run the maximum measured axle grade was 16.2%, bank 7.5% and frame rise 25.3 mm. Across the new link the fastest replay reached 28.2 km/h. The conservative 2.04 m wide body including mirrors kept at least 1.47 m to obstacle boxes. Six walking replays cover the right-hand sidewalk in both directions at the three rates.

The [city saloon](../../PlayerSaloon/Dynamics/README.md) adds 18 drives under the same limits. The check winds on right lock earlier at the hairpin to allow for its 24° inside steering limit. All 54 drives pass. On the saloon runs the peak measured bank was 8.4%, the largest frame rise 24.2 mm and the minimum projected clearance 1.474 m for a 2.04 m wide, 4.30 m long test box. The historical end-cap control still uses the two original bodies.

## Attribution

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), including the snapshot, link, survey and replay waypoints. Terrain © ČÚZK DMR 5G, sheets PRAH72 and PRAH73, Atom feed updated 2026-01-19. The checked-in profile allows a completely offline rebuild. Refreshing it from the two original archives with `link.py --lidar PRAH72.zip PRAH73.zip` also requires laspy, lazrs, pyproj and scipy.
