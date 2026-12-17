# Radlická corner clearance

From the repository root with current baked assets, the district Python dependencies (including NumPy and Shapely 2) and .NET 8, set CHECK to this directory.

```sh
CHECK=unity/Tools/Architecture/RadlickaCorner/Clearance
python3 -B "$CHECK/check_clearance.py"
dotnet run -c Release --project "$CHECK"
```

The Python check compares the oriented parked saloon near (−192.801, −73.386) with the corner wall. It verifies both folded mirrors and the nearby façade triangles against the installed PD01 assets, projects car-height geometry to the ground plane and checks actual PG01 wall boxes and pavement coverage. These projected distances are lower bounds. The old 9 mm result came from enclosing the entire car in a circle. The oriented collider clears mapped walls by 1.458 m. Body and mirror hulls clear the installed car-height façade by at least 1.604 m and 1.825 m.

The C# check runs production walking, traffic, crowd and driving logic. It walks and sprints eight metres past the saloon on the pavement, then drives sixteen metres on wet asphalt using both player cars. Each pass runs in both directions at 30, 60 and 144 Hz. A failed case raises an exception. This is a targeted clearance test of an unobstructed path in the baked district. It does not simulate Unity rendering, every crowd phase or the whole route.
