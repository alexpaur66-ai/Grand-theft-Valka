# Remembered parking

Stop on a clear stretch of road for one second, then get out. Stay near the car and open the pause map. Choose **Remember parking**, press **T**, or press **RB** on the controller. Each save is explicit and replaces the previous spot. Exit the game normally to keep it for the next launch.

The title keeps its usual Anděl scene. With a usable saved spot it offers **Enter / A** to continue in the saved car, or **R / X** to start at Anděl and keep the bookmark. **Delete / LB** or **Forget** on the title or pause map clears it. With no usable bookmark, **Enter / A** starts at Anděl as usual. The map's **Remember parking** action is available outdoors near the car, outside the explorer and mixer.

The game checks the rounded pose before saving and checks the current district before continuing. All four wheels must be on actual road triangles. The car must be clear of rail centrelines, scenery, moving vehicles and residents. The save also checks the live player's footprint against the car. At least one door must have the same swept landing and escape path used by **F**. This uses the world's fixed walking square with a 0.28 m half-width. A changed route with a shifted station can invalidate the saved spot. An obstruction that appears since launch sends the player to Anděl and keeps the bookmark for another visit.

The desktop player uses only `PragueDrive.RememberedParking.v1` and leaves changes to Unity's normal quit flush. The editor, batch and smoke builds bypass the local store. The older study key has no effect on the production title. The C# record uses bounded coordinates, a version, stable vehicle IDs and an integrity checksum. Vehicle IDs and display names live in `ParkingVehicles` in `ParkingRecord.cs`. The physical checks derive the current envelope and wheel positions from `DriveModel.ContactBox`, `Side` and `End`. The original player keys 0 and 1 retain their meanings for the GT and crossover. The City Saloon uses key 2 and must restore explicitly, even when the crossover is unavailable. A new drivable profile needs an explicit identifier, availability and switch mapping before its records can continue.

## Checks

```sh
dotnet run -c Release --project unity/Checks/ParkingMemory
python3 -B unity/Tools/Input/WalkPad/LiveCheck/run.py
python3 -B unity/Tools/metadata.py
```

The rule check uses the real district and an in-memory store. LiveCheck starts fresh game instances from the same isolated store, drives title acceptance with Enter and A, and checks input suppressions, an occupied destination, corruption, and forgetting. Its tram loop begins from a restored spot and still checks boarding, alighting, the walk back and live F9 transitions. These are managed gameplay checks. Native player input and the desktop preference flush remain unverified here.
