# Sources and licences for OuterHeights

`outer-heights.csv` holds measurements and proposals only. It carries no model geometry and no map tiles.

- **Roof heights:** *Datový podklad © IPR Praha.* IPR Praha, [Budovy 3D](https://opendata.geoportalpraha.cz/maps/7e6316e95cfe4f36ae06bbfb687bf34b), sheets Prah 7-1, 7-2, 7-3, 8-1, 8-2 and 8-3 (shapefile items `BD3_Prah_<sheet>_shp`, files dated 2023-04-06), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) with the clause "IPR Prague data source". Changes made: roof faces clipped to the outlines below, heights taken above the model base slab. Same inputs, item ids and download URLs as [FarBand/README.md](../Architecture/FarBand/README.md#sources-and-licences); the file hashes are the ones in [FarBand/sha256.txt](../Architecture/FarBand/sha256.txt). Most model buildings are from August 2009 (1,094 of 1,171 measured outlines), the latest from 2020.
- **Outlines and tile heights:** `Architecture/distance-sites.json`, **© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via [Protomaps](https://protomaps.com/)**, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). `outer-heights.csv` is a derived database under the same licence.
- **Credit line for `unity/Notices/CREDITS.txt`** (the officer merges credits; this packet does not edit that file): "Outer building heights: Datový podklad © IPR Praha, Budovy 3D, CC BY 4.0. Outlines © OpenStreetMap contributors, ODbL."

Nothing is downloaded by the repository. `measure.py` reads sheets that the caller has already fetched.
