using System;
using System.Globalization;
using System.IO;
using System.Numerics;

namespace PragueDrive
{
    // The guide suggests a composition from a real walking position. The
    // player keeps the actual eye, the time of day and the last word on framing.
    internal sealed class PhotoWalk
    {
        internal const string Key = "PragueDrive.PhotoWalk.v1";
        // The guide appends new marks after the original eight save bits.
        const int Count = 12, Mask = (1 << Count) - 1;
        internal readonly Stop[] Stops = new Stop[Count];
        public int Saved { get; private set; }
        public int Total { get; private set; }

        internal sealed class Stop
        {
            public readonly int Bit;
            public readonly string Name, Title, Light;
            public readonly Vector3 Eye, Subject;
            public readonly float Radius, Focal, Tolerance;

            internal Stop(int index, string[] row)
            {
                float Read(int n) => float.Parse(row[n], NumberStyles.Float, CultureInfo.InvariantCulture);
                Bit = 1 << index;
                Title = row[1];
                Name = "Photo · " + Title;
                Light = row[2] switch
                {
                    "afternoon" => "Afternoon",
                    "blue_hour" => "Blue hour",
                    "night" => "Moonlight",
                    _ => throw new InvalidDataException("Unknown photo light")
                };
                Eye = new Vector3(Read(3), Read(4), Read(5));
                Subject = new Vector3(Read(6), Read(7), Read(8));
                Radius = Read(9);
                Focal = Read(10);
                Tolerance = Read(11);
                float range = Vector3.Distance(Subject, Eye);
                if (!(Title.Length > 0 && Title.Length <= 24 && FreeDriveMap.EdgeDistance(Eye.X, Eye.Z) >= 2 &&
                    Math.Abs(Eye.Y) < 200 && range > 1 && range < 5000 && Radius >= .5f && Radius <= 3 &&
                    Focal >= PhotoCamera.MinFocal && Focal <= PhotoCamera.MaxFocal && Tolerance > 0 && Tolerance < 30))
                    throw new InvalidDataException("Invalid camera mark at " + Title);
            }

            public bool Contains(Vector3 eye)
            {
                Vector3 d = eye - Eye;
                return Math.Abs(d.Y) <= .45f && d.X * d.X + d.Z * d.Z <= Radius * Radius;
            }

            // Aim at the world-space subject from the actual eye rather than
            // forcing a surveyed pose. Widen for narrower windows where possible.
            public (float yaw, float pitch, float focal) Compose(Vector3 eye, float aspect)
            {
                Vector3 d = Subject - eye;
                float bearing = MathF.Atan2(d.X, d.Z) * (180 / MathF.PI);
                float climb = MathF.Atan2(d.Y, MathF.Sqrt(d.X * d.X + d.Z * d.Z)) * (180 / MathF.PI);
                float focal = Focal * Math.Clamp(aspect * (9f / 16), 0, 1);
                return (bearing, Math.Clamp(-climb, -85, 85), Math.Max(PhotoCamera.MinFocal, focal));
            }

            // Credit a well-aimed hand-composed shot too. No image analysis,
            // location sharing, upload, or restrictions on ordinary snapshots.
            public bool Framed(Vector3 eye, float yaw, float pitch, float focal, float aspect)
            {
                if (!Contains(eye) || !(aspect > 0)) return false;
                var match = Compose(eye, aspect);
                float dy = MathF.IEEERemainder(yaw - match.yaw, 360);
                float dp = pitch - match.pitch;
                return dy * dy + dp * dp <= Tolerance * Tolerance &&
                    focal >= match.focal * .8f && focal <= match.focal * 1.15f;
            }
        }

        public PhotoWalk(string csv)
        {
            using var reader = new StringReader(csv);
            if (reader.ReadLine()?.TrimStart('\ufeff') != "index,title,light,x,y,z,tx,ty,tz,radius,focal,tolerance")
                throw new InvalidDataException("Expected the walking photo guide.");
            for (string line; (line = reader.ReadLine()) != null;)
            {
                var row = line.Split(',');
                if (row.Length != 12 || !int.TryParse(row[0], NumberStyles.None, CultureInfo.InvariantCulture,
                    out int index) || index < 0 || index >= Count || Stops[index] != null)
                    throw new InvalidDataException("Invalid or repeated photo stop");
                var mark = new Stop(index, row);
                if (Find(mark.Name) != null) throw new InvalidDataException("Repeated photo title");
                Stops[index] = mark;
            }
            if (Array.IndexOf(Stops, null) >= 0) throw new InvalidDataException("Missing photo stop");
        }

        public Stop Find(string name)
        {
            foreach (var mark in Stops)
                if (mark != null && mark.Name == name) return mark;
            return null;
        }

        public Stop At(Vector3 eye, string selected)
        {
            var chosen = Find(selected);
            if (chosen != null && chosen.Contains(eye)) return chosen;
            Stop nearest = null;
            float best = float.PositiveInfinity;
            foreach (var mark in Stops)
            {
                if (!mark.Contains(eye)) continue;
                float gap = Vector3.DistanceSquared(eye, mark.Eye);
                if (gap < best) { best = gap; nearest = mark; }
            }
            return nearest;
        }

        public bool Collected(Stop mark) => (Saved & mark.Bit) != 0;

        public void Restore(int value)
        {
            Saved = (value & ~Mask) == 0 ? value : 0;
            Total = 0;
            foreach (var mark in Stops)
                if (Collected(mark)) ++Total;
        }

        public bool Add(Stop mark)
        {
            if (mark == null || Collected(mark)) return false;
            Saved |= mark.Bit;
            ++Total;
            return true;
        }
    }
}
