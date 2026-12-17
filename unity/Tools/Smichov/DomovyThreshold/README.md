# Ženské domovy · a door on Stroupežnického (tasks 308–310)

[Tasks 308–310](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7795505823) ask for the weakest public pedestrian approach to the long block beyond the new recycling pad and bus stop, a check of open map and official evidence for a real entrance, change in level or canopy, and one lighting-ready entrance cluster there. This folder is a standalone study. It writes only here; `Domovy.bytes`, `Ground.bytes` and every other shared file are unchanged.

```sh
python3 -m pip install numpy==2.3.5 shapely==2.2.0 Pillow==13.0.0 scipy pyproj   # as Tools/Smichov
python3 -I unity/Tools/Smichov/DomovyThreshold/threshold.py          # pack, cluster.json and read checks (about 40 s)
python3 -I unity/Tools/Smichov/DomovyThreshold/threshold.py --check  # fail if either is stale (about 5 s)
python3 -I unity/Tools/Smichov/DomovyThreshold/recipe.py             # measure the Domovy edit in scratch
python3 -I -m unittest discover -s unity/Tools/Smichov/DomovyThreshold -v   # 14 tests
python3 -I unity/Tools/Smichov/DomovyThreshold/views.py              # about 45 s, rewrites views/*.jpg
```

Coordinates are metres from the route origin (`data/projection.py`), +X east, +Z north. **Measured** means read from committed game data or projected from a source. **Estimate** means chosen here.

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

**Placement.** On wall 1 (the 21.72 m wall directly behind stop W and the recycling point), the cluster replaces one ground-row window. Candidate windows had to keep 3.0 m from the #252 waiting group and their walks (copied in [`stop-group.json`](stop-group.json) from #252 at `d2aee64`). Of the windows that qualify, the generator picks the one that most directly faces the stop: u = 5.612 m, the window centred at (−33.4, −401.0). The one at u = 3.306 m faces it better but is 1.27 m from the group's walk.

**What it draws** (`DomovyThreshold.bytes`, PD01, 5 batches, **236 triangles**, 3.3 KB). All sizes and colours are estimates. The colours are those of the complex's own main portal (`Domovy/portal.py`).

