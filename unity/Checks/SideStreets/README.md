# Side-street checks

Run the dry and wet simulations with .NET 8.

```sh
dotnet run -c Release --project unity/Checks/SideStreets
dotnet run -c Release --project unity/Checks/SideStreets -- --wet
```

The GT drives from route station 2427 down Na Konvářce to Z −2136 and back in separate runs. At Na Knížecí it follows Ostrovského, Nádražní and Za Ženskými domovy in both directions. Each run starts from rest and holds the manoeuvre pedal with analogue steering at 60 Hz. The wet runs apply the F3 rain ramp to the tyre model. Every frame checks for paved wheel centres and vehicle centre, static impact, a stalled car, excessive body movement and boundary recovery. Peak axle grade must stay below 18% and crossfall below 13%.

The additional oncoming test runs the GT alongside live traffic. Departures after 6, 7 and 8 seconds meet the estate on Nádražní. Departures after 15, 16 and 17 seconds meet it on Za Ženskými domovy. The GT must stay on asphalt and pass within 5 m centre to centre without impact. The centre distance must also exceed the combined half-widths by at least 20 cm to catch close passes that register no impact.

The walking check starts at the service lane, exits the GT and follows the mapped sidewalk beneath the middle shelter. The other checks use static obstacles. The waypoints derive from [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

On the `aba6d40` ground, two wheels first leave paving at (35.84, −2102.17) on Na Konvářce and (−3.11, −330.04) on Ostrovského. The walker encounters grass at (15.64, −389.73).

With the rebaked streets and open shelters, all eight drives complete. Peak grade and bank are 9.5% and 4.8% on Na Konvářce, and 11.6% and 2.8% around the terminal. The walker covers 53.5 m from the car door to the northeast end of the tested sidewalk.
