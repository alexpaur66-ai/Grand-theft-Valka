# Prague Drive · Smíchov

The game is set in present-day Prague. Start in the crossover at Anděl and drive west along Plzeňská. Hold **Space** to stop and press **F5** to change to the city saloon or the orange 1974 Vltava GT, kept as a classic. Turn onto Radlická, pass Křížová and climb Na Konvářce to Pod Děvínem. The gold line on the map is a suggestion. You can steer onto the pavement, visit side streets, turn around or start on the hill. At the outer boundary the car returns to the route.

**Unity 6.3 LTS trial** · Windows x64 Mono · [Windows handoff](../docs/WINDOWS.md) · [Route and grade](../docs/maps/Smichov-drive.pdf) · [Open work](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7)

This checkout contains the project source and baked resources. A licensed Unity import, Play mode and the first Windows player test are still pending. The browser game at the repository root has a separate map and controls.

## Open the project

Open this `unity` directory with **6000.3.30f1**. Let Package Manager resolve **URP 17.3.0**. Select **Prague Drive → Open Street**, then **Prague Drive → Check Project**. Press Play. The empty scene creates the district at runtime from [PragueGame.cs](Assets/PragueDrive/Runtime/PragueGame.cs). The street needs no map server or Python installation to play.

To build, choose a desktop platform under **File → Build Profiles** and then **Prague Drive → Build Desktop**. For Windows, distribute the whole `Builds/Windows` directory together, including the data folder, libraries and notices. [Editor checks and batch commands](Tools/Editor/README.md) include the compile-only test for machines where the editor cannot run.

## Two side trips

[Compare nine street views](../docs/unity/Smichov-revisit.jpg). Open `docs/unity/Smichov-revisit.html` from your local checkout for a draggable comparison and directions. Keep `Smichov-revisit.jpg` in the same folder.

[Watch the film](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Smichov-street-life.mp4) and use the [scene guide](../docs/unity/Smichov-street-life.md) to find the bus islands, the hillside steps and the evening shops.

- Turn east off Radlická onto Ostrovského. Drive beside Ženské domovy, then follow Nádražní and Za Ženskými domovy around Na Knížecí. Park and walk beneath the [three red bus shelters](../docs/unity/Na-Knizeci-canopies.jpg). Try [blue hour](../docs/unity/Na-Knizeci-night.jpg) to see their lights. Their shape follows photographs from 2014 and 2021. The two buses are parked scenery and the metro entrances stop at street level.
- On the hill, stay on Na Konvářce after the Pod Děvínem turn. Follow the street past the villa gardens and turn around when the district-edge warning appears. For a closer look, step out and walk to the last bend. [The view toward Nový Zlíchov](../docs/unity/Na-Konvarce-south.jpg) continues into the railway cutting. The junction and bridge beyond the boundary are scenery.

[Seven before and after views](../docs/unity/Smichov-extensions.jpg) compare the game meshes and shaders from matched cameras in an offline Vulkan renderer. The [station and hill notes](Tools/Smichov/Terminal/README.md) identify the mapped features and the artistic estimates.

[Compare the hillside gardens and the Ženské domovy courtyard](../docs/unity/Smichov-gardens.jpg). From the fourth start, look for the open drives and foot gates between the short walls and flower beds. On foot at Ženské domovy, walk past the cycle stands to the front entrance or head down Stroupežnického to the two metro signs. Near Za Ženskými domovy, four recycling containers sit on a sett pad off the west pavement. The mapped location and the estimated container design are recorded in the [recycling point notes](Tools/Smichov/DomovyLife/README.md). The stairheads are street scenery. Both end at ground level.

