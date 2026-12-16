# Destination reach report

Run `dotnet run -c Release --project unity/Checks/DestinationReach` from the repository root with .NET 8. It exits with 1 on any invariant failure. Two runs gave byte-identical output.

The check compiles the shipped `DistrictDirectory`, `StreetSearch`, `DrivePin`, `Wayfinding`, `FreeDriveMap` and `DistrictGround` sources unchanged and reads the shipped `Streets.txt`, `Places.txt`, `Route.csv` and `Ground.bytes`. No game data is edited.

## What it does

1. **Collects every directory row** a player can select: the twelve rows of the empty search, plus the row each of the 47 street names returns when typed in full. 59 distinct rows (Kesnerka and Křížová appear as both stop and street).
2. **From each of the six starts**, selects the row the way `DrivePanel.Select` does (`Pin.Set(x, z, name, snap: false)`), then `Pin.Update` with the car at the start.
3. **Routed trips** must have a finite polyline, start within 2.5 m of the car, end within 2.5 m of the pin, and show metres equal to the polyline length. The car is then moved along the shown line in 1 m steps. Guidance must stay on until it reports arrival. The worst rise in shown metres between steps is recorded.
4. **Unrouted trips** and the same pin **on foot** must show the straight-line distance with no trace.
5. **For comparison only**, the same point is set with the 15 m map-click snap (`snap: true`) and tried again.
6. **Surface proxy.** For each routed line from start 1, the baked ground is sampled every 0.5 m at the centre and at ±0.915 m (`DriveModel.HalfWidth`), and each segment is tested against baked obstacles with `SightLine`. This is a surface and wall proxy only. It does not sweep the GT body, parked cars, kerbs, gradients or traffic.

**Connectivity** below means the shipped planner returns a road trace. It does **not** confirm drivable clearance. Physical clearance along the main line and detours is covered elsewhere (`Checks/RecoveryStress`, `Checks/SideStreets`, `Checks/Driving`).

## Result on main `a17c85e`

This includes the extended Wayfinding from #77.

```
59 directory rows × 6 starts

direct only (36): Bieblova (Street), Dobříšská (Street), Děvínská (Street), Franty Kocourka (Street), Kartouzská (Street), Ke Koulce (Street), Kesnerka (Street), Klicperova (Street), Koulka (Street), Kováků (Street), Lidická (Street), Mrázovka (Street), Na Bělidle (Street), Na Doubkové (Street), Na Neklance (Street), Na Skalce (Street), Na Zatlance (Street), Nad Kesnerkou (Street), Nad Koulkou (Street), Nádražní (On foot), Ostrovského (Street), Pajerova (Street), Pod Barvířkou (Street), Pod Brentovou (Street), Pod Kesnerkou (Street), Radlická (Street), Stroupežnického (Street), Tetínská (Street), Toyen (On foot), U Dívčích hradů (Street), U Nikolajky (Street), Vackové (Street), Za Ženskými domovy (Street), náměstí 14. října (Street), Šiklové (Street), Štefánikova (On foot)
direct; snap routes (5): Anděl (Stop), Křížová (Stop), Bozděchova (Street), Kutvirtova (Street), Plzeňská (Street)
routed (18): Dívčí hrady (Hill start), Správa sociálního zabezpečení (Stop), Pod Konvářkou (Stop), Konvářka (Stop), Kesnerka (Stop), Plzeňská / Radlická (Junction), Radlická / Křížová (Junction), Křížová / Na Konvářce (Junction), Na Konvářce / Pod Děvínem (Junction), Pod Děvínem / K Závěrce (Route end), K Závěrce (Street), Karla Engliše (Street), Kroupova (Street), Křížová (Street), Na Konvářce (Street), Pod Děvínem (Street), Pod Závěrkou (Street), U Starého židovského hřbitova (Street)

PASS  finite lines, endpoints within 2.5 m, metres match the line, arrival on every routed trip, walking and unrouted pins are straight lines
0 invariant failures
```

