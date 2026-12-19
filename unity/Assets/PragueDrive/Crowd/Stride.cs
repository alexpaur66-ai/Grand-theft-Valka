using System;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    // Bind pose and foot mechanics follow src/citizens/rig.js. All joints are
    // in metres under one root (+Z forward), with no engine time dependency.
    internal sealed class Stride
    {
        internal readonly struct Joint
        {
            internal readonly Vector3 Point;
            internal readonly Quaternion Rotation;

            internal Joint(float x, float y, float z, float pitch=0, float yaw=0, float roll=0)
            {
                Point = new Vector3(x, y, z);
                Rotation = Quaternion.CreateFromYawPitchRoll(yaw, pitch, roll);
            }

            internal Joint(Joint parent, float x, float y, float z, float pitch=0, float yaw=0, float roll=0)
            {
                Point = parent.Point + Vector3.Transform(new Vector3(x, y, z), parent.Rotation);
                Rotation = parent.Rotation * Quaternion.CreateFromYawPitchRoll(yaw, pitch, roll);
            }

            internal Joint(Vector3 point, Quaternion rotation)
            {
                Point = point;
                Rotation = rotation;
            }
        }

        internal static readonly Vector3[] Bind =
        {
            new Vector3(), new Vector3(0,.66f,.028f), new Vector3(0,.66f,.028f),
            new Vector3(0,.66f,.028f), new Vector3(), new Vector3(),
            new Vector3(-.19f,.444f,0), new Vector3(-.19f,.144f,0), new Vector3(-.19f,-.11f,0),
            new Vector3(-.083f,0,0), new Vector3(-.083f,-.432f,0), new Vector3(-.083f,-.864f,0),
            new Vector3(.19f,.444f,0), new Vector3(.19f,.144f,0), new Vector3(.19f,-.11f,0),
            new Vector3(.083f,0,0), new Vector3(.083f,-.432f,0), new Vector3(.083f,-.864f,0),
            new Vector3(-.19f,-.196f,0), new Vector3(.19f,-.196f,0)
        };

        internal readonly Joint[] Joints = new Joint[Bind.Length];
        internal Vector3 Origin { get; private set; }
        internal Vector3 Scale { get; private set; }
        internal Quaternion Rotation { get; private set; }
        internal Vector3 World(Vector3 local) => Origin + Vector3.Transform(local*Scale, Rotation);
        internal float Contact(int side) => 1 - Math.Clamp(feet[side].Lift*8, 0, .95f);

        // Umbrella carried in the right hand, geometry in Umbrellas.cs. Grip and
        // rotation are in the resident's root frame before Scale. Arm and
        // Open are both zero when the resident is dry.
        internal float UmbrellaArm { get; private set; }
        internal float UmbrellaOpen { get; private set; }
        internal Vector3 UmbrellaGrip { get; private set; }
        internal Quaternion UmbrellaRotation { get; private set; }
        internal Vector3 UmbrellaWorld => World(UmbrellaGrip);
        internal Quaternion UmbrellaWorldRotation => Rotation * UmbrellaRotation;

        // The ankle targets already rest on the pavement. Move the rest of
        // the skinned body and the rigid hand attachment by the same amount.
        internal void LowerUpperBody(float drop)
        {
            if (!(drop > 0)) return;
            var offset = new Vector3(0, -drop, 0);
            for (int i=0; i<Joints.Length; i++)
                if (i != 11 && i != 17) Joints[i] = new Joint(Joints[i].Point+offset, Joints[i].Rotation);
            if (UmbrellaArm > 0) UmbrellaGrip += offset;
        }

        // Carry pose relative to the spine joint: wrist in front of the chest,
        // elbow lowered beside the ribs, fist closed round a near-vertical
        // shaft leaning back towards the head. The arm first comes forward
        // beside the hip, clear of a satchel or coat front, then rises.
        internal static readonly Vector3 CarryWrist = new Vector3(.10f, .22f, .21f);
        static readonly Vector3 CarryElbow = Vector3.Normalize(new Vector3(.55f, -1, -.3f));
        static readonly Vector3 CarryHand = Vector3.Normalize(new Vector3(-.40f, .08f, 1));
        internal static readonly Vector3 CarryShaft = Vector3.Normalize(new Vector3(-.05f, 1, -.15f));
        // Waypoints as wrist, elbow pole, hand direction and shaft, all in the
        // spine frame. Satchel wearers (styles 3 and 8) carry the bag on the
        // right hip, so their hand swings out past it and rises above it.
        readonly struct Hold
        {
            internal readonly Vector3 Wrist, Elbow, Hand, Shaft;
            internal Hold(Vector3 wrist, Vector3 elbow, Vector3 hand, Vector3 shaft)
            {
                Wrist = wrist;
                Elbow = Vector3.Normalize(elbow);
                Hand = Vector3.Normalize(hand);
                Shaft = Vector3.Normalize(shaft);
            }
        }
        static readonly Hold Raised = new Hold(CarryWrist, CarryElbow, CarryHand, CarryShaft);
        // The canopy opens in front, tilted away from the face, before the
        // umbrella swings back over the head.
        static readonly Hold Front = new Hold(new Vector3(.12f, .20f, .33f), new Vector3(.8f, -1, -.4f),
            new Vector3(-.2f, .1f, 1), new Vector3(-.05f, 1, .9f));
        // Held high while swinging back, so the open rim passes above the hair.
        static readonly Hold Over = new Hold(new Vector3(.10f, .45f, .24f), new Vector3(.6f, -1, -.2f),
            new Vector3(-.4f, .1f, 1), new Vector3(-.05f, 1, -.05f));
        static readonly Hold[] Plain =
        {
            new Hold(new Vector3(.25f, .02f, .25f), new Vector3(1, -1, -.6f), new Vector3(-.1f, 0, 1), new Vector3(.15f, 1, .35f)),
            Front
        };
        static readonly Hold[] PastSatchel =
        {
            new Hold(new Vector3(.34f, -.04f, .04f), new Vector3(1, -.3f, -.6f), new Vector3(0, -1, .1f), new Vector3(.1f, .1f, 1)),
            new Hold(new Vector3(.30f, .22f, .16f), new Vector3(1, -1, -.5f), new Vector3(-.2f, .2f, 1), new Vector3(.05f, 1, .1f)),
            Front
        };
        // Centre of the gap between the palm and the curled fingers of the
        // detailed right hand, measured from Residents.bytes in Checks/Umbrellas.
        internal static readonly Vector3 GripOffset = new Vector3(-.011f, -.104f, 0);
        static readonly Quaternion ShaftFromHand = Quaternion.CreateFromAxisAngle(Vector3.UnitX, PI/2);
        const float UpperArm = .3f, Forearm = .254f;

        static Quaternion Basis(Vector3 x, Vector3 y, Vector3 z) => Quaternion.Normalize(Quaternion.CreateFromRotationMatrix(
            new Matrix4x4(x.X, x.Y, x.Z, 0, y.X, y.Y, y.Z, 0, z.X, z.Y, z.Z, 0, 0, 0, 0, 1)));

        // Two-bone solve for the right arm: upper arm, forearm and fist.
        static (Quaternion Upper, Quaternion Fore, Quaternion Fist) Reach(Joint spine, Vector3 shoulder, Hold hold)
        {
            Vector3 wrist = spine.Point + Vector3.Transform(hold.Wrist, spine.Rotation);
            Vector3 pole = Vector3.Transform(hold.Elbow, spine.Rotation);
            Vector3 reach = wrist - shoulder;
            float d = Math.Clamp(reach.Length(), .1f, UpperArm+Forearm-.002f);
            Vector3 dir = Vector3.Normalize(reach);
            float along = (UpperArm*UpperArm - Forearm*Forearm + d*d) / (2*d);
            float lift = Sqrt(Max(0, UpperArm*UpperArm - along*along));
            Vector3 side = Vector3.Normalize(pole - Vector3.Dot(pole, dir)*dir);
            Vector3 elbow = shoulder + along*dir + lift*side;
            Vector3 u = Vector3.Normalize(elbow - shoulder), f = Vector3.Normalize(shoulder + d*dir - elbow);
            Vector3 bendZ = Vector3.Normalize(f - Vector3.Dot(f, u)*u);
            var upper = Basis(Vector3.Cross(-u, bendZ), -u, bendZ);
            float angle = -Acos(Math.Clamp(Vector3.Dot(u, f), -1, 1));
            var fore = upper * Quaternion.CreateFromAxisAngle(Vector3.UnitX, angle);
            Vector3 shaft = Vector3.Transform(hold.Shaft, spine.Rotation);
            Vector3 hand = Vector3.Transform(hold.Hand, spine.Rotation);
            hand = Vector3.Normalize(hand - Vector3.Dot(hand, shaft)*shaft);
            return (upper, fore, Basis(Vector3.Cross(-hand, shaft), -hand, shaft));
        }

        // Progress w: the first half reaches the front hold through each
        // waypoint, the third quarter holds it while the canopy opens and the
        // last quarter lifts the open umbrella back over the head and lowers it.
        void Carry(Joint spine, float w, float curl, bool satchel)
        {
            Vector3 shoulder = Joints[12].Point;
            var path = satchel ? PastSatchel : Plain;
            (Quaternion, Quaternion, Quaternion) from;
            (Quaternion Upper, Quaternion Fore, Quaternion Fist) to;
            float k;
            if (w < .5f)
            {
                float t = 2*w * path.Length;
                int leg = Math.Min((int)t, path.Length-1);
                k = t - leg;
                to = Reach(spine, shoulder, path[leg]);
                from = leg == 0 ? (Joints[12].Rotation, Joints[13].Rotation, Joints[14].Rotation) : Reach(spine, shoulder, path[leg-1]);
            }
            else
            {
                // Hold in front, lift over the head, then settle into the carry.
                float swing = Max(0, 4*Min(w, 1)-3);
                bool high = swing < .6f;
                from = Reach(spine, shoulder, high ? Front : Over);
                to = Reach(spine, shoulder, high ? Over : Raised);
                k = high ? swing/.6f : (swing-.6f)/.4f;
            }
            var q12 = Quaternion.Slerp(from.Item1, to.Upper, k);
            var q13 = Quaternion.Slerp(from.Item2, to.Fore, k);
            var q14 = Quaternion.Slerp(from.Item3, to.Fist, k);
            Joints[12] = new Joint(shoulder, q12);
            Joints[13] = new Joint(shoulder + Vector3.Transform(new Vector3(0, -UpperArm, 0), q12), q13);
            Joints[14] = new Joint(Joints[13].Point + Vector3.Transform(new Vector3(0, -Forearm, 0), q13), q14);
            Joints[19] = new Joint(Joints[14], 0, -.086f, 0, 0, 0, -(curl + (.89f-curl)*Min(1, 8*w)));
            UmbrellaGrip = Joints[14].Point + Vector3.Transform(GripOffset, q14);
            UmbrellaRotation = q14 * ShaftFromHand;
        }

        const float Leg = .432f, Sole = .086f, Tau = 2*PI;
        struct Shoe { internal float Height, Pitch, Forward, Hip, Lift, Yaw; }
        readonly Shoe[] feet = new Shoe[2];

        static float Smooth(float t)
        {
            t = Math.Clamp(t, 0, 1);
            return t*t*(3-2*t);
        }

        // The stance foot travels backwards at precisely the walking speed.
        // Change pivot from heel to toes before the push-off and swing phase.
        void Foot(DistrictGround ground, int index, float beat, float weight, float shuffle, bool near)
        {
            ref Shoe foot = ref feet[index];
            int side = index*2-1;
            float phase = (beat + (side < 0 ? .5f : 0)) % 1;
            float flight = Max(0, (phase-.57f)/.43f);
            float roll = .515f*Sin(Math.Clamp((phase-.405f)*8.8f, 0, PI))
                - .169f*(1-Smooth(Min(phase, 1-phase)/.085f));
            float pivot = roll > 0 ? .166f : -.066f;
            foot.Pitch = roll * weight;
            // Short alternating steps when turning around at a shop.
            float step = Max(0, -Sin(Tau*phase));
            foot.Yaw = .073f*side + shuffle*.48f*Cos(Tau*phase);
            foot.Lift = .086f*Sin(PI*flight)*weight + .058f*step*Abs(shuffle);
            foot.Height = Sole + foot.Lift + weight*(Sole*(Cos(roll)-1) + pivot*Sin(roll));
            foot.Forward = (1-weight)*.069f*side + weight*
                (1.37f*(.285f-phase+Smooth(flight)) + pivot*(1-Cos(roll)) + Sole*Sin(roll));
            foot.Hip = .037f * Cos(Tau*phase) * weight;
            if (near) FitShoe(ground, side, ref foot);
        }

        void FitShoe(DistrictGround ground, int side, ref Shoe foot)
        {
            // Set each shoe on its own grade. The limit rejects a discontinuity
            // at a kerb if a driver has just made someone step aside.
            Vector3 heel = World(new Vector3(side*.083f, 0, foot.Forward-.066f));
            Vector3 toe = World(new Vector3(side*.083f, 0, foot.Forward+.166f));
            float back = ground.Sample(heel.X, heel.Z).Height;
            float front = ground.Sample(toe.X, toe.Z).Height;
            float slope = Math.Clamp((front-back)/(.232f*Scale.Y), -.20f, .20f);
            foot.Height += Math.Clamp((back-Origin.Y)/Scale.Y + slope*.066f, -.10f, .10f);
            foot.Pitch -= Atan(slope);
        }

        // arm and open come from Umbrellas.Arm and Umbrellas.Open. Both zero
        // leaves the original pose untouched.
        // Rotate the solved standing pose about the feet so the body lies
        // along the ground, for a resident knocked down by the player's car.
        internal void Topple(StreetLife.Resident person)
        {
            if (!person.Knocked) return;
            float f = person.Fall, angle = f*f*(3-2*f) * (PI/2-.04f);
            // Turning about Y×heading tips the head towards the heading.
            var axis = new Vector3(Cos(person.FallHeading), 0, -Sin(person.FallHeading));
            Rotation = Quaternion.Concatenate(Rotation, Quaternion.CreateFromAxisAngle(axis, angle));
            Origin += new Vector3(0, person.Lift + .12f*person.Size*Sin(angle), 0);
            UmbrellaArm = UmbrellaOpen = 0;
        }

        internal void Solve(StreetLife street, StreetLife.Resident person, float arm = 0, float open = 0)
        {
            UmbrellaArm = person.Anchored || person.AtLocker || person.Conversation != 0 || !(arm > 0) ? 0 : Min(arm, 1);
            UmbrellaOpen = UmbrellaArm > 0 ? Math.Clamp(open, 0, 1) : 0;
            UmbrellaGrip = default;
            UmbrellaRotation = Quaternion.Identity;
            Vector2 p = person.Position;
            // Someone sitting rough sits on the cardboard, not the pavement.
            Origin = new Vector3(p.X, person.Role == 6 ? person.BoardTop(street.Ground) : street.Ground.Sample(p.X, p.Y).Height, p.Y);
            Scale = new Vector3(person.Build, 1, 1) * person.Size;
            Rotation = Quaternion.CreateFromAxisAngle(Vector3.UnitY, person.Facing);
            float time = street.Clock, tick = time + person.Phase*17;
            float walk = person.Walk, beat = Tau * person.Beat;
            float swing = walk*Cos(beat-.14f) + (1-walk)*.034f*Sin(tick);
            float air = .003f*Sin(1.81f*tick);
            float lean = walk*.019f*Sin(beat) + (1-walk)*.016f*Sin(.68f*tick);
            lean += .047f*person.WaitingWeight*(1-walk);
            bool sleeping = person.Sleeping, seated = person.Seated || sleeping;
            bool drifter = person.Role >= 8;
            float nod = drifter ? person.Nod : 0;
            // Standing street people sway from foot to foot while they wait.
            if (drifter) lean += (1-walk)*(.045f*Sin(.55f*tick + 3*person.Phase) + .02f*Sin(1.37f*tick));
            // The pelvic mesh extends 109 mm below its joint in the bind pose.
            float height = seated ? person.SeatHeight/Scale.Y+.108f :
                walk*(.912f-.023f*Cos(2*beat-.28f)) + (1-walk)*(.943f+air);
            float knees = person.Role == 4 ? BenchConversation.KneeYaw(street, person, time) : 0;
            for (int k=0; k<2; k++)
            {
                if (seated)
                {
                    // Anchor the hips above the slats. Stagger the heels slightly
                    // and solve the same two rigid leg segments as for walking.
                    int side = k*2-1;
                    float stagger = person.Phase < .5f ? .043f : -.043f;
                    feet[k] = new Shoe { Height=Sole, Forward=.428f+stagger*side, Yaw=.15f*side + knees };
                    if (!sleeping) FitShoe(street.Ground, side, ref feet[k]);
                    continue;
                }
                Foot(street.Ground, k, person.Beat, walk, person.Pivot, person.DistanceSquared < 48*48);
                Shoe foot = feet[k];
                float dz = foot.Forward-foot.Hip;
                float reach = 2*Leg-.001f;
                height = Min(height, foot.Height + Sqrt(Max(0, reach*reach-dz*dz)));
            }

            int speaker = person.Conversation;
            float turn = person.SpeakingTurn(time);
            float gesture = Smooth((turn+.25f)/1.03f) * (.76f+.24f*Cos(6*time+person.Phase));
            float pitchSpine = person.Role == 6 ? .32f+.012f*Sin(.72f*tick) :
                sleeping ? .40f+.016f*Sin(1.21f*tick) + .05f*Smooth(4*Sin(.047f*tick+person.Phase*5)-3) :
                seated ? .125f+.012f*Sin(.72f*tick) :
                drifter ? .055f + (person.Role == 8 ? .17f : .12f) + .26f*nod : .055f;
            if (seated) lean *= .25f;
            float reachScreen = 0, read = 0, spineHeight = height+air;
            if (person.AtLocker)
            {
                // Read the panel, tap twice and let the arm fall back to rest.
                float seconds = person.LockerTime;
                read = Smooth(seconds/.45f)*Smooth((4.8f-seconds)/.95f);
                reachScreen = Smooth((seconds-.4f)/.82f)*Smooth((2.72f-seconds)/.84f)
                    * (1-.11f*Smooth(1-Abs(seconds-1.55f)/.23f));
                // Settle the shoulder at contact while the feet follow the grade.
                lean *= 1-reachScreen;
                swing *= 1-reachScreen;
                spineHeight += (.943f-spineHeight)*reachScreen;
                pitchSpine += (.17f-pitchSpine)*reachScreen;
            }
            var spine = new Joint(lean, spineHeight, 0, pitchSpine, .115f*swing+.07f*turn, -lean*1.57f);
            Joints[0] = spine;
            Joints[4] = seated ? new Joint(0, height, 0) : new Joint(lean*.41f, height, 0, 0, -.091f*swing);
            Joints[5] = spine;
            float look = .184f*Sin(.662f*tick) + .057f*Sin(1.93f*tick);
            float tilt = .031f*Sin(tick*2.7f)-.013f;
            float watch = 0;
            if (speaker != 0)
            {
                // Face the partner at eye level even with unequal heights.
                look = .117f*speaker + .066f*Sin(.851f*tick) - .07f*turn;
                float separation = Vector2.Distance(person.Start, person.Partner.Start);
                tilt += Atan2(1.60f*(person.Size-person.Partner.Size), separation);
                tilt += .072f*Sin(4*tick)*(1-gesture);
            }
            else if (person.UsesWaitingRoute) look = Math.Clamp(look + person.WaitingLook, -1.02f, 1.02f);
            else if (person.Role == 1) look += .39f*Sin(.926f*tick);
            else if (person.Role == 6)
            {
                // Head low over the knees; now and then a slow look up.
                float up = Smooth(2.4f*Sin(.21f*tick + 9*person.Phase) - 1.5f);
                look = .15f*Sin(.31f*tick) + .3f*up*Sin(.13f*tick);
                tilt += .06f - .48f*up;
            }
            else if (sleeping)
            {
                look = 0;
                tilt += .28f;
            }
            else if (drifter)
            {
                look *= .6f;
                tilt += .13f + .55f*nod;
            }
            else if (seated)
            {
                // Look across the pavement, occasionally lowering the gaze.
                look += .21f*Sin(.39f*tick);
                look = BenchConversation.Blend(street, person, time, look);
                tilt += .19f*Smooth(3*Sin(.51f*tick)-1.9f)-pitchSpine;
                if (person.Style == 10)
                {
                    // The rolled sleeve exposes a watch on the left forearm.
                    // Follow the wrist up, then look away before lowering it.
                    float check = (tick+7.5f) % 15.5f;
                    watch = Smooth(check/.76f)*Smooth((2.72f-check)/.9f);
                    float gaze = Smooth((check-.15f)/.58f)*Smooth((2.36f-check)/.65f);
                    look += (-.17f-look)*gaze;
                    tilt += (.52f-tilt)*gaze;
                }
            }
            else if (person.AtLocker)
            {
                look += (-.26f-look)*read;
                tilt += (.59f-pitchSpine-tilt)*read;
            }
            var head = new Joint(spine, 0, .66f, .028f+.042f*watch+.028f*read, tilt, look-.105f*swing, -.025f*Sin(1.84f*tick));
            Joints[1] = head;
            float t = tick % (3.12f + person.Phase*2.9f);
            float blink = Smooth(t/.059f)*(1-Smooth((t-.083f)/.115f));
            float speech = speaker != 0 ? gesture*(.041f+.029f*Sin(20*tick)) : 0;
            Joints[2] = new Joint(head, 0, -.0072f*blink, 0);
            Joints[3] = new Joint(head, 0, .037f*speech, 0, speech);

            for (int k=0; k<2; k++)
            {
                int i = 6+k*6, s = k*2-1;
                Shoe foot = feet[k];
                // Allow for the folded trouser fabric under each thigh.
                float hip = seated ? height+.030f : height;
                float dy = hip-foot.Height, dz = foot.Forward-foot.Hip;
                float bend = Acos(Min(1, Sqrt(dy*dy+dz*dz)/(2*Leg)));
                Joints[i+3] = new Joint(.083f*s, hip, foot.Hip, -Atan2(dz,dy)-bend);
                Joints[i+4] = new Joint(Joints[i+3], 0, -Leg, 0, 2*bend);
                Joints[i+5] = new Joint(.083f*s, foot.Height, foot.Forward, foot.Pitch, foot.Yaw);

                if (person.Rough && seated)
                {
                    // Forearms over the raised knees, wrists just in front of
                    // the shins and the hands hanging loose.
                    Vector3 shoulder = new Joint(spine, s*.19f, .444f, 0).Point;
                    Vector3 wrist = new Vector3(s*.08f, .43f, .56f), droop = new Vector3(s*.05f, -1, .35f);
                    var inverse = Quaternion.Inverse(spine.Rotation);
                    var rest = new Hold(Vector3.Transform(wrist-spine.Point, inverse), Vector3.Transform(new Vector3(s*.7f, -.15f, -.25f), inverse),
                        Vector3.Transform(droop, inverse), Vector3.Transform(new Vector3(-s, 0, 0), inverse));
                    var (upper, fore, fist) = Reach(spine, shoulder, rest);
                    Joints[i] = new Joint(shoulder, upper);
                    Joints[i+1] = new Joint(shoulder + Vector3.Transform(new Vector3(0, -UpperArm, 0), upper), fore);
                    Joints[i+2] = new Joint(Joints[i+1].Point + Vector3.Transform(new Vector3(0, -Forearm, 0), fore), fist);
                    Joints[18+k] = new Joint(Joints[i+2], 0, -.086f, 0, 0, 0, -s*.5f);
                    continue;
                }
                if (seated)
                {
                    // Elbows by the waist, forearms angled in, palms over the knees.
                    float lift = k == 0 ? watch : 0;
                    Joints[i] = new Joint(spine, s*.19f, .444f, 0, -.087f-.92f*lift, 0, s*.105f);
                    // Match the thigh slope and cancel the breathing tilt.
                    float drop = spine.Point.Y-Joints[i+4].Point.Y;
                    float forearm = -1.434f-pitchSpine+drop/Leg;
                    forearm += (-1.57f-forearm)*lift;
                    Joints[i+1] = new Joint(Joints[i], 0, -.3f, 0, forearm, -s*.345f+.65f*lift);
                    // Turn the dial towards the face without swinging the elbow.
                    if (lift > 0) Joints[i+1] = new Joint(Joints[i+1], 0, 0, 0, 0, 1.42f*lift);
                    Joints[i+2] = new Joint(Joints[i+1], 0, -.254f, 0, -.21f*(1-lift), -s*1.21f*(1-lift));
                    Joints[18+k] = new Joint(Joints[i+2], 0, -.086f, 0, 0, 0, -s*.17f+.47f*lift);
                    continue;
                }

                bool carrying = person.Tote && s == -1;
                bool emphasis = !carrying && (person.Tote ? speaker != 0 : speaker == s);
                float pose = emphasis ? gesture : 0;
                float pitch = carrying ? .08f*s*swing : .357f*s*swing+.093f-.48f*pose;
                float elbow = carrying ? -.093f : -.238f-.088f*s*swing-1.085f*pose;
                if (s < 0 && reachScreen > 0)
                {
                    // The diagonal locker screen is 71 cm ahead. Fold the elbow
                    // on the way up, then roll the fingertips onto the panel.
                    float f = reachScreen;
                    pitch += (-1.1473f-pitch)*f;
                    elbow += (-.6023f-elbow)*f - 1.65f*f*(1-f);
                    Joints[i] = new Joint(spine, -.19f, .444f, 0, pitch, 0, -.118f+.078f*f);
                    Joints[i+1] = new Joint(Joints[i], 0, -.3f, 0, elbow, .048f*f, .13f-.1f*f);
                    Joints[i+2] = new Joint(Joints[i+1], 0, -.254f, 0, .018f*f, -.105f*(1-f));
                    float rest = .212f+.085f*Sin(tick+s);
                    Joints[18] = new Joint(Joints[i+2], 0, -.086f, 0, 0, 0, rest+(.7384f-rest)*f);
                    continue;
                }
                Joints[i] = new Joint(spine, s*.19f, .444f, 0, pitch,
                    s*.22f*pose, s*(carrying ? .222f : .118f+.084f*pose));
                Joints[i+1] = new Joint(Joints[i], 0, -.3f, 0, elbow, 0, -s*.13f);
                Joints[i+2] = new Joint(Joints[i+1], 0, -.254f, 0, -.15f*pose, s*(.105f-.67f*pose), -s*.096f*pose);
                float curl = carrying ? .89f : .212f+.085f*Sin(tick+s)+.114f*pose;
                Joints[18+k] = new Joint(Joints[i+2], 0, -.086f, 0, 0, 0, -s*curl);
                if (s > 0 && UmbrellaArm > 0) Carry(spine, UmbrellaArm, curl, person.Style == 3 || person.Style == 8);
                if (carrying)
                    Joints[5] = new Joint(Joints[i+2], -.006f, -.086f, .008f, -.092f-.05f*s*swing, 0, .006f);
            }
            if (sleeping) Recline(street, person);
        }

        // Lay the curled sitting pose on its right side about the heading,
        // so the head lies to the right, then rest the lowest joint 7 cm
        // above the sleeping bag. The 7 cm stands for flesh and clothing.
        internal const float ReclineClearance = .07f;
        void Recline(StreetLife street, StreetLife.Resident person)
        {
            var forward = new Vector3(Sin(person.Facing), 0, Cos(person.Facing));
            Rotation = Quaternion.Concatenate(Rotation, Quaternion.CreateFromAxisAngle(forward, -PI/2));
            float low = float.MaxValue;
            foreach (var joint in Joints) low = Min(low, Vector3.Transform(joint.Point*Scale, Rotation).Y);
            // The mat lies on the cardboard, as in StreetProps.
            float floor = person.BoardTop(street.Ground);
            Origin = new Vector3(Origin.X, floor + person.SeatHeight + ReclineClearance - low, Origin.Z);
        }
    }
}
