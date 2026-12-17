# Photo leads for hill houses (task #3, packet 10)

Survey of 2026-12-17 by Claude for [issue #3](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/3). **No `facades.json` change.** Nothing below establishes a floor count, bay count or colour for a specific target, so nothing was written to the data file.

## What was done

Metadata (licence, author, capture time, camera coordinates) for the nine Wikimedia Commons street views of Pod Děvínem, Kroupova and Pod Závěrkou that the Commons API returned on 2026-12-17 was read, and the images were downloaded at 1280-1400 px and looked at. They are not committed. Seven more files from the same categories (East view 2/3/4 Pod Děvínem, Praha Smichov Pod Devinem 22, West view Pod Děvínem, South view Kesnerka, East view Pod Závěrkou) were refused by Commons (HTTP errors, rate limiting) and were not seen. Panoramax was reachable but not searched in this pass. `Na Konvářce` files are already listed in `open-data/commons` of the project folder and were not looked at again.

## Why nothing was matched

The photographs carry one camera point each and no viewing direction other than the file title. Every candidate below is only the nearest target to that point. Per the handoff, a footprint or distance alone does not identify a house, and the camera points look inconsistent (the North and South views of Pod Děvínem share one coordinate). A match needs a landmark visible in the photo and in the outline, for example a corner, a neighbouring gap or a street sign, and a stated side of the road. That has not been done.

## Files

| # | File (Commons) | Licence | Author | Captured | Camera lat, lon | Nearest targets (distance, not a match) | Seen in the image |
|---|---|---|---|---|---|---|---|
| 1 | [East view 5 of Pod Děvínem street in Smíchov, Prague.jpg](https://commons.wikimedia.org/wiki/File:East_view_5_of_Pod_D%C4%9Bv%C3%ADnem_street_in_Sm%C3%ADchov,_Prague.jpg) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) | Jiří Sedláček | 2022-05-15 15:54:19 | 50.05458, 14.401838 | `35184422304253` zone B 18 m; `35184422304277` zone B 21 m | Mansard-roofed white house on the left, roof brown tile; no street-facing floor count possible (fence and trees). |
| 2 | [East view of Pod Děvínem street in Smíchov, Prague.jpg](https://commons.wikimedia.org/wiki/File:East_view_of_Pod_D%C4%9Bv%C3%ADnem_street_in_Sm%C3%ADchov,_Prague.jpg) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) | Jiří Sedláček | 2022-05-15 15:28:42 | 50.057838, 14.401505 | `35184422304372` zone C 9 m; `35184760471952` zone C 18 m | Grey flat-roofed block with balconies on the right and a pale villa far up the street; camera faces east. |
| 3 | [North view of Pod Děvínem street in Smíchov, Prague.jpg](https://commons.wikimedia.org/wiki/File:North_view_of_Pod_D%C4%9Bv%C3%ADnem_street_in_Sm%C3%ADchov,_Prague.jpg) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) | Jiří Sedláček | 2022-05-15 15:41:16 | 50.05801, 14.403827 | `35184422304446` zone C 34 m; `35184422304447` zone C 42 m | White modern block with flat roof on the right, older pitched-roof villa beyond; shot labelled both North and South view with the same coordinates. |
| 4 | [South view of Pod Děvínem street in Smíchov, Prague.jpg](https://commons.wikimedia.org/wiki/File:South_view_of_Pod_D%C4%9Bv%C3%ADnem_street_in_Sm%C3%ADchov,_Prague.jpg) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) | Jiří Sedláček | 2022-05-15 15:40:43 | 50.05801, 14.403827 | `35184422304446` zone C 34 m; `35184422304447` zone C 42 m | See file 2: same coordinates as the North view. |
| 5 | [East view of Kroupova street in Smíchov, Prague.jpg](https://commons.wikimedia.org/wiki/File:East_view_of_Kroupova_street_in_Sm%C3%ADchov,_Prague.jpg) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) | Jiří Sedláček | 2022-05-15 15:18:50 | 50.055817, 14.39909 | `35184422304226` zone C 109 m; `35184422304287` zone C 112 m | not viewed |
| 6 | [North view 2 of Kroupova street in Smíchov, Prague.jpg](https://commons.wikimedia.org/wiki/File:North_view_2_of_Kroupova_street_in_Sm%C3%ADchov,_Prague.jpg) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) | Jiří Sedláček | 2022-05-15 15:23:20 | 50.057495, 14.399047 | `35184422304372` zone C 175 m; `35184422304396` zone C 189 m | not viewed |
| 7 | [North view of Kroupova street in Smíchov, Prague.jpg](https://commons.wikimedia.org/wiki/File:North_view_of_Kroupova_street_in_Sm%C3%ADchov,_Prague.jpg) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) | Jiří Sedláček | 2022-05-15 15:19:55 | 50.055997, 14.399083 | `35184422304226` zone C 109 m; `35184753018234` zone C 119 m | White house with grey roof behind trees; no floor count possible. |
| 8 | [East view 2 of Pod Závěrkou street in Smíchov, Prague.jpg](https://commons.wikimedia.org/wiki/File:East_view_2_of_Pod_Z%C3%A1v%C4%9Brkou_street_in_Sm%C3%ADchov,_Prague.jpg) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) | Jiří Sedláček | 2022-05-15 15:47:33 | 50.055843, 14.401115 | `35184422304290` zone C 5 m; `35184422304299` zone C 22 m | Walls and trees; one scaffolded house on the right; no front visible. |
| 9 | [North view of Pod Závěrkou street in Smíchov, Prague.jpg](https://commons.wikimedia.org/wiki/File:North_view_of_Pod_Z%C3%A1v%C4%9Brkou_street_in_Sm%C3%ADchov,_Prague.jpg) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) | Jiří Sedláček | 2022-05-15 15:53:07 | 50.054908, 14.402305 | `35185747734303` zone B 17 m; `35184422304280` zone B 19 m | Cream house with mansard dormers on the right, partly behind a fence. |

Rows 5 and 6 (East view and North view 2 of Kroupova) are about 110 to 190 m from any target and were not viewed.

## What a real match would need

- A viewing direction and a visible landmark per photo, or a photo with its own direction such as a Panoramax sequence frame.
- Dated, openly licensed frames of each street front: Na Konvářce right bend, Pod Děvínem entrance up to Kroupova, and Kroupova up to K Závěrce.
- For the 12 doubtful cadastral-levels ways in NOTES.md, one street-front photo each.

All the files above are dated 2022-05-15, so they show the street about four and a half years before today (2026-12-17).

## Stored Panoramax response (checked 2026-12-17, no network)

`streetlab-route-response.json` in the project folder (`open-data/panoramax`) holds 1,485 images (CC-BY-SA-4.0, all with a `view:azimuth`). Counting images within 30 m of any of the 104 targets whose camera heading points within 35° of the target: **2 images, both for one target**, `35184538896347` (zone A, 2,150 m, OSM `building=industrial`, way 166807515). Both are from 2026-02-27 (ids `c1fe59a1-6713-4ba0-9240-ed6b5ece9178` and `d60427e2-fa25-4dd5-813c-a12d95a8c6ae`, heading 203° and 209° against a bearing to the target of 230° and 244°, at 25 m and 19 m). That target is an industrial building with no residential front to count, and the heading is 27° to 35° off, so nothing was written to `facades.json`. No other target has a stored image that faces it.
