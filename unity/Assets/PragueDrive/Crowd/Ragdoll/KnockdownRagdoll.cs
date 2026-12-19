// Active ragdoll for one resident knocked down by the player's car.
//
// The animation-following force (PD control clamped by a strength
// coefficient and a per-limb profile) and the strength states (dead,
// losing strength in contact, gaining strength) are ported from
// ashleve/ActiveRagdoll, commit 749cd80dbccd73dffb7bb1d3827ad0e719b84f1c,
// Assets/ActiveRagdollScripts/AnimationFollowing.cs and SlaveController.cs.
// MIT License, Copyright (c) 2020 Lucas Z. Full notice in THIRD-PARTY.txt
// beside this file.
//
// The original drives Unity rigidbodies and ConfigurableJoints. The crowd
// here is drawn from Stride's 20 joints with no physics bodies, so this port
// runs the same controller on 19 point masses held together by distance
// constraints (position-based dynamics), with the baked district ground as
// the only collider. The joint slerp drive of the original is replaced by
// a PD target on every point. The master "animation" is StreetLife's own
// knockdown: the toppled pose while thrown and lying, and a get-up that
// ends on the resident's standing pose. Gameplay state (where the body is,
// when it gets up) stays in StreetLife; this class only draws.
using System;
using System.Numerics;
using PragueDrive.LookBack;
using static System.MathF;

namespace PragueDrive
{
    internal sealed class KnockdownRagdoll
    {
        // Points, in order. Each sits on a Stride joint or a fixed offset from one.
        internal const int Pelvis = 0, Neck = 1, Crown = 2,
            LShoulder = 3, LElbow = 4, LWrist = 5, LHand = 6,
            RShoulder = 7, RElbow = 8, RWrist = 9, RHand = 10,
            LHip = 11, LKnee = 12, LAnkle = 13, LToe = 14,
            RHip = 15, RKnee = 16, RAnkle = 17, RToe = 18, Count = 19;

        // Stride joint under each point (Crown and toes add an offset in that joint's frame).
        static readonly int[] Source = { 4, 1, 1, 6, 7, 8, 18, 12, 13, 14, 19, 9, 10, 11, 11, 15, 16, 17, 17 };
        static readonly Vector3 CrownOffset = new Vector3(0, .20f, .02f);
        // The sole is 86 mm below the ankle joint; the toe sphere touches it.
        static readonly Vector3 ToeOffset = new Vector3(0, -.056f, .166f);
        // Collision radii in metres before the resident's Size. Design values
        // fitted to the wardrobe silhouette, not measured from the mesh.
        static readonly float[] Radius =
            { .12f, .07f, .11f, .07f, .05f, .04f, .035f, .07f, .05f, .04f, .035f,
              .09f, .06f, .075f, .03f, .09f, .06f, .075f, .03f };
        // Inverse masses: a heavy pelvis and trunk, light hands and feet.
        static readonly float[] Lightness =
            { .25f, .5f, 1f, .5f, 1f, 1.3f, 2f, .5f, 1f, 1.3f, 2f,
              .5f, .8f, 1f, 2f, .5f, .8f, 1f, 2f };
        static readonly int[] Trunk = { Pelvis, Neck, LShoulder, RShoulder, LHip, RHip };
        static readonly bool[] IsTrunk = { true, true, true, true, false, false, false, true, false, false, false,
                                            true, false, false, false, true, false, false, false };
        static readonly bool[] IsLeg = { false, false, false, false, false, false, false, false, false, false, false,
                                          false, true, true, true, false, true, true, true };

        // Rendered joint → (point it sits on, point its bone points at). -1 means
        // the joint rides rigidly on the trunk or on another joint (Rider).
        static readonly int[] JointPoint = { -1, Neck, -1, -1, -1, -1, LShoulder, LElbow, LWrist, LHip, LKnee, LAnkle,
                                             RShoulder, RElbow, RWrist, RHip, RKnee, RAnkle, LHand, RHand };
        static readonly int[] JointAim = { -1, Crown, -1, -1, -1, -1, LElbow, LWrist, LHand, LKnee, LAnkle, LToe,
                                           RElbow, RWrist, RHand, RKnee, RAnkle, RToe, -1, -1 };
        // Joints without a point of their own follow the trunk (-1) or a parent joint.
        static readonly int[] Rider = { -1, -1, 1, 1, -1, -1, -1, -1, -1, -1, -1, -1,
                                        -1, -1, -1, -1, -1, -1, 8, 14 };

