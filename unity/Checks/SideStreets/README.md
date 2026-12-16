# Side-street checks

Run the dry and wet simulations with .NET 8.

```sh
dotnet run -c Release --project unity/Checks/SideStreets
dotnet run -c Release --project unity/Checks/SideStreets -- --wet
```

The GT drives from route station 2427 down Na Konvářce to Z −2136 and back in separate runs. At Na Knížecí it follows Ostrovského, Nádražní and Za Ženskými domovy in both directions. Each run starts from rest and holds the manoeuvre pedal with analogue steering at 60 Hz. The wet runs apply the F3 rain ramp to the tyre model. Every frame checks for paved wheel centres and vehicle centre, static impact, a stalled car, excessive body movement and boundary recovery. Peak axle grade must stay below 18% and crossfall below 13%.

The additional oncoming test runs the GT alongside live traffic. Departures after 6, 7 and 8 seconds meet the estate on Nádražní. Departures after 15, 16 and 17 seconds meet it on Za Ženskými domovy. The GT must stay on asphalt and pass within 5 m centre to centre without impact. The centre distance must also exceed the combined half-widths by at least 20 cm to catch close passes that register no impact.

The first walking check starts in the service lane, exits the GT and follows the mapped sidewalk beneath the middle shelter. Six more walks start at the map’s **Road arrival** pins with the GT parked in each direction. Walkers go around the back of the car when the driver’s door opens away from their destination. After crossing the road, each route must stay on the pavement.

- From **Ženské domovy** on Ostrovského the walker covers 29.4 or 37.7 m to within 0.7 m of the main entrance. The test samples a metre-wide strip across each of the three north courtyard joins at 10 cm intervals or closer. The original ground had grass gaps 0.95 to 1.18 m wide.
- From **Na Knížecí** on Za Ženskými domovy the walker covers 34.2 or 39.6 m to the stop by the metro entrance.
- From **Na Konvářce south** the walker follows each pavement around the bend in separate runs, returns and gets back in the GT.

The walking tests use static obstacles. The waypoints derive from [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

On the `aba6d40` ground, two wheels first leave paving at (35.84, −2102.17) on Na Konvářce and (−3.11, −330.04) on Ostrovského. The walker encounters grass at (15.64, −389.73).

With the rebaked streets and open shelters, all eight drives complete. Peak grade and bank are 9.5% and 4.8% on Na Konvářce, and 11.6% and 2.8% around the terminal. The walker covers 53.5 m from the car door to the northeast end of the tested sidewalk.
