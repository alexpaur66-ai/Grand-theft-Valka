# Delivery check

`dotnet run -c Release --project unity/Checks/Delivery` loads the production plans, route, ground and map directory, builds the live directory the way `FlatView` does (flats, Fotografie, café) and a scratch one, and checks the delivery odd job without Unity.

- Pickups are exactly the Fotografie and café doors; a parcel needs the player within 3.5 m.
- Drops are only existing `DistrictDirectory` points (public stops, road arrivals, the two flats, route end). Points within 60 m of each other count as one place, points under 150 m from the shop are left out, and a point is kept only if the map pin accepts it and its road trace connects from the shop's parking approach. Each shop gets 6 to 10 drops (8 today).
- A scripted run takes a parcel, drives to the drop at 10 m/s, stops inside the ring and asserts the payment (fare plus time bonus, or fare only when late), the wallet line, no payment while passing at speed or from 30 m away, one parcel at a time, hand-back without cost, and twelve parcels visiting all drops with no immediate repeat.
- The fare (60 Kč + 0.06 Kč per straight-line metre, 5 Kč steps), the bonus (half the fare), the par time (30 s + 1.5 × straight line at 9 m/s) and the radii are design values, not measured ones.

The key (`Backspace`), the HUD line, the map pin and the wallet payment through `Wallet.Session` live in `Runtime/PragueGame.Delivery.cs` and need a player check on Windows.
