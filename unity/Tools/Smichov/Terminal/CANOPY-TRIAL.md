# Na Knížecí bus canopies: reference check and trial (tasks 92–94)

**Result.** Open photographs from 2014 and 2021 show flat, opaque bus canopies on red round columns. Each has a grey fascia band over a red edge beam and a dark soffit with tube lights. The installed canopies in [shelters.py](shelters.py) have a glazed roof that pitches to a central zinc gutter on blue-grey masts. [canopy_trial.py](canopy_trial.py) is a reversible trial of that correction. [check_canopy_trial.py](check_canopy_trial.py) compares it with the installed canopies. Nothing is baked or imported.

## Sources

All files are on Wikimedia Commons. They are cited by link only and none is copied into the repository. Dates are the capture dates in the file metadata, read on 16 December 2026.

| File | Taken | Licence | Author on Commons | What it shows |
|---|---|---|---|---|
| [Na Knižecí (001).jpg](https://commons.wikimedia.org/wiki/File:Na_Kni%C5%BEec%C3%AD_(001).jpg) | 2021-09-11 | CC BY-SA 4.0 | Juandev | Flat canopy, grey fascia over red beam, red columns, dark soffit with tube lights, second canopy of the same design behind |
| [Na Knižecí (031).jpg](https://commons.wikimedia.org/wiki/File:Na_Kni%C5%BEec%C3%AD_(031).jpg) | 2021-09-11 | CC BY-SA 4.0 | Juandev | Pedestrian view under a canopy: mesh soffit, tube lights, red columns, red-framed glazed back wall, stop flag with bay plate "2" |
| [Na Knižecí (024).jpg](https://commons.wikimedia.org/wiki/File:Na_Kni%C5%BEec%C3%AD_(024).jpg) | 2021-09-11 | CC BY-SA 4.0 | Juandev | Canopy edge from the bus lane, same fascia and beam |
| [Na Knižecí (063).jpg](https://commons.wikimedia.org/wiki/File:Na_Kni%C5%BEec%C3%AD_(063).jpg) | 2021-09-11 | CC BY-SA 4.0 | Juandev | Canopy from the tram street behind construction fencing |
| [Na Knižecí (008).jpg](https://commons.wikimedia.org/wiki/File:Na_Kni%C5%BEec%C3%AD_(008).jpg), [(016)](https://commons.wikimedia.org/wiki/File:Na_Kni%C5%BEec%C3%AD_(016).jpg) | 2021-09-11 | CC BY-SA 4.0 | Juandev | Red window frames on a concrete plinth with a timber ledge |
| [Na Knižecí (040).jpg](https://commons.wikimedia.org/wiki/File:Na_Kni%C5%BEec%C3%AD_(040).jpg) | 2021-09-11 | CC BY-SA 4.0 | Juandev | Separate small shelter by the tracks with a post-mounted stop flag, bay plate "5" |
| [Smíchov, Na Knížecí, stání 1 a 2.jpg](https://commons.wikimedia.org/wiki/File:Sm%C3%ADchov,_Na_Kn%C3%AD%C5%BEec%C3%AD,_st%C3%A1n%C3%AD_1_a_2.jpg) | 2014-03-31 | CC BY-SA 4.0 | ŠJů | Same canopy design seven years earlier |
| [Smíchov, Na Knížecí, stání 3 - 5.jpg](https://commons.wikimedia.org/wiki/File:Sm%C3%ADchov,_Na_Kn%C3%AD%C5%BEec%C3%AD,_st%C3%A1n%C3%AD_3_-_5.jpg) | 2014-03-31 | CC BY-SA 4.0 | ŠJů | Stop flag at bay 3: bus pictogram, name plate, square bay number plate |
| [Praha, Na Knížecí, stání 2 - 5.jpg](https://commons.wikimedia.org/wiki/File:Praha,_Na_Kn%C3%AD%C5%BEec%C3%AD,_st%C3%A1n%C3%AD_2_-_5.jpg) | 2014-06-04 | CC BY 4.0 | ŠJů | Red canopy edge and columns beside the bays |

Footprints remain © OpenStreetMap contributors, ODbL 1.0. On 16 December 2026 the OSM API still returned the three roofs as `building=roof`, `layer=1`, ways 779837363 and 779837364 (last edit 2020-10-16) and 779837365 (last edit 2021-03-09). These are the vector features 35185151926195–197.

## Findings, dated

- **Roof profile, 2014 and 2021.** Flat and opaque on every view. None shows glazing or a pitch to a central gutter. This is the strongest correction and the one in the trial.
- **Support colours, 2014 and 2021.** Columns and the edge beam are red. The fascia above the beam is a light grey, apparently a stone-chip panel. The trial uses the existing `RED` and `ZINC` colours.
- **Bay identifiers, 2014 and 2021.** Bays are marked on post-mounted stop flags with a square number plate, not on hanging panels. Adding flags would add obstacles, so the trial leaves them out. The installed hanging bay signs remain.
- **Back walls, 2021.** Glazed panels in red frames on a concrete plinth with a timber ledge. The installed windbreaks are blue-grey. This is a possible next trial and is not changed here.
- **Change between photos.** In 2021 one canopy stood behind construction fencing. A Commons photo from 6 April 2025 near the alighting stop does not show the canopies. **It is not known whether the canopies still stand today.** The only later evidence is that OSM still maps the three footprints.
- **Not matched.** I did not assign each photograph to a specific OSM footprint. Clear height, fascia depth and column spacing were not measured. The trial keeps the installed 4.7 m top, mast positions and spacing.

## What the trial changes

Only on the three bus canopies (`shelters.BUS`):

- Glazed pitched roof and rafters → opaque deck, dark soffit 0.34 m below the top, grey fascia (top −0.40 to +0.05 m) over a red beam (−0.56 to −0.40 m), with a 5 cm overhang inside the installed outline.
- Mast shafts and cross beams: blue-grey → red.

Unchanged: metro stairheads, furniture, benches, holdall, windbreaks, signs, bay lights, the third island's annex, all 63 obstacle boxes and every waiting position.

To try it in a local build, call `canopy_trial.build` in place of `shelters.build` in `build.hub()`. Then follow the rebuild order in [README.md](README.md). The trial does not do this itself.

## Check

```sh
python3 unity/Tools/Smichov/Terminal/check_canopy_trial.py
```

It builds the installed and trial canopies from the same footprints and walk surface used by `build.py`, then fails on any of these:

- an obstacle row differs, or a waiting position moves relative to the obstacles;
- the batch set differs, or the trial costs more triangles;
- the trial outline leaves the installed outline;
- overhead clearance falls below 2.5 m where the trial is lower than the installed roof;
- any trial vertex sits less than 0.25 m above a parked bus roof (3.32 m), including 1.55 m mirror allowance on each side;
- a sight line that the installed canopies leave open is blocked: standing (1.6 m) and seated (1.2 m) eyes at the 14 waiting positions to both parked buses' front displays, and driver eyes (1.2 m) at the start of both approach lanes to the seven hanging bay signs.

Result on main 7efb3a4:

| Measure | Installed | Trial |
|---|---|---|
| Station batches | 9 | 9 |
| Triangles (station generator) | 19,652 | 18,062 |
| Na Knížecí solid / glass triangles | 9,452 / 26 | 7,874 / 14 |
| Obstacles | 63 | 63, identical |
| Lowest structure more than 2 m above the walk | 2.078 m | 2.078 m |
| Lowest trial roof part where it is lower than installed (449 of 686 points) | n/a | 4.021 m |
| Plan area outside installed outline | n/a | 0 m² |
| Clearance above the parked bus roofs | n/a | none over SMÍCHOV; 1.204 m over PŘESTÁVKA |
| Passenger sight lines blocked (56) | 14 | 14, same rays |
| Driver sight lines blocked (14) | 4 | 4, same rays |

The full pack would keep its 40 batch names. With the trial in place it would drop by 1,590 triangles from 95,419 to 93,829, because the station generator is part of that pack. This was computed, not baked. The trial output digest is stable across two builds. Lighting, the GT and crowd simulations and a Unity player check were not run.
