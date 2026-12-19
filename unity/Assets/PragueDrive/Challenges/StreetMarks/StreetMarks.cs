using System;
using System.Collections.Generic;
using static System.MathF;

namespace PragueDrive
{
    internal enum MarkKind { Speed, Jump }

    /// <summary>One marked spot, placed by route station (metres along Route.csv).</summary>
    internal readonly struct StreetMark
    {
        internal readonly string Name;
        internal readonly MarkKind Kind;
        internal readonly float Station;
        internal StreetMark(string name, MarkKind kind, float station) { Name = name; Kind = kind; Station = station; }
    }

    /// <summary>
    /// Design table of speed spots and jump spots. No fine, no police: a spot
    /// only keeps a best mark. The stations were picked from Route.csv on
    /// straight stretches (heading change under 6 degrees and grade under 3 %
    /// over 60 m either side) and the check re-measures them. Names, sizes and
    /// the kicker angle are design values, not mapped features.
    /// </summary>
    internal static class StreetMarkBoard
    {
        /// <summary>Speed spot: peak speed between these distances before and after the station.</summary>
        internal const float TrapHalfLength = 15f;
        /// <summary>Half width of a spot across the route centre line, metres (design).</summary>
        internal const float HalfWidth = 6f;
        /// <summary>A pass slower than this is not a mark, km/h (design).</summary>
        internal const float MinTrapKph = 10f;
        /// <summary>A kicker needs at least this much speed, m/s (design, 30 km/h).</summary>
        internal const float MinJumpSpeed = 30f / 3.6f;
        /// <summary>Speed counted for a kicker is capped here, m/s (design, 100 km/h).</summary>
        internal const float MaxJumpSpeed = 100f / 3.6f;
        /// <summary>The imagined kicker's launch angle, degrees (design).</summary>
        internal const float KickerDegrees = 12f;
        internal const float Gravity = 9.81f;
        /// <summary>The checked straight stretch either side of a spot, metres.</summary>
        internal const float SafeHalfSpan = 60f;
        /// <summary>No two spots are closer than this along the route, metres.</summary>
        internal const float MinSeparation = 60f;

        internal static readonly StreetMark[] All =
        {
            new StreetMark("Speed spot · Radlická, north straight", MarkKind.Speed, 330),
            new StreetMark("Jump spot · Radlická, north straight", MarkKind.Jump, 390),
            new StreetMark("Speed spot · Radlická, middle straight", MarkKind.Speed, 450),
            new StreetMark("Jump spot · Radlická, the long flat, north end", MarkKind.Jump, 710),
            new StreetMark("Speed spot · Radlická, the long flat", MarkKind.Speed, 770),
            new StreetMark("Jump spot · Radlická, the long flat, middle", MarkKind.Jump, 830),
            new StreetMark("Speed spot · Radlická, the long flat, south end", MarkKind.Speed, 890),
            new StreetMark("Speed spot · Křížová, level stretch", MarkKind.Speed, 1650),
            new StreetMark("Speed spot · Křížová, lower straight", MarkKind.Speed, 1830),
            new StreetMark("Jump spot · Křížová, lower straight", MarkKind.Jump, 1890),
        };

        /// <summary>Distance a car at this speed would clear off the imagined kicker, metres.</summary>
        internal static float JumpLength(float speed)
        {
            float v = Min(Max(speed, 0f), MaxJumpSpeed);
            return v * v * Sin(2f * KickerDegrees * PI / 180f) / Gravity;
        }
    }

