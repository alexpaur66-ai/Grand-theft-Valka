# Tram platform displays

The sign at Anděl shows the service to **Nádražní**. The sign across the street at Nádražní shows the service to **Anděl**. **NÁSTUP** appears when that coach has fully opened its doors at the pickup platform. Wait at **PŘISTAVUJE SE** while the empty return coach backs into the stop. **LZE PŘIVOLAT** matches the existing outbound wait action. Use the normal boarding prompt at a door. [Platform and road views rendered offline](Platform-displays.jpg)

Each display reads its own coach. Approximate minutes use its current station, speed and track limits. A sustained hold shows **ZDRŽENÍ** and takes the estimate off the screen. Once the return passenger gets off at Anděl, the estimate uses the actual remaining dwell and turnaround. Traffic and signals can hold either coach after an estimate appears. The map and photo mode freeze the readout. F9 records the two visible display rows in one byte per frame. Seeking restores those same rows, including the delay and boarding cues. Leaving the replay returns both signs to the live service. The last image in the comparison shows the destination-only atlas row.

The Anděl case mounts on the existing stop pole between its timetable and flag. The Nádražní stand is an estimated position on the outside of the existing pavement. The stand edge is 1.66 m from the regression test's walking transfer, and the case is 2.79 m from the stopped coach envelope. The boards reuse the district surface shader and its Barlow font assets. Both mounts together add five renderers, 166 triangles and one small atlas. The stand is visual street furniture. The road, walk and tram contacts use the existing bake.

The outbound coach now shows **NÁDRAŽNÍ** in the existing destination blind. The change is confined to the outbound destination area of the atlas. Route 7, fleet numbers and the return service's **ANDĚL** and **MIMO PROVOZ** art retain their existing textures.

## Checks and generation

```sh
dotnet run -c Release --project unity/Checks/PlatformBoards
python3 -B unity/Tools/TramRide/ArrivalBoard/bake.py --check
python3 -B unity/Tools/TramRide/ReturnTrip/signs.py --check
python3 -B unity/Tools/metadata.py
```

Run `bake.py` in this folder without `--check` to update `PlatformBoard.bytes` and `PlatformDisplay.png`. Run `python3 -B unity/Tools/Tram/bake.py --signs-only` to rebuild the outbound coach blind separately from the track and coach geometry. Bakers use the repository fonts, NumPy, Pillow and Shapely.

The production check runs both rides at 30, 60 and 144 Hz with live trams, road traffic and signals. It checks the covered outbound call, a complete approach from the south, both boarding and alighting transfers, the empty return turnaround, vehicle and walker holds, pause, and steady-state allocation. `--snapshots` prints the actor state and sign placement for offline views. The linked stills use the game meshes and shaders in Vulkan at pavement and road eye heights. Native-player input and rendering remain separate from this check.