[Walk through both garden gates on Na Konvářce](../docs/unity/Na-Konvarce-gates.jpg). From start **4**, press **M**, **Tab**, then **/**. Search for `na konvarce jih` and press **Enter** twice. Drive straight past the Pod Děvínem turn toward the south pin.

1. Stop by the iron gate and timber bin shelter about 50 m before the pin. Press **F** and walk through the gate and back.
2. Walk about 13 m farther south. When the road is clear, cross to the letterbox on the uphill side. Climb the stone steps between the low walls to the first house.
3. Come back down to the landing above the low walls. Face uphill and turn left. Walk about 25 m south past the washing line. Follow the white fence to the steps, approaching the arch at an angle from downhill. Walk up to the red door and look back down the bank.

[Both houses have a walkable approach](../docs/unity/Na-Konvarce-doors.jpg). Press **E** at the red door to enter the garden flat. The garden layouts, door positions and private rooms are artistic estimates.

Before the garden gates on the uphill drive, look right for the long block above the mosaic path. You can follow the mosaic up from the pavement to its closed door. [Measured roof and fitted frontage](Tools/Architecture/KonvarceHouse/README.md)

[Ženské domovy from Radlická](../docs/unity/Zenske-domovy.jpg) and [after dark](../docs/unity/Zenske-domovy-evening.jpg). From start **2**, head south on Radlická. The long west wing with the blue panels is on the left beyond Ostrovského. To reach the [stone entrance](../docs/unity/Domovy-doorway.jpg), turn left onto Ostrovského. Park clear of the path on the right. Follow it about 30 metres south across the court. To try the [parking manoeuvres](../docs/unity/Domovy-parking.md), pin **Ženské domovy parking** at the south gate.

Continue on foot along Stroupežnického to the [side entrance](Tools/Smichov/DomovyThreshold/README.md). Look for the warm lintel light on the west pavement, across the grass from stop W and just north of the recycling containers. The entrance position is an estimate and the doors stay closed.

On the way south from Anděl, look for the **KNIHY** and **GALERIE** plaques behind the trees on Stroupežnického. The recessed hotel door is farther down the same frontage. [Footprint, roof height and façade estimates](Tools/Architecture/AndelFronts/README.md)

For the skyline, walk about 25 m beyond the Na Konvářce south pin. Face east over the garages for [the view across the Vltava](../docs/unity/Na-Konvarce-skyline.jpg). Look for the towers on the Pankrác ridge. Walk a few metres north and turn northeast until both Vyšehrad spires clear the roof. The [distant bank](Tools/Architecture/Horizon/RIDGE.md) is scenery.

[Look back at the hillside terrace](../docs/unity/Na-Konvarce-terrace.jpg) from the approach to the flat, then walk up to the garages. Try the [valley at blue hour](../docs/unity/Na-Konvarce-blue-hour.jpg) and compare the [distant skyline in each type of weather](../docs/unity/Valley-weather-check.jpg).

At **Na Knížecí**, look across the [red bus shelters](../docs/unity/Na-Knizeci-canopies.jpg) and follow the benches toward the metro. Press **Y** twice from the afternoon setting to see the [platform lights](../docs/unity/Na-Knizeci-night.jpg).

## Visit the flats

[Na Konvářce garden flat](../docs/unity/Na-Konvarce-flat.jpg) · [Anděl photographer’s flat](../docs/unity/Andel-flat.jpg) · [Frame a photograph](../docs/unity/Smichov-prints.jpg) · [Listen to the floors](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Footsteps.mp3)

Press **M**, then **Tab** and search for `flat` or `byt`. In the car, the pin leads to a stopping place. On foot it points to the entrance. On Na Konvářce, cross to the pavement and turn to face the [stone steps on the bank](../docs/unity/Na-Konvarce-bank.jpg). Start at the lowest tread and climb through the white arch to the red door. At Anděl, look for the arch on the north pavement of Plzeňská. Use **E** at the door to go in and again by the exit to return.

In the garden flat, stand between the armchair and the radiator. Press **E** or **A** beside the cord to [tilt the window and listen to the garden](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Na-Konvarce-window.mp4). Pull again to close it. Try late afternoon or dusk with the record player off. The clip pairs the animated window with the game’s sound models in an offline render. [Window controls and audio checks](Tools/Flats/GardenListening/README.md)

In the Anděl flat, walk through the opening beside the sofa. Just inside the bedroom, press **E** or the controller’s **A** at the wall switch. The [bedside light](../docs/unity/Andel-bedside.jpg) stays as you left it for the rest of the session. Switch off the ceiling lights for a clearer view of [where the bed and shade cast shadows](Tools/Flats/LampOcclusion/Bedside-shadows.jpg).

Try **L** for the ceiling lights, **E** at a reading lamp or stereo, **T** for music and **N** for another track. Save a photo with **U**, **Space**, then **U**. Press **E** at the frame above the garden sofa or in the Anděl hall to hang your latest shot for this session. The [room guide](Tools/Flats/README.md) includes the route, controls, offline preview method and Windows checklist.

Order a print at Fotografie or search for **Print locker** on the district map. At the cabinet beside Ženské domovy, press **E / A** to select the latest photo, again to print, and once the cover opens to collect it. **Esc / B** or stepping away cancels an unconfirmed order. [Print locker](Tools/Photo/PrintLocker/README.md)

At either home frame, press **Shift+E / X** for your prints. **T / RB** cycles through them and the original linocut. Press **E / A** to hang the preview, or press **Esc / B** or walk away to cancel. [Bring a print home](Tools/Photo/WallPrint/README.md)

## Drive the three cars

Stop with **Space** at Anděl. Tap **F5** to go from the Vltava GT to the crossover, then to the City Saloon and back to the GT. Release the pedals after a change. Each car keeps its paint during the session. **Z** cycles the colours. **C** changes views and holding **B** looks back.

- **Vltava GT** starts the drive. Try the hill run and parking challenges in this car. Changing cars ends a GT challenge. The GT also has optional driving gloves.
- **Crossover** has a higher seat and a shorter wheelbase. Try the [change of grade on Na Konvářce](Tools/RideInterpolation/HillBump/README.md), then drive back down the hill. Compare the [doors](../docs/unity/Crossover-doors.jpg) and [dashboard](../docs/unity/Crossover-seat.jpg).
- **City Saloon** has a rear-mounted four-cylinder engine and four gears. Let off the throttle on a hill to feel its engine braking. The speedometer shows your road speed. The fuel and coolant dials are cosmetic. Try Pine and Cream beside the shops on Plzeňská. Leave enough clearance at the bumpers for the longer body. If it won't fit, the selector skips that car.

Stop the saloon and press **F** to get out. At the driver's door, back up along the car and tap **E** for room to swing the door wide. If the left side is blocked, the right side can still let you out. Press **F** near either side to get back in. On the controller, use **D-pad Down** to get out and **Y** to get in.

[The saloon in Smíchov](../docs/unity/Saloon-in-Smichov.jpg) · [Body and cabin](Tools/PlayerSaloon/Assembled/README.md) · [Drive checks](Tools/PlayerSaloon/Dynamics/README.md) · [Listen to the saloon, then the crossover](../docs/unity/Saloon-versus-crossover.mp3)

## Controls

| Input | Action |
| --- | --- |
| Enter | Start or resume |
| W, S or up, down | Accelerate, brake and hold to reverse |
| A, D or left, right | Steer |
| Shift + W or S | Manoeuvre slowly, aiming for 15 km/h forward or 8 km/h in reverse |
| Space | Handbrake |
| C, hold B | Cycle chase, high chase, bonnet and driver’s seat views, or look back |
| I | Toggle the live centre mirror in the driver's seat |
| O | Show or hide driving gloves in the GT |
| Drag with the left mouse button, scroll | Look around from the seat or orbit and zoom in chase views |
| Q, E, H | Signal left or right, or switch on hazards. Tap again to cancel. After a full turn, straightening the wheel cancels the indicator. |
| G, L | Horn, headlamps |
| F5, Z | Switch cars or cycle paint while stopped inside the car |
| T, N | Switch Valka Radio on or off in the car, skip a track |
| F2 | Pause and mix the engine, road, surroundings and radio |
| U | Freeze the street to take a photograph, press again to resume |
| F9, Xbox LB | Replay up to 10 seconds of the current drive |
| J | Toggle turn hints for the main drive or a routed destination |
| Y | Cycle through late afternoon, wet streets after rain, blue hour and moonlight |
| F3 | Start or stop a shower with rain sounds and softer tyre grip |
| F6 | Change how city drivers react to you: calm, normal or hot. Hit cars shove, stop and honk |
| F7 | Cycle how busy the streets are, people and cars: surveyed, busier (default) or busiest |
| F10 | Anděl lived-in (default) or tidy: grime, litter, overflowing bins, graffiti and street people round Anděl |
| [ and ] | Cycle how the car drives (Standard, Arcade, Heavy, Drift) and how the chase camera follows (Standard, Action, Cinematic, Locked). Both change at once, mid-drive, and are remembered |
| F | Leave a stopped car or get back in through either clear door |
| E on foot | Open the car door, use a bench, enter a flat, use an object or catch the tram |
| C, E aboard the tram | Switch seats, request a stop or step off at the destination |
| K, Tab, V | Toggle cinematic effects, instruments or sound |
| F4 | Switch between present-day light (the default) and the original light |
| F12 | Cycle picture quality Low, High (default), Ultra; `--prague-quality=Low\|High\|Ultra` starts a player in one |
| M, P or Esc | Pause with the map, controls, sound and exit |
| M then Tab | Browse the district and set a destination without moving |
| 1–6 | Anděl, Radlická, Křížová, Na Konvářce, Pod Děvínem and K Závěrce |
| X, R | Recover to the route or restart at Anděl |

## Watch the last bend

Press **F9** while driving to watch up to the last ten seconds. Once you have two seconds of driving, the replay is available. Drag the timeline or press **←** and **→** to seek. **Space** pauses or plays, **Tab** cycles normal, half and quarter speed, and **C** switches between chase and high chase. Select **Loop** to repeat the clip. **F9** or **Esc** resumes the live drive. **M** opens the map and **F2** opens the mixer.

With Xbox controls enabled, **LB** starts or leaves the replay. **A** pauses or plays, the **D-pad** seeks left or right, **RB** changes speed, and **Y** changes camera. **B** resumes the drive and **Menu** returns to the map.

The replay shows the recorded car, street traffic, residents and their umbrellas, both trams and platform displays, weather, lights and road signals. Audio pauses. When you resume, the street and camera return to their live positions. Recovery and travel appear as cuts. Changing cars or paint or getting out starts a fresh recording. Photos and tram rides use their own controls. Clips stay in memory for this drive. [Replay implementation and checks](Tools/Replay/LookBack/README.md).

## Pick a destination

![Ženské domovy selected on page one. The mint route from start 2 turns off Radlická and runs 279 metres to the north court.](../docs/unity/Smichov-choices.png)

This preview and the [Plzeňská junction example](../docs/unity/Smichov-atlas.jpg) use the C# panel's drawing commands and the game's route calculation. An offline Chromium canvas draws the interface on a fixed backdrop of Anděl. The first native Unity capture is pending.

1. Press **M**, then **Tab** or click the overview map. Your car and the city stay where they are.
2. Click a row to place your pin, then press **Enter** to resume driving or walking. With the keyboard, use the arrows and press **Enter** twice. From the top of the list, press **↓** twice for **Ženské domovy**, three times for **Na Konvářce south**, four for **Na Knížecí** or five for **Ženské domovy parking**. To search, press **/** and type a name. Accents are optional. Scroll over the results to change pages. The directory includes 47 street names and 16 starting suggestions. The stop names come from a historical timetable.
3. Drag the map and turn the wheel to zoom. Click the map to snap to a supported road within 15 m. **Shift + click** keeps the exact position. **Locate me** and **Show pin** move only the map. Right-click the map to clear your pin.

