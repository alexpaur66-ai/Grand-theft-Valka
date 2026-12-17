using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using PragueDrive;
using static System.MathF;

// Exercises the frozen-world photo orbit against synthetic PG01 grounds and
// the real Smíchov ground at the six free-drive starts. Wall and terrain
// tests here are independent brute-force geometry: dense point sampling of
// unpadded rectangles and of the sampled terrain, not SightLine's slabs.
internal static partial class Program
{
    static readonly string Root = AppContext.BaseDirectory;
    static int views, constrainedViews, raisedViews, frames;

    static void Check(bool valid, string message)
    {
        if (!valid) throw new InvalidDataException(message);
    }

    static bool Finite(float v) => !float.IsNaN(v) && !float.IsInfinity(v);

    readonly struct Box
    {
        public readonly float X, Z, HalfWidth, HalfLength, Yaw;
        public Box(float x, float z, float hw, float hl, float yaw) { X = x; Z = z; HalfWidth = hw; HalfLength = hl; Yaw = yaw; }
        public DriveObstacle Obstacle => new DriveObstacle(X, Z, HalfWidth, HalfLength, Yaw);

        // Yaw is clockwise from +Z; width lies along local X.
        public bool Inside(float x, float z, float margin)
        {
            float a = Yaw * PI / 180, rx = x - X, rz = z - Z;
            float u = rx * Cos(a) - rz * Sin(a), v = rx * Sin(a) + rz * Cos(a);
            return Abs(u) < HalfWidth + margin && Abs(v) < HalfLength + margin;
        }
    }

    sealed class World
    {
        public string Name;
        public DistrictGround Ground;
        public SightLine Sight;
        public List<Box> Walls = new List<Box>();
        public Box?[] Moving = new Box?[0];
        public DriveObstacle[] MovingObstacles = new DriveObstacle[0];
        public PhotoCamera Camera;

        public void SetMoving(int i, Box? box)
        {
            Moving[i] = box;
            MovingObstacles[i] = box?.Obstacle ?? default;
        }
    }

    // Writes a PG01 file: 10 m squares, two triangles each, plus obstacles.
    static byte[] Pg01(float west, float south, float east, float north, Func<float, float, float> height, IList<Box> boxes)
    {
        var raw = new MemoryStream();
        using (var w = new BinaryWriter(raw, System.Text.Encoding.UTF8, true))
        {
            w.Write(0x31304750u);
            w.Write(1);
            w.Write(boxes.Count);
            w.Write((byte)DriveSurfaceKind.Asphalt);
            int nx = (int)((east - west) / 10), nz = (int)((north - south) / 10);
            w.Write(nx * nz * 2);
            void V(float x, float z) { w.Write(x); w.Write(height(x, z)); w.Write(z); }
            for (int i = 0; i < nx; ++i)
            for (int j = 0; j < nz; ++j)
            {
                float x0 = west + i * 10, z0 = south + j * 10, x1 = x0 + 10, z1 = z0 + 10;
                V(x0, z0); V(x1, z0); V(x1, z1);
                V(x0, z0); V(x1, z1); V(x0, z1);
            }
            foreach (var b in boxes) { w.Write(b.X); w.Write(b.Z); w.Write(b.HalfWidth); w.Write(b.HalfLength); w.Write(b.Yaw); }
        }
        var packed = new MemoryStream();
        using (var gz = new GZipStream(packed, CompressionLevel.Fastest, true)) raw.WriteTo(gz);
        return packed.ToArray();
    }

    static World Synthetic(string name, Func<float, float, float> height, IList<Box> walls, int moving = 0,
                           float west = -100, float south = -100, float east = 100, float north = 100)
    {
        var world = new World { Name = name };
        world.Ground = new DistrictGround(Pg01(west, south, east, north, height, walls));
        world.Walls.AddRange(walls);
        world.Moving = new Box?[moving];
        world.MovingObstacles = new DriveObstacle[moving];
        world.Sight = new SightLine(world.Ground.Obstacles, world.MovingObstacles);
        world.Camera = new PhotoCamera(world.Ground, world.Sight);
        return world;
    }

