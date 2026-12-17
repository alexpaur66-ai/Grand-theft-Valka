# Suggested hooks (not applied)

These touch shared runtime and resources, so they are for the integrator.

1. **Resource.** Copy `ReturnTrack.csv` to `Assets/PragueDrive/Resources/Transit/ReturnTrack.csv` (with a `.meta`) and keep the ODbL credit from `unity/Tools/Tram/README.md`: the centreline comes from the same `tram.json` rail sections.
2. **Second coach.** `StreetTram` already works on this track unmodified. Construct a second instance from `Transit/ReturnTrack` alongside the present one. For this instance `TramStop.Andel` is the boarding stop beside Nádražní and `TramStop.FarEnd` is Anděl U1040Z2, so name the wrapper's properties for the player (for example `ReturnBoarding`, `ReturnAnděl`) rather than reusing `AtTerminus`.
3. **Input.** At the Nádražní terminus, after the rider steps off (`PragueGame.Tram.cs`, `Transfer.Leave`), offer "E    Wait for the tram to Anděl" when `TramVisit.AtStop` is true for the return boarding landing. Use the same `visit.Call` → `RequestWait` → `Board` path with the second coach. Its first answer is `Moved` (fade, coach placed) or `Arriving`, exactly as at Anděl today.
4. **Arrival.** On the return coach, `SafeAlighting` at `FarEnd` means Anděl U1040Z2. The existing release handling (try the landings, stay aboard if all are blocked) works there; all three landings pass.
5. **Junction.** Attach `Signals(...)` for the return coach with its own slot, or confirm with SignalCycles that no slot is needed. The two envelopes never overlap (closest 0.19 m) but they pass close in the junction.
6. **Checks to add to `unity/Checks/Tram` and `FootTraffic`** once the resource exists: the `ReturnRide` and `Obstructions` cases in `Replay/Program.cs` can move there unchanged apart from the file name.
