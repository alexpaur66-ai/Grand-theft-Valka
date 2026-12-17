#!/usr/bin/env python3
"""Generate the two test-only copies of the production ride model used by HillBump.

Probe/ShippedModel.g.csx  DriveModel + DriveRide + DriveContacts renamed, physics untouched.
Probe/FixedModel.g.csx    the same with the anchored edits in FIX applied.

Both add an AfterTick callback and the partial-tick accumulator, as
RideInterpolation/make_traced.py does. Probe.csx reads their private state.
fix.diff is the same edit as a zero-context patch against the production file.
Run with --check to fail when any generated file is stale.
"""
import difflib
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SIM = ROOT / "unity" / "Assets" / "PragueDrive" / "Simulation"
FILES = ["DriveModel.cs", "DriveRide.cs", "DriveContacts.cs"]

LOOP = "            for (int i = 0; i < count; ++i) Tick(gas, stop, turn, handbrake, manoeuvre);\n"
HOOKED = ("            // HILLBUMP TRACE: report every tick, physics untouched.\n"
          "            for (int i = 0; i < count; ++i) { Tick(gas, stop, turn, handbrake, manoeuvre); AfterTick?.Invoke(); }\n")
MEMBERS = ("        // HILLBUMP TRACE members.\n"
           "        public Action AfterTick { get; set; }\n"
           "        public double PendingTicks => ticks;\n\n")

# (file, exact production text, replacement). Each anchor must occur once.
FIX = [
    ("DriveRide.cs",
     "        readonly float[] ground = new float[4], contact = new float[4], droop = new float[4];\n",
     "        readonly float[] ground = new float[4], contact = new float[4], droop = new float[4];\n"
     "        readonly float[] stopHeight = new float[4]; // HILLBUMP: last arch-stop height per wheel\n"
     "        bool stopValid;\n"),
    ("DriveRide.cs",
     "            Bump = heaveRate = pitchRate = rollRate = acceleration = 0f;\n",
     "            Bump = heaveRate = pitchRate = rollRate = acceleration = 0f;\n"
     "            stopValid = false;\n"),
    ("DriveRide.cs",
     "                if (heave >= minHeight) continue;\n"
     "                heave = minHeight;\n"
     "                heaveRate = Max(0, heaveRate);\n",
     "                // HILLBUMP: a 15 mm progressive rubber ahead of the rigid arch\n"
     "                // limit. If the limit is still reached, the body takes the stop's\n"
     "                // own rate (at most a road-grade rate) instead of zero, so it\n"
     "                // leaves the stop without a velocity step.\n"
     "                float stopRate = stopValid ? Clamp((minHeight - stopHeight[i]) / Dt, -maxSlopeRate, maxSlopeRate) : 0f;\n"
     "                stopHeight[i] = minHeight;\n"
     "                float gap = (float)(heave - minHeight);\n"
     "                if (gap < StopRubber)\n"
     "                {\n"
     "                    float press = Min(1f, (StopRubber - gap) / StopRubber);\n"
     "                    heaveRate += RubberStiffness * StopRubber * press * press * Dt;\n"
     "                }\n"
     "                if (heave >= minHeight) continue;\n"
     "                heave = minHeight;\n"
     "                heaveRate = Max(heaveRate, Max(0f, stopRate));\n"),
    ("DriveRide.cs",
     "                if (heave >= minHeight) continue;\n"
     "                heave = minHeight;\n"
     "                heaveRate = Max(heaveRate, Max(0f, stopRate));\n"
     "            }\n",
     "                if (heave >= minHeight) continue;\n"
     "                heave = minHeight;\n"
     "                heaveRate = Max(heaveRate, Max(0f, stopRate));\n"
     "            }\n"
     "            stopValid = true;\n"),
    ("DriveRide.cs",
     "        float MeanContact() =>",
     "        // HILLBUMP: rubber travel before the rigid arch stop, and its stiffness\n"
     "        // per metre of travel. Fully compressed it adds 4.5 m/s\u00b2 upward.\n"
     "        const float StopRubber = .015f, RubberStiffness = 300f;\n\n"
     "        float MeanContact() =>"),
]


def source(name: str, fixed: bool) -> str:
    text = (SIM / name).read_text(encoding="utf-8")
    if fixed:
        for file, old, new in FIX:
            if file != name:
                continue
            if text.count(old) != 1:
                sys.exit(f"fix anchor not found exactly once in {name}: {old[:60]!r}")
            text = text.replace(old, new)
    return text


def build(cls: str, fixed: bool) -> str:
    usings, bodies = set(), []
    for name in FILES:
        text = source(name, fixed)
        usings.update(re.findall(r"^using [^\n]+;$", text, re.M))
        start = text.index("    public sealed partial class DriveModel")
        body = text[start:].rstrip()
        assert body.endswith("}"), name
        bodies.append(body[:-1].rstrip() + "\n")
    code = "".join(bodies)
    if code.count(LOOP) != 1:
        sys.exit("Tick loop not found exactly once in DriveModel.cs; update make_probe.py")
    code = code.replace(LOOP, HOOKED)
    code = re.sub(r"\bDriveModel\b", cls, code)
    anchor = f"    public sealed partial class {cls}\n    {{\n"
    code = code.replace(anchor, anchor + MEMBERS, 1)
    head = (f"// <auto-generated> by unity/Tools/RideInterpolation/HillBump/make_probe.py from the\n"
            f"// production ride model{' with the HillBump fix' if fixed else ''}. Do not edit. Test harness only.\n")
    return head + "\n".join(sorted(usings)) + "\n\nnamespace PragueDrive.HillBump\n{\n" + code + "}\n"


def patch() -> str:
    """Zero-context unified diff of FIX against the production sources."""
    out = []
    for name in FILES:
        a = (SIM / name).read_text(encoding="utf-8").splitlines(keepends=True)
        b = source(name, True).splitlines(keepends=True)
        if a == b:
            continue
        path = f"unity/Assets/PragueDrive/Simulation/{name}"
        out.extend(difflib.unified_diff(a, b, f"a/{path}", f"b/{path}", n=0))
    return "".join(out)


def outputs():
    return {
        HERE / "Probe" / "ShippedModel.g.csx": build("ShippedModel", False),
        HERE / "Probe" / "FixedModel.g.csx": build("FixedModel", True),
        HERE / "fix.diff": patch(),
    }


if __name__ == "__main__":
    stale = []
    for path, text in outputs().items():
        if "--check" in sys.argv[1:]:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                stale.append(path.name)
        else:
            path.write_text(text, encoding="utf-8")
            print(f"wrote {path.relative_to(ROOT)}")
    if stale:
        sys.exit("stale: " + ", ".join(stale) + " (run python3 make_probe.py)")
    if "--check" in sys.argv[1:]:
        print("ShippedModel, FixedModel and fix.diff match the production sources and FIX")
