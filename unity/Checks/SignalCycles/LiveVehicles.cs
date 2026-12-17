using System;
using System.IO;
using System.Linq;
using PragueDrive;
using PragueDrive.Signals;

// Exercise the production service and the entire lane fleet. The signal
// controller ticks first, just as in PragueGame. No synthetic kinematics.
static partial class SignalCycles
{
    sealed class Street
    {
        static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
        static readonly string Lanes = File.ReadAllText(Data("Lanes.csv"));
        public readonly int LaneIndex = Array.FindIndex(Lanes.Split('\n').Where(row => row.StartsWith("@")).ToArray(),
            row => row.StartsWith("@Radlická north junction,"));
        public readonly SignalPlan Plan = AndelJunction.Plan();
        public readonly DriveModel Car = new DriveModel();
        public readonly SignalController C;
        public readonly JunctionOccupancy Box;
        public readonly StreetVehicles Vehicles;
        public readonly int North, South;
        public readonly float LaneLine, TramLine, LaneExit, TramExit;
        public int Violations;
        public StreetTram Tram => Vehicles.Tram;
        public StreetTraffic Traffic => Vehicles.Traffic;
        public float LaneFront => Traffic.Station(LaneIndex) + 2.30f;
        public float TramFront => Tram.Station + 7.23f;
        public bool Onstage => Traffic.Boxes[LaneIndex].HalfWidth > 0;

        public Street(int stage = 0, bool earlyStop = false)
        {
            var rows = File.ReadAllLines(Data("Track.csv"));
            if (earlyStop)
            {
                // The game's boarding stop comes *after* the signal. Move
                // only its marker in memory to exercise an occupied coach.
                for (int i = 1; i < rows.Length; ++i) rows[i] = rows[i][..^1] + (i == 796 ? "1" : "0");
            }
            Vehicles = new StreetVehicles(new StreetTram(string.Join("\n", rows)), Ground, Lanes);
            Box = new JunctionOccupancy(Plan, 4);
            C = new SignalController(Plan) { Clearance = Box };
            C.Start(stage);
            Vehicles.Signals(C, Box);
            Car.SetMovingObstacles(Vehicles.Boxes);
            Away();
            North = Plan.Index("RadlickaNorthbound");
            South = Plan.Index("RadlickaSouthbound");
            (float, float) Lines(int g, float[] path)
            {
                var h = AndelJunction.Heads.Single(x => x.Id == Plan.Groups[g]);
                return (SignalPath.Station(path, h.X, h.Z, out _) - 1,
                    SignalPath.LastConflict(path, 1.5f, ConflictPaths(Plan, g)) + 1);
            }
            (LaneLine, LaneExit) = Lines(South, Polyline(Lane("Radlická north junction").Select(r => (r.x, r.z))));
            (TramLine, TramExit) = Lines(North, Polyline(TrackRows().Select(r => (r.x, r.z))));
        }

        public void Away() => Car.Reset(-325, -2030);

        public void Tick(float dt, DriveObstacle walker = default)
        {
            C.Step(dt);
            Vehicles.Step(Car, dt, walker);
            if (Onstage && LaneFront > LaneLine + .001f && LaneFront < LaneExit + 4.599f && Box.GroupIn(1) != South)
                ++Violations;
            if (TramFront > TramLine + .001f && TramFront < TramExit + 14.459f && Box.GroupIn(0) != North)
                ++Violations;
            for (int i = 0; i < 2; ++i)
            {
                int g = Box.GroupIn(i);
                if (g < 0) continue;
                for (int j = 0; j < Plan.Groups.Length; ++j)
                    if (Plan.Conflict[g, j] && C.Live(j)) ++Violations;
            }
        }

        public void Run(float seconds, DriveObstacle walker = default)
        {
            for (int i = 0; i < seconds * 30; ++i) Tick(1f/30, walker);
        }
    }

