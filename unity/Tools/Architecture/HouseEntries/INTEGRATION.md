# Building and checking the two entrances

The five production hooks are installed. [integration.diff](integration.diff) records their changes from `219cffd` for review. Applying it again would duplicate the entrances.

## What changes

- `Smichov/buildings.py` skips the middle pane on the north wall of building 35184422304426 after consuming the seeded draws. Comparing all 124 Houses batches with the prior bake leaves exactly four FacadeBays and eight FacadeLime vertices out of tile `Smíchov 0 -12`. Every other position, colour, normal, UV and triangle order matches, including the Radlická shop. The district window survey loses one pane.
- `Smichov/Konvarce/layer.py` keeps the seven earlier batches and appends 852 FacadeLime triangles, 216 Ironwork triangles and four unlit triangles for the two lenses. That puts Konvarce at 18,990 triangles and ten batches. The awning light shares the existing untextured material.
- `Smichov/SouthGardens/build.py` keeps 74 walk supports and appends 18. The tread meshes and rows share the same axes. Each top sits about 19 mm above the highest clipped ground triangle underneath. Each sloping apron follows the underlying grade with a 6 mm visual lift and uses the existing ground support. The original SouthGardens report counted 51 east-side planted stations before its own construction. The current district gives 50 with either the earlier or updated Houses and Konvarce packs. The SouthGardens mesh stays identical.
- `Smichov/street.py` adds two ceilings after the original 12. Each matches the underside of the awning, 2.61 m above the landing. SightLine caps the rising camera 22 cm below it. At the middle of each canopy, rain cover is 0.733 under the standard 75 cm edge fade. The road stays exposed. The 12,974 Ground obstacles and 146 CameraTops stay intact.
- `Packs/MeshPack.cs` permits the named unlit Konvarce batch to feed LampField. Each four-corner warm lens yields one light. There are 153 district centres in the checked build. At one-metre intervals or closer through the turn, all 414 light and eye pairs within the shader’s range remain active. The existing lights stay in their original positions. Terminal loads after Konvarce, so the two new centres precede the Terminal group in memory.

## Reproduce

Run from the repository root with the existing Smíchov Python dependencies and .NET 8. The entry generator reads the installed ground. Its own files are [entries.json](entries.json) and [preview.obj](preview.obj).

```sh
S=unity/Tools/Smichov
E=unity/Tools/Architecture/HouseEntries
python3 -B "$S/buildings.py" --mesh-only
python3 -B "$E/house_entries.py"
python3 -B "$S/Konvarce/layer.py"
python3 -B "$S/HillHomes/draw.py"
python3 -B "$S/SouthGardens/build.py"
```

The full `python3 -B "$S/street.py"` bake includes Overhangs. When retaining the installed road and ground, this smaller refresh regenerates the same ceiling table and checks that the solids still match.

```sh
PYTHONPATH="$S:$PYTHONPATH" python3 -B - <<'PY'
import numpy as np
from street import obstacles, RES
from Konvarce.layer import read_pg01
roofs = []
assert np.array_equal(obstacles(roofs), read_pg01()[2])
np.savetxt(RES/'Overhangs.csv', roofs, delimiter=',', fmt='%.6f',
           header='x,z,halfWidth,halfLength,yaw,ceiling', comments='')
PY
```

## Regression checks

```sh
python3 -B "$E/house_entries.py" --check
python3 -B "$S/buildings.py" --mesh-only --check
python3 -B "$S/SouthGardens/build.py" --check
for folder in "$E" "$S/Konvarce" "$S/SouthGardens" "$S/HillHomes" "$S/HillGates"
do
    python3 -B -m unittest discover -s "$folder"
done
for suite in "$E/Check" "$S/HillHomes/Check" unity/Checks/{Packs,Atmosphere,Shower,Sound}
do
    dotnet run -c Release --project "$suite"
done
```

The Python tests overlay the rendered triangles with every matching walk and cover rectangle, intersect the supports with actual ground, check projecting ledges and compare the generated house with its original seeded windows. The shelter audio check locates the Radlická display by physical position and dimensions, independent of the table’s last row.

[Check/Program.cs](Check/Program.cs) runs both vehicle models at 30, 60 and 144 Hz. Each approach drives and brakes on asphalt, exits onto public paving, reaches the landing and returns to the same parked car. A dry walk and a run after a wet approach exercise every support in both directions. The two round trips span 89.76–90.03 m via the stair and 9.43–9.69 m at Pod Děvínem. These are headless production model checks. The walking replay uses the real static contacts and an empty pedestrian scene. The district route and FootTraffic suites check traffic separately.
