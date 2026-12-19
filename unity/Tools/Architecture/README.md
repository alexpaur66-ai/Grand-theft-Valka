# Smíchov architecture

The Unity project loads the finished mesh packs and textures from
[Resources/Architecture](../../Assets/PragueDrive/Resources/Architecture).
The generators here are offline authoring tools. A player needs none of
the tools or the source maps installed.

## Placement

**Andel.bytes** is one static landmark. Load it at the Unity world origin
with identity rotation. X points east, Z north and Y up. The base follows
the starting plaza's estimated grade, with the upper floors level. The
outside envelope including trim spans X −35.90 to 51.99 m, Z −184.64 to
−14.19 m and Y −0.83 to 27.02 m. Omit the ten source ways in
[andel.json](andel.json) from generic building generation to avoid
overlapping meshes.

The two mapped footprints and eight building sections give six roof
heights at 11, 14, 17, 20, 23 and 26 m. Map heights can be inferred from
floor counts. They are approximate. The faint silver print around the corner,
interiors, railings, reflected skyline and aluminium cladding are original
interpretations. The visible E6 passage reaches the vicinity of the mapped
Anděl entrance. The station and shops are scenery. The diagram in the
hall is decorative.

The ground floor follows the bay plan in [andel-bays.json](andel-bays.json)
and its evidence sheet, [References/andel-bays.md](References/andel-bays.md).
Each bay is a broad shopfront with an interior room, a narrow office door,
a lobby, a service shutter, a clad pier or the E6 passage. The glazing sits
2 m back under the glass corner and 1.6 m back behind the Nádražní columns.
Bay order comes from the footprint, OSM tenant points and Commons
photographs. Widths, heights, recesses and column spacing are estimates.
Each shop has a lit fascia box with a **fictional** name and a category
line, never a real brand; the table is in the bay sheet. Unknown tenants
get a design category. The silver trim and cool glass on the corner follow
the dated photos (2013-2025). The bakery and Nádražní arcades
use recessed walls and column bases for contact. The shops and E6 stay
closed. Rebuild [street.py](../Smichov/street.py) after changing the
recesses or columns. It writes the contact rows to Ground.bytes and
camera limits to Overhangs.csv. Check the Walking and Photo projects.
In a tight space under an awning, the camera can move closer than the
requested 3.2 m minimum orbit radius to stay below the fabric.

The Zlatý Anděl bakery has a dark fascia between the corner and Plzeňská
columns. One striped canopy shades the known Plzeňská bay behind the column.
The bay plan gives the render and camera ceiling generators the same bounds.
The fascia carries the bakery's fascia box (fictional name Zrnko). [Survey and source views](ShopSurvey/README.md)

The shopfront mullions, transoms and door frames use a satin aluminium
finish. Dark painted steel sits below the glazing. Both use the existing
solid surface shader and separate vertex-coloured batches. [Day and moonlight comparison](../MaterialStudy/ShopMetal/README.md)

The seven bakery panes use thinner-looking clear glass. From the bakery-side
photo mark the displays read through the door, and the street reflection
grows stronger as you walk around the corner. The bake tags these panes
with vertex alpha 55 in the existing shop-glass batch. The shader uses the
same street reflection and straight-alpha blend. The aluminium still provides
the physical frame edges. The original single-pane proposal and source notes
are preserved in the [shop glass study](../MaterialStudy/ShopGlass/README.md).

[Afternoon](../../../docs/unity/Andel-bakery-day.jpg) · [Rain](../../../docs/unity/Andel-bakery-wet.jpg) · [Moonlight](../../../docs/unity/Andel-bakery-night.jpg)

The production shader applies fog and exposure to the street reflection before
multiplying it by the two-interface Fresnel weight. A bright solar highlight
adds coverage, up to 0.0966 at normal incidence. This keeps the colour in
range when it is divided by alpha for the existing blend. Applying the tone
curve after this division would clip bright reflections. The check in
[the glass study](../MaterialStudy/ShopGlass/test_bakery.py) covers the
display response and the blend at face-on and grazing angles.

