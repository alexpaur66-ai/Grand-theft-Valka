"""Offline probe for public Prague terrain sources along the free-drive route.

Python 3 standard library only. Reads local files the user has already
downloaded; never touches the network. Prints to stdout and writes nothing.

    python3 -I terrain_sources.py extent ROUTE.csv [--margin M]
    python3 -I terrain_sources.py inspect SOURCE... --route ROUTE.csv
    python3 -I terrain_sources.py profile SOURCE... --route ROUTE.csv

SOURCE is a LAS file, a LAZ file (header only: points are compressed), an
ASCII XYZ file, or a ZIP holding any of those. Coordinates must be S-JTSK.
See README.md for the sources, the reuse terms and the open questions.
"""
import argparse
import bisect
import csv
import io
import json
import math
import os
import re
import struct
import sys
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'Smichov', 'data'))
from projection import xz, ORIGIN_LON, ORIGIN_LAT  # noqa: E402,F401  (repo game frame, Anděl origin)

# --------------------------------------------------------------------------
# Sources. "checked" says who saw the text and when; keep wording verbatim.

SOURCES = [
    {
        'id': 'cuzk-dmr5g',
        'title': 'Digitální model reliéfu České republiky 5. generace (DMR 5G), S-JTSK',
        'publisher': 'Český úřad zeměměřický a katastrální (ČÚZK)',
        'feed': 'https://atom.cuzk.gov.cz/DMR5G-SJTSK/DMR5G-SJTSK.xml',
        'sheets': {
            'PRAH72': 'https://openzu.cuzk.gov.cz/opendata/DMR5G/epsg-5514/PRAH72.zip',
            'PRAH73': 'https://openzu.cuzk.gov.cz/opendata/DMR5G/epsg-5514/PRAH73.zip',
        },
        'kind': 'terrain',
        'rights_verbatim': 'žádné podmínky neplatí',
        'rights_english': 'no conditions apply',
        'checked': 'research thread, Atom feed fetched 2026-12-16 (not re-fetched by this tool)',
        'crs': 'EPSG:5514 (S-JTSK / Krovak East North) per feed path; not embedded in the LAZ',
        'vertical': 'Bpv (Baltic 1957 height, EPSG:8357) per national metadata',
    },
    {
        'id': 'ipr-dtm',
        'title': 'Digitální model terénu - rastr (IPR Praha)',
        'publisher': 'Institut plánování a rozvoje hl. m. Prahy (IPR Praha)',
        'feed': 'https://opendata.geoportalpraha.cz/api/feed/dcat-ap/2.1.1.json',
        'download': 'https://www.arcgis.com/sharing/rest/content/items/97d2c9c11aa9478cb21b469b8a4f820e/data',
        'kind': 'terrain',
        'rights_verbatim': 'CC BY',
        'rights_english': 'Creative Commons Attribution; the feed gives no version or URL',
        'credit': 'data base © IPR Praha',
        'checked': 'research thread, DCAT feed fetched 2026-12-16 (not re-fetched by this tool)',
        'note': 'single ZIP of about 2.05 GB: too large for this probe; pixel size not stated',
    },
    {
        'id': 'ipr-dsm',
        'title': 'Digitální model povrchu - 1m (IPR Praha)',
        'publisher': 'Institut plánování a rozvoje hl. m. Prahy (IPR Praha)',
        'feed': 'https://opendata.geoportalpraha.cz/api/feed/dcat-ap/2.1.1.json',
        'download': 'https://www.arcgis.com/sharing/rest/content/items/a6120ef1652e4df2b1202c1a8ad4e0c7/data',
        'kind': 'surface',
        'rights_verbatim': 'CC BY',
        'rights_english': 'Creative Commons Attribution; the feed gives no version or URL',
        'credit': 'data base © IPR Praha',
        'checked': 'research thread, DCAT feed fetched 2026-12-16 (not re-fetched by this tool)',
        'note': 'surface model (roofs, trees); about 1.8 GB; never use as road height',
    },
]

# --------------------------------------------------------------------------
# WGS 84 <-> S-JTSK (EPSG:5514). Krovak per IOGP Guidance Note 7-2 (EPSG
# methods 9819/1041) on Bessel 1841, with the 7-parameter Helmert
# "S-JTSK to WGS 84 (1)" (position vector, about 1 m). Checked against
# PROJ 9.8.1 in the tests.

