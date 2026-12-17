# Crossover wipers and wet screen

The crossover uses its own fitted linkages on the shared wiper crank. The exterior greenhouse remains attached to the body. In the driver’s seat a separate mesh covers only the forward glass. Its vertex alpha is zero, and it is enabled while the pane receives rain. The UVs carry pane coordinates in metres. Both vehicles use [PragueRainGlass.hlsl](../../../Assets/PragueDrive/Resources/Shaders/PragueRainGlass.hlsl), with different swept arcs.

The bowed crossover windscreen is a 6 × 9 grid with 80 triangles and an area of 1.02 m². It narrows from 0.672 m half-width at the cowl to 0.579 m at the header. The rake rises 0.797 m and has up to 47 mm of crown. The generator reads the current body geometry and checks that the fit still matches it.

[Compare the same windscreen and rain state](../../../../docs/unity/Crossover-windscreen-comparison.jpg) · [Watch the sweep](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Crossover-wipers-in-motion.mp4) · [At night](../../../../docs/unity/Crossover-wet-driver-night.jpg) · [Under a roof](../../../../docs/unity/Crossover-covered-bay.jpg)

These are offline Vulkan previews using the car mesh and the production shader. The silent clip covers 2.4 seconds at 20 fps with a fixed clock. They omit the HUD. The matching controls had no changed pixels outside the crossover pane in the two driver glances, and all five GT controls matched the earlier shader. A Windows drive is needed to check timing at the wheel.

## Result

| | Driver | Passenger |
| --- | ---: | ---: |
| Pivot (car frame, m) | (−0.050, 0.966, 1.003) | (0.575, 0.951, 0.992) |
| Sweep | 110° | 90° |
| Arm (pivot to hinge) | 0.33 m | 0.33 m |
| Blade | 0.52 m | 0.52 m |
| Share of pane swept | 32.5 % | 26.5 % |

Both arms park pointing to −X along the cowl and rise together on the GT's crank, in tandem like the GT. Together they sweep 58.9 % of the pane. The straight-ahead seat ray meets the glass at pane (x −0.371, s 0.177), inside the driver's arc.

The layout is a deterministic grid search, not a copy of any real car. Its constraints:
- blade tips and inner ends stay 3.5 cm inside the side and top edges of the glass;
- the driver's arc covers at least 90 % of a 0.5 × 0.24 m patch around the sightline;
- the two linkages stay at least 3 cm apart in the pane at every one of 101 sweep samples;
- the passenger arm adds the most area.

**Assumptions** (not measured from any vehicle):
- Sweeps are capped at 110°, the GT's 105° plus one search step.
- The pivots sit 4.5 cm up the glass on the lower band, as the GT's sockets do.
- The blade is a straight 0.52 m lip. On this crown its ends hover up to 10.7 mm off the glass at some angles; the GT check allows up to 28 mm. A bowed lip would close that gap.
- The baked arms and blades use shallow pressed-metal sections, rubber lips and visible spindle sockets. The two linkages and the seat screen add five batches.

### Seat view, all steering and look poses

Rays from the crossover eye (−0.371, 1.198, 0.247), looking 13° down with a 68° vertical field of view at 16:9. They sample 2 cm cells of the pane against the opaque body and cabin and the steering wheel turned through nine rim angles from −438° to +438°. The rim angle is 12 × the 36.5° full lock. Each pose also uses look yaw −39.8°, 0° and +39.8° (the `CabinLook` limit at 16:9) and look pitch −8° and +5°.

- The straight-ahead sightline is never hidden, at any rim angle.
- 57.0–77.8 % of the glass in view is swept, depending on the look direction. The steering wheel never changes a sample: the rim and spokes stay below the glass from this eye.
- **Parked blades are visible.** Only 21.9 % of the parked linkage vertices are hidden by the bonnet, cowl or dash. Unlike the GT, the crossover's cowl does not hide them. The characteristically shallow parked angle keeps the blades below the central sightline.
- Body pitch and roll turn the eye and the wipers together (`GtCabin.Aim`), so they do not change these numbers.

## Runtime

The active car supplies the rain intensity, blade speed and clock. Under the garage canopy the crossover samples its windshield centre in the tilted body frame. When switching vehicles with **F5**, the selected crank starts at its parked position with a fresh stroke clock. If the pane is exposed, the first new stroke begins immediately. Closing the seat view clears the pane’s property block while the exterior arms continue moving.

The fitted layout lives in `layout.json`. The generator writes a checked tooling copy and the Unity runtime copy of `CrossoverWipers.cs`. The player-car bake merges its output with the interior and exterior batches in `Crossover.bytes`.

## Regenerate and check

Run these from the repository root with the project’s normal PlayerCar Python environment.

```sh
python3 -B unity/Tools/PlayerCar/WetCabin/wetcabin.py
python3 -B unity/Tools/PlayerCar/build.py
python3 -B unity/Tools/PlayerCar/build.py --check
python3 -B -m unittest discover -s unity/Tools/PlayerCar/WetCabin -p 'test_*.py'
python3 -B -m unittest discover -s unity/Tools/RainGlass -p 'test_*.py'
dotnet run -c Release --project unity/Tools/PlayerCar/WetCabin/Check
```

The layout checks blade contact, opaque body clearance, pillar margins and seat visibility while turning or glancing sideways. The crank check covers dry parking, return strokes, 15–144 Hz sampling and a wet or dry vehicle swap. The wet pane shares the shader variants and uses the same two material vectors as the GT lens.