| Destination | Kind | Point x, z | Gold gap m | Ground | Exact pin | Routed starts | Route m (min–max) | Pin→line m | 15 m snap | Snap routes | Surface share ±0.915 m | Wall crossings | Worst rise m |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Anděl | Stop | -74.0, -5.9 | 2.9 | Cobble | direct; snap routes | 0/6 | – | – | 2.9 m | 6/6 | – | – | – |
| Dívčí hrady | Hill start | -106.1, -1950.6 | 0.0 | Asphalt | routed | 5/6 + 1 at start | 358–2465 | 0.00 | 0.0 m | 5/6 | 100.0 % | 0 | 0.00 |
| Křížová | Stop | 135.0, -1039.2 | 12.4 | Grass | direct; snap routes | 0/6 | – | – | 12.4 m | 6/6 | – | – | – |
| Správa sociálního zabezpečení | Stop | 144.1, -1367.7 | 0.5 | Asphalt | routed | 6/6 | 203–1597 | 0.47 | 0.5 m | 6/6 | 100.0 % | 0 | 0.00 |
| Pod Konvářkou | Stop | 80.6, -1832.2 | 0.7 | Asphalt | routed | 6/6 | 29–2079 | 0.68 | 0.7 m | 6/6 | 100.0 % | 0 | 0.00 |
| Konvářka | Stop | -143.8, -1934.2 | 1.1 | Asphalt | routed | 6/6 | 41–2506 | 1.12 | 1.1 m | 6/6 | 100.0 % | 0 | 0.00 |
| Kesnerka | Stop | -127.1, -1570.8 | 1.5 | Asphalt | routed | 6/6 | 21–3120 | 1.50 | 1.5 m | 6/6 | 100.0 % | 0 | 0.00 |
| Plzeňská / Radlická | Junction | -212.8, -12.1 | 0.0 | Asphalt | routed | 6/6 | 146–2965 | 0.19 | 0.2 m | 6/6 | 100.0 % | 0 | 0.00 |
| Radlická / Křížová | Junction | 109.2, -1008.2 | 0.0 | Asphalt | routed | 6/6 | 163–1909 | 0.02 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Křížová / Na Konvářce | Junction | 107.5, -1789.7 | 0.0 | Asphalt | routed | 6/6 | 80–2028 | 0.23 | 0.2 m | 6/6 | 100.0 % | 0 | 0.00 |
| Na Konvářce / Pod Děvínem | Junction | -28.6, -1964.9 | 0.0 | Asphalt | routed | 6/6 | 79–2386 | 0.23 | 0.2 m | 6/6 | 100.0 % | 0 | 0.00 |
| Pod Děvínem / K Závěrce | Route end | -163.8, -1567.5 | 0.0 | Asphalt | routed | 6/6 | 17–3158 | 0.00 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Bieblova | Street | -127.8, -669.1 | 71.7 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Bozděchova | Street | -41.2, -201.2 | 139.1 | Asphalt | direct; snap routes | 0/6 | – | – | 10.9 m | 6/6 | – | – | – |
| Dobříšská | Street | 191.8, -1392.4 | 44.9 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Děvínská | Street | -228.7, -2022.6 | 122.3 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Franty Kocourka | Street | 43.3, -1478.7 | 110.0 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| K Závěrce | Street | -162.1, -1721.5 | 62.8 | Asphalt | routed | 6/6 | 230–2978 | 0.16 | 0.2 m | 6/6 | 100.0 % | 0 | 0.00 |
| Karla Engliše | Street | -109.4, -214.5 | 69.8 | Asphalt | routed | 6/6 | 179–2811 | 0.44 | 0.4 m | 6/6 | 100.0 % | 0 | 0.00 |
| Kartouzská | Street | -268.8, 85.1 | 112.2 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Ke Koulce | Street | 34.4, -1138.5 | 98.5 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Kesnerka | Street | -11.7, -1581.2 | 34.7 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Klicperova | Street | -101.0, -276.0 | 68.6 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Koulka | Street | -93.7, -1529.0 | 48.0 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Kováků | Street | -239.9, -306.1 | 73.4 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Kroupova | Street | -294.5, -1827.4 | 67.7 | Asphalt | routed | 6/6 | 226–2691 | 0.37 | 0.4 m | 6/6 | 100.0 % | 0 | 0.00 |
| Kutvirtova | Street | -366.5, -1782.5 | 148.3 | Asphalt | direct; snap routes | 0/6 | – | – | 7.6 m | 6/6 | – | – | – |
| Křížová | Street | 151.2, -1603.2 | 0.0 | Asphalt | routed | 6/6 | 275–1833 | 0.00 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Lidická | Street | 94.3, 18.4 | 96.1 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Mrázovka | Street | -327.4, -162.4 | 137.5 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Na Bělidle | Street | 92.6, -46.1 | 103.4 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Na Doubkové | Street | -125.1, -747.7 | 95.5 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Na Konvářce | Street | -78.2, -1876.1 | 0.0 | Asphalt | routed | 6/6 | 175–2283 | 0.00 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Na Neklance | Street | 30.1, -1209.3 | 103.7 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Na Skalce | Street | -253.7, -461.5 | 126.9 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Na Zatlance | Street | -313.8, -188.8 | 128.1 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Nad Kesnerkou | Street | -189.8, -1669.1 | 104.9 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Nad Koulkou | Street | -12.8, -1230.7 | 146.2 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Nádražní | On foot | 19.0, -76.2 | 78.6 | Sidewalk | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Ostrovského | Street | -179.0, -361.1 | 23.7 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Pajerova | Street | -176.2, -1457.3 | 110.1 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Plzeňská | Street | -223.6, -12.7 | 10.9 | Asphalt | direct; snap routes | 0/6 | – | – | 11.1 m | 6/6 | – | – | – |
| Pod Barvířkou | Street | 52.4, -1116.4 | 81.8 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Pod Brentovou | Street | -5.7, -1193.8 | 139.7 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Pod Děvínem | Street | -112.5, -1776.5 | 0.0 | Asphalt | routed | 6/6 | 320–2785 | 0.00 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Pod Kesnerkou | Street | -4.0, -1496.3 | 105.3 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Pod Závěrkou | Street | -148.2, -1861.5 | 56.0 | Asphalt | routed | 6/6 | 152–2555 | 0.01 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Radlická | Street | -226.0, 97.0 | 109.9 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Stroupežnického | Street | -34.1, -308.6 | 129.3 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Tetínská | Street | -294.8, -1969.7 | 118.6 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Toyen | On foot | 15.4, -469.4 | 126.6 | Sidewalk | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| U Dívčích hradů | Street | -210.6, -1984.6 | 80.7 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| U Nikolajky | Street | -253.7, -527.6 | 147.3 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| U Starého židovského hřbitova | Street | -237.7, -1562.4 | 74.1 | Asphalt | routed | 6/6 | 93–3234 | 0.01 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Vackové | Street | -5.5, -486.2 | 101.4 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Za Ženskými domovy | Street | -15.3, -429.5 | 109.7 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| náměstí 14. října | Street | 41.2, 125.6 | 130.8 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Šiklové | Street | 29.5, -540.8 | 117.7 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Štefánikova | On foot | 1.6, 83.2 | 79.5 | Sidewalk | direct only | 0/6 | – | – | none | 0/6 | – | – | – |