    // Reads the obstacle records straight from the file, including their yaw.
    static List<Box> GroundBoxes(byte[] data)
    {
        using var input = new GZipStream(new MemoryStream(data), CompressionMode.Decompress);
        using var r = new BinaryReader(new BufferedStream(input, 65536));
        r.ReadUInt32();
        int groups = r.ReadInt32(), count = r.ReadInt32();
        for (int g = 0; g < groups; ++g)
        {
            r.ReadByte();
            int n = r.ReadInt32();
            for (long k = 0; k < 9L * n; ++k) r.ReadSingle();
        }
        var boxes = new List<Box>(count);
        for (int i = 0; i < count; ++i)
            boxes.Add(new Box(r.ReadSingle(), r.ReadSingle(), r.ReadSingle(), r.ReadSingle(), r.ReadSingle()));
        return boxes;
    }

    static bool Solid(World w, float x, float z, float margin)
    {
        foreach (var b in w.Walls) if (b.Inside(x, z, margin)) return true;
        foreach (var b in w.Moving) if (b.HasValue && b.Value.Inside(x, z, margin)) return true;
        return false;
    }

    static bool SegmentSolid(World w, float x0, float z0, float x1, float z1)
    {
        float length = Sqrt((x1 - x0) * (x1 - x0) + (z1 - z0) * (z1 - z0));
        int n = Math.Max(1, (int)Ceiling(length / .02f));
        for (int i = 0; i <= n; ++i)
        {
            float t = (float)i / n;
            if (Solid(w, x0 + t * (x1 - x0), z0 + t * (z1 - z0), 0)) return true;
        }
        return false;
    }

    static PhotoView Aim(World w, float orbit, float pitch, float radius, float focal = PhotoCamera.DefaultFocal)
    {
        return w.Camera.Step(new PhotoControls
        {
            Reset = true,
            MouseX = orbit / PhotoCamera.DegreesPerPixel,
            MouseY = (PhotoCamera.DefaultPitch - pitch) / PhotoCamera.DegreesPerPixel,
            RadiusChange = radius - PhotoCamera.DefaultRadius,
            FocalChange = focal - PhotoCamera.DefaultFocal,
        });
    }

    // Everything a rendered frame relies on. prev is the previous frame's lens.
    static void Valid(World w, in PhotoView v, string where, PhotoView? prev = null)
    {
        ++views;
        Check(Finite(v.X) && Finite(v.Y) && Finite(v.Z) && Finite(v.TargetX) && Finite(v.TargetY) && Finite(v.TargetZ) &&
              Finite(v.UpX) && Finite(v.UpY) && Finite(v.UpZ) && Finite(v.FieldOfView) && Finite(v.Roll) && Finite(v.FocusDistance),
              $"{where}: non-finite view");
        float dx = v.TargetX - v.X, dy = v.TargetY - v.Y, dz = v.TargetZ - v.Z;
        float d = Sqrt(dx * dx + dy * dy + dz * dz);
        Check(d >= PhotoCamera.MinRadius - .001f, $"{where}: lens {d:F2} m from the car is inside the GT");
        Check(Abs(d - v.FocusDistance) < .001f, $"{where}: focus distance");
        float up = Sqrt(v.UpX * v.UpX + v.UpY * v.UpY + v.UpZ * v.UpZ);
        Check(Abs(up - 1) < .001f && Abs((dx * v.UpX + dy * v.UpY + dz * v.UpZ) / d) < .001f, $"{where}: up vector");
        Check(v.FieldOfView > 10 && v.FieldOfView < 70, $"{where}: field of view {v.FieldOfView}");

        float floor = w.Ground.Sample(v.X, v.Z).Height;
        Check(v.Y >= floor + PhotoCamera.GroundClearance - .001f, $"{where}: lens {v.Y - floor:F2} m above ground");
        float h = Sqrt(dx * dx + dz * dz);
        if (h > 0) raisedViews += v.Y > v.TargetY + .01f && v.Constrained ? 1 : 0;
        for (float s = 1; s < h; s += .1f)
        {
            float t = s / h, x = v.TargetX - dx * t, z = v.TargetZ - dz * t, y = v.TargetY - dy * t;
            Check(y >= w.Ground.Sample(x, z).Height + .2f, $"{where}: hillside blocks the car at {s:F1} m");
        }
        Check(!Solid(w, v.X, v.Z, .2f), $"{where}: lens inside or touching an obstacle");
        Check(!SegmentSolid(w, v.TargetX, v.TargetZ, v.X, v.Z) || v.Enclosed, $"{where}: lens behind a wall");
        if (w.Ground.Contains(v.TargetX, v.TargetZ))
            Check(w.Ground.Contains(v.X, v.Z), $"{where}: lens beyond the baked terrain");
        if (prev.HasValue)
            Check(!SegmentSolid(w, prev.Value.X, prev.Value.Z, v.X, v.Z), $"{where}: lens moved through a wall");
        if (v.Constrained) ++constrainedViews;
    }

