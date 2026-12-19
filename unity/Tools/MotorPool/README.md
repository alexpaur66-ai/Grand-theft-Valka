# Moving cars in Smíchov

Five unbranded shapes share the [parked fleet](../Fleet/README.md) body and accessory generators. The blue saloon on Radlická and the silver estate on Dobříšská each have a driver and a front passenger. The sixth shape is an [original city saloon](CitySaloon/README.md) with a seated driver on the existing Ostrovského lane. The van carries the lettering of a fictional Smíchov bakery. The hatches share a body shape with different paint, occupants and registration marks. All cars have left-hand drive.

## Build and verify

The game loads the checked-in resources directly. To regenerate them, run the following from the repository root with Python 3, NumPy, Shapely and Pillow. The reference bake used NumPy 2.3.5, Shapely 2.2.0 and Pillow 13.0.0.

```sh
python3 unity/Tools/MotorPool/bake.py
python3 unity/Tools/MotorPool/check.py
dotnet run --project unity/Checks/Packs -c Release
```

- `bake.py` writes only `Assets/PragueDrive/Resources/Traffic/Motors.bytes` and `Details.png` in the Unity project. It reads the existing Fleet tools without rewriting any parking or ground data. The 1024 × 1024 colour atlas uses the bundled [Barlow Condensed](../../Notices/barlow-OFL.txt) for signs and plates. Use sRGB, clamp, mipmaps, trilinear filtering and 4× anisotropy as for the parked fleet.
- `check.py` rebuilds in memory and a temporary directory. It compares the decompressed PD01 data and decoded pixels, checks triangle winding, hatch finishes, hub pivots, lamp sides, contact material, component counts and a full tyre revolution over steering angles up to 24°. It also checks street-level sight lines through the city saloon’s glass to its driver. Run this without the bake step to catch outdated resources.
- The .NET pack check walks the actual installed packs and resolves texture references. Test the complete traffic simulation and Play mode separately when route, ground, shader or rig code changes.

## Present-day mix and colours

Prague's traffic is meant to read as today's. This audit (December 2026) compares the six baked bodies and their paint with new-car registrations. Shares are for new cars only, so older cars on real streets are under-represented, and none of these figures were measured in Prague itself.

