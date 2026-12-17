# StepOut pedestrian anticipation

Lane cars and both tram services look for a walker entering their actual route. The added test runs at the existing 120 Hz traffic tick while the walking observer has an active body. The player's body and vehicle positions still come from their existing physics and contact checks.

## Live behavior

- Each existing lane or track sample tests the inferred walking path against its oriented body envelope. The time window is capped at four seconds. It gives a small allowance for a walker close to the path to change pace, and ignores lateral motion away from the lane. The new rule does not ask a vehicle to slow for a stationary pedestrian clear of the path. Existing close-contact and short-range prediction checks still apply.
- Cars retain their 3.1 m/s² service brake, 2.5 m planned stop-short allowance and per-lane extra gap. Trams retain 1.5 m/s² and a 2 m allowance. The existing service speed target drives the approach. When the selected walker conflict needs more braking, cars can use up to 6 m/s² and trams up to 2.5 m/s². These are game tuning values. Vehicle and signal targets keep their existing priority and contact guards.
- Cars use the same seeded queue restart from a sustained opening. A stopped tram holds for 0.8 s after its walker conflict clears. Existing stops, boarding, doors, alighting, and recovery still use their original state machines.

## Replay results

The six original scripts use five surveyed lanes and six starting distances. All 180 comparisons completed without a vehicle moving into the walker. The 30 guard stops in the queue-only build fell to zero with StepOut. At 12, 30, 60, 120 and 144 Hz, the 18 m Radlická literal case cleared by 2.917–2.978 m without contact or an instant stop. The replay computes deceleration from elapsed simulation ticks, so a 144 Hz display frame containing one traffic tick does not falsely report stronger braking.

The exact #261 walker paths improved from 0.001 to 2.980 m on Radlická and from 0.033 to 2.342 m at the north junction. The original four and one guard stops disappeared, as did the scripted overlaps with stopped cars. A 600 s live fleet run with repeated crossings included six observable stops for the walker and zero vehicle-to-vehicle overlaps.

| Lane-car script | Minimum moving clearance, queue → StepOut | Instant stops, queue → StepOut | Mean metres lost per pass, queue → StepOut |
| --- | ---: | ---: | ---: |
| Appears 4 m out and pauses in the lane | 0.005 → 2.045 m | 5 → 0 | 49.9 → 50.1 m |
| Walks across | 0.003 → 0.845 m | 6 → 0 | 6.7 → 12.4 m |
| Sprints from the kerb | 0.002 → 0.416 m | 7 → 0 | 4.6 → 7.9 m |
| Pauses mid-crossing | 0.003 → 0.845 m | 6 → 0 | 10.7 → 19.5 m |
| Steps in and turns back | 0.003 → 0.845 m | 6 → 0 | 6.4 → 12.1 m |
| Approaches the kerb and retreats after a wait | 1.095 → 1.095 m | 0 → 0 | 0.5 → 3.7 m |

Roadside scenarios with an observed stationary, parallel, or retreating walker gave exactly the same car or tram motion as the empty-path control. Vehicles actually passed the walker in those cases, with 1.117–1.657 m separating the bodies. A walker who approaches the lane and then stops at the kerb can still cause a temporary slowdown while their trajectory points into the path.

The mapped outbound crossing gained 1.207 → 1.745 m at 120 Hz. The return coach ran empty after genuine boarding, riding and alighting, then encountered the scripted crossing on its reverse run. At 30–144 Hz its clearance increased from 1.235–1.242 m to 1.742–1.748 m and it moved again 0.83 s after the walker cleared. Neither coach made contact, froze or teleported during the measured crossings.

The 600 s empty-footpath run reproduced every queue-only lane speed, brake state, travel value and both coach poses. The old queue replay also reproduces its original CSV byte for byte. The original flat-heading proposal is retained in [StepOutYield.cs](StepOutYield.cs) for the design record. A broad swept prediction gave greater clearance and caused too much braking for a walker who later turned away. A shorter prediction with emergency braking reserved for the short-range hit reduced that wait and failed the existing 0.5 m literal clearance requirement. The deployed window tapers with the distance a walker has left before the lane.

A person placed in the lane 7 m from a car centre at 11.6 m/s is already inside the emergency stopping distance. The final guard stopped the car once in both versions, with zero overlaps or jumps in position. The last moving clearance in that case was 0.075 m in the queue build and 0.004 m in the StepOut build. The game still resolves this boundary through its physical contact guard. The scripted pedestrian can ignore contact and enter a stopped car in some old runs. The real WalkModel has its own obstacle checks.

## Reproduce

```sh
python3 -I unity/Tools/Traffic/StepOut/apply_patch.py --check
python3 -I unity/Tools/Traffic/QueueGaps/apply_patch.py --check
dotnet run -c Release --project unity/Tools/Traffic/StepOut/Replay
dotnet run -c Release --project unity/Tools/Traffic/QueueGaps/Replay
```

The [StepOut patch](hooks.diff) applies on the queue-only source using `git apply --unidiff-zero`. The replay reverses that patch in scratch to build the queue-only traffic and transit classes. The queue replay reverses its own unchanged patch as a second step for the pre-queue baseline. Use `apply_patch.py --write-diff BASELINE_ROOT` from this folder to regenerate the StepOut patch against supplied pre-StepOut files. The full replay writes [results.csv](results.csv) beside its executable.

The production checks also cover Traffic, SignalCycles, Tram, FootTraffic, Walking, FootRoute and Route with the GT and crossover in dry and wet conditions. The prediction covers the player's walker. The check uses headless physics and leaves Unity play and visual pace unverified.