    static float Flat(float x, float z) => 0;

    static void ClearGround()
    {
        var w = Synthetic("clear", Flat, new Box[0]);
        var cam = w.Camera;
        cam.Begin(5, 0, -7, 30);
        var v = cam.Step(new PhotoControls());
        Valid(w, v, "clear default");
        float dx = v.X - 5, dz = v.Z + 7, fwdX = Sin(30 * PI / 180), fwdZ = Cos(30 * PI / 180);
        Check(Abs(v.FocusDistance - PhotoCamera.DefaultRadius) < .001f && !v.Constrained && !v.Enclosed, "Clear ground shortened orbit");
        Check(Abs((dx * fwdX + dz * fwdZ) + PhotoCamera.DefaultRadius * Cos(PhotoCamera.DefaultPitch * PI / 180)) < .001f,
              "Default lens is not behind the GT");
        Check(Abs(v.TargetY - PhotoCamera.TargetLift) < 1e-5f && Abs(v.FieldOfView - 37.8493f) < .01f, "Default target or 35 mm view");
        Check(v.UpY > .98f && Abs(v.Roll) < 1e-6f, "Level horizon by default");

        // Full turn: constant radius and a steady orbit.
        for (int i = 0; i < 360; ++i)
        {
            var prev = v;
            v = cam.Step(new PhotoControls { DeltaTime = 1 / 60f, MouseX = 1 / PhotoCamera.DegreesPerPixel });
            Valid(w, v, "clear orbit", prev);
            Check(Abs(v.FocusDistance - PhotoCamera.DefaultRadius) < .001f && !v.Constrained, "Radius drifted on clear ground");
        }
        Check(Abs(cam.Orbit) < .01f, "Orbit did not wrap");

        // Roll tips the up vector toward the view's right.
        v = cam.Step(new PhotoControls { RollChange = 20 });
        float lx = v.TargetX - v.X, lz = v.TargetZ - v.Z, flat = Sqrt(lx * lx + lz * lz);
        float rightX = lz / flat, rightZ = -lx / flat;
        Check(Abs(v.UpX * rightX + v.UpZ * rightZ - Sin(20 * PI / 180)) < .001f, "Roll leans the wrong way");
        Valid(w, v, "rolled");
        // At the radius limit the reconstructed length can undershoot by
        // an ulp. It must not turn a low angle into an overhead shot.
        for (int i = 1; i <= 40; ++i)
        {
            float pitch = -.2f * i;
            v = Aim(w, 0, pitch, PhotoCamera.MinRadius);
            Valid(w, v, $"low close-up {pitch}");
            float expected = v.TargetY + PhotoCamera.MinRadius * Sin(pitch * PI / 180);
            Check(!v.Constrained && Abs(v.Y - expected) < .001f,
                  $"Low close-up at {pitch} degrees rose to {v.Y} instead of {expected}");
        }
        Console.WriteLine("PASS  clear ground: default composition, full orbit, 35 mm field of view, roll");
    }