In the car, searching for **Plzeňská**, **Radlická** or **Stroupežnického** places the street pin on the supported part of that road. Searching on foot uses the midpoint of the street’s longest mapped stretch. Getting in or out keeps your pin where you placed it.

**Anděl** and **Křížová** stops, **Bozděchova** and **Kutvirtova** keep their exact pins. In the car, **Pin nearby road** shows how far you can move the pin to a supported road. Click it to use that point, labelled “Near” with the destination name. Select the original result again to restore the exact pin.

Mint highlights a route when the car and pin are both on connected roads. The distance switches to a straight line on foot or away from that network. Follow the gold line for the original hill drive. Street lines and turn hints describe the game. They do not verify current traffic rules, entrances or actual transit service.

Try these routes in the GT. **Road arrival** marks a point on the road. Find a clear place to stop and check for traffic before crossing.

- Search for `zenske domy` or `zenske domovy`. **Ženské domovy** takes you to Ostrovského. Park facing either way and walk down the central path to the entrance.
- Search for `parking` or `parkoviste` to reach **Ženské domovy parking**. Follow Za Ženskými domovy west past the terminal. Slow down and turn right into the service drive. The pin marks the raised gate. Continue into the court. [Try both parking maneuvers](../docs/unity/Domovy-parking.md) or [compare the same views before and after](../docs/unity/Domovy-south.jpg).
- Search for `na knizeci`. **Na Knížecí** takes you around the terminal via Ostrovského and Nádražní. Walk past the Anděl metro stairhead toward the buses. Follow the same streets back. **Za Ženskými domovy** has its own street pin.
- Search for `na konvarce south` or `na konvarce jih`. **Na Konvářce south** takes you to the bend about 128 m beyond the Pod Děvínem junction. Coming uphill, stay on Na Konvářce where the gold line turns right. Turn around before the edge of the district.

For the downhill drive, start at **Dívčí hrady** and search for `hairpin` or `zatacka`. Pin **Kesnerka hairpin**. Follow the mint line and bear right on Pod Děvínem. On Franty Kocourka ease off the accelerator before the [tight right bend](../docs/unity/Kesnerka-bend.jpg). The narrow street is one-way, marked for destination access in the map source. After the pin, follow Pod Kesnerkou and Ke Koulce. Turn right onto Radlická to rejoin the main drive. The [street survey](Tools/Smichov/DriveLinks/README.md) distinguishes mapped features from estimates.

For a short detour at the top, press **M**, **Tab**, then **/** and type `u stareho`. Select **U Starého židovského hřbitova**. The pin sits about 76 metres past the turn at the end of Pod Děvínem. You can continue west on the mapped street for another 63 metres.

With turn hints on (**J**), a gold **TIGHT LEFT** or **TIGHT RIGHT** warns of a sharp bend on your route. Coming down Pod Děvínem into Kroupova, slow to walking pace before turning. Watch for the van and the parked cars. You can stop and reverse if you need more room.

**Esc** leaves the search field. **Tab** goes back to the six starts. Typing letters or numbers in the search field won't switch modes or send you to a start.

## Try the GT challenges

Open the map with **M**, press **Tab**, then **/**. Both challenges are optional. Change or clear the pin to return to exploring. The desktop player keeps your best results locally.

* **[Hill run](../docs/unity/Gt-hill-run.png)**. Search for `hill run`. Start in the parked GT at Anděl, resume and press **Enter** or controller **A** to arm the course. The clock starts as you cross the line. Follow the gold route to Kesnerka and pass all eight gates in order. Try to keep the full 1,000 points with clean corners, gentle braking and a speed below 50 km/h. Time breaks a tie.
* **[Precision parking](../docs/unity/Gt-park.png)**. Search for `park challenge`. Start in the south court at Ženské domovy for a straight bay, or choose Radlická or Pod Děvínem for a kerbside challenge. Within 25 m the diagram shows your position and heading. Hold **Shift** for slow manoeuvres. Get the whole car inside the markings, straighten up, and keep still for 1.5 seconds. Pull out and stop nearby to retry with **Enter** or **A**.

After your first completed **Hill run**, try again to see your gap against the best clean score. Minus means ahead, plus means behind. The mint mark shows your best run's progress through this gate. The white mark shows yours. Crossing a gate holds its exact split for four seconds. An older best with only gate times shows **EST. GAP** between gates. The [pace check](Tools/HillRun/PaceLine/README.md) covers saved records and interrupted attempts.

The pictures are offline layouts of the HUD over district views. See the [hill scoring](Checks/HillRun/README.md) and [parking tests](Checks/ParkingPlaces/README.md).

## Pull into the garage on Pod Děvínem

