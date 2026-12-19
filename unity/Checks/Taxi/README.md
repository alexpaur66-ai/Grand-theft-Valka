# Taxi check

`dotnet run -c Release --project unity/Checks/Taxi` runs the taxi odd job without Unity (net8.0, not in CI).

It checks the fare formula, the pickup and drop radii and speeds, the job states (off duty, looking, waving, riding, paid, walked off), payment into the real `Wallet` exactly once, kerb spots for fares on the production route and ground bake (on baked pavement, clear of obstacles, right of the direction of travel, 110 to 260 m ahead), and destination streets from the production street table that Wayfinding can lead a car to.

The Unity side (`Jobs/Taxi/TaxiDuty.cs`, `Runtime/PragueGame.Taxi.cs`) is not compiled by this check. It needs a Windows build and a drive.
