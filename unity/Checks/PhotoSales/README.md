# PhotoSales check

Runs the photo-selling odd job without Unity: invented prices (90 Kč the first
time a listed view is sold, +20 blue hour, +30 moonlight, 25 Kč for repeats),
the sale into the café's `Wallet`, the on/off switch, and the print-shop menu
choice that triggers it (`PrintShopDesk.SellOption`).

```sh
cd unity/Checks/PhotoSales && dotnet run
```

The full shop walk (`Checks/PhotoLoop`) also drives the real `FlatView`
counter through the same sale. It is not in the CI suite list; adding it is the
owner's call.
