using System;
using System.Collections.Generic;
using System.IO;
using System.Numerics;
using System.Runtime.InteropServices;
using System.Text.Json;
using PragueDrive;

static class Program
{
    static void Check(bool pass, string explanation)
    {
        if (!pass) throw new InvalidDataException(explanation);
    }

    static void RunCar()
    {
        var car = new DriveModel();
        car.SetEnvironment((x, z) => new DriveSurface(0));
        var idle = new CabinReadings(car, false, false, false);
        Check(idle.Wheel == 0 && idle.Speed == 132 && idle.Gear == 1, "Stationary GT");
        Check(Math.Abs(idle.Tach - 98.057f) < .01f, "900 rpm idle");
        Check(!idle.Left && !idle.Right && !idle.Lights && !idle.Brake, "Off state");
        foreach (int side in new[] { -1, 1 })
        {
            car.Reset();
            for (int i = 0; i < 60; i++) car.Step(1/60f, 0, 0, side, false);
            var lockStop = new CabinReadings(car, true, side < 0, side > 0);
            Check(lockStop.Wheel * side < -430 && lockStop.Wheel * side > -440, "Steering ratio or sign");
            Check(lockStop.Lights && lockStop.Left == (side < 0) && lockStop.Right == (side > 0), "Tell-tales");
        }
        car.Reset();
        var gears = new HashSet<int>();
        for (int i = 0; i < 540; i++)
        {
            car.Step(1/60f, 1, 0, 0, false);
            var reading = new CabinReadings(car, false, false, false);
            gears.Add(reading.Gear);
            Check(Math.Abs((132 - reading.Speed) / 1.65f - car.Kph) < .01f, "Speed scale");
            Check(Math.Abs((132 - reading.Tach) * 7000 / 264 - car.Rpm) < .1f, "Tach scale");
            Check(reading.Oil <= idle.Oil && reading.Oil >= -99f, "Oil pressure or relief valve");
        }
        Check(gears.SetEquals(new[] { 1, 2, 3, 4 }), "Forward gears");
        car.Step(.08f, 0, 1, 0, false);
        var braking = new CabinReadings(car, false, true, true);
        Check(braking.Brake && braking.Left && braking.Right, "Brake and hazard lamps");
        for (int i = 0; i < 360; i++) car.Step(1/60f, 0, 1, 0, false);
        var reverse = new CabinReadings(car, false, false, false);
        Check(reverse.Gear == 0 && car.Speed < 0 && reverse.Speed < 132 && !reverse.Brake, "Reverse");
        Console.WriteLine("PASS  GT wheel, km/h, rpm, simulated oil pressure, five gears and four lamps");
    }

    static void RunCrossover()
    {
        var car = new DriveModel();
        car.SetEnvironment((x, z) => new DriveSurface(0));
        Check(car.TrySwitchVehicle() && car.IsCrossover, "Failed to select the crossover");
        var idle = new CabinReadings(car, false, false, false);
        Check(idle.CrossoverSpeed == 132f && idle.Speed == 132f && idle.Gear == 1, "Crossover idle");
        foreach (var point in new[] { (0f, 132f), (30f, 66f), (50f, 22f), (88.2f, -62.04f),
                                     (120f, -132f), (131f, -132f) })
            Check(Math.Abs(CabinReadings.CrossoverSpeedAngle(point.Item1) - point.Item2) < .01f,
                  $"Crossover scale at {point.Item1} km/h");

        var gears = new HashSet<int>();
        for (int i = 0; i < 1800; i++)
        {
            car.Step(1f / 60, 1, 0, 0, false);
            var reading = new CabinReadings(car, true, i % 2 == 0, i % 2 != 0);
            gears.Add(reading.Gear);
            Check(Math.Abs((132f - reading.CrossoverSpeed) / 2.2f - car.Kph) < .001f, "Crossover reported speed");
            Check(Math.Abs((132f - reading.Speed) / 1.65f - car.Kph) < .001f, "Shared GT scale changed");
            Check(reading.Lights && reading.Left != reading.Right && !reading.Brake, "Crossover steady telltales");
        }
        Check(car.Kph <= 88.201f && car.Kph > 75f, "Flat-road speed outside the crossover operating range");
        float flatSpeed = car.Kph;
        Check(gears.SetEquals(new[] { 1, 2, 3, 4 }), "Crossover forward gears");
        Check(!car.TrySwitchVehicle() && car.IsCrossover, "Vehicle switched in motion");
        car.Step(.1f, 0, 1, 0, false);
        var braking = new CabinReadings(car, false, true, true);
        Check(braking.Brake && braking.Left && braking.Right && !braking.Lights, "Crossover brake and hazards");
        car.Park();
        for (int i = 0; i < 420; ++i) car.Step(1f / 60, 0, 1, 0, false);
        var reversing = new CabinReadings(car, false, false, false);
        Check(reversing.Gear == 0 && car.Speed < 0 && Math.Abs(car.Kph - 25.2f) < .02f &&
              Math.Abs(reversing.CrossoverSpeed - 76.56f) < .05f, "Reverse magnitude and R position");
        car.Park();
        Check(car.TrySwitchVehicle() && !car.IsCrossover, "Failed to restore GT");
        var restored = new CabinReadings(car, false, false, false);
        Check(restored.Gear == 1 && restored.Speed == 132f && restored.CrossoverSpeed == 132f &&
              !restored.Brake && !restored.Lights, "Instrument state survived a swap");
        Console.WriteLine($"PASS  crossover calibration, flat-road speed {flatSpeed:F2} km/h, reverse cap, four gears, lamps and swap");
    }

