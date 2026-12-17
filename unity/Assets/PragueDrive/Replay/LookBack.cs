using System;
using System.Numerics;

namespace PragueDrive.LookBack
{
    /// <summary>
    /// One recorded display frame of the player car: the presented pose that the
    /// car view actually drew, plus what the replay needs to dress it.
    /// </summary>
    public struct LookBackFrame
    {
        public RidePose Pose;
        /// <summary>Glass rain 0..1 at that frame, so the replay shows the weather it was recorded in.</summary>
        public float Rain;
        /// <summary>Road wetness 0..1 at that frame (spray and tyre sound if the hook wants them).</summary>
        public float Wetness;
        /// <summary>Signed longitudinal speed, m/s (DriveModel.Speed). Used to unwrap wheel roll.</summary>
        public float Speed;
        public float Kph => Math.Abs(Speed) * 3.6f;
        public float WorldTime;
        public byte Weather, Platforms;
        public ulong Signals;
        public LookBackLamps Lamps;
        /// <summary>True on a frame where the model reported a contact.</summary>
        public bool Impact;
    }

    [Flags]
    public enum LookBackLamps : byte { None = 0, Headlights = 1, Left = 2, Right = 4, Brake = 8, Reverse = 16 }

    /// <summary>Why the controller left playback.</summary>
    public enum LookBackExit { None, User, Interrupted, TapeChanged }

    /// <summary>Why <see cref="LookBackPlayer.TryEnter"/> refused.</summary>
    public enum LookBackRefusal { None, NotDriving, TooShort, AlreadyPlaying }

    /// <summary>
    /// Bounded in-memory tape of the last seconds of free driving, sampled from
    /// <see cref="RidePresentation.Pose"/> once per rendered frame. It follows
    /// DriveRecorder's design (preallocated ring, thinning above the design rate,
    /// segments that are never blended) but keeps the whole <see cref="RidePose"/>:
    /// all four hub heights and roll angles, both front steer angles and the body
    /// flag. Wheel roll is unwrapped with the speed, so a wheel turning more than
    /// half a revolution between frames still turns forwards in replay.
    /// No files, threads, persistence or allocation after construction.
    /// </summary>
    public sealed class LookBackTape
    {
        struct Entry
        {
            public double Time;
            public LookBackFrame Frame;
            public double Spin0, Spin1, Spin2, Spin3; // unwrapped degrees
            public int Segment;
        }

        const double MaxTickTravel = 60.0 / 240; // as RidePresentation's guard
        readonly Entry[] ring;
        readonly double minInterval;
        int head, count, segment;
        double clock;
        bool cutPending;

        public double WindowSeconds { get; }
        public int Capacity => ring.Length;
        public int Count => count;
        /// <summary>Increments on every append or in-place change; playback uses it to notice a hook that records while paused.</summary>
        public int Version { get; private set; }
        /// <summary>Segments started so far. A new one begins at every cut.</summary>
        public int Segment => segment;
        public double Duration => count == 0 ? 0 : Math.Min(WindowSeconds, At(count - 1).Time - At(0).Time);
        /// <summary>A frame gap longer than this starts a new segment.</summary>
        public float MaxGapSeconds { get; set; } = .5f;

        public LookBackTape(double windowSeconds = 12, double maxRateHz = 144)
        {
            if (!(windowSeconds >= 1 && windowSeconds <= 60)) throw new ArgumentOutOfRangeException(nameof(windowSeconds));
            if (!(maxRateHz >= 10 && maxRateHz <= 1000)) throw new ArgumentOutOfRangeException(nameof(maxRateHz));
            WindowSeconds = windowSeconds;
            minInterval = 1 / (maxRateHz * 1.25);
            ring = new Entry[(int)Math.Ceiling(windowSeconds / minInterval) + 3];
        }

        public void Clear() { head = count = 0; clock = 0; cutPending = false; ++segment; ++Version; }

        /// <summary>The next frame starts a new segment: respawn, recovery, teleport, body change, entering the car.</summary>
        public void MarkCut() => cutPending = true;

