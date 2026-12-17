using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Numerics;
using PragueDrive;
using static System.MathF;

// The controller only supplies steering and pedal commands to the selected car.
// The car receives no position corrections or knowledge of the route.
sealed partial class RouteCheck
{
    readonly struct Point
    {
        public readonly Vector2 Position;
        public readonly float S, Height;
        public readonly string Street;
        public Point(float s, Vector2 position, float height, string street)
        {
            S = s;
            Position = position;
            Height = height;
            Street = street;
        }
    }

    readonly List<Point> path = new List<Point>();
    readonly List<(float s, float speed)> corners = new List<(float, float)>();
    readonly List<(float s, Vector2 entry, Vector2 exit, float turn, float tangent)> sharp = new();
    float Length => path[^1].S;

    static VehicleBody body;

    static DriveModel NewCar(float wetness = 0)
    {
        var car = new DriveModel { Wetness = wetness };
        if (body == VehicleBody.Crossover) Check(car.TrySwitchVehicle() && car.IsCrossover, "Cannot select crossover");
        if (body == VehicleBody.Saloon) Check(car.TrySwitchVehicle(body) && car.IsSaloon, "Cannot select saloon");
        return car;
    }

    static int Main(string[] args)
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        var district = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
        Console.WriteLine($"District loaded with {district.TriangleCount} ground triangles and {district.Obstacles.Length} obstacles");
        if (district.Obstacles.Length < 1000) throw new Exception("Missing house walls");
        string tracePath = null;
        bool wet = false;
        for (int i = 0; i < args.Length; i++)
        {
            if (args[i] == "--wet" && !wet) wet = true;
            else if (args[i] == "--crossover" && body == VehicleBody.Gt) body = VehicleBody.Crossover;
            else if (args[i] == "--saloon" && body == VehicleBody.Gt) body = VehicleBody.Saloon;
            else if (args[i] == "--trace" && tracePath == null && i + 1 < args.Length && !args[i + 1].StartsWith("--"))
                tracePath = args[++i];
            else
            {
                Console.Error.WriteLine("Usage: Route [--crossover|--saloon] [--wet] [--trace <output.csv>]");
                return 2;
            }
        }
        Console.WriteLine(body == VehicleBody.Gt ? "Vltava GT" : body.ToString());
        using var trace = tracePath == null ? null : new StreamWriter(tracePath);
        if (trace != null) trace.WriteLine(TraceHeader);
        foreach (bool reverse in new[] { false, true })
        {
            var route = new RouteCheck(district, reverse, wet);
            if (!reverse)
            {
                route.Navigation();
                route.Pavement(39f);
                route.Turn(1271f, 3.6f, false);
                route.Turn(route.Length - 8f, 1.5f, true);
            }
            else route.NaKonvarceReturn();
            foreach (int hz in new[] { 15, 30, 60, 120 })
                route.Drive(hz, reverse, hz == 60 ? trace : null);
            route.Drive(60, reverse, null, true);
            // Two of 61 initial steering phases hit parked cars at return
            // stations 597 and 861 m when aiming only at the centre line.
            // Keep the 100 ms key holds, full drive and all contact checks.
            if (reverse)
            {
                route.Drive(60, reverse, null, true, -13f / 61);
                route.Drive(60, reverse, null, true, -12f / 61);
            }
        }
        DriveToPin(district, wet, viaKroupova: false);
        float branchTraffic = DriveToPin(district, wet, viaKroupova: true);
        if (branchTraffic >= 20)
        {
            // A lane car can be offstage during the turn. Give it a second
            // departure phase and repeat the full drive and safety checks.
            float secondPass = DriveToPin(district, wet, viaKroupova: true, departureHold: 9);
            Check(secondPass < 20, $"Kroupova traffic stayed beyond 20 m on both drives ({branchTraffic:F1}, {secondPass:F1})");
        }
        if (wet) Console.WriteLine("PASS  Full shower, route both ways with analogue and keyboard inputs, turns and pavement");
        return 0;
    }

    readonly List<(float s, DriveObstacle box, Vector2 bias)> bays = new();
    readonly DistrictGround district;
    readonly float wetness;

    RouteCheck(DistrictGround district, bool reverse, bool wet, FreeDriveMap detourMap = null)
    {
        this.district = district;
        wetness = wet ? 1 : 0;
        var lines = File.ReadAllLines(Path.Combine(AppContext.BaseDirectory, "Route.csv"));
        if (lines[0] != "s,x,y,z,street") throw new Exception("Unexpected route header");
        float length = float.Parse(lines[^1].Split(',')[0]);
        for (int i = 1; i < lines.Length; ++i)
        {
            var values = lines[reverse ? lines.Length - i : i].Split(',');
            float s = float.Parse(values[0]), x = float.Parse(values[1]);
            float y = float.Parse(values[2]), z = float.Parse(values[3]);
            var p = new Point(reverse ? length - s : s, new Vector2(x, z), y, values[4]);
            if (i > 1 && (p.S <= Length || p.Position == path[^1].Position))
                throw new Exception($"Discontinuous route at line {i + 1}");
            path.Add(p);
        }
        if (Length < 3100 || Abs(path[0].Height - path[^1].Height) < 80f)
            throw new Exception("Missing road or elevation data");
        if (detourMap != null) TakeKroupova(detourMap);
        // Look ahead through the route for bends. Allow time to brake before a junction.
        for (int i = 1; i < path.Count - 1; ++i)
        {
            var a = Vector2.Normalize(path[i].Position - path[i-1].Position);
            var b = Vector2.Normalize(path[i+1].Position - path[i].Position);
            float angle = Acos(Clamp(Vector2.Dot(a, b), -1f, 1f));
            if (angle > .07f) corners.Add((path[i].S, Max(2.6f, Sqrt(13f / angle))));
            if (body == VehicleBody.Saloon && angle > 65 * PI / 180)
            {
                float s = path[i].S;
                var entry = Vector2.Normalize(At(s) - At(s - 6));
                var exit = Vector2.Normalize(At(s + 6) - At(s));
                float turn = Sign(entry.Y * exit.X - entry.X * exit.Y);
                float sweep = Acos(Clamp(Vector2.Dot(entry, exit), -1, 1));
                sharp.Add((s, entry, exit, turn, Tan(sweep * .5f)));
            }
        }

        // The gold line can pass within half a metre of a parked car once
        // the GT's width is included. Plan a small steering correction on
        // the approach, using the full projected width of each nearby box.
        foreach (var box in district.Obstacles)
        {
            var centre = new Vector2(box.X, box.Z);
            var (s, distance, _) = Locate(centre);
            if (distance > box.HalfWidth + box.HalfLength + DriveModel.HalfWidth + .5f) continue;
            var along = Vector2.Normalize(At(s + 1) - At(s - 1));
            var right = new Vector2(along.Y, -along.X);
            var axis = new Vector2(box.S, box.C);
            float width = box.HalfWidth * Abs(Vector2.Dot(axis, along))
                        + box.HalfLength * Abs(Vector2.Dot(axis, right));
            float room = distance - width - DriveModel.HalfWidth;
            if (room >= .5f) continue;
            float side = Sign(Vector2.Dot(centre - At(s), right));
            bays.Add((s, box, -side * right * Min(.5f, .82f - room)));
        }
    }

    Vector2 Aim(float s)
    {
        var aim = At(s);
        foreach (var bay in bays)
        {
            // Ease out and back over 15 metres each side of the passing zone.
            float t = Clamp((22 - Abs(s - bay.s)) / 15, 0, 1);
            aim += bay.bias * (t * t * (3 - 2 * t));
        }
        return aim;
    }

    // Project the entire car onto each parked car's axes. The larger
    // separation is a conservative lower bound on clearance.
    float Clearance(Vector2 centre, Vector2 forward, float halfLength)
    {
        float nearest = float.PositiveInfinity;
        foreach (var bay in bays)
        {
            var b = bay.box;
            var delta = centre - new Vector2(b.X, b.Z);
            var along = new Vector2(b.S, b.C);
            var right = new Vector2(b.C, -b.S);
            float c = Abs(Vector2.Dot(forward, along)), s = Abs(Vector2.Dot(forward, right));
            float across = Abs(Vector2.Dot(delta, right)) - b.HalfWidth - c * DriveModel.HalfWidth - s * halfLength;
            float ahead = Abs(Vector2.Dot(delta, along)) - b.HalfLength - c * halfLength - s * DriveModel.HalfWidth;
            nearest = Min(nearest, Max(across, ahead));
        }
        return nearest;
    }

    static float Clamp(float x, float a, float b) => Max(a, Min(x, b));

    Vector2 At(float s)
    {
        for (int i = 1; i < path.Count; ++i)
        {
            var a = path[i-1];
            var b = path[i];
            if (s <= b.S || i == path.Count - 1)
                return Vector2.Lerp(a.Position, b.Position, (s - a.S) / (b.S - a.S));
        }
        throw new Exception("Empty route");
    }

    (float s, float offset, float y) Locate(Vector2 vehicle)
    {
        float s = 0f, min = float.MaxValue, y = 0f;
        for (int i = 1; i < path.Count; ++i)
        {
            var a = path[i-1];
            var b = path[i];
            var line = b.Position - a.Position;
            float t = Clamp(Vector2.Dot(vehicle - a.Position, line) / line.LengthSquared(), 0f, 1f);
            float sq = Vector2.DistanceSquared(vehicle, a.Position + t * line);
            if (sq >= min) continue;
            min = sq;
            s = a.S + t * (b.S - a.S);
            y = a.Height + t * (b.Height - a.Height);
        }
        return (s, Sqrt(min), y);
    }

    DriveModel Spawn(float s, float offset = 0f, float angle = 0f)
    {
        var car = NewCar(wetness);
        car.SetEnvironment(district.Sample);
        car.SetObstacles(district.Obstacles);
        var forward = Vector2.Normalize(At(s + 2f) - At(Max(0f, s - 2f)));
        var start = At(s) + offset * new Vector2(forward.Y, -forward.X);
        car.Reset(start.X, start.Y, Atan2(forward.X, forward.Y) * 180f / PI + angle);
        return car;
    }

    void NaKonvarceReturn()
    {
        // Drive straight downhill without steering around parked cars. At
        // 2,338 m the GT used to catch a hatchback just 37 cm left of centre.
        var car = Spawn(Length - 2356.5f, -.37f);
        for (int i = 0; i < 8 * 60; ++i)
        {
            car.Step(1f / 60f, .73f, 0, 0, false);
            float station = Length - Locate(new Vector2(car.X, car.Z)).s;
            if (car.Impact > .001f || car.SurfaceWeight(DriveSurfaceKind.Asphalt) < 1f)
                throw new Exception($"Na Konvářce blocked at {station:F2} m, impact {car.Impact}");
            if (station <= 2319f)
            {
                Console.WriteLine("PASS  Na Konvářce downhill, 37 cm left of centre");
                return;
            }
        }
        throw new Exception("Could not clear the Na Konvářce straight");
    }

    void Pavement(float s)
    {
        var heading = Vector2.Normalize(At(s + 2f) - At(s - 2f));
        var right = new Vector2(heading.Y, -heading.X);
        float edge = 2f;
        while (edge < 12f)
        {
            var probe = At(s) + right * edge;
            if (district.Sample(probe.X, probe.Y).Kind == DriveSurfaceKind.Sidewalk) break;
            edge += .05f;
        }
        var car = Spawn(s, edge - 1.5f, 12f);
        float peak = 0, bump = 0;
        var start = new Vector2(car.X, car.Z);
        float Offset() => Vector2.Dot(new Vector2(car.X, car.Z) - start, right);
        void Apply(float gas, float brake, bool hold)
        {
            car.Step(1f / 60f, gas, brake, 0f, hold);
            if (car.Impact > .001f) throw new Exception($"Sidewalk blocked at {car.X} {car.Z}");
            peak = Max(peak, car.SurfaceWeight(DriveSurfaceKind.Sidewalk));
            bump = Max(bump, car.Bump);
        }
        if (car.SurfaceWeight(DriveSurfaceKind.Sidewalk) > 0) throw new Exception("Car started on pavement");
        for (int i = 0; i < 300 && Offset() < 1.25f; ++i) Apply(.3f, 0, false);
        for (int i = 0; i < 60; ++i) Apply(0, 0, true);
        float tilt = Abs(car.Roll);
        for (int i = 0; i < 300 && Offset() > .2f; ++i) Apply(0, .45f, false);
        for (int i = 0; i < 60; ++i) Apply(0, 0, true);
        Console.WriteLine($"Pavement at s={s:F1} m, edge={edge:F2} m, max contact={peak}, peak bump={bump:F2}, tilt={tilt:F2}°, end offset={Offset():F2}");
        if (peak < .5f || bump < .15f || tilt < 2f || Abs(Offset()) > 1f || car.SurfaceWeight(DriveSurfaceKind.Sidewalk) > 0)
            throw new Exception("Curb climb or road return failed");
    }

    void Turn(float s, float offset, bool reverseLeg)
    {
        var car = Spawn(s, offset);
        float angle = 0, priorYaw = car.Yaw, furthest = 0, paving = 0, nextView = 0;
        int clearBefore = clearViews, blockedBefore = blockedViews;
        void Apply(float gas, float brake, float steer, bool holding)
        {
            car.Step(1f / 60f, gas, brake, steer, holding);
            if (car.Impact > .001f || car.TouchedObstacle || car.RestoredSafePose) throw new Exception($"Turn impact at {car.X} {car.Z}");
            angle -= IEEERemainder(car.Yaw - priorYaw, 360f);
            priorYaw = car.Yaw;
            if (angle >= nextView)
            {
                CameraArm(car.X, car.Z, car.Yaw + 180f);
                nextView += 5f;
            }
            furthest = Max(furthest, Locate(new Vector2(car.X, car.Z)).offset);
            paving = Max(paving, car.SurfaceWeight(DriveSurfaceKind.Sidewalk));
        }
        // The saloon's 24° inside tyre needs one more back-and-forth
        // than the two tighter racks. Use the same starts and kerb limits.
        float[] goals = car.IsSaloon && reverseLeg ? new[] { 48f, 77f, 103f, 132f, 180f }
            : car.IsSaloon || reverseLeg ? new[] { 64f, 116f, 180f } : new[] { 180f };
        for (int leg = 0; leg < goals.Length; leg++)
        {
            float goal = goals[leg];
            bool backing = (leg & 1) != 0;
            float steer = backing ? 1f : -1f;
            for (int i = 0; i < 30; i++) Apply(0f, 0f, steer, true);
            for (int i = 0; i < 800 && angle < goal - 4.5f; i++)
            {
                // Aim for the same yaw rate on a shorter wheelbase.
                float power = Abs(car.Speed) < 1.8f * (car.HalfWheelbase / DriveModel.Axle) ? 1f : 0f;
                Apply(backing ? 0f : power, backing ? power : 0f, steer, false);
            }
            for (int i = 0; i < 60; i++) Apply(0f, 0f, steer, true);
            if (Abs(car.Speed) > .1f || Abs(angle - goal) > 10f)
                throw new Exception($"Turn failed to stop at {goal} degrees ({angle})");
        }
        string type = goals.Length == 5 ? "Five-point turn" : goals.Length == 3 ? "Three-point turn" : "U-turn";
        if (paving > 0) throw new Exception($"{type} at {s} m climbed the curb");
        if (clearViews == clearBefore) throw new Exception($"{type} had no open chase-camera views");
        Console.WriteLine($"{type} at {s:F1} m, turned {angle:F1}°, peak offset {furthest:F2} m, " +
            $"camera views {clearViews - clearBefore} clear and {blockedViews - blockedBefore} shortened");
    }

    float Target(float s)
    {
        float speed = Min(13.5f, Sqrt(5f * Max(0f, Length - s - 1.5f)));
        foreach (var corner in corners)
        {
            if (corner.s < s - 4f) continue;
            if (corner.s > s + 55f) break;
            float room = Max(0, corner.s - s - 6f);
            speed = Min(speed, Sqrt(corner.speed * corner.speed + 5.2f * room));
        }
        return speed;
    }

    // Pure pursuit aims a few metres ahead of the rear axle. The shorter
    // sightline at walking pace negotiates both near-right-angle turns.
    float Steer(Vector2 centre, Vector2 forward, float speed, DriveModel car)
    {
        float halfWheelbase = car.HalfWheelbase;
        Vector2 right = new Vector2(forward.Y, -forward.X);
        Vector2 rear = centre - halfWheelbase * forward;
        float rearS = Locate(rear).s;
        var target = Aim(rearS + 3.5f + .47f * speed) - rear;
        // The saloon needs a wider line at the two square junctions.
        // Ease toward the outside, start at the tangent to a 6.5 m arc
        // (allow 130 ms to wind on lock), then aim down the exit. Only the
        // driver's steering input changes. All checks use the original path.
        foreach (var bend in sharp)
        {
            float d = bend.s - rearS;
            if (d > 34 || d < -15) continue;
            const float outside = 1.06f;
            float approach = Vector2.Dot(At(bend.s) - rear, bend.entry);
            float alignment = Vector2.Dot(forward, bend.exit);
            if (d > -4 && approach < (6.5f - outside) * bend.tangent + .13f * speed && alignment < .976f)
                return bend.turn;
            bool entering = d > 1 && alignment < .6f;
            var axis = entering ? bend.entry : bend.exit;
            float fade = entering ? (34 - d) / 16 : (15 + d) / 10;
            target += bend.turn * new Vector2(-axis.Y, axis.X) * outside * Clamp(fade, 0, 1);
        }
        float curvature = 2f * Vector2.Dot(target, right) / Max(.01f, target.LengthSquared());
        float lockAngle = car.SteeringLock(speed);
        return Clamp(1.3f * Atan(2f * halfWheelbase * curvature) / lockAngle, -1, 1);
    }

    // Carry residual steering between 100 ms pulses of A or D.
    static XboxDriveInput Keys(float steer, float speedError, ref float remainder, bool hold = false)
    {
        remainder += steer;
        float turn = Clamp(Round(remainder), -1, 1);
        remainder -= turn;
        return default(XboxDriveInput).WithKeyboard(!hold && speedError > .1f, !hold && speedError < -.55f,
                                                    turn < 0, turn > 0, hold);
    }

    // Rows record the player pose first and the controls for its next 1/60 s.
    const string TraceHeader =
        "direction,frame,time,s,x,y,z,yaw,pitch,roll,speed,steer,gear,rpm,throttle,braking,slip,bump,impact,surface," +
        "flY,frY,rlY,rrY,flSteer,frSteer,flSpin,frSpin,rlSpin,rrSpin,gasInput,brakeInput,steerInput,handbrake";

    static void WritePose(TextWriter output, DriveModel car, bool reverse, int frame, float s,
                          float gas, float brake, float steer, bool handbrake)
    {
        string leg = reverse ? "return" : "outbound";
        output.WriteLine($"{leg},{frame},{frame / 60f},{s},{car.X},{car.BodyHeight},{car.Z}," +
            $"{car.Yaw},{car.Pitch},{car.Roll},{car.Speed},{car.SteerAngle},{car.Gear},{car.Rpm}," +
            $"{car.Throttle},{(car.Braking ? 1 : 0)},{car.Slip},{car.Bump},{car.Impact},{car.Surface}," +
            $"{car.WheelHeight(0)},{car.WheelHeight(1)},{car.WheelHeight(2)},{car.WheelHeight(3)}," +
            $"{car.WheelSteerAngle(0)},{car.WheelSteerAngle(1)}," +
            $"{car.WheelRollAngle(0)},{car.WheelRollAngle(1)},{car.WheelRollAngle(2)},{car.WheelRollAngle(3)}," +
            $"{gas},{brake},{steer},{(handbrake ? 1 : 0)}");
    }

    void Drive(int hz, bool reverse, TextWriter trace, bool digital = false, float initialRemainder = 0)
    {
        var car = Spawn(1f);
        var tram = new StreetTram(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Track.csv")));
        var vehicles = new StreetVehicles(tram, district, File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Lanes.csv")));
        car.SetMovingObstacles(vehicles.Boxes);
        vehicles.MakeRoom(car);
        // Stagger traffic phases so every run meets the service at a different place.
        int ahead = digital ? 135 : hz;
        for (int i = 0; i < ahead * 4; ++i) vehicles.Step(car, .25f);
        float worst = 0, worstS = 0, maxHeightError = 0, highSpeed = 0, previous = 0;
        int n = 0;
        float maxBump = 0, clearance = float.PositiveInfinity;
        float remainder = initialRemainder;
        XboxDriveInput keys = default;
        for (; n < 800 * hz; ++n)
        {
            var centre = new Vector2(car.X, car.Z);
            var pos = Locate(centre);
            float s = pos.s, remaining = Length - s;
            if (pos.offset > worst) { worst = pos.offset; worstS = s; }
            maxHeightError = Max(maxHeightError, Abs(pos.y - car.BodyHeight));
            maxBump = Max(maxBump, car.Bump);
            highSpeed = Max(highSpeed, car.Kph);
            if (car.Impact > .001f || pos.offset > 3f || s < previous - .1f || !district.Contains(car.X, car.Z))
                throw new Exception($"Lost route at s={s:F1} m, pos {centre}, offset={pos.offset:F2}, impact={car.Impact}");
            previous = s;
            if (remaining < 2.5f && car.Kph < .1f)
            {
                if (trace != null) WritePose(trace, car, reverse, n, s, 0, 0, 0, true);
                break;
            }

            float speed = car.Speed;
            Vector2 forward = Forward(car.Yaw);
            clearance = Min(clearance, Clearance(centre, forward, car.ContactHalfLength));
            if (clearance < .10f) throw new Exception($"Passing clearance {clearance:F3} m at station {s:F1}");
            float steer = Steer(centre, forward, speed, car);
            float desired = Target(s);
            float force = 2.5f * (desired - speed) + .32f + .054f * speed + .0011f * speed * speed;
            float traction = 5.79f * (1f - .66f * speed * speed / (24.5f * 24.5f));
            float gas = Clamp(force / traction, 0, 1), brake = Clamp(-force / 9.6f, 0, 1);
            bool handbrake = remaining < 1.8f;
            if (digital)
            {
                if (n % 6 == 0) keys = Keys(steer, desired - speed, ref remainder);
                gas = keys.Throttle;
                brake = keys.Brake;
                steer = keys.Steer;
            }
            if (trace != null) WritePose(trace, car, reverse, n, s, gas, brake, steer, handbrake);
            vehicles.Step(car, 1f / hz);
            car.Step(1f / hz, gas, brake, steer, handbrake);
        }
        string input = digital ? $"keys (phase {initialRemainder:F3})" : "analog";
        Console.WriteLine($"{path[0].Street} → {path[^1].Street}, {n / (float)hz:F1}s / {Length:F1}m at {hz}Hz {input}, " +
            $"max offset {worst:F3}m at {worstS:F1}m, peak {highSpeed:F1}km/h, max Y error {maxHeightError:F3}m, " +
            $"peak bump {maxBump:F2}, passing room {clearance:F3}m, rest {Length - previous:F2}m from end");
        if (n >= 800 * hz || previous < Length - 2.5f || worst > 1.5f || maxHeightError > .2f || maxBump > .15f)
            throw new Exception("Route validation failed");
    }
}
