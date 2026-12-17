using System;

namespace PragueDrive
{
    /// <summary>
    /// What the car view and cameras draw: the simulated pose one 240 Hz tick
    /// behind the wall clock, interpolated between two simulated ticks.
    /// Plain fields so it copies without allocating.
    /// </summary>
    public struct RidePose
    {
        public double X, Z;
        public float Yaw, BodyHeight, Pitch, Roll, SteerAngle, SteerFL, SteerFR;
        public float Height0, Height1, Height2, Height3; // wheel hub heights, FL FR RL RR
        public float Spin0, Spin1, Spin2, Spin3;         // wheel roll angles, degrees
        public VehicleBody Body;
        public bool Crossover => Body == VehicleBody.Crossover;

        public float WheelHeight(int i) => i == 0 ? Height0 : i == 1 ? Height1 : i == 2 ? Height2 : Height3;
        public float WheelRollAngle(int i) => i == 0 ? Spin0 : i == 1 ? Spin1 : i == 2 ? Spin2 : Spin3;
        public float WheelSteerAngle(int i) => i == 0 ? SteerFL : i == 1 ? SteerFR : 0f;

        public static RidePose Of(DriveModel car) => new RidePose
        {
            X = car.X, Z = car.Z, Yaw = car.Yaw, BodyHeight = car.BodyHeight, Pitch = car.Pitch, Roll = car.Roll,
            SteerAngle = car.SteerAngle, SteerFL = car.WheelSteerAngle(0), SteerFR = car.WheelSteerAngle(1),
            Height0 = car.WheelHeight(0), Height1 = car.WheelHeight(1), Height2 = car.WheelHeight(2), Height3 = car.WheelHeight(3),
            Spin0 = car.WheelRollAngle(0), Spin1 = car.WheelRollAngle(1), Spin2 = car.WheelRollAngle(2), Spin3 = car.WheelRollAngle(3),
            Body = car.Body,
        };

        // Angles take the shorter way round. Yaw is wrapped to ±180°; wheel
        // spin stays in DriveModel's (−360°, 360°) convention.
        public static RidePose Lerp(in RidePose a, in RidePose b, float u)
        {
            if (a.Body != b.Body) return b;
            static float L(float x, float y, float u) => x + (y - x) * u;
            static float A(float x, float y, float u)
            {
                float v = x + (float)Math.IEEERemainder(y - x, 360) * u;
                return (float)Math.IEEERemainder(v, 360);
            }
            static float S(float x, float y, float u) => (x + (float)Math.IEEERemainder(y - x, 360) * u) % 360f;
            return new RidePose
            {
                X = a.X + (b.X - a.X) * u, Z = a.Z + (b.Z - a.Z) * u,
                Yaw = A(a.Yaw, b.Yaw, u), BodyHeight = L(a.BodyHeight, b.BodyHeight, u),
                Pitch = L(a.Pitch, b.Pitch, u), Roll = L(a.Roll, b.Roll, u),
                SteerAngle = L(a.SteerAngle, b.SteerAngle, u), SteerFL = L(a.SteerFL, b.SteerFL, u), SteerFR = L(a.SteerFR, b.SteerFR, u),
                Height0 = L(a.Height0, b.Height0, u), Height1 = L(a.Height1, b.Height1, u),
                Height2 = L(a.Height2, b.Height2, u), Height3 = L(a.Height3, b.Height3, u),
                Spin0 = S(a.Spin0, b.Spin0, u), Spin1 = S(a.Spin1, b.Spin1, u), Spin2 = S(a.Spin2, b.Spin2, u), Spin3 = S(a.Spin3, b.Spin3, u),
                Body = b.Body,
            };
        }
    }

    /// <summary>
    /// Read-only presentation of DriveModel for any display rate. It mirrors
    /// DriveModel.Step's tick accumulator exactly and keeps two pose estimates,
    /// one tick apart. It never writes to the model, so physics, contacts and
    /// replays are unchanged. Cost: two struct copies and one lerp per frame.
    /// </summary>
    public sealed class RidePresentation
    {
        const int TickRate = 240; // DriveModel.TickRate
        // Furthest a car can honestly move in one tick: well above the 24.5 m/s
        // drive limit plus slides. A larger step is a teleport or recovery
        // that a caller forgot to Snap; draw it unblended rather than streak.
        const double MaxTickTravel = 60.0 / TickRate;
        double ticks;             // mirror of DriveModel.ticks
        RidePose previous, latest, shown;