WGS84 = (6378137.0, 1 / 298.257223563)
BESSEL = (6377397.155, 1 / 299.1528128)
# S-JTSK -> WGS 84: tx, ty, tz (m), rx, ry, rz (arc-seconds), scale (ppm)
HELMERT = (570.8, 85.7, 462.8, 4.998, 1.587, 5.261, 3.56)

PHI_C = math.radians(49.5)
LAM_O = math.radians(24 + 50 / 60)          # 42°30' east of Ferro
ALPHA_C = math.radians(30 + 17 / 60 + 17.30311 / 3600)
PHI_P = math.radians(78.5)
K_P = 0.9999


def _ecef(lon, lat, h, ell):
    a, f = ell
    e2 = f * (2 - f)
    lam, phi = math.radians(lon), math.radians(lat)
    n = a / math.sqrt(1 - e2 * math.sin(phi) ** 2)
    return ((n + h) * math.cos(phi) * math.cos(lam),
            (n + h) * math.cos(phi) * math.sin(lam),
            (n * (1 - e2) + h) * math.sin(phi))


def _geodetic(x, y, z, ell):
    a, f = ell
    e2 = f * (2 - f)
    lon = math.atan2(y, x)
    p = math.hypot(x, y)
    lat = math.atan2(z, p * (1 - e2))
    for _ in range(10):
        n = a / math.sqrt(1 - e2 * math.sin(lat) ** 2)
        h = p / math.cos(lat) - n
        lat = math.atan2(z, p * (1 - e2 * n / (n + h)))
    n = a / math.sqrt(1 - e2 * math.sin(lat) ** 2)
    return math.degrees(lon), math.degrees(lat), p / math.cos(lat) - n


def _helmert_forward(x, y, z):
    """S-JTSK geocentric -> WGS 84 geocentric (position vector convention)."""
    tx, ty, tz, rx, ry, rz, s = HELMERT
    k = math.radians(1 / 3600)
    rx, ry, rz, m = rx * k, ry * k, rz * k, 1 + s * 1e-6
    return (tx + m * (x - rz * y + ry * z),
            ty + m * (rz * x + y - rx * z),
            tz + m * (-ry * x + rx * y + z))


def _helmert(x, y, z, sign):
    if sign > 0:
        return _helmert_forward(x, y, z)
    # Exact inverse by fixed-point iteration (the linearised rotation is not orthogonal).
    gx, gy, gz = x - HELMERT[0], y - HELMERT[1], z - HELMERT[2]
    for _ in range(4):
        fx, fy, fz = _helmert_forward(gx, gy, gz)
        gx, gy, gz = gx + x - fx, gy + y - fy, gz + z - fz
    return gx, gy, gz


def _krovak_constants():
    a, f = BESSEL
    e2 = f * (2 - f)
    e = math.sqrt(e2)
    s = math.sin(PHI_C)
    big_a = a * math.sqrt(1 - e2) / (1 - e2 * s * s)
    b = math.sqrt(1 + e2 * math.cos(PHI_C) ** 4 / (1 - e2))
    g0 = math.asin(s / b)
    t0 = (math.tan(math.pi / 4 + g0 / 2) * ((1 + e * s) / (1 - e * s)) ** (e * b / 2)
          / math.tan(math.pi / 4 + PHI_C / 2) ** b)
    n = math.sin(PHI_P)
    r0 = K_P * big_a / math.tan(PHI_P)
    return e, b, t0, n, r0


_E, _B, _T0, _N, _R0 = _krovak_constants()


def wgs84_to_sjtsk(lon, lat, h=0.0):
    """WGS 84 degrees -> EPSG:5514 (east, north) in metres; both negative in Czechia."""
    blon, blat, _ = _geodetic(*_helmert(*_ecef(lon, lat, h, WGS84), -1), BESSEL)
    phi, lam = math.radians(blat), math.radians(blon)
    es = _E * math.sin(phi)
    u = 2 * (math.atan(_T0 * math.tan(phi / 2 + math.pi / 4) ** _B
                       / ((1 + es) / (1 - es)) ** (_E * _B / 2)) - math.pi / 4)
    v = _B * (LAM_O - lam)
    t = math.asin(math.cos(ALPHA_C) * math.sin(u) + math.sin(ALPHA_C) * math.cos(u) * math.cos(v))
    d = math.asin(math.cos(u) * math.sin(v) / math.cos(t))
    theta = _N * d
    r = _R0 * math.tan(math.pi / 4 + PHI_P / 2) ** _N / math.tan(t / 2 + math.pi / 4) ** _N
    southing, westing = r * math.cos(theta), r * math.sin(theta)
    return -westing, -southing