    static void Limits()
    {
        var w = Synthetic("limits", Flat, new Box[0]);
        var cam = w.Camera;
        try { cam.Step(new PhotoControls()); throw new Exception("Stepped before Begin"); }
        catch (InvalidOperationException) { }
        foreach (float bad in new[] { float.NaN, float.PositiveInfinity, float.NegativeInfinity })
        {
            try { cam.Begin(bad, 0, 0, 0); throw new Exception("Accepted non-finite pose"); }
            catch (ArgumentException) { }
            try { cam.Begin(0, 0, 0, bad); throw new Exception("Accepted non-finite heading"); }
            catch (ArgumentException) { }
        }
        cam.Begin(0, 0, 0, 1e6f);
        var v = cam.Step(new PhotoControls { MouseX = 1e30f, MouseY = -1e30f, RadiusChange = 1e30f, FocalChange = 1e30f, RollChange = 1e30f });
        Valid(w, v, "upper limits");
        Check(cam.Pitch == PhotoCamera.MaxPitch && cam.RequestedRadius == PhotoCamera.MaxRadius && cam.Focal == PhotoCamera.MaxFocal &&
              cam.Roll == PhotoCamera.MaxRoll && Abs(cam.Orbit) <= 180, "Upper limits");
        Check(Abs(v.FieldOfView - PhotoCamera.FieldOfViewFor(PhotoCamera.MaxFocal)) < 1e-4f, "Telephoto field of view");
        v = cam.Step(new PhotoControls { MouseY = 1e30f, RadiusChange = -1e30f, FocalChange = -1e30f, RollChange = -1e30f });
        Valid(w, v, "lower limits");
        Check(cam.Pitch == PhotoCamera.MinPitch && cam.RequestedRadius == PhotoCamera.MinRadius && cam.Focal == PhotoCamera.MinFocal &&
              cam.Roll == -PhotoCamera.MaxRoll, "Lower limits");
        Check(v.Y >= PhotoCamera.GroundClearance - .001f, "Low lens dipped under clear ground");
        var before = (cam.Orbit, cam.Pitch, cam.RequestedRadius, cam.Focal, cam.Roll);
        foreach (float bad in new[] { float.NaN, float.PositiveInfinity, float.NegativeInfinity })
        {
            var same = cam.Step(new PhotoControls { DeltaTime = bad, MouseX = bad, MouseY = bad, RadiusChange = bad, FocalChange = bad, RollChange = bad });
            Valid(w, same, "non-finite input");
            Check((cam.Orbit, cam.Pitch, cam.RequestedRadius, cam.Focal, cam.Roll) == before && same.X == v.X && same.Y == v.Y,
                  "Non-finite input moved the camera");
        }
        v = cam.Step(new PhotoControls { DeltaTime = -5 });
        Valid(w, v, "negative time");
        v = cam.Step(new PhotoControls { DeltaTime = 1e9f });
        Valid(w, v, "huge time");

        // Reset returns to the default composition behind the car.
        v = cam.Step(new PhotoControls { Reset = true });
        Check(cam.Orbit == 0 && cam.Pitch == PhotoCamera.DefaultPitch && cam.RequestedRadius == PhotoCamera.DefaultRadius &&
              cam.Focal == PhotoCamera.DefaultFocal && cam.Roll == 0 && Abs(v.FocusDistance - PhotoCamera.DefaultRadius) < .001f,
              "Reset kept the old composition");
        // Inputs alongside a reset apply on top of the defaults.
        cam.Step(new PhotoControls { Reset = true, MouseX = 50 });
        Check(Abs(cam.Orbit - 10) < 1e-4f && cam.Pitch == PhotoCamera.DefaultPitch, "Reset with input");
        cam.End();
        Check(!cam.Active, "End");
        try { cam.Step(new PhotoControls()); throw new Exception("Stepped after End"); }
        catch (InvalidOperationException) { }
        Console.WriteLine("PASS  finite limits, non-finite and negative inputs, reset, begin and end");
    }

    static void NearWall()
    {
        // A wall 4 m behind the GT, across the street.
        var wall = new Box(0, -4, 12, .15f, 0);
        var w = Synthetic("wall", Flat, new[] { wall });
        var cam = w.Camera;
        cam.Begin(0, 0, 0, 0);
        foreach (float pitch in new[] { -8f, 0, 10, 40, 75 })
        foreach (float radius in new[] { 3.2f, 5, 6.5f, 10, 14 })
        {
            var v = Aim(w, 0, pitch, radius);
            Valid(w, v, $"wall p{pitch} r{radius}");
            Check(v.Z > wall.Z + wall.HalfLength + .4f, $"Lens too close to the wall: p{pitch} r{radius} z{v.Z} y{v.Y}");
            float reach = Cos(pitch * PI / 180) * radius;
            if (reach > 3.5f) Check(v.Constrained, "Wall did not shorten the orbit");
        }
        // Straight into the wall from a car parked against it: rise over the roof.
        var hugging = Synthetic("hugging", Flat, new[] { new Box(0, -2.6f, 12, .15f, 0) });
        hugging.Camera.Begin(0, 0, 0, 0);
        var up = Aim(hugging, 0, 0, 10);
        Valid(hugging, up, "hugging wall");
        Check(up.Constrained && up.Y - up.TargetY > 2.4f && Abs(up.FocusDistance - PhotoCamera.MinRadius) < .001f && up.Z > -2.45f + .4f,
              $"Lens did not rise above the GT: {up.Y - up.TargetY} {up.FocusDistance} {up.Z}");
        Console.WriteLine("PASS  wall behind the GT shortens the arm, keeps 0.47 m clearance and rises over the roof");
    }

