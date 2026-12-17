using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>One ordered split line across the route, in game metres (+X east, +Z north).</summary>
    public readonly struct HillRunGate
    {
        public readonly string Name;
        public readonly float Station;      // Distance along Route.csv, metres.
        public readonly float X, Z;         // Centre of the line on the route.
        public readonly float DirX, DirZ;   // Unit direction of travel through the line.
        public readonly float HalfWidth;    // Half length of the line, metres.

        public HillRunGate(string name, float station, float x, float z, float dirX, float dirZ, float halfWidth)
        {
            Name = name;
            Station = station;
            X = x;
            Z = z;
            DirX = dirX;
            DirZ = dirZ;
            HalfWidth = halfWidth;
        }
    }

    /// <summary>
    /// A fixed point-to-point course on the existing free-drive route. Gate 0 is
    /// the start line, the last gate is the finish. Stations come from the public
    /// stop and junction records in Tools/RouteLandmarks/index.csv.
    /// </summary>
    public sealed class HillRunCourse
    {
        // Junction lines sit 12 m past the OSM junction node so that the line is
        // square to a straight piece of street rather than to the corner.
        public static readonly (string name, float station)[] AndelToKesnerka =
        {
            ("Anděl", 90f),                                    // GTFS U1040Z2 nearest route s 83.6 m
            ("Radlická (from Plzeňská)", 227.3f),              // OSM node 1249876215, s 215.3 m
            ("Křížová (from Radlická)", 1283.3f),              // OSM node 21600009, s 1271.3 m
            ("Správa sociálního zabezpečení", 1625.0f),        // GTFS U817Z2, s 1625.0 m
            ("Na Konvářce (from Křížová)", 2080.2f),           // OSM node 31794899, s 2068.2 m
            ("Pod Konvářkou", 2129.1f),                        // GTFS U562Z1, s 2129.1 m
            ("Pod Děvínem (from Na Konvářce)", 2439.2f),       // OSM node 26730724, s 2427.2 m
            ("Konvářka", 2543.1f),                             // GTFS U282Z1, s 2543.1 m
            ("Kesnerka", 3159.9f),                             // GTFS U252Z1, s 3159.9 m
        };

        public const float GateHalfWidth = 12f;
        public const float CorridorHalfWidth = 14f;

        readonly float[] s, x, z;
        public readonly HillRunGate[] Gates;
        public float Length => s[s.Length - 1];
        public float Start => Gates[0].Station;
        public float Finish => Gates[Gates.Length - 1].Station;

        /// <summary>Build from the text of Resources/Smichov/Route.csv (header s,x,y,z,street).</summary>
        public HillRunCourse(string routeCsv) : this(routeCsv, AndelToKesnerka) { }

        public HillRunCourse(string routeCsv, (string name, float station)[] gates)
        {
            var lines = routeCsv.Replace("\r", "").Split('\n', StringSplitOptions.RemoveEmptyEntries);
            if (lines.Length < 3 || lines[0] != "s,x,y,z,street") throw new FormatException("Unexpected route header");
            s = new float[lines.Length - 1];
            x = new float[s.Length];
            z = new float[s.Length];
            for (int i = 1; i < lines.Length; ++i)
            {
                var v = lines[i].Split(',');
                s[i - 1] = float.Parse(v[0], CultureInfo.InvariantCulture);
                x[i - 1] = float.Parse(v[1], CultureInfo.InvariantCulture);
                z[i - 1] = float.Parse(v[3], CultureInfo.InvariantCulture);
                if (i > 1 && s[i - 1] <= s[i - 2]) throw new FormatException($"Route stations not increasing at line {i + 1}");
            }
            if (gates.Length < 2) throw new ArgumentException("A course needs a start and a finish");
            Gates = new HillRunGate[gates.Length];
            for (int g = 0; g < gates.Length; ++g)
            {
                float station = gates[g].station;
                if (station <= 0 || station >= Length || (g > 0 && station <= gates[g - 1].station))
                    throw new ArgumentException($"Gate {gates[g].name} is outside or out of order");
                var (px, pz) = At(station);
                var (ax, az) = At(station - 3f);
                var (bx, bz) = At(station + 3f);
                float dx = bx - ax, dz = bz - az, len = Sqrt(dx * dx + dz * dz);
                Gates[g] = new HillRunGate(gates[g].name, station, px, pz, dx / len, dz / len, GateHalfWidth);
            }
        }

        public (float x, float z) At(float station)
        {
            station = Math.Clamp(station, 0, Length);
            int i = Array.BinarySearch(s, station);
            if (i >= 0) return (x[i], z[i]);
            i = Math.Clamp(~i, 1, s.Length - 1);
            float t = (station - s[i - 1]) / (s[i] - s[i - 1]);
            return (x[i - 1] + t * (x[i] - x[i - 1]), z[i - 1] + t * (z[i] - z[i - 1]));
        }

        /// <summary>Nearest point on the route line: station and lateral distance.</summary>
        public (float station, float offset) Locate(float px, float pz)
        {
            float best = float.MaxValue, station = 0;
            for (int i = 1; i < s.Length; ++i)
            {
                float lx = x[i] - x[i - 1], lz = z[i] - z[i - 1];
                float t = Math.Clamp(((px - x[i - 1]) * lx + (pz - z[i - 1]) * lz) / (lx * lx + lz * lz), 0, 1);
                float ex = px - x[i - 1] - t * lx, ez = pz - z[i - 1] - t * lz;
                float d = ex * ex + ez * ez;
                if (d >= best) continue;
                best = d;
                station = s[i - 1] + t * (s[i] - s[i - 1]);
            }
            return (station, Sqrt(best));
        }
    }

    /// <summary>What the game knows about the player each rendered frame.</summary>
    public struct HillRunSample
    {
        public float Seconds;        // Real frame delta (scaled game time). Zero or less is ignored.
        public bool Paused;          // Menu, map or photo pause: nothing is scored or timed.
        public bool InCar;           // The player is in the driver's seat.
        public float X, Z;           // GT centre, game metres.
        public float Speed;          // DriveModel.Speed, signed m/s.
        public float Yaw;            // DriveModel.Yaw, degrees.
        public float Impact;         // DriveModel.Impact.
        public float Pavement;       // DriveModel.SurfaceWeight(Sidewalk), 0..1.
        public bool Airborne;        // Reserved: the GT model has no airborne state today.
        public bool Teleported;      // Set by the caller after Reset, rollback, recovery or respawn.

        public static HillRunSample Of(DriveModel car, float seconds, bool inCar = true, bool paused = false) => new HillRunSample
        {
            Seconds = seconds, Paused = paused, InCar = inCar,
            X = car.X, Z = car.Z, Speed = car.Speed, Yaw = car.Yaw, Impact = car.Impact,
            Pavement = car.SurfaceWeight(DriveSurfaceKind.Sidewalk),
        };
    }

    public enum HillRunState { Idle, Armed, Running, Finished, Void }

    public enum HillRunVoid { None, Cancelled, LeftCar, WrongWay, SkippedGate, LeftCourse, Discontinuity, Jump, ChangedCar }

    public enum HillRunRefusal { None, NotInCar, Moving, NotAtStart, AlreadyRunning }

    public struct HillRunSplit
    {
        public string Gate;
        public float Time;        // Seconds since the start line.
        public float Score;       // Score when crossing.
        public float DeltaTime;   // Against the local best run at the same gate; NaN when there is none.
        public float DeltaScore;
    }

    /// <summary>
    /// Optional, opt-in point-to-point drive. Pure C#: the game feeds it one
    /// sample per frame and reads state for the HUD. Time is reported, but the
    /// score rewards smooth, clean, legal-speed driving and never rewards pace.
    /// </summary>
    public sealed class HillRun
    {
        // Scoring. Thresholds are design assumptions, not measured comfort limits.
        public const float FullScore = 1000f;
        public const float ContactPenalty = 100f;       // Per contact onset (Impact rising above 0.02).
        public const float SpeedLimitKph = 50f;         // General urban limit in Czech built-up areas.
        public const float SpeedingPerSecond = 15f;     // Plus 1 point per km/h over, per second.
        public const float LateralLimit = 4f;           // m/s², smoothed.
        public const float BrakeLimit = 4.5f;           // m/s², smoothed deceleration.
        public const float AccelLimit = 3.5f;           // m/s², smoothed acceleration.
        public const float HarshPerSecond = 40f;        // Per second above a limit, scaled by the overshoot.
        public const float PavementPerSecond = 30f;
        public const float SmoothingSeconds = .25f;

        // Arming and void rules.
        public const float ArmBehindStart = 60f;        // Arm from up to 60 m before the start line.
        public const float ArmMaxSpeed = .3f;           // m/s: the GT must be stopped.
        public const float DisarmDistance = 120f;       // Wander this far from the start and the arm lapses.
        public const float MaxBacktrack = 30f;          // Reverse along the route at most this far.
        public const float JumpSlack = 2.5f;            // Metres of unexplained movement per frame.

        public readonly HillRunCourse Course;
        public HillRunState State { get; private set; }
        public HillRunVoid VoidReason { get; private set; }
        public int NextGate { get; private set; }           // Index into Course.Gates.
        // Double accumulation keeps 144 Hz frames exact over a five-minute run.
        double elapsed;
        public float Elapsed => (float)elapsed;
        public float Score { get; private set; }
        public int Contacts { get; private set; }
        public float SpeedingSeconds { get; private set; }
        public float HarshSeconds { get; private set; }     // Any of the three below.
        public float HarshLateralSeconds { get; private set; }
        public float HarshBrakingSeconds { get; private set; }
        public float HarshAccelSeconds { get; private set; }
        public float PavementSeconds { get; private set; }
        public float PeakKph { get; private set; }
        public readonly List<HillRunSplit> Splits = new List<HillRunSplit>();
        public float[] BestTimes { get; private set; }      // Per gate after the start, from the best-scoring run.
        public float[] BestScores { get; private set; }
        public float BestScore { get; private set; } = float.NaN;
        public float BestTime { get; private set; } = float.NaN;
        public bool NewBest { get; private set; }

        bool havePrevious, wasInContact;
        float prevX, prevZ, prevSpeed, prevYaw, prevPavement, prevImpact, prevStation, maxStation;
        float longAccel, latAccel;

        public HillRun(HillRunCourse course) { Course = course; }

        public string NextGateName => NextGate < Course.Gates.Length ? Course.Gates[NextGate].Name : null;
        /// <summary>Route distance to the next line, or NaN when not running.</summary>
        public float NextGateDistance => State == HillRunState.Running || State == HillRunState.Armed
            ? Course.Gates[NextGate].Station - prevStation : float.NaN;
        public float LongitudinalAccel => longAccel;
        public float LateralAccel => latAccel;

        /// <summary>Player asks to arm. Needs a stopped GT, driver aboard, on the route just before the start.</summary>
        public HillRunRefusal Arm(in HillRunSample now)
        {
            var refusal = CanArm(now, out float station);
            if (refusal != HillRunRefusal.None) return refusal;
            ResetRun();
            State = HillRunState.Armed;
            Remember(now, station);
            return HillRunRefusal.None;
        }

        internal HillRunRefusal CanArm(in HillRunSample now) => CanArm(now, out _);

        HillRunRefusal CanArm(in HillRunSample now, out float station)
        {
            station = 0;
            if (State == HillRunState.Running) return HillRunRefusal.AlreadyRunning;
            if (!now.InCar) return HillRunRefusal.NotInCar;
            if (Abs(now.Speed) > ArmMaxSpeed) return HillRunRefusal.Moving;
            var location = Course.Locate(now.X, now.Z);
            station = location.station;
            if (location.offset > HillRunCourse.CorridorHalfWidth || station > Course.Start - 1f || station < Course.Start - ArmBehindStart)
                return HillRunRefusal.NotAtStart;
            return HillRunRefusal.None;
        }

        /// <summary>Player gives up, or the game ends the session. Keeps the local best.</summary>
        public void Cancel(bool changedCar = false)
        {
            if (State == HillRunState.Running) Void(changedCar ? HillRunVoid.ChangedCar : HillRunVoid.Cancelled);
            else { State = HillRunState.Idle; havePrevious = false; }
        }

        /// <summary>Clear the finished or void result and go back to idle.</summary>
        public void Dismiss()
        {
            if (State == HillRunState.Running) return;
            State = HillRunState.Idle;
            VoidReason = HillRunVoid.None;
            havePrevious = false;
        }

        public void Update(in HillRunSample now)
        {
            if (State == HillRunState.Idle || State == HillRunState.Finished || State == HillRunState.Void) return;
            // An explicit change of player or pose is an event, even when the clock is frozen.
            if (!now.InCar || now.Teleported)
            {
                if (State == HillRunState.Armed) Dismiss();
                else Void(now.Teleported ? HillRunVoid.Discontinuity : HillRunVoid.LeftCar);
                return;
            }
            if (now.Paused || !(now.Seconds > 0) || float.IsInfinity(now.Seconds)) return;
            float dt = Min(now.Seconds, .25f);
            curX = now.X;
            curZ = now.Z;
            if (State == HillRunState.Armed)
            {
                UpdateArmed(now, dt);
                return;
            }
            if (now.Airborne) { Void(HillRunVoid.Jump); return; }
            if (Moved(now, dt)) { Void(HillRunVoid.Discontinuity); return; }
            var (station, offset) = Course.Locate(now.X, now.Z);
            if (offset > HillRunCourse.CorridorHalfWidth) { Void(HillRunVoid.LeftCourse); return; }
            if (station < maxStation - MaxBacktrack) { Void(HillRunVoid.WrongWay); return; }

            // Gate crossings: first, a backwards crossing of the last line passed.
            var last = Course.Gates[NextGate - 1];
            if (Cross(last, out _, out bool forwardLast) && !forwardLast) { Void(HillRunVoid.WrongWay); return; }
            for (int g = NextGate + 1; g < Course.Gates.Length; ++g)
                if (Cross(Course.Gates[g], out _, out _)) { Void(HillRunVoid.SkippedGate); return; }

            bool crossed = Cross(Course.Gates[NextGate], out float t, out bool forward);
            if (crossed && !forward) { Void(HillRunVoid.WrongWay); return; }
            if (crossed)
            {
                Accumulate(now, dt, 0, t);
                RecordSplit(Elapsed);
                if (NextGate == Course.Gates.Length) Finish(Elapsed);
                else Accumulate(now, dt, t, 1);
            }
            else Accumulate(now, dt, 0, 1);
            Remember(now, station);
        }

        void UpdateArmed(in HillRunSample now, float dt)
        {
            var (station, offset) = Course.Locate(now.X, now.Z);
            float dx = now.X - Course.Gates[0].X, dz = now.Z - Course.Gates[0].Z;
            if (dx * dx + dz * dz > DisarmDistance * DisarmDistance) { State = HillRunState.Idle; havePrevious = false; return; }
            // Backing over the line, rolling forward and back, or a wide approach is fine.
            if (!Moved(now, dt) && Cross(Course.Gates[0], out float t, out bool forward) && forward && offset <= HillRunCourse.CorridorHalfWidth)
            {
                State = HillRunState.Running;
                NextGate = 1;
                elapsed = 0;
                maxStation = station;
                // Score and clock only the part of the frame after the line.
                wasInContact = prevImpact > .02f;
                Accumulate(now, dt, t, 1);
                Remember(now, station);
                return;
            }
            Remember(now, station);
        }

        bool Moved(in HillRunSample now, float dt)
        {
            if (!havePrevious) return false;
            float dx = now.X - prevX, dz = now.Z - prevZ;
            float allowed = (Max(Abs(now.Speed), Abs(prevSpeed)) + 1f) * dt + JumpSlack;
            return dx * dx + dz * dz > allowed * allowed;
        }

        // Segment from the previous pose to this one against the gate line.
        bool Cross(in HillRunGate gate, out float t, out bool forward)
        {
            t = 0;
            forward = false;
            if (!havePrevious) return false;
            float ax = prevX - gate.X, az = prevZ - gate.Z;
            float bx = curX - gate.X, bz = curZ - gate.Z;
            float da = ax * gate.DirX + az * gate.DirZ;
            float db = bx * gate.DirX + bz * gate.DirZ;
            if ((da < 0) == (db < 0)) return false;
            t = Math.Clamp(da / (da - db), 0, 1);
            float px = ax + t * (bx - ax), pz = az + t * (bz - az);
            float across = px * -gate.DirZ + pz * gate.DirX;
            if (Abs(across) > gate.HalfWidth) return false;
            forward = db > da;
            return true;
        }

        float curX, curZ;

        void Accumulate(in HillRunSample now, float dt, float from, float to)
        {
            float share = to - from;
            if (!(share > 0)) return;
            elapsed += (double)dt * share;
            float span = dt * share;
            // Accelerations from real deltas, smoothed with a frame-rate independent filter.
            {
                float alpha = 1f - Exp(-span / SmoothingSeconds);
                float yawRate = (float)Math.IEEERemainder(now.Yaw - prevYaw, 360) * PI / 180f / dt;
                longAccel += alpha * ((now.Speed - prevSpeed) / dt - longAccel);
                float meanSpeed = prevSpeed + (.5f * (from + to)) * (now.Speed - prevSpeed);
                latAccel += alpha * (Abs(meanSpeed * yawRate) - latAccel);
            }
            float speed = prevSpeed + to * (now.Speed - prevSpeed);
            float kph = Abs(speed) * 3.6f;
            PeakKph = Max(PeakKph, kph);
            float penalty = 0;
            if (kph > SpeedLimitKph)
            {
                SpeedingSeconds += span;
                penalty += span * (SpeedingPerSecond + kph - SpeedLimitKph);
            }
            float sign = speed >= 0 ? 1 : -1;
            float braking = Max(0, -sign * longAccel), accel = Max(0, sign * longAccel);
            float overLat = Max(0, latAccel - LateralLimit) / LateralLimit;
            float overBrake = Max(0, braking - BrakeLimit) / BrakeLimit;
            float overAccel = Max(0, accel - AccelLimit) / AccelLimit;
            if (overLat > 0) HarshLateralSeconds += span;
            if (overBrake > 0) HarshBrakingSeconds += span;
            if (overAccel > 0) HarshAccelSeconds += span;
            float over = overLat + overBrake + overAccel;
            if (over > 0)
            {
                HarshSeconds += span;
                penalty += span * HarshPerSecond * (1 + over);
            }
            if ((to == 1 ? now.Pavement : prevPavement) > .5f)
            {
                PavementSeconds += span;
                penalty += span * PavementPerSecond;
            }
            // A contact seen only in the final sample has no known time before a split.
            // Charge it at that endpoint, if that endpoint is still part of the run.
            if (to == 1)
            {
                bool contact = now.Impact > .02f;
                if (contact && !wasInContact) { Contacts++; penalty += ContactPenalty; }
                wasInContact = contact;
            }
            Score = Max(0, Score - penalty);
        }

        void RecordSplit(float at)
        {
            int index = NextGate - 1;
            bool haveBest = BestTimes != null;
            Splits.Add(new HillRunSplit
            {
                Gate = Course.Gates[NextGate].Name,
                Time = at,
                Score = Score,
                DeltaTime = haveBest ? at - BestTimes[index] : float.NaN,
                DeltaScore = haveBest ? Score - BestScores[index] : float.NaN,
            });
            NextGate++;
        }

        void Finish(float at)
        {
            elapsed = at;
            State = HillRunState.Finished;
            NewBest = float.IsNaN(BestScore) || Score > BestScore || Score == BestScore && at < BestTime;
            if (!NewBest) return;
            BestScore = Score;
            BestTime = at;
            BestTimes = new float[Splits.Count];
            BestScores = new float[Splits.Count];
            for (int i = 0; i < Splits.Count; ++i) { BestTimes[i] = Splits[i].Time; BestScores[i] = Splits[i].Score; }
        }

        void Void(HillRunVoid reason)
        {
            State = HillRunState.Void;
            VoidReason = reason;
            havePrevious = false;
        }

        void ResetRun()
        {
            Splits.Clear();
            NextGate = 0;
            elapsed = 0;
            Score = FullScore;
            Contacts = 0;
            SpeedingSeconds = HarshSeconds = PavementSeconds = PeakKph = 0;
            HarshLateralSeconds = HarshBrakingSeconds = HarshAccelSeconds = 0;
            longAccel = latAccel = 0;
            wasInContact = false;
            VoidReason = HillRunVoid.None;
            NewBest = false;
            havePrevious = false;
        }

        void Remember(in HillRunSample now, float station)
        {
            prevX = curX = now.X;
            prevZ = curZ = now.Z;
            prevSpeed = now.Speed;
            prevYaw = now.Yaw;
            prevPavement = now.Pavement;
            prevImpact = now.Impact;
            prevStation = station;
            maxStation = Max(maxStation, station);
            havePrevious = true;
        }

        /// <summary>Local best for PlayerPrefs: "score;time;t1,s1;t2,s2;...", invariant culture.</summary>
        public string ExportBest()
        {
            if (BestTimes == null) return "";
            var text = new StringBuilder();
            text.Append(BestScore.ToString("R", CultureInfo.InvariantCulture)).Append(';')
                .Append(BestTime.ToString("R", CultureInfo.InvariantCulture));
            for (int i = 0; i < BestTimes.Length; ++i)
                text.Append(';').Append(BestTimes[i].ToString("R", CultureInfo.InvariantCulture))
                    .Append(',').Append(BestScores[i].ToString("R", CultureInfo.InvariantCulture));
            return text.ToString();
        }

        /// <summary>Restore a stored best. Returns false and keeps nothing if it does not fit this course.</summary>
        public bool ImportBest(string stored)
        {
            if (string.IsNullOrEmpty(stored)) return false;
            var parts = stored.Split(';');
            if (parts.Length != Course.Gates.Length + 1) return false;
            var times = new float[parts.Length - 2];
            var scores = new float[parts.Length - 2];
            var style = NumberStyles.Float;
            var c = CultureInfo.InvariantCulture;
            if (!float.TryParse(parts[0], style, c, out float score) || !float.TryParse(parts[1], style, c, out float time)) return false;
            if (!(score >= 0 && score <= FullScore && time > 0 && !float.IsInfinity(time))) return false;
            float lastTime = 0, lastScore = FullScore;
            for (int i = 0; i < times.Length; ++i)
            {
                var pair = parts[i + 2].Split(',');
                if (pair.Length != 2 || !float.TryParse(pair[0], style, c, out times[i]) || !float.TryParse(pair[1], style, c, out scores[i]))
                    return false;
                if (!(times[i] > lastTime && times[i] <= time && scores[i] >= score && scores[i] <= lastScore))
                    return false;
                lastTime = times[i];
                lastScore = scores[i];
            }
            if (lastTime != time || lastScore != score) return false;
            BestScore = score;
            BestTime = time;
            BestTimes = times;
            BestScores = scores;
            return true;
        }
    }
}
