# Integration

Base: main `9be6478`. From the repository root:

```sh
git apply --unidiff-zero unity/Tools/Flats/CityLamp/hooks.diff
cp unity/Tools/Flats/CityLamp/Runtime/CityLamp.cs unity/Assets/PragueDrive/Flats/
python3 -B unity/Tools/Flats/CityLamp/lamp.py --pack unity/Assets/PragueDrive/Resources/Flats
python3 unity/Tools/metadata.py --write
```

`metadata.py --write` adds `Flats/CityLamp.cs.meta` (MonoImporter, GUID `c0ed26f4…`) and `Resources/Flats/CityLamp.bytes.meta` (TextScriptImporter, GUID `4ab7deeb…`). Both GUIDs are derived from the path, so they are the same on every machine.

## What the diff changes (35 lines added, 7 removed)

- `Runtime/FlatView.cs`: builds one `CityLamp` for the Anděl plan; checks `bedside.Owns(Inside)` before the picture frame in both `Prompt` and `Use`; loads `Flats/CityLamp` under the City room root the first time the flat is loaded; sets `_PragueRoomLamp` (bulb in district metres, w = on) and `_PragueRoomLampZone` in `Sync`, and clears the lamp in `ClearWindow`.
- `Resources/Shaders/PragueRoom.hlsl`: `BedsideLamp()` and three edits in `RoomSurface`: warm fill, incident light, and glow for material kind 17.
- `Resources/Shaders/PragueSurface.shader`: declares the two globals.
- `Packs/MeshPack.cs`: `Flats/CityLamp` in the required list.
- `Checks/PhotoLoop/PhotoLoop.csproj`: compiles `Flats/CityLamp.cs`, which FlatView now uses.

## Verified in a scratch checkout of `9be6478`

- `git apply --unidiff-zero --check` and `git diff --check`: clean.
- `dotnet run -c Release --project unity/Checks/PhotoLoop`: all PASS (it compiles the patched `FlatView.cs` with its Unity shims and walks into both flats).
- `dotnet run -c Release --project unity/Checks/Packs`: all PASS, including `decoded and checked winding in Flats/CityLamp.bytes  1 batches, 1094 vertices, 964 triangles`.
- `python3 unity/Tools/metadata.py`: 296 unique GUIDs, references intact.

Not verified: a Unity editor compile of the shader, the Windows player, and the offline Vulkan gallery.
