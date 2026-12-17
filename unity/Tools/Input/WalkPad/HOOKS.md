# WalkPad hooks

Line numbers are for main `64232c9`. Steps 1 and 2 are a checked patch; steps 3–9 are callsites to
edit by hand in `PragueGame.cs`, `PragueGame.Tram.cs` and `PhotoMode.cs` (not compiled here, they need Unity).

## 1. Adapter: expose the full reading

`hooks/WindowsXboxInput.diff` is a zero-context diff. Apply from the repository root with

```sh
git apply --unidiff-zero unity/Tools/Input/WalkPad/hooks/WindowsXboxInput.diff
```

It adds `Raw(...)` (all 16 button bits and both sticks of the last successful poll, zero otherwise)
and `XboxDriveInput.PauseOnly()`. The drive behaviour is unchanged: the existing WindowsXboxInput
check passes 8 of 8 on the patched file.

## 2. Move the translator

Copy `WalkPad.cs` to `unity/Assets/PragueDrive/Runtime/` (or `InputProfile/`) with a new `.meta`, then
run `python3 unity/Tools/metadata.py`.

## 3. Read once per frame (`PragueGame.Update`, after line 839)

```csharp
readonly WalkPad walkPad = new WalkPad();   // field next to `controller` (line 160)

controller.Raw(out ushort rb, out short rlx, out short rly, out short rrx, out short rry);
var walkKeys = new WalkKeys((Held(KeyCode.W) ? 1 : 0) - (Held(KeyCode.S) ? 1 : 0),
    (Held(KeyCode.D) ? 1 : 0) - (Held(KeyCode.A) ? 1 : 0), Held(KeyCode.LeftShift) || Held(KeyCode.RightShift));
var foot = walkPad.Step(PadContext(), useController && controller.Status == XboxInputStatus.Connected,
    new WalkPadSample((PadButtons)rb, rlx, rly, rrx, rry), Time.unscaledDeltaTime, walkKeys,
    pad.WasPressed(XboxDriveButtons.Pause));

WalkPadContext PadContext() =>
    State == Mode.Map ? WalkPadContext.Map : State == Mode.Photo ? WalkPadContext.Photo :
    State != Mode.Driving ? WalkPadContext.Off : !OnFoot ? WalkPadContext.InCar :
    OnTram ? WalkPadContext.OnTram : seats.Active ? WalkPadContext.Seated :
    Indoors ? WalkPadContext.Indoors : WalkPadContext.OnFoot;
```

Call `walkPad.Reset()` wherever `controller.Reset()` is called (PragueGame.cs lines 540, 587, 631, 661, 684, 757, 765, 778, 885).

## 4. Integration hazard on main today: mask the drive buttons on foot

While walking, `State` stays `Driving`, so an opted-in pad's **X calls `Recover()` (line 919, 930)**,
which resets the walker into the car on the street, and **A calls `AcceptChallenge()` (line 932)**.
Before line 909 (`bool w = Held(KeyCode.W)...`) add

```csharp
if (OnFoot && State == Mode.Driving) pad = pad.PauseOnly();
```

so Menu still opens the map and the map keeps A (the map branch at 841 runs before this line).

## 5. Commands (OR into the existing key checks)

| Line | Existing | Add |
|---|---|---|
| 844 | `Input.GetKeyDown(KeyCode.Home)` | `\|\| foot.Has(WalkCommand.WalkBack)` |
| 851–852 | `LeavePhoto(false)` on Esc / U | `\|\| foot.Has(WalkCommand.LeavePhoto)` |
| 853–854 | `photo.Tick(w-s, e-q)` | add `foot.Zoom`, `foot.Roll`, each clamped to −1..1 |
| 857 | Esc cancel branch | enter it also on `foot.Has(WalkCommand.Cancel)`, but skip the `ToggleMap()` fall-through at 870 for Cancel |
| 881 | `Pressed(KeyCode.U)` | `\|\| foot.Has(WalkCommand.Photo)` |
| 920 | `changeSeat = Pressed(KeyCode.F)` | `\|\| foot.Has(WalkCommand.ChangeSeat)` |
| 934 | bench rise keys | `\|\| foot.Has(WalkCommand.Rise)` |
| 943 | `Pressed(KeyCode.E)` | `\|\| foot.Has(WalkCommand.Interact) \|\| foot.Has(WalkCommand.ChooseShopPrint)` |
| 945 | `chooseShopPrint = Shift held` | `\|\| foot.Has(WalkCommand.ChooseShopPrint)` |
| 980 | `T` indoors | `\|\| foot.Has(WalkCommand.Next)` |
| 990 | `N` indoors | `\|\| foot.Has(WalkCommand.Music)` |
| Tram 75, 83 | `Pressed(KeyCode.E)` | `\|\| foot.Has(WalkCommand.Interact)` (pass `foot` into `TramInput`) |
| Tram 80 | `Pressed(KeyCode.C)` | `\|\| foot.Has(WalkCommand.TramView)` |
| PhotoMode 98 | `Input.GetKeyDown(KeyCode.Space)` | add a `bool shutter` argument to `Tick` and OR it |

## 6. Walking (`Walk`, lines 598–624)

Pass `foot` in. Replace the keyboard-only axes with the frame's values (keyboard priority is already
applied inside WalkPad) and add the look deltas to the mouse ones:

```csharp
yaw += foot.Yaw; pitch += foot.Pitch;                         // after line 610
Person.Step(dt, foot.Forward, foot.Right, foot.Sprint, yaw, pitch);  // line 624, was keyboard ints
```

`visit.Look` and `seats.Step` (612–620) get the same `yaw`/`pitch`, so tram and bench look work too.
Keep the `go`/`stop` keyboard path for driving.

## 7. Map text

Add the chart rows to **M → More Keys → Xbox**. The status line already shows RELEASE INPUTS while the
adapter waits for neutral.

## 8. Check after integrating

Rerun `run_checks.sh`, `unity/Checks/WindowsXboxInput`, `Walking`, `InputProfile` and `Driving`, then on
Windows: get out at speed (refused), get out at rest with the stick held, walk, sprint, sit and stand,
board and leave the tram, choose a shop print, take a photo, open the map from each place, unplug while
walking, alt-tab while walking.
