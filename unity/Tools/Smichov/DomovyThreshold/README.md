# Ženské domovy · a door on Stroupežnického (tasks 308–310)

Walk south on Stroupežnického beside Ženské domovy. Before the recycling point and the E2 metro stairs, look for the double door and the strip of warm light under its lintel. The closed side door is an original interpretation of a plausible entrance at the documented Stroupežnického address. The mapped main entrance is still in the north court off Ostrovského.

[Compare the previous façade with the side entrance](Vulkan-comparison.jpg). The paired offline Vulkan views use the game's assets, shader, ground and resident poses. The driving-height view and the view from stop W show where the façade sits behind the verge. The control pair at the north entrance is pixel-identical in daylight and at night. The renderer freezes the action at eight seconds. Native Unity controls and moving traffic were outside this visual check.

```sh
python3 unity/Tools/Smichov/Domovy/domovy.py            # bake the playable Domovy pack
python3 unity/Tools/Smichov/Domovy/domovy.py --check    # rebuild and compare byte for byte
python3 unity/Tools/Smichov/Domovy/tints.py --check
python3 unity/Tools/Smichov/DomovyThreshold/threshold.py        # update the measured fit and routes
python3 unity/Tools/Smichov/DomovyThreshold/threshold.py --check
python3 -m unittest discover -s unity/Tools/Smichov/DomovyThreshold -v
dotnet run -c Release --project unity/Checks/Atmosphere
dotnet run -c Release --project unity/Checks/PedestrianAccess
```

Install the [Smíchov tool dependencies](../README.md) plus SciPy for the pavement route check. [`cluster.json`](cluster.json) records the results. Refresh it after adding nearby crowd routes so its clearances reflect the current bake. The original flat-shaded study views are retained in [`views/`](views). To repeat that geometry check against the playable bake, run `views.py --out /tmp/domovy-geometry`.

Coordinates are metres from the route origin (`data/projection.py`), +X east, +Z north. **Measured** means read from committed game data or projected from a source. **Estimate** means chosen here.

## Historical comparison

The reviewed #263 proposal is preserved in [`DomovyThreshold.bytes`](DomovyThreshold.bytes) and [`recipe.diff`](recipe.diff). [`recipe.py`](recipe.py) verifies those files and compares the archived geometry with the corresponding pieces of the installed mesh. Run `python3 unity/Tools/Smichov/DomovyThreshold/recipe.py` to see the triangle counts for both versions. In a checkout at `ccaf15d`, the same command reproduces the original scratch comparison using the original wall and placement table.

The playable generator is [`Domovy/domovy.py`](../Domovy/domovy.py) and its output is `Resources/Smichov/Domovy.bytes`. The archival mesh and patch live alongside the original flat-shaded study views.

## Sources (read 17 December 2026)