Columns: *Point* is the directory coordinate in game metres (+X east, +Z north). *Gold gap* is the distance from that point to the highlighted route. *Ground* is the baked surface under the point. *Exact pin* is the status a search selection gets. *15 m snap* is how far a map click would move the pin.

## Findings

- **18 of 59 rows route from all six starts** (Dívčí hrady is the fifth start itself, so from there the car has already arrived). Every routed trip ended in arrival, with no rise in shown metres along the way.
- **5 rows only get a straight line from search but would route as a map click.** Their directory points sit 2.9 to 12.4 m from the drivable trace, beyond the 2.5 m connection limit of `Wayfinding.OnRoad`: Anděl (stop, 2.9 m, on cobbles), Křížová (stop, 12.4 m, on grass), Plzeňská (11.1 m), Bozděchova (10.9 m, next to the Karla Engliše detour) and Kutvirtova (7.6 m, next to the Kroupova detour). The search uses an exact pin while a click snaps within 15 m. This is a candidate defect in how search results become pins, reported here and not changed. Two possible fixes, for the owner of `DrivePanel.Explore.cs` to choose: snap directory selections like a click, or bake directory points onto the trace where one exists.
- U Starého židovského hřbitova now routes from all six starts through the #77 spur. It was direct only on `f4d0889`.
- **36 rows are direct only**, either streets with no supported road nearby or on-foot streets (Nádražní, Toyen, Štefánikova). That matches the README statement that the distance falls back to a straight line away from the network.
- **Radlická's search point is 110 m north of the route**, at (-226.0, 97.0), so selecting "Radlická" gives a straight line even though the drive follows Radlická for over a kilometre. The point is on the street's longest mapped run (`StreetSearch` picks that), which lies outside the routed part.
- Stroupežnického's search point is 129 m from the route and more than 15 m from the detour that uses its name, so it is direct even with snap.

## Limits

- The surface proxy samples ground kinds. It does not model obstacles narrower than the sample spacing, moving traffic or the car's turning circle.
- Directory points are taken as shipped. Whether a stop or junction position matches the street is not verified here.
