using System;
using System.Collections.Generic;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>What an advisory cue tells the driver. End marks the end of the street line.</summary>
    public enum CueKind { None, Continue, Left, Right, End }

    /// <summary>A junction or sharp bend on the street line, measured travelling away from Anděl.</summary>
    public readonly struct RouteTurn
    {
        /// <summary>Route station in metres. Junctions use the station where the street name changes.</summary>
        public readonly float Station;
        /// <summary>Signed heading change in degrees with increasing station. Positive turns right (clockwise from above).</summary>
        public readonly float Angle;
        /// <summary>Street names on the lower and higher station side. Equal for a bend.</summary>
        public readonly string Before, After;

        public RouteTurn(float station, float angle, string before, string after)
        {
            Station = station; Angle = angle; Before = before; After = after;
        }

        public bool Junction => Before != After;
        public CueKind Kind(bool reverse) => TurnCues.Classify(reverse ? -Angle : Angle, Junction);
        public string Destination(bool reverse) => reverse ? Before : After;
    }

    /// <summary>The next advisory cue for the travel direction. Default is hidden.</summary>
    public readonly struct TurnCue
    {
        public readonly CueKind Kind;
        /// <summary>The street the driver is on after the cue.</summary>
        public readonly string Street;
        /// <summary>Remaining distance along the street line, never negative.</summary>
        public readonly float Metres;
        /// <summary>Route station of the cue and the signed heading change in the travel direction.</summary>
        public readonly float Station, Degrees;
        /// <summary>True when travelling toward Anděl (decreasing station).</summary>
        public readonly bool Reverse;

        public TurnCue(CueKind kind, string street, float metres, float station, float degrees, bool reverse)
        {
            Kind = kind; Street = street; Metres = metres; Station = station; Degrees = degrees; Reverse = reverse;
        }

        public bool Visible => Kind != CueKind.None;
    }

    /// <summary>
    /// Advisory turn cues derived from the free-drive street line. Nothing here steers the car.
    /// Cues are hidden while the car is away from the line or pointing across it.
    /// </summary>
    public sealed class TurnCues
    {
        // Heading change across ±Window metres marks a sharp bend. Junctions turn
        // left or right above TurnDegrees, otherwise the driver continues.
        public const float Window = 15, BendDegrees = 45, TurnDegrees = 30;
        // A bend this close to a street change is reported as part of that junction.
        public const float MergeRange = 25;
        // A cue stays current until the car is this far past it, which absorbs jitter at the corner.
        public const float PassMargin = 10;
        // Lateral distance from the line: join within JoinGap, leave beyond LeaveGap.
        public const float JoinGap = 12, LeaveGap = 18;
        // Heading relative to the line: join within 50°, leave beyond 70°, in either direction.
        public const float JoinDegrees = 50, LeaveDegrees = 70;
        // Distance along the line either side of the nearest point used for the heading comparison.
        public const float Reach = 8;

        static readonly float JoinCos = Cos(JoinDegrees * (PI / 180)), LeaveCos = Cos(LeaveDegrees * (PI / 180));

        readonly FreeDriveMap map;
        readonly RouteTurn[] turns;
        readonly string firstStreet, lastStreet;
        // aligned: the car follows the line, toward Anděl when reverse is set.
        // established: reverse holds a direction cued since the car last joined the line.
        bool onRoute, aligned, established, reverse;

        public IReadOnlyList<RouteTurn> Turns { get; }
        public TurnCue Current { get; private set; }

        public TurnCues(FreeDriveMap map)
        {
            this.map = map ?? throw new ArgumentNullException(nameof(map));
            turns = Derive(map);
            Turns = Array.AsReadOnly(turns);
            firstStreet = map.At(0).Name;
            lastStreet = map.At(map.Length).Name;
        }

        public static CueKind Classify(float degrees, bool junction)
        {
            float limit = junction ? TurnDegrees : BendDegrees;
            if (degrees >= limit) return CueKind.Right;
            if (degrees <= -limit) return CueKind.Left;
            return junction ? CueKind.Continue : CueKind.None;
        }

        static float Wrap(float degrees)
        {
            degrees %= 360;
            if (degrees > 180) degrees -= 360;
            else if (degrees <= -180) degrees += 360;
            return degrees;
        }

        static RouteTurn[] Derive(FreeDriveMap map)
        {
            float length = map.Length;
            int count = (int)Floor(length) + 2;
            var station = new float[count];
            var heading = new float[count];
            for (int i = 0; i < count; ++i)
            {
                station[i] = Min(i, length);
                float yaw = map.At(station[i]).Yaw;
                // Unwrap so a hairpin past 180° keeps its sign.
                heading[i] = i == 0 ? yaw : heading[i - 1] + Wrap(yaw - heading[i - 1]);
            }
            int w = (int)Window;
            var bend = new float[count];
            for (int i = 0; i < count; ++i)
                bend[i] = heading[Math.Min(count - 1, i + w)] - heading[Math.Max(0, i - w)];

            var found = new List<RouteTurn>();

            // Street changes. A name belongs to the outgoing segment, so bisect to the vertex.
            for (int i = 0; i + 1 < count; ++i)
            {
                string before = map.At(station[i]).Name, after = map.At(station[i + 1]).Name;
                if (before == after) continue;
                float lo = station[i], hi = station[i + 1];
                for (int k = 0; k < 32 && hi - lo > 1e-4f; ++k)
                {
                    float mid = (lo + hi) * .5f;
                    if (map.At(mid).Name == before) lo = mid;
                    else hi = mid;
                }
                float angle = 0;
                for (int j = 0; j < count; ++j)
                    if (Abs(station[j] - hi) <= MergeRange && Abs(bend[j]) > Abs(angle)) angle = bend[j];
                found.Add(new RouteTurn(hi, angle, before, after));
            }

            // Sharp bends: runs of one sign above the threshold, reported at their peak.
            int junctions = found.Count;
            for (int i = 0; i < count;)
            {
                if (Abs(bend[i]) < BendDegrees) { ++i; continue; }
                float sign = Sign(bend[i]);
                int start = i, peak = i;
                for (; i < count && bend[i] * sign >= BendDegrees; ++i)
                    if (Abs(bend[i]) > Abs(bend[peak])) peak = i;
                // Report the middle of the plateau around the peak, so a clean
                // corner is cued at its vertex rather than where the window first reaches it.
                int first = peak, last = peak;
                while (first > start && Abs(bend[first - 1]) >= Abs(bend[peak]) - 1) --first;
                while (last + 1 < i && Abs(bend[last + 1]) >= Abs(bend[peak]) - 1) ++last;
                peak = (first + last) / 2;
                float at = station[peak];
                bool merged = false;
                for (int j = 0; j < junctions; ++j) merged |= Abs(found[j].Station - at) <= MergeRange;
                if (merged) continue;
                string name = map.At(at).Name;
                found.Add(new RouteTurn(at, bend[peak], name, name));
            }

            found.Sort((a, b) => a.Station.CompareTo(b.Station));
            return found.ToArray();
        }

        /// <summary>
        /// The cue for a known station and direction, without any hysteresis.
        /// A non-finite station is rejected with a hidden cue.
        /// </summary>
        public TurnCue Next(float station, bool reverse)
        {
            if (!float.IsFinite(station)) return default;
            float s = Min(map.Length, Max(0, station));
            if (!reverse)
            {
                for (int i = 0; i < turns.Length; ++i)
                {
                    var t = turns[i];
                    if (s > t.Station + PassMargin) continue;
                    return new TurnCue(t.Kind(false), t.After, Max(0, t.Station - s), t.Station, t.Angle, false);
                }
                return new TurnCue(CueKind.End, lastStreet, map.Length - s, map.Length, 0, false);
            }
            for (int i = turns.Length - 1; i >= 0; --i)
            {
                var t = turns[i];
                if (s < t.Station - PassMargin) continue;
                return new TurnCue(t.Kind(true), t.Before, Max(0, s - t.Station), t.Station, -t.Angle, true);
            }
            return new TurnCue(CueKind.End, firstStreet, s, 0, 0, true);
        }

        /// <summary>Update from the car's position (metres) and yaw (degrees, 0 = +Z north, 90 = +X east).</summary>
        public TurnCue Update(float x, float z, float yaw)
        {
            if (!float.IsFinite(x) || !float.IsFinite(z) || !float.IsFinite(yaw))
                return Hide();
            return Update(map.Closest(x, z), yaw);
        }

        /// <summary>
        /// Update from a nearest point the caller already has, so a HUD can share its per-frame
        /// <see cref="FreeDriveMap.Closest"/> lookup. <paramref name="nearest"/> must come from
        /// Closest on the same map, because its Gap is the car's distance from the line.
        /// </summary>
        public TurnCue Update(in FreeDriveMap.Place nearest, float yaw)
        {
            if (!float.IsFinite(nearest.Station) || !float.IsFinite(nearest.Gap) ||
                !float.IsFinite(nearest.Yaw) || !float.IsFinite(yaw))
                return Hide();
            onRoute = nearest.Gap <= (onRoute ? LeaveGap : JoinGap);
            // Away from the line nothing is cued and the direction is forgotten:
            // rejoining is a fresh start.
            if (!onRoute)
            {
                established = false;
                return Hide();
            }

            // Compare the car with the line at the nearest point and a few metres either side.
            // Near a corner, and off-centre, the nearest point can jump onto the other leg,
            // so one of these tangents may face the car while another faces away from it.
            float local = Along(yaw, nearest.Yaw);
            float ahead = Along(yaw, map.At(nearest.Station + Reach).Yaw);
            float behind = Along(yaw, map.At(nearest.Station - Reach).Yaw);
            float up = Max(local, Max(ahead, behind));
            float down = -Min(local, Min(ahead, behind));

            if (aligned)
            {
                // An active cue keeps its direction while any nearby tangent is still compatible,
                // and otherwise hides. It never reverses in one step.
                aligned = (reverse ? down : up) >= LeaveCos;
            }
            else if (established)
            {
                // After a cue in one direction, the same direction returns when it is clearly
                // plausible. The other direction needs every nearby tangent to rule out the
                // prior one, as after a real U-turn; ambiguous poses stay hidden.
                float prior = reverse ? down : up, other = reverse ? up : down;
                if (prior >= JoinCos) aligned = true;
                else if (other >= JoinCos && prior < LeaveCos) { aligned = true; reverse = !reverse; }
            }
            else
            {
                // No direction yet: trust the local heading when it is clearly aligned,
                // otherwise the strongest of the three samples.
                bool backward;
                if (Abs(local) >= JoinCos) backward = local < 0;
                else backward = down > up;
                if ((backward ? down : up) >= JoinCos) { aligned = established = true; reverse = backward; }
            }
            return Current = aligned ? Next(nearest.Station, reverse) : default;
        }

        TurnCue Hide()
        {
            aligned = false;
            return Current = default;
        }

        static float Along(float yaw, float line) => Cos((yaw - line) * (PI / 180));

        /// <summary>Forget the hysteresis, for example after a teleport or a new start.</summary>
        public void Reset()
        {
            onRoute = aligned = established = reverse = false;
            Current = default;
        }
    }
}