def sjtsk_to_wgs84(east, north, h=0.0):
    """EPSG:5514 (east, north) metres -> WGS 84 (lon, lat) degrees."""
    xp, yp = -north, -east
    r = math.hypot(xp, yp)
    theta = math.atan2(yp, xp)
    d = theta / _N
    t = 2 * (math.atan((_R0 / r) ** (1 / _N) * math.tan(math.pi / 4 + PHI_P / 2)) - math.pi / 4)
    u = math.asin(math.cos(ALPHA_C) * math.sin(t) - math.sin(ALPHA_C) * math.cos(t) * math.cos(d))
    v = math.asin(math.cos(t) * math.sin(d) / math.cos(u))
    lam = LAM_O - v / _B
    phi = u
    for _ in range(20):
        es = _E * math.sin(phi)
        phi = 2 * (math.atan(_T0 ** (-1 / _B) * math.tan(u / 2 + math.pi / 4) ** (1 / _B)
                             * ((1 + es) / (1 - es)) ** (_E / 2)) - math.pi / 4)
    lon, lat, _ = _geodetic(*_helmert(*_ecef(math.degrees(lam), math.degrees(phi), h, BESSEL), 1), WGS84)
    return lon, lat


def sjtsk_to_game(east, north):
    """EPSG:5514 -> repo game frame (x east, z north) in metres from Anděl."""
    return xz(*sjtsk_to_wgs84(east, north))


def classify_axes(xmin, ymin, xmax, ymax):
    """Name the S-JTSK axis convention from coordinate magnitudes alone."""
    def within(lo, hi, a, b):
        return lo <= a and b <= hi
    # Czech Republic spans roughly east -905000..-430000, north -1230000..-935000.
    if within(-910000, -420000, xmin, xmax) and within(-1240000, -930000, ymin, ymax):
        return {'convention': 'EPSG:5514', 'x': 'east (m, negative)', 'y': 'north (m, negative)',
                'to_5514': 'identity'}
    if within(420000, 910000, xmin, xmax) and within(930000, 1240000, ymin, ymax):
        return {'convention': 'EPSG:5513/2065 style, columns as given', 'x': 'westing Y (m)',
                'y': 'southing X (m)', 'to_5514': 'east = -x, north = -y'}
    if within(930000, 1240000, xmin, xmax) and within(420000, 910000, ymin, ymax):
        return {'convention': 'EPSG:5513/2065 style, southing first', 'x': 'southing X (m)',
                'y': 'westing Y (m)', 'to_5514': 'east = -y, north = -x'}
    return {'convention': 'unknown', 'x': '?', 'y': '?', 'to_5514': None}


def to_5514(axes, x, y):
    rule = axes['to_5514']
    if rule == 'identity':
        return x, y
    if rule == 'east = -x, north = -y':
        return -x, -y
    if rule == 'east = -y, north = -x':
        return -y, -x
    raise ValueError('unknown coordinate axes; give S-JTSK data')


# --------------------------------------------------------------------------
# Route


def read_route(path):
    """Ordered route rows: s (m), game x/y/z (m), lon, lat (degrees)."""
    with open(path, newline='', encoding='utf-8') as f:
        rows = [{'s': float(r['s_m']), 'x': float(r['x']), 'y': float(r['y']), 'z': float(r['z']),
                 'lon': float(r['longitude']), 'lat': float(r['latitude'])}
                for r in csv.DictReader(f)]
    if len(rows) < 2:
        raise ValueError('route needs at least two rows')
    if any(b['s'] < a['s'] for a, b in zip(rows, rows[1:])):
        raise ValueError('route s_m must not decrease')
    return rows


def densify(route, step):
    """Samples at most `step` metres apart, interpolated linearly between nodes."""
    if step <= 0:
        raise ValueError('step must be positive')
    out = []
    for a, b in zip(route, route[1:]):
        n = max(1, math.ceil((b['s'] - a['s']) / step))
        for i in range(n):
            t = i / n
            out.append({k: a[k] + (b[k] - a[k]) * t for k in ('s', 'x', 'y', 'z', 'lon', 'lat')})
    out.append(dict(route[-1]))
    for p in out:
        p['east'], p['north'] = wgs84_to_sjtsk(p['lon'], p['lat'])
    return out