    static void LiveVehicles()
    {
        foreach (int rate in new[] { 10, 60, 144 })
        {
            var s = new Street();
            float dt = 1f/rate, laneWait = 0, tramWait = 0, longest = 0;
            int laneRuns = 0, tramRuns = 0, wrongEntry = 0;
            for (int frame = 0; frame < 600 * rate; ++frame)
            {
                if (frame % (77 * rate) == 0) s.C.Request(s.Plan.Index("WalkSouth"));
                float front = s.LaneFront, head = s.TramFront;
                bool laneCommitted = s.Box.GroupIn(1) >= 0, tramCommitted = s.Box.GroupIn(0) >= 0;
                s.Tick(dt);
                if (s.Onstage && front <= s.LaneLine && s.LaneFront > s.LaneLine)
                {
                    ++laneRuns;
                    if (!laneCommitted && s.C.Vehicle(s.South) != Aspect.Green) ++wrongEntry;
                }
                if (head <= s.TramLine && s.TramFront > s.TramLine)
                {
                    ++tramRuns;
                    if (!tramCommitted && s.C.Vehicle(s.North) != Aspect.Green) ++wrongEntry;
                }
                laneWait = s.Onstage && s.Traffic.Speed(s.LaneIndex) == 0 && s.LaneFront <= s.LaneLine ? laneWait + dt : 0;
                tramWait = s.Tram.Speed == 0 && s.TramFront <= s.TramLine ? tramWait + dt : 0;
                longest = Math.Max(longest, Math.Max(laneWait, tramWait));
            }
            Check(s.Violations == 0 && wrongEntry == 0 && laneRuns >= 5 && tramRuns >= 2 && longest > 1 && longest < 120,
                $"live StreetVehicles, ten minutes at {rate} Hz, all occupied and committed approaches protected",
                $"{laneRuns} car and {tramRuns} tram entries, longest wait {longest:F1} s, {s.Violations} conflicts, {wrongEntry} bad entries");
        }
        LaneStops();
        LateCutIn();
        TramStops();
        TramBlockage();
        LiveDetectors();
    }

    static void LaneStops()
    {
        var lane = Lane("Radlická north junction");
        foreach (bool walker in new[] { false, true })
        {
            var s = new Street();
            var foot = default(DriveObstacle);
            if (walker) foot = new DriveObstacle(lane[108].x, lane[108].z, .3f, .3f, 0);
            else
            {
                s.Car.Reset(lane[136].x, lane[136].z, -90);
                s.Car.TrySwitchVehicle();
            }
            float worst = 0;
            for (int i = 0; i < 120 * 22; ++i)
            {
                float before = s.Traffic.Speed(s.LaneIndex);
                s.Tick(1f/120, foot);
                worst = Math.Max(worst, 120 * (before - s.Traffic.Speed(s.LaneIndex)));
            }
            Check(s.Violations == 0 && Math.Abs(s.LaneFront - s.LaneLine) < .001f &&
                s.Box.Count == 0 && s.Traffic.Speed(s.LaneIndex) == 0 && s.Traffic.Braking(s.LaneIndex)
                && worst <= 3.101f && (walker || s.Car.IsCrossover),
                walker ? "a walker on the north zebra holds the car through green and amber" :
                "a crossover beyond the exit keeps the lane car outside even on green",
                $"front {s.LaneFront:F4} / {s.LaneLine:F4}, worst braking {worst:F3} m/s²");
            s.Away();
            s.Run(60);
            Check(s.Traffic.Travel(s.LaneIndex) > s.LaneExit && s.Violations == 0,
                "the lane leaves on a later green once the blockage clears");
        }

        var queue = new Street(stage: 1);
        queue.Run(15);
        var lead = queue.Traffic.Boxes[queue.LaneIndex];
        queue.Car.Reset(lead.X - 4.4f*lead.S, lead.Z - 4.4f*lead.C, queue.Traffic.Yaw(queue.LaneIndex));
        queue.Run(35);
        Check(queue.Violations == 0 && queue.LaneFront > queue.LaneExit + 5,
            "the lane car pulls away from a closely following GT at the next green");

        foreach (bool late in new[] { true, false })
        {
            var s = new Street();
            s.C.Step(late ? 12.5f : 14.5f);
            bool amberEntry = false;
            for (int i = 0; i < 120 * 12; ++i)
            {
                float before = s.LaneFront;
                bool committed = s.Box.GroupIn(1) == s.South;
                s.Tick(1f/120);
                if (before <= s.LaneLine && s.LaneFront > s.LaneLine)
                    amberEntry = committed && s.C.Vehicle(s.South) == Aspect.Amber;
            }
            Check(s.Violations == 0 && (late ? amberEntry : Math.Abs(s.LaneLine - s.LaneFront) < .001f),
                late ? "late amber lets an already committed car clear" : "early amber gives a controlled stop",
                $"front {s.LaneFront:F3}, {s.Violations} conflicts");
        }
    }