    static void CheckLook()
    {
        const float wide = 16f / 9;
        foreach (float aspect in new[] { 4f/3, wide, 21f/9, 32f/9 })
        {
            var look = new CabinLook();
            look.Step(.01f, true, 220, 125, 1920, aspect);
            Check(look.Yaw == 0 && look.Pitch == 0, "Picked up stale mouse position");
            look.Step(.01f, true, 2000, 1200, 1920, aspect);
            float limit = look.Yaw;
            Check(limit >= 22 && limit <= 40 && look.Pitch == -8, "Up/right range");
            Check(aspect > wide || limit >= 39.5f, "Insufficient side view");
            // At the widest horizontal ray, stay ahead of the rear of the
            // door trim even with the view tipped toward the instruments.
            double halfWidth = aspect * Math.Tan(34 * Math.PI / 180);
            double pitch = 13 * Math.PI / 180;
            double forward = Math.Cos(pitch) - Math.Sin(pitch) * Math.Tan(34 * Math.PI / 180);
            Check(limit + Math.Atan2(halfWidth, forward) * 180 / Math.PI < 96, "Door edge visible");
            look.CancelDrag();
            look.Step(0, true, -1000, -500, 1920, aspect);
            Check(look.Yaw == limit && look.Pitch == -8, "Pointer moved behind map, photo or rear view");
            look.Step(.01f, true, -3000, -1500, 1920, aspect);
            Check(look.Yaw == -limit && look.Pitch == 5, "Down/left range");
            look.Step(0, false, 0, 0, 1920, aspect);
            Check(look.Yaw == -limit && look.Pitch == 5, "Resumed with a jump");
            foreach (int steps in new[] { 6, 24, 72 })
            {
                var returning = look;
                for (int i = 1; i <= steps; i++)
                {
                    float yaw = returning.Yaw, pitchOffset = returning.Pitch;
                    returning.Step(.48f / steps, false, 0, 0, 1920, aspect);
                    Check(returning.Yaw >= yaw && returning.Yaw <= 0 &&
                          returning.Pitch <= pitchOffset && returning.Pitch >= 0, "Return overshoot");
                    if (i == steps / 2)
                    {
                        Check(Math.Abs(returning.Yaw + limit * .5f) < .001, "Frame-dependent return");
                        var interrupted = returning;
                        interrupted.Step(.01f, true, 1200, 300, 1920, aspect);
                        Check(interrupted.Yaw == returning.Yaw, "New drag jumped during return");
                    }
                }
                returning.Step(.01f, false, 0, 0, 1920, aspect);
                Check(returning.Yaw == 0 && returning.Pitch == 0, "Seat never settled");
            }
        }
        Console.WriteLine("PASS  seat look limits, interrupted drags and return across aspect ratios and frame rates");
    }

