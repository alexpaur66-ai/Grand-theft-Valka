# Integrating the link (for the integrator)

Nothing here is applied. Each step touches shared data or bakes.

1. **Road data.** Add the link as an extension the way `Terminal` does: a feature list with `name`, `detail: residential`, `oneway: true`, `onewayTag: yes` and the `xz` points of `link-path.csv` (every 2 m, first and last points equal to the game stub ends). Give the junction disc at node 26781914 (−154.94, −1331.26), radius 6 m, as an apron like `south_court_apron()` in `surfaces.py`. Use half width 2.45 m, not `width()`.
2. **Terrain.** The link needs the hill lowered along it by up to 10.26 m (`link.json → profiles.lidar.above_shipped_ground_m`). Without that the road is buried in the rendered hill. Either cut the hill to the link heights over a shoulder (the street bake's 1.38 m shoulder is not enough for a 10 m cut; banks would be needed, see `Banks.md`) or refit the hill to lidar in that area. This is the expensive part and changes `Ground.bytes`, the hill, foliage, gardens and lightmaps.
3. **Rebake** in the README order from `street.py`. Then check that no foliage, garden, fixture or Fleet layer places anything on the link, and rerun:
   - `dotnet run -c Release --project unity/Tools/Smichov/DriveLinks/Replay -- unity/Assets/PragueDrive/Resources/Smichov/Ground.bytes`
   - `unity/Checks/SideStreets` (dry and `--wet`), `Route`, `Navigation`, `StreetNames`, `Traffic`.
4. **Names and guidance.** `Streets.txt` will need Franty Kocourka and Pod Kesnerkou spans for the new part. Traffic lanes are not proposed; this is a destination-only street.

If the terrain cut is not wanted, the honest smaller fix is to mark the Franty Kocourka stub as a dead end at its crossing (for example a kerb and bollards at (−9.56, −1357.52)) so it stops looking like a through road. That is not prototyped here.
