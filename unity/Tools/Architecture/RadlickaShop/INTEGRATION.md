# Radlická display bake

`RadlickaCorner/corner.py` replaces the atlas tile only when the display bay matches the surveyed ends and the bay has no street entrance. `shop.py` supplies the geometry and the matching interior roof rectangle. If the facade changes enough to invalidate the match, the ordinary tile returns. The roof table in `Smichov/street.py` reads the same building, so its region follows the installed display. Runtime loads the two batches with `Smichov/Houses` and the roof with the existing `Overhangs.csv` data.

From the repository root, use the Smíchov generator's NumPy, Shapely and Pillow environment.

```sh
python3 -B unity/Tools/Smichov/buildings.py --mesh-only
python3 -B unity/Tools/Smichov/buildings.py --mesh-only --check
python3 -B unity/Tools/Architecture/RadlickaCorner/check_corner.py --json
python3 -B unity/Tools/Architecture/RadlickaShop/check_shop.py --json --pack unity/Assets/PragueDrive/Resources/Smichov/Houses.bytes
python3 -B unity/Tools/Architecture/RadlickaShop/evidence.py --check
python3 -B -m unittest discover -s unity/Tools/Architecture/RadlickaShop -v
python3 -B unity/Tools/Smichov/check_route_heights.py
```

The roof row is part of the street bake. To refresh just the roof table when the ground and contacts match, run the block below. The route height check compares the generated roof rows and obstacle list with the installed resources.

```sh
PYTHONPATH=unity/Tools/Smichov${PYTHONPATH:+:$PYTHONPATH} python3 -B - <<'PY'
import numpy as np
from street import RES, obstacles
from HillGarage.ground import Ground
ceilings = []
walls = obstacles(ceilings)
np.testing.assert_array_equal(walls, Ground(RES / 'Ground.bytes').obstacles.astype('<f4'))
np.savetxt(RES / 'Overhangs.csv', ceilings, delimiter=',', fmt='%.6f',
           header='x,z,halfWidth,halfLength,yaw,ceiling', comments='')
PY
```

`RadlickaCorner/Clearance` walks the pavement and drives both cars on wet asphalt around the nearby parked saloon. The display measurements use the installed PG01 pavement, the same corner dispatch as the bake and the actual packed meshes.
