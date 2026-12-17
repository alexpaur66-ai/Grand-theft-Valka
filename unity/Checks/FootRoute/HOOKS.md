# Walking return integration

[PragueGame.WalkBack.cs](../../Assets/PragueDrive/Runtime/PragueGame.WalkBack.cs) manages the map request and uses [WalkBackGuide](../../Assets/PragueDrive/FootRoute/WalkBackGuide.cs) to run the planner in short slices. The [dashboard partial](../../Assets/PragueDrive/Runtime/DrivePanel.WalkBack.cs) draws the same route in Explore and on the walking HUD. Click the green **P** marker or choose **Walk Back to Car** in Explore. **Home** on the map toggles the guide.

The return request clears the previous destination. Selecting a valid map pin, clearing the destination, changing vehicles, recovering, travelling or getting in clears the return route. Resuming from the map preserves it. Transit, photo mode and indoor visits clear it. The guide requires the active person to be the outdoor `WalkModel`. Interiors that supply their own pedestrian automatically fail that check. An interior that keeps the outdoor walker can call `CancelWalkBack()` at its entry point.

The planner tests static contacts and usable door passages. During a walk, the guide checks the next seven metres for traffic and pedestrians and changes the HUD cue while they are in the way. They can move out again without replacing the route. If no route can be found within the search limits, use the existing **P** compass marker and look for the normal **F** prompt at a clear door.
