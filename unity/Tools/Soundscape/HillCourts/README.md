# Sounds along the garden verge and north court

Two original procedural layers give quiet walks a sound of their own. Along Na Konvářce, short woody knocks and dry rake strokes carry from the garden verge. In the Ženské domovy north court, short groups of plate bounces, cup taps and a wire-drainer rattle suggest a shared service area. The sounds and their placement are fictional.

[Hear the two sounds in isolation](../../../../docs/unity/Hill-courts-digest.mp3) · [Garden path before and after](../../../../docs/unity/Garden-path-AB.mp3) · [North court after dusk, before and after](../../../../docs/unity/North-court-after-dusk-AB.mp3)

Each comparison plays the same 6.25-second walk twice. The second pass adds the local sound. The offline mix follows the production walker and listener through the baked street, with traffic and residents. Levels in the samples are raised for listening. Speaker output in a Unity player still needs checking.

| Walk | Where to listen | What to listen for |
| --- | --- | --- |
| Na Konvářce | Follow the steps and footpath near the arched garden gate. The yard work gets clearer toward the verge farther south. | Short groups of logs being stacked, followed by a rest or a few rake strokes. Rain and moonlight pause new garden phrases. |
| Ženské domovy | From Ostrovského, follow the north-court path toward the main entrance. The clinks come from the west side of the court. | A few glazed plate rims or pieces of cutlery. The sound carries at dusk and in rain. The central block softens it on the other side. |

The garden source sits at ground level on the verge south of the gate, away from the playable flat entrance. The court source uses a fictional shared service opening at the south edge of the public north court. The models make no claim about any actual room, household or activity.

## Existing sound along the walks

`survey.py` reads the installed traffic lanes, tram alignment and crowd routines, then applies the distance and turn formulas for the traffic and street synths. The table represents each existing sound at its nearest or loudest local point. The valley bed, distant clock and rain are omitted from the survey.

| Place | Nearest lane | Cars | Garden birds | Tram | Total of surveyed local sources |
| --- | ---: | ---: | ---: | ---: | ---: |
| Na Konvářce arched gate | 12.4 m | 0.34 | 0.98 | 0 | 1.32 |
| Na Konvářce verge | 14.6 m | 0.29 | 0.77 | 0 | 1.05 |
| Ženské domovy central path | 18.3 m | 0.22 | 0 | 0.08 | 0.30 |
| Ženské domovy service edge | 25.8 m | 0.13 | 0 | 0.11 | 0.24 |

The garden birds close to the gate sing in bursts. The yard work starts farther south and rests between phrases, leaving room for a bird's call and answer. The court mostly hears distant road and tram sound. The grid search in [spots.csv](spots.csv) also includes points inside footprints and shows how the surrounding sources taper away from the streets.

## Mixer

[HillCourtsAcoustics](../../../Assets/PragueDrive/Sound/HillCourtsAcoustics.cs) resolves the listener on the game thread. Three lines across each source estimate how much it is screened by fixed walls. Surveyed fence tops allow sound over a low wall. An obstructed source retains some quieter, darker sound. The listener's view sets stereo bearing. A closed car cabin or a flat reduces the exterior sound, and an open car door partly restores high frequencies and level. The flats have fixed windows.

[HillCourtsSound](../../../Assets/PragueDrive/Sound/HillCourtsSound.cs) and [CourtCrockery](../../../Assets/PragueDrive/Sound/CourtCrockery.cs) mix into the game’s Surroundings bus. Events are built from damped oscillator modes and filtered noise. The two schedules follow separate random streams. An arrival gives them 2.5–6.5 seconds of quiet before the first phrase. Pausing freezes the timing and releases sounding voices. Map travel clears pending sound, and the synth sleeps outside the 42 m garden or 30 m court reach.

## Checks and audition

```sh
python3 -I unity/Tools/Soundscape/HillCourts/survey.py --check
dotnet run -c Release --project unity/Tools/Soundscape/HillCourts/Check
dotnet run -c Release --project unity/Checks/Sound
dotnet run -c Release --project unity/Tools/Soundscape/HillCourts/Check -- --wav /tmp/hill-courts.wav
```

The tone audition uses +12 dB to make the isolated layer easy to hear. The full Sound checks use the installed terrain and form the production mix. They cover wall and fence occlusion, ear direction, rain and moonlight, door attenuation, crowd mix, Surroundings, pause and output from 22.05 to 192 kHz. The standalone checks also measure timing, restart after a map jump, file-level stereo and mono, and zero callback allocations.