        // ---- Ported controller (AnimationFollowing.cs / SlaveController.cs) ----
        // PForce, DForce and maxForce keep the original defaults. The original
        // applies them as a velocity change once per Unity fixed step
        // (Time.fixedDeltaTime = 0.02 s); here they are scaled by Step/RefStep
        // so the response per second is the same at our step length.
        const float PForce = 8f, DForce = .01f, MaxForce = 10f, RefStep = .02f, Drag = .1f;
        // The original also sets jointDamping = 0.6 on each ConfigurableJoint
        // drive. With no joints here, the same role is played by a damper on
        // every link that bleeds off the relative speed of its two ends (rate
        // per second, a design value).
        const float JointDamping = 12f;
        // Strength rates and floors are design values for a short knockdown
        // (the original's gain of 0.05/s takes 20 s to recover).
        const float DeadTime = .18f, LoseRate = 2.5f, GainRate = .3f, MinContact = .1f;
        // Per-limb force profile (maxForceProfile in the original) while
        // thrown and lying: the trunk follows StreetLife's body, the limbs
        // hang loose. All 1 while getting up.
        static readonly float[] LimpProfile =
            { 1f, 1f, .1f, 1f, .015f, .01f, .01f, 1f, .015f, .01f, .01f,
              1f, .02f, .015f, .015f, 1f, .02f, .015f, .015f };

        // ---- Own simulation constants (design values) ----
        internal const float Step = 1f/120;
        const int Iterations = 8, MaxSteps = 6;
        const float Gravity = 9.81f;
        // Coulomb friction on the ground, matching StreetLife's slide (6.5 m/s²).
        const float Friction = .66f, Grip = .85f;
        // A point this close above the ground counts as resting on it (cloth, give).
        const float Contact = .015f;
        // Get-up keys as fractions of StreetLife's rise (Fall 1 → 0).
        const float SitBy = .32f, CrouchBy = .66f;
        internal const float BlendTime = .45f;
        // Sleep like a physics engine does: a lying body whose points have
        // all stayed within SleepDrift of where they were for SleepAfter
        // seconds stops simulating until its target moves or it starts to
        // get up. Drift over a window, not speed, so solver jitter of a
        // propped elbow does not keep it awake.
        const float SleepDrift = .02f, SleepAfter = .3f, WakeDistance = .1f;
        // Once StreetLife's body has stopped, the head and limbs relax onto
        // the ground: their target becomes the ground straight below them and
        // their force profile rises to Relaxed over RelaxTime. Gravity alone,
        // against the joint damping, lowers a propped knee too slowly. The
        // pull is vertical, so limbs already on the ground keep their place.
        // Design values.
        const float Relaxed = .3f, RelaxAfter = .8f, RelaxTime = .4f;

        readonly Vector3[] x = new Vector3[Count], previous = new Vector3[Count], v = new Vector3[Count];
        readonly Vector3[] target = new Vector3[Count], lastError = new Vector3[Count], lastTarget = new Vector3[Count];
        readonly Vector3[] stand = new Vector3[Count], risingFrom = new Vector3[Count], slept = new Vector3[Count];
        readonly Vector3[] anchor = new Vector3[Count];
        readonly float[] radius = new float[Count], floor = new float[Count];
        readonly bool[] touching = new bool[Count];
        readonly Vector3[] bindPoint = new Vector3[Stride.Bind.Length];
        readonly Quaternion[] rotation = new Quaternion[Stride.Bind.Length], bindRotation = new Quaternion[Stride.Bind.Length];
        readonly Vector3[] riderOffset = new Vector3[Stride.Bind.Length];
        readonly Vector3[] aim = new Vector3[Stride.Bind.Length];
        readonly Vector3[] drawn = new Vector3[Stride.Bind.Length];
        readonly Quaternion[] drawnRotation = new Quaternion[Stride.Bind.Length];

        // District boxes (walls, kiosks, poles) near the hit, found once in Begin.
        const int MaxNearby = 128;
        const float NearbyRange = 30f;
        readonly int[] nearby = new int[MaxNearby];
        int nearbyCount;
        DistrictGround nearbyGround;

        // Distance constraints: a, b, shortest, longest.
        readonly int[] linkA = new int[64], linkB = new int[64];
        readonly float[] linkMin = new float[64], linkMax = new float[64];
        int links;

