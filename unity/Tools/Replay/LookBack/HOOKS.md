# Unity replay integration

`PragueGame.Replay.cs` owns the replay state and sends only drawing updates while the player watches. `PragueGame.cs` records one frame after the live car is placed and its camera follows. The tape uses simulation time. The playhead uses unscaled time. Successful seat changes, vehicle switches and paint changes clear the current recording. Recovery, travel and safe-pose restores mark cuts within the current drive.

The replay view uses the recorded `RidePose` for shell, doors and wheels. It also uses the saved player lamp bits, weather preset, rain, speed, foliage clock and rendered junction lamp mask. `SignalHeadView` applies that mask without advancing the controller. `StreetShower` uses the recorded speed. `GtSkidView` shifts its shader clock over the retained strip ring. The same fixed-world camera query runs for every playhead position. Moving traffic, trams and residents are hidden, and the existing mixer receives its paused state. `StreetVehicles.SetReplayHidden` controls the live tram render and beam. Every coach in a multi-coach scene should follow the same visibility flag.

`EndReplay` restores the saved lens transform, field of view, weather and signal display before resuming. The car model and live `DriveCamera` tracking state stay in place throughout the replay. Keys that were still held must be released, and controller inputs return through the existing neutral gate. Map, mixer, focus loss and application pause leave replay through this same restoration path. F9 and LB are free-drive entry points.

`DrivePanel.Replay.cs` draws the scrub bar, rate, camera toggle, loop and return button. Space or Xbox A plays or pauses, arrows or D-pad scrub one second, Tab or RB changes speed, C or Y changes cameras, and L toggles loop. The timeline supports mouse drag. The clip stops at its end by default.

The [study replay](Replay/Program.cs) compares render-time suspension and wheel poses to a per-tick trace. It also checks visual flag timing, fixed-world chase clearance, precise seeking and the frozen interval. The older [DriveRecorder checks](../../../Checks/Replay) continue to exercise the compact body recorder separately.