| Batch | Texture | Triangles | Contents |
| --- | --- | ---: | --- |
| stone | Smichov/FacadeLime | 60 | Two 0.24 m jambs and a head band up to the old window head (9.325 m), 0.155 m proud; a 0.20 m stone lintel at the door head; darker 0.35 m base course |
| glazing | Smichov/FacadeBays | 10 | Two door leaves and three transom lights, set back at 0.065 m, so 9 cm behind the stone face (the main portal's door glass uv) |
| metal | vertex colour | 152 | Anthracite frame, centre stile and transom mullions, steel kick plates, two pull bars, call panel inside the reveal, dark vestibule plane behind the glass |
| lamp | vertex colour | 10 | 0.72 × 0.05 m warm diffuser on the lintel soffit, the lighting hook |
| threshold | Smichov/Setts | 4 | 3.79 m² of setts laid 6 mm above the pavement, 0.3 m beyond the stone each side, 1.6 m deep |

Clear opening 1.80 m. The door head is 2.30 m above the threshold, and the glass continues up to the old window head. The level threshold is at pavement height (5.478 m at the door centre). **No rails:** the entrance is level, so the brief's "rails as applicable" does not apply. **No canopy:** no source shows one.

**Lighting-ready.** `cluster.json` `lamp_anchor` = (−33.256, 7.758, −400.943), the centre of the diffuser underside. At an assumed 800 lm Lambertian downlight (estimate, not a fitting), direct illuminance on the threshold is 36–48 lx at 0.3 m from the door, 28–37 lx at 1 m and 20–24 lx at 1.6 m.

## 310 · Checks (`cluster.json` `checks`, `access`, `read`, `lamp_lux`)

- **Walk clearance:** below 2.5 m nothing stands more than 0.159 m off the wall, inside Domovy's 0.16 m rule. No PG01 obstacle rows are added; the contacts are unchanged.
- **Retained fabric:**
  - 0.213 m from the stone to the next ground-row window and 1.23 m from the head band to the sill above.
  - Upper rows, panels, attic and other walls are untouched (see the recipe below).
- **Threshold:** 6.0 mm above the baked pavement everywhere, entirely on pavement. The jambs start below the lowest ground. The pavement along the 1.8 m sill line falls 21 mm, so a level sill sits up to 21 mm above the pavement at the low end.
- **Walkers and the stop group:**
  - The nearest `Promenades.csv` walk (row 209) passes 3.03 m from the solids.
  - The #252 group is 2.15 m from the solids. Their walk passes 1.67 m from the flush threshold.
- **Accessible route on existing pavement:** from the threshold, a 0.25 m grid over baked pavement and setts, minus obstacle boxes and buildings, keeping at least 0.9 m clear.

  | To | Shortest route | Widest clear width that still connects | Steepest grade over 2 m |
  | --- | ---: | ---: | ---: |
  | Stop W kerb strip | 52.8 m | 1.4 m | 4.3 % |
  | E2 mouth | 39.5 m | 1.0 m | 3.3 % |
  | E1 mouth | 54.5 m | 1.1 m | 3.3 % |
  | Main entrance, north court | 130.0 m | 1.0 m | 3.8 % |

  The stop is 9.9 m away in a straight line, but the walk is 52.8 m: the 9.65 m verge between the wall pavement and the kerb strip is grass, and OSM maps no path across it. A paved link would be a shared ground change and is not proposed here.
- **Day read:** offline renders at 640 × 360 from three walking eyes 14–15 m away. The opening subtends 6.7–7.3°. Weber contrast of the opening against the wall beside it at 0.5–2.0 m height:

  | Eye | Before | After |
  | --- | ---: | ---: |
  | Stop W kerb strip | +0.01 | −0.53 |
  | Stroupežnického, north | −0.02 | −0.36 |
  | By the recycling point | +0.01 | −0.53 |

- **Night read:** the diffuser is the nearest surface in 15, 5 and 8 pixels from those eyes, so it is not hidden by the lintel or the jambs.
- [`views/`](views): current main | with the cluster | a dusk placement tile (the image darkened, the lamp batch drawn at full brightness). They are flat-shaded numpy renders, not Unity captures, and the dusk tile is not a lighting preview.

## Integration (not done here)

1. **Open the wall in Domovy.** Apply [`recipe.diff`](recipe.diff) to `Domovy/domovy.py` (two anchored edits, generated by `recipe.py --write-diff`), then rebake with `python3 unity/Tools/Smichov/Domovy/domovy.py`. Without it, the Domovy plaster (0.101 m) hides the glass above 6.91 m.

   Measured in scratch by `recipe.py`:

   | Batch | Triangles | Change |
   | --- | --- | --- |
   | plaster east | 11,474 → 11,462 | Changes only in the hole and in the plaster's bottom return along wall 1 |
   | windows and doors | 2,262 → 2,260 | The replaced window is gone. `tints.assign` gives one neighbouring window (u ≈ 7.6 m) a different tint |
   | plaster west, thresholds, metalwork | unchanged | Byte-identical triangles |

   The edit still draws the replaced window's curtain tile, so every later curtain keeps its seeded choice.
2. **Add this pack.**
   - Copy `DomovyThreshold.bytes` to `Assets/PragueDrive/Resources/Smichov/` with a new `.meta`, then run `python3 unity/Tools/metadata.py`.
   - Add `"Smichov/DomovyThreshold"` after `"Smichov/Domovy"` in `Packs/MeshPack.cs`.
   - Load it after Domovy in `Runtime/PragueGame.cs`.
3. **Lamp.** Route the `DomovyThreshold · lamp` batch to the street-lamp emissive material, as the main entrance diffuser in Fixtures. Optionally add a point or spot light at `lamp_anchor`.
4. **No collision rows,** no Ground rebake and no walker data change are needed.

Base: main `435c489`. #252 does not need to land first; its group positions are copied with provenance.

## Not checked

- Whether a door really exists on this side, and where. The cluster is a plausible secondary entrance, not a match to the building.
- Nothing ran in Unity. The views use flat shading with no shadows, reflections or lightmaps. The FacadeBays door tile reflects a street scene that may read oddly in the dark vestibule.
- The interior floor level. The ground-row windows start 2.26 m above the pavement, which suggests a raised ground floor. A level entrance would then need an internal stair or lift; that is not modelled.
- No Czech accessibility rule was checked. The 0.9 m route width, the 25 mm sill-fall test limit and the 5 % grade limit are this study's own thresholds.
- The lamp output is an assumption, and the illuminance is direct light only.
