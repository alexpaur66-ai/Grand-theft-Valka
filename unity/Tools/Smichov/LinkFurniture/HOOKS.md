# Integrating the link furniture

Base: main `64232c9`. Depends on #248 (or its corrected version) landing first, with the link paved and the hillside cut baked. Nothing here edits a shared file; the steps below are for the integrator.

1. **Point the fixture at the real alignment.** Once `unity/Tools/Smichov/DriveLinks/link-path.csv` and `link.json` are on main, either pass those paths to `read_path()` / `read_json()`, or refresh the copies. If the corrected alignment moves the centreline, rerun `python3 link_furniture.py` and review `placements.json`.
2. **Use the production ground and exclusions at bake time.** In `fixtures.py`, after `self.lighting()` in the bake, add:

   ```python
   sys.path.insert(0, str(Path(__file__).parent / 'LinkFurniture'))
   import link_furniture as lf
   path, junction, zones, evidence, lamps, _ = lf.default_inputs()
   zones += [('verge_wall', i, poly) for i, poly in enumerate(VERGE_WALLS)]      # your fitted walls
   zones += [('fitted_house', i, poly.buffer(lf.HOUSE_RESERVE)) for i, poly in enumerate(FITTED_HOUSES)]
   ground = GROUND_TWIN    # anything with sample(x, z) -> y or None, on the cut ground
   for p in lf.plan(path, junction, ground, zones, evidence, lamps).placed:
       self.mesh.origin(p['x'], p['y'], p['z'], p['yaw'], self.path.project(Point(p['x'], p['z'])))
       if p['kind'] == 'hill_lamp':
           self.mesh.lamp(hill=True)
           self.collision(.147, .147)
       else:
           self.mesh.bin()
           self.collision(.234, .234)
   ```

   `p['y']` already includes the 0.14 m kerb when the ground is `LinkGround`; if your ground twin samples the pavement top, drop that offset (`LinkGround(path, curb=0)`).
3. **Lights.** The nine lamps add sources to the eight shared active light slots. Decide whether they take slots or stay emissive only.
4. **Rebuild** `Fixtures.bytes` and then `street.py` so the new boxes reach the driving surface data, then drive the link both ways in both cars and walk past the stop.

## What to verify

- The walking line width (1.3 m) and the furniture strip (1.1 m) are estimates. If the fitted verge walls sit closer than 4.85 m from the centreline, shrink `STRIP` or pass the walls as exclusions; the planner then reports the stations it cannot fill instead of moving a lamp onto the walking line.
- Door and drive corridors are inferred from the outlines. Replace them with the fitted houses' real doors when those exist.
- Station 272 stays dark because the stop is mapped `lit=no`. Remove `UNLIT_GAP` if that reading is too strict.
