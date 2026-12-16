# Roof check of hillside pick `35184422304309`

Tasks 89–91 from [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7779158681). The pick is the hipped house on the inside of the Na Konvářce hairpin, route 2,326 m, left side ([PICKS.md](PICKS.md#35184422304309-33-m)). This study asks whether a 10.0 m eave and a 14.3 m ridge above the game's foundation would fit, after checking the datum and the roof orientation.

**Verdict: hold.** The heights fit from both approach directions, and the ridge runs the same way. But `height_m` 14.3 alone does not build a 10 m eave. The roof shape has also not been confirmed from a street photograph. Nothing here changes `Survey/facades.json`, the generator, the scene or a bake.

```
python3 -I unity/Tools/HillHeights/roof_check.py --check     # offline; exit 1 if roof-check.csv is stale
python3 -I unity/Tools/HillHeights/roof_check.py             # offline; rewrite roof-check.csv
python3 -I unity/Tools/HillHeights/roof_check.py --model /path/BD3_Prah_7-3_shp.zip --ground /path/PRAH73.zip --measure
python3 -I -m unittest discover -s unity/Tools/HillHeights -p 'test_*.py'
```

`--measure` reads the same two archives as `hill_heights.py`, with the same SHA-256 checks and no network. It writes [roof-check.json](roof-check.json): the model's roof faces over this outline, the ridge, the base slab, and lidar ground on the outline and under each eye. Running it twice gives the same file. The other modes are offline. They combine that file with the house that `Smichov/buildings.py` builds today, which is imported and not baked, and with the baked `Route.csv` and `Ground.bytes`. They need NumPy, Shapely and Pillow, as `picks.py` does.

## 89 · Roof shape from public streets

No open street-level image after 2009 that shows this roof could be tied to it. Searched on 2026-12-16:

| Source | Result |
| --- | --- |
| Panoramax API, `search?bbox=14.400,50.053,14.407,50.058` | 313 pictures. None within 100 m of the house. The nearest are 146 m east, in two sequences from 2026-02-27 and 2026-03-20 (CC BY-SA 4.0). The 15 nearest face 151–238°, while the house lies at 275–299° from them. A search of the box 14.4020–14.4040 E, 50.0546–50.0558 N returned none |
| Commons, [Category:Na Konvářce](https://commons.wikimedia.org/wiki/Category:Na_Konv%C3%A1%C5%99ce) | 16 files. Metadata was read earlier on 2026-12-16. Two street views, below, are the only geotagged files after 2009 near the house |
| Commons geosearch | HTTP 429 (rate limit). Not completed |
| Files titled with a house number | Not opened. Address data stays out of this folder, as in the README |

The two street views:

| File | Author, date, licence | What it supports here |
| --- | --- | --- |
| [East view of Na Konvářce street in Smíchov, Prague.jpg](https://commons.wikimedia.org/wiki/File:East_view_of_Na_Konv%C3%A1%C5%99ce_street_in_Sm%C3%ADchov,_Prague.jpg) | Jiří Sedláček, 2022-05-15 15:48:42 (camera clock), CC BY-SA 4.0 | Looks east, downhill, along the eastern leg. On the right, behind a row of garages, stands a light rendered house with a steep red tiled hipped roof, a dormer and chimneys. The ground plan puts two houses behind that garage row, this one and `35184422304434`, and the photo does not show which this is. **Not used** |
| [South view of Na Konvářce street in Smíchov, Prague.jpg](https://commons.wikimedia.org/wiki/File:South_view_of_Na_Konv%C3%A1%C5%99ce_street_in_Sm%C3%ADchov,_Prague.jpg) | Same author, 2022-05-15 15:49:45, CC BY-SA 4.0 | Looks up a straight climb. The house is not identifiable in it. **Not used** |

Both files carry the same GPS fix in their metadata, with a GPS time of 13:39:39 UTC. If the camera clock was on summer time, the two photos were taken nine and ten minutes after that fix. The fix lies on the road 14 m north of the house. A south view from there would face the house, but the photo shows a straight road. The recorded position is therefore not the camera position, so neither photo can be placed on the plan.

What is left on roof shape: the 2009 model and the current OSM tags agree on a hipped roof. OSM way v4 of 2025-04-03 says `roof:shape=hipped`, `roof:levels=0`, `building:levels=3`. Neither is a photograph.

## 90 · Datum, orientation and heights

All model and lidar values are in [roof-check.json](roof-check.json). The game values come from the generator. The header of [roof-check.csv](roof-check.csv) gives both.

**Datum.** The game's foundation is the median scene ground on the outline. The pad is not raised. The median lidar ground on the outline is 194.13 m above it. The lidar road under the eight eyes is 194.23–194.55 m above the baked road. So, relative to the road, the game's foundation sits 0.10–0.42 m higher than the lidar ground does. The road offset stays within 0.19 m of its mean, 194.42 m, across the eight eyes, so the baked road follows the lidar grade on this stretch. The model's base slab lies 0.62 m below the lowest lidar ground on the outline. That is consistent with Bpv, as in the README, and does not prove it.

**Orientation.** Model and game put the ridge on the same axis: 80.4° in the model, 80.7° in the game, measured clockwise from north in the game frame. Both roofs are hipped. They differ in shape:

| | Model (2009) | Game today | Game with `height_m` 14.3 |
| --- | --- | --- | --- |
| Top above foundation | 14.34 m | 11.00 m | 14.30 m |
| Eave | 10.05 m (median by area; faces from 9.69 to 10.35 m) | 8.86 m | **12.16 m** |
| Rise, pitch | 4.29 m, faces at 42–47° | 2.14 m, 26° | 2.14 m, 26° |
| Ridge length | 3.4 m | 6.7 m | 6.7 m |
| Other roof | 17 m² flat roof at 11.80 m over the north-west corner | none | none |
| Style, storeys | n/a | villa, 3 | flats, 3 |

The 10.05 m eave is computed from rounded face heights. `heights.csv` gives 10.0 m.

**Heights at the driver's eye.** Eight eyes on the drive line, four per direction. Uphill runs along the eastern leg towards the hairpin, from 2,250 to 2,295 m. Downhill runs down the south-eastern leg towards the hairpin, from 2,375 to 2,335 m. Each row compares the ridge and eave height above the eye: real (model over lidar, eye on lidar ground), game today, and the trial of 10.0 and 14.3 m above the game's foundation. Errors are game minus real.

| Approach | Ridge error today | Ridge error, trial | Eave error today | Eave error, trial |
| --- | --- | --- | --- | --- |
| Uphill, 4 eyes | −2.98 to −3.23 m | +0.07 to +0.32 m | −0.83 to −1.08 m | +0.06 to +0.31 m |
| Downhill, 4 eyes | −2.92 to −3.02 m | +0.28 to +0.38 m | −0.77 to −0.87 m | +0.27 to +0.37 m |

The trial errors are the foundation offset above, less 0.04 m for the ridge and 0.05 m for the eave, because the model's top and eave are 14.34 and 10.05 m rather than 14.3 and 10.0 m. From the downhill eye at 2,345 m, the real ridge is 18.4° above level, the game's today is 12.8° and the trial's would be 19.3°. In the seat view, with no look adjustment, the house is in view at 2,250 and 2,265 m uphill and at 2,375 to 2,345 m downhill. The uphill eyes at 2,280 and 2,295 m have it 76° and 116° to the left, and the downhill eye at 2,335 m 59° to the right.

## 91 · Accept or hold

`roof_check.py` applies three tests. The 0.5 m and 10° limits are choices. The table lets a reviewer apply others.

| Test | Result |
| --- | --- |
| Every trial ridge and eave error within 0.5 m, with both approaches present | **pass**, largest 0.38 m |
| Model and game ridge axes within 10° | **pass**, 0.3° |
| `height_m` 14.3 builds a top and an eave within 0.5 m of 14.3 and 10.0 m | **fail**, eave 12.16 m |

**Hold.** 14.3 m and 10.0 m above the game's foundation are a good fit for this house as seen from the road. Making that change through `facades.json` alone would build a 12.2 m eave with a 26° roof, change the style from villa to flats and keep the long ridge. The real roof is steep, at 42–47°, with a 4.3 m rise and a short ridge. A faithful trial needs a decision on how the generator takes a measured eave or rise with `height_m`. That decision is a shared generator change and is not made here. The roof shape still needs a street photograph that can be placed on the plan.

## Still guessed or unverified

- The present-day roof. The model is from August 2009. No photograph was matched to the house.
- The model's height system. The base slab agrees with Bpv lidar to within 0.62 m. That does not prove the datum.
- Whether the flat roof in the model is a terrace, a dormer top or a wing. It is a flat model face and nothing more.
- Storey counts. Three comes from the OSM tag and the generator.
- The downhill approach drives the same line in reverse, with the eye 0.361 m left of the reversed heading. It is not a separate lane.
- The eye heights use the lidar ground under the eye for the real road, which is bare-earth ground, not a surveyed road surface.
- No Unity editor or player was run, and nothing was rebaked.

## Licence

Measured values in `roof-check.json` and `roof-check.csv` are adapted from IPR Praha Budovy 3D (data base © IPR Praha. IPR Prague data source. Datový podklad © IPR Praha) and ČÚZK DMR 5G (ČÚZK, 2026), both under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Building outlines and the target id derive from © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0. This folder stores no photographs. The Commons files above are only linked, and their own pages state their licences.
