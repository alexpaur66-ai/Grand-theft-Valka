# Xbox walking and tram controls

The optional Windows controller shares the same input sample between driving and walking. Enable it with **F8** or **M → More Keys → Xbox**. The game starts with it off.

| Where | Control | Action |
|---|---|---|
| Driving | D-pad down | Get out when stopped with a clear door |
| Driving | LB | Review the last drive in replay |
| Driving, walking, seated or indoors | View | Enter photo mode |
| Walking | Left stick, L3 | Walk and strafe. Click to sprint until the stick returns to centre. |
| Walking, seated or riding | Right stick | Look around |
| Walking | A, Y | Interact or board a tram. Use Y at the car to get in. |
| Indoor walk | X, B | Choose a print at the counter or frame. Use B to close an inspection or cancel a choice. |
| Indoors | RB, LB | Next context choice, or next track with LB at home |
| On a bench | A, B, Y, left stick | Stand up |
| On a tram | A, RB, View | Request a stop or step off at the terminus. RB changes views and View opens photo mode. |
| Photo | Right stick, left stick up or down, LB/RB | Aim, zoom and roll |
| Photo | A, Y, X, B or View | Take a photo, frame a marked view, reset, or return |
| Map | A, Y | Accept or resume. Y plans a walk back to the parked car when offered. |
| Live play, map or photo | Menu | Pause or resume through the map |

Keyboard and mouse remain active. Keyboard movement takes priority on each axis. Opposing keys cancel that axis, including when a stick is held. The walker uses the same W/S and arrow-key resolution as driving. Release W/S after leaving photo mode before using them to move. Up and Down remain available.

Centre both sticks and release buttons and triggers after a focus change or reconnect. The adapter waits for neutral before rearming. In a new walking context, a held control must return to rest before it takes effect there. Both sticks have a 15% radial dead zone. Full right-stick travel looks at up to 160°/s horizontally or 110°/s vertically.

## Managed checks

Run `unity/Tools/Input/WalkPad/run_checks.sh` from the repository root. Set `DOTNET` to the .NET executable if needed. The checks use the production adapter and the walking controls with an injected C# XInput provider. They cover button dispatch, simultaneous keyboard and controller input, neutral latches, walking and re-entry at five frame rates, stick response, disconnection and allocations. See [runtime integration](HOOKS.md) and the [Windows player test](../../Editor/WindowsXboxInput.md).

Run [LiveCheck](LiveCheck/README.md) to walk and ride both trams through the game’s input dispatch with an injected controller.
