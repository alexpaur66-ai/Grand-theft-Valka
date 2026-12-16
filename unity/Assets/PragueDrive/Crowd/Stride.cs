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
            if (!near) return;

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
            float height = walk*(.912f-.023f*Cos(2*beat-.28f)) + (1-walk)*(.943f+air);
            for (int k=0; k<2; k++)
            {
                Foot(street.Ground, k, person.Beat, walk, person.Pivot, person.DistanceSquared < 48*48);
                Shoe foot = feet[k];
                float dz = foot.Forward-foot.Hip;
                float reach = 2*Leg-.001f;
                height = Min(height, foot.Height + Sqrt(Max(0, reach*reach-dz*dz)));
            }

            int speaker = person.Conversation;
            float turn = speaker * Sin(1.41f*time + .19f*p.X + .16f*p.Y);
            float gesture = Smooth((turn+.25f)/1.03f) * (.76f+.24f*Cos(6*time+person.Phase));
            var spine = new Joint(lean, height+air, 0, .055f, .115f*swing+.07f*turn, -lean*1.57f);
            Joints[0] = spine;
            Joints[4] = new Joint(lean*.41f, height, 0, 0, -.091f*swing);
            Joints[5] = spine;
            float look = .184f*Sin(.662f*tick) + .057f*Sin(1.93f*tick);
            float tilt = .031f*Sin(tick*2.7f)-.013f;
            if (speaker != 0)
            {
                // Face the partner at eye level even with unequal heights.
                look = .117f*speaker + .066f*Sin(.851f*tick) - .07f*turn;
                float separation = Vector2.Distance(person.Start, person.Partner.Start);
                tilt += Atan2(1.60f*(person.Size-person.Partner.Size), separation);
                tilt += .072f*Sin(4*tick)*(1-gesture);
            }
            else if (person.Role == 1) look += .39f*Sin(.926f*tick);
            var head = new Joint(spine, 0, .66f, .028f, tilt, look-.105f*swing, -.025f*Sin(1.84f*tick));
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
                float dy = height-foot.Height, dz = foot.Forward-foot.Hip;
                float bend = Acos(Min(1, Sqrt(dy*dy+dz*dz)/(2*Leg)));
                Joints[i+3] = new Joint(.083f*s, height, foot.Hip, -Atan2(dz,dy)-bend);
                Joints[i+4] = new Joint(Joints[i+3], 0, -Leg, 0, 2*bend);
                Joints[i+5] = new Joint(.083f*s, foot.Height, foot.Forward, foot.Pitch, foot.Yaw);

                bool carrying = person.Tote && s == -1;
                bool emphasis = !carrying && (person.Tote ? speaker != 0 : speaker == s);
                float pose = emphasis ? gesture : 0;
                float pitch = carrying ? .08f*s*swing : .357f*s*swing+.093f-.48f*pose;
                float elbow = carrying ? -.093f : -.238f-.088f*s*swing-1.085f*pose;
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