    static void CheckGlassTiming()
    {
        // The shader reconstructs the blade from timestamps. Sampling the
        // visual sweep directly would miss a complete stroke in chase view.
        foreach (int fps in new[] { 10, 30, 60, 75, 120, 144, 165, 240 })
        {
            var glass = new WiperDrive();
            float prior = -1000;
            int count = 0;
            for (int i = 0; i <= 48 * fps; ++i)
            {
                float time = (float)i / fps;
                float speed = i < 20 * fps ? 6 : i < 30 * fps ? -12 : 48;
                float amount = i < 11 * fps ? .15f : i < 16 * fps ? 0 : 1;
                glass.Step(amount, time, speed);
                if (glass.StrokeStart != prior)
                {
                    Check(glass.PreviousStroke == prior && glass.StrokeStart > prior,
                          "Lost previous blade stroke");
                    prior = glass.StrokeStart;
                    ++count;
                }
                float phase = Math.Clamp((time - prior) / WiperDrive.Stroke, 0, 1);
                float predicted = .5f - .5f * MathF.Cos(2 * MathF.PI * phase);
                Check(MathF.Abs(predicted - glass.Sweep) < .000035f, "Shader and mechanical wiper disagree");
                Check(glass.AirSpeed == MathF.Abs(speed), "Creep needs positive airspeed in reverse");
                Check(glass.Creep >= 0 && glass.Creep < WiperDrive.CreepWrap, "Drift exceeded the repeat period");
                if (i < 20 * fps) Check(glass.Creep == 0, "Water drifted below the starting speed");
                float frozen = glass.Creep;
                glass.Step(amount, time, speed);
                Check(glass.Creep == frozen && glass.StrokeStart == prior, "Windscreen advanced during pause");
            }
            float expected = ((10 * 4 + (18 + 1f / fps) * 40) * WiperDrive.CreepRate) % WiperDrive.CreepWrap;
            Check(MathF.Abs(glass.Creep - expected) < .0002f && count >= 28, "Unexpected wiper timing or drift");
            glass.Step(0, 0, 0);
            Check(glass.StrokeStart == -1000 && glass.PreviousStroke == -1000 && glass.Creep == 0 &&
                  glass.Sweep == 0 && glass.SignedSpeed == 0, "Wiper history survived a new clock");
        }
        Console.WriteLine("PASS  Wet glass timestamps, drift, reverse, wrap and pause at 10–240 Hz");
    }

    static void CheckWipers()
    {
        foreach (int fps in new[] { 15, 30, 60, 120, 144 })
        {
            var drive = new WiperDrive();
            var intermittent = new WiperDrive();
            int fast = 0, slow = 0;
            for (int i = 0; i < fps * 12; ++i)
            {
                float t = (float)i / fps;
                float last = drive.Sweep;
                float before = intermittent.Sweep;
                drive.Step(1, t);
                intermittent.Step(.1f, t);
                Check(drive.Sweep >= 0 && drive.Sweep <= 1, "Wiper overrun");
                Check(Math.Abs(last - drive.Sweep) <= 2.67f / fps, "Wiper skipped");
                Check(drive.Low <= last && drive.High >= last &&
                      drive.Low <= drive.Sweep && drive.High >= drive.Sweep, "Uncleared interval");
                if (drive.Sweep == 0 && last > 0) ++fast;
                if (intermittent.Sweep == 0 && before > 0) ++slow;
                float frozen = drive.Sweep;
                drive.Step(1, t);
                Check(drive.Sweep == frozen, "Moved during pause");
                drive.Presented();
            }
            Check(fast == 9 && slow == 4, "Wiper cadence");
            for (int i = 0; i <= 2 * fps; ++i) drive.Step(0, 12 + (float)i / fps);
            Check(drive.Sweep == 0, "Failed to park when dry");
        }
        CheckGlassTiming();
        var hidden = new WiperDrive();
        for (int i = 0; i < 21; ++i) hidden.Step(1, i / 17f);
        Check(hidden.Low == 0 && hidden.High == 1, "Missed a sweep during a rear glance");
        Check(WiperDrive.Contact(true, -.361f, .465f) < 1 &&
              WiperDrive.Contact(true, -.361f, .765f) > 1, "Driver's sightline and unswept border");
        Console.WriteLine("PASS  wiper cadence, pause, parking and cleared arcs at 15–144 Hz");
    }

    static void CheckWiperPart(string name, ReadOnlySpan<Vector3> vertices)
    {
        bool driver = name.EndsWith("L"), blade = name.StartsWith("blade");
        for (int i = 0; i <= 100; ++i)
        {
            var arm = new WiperDrive.Arm(driver, i / 100f);
            var position = blade ? arm.Hinge : arm.Pivot;
            var rotation = blade ? arm.Blade : arm.Spindle;
            var pin = arm.Pivot + Vector3.Transform(.340f * Vector3.UnitY, arm.Spindle);
            Check(Vector3.Distance(pin, arm.Hinge) < .001f, "Loose blade hinge");
            foreach (var vertex in vertices)
            {
                var point = position + Vector3.Transform(vertex, rotation);
                var relative = point - new Vector3(0, .801f, .985f);
                float s = Vector3.Dot(relative, WiperDrive.Up);
                float gap = Vector3.Dot(point - WiperDrive.Pane(point.X, s), WiperDrive.Out);
                Check(point.Y > .81f && point.Y < 1.22f && point.Z > .44f, "Wiper outside screen");
                Check(Math.Abs(point.X) + .17f * s < .726f, "Wiper against pillar");
                Check(gap > -.0035f && gap < .028f, "Wiper off glass");
                if (blade && Math.Abs(vertex.X) < .001f && vertex.Z < .0005f)
                    Check(Math.Abs(gap) < .0035f, "Rubber lip lost contact");
            }
        }
    }

