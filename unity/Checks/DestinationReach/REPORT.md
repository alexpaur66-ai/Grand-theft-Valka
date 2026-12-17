# Destination reach report

Run `dotnet run -c Release --project unity/Checks/DestinationReach` from the repository root with .NET 8. It exits with 1 on any invariant failure. The table below uses the driving results. The DistrictMap tests separately check that searching on foot retains the original street midpoints.

The check compiles the shipped `DistrictDirectory`, `StreetSearch`, `DrivePin`, `Wayfinding`, `FreeDriveMap` and `DistrictGround` sources unchanged and reads the shipped `Streets.txt`, `Places.txt`, `Route.csv` and `Ground.bytes`. No game data is edited.

## What it does

1. **Collects the core driving rows** a player can select. The 16 initial suggestions, 47 full street names and the hairpin destination yield 64 distinct rows. Activity and apartment pins have separate checks. Kesnerka and Křížová each occur as both a stop and a street.
2. **From each of the six starts**, selects the row the way `DrivePanel.Select` does (`Pin.Set(x, z, name, snap: false)`), then `Pin.Update` with the car at the start.
3. **Routed trips** must have a finite polyline, start within 2.5 m of the car, end within 2.5 m of the pin, and show metres equal to the polyline length. The car is then moved along the shown line in 1 m steps. Guidance must stay on until it reports arrival. The worst rise in shown metres between steps is recorded.
4. **Unrouted trips** and the same pin **on foot** must show the straight-line distance with no trace.
5. For comparison, the same point is also set with the 15 m map-click snap (`snap: true`) and tried again.
6. **Surface proxy.** For each routed line from start 1, the baked ground is sampled every 0.5 m at the centre and at ±0.915 m (`DriveModel.HalfWidth`), and each segment is tested against baked obstacles with `SightLine`. This is a surface and wall proxy only. It does not sweep the GT body, parked cars, kerbs, gradients or traffic.

**Connectivity** below means the shipped planner returns a road trace. It does **not** confirm drivable clearance. Physical clearance along the main line and detours is covered elsewhere (`Checks/RecoveryStress`, `Checks/SideStreets`, `Checks/Driving`).

## Results with the revised street pins

Across 384 searches, every traced route reached its destination. The checker reported zero invariant failures.

| Result | Directory entries | What the player sees |
| --- | ---: | --- |
| Road route | 31 | Follow the mint line, or see arrival if already there. |
| Nearby road | 4 | Keep the exact point or choose **Pin nearby road** to switch to the closest supported road. |
| Direct only | 29 | The map shows the pin and straight-line distance. |

Driving searches for Plzeňská, Radlická and Stroupežnického now choose a point on the connected part of the same street. The previous Radlická result sat 110 m from the highlighted drive. Its original location remains available when walking. U Starého židovského hřbitova uses the western extension added in #77.

The road arrivals for Ženské domovy, Na Knížecí and Na Konvářce south give a driving route from every start. The [SideStreets walks](../SideStreets/README.md) continue to the courtyard door, the bus stop and both pavements around the southern bend. The separate Ženské domovy parking pin routes to the raised gate on the south side from all six starts. Ostrovského and Za Ženskými domovy also have road routes from all six starts.

All six starts reach Franty Kocourka, Pod Kesnerkou, Ke Koulce and the **Kesnerka hairpin** pin. The one-way segment is used for those destinations. The main route stays on its original streets.

The four nearby destinations are the Anděl and Křížová stops and the Bozděchova and Kutvirtova streets. The supported road is 2.9 to 12.4 m from each pin. The button shows the rounded distance from the exact marker to that road. A snapped destination can be on another street. Selecting the search result again restores the exact position.

## All driving results

Coordinates use game metres, with east along positive X and north along positive Z. Gold gap measures distance to the main route. Surface share counts samples on the paved surface. Wall crossings refer to static visibility checks. Worst rise measures any increase in the displayed metres along a road trace.

