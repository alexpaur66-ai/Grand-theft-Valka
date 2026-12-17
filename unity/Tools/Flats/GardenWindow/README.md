# Garden flat window box (tasks 311–313)

A planted window box on the stone sill outside the Na Konvářce garden flat's one window. Original geometry, 840 triangles. Nothing shared is changed. See [HOOKS.md](HOOKS.md) for the integration point.

## What the window shows today

The interior sits in the district (see [FlatView.cs](../../../Assets/PragueDrive/Runtime/FlatView.cs)): the street wall is clipped at local Z −0.055 and the real scene is visible through the casement. So no projected or layered exterior view is needed. `checks.py` casts 357 rays through the opening from four places in the room and records the first thing each ray hits in the installed packs (`Tools/PhotoWalk/world.py`, same pack list as the game).

| Eye (local frame) | Sky | Green within 5 m | Green 5–30 m | Built within 5 m |
| --- | --- | --- | --- | --- |
| Standing at the window (1.62 m, 1.2 m in) | 58.0 % | 0 % | 13.4 % (48 rays) | 9.5 % |
| By the turntable | 66.7 % | 0 % | 0 % | 9.5 % |
| Armchair (seated, 1.18 m) | 81.0 % | 0 % | 0 % | 9.5 % |
| Kitchen end | 79.8 % | 0 % | 0 % | 4.8 % |

"Green" means a hit on a pack or batch whose name contains Garden, Foliage, grass, Konvarce/Konvářce or Bank. "Built within 5 m" is mostly the flat's own stone sill and wall below the window.

**Finding:** from three of the four places, nothing green is visible at all; the window shows sky and distant blocks. Only when you stand at the glass does the garden below appear. There is nothing between the glass and the distant view, so the room reads as floating above the hillside rather than part of it.

## What this adds

`window_box.py` builds, in the flat's local frame (`Tools/Flats/layout.py`, HILL):

* A drip tray resting on the measured stone sill top (local Y 0.717), 1.60 m wide between the splayed reveals (inner faces −4.236 and −2.548), from Z −0.080 to −0.262: it overhangs the sill nose (−0.194) by 68 mm, carried by two steel stays fixed to the wall below the sill.
* A terracotta-coloured box 1.54 × 0.16 × 0.162 m with rim and soil.
* Three upright leafy clumps with small red and white flower heads (top ≤ local Y 1.00, 0.28 m above the sill), and six trailing strands hanging over the front.
* Leaves are four-vertex double-sided polygons, so the batch needs no texture and no alpha cut.

Colours and plant forms are generic and inferred. No source shows this window or its owners' planting; the flat and its furnishing are fictional (see `../README.md`).

The existing interior already has a fitted reveal, sill board, radiator, curtain rail and tied fabric (`../shell.py`), so this packet adds no interior surround.

## Measured result (`report.json`)

* **Masking:** the box covers 9.5–13.2 % of the window rays from the four eyes. Those rays become near green (before: 0 %). From the window itself, 30 of the 48 rays that reached the garden 5–30 m below now hit the box instead; that is the trade.
* **Fit:** 0 existing triangles enter the tray or box volumes (1 mm tolerance). Every vertex is at local Z ≤ −0.063, outward of the clip plane (−0.055), and inside the reveal.
* **Parallax:** a 0.30 m sideways head step shifts the box 10.3° against the median background (27.6 m away), so it reads as a near layer.
* **Light:** the window faces bearing 60.6°. In the afternoon, overcast and blue-hour presets the light comes from behind the house (front N·L −0.60 to −0.85) and the box is in the house's shadow; its top still receives N·L 0.31–0.80. Only the night preset lights the front directly (N·L 0.85).
* **Daylight into the room:** of the sky directions that reach through the window, the box hides 16.8 % at the interior sill, 15.2 % at the floor 1 m in and 12.0 % at the armchair seat. The flat's baked lighting was not re-run.
* **Wall print (#229 slot `hill.sofa`):** the slot is on the side wall; 0 % of its 108 window sky rays are hidden.
* **Reach:** nothing is inside the room; the nearest interaction point (reading lamp) is 1.08 m away through the wall. Outside, the lowest part is 1.27 m above the garden grass (PG01 kind 3).
* **Street:** visible from the entrance landing (eye 1.65 m at the approach point).
* **Cost:** 156 solid + 684 planting triangles, two batches.

## Reproduce

From the repository root with NumPy and Shapely:

```sh
python3 -B unity/Tools/Flats/GardenWindow/window_box.py --check
python3 -B -m unittest discover -s unity/Tools/Flats/GardenWindow
python3 -B unity/Tools/Flats/GardenWindow/window_box.py --pack /tmp/gardenwindow   # scratch PD01 pack
```

`box.obj` is the same geometry in the local frame for a quick look in any viewer.

## Not checked

* Nothing ran in Unity; no render. How the leaves look under `PragueSurface` and at dusk is unseen.
* The flat's interior light bake was not re-run, so the 12–17 % daylight loss is not in the room yet.
* Street walkers: the ground under part of the box is inside a walking obstacle and part is open grass; the 1.27 m clearance was not tested with a WalkModel walk along the wall.
* No wind or sway; the leaves are static.
