using System;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    // Hold the stance of a nearby walker as their speed and heading change.
    // Keep the original gait timing and lower the body only to regain reach.
    internal sealed class PavementGait
    {
        internal const float OuterRange = 20, MaxDrift = .18f, MaxDrop = .026f;
        const float InnerRange = 15, Leg = .432f, Reach = 2*Leg-.0005f;
        const float Heel = -.066f, Toe = .166f, Sole = .086f;
        const float CatchUp = .95f, Release = .075f;

        struct Foot
        {
            internal bool Planted, ToeDown;
            internal Vector2 Anchor, Offset;
            internal Vector3 Fitted;
        }

        // Render rigs are pooled by visibility. Keep the contact state with
        // the index in StreetLife.Residents so a reused rig gets a fresh pose.
        struct ResidentFeet
        {
            internal bool Active;
            internal Foot Left, Right;
            internal float Drop;
        }

        readonly ResidentFeet[] feet;

        internal PavementGait(int count) => feet = new ResidentFeet[count];

        internal void Reset() => Array.Clear(feet, 0, feet.Length);

        internal void Forget(int resident)
        {
            if (feet[resident].Active) feet[resident] = default;
        }

        internal void Apply(Stride pose, StreetLife street, int resident, float dt)
        {
            var person = street.Residents[resident];
            if (!person.Visible || (person.Role != 0 && !person.UsesWaitingRoute) || person.DistanceSquared >= OuterRange*OuterRange)
            {
                Forget(resident);
                return;
            }
            float strength = Min(1, (OuterRange-Sqrt(person.DistanceSquared))/(OuterRange-InnerRange));
            float delta = Math.Clamp(dt, 0, .1f);
            ref ResidentFeet state = ref feet[resident];
            state.Active = true;
            if (delta > 0)
            {
                var left = Target(pose, street.Ground, 0, ref state.Left, strength, delta);
                var right = Target(pose, street.Ground, 1, ref state.Right, strength, delta);
                // A little extra reach lets both soles stay on the same step
                // as the hips settle. Spread the change across several frames.
                float goal = strength*Min(MaxDrop, Max(DropNeeded(pose, 9, left), DropNeeded(pose, 15, right)));
                float attack = Min(.008f, .24f*delta);
                state.Drop += Math.Clamp(goal-state.Drop, -.68f*attack, attack);
                Vector3 drop = new Vector3(0,state.Drop,0);
                state.Left.Fitted = Reachable(pose.Joints[11].Point-pose.Joints[9].Point+drop,left);
                state.Right.Fitted = Reachable(pose.Joints[17].Point-pose.Joints[15].Point+drop,right);
                state.Left.Offset = Plan(Vector3.Transform(state.Left.Fitted*pose.Scale, pose.Rotation));
                state.Right.Offset = Plan(Vector3.Transform(state.Right.Fitted*pose.Scale, pose.Rotation));
            }
            pose.LowerUpperBody(state.Drop);
            Solve(pose.Joints, 9, state.Left.Fitted, state.Drop);
            Solve(pose.Joints, 15, state.Right.Fitted, state.Drop);
        }

        static float DropNeeded(Stride pose, int hip, Vector3 shift)
        {
            if (shift.LengthSquared() < .000001f) return 0;
            Vector3 target = pose.Joints[hip+2].Point-pose.Joints[hip].Point+shift;
            if (target.LengthSquared() < Reach*Reach) return 0;
            float flat = target.X*target.X+target.Z*target.Z;
            return flat < Reach*Reach ? Max(0,-target.Y-Sqrt(Reach*Reach-flat)) : 0;
        }

        static Vector2 Plan(Vector3 point) => new Vector2(point.X, point.Z);

        static Vector2 Limit(Vector2 v, float length)
        {
            float squared = v.LengthSquared();
            return squared > length*length ? v*(length/Sqrt(squared)) : v;
        }

        static Vector3 Target(Stride pose, DistrictGround ground, int side, ref Foot state, float strength, float dt)
        {
            int hip = 9+6*side;
            var shoe = pose.Joints[hip+2];
            Vector3 heel = pose.World(shoe.Point + Vector3.Transform(new Vector3(0,-Sole,Heel), shoe.Rotation));
            Vector3 toe = pose.World(shoe.Point + Vector3.Transform(new Vector3(0,-Sole,Toe), shoe.Rotation));
            bool toeDown = toe.Y < heel.Y;
            Vector2 point = Plan(toeDown ? toe : heel);
            float limit = Min(.055f, dt*CatchUp);
            bool planted = pose.Contact(side) > .98f;
            if (planted)
            {
                if (!state.Planted)
                    state.Anchor = point+state.Offset;
                else if (state.ToeDown != toeDown)
                    state.Anchor += point-Plan(toeDown ? heel : toe);
                Vector2 target = Limit(state.Anchor-point, MaxDrift*strength);
                // Let the anchor follow an unusually long step at the cap.
                state.Anchor = point+target;
                state.Offset += Limit(target-state.Offset, limit);
            }
            else if (state.Offset.LengthSquared() > .000001f)
                state.Offset += Limit(state.Offset*(Pow(.5f, dt/Release)-1), limit);
            state.Planted = planted;
            state.ToeDown = toeDown;

            Vector2 offset = Limit(state.Offset, MaxDrift*strength);
            return Fit(pose, ground, heel, toe, offset);
        }

        static Vector3 Fit(Stride pose, DistrictGround ground, Vector3 heel, Vector3 toe,
                           Vector2 offset)
        {
            float magnitude = offset.Length();
            if (magnitude < .001f) return default;
            var groundHeel = ground.Sample(heel.X, heel.Z);
            var groundToe = ground.Sample(toe.X, toe.Z);
            if (groundHeel.Kind != DriveSurfaceKind.Sidewalk || groundToe.Kind != DriveSurfaceKind.Sidewalk)
                return default;

            bool SamePavement(float amount, out float height)
            {
                Vector2 step = offset*amount;
                var atHeel = ground.Sample(heel.X+step.X, heel.Z+step.Y);
                var atToe = ground.Sample(toe.X+step.X, toe.Z+step.Y);
                float heelRise = atHeel.Height-groundHeel.Height, toeRise = atToe.Height-groundToe.Height;
                float allowed = .006f + .26f*amount*magnitude;
                float before = Min(heel.Y-groundHeel.Height, toe.Y-groundToe.Height);
                float after = Min(heel.Y-atHeel.Height, toe.Y-atToe.Height);
                height = before-after;
                return atHeel.Kind == groundHeel.Kind && atToe.Kind == groundToe.Kind &&
                    Abs(heelRise) <= allowed && Abs(toeRise) <= allowed && Abs(heelRise-toeRise) <= .014f;
            }

            if (!SamePavement(1, out float dy))
            {
                // Approach the kerb from its supported side. Taking the
                // largest safe fraction avoids stepping between fixed offsets.
                float safe = 0, blocked = 1;
                dy = 0;
                for (int i=0; i<4; i++)
                {
                    float next = .5f*(safe+blocked);
                    if (SamePavement(next, out float height))
                    {
                        safe = next;
                        dy = height;
                    }
                    else blocked = next;
                }
                offset *= safe;
            }
            Vector3 world = new Vector3(offset.X, dy, offset.Y);
            return Vector3.Transform(world, Quaternion.Conjugate(pose.Rotation))/pose.Scale;
        }

        static Vector3 Reachable(Vector3 limb, Vector3 shift)
        {
            if (shift.LengthSquared() < 1e-10f || (limb+shift).LengthSquared() <= Reach*Reach) return shift;
            float a = shift.LengthSquared(), b = Vector3.Dot(limb, shift);
            float c = limb.LengthSquared()-Reach*Reach;
            float fraction = (-b+Sqrt(Max(0,b*b-a*c)))/a;
            return shift*Math.Clamp(fraction, 0, 1);
        }

        static void Solve(Stride.Joint[] joints, int hip, Vector3 shift, float drop)
        {
            if (drop <= 0 && shift.LengthSquared() < 1e-10f) return;
            var thigh = joints[hip];
            var knee = joints[hip+1];
            var ankle = joints[hip+2];
            Vector3 target = ankle.Point-thigh.Point+shift;
            float length = target.Length();
            Vector3 direction = target/length;
            Vector3 forward = Vector3.Normalize(Vector3.UnitZ - direction.Z*direction);
            float bend = Sqrt(Max(0, Leg*Leg - .25f*length*length));
            Vector3 bent = thigh.Point + target*.5f + bend*forward;
            Vector3 foot = thigh.Point+target;
            joints[hip] = new Stride.Joint(thigh.Point,
                Rotate(thigh.Rotation, bent-thigh.Point));
            joints[hip+1] = new Stride.Joint(bent,
                Rotate(knee.Rotation, foot-bent));
            joints[hip+2] = new Stride.Joint(foot, ankle.Rotation);
        }

        static Quaternion Rotate(Quaternion original, Vector3 to)
        {
            // Both segments face down, so the shortest-arc quaternion is
            // safely away from the singularity of an about-face.
            Vector3 a = Vector3.Transform(-Vector3.UnitY, original), b = Vector3.Normalize(to);
            return Quaternion.Normalize(new Quaternion(Vector3.Cross(a,b), 1+Vector3.Dot(a,b))*original);
        }
    }
}
