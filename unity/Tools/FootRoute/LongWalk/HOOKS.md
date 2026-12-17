# LongWalk hooks

Base: main `64232c9`. Nothing here is applied. The hook was tried in a scratch copy of `unity/Assets/PragueDrive` and `unity/Checks/FootRoute`; the unchanged FootRoute check passed there (`PASS  FootRoute`). `DrivePanel.WalkBack.cs` is Unity-only code and was not compiled.

## 1. Add the planner

Copy `LongWalk.cs` to `unity/Assets/PragueDrive/FootRoute/LongWalk.cs` and let Unity create its `.meta`. It uses `FootRoute`, `WalkModel` (internal probes in `WalkProbe.cs`) and `FreeDriveMap` from the same assembly. No other dependency.

## 2. Guide and map

`hooks.diff` is a zero-context patch for `FootRoute/WalkBackGuide.cs` and `Runtime/DrivePanel.WalkBack.cs`. From the repository root:

```sh
git apply --unidiff-zero --check unity/Tools/FootRoute/LongWalk/hooks.diff
git apply --unidiff-zero unity/Tools/FootRoute/LongWalk/hooks.diff
git diff --check
```

What it does:

- `WalkBackGuide` keeps one `LongWalk` beside its `FootRoute`. When `FootRoute` reports `TooFar`, the same frame slices (16 leg tests, 1 ms walking, 2 ms on the paused map) go to `LongWalk`. The direct planner is still updated first every frame. It retries after each 1 m step, so it takes over by itself as soon as its own window fits; `LongWalk` is then cleared. Short routes never touch `LongWalk`.
- `Planning` includes a long plan, so the existing progress bar and "Finding a walking route…" show while it runs.
- `DrivePanel` shows the staged line in the same mint stroke and four new status texts: "Long walk. Follow the mint line." (Staged), "Head along the line, then ask again." (Partial), "No walking link found. Follow P." (Exhausted), and the existing "Too far to route. Follow P." for every other result.

## 3. Crossings (optional)

`new LongWalk()` in the hook has no crossing list, so every asphalt leg costs 3× a footway metre. To prefer the mapped crossings, pass their points: `new LongWalk(crossings)` with X east and Y north in game metres. The check reads them from `unity/Tools/Smichov/data/crossings.csv` (13 rows, columns `x`, `z`). That file is a tool input, not a game resource, so moving it into `Resources` is your call.

## 4. Player check

On Windows: park at Anděl, take the tram or walk to the garden flat, open the map and request the walk back. Expect the progress bar for tens of seconds (see README), then a mint line; walk it to within 320 m and see the line switch to the precise route and the **F** prompt at a door. Also try: clearing the request mid-plan, switching car during the walk, and a walk from inside the hill garage.