def route_extent(route, margin=0.0, step=10.0):
    samples = densify(route, step)
    def box(kx, ky, m):
        return [min(p[kx] for p in samples) - m, min(p[ky] for p in samples) - m,
                max(p[kx] for p in samples) + m, max(p[ky] for p in samples) + m]
    return {
        'length_m': route[-1]['s'] - route[0]['s'],
        'margin_m': margin,
        'wgs84_lonlat': box('lon', 'lat', 0.0),
        'epsg5514_east_north': [round(v, 2) for v in box('east', 'north', margin)],
        'game_x_z': [round(v, 2) for v in box('x', 'z', margin)],
        'note': 'WGS 84 box has no margin; S-JTSK and game boxes include it',
    }


# --------------------------------------------------------------------------
# LAS / LAZ

LAS_CLASSES = {0: 'never classified', 1: 'unclassified', 2: 'ground', 3: 'low vegetation',
               4: 'medium vegetation', 5: 'high vegetation', 6: 'building', 7: 'low point (noise)',
               8: 'model key-point (LAS 1.0-1.3 meaning; reserved in 1.4)', 9: 'water', 10: 'rail',
               11: 'road surface', 12: 'overlap (LAS 1.0-1.3)',
               17: 'bridge deck', 18: 'high noise'}
# 8 counts as terrain because DMR 5G ships bare-earth key points as class 8 (seen in
# PRAH72/PRAH73, LAS 1.4). That is a product convention, not an ASPRS 1.4 class.
TERRAIN_CLASSES = {2, 8, 9, 11}
SURFACE_CLASSES = {3, 4, 5, 6, 10, 17}
GEOKEYS = {1024: 'GTModelType', 3072: 'ProjectedCSType', 3076: 'ProjLinearUnits',
           4096: 'VerticalCSType', 4099: 'VerticalUnits'}
KNOWN_CRS = {5514: 'S-JTSK / Krovak East North', 5513: 'S-JTSK / Krovak', 2065: 'S-JTSK (Ferro) / Krovak',
             5705: 'Baltic 1977 height', 5621: 'EVRF2007 height', 8357: 'Baltic 1957 height (Bpv)'}
LINEAR_UNITS = {9001: 'metre', 9002: 'foot', 9003: 'US survey foot'}
VERTICAL_WKT = re.compile(r'\b(?:VERT_CS|VERTCRS|VERTICALCRS)\s*\[\s*"([^"]+)"', re.IGNORECASE)
WKT_UNIT = re.compile(r'\b(?:LENGTHUNIT|UNIT)\s*\[\s*"([^"]+)"\s*,\s*([-+\d.eE]+)', re.IGNORECASE)
POINT_SIZE = {0: 20, 1: 28, 2: 26, 3: 34, 4: 57, 5: 63, 6: 30, 7: 36, 8: 38, 9: 59, 10: 67}
MAX_MEMBER = 1 << 30


def read_las_header(data):
    """Parse a LAS 1.0-1.4 public header and VLRs from bytes (whole file or prefix)."""
    if len(data) < 227 or data[:4] != b'LASF':
        raise ValueError('not a LAS/LAZ file')
    major, minor = data[24], data[25]
    header_size, = struct.unpack_from('<H', data, 94)
    offset_points, nvlr = struct.unpack_from('<II', data, 96)
    raw_format, record_len = data[104], struct.unpack_from('<H', data, 105)[0]
    legacy_count, = struct.unpack_from('<I', data, 107)
    sx, sy, sz, ox, oy, oz = struct.unpack_from('<6d', data, 131)
    xmax, xmin, ymax, ymin, zmax, zmin = struct.unpack_from('<6d', data, 179)
    count = legacy_count
    if (major, minor) >= (1, 4) and len(data) >= 255:
        count = struct.unpack_from('<Q', data, 247)[0] or legacy_count
    vlrs, pos = [], header_size
    for _ in range(nvlr):
        if pos + 54 > len(data):
            break
        user = data[pos + 2:pos + 18].split(b'\0', 1)[0].decode('ascii', 'replace')
        rec, length = struct.unpack_from('<HH', data, pos + 18)
        vlrs.append({'user_id': user, 'record_id': rec, 'payload': bytes(data[pos + 54:pos + 54 + length])})
        pos += 54 + length
    compressed = bool(raw_format & 0x80) or any(v['user_id'] == 'laszip encoded' for v in vlrs)
    return {'version': f'{major}.{minor}', 'point_format': raw_format & 0x3F, 'compressed': compressed,
            'record_length': record_len, 'offset_to_points': offset_points, 'point_count': count,
            'scale': [sx, sy, sz], 'offset': [ox, oy, oz],
            'min': [xmin, ymin, zmin], 'max': [xmax, ymax, zmax], 'vlrs': vlrs}


