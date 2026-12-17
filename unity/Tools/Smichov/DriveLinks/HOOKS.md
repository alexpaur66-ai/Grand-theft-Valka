# Return street bake order

Run at the repository root with the normal Smíchov build dependencies. The street bake regenerates PG01, the matching Street render batches and overhangs. Camera tops, the distant façades and the road mask read the updated geometry or polygons. SouthCourt projects parking paint onto the live asphalt and sorts complete triangles by vertex index for stable output across changes to distant streets.

```sh
S=unity/Tools/Smichov
R=unity/Assets/PragueDrive/Resources/Smichov
python3 -B "$S/DriveLinks/link.py" --check
python3 -B "$S/street.py"
python3 -B "$S/LinkFurniture/link_furniture.py"
python3 -B "$S/fixtures.py"
python3 -B "$S/street.py"
python3 -B "$S/Konvarce/layer.py"
python3 -B "$S/SouthCourt/court.py" --pack
python3 -B unity/Tools/Architecture/distance.py --linked
python3 -B "$S/lightmap.py"
python3 -B "$S/grading.py" --check-fit
python3 -B "$S/check_route_heights.py"
python3 -B "$S/DriveLinks/Verge/check.py" "$R/Ground.bytes" --camera-tops "$R/CameraTops.csv" --street "$R/Street.bytes"
python3 -B "$S/foliage.py" --check-ground
python3 -B unity/Tools/Architecture/distance_return_check.py
python3 -B -m unittest discover -s "$S/DriveLinks"
dotnet run -c Release --project "$S/DriveLinks/Replay"
```

## Coupled inputs

- `surfaces.district()` reconstructs the pre-link shapes. The playable `make_layers()` adds `DriveLinks.corridor` before triangulation. Only the two 192 m tiles beginning at (−240, −1392) and (−48, −1392) need the new cells. Both sides of each subdivision share the same knots. Keep the ordinary 6 m and 12 m grid elsewhere.
- `grading.control_mesh()` regenerates the historical district spline input from source polygons without local extensions. Keep `road-grade.csv` fixed for this extension. `geometry.elevation()` applies the local bank fit from `DriveLinks/terrain.py` after the existing grades. It uses [link-path.csv](link-path.csv) and the pinned approach grades. The separate production checks read the complete final mesh.
- `DriveLinks.link.original_ground()` rebuilds the two former study tiles using `district_elevation()` and the regular grid. This keeps the survey independent of the new cut, including the stub heights used to align the lidar. The old horizontal-plan checksum is checked alongside the current one.
- `street.obstacles()` keeps the original 12,931 rows, then appends 24 verge-wall rectangles and the 10 [lamp and bin contacts](../LinkFurniture/HOOKS.md). `Konvarce/layer.py` adds matching camera heights after the 113 previous rows. The existing vehicle, ramp, porch, garage and recycling contacts retain their order. The planting uses the existing bark and leaf materials in geographically grouped Street batches.
- The mapped one-way path runs from Franty Kocourka to Pod Kesnerkou. The path and original OSM identifiers live under `DriveLinks`. The old extract remains the baseline for the gap survey. No background traffic lanes are added by this bake.
