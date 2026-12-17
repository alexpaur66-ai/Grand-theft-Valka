# The open bay on Pod Děvínem

On the way uphill from Anděl, look to the right at route station 2788 m. The small garage has two concrete piers and a raised shutter. Both the Vltava GT and the crossover fit, nose first or in reverse.

**Leave walking room.** Enter near the middle of the opening. Once the mirrors have passed the piers, move about 35 cm toward the passenger wall and stop with the car centre about 3.5 m inside. A centred car leaves too little space for the game’s exit check on either side. The opposite offset gives a passenger-side exit.

[Street approach](../../../../docs/unity/Pod-Devinem-garage.jpg) · [Inside](../../../../docs/unity/Pod-Devinem-garage-inside.jpg) · [Map search](../../../../docs/unity/Pod-Devinem-garage-map.jpg)

Offline renders use the district geometry and shader at a recorded keyboard parking pose. The map uses a separate HUD preview. Map data © OpenStreetMap contributors (ODbL 1.0). Adapted terrain © ČÚZK, 2026 (CC BY 4.0).

## Driving and walking

- Hold **Shift** and use short taps of **W** or **S** at walking pace. Use **Space** to stop before changing direction. Holding **S** at rest engages reverse.
- To back in, drive past the opening on the far half of the street. Stop with the rear axle roughly 5 m past the door centre. Turn toward the opening as you reverse, then straighten. Hold **B** to look back.
- To drive in nose first, start across the street with the car centre roughly 80 cm before the door centreline. Turn hard toward the bay, stop short of the pier, then reverse on opposite lock to straighten. Approach slowly and keep both mirrors clear. A single sweeping turn is too tight.
- Press **F** at rest to get out. Step toward the front of the parked car to give the door more room before pressing **E**. To leave the garage on foot, walk along the open side, move to the centre just inside the gate and step onto the road. Return beside a door and press **F** to get back in.
- To leave by car, aim for the centre of the opening. The opposite wall is only 6.3 m away. Use another change of direction if necessary. The chase camera sits close above the rear of a backed-in car. **C** cycles to the bonnet and seat views. **F5** changes cars while stopped.

## What the bake changes

[OpenStreetMap way 50215454](https://www.openstreetmap.org/way/50215454) records a garage footprint. The local target is `35184422304286`, selected from [33 mapped garages](approach.csv) for its direct approach. The road-facing door uses the existing procedural layout. The interior, open shutter, materials and fittings are fictional. The real building’s appearance and availability are unverified. Map data © OpenStreetMap contributors, ODbL 1.0. See [issue #7, tasks 182–184](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7791859183).

| Feature | Game geometry |
| --- | --- |
| Door centre | X −151.3875, Z −1786.5205, road Y 70.181 m |
| Local directions | Positive u runs downhill along the facade. Positive d points out onto the street at yaw −9.44°. Facing in gives yaw 170.56°. |
| Door | 2.884 m visible width, 2.824 m between padded contacts, 2.559 m to lintel at centre |
| Garage | 3.50 m street face, up to 6.20 m deep, about 3.32 m clear inside |
| Roof | Y 72.810 m ceiling, 72.698 m lowest guide and handle, 73.010 m eaves |

[garage.py](garage.py) derives the opening, pier contacts and camera ceiling from the same footprint and door layout. [site.json](site.json) records the result for the drive check. The production bake recomputes the geometry from source.

The bake writes `CoveredLighting.csv` for this enclosed bay. The wall and lintel projections, sloped floor, ceiling and rear corners limit direct sunlight and sky light in the street shader. Open arcades keep their existing light. The runtime clears the global values when the player leaves the area or the scene is destroyed. The coverage is analytic and uses no shadow texture. Compare the garage entrance and the street behind the player in all three light presets. The early offline comparisons preserved the exterior pixels in the test views. Hardware cost and shadow transitions still need a player check.

[buildings.py](../buildings.py) retains the original door’s seeded paint choice and calls [bay.py](bay.py) for this one frontage. The lining reaches the inner edges of the existing 90 mm half-width contacts. Each jamb is projected onto the reversed, inset room wall. This prevents the last plaster band from folding across the opening. The coping shade ends at the lintel.

[street.py](../street.py) replaces the solid front contact with two piers and adds the ceiling to `Overhangs.csv`. It cuts the raised granite at the piers and clips only the pavement and verge triangles under this building. The new 21.37 m² asphalt surface follows the hill, falling 16 cm over 2.4 m across the bay. The floor finish sits about 6 mm above that surface and the steel threshold about 8 mm. Tyres and footsteps use asphalt. The existing carriageway, rails and road paint stay unchanged.

## Rebuild and verify

From the project root, with the Smíchov Python dependencies and .NET 8 available, rebuild the shared resources after combining all frontage changes.

```sh
python3 -B unity/Tools/Smichov/HillGarage/garage.py
python3 -B unity/Tools/Smichov/buildings.py --mesh-only
python3 -B unity/Tools/Smichov/street.py
python3 -B unity/Tools/Smichov/HillGarage/approach.py
python3 -B unity/Tools/Smichov/HillGarage/test_hillgarage.py
python3 -B unity/Tools/Smichov/check_garages.py
python3 -B unity/Tools/Smichov/check_route_heights.py
python3 -B unity/Tools/Smichov/grading.py --check
dotnet run -c Release --project unity/Tools/Smichov/HillGarage/Drive
```

Append `-- --quick` to the last command for 64 dry visits at 60 Hz. The full check runs 384 visits across both cars, two approaches, both departure directions, nose-first and reverse parking, both exit sides, keyboard and analogue steering, dry and wet surfaces, and 30, 60 and 144 Hz.

The controller follows a rear-axle path with ordinary pedals, steering and manoeuvre mode. Keyboard runs use discrete keys held for at least 100 ms between decisions, with immediate handbrake stops. Each visit walks out and back twice, changes cars while parked between walks, switches back and drives another 17 m along the street. The checker uses production driving, walking and sight-line code against the baked resources. It separately tests the GT mirror envelope with pitch and roll. Its camera calculation covers the settled chase pose.

| Full offline replay | GT | Crossover |
| --- | --- | --- |
| Visits passed | 192 | 192 |
| Smallest chassis clearance | 10.3 cm | 9.9 cm |
| Conservative overhead clearance | 76 cm | 57 cm |
| Minimum safe door angle at exit | 14° | 18° |
| Minimum safe angle after stepping forward | 36° | 60° |

The largest walking height change in one frame was 4 mm. The backed-in chase lens stayed 22 cm below the ceiling. These are scripted model checks without moving actors. Unity player input, traffic interactions and moving camera framing still need a live playtest.

The opposite kerb has a separate diagnostic. With **Shift + W** held straight toward it, the GT hits the opposite building after 1.20 s. All tyres remain on asphalt for 30 s. The small speed pulses come from pressing against the wall. With the same ground and the obstacle boxes disabled for this control only, the front tyres cross the kerb after 1.51 s.
