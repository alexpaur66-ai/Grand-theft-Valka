# CityLamps dedupe report

Datový podklad © IPR Praha (CC BY). Positions are the archive DTM state, not checked against photos.

Existing lamps/signals read: 293 lamp-or-signal rows; pending PR #384: 12 lamps.

| Kind | Status | Count |
| --- | --- | ---: |
| lamp | duplicate-existing | 57 |
| lamp | duplicate-pending-384 | 3 |
| lamp | inside-building-outline | 3 |
| lamp | merged-second-head | 6 |
| lamp | new | 691 |
| signal | duplicate-existing | 46 |
| signal | new | 69 |

Poles (606010) with no lamp point within 2.0 m: 110 of 114. Their use is not stated in the data, so they are listed in placements.json under `poles_unknown_use` and not placed.
Festive plinth lights (606580): 56; wall brackets (606031): 108. Not placed (no mount or use stated).

## Dedupe sensitivity (new lamps if the radius were different)

- 5 m: 709
- 8 m: 691
- 12 m: 654
