# Bedside light integration

[CityLamp.cs](../../../Assets/PragueDrive/Flats/CityLamp.cs) and the lamp pack are installed. [hooks.diff](hooks.diff) records the original experiment against `9be6478`. Reapplying it to this checkout would duplicate the controls.

* [FlatView](../../../Assets/PragueDrive/Runtime/FlatView.cs) adds the fixture pack only to the city flat. It checks the active home, the side of the partition, reach and the nearest existing action before offering the switch. The lamp remembers its state for this session.
* The bulb sits behind two open annular rims. The narrow spokes support the shade. The pack uses the same surface finish as the rest of the flat with material kind 17 for the linen, pilot and bulb.
* [PragueRoom.hlsl](../../../Assets/PragueDrive/Resources/Shaders/PragueRoom.hlsl) masks illumination using depth and lateral distance from the partition. FlatView clears both vectors on exit. Keep `_PragueRoomLamp` and `_PragueRoomLampZone` after the existing tram and room uniforms to preserve the forward shader layout.
* [PhotoLoop](../../../Checks/PhotoLoop/Program.cs) walks from the hanging print to the switch and operates it through the real interaction method. It checks the bulb coordinates, return visit, street and second flat. The smaller [check](check/) covers allocation and nearest-action cases.

To rebuild the pack after editing the fixture, run `python3 -B unity/Tools/Flats/CityLamp/lamp.py --pack unity/Assets/PragueDrive/Resources/Flats` and repeat the [checks](README.md#reproduce).
