# Crowd attention · people notice the player (tasks 275–277)

[Tasks 275–277](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7794378040) ask for subtle, short glances at an approaching person or a nearby idling car and a short startle at a close horn, as pure C# with an integration snippet. Nothing in `unity/Assets` changes. Shared animation files are untouched.

```sh
dotnet run -c Release --project unity/Tools/Crowd/Attention/Replay   # 26 checks, about 5 s; writes attention-report.txt beside the binary
```

The replay compiles the production `StreetLife`, `Stride`, `PavementGait`, `Umbrellas` and `SightLine` sources with `CrowdAttention.cs`, and loads `Promenades.csv` (221 residents) on the baked `Ground.bytes`. See [HOOKS.md](HOOKS.md) for the six edits needed to try it in the game.

## Behaviour

| Trigger | Who reacts | Reaction |
| --- | --- | --- |
| Player on foot within 6.5 m, closing faster than 0.35 m/s, or within 2.6 m | Walking (55 % chance per approach), waiting and seated (80 %) | Head turns towards the player's eye, eased in over 0.3 s, held 0.6–1.2 s walking or 0.9–1.8 s otherwise, then eased back. Cooldown 6–12 s. |
| GT at rest (under 0.3 km/h) within 9 m | Same | Same glance towards the car body. |
| Horn press within 14 m | Everyone visible, including conversations and the parcel customer | Startle scaled by distance (full inside 4 m), decays with a 0.22 s time constant: head flinches up to 5° back, upper-arm roots rise 18 mm. Those facing the horn turn briefly. Repeats within 10 s are weaker. |

Limits, all in `CrowdAttention.cs`:

* **No back-of-head turns.** A glance starts only within 80° of the body front, ends beyond 105°, and the total head yaw is clamped to 63° (46° while walking). If the idle look already exceeds that, it is not increased.
* **No staring through walls.** A glance needs a clear `SightLine.Fraction` from eye to player and is rechecked at 10 Hz while it lasts. Polls are staggered per resident, with at most 48 rays per step.
* **Poses kept.** `Apply` writes only joints 1–3 (head, eyelid, jaw, turned rigidly together) and the two upper-arm roots 6 and 12 (startle only). Hips, legs, feet, hands, the tote joint (5) and `UmbrellaGrip` are never written, so gait, footprints, the seated pose, the locker tap and umbrellas are unchanged. Conversations do not glance at the player; they only flinch.
* **Deterministic.** Each resident has its own xorshift stream seeded from the constructor seed and its row index. Paused steps (`dt = 0`) change nothing. A player jump of more than 4 m resets all reactions.

## Results on `0f77bd2`

Synthetic subject (one wall box, 200 seeds) and the district replay. Times are from this container and include JIT and scheduler noise.

| Check | Result |
| --- | --- |
| Approach from the front, waiting person | 156 of 200 seeds look (chance 0.8) |
| Same approach with a wall between them | 0 of 200 |
| Approach from behind | 0 of 200 |
| Longest look above half weight | 2.18 s over 50 seeds (bound 2.35 s) |
| Looks while standing 1.6 m away for 20 s | at most 3, shortest gap 7.25 s |
| Horn at 5 m | peak 0.90 after 17 ms; second press 1 s later 0.60; none at 20 m |
| 30, 59.94, 60, 120, 143.856, 240 Hz | onset within 33 ms and release within 67 ms of 60 Hz, same count |
| Pose isolation, 106 resident poses at the six starts with a forced full glance and startle | only joints 1, 2, 3, 6, 12 change; umbrella grip unchanged |
| Largest head yaw from the body in that test | 51.5° |
| District: 24 residents with a clear 8 m pavement approach | 17 looked; identical list at 30, 60, 144 and 240 Hz |
| Sustained look (over 0.3 s) at a blocked line, independent recheck every frame | 0 |
| Sight-line rays | at most 2 per step, mean 0.08 |
| `Observe` for 221 residents | mean 8 µs, p99 19 µs per step; single outliers up to 4 ms seen once per run |
| Idling GT for 10 s at each of the six starts | 7 residents looked |
| Horn at each start | 6 startled; 6 visible within 8 m at the press |
| Same seed twice / another seed | identical / different |
| Steady allocations, `Capture` + `Observe` + `Apply` for 221 residents | 0 bytes over 600 steps |

## Unknowns

* Not run in Unity. Head turns have only been checked as joint maths, not seen on the skinned mesh. The neck seam under a 50° turn and the 18 mm shoulder lift on the far mesh need a look in the editor.
* `SightLine` treats every ground obstacle as full height, so a low wall or bollard between a resident and the player also blocks a glance. Starting inside its 0.22 m padding counts as blocked.
* Eye height is estimated (1.58 m × size standing, slat + 0.78 m seated), not read from the rig.
* The horn trigger reuses the `G` key condition from `sound.UpdateDrive`; it ignores the headlamp flash that shares the key description in the panel.
* Chances, ranges and timings are design choices, not measured from people.
