# Street grit

A switchable runtime layer that makes the streets around Anděl look dirty and lived in: stained and gum-spotted pavement, litter, overflowing bins, graffiti, pasted and torn posters, wall damp and drips. Everything is procedural and original. There are no photographs, brands, real words, real writers' tags or copied art; the "text" on posters is blocky bars and the graffiti is abstract strokes from noise and Catmull-Rom curves.

Files in `unity/Assets/PragueDrive/Grit/`:

- `StreetGrit.cs`: pure placement logic (no UnityEngine). Deterministic, with its own hash RNG and no `System.Random`.
- `GritAtlas.cs`: paints the two RGBA32 atlases (ground 1024 x 1024, walls 2048 x 1024) as byte arrays.
- `GritGeometry.cs`: builds one mesh per 48 m cell (decals that follow the ground, low-poly litter, bins and dumped items, wall quads). Pure arithmetic.
- `GritView.cs`: `internal sealed class GritView : IDisposable`. `new GritView(Transform parent, DistrictGround ground, Shader surface)`, `Visible { get; set; }`, `Dispose()`. It also has `SetDecalLight(float)` and `Placement`.

## Where and how much

Anděl centre is (-30, -8) in game metres (+X east, +Z north). `StreetGrit.Intensity(x, z)` is 1 within 110 m, fades smoothly (smoothstep) to 0 at 240 m and is 0 beyond. Pieces are drawn from pools weighted by Intensity, so density follows it, and nothing is placed where it is 0.

| Budget | Limit | Typical result |
| --- | --- | --- |
| Ground pieces (decals, litter, bin spill, heaped bags, dumped items) | 2500 | about 1890 |
| Street bins | 40 | 34 |
| Wall pieces | 160 | 160 |

The Grit check prints the live counts per kind. Constants (`TargetBins`, `TargetStains`, `FullRadius`, `FadeRadius`, ...) are at the top of `StreetGrit.cs`.

What is placed, and why it reads as a street rather than confetti:

- Pavement decals: dark stains, trodden gum (in groups, denser at crossing kerbs), spills, wet patches, cigarette-butt clusters, dust drifts piled along wall bases, dropped flyers. They lie 6 to 10 mm above the ground and follow its height at every vertex.
- Litter (small 3D pieces with vertex colours): crushed cans, paper cups, flattened takeaway boxes, crumpled paper, plastic bags, bottles. Clusters sit along the gutter (more at crossings, found by sampling for pavement across the road), at wall bases and corners, around benches and shelters (the wide obstacle boxes) and around posts.
- Bins: 3 designs (round steel, box, wheelie), placed against walls or at the kerb of wide pavements, at least 20 m apart. Most have bags heaped on the lid and slumped at the side, litter around the foot, a stain under them and cigarette butts nearby.
- Nooks: where a wall face has another obstacle close in front, a few dumped mattresses or cardboard stacks with litter.
- Wall pieces: tags, bubble-letter pieces, larger block pieces, stickers, paper posters (1-3 side by side), torn poster layers and damp/soot stains and rain streaks on the lower band. They come in clusters on the longer walls, favouring wall ends and corners. Quads sit 2 cm (plus up to 6 mm of layering) off the face, 0.2 to 2.6 m above the ground. Pieces taller than 1.5 m need a wall at least 8 m long, because short boxes may be fences or kiosks.

## Where a piece may go

Ground pieces must lie on Sidewalk (about one in five pieces may also use Cobble or Gravel), never Asphalt. Every sample across the footprint (up to 4 x 4, including the corners) must be pavement at a similar height, and the footprint may not overlap any `DriveObstacle` box (separating-axis test, 3 cm margin). Wall pieces need Sidewalk at five points 0.5 m in front of the quad, a 0.6 m front point on pavement, and a clear box in front of them.

Building interiors can also read as Sidewalk, because walls are thin obstacle boxes. So every spot must be near a street: an Asphalt or Cobble sample within 6 m along a straight line, sampled every 0.5 m, that crosses no obstacle box. A room behind a wall fails, because the line to the street crosses the wall. Open courtyards reached through a gap in a wall may pass. A building with no wall box on its street side would also pass. This is a heuristic, not a building footprint test.

## Limits

- Items are visual only. There is no collision, no physics and no effect on the car, tram, walkers or the walking route. Litter and bins can be driven or walked through.
- Blended decals use the surface shader's contact path, which is unlit apart from fog. At dusk and night they cannot darken as the scene does; call `GritView.SetDecalLight` with a level below 1 so dark stains do not read lighter than the pavement. Cutout graffiti, posters, litter and bins are lit.
- Wall height and window positions are unknown. Graffiti may land on a shop window or door, and walls that are really low fences may carry a quad.
- Building the layer takes about 0.9 s for placement and 0.7 to 1 s to paint the atlases on this build machine (net8, Release), so create it while loading.

## Checks

```sh
export PATH=$HOME/.dotnet:$PATH
dotnet run -c Release --project unity/Checks/Grit
dotnet run -c Release --project unity/Checks/Grit/ViewCompile
```

`Grit` builds the placements twice from the real `Ground.bytes` and requires identical output. It checks Intensity (1 inside 110 m, monotonic fade, 0 beyond 240 m, nothing placed there), the budgets and minimums (over 300 ground pieces, at least 8 bins, at least 20 wall pieces), that sampled points of every ground piece and bin are on pavement and never Asphalt, that none overlaps an obstacle box, and that every wall piece is on a wall face at 2 cm, has pavement in front and spans 0.2 to 3 m above the ground. It also checks that every artwork cell has pixels, atlas cells do not clash, the geometry is deterministic with valid indices, normals and UVs, chunks stay inside their cell, and decals face up and lie 4 to 12 mm above the ground.

`ViewCompile` compiles `GritView.cs` against a small UnityEngine stub (`UnityStub.cs`, real Unity signatures, records state only), builds the view from the real ground, toggles it and disposes it. Neither check renders anything. Look at the layer in the Unity player before trusting its appearance.
