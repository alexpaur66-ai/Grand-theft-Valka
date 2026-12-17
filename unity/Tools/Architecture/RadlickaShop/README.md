# A hi-fi window on Radlická

The fitted corner block at Plzeňská and Radlická has an original hi-fi display in its fifth Radlická display bay. It is visible from the pavement and from the north approach on Radlická. On the south approach the existing parked car can cover the lower part of the window at driver eye height. [Corner building survey](../RadlickaCorner/README.md)

## Geographic evidence

| Item | Evidence |
| --- | --- |
| Building | OSM way 30635554, game id `35184402724386`. The fitted outline and roof levels are documented in the corner study. |
| Shop category | OSM node 2822797865 projects 2.76 m behind the chosen bay. The record first included `shop=hifi` on 25 January 2025. Its latest recorded edit was 13 November 2025. The snapshot was read on 17 December 2026. |
| Bay | The endpoints in the baked game are (−190.483, −60.705) and (−189.792, −65.161). The position of the category point supports the choice of block. The storefront placement, current tenancy and street appearance remain unverified. |
| Design | The window depth, lighting, speaker cabinets, turntable, amplifier, record sleeves and lettering are original. The letters are the generic category HI-FI. The source snapshot keeps category tags. |

[Projection evidence](evidence.json) · [Category snapshot](osm-snapshot.json) · [Source register and image searches](sources.csv) · [OpenStreetMap contributors, ODbL 1.0](https://www.openstreetmap.org/copyright)

## The display

A 1.20 m deep lining sits behind the existing glazing rails. A walnut diffusion panel and a raised equipment console frame two floor-standing speaker cabinets. The turntable, amplifier, sleeves and pendant category sign use vertex colours. Two ceiling spots and soft contact gradients are baked into the display colours. The transparent pane uses the existing shop glass material. Both display batches use the same shadow policy as the other showcases. The existing façade, piers, canopy trim and street furniture keep their original shadows.

The roof footprint matches the lining and ends 0.45 m behind the exterior wall line. The existing rain shader then removes streaks below that ceiling and behind the pane. The exterior footway stays outside the roof. No contact boxes are added for the display.

## Checks against the shipped street

| Check | Result |
| --- | --- |
| Packed changes | One opaque tile of two triangles becomes 1,538 unlit triangles and one two-triangle glass pane. The 121 other batches and the remaining façade triangles retain their original positions, normals, UVs and colours. |
| Cost | Two display batches, 32,671 additional compressed bytes in `Houses.bytes` and one roof region for the existing rain shader. Both materials use the existing shader and white texture. |
| Bounds | Display depth stays behind the pane. The next entrance pull is 2.70 m away along the wall. The 11.12 m footway past the entrance and display has a sampled 0.58 m clear corridor. |
| Visibility | Eight actual pavement and road eyes resolve the grid behind the pane to the display or lining. Glass uses alpha 61 in the pack. The north road eye has a clear sight line. |
| Rain | At the matched near view the roof removes streaks inside the window. The street outside the aperture is pixel-identical between those rain renders. |

[Measured geometry and sight lines](shop.json) · [Runtime and bake hooks](INTEGRATION.md)

[Matched daylight, moonlight and rain views](Radlicka-hi-fi.jpg) use the shipped scene in offline Vulkan. The upper pair shares one camera. The rain pair shares the camera, lighting and rainfall clock.

The [historical two-line proposal](corner.diff) records the study's first hook against `64232c9`. The installed hook also preserves entrance bays and supplies the rain footprint.
