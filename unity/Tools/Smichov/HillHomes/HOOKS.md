# HillHomes integration

The normal street and garden bakes use the three fitted frontages in this folder. The porch at way 50215477 has two 110 mm risers, a 1 m landing and a low retaining cheek. The other two doors remain flush and receive small blank plates attached to their existing leaves.

- `Konvarce/layer.py` keeps the three original batches and appends 90 HillHomes triangles in two batches. It appends the cheek's coping height to `CameraTops.csv` so an orbit above the cheek remains clear.
- `street.py` adds the cheek to `Ground.bytes` after the established contacts. The original ground faces, including the access paths, stay in place.
- `SouthGardens/build.py` appends the landing and tread to `WalkSteps.csv`. The existing SouthGardens and BankPath rows keep their original order.
- The standing points at all three houses are exposed to rain. A short door trim projects over the threshold and stops well before the standing points.

The fitter removes its exact installed rows from its view of the existing world before fitting. This keeps a second bake from treating its own cheek or tread as a neighbouring obstruction.

From the repository root, regenerate and verify with the normal Smíchov dependencies installed.

```sh
python3 -I unity/Tools/Smichov/HillHomes/hillhomes.py
python3 -I unity/Tools/Smichov/HillHomes/draw.py
python3 -I unity/Tools/Smichov/Konvarce/layer.py
python3 unity/Tools/Smichov/street.py
python3 -I unity/Tools/Smichov/SouthGardens/build.py
python3 -m unittest discover -s unity/Tools/Smichov/HillHomes
dotnet run -c Release --project unity/Tools/Smichov/HillHomes/Check
```