        Quaternion trunk0, root0;
        Vector3 pelvisLocal0, scale;
        float size, accumulator, dead, strength, blend, quiet, resting;
        bool primed, rising, toteOnHand;
        Vector3 getUpOrigin;
        float getUpYaw;
        KnockState lastKnock;

        internal int Resident { get; private set; } = -1;
        internal bool Active => Resident >= 0;
        /// <summary>Fastest point speed after the last step, in m/s.</summary>
        internal float Motion { get; private set; }
        internal bool Touching(int i) => touching[i];
        internal Vector3 Target(int i) => target[i];
        internal float Strength => strength;
        /// <summary>Seconds since the resident was struck (or picked up by the pool).</summary>
        internal float Age { get; private set; }
        internal bool Blending => blend > 0;
        internal Vector3 Point(int i) => x[i];
        internal float PointRadius(int i) => radius[i];

        internal void Release()
        {
            Resident = -1;
            blend = 0;
        }

        // Start from the pose StreetLife draws now, already toppled.
        internal void Begin(int resident, StreetLife.Resident person, Stride toppled, DistrictGround ground)
        {
            Resident = resident;
            size = person.Size;
            scale = toppled.Scale;
            Read(toppled, x);
            for (int i = 0; i < Count; i++)
            {
                previous[i] = target[i] = lastTarget[i] = x[i];
                v[i] = lastError[i] = Vector3.Zero;
                radius[i] = Radius[i]*size;
            }
            root0 = toppled.Rotation;
            for (int j = 0; j < Stride.Bind.Length; j++)
            {
                var joint = toppled.Joints[j];
                bindPoint[j] = toppled.World(joint.Point);
                rotation[j] = bindRotation[j] = Quaternion.Normalize(root0*joint.Rotation);
                if (JointAim[j] >= 0) aim[j] = Direction(x[JointPoint[j]], x[JointAim[j]]);
            }
            // The tote (joint 5) hangs from the left wrist when carried, else it is the spine.
            toteOnHand = Vector3.Distance(bindPoint[5], bindPoint[8]) < .2f*size;
            for (int j = 0; j < Stride.Bind.Length; j++)
            {
                int parent = Rider[j] >= 0 ? Rider[j] : j == 5 && toteOnHand ? 8 : -1;
                if (parent >= 0)
                    riderOffset[j] = Vector3.Transform(bindPoint[j]-bindPoint[parent], Quaternion.Inverse(bindRotation[parent]));
            }
            // A carried bag hangs below the left hand: keep it out of the ground too.
            if (toteOnHand) radius[LHand] = Max(radius[LHand], riderOffset[5].Length() + .02f*size);
            trunk0 = TrunkFrame();
            pelvisLocal0 = Vector3.Transform(toppled.Origin - x[Pelvis], Quaternion.Inverse(trunk0));
            BuildLinks();
            FindNearby(ground);
            accumulator = blend = quiet = resting = 0;
            Asleep = false;
            Age = 0;
            primed = person.Fall > 0 || person.Knock != KnockState.Thrown;
            dead = primed ? 0 : DeadTime;
            strength = primed ? MinContact : 0;
            rising = false;
            lastKnock = person.Knock;
            Motion = 0;
        }

        void BuildLinks()
        {
            links = 0;
            for (int a = 0; a < Trunk.Length; a++)
                for (int b = a+1; b < Trunk.Length; b++) Link(Trunk[a], Trunk[b], 1, 1);
            // The head rides stiffly on the trunk. A nodding head on two
            // distance ranges locked into a limit cycle against the shoulders.
            foreach (int t in Trunk) Link(Crown, t, 1, 1);
            for (int side = 0; side < 2; side++)
            {
                int sh = side == 0 ? LShoulder : RShoulder, el = sh+1, wr = sh+2, hand = sh+3;
                Link(sh, el, 1, 1);
                Link(el, wr, 1, 1);
                Link(wr, hand, 1, 1);
                // Elbow bends to about 150°, the wrist stays fairly stiff.
                LinkAbsolute(sh, wr, .16f*size, Length(sh, el) + Length(el, wr));
                Link(el, hand, .93f, 1.0f);
                int hip = side == 0 ? LHip : RHip, knee = hip+1, ankle = hip+2, toe = hip+3;
                Link(hip, knee, 1, 1);
                Link(knee, ankle, 1, 1);
                Link(ankle, toe, 1, 1);
                LinkAbsolute(hip, ankle, .2f*size, Length(hip, knee) + Length(knee, ankle));
                Link(knee, toe, .9f, 1.06f);
                // The thigh stops at the belly when folded up.
                LinkAbsolute(knee, Neck, .42f*size, 2f*size);
            }
            // Legs and knees do not pass through each other.
            LinkAbsolute(LKnee, RKnee, .1f*size, 3f*size);
            LinkAbsolute(LAnkle, RAnkle, .1f*size, 3f*size);
        }

