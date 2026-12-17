#!/usr/bin/env python3
"""Audit live presentation consumers, or reproduce the original hooks.diff proposal.

The default path checks production and never rewrites any source. For
historical comparisons pass --source with an unmodified pre-integration
checkout (bff5178). That path alone runs the generator below.

Each hook is an exact text replacement in a production file. The script
requires every 'old' text to occur exactly once in the current file, writes
a unified diff that `git apply` accepts, and checks the patched sources:

- no line of hooks.diff ends in whitespace (blank context lines are written
  empty, which `git apply` treats as blank context);
- GtView.Place, GtCabin.Aim(RidePose) and DriveCamera.Follow read the body,
  wheel and camera geometry only from the presented pose, so the shell,
  doors, cockpit, mirrors and the seat camera share one pose;
- every DriveModel call that restores a pose (Reset, a successful exit that
  parks the car, TrySwitchVehicle) is followed by Presentation.Snap.

python3 make_hooks.py --check                   # check the integrated runtime
python3 make_hooks.py --source /path/to/bff5178 --check  # reproduce the original proposal
"""
import argparse
import difflib
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent  # repository root
PD = "unity/Assets/PragueDrive/"
OUT = HERE / "hooks.diff"

HOOKS = [
    # ---- Cabin: steering rim and gloves follow the presented steering.
    (PD + "Cabin/CabinReadings.cs",
     """        public CabinReadings(DriveModel car, bool lights, bool left, bool right)
        {
            // A 12:1 steering box. Use the virtual front axle, before the
            // Ackermann corrections for the inner and outer wheels.
            Wheel = -12f * car.SteerAngle;""",
     """        public CabinReadings(DriveModel car, bool lights, bool left, bool right)
            : this(car, car.SteerAngle, lights, left, right) { }

        // steerAngle comes from the presented pose (Tools/RideInterpolation)
        // so the rim and gloves turn with the drawn front wheels.
        public CabinReadings(DriveModel car, float steerAngle, bool lights, bool left, bool right)
        {
            // A 12:1 steering box. Use the virtual front axle, before the
            // Ackermann corrections for the inner and outer wheels.
            Wheel = -12f * steerAngle;"""),
    (PD + "Cabin/GtCabin.cs",
     """        public void Place(DriveModel car, bool headlight, bool blinkLeft, bool blinkRight)
        {
            // The view can change after Place, even on a stationary frame.
            last = new CabinReadings(car, headlight, blinkLeft, blinkRight);""",
     """        public void Place(DriveModel car, float steerAngle, bool headlight, bool blinkLeft, bool blinkRight)
        {
            // The view can change after Place, even on a stationary frame.
            last = new CabinReadings(car, steerAngle, headlight, blinkLeft, blinkRight);"""),
    (PD + "Cabin/GtCabin.cs",
     """        public static void Aim(Camera camera, DriveModel car, CabinLook look = default)
        {
            var rotation = Quaternion.Euler(car.Pitch, car.Yaw, car.Roll);
            var centre = new Vector3(car.X, car.BodyHeight, car.Z) + Pivot;
            var eye = car.IsCrossover ? CrossoverCabin.Eye : Eye;
            camera.transform.SetPositionAndRotation(centre + rotation * (eye - Pivot),
                                                     rotation * Quaternion.Euler((car.IsCrossover ? 13f : 8f) + look.Pitch, look.Yaw, 0));""",
     """        public static void Aim(Camera camera, DriveModel car, CabinLook look = default) => Aim(camera, RidePose.Of(car), look);

        // The seat camera uses the same presented pose as the shell and cockpit.
        public static void Aim(Camera camera, in RidePose pose, CabinLook look = default)
        {
            var rotation = Quaternion.Euler(pose.Pitch, pose.Yaw, pose.Roll);
            var centre = new Vector3((float)pose.X, pose.BodyHeight, (float)pose.Z) + Pivot;
            var eye = pose.Crossover ? CrossoverCabin.Eye : Eye;
            camera.transform.SetPositionAndRotation(centre + rotation * (eye - Pivot),
                                                     rotation * Quaternion.Euler((pose.Crossover ? 13f : 8f) + look.Pitch, look.Yaw, 0));"""),
    # ---- GtView: shell, doors, wheels and contact patch from the pose.
    (PD + "Runtime/GtView.cs",
     """        public void Place(DriveModel car, DistrictGround ground, bool headlight, bool blinkLeft, bool blinkRight)
        {
            Quaternion yaw = Quaternion.Euler(0, car.Yaw, 0);
            root.SetPositionAndRotation(new Vector3(car.X, 0, car.Z), yaw);
            Quaternion lean = Quaternion.Euler(car.Pitch, 0, car.Roll);
            Vector3 offset = Vector3.up * car.BodyHeight + Pivot - lean * Pivot;""",
     """        // Geometry follows the presented pose (Tools/RideInterpolation): shell,
        // doors, cockpit, mirrors and wheels. Lamps and instruments read the model.
        public void Place(DriveModel car, in RidePose pose, DistrictGround ground, bool headlight, bool blinkLeft, bool blinkRight)
        {
            float carX = (float)pose.X, carZ = (float)pose.Z;
            Quaternion yaw = Quaternion.Euler(0, pose.Yaw, 0);
            root.SetPositionAndRotation(new Vector3(carX, 0, carZ), yaw);
            Quaternion lean = Quaternion.Euler(pose.Pitch, 0, pose.Roll);
            Vector3 offset = Vector3.up * pose.BodyHeight + Pivot - lean * Pivot;"""),
    (PD + "Runtime/GtView.cs",
     """                Vector3 hub = new Vector3(car.Side(i), car.WheelHeight(i), car.End(i));
                Quaternion steer = Quaternion.AngleAxis(car.WheelSteerAngle(i), Vector3.up);
                wheel[i].SetLocalPositionAndRotation(hub, steer * Quaternion.AngleAxis(car.WheelRollAngle(i), Vector3.right));""",
     """                Vector3 hub = new Vector3(car.Side(i), pose.WheelHeight(i), car.End(i));
                Quaternion steer = Quaternion.AngleAxis(pose.WheelSteerAngle(i), Vector3.up);
                wheel[i].SetLocalPositionAndRotation(hub, steer * Quaternion.AngleAxis(pose.WheelRollAngle(i), Vector3.right));"""),
    (PD + "Runtime/GtView.cs",
     """            float sin = Mathf.Sin(car.Yaw * Mathf.Deg2Rad), cos = Mathf.Cos(car.Yaw * Mathf.Deg2Rad);
            for (int i = 0; i < patch.Length; i++)
            {
                float x = car.X + patch[i].x * cos + patch[i].z * sin;
                float z = car.Z - patch[i].x * sin + patch[i].z * cos;""",
     """            float sin = Mathf.Sin(pose.Yaw * Mathf.Deg2Rad), cos = Mathf.Cos(pose.Yaw * Mathf.Deg2Rad);
            for (int i = 0; i < patch.Length; i++)
            {
                float x = carX + patch[i].x * cos + patch[i].z * sin;
                float z = carZ - patch[i].x * sin + patch[i].z * cos;"""),
    (PD + "Runtime/GtView.cs",
     """                crossover.Place(new CabinReadings(car, headlight, blinkLeft, blinkRight));
            }
            else cabin.Place(car, headlight, blinkLeft, blinkRight);""",
     """                crossover.Place(new CabinReadings(car, pose.SteerAngle, headlight, blinkLeft, blinkRight));
            }
            else cabin.Place(car, pose.SteerAngle, headlight, blinkLeft, blinkRight);"""),
    # ---- DriveCamera: follow the presented pose; speed and vehicle from the model.
    (PD + "Runtime/DriveCamera.cs",
     """        public void Follow(DriveModel car, float dt, bool rear)
        {
            var p = new Vector3(car.X, car.BodyHeight, car.Z);""",
     """        // Position and attitude come from the presented pose; speed from the model.
        public void Follow(DriveModel car, in RidePose pose, float dt, bool rear)
        {
            var p = new Vector3((float)pose.X, pose.BodyHeight, (float)pose.Z);"""),
    (PD + "Runtime/DriveCamera.cs",
     """            heading = Mathf.LerpAngle(heading, car.Yaw, follow);
            height = Mathf.Lerp(height, car.BodyHeight, 1 - Mathf.Exp(-dt * 16));
            pitch = Mathf.Lerp(pitch, car.Pitch, follow);""",
     """            heading = Mathf.LerpAngle(heading, pose.Yaw, follow);
            height = Mathf.Lerp(height, pose.BodyHeight, 1 - Mathf.Exp(-dt * 16));
            pitch = Mathf.Lerp(pitch, pose.Pitch, follow);"""),
    (PD + "Runtime/DriveCamera.cs",
     """                GtCabin.Aim(camera, car, seatLook);""",
     """                GtCabin.Aim(camera, pose, seatLook);"""),
    (PD + "Runtime/DriveCamera.cs",
     """                var lean = Quaternion.Euler(pitch, car.Yaw, car.Roll * .48f);""",
     """                var lean = Quaternion.Euler(pitch, pose.Yaw, pose.Roll * .48f);"""),
    (PD + "Runtime/DriveCamera.cs",
     """            float grade = Mathf.Sin(pitch * Mathf.Deg2Rad) * Vector3.Dot(Direction(car.Yaw), forward);""",
     """            float grade = Mathf.Sin(pitch * Mathf.Deg2Rad) * Vector3.Dot(Direction(pose.Yaw), forward);"""),
    # ---- PragueGame: one presentation for both vehicles.
    (PD + "Runtime/PragueGame.cs",
     """        internal DriveModel Car { get; } = new DriveModel();
""",
     """        internal DriveModel Car { get; } = new DriveModel();
        // Drawn pose of the player vehicle, one 240 Hz tick behind the wall
        // clock (Tools/RideInterpolation). Snap after every restored pose.
        RidePresentation ride;
        RidePresentation Presentation => ride ??= new RidePresentation(Car);
        internal RidePose Ride => Presentation.Pose;
"""),
    (PD + "Runtime/PragueGame.cs",
     """            Car.Reset(p.X, p.Z, p.Yaw);
""",
     """            Car.Reset(p.X, p.Z, p.Yaw);
            Presentation.Snap(Car);
"""),
    (PD + "Runtime/PragueGame.cs",
     """            gt.Place(Car, ground, Lights, false, false);
        }

        internal void UpdatePin()""",
     """            gt.Place(Car, Ride, ground, Lights, false, false);
        }

        internal void UpdatePin()"""),
    (PD + "Runtime/PragueGame.cs",
     """            rig.Follow(Car, dt, Held(KeyCode.B));""",
     """            rig.Follow(Car, Ride, dt, Held(KeyCode.B));"""),
    (PD + "Runtime/PragueGame.cs",
     """                CloseGt();
                gt.SetOccupied(true);
                rig.Snap(Car);
                waitForRelease = movingKeyHeld;""",
     """                CloseGt();
                gt.SetOccupied(true);
                Presentation.Snap(Car); // nothing stepped the car while on foot
                rig.Snap(Car);
                waitForRelease = movingKeyHeld;"""),
    (PD + "Runtime/PragueGame.cs",
     """                signals = default;
                gt.SetSeat(false);
                gt.SetOccupied(false);
                if (gt.HasDoors && walk.TryGetGtDoor(out bool right, out float room, out _))
                    door.StepOut(right, room);
                gt.Place(Car, ground, Lights, false, false);""",
     """                // TryExit parked the car: Park reset the ride height, pitch,
                // roll and tyre contacts. Draw that, not the settling pose.
                Presentation.Snap(Car);
                signals = default;
                gt.SetSeat(false);
                gt.SetOccupied(false);
                if (gt.HasDoors && walk.TryGetGtDoor(out bool right, out float room, out _))
                    door.StepOut(right, room);
                gt.Place(Car, Ride, ground, Lights, false, false);"""),
    (PD + "Runtime/PragueGame.cs",
     """            if (!Car.TrySwitchVehicle()) return false;
""",
     """            if (!Car.TrySwitchVehicle()) return false;
            Presentation.Snap(Car); // new body, wheels and parked ride: never blend across
"""),
    (PD + "Runtime/PragueGame.cs",
     """            rig.Snap(Car);
            gt.Place(Car, ground, Lights, false, false);
            Follow(0);""",
     """            rig.Snap(Car);
            gt.Place(Car, Ride, ground, Lights, false, false);
            Follow(0);"""),
    (PD + "Runtime/PragueGame.cs",
     """                Car.Step(dt, throttle, brake, controls.Steer, handbrake, Manoeuvring);
""",
     """                Car.Step(dt, throttle, brake, controls.Steer, handbrake, Manoeuvring);
                Presentation.Advance(Car, dt);
"""),
    (PD + "Runtime/PragueGame.cs",
     """            gt.Place(Car, ground, Lights, LeftBlink, RightBlink);""",
     """            gt.Place(Car, Ride, ground, Lights, LeftBlink, RightBlink);"""),
]

