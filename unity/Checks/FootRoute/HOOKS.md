# Integration hooks (scratch diff, not applied)

Three narrow changes in `Runtime/`. None are in this PR.

`PragueGame.cs`, next to `WalkModel walk;` (line 104):

```diff
         WalkModel walk;
+        readonly FootRoute footRoute = new FootRoute();
```

When the map opens on foot (wherever `DrivePanel` is shown with `walk.Active`), and after `walk.TryEnter()` or `walk.Reset()`:

```diff
+        if (walk.Active) footRoute.Plan(walk); // once per map open, 5–550 ms
...
+        footRoute.Clear();
```

Each frame on foot, so the hint advances as the player walks (no allocation):

```diff
+        if (walk.Active && footRoute.Count > 0) footRoute.Track(new System.Numerics.Vector2(walk.X, walk.Z));
```

`DrivePanel.Explore.cs`, next to `PinPath` (line 195), draw the points the same way as the pin line:

```diff
+        static void FootPath(FootRoute route, Rect rect, float west, float north, float scale)
+        {
+            if (route.Count < 2 || Event.current.type != EventType.Repaint) return;
+            // same body as PinPath, with route[i-1], route[i] in place of line[i-1], line[i]
+            // starting from i = Math.Max(1, route.Next) so passed legs disappear
+        }
```

When `footRoute.Result != FootRouteResult.Found`, keep the existing GT marker only.