        // StreetLife stops a thrown body at district boxes; the ragdoll's
        // points collide with the same boxes, as walls of unlimited height.
        void FindNearby(DistrictGround ground)
        {
            nearbyGround = ground;
            nearbyCount = 0;
            var boxes = ground.Obstacles;
            for (int i = 0; i < boxes.Length && nearbyCount < MaxNearby; i++)
            {
                var box = boxes[i];
                float reach = NearbyRange + box.HalfWidth + box.HalfLength;
                float dx = box.X - x[Pelvis].X, dz = box.Z - x[Pelvis].Z;
                if (dx*dx + dz*dz < reach*reach) nearby[nearbyCount++] = i;
            }
        }

        void PushOutOfBoxes(int i)
        {
            for (int n = 0; n < nearbyCount; n++)
            {
                var box = nearbyGround.Obstacles[nearby[n]];
                float dx = x[i].X - box.X, dz = x[i].Z - box.Z;
                float across = dx*box.C - dz*box.S, along = dx*box.S + dz*box.C;
                float wide = box.HalfWidth + radius[i], deep = box.HalfLength + radius[i];
                float outX = wide - Abs(across), outZ = deep - Abs(along);
                if (outX <= 0 || outZ <= 0) continue;
                if (outX < outZ) across = across >= 0 ? wide : -wide;
                else along = along >= 0 ? deep : -deep;
                x[i].X = box.X + across*box.C + along*box.S;
                x[i].Z = box.Z - across*box.S + along*box.C;
            }
        }

        float Length(int a, int b) => Vector3.Distance(x[a], x[b]);

        void Link(int a, int b, float shortest, float longest)
        {
            float d = Length(a, b);
            LinkAbsolute(a, b, d*shortest, d*longest);
        }

        void LinkAbsolute(int a, int b, float shortest, float longest)
        {
            linkA[links] = a;
            linkB[links] = b;
            linkMin[links] = shortest;
            linkMax[links] = Max(shortest, longest);
            links++;
        }

        // World position of every point for a solved Stride pose.
        internal static void Read(Stride pose, Vector3[] into)
        {
            for (int i = 0; i < Count; i++)
            {
                var joint = pose.Joints[Source[i]];
                Vector3 local = joint.Point;
                if (i == Crown) local += Vector3.Transform(CrownOffset, joint.Rotation);
                else if (i == LToe || i == RToe) local += Vector3.Transform(ToeOffset, joint.Rotation);
                into[i] = pose.World(local);
            }
        }

        static Vector3 Direction(Vector3 from, Vector3 to)
        {
            Vector3 d = to-from;
            float l = d.Length();
            return l > 1e-6f ? d/l : Vector3.UnitY;
        }

        static Quaternion Basis(Vector3 x, Vector3 y, Vector3 z) => Quaternion.Normalize(Quaternion.CreateFromRotationMatrix(
            new Matrix4x4(x.X, x.Y, x.Z, 0, y.X, y.Y, y.Z, 0, z.X, z.Y, z.Z, 0, 0, 0, 0, 1)));

        Quaternion TrunkFrame()
        {
            Vector3 across = Direction(Vector3.Zero, (x[RShoulder]-x[LShoulder]) + (x[RHip]-x[LHip]));
            Vector3 up = x[Neck]-x[Pelvis];
            up = Direction(Vector3.Zero, up - Vector3.Dot(up, across)*across);
            return Basis(across, up, Vector3.Cross(across, up));
        }