    static void SideChange()
    {
        // GT alongside a wall on its right, a parked car on its left, and a
        // rotated garden wall ahead.
        var walls = new[] { new Box(3.1f, 0, .2f, 30, 0), new Box(-3.2f, 1, .95f, 2.3f, 0), new Box(-2, 9, .2f, 6, 35) };
        var w = Synthetic("side", Flat, walls);
        var cam = w.Camera;
        foreach (float radius in new[] { 3.2f, 6.5f, 14 })
        foreach (float pitch in new[] { -8f, 5, 30 })
        {
            cam.Begin(0, 0, 0, 0);
            var prev = Aim(w, 0, pitch, radius);
            Valid(w, prev, "side start");
            float dt = 1 / 60f;
            int extended = 0;
            for (int i = 0; i < 2 * 360; ++i)
            {
                var v = cam.Step(new PhotoControls { DeltaTime = dt, MouseX = (i < 360 ? 1 : -1) / PhotoCamera.DegreesPerPixel });
                Valid(w, v, $"side r{radius} p{pitch} step {i}", prev);
                Check(v.X < 3.1f - .2f - .2f, "Lens crossed to the far side of the wall");
                float h0 = Sqrt((prev.X - prev.TargetX) * (prev.X - prev.TargetX) + (prev.Z - prev.TargetZ) * (prev.Z - prev.TargetZ));
                float h1 = Sqrt((v.X - v.TargetX) * (v.X - v.TargetX) + (v.Z - v.TargetZ) * (v.Z - v.TargetZ));
                Check(h1 <= h0 + PhotoCamera.ExtendRate * dt + .001f, "Lens jumped outward after a wall");
                if (h1 > h0 + .001f) ++extended;
                prev = v;
                ++frames;
            }
            if (radius > 5) Check(extended > 0, "Lens never extended after leaving the wall");
        }
        Console.WriteLine("PASS  camera side changes past a wall, parked car and rotated wall at 1° steps, smooth extension");
    }

    static void Enclosures()
    {
        // Walls all round, closer than the minimum radius: straight up.
        var box = new[] { new Box(0, 2.7f, 3, .1f, 0), new Box(0, -2.7f, 3, .1f, 0), new Box(2.6f, 0, .1f, 3, 0), new Box(-2.6f, 0, .1f, 3, 0) };
        var w = Synthetic("courtyard", Flat, box);
        var cam = w.Camera;
        cam.Begin(0, 0, 0, 0);
        for (int a = 0; a < 360; a += 30)
        {
            var v = Aim(w, a, 10, 8);
            Valid(w, v, $"courtyard {a}");
            Check(v.Constrained && !v.Enclosed && Abs(v.X) < 2.3f && Abs(v.Z) < 2.4f && v.Y > v.TargetY + 1.3f,
                  "Courtyard lens did not rise above the car");
        }

        // The car itself inside a solid (bad pose): hold above it, flag it.
        var solid = Synthetic("solid", Flat, new[] { new Box(0, 0, 4, 4, 0) });
        solid.Camera.Begin(0, 0, 0, 0);
        var held = solid.Camera.Step(new PhotoControls { MouseX = 200 });
        Check(held.Enclosed && held.X == 0 && held.Z == 0 && Abs(held.Y - held.TargetY - PhotoCamera.MinRadius) < 1e-4f,
              "Car inside a solid");

        // A passing vehicle stopped over the GT's centre in the frozen frame:
        // keep the last valid lens instead of searching through walls.
        var lane = Synthetic("lane", Flat, new[] { new Box(-6, 0, .2f, 30, 0) }, 1);
        lane.Camera.Begin(0, 0, 0, 0);
        var last = Aim(lane, 60, 10, 6.5f);
        Valid(lane, last, "lane before");
        lane.SetMoving(0, new Box(.5f, 0, 1, 2.4f, 0));
        var stay = lane.Camera.Step(new PhotoControls { DeltaTime = .1f, MouseX = 400 });
        Check(stay.Enclosed && stay.X == last.X && stay.Y == last.Y && stay.Z == last.Z, "Lens jumped while enclosed");
        lane.SetMoving(0, null);
        var after = lane.Camera.Step(new PhotoControls { DeltaTime = .1f });
        Valid(lane, after, "lane after");
        Console.WriteLine("PASS  courtyard rises over the roof; no clear position holds the last valid lens");
    }