# Geometry readings that must come from the pose inside these methods.
MODEL_GEOMETRY = re.compile(r"\bcar\.(X|Z|Yaw|Pitch|Roll|BodyHeight|SteerAngle|WheelHeight|WheelSteerAngle|WheelRollAngle)\b")
POSE_ONLY = [
    (PD + "Runtime/GtView.cs", "public void Place(DriveModel car, in RidePose pose"),
    (PD + "Cabin/GtCabin.cs", "public static void Aim(Camera camera, in RidePose pose"),
    (PD + "Runtime/DriveCamera.cs", "public void Follow(DriveModel car, in RidePose pose"),
]
RESTORES = [r"Car\.Reset\(", r"walk\.TryExit\(Car\)", r"Car\.TrySwitchVehicle\(\)"]


def method_body(text: str, signature: str) -> str:
    start = text.index(signature)
    open_at = text.index("{", start)
    depth, i = 0, open_at
    while True:
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[open_at:i + 1]
        i += 1


def patched() -> dict:
    files = {}
    for path, old, new in HOOKS:
        text = files.get(path)
        if text is None:
            text = (ROOT / path).read_text(encoding="utf-8")
            files.setdefault("__orig__" + path, text)
        n = text.count(old)
        if n != 1:
            sys.exit(f"hook target found {n} times in {path}, expected once:\n{old.splitlines()[0]}")
        files[path] = text.replace(old, new)
    return files