Open **M → Tab → /**, search for `garage` or `garáž`, select [Pod Děvínem · Garage](../docs/unity/Pod-Devinem-garage-map.jpg) and press **Enter**. The route ends on the road beside the [raised shutter](../docs/unity/Pod-Devinem-garage.jpg), on your right going uphill. You can also start nearby at **5**. Both cars fit.

Hold **Shift** and tap **W** or **S** to ease through the middle of the opening. Hold **B** to look back if reversing. After the mirrors pass the pillars, steer about 35 cm toward the passenger wall. Stop with **Space** about 3.5 m [inside the bay](../docs/unity/Pod-Devinem-garage-inside.jpg). Watch for the **F** prompt. It checks where you can actually stand. If both doors are blocked, pull out and adjust. Try the [two parking lines](Tools/Smichov/HillGarage/README.md) from the driver's seat with **C**.

## Park and explore

Take a walk from the Ženské domovy court to the E2 steps. On the wide pavement across the grass from the Na Knížecí W stop, three people watch the road and sometimes walk toward E2. Press **F3** and give the two umbrella carriers a few seconds to react. [Na Knížecí W placement and replay](Tools/Crowd/DomovyStop/README.md)

On Na Konvářce look for two neighbours by the left garden opening going uphill, then follow the walkers to the overlook. The [221 promenade residents](Tools/Crowd/README.md) include eight routines on these streets. Compare the [daylight](../docs/unity/Resident-close-day.jpg) and [dusk](../docs/unity/Resident-close-blue.jpg) portraits or [watch a walking pose](../docs/unity/Resident-walk-waves-4m.webp).

Hold **Space** until the car stops. Press **F** to step out, or press F on the opening screen to start beside the car at Anděl. If both doors are blocked, move the car first. **K** now switches the cinematic lens.

Use **WASD** to walk and strafe. Hold **Shift** to run. Drag either mouse button to look, or use the left and right arrows to turn. Walk along the tram stop, try the pavement on the hill and listen for changes underfoot. Traffic continues while the GT idles. Look both ways before crossing. People may glance up as you approach or idle nearby. A short **G** horn tap from the driver’s seat can startle someone close by. [Crowd attention](Tools/Crowd/Attention/README.md).

The green **P** marks the parked car. On foot outdoors, press **M** then **Home**, or open the controller map and press **Y**. In **Explore**, select **Walk Back to Car** or click **P**. The mint line can guide you across the district. For a long return, you can wait on the map or resume walking while the guide searches. Follow the line and wait for traffic or the green walker when prompted. Press **F** at a clear door. If the guide finds no route, follow **P** at the edge of the local map.

**Home** on the map also clears the walking route. Setting another destination replaces it. **X** recovers the parked car to the road and **1–6** start you at a different stop. Release any held walking key before driving.

To keep a parking spot for your next launch, stop clear of the rails for one second and get out. Stay near the car and open the pause map. Choose **Remember parking** or press **T / RB**. The title offers **Enter / A** to continue when the spot is clear, or **R / X** to start at Anděl. Use **Delete / LB** or **Forget** to clear the bookmark. [Parking checks](Tools/ParkingMemory/PRODUCTION.md)

[Watch and hear the driver’s door](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Vltava-GT-door.mp4). Walk up to either side and press **E** to hold the door open. Take a small step towards the rear wheel to give it more room. Press **E** again to shut it, **F** to get in, or walk away. The six-second clip uses an offline Vulkan render and the game’s stereo mixer. [How the doors work](Tools/Car/DOORS.md).

## Cross Radlická at Anděl

Drive along Plzeňská toward the first big left turn. The [four traffic signals](../docs/unity/Andel-signals-driver.jpg) now follow the same clock as the tram and cars. With **J** route hints enabled you also get the signal in words. You keep control of the car through the junction. This is a game route, with a turn that is restricted to public service vehicles on the current street map.

To try the button, park clear of the tracks. Leave the car with **F** and search the map for `crossing` or `tlačítko`. The pin is on the eastern pavement of the [south crossing](../docs/unity/Andel-signals-walk.jpg). Stand beside the [yellow box](../docs/unity/Andel-walk-button-queued.jpg) at either end and press **E**. Both indicators light. Wait for a steady green walker and check the traffic. Flashing green gives people already crossing time to finish. The other two crossings run automatically.

[Listen to the crossing](../docs/unity/Radlicka-walk-signal.mp3). The two posts tick slowly while you wait, faster on green and fall quiet when the walk lamp flashes. **Surroundings** sets the volume. Check the lamp and moving traffic before crossing. This follows the game's own signal timing.

[Compare all ten signal heads](../docs/unity/Andel-ten-signal-heads.jpg) · [See the buttons](../docs/unity/Andel-walk-request-buttons.jpg) · [Signal timing, map evidence and checks](Checks/SignalCycles/README.md)

## Ride from Anděl to Nádražní

[See the route on the map](../docs/unity/Tram-walk-back.jpg) · [Watch the 30-second ride with sound](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Andel-tram-ride.mp4)

1. Press **F** at the opening start to park. Press **M**, **Tab**, then **/** and search for `tramvaj`. Pin **Anděl tram**. Walk around the rear of the carriage onto the patterned platform.
2. At any of the three doors press **E**. If the tram has left, wait for the next one and press **E** again when the doors open. If you parked on the rails, move the car first.
3. Try **C** as you pull away. Look through the left window at the curve into Nádražní. Press **C** again for the aisle. Drag to look, press **U** for a picture, or press **E** in motion to ring the stop chime. The service always stops at the end.
4. Press **E** when the doors are fully open. At Nádražní, take the next tram back or press **M** then **Home** for the roughly 165 m walk back. Follow the mint line and press **F** at a clear door of the parked car.

Watch the [seated passengers](../docs/unity/Tram-passenger-life.jpg) glance around and settle as the tram pulls away. Ride back after dusk to see [the cabin lighting](../docs/unity/Tram-cabin-light.jpg). Press **U** to freeze the scene for a photograph.

The preview uses the district meshes and shaders rendered offline and the game sound mixer. It cuts once between the two window seats. See [the passenger checks](Tools/Tram/README.md) for the simulated runs and what still needs a Windows playtest.

### Take the return tram to Anděl

[Hear one tram, then both from the same platform](../docs/unity/nadrazni-platform-ab.mp3) · [Listen aboard the return service](../docs/unity/return-ride.mp3)

These short stereo excerpts use the game mixer with a simulated trip. Listen for the stop request inside the coach and the doors at Anděl. The two trams have separate positions, brakes, bells and door cycles.

At Nádražní, walk north toward Anděl past the ends of both coaches and cross to the east platform when the tracks are clear. Search the map for **tram** or **tramvaj** and pin **Nádražní tram to Anděl** if you want a marker for the platform.

Press **E** by a door to wait or board the tram marked **ANDĚL**. If it is still coming, press **E** again once the doors open. The ride takes about 36 seconds. **C** changes seats, **U** opens photo mode, and **E** requests the stop while moving. Press **E** at Anděl to get off. From the default start, **M** then **Home** gives a roughly 31 m walk to the parked car.

The two coaches run independently. After dropping off at Anděl, the empty return coach waits briefly, changes its display to **MIMO PROVOZ**, then backs along the rails to Nádražní as a game turnaround. The [return track and stop survey](Tools/TramRide/ReturnTrip/README.md) credits the mapped rail centreline and the Anděl U1040Z2 stop. The east platform at Nádražní is a game stop.

Look for **NÁSTUP** on the platform display when it's time to board. Approximate minutes can give way to **ZDRŽENÍ** when traffic or a signal holds the tram. In an **F9** replay, each sign follows its recorded coach as you scrub. [See both platform displays](Tools/TramRide/ArrivalBoard/Platform-displays.jpg) · [Display behaviour and checks](Tools/TramRide/ArrivalBoard/PRODUCTION.md)

## Take a seat

[Find a bench at Anděl, Ženské domovy or Na Knížecí](../docs/unity/Smichov-seats.jpg). Search the map for **bench** or **lavička**. The three pins mark the standing space in front of each seat. Walk to a free spot, press **E** and drag to look. Press **U** to frame a photo, **Space** to save it and **U** again to return. Press **E** or start walking to stand. At Ženské domovy, turn to look along the building above the hedge.

All 28 usable sitting positions were tested with traffic moving. Occupied seats stay with their residents. The [seat survey](Tools/BenchStudy/README.md) explains how the remaining benches were chosen. Views use offline Vulkan renders of the project.

## Optional controller on Windows

Use the keyboard and mouse from launch. In a Windows x64 Mono player, **F8** or **M → More Keys → Xbox** opts into XInput for this session. The option starts off and is absent from the editor. Centre both sticks and release buttons and triggers after connecting or resuming. Press **A** to drive. **F8** turns controller support off again.

| Where | Controller controls |
|---|---|
| Drive | Left stick steers, **RT** accelerates, **LT** brakes and reverses, **B** is the handbrake, **Y** changes camera, **X** recovers, **LB** opens replay, and **D-pad Down** gets out when stopped with a clear door. |
| Walk | Left stick moves, clicking it sprints, and right stick looks. **A** interacts, **Y** gets in at the car, and **View** opens photo mode. |
| Bench | Right stick looks. **A**, **B**, **Y** or pushing the left stick stands up. |
| Tram | **A** waits or boards at either platform, requests a stop during travel, or steps off at the terminus. **RB** changes views and **View** opens photo mode. |
| Indoors | **A** interacts, **X** chooses a print, and **B** cancels a choice or closes an inspection. **RB** advances the choice and **LB** changes the track at home. |
| Photo | Right stick aims, left stick up or down zooms, and **LB/RB** roll. **A** takes the photo, **Y** frames a marked view, **X** resets, and **B** or **View** returns. |
| Map | **Menu** opens or closes the map. **A** accepts or resumes. **Y** plans a walk back to the parked car when offered. |

The keyboard and mouse work alongside the controller. See the [controller checks](Tools/Input/WalkPad/README.md) and [Windows input notes](Tools/Editor/WindowsXboxInput.md). Device compatibility and frame times with a physical controller still need a Windows player check.

## A walk around Anděl

From the tram stop, walk west along Plzeňská. Step off the open pavement into the [recessed entrance of Nový Smíchov](../docs/unity/Novy-Smichov-entrance.jpg). The glass doors stay closed. Look across the tracks for the tall narrow windows of the [Smíchov synagogue](../docs/unity/Smichov-synagogue.jpg). Its roof and the neighbouring offices now have different heights.

