# Vltava GT wheel clearance

[Compare the GT at full lock and see the undertray cross-section](../../../docs/unity/Vltava-GT-wheel-wells.jpg). The exterior views are offline Vulkan renders with the production geometry and shaders.

The GT now uses the fitted wheel liners, undertray and cabin trim in the browser model and the Unity vehicle pack. The steel body silhouette, fender lips, enamel, chrome, glass, wheels, steering and suspension settings retain their existing geometry and behavior.

The front liner moves 103 mm inboard to an outer face at 479.5 mm from center. The arch liner joins it and rises 20 mm toward the inner edge. The full-length undertray is now 960 mm wide. The sill floor and the end pans keep their existing dimensions. The rear interior side panel ends at the rear liner. The baked cabin tub keeps the existing central width and narrows to a 452 mm front half-width and 555 mm rear half-width within the wheel wells.

## Measured fit

[Wells/wells.json](Wells/wells.json) compares byte-exact bakes of the original and fitted source. Every measurement uses the shipped tire profile and the same set of poses. Clearance is the signed distance from a sampled body surface to the revolved tire profile.

| Measurement | Original GT | Fitted GT |
| --- | ---: | ---: |
| Largest drawn front wheel angle without new contact, at rest | 10.9° | At least 45° |
| Largest drawn front wheel angle without new contact, at the 58 mm stop | 12.5° | At least 45° |
| Overlaps at rest | 37 mm front, 89 mm rear | None sampled |
| Worst gap in the 180-pose production grid | −57.3 mm | +1.5 mm |
| Overlapping poses in the grid | 120 | 0 |
| Worst gap in 1,455 production ticks | −60.1 mm | −0.011 mm |
| Overlapping production ticks | 202 | 1 |
| Upper tread beneath the body at full lock and the stop, outer / inner | 87.1% / 83.1% | 87.1% / 83.1% |

The 10.9° original reading includes the undertray. The original car already had two body parts inside the tires at rest. Only those original triangles are omitted from its steering and movement measurements, and their depths are reported separately. The fitted measurements count all reachable opaque body surfaces. The 45° measurement is the search limit. The game still turns the outer front wheel about 36.5° and the inner one about 43.5° at full lock.

The smallest fitted production gap in the grid occurs at the front arch lip, at full lock and full compression. The one touching production tick occurs going down the 150 mm lip at 20° and 5 km/h. The residual is small relative to the 5 mm profile bins and the 12 mm body sampling, so treat it as contact at measurement precision. A 6 mm recheck at both limiting poses gives +1.517 mm and −0.011 mm. At full lock the outer body still leaves roughly 13–17% of the upper tread exposed as the tire swings outward. The 93 mm bump-rubber prototype can still enter the arch. Production retains its 58 mm stop.

The Unity bake keeps 36 batches and increases the total from 77,497 to 77,541 triangles. Only three trim batches change. The door cards retain their area, each door retains its hinge and tested swing envelope, and the windshield and wiper inputs are byte-identical. The complete doors retain at least 173 mm of sampled wheel clearance across the 0–60° swing and the tested steering and height extremes.

## Reproduce

    dotnet run -c Release --project unity/Tools/WheelClearance/Poses -- /tmp/gt-poses.csv
    python3 -I unity/Tools/WheelClearance/report.py --check
    python3 -I unity/Tools/WheelClearance/Wells/wells.py --check
    python3 -I -m unittest discover -s unity/Tools/WheelClearance -p 'test_*.py'
    python3 -I -m unittest discover -s unity/Tools/WheelClearance/Wells -p 'test_*.py'

The Python bakes use NumPy, the PlayerCar dependencies, Playwright, Chromium and the project's Node dependencies. Set `CHROMIUM` or `GT_NODE_MODULES` if these are installed outside their default locations. `report.py` measures the installed GT and writes [results.json](results.json) and [envelope.csv](envelope.csv) when run without `--check`. `wells.py` restores the original source in a small scratch copy, verifies the original pack's recorded hash and rebakes the fitted source to compare with the installed pack. It uses the committed `poses.csv`, consisting of the most compressed, most drooped and most steered-while-compressed ticks from production and prototype replays at 240 Hz. A local replay matched all recorded geometry fields. Four ties between otherwise identical rows selected the next 240 Hz timestamp.

[Wells/wells.diff](Wells/wells.diff) is a forward, zero-context patch for the original source. Check it there with `git apply --unidiff-zero --check unity/Tools/WheelClearance/Wells/wells.diff`. Omit `--check` to apply. To review the reverse from the fitted tree, use `git apply --unidiff-zero --reverse --check unity/Tools/WheelClearance/Wells/wells.diff`. The [anchored recipe](Wells/apply_wells.py) verifies the source text when reconstructing either version in scratch.

The measurements reproduce the transforms used by `GtView.Place`, with independent wheel steering and a body lean around the 508 mm pivot. They use a rigid revolved tire, sampled triangles and a finite set of poses. Door tests exercise the moving cards separately. The Unity Editor and native player were unavailable for this check.
