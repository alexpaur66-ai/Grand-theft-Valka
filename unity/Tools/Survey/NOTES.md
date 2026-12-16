# Hillside façade survey notes (task #3)

Survey of 2026-12-16 by Claude for [issue #3](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/3), following [the handoff](../../../docs/CLAUDE-TONIGHT.md). Base commit `de0a53698d98204da0fb316ccf9ab7e46eb99557`.

## Result

The later [roof height study](../HillHeights/README.md) compares the same 104 targets with Prague’s 3D model and lidar terrain. It leaves 69 candidates for manual review and 35 on hold. Several buildings were last modelled in 2009. The measurements have no effect on the game until individual roofs, terrain and entrances are checked.

25 of 104 targets have a cited roof shape in `facades.json`: zone A 5, zone B 1, zone C 19. Every value is an explicit OpenStreetMap `roof:shape` tag on the matched way. Nothing was estimated.

`facades.json` records no `floors`. The handoff defines floors as the above-ground count on the street-facing side, and the only available counts are cadastral `building:levels` values that nobody has checked against the street front. They are kept in the table below as leads for a photo pass, not as façade data. No colour, height or bay count is recorded either, because no matched way carries such a tag.

## Source

- One OpenStreetMap API download (`/api/0.6/map`, bounding box 14.4000,50.0538,14.4054,50.0585), made by the project owner on 2026-12-16 and inspected the same day. © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), the same licence as the existing spatial data, so the derived records stay under ODbL. The download itself is not committed.
- Each entry cites its way page, `https://www.openstreetmap.org/way/<way id>`. Way versions and edit dates are listed below so a reviewer can tell whether a later edit changed a value.
- Almost every matched way carries `source=cuzk:ruian`: according to that tag, the data were imported from the Czech cadastral register (ČÚZK RÚIAN). Many ways were last edited on 18 November 2015, and most ways that carry a roof shape were last edited on 3–7 April 2025. The download shows only the current version, not which tags each edit changed. The citation is to OpenStreetMap, which is what was inspected. RÚIAN itself, Wikimedia Commons, Overpass and the cadastre viewers could not be reached from the survey environment.

## Matching the geometry

Every target ID in `targets.csv` equals 2^45 (35184372088832) plus an OpenStreetMap way ID, for example `35184538896347` = way `166807515`. This was treated as a hypothesis and tested: each way's nodes were projected with `unity/Tools/Smichov/data/projection.py` and compared with the tile outline in `buildings.json`. For all 102 ways present, centroids agree within 0.14 m and areas within about 3%. Three independent checks, one per zone, reached the same result. A footprint match identifies the mapped building; it says nothing on its own about the façade.

Two zone C targets, `35184422304324` (way 50215492) and `35184422304317` (way 50215485), are small outlines (19 and 20 m²) at about 2,793–2,796 m on the left. Neither way is in the 2026-12-16 download and no current building overlaps either outline, so they were probably deleted after the 2026-10-07 tile snapshot. They are left out.

## Rules applied

- `floors` is not written to the JSON. `building:levels` in OpenStreetMap counts above-ground levels below the roof and excludes `roof:levels`, but here it comes from the cadastre, not from the street-facing front, so on a slope the street side may show more or fewer storeys. The values appear in the table below, marked as cadastral, for whoever does the photo pass.
- `building:levels=1` with `building:flats` of 3 or more looks like an import placeholder (12 cases below) and is not even listed as a lead in the table.
- `roof_shape`: `hipped` → `hip`, `gabled` → `gable`, `flat` → `flat`. `pyramidal` and `mansard` have no equivalent in the contract and were not converted.
- `bays`, `height_m`, `wall` and `roof` are absent: no matched way has a height or colour tag, and bays need photographs.

## Cited ways

Only the roof column is written to `facades.json`. The cadastral levels column is a lead, not façade data.