| Source | What it gives | Rights |
| --- | --- | --- |
| OpenStreetMap editing API, [map call](https://api.openstreetmap.org/api/0.6/map.json?bbox=14.402162,50.067779,14.404261,50.069038), reduced to [`sources.json`](sources.json) by [`snapshot.py`](snapshot.py) | Outline way 30625501 (v11) and its single `entrance=main` node 3808331000; four RÚIAN address points of the complex, one per street; bus stop W, recycling point, E1/E2 | © OpenStreetMap contributors, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Tenant names, contacts, house numbers and level tags left out |
| ČÚZK RÚIAN public register, [address place 22076999](https://vdp.cuzk.gov.cz/vdp/ruian/adresnimista/22076999) | Confirms an address place of this building on Stroupežnického, with its defining point in S-JTSK | Official register, facts only; nothing copied but the code and street |
| [Wikidata Q10282901](https://www.wikidata.org/wiki/Q10282901) | 1930s, functionalism, a Czech monument catalogue number | CC0 |
| [Czech Wikipedia, Ženské domovy](https://cs.wikipedia.org/wiki/%C5%BDensk%C3%A9_domovy) (revision 26193856) | Since the 2000s a mixed-use building with housing, offices, shops, a restaurant and a hotel; the façade was renewed in that reconstruction; the 2004 listing proposal was not granted | CC BY-SA 4.0, paraphrased facts only |
| Panoramax [search](https://api.panoramax.xyz/api/search?bbox=14.4025,50.0675,14.4045,50.0695&limit=200), the project's StreetLab route response | **No street image within 60 m of this wall** | — |
| Wikimedia Commons category API | HTTP 429 from this environment, nothing viewed | — |
| [Památkový katalog](https://pamatkovykatalog.cz/) | The page needs JavaScript; not read | — |

No photograph was used. The geometry is original and uses the existing `FacadeLime`, `FacadeBays` and `Setts` textures plus vertex colours.

## 308 · Where the approach is weakest

`survey()` walks the game outline (31 walls) and groups consecutive walls that face the same way and have baked pavement within 1 m along at least 60 % of their length. A frontage has a door if it holds the mapped entrance or a door the shell already draws. Result ([`cluster.json`](cluster.json) `survey`):

| Frontage | Walls | Length | Door |
| --- | --- | ---: | --- |
| **East wing on Stroupežnického** | 1–5 | **64.6 m** | **none** |
| West wing on Radlická | 17 | 63.6 m | generator door |
| Central bar, north court | 8–12 | 55.4 m | mapped main entrance |
| Central bar, south court | 20–24 | 48.2 m | none (private south court, lift gate) |

The Stroupežnického side is the longest public frontage with no door. It is also the side the player meets on foot from E1, E2, stop W and the recycling point. From in front of it, the pavement-only walk to the mapped main entrance in the north court is **130 m** round the block (measured, below).

**Evidence for a real entrance here.**
- **Measured:** RÚIAN has an address place for this building on Stroupežnického (OSM node 296780035, `ref:ruian:addr=22076999`; the register page names the street). Every other street of the block also has one.
- **Measured:** its defining point lies inside the outline, 8.65 m from the nearest wall, so it does not locate a door.
- **Not found:** OSM maps no entrance node on this side; only 3808331000 in the north court. No permitted street image shows this wall.
- **Not found:** no change in level or canopy is mapped. The baked pavement along wall 1 falls 0.12 m over 21.7 m (0.6 %).
- **Reported, not located:** Wikipedia describes mixed use (offices, shops, restaurant, hotel), which is consistent with more than one street entrance.

So the door's existence on this side is **plausible but unverified**, and its position is an **estimate**. The cluster is drawn as a generic secondary entrance with no name, number or tenant sign.

## 309 · The cluster

**Placement.** On wall 1 (the 21.72 m wall directly behind stop W and the recycling point), the cluster replaces one ground-row window. Candidate window axes had to keep 3.0 m from the #252 waiting group and their walks (copied in [`stop-group.json`](stop-group.json) from #252 at `d2aee64`). Of the windows that qualify, the generator picks the one that most directly faces the stop: u = 5.612 m, the window centred at (−33.4, −401.0). The one at u = 3.306 m faces it better but is 1.27 m from the group's walk.

**Doorway.** Two dark metal leaves, kick plates, pulls, a call button and a three-light transom fit into the old sash opening. Stone jambs and the head band align with the block's existing storey lines. The nominal opening is 1.80 m wide with the door head 2.30 m above the paving. Both are estimates. The old window head is 9.325 m in the game. The sill is 5.478 m and the 3.79 m² sett mat follows the paving at a 6 mm visual lift. The surround projects at most 159 mm. The design has no canopy, rails or tenant sign.

The four solid pieces share the east plaster, glazing, threshold and metalwork batches in `Smichov/Domovy`. The fifth piece is one two-triangle lens registered in the existing `LampField`; it uses the warm tint from the north portal. The lens shares the fixture material and the game retains eight light slots. The pack changes from 367,792 to 369,855 bytes, from 32,183 to 32,397 triangles, and from five to six renderers. The removed sash consumes its original curtain choice. One neighbouring pane's evening tint moves by a few sRGB steps when its tint is recalculated.

## 310 · Exterior approach

The solid doorway is 3.03 m from the nearest live `Promenades.csv` span. The saved #252 group and walks are 2.15 m from the solids and 1.67 m from the flush mat. The jambs start below the pavement. The sill line falls 21.2 mm across its width, with a modelled sill rise of at most 3.1 mm above the low point. `PedestrianAccess` walks from both sides along the installed pavement to 70 cm outside the wall plane using the game's walking controller. The closed façade uses the existing building contact.

The analysis traces paved routes on the current PG01 mesh around static obstacles. Widths are estimates from a 0.25 m grid. The metro routes reach pavement outside the mouths. They do not describe access below street level.

| To | Paved route | Estimated clear width | Grade over 2 m | Largest 0.25 m rise |
| --- | ---: | ---: | ---: | ---: |
| Stop W kerb strip | 52.8 m | 1.4 m | 4.3 % | 19.2 mm |
| E2 mouth | 39.5 m | 1.0 m | 3.3 % | 9.3 mm |
| E1 mouth | 54.5 m | 1.1 m | 3.3 % | 12.4 mm |
| Main entrance, north court | 130.0 m | 1.0 m | 3.8 % | 10.4 mm |

The walk from stop W goes around the grass verge. The nearest [baked lowered kerb](../KerbRamps/README.md) is 383.6 m away in plan, near the Anděl crossing. The doorway therefore uses the existing Stroupežnického pavement connection. `Ground.bytes`, `Street.bytes`, the collision rows and the marked routes are identical to the pre-door bake.

The terrain and opening checks describe the game model. The real door and its position remain unverified. Interior floor height, step-free access through the building and compliance with Czech accessibility standards were outside the study. No street imagery was imported.
