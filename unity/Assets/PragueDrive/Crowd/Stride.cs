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

        internal void Solve(StreetLife street, StreetLife.Resident person)
        {
            Vector2 p = person.Position;
            Origin = new Vector3(p.X, street.Ground.Sample(p.X, p.Y).Height, p.Y);
            Scale = new Vector3(person.Build, 1, 1) * person.Size;
            Rotation = Quaternion.CreateFromAxisAngle(Vector3.UnitY, person.Facing);
            float time = street.Clock, tick = time + person.Phase*17;
            float walk = person.Walk, beat = Tau * person.Beat;
            float swing = walk*Cos(beat-.14f) + (1-walk)*.034f*Sin(tick);
            float air = .003f*Sin(1.81f*tick);
            float lean = walk*.019f*Sin(beat) + (1-walk)*.016f*Sin(.68f*tick);
            bool seated = person.Seated;
            // The pelvic mesh extends 109 mm below its joint in the bind pose.
            float height = seated ? person.SeatHeight/Scale.Y+.108f :
                walk*(.912f-.023f*Cos(2*beat-.28f)) + (1-walk)*(.943f+air);
            for (int k=0; k<2; k++)
            {
                if (seated)
                {
                    // Anchor the hips above the slats. Stagger the heels slightly
                    // and solve the same two rigid leg segments as for walking.
                    int side = k*2-1;
                    float stagger = person.Phase < .5f ? .043f : -.043f;
                    feet[k] = new Shoe { Height=Sole, Forward=.428f+stagger*side, Yaw=.15f*side };
                    FitShoe(street.Ground, side, ref feet[k]);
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
            float pitchSpine = seated ? .125f+.012f*Sin(.72f*tick) : .055f;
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
            else if (person.Role == 1) look += .39f*Sin(.926f*tick);
            else if (seated)
            {
                // Look across the pavement, occasionally lowering the gaze.
                look += .21f*Sin(.39f*tick);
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
                if (carrying)
                    Joints[5] = new Joint(Joints[i+2], -.006f, -.086f, .008f, -.092f-.05f*s*swing, 0, .006f);
            }
        }
    }
}