        // Shortest rotation taking unit a onto unit b.
        static Quaternion Swing(Vector3 a, Vector3 b)
        {
            float d = Vector3.Dot(a, b);
            if (d > .999999f) return Quaternion.Identity;
            if (d < -.9999f)
            {
                Vector3 axis = Vector3.Cross(Vector3.UnitX, a);
                if (axis.LengthSquared() < 1e-6f) axis = Vector3.Cross(Vector3.UnitZ, a);
                return Quaternion.CreateFromAxisAngle(Vector3.Normalize(axis), PI);
            }
            Vector3 c = Vector3.Cross(a, b);
            return Quaternion.Normalize(new Quaternion(c.X, c.Y, c.Z, 1+d));
        }

        static float Smooth(float t)
        {
            t = Math.Clamp(t, 0, 1);
            return t*t*(3-2*t);
        }

        static float Wrap(float angle)
        {
            angle %= 2*PI;
            return angle > PI ? angle-2*PI : angle < -PI ? angle+2*PI : angle;
        }

        /// <summary>
        /// Advance one frame. standing is the resident's untoppled pose,
        /// toppled is StreetLife's knockdown pose (the same Stride solve after
        /// Topple). Returns false once the ragdoll has handed back to the walk.
        /// </summary>
        internal bool Advance(StreetLife.Resident person, Vector3[] standing, Vector3[] toppled,
                              Vector3 standOrigin, float facing, DistrictGround ground, float dt)
        {
            Array.Copy(standing, stand, Count);
            Age += dt;
            KnockState knock = person.Knock;
            if (!person.Knocked)
            {
                // Walk-back blend after a get-up. A reset (out of range, or a
                // fatal hit cleared) hands straight back without a blend.
                if (lastKnock != KnockState.Rising && blend <= 0) return false;
                if (blend <= 0) blend = BlendTime;
                blend -= dt;
                lastKnock = knock;
                if (blend <= 0) return false;
                SetTargets(standing, ground);
                strength = 1;
            }
            else if (knock == KnockState.Rising)
            {
                if (!rising) StartRising(standOrigin);
                float r = 1-person.Fall;
                GetUp(r, standOrigin, facing, ground);
                strength = Min(1, Max(strength, MinContact) + 2.2f*dt);
            }
            else
            {
                rising = false;
                SetTargets(toppled, ground);
            }
            lastKnock = knock;
            if (!primed && dt > 0)
            {
                // Second frame of a fresh hit: StreetLife has launched the body.
                // Take its launch velocity and let the legs go with the car
                // faster than the trunk, so the head lands towards the car.
                primed = true;
                Vector3 launch = (toppled[Pelvis]-lastTarget[Pelvis])/dt;
                Vector3 flat = new Vector3(launch.X, 0, launch.Z);
                for (int i = 0; i < Count; i++)
                {
                    v[i] = (toppled[i]-lastTarget[i])/dt;
                    if (IsLeg[i])
                        v[i] += flat*(i == LKnee || i == RKnee ? .25f : .45f)
                              + new Vector3(0, .3f*flat.Length(), 0);
                }
            }
            // How long StreetLife's body has been on the ground.
            resting = knock == KnockState.Down ? resting + dt : 0;
            Array.Copy(toppled, lastTarget, Count);

            accumulator = Min(accumulator + dt, MaxSteps*Step);
            while (accumulator >= Step)
            {
                accumulator -= Step;
                Simulate(ground, person.Knocked ? knock : KnockState.Rising);
            }
            Orient();
            return true;
        }

        // Follow the master pose, but never aim a point into the ground.
        void SetTargets(Vector3[] pose, DistrictGround ground)
        {
            for (int i = 0; i < Count; i++)
            {
                Vector3 p = pose[i];
                p.Y = Max(p.Y, ground.Sample(p.X, p.Z).Height + radius[i]);
                target[i] = p;
            }
        }

        void StartRising(Vector3 standOrigin)
        {
            rising = true;
            Array.Copy(x, risingFrom, Count);
            // Sit up facing the feet, half a metre behind where they stand.
            Vector3 feet = (x[LAnkle]+x[RAnkle])*.5f;
            Vector3 along = feet - x[Crown];
            getUpYaw = Atan2(along.X, along.Z);
            Vector3 forward = new Vector3(Sin(getUpYaw), 0, Cos(getUpYaw));
            getUpOrigin = new Vector3(x[Pelvis].X, standOrigin.Y, x[Pelvis].Z) + forward*.5f*size;
        }