In 18 paired 768 × 432 Vulkan renders, changed pixels stayed inside the
projected bakery panes, with two pixels of tolerance for antialiasing.
The forward fragment variant added 140 SPIR-V instructions. Texture
operations, derivatives and stage bindings stayed constant. The comparison
uses the game assets in an offline renderer with street rain and a static
windscreen. Desktop GPU timing remains unmeasured.

The shop sheet keeps the shader's layout: back walls above V 0.367 glow
at blue hour, the lettering, title and plaques below it glow less. Room
ceilings, floors, side walls and the recess paving sample a plain wall
tone from the same sheet, so they add a warm spill at night. Soffit
downlights use the warm unlit colour that the shader brightens at blue
hour. Sign widths follow the measured lettering, so a different font also
changes `Andel.bytes`.

**Street.bytes** reuses the original [townhouse and camera display
generator](../../../src/facades.js), [wall hardware](../../../src/street.js),
[Prague print illustrations](../../../src/assets/prague.webp) and
[generated wood grain](../../../src/assets/mahogany.webp). Each of the 20 lots
has a separate part name, a closed rear wall and two gables for use on
shorter blocks. Individual façades represent the neighbourhood's style.
Their dimensions and placement are fictional.

| Parts | Facing | Lot boundaries in local Z, metres |
| --- | --- | --- |
| west01 through west10 | +X | −65, −49, −36, −22, −10, 3, 15, 26, 39, 52, 65 |
| east01 through east10 | −X | −65, −52, −37, −24, −11, 4, 16, 30, 42, 54, 65 |

The wall faces are at X ±8.4 m. The closest ground-floor trim stays
outside ±8.05 m. Fotografie is west04 and Kavárna is east08. The separate
`plaque` part faces +X on the west wall at Z 0. It reads Radlická,
Smíchov, Praha 5. The optional `wires` span Z −65 to 65 m, with a central
contact line at Y 5.7 m. Select only the pieces relevant to a given street.

## Rebuild and check

From the repository root, install the locked Node dependencies with
`npm ci`. Use Python 3 with Playwright, Chromium, ImageMagick 7 and DejaVu
fonts. The sample exports used Node 24, Python 3.12, Playwright 1.62,
Chromium 156 and ImageMagick 7.1.1. Different fonts or encoders may change
texture bytes. Pass `--chromium /path/to/chromium` to choose another
executable.

```sh
python3 unity/Tools/Architecture/bake.py
python3 unity/Tools/Architecture/bake.py --andel
python3 unity/Tools/Architecture/bake.py --check
python3 unity/Tools/Architecture/bake.py --andel --check
```

The baker starts a temporary loopback Vite server, exports geometry and
sRGB textures with a headless browser, then calls the shared PD01 writer.
Use mipmaps and repeat wrapping. Keep alpha on the three Elevations
textures for the cutouts.

The checks decompress the actual packs and load every referenced texture.
They verify index bounds, finite coordinates, unit normals, winding and
part extents. For visual checks the following commands render isolated
views with Three.js into the ignored `.proof/` directory. They help catch
missing walls or reversed lettering and do not test Unity's URP lighting.

```sh
python3 unity/Tools/Architecture/bake.py --show row photo cafe oblique plaque rear westend eastend
python3 unity/Tools/Architecture/bake.py --andel --show corner plaza high bakery fascia metro arcade
python3 unity/Tools/Architecture/bake.py --andel --show corner-curb corner-gt plzenska-curb plzenska-gt nadrazni-curb nadrazni-gt e6-curb e6-gt signs drugstore
python3 unity/Tools/Architecture/bake.py --andel --night --show corner-curb corner-gt
python3 -I -m unittest discover -s unity/Tools/Architecture -p 'test_andel_bays.py'
```

