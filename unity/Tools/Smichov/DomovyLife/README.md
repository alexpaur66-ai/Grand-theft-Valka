# Ženské domovy on foot

Astra tasks 251–253 on [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7). A survey of the public ground around the complex and the fitted recycling point now on the west side of Stroupežnického. Coordinates are metres from the route origin (`data/projection.py`), +X east, +Z north. **Measured** means read from the committed game packs or projected from OSM. **Estimate** means chosen here.

```sh
python3 -m pip install numpy==2.3.5 shapely==2.2.0 scipy
python3 -I unity/Tools/Smichov/DomovyLife/domovy_life.py          # refresh the contact rows
python3 unity/Tools/Smichov/street.py                          # bake the setts and append the rows
python3 -I unity/Tools/Smichov/DomovyLife/domovy_life.py          # fit the container feet to the new ground
python3 -I unity/Tools/Smichov/DomovyLife/domovy_life.py --check
python3 -I -m unittest discover -s unity/Tools/Smichov/DomovyLife -v
python3 unity/Tools/Smichov/check_route_heights.py
dotnet run -c Release --project unity/Checks/Walking -- --recycling
```

The first container bake produces the collision rows from the layout. The second fits the feet to the final sett triangles. `--survey` prints current area figures and excludes the recycling pack from the baseline sample. The committed `survey.json` and the pack in this tool directory record the original study.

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

The installed district draws:

- **Four box containers** in a row along the street at a 1.6 m pitch, centred on the mapped point, fronts facing east to the pavement: blue (paper), yellow (plastic), green (glass), grey (cans and cartons). Each is 1.45 × 1.15 × 1.30 m with a lid rising 0.14 m to the back, two dark apertures and two feet. **Estimates:** count, sizes, shape, colours and their assignment. The colours follow the common Prague sorting colours; this site's actual containers were not checked.
- **A flush sett pad**, about 31.7 m², from 0.35 m behind the row to the slanted pavement edge. The street bake transfers that patch from verge to setts at the existing ground level. The shared mesh gives pedestrians and tyres the same surface. **Estimate.**

Before/after on the survey grid: 59 m² of patch 1 is no longer dead. The rest of the verge stays plain grass; there is no other mapped public object there to justify more.

**Not modelled, with reasons.** OSM maps bus stop **Na Knížecí W** (node 25675275, `bench=yes`, `shelter=no`, `bin=no`) at (−23.75, −403.32). In the game that point is grass about 8 m west of the baked road edge, so a bench there would stand away from the kerb it serves. The stop needs the kerb line resolved first and is left to the street integrator. The two court sculptures (DomovyEdge README) still have no permitted image.

## Installed assets

[Compare the street before and after](../../../../docs/unity/Domovy-recycling.jpg). Both frames use the same offline camera and game materials. The pad preserves the grade of the former grass and has matching ground contacts. Its edge leaves a measured 1.38 m of pavement in the game. A shrub overhangs one corner by about 0.08 m², clear of the containers and the through path.

`Smichov/DomovyLife.bytes` is one deterministic PD01 batch of 160 triangles for the four vertex-coloured containers. The game loads it after `Smichov/DomovyEdge`. `Street.bytes` draws the pad with the existing `Smichov/Setts` texture. `Ground.bytes` uses the same sett triangles and appends four vertical contacts from [`proposed-collisions.json`](proposed-collisions.json) after the existing obstacles. The clearance check confirms that each new row occurs once and removes only those exact rows from the surrounding obstacle query.

## 253 · Checks

`test_domovy_life.py` (10 tests):

- byte-identical rebuild and committed pack/rows current;
- decodes with the same winding test as `DomovyEdge`, textures exist;
- triangle budget;
- the mapped point lies in the largest dead patch; both viewpoints stand on paving, 12 m or more away, at least 60° apart, with a clear sight line to the group; the layer revives some of the patch;
- the OSM tags support each container type;
- obstacle rows contain every container vertex and stay separate;
- the pad's render and contact triangles match, and each container has feet seated in the setts;
- the existing pavement east of the group keeps its roughly 1.4 m width and the roadway stays clear;
- every `Promenades.csv` walk clears the rows by 0.67 m; tree trunks and active Ground obstacles within 30 m clear them by 0.5 m; the E1/E2 stairhead and lift gate rows by 3 m;
- the pad meets the baked pavement.

The walking replay loops around the group, checks the sett surface and the contact at the container fronts, and gets back into the parked vehicle. Both playable vehicles exercise the wheel surface and stop against the same boxes. The original survey sight lines consider the building plan. The offline paired view uses the district geometry, terrain and street furniture.
