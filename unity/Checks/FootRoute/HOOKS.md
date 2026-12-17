# Integration hooks (paste-ready, not applied)

Written against main `bff5178` (`Runtime/PragueGame.cs`, `Runtime/DrivePanel.Explore.cs`). Nothing in `Runtime/` changes in this PR. The planner works the same for the GT and the crossover: both use the same parking envelope and the same `TryExit` door landings on main.

## PragueGame.cs

Next to `WalkModel walk;` (line 109):

```diff
         WalkModel walk;
+        readonly FootRoute footRoute = new FootRoute();
+        internal FootRoute FootRoute => footRoute;
```

In `ToggleMap()` (line 604). Start a plan when the map opens on foot; before the game unpauses, say whether a live actor is standing on the next part of the route. The plan itself is not cancelled, so the hint stays when the map closes:

```diff
             if (State == Mode.Map)
             {
+                if (OnFoot && footRoute.LiveObstruction(walk) > 0)
+                    Show("Someone is in the way    /    The route waits for you");
                 if (pausedFromTitle) State = Mode.Ready;
                 else Drive();
             }
             else if (State == Mode.Driving || State == Mode.Ready)
             {
+                if (OnFoot) footRoute.Begin(walk);
                 pausedFromTitle = State == Mode.Ready;
```

In `Update()` (line 767), once per frame on foot, whatever the mode. Each call does at most about 48 leg tests (about 0.4 ms on average here, a few ms at worst on a loaded machine; see the README), restarts itself if the walker or the car moved, drops a route the walker has left, and allocates nothing:

```diff
+            if (OnFoot)
+            {
+                if (State == Mode.Map || footRoute.Planning) footRoute.Update(walk, 48);
+                if (footRoute.Count > 0) footRoute.Track(new System.Numerics.Vector2(walk.X, walk.Z));
+            }
```

Wherever the player stops walking: after a successful `walk.TryEnter()` in `ChangeSeat` (line 458) and next to `walk.Reset()` (line 368):

```diff
+            footRoute.Clear();
```

## DrivePanel.Explore.cs

After `PinPath` (line 195), the same stroke as the pin line, starting from the next point so walked legs disappear:

```csharp
        static void FootPath(FootRoute route, Rect rect, float west, float north, float scale)
        {
            if (route.Count < 2 || Event.current.type != EventType.Repaint) return;
            var original = GUI.matrix;
            try
            {
                for (int i = Mathf.Max(1, route.Next); i < route.Count; ++i)
                {
                    var a = route[i - 1]; var b = route[i];
                    // Route points are (X, Z) in district metres, the same frame as the pin line.
                    float x = (a.X - west) * scale, y = (north - a.Y) * scale;
                    float u = (b.X - west) * scale, v = (north - b.Y) * scale;
                    if (!MapStroke.Clip(rect.width, rect.height, ref x, ref y, ref u, ref v)) continue;
                    float dx = u - x, dy = v - y;
                    var p = new Vector2(rect.x + x, rect.y + y);
                    GUI.matrix = original;
                    GUIUtility.RotateAroundPivot(Mathf.Atan2(dy, dx) * Mathf.Rad2Deg, p);
                    Box(p.x - .5f, p.y - 1.25f, Mathf.Sqrt(dx * dx + dy * dy) + 1, 2.5f, Mint);
                }
            }
            finally { GUI.matrix = original; }
        }
```

Next to `if (showPin) PinPath(...)` (line 441):

```diff
             if (showPin) PinPath(game.Pin, area, view.VisibleWest, view.VisibleNorth, scale);
+            if (game.OnFoot) FootPath(game.FootRoute, area, view.VisibleWest, view.VisibleNorth, scale);
```

While `game.FootRoute.Planning`, `game.FootRoute.Progress` (0 to 1, constant time) can drive a small "Finding the way back" bar. When `Result` is `TooFar`, `StartBlocked`, `Unreachable` or `OverBudget` there are no points: keep the existing car marker only.

`FootRoute` uses `System.Numerics.Vector2`; inside `DrivePanel` the Unity `Vector2` stays as it is, because `route[i]` is only read through `.X` and `.Y`.
