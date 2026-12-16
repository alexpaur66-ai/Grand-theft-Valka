using System;

namespace PragueDrive
{
    /// <summary>
    /// One recorded pose of the GT. Metres and Unity Euler degrees, as read from
    /// <c>DriveModel</c> and <c>DriveRide</c>. <see cref="WheelRate"/> is the signed
    /// roll rate of <see cref="Wheel"/> in degrees per second. It only resolves
    /// wheel spin above half a turn per sample, so 0 is safe when unknown.
    /// </summary>
    public readonly struct DriveSample
    {
        public readonly float X, Y, Z;
        public readonly float Yaw, Pitch, Roll;
        public readonly float Steer;
        public readonly float Wheel, WheelRate;

        public DriveSample(float x, float y, float z, float yaw, float pitch, float roll,
            float steer, float wheel, float wheelRate = 0f)
        {
            X = x; Y = y; Z = z;
            Yaw = yaw; Pitch = pitch; Roll = roll;
            Steer = steer;
            Wheel = wheel; WheelRate = wheelRate;
        }

        internal bool Finite =>
            IsFinite(X) && IsFinite(Y) && IsFinite(Z) && IsFinite(Yaw) && IsFinite(Pitch)
            && IsFinite(Roll) && IsFinite(Steer) && IsFinite(Wheel) && IsFinite(WheelRate);

        static bool IsFinite(float v) => !float.IsNaN(v) && !float.IsInfinity(v);
    }

    /// <summary>
    /// Bounded in-memory rolling record of the GT for a later cinematic replay.
    /// Preallocates a ring sized for the window at the highest expected rate, so
    /// <see cref="Record"/> and <see cref="TryGet(double, out DriveSample, out int)"/>
    /// never allocate. Faster input is thinned so the window stays covered.
    /// Angles are unwrapped while recording and interpolated along the actual
    /// rotation. A teleport, reset, long gap or <see cref="MarkDiscontinuity"/>
    /// starts a new segment, and lookups never blend across segments.
    /// <para>
    /// Capacity is fixed. Ordinary samples are thinned, so the ring always covers the
    /// window. A cut with a positive delta is never thinned, because its pose before
    /// and after must both survive; it takes one slot. Cuts repeated faster than the
    /// design rate, for example a discontinuity marked every frame at 1000 Hz, can
    /// therefore fill the ring before the window is covered. The oldest entries are
    /// then overwritten and <see cref="Duration"/> reports the shorter history that
    /// remains. Nothing grows or allocates. A zero-delta cut or correction only
    /// replaces the newest pose, so it can cost at most one slot per timestamp.
    /// </para>
    /// No files, persistence, threads or UI.
    /// </summary>
    public sealed class DriveRecorder
    {
        struct Entry
        {
            public double Time;
            public float X, Y, Z, Steer, WheelRate;
            public double Yaw, Pitch, Roll, Wheel; // Unwrapped degrees.
            public int Segment;
        }

        readonly Entry[] ring;
        readonly double minInterval;
        int head, count, segment;
        double clock;
        bool breakPending;

        public double WindowSeconds { get; }
        public int Capacity => ring.Length;
        public int Count => count;
        /// <summary>Current segment number. Increments at every discontinuity.</summary>
        public int Segment => segment;
        /// <summary>
        /// Seconds of history available to <c>TryGet</c>, at most the window. Less than
        /// the window after a recent <see cref="Clear"/>, or when cuts above the design
        /// rate have filled the ring (see the class summary).
        /// </summary>
        public double Duration => count == 0 ? 0 : Math.Min(WindowSeconds, At(count - 1).Time - At(0).Time);

        /// <summary>A step longer than this starts a new segment instead of being bridged.</summary>
        public float MaxGapSeconds { get; set; } = .5f;
        /// <summary>Speed above which a position change counts as a teleport.</summary>
        public float MaxSpeed { get; set; } = 90f;
        /// <summary>Position change always allowed per sample before a teleport is assumed.</summary>
        public float TeleportSlack { get; set; } = 2f;
        /// <summary>Yaw rate above which a heading change counts as a reset.</summary>
        public float MaxYawRate { get; set; } = 720f;
        /// <summary>Heading change always allowed per sample before a reset is assumed.</summary>
        public float YawSlack { get; set; } = 45f;