        // Get-up keys in a frame on the ground facing +Z, metres before Size.
        // Heights are above the ground under each point. Design poses.
        static readonly Vector3[] Sit =
        {
            new Vector3(0, .12f, -.50f), new Vector3(0, .74f, -.72f), new Vector3(0, .95f, -.79f),
            new Vector3(-.19f, .54f, -.65f), new Vector3(-.23f, .28f, -.76f), new Vector3(-.25f, .07f, -.86f), new Vector3(-.25f, .035f, -.94f),
            new Vector3(.19f, .54f, -.65f), new Vector3(.23f, .28f, -.76f), new Vector3(.25f, .07f, -.86f), new Vector3(.25f, .035f, -.94f),
            new Vector3(-.09f, .12f, -.50f), new Vector3(-.12f, .40f, -.20f), new Vector3(-.11f, .09f, .06f), new Vector3(-.11f, .03f, .22f),
            new Vector3(.09f, .12f, -.50f), new Vector3(.12f, .40f, -.20f), new Vector3(.11f, .09f, .06f), new Vector3(.11f, .03f, .22f)
        };
        static readonly Vector3[] Crouch =
        {
            new Vector3(0, .50f, -.10f), new Vector3(0, 1.04f, .28f), new Vector3(0, 1.22f, .40f),
            new Vector3(-.19f, .86f, .15f), new Vector3(-.24f, .62f, .30f), new Vector3(-.17f, .45f, .45f), new Vector3(-.15f, .40f, .52f),
            new Vector3(.19f, .86f, .15f), new Vector3(.24f, .62f, .30f), new Vector3(.17f, .45f, .45f), new Vector3(.15f, .40f, .52f),
            new Vector3(-.09f, .50f, -.10f), new Vector3(-.12f, .50f, .32f), new Vector3(-.11f, .09f, .14f), new Vector3(-.11f, .03f, .30f),
            new Vector3(.09f, .50f, -.10f), new Vector3(.12f, .50f, .32f), new Vector3(.11f, .09f, .14f), new Vector3(.11f, .03f, .30f)
        };

        void GetUp(float r, Vector3 standOrigin, float facing, DistrictGround ground)
        {
            float k = Smooth(r);
            Vector3 origin = Vector3.Lerp(getUpOrigin, standOrigin, k);
            float yaw = getUpYaw + Wrap(facing-getUpYaw)*k;
            var turn = Quaternion.CreateFromAxisAngle(Vector3.UnitY, yaw);
            float floorAtOrigin = ground.Sample(origin.X, origin.Z).Height;
            for (int i = 0; i < Count; i++)
            {
                Vector3 sit = Key(Sit[i], origin, floorAtOrigin, turn, ground, i);
                Vector3 crouch = Key(Crouch[i], origin, floorAtOrigin, turn, ground, i);
                target[i] = r < SitBy ? Vector3.Lerp(risingFrom[i], sit, Smooth(r/SitBy))
                    : r < CrouchBy ? Vector3.Lerp(sit, crouch, Smooth((r-SitBy)/(CrouchBy-SitBy)))
                    : Vector3.Lerp(crouch, stand[i], Smooth((r-CrouchBy)/(1-CrouchBy)));
            }
        }

        // Key heights are above the ground under the get-up spot, so a key
        // sliding over a kerb does not jump; a point that would end up below
        // its own ground is lifted onto it.
        Vector3 Key(Vector3 key, Vector3 origin, float floorAtOrigin, Quaternion turn, DistrictGround ground, int i)
        {
            Vector3 p = origin + Vector3.Transform(new Vector3(key.X, 0, key.Z)*size, turn);
            p.Y = Max(floorAtOrigin + key.Y*size, ground.Sample(p.X, p.Z).Height + radius[i]);
            return p;
        }

        internal bool Asleep { get; private set; }

