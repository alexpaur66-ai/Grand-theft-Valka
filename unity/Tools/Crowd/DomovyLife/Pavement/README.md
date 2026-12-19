# Ženské domovy · a bench conversation on the Radlická lawn edge (tasks 506–508)

[Tasks 506–508](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7800280202) ask for a small seated and standing conversation at a real public seat near Ženské domovy, with head turns, leg offsets and short pose loops of their own.

What this folder adds:

- **Two standing residents** (`rows.csv`, roles 2 and 3, a normal shipped-style conversation pair) on the clear path 2.6 m in front of the southern of the three Radlická benches by the west wing (OSM node 13994533907, `amenity=bench`, `backrest=yes`; see `osm-benches.json`). Each speaker opens 20° towards the bench.
- **The listener is the resident already shipped on that bench** (row 209, style 2, from `routes.py seated()`). Its position, seat height, contact box and every walking value stay as shipped. Only its head and knees change: `BenchConversation.cs` turns the head towards whichever partner is speaking (the same `SpeakingTurn` the pair's gestures use) and angles the knees between the two speakers on a separate 9.3 s loop.

## Why this bench, and what was rejected

The five mapped benches within reach of the court are the three Radlická benches and the pair at ZD02.

- The northern and middle Radlická benches (nodes 13994521897, 13994533902) have a seated pose's leg space 0.38 m and 0.41 m from shipped walker 208's span; `routes.py` keeps 0.98 m.
- Node 995953377, beside player seat ZD02, stands on the baked lawn (surface kind Grass). `Checks/Crowd` requires seated residents and their feet on pavement, and the seat is 1.96 m from the player seat. Using it meant loosening two production checks, so it was dropped.
- The southern Radlická bench already has a seated resident. Adding the pair in front of it gives the seated + standing group without a new seat and without relaxing any rule.

## Run

```sh
python3 -I unity/Tools/Crowd/DomovyLife/Pavement/pavement.py --check     # rows.csv and report.json current (about 6 s; numpy, shapely)
python3 -I -B -m unittest discover -s unity/Tools/Crowd/DomovyLife/Pavement -p 'test_*.py'
python3 -I unity/Tools/Crowd/DomovyLife/Pavement/install.py --root <scratch>            # dry run
python3 -I unity/Tools/Crowd/DomovyLife/Pavement/install.py --root <scratch> --apply
dotnet run -c Release --project unity/Tools/Crowd/DomovyLife/Pavement/Check -p:PD=<scratch>/unity/Assets/PragueDrive
```

Without `-p:PD=…` the check builds the unpatched `Stride.cs` with `BenchConversation.cs` from this folder; with it, the installed hook.

## Placement (`report.json`, measured from the baked data at d314c1a)

| | Value |
| --- | ---: |
| Pair separation | 1.20 m |
| Pair to the listener's seat root | 2.67 m (reach limit 3.4 m) |
| Pair to the listener's leg space | 1.96 m |
| Nearest other resident span | 1.81 m (rule: > 0.98 m) |
| Nearest obstacle box | 2.29 m |
| Nearest player seat (`Benches.csv`) | 46.2 m |
| #313 parcel locker 0 | 24.0 m |
| Road | 15.0 m |
| Other seated residents to the pair | 174 m and 428 m, so `BenchConversation` changes no one else |

Both points lie in the `routes.py` clear pavement (0.48 m inside the pavement edge, 0.67 m from buildings and obstacle boxes). Pair offsets, the 20° opening, reach, head limit (0.95 rad) and the knee loop are design values.

## Checks run

`Check/` (output in `check-output.txt`), built against a scratch copy of `d314c1a` with the installer applied:

- 221 shipped residents keep identical position, facing, walk, beat, visibility and yielding at every frame, 120 s at 10, 60 and 144 Hz, with an observer on foot beside the bench and one walking past the group along walker 208's path. 0 differences; 0 frames where a pair member overlaps the 0.28 m player square.
- Head target on the current speaker in 3,600/3,600 frames (60 s at 60 Hz); |yaw| ≤ 0.227 rad, because the pair stands nearly ahead. Blend weight 0.09–1.00.
- Every other seated resident: `Blend` and `KneeYaw` return their input unchanged in all calls, so their poses are bit-identical.
- Knee yaw loop −0.136…+0.136 rad.
- 0 B allocated over 3,600 steps with `Look`, `Blend`, `KneeYaw` and `Stride.Solve`.
- Cost: 2.9 µs per listener per frame for `Blend` + `KneeYaw` (two linear scans of 223 rows), measured in a noisy shared container, not a profile. Only seated residents call it (3 in the table).
- Pause (photo freeze): listener pose identical after 2 s of zero steps. Rebuilt from reset with the same history (F9): identical.
- Culling: with the observer 160 m away the pair is not visible and the listener's weight is 0.
- Rain: like every shipped pair, conversation residents get umbrella arm 0 (Stride keeps their hands for gestures), so the pair stays uncovered.

Existing checks, main `d314c1a` vs the same tree with the installer applied (all exit 0, same PASS counts): `Checks/Crowd` 20/20, `Checks/Umbrellas` 6/6, `Checks/FootTraffic` 40/40, `Tools/Crowd/Attention/Replay` 33, `Tools/Crowd/DomovyStop/Replay` 37, `Tools/Replay/StreetLife/Check` 41, `Tools/Crowd/DomovyLife/Replay` 22. `Tools/Input/WalkPad/LiveCheck` does not build on main either (110 errors, unrelated names such as `Held`, `InTransit`); same count after install. `metadata.py`: 0 GUIDs added (one `.meta` is added after install by `metadata.py --write`).

## Integration (`install.py`, not applied)

Anchors must match exactly once; CRLF and a second run are refused; a dry run writes nothing.

- `Resources/Crowd/Promenades.csv`: append the two rows (refuses unless the table hashes to the shipped `fe5d6e3c…`). Every existing index is unchanged.
- `Crowd/Stride.cs`: two lines — knee yaw before the seated feet, and `look = BenchConversation.Blend(...)` after the seated look.
- Copy `BenchConversation.cs` into `Assets/PragueDrive/Crowd/`; add it to the six check projects that compile `Stride.cs`.
- `Checks/Crowd/Program.cs`: the table length 221 → 223, `people.Length` 221 → 223, and `HillRows` now takes only the five hill rows (`Take(5)`) so rows after them are allowed.

Then run `python3 unity/Tools/metadata.py --write`. If another appended group lands first (for example #338 ReturnWalks also appends rows), the hash guard refuses and the counts need to be combined by hand.

## Since the pair shipped (#361)

`Promenades.csv` on main already ends with the two `rows.csv` rows. The check used to append them again, so a second, identical pair stood on the same spot. When the observer walked past, the real pair (221, 222) could no longer step aside the way it does in the game, because each member's refuge was taken by its twin. That gave 12,369 (60 Hz) and 29,688 (144 Hz) differing states, all on residents 221 and 222 and none on the 221 older residents. The 10 Hz runs showed no difference; why the coarse step avoids it was not traced.

The check now detects the installed pair: its baseline is the table without the two rows and the merged table is the table as shipped. The game's behaviour was not changed. In the shipped table the pair steps aside for the passing walker (up to about 0.95 m in the sampled frames) and goes back to its spot, which is the same give-way every other pavement resident does.

## Not done / open

- **No views rendered.** The brief asked for two human-scale views; none were made in this pass.
- No Unity editor or player run; the hook is compiled only in the .NET checks.
- The listener's head turn is small (≤ 13°) because the path strip that passes the clearance rules is 2.5–2.9 m straight in front of the bench.
- Shipped walker 208 passes between the bench and the pair (its span is 1.81 m from the nearest pair member), so the conversation is across a walking line.
- Nothing records that people talk here; placement and poses are artistic choices.

## Sources

Bench nodes © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), read from `api.openstreetmap.org` on 2026-12-17 (`osm-benches.json`). Game coordinates and the baked bench come from `Tools/Smichov/data/furniture.json`, `Fixtures.bytes` and `routes.py`. No photographs or recordings.
