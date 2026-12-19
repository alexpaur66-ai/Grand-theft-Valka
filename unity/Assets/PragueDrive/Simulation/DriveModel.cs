using System;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>Player bodies share a road-level origin midway between the axles.</summary>
    public enum VehicleBody { Gt, Crossover, Saloon }

    /// <summary>
    /// Player vehicle in metres and seconds. Positive Z is forward at yaw zero.
    /// The origin is midway between the axles, directly above the road.
    /// Read angles as Unity Euler degrees, including positive X wheel spin.
    /// </summary>
    public sealed partial class DriveModel
    {
        public const float Axle = 1.24f, Track = .766f, TyreRadius = .309f;
        internal const float CrossoverTyreRadius = .32391f;
        internal const float Stopped = .05f;
        internal const float CrossHingeX = .845f, CrossHingeZ = .765f;
        public VehicleBody Body { get; private set; }
        public bool IsCrossover => Body == VehicleBody.Crossover;
        public bool IsSaloon => Body == VehicleBody.Saloon;
        // Distances from the car origin to each hub, in the car frame.
        // Keep the GT constants above for existing captures and tools.
        public float HalfWheelbase => IsCrossover ? 1.18584f : IsSaloon ? Saloon.HalfWheelbase : Axle;
        public float HalfTrack => IsCrossover ? .712785f : IsSaloon ? Saloon.HalfTrack : Track;
        public float WheelRadius => IsCrossover ? CrossoverTyreRadius : IsSaloon ? Saloon.TyreRadius : TyreRadius;
        // GT and crossover envelope. The longer saloon needs 30 mm extra at each end.
        public const float HalfWidth = .915f, HalfLength = 2.12f;
        public float ContactHalfLength => IsSaloon ? Saloon.HalfLength : HalfLength;
        public const float ManoeuvreKph = 15, ManoeuvreReverseKph = 8;
        public const float WallX = 8.15f, WallZ = 86f, CurbX = 5f, CurbHeight = .14f;

        // Preserve sub-millimetre increments at the far end of long streets.
        double worldX, worldZ;
        public float X => (float)worldX;
        public float Z => (float)worldZ;
        public float Yaw => yaw * Degrees;
        public float Speed { get; private set; } // Signed longitudinal speed (m/s).
        // Includes sliding and a conservative bound on the speed of a door
        // during a spin. Longitudinal speed alone can read zero mid-slide.
        internal float BodySpeed => Sqrt(Speed * Speed + sideSpeed * sideSpeed)
            + Abs(yawRate) * (ContactHalfLength + HalfWidth);
        public float Kph => Abs(Speed) * 3.6f;
        public float Rpm { get; private set; }
        public float SteerAngle => steer * Degrees;
        public float WheelAngle { get; private set; }
        public float Throttle { get; private set; }
        public bool Braking { get; private set; }
        public int Gear { get; private set; }
        public bool Reversing => Gear < 0;
        public float Slip { get; private set; }   // Normalized tyre scrub for sound and effects.
        public float Impact { get; private set; } // Normalized contact impulse, with decay.
        internal bool TouchedObstacle { get; private set; }
        internal bool RestoredSafePose { get; private set; }

        // Independent of lighting. The caller fades this value with a shower.
        // Like the ground sampler, it survives parking and route recovery.
        float wetness;
        public float Wetness
        {
            get => wetness;
            set => wetness = Clamp(value, 0, 1);
        }

        const float Degrees = 180f / PI;
        const int TickRate = 240;
        const float Dt = 1f / TickRate;
        const float ShiftTime = .16f;
        static readonly float[] Upshift = { 0, 8.5f, 14.4f, 19.5f };
        static readonly float[] Downshift = { 0, 0, 6.8f, 11.8f, 16.9f };
        static readonly float[] RpmRatio = { 0, 295, 205, 158, 129 };

        double ticks;
        float yaw, steer, sideSpeed, yawRate, reverseHold, shift, hand;
        readonly float[] spin = new float[4];

        public DriveModel() { Reset(); }

        /// <summary>Driving-feel preset. Standard leaves every number as built; the player can
        /// change it at any time, mid-drive, and keeps pose, speed and surfaces.</summary>
        public DriveFeel Feel { get => feel; set => feel = value.Name == null ? DriveFeel.Standard : value; }
        DriveFeel feel = DriveFeel.Standard;

        /// <summary>Angle in degrees between the way the car points and the way it travels, positive
        /// to the right. Zero below walking pace and when reversing. Read-only, for the camera.</summary>
        public float SlideAngle => Abs(Speed) < 2f || Reversing ? 0f : Atan2(sideSpeed, Speed) * Degrees;

        /// <summary>Start from rest on a clear piece of street, or return to the original spawn.</summary>
        public void Reset(float x = 3.2f, float z = -39f, float yaw = 0f)
        {
            worldX = x;
            worldZ = z;
            this.yaw = Wrap(yaw / Degrees);
            ticks = 0;
            Speed = sideSpeed = yawRate = steer = reverseHold = shift = hand = 0f;
            Throttle = Impact = Slip = WheelAngle = 0f;
            TouchedObstacle = RestoredSafePose = false;
            Gear = 1;
            Braking = false;
            Rpm = 900f;
            Array.Clear(spin, 0, spin.Length);
            ResetRide();
        }

        // Legacy two-car toggle. Other callers can select the body explicitly.
        internal bool TrySwitchVehicle() =>
            TrySwitchVehicle(Body == VehicleBody.Gt ? VehicleBody.Crossover : VehicleBody.Gt);

        // Keep pose, obstacles, ground and weather. Never move a parked car to
        // make room. Only the saloon can extend beyond the old footprint.
        internal bool TrySwitchVehicle(VehicleBody next)
        {
            if (!(BodySpeed <= Stopped) || next == Body) return false;
            if (next != VehicleBody.Gt && next != VehicleBody.Crossover && next != VehicleBody.Saloon) return false;
            if (next == VehicleBody.Saloon && !Fits(Saloon.HalfLength)) return false;
            Body = next;
            steer = WheelAngle = 0;
            Array.Clear(spin, 0, spin.Length);
            Park();
            return true;
        }

        // Settle a stopped car without moving its contact points or rewinding
        // the wheels. Called only after a door and landing are clear.
        internal void Park()
        {
            ticks = 0;
            Speed = sideSpeed = yawRate = reverseHold = shift = hand = 0;
            Throttle = Impact = Slip = 0;
            TouchedObstacle = RestoredSafePose = false;
            Gear = 1;
            Braking = false;
            Rpm = 900;
            ResetRide();
        }

        // At most 10.3 cm of forward travel per integration step at full speed.
        // Consume a wall-clock stall as 250 ms at most, avoiding catch-up bursts.
        // Pedals are 0..1, steer is -1..1 (positive turns right).
        public void Step(float seconds, float throttle, float brake, float steer, bool handbrake) =>
            Step(seconds, throttle, brake, steer, handbrake, false);

        public void Step(float seconds, float throttle, float brake, float steer, bool handbrake, bool manoeuvre)
        {
            if (!(seconds > 0) || float.IsInfinity(seconds)) return;
            ticks += Math.Min((double)seconds, .25) * TickRate;
            int count = (int)(ticks + .001);
            ticks -= count;
            TouchedObstacle = RestoredSafePose = false;
            if (count == 0) return;
            float gas = Clamp(throttle, 0, 1);
            float stop = Clamp(brake, 0, 1);
            float turn = Clamp(steer, -1, 1);
            for (int i = 0; i < count; ++i) Tick(gas, stop, turn, handbrake, manoeuvre);
        }

        void Tick(float gas, float stop, float turn, bool parking, bool manoeuvre)
        {
            float previous = Speed, speed = Abs(Speed);
            Impact *= Exp(-9f * Dt);
            shift = Max(0, shift - Dt);
            // Holding S changes from braking to reverse only after a short stop.
            reverseHold = stop > .05f && gas <= .05f && speed < .1f && !parking
                ? reverseHold + Dt : 0f;
            if (reverseHold >= .34f) Gear = -1;
            if (gas > .05f && speed < .1f && Reversing) Gear = 1;
            float drive = Reversing ? stop : gas;
            float brake = Reversing ? gas : stop;
            float limit = Reversing ? 7f : 24.5f;
            float dip = Sin(PI * shift / ShiftTime);
            float pull = Reversing ? -3.8f : (IsSaloon ? Saloon.GearPull[Gear] : IsCrossover ? 5.1f : 5.79f) * (1f - .24f * dip * dip) * feel.Pull;
            float brakeDecel = (IsSaloon ? Saloon.BrakeDecel : 9.6f) * feel.Brake;
            float drag = .32f + .054f * speed + .0011f * speed * speed + rollingResistance;
            // Hill hold keeps a stationary car from creeping between brake and throttle.
            float slope = speed >= .1f || drive > .05f ? 9.81f * grade / Sqrt(1f + grade * grade) : 0;
            float torqueFactor = 1f - .66f * speed * speed / (limit * limit);
            if (manoeuvre && drive > .05f && brake <= .05f && !parking)
            {
                // Feather a held key for tight turns. Use the actual grade and
                // tyre resistance to ease onto the pedal or brake downhill.
                // Never alter steering, clamp velocity or request a gear change.
                float direction = Reversing ? -1 : 1;
                float target = (Reversing ? ManoeuvreReverseKph : ManoeuvreKph) / 3.6f;
                float demand = Clamp(2 * (target - direction * Speed), -2.2f, 1.9f) + drag + direction * slope;
                drive = Clamp(demand / Max(Abs(pull) * torqueFactor, .1f), 0, drive);
                brake = Clamp(-demand / brakeDecel, brake, 1);
            }
            Braking = parking || brake > .05f;
            hand = Approach(hand, parking ? 1f : 0f, parking ? 19f : 10f);
            Throttle = Approach(Throttle, Braking ? 0f : drive, 13f);
            float push = Braking ? 0f : pull * Throttle * torqueFactor;
            // A light pedal requests the same deceleration on each surface.
            // Limit hard stops by tyre grip. The lever locks only the rear axle.
            float availableGrip = roadGrip;
            if (wetness > 0)
            {
                // Ease in the loss above walking pace as the tyres have less
                // time to clear water. Wet stone loses more grip than asphalt.
                float loss = .12f + .05f * SurfaceWeight(DriveSurfaceKind.Cobble);
                availableGrip -= loss * wetness * Clamp((speed - 2f) / 5f, 0, 1);
            }
            float friction = drag + Max(hand * 4.15f * availableGrip, Min(brake, availableGrip) * brakeDecel);
            if (IsSaloon)
            {
                push = SaloonTraction(push, speed);
                friction += SaloonEngineBrake(speed, Throttle, shift > 0);
            }
            float effort = push - slope;
            Speed = Resist(Speed + effort * Dt, friction * Dt);

            // A bicycle model with a separate grip budget at each axle. Compute
            // slip from the velocity of each contact patch across its wheel.
            // Relaxing the rear tyres with Space allows steering into a slide.
            float fullLock = SteeringLock(speed) * feel.Lock;
            steer = Approach(steer, turn * fullLock, (Abs(turn) > .01f ? 10f : 16f) * feel.SteerRate);
            float sc = Cos(steer), ss = Sin(steer);
            float frontSlip = Speed * ss - (sideSpeed + yawRate * HalfWheelbase) * sc;
            float rearSlip = yawRate * HalfWheelbase - sideSpeed;
            float reference = Max(3.5f, speed);
            float grip = availableGrip * (1f - .15f * brake) * feel.Grip;
            float frontCap = IsSaloon ? Saloon.FrontCap : 5.65f;
            float front = Clamp((IsSaloon ? Saloon.FrontStiffness : 90f) * feel.Stiffness * frontSlip / reference, -frontCap * grip, frontCap * grip);
            float rearLimit = (IsSaloon ? Saloon.RearCap : 6.1f) * grip * feel.RearGrip * (1f - Min(.9f, .65f * feel.HandbrakeSlide) * hand);
            float rear = Clamp(((IsSaloon ? Saloon.RearStiffness : 94f) * feel.Stiffness - 68f * hand) * rearSlip / reference, -rearLimit, rearLimit);
            float lateral = front * sc + rear;
            float torque = HalfWheelbase * (front * sc - rear);
            // The lighter rear brake carries speed into the slide. Allow a
            // little extra yaw with the rear locked, keeping the exit catchable.
            float yawLimit = Min(2.1f, (11.2f * grip + hand) / Max(1f, speed));
            yawRate = Clamp(yawRate + torque / ((IsSaloon ? Saloon.YawInertia : 1.65f) * feel.YawInertia) * Dt, -yawLimit, yawLimit);
            if (feel.YawDamping > 0f) yawRate *= Exp(-feel.YawDamping * Dt);
            float scrub = Max(Abs(frontSlip), Abs(rearSlip));
            float skid = Max(hand * speed / 7f, (scrub - .55f) / 3.5f);
            Slip = Approach(Slip, Clamp(skid, 0f, 1f), 11f);

            Speed -= front * ss * Dt;
            sideSpeed += lateral * Dt;
            float s = Sin(yaw), c = Cos(yaw);
            float vx = Speed * s + sideSpeed * c, vz = Speed * c - sideSpeed * s;
            double oldX = worldX, oldZ = worldZ;
            float oldYaw = yaw;
            worldX += vx * Dt;
            worldZ += vz * Dt;
            yaw = Wrap(yaw + yawRate * Dt);
            s = Sin(yaw);
            c = Cos(yaw);
            if (!ResolveContacts(s, c, ref vx, ref vz))
            {
                // Wedged between two obstacles. Restore the last safe pose.
                RestoredSafePose = true;
                worldX = oldX;
                worldZ = oldZ;
                yaw = oldYaw;
                s = Sin(yaw);
                c = Cos(yaw);
                vx = vz = yawRate = 0f;
            }
            Speed = Clamp(vx * s + vz * c, -7, 24.5f);
            sideSpeed = vx * c - vz * s;
            if (Abs(Speed) < .02f && Abs(sideSpeed) < .02f && (Braking || drive < .05f))
                Speed = sideSpeed = yawRate = 0f;

            UpdateRide(s, c, previous, lateral);
            UpdateWheels();
            UpdateGearbox();
        }

        void UpdateGearbox()
        {
            float speed = Abs(Speed);
            int previous = Gear;
            if (!Reversing)
            {
                if (speed < .24f) Gear = 1;
                else if (Gear < 4 && speed > (IsSaloon ? Saloon.Upshift : Upshift)[Gear]) ++Gear;
                else if (Gear > 1 && speed < (IsSaloon ? Saloon.Downshift : Downshift)[Gear]) --Gear;
            }
            if (Gear != previous) shift = ShiftTime;
            float goal = 900f + speed * (Reversing ? 430f : (IsSaloon ? Saloon.RpmRatio : RpmRatio)[Gear]) + Throttle * 550f;
            Rpm = Approach(Rpm, Min(6800f, goal), shift > 0 ? 16f : 9f);
        }

        // A pedestrian hit has no contact geometry. Reuse the impact thump
        // so the driver hears it. Speed in m/s.
        internal void Strike(float speed)
        {
            if (speed > 0) Impact = Max(Impact, Clamp(speed / 20f, .15f, .6f));
        }

        // Wheel order is front left, front right, rear left, rear right.
        internal float Side(int i) => (i & 1) == 0 ? -HalfTrack : HalfTrack;
        internal float End(int i) => i < 2 ? HalfWheelbase : -HalfWheelbase;
        public float WheelRollAngle(int index) => spin[index];

        // Virtual bicycle lock in radians. The inner tyre, not the centre,
        // sets the mechanical limit. Keep the normal high-speed assistance.
        internal float SteeringLock(float speed)
        {
            float fullLock = .637f / (1 + .0049f * speed * speed);
            return IsSaloon ? Min(fullLock, Saloon.RackLock) : fullLock;
        }

        public float WheelSteerAngle(int index)
        {
            if (index >= 2) return 0f;
            float tan = Tan(steer);
            return Atan2(tan, 1f - Side(index) * tan / (2f * HalfWheelbase)) * Degrees;
        }

        void UpdateWheels()
        {
            float factor = Dt * Degrees / WheelRadius;
            WheelAngle = (WheelAngle + Speed * factor) % 360f;
            for (int i = 0; i < 4; ++i)
            {
                float angle = WheelSteerAngle(i) / Degrees;
                float rolling = (Speed - Side(i) * yawRate) * Cos(angle)
                    + (sideSpeed + End(i) * yawRate) * Sin(angle);
                if (i >= 2) rolling *= 1f - hand;
                spin[i] = (spin[i] + rolling * factor) % 360f;
            }
        }

        static float Resist(float v, float amount) => Sign(v) * Max(0f, Abs(v) - amount);
        static float Wrap(float radians) => IEEERemainder(radians, 2 * PI);
        static float Clamp(float v, float lo, float hi) => v > lo ? Min(v, hi) : lo;
        static float Approach(float v, float target, float rate) => target + (v - target) * Exp(-rate * Dt);
    }
}
