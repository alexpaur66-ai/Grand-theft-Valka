# PlachtyCrossing (tasks 479–481)

A small walk group that uses one mapped zebra on the Anděl return: two residents loop between the pavements of Jindřicha Plachty and cross only in a safe gap or in front of a car that has stopped. It is a pure C# model on fixed 120 Hz ticks, with a .NET check that drives scripted cars past it.

## Which crossing and why

OSM node [1511563738](https://www.openstreetmap.org/node/1511563738), where footway way 836345892 crosses Jindřicha Plachty (way 25919746, `oneway=yes`). Tags read from the OSM API on 2026-12-17 (node version 4): `highway=crossing`, `crossing=uncontrolled`, `crossing:markings=zebra`, `crossing:island=no`, `tactile_paving=yes`. No signals are mapped, and #334 found no stop line, so the model treats it as an unsignalled zebra where drivers let walkers cross. The node was announced on issue #7 for the traffic worker.

| | Value | Source |
| --- | --- | --- |
| Centre | (233.857, −157.820) | #334 `f3c67f2` `layout.json` (projected OSM node; 1 mm from our own projection) |
| Route station | s = 452.40 m, stripes 450.60 … 454.20 | #334, stripe length 3.60 m from `markings.py` |
| Travel heading | yaw 260.84° (westbound) | #334 |
| Carriageway half-widths | 2.897 / 2.897 m | #334 |
| Footway width | 1.38 m | #324 `9d8869c` `contract.json` (design value there) |
| Nearest building | 2.361 m from any walker position | OSM snapshot, 22 outlines |
| Nearest tram track | 172.79 m | `Transit/Track.csv` on main |

`site.py` rebuilds `site.json` from the two pinned commits and `osm-snapshot.json` (ODbL extract; only crossing, footway and building tags are kept, no names or addresses).

## Behaviour (`Runtime/ZebraWalkers.cs`)

* Each walker keeps its own stripe lane (±0.9 m along the road) and its own pavement end (8 m up or down the street), so the two never walk through each other.
* Loop: pause 2–6 s at a pavement end → walk to the kerb wait point → wait at least 0.6 s → cross → walk away on the far side.
* **Start rule:** every car whose body reaches the carriageway is checked. A car on the stripes blocks the start. A car moving slower than 0.3 m/s and more than 0.5 m short of the stripes counts as yielding. Otherwise its time to reach the stripes must exceed the crossing time plus a margin (1.5 s dry, 2.0 s wet).
* **Abort rule:** within the first 1 m past the kerb, if a car can no longer stop (v²/12 > gap − 0.5 m) and would arrive before the walker clears, the walker steps back to the kerb.
* **Rain:** pace 1.35 → 1.20 m/s, and the wait point moves back so an open 0.55 m umbrella stays 0.15 m behind the kerb. Changing the weather mid-wait walks the walker to the new spot.
* **Traffic hook:** `Occupied(...)` is true while anyone waits, crosses or steps back. A car should then stop 1 m before the stripes.
* **Pause, stalls, F9, travel:** zero, negative or NaN frames do nothing; a long frame is clamped to 0.25 s and runs whole ticks; `Capture`/`Restore` copy value structs; `Relocate` re-seeds only when the player lands at least 80 m away.

Every timing, pace and margin above is a design value, not a measurement.

## Run

```sh
python3 -I unity/Tools/Traffic/PlachtyCrossing/site.py --check      # needs commits f3c67f2 and 9d8869c fetched
python3 -I -B -m unittest discover -s unity/Tools/Traffic/PlachtyCrossing -p 'test_*.py'
cd unity/Tools/Traffic/PlachtyCrossing/Check && dotnet run -c Release  # .NET 8, writes nothing
```

## Checks (`check-output.txt`, 18 passed, 0 failed)

Cars are a kinematic stand-in (GT box 0.915 × 2.12 m, saloon half-length 2.15 m) driving the leg; they are not the production `DriveModel`. A conflict is any overlap between a car box and a walker square grown by 0.2 m.

| Scenario | Result |
| --- | --- |
| Non-yielding 50 km/h stream, 4 s headway, 150 s | 0 crossings, 0 conflicts |
| Same, 14 s headway | 12 crossings, 0 conflicts |
| Yielding GT / saloon stream, 6 s headway | 6 crossings each, 9 cars stopped, traffic carries on, 0 conflicts |
| Late braking from 36 km/h, 10.5 m before the line | car stops at 4.52 s, first step-out 4.53 s |
| Car appears 9 m from the stripes at 43 km/h, walker 0.30 m past the kerb, driver does not yield | walker aborts, 0 conflicts |
| Negative control: same car, walker keeps going | struck (check proves the conflict test works) |
| Car parked on the stripes 60 s | 0 crossings |
| 30 / 60 / 144 Hz, yielding stream | 4 / 6 / 6 crossings, 0 conflicts |
| Largest move per 120 Hz tick | 11.25 mm (pace limit 11.35 mm): no pop-in |
| Pause (0, −1, NaN) | bit-identical |
| 40 × 0.25 s stalls vs 1,200 × 1/120 s | identical positions |
| 5 s hitch | clamped, no move beyond 0.25 s of walking |
| F9 restore and replay 10 s | bit-identical |
| Rain 40–100 s | 6 crossings, 0 conflicts, umbrella edge 0.150 m behind the kerb |
| Walker on the carriageway outside a crossing | 0 frames in every run |
| Walker-to-walker gap | ≥ 1.012 m |
| Allocation over 100,000 frames | 0 B |

The 30 Hz run has fewer crossings because the stand-in car brakes and pulls away in coarser steps; the walkers themselves give identical states for any frame split (stall check).

Installer (`install.py`, not applied): copies `ZebraWalkers.cs` into `Assets/PragueDrive/Crowd/` and adds one line to `unity/Checks/Crowd/Crowd.csproj`. On a scratch copy of `6f03d24`: anchor matched once, `git diff --check` clean, a second run and CRLF are refused, `metadata.py --write` added 1 GUID, and `unity/Checks/Crowd` still passes with the class compiled in.

## Still needed

* Not run: Unity, the production `DriveModel`, drawing the walkers, and the player on foot as a car-side obstacle.
* The street, regrade and X = 408 edge are not on main, so the crossing has no baked paving yet; the walk positions are checked only against OSM buildings and the #324 / #334 geometry.
* The second Plachty zebra (node 1511563744, 12.2 m back at s = 440.24) is not used.
* Real-world priority depends on signs and markings on site; only the OSM tags were checked.
* Walkers do not yet react to the player on foot or to other residents outside this group.
