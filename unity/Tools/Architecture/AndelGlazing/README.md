# AndelGlazing: a deep bookshop window on Stroupežnického (tasks 488–490)

![Before and after, on foot 2.6 m out and from 9 m out, day and simplified dusk](views.jpg)

`views.jpg` is an offline software raster from `render.py`: this house only, the real `FacadeBays.png` atlas on painted panes, vertex colours elsewhere, no shadows, fog, reflections or production shader. The dusk row keeps both the old painted pane and the new lit batch at full brightness, so it does not show the blue-hour shader. Not a Unity frame.

## Which window and why

The packet asked for one high-visibility window with an empty or flat treatment at the Anděl junction or on the [#307 frontage](../AndelFronts/README.md).

- The Zlatý Anděl ground floor (`andel.mjs`, `andel-bays.json`) already has 1.3–2.6 m deep rooms, window displays, columns and lit soffits in every shop bay. None is flat.
- On the shipped Stroupežnického front (`AndelFronts/streetfront.py`, building `35184402724390`, OSM way 30635558) every display window is a **flat painted pane 0.28 m behind the wall**: one `FacadeBays` quad per half window, with no room behind it.
- The chosen window is the module at **U 17.40–19.77 m on wall edge 15**, the northernmost display window of that front. It is the first shop window of the front that you reach when you walk south from Anděl, and it sits beside the bookshop door. The bake already paints the KNIHY shop tile on it because of that door.

## Evidence

| What | Source | Status |
| --- | --- | --- |
| A bookshop beside this window | OSM node 8869309548, `shop=books`, version 7, last edited 2026-06-03T13:29:50Z, read from api.openstreetmap.org on 2026-12-17. Only the category tag is kept (`target.json`). © OpenStreetMap contributors, ODbL 1.0 | mapped category; the point is 3.56 m from the wall, so the door position is approximate (#307) |
| Wall, module and glass positions | the shipped bake: `streetfront.py` modules from the OSM outline | as shipped |
| Room depth 0.95 m, shelves, table, books, lights, lettering size | none | **design values, not measured** |
| Appearance of the real window | none: no photo of this window was found or compared | **unverified** |

No photo, texture, logo or real shop sign is used. The lettering is the category word KNIHY in the same stroke style as the hotel lettering on this front. It makes no claim about the shop's name. Book colours are an original muted palette.

## What it builds

Behind the existing glass line (U 17.645–19.527, sill 2.18 m, head 4.32 m in the game frame):

- glass in the same plane, split at the kept centre mullion (`ShopGlass`, the tint of the existing showcases);
- a 0.95 m room: back lining with two baked downlights in a 16×6 vertex grid, side returns, ceiling and timber floor (`Showcase`, unlit with baked light, as the other showcase windows in the bake);
- three shelves with 111 book spines and a low table with 12 standing or stacked books;
- 22 gilt strokes spelling KNIHY on the glass, 4 mm in front of it and still 0.28 m behind the wall face (`FacadeLime`).

Measured on the house bake (`results.json`, `measure.py`):

| Batch | Before | After | Change |
| --- | ---: | ---: | ---: |
| FacadeBays | 1,166 | 1,162 | -4 |
| FacadeLime | 6,800 | 6,844 | +44 |
| ShopGlass | 0 | 4 | +4 |
| Showcase | 0 | 1,268 | +1,268 |

- All 2,632 new vertices lie inside the building footprint, from 1.230 m to 0.276 m behind the wall face. The window's walls, doors and contacts are unchanged.
- The house sits in zone (0, 0) of `Houses.bytes`, which already draws `ShopGlass` and `Showcase`. A full scratch rebake keeps **124 batches** (no new material pass). The pack grows by 1,312 triangles and 21,429 bytes (8,419,573 → 8,441,002 B).
- Evening light is baked into the `Showcase` vertex colours, so the room looks the same day and night, like the other showcases. It does not switch with the time of day.

## Run

```sh
python3 -B -m unittest discover -s unity/Tools/Architecture/AndelGlazing -p 'test_*.py'
python3 unity/Tools/Architecture/AndelGlazing/install.py                 # dry run
python3 unity/Tools/Architecture/AndelGlazing/install.py --apply         # edits AndelFronts/streetfront.py
python3 unity/Tools/Smichov/buildings.py --mesh-only                       # rebake Houses.bytes (needs scipy)
# Before/after evidence, from a clean checkout and an installed one:
python3 unity/Tools/Architecture/AndelGlazing/measure.py --before <clean> --after <installed> [--write]
python3 unity/Tools/Architecture/AndelGlazing/render.py  --before <clean> --after <installed>
```

`install.py` makes two anchored edits in `AndelFronts/streetfront.py`: an import, and a guard around the flat-pane loop in `shopfront()` that lets `bookwindow.claim()` build this one module. Each anchor must match exactly once, a second run and CRLF are refused, and the dry run writes nothing. Expected result after `--apply` and the rebake: `Houses.bytes` 124 batches, 563,605 triangles, 8,441,002 bytes; the AndelFronts tests still pass.

## Still needed

- Not run: Unity editor or player; the production shader on these batches.
- No photograph of the real window was compared. Everything visible inside is a design placeholder.
- The centre mullion crosses the middle letter of KNIHY from straight on.
- The room's north side is 0.24 m inside the notch wall on edge 16. That wall is a single face, so the room relies on it being drawn (it is, in the shipped bake).
- Possible issue outside this packet: `streetfront.hotel_lettering()` lays glyphs out by increasing wall U, which runs right to left for someone facing the wall. The same layout made KNIHY read mirrored in `render.py` until it was reversed here. HOTEL may read mirrored in game. Not rendered or checked.