        void Simulate(DistrictGround ground, KnockState knock)
        {
            bool up = knock == KnockState.Rising;
            if (Asleep)
            {
                // Only the pelvis wakes it: the master's idle sway (breathing,
                // looking round) moves the head and shoulders a few centimetres.
                if (!up && Vector3.DistanceSquared(target[Pelvis], slept[Pelvis]) <= WakeDistance*WakeDistance) return;
                Asleep = false;
                quiet = 0;
            }
            // SlaveController: dead for a moment after the hit, then lose
            // strength while touching the ground and regain it in the air.
            int contacts = 0;
            for (int i = 0; i < Count; i++) if (touching[i]) contacts++;
            if (dead > 0) { dead -= Step; strength = 0; }
            else if (!up)
            {
                strength = contacts != 0 ? Max(MinContact, strength - LoseRate*Step)
                                         : Min(1, strength + GainRate*Step);
                // A fresh hit regains no more than the floor until it lands.
                if (knock == KnockState.Down) strength = Max(strength, MinContact);
            }

            float scaleStep = Step/RefStep, damping = 1/(1+Drag*Step);
            float relax = Math.Clamp((resting-RelaxAfter)/RelaxTime, 0, 1);
            float joint = 1 - Exp(-JointDamping*Step);
            for (int c = 0; c < links; c++)
            {
                int a = linkA[c], b = linkB[c];
                float wa = Lightness[a], wb = Lightness[b];
                Vector3 relative = (v[b]-v[a])*(joint/(wa+wb));
                v[a] += relative*wa;
                v[b] -= relative*wb;
            }
            for (int i = 0; i < Count; i++)
            {
                // AnimationFollowing.PDControl: signal = P*(error + D*derivative),
                // clamped to maxForce * profile * coefficient, applied as a
                // velocity change.
                Vector3 aimAt = target[i];
                if (relax > 0 && !IsTrunk[i]) aimAt = new Vector3(x[i].X, floor[i] + radius[i], x[i].Z);
                Vector3 error = aimAt-x[i];
                Vector3 signal = PForce*(error + DForce*(error-lastError[i])/Step);
                lastError[i] = error;
                float profile = up ? 1 : IsTrunk[i] ? LimpProfile[i] : LimpProfile[i] + relax*(Relaxed-LimpProfile[i]);
                float cap = MaxForce*profile*strength;
                float magnitude = signal.Length();
                if (magnitude > cap) signal *= cap/magnitude;
                if (dead <= 0) v[i] += signal*scaleStep;
                v[i].Y -= Gravity*Step;
                v[i] *= damping;
                previous[i] = x[i];
                x[i] += v[i]*Step;
                floor[i] = ground.Sample(x[i].X, x[i].Z).Height;
            }
            for (int pass = 0; pass < Iterations; pass++)
            {
                for (int c = 0; c < links; c++) Solve(c);
                for (int i = 0; i < Count; i++)
                {
                    PushOutOfBoxes(i);
                    float lowest = floor[i] + radius[i];
                    if (x[i].Y < lowest) x[i].Y = lowest;
                }
            }
            float fastest = 0;
            for (int i = 0; i < Count; i++)
            {
                // The links may have moved a point over a kerb: sample again.
                floor[i] = ground.Sample(x[i].X, x[i].Z).Height;
                if (x[i].Y < floor[i] + radius[i]) x[i].Y = floor[i] + radius[i];
                // Coulomb friction from the depth the ground pushed back this step.
                float lowest = floor[i] + radius[i];
                touching[i] = x[i].Y <= lowest + Contact;
                if (touching[i])
                {
                    Vector3 move = x[i]-previous[i];
                    float push = Max(0, lowest - (previous[i].Y + v[i].Y*Step)) + Gravity*Step*Step;
                    float slide = Sqrt(move.X*move.X + move.Z*move.Z);
                    if (slide <= Grip*push) { x[i].X = previous[i].X; x[i].Z = previous[i].Z; }
                    else
                    {
                        float keep = 1 - Friction*push/slide;
                        x[i].X = previous[i].X + move.X*keep;
                        x[i].Z = previous[i].Z + move.Z*keep;
                    }
                }
                v[i] = (x[i]-previous[i])/Step;
                // Contact is inelastic: lying on the ground, or crossing onto
                // a kerb, never launches a point upwards. A body getting up
                // lifts itself, so this does not apply then.
                if (touching[i] && !up && v[i].Y > 0) v[i].Y = 0;
                fastest = Max(fastest, v[i].Length());
            }
            Motion = fastest;
            bool calm = knock == KnockState.Down && quiet > 0;
            for (int i = 0; i < Count && calm; i++)
                calm = Vector3.DistanceSquared(x[i], anchor[i]) < SleepDrift*SleepDrift;
            if (calm) quiet += Step;
            else
            {
                Array.Copy(x, anchor, Count);
                quiet = knock == KnockState.Down ? Step : 0;
            }
            if (quiet >= SleepAfter)
            {
                Asleep = true;
                for (int i = 0; i < Count; i++)
                {
                    v[i] = Vector3.Zero;
                    slept[i] = target[i];
                }
                Motion = 0;
            }
        }

