using System.Collections.Generic;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    internal readonly struct PinTurn
    {
        internal bool Visible => Action != null;
        internal bool Tight { get; }
        internal float Metres { get; }
        internal string Action { get; }
        internal string Label => !Tight ? Action : Action == "LEFT" ? "TIGHT LEFT" : "TIGHT RIGHT";

        internal PinTurn(string action, float metres, bool tight = false)
        {
            Action = action;
            Metres = metres;
            Tight = tight;
        }
    }

    // Advisory changes of direction on the selected game map line.
    internal static class PinTurns
    {
        const string Left = "LEFT", Right = "RIGHT", Back = "TURN BACK";
        const float Lookahead = 160, TurnReach = 12, MinLeg = 4, PeakRange = 8;
        const float NearHeading = 5, FarHeading = 18;
        static readonly float TurnCos = Cos(50 * (PI / 180));
        static readonly float TightCos = Cos(115 * (PI / 180));
        static readonly float HairpinCos = Cos(155 * (PI / 180));
        static readonly float FollowCos = Cos(58 * (PI / 180));
        static readonly float OppositeCos = Cos(150 * (PI / 180));
        static readonly float StraightCos = Cos(18 * (PI / 180));

        // The line runs from the player's snapped position to the pin. Heading
        // is clockwise from north. Distances follow the line through crossings.
        internal static PinTurn Next(IReadOnlyList<(float X, float Z)> line, float headingDegrees)
        {
            if (line == null || line.Count < 2 || !float.IsFinite(headingDegrees)) return default;
            Vector2 near = Chord(line, 0, 1, NearHeading, out float nearMetres);
            if (nearMetres < NearHeading || near.LengthSquared() < MinLeg * MinLeg) return default;
            float radians = (headingDegrees % 360) * (PI / 180);
            Vector2 forward = new(Sin(radians), Cos(radians));
            Vector2 approach = Vector2.Normalize(near);
            float alignment = Vector2.Dot(forward, approach);
            if (alignment < FollowCos)
            {
                // A broad heading deadband hides cues while the car faces across
                // the line. Require a sustained opposite leg to suggest turning back.
                if (alignment > OppositeCos) return default;
                Vector2 far = Chord(line, 0, 1, FarHeading, out float farMetres);
                Vector2 continuation = far - near;
                if (farMetres < FarHeading || continuation.LengthSquared() < MinLeg * MinLeg) return default;
                continuation = Vector2.Normalize(continuation);
                return Vector2.Dot(approach, continuation) >= StraightCos &&
                    Vector2.Dot(forward, continuation) <= OppositeCos ? new PinTurn(Back, 0) : default;
            }

            float at = 0, first = 0, bestCos = TurnCos;
            PinTurn best = default;
            for (int i = 1; i + 1 < line.Count; i++)
            {
                at += Vector2.Distance(Point(line[i - 1]), Point(line[i]));
                if (!float.IsFinite(at) || at > Lookahead || (best.Visible && at > first + PeakRange)) break;
                if (at < MinLeg) continue;
                Vector2 incoming = -Chord(line, i, -1, TurnReach, out _);
                Vector2 outgoing = Chord(line, i, 1, TurnReach, out _);
                if (incoming.LengthSquared() < MinLeg * MinLeg || outgoing.LengthSquared() < MinLeg * MinLeg)
                    continue;
                float cosine = Vector2.Dot(Vector2.Normalize(incoming), Vector2.Normalize(outgoing));
                // Keep the first of similarly sharp vertices on a rounded corner.
                // The terminal link turns gradually enough to hide both forks
                // from the angle test. Signal only where the route enters it.
                if (cosine >= TurnCos && !Wayfinding.EntersTerminalLink(Point(line[i]), Point(line[i + 1])))
                    continue;
                if (best.Visible && cosine >= bestCos - .01f) continue;
                float side = incoming.Y * outgoing.X - incoming.X * outgoing.Y;
                string action = cosine <= HairpinCos ? Back : side > 0 ? Right : Left;
                if (best.Visible && action != best.Action && action != Back) break;
                if (!best.Visible) first = at;
                // Warn early on near-reversals like the downhill Kroupova
                // approach. Keep the side of the turn and the existing distance.
                best = new PinTurn(action, at, action != Back && cosine <= TightCos);
                bestCos = cosine;
            }
            return best;
        }

        static Vector2 Point((float X, float Z) point) => new(point.X, point.Z);

        // Use a world-distance chord so short edges and dense sampling do not
        // determine the angle. Only the small neighborhood around a bend is read.
        static Vector2 Chord(IReadOnlyList<(float X, float Z)> line, int index, int step, float reach,
                             out float metres)
        {
            Vector2 origin = Point(line[index]), from = origin;
            metres = 0;
            for (int i = index + step; i >= 0 && i < line.Count; i += step)
            {
                Vector2 to = Point(line[i]);
                float length = Vector2.Distance(from, to);
                if (!float.IsFinite(length)) return default;
                if (length > 0 && length >= reach - metres)
                {
                    float t = (reach - metres) / length;
                    metres = reach;
                    return Vector2.Lerp(from, to, t) - origin;
                }
                metres += length;
                from = to;
            }
            return from - origin;
        }
    }
}
