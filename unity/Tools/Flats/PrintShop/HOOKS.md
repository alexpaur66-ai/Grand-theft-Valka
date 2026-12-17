# Fotografie runtime notes

The shop uses the existing `FlatVisit` and `WalkModel`. `PrintShopPlan.csv` supplies the street door, interior contacts and action points. `PrintShop.bytes` supplies the static room and the separately enabled print mount. `FlatView.PrintShop.cs` owns the shop interactions. The flat plans and their generated packs use their existing paths.

`FlatView.RegisterMap` adds a shop landing at local depth −0.644 m. The driving pin uses the verified Anděl parking approach, and on foot it retargets to that landing. The fictional shop occupies the south-facing frontage of game building 35184401000473. The window views use the active room's cutaway plane and the shared district. The exterior glazing, display and signs come from the established façade bake.

The successful photo save callback sends the rendered frame to `FlatView.KeepPhoto`. The view makes one immutable copy of at most 960 × 720 pixels and shares it with the current session's print choices. The desk holds up to four choices and the hung print. The two home mounts can retain the textures they are displaying, for a maximum of seven distinct reduced photos plus the sample. When the desk releases a frame, `FlatView` checks the current exposure and both homes before destroying it. The sample is generated locally and has its own lifetime. The shop receives only the captures handed to it by this callback.

The pendant lights and light table use the existing independent baked light channels. The indoor audio mix carries through the visit, with terrazzo and the door mat selected by the walking contact. The outdoor weather still changes the view and its light. Local shower sprites are hidden during the shop visit. The print inspection overlay closes at the wall, on stepping away, in photo mode and on entry to the map.

Rebuilding the room requires the existing flat-bake dependencies and Blender 4.3.2. The anchor is shared between the walking plan and the artwork. Both files must be regenerated together if the door or furnishings move.

```sh
python3 -B unity/Tools/Flats/PrintShop/build_shop.py --bake --out unity/Assets/PragueDrive/Resources/Flats
python3 -B unity/Tools/metadata.py
dotnet run -c Release --project unity/Checks/PrintShop
```
