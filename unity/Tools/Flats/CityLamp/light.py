#!/usr/bin/env python3
"""Light from the bedside lamp: shader model, traced reference and contrast.

The game's room light is a per-vertex Blender bake (``../light_bake.py``).
Rebaking ``City.bytes`` for one more switch is a shared bake, so the lamp is
added in the fragment shader instead (``HOOKS.md``). ``transfer`` below is
that shader term, line for line. It uses the same diffuse falloff as the
baked reading lamp (0.85 m), a cone for the open shade and one plane that
keeps the light in the bedroom. It casts no shadows.

``reference`` traces the same term against the real room geometry (walls,
bed, console, wardrobe...) with Embree from 24 points round the bulb, so the
error of leaving shadows out can be measured. Embree is optional and only
used here (``pip install --target /tmp/pylib embreex trimesh``).

    PYTHONPATH=/tmp/pylib python3 -B unity/Tools/Flats/CityLamp/light.py --report
"""
import argparse
import json
from math import atan2, cos, pi
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import lamp  # noqa: E402

FALLOFF = .85 ** 2        # light_bake.py task-light falloff, squared
ZONE_Z = 5.12             # living-room face of the bedroom partition (dressing.city_flat)
REACH = (2.9, 3.6)        # soft end of the shader term, metres
FABRIC = .22              # estimated share of light through the linen (not measured)
WARM = np.array((1, .56, .215))   # reading-lamp colour in PragueRoom.hlsl
GAIN = 1.58                       # reading-lamp gain in PragueRoom.hlsl
BULB = np.array(lamp.BULB)
_dy_low = lamp.BULB[1] - lamp.SHADE_C[1]
_dy_high = lamp.SHADE_C[1] + lamp.SHADE_H - lamp.BULB[1]
COS_LOW = cos(atan2(lamp.SHADE_R[0], _dy_low))    # opening below the bulb
COS_HIGH = cos(atan2(lamp.SHADE_R[1], _dy_high))  # opening above the bulb


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def cone(direction):
    """Share of light leaving the shade along unit vectors bulb -> surface."""
    y = direction[..., 1]
    open_ = np.maximum(smoothstep(COS_LOW - .08, COS_LOW + .04, -y),
                       smoothstep(COS_HIGH - .08, COS_HIGH + .04, y))
    return FABRIC + (1 - FABRIC) * open_


def transfer(points, normals, bulb=BULB):
    """Shader term for local points and unit normals. Matches HOOKS.md."""
    delta = bulb - points
    d2 = np.einsum("ni,ni->n", delta, delta)
    d = np.sqrt(np.maximum(d2, 1e-8))
    to_light = delta / d[:, None]
    facing = np.maximum(0, np.einsum("ni,ni->n", normals, to_light))
    zone = smoothstep(ZONE_Z - .02, ZONE_Z + .02, points[:, 2]) * smoothstep(REACH[1], REACH[0], d)
    return np.minimum(1, facing * cone(-to_light) * FALLOFF / (FALLOFF + d2) * zone)


def _sphere(count=24, radius=.03):
    k = np.arange(count) + .5
    y = 1 - 2 * k / count
    r = np.sqrt(1 - y * y)
    a = pi * (3 - np.sqrt(5)) * k
    return np.column_stack((r * np.cos(a), y, r * np.sin(a))) * radius


def reference(points, normals, triangles_xyz, bulb=BULB):
    """Same falloff and cone, with visibility traced from 24 bulb samples."""
    import trimesh
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    mesh = trimesh.Trimesh(triangles_xyz.reshape(-1, 3), np.arange(len(triangles_xyz) * 3).reshape(-1, 3),
                           process=False)
    caster = RayMeshIntersector(mesh)
    origins = points + .002 * normals
    total = np.zeros(len(points))
    for s in _sphere():
        sample = bulb + s
        delta = sample - points
        d2 = np.einsum("ni,ni->n", delta, delta)
        d = np.sqrt(d2)
        to_light = delta / d[:, None]
        facing = np.maximum(0, np.einsum("ni,ni->n", normals, to_light))
        value = facing * cone(-to_light) * FALLOFF / (FALLOFF + d2)
        live = np.flatnonzero(value > 1e-4)
        hit_tri, hit_ray, where = caster.intersects_id(origins[live], to_light[live], multiple_hits=False,
                                                       return_locations=True)
        blocked = np.zeros(len(live), bool)
        if len(hit_ray):
            dist = np.linalg.norm(where - origins[live][hit_ray], axis=1)
            blocked[hit_ray[dist < d[live][hit_ray] - .004]] = True
        value[live[blocked]] = 0
        total += value
    return np.minimum(1, total / len(_sphere()))


def room():
    """Room vertices (local), normals, baked transfer and occluder triangles."""
    from layout import CITY, Room
    from shell import walls
    from dressing import furnish
    r = Room(CITY)
    walls(r)
    furnish(r)
    p, n, idx, shade, _ = r.geometry()
    n = n / np.linalg.norm(n, axis=1)[:, None]
    return p, n, p[idx[shade]]


