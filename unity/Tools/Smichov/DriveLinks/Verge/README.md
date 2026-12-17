# Masonry verges on the Kesnerka link

Two low, battered masonry walls follow the south bank where Franty Kocourka turns into Pod Kesnerkou. Stations 110.5–138 m use the left side of the mapped direction of travel. Stations 174–194 m use the right side after the bend. The two existing tight house shoulders, the junction apron and the open continuation toward the west arm have no new wall.

The original plan and [road profile](../README.md) provide the alignment. The PG01 heights determine the buried footing, exposed stone and coping. The walls follow the continuous bank grade. Stone colour, block size, verge treatment and wall layout are estimates. The generator reuses the existing plaster-grain and granite textures for the staggered relief and coping. No new material asset is needed.

## Bake hooks

- Append `contacts()` after the previous ground contacts in `street.py`. The 24 rectangles describe the stone footprint.
- After writing PG01, append `meshes(ground)` to the street render batches. Pass the same `HillGarage.ground.Ground` reader to the mesh and camera-top functions.
- Append `camera_tops(ground)` to the camera-top table. Each row uses the corresponding PG01 footprint and the highest point on that bay's coping, rounded up to a millimetre.

## Checks

```sh
python3 -B unity/Tools/Smichov/DriveLinks/Verge/build.py --ground /tmp/preview/Ground.bytes --out /tmp/verge.bytes
python3 -B unity/Tools/Smichov/DriveLinks/Verge/check.py /tmp/preview/Ground.bytes --camera-tops /tmp/preview/CameraTops.csv --street /tmp/preview/Street.bytes
```

Omit `--camera-tops` or `--street` when the corresponding packs are still being prepared. The check validates deterministic geometry, winding, foliage and furniture contact clearance, buried toes, wheel and pedestrian clearance and the camera heights. The road replay in [DriveLinks](../README.md) uses the same PG01 file.