        public DriveRecorder(double windowSeconds = 20, double maxRateHz = 144)
        {
            if (!(windowSeconds > 0 && windowSeconds <= 600)) throw new ArgumentOutOfRangeException(nameof(windowSeconds));
            if (!(maxRateHz >= 1 && maxRateHz <= 1000)) throw new ArgumentOutOfRangeException(nameof(maxRateHz));
            WindowSeconds = windowSeconds;
            // A margin below the nominal frame time keeps jittery 144 Hz input unthinned.
            minInterval = 1 / (maxRateHz * 1.25);
            ring = new Entry[(int)Math.Ceiling(windowSeconds / minInterval) + 3];
        }

        /// <summary>Forget everything. The next sample starts a fresh record at time zero.</summary>
        public void Clear()
        {
            head = count = 0;
            clock = 0;
            breakPending = false;
            ++segment;
        }

        /// <summary>The next sample starts a new segment, for example after a respawn in place.</summary>
        public void MarkDiscontinuity() => breakPending = true;

        /// <summary>
        /// Append a sample taken <paramref name="deltaSeconds"/> after the previous one.
        /// Returns false and changes nothing for a negative or non-finite delta or value,
        /// including on the first sample. A valid first delta is otherwise ignored.
        /// Zero replaces the latest sample. A zero-delta cut appends once, keeping the
        /// pose before it; further cuts at that instant replace the new segment start
        /// with another new segment number, and plain corrections keep it a segment
        /// start. Repeated corrections at one instant never consume more history.
        /// </summary>
        public bool Record(float deltaSeconds, in DriveSample sample)
        {
            if (!sample.Finite || float.IsNaN(deltaSeconds) || float.IsInfinity(deltaSeconds) || deltaSeconds < 0) return false;
            if (count == 0)
            {
                Append(Fresh(sample, clock, breakPending ? ++segment : segment));
                breakPending = false;
                return true;
            }
            ref Entry last = ref ring[Index(count - 1)];
            double dt = deltaSeconds;
            double time = clock + dt;
            float dx = sample.X - last.X, dy = sample.Y - last.Y, dz = sample.Z - last.Z;
            double distance = Math.Sqrt((double)dx * dx + (double)dy * dy + (double)dz * dz);
            double turn = Math.Abs(Delta(sample.Yaw, last.Yaw));
            bool cut = breakPending || dt > MaxGapSeconds
                || distance > MaxSpeed * dt + TeleportSlack
                || turn > MaxYawRate * dt + YawSlack;
            breakPending = false;
            if (cut)
            {
                clock = time;
                // At the same instant as a segment start, the cut replaces it in place:
                // the pose before the earlier cut is already kept, and no time has passed.
                if (dt == 0 && SegmentStart(count - 1)) last = Fresh(sample, time, ++segment);
                else Append(Fresh(sample, time, ++segment));
                return true;
            }

            var next = new Entry
            {
                Time = time,
                X = sample.X, Y = sample.Y, Z = sample.Z,
                Steer = sample.Steer, WheelRate = sample.WheelRate,
                Yaw = last.Yaw + Delta(sample.Yaw, last.Yaw),
                Pitch = last.Pitch + Delta(sample.Pitch, last.Pitch),
                Roll = last.Roll + Delta(sample.Roll, last.Roll),
                Wheel = last.Wheel + Spin(sample.Wheel, last.Wheel, .5 * ((double)last.WheelRate + sample.WheelRate) * dt),
                Segment = segment
            };
            clock = time;
            if (dt == 0 || Provisional()) last = next;
            else Append(next);
            return true;
        }

        /// <summary>Pose <paramref name="ageSeconds"/> before the latest sample.</summary>
        public bool TryGet(double ageSeconds, out DriveSample pose) => TryGet(ageSeconds, out pose, out _);

