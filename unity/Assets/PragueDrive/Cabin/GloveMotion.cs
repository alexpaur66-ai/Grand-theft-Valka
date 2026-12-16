using System;
using System.Numerics;

namespace PragueDrive
{
    // Follow the unwrapped wheel reading. A positive angle raises the
    // right hand. The left hand uses the same rig reflected in the column.
    sealed class GloveMotion
    {
        public readonly struct Grip
        {
            public readonly float Angle, Open;
            public Grip(float angle, float open = 0) { Angle = angle; Open = open; }
        }

        public Grip Left { get; private set; }
        public Grip Right { get; private set; }
        float previous, travel;

        public GloveMotion(float wheel)
        {
            previous = wheel;
            travel = Math.Clamp(wheel, -22, 22);
            Left = LeftStroke();
            Right = Stroke(travel);
        }

        Grip LeftStroke()
        {
            // Rest the left hand a little higher on the rim.
            var grip = Stroke(-travel);
            return new Grip(grip.Angle + 2, grip.Open);
        }

        static Grip Release(float start, float end, float distance, float span)
        {
            // At each end the hand matches the speed of the timber. Ease
            // through zero and slide back, opening the grip in mid-stroke.
            float t = distance / span;
            float feed = t < .2f ? 3.125f * t * t :
                t > .8f ? 1 - 3.125f * (1 - t) * (1 - t) : 1.25f * (t - .1f);
            float direction = start > end ? 1 : -1;
            float arc = start + direction * distance + (end - start - direction * span) * feed;
            return new Grip(arc, 4 * t * (1 - t));
        }

        static Grip Stroke(float angle)
        {
            // Both hands hold for the first 22 degrees. After the first
            // transfer, alternate 44 degree push and pull strokes.
            float arc = Math.Abs(angle);
            if (arc <= 22 || angle < 0 && arc <= 50) return new Grip(12 + angle);
            if (arc < 50) return Release(34, -6, arc - 22, 28);
            float phase = (arc - 50) % 88;
            if (angle > 0)
                return phase < 44 ? new Grip(-6 + phase) : Release(38, -6, phase - 44, 44);
            return phase < 44 ? Release(-38, 6, phase, 44) : new Grip(50 - phase);
        }

        static float Follow(float current, float target, float maxStep) =>
            current + Math.Clamp(target - current, -maxStep, maxStep);

        static Grip Move(Grip current, Grip target, float delta, float dt)
        {
            float arc = Follow(current.Angle, target.Angle, 410 * dt);
            // A stationary wheel always lets the fingers close again.
            float slip = Math.Abs(delta - (arc - current.Angle));
            float release = Math.Min(1, slip / (90 * dt)) * (.22f + .78f * target.Open);
            return new Grip(arc, Follow(current.Open, release, 11 * dt));
        }

        public void Step(float wheel, float seconds)
        {
            float dt = Math.Min(.1f, seconds);
            if (dt <= 0) return;
            float delta = wheel - previous;
            float reach = 210 * dt;
            // A key press can turn the rim a full revolution in 0.2 s at
            // parking speed. Let it slip without accelerating the shoulders.
            travel += Math.Clamp(delta, -reach, reach);
            if (previous * wheel < 0) travel = Math.Min(1, reach / Math.Abs(delta)) * wheel;
            else if (Math.Abs(wheel) <= 22) travel = wheel;
            else travel = Math.Clamp(travel, Math.Min(0, wheel), Math.Max(0, wheel));
            previous = wheel;
            Left = Move(Left, LeftStroke(), -delta, dt);
            Right = Move(Right, Stroke(travel), delta, dt);
        }

        public readonly struct Joint
        {
            public readonly Vector3 Point;
            public readonly Quaternion Rotation;

            public Joint(Vector3 point, Quaternion rotation)
            {
                Point = point;
                Rotation = rotation;
            }
        }

        public readonly struct Pose
        {
            public readonly Joint Palm, Thumb, Fingers, Sleeve;

            public Pose(Grip grip)
            {
                const float unit = MathF.PI / 180;
                var turn = Quaternion.CreateFromAxisAngle(Vector3.UnitZ, grip.Angle * unit);
                Vector3 At(float x, float y, float z) => Vector3.Transform(new Vector3(x, y, z), turn);
                Palm = new Joint(At(.176f, 0, 0), turn);
                Thumb = new Joint(At(.179f, -.022f, -.043f),
                    turn * Quaternion.CreateFromAxisAngle(Vector3.UnitX, -13 * grip.Open * unit));
                Fingers = new Joint(At(.200f, 0, -.014f),
                    turn * Quaternion.CreateFromAxisAngle(Vector3.UnitY, 7 * grip.Open * unit));

                // Two fixed bone lengths from wrist to shoulder. The elbow
                // bends down and a little outboard. Only the sleeve is drawn.
                const float forearm = .270f, upper = .285f;
                var wrist = At(.213f, -.076f, -.070f);
                var toShoulder = new Vector3(.178f, -.103f, -.512f) - wrist;
                float length = toShoulder.Length();
                var axis = toShoulder / length;
                var pole = new Vector3(.2f, -1, 0);
                var down = Vector3.Normalize(pole - Vector3.Dot(pole, axis) * axis);
                float along = (forearm * forearm - upper * upper + length * length) / (2 * length);
                var elbow = axis * along + down * MathF.Sqrt(forearm * forearm - along * along);
                var up = -elbow / forearm;
                var forward = Vector3.UnitZ - up.Z * up;
                var rotation = Matrix4x4.CreateWorld(Vector3.Zero, -forward, up);
                Sleeve = new Joint(wrist, Quaternion.CreateFromRotationMatrix(rotation));
            }
        }
    }
}