**Measured, Czech Republic, new passenger cars 2025** (Svaz dovozců automobilů, 248,719 cars, as reported by [Kurzy.cz](https://zpravy.kurzy.cz/843131-prodeje-novych-osobnich-aut-v-r-2025-rostly-mezirocne-o-7-4--na-249-000-dovoz-ojetin-rostl-o-5-6/)): SUV 51.85 %, estate 17.19 %, hatchback/liftback 14.95 %, MPV 7.96 %, saloon 5.31 %. Battery-electric 5.55 %. The best sellers were the Škoda Octavia, Kamiq, Karoq, Kodiaq and Fabia.

**Measured, colour**: grey about one third of new cars and white 22 % (SDA, [Echo24 18 April 2025](https://www.echo24.cz/a/HXcZx/zpravy-domov-nejoblibenejsi-barva-automobilu-v-cesku-seda-nasleduje-bila-a-cerna)). In used-car listings (Carvago, [Kurzy.cz August 2026](https://zpravy.kurzy.cz/871084-jakou-barvu-ma-automobilova-evropa-cerna-bila-a-seda-vladnou-vsude-kazdy-trh-ale-vycniva-jinak/)) grey is 23.3 %, white 20.3 %, black 16.8 % and red 8.8 %. Blue is fourth in those listings and was third at 15 % of new cars about ten years before the 2025 article.

| Model | Body | Was | Now (design) |
| --- | --- | --- | --- |
| 0 | Hatchback | red | white `e4e6e3` |
| 0, second car | Hatchback | teal, pale roof | blue `2f4f78`, dark roof |
| 1 | Saloon | blue | silver `b4bdc7` |
| 2 | Estate | silver | black `22272c` |
| 3 | Crossover | dark green | grey `7b8289` |
| 4 | Delivery van | cream | white `dcdfdb` |
| 5 | City saloon | oat | dark red `7e2f2a` (existing `brick`) |

The colours are design choices: grey and white lead, with black, blue, silver and red as the rest. Green, cream and teal are rare on new cars today. Plates are untouched (post-2004 style, invented serials). Over the eleven lanes, grey or silver is 5 cars (all crossovers), black 2, white 2, blue 1 and red 1. Grey is therefore over-represented, because one body has one finish; a second colourway for the crossover would need `TrafficView.cs`.

**Body mix.** The lanes were 3 hatchbacks, 2 saloons, 2 crossovers, 2 vans, 1 estate and 1 city saloon, against 52 % SUV. They are now 5 crossovers, 2 estates, 2 hatchbacks, 1 van and 1 city saloon (design, shares of the 2025 figures above). Followers, which rotate through every body, now draw from a fixed ten-car table: crossover 4, estate 2, hatchback 2, saloon 1, van 1 (design, `StreetTraffic.FollowerModels`). The Ostrovského lane keeps the city saloon because `Checks/Traffic` pins that lane to it and to its wheelbase.

**Still not today's:** the city saloon (model 5) is an original period-style body with a rounded 1970s shape, so no paint makes it current. Dropping it also means changing `Checks/Traffic/Program.cs` (lines 46, 98 and 340). There is no electric-car body or green-stripe plate model yet.

## Rig and dimensions

The neutral origin is on the road midway between the axles. Units are metres, +X right, +Y up, +Z forward. A heading of 0° faces north and 90° east. Every traffic box has half-width 0.90 and half-length 2.15. The rounded body dimensions below include mirrors and bumpers on level ground. They exclude the soft contact patch. The final column includes all lamp geometry and the patch, even when indicators are off.

| Model | Body | Half-width | Half-length | Half-wheelbase | Tyre radius | Triangles |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 0 | Hatchback | 0.8640 | 1.8988 | 1.163000 | 0.291000 | 7,300 |
| 1 | Saloon | 0.8883 | 2.1045 | 1.242680 | 0.295160 | 7,654 |
| 2 | Estate | 0.8725 | 2.1129 | 1.220382 | 0.297168 | 7,958 |
| 3 | Crossover | 0.8821 | 1.9758 | 1.185840 | 0.323910 | 7,572 |
| 4 | Delivery van | 0.8900 | 2.0723 | 1.294060 | 0.299040 | 7,066 |
| 5 | City saloon | 0.8591 | 2.1310 | 1.210000 | 0.285000 | 8,884 |

Wheel centres use a half-track of 0.680. Each wheel starts at its own hub and rolls around local +X by travel divided by tyre radius in radians. Positive steering turns the front pair right. When changing the shell scales, update `Rig.Axles`, `Rig.Radii` and `Rig.Mirrors` in [TrafficView.cs](../../Assets/PragueDrive/Traffic/TrafficView.cs) from the printed bake measurements.

The PD01 library holds 69 batches and 50,352 triangles. Its templates remain inactive. Each live car uses 12 renderers, with at most 11 enabled at once. The `m0` through `m5` templates contain `Paint`, `Inserts`, `Glass`, four wheels, `front`, `stop`, `turnL` and `turnR`. The alternate `hatchTrim` swaps the first two shared meshes. The contact patch is the twelfth renderer.

## Runtime integration

Create the view once after loading the district ground, mesh library and [street simulation](../../Assets/PragueDrive/Traffic/StreetTraffic.cs). Keep the parent at identity. A simulation slot keeps its model for its lifetime. Recreate the view if the slot count or model mapping changes.

```csharp
trafficView = new TrafficView(art, transform, ground, traffic);
```

Call `trafficView.Sync(DriveTime)` once per displayed frame after stepping traffic and after any `MakeRoom` or reset operation. Pass the simulation clock in seconds so pause freezes the signals. A nonpositive half-width or half-length hides that slot. The view reads `Boxes`, `Model`, `Yaw`, `Steer`, `Travel`, `Braking` and `Signal`. It leaves collision, speed and lane decisions to the simulation. Call `trafficView?.Dispose()` before disposing the mesh library to release per-car meshes.

The rig estimates the grade at four wheel contacts. It centres the roll at mirror height and the pitch at bumper height (0.405 m for the city saloon and 0.51 m for the other cars). It then samples the four adjusted contacts again to fit the body plane. The remaining height difference at each wheel becomes its vertical suspension travel. A separate 7 × 9 vertex patch uses `Car/Contact` and samples the road 16 mm above the surface. Only that mesh is mutable per car. Wheel poses and patch heights update when a car moves or turns.

The front projectors stay lit. The brake strips and high centre lamp brighten together. Signal values −1 and +1 flash the left and right front, rear and mirror repeaters respectively. Each cycle takes 0.76 seconds with a 0.137 second phase offset between slots. The luminous surfaces use material property blocks and cast no light beams. Occupants are static seated figures intended to be viewed through glass.

## Visual checks

1. Watch a turning car at pavement height. Verify the front tyres face into the corner, the rear wheels stay parallel and all four tyres roll forward.
2. Stop the GT ahead of traffic. Check the near car slows, the high brake strip illuminates, and the lamp dims on departure. Pause during a flash and verify the same state on resume.
3. Follow the van uphill. Watch the tyre contacts and the patch on both sides. Check that the second hatch has a blue body and dark roof.
4. Recover the GT near another vehicle. Verify the cleared traffic slot leaves no visible wheels, signal or shadow. Restart and check for duplicate cars.

The lanes use the district [street data](../Smichov/data/ROADS.md) and [terrain](../Smichov/data/ELEVATION.md). Retain the attribution to **© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)** and the associated [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) data notices when distributing the district. Vehicles and occupants are original illustrations. Positions, grades and traffic behaviour are approximations.
