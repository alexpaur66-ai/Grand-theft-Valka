"""Street-facing treatment of the existing mapped return-link buildings."""
import math

import numpy as np

from DriveLinks.corridor import paving

VIEW_DEPTH = 15.0
WINDOW_SILL = .14       # Conservative lowest opening in a DistanceWalls apartment tile.
OFFICE_SILL = .11
SILL_CLEARANCE = .12
STONE_COURSES = 1.35    # Three atlas courses at a consistent metre scale.


def frontage_area():
    return paving()[0].buffer(VIEW_DEPTH)


def masonry(batch, a, b, foot, top, color, u0, u1):
    """Lay the existing stone tile in horizontal courses from the plinth cap."""
    for j in range(math.ceil((top - foot) / STONE_COURSES)):
        ceiling = top - j * STONE_COURSES
        start = max(foot, ceiling - STONE_COURSES)
        batch.wall(a, b, start, ceiling, 'stone', color, u0, u1)


def frontage(batch, a, b, profile, width, bays, toe, top, color, stone, u0, modern, small):
    """Keep level floors and open only the bays where the actual ground clears the sill."""
    stations, levels = profile
    columns = np.linspace(0, 1, bays + 1)
    grades = np.interp(columns, stations, levels)
    corners = np.asarray(a) + columns[:, None] * (np.asarray(b) - a)
    count = max(1, round((top - toe) / 3.12))
    height = (top - toe) / count
    bay_width = width / bays
    sill = OFFICE_SILL if modern else WINDOW_SILL

    for j, (p, q) in enumerate(zip(corners, corners[1:])):
        middle = levels[(columns[j] < stations) & (stations < columns[j+1])]
        grade_high = max(grades[j], grades[j+1], np.max(middle, initial=-np.inf))
        grade_low = min(grades[j], grades[j+1], np.min(middle, initial=np.inf))
        foot = min(toe - .30, grade_low - .48)
        u, v = u0 + j / 8, u0 + (j + 1) / 8

        # A lower window band reads as a daylight basement on the cut side.
        # Small outbuildings and narrow strips keep a solid plinth.
        basement_bottom, basement_top = toe - 1.57, toe - .20
        if not small and bay_width > 1.8 and basement_bottom > grade_high + SILL_CLEARANCE:
            masonry(batch, p, q, foot, basement_bottom, stone, u, v)
            batch.wall(p, q, basement_bottom, basement_top, 'flats', stone, u, v, row=0)
            masonry(batch, p, q, basement_top, toe, stone, u, v)
        else:
            masonry(batch, p, q, foot, toe, stone, u, v)

        for i in range(count):
            base, head = toe + i * height, toe + (i + 1) * height
            # Keep the source windows at a residential scale, even where
            # a deep cut makes a tall, single storey fully visible.
            panel_height = min(height, 1.92 if small else 2.84)
            inset = height - panel_height
            panel_foot = base + inset * (.60 if small else .40)
            panel_head = panel_foot + panel_height
            row = (i + 2) % 4
            surround = 'zinc' if modern else 'plaster'
            if panel_foot + sill * panel_height < grade_high + SILL_CLEARANCE:
                # Partly buried floors have the same alignment as their open neighbours.
                masonry(batch, p, q, base, head, stone, u, v)
            elif bay_width < 1.47 or (small and i == 0 and bay_width < 2.4):
                batch.wall(p, q, base, head, surround, color, u, v, row=row)
            else:
                batch.wall(p, q, base, panel_foot, surround, color, u, v, row=row)
                batch.wall(p, q, panel_foot, panel_head, 'office' if modern else 'flats',
                           color, u, v, row=row)
                batch.wall(p, q, panel_head, head, surround, color, u, v, row=row)
