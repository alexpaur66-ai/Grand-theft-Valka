# Smíchov tram

A cream and red single car runs north on Radlická, turns east along Plzeňská, stops at Anděl and turns south towards Na Knížecí. The opening view catches the coach braking four metres before its halt. Start free drive, look back towards the stop and wait about ten seconds to see the door cycle, warning bell and departure.

## Ride in the carriage

[Play the route](../../README.md#ride-from-anděl-to-nádražní) · [See both windows and the aisle](../../../docs/unity/Tram-seats.jpg) · [Rain through the windows](../../../docs/unity/Tram-rain.png)

The service is a short, original game route on the mapped rails. The far stop is a game terminus near Nádražní. The door landings, route height, eye poses and gaps are measured from the [generated district](../TramRide/README.md). This is not a current Prague timetable.

Walking to a door and pressing **E** reserves it. A closing door reopens from its current angle. If the coach has passed, the scene briefly fades and a fresh service draws up. Boarding needs a stationary coach with fully open doors and a clear route past the parked car. The passenger never takes control of a moving vehicle. **C** moves between three fixed eyes in the carriage. **E** in motion rings a two-note chime once. At the end, **E** checks all three landings in order and stays aboard if the pavement is blocked.

`TramVisit` switches seats and transfers the visitor under a 200 ms fade in each direction. Walking collisions stay on for people outside. The rider has a camera and listener inside the coach and no extra pedestrian body. Both the crowd distance check and traffic visibility follow the rider. The rain mask follows the moving roof and lower deck.

The [30-second preview](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Andel-tram-ride.mp4) shows the same two window angles on a 24 fps offline Vulkan clock from 8 to 38 seconds into the opening service. It cuts to the left seat at 7.5 seconds of film time. The sound check replays those camera and coach states through the game mixer at 48 kHz. At 16 seconds it rings the request. The video adds 4 dB and a short final fade. This is a timed preview of the assets and sound. Native graphics, controller response and live audio device latency still need a player check.

```sh
dotnet run -c Release --project unity/Checks/FootTraffic
dotnet run -c Release --project unity/Checks/TramCabinSound
dotnet run -c Release --project unity/Checks/Sound -- --ride-wav ride.wav
```

FootTraffic runs the entire walk, wait, ride, walk back and entry through the original car door using real traffic and residents. It also blocks landing pads in order. The Tram check holds a blocked exit for two minutes, compares the baseline service under normal driving and tests late waits at 10, 60 and 144 Hz.

## Listen from the platform

The game places three doorway sounds along the right side of the moving car. The motor follows the actual folding motion. The latch releases at the start of opening, a loose step settles as the leaves reach their stops, and three short tones mark closing. Stop in the GT and compare the driver's seat with the chase view. The window glass softens and narrows the outside sound. The **Street** fader in **F2** controls both the tram and doors.

[The 14-second comparison clip](../../../docs/unity/Andel-platform.mp3) uses a stationary listener near the middle doorway. The game synth runs at 48 kHz on a simulated 60 Hz clock. The MP3 adds 8 dB and brief end fades. These commands produce the original stereo WAV and the door mechanism on its own.

```sh
dotnet run -c Release --project unity/Checks/Sound -- --andel-wav platform.wav
dotnet run -c Release --project unity/Checks/Sound -- --tram-doors-wav doors.wav
```

## Evidence and licence

[Track.csv](../../Assets/PragueDrive/Resources/Transit/Track.csv) and [ReturnTrack.csv](../../Assets/PragueDrive/Resources/Transit/ReturnTrack.csv) are derived databases, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via Protomaps, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Keep the attribution and a link to the machine-readable data with distributed builds. The [district rail data](../Smichov/data/ROADS.md) supplies the centreline. Track heights follow adapted DMR 5G terrain from ČÚZK, 2026 ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). The two Anděl stops use U1040Z1 and U1040Z2 in the [December 2016 public transport extract](../Smichov/data/SOURCES.md#independent-transit-check) by Rainer Kujala, Christoffer Weckström and Richard Darst, CC0 1.0.

The 1,265 m track follows the same welded branches as the painted rails. Samples are a metre apart. X is east, Z is north and wire height is relative to the starting terrain. The line number, destination pairing, terminal locations, speed limits, stop duration and vehicle details are artistic choices. The timetable does not represent an actual service.

The artwork comes from this project's [original tram](../../../src/tram.js) and riders. The baker supplies new destination boards, enamel shading, pressed glass lenses and curved normals. It uses the existing Barlow Condensed SemiBold font and the GT's contact texture. An open door reveals the entry steps. Both services are optional stops during free driving.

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

The [return service](../TramRide/ReturnTrip/README.md) shares the coach mesh and has its own destination displays, lights, doors, corridor and collision boxes. The return replay and FootTraffic checks cover both directions and the platform transfer on foot.