def crs_from_vlrs(vlrs):
    """GeoTIFF keys and OGC WKT from LASF_Projection VLRs; empty when absent."""
    out = {}
    for v in vlrs:
        if v['user_id'] != 'LASF_Projection':
            continue
        if v['record_id'] == 34735 and len(v['payload']) >= 8:
            n = struct.unpack_from('<4H', v['payload'], 0)[3]
            for i in range(n):
                if 8 + 8 * i + 8 > len(v['payload']):
                    break
                key, loc, _cnt, val = struct.unpack_from('<4H', v['payload'], 8 + 8 * i)
                if key in GEOKEYS and loc == 0:
                    out[GEOKEYS[key]] = val
        elif v['record_id'] == 2112:
            out['WKT'] = v['payload'].rstrip(b'\0').decode('utf-8', 'replace')
    return out


def iter_las_points(data, header):
    """Yield (x, y, z, class) from an uncompressed LAS byte string."""
    if header['compressed']:
        raise ValueError('LAZ points are compressed; decompress with an external tool first')
    fmt, size = header['point_format'], header['record_length']
    if fmt not in POINT_SIZE or size < POINT_SIZE[fmt]:
        raise ValueError(f'unsupported point format {fmt} / record length {size}')
    (sx, sy, sz), (ox, oy, oz) = header['scale'], header['offset']
    cls_at = 16 if fmt >= 6 else 15
    pos = header['offset_to_points']
    end = pos + size * header['point_count']
    if end > len(data):
        raise ValueError('LAS point data truncated')
    for p in range(pos, end, size):
        ix, iy, iz = struct.unpack_from('<3i', data, p)
        c = data[p + cls_at] if fmt >= 6 else data[p + cls_at] & 0x1F
        yield ix * sx + ox, iy * sy + oy, iz * sz + oz, c


def iter_xyz(text):
    """Yield (x, y, z, class or None) from whitespace, comma or semicolon separated text."""
    for line in text.splitlines():
        line = line.strip()
        if not line or line[0] in '#/':
            continue
        parts = line.replace(';', ' ').replace(',', ' ').split()
        try:
            vals = [float(v) for v in parts[:4]]
        except ValueError:
            continue                    # header row
        if len(vals) >= 3:
            yield vals[0], vals[1], vals[2], int(vals[3]) if len(vals) > 3 else None


def _members(path):
    """(name, bytes) for each supported file at path, looking inside ZIPs."""
    ext = os.path.splitext(path)[1].lower()
    if ext != '.zip':
        with open(path, 'rb') as f:
            yield os.path.basename(path), f.read()
        return
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            if os.path.splitext(info.filename)[1].lower() not in ('.las', '.laz', '.xyz', '.txt'):
                continue
            if info.file_size > MAX_MEMBER:
                raise ValueError(f'{info.filename}: {info.file_size} bytes is over the probe limit')
            with z.open(info) as f:
                data = f.read(MAX_MEMBER + 1)
            if len(data) > MAX_MEMBER:
                raise ValueError(f'{info.filename}: larger than declared')
            yield f'{os.path.basename(path)}:{info.filename}', data


