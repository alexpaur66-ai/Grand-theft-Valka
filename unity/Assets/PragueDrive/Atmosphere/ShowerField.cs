using System;
using System.Numerics;
using System.Runtime.InteropServices;
using static System.MathF;

namespace PragueDrive
{
    // One mesh of stationary seeds. The shader advances the falling drops,
    // pavement rebounds and short wakes from the two rear tyres.
    sealed class ShowerField
    {
        internal const int Drops = 11264, NearDrops = 3072;
        internal const int Period = 128, Span = 32;
        const int Cell = 4, Side = 8, PerCell = 16;
        internal const int Impacts = Side * Side * PerCell;
        internal const int SprayCount = 512;
        internal const int Quads = Drops + Impacts + SprayCount;
        internal const int MaxVisibleRoofs = 24;

        [StructLayout(LayoutKind.Sequential)]
        internal readonly struct Vertex
        {
            public readonly Vector3 Origin;
            public readonly Vector4 Motion;
            public readonly Vector2 Corner;

            public Vertex(Vector3 origin, Vector4 motion, int x, int y)
            {
                Origin = origin;
                Motion = motion;
                Corner = new Vector2(x, y);
            }
        }

        internal readonly Vertex[] Vertices = new Vertex[Quads * 4];
        readonly Func<float, float, DriveSurface> ground;
        int left, bottom;
        bool ready;

        // A private stream per cell makes returning to a street independent of
        // frame count, camera cuts, teleports and the route taken to get there.
        static float Next(ref uint seed)
        {
            unchecked
            {
                uint bits = seed += 0x9e3779b9u;
                bits = (bits ^ (bits >> 16)) * 0x7feb352du;
                bits = (bits ^ (bits >> 15)) * 0x846ca68bu;
                return ((bits ^ (bits >> 16)) >> 8) * (1f / 16777216);
            }
        }

        internal ShowerField(Func<float, float, DriveSurface> sample)
        {
            ground = sample ?? throw new ArgumentNullException(nameof(sample));
            uint seed = 23417;
            for (int i = 0; i < Drops; ++i)
            {
                var p = new Vector3(Next(ref seed), Next(ref seed), Next(ref seed)) * Span;
                // Whole tile crossings per period keep the motion continuous
                // at the clock wrap. Negative sizes select the denser near tile.
                var velocity = new Vector3(3 + Floor(4 * Next(ref seed)), -28 - Floor(12 * Next(ref seed)),
                    1 + Floor(3 * Next(ref seed))) * (Span / (float)Period);
                float size = .35f + .65f * Next(ref seed);
                Quad(i, p, new Vector4(velocity, i < NearDrops ? -size : size));
            }

            // Zero vertical speed tags tyre spray. Fan coordinates are lateral
            // offset, lift and spread. Signed size selects a wheel and negative
            // frequencies mark the softer mist between individual highlights.
            for (int i = 0; i < SprayCount; ++i)
            {
                var fan = new Vector3((Next(ref seed) - .5f) * .17f, .8f + Next(ref seed) * .75f,
                                     -.045f + Next(ref seed) * .27f);
                float rate = (640 + Floor(256 * Next(ref seed))) / Period;
                float size = (.4f + .6f * Next(ref seed)) * ((i & 1) == 0 ? -1 : 1);
                var motion = new Vector4(Next(ref seed), 0, i % 3 == 0 ? -rate : rate, size);
                Quad(Drops + Impacts + i, fan, motion);
            }
        }

        // The two tyres can straddle a curb. Suppress an unloaded wheel,
        // soft ground, reverse and any lens inside or ahead of the car.
        internal float SprayLevel(float x, float y, float z, float speed, float behind)
        {
            float amount = Level((speed - 2.5f) / 13) * Level((behind - 1.5f) / 2);
            if (amount == 0) return 0;
            var surface = ground(x, z);
            if (surface.Kind > DriveSurfaceKind.Sidewalk) return 0;
            return amount * Level(1 - Abs(y - surface.Height) / .035f);
        }

        void Quad(int index, Vector3 p, Vector4 motion)
        {
            int v = 4 * index;
            Vertices[v] = new Vertex(p, motion, -1, -1);
            Vertices[v + 1] = new Vertex(p, motion, 1, -1);
            Vertices[v + 2] = new Vertex(p, motion, -1, 1);
            Vertices[v + 3] = new Vertex(p, motion, 1, 1);
        }