    static void Passing()
    {
        var w = Synthetic("passing", Flat, new Box[0], 2);
        var cam = w.Camera;
        cam.Begin(0, 0, 0, 0);
        var clear = Aim(w, 0, 5, 10);
        Check(!clear.Constrained, "Empty street constrained");
        // A van stopped across the view, frozen in the photo.
        w.SetMoving(0, new Box(0, -5, 2.4f, 1, 90));
        var blocked = cam.Step(new PhotoControls { DeltaTime = 1 / 60f });
        Valid(w, blocked, "van");
        Check(blocked.Constrained && blocked.Z > -5 + 1 + .4f, "Passing van did not shorten the arm");
        // Default slots in the moving array are ignored.
        w.SetMoving(1, null);
        w.SetMoving(0, null);
        var prev = blocked;
        float t = 0;
        PhotoView v = blocked;
        while (t < 3)
        {
            v = cam.Step(new PhotoControls { DeltaTime = 1 / 30f });
            Valid(w, v, "van gone", prev);
            prev = v;
            t += 1 / 30f;
        }
        Check(!v.Constrained && Abs(v.FocusDistance - 10) < .001f, "Lens did not return after the van moved");
        Console.WriteLine("PASS  parked and passing vehicles shorten the view and release it gradually");
    }

    static void Slopes()
    {
        // 30 % grade rising north, and a ridge two to eight metres behind the car.
        Func<float, float, float> ramp = (x, z) => .3f * z;
        Func<float, float, float> ridge = (x, z) => 2.2f * Exp(-(z + 5) * (z + 5) / 4f);
        foreach (var (name, height) in new[] { ("ramp", ramp), ("ridge", ridge) })
        {
            var w = Synthetic(name, height, new Box[0]);
            var cam = w.Camera;
            foreach (float heading in new[] { 0f, 90, 180 })
            {
                cam.Begin(0, height(0, 0), 0, heading);
                for (int a = -180; a < 180; a += 20)
                foreach (float pitch in new[] { -8f, 0, 15, 50 })
                foreach (float radius in new[] { 3.2f, 7, 14 })
                    Valid(w, Aim(w, a, pitch, radius), $"{name} h{heading} a{a} p{pitch} r{radius}");
            }
        }
        // Uphill behind: the low lens must climb above the line to the car.
        var hill = Synthetic("uphill", ramp, new Box[0]);
        hill.Camera.Begin(0, 0, 0, 180);
        var v = Aim(hill, 0, -8, 14);
        Check(v.Constrained && v.Y > v.TargetY && v.Z > 0, "Uphill lens did not rise");
        // Clear downhill view is unchanged.
        hill.Camera.Begin(0, 0, 0, 0);
        v = Aim(hill, 0, 10, 6.5f);
        Check(!v.Constrained, "Downhill view needlessly moved");
        Console.WriteLine("PASS  30 % slope and a ridge: lens and sight line stay above the ground");
    }

    static void Edge()
    {
        // Contains works on whole 10 m cells, so the last baked cell ends at x = 20.
        var w = Synthetic("edge", Flat, new Box[0], 0, -100, -100, 10, 100);
        w.Camera.Begin(14, 0, 0, 0);
        int held = 0;
        for (int a = -180; a < 180; a += 10)
        {
            var v = Aim(w, a, 10, 14);
            Valid(w, v, $"edge {a}");
            Check(v.X < 20, "Lens beyond the district edge");
            held += v.Constrained ? 1 : 0;
        }
        Check(held > 0, "District edge never limited the orbit");
        Console.WriteLine("PASS  lens stays over baked terrain at the district edge");
    }