def load_source(path):
    """Describe each file in a source and return its points in EPSG:5514 when readable."""
    found = []
    for name, data in _members(path):
        item = {'name': name}
        if data[:4] == b'LASF':
            h = read_las_header(data)
            crs = crs_from_vlrs(h['vlrs'])
            item.update(format=('LAZ' if h['compressed'] else 'LAS') + ' ' + h['version'],
                        point_format=h['point_format'], point_count=h['point_count'],
                        scale=h['scale'], bbox=[h['min'][0], h['min'][1], h['max'][0], h['max'][1]],
                        z_range=[h['min'][2], h['max'][2]], embedded_crs=crs,
                        vlr_ids=[f"{v['user_id']}/{v['record_id']}" for v in h['vlrs']])
            pts = None if h['compressed'] else list(iter_las_points(data, h))
        else:
            pts = list(iter_xyz(data.decode('utf-8', 'replace')))
            if not pts:
                item.update(format='unrecognised', error='no LAS header and no numeric x y z rows')
                found.append((item, None))
                continue
            xs, ys, zs = [p[0] for p in pts], [p[1] for p in pts], [p[2] for p in pts]
            item.update(format='XYZ text', point_count=len(pts), embedded_crs={},
                        bbox=[min(xs), min(ys), max(xs), max(ys)], z_range=[min(zs), max(zs)])
        axes = classify_axes(*item['bbox'])
        item['axes'] = axes
        if axes['to_5514']:
            corners = [to_5514(axes, item['bbox'][0], item['bbox'][1]),
                       to_5514(axes, item['bbox'][2], item['bbox'][3])]
            item['bbox_5514'] = [min(c[0] for c in corners), min(c[1] for c in corners),
                                 max(c[0] for c in corners), max(c[1] for c in corners)]
            if pts is not None:
                pts = [(*to_5514(axes, x, y), z, c) for x, y, z, c in pts]
        else:
            pts = None
        if pts is not None:
            item['classes'] = class_histogram(pts)
            item['spacing_m'] = mean_spacing(item.get('bbox_5514'), len(pts))
        item['kind'] = terrain_or_surface(path + ':' + name, item.get('classes'))
        item['vertical'] = vertical_datum(item['embedded_crs'], item['z_range'], item['format'])
        found.append((item, pts))
    return found


def class_histogram(points):
    hist = {}
    for p in points:
        key = 'none' if p[3] is None else str(p[3])
        hist[key] = hist.get(key, 0) + 1
    return dict(sorted(hist.items()))


def mean_spacing(bbox, n):
    if not bbox or n < 2:
        return None
    return round(math.sqrt((bbox[2] - bbox[0]) * (bbox[3] - bbox[1]) / n), 2)


def terrain_or_surface(name, classes):
    """Return 'terrain', 'surface', 'mixed' or 'unknown' with the evidence used."""
    if classes:
        keys = {int(k) for k in classes if k != 'none'}
        if keys and keys <= TERRAIN_CLASSES:
            return {'verdict': 'terrain', 'evidence': 'all points in ground/key-point/water/road classes ' +
                    ', '.join(f'{k} {LAS_CLASSES[k]}' for k in sorted(keys))}
        if keys & TERRAIN_CLASSES:
            return {'verdict': 'mixed', 'evidence': 'terrain and other classes; keep only ' +
                    ', '.join(str(k) for k in sorted(keys & TERRAIN_CLASSES)) + ' for terrain'}
        if keys & SURFACE_CLASSES:
            return {'verdict': 'surface', 'evidence': 'only above-ground classes'}
    upper = name.upper()
    for tag, verdict in (('DMR', 'terrain'), ('DTM', 'terrain'), ('DMT', 'terrain'),
                         ('DMP', 'surface'), ('DSM', 'surface')):
        if tag in upper:
            return {'verdict': verdict, 'evidence': f'file name contains {tag} (assumption; '
                    'classes unreadable or unclassified)'}
    return {'verdict': 'unknown', 'evidence': 'no usable classes and no product name'}


def vertical_datum(crs, z_range, fmt):
    """Units and datum: embedded keys first, then a plausibility check on Prague heights."""
    out = {}
    wkt = crs.get('WKT', '')
    vertical = VERTICAL_WKT.search(wkt)
    if 'VerticalCSType' in crs:
        code = crs['VerticalCSType']
        out['datum'] = f"EPSG:{code} {KNOWN_CRS.get(code, '')}".strip()
        out['source'] = 'embedded GeoTIFF key'
    elif vertical:
        out['datum'] = vertical.group(1)
        out['source'] = 'embedded WKT'
    else:
        out['datum'] = 'not embedded; assume Bpv (EPSG:8357) only if the product metadata says so'
        out['source'] = 'assumption'
    code = crs.get('VerticalUnits')
    if code is not None:
        out['units'] = f"EPSG:{code} {LINEAR_UNITS.get(code, '')}".strip()
        out['units_source'] = 'embedded GeoTIFF key'
        out['metres'] = code == 9001
        return out
    unit = WKT_UNIT.search(wkt, vertical.end()) if vertical else None
    if unit:
        name, scale_to_metre = unit.groups()
        out['units'] = name
        out['units_source'] = 'embedded WKT'
        out['metres'] = float(scale_to_metre) == 1.0
        return out

    lo, hi = z_range
    out['units_source'] = 'assumption'
    out['metres'] = 150 <= lo <= hi <= 450
    # Smíchov to Pod Děvínem: river near 190 m, hill top near 310 m above sea level.
    if out['metres']:
        out['units'] = 'metres above sea level (range fits Prague)'
    elif -50 <= lo and hi <= 200 and hi - lo < 200:
        out['units'] = 'possibly relative heights in metres; not absolute'
    elif 15000 <= lo and hi <= 45000:
        out['units'] = 'looks like centimetres; check the scale factor'
    else:
        out['units'] = 'implausible for Prague; check units and datum'
    return out