        public RidePose Pose => shown;
        /// <summary>Simulation ticks consumed by the last Advance.</summary>
        public int LastTicks { get; private set; }
        /// <summary>Wall-clock fraction of a tick past the latest simulated tick, 0..1.</summary>
        public float Fraction => (float)Math.Max(0, Math.Min(1, ticks));
        /// <summary>True when the last Advance drew the latest tick unblended.</summary>
        public bool Snapped { get; private set; }

        public RidePresentation(DriveModel car) => Snap(car);

        /// <summary>Times Advance snapped by itself: a body change or a teleport without Snap.</summary>
        public int GuardSnaps { get; private set; }

        /// <summary>
        /// Call after DriveModel.Reset, after a successful WalkModel.TryExit
        /// (it calls Park), after TrySwitchVehicle, after any teleport or
        /// recovery, and on entering the car. All drop DriveModel's partial tick.
        /// </summary>
        public void Snap(DriveModel car)
        {
            ticks = 0;
            LastTicks = 0;
            latest = RidePose.Of(car);
            previous = latest;
            shown = latest;
            Snapped = true;
        }

        /// <summary>
        /// Call once right after DriveModel.Step with the same seconds. Not
        /// called while paused, so the drawn pose holds.
        /// </summary>
        public void Advance(DriveModel car, float seconds)
        {
            // A switch also cleared the model's fractional tick. Catch
            // missed Snap calls even on a paused or sub-tick frame.
            bool changed = car.Body != latest.Body;
            if (changed)
            {
                GuardSnaps++;
                Snap(car);
            }
            Snapped = changed;
            if (!(seconds > 0) || float.IsInfinity(seconds)) { LastTicks = 0; return; }
            ticks += Math.Min((double)seconds, .25) * TickRate;
            int count = (int)(ticks + .001);
            ticks -= count;
            LastTicks = count;
            if (changed) return;
            if (count > 0)
            {
                var now = RidePose.Of(car);
                // Do not blend across a contact or a restored pose: draw what
                // the simulation resolved, including the impact itself.
                bool guard = Travel(latest, now) > MaxTickTravel * count + .05;
                if (guard) GuardSnaps++;
                if (guard || car.TouchedObstacle || car.RestoredSafePose)
                {
                    previous = latest = shown = now;
                    Snapped = true;
                    return;
                }
                // With one tick, the old latest pose is exactly one tick before
                // the new one. With several, estimate it on the frame's chord.
                previous = count == 1 ? latest : Before(latest, now, count, car.Speed, car.WheelRadius);
                latest = now;
            }
            shown = RidePose.Lerp(previous, latest, Fraction);
        }

        // The pose one tick before 'now' after several ticks in one frame, on
        // the chord from the last drawn tick. Over many ticks a wheel can turn
        // more than half a revolution, so whole turns are restored from the
        // speed before the spin is divided per tick.
        static double Travel(in RidePose a, in RidePose b) =>
            Math.Sqrt((a.X - b.X) * (a.X - b.X) + (a.Z - b.Z) * (a.Z - b.Z));

        static RidePose Before(in RidePose last, in RidePose now, int count, float speed, float wheelRadius)
        {
            float u = (count - 1f) / count;
            var p = RidePose.Lerp(last, now, u);
            float guess = speed * count / TickRate * (180f / (float)Math.PI / wheelRadius);
            p.Spin0 = Back(last.Spin0, now.Spin0, guess, count);
            p.Spin1 = Back(last.Spin1, now.Spin1, guess, count);
            p.Spin2 = Back(last.Spin2, now.Spin2, guess, count);
            p.Spin3 = Back(last.Spin3, now.Spin3, guess, count);
            return p;
        }

        static float Back(float last, float now, float guess, int count)
        {
            float turn = (float)Math.IEEERemainder(now - last, 360);
            turn += 360f * (float)Math.Round((guess - turn) / 360f);
            return (now - turn / count) % 360f;
        }
    }
}
