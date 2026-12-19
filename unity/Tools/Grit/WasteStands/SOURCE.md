# Waste stands (IPR Praha)

- Data: IPR Praha waste-stand layer, extracted for the game box by the street-furniture research packet (`waste_stands_in_box.csv`, 60 rows, columns lon, lat, stationname, pristup). Catalogue: https://opendata.geoportalpraha.cz/api/feed/dcat-ap/2.1.1.json, licence listed as CC BY.
- Credit: „Datový podklad © IPR Praha“.
- `pristup` = `volně` (open street, 25) or `obyvatelům domu` (residents only, 35). The stationname is the nearest address, not a measured house match.
- Converted with the project frame (`Smichov/data/projection.py`, origin 14.403841 E, 50.072006 N). `id` is the CSV line number. No positions were checked against photos.
- Play area here = within 150 m of the route line (`route_m`). `grit_open_layer` = open stand within 240 m of StreetGrit's centre (-30, -8), the fade radius in PR 378.
- Run: `cd unity/Tools/Grit/WasteStands && python3 -B -m unittest test_waste_stands.py`; refresh with `python3 -B waste_stands.py --write`.
- Wiring (after #378 merges): `StreetGrit.PlaceBins` would take `waste_stands.json` open stands as fixed bin spots before random placement. Not written yet; goes to the officer as a `.diff` (rule 1).
