# Source and licence

- Data: IPR Praha, "Archivní DTM Prahy - inženýrské sítě - povrchové znaky zobrazené symbolem", layer `DTMP_CUR_TMISZNAK_B`; catalogue lists `dct:license` = CC BY (packet 24, 2026-12-19, see `/research/street-furniture/README.md` in the project files).
- Codes used (`ctmtp_kod`, `ctmtp_popis`): 606010 "silnoproud - stožár, sloup - povrch. znak" (pole/mast, 114); 606031 "silnoproud - nástěnná konzola - nadz. vedení" (wall bracket **on an overhead line**, 108); 606580 "silnoproud - svítidlo slav. osvět. na soklu" (plinth light for festive/decorative lighting, 56). 606560 lamps and 605250 signals are kept only to test for duplicates.
- Credit line: **„Datový podklad © IPR Praha“** (CC BY). The integration officer adds it to `unity/Notices/CREDITS.txt`; this packet does not edit that file.
- `ipr-poles-brackets.csv`: subset of the packet 24 extract; `row` = line number in `tmis_lamps_signals_hydrants_in_box.csv`, header = line 1.
- Data date: service modified 2026-11-20; content is the state of 30 Jun 2024 per the audit. Not checked against photos.
- `existing-fixtures.json`: copy from PR #412 (CityLamps) of lamps/signals the repo places today.
- Model sizes in `classify.py` are design choices, not measured.
