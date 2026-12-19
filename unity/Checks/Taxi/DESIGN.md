# Taxi fares (odd job), design notes

Press **End** to go on or off duty (a letter or chord nobody uses; the integration officer assigns the final key with the key sheet). While on duty and driving any car on the Anděl to Pod Děvínem route, a fare appears on the right-hand pavement 110 to 260 m ahead and waves. Stop within 8 m (under 1.5 m/s) and they get in. The destination street goes on the map pin. Stop within 30 m of that street's marked point (under 2 m/s) and the fare is paid into the session wallet. A fare left waving for 2 minutes, or 250 m behind, walks off. No fail state, no time limit.

All numbers are **game design, not Prague tariffs and not measured**: 40 Kč flag + 30 Kč per straight-line km, rounded to 5 Kč, minimum 70 Kč; radii and timings as above (`TaxiFare.cs`, `TaxiJob.cs`).

Measured or taken from project data: the route (`Smichov/Route.csv`), the pavement (`Smichov/Ground.bytes`), street names and points (`Names/Streets.txt`, © OpenStreetMap contributors, ODbL 1.0). Destinations: Radlická, Křížová, Na Konvářce, Pod Děvínem, K Závěrce, Plzeňská, Děvínská, filtered to those Wayfinding can lead a car to (today Radlická and Děvínská fail the 15 m road snap and are never offered).

Files under `Assets/PragueDrive/Jobs/Taxi/`: `TaxiFare` (prices and radii), `TaxiJob` (states and payment), `TaxiHail` (fare spot and destinations), `TaxiDuty` (Unity driver, primitive-shape passenger, HUD line), `Runtime/PragueGame.Taxi.cs` (self-start, skipped in smoke and batch runs, plus the few private members it needs). `TaxiDuty.Enabled` is the off switch.

Money goes through `Wallet.Earn(int)` today. After the shared-wallet packet lands, change `PragueGame.TaxiPay` to `Earn(kc, "taxi fare")`.
