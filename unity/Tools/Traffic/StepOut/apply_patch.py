#!/usr/bin/env python3
"""Anchored edits that connect StepOutYield to the lane cars and trams.

--diff          print the zero-context production diff (hooks.diff)
--check         confirm hooks.diff matches the current sources
--scratch DIR   write renamed copies for the offline replay
--apply ROOT    apply the edits to a checkout (for scratch verification)
"""
import argparse, difflib, pathlib, re, shutil, sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
TRAFFIC = "unity/Assets/PragueDrive/Traffic/StreetTraffic.cs"
TRAM = "unity/Assets/PragueDrive/Transit/StreetTram.cs"
OBSERVER = "unity/Assets/PragueDrive/Geography/WalkingObserver.cs"


def helper_class():
    """StepOutYield.cs without its usings and namespace, for WalkingObserver.cs."""
    text = (HERE / "StepOutYield.cs").read_text(encoding="utf-8")
    body = text.split("namespace PragueDrive\n{\n", 1)[1].rsplit("}\n", 1)[0]
    return body

EDITS = {
    TRAFFIC: [
        ("        const float Brake = 3.1f, Pull = 1.85f;\n",
         "        const float Brake = 3.1f, Pull = 1.85f;\n"
         "        const float Emergency = 6f;  // StepOutYield only, design value\n"),
        ("            public float Speed, BrakeHold, Steer, Retry;\n",
         "            public float Speed, BrakeHold, Steer, Retry, Yield;\n"),
        ("            float target = Min(limit, Sqrt(2*Brake*Max(0, gap)));\n",
         "            float target = Min(limit, Sqrt(2*Brake*Max(0, gap)));\n"
         "            float decel = Brake;\n"
         "            if (foot.Active)\n"
         "            {\n"
         "                float yieldTo = StepOutYield.Limit(current.X, current.Z, current.S, current.C, HalfWidth, HalfLength,\n"
         "                    in foot, v, Brake, Emergency, 2.5f, out decel, out bool conflict);\n"
         "                if (conflict) d.Yield = StepOutYield.Hold;\n"
         "                else if (d.Yield > 0 && (d.Yield -= Dt) > 0 && v < .3f) yieldTo = 0;\n"
         "                target = Min(target, yieldTo);\n"
         "            }\n"),
        ("            float next = Min(v + Pull*Dt, Max(target, v - Brake*Dt));\n",
         "            float next = Min(v + Pull*Dt, Max(target, v - decel*Dt));\n"),
    ],
    TRAM: [
        ("        const float Acceleration = 1.18f, Deceleration = 1.5f;\n",
         "        const float Acceleration = 1.18f, Deceleration = 1.5f;\n"
         "        const float Emergency = 2.5f;  // StepOutYield only, design value\n"),
        ("        float stop, remaining, bellCooldown, retry;\n",
         "        float stop, remaining, bellCooldown, retry, yieldHold;\n"),
        ("            double boundary = double.PositiveInfinity;\n"
         "            if (junction != null)\n"
         "                target = Min(target, junction.Limit(station, Speed, dt, target, in gt, in foot.Body, out boundary));\n",
         "            float decel = Deceleration;\n"
         "            if (foot.Active)\n"
         "            {\n"
         "                float yieldTo = StepOutYield.Limit(pose.X, pose.Z, direction*pose.S, direction*pose.C, 1.27f, HalfLength,\n"
         "                    in foot, Speed, Deceleration, Emergency, 2f, out decel, out bool conflict);\n"
         "                if (conflict) yieldHold = StepOutYield.Hold;\n"
         "                else if (yieldHold > 0 && (yieldHold -= dt) > 0 && Speed < .3f) yieldTo = 0;\n"
         "                target = Min(target, yieldTo);\n"
         "            }\n"
         "            double boundary = double.PositiveInfinity;\n"
         "            if (junction != null)\n"
         "                target = Min(target, junction.Limit(station, Speed, dt, target, in gt, in foot.Body, out boundary));\n"),
        ("            float v = Min(Speed + Acceleration*dt, Max(target, Speed - Deceleration*dt));\n",
         "            float v = Min(Speed + Acceleration*dt, Max(target, Speed - decel*dt));\n"),
    ],
    OBSERVER: [
        ("        public bool Moving => vx != 0 || vz != 0;\n",
         "        public bool Moving => vx != 0 || vz != 0;\n"
         "        public float VelocityX => vx;\n"
         "        public float VelocityZ => vz;\n"),
        ("            return true;\n        }\n    }\n}\n",
         "            return true;\n        }\n    }\n\n" + helper_class() + "}\n"),
    ],
}


def patched(root, rel):
    text = (root / rel).read_text(encoding="utf-8")
    for old, new in EDITS[rel]:
        if text.count(old) != 1:
            sys.exit(f"anchor not unique in {rel}: {old.splitlines()[0].strip()}")
        text = text.replace(old, new)
    return text


def diff(root):
    out = []
    for rel in EDITS:
        a = (root / rel).read_text(encoding="utf-8").splitlines(keepends=True)
        b = patched(root, rel).splitlines(keepends=True)
        out += ["diff --git a/%s b/%s\n" % (rel, rel)]
        out += list(difflib.unified_diff(a, b, "a/" + rel, "b/" + rel, n=0))
    return "".join(out)


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--diff", action="store_true")
    g.add_argument("--check", action="store_true")
    g.add_argument("--scratch")
    g.add_argument("--apply")
    a = ap.parse_args()
    if a.diff:
        sys.stdout.write(diff(ROOT))
    elif a.check:
        ok = (HERE / "hooks.diff").read_text(encoding="utf-8") == diff(ROOT)
        print("hooks.diff current" if ok else "hooks.diff STALE: rerun --diff")
        sys.exit(0 if ok else 1)
    elif a.apply:
        root = pathlib.Path(a.apply)
        texts = {rel: patched(root, rel) for rel in EDITS}
        for rel, text in texts.items():
            (root / rel).write_text(text, encoding="utf-8")
        print("applied to", root)
    else:
        out = pathlib.Path(a.scratch)
        out.mkdir(parents=True, exist_ok=True)
        t = patched(ROOT, TRAFFIC)
        (out / "StreetTrafficYield.cs").write_text(re.sub(r"\bStreetTraffic\b", "StreetTrafficYield", t), encoding="utf-8")
        t = patched(ROOT, TRAM)
        # Drop the shared enums and TramFrame; keep the class only.
        t = re.sub(r"\n    enum TramStop.*?(?=\n    // A right-hand service)", "\n", t, flags=re.S)
        (out / "StreetTramYield.cs").write_text(re.sub(r"\bStreetTram\b", "StreetTramYield", t), encoding="utf-8")
        (out / "WalkingObserver.cs").write_text(patched(ROOT, OBSERVER), encoding="utf-8")


if __name__ == "__main__":
    main()
