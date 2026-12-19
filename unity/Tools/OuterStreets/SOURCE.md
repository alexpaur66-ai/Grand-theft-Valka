# Sources for outer-streets.json and Outer.bytes

## Streets, paths, squares, woods, OSM trees, water and building outlines

**© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via [Protomaps](https://protomaps.com/)**. The same pinned Prague extract as [SURROUNDINGS.md](../Smichov/data/SURROUNDINGS.md) and FarBand (Protomaps daily build of 7 October 2026, OSM replication timestamp 2026-10-07T04:00:00Z, SHA-256 in [sha256.txt](sha256.txt)), zoom-15 tiles columns 17693–17696 and rows 11101–11106, layers `roads`, `landuse`, `pois`, `buildings` and `water`. `outer-streets.json` is a derived database under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).

## City tree register

**Datový podklad © IPR Praha.** "Sdílená data o zeleni - vegetační prvky - body" ([catalogue entry](https://opendata.geoportalpraha.cz/datasets/802a43db41474d4db5789ef5a47f2985_0), layer `OPK_CUR_OPK_SMZ_VP_B`), points with `kod_vp` 71 (Strom). Licence: the IPR open-data catalogue feed (`https://opendata.geoportalpraha.cz/api/feed/dcat-ap/2.1.1.json`, read 2026-12-19) gives `dct:license` "CC BY" for this dataset; the version number is not stated in the feed. Downloaded 2026-12-19 with `fetch_trees.py` (11,968 points in the box, SHA-256 in sha256.txt). Changes made: positions converted to game metres, trees outside the zone or on buildings and roads left out, sizes added as design estimates. The register lists trees that the city's greenery managers keep; trees in private gardens are mostly not in it.

## Credit line for CREDITS.txt (for the integration officer; not edited here)

> Outer streets and trees: © OpenStreetMap contributors via Protomaps (ODbL 1.0); city tree positions: Datový podklad © IPR Praha, "Sdílená data o zeleni - vegetační prvky - body" (CC BY).

## Art

Textures are the game's own `Smichov/Asphalt`, `Mosaic`, `Footway`, `LeafBark` and `LeafCanopy`. Widths, pavements, tree sizes, the wood scatter and colours are design estimates, listed in README.md.
