"""Reference wiring of palace.py into the house generator, for checks and previews only.

This is the three-line contract from palace.py applied by subclassing, so the
tests can bake the whole building the way the integrated generator would,
without editing `Smichov/buildings.py`.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'Smichov'))
sys.path.insert(0, str(HERE))

import buildings as B  # noqa: E402
import palace  # noqa: E402


class Integrated(B.Building):
    def __init__(self, record, shape, parts, city, batches):
        super().__init__(record, shape, parts, city, batches)
        self.palace = palace.fit(self, record['id'])           # hook 1

    def descriptors(self):
        found = super().descriptors()
        if not getattr(self, 'palace', None):
            return found
        return [d for d in found if not palace.owns(self.palace, d[0])]   # hook 2

    def bake(self, **kwargs):
        super().bake(**kwargs)
        if self.palace:
            palace.build(self, B)                              # hook 3


def house(key=palace.KEY, integrated=True):
    """(city, building) for one footprint, baked into fresh batches."""
    city = B.City()
    for index, (record, shape) in enumerate(city.parcels):
        if record['id'] == key:
            kind = Integrated if integrated else B.Building
            building = kind(record, shape, city.parts[index], city, defaultdict(B.Batch))
            building.bake()
            return city, building
    raise KeyError(key)