    static void LateCutIn()
    {
        var s = new Street();
        var lane = Lane("Radlická north junction");
        s.Run(8);
        s.Car.Reset(lane[119].x, lane[119].z, -90);
        s.Run(40);
        Check(s.Violations == 0 && s.Box.GroupIn(1) == s.South && s.C.ClearanceWaits > 0
            && s.Traffic.Speed(s.LaneIndex) == 0,
            "a late GT cut-in holds conflicting heads while a lane car is stranded inside",
            $"front {s.LaneFront:F3}, {s.C.ClearanceWaits} retries");
        s.C.Reset();
        s.Box.Clear();
        s.C.Start(1);
        s.Vehicles.MakeRoom(s.Car);
        s.Run(6);
        Check(s.C.ClearanceWaits > 0 && s.Violations == 0 && s.Box.GroupIn(1) == s.South,
            "recovering elsewhere restores the stalled car's slot before startup can release a conflict");
        var b = s.Traffic.Boxes[s.LaneIndex];
        s.Car.Reset(b.X, b.Z);
        s.Vehicles.MakeRoom(s.Car);
        Check(!s.Onstage && s.Box.Count == 0, "a recovery that removes the car also releases its slot");
        s.Away();
        s.Run(15);
        Check(s.Onstage && s.Violations == 0 && s.C.Stage == 1, "offstage car returns and respects the next stage");
    }

    static void TramBlockage()
    {
        var track = TrackRows();
        var s = new Street();
        s.Car.Reset(track[875].x, track[875].z, -10);
        s.Run(155);
        Check(s.Tram.Speed == 0 && s.TramFront < s.TramLine - 15 && !s.C.Requested(s.North),
            "a coach yielding to an upstream GT stops calling for green");
        s.Car.Reset(track[944].x, track[944].z, 90);
        s.Run(30);
        Check(s.Violations == 0 && s.Tram.Speed == 0 && s.Tram.Braking && s.Tram.Doors == 0 &&
            Math.Abs(s.TramFront - s.TramLine) < .001f && s.Box.GroupIn(0) < 0 && !s.C.Requested(s.North),
            "a parked GT beyond the turn stops the coach at the signal without calling a blocked stage",
            $"front {s.TramFront:F4} / {s.TramLine:F4}");
        s.Away();
        for (int i = 0; i < 120 * 30 && s.TramFront < s.TramLine + 1; ++i) s.Tick(1f/30);
        s.Car.Reset(track[928].x, track[928].z, 65);
        s.Run(30);
        Check(s.Violations == 0 && s.Tram.Speed == 0 && s.Tram.Doors == 0 &&
            s.Box.GroupIn(0) == s.North && s.C.ClearanceWaits > 0,
            "late obstruction strands the real coach inside and holds every conflicting stage",
            $"front {s.TramFront:F3}, {s.C.ClearanceWaits} retries");
        s.C.Reset();
        s.Box.Clear();
        s.C.Start();
        s.Vehicles.MakeRoom(s.Car);
        s.Run(5);
        Check(s.Box.GroupIn(0) == s.North && s.C.ClearanceWaits > 0 && s.Violations == 0,
            "the real coach republishes its slot across an unrelated reset");
        s.Away();
        s.Run(10);
        Check(s.TramFront > s.TramExit + 14.46f && s.Box.GroupIn(0) < 0 && s.Violations == 0 &&
            s.C.Stage == 0, "conflicting stage resumes only once the coach tail clears");
    }