# --------------------------------------------------------------------------
# Spatial index, coverage and profile


class Grid:
    """Bucket points by square cell for radius queries."""

    def __init__(self, points, cell):
        self.cell = cell
        self.cells = {}
        for p in points:
            self.cells.setdefault((math.floor(p[0] / cell), math.floor(p[1] / cell)), []).append(p)

    def near(self, x, y, radius):
        c = self.cell
        r = math.ceil(radius / c)
        cx, cy = math.floor(x / c), math.floor(y / c)
        out = []
        for i in range(cx - r, cx + r + 1):
            for j in range(cy - r, cy + r + 1):
                for p in self.cells.get((i, j), ()):
                    d = math.hypot(p[0] - x, p[1] - y)
                    if d <= radius:
                        out.append((d, p))
        return out


def terrain_points(points):
    """Drop above-ground classes; keep unclassified only when nothing better exists."""
    good = [p for p in points if p[3] in TERRAIN_CLASSES]
    if good:
        return good
    return [p for p in points if p[3] in (None, 0, 1)]


def source_terrain_points(sources):
    """Prefer identified terrain sources, with unidentified heights as a fallback."""
    identified, unidentified = [], []
    for source, raw_points in sources:
        if not raw_points or source['kind']['verdict'] == 'surface':
            continue
        selected = terrain_points(raw_points)
        if selected:
            candidates = unidentified if source['kind']['verdict'] == 'unknown' else identified
            candidates.append((source, selected))
    pooled = []
    for source, points in identified or unidentified:
        if not source['vertical']['metres']:
            raise ValueError(f"{source['name']}: profile needs metre heights ({source['vertical']['units']})")
        pooled.extend(points)
    return pooled


def coverage(samples, sources, radius):
    """Per sample: inside a header-only source's box, or near a point of a readable source."""
    boxes = [it['bbox_5514'] for it, ps in sources if ps is None and 'bbox_5514' in it]
    pts = [p for _, ps in sources if ps for p in ps]
    grid = Grid(pts, max(radius, 1.0)) if pts else None
    flags = []
    for s in samples:
        inside = any(b[0] <= s['east'] <= b[2] and b[1] <= s['north'] <= b[3] for b in boxes)
        if not inside and grid is not None:
            inside = bool(grid.near(s['east'], s['north'], radius))
        flags.append(inside)
    gaps, start = [], None
    for s, ok in zip(samples, flags):
        if not ok and start is None:
            start = s['s']
        if ok and start is not None:
            gaps.append([round(start, 1), round(s['s'], 1)])
            start = None
    if start is not None:
        gaps.append([round(start, 1), round(samples[-1]['s'], 1)])
    return {'samples': len(samples), 'covered': sum(flags),
            'fraction': round(sum(flags) / len(samples), 4), 'gaps_s_m': gaps,
            'test': ('point within radius, or header bounding box for header-only files'
                     if grid and boxes else 'point within radius' if grid
                     else 'inside header bounding box only'),
            'radius_m': radius if grid else None}


def idw(grid, x, y, radius):
    near = grid.near(x, y, radius)
    if not near:
        return None
    for d, p in near:
        if d < 1e-6:
            return p[2]
    w = [1 / (d * d) for d, _ in near]
    return sum(wi * p[2] for wi, (_, p) in zip(w, near)) / sum(w)


def profile(samples, points, radius):
    """Terrain height at each sample relative to the first, compared with the route's own Y."""
    grid = Grid(points, max(radius, 1.0))
    rows = []
    base = None
    for s in samples:
        h = idw(grid, s['east'], s['north'], radius)
        if h is not None and base is None:
            base = (h, s['y'])
        rows.append({'s_m': round(s['s'], 2), 'source_abs_m': None if h is None else round(h, 3),
                     'repo_rel_m': round(s['y'], 3)})
    if base is None:
        raise ValueError('no source point within radius of the route')
    for r in rows:
        r['source_rel_m'] = None if r['source_abs_m'] is None else round(r['source_abs_m'] - base[0] + base[1], 3)
        r['diff_m'] = None if r['source_rel_m'] is None else round(r['source_rel_m'] - r['repo_rel_m'], 3)
    return rows


