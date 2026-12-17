# Optional Xbox controls in the Windows player

This trial targets Windows 10 or later, Unity 6000.3.30f1 and the x64 Mono player. It needs no project settings, custom axes, native plug-in or extra package. An XInput-compatible controller can supply left-stick steering, RT to accelerate, LT to brake and hold for reverse, A to accept, B to hold the handbrake, X to recover, Y to cycle the camera and Menu to pause.

## Integration

The Windows player starts with the controller option off. Press **F8** or open **M → More Keys → Xbox** to opt in for this session. Press **F8** again to disable it. The option appears only on supported builds. The map shows the status. If it says RELEASE INPUTS, centre the stick and release the mapped buttons and triggers.

`PragueGame` owns one reader and samples once per opted-in update. The input profile and the walking, tram and photo contexts consume the same sample. Losing focus, pausing, resuming, changing seats, leaving a photo or opting out resets the reader. On reconnect, centre both sticks and release the triggers and buttons. Keyboard and mouse remain usable. See the [button chart](../Input/WalkPad/README.md).

## Design and limits

- Only an opted-in, focused read can initialize the system reader. The reader is omitted from Editor, non-Windows, non-x64, non-Mono and Unity test builds. Batch and Prague smoke runs skip binding. The console check uses a C# state provider.
- The player requests the OS system directory's fixed `xinput1_4.dll` with `LOAD_LIBRARY_SEARCH_SYSTEM32`. The only XInput export used is `XInputGetState`. It retains one module reference for player lifetime. Binding failure leaves the option unavailable until restart. No device names or identifying information are requested or logged. Unity and the OS can independently access controllers.
- A missing device costs at most one probe per quarter second during a continuous search, cycling through the four XInput slots. A responding slot stays selected. Each connected update reads that slot once, including while awaiting neutral. A failed read immediately returns neutral and the first retry prefers the previous slot. A disconnect and replacement entirely between polls may go undetected. A different XInput device or a virtual controller can occupy the first responding slot.
- InputProfile applies a 15% dead zone and a 1.5 steering exponent. Both triggers use independent linear travel above 5%. Either keyboard steering direction takes priority over the stick, and either pedal key takes both pedals. Opposing steering keys cancel and simultaneous W+S still sends both pedals at full travel. Either handbrake works.
- The Windows binding, driver cost and controller compatibility need an actual Windows test. Initial library loading and synchronous device queries may stall a frame. The managed allocation check covers only the .NET shim.

## Validation

Run `unity/Tools/Input/WalkPad/run_checks.sh` and the existing InputProfile, Driving, Walking, FootTraffic, Photo and Replay checks. Run the Unity metadata and reference compilation checks described in the project guide.

In a Windows player, test keyboard and mouse with the option off, then opt in with no pad and check frame times. Connect a pad while holding a trigger. Release all controls and try the next deliberate input. Check proportional steering and both triggers individually and together. Test braking into reverse, each command, mixed keyboard controls and map resume. Unplug under throttle, reconnect with a held button, switch focus, try two controllers and disable the option. Check neutral gating, the selected slot, frame times and sample allocations. Record the controller type and connection mode privately if needed. Keep device identifiers out of logs.

At a clear parking spot, hold the left stick forward as you get out and verify that walking waits for a fresh deflection. Check both trams, a bench, the print shop, photo mode and walking back to the car. Try **LB** during a drive, on foot and while composing a photo. Use **W/S** and **Up/Down** separately with the controller connected, including after leaving photo mode with a zoom key held.
