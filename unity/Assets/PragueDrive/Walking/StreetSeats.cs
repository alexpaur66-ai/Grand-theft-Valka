using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Numerics;

namespace PragueDrive
{
    public sealed partial class WalkModel
    {
        // Keep the walker's physical footprint in the leg space in front of
        // the bench. Cars and pedestrians see it even while the eye is seated.
        internal bool CanApproach(Vector2 feet, float reference)
        {
            return Active && Passage(point, feet, GroundY, true, out var support)
                && Math.Abs(support.Height - reference) < .05f;
        }

        // A transfer from a seat or vehicle must leave the parked GT intact.
        // Check the final square against the *current* actor positions as well
        // as static boxes and terrain. A failed transfer changes nothing.
        internal bool TryLanding(Vector2 feet, float height, float facing, bool keepPitch = false)
        {
            if (!Active || !(Math.Abs(feet.X) < 500 && Math.Abs(feet.Y) < 2200)
                || !(Math.Abs(facing) <= 360) || !Footing(feet, height, out var support)
                || !(Math.Abs(support.Height - height) < .05f)
                || Trace(feet, default, true).Fraction < 1) return false;
            float pitch = Pitch;
            point = feet;
            GroundY = support.Height;
            Surface = support.Kind;
            StopAndFace(facing);
            if (keepPitch) Pitch = pitch;
            return true;
        }

        internal bool ExitPath(Vector2 feet, Vector2 path, float height) =>
            Active && Passage(feet, feet + path, height, true, out _);
    }

    internal sealed class StreetSeats
    {
        internal readonly struct Spot
        {
            public readonly string Id;
            public readonly Vector2 Feet, Seat;
            public readonly float Ground, Slat, Facing;

            public Spot(string line)
            {
                var fields = line.Split(',');
                if (fields.Length != 8 || fields[0].Length != 4) throw new InvalidDataException("Bench fields");
                float Value(int index)
                {
                    if (float.TryParse(fields[index], NumberStyles.Float, CultureInfo.InvariantCulture,
                        out float v) && Math.Abs(v) < 2200) return v;
                    throw new InvalidDataException("Invalid bench coordinate");
                }
                Id = fields[0];
                Seat = new Vector2(Value(1), Value(3));
                Slat = Value(2);
                Facing = Value(4);
                Feet = new Vector2(Value(5), Value(7));
                Ground = Value(6);
                if (Math.Abs(Facing) > 360 || Slat - Ground < .25f || Slat - Ground > .75f ||
                    Vector2.DistanceSquared(Feet, Seat) > 1.5f)
                    throw new InvalidDataException("Invalid bench dimensions");
            }
        }

        readonly Spot[] choices;
        internal readonly (string name, string id, Vector2 feet)[] Featured;
        Spot current;
        Vector3 start, end;
        float turn;
        float elapsed;
        const float Duration = .46f;
        bool rising;
        public bool Active => current.Id != null;
        public bool Resting => Active && !rising;
        public Vector3 Eye { get; private set; }
        public string Id => current.Id;
        internal ReadOnlySpan<Spot> All => choices;

        public StreetSeats(string data)
        {
            var spots = new List<Spot>();
            var ids = new HashSet<string>();
            using var file = new StringReader(data);
            if (file.ReadLine() != "id,x,y,z,yaw,stand_x,stand_y,stand_z")
                throw new InvalidDataException("Bench header");
            string row;
            while ((row = file.ReadLine()) != null)
            {
                if (row.Length == 0) continue;
                var spot = new Spot(row);
                if (!ids.Add(spot.Id)) throw new InvalidDataException("Duplicate bench");
                spots.Add(spot);
            }
            choices = spots.ToArray();
            // Anchor the three photographed viewpoints to their world positions.
            // Survey row numbers can change when other benches are added.
            var list = new List<(string, string, Vector2)>();
            void Feature(string area, float x, float z)
            {
                foreach (var spot in choices)
                    if (Vector2.DistanceSquared(new Vector2(x, z), spot.Seat) < .05f * .05f)
                    {
                        list.Add((area + " bench", spot.Id, spot.Feet));
                        return;
                    }
            }
            Feature("Anděl", -83.976f, -44.998f);
            Feature("Ženské domovy", -107.369f, -427.94f);
            Feature("Na Knížecí", 67.4f, -406.863f);
            Featured = list.ToArray();
        }

        public bool? Reached(string name, WalkModel person)
        {
            foreach (var stop in Featured)
                if (stop.name == name) return (Active ? Id : Near(person).Id) == stop.id;
            return null;
        }

        public Spot Near(WalkModel person)
        {
            Spot found = default;
            if (Active || !person.Active) return found;
            var at = new Vector2(person.X, person.Z);
            float best = .83f * .83f;
            foreach (var candidate in choices)
            {
                float distance = Vector2.DistanceSquared(at, candidate.Feet);
                if (distance < best && person.CanApproach(candidate.Feet, candidate.Ground))
                {
                    best = distance;
                    found = candidate;
                }
            }
            return found;
        }

        public bool Sit(WalkModel person)
        {
            var place = Near(person);
            if (place.Id == null) return false;
            var from = Standing(person);
            if (!person.TryLanding(place.Feet, place.Ground, person.Yaw)) return false;
            current = place;
            rising = false;
            elapsed = 0;
            Eye = start = from;
            end = new Vector3(place.Seat.X, place.Slat + .81f, place.Seat.Y);
            turn = MathF.IEEERemainder(place.Facing - person.Yaw, 360);
            return true;
        }

        public bool Rise(WalkModel person)
        {
            if (!Resting || !person.TryLanding(current.Feet, current.Ground, person.Yaw, keepPitch: true)) return false;
            rising = true;
            elapsed = turn = 0;
            start = Eye;
            end = Standing(person);
            return true;
        }

        public void Reset() => current = default;

        static Vector3 Standing(WalkModel person) => new Vector3(person.X, person.EyeY, person.Z);
        static float Ease(float t) => t * t * (3 - 2 * t);

        public void Step(WalkModel person, float seconds, float yaw, float pitch)
        {
            if (!(seconds > 0) || !Active) return;
            float prior = Ease(elapsed / Duration);
            elapsed = Math.Min(Duration, elapsed + seconds);
            float u = Ease(elapsed / Duration);
            Eye = Vector3.Lerp(start, end, u);
            person.Step(seconds, 0, 0, false, yaw + turn * (u - prior), pitch);
            if (elapsed >= Duration && rising) Reset();
        }
    }
}
