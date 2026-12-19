using System;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    // A seated resident with a talking pair in front of the bench follows the
    // conversation: the head turns to whoever is speaking (the same
    // SpeakingTurn the pair uses for gestures) and the knees angle towards the
    // pair on a slow loop of their own. Pure function of the crowd state and
    // the street clock, so photo freeze, pause and F9 reproduce it.
    // Seated residents with no pair within Reach are returned unchanged.
    internal static class BenchConversation
    {
        // MathF.Tau is not in Unity's .NET Standard 2.1 profile.
        const float Tau = 2f * PI;
        internal const float Reach = 3.4f;     // seat root to a speaker, metres (design)
        internal const float MaxLook = .95f;   // head yaw limit relative to the body, radians (design)

        static StreetLife.Resident Pair(StreetLife street, StreetLife.Resident seated)
        {
            if (!seated.Seated) return null;
            StreetLife.Resident best = null;
            float bestD = Reach*Reach;
            var all = street.Residents;
            for (int i = 0; i < street.RouteCount; i++)
            {
                var r = all[i];
                if (r.Conversation == 0 || !r.Visible || !r.Partner.Visible) continue;
                float d = Vector2.DistanceSquared(r.Position, seated.Position);
                if (d < bestD) { bestD = d; best = r; }
            }
            return best;
        }

        // Weight 0..1 and the head yaw towards the current speaker.
        internal static float Look(StreetLife street, StreetLife.Resident seated, float time, out float weight)
        {
            weight = 0;
            var near = Pair(street, seated);
            if (near == null) return 0;
            var other = near.Partner;
            float a = near.SpeakingTurn(time), b = other.SpeakingTurn(time);
            var speaker = a >= b ? near : other;
            Vector2 d = speaker.Position - seated.Position;
            float yaw = Atan2(d.X, d.Y) - seated.Facing;
            yaw = Atan2(Sin(yaw), Cos(yaw));
            // Ease the head between speakers; hold short of the shoulder limit.
            float speaking = Math.Clamp((Max(a, b) + .25f)/1.03f, 0, 1);
            weight = speaking*speaking*(3 - 2*speaking);
            return Math.Clamp(yaw, -MaxLook, MaxLook);
        }

        // Called from Stride.Solve after the seated look is set.
        internal static float Blend(StreetLife street, StreetLife.Resident seated, float time, float look)
        {
            float target = Look(street, seated, time, out float weight);
            return weight > 0 ? look + (target - look)*(.35f + .55f*weight) : look;
        }

        // Knee yaw added to both shoes: a slow 9.3 s shift of the legs between
        // the two speakers, independent of the head and the pair's own loop.
        internal static float KneeYaw(StreetLife street, StreetLife.Resident seated, float time)
        {
            var near = Pair(street, seated);
            if (near == null) return 0;
            float Side(StreetLife.Resident r)
            {
                Vector2 d = r.Position - seated.Position;
                float a = Atan2(d.X, d.Y) - seated.Facing;
                return Math.Clamp(Atan2(Sin(a), Cos(a)), -.6f, .6f);
            }
            float loop = .5f + .5f*Sin(Tau*(time/9.3f + seated.Phase));
            return .6f*(Side(near) + (Side(near.Partner) - Side(near))*loop);
        }
    }
}
