# Runtime hook for the saloon cabin (sketch, not compiled)

The player saloon does not exist in the runtime yet: the Dynamics and Coachwork groups add the car itself. This note says how a `SaloonCabin` class would drive this pack once it does. It follows the existing [CrossoverCabin.cs](../../../Assets/PragueDrive/Cabin/CrossoverCabin.cs) pattern and the angle convention of [CabinReadings.cs](../../../Assets/PragueDrive/Cabin/CabinReadings.cs) (an upright needle at a positive angle points left). No C# was compiled or run for this packet.

1. Run `install.py --apply`, then `python3 unity/Tools/metadata.py`. That adds `Resources/Car/SaloonCabin.bytes` and its `.meta`; no other file changes.
2. Load the pack with `MeshPack` under the saloon's suspended body transform. Batches `Trim`, `Markings` (unlit), `Mirror` and `Glass` are already in body coordinates.
3. Parent each moving batch to its own child transform at the pivot in `anchors.json` and set, every presented frame:

```csharp
// Values from anchors.json; local rotations in the body frame.
static readonly Quaternion Column = Quaternion.Euler(22f, 0f, 0f);  // wheel.tilt_deg
static readonly Quaternion Dials = Quaternion.Euler(20f, 0f, 0f);   // dials.tilt_deg

wheel.localRotation = Column * Quaternion.AngleAxis(-17f * steerAngle, Vector3.forward); // steer_ratio, sign as CabinReadings.Wheel
speed.localRotation = Dials * Quaternion.AngleAxis(120f - 240f * Mathf.Clamp01(Mathf.Abs(kph) / 160f), Vector3.forward);
fuel.localRotation  = Dials * Quaternion.AngleAxis(145f - 70f * fuelFraction, Vector3.forward);
temp.localRotation  = Dials * Quaternion.AngleAxis(-145f + 70f * tempFraction, Vector3.forward);
clutch.localRotation = Quaternion.AngleAxis(-18f * clutchPedal, Vector3.right);   // pedals.travel_deg
brake.localRotation  = Quaternion.AngleAxis(-18f * brakePedal, Vector3.right);
throttle.localRotation = Quaternion.AngleAxis(-18f * throttlePedal, Vector3.right);
```

4. Seat camera: position `eye`, pitch 8° down, 68° vertical field of view, near plane 0.08 m, as the GT seat view. The checks below assume these values.
5. The drive model has no fuel or coolant state. Until it does, hold the fuel needle at a fixed fraction and let the temperature needle rise with engine time; say so in the player notes.
6. Hide the #280 body's own placeholder interior blocks (in `Inserts`) in the seat view, or rebuild the body without them as `scene.Shell` does. Otherwise the old seat and dash boxes overlap this cabin.
