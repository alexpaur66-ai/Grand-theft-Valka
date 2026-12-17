# Na Knížecí waiting group runtime hooks

- `domovy_stop.py` writes `Crowd/DomovyStop.csv` beside `Crowd/Promenades.csv`. Existing resident indices remain stable. The three extra rows occupy the tail of the resident and contact arrays. A missing group resource falls back to the ordinary crowd.
- `StreetCrowd` steps the promenade first. `DomovyWaiting` reads the local resident positions and velocities, advances its small waiting schedule and calls `StreetLife.Resident.StepWaiting` for the three actors. Only residents with a route passing within 38 m of the group are indexed. Those within 30 m of its centre contribute to the shared-path gates. The buffers are allocated once.
- `StepWaiting` uses the existing pedestrian refuge, body suppression and contact logic. `WalkModel` already holds the same live `Boxes` array. The GT and crossover keep their shared pedestrian avoidance behavior. Traffic lanes, tram blocks and the vehicle collision tables are unchanged.
- `Stride`, `PavementGait`, `CrowdAttention` and `Umbrellas` use the shared resident poses. The extra actors add three entries to the existing render and contact buffers. Cloth, canopy materials and meshes come from the existing wardrobe.
- `PragueGame` passes its live lens as the last parameter of `StreetCrowd.Step`. The transfer point must stay outside the conservative camera projection for 0.35 simulated seconds. A player within 6 m of the stair mouth holds a transfer. The crowd reset also resets the waiting schedule and its view timer.

The [replay](README.md#checks-and-scope) uses the shipping CSV, real resident updates, walking and driving models and animation math. Recheck after changing the promenade, obstacle boxes, E2 approach or stairhead.
