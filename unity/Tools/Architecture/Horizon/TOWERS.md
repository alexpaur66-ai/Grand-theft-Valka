# East-bank skyline massing

Five public landmarks use 15 simple extrusion bands. The data are intended for a distant skyline viewed from Smíchov. They contain no runtime setup, ground, textures, addresses or private feature properties.

| Landmark | Centre X, Z (m) | Base–top Y (m) | Source and simplification |
| --- | ---: | ---: | --- |
| City Tower | 2315, −2406 | 73.3–182.3 | Footprint `35184555046514` at 104 m with a narrower cap `35184830398617` at 109 m. The outer footprint is used as the body massing. |
| City Empiria | 2533, −2420 | 72.3–178.3 | Body `35184400587798` at 104 m. The two 106 m rooftop parts `35184879304227` and `35184879304233` are retained. The public Café Empiria label lies inside the supplied footprint. |
| Pankrác V-shaped tower | 2299, −2536 | 73.8–178.8 | Both outward-stepping wings share footprint `35184827876417`. Seven contiguous 15 m source bands per wing become three bands each, retaining the actual top plans `35184827876437` and `35184827908171`. Identification as V Tower comes from the shared footprint and distinctive paired form. The building layer carries no name. |
| Panorama Hotel | 2461, −2535 | 74.3–153.3 | The named hotel point falls inside 79 m tower part `35184824154177`. The 8 m podium footprint `35184688808524` supplies the common site reference. |
| Grand Hotel Prague Towers | 2020, −1027 | 41.3–124.3 | Named site `35184380191151` and the four 70–83 m parts `35184829127593` to `35184829127596`. The northern 70/75 m pair is combined at 75 m. The 80/83 m pair retains separate outlines. The 8 m podium is left out of the silhouette. |

From the Na Konvářce viewpoint near X 32, Z −2095, the Pankrác cluster lies around 97–102° clockwise from +Z, about 2.25–2.53 km away. Grand Hotel Prague Towers lies near 62°, about 2.25 km away. A pan that shows the Pankrác cluster can miss the hotel.

## A view through the long lens

[Compare the glass at dusk, at night and in daylight](../../../../docs/unity/Pankrac-glass.jpg) in matched crops of the 135 mm camera. These are offline Vulkan views from the game. The old regular pattern made distant buildings appear perforated. The sky shader now shades the face on each side of the projected corner. A few fixed office bays light up as dusk falls. The panes, lights and reflections are illustrative.

From the [photo walk](../../../../docs/unity/Smichov-photo-walk.jpg) at Na Konvářce, City Empiria falls behind City Tower. The building on the right is the paired wings at Pankrác. Move towards Křížová to see City Empiria emerge on the left. In both places the 15 measured bands, coverage envelope, terrain and atlas remain unchanged. The two viewing sectors let the sky pass test the 12 southern bands or the three northern bands. `test_silhouette.py` verifies their separation at the limits of the playable area.

We compared 22 matched views at 1280 × 720 under four lighting presets. Changed pixels stayed within the projected skyline and the four Anděl control frames matched byte for byte. The Windows player still needs a native check for shimmer in motion.

Map and terrain sources are listed below. Adapted near terrain © ČÚZK, 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Data fields

Each part's `outline` is an unclosed counterclockwise ring of `[x, z]` pairs in the game's WGS 84 tangent frame. `bottom_y` and `top_y` are absolute Unity heights in metres. `width_m`, `depth_m`, and `yaw_deg` describe its minimum-area rectangle for callers that prefer boxes. Depth follows `yaw_deg`, clockwise from +Z. The higher-resolution outline contains the stepped plan. `sources` lists the original Protomaps IDs and unmodified tile heights for the selected outlines. `parts` lists the derived heights used for massing.

Base Y is the median of valid native SRTM posts 55–175 m outside the parent footprint, minus the project's 195.6539727 m Anděl datum. The 20th and 80th percentiles and post count are included for each site. This interval spans roughly 4–5 m at Pankrác and 18 m around Grand Hotel Prague Towers, where the surrounding terrain drops toward the valley. This filters individual rooftop returns. SRTM is a coarse radar surface from 2000, and the sampled ground around a site can differ from its modern entrance grade. Tile `height` and `min_height` describe top and bottom above ground. Some top heights may be inferred from floors. The export can support overall bearings, scale and stepped roof massing. Exact roof furniture, façade appearance and surveyed elevations require other evidence.

## Offline rebuild

Use the dependencies listed in [the surroundings source note](../../Smichov/data/SURROUNDINGS.md). Run the following command from the repository root with local copies of the pinned inputs.

```sh
python3 unity/Tools/Architecture/Horizon/towers.py /path/to/prague.pmtiles /path/to/N50E014.hgt --check
```

Remove `--check` to regenerate the JSON. Both local inputs are SHA-256 verified before extraction. No network access is used.

- Geometry © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via [Protomaps](https://protomaps.com/), ODbL 1.0. The pinned Prague archive uses the 7 October 2026 build and OSM replication timestamp `2026-10-07T04:00:00Z`. [Archive source and geometry licence](../../Smichov/data/SURROUNDINGS.md)
- Base terrain is NASA/NGA SRTM3, observed in February 2000 and distributed by USGS in the public domain. The local mirror is pinned by SHA-256. The exact product revision is uncertain. [HGT source, digest and datum notes](../../Smichov/data/ELEVATION.md)
