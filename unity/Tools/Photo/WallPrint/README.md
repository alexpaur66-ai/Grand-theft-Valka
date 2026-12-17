# Bring a Fotografie print home

At the Fotografie counter, press **E** to choose a recent photo or the shop’s sample, **T** to cycle, and **E** to order. The print is now available to hang in either flat. [Print shop guide](../../Flats/PrintShop/README.md)

At either home frame, press **Shift+E** to preview the newest shop print. **T** cycles through up to four ordered prints and the frame’s original linocut. **E** hangs the preview. Press **Esc** or walk away to restore what was hanging. Outside the chooser, **E** frames your latest photo and **T** controls the stereo. Both frames keep their own selection for the drive.

## Where the prints go

The two slots are the existing interactive photo mounts. [slots.py](slots.py) reads the exact `print` batch vertices from `Resources/Flats/Hill.bytes` and `City.bytes`, the `use,print` row of each plan, and recomputes the same quad from the Flats generator as a cross-check. Output: [slots.json](slots.json).

| Slot id | Flat | Mount (m) | Centre above floor | Generator drift |
| --- | --- | --- | --- | --- |
| `hill.sofa` | Na Konvářce garden flat, print over the sofa | 0.984 × 0.656 (3:2) | 1.694 m | 0.08 mm |
| `city.hall` | Anděl photographer’s flat, print in the hall | 0.984 × 0.656 (3:2) | 1.584 m | < 0.01 mm |

Both mounts face into their rooms (`drawn_normal_dot` 1.0). The existing landscape mount fits the whole exposure at its original aspect. A 16:9 shot shows 0.984 × 0.554 m. A 405 × 720 portrait shows 0.369 × 0.656 m, centred with mount paper on either side.

## Runtime

The counter shares the reduced texture it already keeps for the drive when an order is confirmed. The rack tracks four recent orders and two individual home selections. A texture can appear in both rooms and at the shop with a single allocation. Selectors and hanging use in-memory handles for this drive. [Runtime wiring and ownership](HOOKS.md)

## Checks

```sh
python3 -B unity/Tools/Photo/WallPrint/slots.py --check
dotnet run -c Release --project unity/Checks/WallPrint
dotnet run -c Release --project unity/Checks/PrintShop
dotnet run -c Release --project unity/Checks/FootTraffic
```

The production check covers the two mounts and print fit, confirmation and cancellation, independent room choices, recency, and releasing a shared texture after its final use. The PrintShop check covers ordering and the route through the shop. The FootTraffic check walks to both home frames and verifies that stepping out of reach restores the last committed print. The prototype `Runtime/` and `Checks/` directories record the design study. The game and production checks use the implementation under `Assets/PragueDrive`.
