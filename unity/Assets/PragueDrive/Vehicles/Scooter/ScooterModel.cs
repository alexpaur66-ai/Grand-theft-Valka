using System;
using System.Collections.Generic;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>What happened to a ridden scooter in one step, most serious first wins.</summary>
    public enum ScooterEvent { None, Climbed, Bumped, Blocked, Crashed, KnockedOff }

    /// <summary>
    /// A shared e-scooter ridden standing up, in district XZ metres with yaw
    /// clockwise from +Z (the DriveObstacle convention). Own fixed-step
    /// physics, separate from the cars: a speed-limited motor, a hand brake,
    /// bicycle steering, kerbs taken by the front wheel and boxes for walls,
    /// posts, parked cars and moving traffic. Every number is a design value,
    /// not a measurement of a real scooter.
    /// </summary>
    public sealed class ScooterModel
    {
        internal const int Rate = 120;
        const float Dt = 1f / Rate;

        /// <summary>The motor and the controller hold 20 km/h, on the flat and downhill.</summary>
        public const float TopSpeed = 20f / 3.6f;
        public const float HalfWidth = .3f, HalfLength = .6f, Wheelbase = .9f;
        /// <summary>Highest step the front wheel climbs, and the lowest drop it rides off.</summary>
        public const float KerbUp = .15f, KerbDown = .32f;
        /// <summary>A rise above Kerb counts as a kerb and needs a run-up of RunUp m/s.</summary>
        public const float Kerb = .04f, RunUp = .9f;
        /// <summary>Hitting a wall, a step or a standing car faster than this throws the rider.</summary>
        public const float CrashSpeed = 4.2f;
        /// <summary>A car moving faster than this that touches the scooter knocks the rider off.</summary>
        public const float MovingCar = .8f;
        const float Accel = 1.6f, Power = 4.5f, Brake = 4f, Rolling = .25f, Air = .012f, Gravity = 9.81f;
        const float Reverse = .6f, Pivot = 50, SteerRate = 4, EdgeMargin = 2;
        const float CellSize = 8, CellMargin = 1.5f;

        readonly Func<float, float, DriveSurface> sample;
        readonly Dictionary<(int, int), List<DriveObstacle>> cells = new Dictionary<(int, int), List<DriveObstacle>>();
        readonly DriveObstacle[] traffic;
        DriveObstacle[] trafficBefore;
        float trafficSeconds;
        double ticks;
        float steer;

        public float X { get; private set; }
        public float Z { get; private set; }
        public float Yaw { get; private set; }
        /// <summary>Metres per second along the heading, negative when walked backwards.</summary>
        public float Speed { get; private set; }
        public float YawRate { get; private set; }
        public float GroundY { get; private set; }
        public DriveSurfaceKind Surface { get; private set; }
        public float Distance { get; private set; }
        /// <summary>Speed at the last crash or knock, for the fall and the message.</summary>
        public float Impact { get; private set; }
        public DriveObstacle Box => new DriveObstacle(X, Z, HalfWidth, HalfLength, Yaw);
        Vector2 Heading => new Vector2(Sin(Yaw * (PI / 180)), Cos(Yaw * (PI / 180)));

        /// <param name="traffic">Live boxes of moving vehicles (StreetVehicles.Boxes), read each step.</param>
        public ScooterModel(Func<float, float, DriveSurface> sample, DriveObstacle[] obstacles,
                            DriveObstacle[] traffic = null)
        {
            this.sample = sample ?? throw new ArgumentNullException(nameof(sample));
            this.traffic = traffic ?? Array.Empty<DriveObstacle>();
            trafficBefore = (DriveObstacle[])this.traffic.Clone();
            if (obstacles != null) foreach (var box in obstacles) Index(in box);
        }

        static (int, int) Cell(float x, float z) => ((int)Floor(x / CellSize), (int)Floor(z / CellSize));

        void Index(in DriveObstacle box)
        {
            if (box.HalfWidth <= 0 || box.HalfLength <= 0) return;
            float dx = CellMargin + Abs(box.C) * box.HalfWidth + Abs(box.S) * box.HalfLength;
            float dz = CellMargin + Abs(box.S) * box.HalfWidth + Abs(box.C) * box.HalfLength;
            var (x0, z0) = Cell(box.X - dx, box.Z - dz);
            var (x1, z1) = Cell(box.X + dx, box.Z + dz);
            for (int i = x0; i <= x1; i++)
            for (int k = z0; k <= z1; k++)
            {
                if (!cells.TryGetValue((i, k), out var list)) cells[(i, k)] = list = new List<DriveObstacle>();
                list.Add(box);
            }
        }

        /// <summary>Stand the scooter at a pose, at rest. Also clears the traffic history.</summary>
        public void Place(float x, float z, float yaw)
        {
            X = x;
            Z = z;
            Yaw = (float)Math.IEEERemainder(yaw, 360);
            Speed = YawRate = steer = Impact = 0;
            Distance = 0;
            ticks = 0;
            var ground = sample(x, z);
            GroundY = ground.Height;
            Surface = ground.Kind;
            Array.Copy(traffic, trafficBefore, traffic.Length);
            trafficSeconds = 0;
        }

        /// <summary>True when the scooter at this pose touches nothing solid and stays off the map edge.</summary>
        public bool Fits(float x, float z, float yaw) =>
            FreeDriveMap.EdgeDistance(x, z) >= EdgeMargin &&
            Blocker(new DriveObstacle(x, z, HalfWidth, HalfLength, yaw), out _) == Hit.None;

        /// <summary>True when a square of this half size at the point touches no wall, post or car.</summary>
        public bool Free(float x, float z, float half) =>
            FreeDriveMap.EdgeDistance(x, z) >= EdgeMargin &&
            Blocker(new DriveObstacle(x, z, half, half, 0), out _) == Hit.None;

        /// <summary>Top speed the rider can hold on this surface (design).</summary>
        public static float Cap(DriveSurfaceKind kind) => kind switch
        {
            DriveSurfaceKind.Cobble => 15f / 3.6f,
            DriveSurfaceKind.Gravel => 12f / 3.6f,
            DriveSurfaceKind.Grass => 8f / 3.6f,
            _ => TopSpeed,
        };

        enum Hit { None, Still, Moving }

        Hit Blocker(in DriveObstacle box, out float carSpeed)
        {
            carSpeed = 0;
            if (cells.TryGetValue(Cell(box.X, box.Z), out var list))
                foreach (var o in list)
                    if (DriveObstacle.Overlap(in box, in o, 0)) return Hit.Still;
            for (int i = 0; i < traffic.Length; i++)
            {
                if (!DriveObstacle.Overlap(in box, in traffic[i], 0)) continue;
                carSpeed = TrafficSpeed(i);
                return carSpeed > MovingCar ? Hit.Moving : Hit.Still;
            }
            return Hit.None;
        }

        float TrafficSpeed(int i)
        {
            if (!(trafficSeconds > 0) || i >= trafficBefore.Length) return 0;
            var a = trafficBefore[i];
            var b = traffic[i];
            if (a.HalfWidth == 0 || b.HalfWidth == 0) return 0;
            return Sqrt((b.X - a.X) * (b.X - a.X) + (b.Z - a.Z) * (b.Z - a.Z)) / trafficSeconds;
        }

        float Height(Vector2 p) => sample(p.X, p.Y).Height;

        /// <summary>
        /// Advance by wall-clock seconds. Throttle and brake from 0 to 1,
        /// steer from -1 (left) to 1 (right). Brake held at a standstill walks
        /// the scooter backwards. The traffic boxes must already be stepped
        /// for this frame.
        /// </summary>
        public ScooterEvent Step(float seconds, float throttle, float brake, float steerInput)
        {
            if (!(seconds > 0) || float.IsInfinity(seconds)) return ScooterEvent.None;
            trafficSeconds = seconds;
            var result = ScooterEvent.None;
            // The scooter never moves into a car, so any overlap now means a
            // car moved into the scooter during this frame.
            for (int i = 0; i < traffic.Length; i++)
                if (DriveObstacle.Overlap(Box, in traffic[i], 0))
                {
                    Impact = Max(Abs(Speed), TrafficSpeed(i));
                    Speed = YawRate = 0;
                    result = ScooterEvent.KnockedOff;
                    break;
                }
            if (result == ScooterEvent.None)
            {
                throttle = Math.Clamp(throttle, 0, 1);
                brake = Math.Clamp(brake, 0, 1);
                steerInput = Math.Clamp(steerInput, -1, 1);
                ticks += Math.Min((double)seconds, .25) * Rate;
                int count = (int)(ticks + .00001);
                ticks -= count;
                for (int i = 0; i < count; i++)
                {
                    var tick = Tick(throttle, brake, steerInput);
                    if (tick > result) result = tick;
                    if (result >= ScooterEvent.Crashed) break;
                }
            }
            Array.Copy(traffic, trafficBefore, traffic.Length);
            return result;
        }

        ScooterEvent Tick(float throttle, float brake, float steerInput)
        {
            var dir = Heading;
            // Grade along the deck. A kerb between the probes is a bend in
            // the profile, not a slope: ignore it.
            var here = new Vector2(X, Z);
            float ahead = Height(here + dir * .5f), middle = Height(here), behind = Height(here - dir * .5f);
            float grade = Abs(ahead - 2 * middle + behind) > .06f ? 0 : Math.Clamp(ahead - behind, -.3f, .3f);
            float cap = Cap(Surface);
            float v = Speed;
            if (throttle > 0)
            {
                // The controller cuts the motor at the cap, so it never pulls past it.
                // Power-limited above walking pace, so hills slow it down.
                float motor = v < cap ? throttle * Math.Min(Accel, Power / Math.Max(.1f, v)) : 0;
                v += (motor - Gravity * grade * .8f - Rolling - Air * v * v) * Dt;
                if (v > cap && Speed <= cap) v = cap;
            }
            else if (brake > 0 && v <= .05f)
            {
                // Walk it backwards: a foot on the ground, slow.
                v = Math.Max(-Reverse, v - 1.5f * Dt);
            }
            else if (brake > 0)
                v = Math.Max(0, v - brake * Brake * Dt);
            else if (Abs(v) < .1f)
                v = 0; // a foot goes down and holds it, uphill or down
            else
                v -= Sign(v) * (Rolling + Air * v * v) * Dt + Gravity * grade * .8f * Dt;
            if (v > cap) v = Math.Max(cap, Speed - Brake * Dt);
            if (v < 0 && throttle > 0) v = Math.Min(0, v + Brake * Dt);
            Speed = Math.Clamp(v, -Reverse, TopSpeed);

            steer += Math.Clamp(steerInput - steer, -SteerRate * Dt, SteerRate * Dt);
            float turnLock = (30 - 21 * Math.Clamp(Abs(Speed) / TopSpeed, 0, 1)) * (PI / 180);
            YawRate = Abs(Speed) < .3f
                ? steerInput * Pivot
                : Speed / Wheelbase * Tan(steer * turnLock) * (180 / PI);
            Yaw = (float)Math.IEEERemainder(Yaw + YawRate * Dt, 360);
            if (Speed == 0) return ScooterEvent.None;
            return Move(Heading * (Speed * Dt));
        }

        ScooterEvent Move(Vector2 delta)
        {
            var dir = Heading;
            var here = new Vector2(X, Z);
            var next = here + delta;
            float lead = Sign(Speed) * Wheelbase * .5f;
            float rise = Height(next + dir * lead) - Height(here + dir * lead);
            if (FreeDriveMap.EdgeDistance(next.X, next.Y) < EdgeMargin) return Stop(ScooterEvent.Blocked, false);
            if (rise > KerbUp || rise < -KerbDown) return Stop(ScooterEvent.Blocked, rise > 0);
            bool kerb = rise > Kerb;
            if (kerb && Abs(Speed) < RunUp) return Stop(ScooterEvent.Blocked, false);

            var hit = Blocker(new DriveObstacle(next.X, next.Y, HalfWidth, HalfLength, Yaw), out float carSpeed);
            if (hit == Hit.Moving)
            {
                Impact = Max(Abs(Speed), carSpeed);
                Speed = YawRate = 0;
                return ScooterEvent.KnockedOff;
            }
            if (hit == Hit.Still)
            {
                // Glance along a wall or a car side: keep the part of the
                // motion that stays clear, and the speed along it.
                Vector2 best = default;
                foreach (var part in new[] { new Vector2(delta.X, 0), new Vector2(0, delta.Y) })
                {
                    if (part.LengthSquared() <= best.LengthSquared() || part.LengthSquared() < 1e-10f) continue;
                    var at = here + part;
                    if (Blocker(new DriveObstacle(at.X, at.Y, HalfWidth, HalfLength, Yaw), out _) == Hit.None &&
                        Abs(Height(at) - GroundY) <= KerbUp && FreeDriveMap.EdgeDistance(at.X, at.Y) >= EdgeMargin)
                        best = part;
                }
                float kept = best.Length() / delta.Length();
                if (kept < .45f) return Stop(ScooterEvent.Bumped, true);
                next = here + best;
                Speed *= kept;
                kerb = false;
                // The wall turns the front wheel: run on along it.
                float along = Atan2(best.X * Sign(Speed), best.Y * Sign(Speed)) * (180 / PI);
                if (Blocker(new DriveObstacle(next.X, next.Y, HalfWidth, HalfLength, along), out _) == Hit.None)
                    Yaw = along;
            }
            if (kerb) Speed *= 1 - 1.8f * rise; // a 0.14 m kerb costs about a quarter of the speed
            Distance += Vector2.Distance(here, next);
            X = next.X;
            Z = next.Y;
            var ground = sample(X, Z);
            GroundY = ground.Height;
            Surface = ground.Kind;
            return hit == Hit.Still ? ScooterEvent.Bumped : kerb ? ScooterEvent.Climbed : ScooterEvent.None;
        }

        ScooterEvent Stop(ScooterEvent kind, bool solid)
        {
            float speed = Abs(Speed);
            Speed = YawRate = 0;
            if (solid && speed > CrashSpeed)
            {
                Impact = speed;
                return ScooterEvent.Crashed;
            }
            return kind;
        }
    }
}