def profile_summary(rows, grade_window=10.0):
    have = [r for r in rows if r['source_rel_m'] is not None]
    diffs = [r['diff_m'] for r in have]
    s_list = [r['s_m'] for r in rows]
    steep = None
    # Restrict each grade window to a contiguous run with source heights.
    next_gap = len(rows)
    for i in reversed(range(len(rows))):
        r = rows[i]
        if r['source_rel_m'] is None:
            next_gap = i
            continue
        j = bisect.bisect_left(s_list, r['s_m'] + grade_window, i + 1, next_gap)
        if j < next_gap:
            span = rows[j]['s_m'] - r['s_m']
            grade = (rows[j]['source_rel_m'] - r['source_rel_m']) / span
            if steep is None or grade >= steep[0]:
                steep = (grade, r['s_m'], span)
    worst = max(have, key=lambda r: abs(r['diff_m'])) if have else None
    first, last = (have[0], have[-1]) if have else (None, None)
    return {
        'samples': len(rows), 'with_height': len(have),
        'height_span_s_m': [first['s_m'], last['s_m']] if have else None,
        'source_end_minus_start_m': round(last['source_rel_m'] - first['source_rel_m'], 2) if have else None,
        'repo_end_minus_start_m': round(last['repo_rel_m'] - first['repo_rel_m'], 2) if have else None,
        'rms_diff_m': round(math.sqrt(sum(d * d for d in diffs) / len(diffs)), 2) if diffs else None,
        'min_diff_m': min(diffs) if diffs else None, 'max_diff_m': max(diffs) if diffs else None,
        'worst_at_s_m': worst['s_m'] if worst else None,
        'steepest_grade_pct': round(100 * steep[0], 1) if steep else None,
        'steepest_at_s_m': steep[1] if steep else None,
        'steepest_span_m': round(steep[2], 2) if steep else None,
    }


# --------------------------------------------------------------------------
# CLI


def _gather(paths):
    out = []
    for p in paths:
        out.extend(load_source(p))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    e = sub.add_parser('extent', help='route bounding boxes in WGS 84, S-JTSK and game metres')
    e.add_argument('route')
    e.add_argument('--margin', type=float, default=50.0)
    i = sub.add_parser('inspect', help='describe sources and check route coverage')
    i.add_argument('sources', nargs='+')
    i.add_argument('--route', required=True)
    i.add_argument('--step', type=float, default=10.0)
    i.add_argument('--radius', type=float, default=10.0)
    i.add_argument('--require-full', action='store_true', help='exit 1 unless every sample is covered')
    p = sub.add_parser('profile', help='terrain height along the route as CSV on stdout')
    p.add_argument('sources', nargs='+')
    p.add_argument('--route', required=True)
    p.add_argument('--step', type=float, default=10.0)
    p.add_argument('--radius', type=float, default=6.0)
    p.add_argument('--summary', action='store_true', help='print only the JSON summary')
    args = ap.parse_args(argv)
    try:
        if args.cmd == 'extent':
            print(json.dumps(route_extent(read_route(args.route), args.margin), ensure_ascii=False, indent=1))
            return 0
        route = read_route(args.route)
        samples = densify(route, args.step)
        found = _gather(args.sources)
        if args.cmd == 'inspect':
            cov = coverage(samples, found, args.radius)
            report = {'route_extent': route_extent(route, 0.0, args.step),
                      'sources': [it for it, _ in found], 'coverage': cov}
            print(json.dumps(report, ensure_ascii=False, indent=1))
            return 1 if args.require_full and cov['covered'] < cov['samples'] else 0
        pts = source_terrain_points(found)
        if not pts:
            raise ValueError('no readable terrain points (LAZ needs decompressing, and surface-only '
                             'sources such as DSM are excluded; see README)')
        rows = profile(samples, pts, args.radius)
        if args.summary:
            print(json.dumps(profile_summary(rows), indent=1))
        else:
            w = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator='\n')
            w.writeheader()
            w.writerows(rows)
        return 0
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, struct.error) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
