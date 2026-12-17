# Rail tyre integration

`DriveSound.OnEnable` builds a wheel contact detector for each service alignment, `Transit/Track.csv` and `Transit/ReturnTrack.csv`, plus the mapped parallel `Transit/RadlickaOpposite.csv` section.
`WheelRails` uses the simulation's wheel centres for the active car. Camera
interpolation, the HUD and the visible tram positions are independent of the
contact geometry.

The detector waits for the wheel to leave the 30 mm dead band before publishing
a hit. Each mailbox entry keeps its measured `RailPulse.CrossSpeed`, the
interpolated contact time and the confirmation time. A late confirmation can
start immediately in the next callback. Two hits available in one callback
keep their fractional spacing. Both running tracks have separate slots for every wheel and rail. The disjoint return and Radlická sections share the second track’s slots. A teleport, pause or stopped simulation drops pending
attacks.

`DriveSynth` mixes [the tyre layer](../../../Assets/PragueDrive/Sound/RailTyreSound.cs)
before the street reflections, cabin filter, limiter and master fader. The road
fader applies per sample. The wetness is `Rain × (1 − 0.65 × RainRoadCover)`,
using the same damped surface value as the spray. The old sampled knock has
been replaced in the road bus. The other buses and the two tram voices run
independently of the wheel contact layer.