Follow the dark fascia around the bakery corner at Zlatý Anděl. On Plzeňská, a striped canopy shades the window beyond the column. You can walk behind the columns toward metro entrance E6. Switch to photo mode from the GT near the bakery and raise the view to see the camera clear the canopy and soffit. [Compare the bakery corner at walking and driving height](../docs/unity/Andel-corner-shop.jpg)

At Anděl, step out with **F**. Use the marked crossing when the road and tram tracks are clear. Continue about 29 metres north from the far kerb to the black [Fotografie sign](../docs/unity/Fotografie-front.jpg) beside the gallery. Look through the glass for two vintage cameras and five prints. Press **Y** to see [the display at blue hour](../docs/unity/Fotografie-dusk.jpg).

Press **E** at Fotografie's door to enter. At the counter press **E** to preview your latest photo, or the shop's sample if you have yet to save one. **T** cycles through your recent photos and the sample. **E** hangs the preview and makes it available in both flats. Stepping away cancels an order. Press **E** by the wall print for a close look, or use it at the light table to switch the diffuser. **L** controls the ceiling lights. Return to the door and press **E** to leave. You can also find **Fotografie** from the map search. [Shop notes](Tools/Flats/PrintShop/README.md)

A small café now opens on Plzeňská. From the Anděl parking spot walk about 26 metres west along the north pavement to the west end of the glazed ground floor of 232/4 and press **E** at the door, or search the map for **café** or **kavárna**. At the till press **E** to open the menu, **T** for the next item and **E** to pay from your wallet (400 Kč each session, no way to earn yet). The order appears at the end of the counter when it is ready. Pick it up with **E**, then put it on any of the four tables with **E**, or walk out with it to take it away. The café, its menu and prices are invented. [Café notes](Tools/Flats/Cafe/README.md)

Return to Plzeňská and follow the north pavement east toward Štefánikova. Look through the windows below **RESTAURACE** and **BISTRO** for the window bar, the espresso machine and the tables under pendant lamps. The restaurants are closed to visitors.

Look up at [the corner of Plzeňská and Štefánikova](../docs/unity/Andel-roofline.jpg). Three short balconies face Plzeňská. Turn the corner on foot at blue hour to see [the dining rooms behind the glass](../docs/unity/Andel-dining.jpg). Look for a palm by the host stand, a red booth, the drinks bar and a newspaper on a coffee table. The four rooms and two shades are original interpretations of what might be inside.

From the south tram stop, follow the top balcony west to [Plzeňská 232/4](../docs/unity/Plzenska-row.jpg) above the bistro. Both buildings now have flat roofs and recessed top floors. The game retains a 45 cm step between the terraces to keep the entrances on their original ground levels. [The reference notes](Tools/Smichov/Plzenska/WEST-SHELL.md) explain the estimates.

![Before on the left and after on the right. Earlier study of Plzeňská shopfronts at blue hour](../docs/unity/Plzenska-blue-hour.jpg)

Compare [the same row by day](../docs/unity/Plzenska-shops.jpg) and [the earlier photo shop study](../docs/unity/Andel-shopfronts.jpg). The Vulkan views use the game's meshes and shaders. The [evidence](Tools/Smichov/Plzenska/README.md) supports food service in both restaurant buildings. The names, interiors and goods are artistic choices. Geography © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL. Unity playback remains to be checked.

## Photograph the street

Press **U** during a drive to orbit the GT, or step out with **F** first for an eye-level view. Drag to compose. Use the wheel to move, **W/S** to zoom and **Q/E** to roll. Press **Space** in a desktop build to save a local PNG. The Editor supports composition only. **U** or **Esc** returns to your previous view. See [photo controls and save locations](Tools/Photo/README.md).