    /// <summary>
    /// Result of one pass over a spot. Value is km/h for a speed spot and
    /// metres for a jump. The jump is scored, not flown: the car model has no
    /// airborne state, so the length is a ballistic estimate from the speed at
    /// the lip.
    /// </summary>
    internal readonly struct MarkResult
    {
        internal readonly StreetMark Mark;
        internal readonly float Value, Previous;
        internal readonly bool NewBest;
        internal MarkResult(StreetMark mark, float value, float previous, bool best)
        { Mark = mark; Value = value; Previous = previous; NewBest = best; }

        internal string Text
        {
            get
            {
                string unit = Mark.Kind == MarkKind.Speed ? "km/h" : "m";
                string value = Mark.Kind == MarkKind.Speed ? $"{Round(Value):F0}" : $"{Value:F1}";
                string tail = NewBest ? (Previous > 0 ? "  new best" : "  first mark")
                    : $"  best {(Mark.Kind == MarkKind.Speed ? $"{Round(Previous):F0}" : $"{Previous:F1}")} {unit}";
                return $"{Mark.Name}    {value} {unit}{tail}";
            }
        }
    }

    /// <summary>Watches the car and keeps each spot's best mark for the session.</summary>
    internal sealed class StreetMarkTracker
    {
        readonly FreeDriveMap map;
        readonly StreetMark[] marks;
        readonly bool[] inside;
        readonly float[] peak, entry;
        readonly float[] best;
        float lastStation = float.NaN;
        bool lastValid;

        internal StreetMarkTracker(FreeDriveMap map, StreetMark[] marks = null)
        {
            this.map = map;
            this.marks = marks ?? StreetMarkBoard.All;
            inside = new bool[this.marks.Length];
            peak = new float[this.marks.Length];
            entry = new float[this.marks.Length];
            best = new float[this.marks.Length];
        }

        internal int Count => marks.Length;
        internal StreetMark Mark(int i) => marks[i];
        /// <summary>Best mark this session, 0 if none.</summary>
        internal float Best(int i) => best[i];

        /// <summary>Forget the pass in progress (teleport, new car, out of the car).</summary>
        internal void Interrupt()
        {
            Array.Clear(inside, 0, inside.Length);
            lastValid = false;
        }

        /// <summary>
        /// Call every frame with the car position and its signed forward speed
        /// in m/s. Returns a result on the frame a pass is scored.
        /// </summary>
        internal MarkResult? Step(float x, float z, float speed, bool inCar)
        {
            if (!inCar) { Interrupt(); return null; }
            var near = map.Closest(x, z);
            bool onRoute = near.Gap <= StreetMarkBoard.HalfWidth;
            float station = near.Station;
            MarkResult? scored = null;
            for (int i = 0; i < marks.Length; i++)
            {
                var m = marks[i];
                if (m.Kind == MarkKind.Speed)
                {
                    bool now = onRoute && Abs(station - m.Station) <= StreetMarkBoard.TrapHalfLength;
                    if (now)
                    {
                        if (!inside[i]) { inside[i] = true; peak[i] = 0; entry[i] = station; }
                        peak[i] = Max(peak[i], speed);
                    }
                    else if (inside[i])
                    {
                        inside[i] = false;
                        // A full pass runs most of the 30 m trap; turning in and out does not count.
                        float run = Abs(station - entry[i]);
                        float kph = peak[i] * 3.6f;
                        if (run >= StreetMarkBoard.TrapHalfLength * 1.4f && kph >= StreetMarkBoard.MinTrapKph)
                            scored = Record(i, kph) ?? scored;
                    }
                }
                else if (onRoute && lastValid && Abs(station - lastStation) < 12f &&
                         (lastStation - m.Station) * (station - m.Station) < 0f)
                {
                    // Crossed the lip in the direction of travel.
                    bool forward = (station - lastStation) * speed > 0f;
                    float v = Abs(speed);
                    if (forward && v >= StreetMarkBoard.MinJumpSpeed)
                        scored = Record(i, StreetMarkBoard.JumpLength(v)) ?? scored;
                }
            }
            lastStation = station;
            lastValid = onRoute;
            return scored;
        }

        MarkResult? Record(int i, float value)
        {
            float previous = best[i];
            bool isBest = value > previous;
            if (isBest) best[i] = value;
            return new MarkResult(marks[i], value, previous, isBest);
        }
    }
}
