# Ženské domovy · a waiting group by bus stop Na Knížecí W (tasks 293–295)

[Compare the pavement in clear weather and rain](../../../../docs/unity/Na-Knizeci-W.jpg)

[Tasks 293–295](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7794863622) add three people on the wide pavement by E2 near Na Knížecí W. The game uses existing pedestrian rigs, contacts, reactions and umbrellas. This folder contains the placement survey, generator and offline replay. `domovy_stop.py` produces [the Unity resource](../../../Assets/PragueDrive/Resources/Crowd/DomovyStop.csv) and [the full survey](stop.json) from the same points. The existing promenade rows keep their order.

```sh
python3 -B unity/Tools/Crowd/DomovyStop/domovy_stop.py
python3 -B unity/Tools/Crowd/DomovyStop/domovy_stop.py --check
python3 -B -m unittest discover -s unity/Tools/Crowd/DomovyStop -v
dotnet run -c Release --project unity/Tools/Crowd/DomovyStop/Replay
```

## 293 · Where the mapped stop lands in the game

OpenStreetMap node [25675275](https://www.openstreetmap.org/node/25675275) (Na Knížecí, `local_ref=W`, `bench=yes`, `shelter=no`, `kerb=raised`, version 16, 2026-10-07; [sources.json](sources.json), read 17 December 2026, © OpenStreetMap contributors, ODbL 1.0) projects to (−23.75, −403.32). It is the only platform near Ženské domovy; the next, Na Knížecí O, is 60.7 m away at the terminal.

In the baked ground that point is **grass**, 6.05 m from the Stroupežnického asphalt and 9.23 m from the game's centreline. The cross-section at the stop, west to east:

| x (m) | surface |
| --- | --- |
| … −28.65 | sidewalk 141693320 (by E2) |
| −28.65 … −19.00 | grass, with the mapped stop at −23.75 |
| −19.00 … −17.59 | **kerb strip, 1.41 m** (0.45 m left after the crowd's 0.48 m edge margin) |
| −17.59 … −11.18 | Stroupežnického asphalt |

The kerb strip on the stop's own side is the whole walking route of resident 167, and the corner where it meets Za Ženskými domovy is 1.54 m wide. Neither has room for people to stand and still let anyone past. There is no bench in the game nearby (the closest in `Benches.csv`, NK22, is 64.5 m away), so everyone stands; no seat is invented. No bus is parked or modelled at this stop; the only parked bus (the PŘESTÁVKA bus in `Terminal.bytes`) is about 94 m east.

## 294 · The group

The generator searches clear crowd pavement (`routes.surroundings()`) within 9 m of the mapped point at 0.25 m, keeps cells more than 0.98 m from every other resident's span (the `routes.py` rule), and adds people nearest-first, at least 1.05 m apart, only while a lane past them stays open. A total of 236 cells qualify. The three people stand on the **sidewalk by E2, across the grass from the mapped stop**, the nearest wide pavement.

| person | style | stands at | to mapped stop | heading |
| --- | --- | --- | --- | --- |
| 0 | 4 | (−30.50, −405.07) | 6.97 m | 76.5° |
| 1 | 11 | (−30.75, −403.57) | 7.00 m | 64.8° |
| 2 | 6 | (−30.25, −406.57) | 7.27 m | 78.6° |

They face across the grass toward the stop and the kerb, turned a little up the street, where a southbound bus would come from. Sizes and builds use the `routes.py` ranges. Checks (`stop.json`, Replay):

- each body's four corners and centre are on Sidewalk in `Ground.bytes`, 18 mm of height across the feet, 2.09–2.10 m from the nearest obstacle box;
- 1.00–1.01 m from the nearest other resident's span; 1.52 m between neighbours;
- the walking lane past them along the sidewalk is 1.80 m wide (1.85 m with nobody there);
- a player walking that lane 20 times at 1.4 m/s keeps at least 0.30 m between bodies;
- the game tram track is 96.8 m from where they stand (81.6 m from any point of their walk); a mapped tram line in Za Ženskými domovy is 17.4 m away but carries no game tram; no mapped crossing is within 15 m.

The positions are a stand-in, approximately 7 m from the mapped point and 13 m from the asphalt. The pavement leaves room to pass without relocating the stop or placing people on the grass.

## 295 · Idle and departure

[`DomovyStop.cs`](../../../Assets/PragueDrive/Crowd/DomovyStop.cs) advances the waiting schedule in 1/60 s substeps. The runtime hands each pose to the shared resident movement and animation.

- **Waiting.** Weight moves from one foot to the other every 4–9 s (output `Weight`, −1…1, at most 1.6 per second). Every 9–22 s a person looks up Stroupežnického for 1.8–3.2 s (output `HeadYaw`, capped at 55° from the body, 2.4 rad/s).
- **Leaving.** After 75–160 s (the first departures are staggered) one person at a time walks 30–32 m to E2. The route passes the south end of resident 207's walk, follows resident 214 near the stairhead and rounds its west end. The scheduled time out of view runs 25–70 s. At least two people keep their waiting places.
- **Sharing the pavement.** The controller lets approaching players and residents go first. The group uses existing pedestrian boxes and yields to the player on foot or in either vehicle. A body suppressed by an overlapping car or walker also loses its contact box. A detour holds the next route target until the pedestrian catches up. The off-camera metro transfer also requires the visible pedestrian to reach the last two centimetres of the path.
- **At the stairs.** The playable E2 well is flat. A transfer happens only while its inside is out of view and the player is at least 6 m from the mouth. If the exit stays in view, the person pauses outside the mouth and can turn back after 7 seconds.
- **Weather.** In a sustained shower the two outer people raise different umbrellas at their ordinary crowd thresholds. The open and close motions use the crowd's existing wetness ramp. Glances, horn reactions and pauses follow the rest of the crowd.

## Checks and scope

The replay loads the shipped group, ground, tram alignment and 221 existing residents. It exercises traffic past the group, deliberate off-road approaches with both cars, a footway pass with the real walker, umbrella and head poses, restart, pause and fixed-step timing. It checks contacts through the approach to the stair well and waits for an off-camera transfer at 10, 30, 60 and 144 Hz. The same replay parks a car beside the final bend for 42 seconds and checks that the person remains visible and keeps their contact until they actually reach the steps. Rerun after changing ground or residents 207 and 214, whose paths share part of the approach. See [the runtime hooks](HOOKS.md).

The timetable, group size and clothing are artistic choices. The group shuttles between the pavement and E2. There is no playable bus or metro boarding at this spot.
