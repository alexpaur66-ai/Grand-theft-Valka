# Ženské domovy · Radlická elevation study (tasks 68–70)

[Tasks 68–70](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7776713890) ask for open street-level references to the real Radlická (west) face of Ženské domovy, its front garden boundary and north entrance. They also ask for a repeatable comparison with the present shell, and for a note of which view proves each difference. This folder holds that evidence. It changes no pack, scene, shared bake or runtime file.

```sh
python3 -m pip install numpy==2.3.5 shapely==2.2.0 Pillow==13.0.0   # as Domovy
python3 unity/Tools/Smichov/DomovyStudy/study.py           # write views.csv and evidence.csv (about 5 s)
python3 unity/Tools/Smichov/DomovyStudy/study.py --check   # fail if either is stale
python3 -m unittest discover -s unity/Tools/Smichov/DomovyStudy -v
```

## Files

| File | Contents |
| --- | --- |
| [`references.json`](references.json) | Each reference: link, author, licence, date and the camera position and heading recorded on its page. It also holds the 12 original findings and a separate entry for the court observation in F7. These are written by hand from the photographs. |
| [`study.py`](study.py) | Reads the present shell from the Domovy generator, `Houses.bytes` and `Ground.bytes`, then writes the two tables |
| [`views.csv`](views.csv) | For each reference and wall: the share of the wall seen in plan view (`seen`), the share inside the recorded heading ±30° (`framed`), the distance, and how far a misplaced camera was moved |
| [`evidence.csv`](evidence.csv) | For each finding: our value, the observed value, the status, the cited references and the `proving_refs` that pass a plan check or supply non-photo evidence |
| [`test_study.py`](test_study.py) | Current outputs, traceable links and licences, no committed images, a status for every finding and at least one proving view for each wall finding |

No image is stored here. The photographs were viewed at 1280 px or the Panoramax SD size to make the comparison and then discarded. Each finding describes the building only. Observations of people, vehicles, advertising and the court sculptures are not recorded.

## References (68)

