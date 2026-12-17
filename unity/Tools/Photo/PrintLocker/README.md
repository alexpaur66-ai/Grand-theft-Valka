# PrintLocker (tasks 410–412)

Collect a print of your own photo from a parcel locker on the Ženské domovy lawn edge, then hang it at home in either flat. Prototype only: new files under this folder; nothing is installed.

## How it plays

1. Take a photo (U), as today.
2. Walk to the locker's control panel and face it. **E / A**: "Print your latest photo here". **E / A** again confirms; **Esc / B** or walking away cancels.
3. The print waits in the one compartment. **E / A** collects it. It is handed to the existing home-frame list (`WallPrintRack.Offer`, origin `ShopPrint`), exactly like a Fotografie order.
4. Drive or walk home. At either frame (`hill.sofa` in the Na Konvářce flat, `city.hall` in the Anděl flat), the existing **Shift+E / X** chooser hangs it.

A full compartment is never overwritten by plain E: E collects. **Shift+E** (keyboard) asks "Replace the waiting print / Esc Keep it" and only a second E replaces. On the controller, collect first, then print again. No new keys or buttons; outdoors the controller only has A = Interact and B = Cancel, both existing (`WalkPad.cs`).

## The locker

Three parcel lockers are placed by [`Smichov/Terminal/radlicka.py`](../../Smichov/Terminal/radlicka.py) from © OpenStreetMap contributors points (ODbL 1.0; see the [Terminal README](../../Smichov/Terminal/README.md)). Cabinet sizes, bearings and door layouts there are estimates and original art. [`locker_site.py`](locker_site.py) reads those rows, the obstacle table of `Resources/Smichov/Ground.bytes` (PG01) and the walker half-size from `WalkContacts.cs`, and writes [`locker.json`](locker.json) and [`Runtime/PrintLockerSite.g.cs`](Runtime/PrintLockerSite.g.cs).

| | Locker 0 (chosen) | Locker 1 | Locker 2 |
| --- | ---: | ---: | ---: |
| Cabinet centre X, Z (m) | −124.655, −362.266 | −130.608, −371.266 | −129.264, −366.096 |
| Use point X, Z | −124.059, −361.364 | −131.059, −372.491 | −129.495, −365.203 |
| Panel face → use point | 0.386 m | 0.406 m | 0.446 m |
| 0.28 m square at use point: gap to nearest obstacle | 0.054 m | 0.050 m | 0.050 m |
| Walker positions clear of obstacles and accepted (2 cm grid) | 1,662 (0.665 m²) | 1,645 | 1,715 |
| Look direction that faces the panel | 167.0° ± 60° | 71.0° ± 60° | 133.9° ± 60° |

Rule: largest square clearance at the use point, then largest area. Locker 0 is OSM feature 17604257958785.

**Measured** (from committed data): cabinet rows match the PG01 obstacles exactly; square-vs-box gaps use the exact separating-axis test against every PG01 row within 4 m. **Design values**: 5 cm margin, 0.60 m use radius, ±60° facing cone, panel position from the `parcel_art.locker` drawing. The square is world-aligned, so its clearance is the same at every heading; heading only decides facing. At the use point, world headings 135°, 180° and −135° are accepted; 0°, ±45°, ±90° are refused.

## Run

From the repository root (Python 3, stdlib only; .NET 8 for the check):

```sh
python3 -I -B unity/Tools/Photo/PrintLocker/locker_site.py --check
python3 -I -B -m unittest discover -s unity/Tools/Photo/PrintLocker -p 'test_*.py'
dotnet run -c Release --project unity/Tools/Photo/PrintLocker/Check
python3 -I -B unity/Tools/Photo/PrintLocker/install.py            # dry run
```

[`check-output.txt`](check-output.txt) is the last check output.

## Checks

- Python: 9 tests (site data current, real 0.28 m walker, three placed lockers, clear use points, chosen area > 0.5 m², not from behind or facing away; installer dry run writes nothing, applies once on a scratch copy, refuses a second run and CRLF).
- .NET: 32 checks with the production `WallPrintRack.cs` and `PrintShopDesk.cs`. C# `InReach` (float32) accepts 2,478 grid cells vs 2,474 in Python (float64), within 0.25%. ±55° accepted, ±65° and back-to-panel refused, far and NaN refused, behind the cabinet refused. Missing photo, oversize, out of reach, Esc cancel, walk-away cancel, print, newer photo does not destroy the waiting print, Shift+E asks first and Esc keeps it, explicit replace releases the old print once, car trip keeps the waiting print, collect hands it to the rack, hang in the Na Konvářce flat then the Anděl flat with one handle, a refused offer keeps the print in the locker, a lost texture is forgotten, end of drive releases everything, no handle released twice. 0 B allocated over 100,000 prompt polls.
- `python3 unity/Tools/metadata.py`: 0 GUIDs added.

## Integration (`install.py`, not applied)

Copies `PrintLocker.cs` and `PrintLockerSite.g.cs` to `Assets/PragueDrive/Flats/` and `FlatView.PrintLocker.cs` to `Assets/PragueDrive/Runtime/`, and makes six anchored one-line edits in `FlatView.cs` (constructor, street prompt and action when no flat door is near, `CancelPrintChoice`, `ReleaseUnused`, `Dispose`). Each anchor must match exactly once; CRLF or an existing install is refused. Then run `python3 unity/Tools/metadata.py`. `PragueGame.cs` is unchanged: it already calls `flats.Prompt(walk)` and `flats.Use(walk, …, shift)` on foot outdoors and `flats.CancelPrintChoice()` on Esc / B.

## Still needed

- Unity editor or player run: not done. `FlatView.PrintLocker.cs` and the six edits have not been compiled (they need UnityEngine).
- The compartment does not open visibly and there is no sound; the HUD line is the only feedback.
- The print is not physically carried; once collected it is in the home-frame list for this drive only, like a shop order. Nothing is saved between drives.
- No check that another prompt (bench, crossing, tram) competes at the use point; the nearest bench and crossing were not measured.
- Only locker 0 is active. The other two stay scenery.
