# Hill courts runtime wiring

`PragueGame.Mix` passes the scene's rain, daylight and occupied door states to `DriveSound.UpdateDrive`. The same physical listener and view direction used for footsteps and passing vehicles go into `HillCourtsAcoustics`. Occlusion tests read the existing `SightLine` cells and the measured `CameraTops.csv` heights. The resulting listener is a value in `DriveFrame`.

`DriveSynth.DetailBlock` runs `HillCourtsSound` before the Surroundings and Master gain and the output limiter. It resets the layer on a scene change. The layer releases current events during pause or mute and resumes its schedule from the same sample. A new arrival or recovery rearms the local event schedule. Neither thread allocates per update while the layer plays.

The standalone checker links the production synthesizer source. The full Sound project also links the world listener and uses the installed geometry for its occlusion and routing checks. See [the walk and audition notes](README.md).