    static void LiveDetectors()
    {
        var s = new Street();
        for (int i = 0; i < 180 * 30 && !s.C.Requested(s.North); ++i) s.Tick(1f/30);
        bool approaching = s.C.Requested(s.North);
        var stop = s.Tram.StopFrame(TramStop.Andel);
        var walker = new DriveObstacle(stop.WorldX(2.4f, 0), stop.WorldZ(2.4f, 0), .3f, .3f, 0);
        var moved = s.Tram.RequestWait(s.Car, walker);
        Check(approaching && moved == TramWait.Moved && !s.C.Requested(s.North) && s.Box.GroupIn(0) < 0,
            "requesting the coach at Anděl cancels its upstream detector");
        var a = new SignalApproach(s.North, 10, 20, 4, 3, .3f, 40);
        var first = new SignalDispatcher(s.C, s.Box, a, 2);
        var second = new SignalDispatcher(s.C, s.Box, a, 3);
        first.Update(9, 0);
        second.Update(9, 0);
        first.Reset();
        bool other = s.C.Requested(s.North);
        s.C.Request(s.North);
        second.Reset();
        Check(other && s.C.Requested(s.North) && !s.Box.Detected(s.North),
            "withdrawing a detector preserves concurrent detector and manual calls");

        s.C.Reset();
        s.C.Start(2);
        s.C.Step(5);
        bool committed = first.Update(9, 5).Committed;
        var halted = first.Update(9.8f, 0, exitClear: false);
        Check(committed && !halted.Proceed && !halted.Committed && s.Box.GroupIn(2) < 0,
            "a late obstacle stopping a driver before the line releases the commitment");
    }

    static void TramStops()
    {
        foreach (bool early in new[] { false, true })
        {
            var s = new Street(earlyStop: early);
            s.Tram.Door(0, out float x, out float z, out _, out _);
            var foot = new DriveObstacle(x, z, .3f, .3f, 0);
            for (int i = 0; i < 600 && !s.Tram.SafeBoarding; ++i) s.Tick(1f/60, foot);
            Check(s.Tram.Board(s.Car, foot), early ? "board at the upstream test marker" : "board at the real Anděl stop");
            float peak = 0, wait = 0;
            int bad = 0;
            for (int i = 0; i < 180 * 120 && !(s.Tram.SafeAlighting && s.Tram.StopType == TramStop.FarEnd); ++i)
            {
                float before = s.Tram.Speed;
                s.Tick(1f/120);
                if (s.TramFront > s.TramLine - 80 && s.TramFront <= s.TramLine + .01f)
                {
                    peak = Math.Max(peak, 120 * (before - s.Tram.Speed));
                    if (s.Tram.Speed == 0) wait += 1f/120;
                    if (!s.Tram.Aboard || s.Tram.Doors > 0 || s.Tram.StopType != TramStop.None ||
                        s.Tram.SafeAlighting || s.Tram.Bell > 0) ++bad;
                }
            }
            Check(s.Tram.StopType == TramStop.FarEnd && s.Tram.Release(s.Car, 0) && bad == 0 && s.Violations == 0 &&
                peak <= 1.501f && (early ? wait > 1 && wait < 120 && peak > 1 : wait == 0) &&
                !s.C.Requested(s.North),
                early ? "passenger service braking at red, closed doors, no false stop or repeat request" :
                "production ride starts downstream and still reaches the terminus",
                $"wait {wait:F2} s, peak {peak:F3} m/s², {bad} door/bell errors");
        }
    }
}
