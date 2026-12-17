# Rebuilding furniture on the fitted return street

The [street bake](../DriveLinks/HOOKS.md) supplies the finished asphalt and both verges. For a placement-only change, begin with the installed ground. After changing the alignment or terrain, first run `street.py` to refresh the wheel surfaces.

```sh
S=unity/Tools/Smichov
python3 -B "$S/LinkFurniture/link_furniture.py"
python3 -B "$S/fixtures.py"
python3 -B "$S/street.py"
python3 -B "$S/lightmap.py"
python3 -B "$S/LinkFurniture/link_furniture.py" --check
python3 -B -m unittest discover -s "$S/LinkFurniture" -v
python3 -B "$S/check_route_heights.py"
dotnet run -c Release --project unity/Checks/Atmosphere
dotnet run -c Release --project "$S/DriveLinks/Replay"
```

The planner samples PG01 for footing heights. It regenerates the earlier district contacts directly from `street.obstacles(link_furniture=False)` so a previous installation cannot reject its own posts. The original 442 fixtures retain their order in `data/fixture-collisions.json`. The 10 additional rows in `placements.json` follow the masonry walls at PG01 index 12,955. Review the contact digest if a position changes. No pavement or road triangle moves when adding fixtures.

`fixtures.py` includes four final material batches in `Fixtures.bytes`. The existing unlit lens colour registers with `LampField`. The atmosphere check exercises the real light selector and the neighbouring terminal and entrance lights. The street mask uses the same ten footprints to bake contact shading. Full simulation replays drive and walk the route, then approach each fixture from the footway and return.

The historic files under `fixture/` record the initial design input. The current generator reads the live alignment from `DriveLinks/`. No external request is needed.