        /// <summary>
        /// Append the frame drawn <paramref name="seconds"/> after the previous one.
        /// Call once per rendered driving frame, after RidePresentation.Advance.
        /// Do not call while paused, on foot, in the map or in photo mode.
        /// Returns false and changes nothing for invalid input.
        /// </summary>
        public bool Record(float seconds, in LookBackFrame frame)
        {
            if (!(seconds >= 0) || float.IsInfinity(seconds) || !Finite(frame)) return false;
            ++Version;
            if (count == 0) { Append(Fresh(frame, clock, cutPending ? ++segment : segment)); cutPending = false; return true; }
            ref Entry last = ref At(count - 1);
            double time = clock + seconds;
            double travel = Math.Sqrt((frame.Pose.X - last.Frame.Pose.X) * (frame.Pose.X - last.Frame.Pose.X)
                + (frame.Pose.Z - last.Frame.Pose.Z) * (frame.Pose.Z - last.Frame.Pose.Z));
            bool cut = cutPending || seconds > MaxGapSeconds || frame.Pose.Body != last.Frame.Pose.Body
                || travel > MaxTickTravel * 240 * Math.Min(seconds, .25) + .3;
            cutPending = false;
            clock = time;
            if (cut)
            {
                if (seconds == 0 && SegmentStart(count - 1)) last = Fresh(frame, time, ++segment);
                else Append(Fresh(frame, time, ++segment));
                return true;
            }
            // Expected roll from the ground speed, as DriveRecorder does with WheelRate.
            double radius = WheelRadius(frame.Pose.Body);
            double expected = (.5 * ((double)last.Frame.Speed + frame.Speed)) / radius * 180 / Math.PI * seconds;
            var next = new Entry
            {
                Time = time, Frame = frame, Segment = segment,
                Spin0 = Unwrap(last.Spin0, frame.Pose.Spin0, expected),
                Spin1 = Unwrap(last.Spin1, frame.Pose.Spin1, expected),
                Spin2 = Unwrap(last.Spin2, frame.Pose.Spin2, expected),
                Spin3 = Unwrap(last.Spin3, frame.Pose.Spin3, expected),
            };
            if (seconds == 0 || Provisional()) last = next; else Append(next);
            return true;
        }

        /// <summary>Time of the newest frame on the tape clock.</summary>
        public double Newest => count == 0 ? 0 : At(count - 1).Time;
        /// <summary>Time of the oldest frame still inside the window.</summary>
        public double Oldest => count == 0 ? 0 : Math.Max(At(0).Time, Newest - WindowSeconds);

        /// <summary>
        /// The frame at tape time <paramref name="time"/>, interpolated inside a segment
        /// with RidePose's own rules (yaw the short way) and unwrapped wheel roll. At a
        /// cut the earlier pose is held, so two segments are never blended.
        /// </summary>
        public bool TrySample(double time, out LookBackFrame frame, out int frameSegment)
        {
            frame = default; frameSegment = 0;
            if (count == 0 || double.IsNaN(time) || time < Oldest || time > Newest) return false;
            int low = 0, high = count - 1;
            while (low < high)
            {
                int mid = (low + high + 1) >> 1;
                if (At(mid).Time <= time) low = mid; else high = mid - 1;
            }
            ref readonly Entry a = ref At(low);
            frameSegment = a.Segment;
            if (low == count - 1 || a.Time == time) { frame = Output(a, a, 0); return true; }
            ref readonly Entry b = ref At(low + 1);
            frame = b.Segment == a.Segment ? Output(a, b, (float)((time - a.Time) / (b.Time - a.Time))) : Output(a, a, 0);
            return true;
        }

        bool Provisional()
        {
            if (count < 2) return false;
            ref readonly Entry last = ref At(count - 1), previous = ref At(count - 2);
            return last.Segment == previous.Segment && last.Time - previous.Time < minInterval;
        }

        bool SegmentStart(int i) => i == 0 || At(i - 1).Segment != At(i).Segment;

        void Append(in Entry e)
        {
            if (count == ring.Length) { ring[head] = e; head = (head + 1) % ring.Length; }
            else ring[(head + count++) % ring.Length] = e;
        }

        ref Entry At(int i) => ref ring[(head + i) % ring.Length];

        static Entry Fresh(in LookBackFrame f, double time, int segment) => new Entry
        {
            Time = time, Frame = f, Segment = segment,
            Spin0 = f.Pose.Spin0, Spin1 = f.Pose.Spin1, Spin2 = f.Pose.Spin2, Spin3 = f.Pose.Spin3,
        };

