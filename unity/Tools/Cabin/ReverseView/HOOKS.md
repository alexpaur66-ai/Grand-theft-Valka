# Integrating ReverseView

These instructions describe the original proposal on its historical base. The current crossover uses the integrated path documented in [README](README.md).

`hooks.diff` is a zero-context diff against main `5c8d8d5`, made with `git diff -U0`:

- adds `Assets/PragueDrive/Cabin/ReverseMirrorShape.cs` and `CrossoverRearMirror.cs` (copies of
  [Runtime/](Runtime/)) and their `.meta` files (as `metadata.py --write` generates them);
- `CabinMirror.cs`: the fixed lens becomes fields with today's GT values, plus `Configure(...)`;
  the GT path is unchanged;
- `GtView.cs`: the crossover view creates `CrossoverRearMirror` under its cabin and routes `UpdateMirror` to it;
- `PragueGame.cs`: **I** toggles the live mirror in both cars (**O** still answers "Gloves are available
  in the GT"), and `LateUpdate` updates both views' mirrors, each only when that car is driven from the seat.

Apply and check from the repository root:

```sh
git apply --unidiff-zero --check unity/Tools/Cabin/ReverseView/hooks.diff
git apply --unidiff-zero unity/Tools/Cabin/ReverseView/hooks.diff
git diff --check
python3 -B unity/Tools/metadata.py                                  # 298 GUIDs, 0 added
dotnet run -c Release --project unity/Tools/Cabin/ReverseView/fixture   # shim run of the live path
dotnet run -c Release --project unity/Checks/Cabin                  # GT mirror checks unchanged
```

Verified in a scratch checkout of `5c8d8d5`: applies cleanly, `git diff --check` clean, metadata 0 added,
fixture and `Checks/Cabin` pass. Not compiled by Unity.

Docs to update at integration: `Tools/PlayerCar/README.md` says "The live mirror and gloves remain GT features".