def diff(files: dict) -> str:
    out = []
    for path in sorted(p for p in files if not p.startswith("__orig__")):
        a = files["__orig__" + path].splitlines(keepends=True)
        b = files[path].splitlines(keepends=True)
        body = list(difflib.unified_diff(a, b, "a/" + path, "b/" + path, n=3))
        out.append(f"diff --git a/{path} b/{path}\n")
        # Blank context lines are written empty: no trailing whitespace.
        out.extend(line.rstrip(" \t\n") + "\n" for line in body)
    return "".join(out)


def rules(files: dict, text: str, methods=POSE_ONLY, restores=RESTORES) -> list:
    problems = []
    for n, line in enumerate(text.splitlines(), 1):
        if line != line.rstrip():
            problems.append(f"hooks.diff:{n} ends in whitespace")
    for path, signature in methods:
        body = method_body(files[path], signature)
        for m in MODEL_GEOMETRY.finditer(body):
            problems.append(f"{path}: {signature.split('(')[0].split()[-1]} reads car.{m.group(1)} from the model")
    game = files[PD + "Runtime/PragueGame.cs"]
    for pattern in restores:
        for m in re.finditer(pattern, game):
            window = game[m.end():m.end() + 600]
            if "Presentation.Snap(Car)" not in window:
                problems.append(f"PragueGame.cs: no Presentation.Snap after {pattern}")
    if game.count("Presentation.Advance(Car, dt)") != 1:
        problems.append("PragueGame.cs: Presentation.Advance must follow Car.Step exactly once")
    unhooked = re.findall(r"gt\.Place\(Car, ground", game) + re.findall(r"rig\.Follow\(Car, dt", game)
    if unhooked:
        problems.append(f"PragueGame.cs: {len(unhooked)} Place/Follow calls still read the model")
    return problems


