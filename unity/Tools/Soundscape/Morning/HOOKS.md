# Game hook (after #331)

`install.py` wires the layer into the sound code and adds a `DriveSound.Morning` flag. The flag stays `false` until the game sets it, so on its own the installer changes nothing you can hear.

Once the Morning look from #331 (`PragueAtmosphere.Look.Morning`) is on main, add one line in `PragueGame.Mix()` right after this existing line in `unity/Assets/PragueDrive/Runtime/PragueGame.cs`:

```csharp
            sound.Cockpit = !OnFoot && rig.InteriorSound;
            sound.Morning = LightPreset == PragueAtmosphere.Look.Morning && !Raining;
```

`MorningListener.At` also refuses any rain level of 0.02 or more, so a wet morning stays quiet even if the flag is left on.

Not compiled: this line needs #331's enum value and UnityEngine.
