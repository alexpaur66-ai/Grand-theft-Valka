# Integration hook for CrowdAttention (base `0f77bd2`)

Nothing here is applied to shared runtime files. These are the edits Astra would make to try it in the game. Line numbers are from `0f77bd2`.

1. Copy `CrowdAttention.cs` to `unity/Assets/PragueDrive/Crowd/CrowdAttention.cs` and let Unity create its `.meta`. It uses `System.Numerics`, `Stride`, `StreetLife` and `SightLine` only.

2. `Crowd/StreetCrowd.cs`, fields and constructor (after `gait = new PavementGait(...)`, about line 144):

```csharp
readonly CrowdAttention attention;
readonly CrowdAttention.Subject[] subjects;
/// <summary>Player state for glances and the horn startle. Set before Step.</summary>
internal CrowdAttention.Stimulus Player { get; set; }

// in the constructor
attention = new CrowdAttention(street.Residents.Length, new SightLine(ground.Obstacles));
subjects = new CrowdAttention.Subject[street.Residents.Length];
```

The SightLine built from `ground.Obstacles` matches `Wayfinding` (static walls and poles only). Passing `vehicles.Boxes` as the moving set would also stop looks through buses and parked cars, at the cost of one more loop per ray.

3. `StreetCrowd.Reset` (about line 271): add `attention.Reset();` after `gait.Reset();`.

4. `StreetCrowd.Step` (about line 279), after `street.Step(...)`:

```csharp
CrowdAttention.Capture(street, subjects);
attention.Observe(subjects, Player, dt);
```

5. `StreetCrowd.Draw` (about line 297), right after `gait.Apply(pose, street, i, dt);`:

```csharp
attention.Apply(pose, i);
```

It runs before `patches.Add` and `rig.Present`. Footprints use the feet, which it never changes.

6. `Runtime/PragueGame.cs`, before `crowd.Step(...)` (about line 993):

```csharp
crowd.Player = new CrowdAttention.Stimulus
{
    OnFoot = OnFoot && !OnTram && !Indoors,
    InCar = !OnFoot && !OnTram && !Indoors,
    Horn = !Indoors && !OnTram && Held(KeyCode.G),      // same condition as sound.UpdateDrive
    Player = OnFoot ? new System.Numerics.Vector3(walk.X, walk.EyeY, walk.Z)
                    : new System.Numerics.Vector3(Car.X, ground.Sample(Car.X, Car.Z).Height + 1, Car.Z),
    CarSpeed = Car.Speed,
};
```

`OnFoot`, `OnTram` and `Indoors` are the existing PragueGame properties. Check the names on the integration head. When the player is on the tram or indoors, both flags are false and everyone settles back. Pausing passes `dt = 0`, which changes nothing. A jump of more than 4 m (recovery, tram, flat exit) resets all reactions.

## What to check in the editor

* Walk towards a waiting passenger at Na Knížecí from the front. About four in five look up for 0.9–1.8 s, then look away and do not look again for 6–12 s.
* Approach the same person from behind or past a shelter wall: no turn.
* Sit in the GT at rest within 9 m of the bus island, then press G once: people within about 8 m flinch (head back, shoulders up 18 mm), and those facing the car turn briefly. A second horn within 10 s gets a smaller reaction.
* Seated people, the parcel customer, umbrellas and conversations keep their poses. Conversations only flinch.
