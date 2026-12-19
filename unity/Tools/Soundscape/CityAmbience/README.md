# City ambience

One switchable layer, `Assets/PragueDrive/Sound/CityAmbienceSound.cs`, fully synthesized in code (no downloaded or recorded audio, so no asset licence to record). **; (semicolon)** turns it on or off in the game (on by default). `DriveSound.City` is the flag; it is off when unset, and then the mix is bit-identical to before.

| Layer | When | How |
| --- | --- | --- |
| Distant bed | always | low-passed noise (170 and 620 Hz), slow swell, quieter at night |
| Day birds | daylight above 0.5, dry, not the Morning look, within 80 m of a perch | two-note whistles at the same 6 garden perches `MorningSites` already uses |
| Dogs | night (daylight under 0.3) | runs of 2–5 far barks every 12–40 s, random side |
| Siren | night | 8–12 s two-tone (960/770 Hz) every 70–150 s, panned across |

**Design values, not measurements:** every pitch, level and interval above. Nothing is matched to recordings.

**Not covered:** tram bells and rail noise already come from the tram voices; passage footsteps and echo need passage positions that are not in the repo yet; birds near greenery other than the six garden perches need a tree/park position list.

Muffled by the existing `closed` value (windows, car cabin), scaled by the Surroundings bus and master, faded out on district change like the Morning layer.

Check: `unity/Checks/Sound` (`CityAmbienceChecks`). Not run in Unity.