The bakery fit check reads the baked fascia and canopy from `Andel.bytes`
and compares them with the pavement and `Overhangs.csv`. Run the Photo and
Shower checks after changing the fabric bounds. [Matched pavement and driver previews](../../../docs/unity/Andel-corner-shop.jpg)

The `-curb` views stand 1.6 m above the pavement. The `-gt` views sit
1.085 m above asphalt or setts with the GT's 68° vertical field of view.
The tests compare each camera with the installed wheel and walking surfaces.
`--night` approximates blue-hour lighting in Three.js. The [Views](Views)
folder holds offline renders. For Unity, check the scene in the player.
`--andel --check` also rebuilds the landmark in memory and fails if the
PD01 geometry or either shop texture differs. Use matching fonts and
the same Chromium version to reproduce the textures.

## Map data

**© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)
via [Protomaps](https://protomaps.com/)**. The spatial data in
[andel.json](andel.json) are available under the
[Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
Keep attribution visible with a link to the derived data when distributing
the game. The game's original graphics and code are separate works.

The source is the [Prague extract](../Smichov/data/SURROUNDINGS.md)
from 7 October 2026. The local tangent origin is 14.403841° E,
50.072006° N. Only the outline and height data are needed for the floor
plates. With Shapely 2.2 installed, regenerate them from the included
surroundings files using

```sh
python3 unity/Tools/Architecture/plates.py unity/Tools/Smichov/data
```

The script selects the ten mapped ways, joins their overlapping volumes
at each height and simplifies the horizontal outline by 5 cm. Each exterior
ring starts at the westernmost point and runs counterclockwise in X and Z.
The ground-floor shop assignments refer to those ordered edges. Recheck
the anchor, entrances and camera views when changing the map source.

## Outer blocks and the terrain edge

**Distance.bytes** is static at the world origin. It contains 1,283 extra
building plots and four low-detail slopes beyond the gameplay boundary.
The 518 plots touching the playable rectangle have 4,223 short wall
colliders. A car can reach the unpaved side of a building without driving
through the wall. The other plots provide the skyline. Three elongated
overhead footprints at [Na Knížecí](../Smichov/Terminal/README.md) now
belong to the station. Passengers can walk underneath them.

**FarBand.bytes** is also static at the world origin. It adds 625 mapped
buildings between the outer blocks and the camera's 780 m reach, all
outside the playable rectangle and without colliders. Most roofs are
IPR Praha Budovy 3D faces clipped to the map outlines. See
[FarBand](FarBand/README.md) for sources, credits and the rebuild.

The [southern view along Na Konvářce](Horizon/SOURCE.md) includes the
Nový Zlíchov fork, the footpath between the two stretches of that road
and the railway over the western branch. The asphalt and the mosaic
pavements meet the original road at Z −2160 m. The bridge, lamps and
verges beyond that line are scenery. The car still recovers at Z −2150 m.
Two small footprints on the steep west bank now use windows instead of
inferred garage shutters. There is no mapped drive up this bank.

[Across the bend on the east bank](../../../docs/unity/Na-Konvarce-shutters.jpg),
the [OpenStreetMap extract](../Smichov/SouthGardens/osm-extract.json)
identifies [way 50215343](https://www.openstreetmap.org/way/50215343)
as a garage and [way 50215353](https://www.openstreetmap.org/way/50215353)
as a single-storey house. The house survey of 2026-12-19 found it taller: its
roof top and eave come from [HillHeights/street-tops.csv](../HillHeights/street-tops.csv)
(IPR Praha Budovy 3D above the lidar ground, 15.0 m and 11.2 m), so it has an entry
row and upper window rows like the other outer blocks. Na Konvářce 1/1753 uses the
same table (12.9 m and 8.5 m). The smaller plot uses an estimated flat roof
3.19 m above the high point. Both closed bays face the street. Their
openings are about 2.3 m high. The two vents on each other wall, trim
and faint wear in the grass are illustrative. No driveway is recorded
there. The ground falls steeply below the pavement and the doors stay shut.

The [extra footprints](distance-sites.json) and
[wall collision rows](../Smichov/data/distance-collisions.json) derive
from the same **© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)
via Protomaps** source and are available under
[ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The data use
the same axes as Anděl. The extraction selects buildings beyond the
140 m corridor, recesses each outline by about 21 cm to separate party
walls and simplifies it by 24 cm. It omits ambiguous overlaps with other
buildings, obstacles, streets or paving. Of the 267 plots without a supplied
height, 266 use the median of seven nearby buildings of similar footprint
area. The east-bank garage uses the estimate above.
Roof shapes, window patterns and entrances are estimates. These models
do not establish the appearance of an individual address.

The outer terrain uses the existing [NASA/NGA SRTM-derived terrain
model](../Smichov/data/ELEVATION.md) and its clamped edge values. The
first row of each strip uses the exact vertices of the PG01 perimeter.
The slopes continue 850 m beyond the playable area to prevent gaps at
the horizon. The bake groups each of the two long side slopes into
1,350 m bands. It leaves the south slope together for the terminal's
planting bake. The largest wall batches split into two groups by whole
building, and identical vertices share indices within each batch. Unity
can cull the smaller batches through the existing pack loader.
[Distance geometry and visibility audit](../StreetLab/Visibility/README.md)

Every building footprint is intersected with the terrain
triangles so the foundation reaches below the lowest vertex and each
roof clears the highest. The new `DistanceWalls.jpg` tiles horizontally.
It combines the project's original generated windows from
`Smichov/FacadeBays.png` with painted stonework, plaster and cornices.
The roofs and slopes reuse `Smichov/RoofTile.jpg` and `Smichov/Verge.png`.
Set all three textures to sRGB with mipmaps and repeat wrapping.

Above the nearer roofs, the [view across the Vltava](Horizon/RIDGE.md)
uses mapped heights, water channels and building outlines in a separate
sky layer. Keep `ValleyAtlas.png` linear and uncompressed. The [rebuild
and checks](Horizon/RIDGE.md#rebuild-and-verify) are separate from the
terrain mesh and collision bake.

### Rebuild the outer blocks

After rebuilding the street, run `python3 unity/Tools/Architecture/distance.py --linked`
then `python3 unity/Tools/Smichov/Terminal/build.py` to fit the hillside
planting to the new terrain. Validate the road join, underpass, planting
limits and approach rails from the repository root.

```sh
python3 unity/Tools/Architecture/Horizon/test_horizon.py
python3 unity/Tools/Architecture/Horizon/railbridge.py
python3 unity/Tools/Architecture/distance.py --check --linked
python3 unity/Tools/Smichov/Terminal/build.py --check
python3 unity/Tools/Smichov/check_garages.py
python3 unity/Tools/Smichov/details.py --check
```

Use the Python dependencies for the
[Smíchov map tools](../Smichov/data/SURROUNDINGS.md) plus Pillow. The
checked-in sites, nearby textures, fixtures, foliage and ground suffice
for the normal offline build. From the repository root run

```sh
python3 unity/Tools/Architecture/distance.py --linked
python3 unity/Tools/Architecture/distance.py --check --linked
```

If the street geometry or fixtures change, rebuild the nearby Smíchov
assets and ground first. The optional extraction step requires the
[original Prague map](../Smichov/data/SURROUNDINGS.md). It updates the
derived site list and collision file together. Rebuild the ground again
after extraction so it contains the new wall rows.

```sh
python3 unity/Tools/Architecture/distance_map.py --extract /path/to/prague.pmtiles
python3 unity/Tools/Smichov/street.py
python3 unity/Tools/Architecture/distance.py --linked
```

`distance_map.py --check --linked` verifies every selected plot and
checks the inclusion of the exact float32 wall rows in `Ground.bytes`.
The ground pack stores each row as X, Z, half width, half length and yaw
clockwise from north in degrees.