    static void CheckCrossoverPresentation(string resources, JsonSerializerOptions fields)
    {
        var root = new UnityEngine.GameObject("Crossover").transform;
        MeshPack.Read(File.ReadAllBytes(Path.Combine(resources, "Car", "Crossover.bytes")),
            json => JsonSerializer.Deserialize<MeshPack.Manifest>(json, fields), mesh =>
        {
            var item = mesh.Info;
            var part = root.Find(item.part);
            if (part == null)
            {
                part = new UnityEngine.GameObject(item.part).transform;
                part.SetParent(root, false);
            }
            var material = new UnityEngine.GameObject(item.name);
            material.transform.SetParent(part, false);
            material.AddComponent<UnityEngine.MeshRenderer>();
        });
        var body = root.Find("body");
        var cabin = new CrossoverCabin(root, body);
        var eye = CrossoverCabin.Eye;
        Check(eye.x == ReverseMirrorShape.Eye.X && eye.y == ReverseMirrorShape.Eye.Y && eye.z == ReverseMirrorShape.Eye.Z,
              "The seated eye and the crossover mirror calibration differ");
        var scale = body.Find("clusterScale").GetComponentInChildren<UnityEngine.MeshRenderer>();
        int key = UnityEngine.Shader.PropertyToID("_BaseColor");
        bool Showing(string part) => body.Find(part).gameObject.activeSelf;
        var car = new DriveModel();
        Check(car.TrySwitchVehicle(), "Crossover presentation fixture");
        cabin.Place(new CabinReadings(car, false, false, false));
        Check(Showing("gear1") && !Showing("gearR") && !Showing("telltaleL") &&
              !Showing("telltaleLights") && scale.Block.GetVector(key).x == .70f, "Unlit cluster on entry");
        cabin.Place(new CabinReadings(car, true, true, false));
        Check(Showing("gear1") && Showing("telltaleL") && !Showing("telltaleR") &&
              Showing("telltaleLights") && scale.Block.GetVector(key).x == 1f, "Headlights and left signal");
        car.Step(.1f, 0, 1, 0, false);
        cabin.Place(new CabinReadings(car, true, true, true));
        Check(Showing("telltaleL") && Showing("telltaleR") && Showing("telltaleBrake"), "Brake and hazards");
        for (int i = 0; i < 200; ++i) car.Step(1f / 60, 0, 1, 0, false);
        cabin.Place(new CabinReadings(car, false, false, false));
        Check(Showing("gearR") && !Showing("gear1") && !Showing("telltaleL") &&
              !Showing("telltaleBrake") && !Showing("telltaleLights") &&
              scale.Block.GetVector(key).x == .70f, "Reverse cluster after releasing lights and brake");
        cabin.SetSeat(true);
        cabin.SetRain(1f, 10f, 0f, true);
        Check(body.Find("wetScreen/Glass").GetComponent<UnityEngine.MeshRenderer>().enabled &&
              !body.Find("Glass").GetComponent<UnityEngine.MeshRenderer>().enabled && Showing("gearR"), "Rain while seated");
        Check(body.Find("cabin/rearMirror/glass") != null, "Crossover mirror fitted to the baked cabin");
        cabin.SetSeat(false);
        Check(!body.Find("wetScreen/Glass").GetComponent<UnityEngine.MeshRenderer>().enabled &&
              body.Find("Glass").GetComponent<UnityEngine.MeshRenderer>().enabled, "Rain renderer reset on exit");
        Console.WriteLine("PASS  loaded crossover cluster, dim and lit scale, mutually exclusive gears, rain and exit");
    }

