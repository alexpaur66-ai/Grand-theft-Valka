# WalkPad: get out and walk with the Xbox controller

Tasks 326–328. A small, .NET-testable translator that turns the controller the
player has already opted into (F8, `WindowsXboxInput`) into the game's on-foot
vocabulary: getting out and back in, analog walking, looking, sprint, interact,
cancel, tram, home and photo choices. Driving stays exactly as it is.

Base: main `64232c9`. Only this folder is new. Nothing here is loaded by the game
until the hooks in [HOOKS.md](HOOKS.md) are applied. No native code, no packages.

## Button chart

| Where | Control | Does | Same as |
|---|---|---|---|
| In the car | D-pad down | Get out (game still checks speed and door room) | F |
| In the car | View | Photo mode | U |
| In the car | everything else | unchanged driving adapter (RT, LT, left stick, A, B, X, Y, Menu) | |
| On foot | Left stick | Walk, analog (half travel past the dead zone = half speed) | W A S D |
| On foot | Left stick click | Sprint on; ends when the stick comes back to rest | Shift |
| On foot | Right stick | Look (160°/s yaw, 110°/s pitch at full tilt) | mouse drag, ← → |
| On foot | A | Interact: doors, benches, flats, shop, walk button, tram stop | E |
| On foot | Y | Get in | F |
| On foot | B | Cancel a print choice or shop inspection only; never opens the map | Esc |
| On foot | View | Photo mode | U |
| Indoors | X | Choose a shop print | Shift+E |
| Indoors | RB / LB | Next (print, wall print, music) / next track | T / N |
| On a bench | A, B, Y or push the left stick | Stand up | any move key |
| On the tram | A | Request stop / get off at the end | E |
| On the tram | RB | Tram view | C |
| Photo mode | Left stick up/down | Zoom | W / S |
| Photo mode | LB / RB | Roll | Q / E |
| Photo mode | A | Shutter | Space |
| Photo mode | B or View | Leave without the map | Esc / U |
| Map | Y | Walk back to the car (when offered) | Home |
| Anywhere | Menu | Map / pause (already handled by the drive adapter) | M / P |

## Rules it keeps

- **Pause and map first.** On the frame Menu is pressed WalkPad returns nothing, and every control
  still held stays dead until released.
- **Neutral latch.** Any change of place (getting out or in, sitting, boarding, map, photo, indoors)
  latches every held button and each stick separately. A control does nothing until it has returned
  to rest. Holding the stick forward while getting out does not walk you off; holding Y after getting
  in does nothing in the car.
- **Keyboard fallback.** Keys win per axis (W/S over the stick's forward, A/D over strafe), Shift always
  sprints, mouse look is untouched. With the controller off, unfocused or disconnected the output is
  the keyboard alone.
- **Focus loss and disconnect** reset WalkPad. On reconnect a held control waits for neutral, as the
  drive adapter does.
- **Stick drift.** A 15 % radial dead zone (the adapter's value); a resting stick inside it is exactly
  zero, so there is no slow creep or turn.
- **Rate independence.** Look is degrees per second times the frame time, capped at the game's 0.1 s.

## Checks

From the repository root:

```sh
unity/Tools/Input/WalkPad/run_checks.sh          # DOTNET=/path/to/dotnet if not on PATH
```

It runs the replay against the shipped adapter, then applies `hooks/WindowsXboxInput.diff` to a scratch
copy, checks it with `git diff --check`, runs the existing `unity/Checks/WindowsXboxInput` check (8 of 8)
on the patched copy and the replay again with the adapter checks: **91 checks pass**. Results on this
container:

- Chart: 38 of 38 context/button pairs produce exactly the documented command and nothing else.
- Out and back with the real `DriveModel` and `WalkModel` at 10, 30, 60, 144 and 240 Hz: D-pad down gets
  out, a stick held through the exit does not move the walker, 6.66 m walked on the stick at every rate, a closed-loop half turn on the right stick, walk back, Y gets in. All five rates pass.
- Analog: 0.575 tilt walks at 0.840 m/s, full at 1.680, L3 sprint at 4.600, 0.14 drift at 0.000.
- Look: one second of full right plus half up gives 143.11° yaw and −49.20° pitch at every rate (the
  diagonal is clipped to the unit circle), within 0.001°.
- Taps: a 50 ms press at a random phase is seen 1000 of 1000 times at 30–240 Hz and 517 of 1000 at
  10 Hz; edges come from the once-per-frame read, the same limit the drive adapter has.
- Cost: 1,000,000 steps, 0 bytes allocated, about 0.04 µs per step.

Nothing ran in Unity or with a real controller.