| Id | What | Author · licence · date | Camera |
| --- | --- | --- | --- |
| R1 | [Smíchov, Radlická 5, Ženské domovy](https://commons.wikimedia.org/wiki/File:Sm%C3%ADchov,_Radlick%C3%A1_5,_%C5%BDensk%C3%A9_domovy.jpg) | ŠJů · CC BY-SA 4.0 · 2014-03-31 | Across the Radlická and Ostrovského junction, heading 115°. Sees the whole Radlická face and the north end |
| R2 | [Smíchov, Radlická, od Ostrovského k Radlicím](https://commons.wikimedia.org/wiki/File:Sm%C3%ADchov,_Radlick%C3%A1,_od_Ostrovsk%C3%A9ho_k_Radlic%C3%ADm.jpg) | ŠJů · CC BY-SA 4.0 · 2014-03-31 | On Radlická looking south, heading 175°. Sees the face at a grazing angle, with the lawn and pavement edge |
| R3 | [Smíchov, Ostrovského 3, Ženské domovy (01)](https://commons.wikimedia.org/wiki/File:Sm%C3%ADchov,_Ostrovsk%C3%A9ho_3,_%C5%BDensk%C3%A9_domovy_(01).jpg) | ŠJů · CC BY-SA 4.0 · 2014-03-31 | Ostrovského, heading 225°. Sees the main entrance, the west wing's court side and its north end |
| R4 | [Smíchov, Ostrovského 3, Ženské domovy](https://commons.wikimedia.org/wiki/File:Sm%C3%ADchov,_Ostrovsk%C3%A9ho_3,_%C5%BDensk%C3%A9_domovy.jpg) | ŠJů · CC BY-SA 4.0 · 2014-03-31 | Ostrovského, heading 110°. Sees the main entrance |
| P1 | [Panoramax 9dd06b99-71b0-4f37-83d9-bb8272609d3c](https://api.panoramax.xyz/#focus=pic&pic=9dd06b99-71b0-4f37-83d9-bb8272609d3c) | Ondřej Lopatka · CC BY-SA 4.0 · 2026-07-16 | North court, azimuth 250°. Sees the west wing's court side only. This is the only Panoramax picture within 200 m (search of 2026-12-16) |
| O1 | [OSM way 318903077](https://www.openstreetmap.org/way/318903077) v4 | OpenStreetMap contributors · ODbL 1.0 · 2026-07-22 | `landuse=grass` between the façade and the Radlická pavement. No barrier is mapped |
| M1 | IPR Praha Budovy 3D | data base © IPR Praha, CC BY · model 2009-08 | Highest roof point 23.49 m above the median lidar ground (ČÚZK DMR 5G), from the project's open-data analysis of 2026-12-16. This value is outside the repository |

Seen but not used: [Ženské domovy v Praze](https://commons.wikimedia.org/wiki/File:%C5%BDensk%C3%A9_domovy_v_Praze.jpg) (Manka, 2006), [Zenske domovy](https://commons.wikimedia.org/wiki/File:Zenske_domovy.jpg) (Honza Groh, 2008), [Za Ženskými domovy, Ženské domovy](https://commons.wikimedia.org/wiki/File:Za_%C5%BDensk%C3%BDmi_domovy,_%C5%BDensk%C3%A9_domovy.jpg) and [Ženské domovy, od vlečky](https://commons.wikimedia.org/wiki/File:%C5%BDensk%C3%A9_domovy,_od_vle%C4%8Dky.jpg) (ŠJů, 2011). They show the Stroupežnického side or the south end. Wikidata [Q10282901](https://www.wikidata.org/wiki/Q10282901) gives 1930 as the year of completion. Mapillary and Overpass could not be reached. Wikimedia rate-limited this container, so only the file pages above were read.

**Camera positions.** The Commons coordinates for R3 and R4 fall inside the houses north of Ostrovského. `study.py` moves such a camera toward the complex until it is 2 m clear of every footprint (12.0 m and 13.8 m). It records the move in `moved_m`. These shifts are estimates. They do not reconstruct the original camera locations. Headings are copied from the file pages. The ±30° frame is an assumption because lens data was not read.

The `seen` column counts clear lines in plan even behind the camera. For example, P1 has `seen=1` and `framed=0` for the main entrance wall. Check `framed` and the particular feature before relying on a photo. The `proving_refs` field identifies candidate evidence. For F8 and F10 the photographs leave the question open.

**Door positions.** The mapped main entrance on wall 10 is at (−76.58, −373.87) m. After the camera shifts its bearing relative to the recorded heading is −25.54° in R3 and +29.50° in R4. The modelled 1.96 m glazing spans +28.42° to +30.53° in R4, crossing the assumed frame edge. Use R3 for the full doorway. The separate generator door on wall 17 spans −7.49° to −6.17° in R1. Its location in the frame cannot establish visibility through signposts.

## Differences and supporting views (69, 70)

Status: **measured** comes from map or survey data, **approximate** was read by eye from a photograph, and **unverified** could not be settled with these references. In `evidence.csv`, the "ours" column is computed from the current generator.

| # | Aspect | Ours | Real | Status | Proven by |
| --- | --- | --- | --- | --- | --- |
| F1 | Height | Complex 20.0 m, set-back part 23.0 m | Highest roof point 23.49 m | measured | M1 |
| F2 | Storeys, Radlická | 6 full rows at 3.2 m | Semi-basement windows at grade, 5 full rows, then the set-back attic | approximate | R1 |
| F3 | Window rhythm | 15 bays per upper row with a sash and opaque panel. Ground floor has 14 double-window bays and one door | Upper rows alternate a multi-pane window with a dark blue panel. Count per row not established, because a tree hides the centre | approximate | R1 |
| F4 | Balconies | Two three-level stacks, four and three axes wide. A long gallery spans the highest full row | Cantilevered balcony stack about four bays wide near the north end, a narrower one near the south end, and a rail along the top full row | approximate | R1 |
| F5 | Attic | 57 panes at a 1.048 m pitch behind a terrace rail | Near-continuous ribbon glazing behind a rail, under a thin projecting slab | approximate | R1 (R3 from the north) |
| F6 | Cornice | Plain parapet with a rail. A thin slab projects 0.5 m from the attic wall | Plain parapet and projecting roof slab | approximate | R1 (R3) |
| F7 | Colour | Cool render `#dadedc`, blue panels `#2e4b70`, pale sashes and grey stone | Cool pale grey-white render, dark blue panels, white sashes in dark frames. Still current in 2026 on the court side | approximate | R1 (R3, P1 on other walls) |
| F8 | Sills | Projecting 7 cm and 3.5 cm | No projecting sill visible | unverified | R1 |
| F9 | North-west corner and north end | Paired window and panel, ground-floor windows only, sill courses and plain strips | Windows grouped with blue panels, plain corner toward Radlická, projecting roof slab | approximate | R1, R3 |
| F10 | Door at the north end of the Radlická face | Generator door 1.7–2.9 m from the corner | None identified, but signposts hide that stretch | unverified | R1 |
| F11 | Front garden boundary | 78% of the mapped lawn is baked grass, 22% pavement | 582 m² mapped lawn. Photos suggest a plain kerb edge without a fence or hedge | measured (O1), approximate (R1, R2) | O1, R1, R2 |
| F12 | North (main) entrance | Light stone portal about 3 m across. Dark 205 mm capitals above a glass double door. Two tall glazed stair bays | The name in dark capitals on a light stone-clad portal, no projecting canopy visible, flanked by tall glazed stair bays | approximate | R3, R4 |
| F13 | Court detail of F7 | Five blue panels per upper row on face 15. Spacing and extent inferred from Radlická | P1 shows panels on the court side of the west wing. Their distribution is unknown | approximate | P1 |

P1 (2026-07-16) faces 250° into the west wing’s court wall. The sampled points on face 15 span −27.8° to +22.4° relative to that heading. The plan check puts them inside the assumed frame. In the game, tree crowns hide parts of that wall from this position. The photograph establishes the presence of panels on the court side. Their number and distribution remain unknown.

In 2014 a red and white tube barrier stood near the corner and a concrete planter stood at the north-west corner. Large concrete planters edged the north court along Ostrovského. None of them is mapped. Per the task, none was added.

**Height evidence.** M1 is a reported measurement from a separate analysis. Its input row is unavailable here. The 0.49 m difference compares the model roof with the nominal height of the set-back part. It does not measure agreement with the rendered roof above local ground. See [the project’s licence notes](../../HillHeights/README.md) for IPR Prague data source, datový podklad © IPR Praha, and ČÚZK, 2026, ZABAGED® DMR 5G.

**Seen from the route.** According to [`Domovy/visibility.csv`](../Domovy/visibility.csv), the Radlická face (F2–F8, F10, F11) is in the seat view at 51 stations between 470 and 641 m. The north end (F9) is in the seat view at only 3 stations. These differences therefore matter most for the drive. F1 has no visual effect, and the main entrance (F12) is not visible from the route.

## Where the pavement comes from

Intersecting the actual `Ground.bytes` triangles with O1 gives **125.28 m² of pavement (21.54%)** and **456.39 m² of grass (78.46%)**. These areas confirm the rounded percentages from the study’s 0.5 m sample grid.

The [urban pavement rule](../surfaces.py) extends paving 2.85 m around any building within 52 m of the first 590 m of the route. This complex is 32.85 m from that route segment. Of the pavement in O1, 124.65 m² lies inside that buffer. The separate Radlická service apron overlaps O1 by just 0.03 m². The corresponding Protomaps lawn (35184690991909) differs from O1 by under 0.10 m in Hausdorff distance.

The mapped edge of O1 facing wall 17 sits 0.71–0.91 m from that wall. The photographs cannot resolve a strip that narrow. The generator door’s sett threshold extends into O1 by about 0.82 m². Any future paving change should check this threshold and the existing street-side benches before moving the grass edge.

## Unknowns

- The photographs are from 2014. P1 shows that the colour scheme is unchanged on the court side in 2026, but no current view of the Radlická face was found. Balconies, signage and the lawn edge may have changed.
- The window and panel count per row, the balcony widths and depths, the floor-to-floor heights and the semi-basement sill height have not been measured. A straight-on, unobstructed view of the Radlická face is needed, ideally in winter.
- Whether the generator's Radlická door exists (F10), and where the real Radlická street entrance is, if any. The address point for Radlická 5 lies near the middle of the face. That does not prove a door is there.
- The exact colours. Camera white balance changes them, and no sample was measured.
- The actual ground finish between the mapped lawn and wall 17 remains uncertain. The 2.85 m margin is a game estimate.
- The court sculptures were deliberately not described.

## Implemented exterior

[Five street comparisons](../../../../docs/unity/Zenske-domovy.jpg) and [the evening views](../../../../docs/unity/Zenske-domovy-evening.jpg) use an offline Vulkan renderer with the game’s meshes and shaders. These show the reconstruction. The comparison images do not contain the source photographs.

The coordinated wall finish covers both the primary shell and the plaster infill. The window rhythm, two balcony stacks, terrace and north entrance use findings F3–F7, F9 and F12. The [layer notes](../Domovy/README.md) distinguish the observations from inferred dimensions. The recorded street door remains where it was in the game. A different sill treatment, semi-basement and a new street door location would need better evidence. The walking paths and lawn stay accessible.
