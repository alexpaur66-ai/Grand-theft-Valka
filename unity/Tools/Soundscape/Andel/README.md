# Anděl street sound

Procedural bed for Anděl, no recorded clips and no downloaded data, so there is no third-party licence.
Code: `Assets/PragueDrive/Sound/AndelSound.cs` (model + clips), `Runtime/PragueGame.AndelSound.cs` (self-starting host).
Check: `dotnet run -c Release --project unity/Checks/AndelSound`. Not compiled in Unity.

| Layer | Source | Full inside | Silent beyond | Peak gain |
| --- | --- | --- | --- | --- |
| Crowd murmur | Anděl centre (-30, -8) | 110 m | 240 m | .24 |
| Tram bell (two dings every 18-40 s) | next to the centre | 60 m | 200 m | .14 |
| Far busker (guitar phrase, loop) | 70 m SE of centre | 25 m | 110 m | .07 |
| Bottle clink (every 9-23 s, 3 bin spots) | bins near centre | 6 m | 40 m | .05 |

All numbers, positions and the bin spots are **design**, not measured. The centre is the same point the Anděl grit decals use.
Peaks sum to .5 (the check enforces it), then scale by `MixLevels` Master x Ambience. Silent indoors, when muted, and in Smoke/batch runs.
Off-switch: `PragueGame.AndelStreetSound = false`. Tram bell timing is not tied to the real trams yet; hooking it to tram arrivals is a later step. PC listen points: murmur at the crossing, bell near the stop, busker audible but far, no sound by Radlická.