    static void SixStarts()
    {
        byte[] data = File.ReadAllBytes(Root + "Ground.bytes");
        var map = new FreeDriveMap(File.ReadAllText(Root + "Route.csv"));
        var w = new World { Name = "Smíchov", Ground = new DistrictGround(data) };
        var district = GroundBoxes(data);
        Check(district.Count == w.Ground.Obstacles.Length, "Obstacle count");
        w.Moving = new Box?[1];
        w.MovingObstacles = new DriveObstacle[1];
        w.Sight = new SightLine(w.Ground.Obstacles, w.MovingObstacles, File.ReadAllText(Root + "Overhangs.csv"));
        w.Camera = new PhotoCamera(w.Ground, w.Sight);
        var car = new DriveModel();
        car.SetEnvironment(w.Ground.Sample);
        car.SetObstacles(w.Ground.Obstacles);
        Check(map.Starts.Count == 6, "Expected six starts");
        int before = views, constrained = constrainedViews;
        for (int i = 0; i < map.Starts.Count; ++i)
        {
            var p = map.Starts[i];
            // Every lens and intervening sample lies within MaxRadius.
            // Cull distant boxes once per start for the 2 cm reference
            // sampler. Sum both half extents to cover every wall rotation.
            w.Walls = district.FindAll(b =>
                Max(Abs(b.X - p.X), Abs(b.Z - p.Z)) <= PhotoCamera.MaxRadius + 1 + b.HalfWidth + b.HalfLength);
            car.Reset(p.X, p.Z, p.Yaw);
            float y = car.BodyHeight;
            var cam = w.Camera;
            w.SetMoving(0, null);
            cam.Begin(p.X, y, p.Z, p.Yaw);
            int local = constrainedViews;
            for (int a = -180; a < 180; a += 15)
            foreach (float pitch in new[] { -8f, 10, 35, 75 })
            foreach (float radius in new[] { 3.2f, 6.5f, 14 })
                Valid(w, Aim(w, a, pitch, radius, 18 + (a + 180) % 118), $"start {i + 1} a{a} p{pitch} r{radius}");
            Check(constrainedViews > local, $"Start {i + 1}: nothing near the car constrained a wide orbit");

            // A frozen passing vehicle beside the GT, then a slow side sweep.
            float yaw = p.Yaw * PI / 180;
            w.SetMoving(0, new Box(p.X - 3.2f * Cos(yaw) - 4 * Sin(yaw), p.Z + 3.2f * Sin(yaw) - 4 * Cos(yaw), .95f, 2.3f, p.Yaw));
            var prev = Aim(w, 0, 5, 14);
            Valid(w, prev, $"start {i + 1} sweep");
            for (int k = 0; k < 360; ++k)
            {
                var v = cam.Step(new PhotoControls { DeltaTime = 1 / 60f, MouseX = 1 / PhotoCamera.DegreesPerPixel });
                Valid(w, v, $"start {i + 1} sweep {k}", prev);
                prev = v;
                ++frames;
            }
            var reset = cam.Step(new PhotoControls { Reset = true });
            Valid(w, reset, $"start {i + 1} reset", prev);
        }
        Console.WriteLine($"PASS  six starts: {views - before} views at 24 orbits, 4 pitches, 3 radii and full sweeps " +
                          $"past a passing car; {constrainedViews - constrained} held off walls, vehicles or slopes");
    }

