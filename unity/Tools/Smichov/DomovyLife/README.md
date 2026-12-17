# Ženské domovy on foot

Astra tasks 251–253 on [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7). A survey of where the ground around the complex still has nothing to look at, and one small fitted layer at the worst spot. Coordinates are metres from the route origin (`data/projection.py`), +X east, +Z north. **Measured** means read from the committed game packs or projected from OSM. **Estimate** means chosen here.

```sh
python3 -m pip install numpy==2.3.5 shapely==2.2.0 scipy
python3 -I unity/Tools/Smichov/DomovyLife/domovy_life.py          # write the pack, rows and survey
python3 -I unity/Tools/Smichov/DomovyLife/domovy_life.py --check  # rebuild and compare all three
python3 -I -m unittest discover -s unity/Tools/Smichov/DomovyLife -v
```

The tool reads the committed `Resources/Smichov/*.bytes`, `data/buildings.json`, `data/foliage-collisions.json`, `Crowd/Promenades.csv`, `DomovyEdge/proposed-collisions.json` and `sources.json`. It writes only inside this folder. Nothing shared is rebaked.

## Sources

[`sources.json`](sources.json) is a reduced OpenStreetMap editing API snapshot (retrieved 17 December 2026), © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). [`snapshot.py`](snapshot.py) writes it from a scratch download. It keeps three nodes and only the tags read here; names of people and businesses, contacts and contributors are left out. No photographs or street imagery were used. Textures are the existing `Setts`; the containers use vertex colours.

## 251 · Survey: the biggest dead patch

Method (`survey()`): a 1 m grid over walkable baked ground (setts, pavement, grass, gravel) within 18 m of the complex outline (OSM way 30625501). A cell is dead when no upright game geometry (triangle centroids 0.15–4 m above the baked ground, from every `Resources/Smichov` pack except the `Ground` and `Street` surfaces, the bare Domovy render and the plain house walls) lies within 3 m. Windows, doors, metalwork, stairheads, stands, trees, fixtures and the terminal all count as something to look at.

Result, measured on main `bff5178` ([`survey.json`](survey.json)): 2,717 of 5,193 walkable cells are dead. The six largest connected patches:

| Rank | Area | Where |
| ---: | ---: | --- |
| 1 | 625 m² (481 grass, 144 pavement) | East and south-east of the east wing: the Stroupežnického verge from E1 down to the Za Ženskými domovy corner, X −56.5…−16.5, Z −425.5…−371.5 |
| 2 | 376 m² | North court lawn west of the central bar entrance |
| 3 | 344 m² | Ostrovského / Stroupežnického corner north of E1 |
| 4 | 323 m² | Radlická verge west of the west wing |
| 5 | 258 m² | Ostrovského pavement north of the west wing |
| 6 | 178 m² | South court lawn |

Two human viewpoints, chosen automatically from paved cells 12–30 m from the patch centre with a clear plan sight line (buildings only; trees and traffic ignored):

- **A** (−27.5, −417.5) on the pavement at the Za Ženskými domovy corner, looking north-north-west along the verge. Sees 82 % of the sampled patch.
- **B** (−18.5, −405.5) on the Stroupežnického west pavement, looking west across the verge to the east wing. Sees 80 %.

Both are where a player walks between the E2 metro mouth, the bus stops and the south court.

## 252 · Layer: the mapped recycling point

Inside patch 1 OSM maps one public, street-scale object that the game lacks: node 938281565, `amenity=recycling`, `recycling_type=container`, `location=overground`, `opening_hours=24/7`, accepting paper and cardboard, plastic, PET and packaging, glass, cans and beverage cartons. Its mapped point (−21.34, −410.55) falls on the baked grass verge, 4.3 m west of the baked Stroupežnického pavement.

`DomovyLife.bytes` draws:

- **Four box containers** in a row along the street at a 1.6 m pitch, centred on the mapped point, fronts facing east to the pavement: blue (paper), yellow (plastic), green (glass), grey (cans and cartons). Each is 1.45 × 1.15 × 1.30 m with a lid rising 0.14 m to the back, two dark apertures and two feet. **Estimates:** count, sizes, shape, colours and their assignment. The colours follow the common Prague sorting colours; this site's actual containers were not checked.
- **A flush sett pad**, 32.3 m², 5 mm above the ground, from 0.35 m behind the row to the pavement edge, so the group is reached on paving. **Estimate.**

Before/after on the survey grid: 59 m² of patch 1 is no longer dead. The rest of the verge stays plain grass; there is no other mapped public object there to justify more.

**Not modelled, with reasons.** OSM maps bus stop **Na Knížecí W** (node 25675275, `bench=yes`, `shelter=no`, `bin=no`) at (−23.75, −403.32). In the game that point is grass about 8 m west of the baked road edge, so a bench there would stand away from the kerb it serves. The stop needs the kerb line resolved first and is left to the street integrator. The two court sculptures (DomovyEdge README) still have no permitted image.

## Integration hook (PD01)

`DomovyLife.bytes` is a deterministic PD01 pack, 2 batches, **1,132 triangles**, 17 KB:

| Batch | Texture | Mode |
| --- | --- | --- |
| DomovyLife · recycling pad | Smichov/Setts | solid |
| DomovyLife · recycling containers | none, vertex colour | solid |

To integrate (not done here):

1. Copy `DomovyLife.bytes` and a new `.meta` to `Assets/PragueDrive/Resources/Smichov/`, then run `python3 unity/Tools/metadata.py`.
2. `Packs/MeshPack.cs`: add `"Smichov/DomovyLife"` after `"Smichov/DomovyEdge"` in the pack list.
3. `Runtime/PragueGame.cs`, load step 4: `art.Load("Smichov/DomovyLife", transform);` after `Smichov/DomovyEdge`.
4. Add the four rows in [`proposed-collisions.json`](proposed-collisions.json) (`recycling`, PG01 convention, `[x, z, half width, half length, yaw]`) to the obstacle input of `street.py` and rebake Ground.

**Cost (estimate):** two extra draw calls if not batched with the other Smichov packs, 1,132 triangles and 2,272 vertices; the pad shares the existing `Setts` texture, so no new texture memory. Not measured in Unity.

## 253 · Checks

`test_domovy_life.py` (10 tests):

- byte-identical rebuild and committed pack/rows current;
- decodes with the same winding test as `DomovyEdge`, textures exist;
- triangle budget;
- the mapped point lies in the largest dead patch; both viewpoints stand on paving, 12 m or more away, at least 60° apart, with a clear sight line to the group; the layer revives some of the patch;
- the OSM tags support each container type;
- obstacle rows contain every container vertex and stay separate;
- pad 3–7 mm above the ground; containers start at or below the paving;
- containers stand only on grass; the existing pavement east of them (about 1.4 m wide in the bake) and the road are untouched;
- every `Promenades.csv` walk clears the rows by 0.67 m; tree trunks and active Ground obstacles within 30 m clear them by 0.5 m; the E1/E2 stairhead and lift gate rows by 3 m;
- the pad meets the baked pavement.

Not run: Unity editor or player, any render, a WalkModel replay around the pad. Sight lines are plan-only and ignore trees, the terrain and parked vehicles.
