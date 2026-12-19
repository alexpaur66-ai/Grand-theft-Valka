# CityPoles classification (dry run)

Datový podklad © IPR Praha (CC BY). Positions: archive DTM, state 30 Jun 2024 per the audit; not checked against photos.

| Type | Class | Count | Placed |
| --- | --- | ---: | :-: |
| bracket | inside-building-outline | 3 | no |
| bracket | unknown | 45 | no |
| bracket | wire-anchor | 52 | yes |
| bracket | wire-anchor-or-lamp | 8 | no |
| plinth | facade-uplight | 20 | yes |
| plinth | unknown | 36 | no |
| pole | duplicate-of-lamp | 11 | no |
| pole | duplicate-of-signal | 5 | no |
| pole | tram-pole | 12 | yes |
| pole | unknown | 86 | no |

Estimated triangles added if all placed pieces are baked: 1200 (design-choice model sizes {'wire-anchor': 12, 'tram-pole': 28, 'facade-uplight': 12}). Fixtures cap is 200,000; PR #412 projects about 153,000.

## Rules

- POLE_LAMP_M = 3.0
- POLE_SIGNAL_M = 3.0
- TRAM_POLE_M = 6.0
- WALL_M = 1.0
- LAMP_STREET_M = 40.0
- PLINTH_WALL_M = 6.0
