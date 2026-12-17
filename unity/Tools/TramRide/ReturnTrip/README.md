# Get back by tram · return trip study (tasks 287–289)

**Result.** The current service cannot bring a rider back to Anděl. The mapped rails already carry a continuous 335 m northbound and westbound track from beside the Nádražní game terminus to the westbound Anděl stop U1040Z2. On that track one pair of stops works with the game's own coach, doors and landing rules: board 10.6 m from the present terminus and alight 3.4 m from the U1040Z2 marker. The C# replay drives the unmodified `StreetTram` along it at 10–240 Hz. Nothing in the game is changed.

| File | What it is |
| --- | --- |
| `return_trip.py` | Builds the return track from the mapped rails and measures both stops on the baked district |
| `return.json` | The measured report |
| `ReturnTrack.csv` | The return track in `Track.csv` format: a fixture, not a game resource |
| `Replay/` | Pure C# replay that compiles the production `StreetTram.cs` with `TRAM_CHECK`, as `unity/Checks/Tram` does |
| `test_return_trip.py` | Rebuilds the report and fixture and compares them byte for byte |
| `HOOKS.md` | Suggested integration for the owner of the shared runtime |

## Run

```sh
python3 -I unity/Tools/TramRide/ReturnTrip/return_trip.py           # writes return.json and ReturnTrack.csv
python3 -I unity/Tools/TramRide/ReturnTrip/return_trip.py --check   # fails if they are stale
python3 -I -B -m unittest discover -s unity/Tools/TramRide/ReturnTrip -p 'test_*.py'
dotnet run -c Release --project unity/Tools/TramRide/ReturnTrip/Replay
```

Python 3 with NumPy, about 14 s. The script reuses the readers and walking rules of `../tram_ride.py` (WalkModel footing, 0.28 m walker, 0.55 m escape legs, kerb search, static and coach box gaps), so the landing figures are measured the same way as the existing Anděl and terminus doors. .NET 8 for the replay, about 30 s.

## 287 · What the current service does

Read from `Transit/Track.csv` and `Transit/StreetTram.cs`, and confirmed by the replay at 10, 60 and 144 Hz:

- One coach, one direction: Start (station 10, south Radlická) → Anděl (1096, heading 83°, east) → terminus (1255, heading 159°, south-southeast). Station never decreases.
- With a rider aboard, the coach holds at the terminus with its doors open indefinitely (`Tick` returns while `Aboard`). The replay held it for the rest of 400 s.
- Without a rider it restarts at Start, 1,086 m before Anděl. Staying aboard therefore never leads back, and riding the loop would need the coach to vanish with the rider inside, which the code forbids.

## 288 · The return track

`return_trip.py` searches the 75 tram sections in `Tools/Smichov/data/tram.json` (© OpenStreetMap contributors via Protomaps, ODbL 1.0) for the shortest chain that starts on section 67 (the northbound rails beside the terminus) and ends on section 62 (the westbound rails of Plzeňská). Sections can be used against their digitised direction, but every join may turn by at most 35°, so the coach never reverses or kinks. Endpoints within 0.6 m are joined (OSM tile splits).

| | |
| --- | --- |
| Sections | 67, 42, 41, 27, 24, 13, 11, 2, 1, 62 |
| Length | 335 m, resampled every metre; 237 samples kept |
| Tightest curve | 13.0 m radius (station 150, in the Anděl junction). The existing track's tightest is 11.3 m. |
| Wire height, speed limit | Copied from the nearest sample of `Track.csv`, at most 4.43 m away. Both are artistic values there. |
| Scenery | Coach boxes ≥1.11 m from every static obstacle box |
| Traffic lanes | None within reach; the nearest lane on main is on Radlická |
| Current service | The two coach envelopes never overlap. Closest 0.19 m, return station 159 against main station 1119, in the junction |

## 289 · The stop pair

