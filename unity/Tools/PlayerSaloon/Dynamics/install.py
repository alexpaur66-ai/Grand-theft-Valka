"""Anchored installer for the saloon drive profile (tasks 392-394).

Each edit replaces one exact line that must occur exactly once in the named
file of main a845ffa. Any other count stops the install before a byte is
written. The new partial class DriveModel.Saloon.cs is copied beside
DriveModel.cs. Run from the repository root:

    python3 unity/Tools/PlayerSaloon/Dynamics/install.py            # dry run
    python3 unity/Tools/PlayerSaloon/Dynamics/install.py --write    # apply
    python3 unity/Tools/PlayerSaloon/Dynamics/install.py --root DIR --write

GT and crossover branches keep the same float literals in the same order, so
their arithmetic is unchanged; run_checks.py proves it on traces.
"""
import argparse
import pathlib
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent
SIM = pathlib.Path("unity/Assets/PragueDrive/Simulation")
BASE = "a845ffa"

MODEL = [
    ("        public bool IsCrossover { get; private set; }",
     "        public bool IsCrossover => body == VehicleBody.Crossover;"),
    ("        public float HalfWheelbase => IsCrossover ? 1.18584f : Axle;",
     "        public float HalfWheelbase => IsSaloon ? Saloon.HalfWheelbase : IsCrossover ? 1.18584f : Axle;"),
    ("        public float HalfTrack => IsCrossover ? .712785f : Track;",
     "        public float HalfTrack => IsSaloon ? Saloon.HalfTrack : IsCrossover ? .712785f : Track;"),
    ("        public float WheelRadius => IsCrossover ? CrossoverTyreRadius : TyreRadius;",
     "        public float WheelRadius => IsSaloon ? Saloon.TyreRadius : IsCrossover ? CrossoverTyreRadius : TyreRadius;"),
    ("            IsCrossover = !IsCrossover;",
     "            body = body == VehicleBody.Gt ? VehicleBody.Crossover : VehicleBody.Gt;"),
    ("            float pull = Reversing ? -3.8f : (IsCrossover ? 5.1f : 5.79f) * (1f - .24f * dip * dip);",
     "            float pull = Reversing ? -3.8f : (IsSaloon ? SaloonPull() : IsCrossover ? 5.1f : 5.79f) * (1f - .24f * dip * dip);"),
    ("            float friction = drag + Max(hand * 4.15f * availableGrip, Min(brake, availableGrip) * 9.6f);",
     "            float friction = drag + Max(hand * 4.15f * availableGrip, Min(brake, availableGrip) * (IsSaloon ? Saloon.BrakeDecel : 9.6f));"),
    ("            Speed = Resist(Speed + effort * Dt, friction * Dt);",
     "            if (IsSaloon && !Reversing)\n"
     "            {\n"
     "                effort = SaloonTraction(effort, slope, availableGrip);\n"
     "                friction += SaloonEngineBrake(speed, Throttle, shift > 0);\n"
     "            }\n"
     "            Speed = Resist(Speed + effort * Dt, friction * Dt);"),
    ("            float front = Clamp(90f * frontSlip / reference, -5.65f * grip, 5.65f * grip);",
     "            float frontCap = IsSaloon ? Saloon.FrontCap : 5.65f;\n"
     "            float front = Clamp((IsSaloon ? Saloon.FrontStiffness : 90f) * frontSlip / reference, -frontCap * grip, frontCap * grip);"),
    ("            float rearLimit = 6.1f * grip * (1f - .65f * hand);",
     "            float rearLimit = (IsSaloon ? Saloon.RearCap : 6.1f) * grip * (1f - .65f * hand);"),
    ("            float rear = Clamp((94f - 68f * hand) * rearSlip / reference, -rearLimit, rearLimit);",
     "            float rear = Clamp(((IsSaloon ? Saloon.RearStiffness : 94f) - 68f * hand) * rearSlip / reference, -rearLimit, rearLimit);"),
    ("            yawRate = Clamp(yawRate + torque / 1.65f * Dt, -yawLimit, yawLimit);",
     "            yawRate = Clamp(yawRate + torque / (IsSaloon ? Saloon.YawInertia : 1.65f) * Dt, -yawLimit, yawLimit);"),
    ("                else if (Gear < 4 && speed > Upshift[Gear]) ++Gear;",
     "                else if (Gear < 4 && speed > (IsSaloon ? Saloon.Upshift : Upshift)[Gear]) ++Gear;"),
    ("                else if (Gear > 1 && speed < Downshift[Gear]) --Gear;",
     "                else if (Gear > 1 && speed < (IsSaloon ? Saloon.Downshift : Downshift)[Gear]) --Gear;"),
    ("            float goal = 900f + speed * (Reversing ? 430f : RpmRatio[Gear]) + Throttle * 550f;",
     "            float goal = 900f + speed * (Reversing ? 430f : (IsSaloon ? Saloon.RpmRatio : RpmRatio)[Gear]) + Throttle * 550f;"),
]

