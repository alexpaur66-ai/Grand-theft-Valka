# Prague Drive key sheet

One page for playing. Keyboard only; the Xbox pad is listed in `unity/Tools/Input/WalkPad/README.md`.
Generated from `unity/Tools/KeyMap/keymap.json` (`python3 -I unity/Tools/KeyMap/keymap.py sheet`), so it matches the code.
Checked against main (with #374) and open PRs #378, #379, #381 and #383.

Mouse: drag the left button to look around, scroll to zoom.

**Move**

- `W` Accelerate, or walk forward
- `S` Brake and reverse, or walk back
- `A` Steer or strafe left
- `D` Steer or strafe right
- `Up` Same as W
- `Down` Same as S
- `Left` Steer or turn left
- `Right` Steer or turn right
- `Shift` Manoeuvre slowly
- `Space` Handbrake

**Car**

- `G` Horn
- `B` Hold to look back
- `C` Cycle camera view
- `Q` Indicator left
- `E` Indicator right
- `H` Hazard lights
- `Z` Cycle paint while stopped
- `I` Live centre mirror (saloon: hint only)
- `O` Driving gloves (GT)
- `T` Valka Radio on or off
- `N` Radio next track
- `L` Headlamps
- `F5` Switch car (GT, crossover, saloon, classic)
- `LeftBracket` Cycle driving feel: Standard, Arcade, Heavy, Drift
- `RightBracket` Cycle chase-camera feel: Standard, Action, Cinematic, Locked

**Walk**

- `C` Tram: switch seats or view
- `E` Use: door, bench, flat, tram, object
- `T` Next print, item or track
- `N` Next music at home
- `L` Change ceiling light
- `F` Get out of or into the car

**Photo**

- `W` Lens zoom in
- `S` Lens zoom out
- `Space` Shutter
- `Q` Camera down
- `E` Camera up
- `F` Frame a marked view
- `U` Freeze street and take photos
- `U` Leave photo mode
- `R` Reset photo view
- `Tab` Hide the photo controls

**Replay**

- `Left` Seek earlier, or fader down
- `Right` Seek later, or fader up
- `Space` Pause or play
- `C` Chase or high chase camera
- `L` Loop clip
- `Tab` Normal, half or quarter speed
- `F9` Replay last 10 seconds, or leave it

**Map**

- `Up` Previous list row or fader
- `Down` Next list row or fader
- `T` Remember parking spot
- `R` Restart at Anděl
- `R` Continue saved parking
- `X` Recover to the route
- `Enter` Start, resume or accept
- `Num Enter` Same as Return
- `Enter` Select place, or go
- `Esc` Pause with the map (also cancels shop choices)
- `Esc` Back out one step
- `M` Open or close the map
- `P` Same as M
- `Tab` Browse the district from the map
- `/` Search places
- `Delete` Clear destination
- `Delete` Forget remembered parking
- `Home` Plan the walk back to the car
- `1 to 6` Go to a place: 1 to 6 (Anděl, Radlická, Křížová, Na Konvářce, Pod Děvínem, K Závěrce)

**Look**

- `Tab` Hide or show instruments
- `J` Route hints on or off
- `K` Cinematic or clear lens
- `V` Sound on or off
- `F2` Mixer open or close
- `F8` Xbox controller on or off

**World**

- `Y` Cycle light: afternoon, wet, blue hour, moon
- `F3` Rain shower on or off
- `F4` Present-day or original light
- `F6` Driver temper: calm, normal, hot
- `F7` Street busy level: surveyed, busier, busiest
- `F10` Lived-in or tidy Anděl
- `Semicolon` City ambience on or off

**Notes**

- Many keys change meaning by place: for example **C** is the camera in the car, the tram view on foot and the camera in a replay. The sheet lists each meaning once; `keymap.json` has the exact places.
- **F10** (lived-in or tidy Anděl) arrives with PR #378; it works only once that is merged.
- **F7** is street busyness on main. PR #383 (picture quality) also binds F7. The check fails there until one of them moves, so that quality key is not on this sheet yet.
