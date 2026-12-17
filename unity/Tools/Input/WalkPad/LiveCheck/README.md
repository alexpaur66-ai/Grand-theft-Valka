# Controller round trip

From the repository root with Python 3 and .NET 8 installed, run:

```sh
python3 -B unity/Tools/Input/WalkPad/LiveCheck/run.py
```

Set `DOTNET` to a specific .NET executable if needed. The runner generates and builds the dispatch sample in a fresh system temporary directory and prints its location. It needs only the installed SDK and the checked-out sources and data.

The injected controller gets out of the parked GT, walks to Anděl, rides to Nádražní and steps off. It crosses to the opposite platform, rides back to Anděl and follows the in-game walk-back route to the original car. The check also exercises held and fresh button presses across a seat change, map search and pause, replay separation, the photo zoom release guard, keyboard fallback after disconnect and the neutral guard after switching cars.

The runner compiles the game's current input dispatch methods alongside the walking, replay, signal, traffic and tram models. It checks its source extraction boundaries and reports source file names and line numbers or the frame and player position on failure. Unity presentation, photo capture and physical device behavior still need a player check.
