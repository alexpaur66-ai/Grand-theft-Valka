# Houses on the Franty Kocourka return link

The Franty Kocourka–Pod Kesnerkou link cuts through radar-based terrain at
the edge of the original drive. Fifteen nearby buildings from the existing
OpenStreetMap distance model now follow the terrain baked for the link.
Their mapped footprints and wall collision rectangles carry through the
rebake. The existing building height estimates, roof forms and wall palette
set the massing. Window sizes, basement openings and stonework are original
design estimates. [Street alignment and terrain provenance](../Smichov/DriveLinks/README.md)

The walls follow the roadway-independent terrain triangles under each plot.
A façade samples both its corners and every point where an edge crosses a
terrain triangle. Storeys stay level around the house. A bay gets a window
only where the whole sill clears its local grade. On the downhill side, a
daylight basement can sit above a raised masonry base. The small outbuilding
at the first bend uses short windows for its scale.

| Mapped plot | Minimum wall clearance to asphalt |
| --- | --- |
| `35184422299113`, near link station 16 m | 0.468 m |
| `35185747734320`, near link station 83 m | 0.421 m |

The clearance values use the baked carriageway triangles and the existing
wall rectangles. The pavement narrows on the house side. The
opposite footway carries the continuous walk through both pinch points.

The [side-by-side driver and walking views](distance-return.jpg) hold the
graded road, terrain, verge, cameras and lighting fixed. The comparison
uses the same baked parcels with the previous and updated façade rules. The
views came from an offline Vulkan renderer using the game geometry, textures
and shaders.

## Rebuild and check

Bake the street and contact terrain ahead of the buildings. Then run with
the shared Smíchov Python dependencies from the repository root.

```sh
python3 -B unity/Tools/Architecture/distance.py --linked
python3 -B unity/Tools/Architecture/distance.py --linked --check
python3 -B unity/Tools/Architecture/distance_return_check.py
```

The checks compare the mesh payload, check the legal carriageway and
pavement against the retained wall rectangles, and verify the foundation
depths and window clearances of the generated façades.
