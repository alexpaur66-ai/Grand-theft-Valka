# Two coaches in the game

`StreetVehicles` owns independent outbound and return `StreetTram` instances. The car, walkers and camera use the same fixed `Boxes` array through travel and recovery. Street traffic checks both coaches, and each coach sweeps its path against the other coach, the passing cars, the parked GT and the outdoor walker. Crowd refuge planning keeps residents clear of both tracks. The return route stays east of the signal equipment at Radlická. That controller retains its outbound tram and traffic slots.

`TramVisit` reserves the coach selected at a reachable door. It uses the same covered transfer for both stations, then takes the first clear exit with a walkable escape. The reservation clears on boarding or when the player leaves the platform. The return coach approaches the wait physically. After dropping off and closing the doors, it dwells for three seconds, repositions empty at up to 6 m/s, and restores the passenger display when it stops at Nádražní.

`PragueGame` follows the coach that owns the rider. Seat, cabin curvature, yaw, rain, map position and photo mode use that coach. The destination boards and contact patches are per coach. The original and return headlights have independent shader uniforms. During empty motion the return coach shows MIMO PROVOZ and swaps its head and tail lamps. The walking guide points to the front door on the east platform, reached first from the north crossing.

Run `unity/Checks/FootTraffic` for the combined controls and geometry replay. The independent survey replay projects all six runtime door locations and verifies the Anděl landing against the baked pavement.