        void Solve(int c)
        {
            int a = linkA[c], b = linkB[c];
            Vector3 d = x[b]-x[a];
            float length = d.Length();
            if (length < 1e-6f) return;
            float want = Math.Clamp(length, linkMin[c], linkMax[c]);
            if (want == length) return;
            float wa = Lightness[a], wb = Lightness[b];
            Vector3 fix = d*((length-want)/(length*(wa+wb)));
            x[a] += fix*wa;
            x[b] -= fix*wb;
        }

        // Bone rotations: the trunk from its four corners, each limb bone
        // carried along by the turn of its own segment since the last frame.
        void Orient()
        {
            var delta = Quaternion.Normalize(TrunkFrame()*Quaternion.Inverse(trunk0));
            for (int j = 0; j < Stride.Bind.Length; j++)
            {
                if (JointAim[j] >= 0)
                {
                    Vector3 now = Direction(x[JointPoint[j]], x[JointAim[j]]);
                    rotation[j] = Quaternion.Normalize(Swing(aim[j], now)*rotation[j]);
                    aim[j] = now;
                    drawn[j] = x[JointPoint[j]];
                }
                else if (JointPoint[j] >= 0)
                {
                    drawn[j] = x[JointPoint[j]];
                }
                else if (Rider[j] < 0 && !(j == 5 && toteOnHand))
                {
                    // Spine, pelvis and an uncarried tote are fixed to the trunk.
                    rotation[j] = Quaternion.Normalize(delta*bindRotation[j]);
                    drawn[j] = x[Pelvis] + Vector3.Transform(bindPoint[j]-bindPoint[Source[Pelvis]], delta);
                }
            }
            // Hands, eyelid, jaw and a carried tote ride on their parent joint.
            for (int j = 0; j < Stride.Bind.Length; j++)
            {
                int parent = Rider[j] >= 0 ? Rider[j] : j == 5 && toteOnHand ? 8 : -1;
                if (parent < 0) continue;
                var turn = Quaternion.Normalize(rotation[parent]*Quaternion.Inverse(bindRotation[parent]));
                rotation[j] = Quaternion.Normalize(turn*bindRotation[j]);
                if (JointPoint[j] < 0)
                    drawn[j] = drawn[parent] + Vector3.Transform(riderOffset[j], rotation[parent]);
            }
            for (int j = 0; j < Stride.Bind.Length; j++) drawnRotation[j] = rotation[j];
        }

        /// <summary>World position of a drawn joint after the last Advance.</summary>
        internal Vector3 Joint(int j) => drawn[j];

        /// <summary>
        /// Write the drawn pose into frame. With blend weight w towards the
        /// resident's own pose (0 = all ragdoll), used for the walk-back.
        /// </summary>
        internal void Write(ResidentFrame frame, Stride walk)
        {
            float w = blend > 0 ? Smooth(1 - blend/BlendTime) : 0;
            Quaternion root;
            Vector3 origin;
            if (w > 0)
            {
                root = walk.Rotation;
                origin = walk.Origin;
            }
            else
            {
                var delta = Quaternion.Normalize(TrunkFrame()*Quaternion.Inverse(trunk0));
                root = Quaternion.Normalize(delta*root0);
                origin = x[Pelvis] + Vector3.Transform(pelvisLocal0, TrunkFrame());
            }
            var inverse = Quaternion.Inverse(root);
            frame.Visible = true;
            frame.Resident = Resident;
            frame.CarryUmbrella = false;
            frame.Open = 0;
            frame.Origin = origin;
            frame.Rotation = root;
            frame.Scale = scale;
            frame.UmbrellaGrip = Vector3.Zero;
            frame.UmbrellaRotation = Quaternion.Identity;
            for (int j = 0; j < Stride.Bind.Length; j++)
            {
                Vector3 p = drawn[j];
                Quaternion q = drawnRotation[j];
                if (w > 0)
                {
                    var joint = walk.Joints[j];
                    p = Vector3.Lerp(p, walk.World(joint.Point), w);
                    q = Quaternion.Slerp(q, Quaternion.Normalize(walk.Rotation*joint.Rotation), w);
                }
                frame.Points[j] = Vector3.Transform(p-origin, inverse)/scale;
                frame.Rotations[j] = Quaternion.Normalize(inverse*q);
            }
        }
    }
}