| Destination | Kind | Point x, z | Gold gap m | Ground | Exact pin | Routed starts | Route m (min–max) | Pin→line m | 15 m snap | Snap routes | Surface share ±0.915 m | Wall crossings | Worst rise m |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Anděl | Stop | -74.0, -5.9 | 2.9 | Cobble | direct; snap routes | 0/6 | – | – | 2.9 m | 6/6 | – | – | – |
| Dívčí hrady | Hill start | -106.1, -1950.6 | 0.0 | Asphalt | routed | 5/6 + 1 at start | 358–2465 | 0.00 | 0.0 m | 5/6 | 100.0 % | 0 | 0.00 |
| Ženské domovy | Road arrival | -83.0, -342.9 | 72.6 | Asphalt | routed | 6/6 | 279–2690 | 0.00 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Na Konvářce south | Road arrival | 26.3, -2080.1 | 127.6 | Asphalt | routed | 6/6 | 207–2515 | 0.00 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Na Knížecí | Road arrival | 23.0, -413.7 | 150.9 | Asphalt | routed | 6/6 | 752–3163 | 0.00 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Ženské domovy parking | Road arrival | -59.3, -418.8 | 71.1 | Asphalt | routed | 6/6 | 846–3257 | 0.00 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Křížová | Stop | 135.0, -1039.2 | 12.4 | Grass | direct; snap routes | 0/6 | – | – | 12.4 m | 6/6 | – | – | – |
| Správa sociálního zabezpečení | Stop | 144.1, -1367.7 | 0.5 | Asphalt | routed | 6/6 | 203–1597 | 0.47 | 0.5 m | 6/6 | 100.0 % | 0 | 0.00 |
| Pod Konvářkou | Stop | 80.6, -1832.2 | 0.7 | Asphalt | routed | 6/6 | 29–2079 | 0.68 | 0.7 m | 6/6 | 100.0 % | 0 | 0.00 |
| Konvářka | Stop | -143.8, -1934.2 | 1.1 | Asphalt | routed | 6/6 | 41–2507 | 1.12 | 1.1 m | 6/6 | 100.0 % | 0 | 0.00 |
| Kesnerka | Stop | -127.1, -1570.8 | 1.5 | Asphalt | routed | 6/6 | 21–3120 | 1.49 | 1.5 m | 6/6 | 100.0 % | 0 | 0.00 |
| Plzeňská / Radlická | Junction | -212.8, -12.1 | 0.0 | Asphalt | routed | 6/6 | 146–2966 | 0.19 | 0.2 m | 6/6 | 100.0 % | 0 | 0.00 |
| Radlická / Křížová | Junction | 109.2, -1008.2 | 0.0 | Asphalt | routed | 6/6 | 163–1910 | 0.00 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Křížová / Na Konvářce | Junction | 107.5, -1789.7 | 0.0 | Asphalt | routed | 6/6 | 80–2028 | 0.24 | 0.2 m | 6/6 | 100.0 % | 0 | 0.00 |
| Na Konvářce / Pod Děvínem | Junction | -28.6, -1964.9 | 0.0 | Asphalt | routed | 6/6 | 79–2387 | 0.00 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Pod Děvínem / K Závěrce | Route end | -163.8, -1567.5 | 0.0 | Asphalt | routed | 6/6 | 17–3158 | 0.00 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Kesnerka hairpin | Scenic drive | -19.6, -1258.1 | 152.7 | Asphalt | routed | 6/6 | 888–3609 | 0.00 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Bieblova | Street | -127.8, -669.1 | 71.7 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Bozděchova | Street | -41.2, -201.2 | 139.1 | Asphalt | direct; snap routes | 0/6 | – | – | 10.9 m | 6/6 | – | – | – |
| Dobříšská | Street | 191.8, -1392.4 | 44.9 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Děvínská | Street | -228.7, -2022.6 | 122.3 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Franty Kocourka | Street | 38.0, -1403.8 | 109.2 | Asphalt | routed | 6/6 | 512–3234 | 0.05 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| K Závěrce | Street | -162.1, -1721.5 | 62.8 | Asphalt | routed | 6/6 | 230–2978 | 0.16 | 0.2 m | 6/6 | 100.0 % | 0 | 0.00 |
| Karla Engliše | Street | -109.4, -214.5 | 69.8 | Asphalt | routed | 6/6 | 179–2811 | 0.44 | 0.4 m | 6/6 | 100.0 % | 0 | 0.00 |
| Kartouzská | Street | -268.8, 85.1 | 112.2 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Ke Koulce | Street | 34.4, -1138.5 | 98.5 | Asphalt | routed | 6/6 | 1080–3801 | 0.04 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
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
| Na Konvářce | Street | -59.6, -1908.0 | 0.1 | Asphalt | routed | 6/6 | 146–2319 | 0.12 | 0.1 m | 6/6 | 100.0 % | 0 | 0.00 |
| Na Neklance | Street | 30.1, -1209.3 | 103.7 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Na Skalce | Street | -253.7, -461.5 | 126.9 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Na Zatlance | Street | -313.8, -188.8 | 128.1 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Nad Kesnerkou | Street | -189.8, -1669.1 | 104.9 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Nad Koulkou | Street | -12.8, -1230.7 | 146.2 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Nádražní | On foot | 19.0, -76.2 | 78.6 | Sidewalk | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Ostrovského | Street | -179.0, -361.1 | 23.7 | Asphalt | routed | 6/6 | 228–2639 | 0.06 | 0.1 m | 6/6 | 100.0 % | 0 | 0.00 |
| Pajerova | Street | -176.2, -1457.3 | 110.1 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Plzeňská | Street | -122.7, -10.3 | 0.0 | Asphalt | routed | 6/6 | 85–3056 | 0.00 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Pod Barvířkou | Street | 52.4, -1116.4 | 81.8 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Pod Brentovou | Street | -5.7, -1193.8 | 139.7 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Pod Děvínem | Street | -112.5, -1776.5 | 0.0 | Asphalt | routed | 6/6 | 320–2786 | 0.00 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Pod Kesnerkou | Street | -37.5, -1267.2 | 170.3 | Asphalt | routed | 6/6 | 868–3589 | 0.02 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Pod Závěrkou | Street | -148.2, -1861.5 | 56.0 | Asphalt | routed | 6/6 | 152–2555 | 0.01 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Radlická | Street | -100.3, -522.7 | 0.0 | Asphalt | routed | 6/6 | 379–2441 | 0.00 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Stroupežnického | Street | -73.0, -85.0 | 80.4 | Asphalt | routed | 6/6 | 128–2989 | 0.00 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Tetínská | Street | -294.8, -1969.7 | 118.6 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Toyen | On foot | 15.4, -469.4 | 126.6 | Sidewalk | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| U Dívčích hradů | Street | -210.6, -1984.6 | 80.7 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| U Nikolajky | Street | -253.7, -527.6 | 147.3 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| U Starého židovského hřbitova | Street | -237.7, -1562.4 | 74.1 | Asphalt | routed | 6/6 | 93–3234 | 0.01 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| Vackové | Street | -5.5, -486.2 | 101.4 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Za Ženskými domovy | Street | 111.2, -401.2 | 238.8 | Asphalt | routed | 6/6 | 661–3072 | 0.01 | 0.0 m | 6/6 | 100.0 % | 0 | 0.00 |
| náměstí 14. října | Street | 41.2, 125.6 | 130.8 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Šiklové | Street | 29.5, -540.8 | 117.7 | Asphalt | direct only | 0/6 | – | – | none | 0/6 | – | – | – |
| Štefánikova | On foot | 1.6, 83.2 | 79.5 | Sidewalk | direct only | 0/6 | – | – | none | 0/6 | – | – | – |

## Limits

- The surface proxy samples ground kinds. It does not model obstacles narrower than the sample spacing, moving traffic or the car's turning circle.
- Directory points are taken as shipped. Whether a stop or junction position matches the street is not verified here.