    static void GardenEdges()
    {
        var ground = new DistrictGround(File.ReadAllBytes(Root + "Ground.bytes"));
        var moving = new DriveObstacle[1];
        var sight = new SightLine(ground.Obstacles, moving, File.ReadAllText(Root + "Overhangs.csv"),
                                  File.ReadAllText(Root + "CameraTops.csv"));
        // Na Konvářce s=2335, parked on the drive line, orbit to the right.
        const float x = -72.1333f, z = -1886.4497f, yaw = 149.4936f;
        float y = ground.Sample(x, z).Height, dx = Cos(yaw*PI/180), dz = -Sin(yaw*PI/180);
        float endX = x+8.3f*dx, endZ = z+8.3f*dz;
        Check(sight.Fraction(x, z, endX, endZ) < .7f, "Missing garden edge contact");
        Check(sight.CameraFraction(x, y+.9f, z, endX, y+3.95f, endZ) == 1, "High chase hits a low edge");
        var camera = new PhotoCamera(ground, sight);
        camera.Begin(x, y, z, yaw);
        var side = new PhotoControls { Reset = true, MouseX = -450 };
        Check(!camera.Step(side).Constrained, "Raised photo stopped at low garden edge");
        var low = camera.Step(new PhotoControls { Reset = true, MouseX = -450, MouseY = 90 });
        Check(low.FocusDistance < 5.1f, "Low shot passed through garden edge");
        moving[0] = new DriveObstacle(x+3*dx, z+3*dz, .5f, .5f, yaw);
        Check(camera.Step(side).FocusDistance < 3.3f, "Raised shot ignored moving vehicle");
        moving[0] = default;
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 1000; i++) camera.Step(side);
        Check(GC.GetAllocatedBytesForCurrentThread() == before, "Garden camera allocated memory");
        Console.WriteLine("PASS  chase and photo see over low garden edging, keeping low shots and vehicles solid");
    }

    static void Overhangs()
    {
        const string header = "x,z,halfWidth,halfLength,yaw,ceiling\n";
        foreach (string invalid in new[] { "", header, header + "0,0,1,1,0",
            header + "foo,0,1,1,0,3", header + "0,0,1,0,0,3", header + "0,0,1,1,0,NaN" })
        {
            try { new SightLine(Array.Empty<DriveObstacle>(), overhangs: invalid); }
            catch (InvalidDataException) { continue; }
            throw new Exception("Invalid canopy data accepted");
        }
        var ground = new DistrictGround(File.ReadAllBytes(Root + "Ground.bytes"));
        var sight = new SightLine(ground.Obstacles, null, File.ReadAllText(Root + "Overhangs.csv"));
        var camera = new PhotoCamera(ground, sight);
        // The Plzeňská canopy and the crossing-side soffit have different heights.
        Check(Abs(sight.CameraY(-10.030f, .9f, -17.353f, -10.030f, 6, -17.353f)-2.35f) < .002f,
              "Low ceiling matches the canopy over the Plzeňská bay");
        Check(Abs(sight.CameraY(-2.828f, .9f, -16.584f, -2.828f, 6, -16.584f)-4.128f) < .002f,
              "Crossing-side photo stays under the soffit");
        // Park against the bakery, facing away, and raise the lens toward the awning.
        const float x = -10.315f, z = -15.647f;
        float y = ground.Sample(x, z).Height;
        camera.Begin(x, y, z, -9.568f);
        var view = camera.Step(new PhotoControls { MouseY = -325 });
        Check(view.Constrained && !view.Enclosed && view.Y > y+1.9f && view.Y < 2.42f,
              "Photo lens inside GT or bakery awning");
        float chase = sight.CameraY(x, y+.9f, z, x+.32f, 5.87f, z-1.88f);
        Check(chase > y+1.9f && chase < 2.42f, "High chase intersects bakery");
        // Both endpoints outside, only the segment passes under the roof.
        var span = new SightLine(Array.Empty<DriveObstacle>(), null,
            "x,z,halfWidth,halfLength,yaw,ceiling\n0,0,1,1,0,3");
        float through = span.CameraY(-3, 1, 0, 3, 7, 0);
        Check(through > 3 && through < 4 && span.CameraY(-3,1,2,3,7,2) == 7,
              "Incorrect camera clearance across canopy");
        Check(span.CameraY(0,1,0,3,7,0) < 6 && span.CameraY(0,1,0,0,7,0) < 3,
              "Incorrect camera clearance from under canopy");
        var spin = new PhotoControls { DeltaTime = 1/60f, MouseX = 5 };
        camera.Begin(-6, ground.Sample(-6, -14).Height, -14, -9.568f);
        float previous = camera.Step(new PhotoControls { MouseY = -325 }).Y;
        for (int i = 0; i < 360; ++i)
        {
            float yNow = camera.Step(spin).Y;
            Check(Abs(yNow-previous) < .11f, "Photo jumps at the edge of a canopy");
            previous = yNow;
        }
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 3600; ++i) camera.Step(spin);
        Check(GC.GetAllocatedBytesForCurrentThread() == before, "Canopy orbit allocated memory");
        Console.WriteLine("PASS  Anděl high chase and photo orbit clear the Plzeňská canopy and corner soffit");
    }

    static void Allocations()
    {
        var w = Synthetic("alloc", (x, z) => .1f * x, new[] { new Box(0, -4, 12, .15f, 0) }, 1);
        var cam = w.Camera;
        cam.Begin(0, 0, 0, 0);
        var c = new PhotoControls { DeltaTime = 1 / 60f, MouseX = 3, MouseY = .5f, RadiusChange = .01f, FocalChange = .1f, RollChange = .05f };
        for (int i = 0; i < 200; ++i) cam.Step(c);
        long start = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 10000; ++i) cam.Step(c);
        long used = GC.GetAllocatedBytesForCurrentThread() - start;
        Check(used == 0, $"Step allocated {used} bytes");
        Console.WriteLine("PASS  10,000 steps with walls, a vehicle slot and slope allocate nothing");
    }

    static int Main()
    {
        try
        {
            Album.Check();
            Postcards();
            ClearGround();
            Limits();
            NearWall();
            SideChange();
            Enclosures();
            Passing();
            Slopes();
            Edge();
            SixStarts();
            Overhangs();
            GardenEdges();
            Allocations();
            Console.WriteLine($"PASS  photo camera: {views} validated views, {frames} swept frames, " +
                              $"{constrainedViews} constrained, {raisedViews} raised above the car");
            return 0;
        }
        catch (Exception e)
        {
            Console.Error.WriteLine("FAIL  " + e.Message);
            return 1;
        }
    }
}
