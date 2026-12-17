# HillHomes integration hooks (tasks 242-244)

Three small changes in shared generators put the fitted entrances into the game. None is applied on this branch. All three read only files in this folder, so they are deterministic and change nothing while `layer.json` is unchanged. The diff below was applied to main `9846207` in a scratch tree and dry-run there:

- `Konvarce/layer.py` `build()` returned five batches with 14,524 triangles, 90 more than today's 14,434 and inside its 60,000 budget. The two HillHomes batches come after the three existing ones, so `CameraTops.csv`, which reads the first two, is unchanged.
- `street.obstacles()` returned the one HillHomes cheek among its 12,914 boxes.
- The SouthGardens edit only appends rows to `WalkSteps.csv` after the existing ones.

```diff
diff --git a/unity/Tools/Smichov/Konvarce/layer.py b/unity/Tools/Smichov/Konvarce/layer.py
index 9e8a2c0..26b648f 100644
--- a/unity/Tools/Smichov/Konvarce/layer.py
+++ b/unity/Tools/Smichov/Konvarce/layer.py
@@ -1014,6 +1014,10 @@ def build(ctx=None):
         meshes.append(record)
     # Keep the two hard-contact batches first for CameraTops.
     meshes.append(plants.checked())
+    # HillHomes entrances (tasks 242-244): two batches read from its layer.json.
+    sys.path.insert(0, str(Path(__file__).resolve().parent.parent/'HillHomes'))
+    import draw as hillhomes
+    meshes += hillhomes.meshes()
     count = sum(len(m['indices'])//3 for m in meshes)
     if count > BUDGET:
         raise ValueError(f'Konvářce layer over budget: {count} triangles')
diff --git a/unity/Tools/Smichov/SouthGardens/build.py b/unity/Tools/Smichov/SouthGardens/build.py
index 4364461..6f93dc2 100644
--- a/unity/Tools/Smichov/SouthGardens/build.py
+++ b/unity/Tools/Smichov/SouthGardens/build.py
@@ -1032,7 +1032,10 @@ def outputs(site, parts, boxes, meshes, folder, pack):
     np.savetxt(folder/CAMERA_TOPS.name, tops, delimiter=',', fmt='%.5f',
                header='x,z,halfWidth,halfLength,yaw,top', comments='')
     # Uphill within each approach, PG01 orientation, visible top in metres.
-    np.savetxt(pack.parent/WALK_STEPS.name, [step for p in parts for step in p.steps],
+    # HillHomes landings and treads (tasks 242-244) follow, in door order.
+    sys.path.insert(0, str(HERE.parent/'HillHomes'))
+    import draw as hillhomes
+    np.savetxt(pack.parent/WALK_STEPS.name, [step for p in parts for step in p.steps] + hillhomes.walk_rows(),
                delimiter=',', fmt='%.6f', header='x,z,halfWidth,halfLength,yaw,height', comments='')
     soft = []
     for p in parts:
diff --git a/unity/Tools/Smichov/street.py b/unity/Tools/Smichov/street.py
index 60deb2c..7b0952f 100644
--- a/unity/Tools/Smichov/street.py
+++ b/unity/Tools/Smichov/street.py
@@ -155,6 +155,7 @@ def obstacles(ceilings=None):
     for folder, groups in (
         ('Konvarce', ('stone', 'garden')),
         ('DomovyEdge', ('stairhead_e1', 'stairhead_e2', 'lift_gate', 'bicycle_parking')),
+        ('HillHomes', ('cheek',)),
     ):
         source = Path(__file__).parent / folder / 'proposed-collisions.json'
         rows = json.loads(source.read_text(encoding='utf-8'))
```

After applying it, rebuild in this order and rerun the checks that read the outputs:

```sh
python3 -I unity/Tools/Smichov/Konvarce/layer.py        # Konvarce.bytes gains the two batches
python3 unity/Tools/Smichov/street.py                   # Ground.bytes gains the cheek box
python3 -I unity/Tools/Smichov/SouthGardens/build.py    # WalkSteps.csv gains the HillHomes rows
python3 unity/Tools/metadata.py
dotnet run -c Release --project unity/Tools/Smichov/HillHomes/Check
dotnet run -c Release --project unity/Checks/Walking
dotnet run -c Release --project unity/Checks/PedestrianAccess
```

`BankPath/Check` requires its rows to stay contiguous in `WalkSteps.csv`; the HillHomes rows go after every existing row, so they do. `SouthGardens/build.py --check` compares the installed `WalkSteps.csv`, so commit the rebuilt file with the hook. Mail slots are drawn as geometry in the `Ironwork` batch, so no decal or door-bay change is needed.