        static LookBackFrame Output(in Entry a, in Entry b, float u)
        {
            var pose = RidePose.Lerp(a.Frame.Pose, b.Frame.Pose, u);
            pose.Spin0 = Wrap(a.Spin0 + (b.Spin0 - a.Spin0) * u);
            pose.Spin1 = Wrap(a.Spin1 + (b.Spin1 - a.Spin1) * u);
            pose.Spin2 = Wrap(a.Spin2 + (b.Spin2 - a.Spin2) * u);
            pose.Spin3 = Wrap(a.Spin3 + (b.Spin3 - a.Spin3) * u);
            return new LookBackFrame
            {
                Pose = pose,
                Rain = a.Frame.Rain + (b.Frame.Rain - a.Frame.Rain) * u,
                Wetness = a.Frame.Wetness + (b.Frame.Wetness - a.Frame.Wetness) * u,
                Speed = a.Frame.Speed + (b.Frame.Speed - a.Frame.Speed) * u,
                WorldTime = a.Frame.WorldTime + (b.Frame.WorldTime - a.Frame.WorldTime) * u,
                Weather = a.Frame.Weather, Platforms = a.Frame.Platforms, Signals = a.Frame.Signals, Lamps = a.Frame.Lamps,
                Impact = u < .5f ? a.Frame.Impact : b.Frame.Impact,
            };
        }

        // Whole turns are invisible in a reading; choose the count closest to the roll
        // the signed ground speed predicts. A wheel locked by the handbrake deviates from
        // that prediction, which only matters below about 25 Hz (see README).
        static double Unwrap(double from, float reading, double expected)
        {
            double delta = Math.IEEERemainder(reading - from, 360);
            return from + delta + 360 * Math.Round((expected - delta) / 360);
        }

        // DriveModel's (−360°, 360°) wheel convention, kept non-negative here.
        static float Wrap(double degrees) { double a = degrees % 360; if (a < 0) a += 360; return (float)(a >= 360 ? 0 : a); }

        static double WheelRadius(VehicleBody body) => body == VehicleBody.Crossover ? DriveModel.CrossoverTyreRadius
            : body == VehicleBody.Saloon ? DriveModel.Saloon.TyreRadius : DriveModel.TyreRadius;

        static bool Finite(in LookBackFrame f)
        {
            static bool F(double v) => !double.IsNaN(v) && !double.IsInfinity(v);
            var p = f.Pose;
            return F(p.X) && F(p.Z) && F(p.Yaw) && F(p.BodyHeight) && F(p.Pitch) && F(p.Roll) && F(p.SteerAngle)
                && F(p.SteerFL) && F(p.SteerFR) && F(p.Height0) && F(p.Height1) && F(p.Height2) && F(p.Height3)
                && F(p.Spin0) && F(p.Spin1) && F(p.Spin2) && F(p.Spin3) && F(f.Rain) && F(f.Wetness) && F(f.Speed)
                && F(f.WorldTime);
        }
    }

    /// <summary>
    /// Instant replay of the last 8–12 s of free driving. While it plays, the world is
    /// frozen: the hook stops stepping DriveModel, traffic, walkers, trams, the clock
    /// and the tape, and draws the district and the recorded vehicles from the
    /// replay camera. On exit the live pose that was on screen comes back
    /// unchanged and the first live frame gets a zero time step.
    /// </summary>
    public sealed class LookBackPlayer
    {
        public static readonly float[] Rates = { 1f, .5f, .25f };
        readonly LookBackTape tape;
        double start, end, playhead; // tape times
        int version, rateIndex;
        bool justExited, cutPending;

        public LookBackPlayer(LookBackTape tape, float clipSeconds = 10, float minimumSeconds = 2)
        {
            this.tape = tape ?? throw new ArgumentNullException(nameof(tape));
            if (!(clipSeconds >= 8 && clipSeconds <= 12)) throw new ArgumentOutOfRangeException(nameof(clipSeconds));
            if (!(minimumSeconds > 0 && minimumSeconds <= clipSeconds)) throw new ArgumentOutOfRangeException(nameof(minimumSeconds));
            ClipSeconds = clipSeconds; MinimumSeconds = minimumSeconds;
        }

