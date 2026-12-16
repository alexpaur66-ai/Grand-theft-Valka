"""Comparison helpers for the Plzeňská 232/4 checks, outside the bake.

Both addresses use upper_shell.py. Temporarily remove only 232/4 to
reconstruct the previous row with 23/2 already fitted.
"""
from contextlib import contextmanager
from unittest.mock import patch

from Plzenska import upper_shell


@contextmanager
def without_west():
    table = upper_shell.SHELL.copy()
    del table[upper_shell.WEST]
    with patch.object(upper_shell, 'SHELL', table):
        yield


def heights(building):
    """Street wall, rail and top-floor heights above the building's own ground (m)."""
    spec = building.shell
    return dict(street_wall=round(building.eaves-building.base, 3),
                rail=round(building.eaves+spec['rail']-building.base, 3),
                top=round(building.attic_top+.04-building.base, 3),
                absolute_coping=round(building.eaves+.047, 3))
