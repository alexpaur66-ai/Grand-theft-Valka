"""Clear spring morning preset for PragueAtmosphere (tasks 440-442).

The sun direction is computed (solar.py, NOAA algorithm) for a fixed,
documented instant. Every colour, intensity and fog value is a design value
chosen to read as early morning; none is a measurement.

Run:  python3 morning.py            # print the preset
      python3 morning.py --write    # refresh preset.json
      python3 morning.py --check    # fail if preset.json is stale
"""
import json, os, sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import solar  # noqa: E402

# Anděl, Smíchov: rounded WGS84 position used for the whole district (approximate).
LAT, LON = 50.07, 14.40
# 20 April 2026, 07:00 Central European Summer Time (UTC+2), i.e. 05:00 UTC.
INSTANT = datetime(2026, 4, 20, 7, 0, tzinfo=timezone(timedelta(hours=2)))

# Design values (not measured). Order matches PragueAtmosphere.Set().
DESIGN = {
    "tint": [255, 199, 146],        # low warm sun
    "intensity": 1.05,              # afternoon is 1.45
    "shadow_strength": 0.72,        # afternoon .90; lets the cool sky fill shadows
    "ambient_sky": [148, 179, 216], # cooler than afternoon (177, 201, 223)
    "ambient_equator": [176, 161, 149],
    "ambient_ground": [92, 83, 77],
    "fog": [212, 204, 196],         # pale, slightly warm river haze
    "fog_density": 0.0046,          # afternoon .004, overcast .006
}

def build():
    p = solar.position(INSTANT, LAT, LON)
    elev = round(p["apparent_elevation"], 2)
    az = round(p["azimuth"], 2)
    pitch, yaw = solar.unity_light_euler(az, elev)
    vec = [round(v, 4) for v in solar.sun_vector(az, elev)]
    return {
        "name": "Clear morning",
        "look": "Morning",
        "enum_value": 4,
        "shader_weather": 0,
        "instant": INSTANT.isoformat(),
        "instant_utc": INSTANT.astimezone(timezone.utc).isoformat(),
        "latitude": LAT, "longitude": LON,
        "algorithm": "NOAA GML General Solar Position Calculations / NOAA Solar Calculator spreadsheet (Meeus)",
        "sun": {"azimuth_deg": az, "true_elevation_deg": round(p["elevation"], 2),
                "apparent_elevation_deg": elev, "declination_deg": round(p["declination"], 3),
                "equation_of_time_min": round(p["eq_time_min"], 3),
                "towards_sun_game_axes": vec},
        "light_euler": [round(pitch, 2), round(yaw, 2), 0],
        "design": DESIGN,
    }

def csharp_set(preset):
    d = preset["design"]
    rgb = lambda c: "Rgb(%d, %d, %d)" % tuple(c)
    f = lambda v: ("%g" % v).lstrip("0") if v < 1 else "%g" % v
    e = preset["light_euler"]
    return ("            else if (look == Look.Morning)\n"
            "                Set(Quaternion.Euler(%gf, %gf, 0), %s, %sf, %sf, %s,\n"
            "                    %s, %s, %s, %sf);\n") % (
        e[0], e[1], rgb(d["tint"]), f(d["intensity"]), f(d["shadow_strength"]), rgb(d["ambient_sky"]),
        rgb(d["ambient_equator"]), rgb(d["ambient_ground"]), rgb(d["fog"]), f(d["fog_density"]))

def main(argv):
    preset = build()
    text = json.dumps(preset, indent=1, ensure_ascii=False) + "\n"
    path = os.path.join(HERE, "preset.json")
    if "--write" in argv:
        with open(path, "w", newline="\n", encoding="utf-8") as fh:
            fh.write(text)
    elif "--check" in argv:
        with open(path, encoding="utf-8") as fh:
            if fh.read() != text:
                print("preset.json is stale"); return 1
        print("preset.json current")
    else:
        sys.stdout.write(text + csharp_set(preset))
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