        public float ClipSeconds { get; }
        public float MinimumSeconds { get; }
        public bool Playing { get; private set; }
        public bool Paused { get; set; }
        public bool Loop { get; set; } = true;
        public float Rate => Rates[rateIndex];
        /// <summary>Clip length actually available at entry.</summary>
        public double Length => end - start;
        /// <summary>Playhead from the start of the clip, seconds.</summary>
        public double Position => playhead - start;
        /// <summary>Playhead on the tape clock, for <see cref="LookBackCamera"/>.</summary>
        public double TapeTime => playhead;
        /// <summary>How long before the moment of entry the shown frame was drawn (for a "−6.2 s" label).</summary>
        public double SecondsAgo => end - playhead;
        public LookBackFrame Frame { get; private set; }
        public int FrameSegment { get; private set; }
        /// <summary>The camera must not blend from the previous replay frame (loop, seek, segment cut).</summary>
        public bool Cut { get; private set; }
        /// <summary>The live presented pose that was on screen when playback began.</summary>
        public RidePose LivePose { get; private set; }
        public LookBackExit LastExit { get; private set; }

        /// <summary>
        /// Start playback. <paramref name="driving"/> must be false on foot, on the tram,
        /// in the map, photo mode, menus and while a respawn or body change is pending.
        /// </summary>
        public LookBackRefusal TryEnter(bool driving, in RidePose live)
        {
            if (Playing) return LookBackRefusal.AlreadyPlaying;
            if (!driving) return LookBackRefusal.NotDriving;
            if (tape.Duration < MinimumSeconds) return LookBackRefusal.TooShort;
            end = tape.Newest;
            start = Math.Max(tape.Oldest, end - ClipSeconds);
            playhead = start;
            version = tape.Version;
            rateIndex = 0; Paused = false;
            LivePose = live;
            Playing = true;
            LastExit = LookBackExit.None;
            Show(true);
            cutPending = true;
            return LookBackRefusal.None;
        }

        /// <summary>
        /// Advance playback by unscaled real seconds. Do not call while the pause menu is
        /// open or the window has lost focus; the playhead then holds. Returns false once
        /// playback has ended for any reason.
        /// </summary>
        public bool Step(float realSeconds)
        {
            if (!Playing) return false;
            if (tape.Version != version) { Leave(LookBackExit.TapeChanged); return false; }
            if (!(realSeconds > 0) || float.IsInfinity(realSeconds) || Paused) { Cut = cutPending; cutPending = false; return true; }
            double next = playhead + Math.Min(realSeconds, .25f) * Rate;
            bool wrapped = false;
            if (next > end)
            {
                if (Loop) { next = start + (next - end) % Math.Max(1e-6, end - start); wrapped = true; }
                else { next = end; Paused = true; }
            }
            playhead = next;
            Show(wrapped);
            return true;
        }

        /// <summary>Jump to a clip position in seconds (clamped). The camera cuts.</summary>
        public void Seek(double seconds)
        {
            if (!Playing || double.IsNaN(seconds)) return;
            playhead = seconds <= 0 ? start : seconds >= Length ? end : start + seconds;
            Show(true);
            cutPending = true;
        }

        /// <summary>Cycle 1×, ½×, ¼×.</summary>
        public void NextRate() => rateIndex = (rateIndex + 1) % Rates.Length;

        /// <summary>Leave playback; the hook restores <see cref="LivePose"/> and resumes the world.</summary>
        public void Exit(bool interrupted = false) { if (Playing) Leave(interrupted ? LookBackExit.Interrupted : LookBackExit.User); }

        /// <summary>
        /// The time step the live game should use this frame. Zero while playing and on
        /// the first frame after leaving, so the frozen interval never reaches the
        /// simulation as a catch-up step.
        /// </summary>
        public float LiveSeconds(float realSeconds)
        {
            if (Playing) return 0f;
            if (justExited) { justExited = false; return 0f; }
            return realSeconds;
        }

        void Leave(LookBackExit why)
        {
            Playing = false; Paused = false; Cut = true; justExited = true;
            LastExit = why;
        }

        // A cut from Seek or TryEnter stays raised until the next Step has shown its frame,
        // so a seek followed by a step in the same rendered frame still cuts the camera.
        void Show(bool cut)
        {
            int before = FrameSegment;
            if (tape.TrySample(playhead, out var f, out int seg)) { Frame = f; FrameSegment = seg; }
            Cut = cut || seg != before || cutPending;
            cutPending = false;
        }
    }