Both stops have the doors on the right, as the coach requires. Each door was checked twice: the measured landing (kerb edge + walker + 0.07 m, as in `../tram_ride.py`) and the landing the game actually uses (`StreetTram.LandingX` = 2.4 m). All six pass both: pavement surface, WalkModel footing, more than 5 cm from every static box, clear of the coach and all three escape legs free.

**Boarding.** Station 20 on the return track, centre (57.727, −116.389), yaw −20.6°. It is the first station the coach code allows (Start + 10) and the usable one nearest the present terminus: 10.57 m. It is on the opposite (east) side of the street. It is **not a mapped stop**: like the present terminus it is a game stop, measured on the generated pavement. Kerb 0.89 m from the body side; first rise to the bottom tread 0.33–0.42 m. 72 of the 81 stations scanned near it would also work.

**Alighting.** Station 226, centre (−74.000, −9.277), yaw −96.4°. It is the usable station nearest to U1040Z2 "Anděl" in the December 2016 transit extract (CC0 1.0; `Tools/Smichov/data/transit.json`): 3.38 m from the marker. Kerb 0.72–0.79 m from the body side; first rise 0.27–0.50 m. Landings are 7.9–8.2 m from the nearest static box and 7.9–9.7 m from the nearest resident path.

| Stop | Door | Game landing (x, z) | Measured landing (x, y, z) | Rise | Static gap |
| --- | --- | --- | --- | --- | --- |
| Board | −5.4 | 61.873, −120.600 | 61.948, 0.647, −120.572 | 0.333 | 1.66 |
| Board | 0 | 59.974, −115.545 | 60.049, 0.602, −115.517 | 0.378 | 3.25 |
| Board | 5.4 | 58.075, −110.490 | 58.150, 0.565, −110.462 | 0.415 | 1.42 |
| Anděl U1040Z2 | −5.4 | −68.899, −6.294 | −68.899, 1.429, −6.314 | 0.504 | 7.48 |
| Anděl U1040Z2 | 0 | −74.266, −6.892 | −74.260, 1.555, −6.952 | 0.378 | 8.04 |
| Anděl U1040Z2 | 5.4 | −79.633, −7.491 | −79.621, 1.660, −7.580 | 0.274 | 8.16 |

As at the existing stops, the rise exceeds the 0.225 m walking rule, so the player boards and alights through the `TramVisit` fade, not on foot.

## Replay

`Replay/` feeds `ReturnTrack.csv` to the production `StreetTram`. In it the flagged stop is the boarding stop and the coach's own terminus is Anděl U1040Z2, so `TramStop.Andel` means "board" and `TramStop.FarEnd` means "Anděl" (see `HOOKS.md`). It checks:

- The current service holds a rider at the terminus and never moves backwards (10, 60, 144 Hz).
- The return ride at 10, 30, 60, 144 and 240 Hz: request, board, depart, arrive, doors open, release. Station never decreases, no door opens in motion, the coach never touches the GT. Ride time from boarding to the Anděl stop is 35.8–35.9 s at every rate.
- At Anděl every door landing equals the surveyed one within 1 cm, lies on pavement, is clear of the coach and every static box, and `CanRelease` accepts it.
- A GT across the middle landing: release is refused and the coach holds for 120 s with its doors open; at least one other door stays usable.
- Doors close 2.55–2.60 s after release, clear of the rider.
- None of the six free-drive starts blocks the return run.
- A GT on the Anděl end of the run refuses the request and moves nothing. A walker standing on the rails 30 m ahead stops the unattended coach 1.70 m short of its nose.
- Zero, NaN and infinite steps do not advance the coach.

## Not checked

- Nothing ran in Unity. No rendering of a second coach, destination boards or sound.
- The return coach would cross the Anděl junction. `StreetTram.Signals` was not attached for it; the existing junction slot is `RadlickaNorthbound` for the present service.
- Other residents are not obstacles to `StreetTram`, here or on main.
- Whether real trams stop where the boarding point is was not checked: it is a game stop opposite a game terminus.
- The far end of the return run continues on section 62; the coach parks at U1040Z2, 10 m short of the fixture's last sample.