        // Ring of 4 m squares. A changed row is already beyond the shader's
        // 12 m splash fade, even when the eye lies on a cell boundary.
        internal bool Centre(float eyeX, float eyeZ)
        {
            int x0 = (int)Floor(eyeX / Cell) - Side / 2;
            int z0 = (int)Floor(eyeZ / Cell) - Side / 2;
            if (ready && x0 == left && z0 == bottom) return false;
            for (int z = z0; z < z0 + Side; ++z)
            for (int x = x0; x < x0 + Side; ++x)
            {
                if (ready && x >= left && x < left + Side && z >= bottom && z < bottom + Side) continue;
                int slot = (z & (Side - 1)) * Side + (x & (Side - 1));
                uint seed = unchecked((uint)x * 0x85ebca6bu + (uint)z * 0xc2b2ae35u);
                for (int i = 0; i < PerCell; ++i)
                {
                    float px = Cell * (x + Next(ref seed)), pz = Cell * (z + Next(ref seed));
                    var surface = ground(px, pz);
                    float phase = Next(ref seed), frequency = (96 + Floor(128 * Next(ref seed))) / Period;
                    float size = .5f + Next(ref seed) * .5f;
                    if (surface.Kind > DriveSurfaceKind.Sidewalk) size = 0;
                    var motion = new Vector4(phase, frequency, Next(ref seed), size);
                    Quad(Drops + slot * PerCell + i, new Vector3(px, surface.Height, pz), motion);
                }
            }
            left = x0;
            bottom = z0;
            ready = true;
            return true;
        }

        internal static float Ramp(float current, bool enabled, float dt)
        {
            current = Level(current);
            if (!(dt > 0) || float.IsInfinity(dt)) return current;
            return Level(current + (enabled ? dt : -dt));
        }

        // The same oriented footprints as the camera. Feather inside the
        // edge so the rain bed and the road grip change over a short crossing.
        internal static float CoverAt(ReadOnlySpan<(DriveObstacle area, float height)> roofs,
                                      float x, float y, float z)
        {
            float cover = 0;
            foreach (var (roof, height) in roofs)
            {
                if (y >= height) continue;
                float dx = x - roof.X, dz = z - roof.Z;
                float depthX = roof.HalfWidth - Abs(dx * roof.C - dz * roof.S);
                float depthZ = roof.HalfLength - Abs(dx * roof.S + dz * roof.C);
                cover = Max(cover, Level(Min(depthX, depthZ) / .75f));
            }
            return cover;
        }

        // The pane may clear the canopy before the tyres. Sample each car's
        // own windscreen centre instead of using the camera or the axles.
        internal static float GlassRain(float rain, ReadOnlySpan<(DriveObstacle area, float height)> roofs,
                                        DriveModel car) => GlassRain(rain, roofs, RidePose.Of(car));

        internal static float GlassRain(float rain, ReadOnlySpan<(DriveObstacle area, float height)> roofs,
                                        in RidePose pose)
        {
            if (rain <= 0) return 0;
            const float radians = PI / 180;
            float yaw = pose.Yaw * radians;
            if (pose.Body != VehicleBody.Gt)
            {
                // Midpoint of the centre column of each fitted windscreen.
                var rotation = Quaternion.CreateFromYawPitchRoll(yaw, pose.Pitch * radians, pose.Roll * radians);
                var local = pose.Crossover ? new Vector3(0, 1.1825f - .508f, .7443f)
                    : new Vector3(0, 1.1325f - .508f, .650f);
                var centre = Vector3.Transform(local, rotation);
                return rain * (1 - CoverAt(roofs, (float)pose.X + centre.X, pose.BodyHeight + .508f + centre.Y, (float)pose.Z + centre.Z));
            }
            return rain * (1 - CoverAt(roofs, (float)pose.X + .65f * Sin(yaw), pose.BodyHeight + 1.055f,
                                       (float)pose.Z + .65f * Cos(yaw)));
        }

        internal static float WheelCover(ReadOnlySpan<(DriveObstacle area, float height)> roofs, DriveModel car)
        {
            float sin = Sin(car.Yaw * (PI / 180)), cos = Cos(car.Yaw * (PI / 180));
            float cover = 0;
            for (int i = 0; i < 4; ++i)
            {
                float side = car.Side(i), end = car.End(i);
                cover += CoverAt(roofs, car.X + side * cos + end * sin, car.WheelHeight(i) - car.WheelRadius,
                                 car.Z - side * sin + end * cos);
            }
            return .25f * cover;
        }

        // Run-in and wet tyres can still make a sheltered road damp.
        internal static float RoadWetness(float rain, float cover) => rain * (1 - .65f * cover);

        internal static bool NearEye(in DriveObstacle roof, float x, float z)
        {
            // Include the whole streak radius plus mirror offset and spray.
            const float radius = Span * .5f + 4;
            return Abs(x - roof.X) <= radius + Abs(roof.C) * roof.HalfWidth + Abs(roof.S) * roof.HalfLength &&
                   Abs(z - roof.Z) <= radius + Abs(roof.S) * roof.HalfWidth + Abs(roof.C) * roof.HalfLength;
        }

        internal static float Level(float value) => value > 0 ? Min(1, value) : 0;
        internal static float Clock(float seconds) => seconds > 0 && !float.IsInfinity(seconds) ? seconds % Period : 0;
    }
}
