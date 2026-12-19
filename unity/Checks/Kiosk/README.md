# Kiosk snacks check (packet N4)

`dotnet run --project Checks/Kiosk` runs the pure logic in `Economy/Kiosk/KioskMenu.cs`: wallet drop, ledger, wrap, stall reach, and E yielding to a parked car or the café door. The Unity side (`PragueGame.Kiosk.cs`, `KioskRunner.cs`) is not compiled in the cloud.

Prices and item names are design values. Stall positions are OSM-measured (ODbL): grocery and bar from CornerShops/shops.json (PR 395, not merged yet), Anděl kiosk from OSM way 651254368 projected with `Tools/Smichov/data/projection.py`. Facing, door side and whether each point is on the pavement are unknown.