DAYLIGHT = {"afternoon": ((3.3, 3.27, 3.15), (.43, .397, .358)),
            "overcast": ((1.71, 1.94, 2.37), (.265, .292, .342)),
            "blue hour": ((.33, .54, .96), (.069, .092, .15)),
            "night": ((.102, .16, .312), (.022, .032, .074))}
TUNGSTEN = np.array((1, .697, .399))
LUMA = np.array((.2126, .7152, .0722))


def radiance(paint, t, lamp_light, weather, ceiling, reading, bedside):
    """PragueRoom.hlsl before Expose, with the bedside term from HOOKS.md."""
    daylight, bounce = (np.array(v) for v in DAYLIGHT[weather])
    r, g, b, a = t
    fill = bounce + TUNGSTEN * (.155 * ceiling + .043 * reading + .03 * bedside)
    ao = r * (.68 + .32 * r)
    incident = daylight * g + TUNGSTEN * (1.84 * ceiling * b) + WARM * (1.58 * reading * a) \
        + WARM * (GAIN * bedside * lamp_light)
    return paint * (fill * (.075 + .925 * ao) + incident * (.56 + .44 * ao))


def report():
    p, n, tris = room()
    bed = (p[:, 2] > ZONE_Z) & (p[:, 0] < .395)
    living = p[:, 2] < ZONE_Z
    near = bed & (np.linalg.norm(p - BULB, axis=1) < 2.5)
    out = {}
    sel = np.flatnonzero(bed | (living & (np.linalg.norm(p - BULB, axis=1) < 4.5)))
    model = transfer(p[sel], n[sel])
    ref = reference(p[sel], n[sel], tris)
    b, lv, nr = bed[sel], living[sel], near[sel]
    err = model - ref
    out["vertices_compared"] = int(len(sel))
    out["bedroom_mean_abs_error"] = round(float(np.abs(err[b]).mean()), 4)
    out["bedroom_within_2_5m_mean_abs_error"] = round(float(np.abs(err[nr]).mean()), 4)
    out["bedroom_p99_abs_error"] = round(float(np.quantile(np.abs(err[b]), .99)), 4)
    out["bedroom_shadow_misses_over_0_05"] = int(((err > .05) & b).sum())
    out["bedroom_vertices"] = int(b.sum())
    out["living_room_model_max"] = round(float(model[lv].max()), 4) if lv.any() else 0
    out["living_room_traced_mean"] = round(float(ref[lv].mean()), 5) if lv.any() else 0
    out["living_room_traced_max"] = round(float(ref[lv].max()), 4) if lv.any() else 0
    # Where the missing shadows show: biggest overestimates by location.
    worst = np.argsort(err)[-5:][::-1]
    out["largest_overestimates"] = [dict(x=round(float(p[sel][i, 0]), 2), y=round(float(p[sel][i, 1]), 2),
                                         z=round(float(p[sel][i, 2]), 2), model=round(float(model[i]), 3),
                                         traced=round(float(ref[i]), 3)) for i in worst]
    # Contrast on the plaster behind the lamp and the right pillow, using
    # the bake that is already in City.bytes for daylight and ceiling.
    probes = {"back wall below sconce": (np.array([-1.93, 1.05, lamp.BACK]), np.array([0, 0, -1.]), .887),
              "right pillow top": (np.array([-2.28, .735, 8.21]), np.array([0, 1., 0]), .94),
              "bedside console top": (np.array([-1.40, .653, 8.30]), np.array([0, 1., 0]), .73)}
    rp, rn, rt = lamp.room_transfer()
    contrast = {}
    for name, (q, normal, paint) in probes.items():
        i = np.argmin(np.linalg.norm(rp - q, axis=1) + 2 * (1 - rn @ normal))
        t = rt[i] / 255
        L = float(transfer(q[None], normal[None])[0])
        row = {"lamp_term": round(L, 3), "baked_vertex_distance_m": round(float(np.linalg.norm(rp[i] - q)), 3)}
        for weather in DAYLIGHT:
            off = LUMA @ radiance(paint, t, L, weather, 0, 0, 0)
            on = LUMA @ radiance(paint, t, L, weather, 0, 0, 1)
            row[weather] = round(float(on / off), 2)
        contrast[name] = row
    out["lamp_on_over_off_luminance_ratio_ceiling_off"] = contrast
    out["shade_cos"] = {"below": round(COS_LOW, 3), "above": round(COS_HIGH, 3)}
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    cli.add_argument("--report", action="store_true")
    args = cli.parse_args()
    r = report()
    print(json.dumps(r, indent=1, ensure_ascii=False))
    if args.report:
        (HERE / "light_report.json").write_text(json.dumps(r, indent=1, ensure_ascii=False) + "\n")
