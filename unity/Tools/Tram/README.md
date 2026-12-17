# Smíchov tram

A cream and red single car runs north on Radlická, turns east along Plzeňská, stops at Anděl and turns south towards Na Knížecí. The opening view catches the coach braking four metres before its halt. Start free drive, look back towards the stop and wait about ten seconds to see the door cycle, warning bell and departure.

## Listen from the platform

The game places three doorway sounds along the right side of the moving car. The motor follows the actual folding motion. The latch releases at the start of opening, a loose step settles as the leaves reach their stops, and three short tones mark closing. Stop in the GT and compare the driver's seat with the chase view. The window glass softens and narrows the outside sound. The **Street** fader in **F2** controls both the tram and doors.

[The 14-second comparison clip](../../../docs/unity/Andel-platform.mp3) uses a stationary listener near the middle doorway. The game synth runs at 48 kHz on a simulated 60 Hz clock. The MP3 adds 8 dB and brief end fades. These commands produce the original stereo WAV and the door mechanism on its own.

```sh
dotnet run -c Release --project unity/Checks/Sound -- --andel-wav platform.wav
dotnet run -c Release --project unity/Checks/Sound -- --tram-doors-wav doors.wav
```

## Evidence and licence

[Track.csv](../../Assets/PragueDrive/Resources/Transit/Track.csv) is a derived database, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via Protomaps, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Keep the attribution and a link to the machine-readable data with distributed builds. The [district rail data](../Smichov/data/ROADS.md) supplies the centreline. Track heights follow adapted DMR 5G terrain from ČÚZK, 2026 ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). The [district elevation model](../Smichov/data/ELEVATION.md) supplies the estimated grade. The stop uses U1040Z1 in the [December 2016 public transport extract](../Smichov/data/SOURCES.md#independent-transit-check) by Rainer Kujala, Christoffer Weckström and Richard Darst, CC0 1.0.

The 1,265 m track follows the same welded branches as the painted rails. Samples are a metre apart. X is east, Z is north and wire height is relative to the starting terrain. The line number, destination pairing, terminal locations, speed limits, stop duration and vehicle details are artistic choices. The timetable does not represent an actual service.

The artwork comes from this project's [original tram](../../../src/tram.js) and riders. The baker supplies new destination boards, enamel shading, pressed glass lenses and curved normals. It uses the existing Barlow Condensed SemiBold font and the GT's contact texture. An open door reveals the entry steps. Boarding is outside the scope of free driving.

## Saloon finish

[See the same view through the carriage before and after the change](../../../docs/unity/Tram-saloon.jpg). These are offline Vulkan renders of the game meshes and materials. The coach finish reflected the outdoor sky across the entire ceiling. For the Unity bake, `line22({splitInterior:true})` gives the ceiling and the floor a separate matte material. It reuses the enamel texture with a top projection across the floor. The web game keeps its existing draw calls. The pack check guards the new finish and the UVs.

## Rebuild and check

Use Node 24 with the repository dependencies installed by `npm ci`, Python 3 with NumPy, Pillow, Shapely 2.1 or later and Playwright, and a local Chromium. Run from the repository root.

```sh
python3 unity/Tools/Tram/bake.py
dotnet run --project unity/Checks/Tram -c Release
dotnet run --project unity/Checks/Packs -c Release
```

Pass `--chromium PATH` to select a specific browser executable. The baker bundles the original model in memory and blocks browser network requests. It writes five assets under [Resources/Transit](../../Assets/PragueDrive/Resources/Transit).

[StreetTram](../../Assets/PragueDrive/Transit/StreetTram.cs) positions each bogie from two axle contacts and stretches the pantograph to the overhead wire. The driver scans the upcoming rail corridor for the GT. Three moving rectangles represent the body and the narrower ends. After arrival at the southern terminus the service can restart only while both end points are over 145 m from the player.

The .NET check uses the same motion code, contact boxes and baked district as the game. It exercises departures at four frame rates, a car stopped on the rails, a direct impact, recovery, terminal visibility and a full service cycle. The pack check validates winding and texture references. In Unity Play mode, also check the overhead contact on a bend, the folding leaves beside the Anděl sign, the brake lamps and the stereo position of the bell.