| Zone | Distance m | Side | Gap m | Target | Way (version, edited) | building / flats | cadastral levels (not in JSON) | roof |
| --- | ---: | --- | ---: | --- | --- | --- | ---: | --- |
| A | 2177.7 | left | 21.8 | `35184422304415` | [50215583](https://www.openstreetmap.org/way/50215583) (v4, 2025-04-03) | house / 2 | 2 | gable |
| A | 2213.9 | left | 18.4 | `35185747734295` | [1375645463](https://www.openstreetmap.org/way/1375645463) (v1, 2025-04-07) | house / 1 | 2 | – |
| A | 2255.8 | left | 11.3 | `35184422304434` | [50215602](https://www.openstreetmap.org/way/50215602) (v4, 2025-04-03) | house / 3 | 3 | hip |
| A | 2276.5 | right | 12.0 | `35184422304213` | [50215381](https://www.openstreetmap.org/way/50215381) (v6, 2025-04-03) | residential / 11 | 4 | hip |
| A | 2302.0 | right | 18.3 | `35184422304310` | [50215478](https://www.openstreetmap.org/way/50215478) (v4, 2019-01-14) | house / 2 | 1 | – |
| A | 2326.2 | left | 10.8 | `35184422304309` | [50215477](https://www.openstreetmap.org/way/50215477) (v4, 2025-04-03) | house / 2 | 3 | hip |
| A | 2332.0 | right | 17.1 | `35184422304275` | [50215443](https://www.openstreetmap.org/way/50215443) (v3, 2025-04-03) | residential / 8 | 5 | – |
| A | 2350.1 | left | 11.7 | `35184422304212` | [50215380](https://www.openstreetmap.org/way/50215380) (v3, 2025-04-03) | house / 3 | 4 | hip |
| A | 2415.7 | left | 15.6 | `35184422304426` | [50215594](https://www.openstreetmap.org/way/50215594) (v2, 2015-11-18) | house / 1 | 1 | – |
| B | 2447.7 | left | 5.4 | `35184422304423` | [50215591](https://www.openstreetmap.org/way/50215591) (v6, 2025-04-07) | house / 1 | 1 | – |
| B | 2459.6 | right | 9.4 | `35184422304210` | [50215378](https://www.openstreetmap.org/way/50215378) (v3, 2025-04-03) | house / 2 | 1 | hip |
| B | 2541.2 | right | 26.2 | `35184422304280` | [50215448](https://www.openstreetmap.org/way/50215448) (v3, 2017-02-27) | house / 2 | 1 | – |
| B | 2578.2 | right | 29.3 | `35184422304278` | [50215446](https://www.openstreetmap.org/way/50215446) (v2, 2015-11-18) | house / 1 | 1 | – |
| B | 2588.0 | right | 29.9 | `35184422304224` | [50215392](https://www.openstreetmap.org/way/50215392) (v2, 2015-11-18) | house / 1 | 1 | – |
| C | 2681.3 | right | 10.4 | `35184422304297` | [50215465](https://www.openstreetmap.org/way/50215465) (v2, 2015-11-18) | house / 2 | 1 | – |
| C | 2723.0 | left | 26.8 | `35184422304226` | [50215394](https://www.openstreetmap.org/way/50215394) (v4, 2026-11-04) | residential / 1 | 1 | – |
| C | 2735.4 | right | 8.7 | `35184422304290` | [50215458](https://www.openstreetmap.org/way/50215458) (v3, 2017-02-27) | house / 1 | 1 | – |
| C | 2783.8 | right | 9.7 | `35184422304285` | [50215453](https://www.openstreetmap.org/way/50215453) (v5, 2021-11-07) | house / 4 | 2 | – |
| C | 2796.2 | right | 29.2 | `35184422304315` | [50215483](https://www.openstreetmap.org/way/50215483) (v3, 2017-02-27) | house / 2 | 1 | – |
| C | 2806.8 | left | 9.1 | `35184422304322` | [50215490](https://www.openstreetmap.org/way/50215490) (v2, 2015-11-18) | house / 1 | 1 | – |
| C | 2824.0 | left | 8.8 | `35184422304321` | [50215489](https://www.openstreetmap.org/way/50215489) (v2, 2015-11-18) | house / 2 | 1 | – |
| C | 2842.8 | right | 26.4 | `35184422304288` | [50215456](https://www.openstreetmap.org/way/50215456) (v2, 2015-11-18) | house / 1 | 1 | – |
| C | 2862.6 | right | 8.3 | `35184422304320` | [50215488](https://www.openstreetmap.org/way/50215488) (v2, 2015-11-18) | house / 2 | 1 | – |
| C | 2879.6 | right | 5.3 | `35184422304214` | [50215382](https://www.openstreetmap.org/way/50215382) (v2, 2015-11-18) | house / 1 | 4 | – |
| C | 2909.1 | right | 10.1 | `35184422304440` | [50215608](https://www.openstreetmap.org/way/50215608) (v6, 2020-07-09) | house / 1 | 1 | – |
| C | 2925.3 | left | 8.6 | `35184422304452` | [50215620](https://www.openstreetmap.org/way/50215620) (v3, 2025-04-03) | residential / 12 | 4 | flat |
| C | 2926.6 | right | 11.1 | `35184422304432` | [50215600](https://www.openstreetmap.org/way/50215600) (v4, 2025-04-03) | terrace / 1 | 1 | flat |
| C | 2938.1 | right | 9.7 | `35184422304407` | [50215575](https://www.openstreetmap.org/way/50215575) (v3, 2025-04-03) | house / 1 | 1 | flat |
| C | 2955.8 | right | 10.6 | `35184422304455` | [50215623](https://www.openstreetmap.org/way/50215623) (v3, 2025-04-03) | house / 2 | 1 | flat |
| C | 2962.5 | right | 10.4 | `35184422304454` | [50215622](https://www.openstreetmap.org/way/50215622) (v3, 2025-04-03) | house / 1 | 1 | flat |
| C | 2968.0 | right | 13.8 | `35184422304457` | [50215625](https://www.openstreetmap.org/way/50215625) (v3, 2025-04-03) | house / 1 | 1 | flat |
| C | 2971.7 | right | 16.6 | `35184422304458` | [50215626](https://www.openstreetmap.org/way/50215626) (v3, 2025-04-03) | house / 1 | 1 | flat |
| C | 2977.5 | right | 26.1 | `35184422304456` | [50215624](https://www.openstreetmap.org/way/50215624) (v3, 2025-04-03) | house / 3 | 3 | flat |
| C | 3010.8 | right | 4.7 | `35184422304453` | [50215621](https://www.openstreetmap.org/way/50215621) (v3, 2025-04-03) | residential / 8 | 5 | flat |
| C | 3038.7 | right | 7.7 | `35184422304450` | [50215618](https://www.openstreetmap.org/way/50215618) (v5, 2025-04-03) | house / 3 | 3 | hip |
| C | 3062.7 | right | 9.7 | `35184422304451` | [50215619](https://www.openstreetmap.org/way/50215619) (v5, 2025-04-03) | house / 2 | 3 | – |
| C | 3075.0 | right | 16.8 | `35184422304447` | [50215615](https://www.openstreetmap.org/way/50215615) (v2, 2015-11-18) | house / 1 | 1 | – |
| C | 3075.0 | right | 22.4 | `35184422304446` | [50215614](https://www.openstreetmap.org/way/50215614) (v2, 2015-11-18) | house / 1 | 1 | – |
| C | 3083.7 | left | 13.3 | `35184422304205` | [50215373](https://www.openstreetmap.org/way/50215373) (v3, 2025-04-03) | residential / 34 | 4 | flat |
| C | 3087.0 | right | 8.9 | `35184422304202` | [50215370](https://www.openstreetmap.org/way/50215370) (v4, 2025-04-03) | house / 5 | 2 | hip |
| C | 3110.6 | right | 8.8 | `35184422304325` | [50215493](https://www.openstreetmap.org/way/50215493) (v5, 2025-04-03) | house / 3 | 2 | hip |
| C | 3121.9 | left | 16.8 | `35184422304386` | [50215554](https://www.openstreetmap.org/way/50215554) (v3, 2025-04-03) | residential / 6 | 4 | flat |
| C | 3124.1 | right | 4.9 | `35184422304401` | [50215569](https://www.openstreetmap.org/way/50215569) (v4, 2025-04-03) | house / 1 | 1 | flat |
| C | 3124.4 | left | 10.7 | `35184422304385` | [50215553](https://www.openstreetmap.org/way/50215553) (v3, 2025-04-03) | residential / 3 | 4 | flat |
| C | 3151.2 | right | 10.7 | `35184422304399` | [50215567](https://www.openstreetmap.org/way/50215567) (v5, 2025-04-03) | house / 1 | 1 | flat |
| C | 3178.8 | right | 9.7 | `35184422304388` | [50215556](https://www.openstreetmap.org/way/50215556) (v4, 2025-04-03) | house / 3 | 2 | – |
| C | 3196.4 | right | 15.5 | `35184422304396` | [50215564](https://www.openstreetmap.org/way/50215564) (v3, 2025-04-03) | house / 2 | 1 | flat |
| C | 3198.9 | left | 18.0 | `35184422304372` | [50215540](https://www.openstreetmap.org/way/50215540) (v3, 2025-04-03) | residential / 10 | 5 | flat |

## Doubtful cadastral levels

`building:levels=1` with three or more flats. A dated, openly licensed photo of the street front would settle each one.

- A 2309.9 m: `35184422304311`, way 50215479, 5 flats
- B 2427.2 m: `35184422304419`, way 50215587, 3 flats
- B 2480.2 m: `35184422304273`, way 50215441, 6 flats
- B 2502.3 m: `35184422304274`, way 50215442, 4 flats
- B 2557.6 m: `35184422304253`, way 50215421, 5 flats
- C 2715.3 m: `35184422304299`, way 50215467, 3 flats
- C 2745.6 m: `35184422304301`, way 50215469, 3 flats
- C 2763.3 m: `35184422304304`, way 50215472, 3 flats
- C 2770.7 m: `35184422304305`, way 50215473, 3 flats
- C 2821.9 m: `35184422304318`, way 50215486, 4 flats
- C 2860.0 m: `35184422304316`, way 50215484, 4 flats
- C 2891.9 m: `35184422304319`, way 50215487, 3 flats

## Roof shapes outside the contract

- A 2332.0 m: `35184422304275`, way 50215443, `roof:shape=mansard` (cadastral levels 5)
- B 2447.7 m: `35184422304423`, way 50215591, `roof:shape=pyramidal`
- C 3062.7 m: `35184422304451`, way 50215619, `roof:shape=pyramidal` (cadastral levels 3)
- C 3178.8 m: `35184422304388`, way 50215556, `roof:shape=pyramidal` (cadastral levels 2)

## Targets with no usable tag

These ways have neither `building:levels` (other than the doubtful ones above) nor a usable `roof:shape`. Most are garages and outbuildings. Ways in the table above without a roof value have cadastral levels only, so they have no entry in `facades.json`.

- A 2150.1 m: `35184538896347`, way 166807515, building=industrial
- A 2164.2 m: `35184538896345`, way 166807513, building=garage
- A 2189.4 m: `35185747734298`, way 1375645466, building=yes
- A 2221.8 m: `35185747734294`, way 1375645462, building=yes
- A 2224.2 m: `35184422304438`, way 50215606, building=garage
- A 2227.4 m: `35184753018218`, way 380929386, building=garage
- A 2230.4 m: `35184753018083`, way 380929251, building=garage
- A 2233.4 m: `35184753018111`, way 380929279, building=garage
- A 2233.9 m: `35184422304433`, way 50215601, building=garage
- A 2236.6 m: `35184753018154`, way 380929322, building=garage
- A 2238.8 m: `35184753018277`, way 380929445, building=garage
- A 2242.6 m: `35184753018096`, way 380929264, building=garage
- A 2264.8 m: `35184753018191`, way 380929359, building=garage
- A 2272.0 m: `35184753018257`, way 380929425, building=garage
- A 2275.5 m: `35184422304211`, way 50215379, building=garage
- A 2306.5 m: `35184422304312`, way 50215480, building=garage
- A 2316.6 m: `35184422304314`, way 50215482, building=garage
- A 2393.5 m: `35185747734297`, way 1375645465, building=garage
- B 2475.8 m: `35184538896352`, way 166807520, building=garage
- B 2516.2 m: `35184422304258`, way 50215426, building=garage
- B 2519.9 m: `35184422304259`, way 50215427, building=garage
- B 2522.3 m: `35184422304276`, way 50215444, building=garage
- B 2525.7 m: `35184422304277`, way 50215445, building=garage
- B 2527.0 m: `35185747734303`, way 1375645471, building=garage
- C 2662.8 m: `35184422304300`, way 50215468, building=yes
- C 2687.8 m: `35184422304287`, way 50215455, building=garage
- C 2691.8 m: `35184753018174`, way 380929342, building=garage
- C 2691.8 m: `35184753018202`, way 380929370, building=garage
- C 2694.7 m: `35184753018268`, way 380929436, building=garage
- C 2697.7 m: `35184753018234`, way 380929402, building=garage
- C 2699.7 m: `35184422304298`, way 50215466, building=garage
- C 2705.1 m: `35184753018197`, way 380929365, building=yes
- C 2715.7 m: `35185035292020`, way 663203188, building=garage
- C 2768.2 m: `35184422304303`, way 50215471, building=garage
- C 2783.5 m: `35184422304289`, way 50215457, building=garage
- C 2788.1 m: `35184422304286`, way 50215454, building=garage
- C 2789.4 m: `35184422304323`, way 50215491, building=yes
- C 2915.5 m: `35184538896363`, way 166807531, building=garage
- C 3027.3 m: `35184422304449`, way 50215617, building=house
- C 3118.0 m: `35185747734315`, way 1375645483, building=yes
- C 3168.6 m: `35184422304397`, way 50215565, building=yes
- C 3191.7 m: `35184760471952`, way 388383120, building=garage

## Still open

- No photographs were checked. Wikimedia Commons and street-level imagery were unreachable, so street-facing storey counts, bays, wall and roof colours remain unverified for every target.
- Priority viewpoints for a photo pass: the first residential turn on Na Konvářce (around 2,250–2,350 m), the entrance to Pod Děvínem up to Kroupova (2,427–2,644 m, where every house reads as one floor in the data), and the close walls from 2,680–2,900 m.
- The two deleted ways need a fresh tile extract before the generator relies on those outlines.

## Photo pass attempt (2026-12-16, second environment)

No floors, bays or colours were added: no photograph inspected clearly shows a matched façade, so `facades.json` is unchanged.

Source access tested from the survey environment: OpenStreetMap API, Overpass (kumi.systems mirror only; overpass-api.de failed), IPR Praha open-data feed, ČÚZK ATOM feed, Panoramax and the Wikimedia Commons API (rate-limited on first tries, then working) were reachable. Mapillary needs an access token that is not available.

Panoramax (CC-BY-SA-4.0, two sequences by one contributor, 2026-02-27 and 2026-03-20, forward-facing phone camera, 167 images in the survey bounding box): only the first three targets of zone A (2150.1, 2164.2 and 2177.7 m, ids `35184538896347`, `35184538896345`, `35184422304415`) have any image within 40 m. The two images inspected nearest the first target (ids starting `c1fe59a1` and `85449437`) are motion-blurred, taken driving downhill, and show those fronts only behind retaining walls, fences, trees and a graffiti wall; no storey, bay or colour count can be read. Zone B, zone C and the remaining 25 zone A targets have no Panoramax image within 40 m.

Wikimedia Commons: `Category:Na Konvářce` lists photos of villas at no. 7 and 9. They were not used: whether a citation may name a file with a house number is an open question for the project owner, and a footprint match alone does not identify a house.

Missing viewpoints: street-level photographs of the climb from Kroupova to K Závěrce (zone C) and of both sides of the road in zone B.