[Preview the original eight views](../docs/unity/Smichov-photo-walk.jpg) or walk to [four more stops on Na Konvářce and Pod Děvínem](../docs/unity/Smichov-hill-views.jpg) ([walking directions](Tools/PhotoWalk/HillStops/README.md)). Open **M → Tab**, use **/** to search for **photo** or **foto**, and pick a view. Park clear of the rails and walk to the pin. Press **U** for photo mode, then **F** to frame the landmark or aim by hand. Try **Y** before entering photo mode to match the suggested light. In a desktop build, **Space** saves your PNG and adds a well-framed view to the local collection. The guide holds twelve views and carries over progress from the eight-stop version.

The [Ženské domovy viewfinder](../docs/unity/Domovy-viewfinder.png) combines the game’s camera overlay with an offline Vulkan render. Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via Protomaps, ODbL 1.0. Adapted terrain © ČÚZK, 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Valka Radio

Press **F2** to pause and [balance the sounds](../docs/unity/GT-mixer.jpg). Drag a slider or select a row with Up and Down and adjust it with Left and Right. **Street** brings out tram bells, traffic and footsteps. **Music** makes the station easier to hear. **Original** restores the default balance. Presets keep your master volume and mute choice, and switching to Music leaves the radio power alone. Press **F2** again to return. The linked preview uses the game’s panel code rendered in Chromium over a Vulkan frame.

The standalone game remembers changes to the five volume levels, mute, GT paint and driving gloves on this computer when you quit normally. Every launch starts at Anděl. The Unity editor and automated smoke runs always use the defaults.

The radio starts off at Anděl. Press **T** from either car to switch it on or off and **N** to skip. The five original instrumentals play in order over about 8 minutes 8 seconds. The chamber-piano and double-bass track **[Night on the Valley](../docs/unity/Night-on-the-Valley.mp3)** plays fifth and lasts 1 minute 52 seconds. The title and progress bar appear at the top left. **V** mutes the game while the station keeps playing. **M** pauses playback with the game. [Full track list and sources](Tools/Radio/README.md)

Park with the radio on and step out with **F**. The music becomes muffled and fades out within 16 metres of the car. **F5** switches cars at rest and keeps the current song playing. The car radio continues silently while you ride the tram or visit a flat. In either flat, **T** and **N** control a separate stereo with the same playlist. The tracks stream from the installed game.

## How to read the road

Follow the gold line uphill or turn around and drive back. The panel above the local map names the next turn within 250 m. The first left at Anděl is onto Radlická. Hints hide when you reverse, turn away, or leave the line. **J** switches them off. There is no steering assist. The [street index](Tools/StreetNames/README.md) still identifies side streets. It shows Smíchov if the nearest street is unnamed or too far away. Bridges and crossings can make a name ambiguous. The hints are for the game and do not establish real traffic permissions.

On the tram street, cross the rails at an angle to hear the paired [tyre contacts](Tools/Soundscape/RailTyres/README.md). A shallow turn along the track produces a softer scrub. Both tracks at Anděl respond to the tyres, with a short splash in the rain. On a paved turn, a brief handbrake slide leaves [two fading tyre tracks](Tools/Skids/README.md). Pause freezes them. Changing your start clears them.

## Try a detour

Hold **Shift** with the accelerator for a gentle approach to parked cars and narrow turns. The GT eases towards 15 km/h, using the brakes when driving downhill. **S** still brakes normally, then engages reverse if held. Hold **Shift** while reversing to aim for 8 km/h. Release both pedals to coast. The car never steers for you.

Leave the gold line in Anděl for Stroupežnického and Karla Engliše, or try Kroupova and K Závěrce uphill. Both pairs connect back to the suggested route. Watch for parked cars near the middle of the lane. The map and street labels help you find the way back.

On Pod Závěrkou, approach the curb slowly at an angle. Let the right wheels rise onto the pavement, stop with **Space**, then reverse off. The suspension follows the curve of each tyre over the edge. The [side street checks](Checks/SideStreets/Program.cs) exercise both detours in both directions and the curb manoeuvre at six frame rates.

## Compare the engines

[Listen to both cars in stereo](../docs/unity/Two-cars.mp3). First the Vltava GT, then the crossover at **13.5 seconds**. Each run accelerates on the same stretch of asphalt. Listen for the change as the camera moves inside, the gear changes, and the tyre wash after lifting off. The crossover reaches fourth a little later.

Both cars use the game’s synthesizer and the same scripted pedals. The [cockpit preview](../docs/unity/Crossover-HUD.jpg) combines the game’s instruments and radio display with an offline render of the view from Anděl. The hill challenge requires the GT. These previews use simulated timing.

## Hear the GT under load

[Compare the old and new intake](../docs/unity/GT-intake-AB.mp3). Listen to the same 12-second acceleration and braking run twice. The revised sound starts at **12.5 seconds**. Both versions have matched loudness so you can hear the change in tone. The new induction sound follows the engine pulses, with less sustained hiss during acceleration.

This stereo comparison uses the game synthesizer and a scripted drive on a fixed clock. The radio is off. Try the throttle from the driver’s seat and in chase view when testing a desktop build.

## Listen to the city

- Stop on the hill and listen for two distant bell strokes over the valley, about 16–20 seconds after travel. Turn to hear the sound move towards the Vyšehrad skyline. The tuning and timing are original to the game. Try it from inside the GT or a flat, where the sound is softer.

- At Anděl, watch the tram pull in. [Hear the stop from the platform](../docs/unity/Andel-platform.mp3). The doors unlatch, the steps rattle, then a short three-note warning follows the bell. Turn around and listen for the sound to move to the other ear. The [tram guide](Tools/Tram/README.md) includes the stereo render command.
- At Na Knížecí, walk around the parked bus marked **PŘESTÁVKA**. [Listen for the idle](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Na-Knizeci-idle.mp3) near the rear grille and a short rush of air near the end. The other bus is quiet. Both stay parked.
- Continue along Na Konvářce beyond the Pod Děvínem turn. [Two blackbirds call from the hedges](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Na-Konvarce-gardens.mp3) near the bend and garden gate. Stand between them for half a minute, then turn around. The reply should come from the other side. Heavy rain and the closed GT cabin soften the calls.
- Listen for stacked wood and rake strokes near the garden verge south of the arched gate. At Ženské domovy, follow the north-court path from Ostrovského to hear plates and cups from the west side. The [garden and court notes](Tools/Soundscape/HillCourts/README.md) include a stereo audition.

The clips use the game's C# synthesizer with scripted listeners. They have short fades and extra gain for listening away from the game. Use **F2** to adjust the surroundings volume in the game. Run `dotnet run -c Release --project unity/Checks/Sound -- --bus-wav bus.wav` or replace the last two arguments with `--garden-bird-wav garden.wav` for the unadjusted stereo mixes.

Walk along [the Radlická side of Ženské domovy](../docs/unity/Radlicka-approach.jpg) and watch the customer tap the screen at the corner locker. The machines are scenery. Listen for the heel settling on stone and the softer roll of the same step onto grass. Slowing down softens the landing, and wet paving dulls some of the grit. [Compare both versions of the same courtyard walk](../docs/unity/footsteps-court-ab.mp3). The revised footsteps start at 6.45 s. Both offline clips have the same 15.6 dB listening boost. Indoors, the shoe sounds change as you cross from wood to a rug. From late afternoon, press **Y** twice to try [the station lights at blue hour](../docs/unity/Na-Knizeci-lights.jpg). These comparisons use offscreen renders of the game geometry and shaders.

Stop near [the benches on Radlická, at Anděl and at Na Knížecí](../docs/unity/Smichov-benches.jpg). On the north bus island one seated passenger checks the time. Walk past the shelter and listen for [quiet conversations](Tools/Crowd/README.md#conversations). Turn toward the people or back away to hear the sound move and fade. Press **F2** and adjust **Surroundings** to change the volume of street sounds. The **Street** button applies a mix preset.

[Listen to the indicator relay](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/GT-indicators.mp3). The GT idles with hazards on, first from the driver's seat and then from outside at 4 seconds. One relay clicks for both lamps. **F2 → Engine** adjusts its level. The sample uses the C# synthesizer and the same flash timing as the car.

[Hear Anděl and the hill in stereo](../docs/unity/Andel-to-the-hill.mp3). The first ten seconds isolate the street below. At ten seconds the same listener moves uphill to Pod Děvínem. Distant road noise softens, leaves rustle and the echo fades. Turn around in the game to hear the distant traffic move across the stereo field.

Both examples use the game synthesizer. The sound uses elevation and the direction of Křížová as approximate cues. The preview raises both examples by 23 dB, with a short fade at each end. To hear the original levels, run `dotnet run -c Release --project unity/Checks/Sound -- --district-wav district.wav` from the repository root.

## Pick a finish

Bring the GT to a stop. Press **Z** to cycle from copper through petrol green, burgundy and ivory. The bonnet matches when you switch to the driver’s seat.

![Four finishes on the same GT](../docs/unity/GT-paint.jpg)

Offscreen Vulkan views using the game’s paint shader and body colours. On Unity, a custom finish can take the body and bonnet out of SRP batching. Geography © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL.

## From the driver’s seat

Drag with the left mouse button to glance through either side window or down at the instruments. Release to look ahead again in about half a second. Very wide screens allow less rotation because you can already see more of the side windows.

[![The GT driver’s view of Anděl at dusk with gloves on the wheel](../docs/unity/GT-at-dusk.jpg)](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/GT-steering.mp4)

[Watch a full steering reversal](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/GT-steering.mp4) · 2.6 seconds, silent. The image and animation use an external Vulkan renderer and the GT's cockpit and grip models. Check visibility and lighting again in Unity.

Press **O** in the GT to try leather driving gloves. The hands change grip in tight turns. Press O again to see the small oil gauge unobstructed.

Use **I** for a live centre mirror. It starts off to keep the extra camera optional. Look for the tram at Anděl or traffic on Radlická. The two small wing mirrors keep their baked reflections. For a full view of the road behind you, hold **B**.

Start the GT and press C three times. The wheel, gauges, gear display and lights move with the car. The separate speed panel disappears. Press Tab to put the map away. Hold B for a live view behind you. The side mirrors use static street reflections.

![Anděl viewed from behind the wheel of the GT](../docs/unity/GT-Cabin.jpg)

This preview uses the cockpit geometry in an external Vulkan renderer. For the rig, the instrument calibration and the decorative controls see [the cockpit notes](Tools/Cabin/README.md).

## First drive checklist

1. Check the tram and the shopfront across from the GT. Wait for the map, start driving and try each view. Watch for missing materials, enlarged UI or a camera blocked by the car.
2. Drive one side of the GT onto the pavement at low speed. The suspension should tilt and settle. Reverse onto the street. A pole or building should stop the car.
3. Follow the route uphill and back. Pay particular attention to tram clearance, the first turn, the climb, garage entrances, the Kroupova bend and the turnaround. Try the six starts and recover from a side road.
4. Listen for cobblestones, gear changes, a passing tram and the horn. Open the map, confirm the sound and motion pause, resume, then try muting. While the radio plays, try F2, select Street, return and compare with Original. Check the sound after a focus change.
5. Check for passing cars on Radlická and Kroupova. Watch a car approach a blocked road, stop and pull away. Test the camera and X recovery near another vehicle.
6. Compare the opening and driving views to the art references. Press M after driving for a few seconds. The pause screen shows recent fps and the last 600 driving frames at most. P95 means 95% of these frames were that fast or faster. The window resets on travel and recovery. It stays in memory. Keep personal logs and machine identifiers out of GitHub.

## Drive in the rain

Try the [garage at night](../docs/unity/Pod-Devinem-night-rain-pair.jpg). Turn on **F3**, then press **Y** twice from overcast. Back the GT through the shutter. Watch [the wipers at the eave](../docs/unity/GT-from-cover-to-storm.mp4) and try **I** for the live rear mirror in the driver's seat. Get out with **F** and walk under the roof. Listen for [rain softening](../docs/unity/Pod-Devinem-rain.mp3) and the [short reflection of the door and your steps](../docs/unity/Pod-Devinem-garage-sound.mp3) inside. Each audio clip repeats the action with the new sound in the second take. See the [comparison notes](Tools/Shower/README.md#rain-under-cover).

Press **F3** and cycle **C** to the GT driver's seat. Look past the tips of the blades. Droplets outside the sweep creep upwards at speed. Stop by the shops and watch thin streams form and the last hint of the wipe fade. Compare [overcast](../docs/unity/GT-windscreen-day.jpg), [night](../docs/unity/GT-windscreen-night.jpg) or [both droplet methods in motion](../docs/unity/GT-windscreen-compare.mp4). In the short split-screen clip the original mesh is above the [new glass](Tools/RainGlass/README.md). These previews use an offline Vulkan replay.

The longer street drive below shows the earlier drops and the stereo mix.

[![Wipers clearing rain from the driver’s side on Radlická](../docs/unity/GT-windscreen.jpg)](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Smichov-shower.mp4)

**[Watch the 5.8-second drive in the rain](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Smichov-shower.mp4)** · 720p, stereo. Listen for the quieter sound of rain as the camera moves inside. The preview uses the district meshes, game shaders and simulated driving in an offscreen Vulkan renderer. The audio follows the same car and tram positions in the C# synthesizer. The [capture notes](Tools/Shower/README.md#preview) explain the mix and what remains to check in Unity.

## Compare the light

At Anděl, follow Plzeňská past the [glass offices and shop arcade of Palác Anděl](../docs/unity/Palac-Andel.jpg). Compare the bands of blinds above the colonnade by day and at blue hour. The [corner study](Tools/Architecture/CornerStudy/README.md) distinguishes mapped geometry from design estimates. Farther up Radlická, look across the long front of Ženské domovy. [Compare its 1,120 upper windows](../docs/unity/Zenske-domovy-windows.jpg) in daylight and at blue hour. These paired pictures use the game assets and shaders in an offline Vulkan renderer. Map data © OpenStreetMap contributors, adapted terrain © ČÚZK, 2026.

Press Y or click the weather label on the title screen. You can also press Y mid-drive. Press **Y** three times from late afternoon to drive by moonlight. At Anděl, compare the light spilling onto the pavement and the reflections on the GT. On Na Konvářce, step out and look northeast over the river to see the moon and the lit bank. Try **L** on the hill to see where the headlamps reach. Selecting After rain alone keeps normal grip.

[Compare three streets after dark](../docs/unity/Evening-rooms.jpg). At blue hour and in moonlight, look at the upstairs windows along Plzeňská and Na Konvářce as you walk past. Watch the curtains move across your view of the room behind them. The [lighting study](Tools/EveningRooms/README.md) includes the method and limitations of this offline comparison.

Press **F3** for an active [street shower](Tools/Shower/README.md). In sunlight this brings in overcast skies. Use **Y** once for rain at dusk, again for a night shower and once more to return to dry afternoon. **F3** stops the shower in place. Rain builds over a second and freezes with the street during photo mode and pause. In the driver’s seat, look for water on the glass. The wipers change their timing with the shower and return to rest when it stops. The GT takes a little longer to stop at speed, especially on stone. At walking pace you still have the same control when parking or climbing a curb. The grip change is a game tuning choice. It does not model stopping distances for real roads.

[Watch an umbrella open on Plzeňská](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Plzenska-umbrella.mp4) · [See the street in a shower](../docs/unity/Smichov-umbrellas.jpg). Press **F3** and give the walkers a few seconds. After the rain stops, watch people fold their umbrellas at different times. The 2.2-second silent preview uses game poses, geometry and shaders in an offline Vulkan renderer.

[Listen to rain on the street and inside the GT](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/GT-shower.mp3) · 16 seconds of the C# synthesizer. Listen on foot, then from the seat at 5 seconds, under acceleration at 8 and in chase view at 12. Adjust rain and street sounds together with **F2 → Surroundings**.

![Five matched views of Smíchov in late afternoon, after rain and at blue hour](../docs/unity/Smichov-atmosphere.jpg)

Each row uses the same pose in the external Vulkan renderer. Blue hour and moonlight use window masks and the eight nearest street lights. These local lights cast no shadows, so some illumination can reach behind walls. All presets use the same reflection captures adjusted for the light.

![By moonlight, clockwise from upper left, Plzeňská, the ridge at Na Konvářce, Ženské domovy and Na Knížecí](../docs/unity/Smichov-moonlight.jpg)

These night views use the street meshes and sky and surface shaders in Vulkan. In the Windows player, compare the light around the lamps with **K**. The offline renderer omits Unity bloom, moving traffic and the on-screen controls.

[See the GT and tram headlamps at Anděl](../docs/unity/Smichov-lamps.png) or [watch their reflections move](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Smichov-lamps.mp4). The stills show the earlier lighting on the left and updated paving on the right. The silent two-second clip shows the earlier pass above the new one. Both use matched offscreen Vulkan renders. The light follows each vehicle's pitch and direction. The wet street catches a narrow highlight from each lamp. Try **L** after rain, at blue hour or by moonlight. The headlamps share the shadow limitation above.

## What the pictures show

The left column shows the earlier art. The right column uses the updated street, vehicle finishes, residents, tram, foliage, façades and lighting. The views are Anděl from the front, Anděl from chase, Na Konvářce and Pod Děvínem.

![Matched earlier and updated views, four pairs from the same camera positions](../docs/unity/Smichov-comparison.jpg)

These are offscreen Vulkan renders of the game’s geometry and HLSL. A separate test harness supplies camera poses, shadows and light data. Unity import, post-processing, gameplay UI and performance are outside that test. The [reflection captures](Tools/Editor/Reflections.md) represent static surroundings. Moving vehicles and people do not appear in the reflections.

[Compare the Anděl shopfronts and Ženské domovy entrance](../docs/unity/Smichov-frontages.jpg) from the same camera positions. At Zlatý Anděl, follow the curved bakery windows round to Nádražní and the E6 metro entrance. On Ostrovského, take the courtyard path to the name above the front door. The building outlines and this entrance position are mapped. The [shop signs and interiors](Tools/Architecture/References/andel-bays.md), [window details and door fittings](Tools/Smichov/Domovy/README.md) are original interpretations.

Follow the stepped corner building south from Plzeňská onto Radlická. The fifth display bay has a hi-fi window with two speakers, a turntable and record sleeves. It is an original display inspired by the mapped shop category. [Radlická shop sources and bake](Tools/Architecture/RadlickaShop/README.md)

[See the same district at blue hour](../docs/unity/Smichov-after-hours.jpg). Look for the curved bakery display, the separate shelves and aisle along Nádražní, and lights in individual apartments above Radlická. These are offscreen views using the same game shaders.

## What is mapped

At Anděl, follow the pale stripes and [tactile paving along platforms A and B](Tools/Smichov/Tactile.md). The map records the presence of the paving. Its pattern, colour and offset are estimates. On the hill, look for the [garage doors along Pod Děvínem](Tools/Smichov/Houses.md#reading-the-climb).

The [street line](Tools/Smichov/data/SOURCES.md) is 3,199 m long and the [estimated rise](Tools/Smichov/data/ELEVATION.md) is about 92 m. Route heights are fitted to DMR 5G bare-earth data, ČÚZK, 2026 ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). The [road layer](Tools/Smichov/data/ROADS.md) and [633 building outlines](Tools/Smichov/data/SURROUNDINGS.md) anchor the district. The first 95 m at Anděl are pedestrian space in the source. The game allows driving there and in either direction on the hill. A few road crossings and tunnels are simplified. Do not use the map for navigation.

The [survey](Tools/Survey/NOTES.md) distinguishes confirmed roof geometry from estimated appearance. Facades, shop signs, people, trees, furniture placement, parked vehicles, lane widths and local curb heights include artistic choices. The 1,265 m tram service follows mapped track. The schedule and line number are fictional. Pedestrians use local paths. When the GT teleports into a crowd or leaves no escape, a pedestrian can disappear until there is room.

Eleven cars follow routes with a combined length of 3.84 km. The oat-coloured [city saloon](../docs/unity/city-saloon-comparison.jpg) passes Na Knížecí on Ostrovského and turns south onto Nádražní. Watch for the delivery van heading north on Radlická and a saloon and hatchback passing in opposite directions on Křížová. The cars signal at selected bends, give way to the GT and stop before blocked crossings. Engine pitch and tyre sound change as they pass. Sound falls off over 64 m, with no wall occlusion. The [lane notes](Tools/Traffic/README.md) describe the limited coverage, traffic visibility estimates and hills excluded from these paths. There are no live signal timings or queues at shared junctions.

The route, mapped content and derived databases are © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). See [Notices](Notices/CREDITS.txt) for all data sources and fonts.

## Working on the game

| Area | Starting point |
| --- | --- |
| Car handling, tyre contact and body motion | [Simulation](Assets/PragueDrive/Simulation), [district queries](Assets/PragueDrive/Geography) |
| Game loop, camera, dashboard and audio | [Runtime](Assets/PragueDrive/Runtime), [sound synthesis](Assets/PragueDrive/Sound) |
| Flats and furniture | [Room generation](Tools/Flats/README.md), [walking plans](Assets/PragueDrive/Flats/FlatPlan.cs), [interactions](Assets/PragueDrive/Runtime/FlatView.cs) |
| Road geometry, inlays, signs and collision boxes | [Street tools](Tools/Smichov/README.md) |
| Landmarks, skyline and neighbourhood | [Architecture](Tools/Architecture/README.md), [houses](Tools/Smichov/Houses.md) |
| Residents, tram and parked cars | [Crowd](Tools/Crowd/README.md), [tram](Tools/Tram/README.md), [fleet](Tools/Fleet/README.md) |
| Moving cars | [Lanes and encounters](Tools/Traffic/README.md), [models and lights](Tools/MotorPool/README.md) |
| Walking, traffic and parking | [Walk model](Assets/PragueDrive/Walking), [pedestrian tests](Checks/FootTraffic/Program.cs), [keyboard parking trials](Checks/Parking/README.md) |
| Valka Radio | [Track sources and audio checks](Tools/Radio/README.md), [playback checks](Checks/CarRadio/Program.cs) |
| Route evidence | [Mapped approaches](Tools/RouteAudit/RESULTS.md), [building tags](Tools/Survey/Evidence/README.md), [terrain sources](Tools/TerrainSources/README.md) |
| Latest map comparisons | [Four junctions](Tools/JunctionEvidence/README.md), [tram stops and track hardware](Tools/OverheadEvidence/README.md). These compare December OpenStreetMap records to the earlier source data. The game still follows the earlier streets. |
| Street search and arrival | [All directory entries from six starts](Checks/DestinationReach/REPORT.md) |
| Sound transitions | [Engine, camera, walking and mute checks](Checks/MixTransitions/REPORT.md) |
| Hillside reference priorities | [Roof evidence](Tools/RoofCoverage/README.md), [street-level reference cameras](Tools/Survey/Views/README.md), [offline shape comparison](Tools/HillModel/README.md) |
| Shader inputs and reflections | [Material guide](Tools/Editor/Reflections.md) |

Run these checks from the repository root with Python 3.12 and .NET 8. Each C# check is a self-contained console program. The automated checks exercise the data and simulation. Run the checklist above to cover Unity itself.

```sh
python3 unity/Tools/metadata.py
python3 -IB unity/Tools/TerrainEvidence/test_terrain_evidence.py
python3 -IB unity/Tools/Editor/probe_positions.py
python3 -IB -m unittest discover -s unity/Tools/RouteLandmarks
python3 -IB -m unittest discover -s unity/Tools/PlayerReport
python3 unity/Tools/Smichov/survey.py --require-data
python3 unity/Tools/Smichov/check_survey.py
python3 unity/Tools/StreetNames/build.py --check
python3 -B -m unittest discover -s unity/Tools/StreetNames -p 'test_*.py'
for path in RouteAudit TerrainSources Survey/Evidence Architecture/References JunctionEvidence OverheadEvidence RoofCoverage Survey/Views ViewAudit; do
  python3 -I -B -m unittest discover -s "unity/Tools/$path" -p 'test_*.py'
done
python3 -IB unity/Tools/Survey/Views/views.py --check
python3 -B unity/Tools/WindowsAudit/test_windows_audit.py
python3 -I -B -m unittest discover -s unity/Tools/DesktopLayout
for suite in Packs Driving SideStreets Route Tram TramCabinSound PlatformBoards Traffic Crowd Umbrellas Sound CityClock GtDoors GtDoorSound Telemetry Replay Cabin Gloves Atmosphere Smoke StreetNames Navigation Skids GtSkids RailContact Radio Walking FootTraffic InputProfile Photo PhotoWalk CarRadio GtPaint WindowsXboxInput MapView StreetSearch BrakeDistance PedestrianAccess RecoveryStress Wayfinding DrivePin PinTurns DistrictMap Shower DestinationReach MixTransitions Parking ParkingPlaces HillRun StreetFeel SignalCycles; do
  dotnet run -c Release --project "unity/Checks/$suite" || exit 1
done
for wetSuite in Route SideStreets BrakeDistance; do
  dotnet run --no-build -c Release --project "unity/Checks/$wetSuite" -- --wet || exit 1
done
```

The C# checks above run on .NET 8, which has API that Unity's .NET Standard 2.1 profile lacks, such as `MathF.Tau`. Run `python3 unity/Checks/RuntimeApi/check.py` to compile the runtime scripts that do not use UnityEngine against .NET Standard 2.1 with C# 9, once as the Windows editor and once as the Windows player. It reports every compile error and exits with 1. Add `--list` to see which scripts it compiled and why the others were left out. It is not part of CI yet, and it does not replace a Unity compile.

To hear the signal relay from the driver’s seat and chase camera, append `-- --relay-wav /path/to/relay.wav` to the Sound command. To hear the shower and a louder isolated comparison, append `-- --rain-wav /path/to/ambience.wav` to the Sound command. For a stereo test signal, append `-- --wav /path/to/test.wav` to the Sound command. Use `-- --traffic-wav /path/to/passes.wav` to hear separate vehicle passes. Use `-- --rail-wav /path/to/crossing.wav` for the paired rail hits or `-- --walk-wav /path/to/steps.wav` for a walk past the idling GT. For new resources, let the editor create the matching metadata or use `python3 unity/Tools/metadata.py --write` for supported generated types. Existing GUIDs are retained. Move the asset and its metadata together.