    static void CheckArt()
    {
        var root = new DirectoryInfo(AppContext.BaseDirectory);
        while (root != null && !Directory.Exists(Path.Combine(root.FullName, "Assets", "PragueDrive")))
            root = root.Parent;
        if (root == null) throw new DirectoryNotFoundException("Unity project");
        string resources = Path.Combine(root.FullName, "Assets", "PragueDrive", "Resources");
        var fields = new JsonSerializerOptions { IncludeFields = true };
        CheckCrossoverPresentation(resources, fields);
        ExteriorDriverFixture.Run(resources, fields);
        var parts = new HashSet<string>();
        var channels = new HashSet<string>();
        MeshPack.Read(File.ReadAllBytes(Path.Combine(resources, "Cabin", "Cockpit.bytes")),
            json => JsonSerializer.Deserialize<MeshPack.Manifest>(json, fields), mesh =>
        {
            var item = mesh.Info;
            parts.Add(item.part);
            Check(channels.Add(item.part + "/" + item.name), "Duplicate part and finish");
            if (item.texture.Length > 0)
                Check(File.Exists(Path.Combine(resources, item.texture + ".png")), item.texture);
            foreach (float uv in mesh.UVs) Check(uv >= 0 && uv <= 1, "Unclamped transfers");
            if (item.part == "spindleL" || item.part == "spindleR" ||
                item.part == "bladeL" || item.part == "bladeR")
            {
                Check(item.mode == "solid" && item.name == "ebonite", "Wiper material");
                CheckWiperPart(item.part, MemoryMarshal.Cast<float, Vector3>(mesh.Positions));
            }
            if (item.part == "rearGlass")
            {
                Check(item.name == "chrome" && item.hasUV && item.texture.Length == 0, "Static mirror fallback");
                var points = MemoryMarshal.Cast<float, Vector3>(mesh.Positions);
                var uv = MemoryMarshal.Cast<float, Vector2>(mesh.UVs);
                float unit = MathF.PI / 180;
                var pose = Quaternion.CreateFromAxisAngle(Vector3.UnitX, -8*unit)
                         * Quaternion.CreateFromAxisAngle(Vector3.UnitY, 19*unit);
                var centre = new Vector3(-.057f, 1.222f, .334f);
                for (int i = 0; i < points.Length; i++)
                {
                    var p = Vector3.Transform(points[i] - centre, Quaternion.Inverse(pose));
                    var expected = new Vector2(.5f - p.X/.207f, .5f + p.Y/.055f);
                    Check(Vector2.Distance(uv[i], expected) < .00001f, "Mirror orientation or crop");
                }
            }
            if (item.part == "speed" || item.part == "oil" || item.part == "tach")
            {
                float reach = 0;
                foreach (var v in MemoryMarshal.Cast<float, Vector3>(mesh.Positions))
                {
                    Check(Math.Abs(v.X) < .004 && Math.Abs(v.Z) < .002, "Off-centre spindle");
                    reach = Math.Max(reach, v.Y);
                }
                Check(Math.Abs(reach - (item.part == "oil" ? .0378f : .0648f)) < .001, "Needle length");
            }
            if (item.part == "wheel" && item.name == "wood")
                foreach (var v in MemoryMarshal.Cast<float, Vector3>(mesh.Positions))
                    Check(Math.Abs(new Vector2(v.X, v.Y).Length() - .176f) < .016, "Rim centre or thickness");
        });
        Check(parts.SetEquals(new[] { "fixed", "rearGlass", "wheel", "tach", "speed", "oil", "left", "right", "brake",
                                     "spindleL", "spindleR", "bladeL", "bladeR", "lights", "gear0", "gear1", "gear2", "gear3", "gear4" }), "Incomplete cockpit");
        Check(channels.Contains("fixed/paint") && channels.Contains("fixed/lens"), "Missing bonnet or glass");
        MeshPack.Read(File.ReadAllBytes(Path.Combine(resources, "Car", "Vltava.bytes")),
            json => JsonSerializer.Deserialize<MeshPack.Manifest>(json, fields), mesh =>
        {
            if (mesh.Info.part == "shadow" || mesh.Info.part.StartsWith("wheel") ||
                mesh.Info.part.StartsWith("caliper")) return;
            float tilt = MathF.PI * 3.5f / 180;
            var direction = new Vector3(0, -MathF.Sin(tilt), -MathF.Cos(tilt));
            var origin = new Vector3(-.057f, 1.222f, .334f);
            foreach (var vertex in MemoryMarshal.Cast<float, Vector3>(mesh.Positions))
                Check(Vector3.Dot(vertex - origin, direction) < 2.56f, "GT rear overhang reaches beyond the recorded mirror baseline");
        });
        Console.WriteLine("PASS  cockpit pivots, static mirror fallback, UV orientation and rear body clearance");
    }

    static void Main()
    {
        RunCar();
        RunCrossover();
        CheckWipers();
        CheckArt();
        CheckLook();
        MirrorFixture.Run();
    }
}
