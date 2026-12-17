# Tyres across the tram rails

[Listen to the two cars on Radlická](../../../../docs/unity/radlicka-tyres-ab.mp3) · [Hear the four Anděl rails](../../../../docs/unity/andel-four-rails.mp3)

The Radlická example plays the earlier and revised tyre sounds on the outward pair for the GT, then for the crossover in rain. The game now also responds to the adjacent Radlická track. The Anděl excerpt crosses all four running rails at 30 km/h.

The Vltava GT and the crossover each sound the two axles as they cross the
running rails. Square crossings have a low thump and two short ticks. Turning
onto a track at a slight angle stretches the scrub. On an exposed wet road the
ticks decay faster and a short splash joins the contact. The driver’s seat
softens the bright part of the sound.

## Source alignment

The wheel detector follows the two shipped tram service centrelines, the
867 m parallel Radlická section and the same 1.435 m gauge as the [street rail bake](../../Smichov/markings-design.md).
At Anděl the service lines stay at least 2.992 m apart, keeping their running edges disjoint. A check against the bright head contours in the baked
`Street.bytes` matched all four rails at the Anděl sample within 3.7 mm.
At Radlická the four predicted contacts match the four painted running edges. The extra centreline comes from the same surveyed polyline as the painted strips, between the joined vertices (−205.29, −41.13) and (35.945, −869.18). It stays at least 2.754 m from the outward line and more than 125 m from the return service. Elsewhere the contact coverage follows the two service resources. The [road path audit](paths.csv) covers the outward line, which none
of the eleven regular traffic paths or the marked drive line crosses.

Track centrelines derive from OpenStreetMap contributors under the Open
Database License. See the [street rail provenance](../../Smichov/markings-design.md#geographic-reference)
and the [return trip survey](../../TramRide/ReturnTrip/README.md). Use `python3 unity/Tools/Soundscape/RailTyres/radlicka.py --check` with the street tools’ Python dependencies to verify the parallel centreline against its mapped source.

## Sound and timing

The tyre layer uses the measured speed across the rail to separate the two
groove ticks. At 50 km/h the measured crossing speeds at 90°, 45° and 5° are
13.89, 9.82 and 1.21 m/s. The first two would have the same input if the sound
used the older strength value capped at 8 m/s. Each tyre hit uses the fitted
wheel radius for its car, grows with road speed and lasts at most 170 ms.

At less than 6° only the scrub plays, at most once per wheel and rail every
1.5 seconds. A stopped car and a car rolling parallel to the steel are quiet.
The groove width of 4 cm, resonant frequencies and thresholds are authored
sound parameters. The detector uses the simulation’s wheel centres and game-step time. See [runtime integration](HOOKS.md).

## Replays

[Listen to both passes at Radlická](../../../../docs/unity/radlicka-both-pairs-ab.mp3). The first pass plays the outward rails. The second includes the other pair on the same approach. These are offline replays of the car and rail sounds.

From the repository root run `dotnet run -c Release --project unity/Checks/Sound`
for the full mix checks. They cover both vehicles crossing the two tracks at
Anděl and Radlická, same-step rail and axle spacing, 50 km/h square and shallow contacts,
variable simulation step sizes, pause and relocation, rain and
shelter, a curb impact, both exterior coaches, faders and the passenger cabin.
The driven Radlická test still yields four axle attacks at 1.719, 1.894, 2.023
and 2.213 s.

Run `dotnet run -c Release --project unity/Tools/Soundscape/RailTyres/Replay`
for constant-speed single-track crossings, including 30, 60 and 144 Hz game
updates and 44.1, 48 and 96 kHz device rates. It compares the isolated layer
with the contribution measured inside the game mixer. Add `-- --wav --out
/path/to/output` to export the two versions at 90° and 10°. The 76 checks
include matching stereo to mono, callback splits, zero allocations, repeated
publications, stationary and parallel travel, and a 2 ms pause fade for the
isolated layer.

| GT at Anděl | Speed | Peak through game mixer | Peak in isolated tyre layer |
| --- | ---: | ---: | ---: |
| Square | 10 km/h | −19.6 dBFS | −18.8 dBFS |
| Square | 30 km/h | −13.4 dBFS | −14.3 dBFS |
| Square | 50 km/h | −12.4 dBFS | −12.0 dBFS |
| 10° | 30 km/h | −20.6 dBFS | −19.9 dBFS |
| 10° | 50 km/h | −18.1 dBFS | −17.6 dBFS |

The audio replays run offline. Unity’s C# references verify the Win64 player,
editor and editor tools at compile time. Speaker balance and perceived level
in the native player still need a listening pass.
