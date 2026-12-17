using System;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    // Original post-pass for the crowd rig in Crowd/Stride.cs. It reads the
    // solved joints and writes a corrected copy, so Stride stays unchanged.
    //
    // Lock   : hold the planted heel or toe where it touched down, then let the
    //          offset die away with a half-life once the foot lifts or the
    //          anchor is left more than UnlockRadius behind.
    // Ground : put the lowest point of a planted sole on the sampled pavement
    //          and lift a swinging sole over a higher surface ahead.
    // Both legs are then re-solved as two 0.432 m bones around the original
    // bend plane. If a target is out of reach the pelvis and upper body drop.
    internal sealed class FootPlant
    {
        [Flags] internal enum Mode { None = 0, Lock = 1, Ground = 2, Both = 3 }

        internal const float Leg = .432f, Sole = .086f, Heel = -.066f, Toe = .166f;
        internal const float UnlockRadius = .15f, HalfLife = .06f, Clearance = .03f, MaxStep = .22f;

        // Per resident: remember the anchor and offset of each foot.
        internal sealed class Memory
        {
            internal readonly bool[] Locked = new bool[2];
            internal readonly bool[] OnToe = new bool[2];
            internal readonly Vector3[] Anchor = new Vector3[2];
            internal readonly Vector3[] Offset = new Vector3[2];
            internal void Reset()
            {
                for (int k=0; k<2; k++)
                {
                    Locked[k] = OnToe[k] = false;
                    Anchor[k] = Offset[k] = default;
                }
            }
        }

        internal readonly Stride.Joint[] Joints = new Stride.Joint[Stride.Bind.Length];
        internal float Drop { get; private set; }
        readonly Vector3[] target = new Vector3[2];

        internal static bool Planted(Stride pose, int k) => pose.Contact(k) > .98f;

        // Heel and toe sole points of foot k in the root frame.
        internal static (Vector3 Heel, Vector3 Toe) Sole2(in Stride.Joint ankle) =>
            (ankle.Point + Vector3.Transform(new Vector3(0, -Sole, Heel), ankle.Rotation),
             ankle.Point + Vector3.Transform(new Vector3(0, -Sole, Toe), ankle.Rotation));

        static Vector3 ToLocal(Stride pose, Vector3 worldDelta) =>
            Vector3.Transform(worldDelta, Quaternion.Inverse(pose.Rotation)) / pose.Scale;

        static Quaternion FromTo(Vector3 a, Vector3 b)
        {
            a = Vector3.Normalize(a);
            b = Vector3.Normalize(b);
            float d = Vector3.Dot(a, b);
            if (d > .999999f) return Quaternion.Identity;
            var axis = Vector3.Cross(a, b);
            if (axis.LengthSquared() < 1e-12f) axis = Vector3.UnitX;
            return Quaternion.Normalize(new Quaternion(axis, 1+d));
        }

        // dt <= 0 holds the offsets (pause). Returns the corrected joints.
        internal Stride.Joint[] Apply(Stride pose, DistrictGround ground, Memory memory, Mode mode, float dt)
        {
            Array.Copy(pose.Joints, Joints, Joints.Length);
            Drop = 0;
            if (mode == Mode.None) return Joints;
            for (int k=0; k<2; k++)
            {
                int a = 11+6*k;
                var ankle = pose.Joints[a];
                var (heel, toe) = Sole2(ankle);
                bool onToe = toe.Y < heel.Y;
                Vector3 shift = default;
                bool planted = Planted(pose, k);
                if ((mode & Mode.Lock) != 0)
                {
                    Vector3 point = pose.World(onToe ? toe : heel);
                    if (planted && !memory.Locked[k])
                    {
                        memory.Locked[k] = true;
                        memory.Anchor[k] = point + memory.Offset[k];
                        memory.OnToe[k] = onToe;
                    }
                    else if (planted && memory.OnToe[k] != onToe)
                    {
                        // Rolling from heel to toe: move the anchor by the same
                        // sole vector so the lock carries over unchanged.
                        Vector3 other = pose.World(onToe ? heel : toe);
                        memory.Anchor[k] += point - other;
                        memory.OnToe[k] = onToe;
                    }
                    if (!planted) memory.Locked[k] = false;
                    if (memory.Locked[k])
                    {
                        var off = memory.Anchor[k] - point;
                        off.Y = 0;
                        if (off.Length() > UnlockRadius) memory.Locked[k] = false;
                        else memory.Offset[k] = off;
                    }
                    if (!memory.Locked[k] && dt > 0)
                        memory.Offset[k] *= Pow(.5f, dt/HalfLife);
                    shift += ToLocal(pose, memory.Offset[k]);
                }
                if ((mode & Mode.Ground) != 0)
                {
                    Vector3 wh = pose.World(heel+shift), wt = pose.World(toe+shift);
                    float gh = ground.Sample(wh.X, wh.Z).Height, gt = ground.Sample(wt.X, wt.Z).Height;
                    float lowest = Min(wh.Y-gh, wt.Y-gt);
                    float c = pose.Contact(k);
                    float plant = -lowest;
                    float swing = Max(0, Clearance-lowest);
                    float dy = c >= .98f ? plant : c*plant + (1-c)*swing;
                    shift.Y += Math.Clamp(dy, -MaxStep, MaxStep) / pose.Scale.Y;
                }
                target[k] = ankle.Point + shift;
                Joints[a] = new Stride.Joint(target[k], ankle.Rotation);
            }

            // Pelvis drop so that both ankles are within reach of their hips,
            // leaving the knee about 7 degrees of bend rather than locking it.
            float reach = 2*Leg - .002f, slack = 2*Leg - .006f;
            for (int k=0; k<2; k++)
            {
                var hip = pose.Joints[9+6*k].Point;
                var d = target[k] - hip;
                float flat = d.X*d.X + d.Z*d.Z;
                if (d.LengthSquared() <= reach*reach || flat >= slack*slack) continue;
                float need = Sqrt(slack*slack - flat);
                Drop = Max(Drop, -d.Y - need);
            }
            Drop = Min(Drop, .25f);
            if (Drop > 0)
            {
                var down = new Vector3(0, -Drop, 0);
                for (int j=0; j<Joints.Length; j++)
                    if (j != 11 && j != 17) Joints[j] = new Stride.Joint(Joints[j].Point+down, Joints[j].Rotation);
            }

            for (int k=0; k<2; k++)
            {
                int i = 9+6*k;
                var hip = Joints[i].Point;
                var oldKnee = pose.Joints[i+1].Point;
                var oldHip = pose.Joints[i].Point;
                var oldAnkle = pose.Joints[i+2].Point;
                var ankle = Joints[i+2].Point;
                var reachVec = ankle - hip;
                float d = Math.Clamp(reachVec.Length(), .05f, reach);
                var dir = Vector3.Normalize(reachVec);
                float lift = Sqrt(Max(0, Leg*Leg - d*d/4));
                // Keep the original bend plane: the knee leans the same way.
                var oldMid = (oldHip + oldAnkle) / 2;
                var pole = oldKnee - oldMid;
                pole -= Vector3.Dot(pole, dir)*dir;
                if (pole.LengthSquared() < 1e-8f) pole = new Vector3(0, 0, 1) - dir.Z*dir;
                pole = Vector3.Normalize(pole);
                var knee = hip + dir*(d/2) + pole*lift;
                var thigh = FromTo(oldKnee-oldHip, knee-hip) * pose.Joints[i].Rotation;
                var shin = FromTo(oldAnkle-oldKnee, hip+dir*d-knee) * pose.Joints[i+1].Rotation;
                Joints[i] = new Stride.Joint(hip, Quaternion.Normalize(thigh));
                Joints[i+1] = new Stride.Joint(knee, Quaternion.Normalize(shin));
                Joints[i+2] = new Stride.Joint(hip + dir*d, Joints[i+2].Rotation);
            }
            return Joints;
        }
    }
}
