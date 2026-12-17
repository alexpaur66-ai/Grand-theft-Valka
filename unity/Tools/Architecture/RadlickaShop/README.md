# A hi-fi window on Radlická (tasks 332–334)

Task: [issue #7, 323–343](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7795942345). One display bay of the corner block at the Plzeňská / Radlická bend (OSM way 30635554, game id `35184402724386`, the [#253](https://github.com/alexpaur66-ai/Grand-theft-Valka/pull/253) street shell from [RadlickaCorner](../RadlickaCorner/README.md)) gets clear glass and a lit, 1.20 m deep window scene in place of the flat atlas shop tile. Base: main `64232c9`. Nothing shared is edited. [INTEGRATION.md](INTEGRATION.md) has the two-line hook as a zero-context diff.

## Evidence

| Item | Status | Value | Source |
| --- | --- | --- | --- |
| Which bay | measured in the game frame | Radlická run, fifth display bay from the corner, U 22.713–27.221 m, ends (−190.483, −60.705) → (−189.792, −65.161). No door is modelled in it. | production bake, [evidence.json](evidence.json) |
| What is behind it | mapped | OSM node 2822797865, `shop=hifi`, 2.76 m behind that bay, the only shop point behind it. Tagged `shop=hifi` from node v2 (2025-01-25); last edited v5 (2025-11-13). Read 2026-12-17. | [osm-snapshot.json](osm-snapshot.json), [sources.csv](sources.csv) |
| Other points on the block | mapped | nails beauty shop behind the second Radlická bay, juice bar behind the first, a bank behind the last Plzeňská bay, two restaurants deeper inside | [evidence.json](evidence.json) |
| Window layout, props, lighting, colours | **original design** | nothing seen | — |
| Street view | **not found** | Panoramax: 0 pictures in the box; Commons: HTTP 429 | [sources.csv](sources.csv) |

An OSM point inside a unit says what is mapped there, not where its window is or what it looks like. The hi-fi point lands behind this bay by projection only. Nothing here says the shop is still there or that its window looks like this. The snapshot keeps category tags only: names, brands, operators, addresses, phone numbers, e-mail, websites and editor accounts are left out on purpose. No logo, brand, photograph or tenant name is used anywhere.

The category word **HI-FI** is drawn because OSM maps `shop=hifi` there. It is a generic category, the same kind of word as the existing OPTIKA or PASÁŽ fascias, in raised block letters made of boxes, no font or texture.

## The scene

[shop.py](shop.py) draws, in the bay frame of `corner.storefront` (all original, vertex-coloured, no texture):

* one clear `ShopGlass` pane on the existing recessed glass line (d = −0.45 m), replacing the opaque `('shop', 23)` tile; the plinth, sill, transom, clerestory, jamb rails and the two glazing bars stay as they are;
* a lining box 4.40 × 2.34 × 1.20 m (light walls and ceiling, darker platform), with light baked into the vertices from two ceiling spots, as the Anděl display cases do;
* two floor-standing speakers 1.00 m tall with three drivers each, on four small feet;
* a 1.40 m oak console with a record player (platter, label, arm) and an amplifier with an amber window and two knobs;
* three dark fabric wall panels, a dark band with **HI-FI** in 0.24 m raised letters, and a ceiling track with two spot cans.

Materials are the generator's existing display batches: `Showcase` (unlit, vertex colour) and `ShopGlass` (glass, alpha 61).

## Measured ([shop.json](shop.json))

| Check | Result |
| --- | --- |
| Triangles | 686 added (684 `Showcase`, 2 `ShopGlass`), 2 removed (the shop tile). Building 11,406 → 12,090. 651 vertices, about 31.7 KB in the pack. |
| Loading | The pack zone (−1, 0) holds 9 houses with `FacadeBays`, `FacadeLime`, `RoofTile` today. The scene adds two meshes there (`Showcase`, `ShopGlass`), so two more draws when that zone is drawn. |
| Bounds | U 22.713–27.221 (inside the bay), y 3.579–5.919 (sill to transom), d −1.65 to −0.45. Nothing in front of the glass line: 0.00 m protrusion. |
| Inside the volume | 0 existing building faces inside the display box |
| Coincident faces | 0 same-facing coplanar overlaps in the scene or against the building. 26 opposite-facing contacts, all hidden inside the scene (letter joints, track and spot cans). |
| Through the glass | From six pavement eyes (1.60 m above a 0.14 m footway, 1.5–3.0 m from the wall, up to 8 m along it) every ray through a 15 × 9 grid on the glass lands on the display (64–83 %) or its lining (17–36 %). 0 misses, 0 back faces, 0 other building faces. The two glazing bars and jamb rails cover 13 % of the grid at 4 m and 27 % at 8 m along the street. |
| Pavement and doors | No new geometry outside the wall. Nearest pull of the next entrance (bay U 17.654–22.163) is 2.70 m away. Nearest collision box to this wall line is a parked car 3.36 m out. No sight line crosses a collision box. |
| Sign | Letters 0.24 m: 4.6° from 3 m, 2.3° from 6 m, 1.4° from 10 m. Weber contrast of the baked letter colour against its band 11.4; band against the lining −0.89. |

The eyes up to 3.0 m from the wall are assumed to be on the pavement because the nearest parked car starts 3.36 m out; the footway width was not measured.

## Commands

```sh
python3 unity/Tools/Architecture/RadlickaShop/check_shop.py --check     # shop.json current, prints OK
python3 unity/Tools/Architecture/RadlickaShop/evidence.py --check       # evidence.json current
python3 -I -m unittest discover -s unity/Tools/Architecture/RadlickaShop -p 'test_*.py'
python3 unity/Tools/metadata.py
```

They need the generator's dependencies (numpy, shapely 2, Pillow). `osm-snapshot.json` is offline; nothing here uses the network.

## Not checked

* Nothing ran in Unity and nothing was rendered. The look of the unlit scene at noon against the lit street, and of the glass tint at night, needs a player or editor view.
* The real window, its depth and its contents are unknown. All props, sizes and colours are estimates.
* Whether the shop is still there: the newest OSM edit is 2025-11-13.
* The footway width and the eye height are estimates.
