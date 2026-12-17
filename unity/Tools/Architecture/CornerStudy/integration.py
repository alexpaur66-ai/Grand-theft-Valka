"""Use the production house bake to compare generic and measured fronts."""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'Smichov'))
sys.path.insert(0, str(HERE))

import buildings as B  # noqa: E402
import palace  # noqa: E402


def house(key=palace.KEY, integrated=True):
    """(city, building) for one footprint, baked into fresh batches."""
    city = B.City()
    for index, (record, shape) in enumerate(city.parcels):
        if record['id'] == key:
            building = B.Building(record, shape, city.parts[index], city, defaultdict(B.Batch),
                                  palace_front=integrated)
            building.bake()
            return city, building
    raise KeyError(key)
