# Source and licence

- Data: IPR Praha, "Archivní DTM Prahy - inženýrské sítě - povrchové znaky zobrazené symbolem", ArcGIS layer `DTMP_CUR_TMISZNAK_B`, via https://opendata.geoportalpraha.cz/api/feed/dcat-ap/2.1.1.json (the catalogue lists `dct:license` = CC BY for the layer; checked in packet 24, 2026-12-19, see `/research/street-furniture/README.md` in the project files).
- Codes used (`ctmtp_kod`): 606560 lamp on a mast ("silnoproud - svítidlo na stožáru"), 606010 pole/mast, 605250 "semafor". 606580 and 606031 are kept in the CSV for the record and not placed.
- Credit line to carry with builds: **„Datový podklad © IPR Praha“** (CC BY). The integration officer adds it to `unity/Notices/CREDITS.txt`; this packet does not edit that file.
- `ipr-lamps-signals.csv` is the subset of the packet 24 extract (the box lon 14.3978–14.4085, lat 50.0526–50.0737) for those five codes. `row` is the line number in the full extract `tmis_lamps_signals_hydrants_in_box.csv`, header = line 1.
- Date of the data: the catalogue shows the service modified 2026-11-20; the Prague audit says the content is the state of 30 Jun 2024. Not checked against photos.
- Lamp model heights, arms and colours in the game are design choices, not measured.
- `pending-384-lamps.json` copies the 12 design lamps from PR #384 (`HillFurniture/placements.json`, head 48dc8d5) so the dedupe can already avoid them.
