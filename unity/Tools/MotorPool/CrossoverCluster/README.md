# Analogue crossover cluster

The second playable car has a 0–120 km/h speedometer, a 0–7 ×1000 rpm tachometer, an amber gear window and four telltales. Each instrument sits in the existing raised binnacle. The original bezels, pivots and orange pointers carry over from the previous bake. [Matched daylight, rain and night views](Crossover-instruments.jpg)

## Calibration

| | Previous crossover | Fitted crossover |
| --- | ---: | ---: |
| Speed scale | 0–160 km/h | 0–120 km/h |
| Needle angle per km/h | 1.65° | 2.20° |
| Angle from zero at the 88.2 km/h model cap | 145.5° | 194.0° |
| Adjacent 5 km/h ticks at the driver eye | 41.3 arcmin | 55.0 arcmin |
| Needle angle at 30 / 50 / 88.2 km/h | 82.5° / 49.5° / −13.5° | 66.0° / 22.0° / −62.0° |

The crossover settled at 82.69 km/h under sustained full throttle on the level test surface. The model caps forward speed at 88.2 km/h and reverse speed at 25.2 km/h. The speedometer reads the magnitude in either direction and holds at the final tick for any input at or above 120 km/h. The gear window reads R or 1–4. The GT retains its own 0–160 km/h scale and oil gauge. [CabinReadings.cs](../../../Assets/PragueDrive/Cabin/CabinReadings.cs)

The speed face uses 5 km/h divisions, longer 10 km/h lines and a numeral every 20 km/h. The `km/h` and `×1000 RPM` legends sit below the hubs, in the part of the face the pointers bypass. Inward placement gives the three-digit labels clear space from the ticks. The tachometer still marks the red zone from 6,000 rpm.

## Lighting and fit

The dial graduations share one backlight renderer. The existing headlight switch raises it from 70% to full intensity. Dim telltale symbols sit on the faces, with separate lit geometry for the green indicators and headlight lamp, the red brake warning and the amber gear. The lit copies clear their dim marks or the gear socket by 0.8–1.3 mm.

The fixed eye measured 22 legend and telltale centres and 234 lit vertices at 61 steering angles. The fixed trim and windscreen leave them clear, and the wheel rim leaves all sampled positions visible. The rotational envelope of the needle, enlarged by 0.5 mm, clears the speed units by 2.31 mm, the tach units by 0.25 mm and every active telltale. The seated crossover uses its existing wheel without the exterior driver mesh. The GT live mirror still uses the separate GT cabin only. [Full measurements](results.json)

The previous and fitted packs share 42 byte-identical batches. The two altered cabin batches and ten new cluster parts add 156 triangles, bringing the crossover to 26,650 triangles in 54 batches. The dry and wet preview frames use the same production windscreen, rain shader, wiper linkage and driver eye. Native Unity play and temporal readability remain to be verified.

## Reproduce

From the repository root with NumPy, Shapely and Pillow:

```sh
python3 -B unity/Tools/MotorPool/CrossoverCluster/apply_cluster.py --check
python3 -B unity/Tools/MotorPool/CrossoverCluster/cluster.py --check
python3 -B -m unittest discover -s unity/Tools/MotorPool/CrossoverCluster
python3 -B unity/Tools/MotorPool/CrossoverCluster/preview.py --out /tmp/crossover-cluster.png
dotnet run --project unity/Checks/Cabin
dotnet run --project unity/Checks/Packs
```

The study independently bakes the cockpit from the archived pre-cluster sources and the current source tree. The fitted bake must equal the installed mesh pack byte for byte. The [source archive](cluster-sources.zip) contains all files changed by the original patch, before and after the change at `382314a` and `1484c56`, with their checksums and full revision IDs. These checks work from a shallow checkout or a source ZIP. Regenerating or applying the [historical patch](cluster.diff) uses the Git executable and the archived source files.
