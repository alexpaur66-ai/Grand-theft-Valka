"""NOAA solar position (Global Monitoring Laboratory "General Solar Position
Calculations" / NOAA Solar Calculator spreadsheet, after Meeus, Astronomical
Algorithms). Pure Python, no dependencies. Angles in degrees.

Accuracy stated by NOAA for the spreadsheet: about one minute of time for
latitudes within ±72°. Refraction uses the spreadsheet's piecewise formula.
"""
import math
from datetime import datetime, timezone

def _julian_day(t):
    t = t.astimezone(timezone.utc)
    y, m = t.year, t.month
    d = t.day + (t.hour + (t.minute + t.second / 60) / 60) / 24
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + a // 4
    return math.floor(365.25 * (y + 4716)) + math.floor(30.6001 * (m + 1)) + d + b - 1524.5

def position(t, lat, lon):
    """Return dict(azimuth, elevation, apparent_elevation, declination, eq_time_min).
    azimuth clockwise from true north; lon positive east."""
    jc = (_julian_day(t) - 2451545) / 36525
    l0 = (280.46646 + jc * (36000.76983 + jc * 0.0003032)) % 360
    m = 357.52911 + jc * (35999.05029 - 0.0001537 * jc)
    e = 0.016708634 - jc * (0.000042037 + 0.0000001267 * jc)
    mr = math.radians(m)
    c = (math.sin(mr) * (1.914602 - jc * (0.004817 + 0.000014 * jc))
         + math.sin(2 * mr) * (0.019993 - 0.000101 * jc) + math.sin(3 * mr) * 0.000289)
    true_long = l0 + c
    omega = 125.04 - 1934.136 * jc
    app_long = true_long - 0.00569 - 0.00478 * math.sin(math.radians(omega))
    eps0 = 23 + (26 + (21.448 - jc * (46.815 + jc * (0.00059 - jc * 0.001813))) / 60) / 60
    eps = eps0 + 0.00256 * math.cos(math.radians(omega))
    decl = math.degrees(math.asin(math.sin(math.radians(eps)) * math.sin(math.radians(app_long))))
    yv = math.tan(math.radians(eps / 2)) ** 2
    l0r = math.radians(l0)
    eqt = 4 * math.degrees(yv * math.sin(2 * l0r) - 2 * e * math.sin(mr) + 4 * e * yv * math.sin(mr) * math.cos(2 * l0r)
                           - 0.5 * yv * yv * math.sin(4 * l0r) - 1.25 * e * e * math.sin(2 * mr))
    u = t.astimezone(timezone.utc)
    minutes = u.hour * 60 + u.minute + u.second / 60
    tst = (minutes + eqt + 4 * lon) % 1440
    ha = tst / 4 - 180 if tst / 4 >= 0 else tst / 4 + 180
    la, de, h = math.radians(lat), math.radians(decl), math.radians(ha)
    cz = math.sin(la) * math.sin(de) + math.cos(la) * math.cos(de) * math.cos(h)
    zen = math.degrees(math.acos(max(-1, min(1, cz))))
    elev = 90 - zen
    az_den = math.cos(la) * math.sin(math.radians(zen))
    a = math.degrees(math.acos(max(-1, min(1, (math.sin(la) * math.cos(math.radians(zen)) - math.sin(de)) / az_den))))
    az = (a + 180) % 360 if ha > 0 else (540 - a) % 360
    te = math.tan(math.radians(elev))
    if elev > 85: r = 0
    elif elev > 5: r = 58.1 / te - 0.07 / te ** 3 + 0.000086 / te ** 5
    elif elev > -0.575: r = 1735 + elev * (-518.2 + elev * (103.4 + elev * (-12.79 + elev * 0.711)))
    else: r = -20.772 / te
    return dict(azimuth=az, elevation=elev, apparent_elevation=elev + r / 3600,
                declination=decl, eq_time_min=eqt)

def unity_light_euler(azimuth, elevation):
    """Unity directional light Euler (x, y): the light travels away from the sun,
    so yaw = azimuth + 180 (Unity +Z north, +X east, yaw clockwise from +Z)."""
    yaw = (azimuth + 180) % 360
    if yaw > 180: yaw -= 360
    return elevation, yaw

def sun_vector(azimuth, elevation):
    """Unit vector towards the sun in game axes (+X east, +Y up, +Z north)."""
    a, h = math.radians(azimuth), math.radians(elevation)
    return (math.cos(h) * math.sin(a), math.sin(h), math.cos(h) * math.cos(a))
