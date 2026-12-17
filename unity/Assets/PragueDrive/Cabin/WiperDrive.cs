using System;
using System.Numerics;

namespace PragueDrive
{
    // One crank drives both linkages. Complete a stroke if the shower ends
    // mid-sweep. DriveTime is stopped by the map, photo mode and focus loss.
    sealed class WiperDrive
    {
        public const float Stroke = 1.18f;
        public float Time { get; private set; }
        public float Rain { get; private set; }
        public float Sweep { get; private set; }

        // The glass fragment reconstructs the last blade contact from the two
        // most recent strokes, even if the camera was outside the car.
        const float NoStroke = -1000f;
        public float StrokeStart { get; private set; } = NoStroke;
        public float PreviousStroke { get; private set; } = NoStroke;
        public float AirSpeed { get; private set; }
        public float Creep { get; private set; }

        // Same row period and speed response as PragueRainGlass.hlsl.
        internal const float CreepStart = 8f, CreepRate = .0022f, CreepWrap = 1.536f;
        // Normalized derivative of Sweep. The return stroke is negative.
        public float SignedSpeed => moving ? MathF.Sin(2 * MathF.PI * elapsed / Stroke) : 0;

        // Keep the entire cleared interval between seat views, including
        // a turn at the far stop that falls between two rendered frames.
        public float Low { get; private set; }
        public float High { get; private set; }
        public void Presented() => Low = High = Sweep;

        float elapsed, dwell;
        bool moving;

        public void Step(float intensity, float driveTime, float speed = 0, bool restart = false)
        {
            if (restart || driveTime < Time)
            {
                moving = false;
                StrokeStart = PreviousStroke = NoStroke;
                Time = driveTime;
                elapsed = dwell = Sweep = Low = High = Creep = 0;
            }
            float dt = Math.Clamp(driveTime - Time, 0, .1f);
            Time = driveTime;
            Rain = Math.Clamp(intensity, 0, 1);
            AirSpeed = MathF.Abs(speed);
            if (Rain >= .02f)
                Creep = (Creep + CreepRate * MathF.Max(0, AirSpeed - CreepStart) * dt) % CreepWrap;
            if (!moving)
            {
                if (Rain < .02f) { dwell = 0; return; }
                dwell -= dt;
                if (dwell > 0) return;
                moving = true;
                elapsed = -dwell;
                PreviousStroke = StrokeStart;
                StrokeStart = MathF.Max(0, Time - elapsed);
            }
            else
            {
                if (elapsed < Stroke * .5f && elapsed + dt >= Stroke * .5f) High = 1;
                elapsed += dt;
            }

            if (elapsed < Stroke)
            {
                Sweep = .5f - .5f * MathF.Cos(2 * MathF.PI * elapsed / Stroke);
                Low = Math.Min(Low, Sweep);
                High = Math.Max(High, Sweep);
                return;
            }
            Low = Sweep = 0;
            moving = false;
            float light = 1 - Rain;
            dwell = .13f + 2.45f * light * light - (elapsed - Stroke);
        }

        // Coordinates in the windscreen's projected plane. X runs across
        // the coupe, S up the rake, both in metres. Invert the small crown
        // correction at each end of the blade using the baked glass profile.
        public const float Height = .082f;
        public const float Driver = -.107f, Passenger = .540f;
        public static readonly Vector3 Up = new Vector3(0, .60285f, -.797855f);
        public static readonly Vector3 Out = new Vector3(0, .797855f, .60285f);

        public static Vector3 Pane(float x, float s)
        {
            float v = s / .841005f;
            for (int i = 0; i < 3; i++)
            {
                float u = x / (.785f - .149f * v);
                v = (s - u * u * (.059006f - .063828f * v)) / .841005f;
            }
            float side = x / (.785f - .149f * v);
            return new Vector3(x, .801f + .507f * v - .008f * side * side,
                .985f - .671f * v - .080f * side * side * (1 - v));
        }

        public static float Limit(bool driver) => (driver ? 105 : 90) * (MathF.PI / 180);

        // A drop outside the blade band never sees that blade.
        public static float Contact(bool driver, float x, float s)
        {
            float across = (driver ? Driver : Passenger) - x, up = s - Height;
            float radius2 = across * across + up * up;
            if (up < 0 || radius2 < .108f * .108f || radius2 > .572f * .572f) return 2;
            return MathF.Atan2(up, across) / Limit(driver);
        }

        public readonly struct Arm
        {
            public readonly Vector3 Pivot, Hinge;
            public readonly Quaternion Spindle, Blade;

            public Arm(bool driver, float sweep)
            {
                float angle = Limit(driver) * sweep;
                float x = driver ? Driver : Passenger;
                float dx = -MathF.Cos(angle), ds = MathF.Sin(angle);
                Vector3 At(float r) => Pane(x + r * dx, Height + r * ds);
                Quaternion Along(Vector3 delta)
                {
                    var y = Vector3.Normalize(delta);
                    var z = Out - Vector3.Dot(y, Out) * y;
                    return Quaternion.CreateFromRotationMatrix(Matrix4x4.CreateWorld(Vector3.Zero, -z, y));
                }
                Pivot = At(0);
                Hinge = At(.340f);
                Spindle = Along(Hinge - Pivot);
                Blade = Along(At(.570f) - At(.110f));
            }
        }
    }
}
