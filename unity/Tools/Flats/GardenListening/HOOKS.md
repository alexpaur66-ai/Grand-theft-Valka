# Integration

Base: main `5c8d8d5`. From the repository root:

```sh
git apply --unidiff-zero unity/Tools/Flats/GardenListening/hooks.diff
cp unity/Tools/Flats/GardenListening/Runtime/GardenVent.cs unity/Assets/PragueDrive/Flats/
cp unity/Tools/Flats/GardenListening/Runtime/FlatView.GardenVent.cs unity/Assets/PragueDrive/Runtime/
python3 -B unity/Tools/Flats/GardenListening/vent.py --pack unity/Assets/PragueDrive/Resources/Flats
python3 unity/Tools/metadata.py --write
```

`metadata.py --write` adds three `.meta` files, for `Flats/GardenVent.cs`, `Runtime/FlatView.GardenVent.cs` and `Resources/Flats/GardenListening.bytes`. The GUIDs are path-derived.

## What the diff changes (21 lines added, 6 changed)

- `Runtime/FlatView.cs`:
  - Owns one `GardenVent` and exposes `RoomEnclosure`.
  - Gives the vent E before the picture frame, lamp and stereo in `Prompt` and `Use`, after the exit and print-shop checks.
  - On the first garden-flat load, calls `LoadVent`.
  - On entry, sets the wall low-pass from the vent instead of the fixed 2150 Hz and calls `EnterVent`.
  - In `Step` (garden flat only), advances the vent, updates the low-pass and calls `ShowVent`.
  - In `Exit`, settles the vent silently.
  - The three Unity calls are declared as partial methods.
- `Sound/DriveSound.cs`: a new optional `roomEnclosure = 1` on `UpdateDrive` scales the room's enclosure, which HillCourts and the walk signal read. It applies indoors only, never on the tram.
- `Runtime/PragueGame.cs`: passes `roomEnclosure: flats.RoomEnclosure`.
- `Packs/MeshPack.cs`: `Flats/GardenListening` is added to the required list.
- `Checks/PhotoLoop/PhotoLoop.csproj`: compiles `Flats/GardenVent.cs`, which `FlatView.cs` now uses.

## Verified in a scratch checkout of `5c8d8d5`

- `git apply --unidiff-zero --check` and `git diff --check`: clean.
- `dotnet run -c Release --project unity/Checks/PhotoLoop`: exit 0, no FAIL. It compiles the patched `FlatView.cs` with its shims and drops the partial calls.
- `dotnet run -c Release --project unity/Checks/Packs`: exit 0, no FAIL. Output includes `decoded and checked winding in Flats/GardenListening.bytes  3 batches, 692 vertices, 912 triangles`.
- `python3 unity/Tools/metadata.py`: 299 unique GUIDs (3 added), references intact.
- `python3 -B -m unittest discover -s unity/Tools/Flats`: 53 tests OK (3 skipped), unchanged.

Not verified: a Unity editor compile of `FlatView.GardenVent.cs`, `DriveSound.cs` and `PragueGame.cs` (`Tools/CheckEditorCode.py` needs a Unity 6 editor), the Windows player and the offline Vulkan gallery.

## Merge notes

- #283's CityLamp hook changes the same places:
  - In `FlatView.cs`, both diffs add one line after each `if (InShop) ...` in `Prompt` and `Use`, and one line after `room.Root.SetActive(false);`.
  - Both diffs edit the same `MeshPack.cs` required-list line.
  - When combining them, keep both additions. Ownership does not interact, because CityLamp is Anděl-only and the vent is garden-flat-only.
- The `UpdateDrive` call in `PragueGame.cs` gains one named argument at the end.
