# Controller round trip

From the repository root with Python 3 and .NET 8 installed, run:

```sh
python3 -B unity/Tools/Input/WalkPad/LiveCheck/run.py
```

Set `DOTNET` to a specific .NET executable if needed. The runner generates and builds the dispatch sample in a fresh system temporary directory and prints its location. It needs only the installed SDK and the checked-out sources and data.

The injected controller gets out of the parked GT, walks to Anděl, rides to Nádražní and steps off. It crosses to the opposite platform, rides back to Anděl and follows the in-game walk-back route to the original car. The check also exercises held and fresh button presses across a seat change, map search and pause, the photo zoom release guard, keyboard fallback after disconnect and the neutral guard after switching cars.

The runner compiles the game's current input dispatch methods and the full replay partial alongside the walking, crowd, signal, traffic and tram models. LB, A and the D-pad open, pause and scrub the recorded replay of Anděl. The check compares the recorded residents, the Ostrovského saloon and both tram services, and checks that live positions and pedestrian obstacles are restored. F9 then seeks from dry weather to raised umbrellas and back before restoring the live weather and both platform displays. Exit and re-entry, paint and body changes clear the player, street and resident histories. Travel and recovery retain both sides of a same-time cut. An unexpected reset fails the test.

Source extraction errors report the source file and line. Input or capture failures report the frame and the player's position. The harness uses headless view adapters. Unity presentation, photo capture and physical device behavior still need a player check.

The parking scenario starts separate game instances on the same fake store. It checks explicit map saves for all three cars, Enter and A at the title, held and fresh presses, an occupied or corrupt bookmark, the Anděl start and Forget. The tram round trip then starts from a restored GT. The fixture has no access to desktop PlayerPrefs.

The driving sequence taps F5 from the stopped GT and again from the crossover. Holding W and the camera button through the second change leaves the new saloon still. The test changes its paint, checks the left door, re-enters on Y, drives with a fresh pedal, checks refusal while moving, pauses and brakes. A final F5 restores the GT at the same pose and empties every replay history.
