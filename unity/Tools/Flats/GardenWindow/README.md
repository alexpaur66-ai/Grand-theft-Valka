# Garden flat window box

[Compare the planting from the bedroom, window and landing](../../../../docs/unity/Na-Konvarce-window-box.jpg)

A planted window box on the stone sill of the playable Na Konvářce garden flat. The production district loads it in two opaque batches. See [the integration notes](HOOKS.md).

## View before planting

The interior sits in the district. The street wall is clipped at local Z −0.055 and the scene is visible through the casement. `checks.py` casts 357 rays through the opening from four places in the room, then compares the first hit in the district with the added planter. [FlatView.cs](../../../Assets/PragueDrive/Runtime/FlatView.cs)

| Eye (local frame) | Sky | Green within 5 m | Green 5–30 m | Built within 5 m |
| --- | --- | --- | --- | --- |
| Standing at the window (1.62 m, 1.2 m in) | 58.0 % | 0 % | 13.4 % (48 rays) | 9.5 % |
| By the turntable | 66.7 % | 0 % | 0 % | 9.5 % |
| Armchair (seated, 1.18 m) | 81.0 % | 0 % | 0 % | 9.5 % |
| Kitchen end | 79.8 % | 0 % | 0 % | 4.8 % |

"Green" means a hit on a pack or batch whose name contains Garden, Foliage, grass, Konvarce/Konvářce or Bank. "Built within 5 m" is mostly the flat's own stone sill and wall below the window.

The garden below is visible near the casement. From the turntable, armchair and kitchen, the unplanted view is mostly sky and distant blocks.

## Geometry

`window_box.py` builds the following in the Hill flat's local frame.

* A 1.60 m drip tray on the measured stone sill at local Y 0.717. Its front overhangs the sill nose by 68 mm. The steel stays attach at local Z −0.009, the measured masonry face below the sill.
* A 1.54 × 0.16 × 0.162 m terracotta planter with a solid base and 9 mm walls. The open top exposes a soil surface at Y 0.884, 13 mm below the lip at Y 0.897.
* Three clumps with red and white flowers and six trailing strands. The flowers extend about 0.30 m above the sill. Each flowering and trailing stem starts in the soil.
* Four-vertex leaf cards with opposite-facing triangles. Both batches use vertex colours and ordinary opaque shading.

Colours and plant forms are generic and inferred. No source shows this window or its owners' planting; the flat and its furnishing are fictional (see `../README.md`).

The existing interior already has a fitted reveal, sill board, radiator, curtain rail and tied fabric (`../shell.py`), so this packet adds no interior surround.

## Measured views

* The planter occupies 10.4–13.2% of the window samples from the four room eyes. The report measures plant hits and clay hits separately.
* Of 153 soil samples, 83 are visible from directly above, 73 when standing by the window and 33 from the bedroom doorway. From the entrance landing, the 1.65 m walking eye sees the clay front and planting. That eye sits below the rim.
* The tray and planter clear the existing façade within the 1 mm check tolerance. Below the stone sill, the stays reach their measured mounting plane. Above it, the planter sits outward of the cutaway. The lowest hardware is about 1.28 m above the garden grass.
* A 0.30 m sideways head step shifts the box 10.27° relative to the median background at 27.0 m.
* The front is in the house's shadow in the afternoon, overcast and blue-hour presets. In the night preset the light reaches the front directly (N·L 0.85).
* The planter masks 18.1% of the sampled sky directions at the interior sill, 15.8% at the floor 1 m in and 12.7% at the armchair seat. The room's baked daylight integrates the aperture at the façade plane. Its baked weights and the side-wall print's 108 sampled sky rays are unchanged.
* The bake contains 138 planter and support triangles and 816 planting triangles. [Full measurements](report.json)

## Reproduce

From the repository root with NumPy and Shapely:

```sh
python3 -B unity/Tools/Flats/GardenWindow/window_box.py --check
python3 -B -m unittest discover -s unity/Tools/Flats/GardenWindow
python3 -B unity/Tools/Flats/GardenWindow/window_box.py --pack /tmp/gardenwindow   # scratch PD01 pack
```

`box.obj` is the same geometry in the local frame for a quick look in any viewer.

The visual checks used matched offline Vulkan views from the live district and room packs in daylight. The separate Hill room bake reproduces the installed geometry and light-transfer data byte for byte. Unity Editor and native player checks remain pending.
