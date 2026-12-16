"""OSM hints for hillside building volumes, independent of surveyed street fronts."""
import csv
from dataclasses import dataclass
from functools import lru_cache

from survey import SURVEY, garages, targets

# Survey/NOTES.md, "Doubtful cadastral levels". The import reports one
# level for three or more flats. Keep the previous estimate pending a review.
DOUBTFUL = {
    '50215479', '50215587', '50215441', '50215442', '50215421', '50215467',
    '50215469', '50215472', '50215473', '50215486', '50215484', '50215487',
}
SHAPES = {'flat': 'flat', 'hipped': 'hip', 'gabled': 'gable',
          'mansard': 'mansard', 'pyramidal': 'pyramidal'}


@dataclass(frozen=True)
class Massing:
    levels: int | None = None
    roof_shape: str | None = None
    roof_levels: int | None = None


def parse(rows):
    """Keep absent tags distinct from an explicit unoccupied roof."""
    expected = set(targets())
    mapped = garages()
    result = {}
    for row in rows:
        key, way = row['target_id'], row['way_id']
        if (key not in expected or not way.isdecimal() or key != str((1 << 45) + int(way))
                or row['source_url'] != f'https://www.openstreetmap.org/way/{way}'):
            raise ValueError(f'Unknown, duplicate or mismatched building evidence {key}/{way}')
        expected.remove(key)
        # Keep the tile footprint for contact and routing. A retired way
        # cannot supply a present-day type, roof or level count.
        if row['status'] == 'deleted':
            continue
        if row['status'] != 'alive' or not row['building']:
            raise ValueError(f'Invalid building status {key}')
        if (row['building'] in ('garage', 'garages')) != (key in mapped):
            raise ValueError(f'Conflicting garage surveys {key}')
        if row['building'] not in ('house', 'residential', 'terrace'):
            continue
        levels = int(row['levels']) if row['levels'] else None
        attic = int(row['roof_levels']) if row['roof_levels'] else None
        shape = SHAPES.get(row['roof_shape'])
        if ((row['roof_shape'] and not shape) or (levels is not None and not 1 <= levels <= 30)
                or attic not in (None, 0, 1, 2) or (attic and shape in (None, 'flat'))):
            raise ValueError(f'Unsupported building evidence {key}')
        if levels == 1 and way in DOUBTFUL:
            levels = None
        if levels or shape or attic is not None:
            result[key] = Massing(levels, shape, attic)
    if expected:
        raise ValueError(f'Incomplete building evidence, missing {sorted(expected)}')
    return result


@lru_cache(maxsize=1)
def load():
    with (SURVEY / 'Evidence' / 'building-evidence.csv').open(encoding='utf-8', newline='') as f:
        return parse(csv.DictReader(f))