def git_apply_check(text: str) -> str:
    try:
        r = subprocess.run(["git", "apply", "--check", "-"], input=text.encode(), cwd=ROOT,
                           capture_output=True)
    except FileNotFoundError:
        return "git not found: apply check skipped"
    return "" if r.returncode == 0 else r.stderr.decode()


def check_runtime():
    methods = POSE_ONLY + [
        (PD + "Runtime/DriveCamera.cs", "public void Snap(in RidePose pose"),
        (PD + "Runtime/DriveCamera.cs", "public void Opening(in RidePose pose"),
        (PD + "Runtime/PhotoMode.cs", "public void Begin(in RidePose pose"),
        (PD + "Atmosphere/PragueAtmosphere.cs", "internal void UpdateLights(Vector3 camera, in RidePose pose"),
        (PD + "Atmosphere/StreetShower.cs", "internal void Sync(Camera lens, DriveModel car, in RidePose pose"),
        (PD + "Skids/View/GtSkids.cs", "internal bool Step(DriveModel car, in RidePose pose"),
        (PD + "Skids/View/GtSkids.cs", "Vector3 Patch(DriveModel car, in RidePose pose"),
    ]
    paths = {p for p, _ in methods} | {PD + "Runtime/PragueGame.cs"}
    files = {p: (ROOT / p).read_text(encoding="utf-8") for p in paths}
    problems = rules(files, "", methods, RESTORES + [r"walk\.TryEnter\(\)"])
    game = files[PD + "Runtime/PragueGame.cs"]
    if game.count("Car.Step(") != 1 or not re.search(r"Car\.Step\(dt,[^;]+;\s*Presentation\.Advance\(Car, dt\);", game):
        problems.append("Advance must immediately follow the single simulation step")
    for call in ("gt.Place(Car, Ride,", "rig.Follow(Car, Ride,", "rig.Cycle(Ride)", "photo.Begin(Ride,",
                 "UpdateLights(lens.transform.position, Ride,", "Sync(lens, Car, Ride,", "skids.Step(Car, Ride,",
                 "GlassRain(rain, sight.Overhangs, Ride)", "WheelCover(sight.Overhangs, Car)"):
        if call not in game:
            problems.append("PragueGame.cs: expected " + call)
    if (HERE / "RidePresentation.cs").exists() or not (ROOT / PD / "Simulation/RidePresentation.cs").is_file():
        problems.append("Keep a single RidePresentation.cs under Assets/PragueDrive/Simulation")
    if problems:
        sys.exit("\n".join(problems))
    print(f"Production presentation verified in {len(paths)} files, one Advance per Step, snap after every restore")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=pathlib.Path, help="Reproduce the original proposal on a pre-integration tree")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.source is None:
        check_runtime()
        sys.exit(0)
    ROOT = args.source.resolve()
    files = patched()
    text = diff(files)
    problems = rules(files, text)
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            problems.append("hooks.diff is stale: run python3 make_hooks.py")
        failed = git_apply_check(text)
        if failed:
            problems.append("git apply --check failed: " + failed)
        if problems:
            sys.exit("\n".join(problems))
        print(f"hooks.diff current: {len(HOOKS)} hooks in {sum(1 for p in files if not p.startswith('__orig__'))} files, "
              "applies cleanly, no trailing whitespace, pose-only geometry, snap after every restore")
    else:
        if problems:
            sys.exit("\n".join(problems))
        OUT.write_text(text, encoding="utf-8")
        print(f"wrote {OUT}")