        /// <summary>
        /// Pose <paramref name="ageSeconds"/> before the latest sample, interpolated within a
        /// segment. Between segments the last pose before the cut is held unchanged.
        /// Returns false outside the window or the recorded history.
        /// </summary>
        public bool TryGet(double ageSeconds, out DriveSample pose, out int poseSegment)
        {
            pose = default;
            poseSegment = 0;
            if (count == 0 || double.IsNaN(ageSeconds) || ageSeconds < 0 || ageSeconds > WindowSeconds) return false;
            double time = At(count - 1).Time - ageSeconds;
            if (time < At(0).Time) return false;

            // Last entry at or before the requested time.
            int low = 0, high = count - 1;
            while (low < high)
            {
                int mid = (low + high + 1) >> 1;
                if (At(mid).Time <= time) low = mid;
                else high = mid - 1;
            }
            ref readonly Entry a = ref At(low);
            poseSegment = a.Segment;
            if (low == count - 1 || a.Time == time)
            {
                pose = Output(a, a, 0);
                return true;
            }
            ref readonly Entry b = ref At(low + 1);
            double f = b.Segment == a.Segment ? (time - a.Time) / (b.Time - a.Time) : 0;
            pose = Output(a, b, f);
            return true;
        }

        bool Provisional()
        {
            // Thin input above the design rate: the newest entry keeps moving forward
            // until it is far enough from its predecessor in the same segment.
            if (count < 2) return false;
            ref readonly Entry last = ref At(count - 1);
            ref readonly Entry previous = ref At(count - 2);
            return last.Segment == previous.Segment && last.Time - previous.Time < minInterval;
        }

        bool SegmentStart(int i) => i == 0 || At(i - 1).Segment != At(i).Segment;

        void Append(in Entry entry)
        {
            if (count == ring.Length)
            {
                ring[head] = entry;
                head = (head + 1) % ring.Length;
            }
            else ring[Index(count++)] = entry;
        }

        int Index(int i) => (head + i) % ring.Length;
        ref Entry At(int i) => ref ring[Index(i)];

        static Entry Fresh(in DriveSample s, double time, int segment) => new Entry
        {
            Time = time,
            X = s.X, Y = s.Y, Z = s.Z,
            Steer = s.Steer, WheelRate = s.WheelRate,
            Yaw = s.Yaw, Pitch = s.Pitch, Roll = s.Roll, Wheel = s.Wheel,
            Segment = segment
        };

        static DriveSample Output(in Entry a, in Entry b, double f) => new DriveSample(
            (float)Lerp(a.X, b.X, f), (float)Lerp(a.Y, b.Y, f), (float)Lerp(a.Z, b.Z, f),
            (float)Signed(Lerp(a.Yaw, b.Yaw, f)), (float)Signed(Lerp(a.Pitch, b.Pitch, f)),
            (float)Signed(Lerp(a.Roll, b.Roll, f)), (float)Lerp(a.Steer, b.Steer, f),
            (float)Positive(Lerp(a.Wheel, b.Wheel, f)), (float)Lerp(a.WheelRate, b.WheelRate, f));

        static double Lerp(double a, double b, double f) => a + (b - a) * f;

        // Shortest signed rotation from an unwrapped angle to a wrapped reading.
        static double Delta(double reading, double from) => Math.IEEERemainder(reading - from, 360);

        // Whole turns are invisible in a reading. Choose those that match the expected spin.
        static double Spin(double reading, double from, double expected)
        {
            double delta = Delta(reading, from);
            return delta + 360 * Math.Round((expected - delta) / 360);
        }

        static double Signed(double degrees)
        {
            double a = Math.IEEERemainder(degrees, 360);
            return a == 180 ? -180 : a; // [-180, 180)
        }

        static double Positive(double degrees)
        {
            double a = degrees % 360;
            if (a < 0) a += 360;
            return a >= 360 ? 0 : a; // [0, 360)
        }
    }
}
