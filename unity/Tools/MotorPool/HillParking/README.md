# Parked cars on the Na Konvářce climb (tasks 272–274)

The climb (route metres 2068–2427, OSM ways 4672709 and 1475113265) currently has **no parked car**. The Fleet planner has one bank there (station 2168) and it places nothing: on this 6.2 m street every Fleet body fails its 1.43 m line rule. This tool searches both frontages every 0.5 m with all five Fleet bodies and proposes four hatchbacks.

```sh
python3 unity/Tools/MotorPool/HillParking/hill_parking.py          # rewrite outputs (about 12 s)
python3 unity/Tools/MotorPool/HillParking/hill_parking.py --check  # fail if outputs are stale
python3 -m pytest unity/Tools/MotorPool/HillParking -q
```

Needs Python 3, NumPy and Shapely, like the Fleet tools. It imports `Fleet/parking.py` read-only and writes only into this folder.

## Result

| Station | Side | Body | x | z | Yaw | Grade | Camber | GT room | Bumper clearance | Traffic-door gap to line |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2211.2 | left | hatch | 4.391 | −1863.765 | −65.4° | 9.2 % | −0.3 % | 0.404 m | 0.159 m | 0.463 m |
| 2225.7 | left | hatch | −8.807 | −1857.849 | −66.4° | 9.4 % | −0.1 % | 0.462 m | 0.159 m | 0.521 m |
| 2346.2 | left | hatch | −64.585 | −1894.971 | 149.5° | 9.6 % | 0.0 % | 0.404 m | 0.159 m | 0.463 m |
| 2363.7 | left | hatch | −55.570 | −1909.840 | 146.7° | 9.6 % | 0.1 % | 0.404 m | 0.159 m | 0.463 m |

"Left" is left of the uphill (outbound) direction. All four face uphill, with the one-way traffic. Of 7,070 poses tried ([candidates.csv](candidates.csv)), 207 pass every check, all of them the hatchback: bend 4,455, GT line 1,954, access 167, junction 125, kerb 112, grade or wheel travel 38, OSM footway 12. Full numbers are in [picks.csv](picks.csv) and [report.json](report.json).

- **Wheels.** `Fleet.Bay.suspend` fits each wheel's two tread edges to the paved triangles the GT drives on, about 1.2 mm loaded. Largest hub adjustment 1.3 mm (limit 35). Grade stays under the Fleet limit of 9.7 %, which is why the hatches cluster where the climb eases slightly.
- **Bumpers.** Road height under each bumper corner, against the fitted body plane, leaves at least 159 mm below a 0.16 m lower-bumper line.
- **Doors.** The kerb-side front door opened 0.85 m clears every obstacle by at least 0.49 m. The traffic-side door stays on asphalt but comes within 0.46 m of the GT line, so a GT on the line would hit it if it were open. Parked Fleet doors stay shut.
- **Driving line.** The GT (half-width 0.909 m, from PlayerCar) swept along the free-drive line, centred and 0.3 m to each side, never touches a pick. The climb is driven both ways on the same line, and the footprint is symmetric. Closest sweep 0.10 m with the GT 0.3 m off-centre towards the car.
- **Protected.** The 68 existing Fleet poses (0.94 m gap), the Fleet exclusions (footways, driveways, building and fixture buffers, furniture), OSM crossing, bus stop U562Z1, a service mouth, two step/footway ends, the three #209 porch doors, the #218 house-row and stone-wall sight lines and the Pod Děvínem garage. Positions and sources are in [inputs.json](inputs.json).
- **Grouping.** At most four, same-side picks at least 10 m apart and opposite-side picks at least 15 m apart, so the GT never threads between two parked cars. The search picked the left side only. Variety must come from the hatch finishes, because no other body fits.

## Evidence and what it does not show

- OpenStreetMap (read 2026-12-17 via api.openstreetmap.org) records **no** `parking:*` tags on either Na Konvářce way and no parking area along the climb. Way 4672709 v18 is `oneway=yes`, `maxspeed=30`, asphalt. The map neither supports nor rules out street parking.
- Panoramax images along the route (the StreetLab response, CC BY-SA 4.0) cover the climb only to route metre 2097. Image `379e846f-3186-4a55-b334-479c5d4320e8` (2026-02-27, facing 185°) shows a parking sign with cars behind it near the foot of the climb. I could not tie that to a frontage, so it is not used. No image was copied into the repository.
- So these four places are **design choices that fit the game geometry**, not observed parking spots. Kerb heights, real driveways and any no-parking signs on the climb are unverified.
- The line margin (1.30 m from car body to line, about 0.40 m for a centred GT) is the value the Fleet planner already uses on Pod Děvínem. Na Konvářce currently uses 1.43 m. Choosing 1.30 here is the decision the integrator has to accept or reject.

## Integration

See [HOOKS.md](HOOKS.md). The hook appends the four poses after the existing 68 Fleet rows. The Fleet pack, collisions and traffic checks are not rebaked here.

Map data © OpenStreetMap contributors, ODbL 1.0. Ground and pavement come from the existing district data (see `Smichov/data/ELEVATION.md`).
