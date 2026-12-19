using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
#if !TRAM_CHECK
using UnityEngine;
#endif

namespace PragueDrive
{
    /// <summary>
    /// Rare local cars on the one-way Na Konvářce climb and on Pod Závěrkou.
    /// A second, small StreetTraffic runs the lanes of Traffic/HillClimb.csv with
    /// the same driving, braking and reactions as the main lanes, but each
    /// car is released only after a random quiet spell. The cars give way to
    /// every resident (the crowd's contact boxes stand in for the tram array),
    /// so they stop for people on the road. Boxes holds the main traffic boxes
    /// followed by these cars; register it with the GT and the walker.
    /// </summary>
    internal sealed class HillClimb
    {
        // Seconds of quiet after a car leaves, by lane name: minimum, spread.
        static readonly Dictionary<string, (float Least, float Spread)> Quiet = new Dictionary<string, (float, float)>
        {
            ["@Na Konvářce climb"] = (240, 300),
            ["@Pod Závěrkou in"] = (900, 900),
            ["@Pod Závěrkou out"] = (900, 900),
        };

        readonly StreetTraffic traffic;
        readonly DriveObstacle[] others, people, blockers;
        readonly DriveObstacle[] gates;
        readonly float[] rest;
        readonly bool[] seen;
        readonly int[] group;
        readonly System.Random dice;
        readonly string[] names;
        readonly int lanes;

        /// <summary>The main traffic and tram boxes followed by the hill cars.</summary>
        internal DriveObstacle[] Boxes { get; }
        internal StreetTraffic Traffic => traffic;

        /// <param name="csv">Traffic/HillClimb lanes.</param>
        /// <param name="others">StreetVehicles.Boxes, copied in front of the hill cars.</param>
        /// <param name="people">Resident contact boxes (StreetCrowd.Boxes) the cars stop for.</param>
        internal HillClimb(string csv, DistrictGround ground, DriveObstacle[] others, DriveObstacle[] people, int seed = 1219)
        {
            this.others = others ?? Array.Empty<DriveObstacle>();
            this.people = people ?? Array.Empty<DriveObstacle>();
            var names = new List<string>();
            var starts = new List<(float X, float Z, float Yaw)>();
            ReadOrigins(csv, names, starts);
            lanes = names.Count;
            this.names = names.ToArray();
            gates = new DriveObstacle[lanes];
            rest = new float[lanes];
            seen = new bool[lanes];
            group = new int[lanes];
            dice = new System.Random(seed);
            blockers = new DriveObstacle[this.people.Length + lanes];
            traffic = new StreetTraffic(csv, ground, blockers);
            traffic.Reactions = true;
            if (traffic.Count != lanes) throw new InvalidDataException("Hill lane count changed.");
            for (int i = 0; i < lanes; i++)
            {
                // A box larger than the car, on the first pose: while it is
                // in place the lane stays at rest off stage.
                var (x, z, yaw) = starts[i];
                gates[i] = new DriveObstacle(x, z, 1.6f, 3f, yaw);
                rest[i] = Rest(this.names[i]);
                // The two Pod Závěrkou cars share a street too narrow to pass on.
                group[i] = this.names[i].StartsWith("@Pod Závěrkou", StringComparison.Ordinal) ? 1 : -i-1;
                // Every lane starts at rest. A pose over the origin parks its car off stage.
                var probe = new DriveModel();
                probe.Reset(x, z, yaw);
                traffic.MakeRoom(probe);
            }
            Boxes = new DriveObstacle[this.others.Length + traffic.Count];
            Refresh();
        }

        internal int Count => lanes;
        internal string Name(int i) => names[i];
        /// <summary>True while the lane has a car on stage.</summary>
        internal bool OnStage(int i) => traffic.Boxes[i].HalfWidth > 0;
        internal float RestLeft(int i) => rest[i];

        float Rest(string name)
        {
            var (least, spread) = Quiet.TryGetValue(name, out var q) ? q : (300f, 300f);
            return least + spread * (float)dice.NextDouble();
        }

        static void ReadOrigins(string csv, List<string> names, List<(float, float, float)> starts)
        {
            using var reader = new StringReader(csv);
            reader.ReadLine();
            string line;
            int row = 0;
            (float X, float Z) first = default;
            while ((line = reader.ReadLine()) != null)
            {
                if (line.Length == 0) continue;
                if (line[0] == '@')
                {
                    names.Add(line.Split(',')[0]);
                    row = 0;
                    continue;
                }
                var f = line.Split(',');
                var p = (float.Parse(f[0], CultureInfo.InvariantCulture), float.Parse(f[1], CultureInfo.InvariantCulture));
                if (row == 0) first = p;
                else if (row == 1)
                {
                    float yaw = MathF.Atan2(p.Item1 - first.X, p.Item2 - first.Z) * (180 / MathF.PI);
                    starts.Add((first.X, first.Z, yaw));
                }
                row++;
            }
        }

        void Refresh()
        {
            others.CopyTo(Boxes, 0);
            traffic.Boxes.CopyTo(Boxes, others.Length);
        }

        // One gate per lane. Closed while the lane rests, open once the quiet
        // spell is over and for as long as the car is on stage.
        void Gate(float dt)
        {
            people.CopyTo(blockers, 0);
            for (int i = 0; i < lanes; i++)
            {
                bool on = OnStage(i);
                if (on)
                {
                    seen[i] = true;
                }
                else
                {
                    if (seen[i])
                    {
                        seen[i] = false;
                        rest[i] = Rest(Name(i));
                    }
                    rest[i] -= dt;
                }
                bool open = on || rest[i] <= 0;
                if (open && !on)
                    for (int j = 0; j < lanes; j++)
                        if (j != i && group[j] == group[i] && OnStage(j)) open = false;
                blockers[people.Length + i] = open ? default : gates[i];
            }
        }

        internal void MakeRoom(DriveModel car)
        {
            Gate(0);
            traffic.MakeRoom(car);
            Refresh();
        }

        internal void Step(DriveModel car, float dt, DriveObstacle walker = default)
        {
            if (!(dt > 0)) return;
            Gate(Math.Min(dt, .25f));
            traffic.Step(car, dt, walker);
            Refresh();
        }

#if !TRAM_CHECK
        TrafficView view;

        internal void Show(MeshLibrary art, Transform parent, DistrictGround ground) =>
            view = new TrafficView(art, parent, ground, traffic);

        internal void Sync(float clockSeconds) => view?.Sync(clockSeconds);
        internal void SetReplayHidden(bool hidden) => view?.SetReplayHidden(hidden);
        internal void Dispose() => view?.Dispose();
#endif
    }
}