    /// <summary>
    /// Replay cameras as pure functions of the tape, so a seek, a loop or a different
    /// display rate gives the same picture at the same clip time.
    /// </summary>
    public static class LookBackCamera
    {
        /// <summary>
        /// Chase view: behind and above the car, heading averaged over the last
        /// <paramref name="lag"/> seconds of the same segment to remove steering twitch.
        /// </summary>
        public static void Chase(LookBackTape tape, double time, out double x, out double y, out double z,
            out float yawDegrees, double distance = 5.5, double height = 1.9, double lag = .35)
        {
            tape.TrySample(time, out var now, out int seg);
            double heading = now.Pose.Yaw;
            if (tape.TrySample(Math.Max(tape.Oldest, time - lag), out var back, out int backSeg) && backSeg == seg)
            {
                double dx = now.Pose.X - back.Pose.X, dz = now.Pose.Z - back.Pose.Z;
                // Use the path direction only when the car has moved enough to define one.
                if (dx * dx + dz * dz > .25)
                {
                    double path = Math.Atan2(dx, dz) * 180 / Math.PI;
                    double gap = Math.IEEERemainder(path - heading, 360);
                    double weight = Math.Clamp((90 - Math.Abs(gap)) / 28, 0, 1);
                    heading += .5 * gap * weight; // reversing keeps the body heading
                }
            }
            double r = heading * Math.PI / 180;
            x = now.Pose.X - Math.Sin(r) * distance;
            z = now.Pose.Z - Math.Cos(r) * distance;
            y = now.Pose.BodyHeight + height;
            yawDegrees = (float)Math.IEEERemainder(heading, 360);
        }

        /// <summary>Chase or high chase with fixed-world clearance. Scrubbing
        /// depends only on the tape and street geometry, never live traffic.</summary>
        public static void Shot(LookBackTape tape, double time, in LookBackFrame frame, bool high,
            DistrictGround ground, SightLine sight, out Vector3 eye, out Vector3 aim)
        {
            float speed = Math.Clamp(frame.Kph / 90, 0, 1);
            float lift = (high ? 4 : 2.55f) + (frame.Pose.Crossover ? .22f : 0);
            double distance = (high ? 8.3 : 6.05) + .55 * speed;
            Chase(tape, time, out double x, out double y, out double z, out float yaw, distance, lift);
            var car = new Vector3((float)frame.Pose.X, frame.Pose.BodyHeight, (float)frame.Pose.Z);
            float angle = yaw * (MathF.PI / 180);
            var forward = new Vector3(MathF.Sin(angle), 0, MathF.Cos(angle));
            float grade = MathF.Sin(frame.Pose.Pitch * (MathF.PI / 180));
            var desired = new Vector3((float)x, (float)(y + grade*distance), (float)z);
            float near = car.Y + .9f;
            float clear = sight.CameraFractionStatic(car.X, near, car.Z, desired.X, desired.Y, desired.Z);
            eye = Vector3.Lerp(car, desired, clear);
            float tight = Math.Clamp((.74f-clear) / .57f, 0, 1);
            eye.Y = MathF.Max(car.Y + lift + (float)(grade*distance*clear) + 1.3f*tight,
                ground.Sample(eye.X, eye.Z).Height + 1.15f);
            eye.Y = sight.CameraY(car.X, near, car.Z, eye.X, eye.Y, eye.Z);
            float lead = (high ? 4.8f : 4.2f) + speed * 1.6f;
            aim = car + lead * forward;
            aim.Y += (frame.Pose.Crossover ? 1.07f : .9f) - grade*lead;
        }

        /// <summary>
        /// Fixed trackside point for one clip: beside the clip's mid point, on the side
        /// that <paramref name="free"/> reports clear (for example DistrictGround's
        /// obstacles). Returns false when neither side is clear; use the chase view then.
        /// </summary>
        public static bool Trackside(LookBackTape tape, double start, double end, Func<double, double, bool> free,
            out double x, out double z, double offset = 6)
        {
            x = z = 0;
            double mid = .5 * (start + end);
            if (!tape.TrySample(mid, out var m, out _)) return false;
            double r = m.Pose.Yaw * Math.PI / 180;
            double rx = Math.Cos(r), rz = -Math.Sin(r); // right of the car
            for (int side = 1; side >= -1; side -= 2)
                for (double d = offset; d >= 3; d -= 1.5)
                {
                    double px = m.Pose.X + side * rx * d, pz = m.Pose.Z + side * rz * d;
                    if (free(px, pz)) { x = px; z = pz; return true; }
                }
            return false;
        }
    }

}
