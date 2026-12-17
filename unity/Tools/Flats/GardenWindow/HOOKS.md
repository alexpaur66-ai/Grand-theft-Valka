# Integration (for the integrator)

Base: main `70f454c`. Shared files are not edited in this PR.

The box sits outside the flat's street wall, so it belongs in the district (visible from the street and, through the clip plane, from inside). It should not go into `Resources/Flats/Hill.bytes`: that pack is only active during a visit and uses the room shader and its baked channels.

1. Write the pack (two `solid` batches, vertex colours, no texture):

   ```sh
   python3 -B unity/Tools/Flats/GardenWindow/window_box.py --pack unity/Assets/PragueDrive/Resources/Smichov
   ```

   This writes `Smichov/GardenWindow.bytes` with `Tools/Smichov/geometry.write_pack`. Add its `.meta` with `python3 unity/Tools/metadata.py`.

2. Load it with the other hillside dressing in `Runtime/PragueGame.cs`, case 6, after `art.Load("Smichov/Konvarce", transform);`:

   ```csharp
   art.Load("Smichov/GardenWindow", transform);
   ```

3. Add `'Smichov/GardenWindow'` to `PACKS` in `Tools/PhotoWalk/world.py` so view checks see it.

4. Re-run `python3 -B -m unittest discover -s unity/Tools/Flats` (the window-ray test in `test_layout.py` only reads interior geometry and the façade atlas) and, if wanted, the flat light bake, which will then include the 12–17 % daylight loss.

Not done here: appending to `Konvarce.bytes`. Its builder refuses geometry inside mapped building footprints (`layer.py`, "Houses geometry inside the Konvářce footprints"), so a separate pack is simpler.
