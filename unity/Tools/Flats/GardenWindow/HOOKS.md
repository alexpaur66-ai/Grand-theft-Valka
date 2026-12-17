# District integration

`Smichov/GardenWindow.bytes` holds the exterior planter and its planting. The district loads it after `Smichov/Konvarce` in [PragueGame.cs](../../../Assets/PragueDrive/Runtime/PragueGame.cs), so the planter is visible from the street and through the flat's clipped façade. The [mesh catalogue](../../../Assets/PragueDrive/Packs/MeshPack.cs) checks that the resource is present. [PhotoWalk](../../PhotoWalk/world.py) reads the same pack alongside the district geometry.

From the repository root, regenerate the pack and reports with:

```sh
python3 -B unity/Tools/Flats/GardenWindow/window_box.py --pack unity/Assets/PragueDrive/Resources/Smichov
python3 -B unity/Tools/Flats/GardenWindow/window_box.py --check
python3 -B -m unittest discover -s unity/Tools/Flats/GardenWindow
```

The planter fits the existing sill and remains in world space throughout a visit. The interior geometry, walking plan and baked room light transfer are in `Resources/Flats/Hill.bytes` and `HillPlan.csv`.