RIDE = [
    ("            float reach = IsCrossover ? .30f : .29f;",
     "            float reach = IsSaloon ? Saloon.StepReach : IsCrossover ? .30f : .29f;"),
    ("            float desiredPitch = -Atan(grade) - Clamp(acceleration * .003f, -.032f, .018f);",
     "            float desiredPitch = IsSaloon\n"
     "                ? -Atan(grade) - Clamp(acceleration * Saloon.PitchGain, -Saloon.PitchCapBrake, Saloon.PitchCapSquat)\n"
     "                : -Atan(grade) - Clamp(acceleration * .003f, -.032f, .018f);"),
    ("            float desiredRoll = Atan(bank) + Clamp(lateral * .005f, -.048f, .048f);",
     "            float desiredRoll = IsSaloon\n"
     "                ? Atan(bank) + Clamp(lateral * Saloon.RollGain, -Saloon.RollCap, Saloon.RollCap)\n"
     "                : Atan(bank) + Clamp(lateral * .005f, -.048f, .048f);"),
    ("            rollRate += ((desiredRoll - roll) * 225f - 20f * rollRate) * Dt;",
     "            rollRate += IsSaloon\n"
     "                ? ((desiredRoll - roll) * Saloon.RollSpring - Saloon.RollDamping * rollRate) * Dt\n"
     "                : ((desiredRoll - roll) * 225f - 20f * rollRate) * Dt;"),
    ("                float minHeight = contact[i] + tilt * End(i) - lean * Side(i) - .058f;",
     "                float minHeight = contact[i] + tilt * End(i) - lean * Side(i) - (IsSaloon ? Saloon.BumpStop : .058f);"),
]

PLAN = [("DriveModel.cs", MODEL), ("DriveRide.cs", RIDE)]
NEW = "DriveModel.Saloon.cs"


def plan(root):
    """Return {path: new text}. Raise ValueError on any anchor count other than one."""
    out = {}
    for name, edits in PLAN:
        path = root / SIM / name
        text = path.read_bytes().decode("utf-8")
        if "\r\n" in text:
            raise ValueError(f"{name}: CRLF line endings, expected LF")
        lines = text.split("\n")
        for old, new in edits:
            hits = [i for i, line in enumerate(lines) if line == old]
            if len(hits) != 1:
                raise ValueError(f"{name}: anchor found {len(hits)} times, expected 1: {old.strip()}")
            lines[hits[0]] = new
        out[path] = "\n".join(lines)
    target = root / SIM / NEW
    if target.exists():
        raise ValueError(f"{NEW} already present; refusing to install twice")
    out[target] = (HERE / NEW).read_bytes().decode("utf-8")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=".", help="repository root (default: current directory)")
    ap.add_argument("--write", action="store_true", help="apply; default is a dry run")
    args = ap.parse_args(argv)
    root = pathlib.Path(args.root).resolve()
    try:
        files = plan(root)
    except (ValueError, OSError) as e:
        print("install refused:", e, file=sys.stderr)
        return 1
    count = sum(len(e) for _, e in PLAN)
    for path in files:
        print(("write " if args.write else "would write ") + str(path.relative_to(root)))
    if args.write:
        for path, text in files.items():
            path.write_bytes(text.encode("utf-8"))
        meta = (root / SIM / NEW).with_suffix(".cs.meta")
        print("next: python3 unity/Tools/metadata.py creates", meta.name)
    print(f"{count} anchored edits, each matched exactly once; 1 new file")
    return 0


if __name__ == "__main__":
    sys.exit(main())
