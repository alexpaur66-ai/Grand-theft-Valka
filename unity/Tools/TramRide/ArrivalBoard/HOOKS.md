# Integration (against main 5c8d8d5)

These are the archived study hooks. The current game uses [the production implementation](PRODUCTION.md).

1. Copy `Runtime/ArrivalBoard.cs`, `Runtime/ArrivalBoardView.cs` and `Runtime/ArrivalBoards.cs` to `unity/Assets/PragueDrive/Transit/`.
2. `python3 unity/Tools/metadata.py --write` (adds 3 GUIDs), then `python3 unity/Tools/metadata.py` (0 added).
3. `git apply --unidiff-zero unity/Tools/TramRide/ArrivalBoard/hooks.diff`. It adds one field in `PragueGame.Tram.cs`, creates the boards right after `vehicles.Signals(...)`, and steps them right after `vehicles.Step(Car, dt, body)`, so they only advance in active play.

Verified in a scratch checkout of `5c8d8d5`: the diff applies, `git diff --cached --check` is clean and `metadata.py` passes with 3 GUIDs added. Not compiled in Unity.
