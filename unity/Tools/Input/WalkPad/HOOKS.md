# Runtime integration

[Input adapter comparison](hooks/WindowsXboxInput.diff) records the zero-context change from the original controller proposal to this integration. The runtime already includes these changes. Verify with `git apply --check --reverse --unidiff-zero unity/Tools/Input/WalkPad/hooks/WindowsXboxInput.diff` at the integration commit.

`WindowsXboxInput.Read` polls once per opted-in frame. Its cached `Raw` reading supplies both sticks and the physical buttons to `WalkPad.Step`. Native access and eligibility stay in the Windows adapter.

`PragueGame.ReadKeyboardPedals` resolves W/S and the vertical arrows, including the existing photo release guard. `ReadWalkInput` passes those resolved values to `WalkKeys.FromDigital`. It also supplies keyboard strafe and Shift, so opposing inputs retain the same behaviour with or without a controller.

`PragueGame.PadContext` assigns controller commands to the active car, walking, bench, indoor, tram, map or photo context. Menu is handled before live commands. Boarding fades and replay suppress walking commands. In live play on foot, `PauseOnly` removes inherited driving commands before challenge acceptance and recovery checks. Both trams share `TramInput`, which selects the coach from the player’s actual platform or seat.

`PragueGame.ResetControllerInput` resets both layers at focus, opt-in, seat and photo transitions and on map and replay resume. Keep both resets together when adding a control transition. `DrivePanel.Pad.cs` and `PhotoMode` show the current button chart.
