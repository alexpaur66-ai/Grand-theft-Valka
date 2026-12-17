#!/usr/bin/env python3
"""Anchored edit of StreetTraffic.cs for smoother, varied restarts.

Writes nothing into the shared runtime. Modes:
  --scratch DIR  write StreetTrafficQueued.cs (class renamed) for the replay
  --diff         print the production patch (hooks.diff)
  --check        confirm hooks.diff matches the current production source
"""
import argparse, difflib, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[4]
SOURCE = ROOT / "unity/Assets/PragueDrive/Traffic/StreetTraffic.cs"
HERE = pathlib.Path(__file__).resolve().parent
I3, I4 = " " * 12, " " * 16

EDITS = [
    # 1. Comfort limits. Braking is untouched.
    ("        const float Dt = 1f / Rate;\n",
     "        const float Dt = 1f / Rate;\n"
     "        // Acceleration ramps in at most Jerk m/s^3 after a stop or a slow\n"
     "        // patch. A standing car waits a seeded 0.45-1.05 s before it moves\n"
     "        // off, so drivers released by one event do not start in step.\n"
     "        const float Jerk = 4.5f;\n"
),
    # 2. Per-driver state.
    ("            public int Signal;\n",
     "            public int Signal;\n"
     "            public float Accel, Hold, Spacing;\n"
     "            public int Restarts;\n"),
    # 3. Seeded standstill spacing: only ever adds room.
    ("            drivers = routes.ToArray();\n",
     "            drivers = routes.ToArray();\n"
     "            for (int i = 0; i < drivers.Length; ++i) drivers[i].Spacing = .9f * Hash01(i, 0);\n"),
    ("        static DriveObstacle Player(DriveModel car)",
     "        static float Hash01(int lane, int n)\n"
     "        {\n"
     "            uint h = (uint)(lane * 73856093) ^ (uint)(n * 19349663) ^ 0x9e3779b9u;\n"
     "            h ^= h >> 15; h *= 0x2c1b3c6du; h ^= h >> 12; h *= 0x297a2d39u; h ^= h >> 15;\n"
     "            return (h & 0xffffff) / 16777216f;\n"
     "        }\n\n"
     "        static DriveObstacle Player(DriveModel car)"),
    # 4. Offstage resets the comfort state.
    ("            d.Speed = d.BrakeHold = d.Steer = 0;\n",
     "            d.Speed = d.BrakeHold = d.Steer = d.Accel = d.Hold = 0;\n"),
    # 5. Larger, varied standstill gap behind any blocker.
    ("                    gap = d.KeepClear(Max(0, ahead - 2.5f));\n",
     "                    gap = d.KeepClear(Max(0, ahead - 2.5f - d.Spacing));\n"),
    # 6a. Budget this tick's own travel in the stopping curve, as
    # JunctionDrive.Limit already does, so the car reaches a planned stop
    # (lane end, GT, walker, tram) at walking pace instead of snapping from
    # ~0.8 m/s. Only ever lowers the target.
    ("            float target = Min(limit, Sqrt(2*Brake*Max(0, gap)));\n",
     "            double kb = Brake * .99 * Dt * .5;\n"
     "            float target = Min(limit, (float)Math.Max(0, Math.Sqrt(Math.Max(0,\n"
     "                kb*kb + 2*Brake*.99*Max(0, gap) - Brake*.99*Dt*v)) - kb));\n"),
    # 6. Jerk-limited pull-away with a seeded reaction time.
    ("            float next = Min(v + Pull*Dt, Max(target, v - Brake*Dt));\n",
     "            float rise = Min(Pull, d.Accel + Jerk*Dt);\n"
     "            if (v <= .01f && target <= .05f) d.Hold = -1;\n"
     "            else if (d.Hold < 0 && target > .05f) d.Hold = .45f + .6f*Hash01(i, ++d.Restarts);\n"
     "            if (d.Hold > 0)\n"
     "            {\n"
     "                d.Hold = Max(0, d.Hold - Dt);\n"
     "                if (d.Hold > 0) rise = 0;\n"
     "            }\n"
     "            float next = Min(v + rise*Dt, Max(target, v - Brake*Dt));\n"),
    ("                d.BrakeHold = .4f;\n                return;\n",
     "                d.BrakeHold = .4f;\n                d.Accel = 0;\n                return;\n"),
    ("            d.Speed = d.Station < d.End ? next : 0;\n",
     "            d.Speed = d.Station < d.End ? next : 0;\n"
     "            d.Accel = Max(0, (d.Speed - v) / Dt);\n"),
]


def patched(text):
    for old, new in EDITS:
        n = text.count(old)
        if n != 1:
            sys.exit(f"anchor found {n} times: {old.splitlines()[0]!r}")
        text = text.replace(old, new)
    return text


def diff(text):
    rel = "unity/Assets/PragueDrive/Traffic/StreetTraffic.cs"
    return "".join(difflib.unified_diff(text.splitlines(True), patched(text).splitlines(True),
                                        "a/" + rel, "b/" + rel))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--scratch")
    p.add_argument("--diff", action="store_true")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    text = SOURCE.read_text(encoding="utf-8")
    if a.scratch:
        out = patched(text).replace("sealed class StreetTraffic\n", "sealed class StreetTrafficQueued\n") \
                           .replace("public StreetTraffic(", "public StreetTrafficQueued(")
        dest = pathlib.Path(a.scratch)
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "StreetTrafficQueued.cs").write_text(out, encoding="utf-8")
    if a.diff:
        sys.stdout.write(diff(text))
    if a.check:
        want = (HERE / "hooks.diff").read_text(encoding="utf-8")
        if want != diff(text):
            sys.exit("hooks.diff is stale against " + str(SOURCE.relative_to(ROOT)))
        print("hooks.diff current")


if __name__ == "__main__":
    main()
