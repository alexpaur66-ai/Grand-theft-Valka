using System;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>
    /// First-person exploration in district XZ metres. Leave the GT parked
    /// and advance traffic against Body before calling Step on each frame.
    /// </summary>
    public sealed partial class WalkModel
    {
        const int Rate = 120;
        const float Dt = 1f / Rate, EyeHeight = 1.65f;
        readonly Func<float, float, DriveSurface> sample;
        DriveModel car;
        DriveObstacle parked;
        VehicleBody parkedBody;
        Vector2 point, velocity, residual;
        double ticks, distance;
        float eyeOffset, eyeRate, parkedYaw;

        public const float MaxExitSpeed = DriveModel.Stopped;

        public bool Active => car != null;
        public float X => point.X;
        public float Z => point.Y;
        public float GroundY { get; private set; }
        public float EyeY => GroundY + EyeHeight + eyeOffset;
        public float Yaw { get; private set; }
        public float Pitch { get; private set; }
        public float Speed { get; private set; }
        public float Distance => (float)distance;
        public DriveSurfaceKind Surface { get; private set; }
        public float CarDistance => Active ? Vector2.Distance(point, Center) : 0;
        public DriveObstacle Body => Active ? new DriveObstacle(X, Z, Half, Half, 0) : default;
        Vector2 Center => new Vector2(parked.X, parked.Z);
        Vector2 Right => new Vector2(parked.C, -parked.S);

        public WalkModel(DistrictGround ground, DriveObstacle[] moving = null, DriveObstacle[] residents = null,
                         string walkSteps = null)
            : this(ground.Sample, ground.Obstacles, moving, residents)
        {
            if (walkSteps != null) steps = DistrictGround.ReadRegions(walkSteps, "height");
        }

        internal WalkModel(Func<float, float, DriveSurface> sample, DriveObstacle[] obstacles,
                           DriveObstacle[] moving = null, DriveObstacle[] residents = null)
        {
            this.sample = sample;
            this.moving = moving ?? Array.Empty<DriveObstacle>();
            this.residents = residents ?? Array.Empty<DriveObstacle>();
            Index(obstacles);
        }

        // A flat has a separate contact set above the street. Keep the same
        // body, fixed step, swept collision and stair response as the walk in.
        internal WalkModel(float low, DriveObstacle[] walls, (DriveObstacle area, float height)[] floors)
            : this((x, z) => new DriveSurface(low, DriveSurfaceKind.Sidewalk), walls)
        {
            steps = floors;
        }

        internal void Arrive(DriveModel gt, Vector2 position, float facing)
        {
            Reset();
            car = gt;
            point = position;
            var support = Support(point, sample(point.X, point.Y));
            GroundY = support.Height;
            Surface = support.Kind;
            StopAndFace(facing);
        }

        internal void StopAndFace(float facing)
        {
            velocity = residual = default;
            Speed = eyeRate = eyeOffset = Pitch = 0;
            ticks = 0;
            Yaw = facing;
        }

        float Height(Vector2 p) => sample(p.X, p.Y).Height;

        // One curb is a step. A ramp too steep to stand on must remain
        // impassable even at low speeds or with tiny individual inputs.
        bool Footing(Vector2 at, float previous, out DriveSurface surface)
        {
            var terrain = sample(at.X, at.Y);
            surface = Support(at, terrain);
            if (FreeDriveMap.EdgeDistance(at.X, at.Y) < 2 || !(Abs(surface.Height - previous) <= .225f)) return false;
            // Keep the grade check on the terrain. The probes can straddle
            // two risers even though each individual step is walkable.
            float height = terrain.Height;
            var dx = new Vector2(.25f, 0);
            var dz = new Vector2(0, .25f);
            float a = Height(at-dx), b = Height(at+dx), c = Height(at-dz), d = Height(at+dz);
            float high = Max(height, Max(Max(a,b), Max(c,d)));
            float low = Min(height, Min(Min(a,b), Min(c,d)));
            return high-low <= .30f;
        }

        bool Passage(Vector2 from, Vector2 to, float level, bool includeCar, out DriveSurface landing)
        {
            landing = default;
            Vector2 leg = to - from;
            if (leg.LengthSquared() > Reach*Reach || Trace(from, leg, includeCar).Fraction < 1) return false;
            int count = Math.Max(1, (int)Ceiling(leg.Length() / .08f));
            for (int i = 0; i <= count; ++i)
            {
                Vector2 at = i == count ? to : from + leg*(i/(float)count);
                if (!Footing(at, level, out landing)) return false;
                level = landing.Height;
            }
            return true;
        }

        /// <summary>Try the driver's side, then the passenger's. Never move the car.</summary>
        public bool TryExit(DriveModel gt) => TryExit(gt, preview: false);

        // Garage assistance tests the same gaps, moving obstacles and escape
        // paths as F. Sampling a hint must leave both models untouched.
        internal bool HasExit(DriveModel gt)
        {
            var saved = parked;
            bool found = TryExit(gt, preview: true);
            parked = saved;
            return found;
        }

        // v3 driver pocket and discrete passenger-side fallback. The walker
        // is an axis-aligned 560 mm square even at an oblique car heading.
        Vector2 SaloonLanding(int side) => side < 0
            ? Center - Right * 1.34f + new Vector2(parked.S, parked.C) * .02f
            : Center + Right * 1.331f;

        bool TryExit(DriveModel gt, bool preview)
        {
            if (Active || !(gt.BodySpeed <= MaxExitSpeed)) return false;
            parked = gt.ContactBox;
            Vector2 forward = new Vector2(parked.S, parked.C);
            for (int side = -1; side <= 1; side += 2)
            {
                Vector2 outward = Right*side;
                Vector2 door = Center + outward*DriveModel.HalfWidth;
                Vector2 feet = gt.IsSaloon ? SaloonLanding(side) : door + outward*.72f;
                if (!Passage(door, feet, gt.BodyHeight, false, out var landing)) continue;
                // Leave an escape route on at least one side of the landing.
                if (!Passage(feet, feet + forward*.55f, landing.Height, true, out _) &&
                    !Passage(feet, feet - forward*.55f, landing.Height, true, out _) &&
                    !Passage(feet, feet + outward*.55f, landing.Height, true, out _)) continue;
                if (preview) return true;
                gt.Park();
                car = gt;
                parkedBody = gt.Body;
                point = feet;
                GroundY = landing.Height;
                Surface = landing.Kind;
                parkedYaw = Yaw = gt.Yaw;
                return true;
            }
            return false;
        }

        public bool CanEnter => CanEnterFrom(out _);

        internal bool AtParkedVehicle(DriveModel vehicle) =>
            Active && ReferenceEquals(car, vehicle) && car.X == parked.X && car.Z == parked.Z &&
            car.Yaw == parkedYaw && car.Body == parkedBody && car.BodySpeed <= MaxExitSpeed;

        bool CanEnterFrom(out float offset)
        {
            offset = 0;
            if (!AtParkedVehicle(car)) return false;
            offset = Vector2.Dot(point - Center, Right);
            if (Abs(offset) < DriveModel.HalfWidth) return false;
            Vector2 door = Center + Right*(Sign(offset)*DriveModel.HalfWidth);
            return Passage(door, point, car.BodyHeight, false, out _);
        }

        public bool TryEnter()
        {
            if (!CanEnter) return false;
            Reset();
            return true;
        }

        /// <summary>Cancel walking on travel or recovery.</summary>
        public void Reset()
        {
            car = null;
            ticks = distance = 0;
            Surface = default;
            point = velocity = residual = default;
            Pitch = Yaw = Speed = GroundY = eyeRate = eyeOffset = 0;
        }

        /// <summary>
        /// Movement axes from -1 to 1. Mouse deltas are degrees for this
        /// frame in Unity Euler conventions (positive pitch looks down).
        /// </summary>
        public void Step(float seconds, float forward, float right, bool sprint, float yawDelta, float pitchDelta)
        {
            if (!Active || !(seconds > 0) || float.IsInfinity(seconds)) return;
            Yaw = IEEERemainder(Yaw + yawDelta, 360);
            Pitch = Math.Clamp(Pitch + pitchDelta, -82, 82);
            float radians = Yaw * (PI/180), s = Sin(radians), c = Cos(radians);
            var input = new Vector2(forward*s + right*c, forward*c - right*s);
            float speed = sprint ? 4.6f : 1.68f;
            Vector2 target = input * (speed / Max(1, input.Length()));
            ticks += Math.Min((double)seconds, .25) * Rate;
            int count = (int)(ticks + .00001);
            ticks -= count;
            for (int i = 0; i < count; ++i) Tick(target);
        }

        void Tick(Vector2 target)
        {
            Vector2 change = target - velocity;
            float acceleration = target == Vector2.Zero ? 20 : 11;
            velocity += change * Min(1, acceleration*Dt / Max(.0001f, change.Length()));
            float rise = 0;
            Speed = 0;
            if (velocity.LengthSquared() > 1e-6f)
            {
                Vector2 next = Slide(point);
                if (Footing(next, GroundY, out var floor))
                {
                    float travel = Vector2.Distance(next, point);
                    distance += travel;
                    Speed = travel > 0 ? velocity.Length() : 0;
                    rise = floor.Height - GroundY;
                    GroundY = floor.Height;
                    Surface = floor.Kind;
                    point = next;
                }
                else velocity = residual = default;
            }
            // Follow gradual grades. A critically damped eye eases over a
            // step without imposing any head bob on level pavement.
            float grade = Speed * Dt * .22f;
            eyeOffset -= rise - Math.Clamp(rise, -grade, grade);
            eyeRate -= (24*24*eyeOffset + 48*eyeRate) * Dt;
            eyeOffset += eyeRate*Dt;
        }
    }
}
