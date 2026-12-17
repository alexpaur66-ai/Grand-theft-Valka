using System;

namespace PragueDrive.LookBack
{
    /// <summary>One road vehicle as drawn at a replay time.</summary>
    public struct StreetCarPose
    {
        /// <summary>False while the slot is offstage (no body, no collision box).</summary>
        public bool Visible;
        public byte Model;
        public float X, Z, Yaw, Travel, Steer;
        public bool Braking;
        public sbyte Signal;
        /// <summary>Changes whenever the slot leaves the stage, respawns or jumps.</summary>
        public ushort Epoch;
    }

    [Flags]
    public enum StreetTramFlags : byte { None = 0, Braking = 1, Reverse = 2, OutOfService = 4 }

    /// <summary>One tram coach as drawn at a replay time, by its track station.</summary>
    public struct StreetTramPose
    {
        public double PassengerClock;
        public float Station, Doors;
        public float PassengerSpeed, PassengerForward, PassengerLateral;
        public bool Present;
        public StreetTramFlags Flags;
        public ushort Epoch;
    }

    /// <summary>
    /// A bounded history of the live street fleet (every lane car and both tram
    /// services) beside <see cref="LookBackTape"/>. It is written once per drawn
    /// driving frame with the same tape time, and read only while a replay plays.
    /// Slot numbers are the simulation's own indices, so identities are stable.
    /// A slot is never blended across an offstage period, a respawn, a jump larger
    /// than the slot could drive, or a gap in recording: the earlier state is held.
    /// Fixed memory, no allocation after construction, never touches the simulation.
    /// </summary>
    public sealed class StreetMotionTape
    {
        // Faster than any lane limit or tram limit in the packs, plus slack.
        const float MaxCarSpeed = 40, MaxTramSpeed = 25, JumpSlack = 1;

        // Managed struct sizes (checked by the replay harness with Unsafe.SizeOf).
        internal const int CarBytes = 28, TramBytes = 32;
        const int Slack = 32;
        readonly double[] times;
        readonly bool[] cut;
        readonly StreetCarPose[] cars;
        readonly StreetTramPose[] trams;
        readonly ushort[] carEpoch, tramEpoch;
        readonly StreetCarPose[] lastCar;
        readonly StreetTramPose[] lastTram;
        readonly double minInterval;
        double lastTime = double.NaN;
        int head, count;
        bool hasLast;
        double frameTime, seconds;
        bool cutAll, preserve;

        public int CarCount { get; }
        public int TramCount { get; }
        public double WindowSeconds { get; }
        public int Capacity => times.Length;
        public int Count => count;
        /// <summary>A recording gap longer than this is never interpolated.</summary>
        public float MaxGapSeconds { get; set; } = .5f;
        /// <summary>Bytes held by the ring buffers (fixed at construction).</summary>
        public long Bytes { get; }

        public StreetMotionTape(int carCount, int tramCount, double windowSeconds = 12, double maxRateHz = 60)
        {
            if (carCount < 0 || tramCount < 0) throw new ArgumentOutOfRangeException(nameof(carCount));
            if (!(windowSeconds >= 1 && windowSeconds <= 60)) throw new ArgumentOutOfRangeException(nameof(windowSeconds));
            if (!(maxRateHz >= 10 && maxRateHz <= 240)) throw new ArgumentOutOfRangeException(nameof(maxRateHz));
            CarCount = carCount;
            TramCount = tramCount;
            WindowSeconds = windowSeconds;
            minInterval = .98 / maxRateHz; // tolerate clock rounding at exactly the design rate
            // Slack for frames kept at cuts, which may sit closer than the design rate.
            int capacity = (int)Math.Ceiling(windowSeconds * maxRateHz) + 3 + Slack;
            times = new double[capacity];
            cut = new bool[capacity];
            cars = new StreetCarPose[capacity * carCount];
            trams = new StreetTramPose[capacity * tramCount];
            carEpoch = new ushort[carCount];
            tramEpoch = new ushort[tramCount];
            lastCar = new StreetCarPose[carCount];
            lastTram = new StreetTramPose[tramCount];
            Bytes = capacity * (9 + carCount * (long)CarBytes + tramCount * (long)TramBytes)
                + carCount * (2L + CarBytes) + tramCount * (2L + TramBytes);
        }

        public double Newest => count == 0 ? 0 : times[Index(count - 1)];
        public double Oldest => count == 0 ? 0 : Math.Max(times[Index(0)], Newest - WindowSeconds);

        /// <summary>Forget everything: scene change, getting out, body or paint swap.</summary>
        public void Clear()
        {
            head = count = 0;
            hasLast = false;
            lastTime = double.NaN;
            // Epochs keep counting, so nothing before the clear can pair with after.
            for (int i = 0; i < CarCount; i++) ++carEpoch[i];
            for (int i = 0; i < TramCount; i++) ++tramEpoch[i];
        }

        /// <summary>
        /// Write one frame. <paramref name="time"/> must be the LookBackTape time of the
        /// frame just recorded and never decrease. Fill the slots through
        /// <see cref="Car"/> and <see cref="Tram"/> between this call and <see cref="End"/>.
        /// </summary>
        public bool Begin(double time, bool discontinuity = false)
        {
            if (double.IsNaN(time) || double.IsInfinity(time)) return false;
            if (count > 0 && time < Newest) return false;
            frameTime = time;
            seconds = hasLast ? time - lastTime : double.PositiveInfinity;
            cutAll = discontinuity || seconds > MaxGapSeconds;
            preserve = cutAll;
            return true;
        }

        public void Car(int slot, bool visible, byte model, float x, float z, float yaw, float travel, float steer,
            bool braking, int signal)
        {
            ref var last = ref lastCar[slot];
            var turn = (sbyte)Math.Clamp(signal, -1, 1);
            if (visible)
            {
                double reach = MaxCarSpeed * Math.Min(seconds, 1e6) + JumpSlack;
                float dx = x - last.X, dz = z - last.Z, dt = travel - last.Travel;
                if (cutAll || !last.Visible || model != last.Model || dt < -.001f || dt > reach || dx*dx + dz*dz > reach*reach)
                    Cut(ref carEpoch[slot]);
                else if (braking != last.Braking || turn != last.Signal) preserve = true;
            }
            else if (cutAll || last.Visible) Cut(ref carEpoch[slot]);
            last = new StreetCarPose
            {
                Visible = visible, Model = model, X = x, Z = z, Yaw = yaw, Travel = travel, Steer = steer,
                Braking = braking, Signal = turn, Epoch = carEpoch[slot],
            };
        }

        public void Tram(int slot, bool present, float station, float doors, StreetTramFlags flags,
                         double passengerClock = 0, float passengerSpeed = 0,
                         float passengerForward = 0, float passengerLateral = 0)
        {
            ref var last = ref lastTram[slot];
            double reach = MaxTramSpeed * Math.Min(seconds, 1e6) + JumpSlack;
            if (cutAll || present != last.Present || (present && Math.Abs(station - last.Station) > reach))
                Cut(ref tramEpoch[slot]);
            else if (present && flags != last.Flags) preserve = true;
            last = new StreetTramPose
            {
                Present = present, Station = station, Doors = doors, Flags = flags, Epoch = tramEpoch[slot],
                PassengerClock = passengerClock, PassengerSpeed = passengerSpeed,
                PassengerForward = passengerForward, PassengerLateral = passengerLateral,
            };
        }

        public void End()
        {
            // Decide after reading the whole fleet so a cut keeps both the
            // new frame and the last sample of the preceding segment.
            bool sameTime = count > 0 && frameTime == Newest;
            bool replace = sameTime
                ? !preserve || (count >= 2 && times[Index(count - 2)] == frameTime)
                : !preserve && count >= 2 && !cut[Index(count - 1)] && Newest - times[Index(count - 2)] < minInterval;
            if (!replace)
            {
                if (count == times.Length) { head = (head + 1) % times.Length; --count; }
                ++count;
            }
            int index = Index(count - 1);
            times[index] = frameTime;
            cut[index] = preserve || (sameTime && replace && cut[index]);
            Array.Copy(lastCar, 0, cars, index * CarCount, CarCount);
            Array.Copy(lastTram, 0, trams, index * TramCount, TramCount);
            lastTime = frameTime;
            hasLast = true;
        }

        /// <summary>
        /// The fleet at tape time <paramref name="time"/>. Returns false outside the
        /// window. Fills caller-owned arrays of length CarCount and TramCount.
        /// </summary>
        public bool TrySample(double time, StreetCarPose[] carsOut, StreetTramPose[] tramsOut)
        {
            if (count == 0 || double.IsNaN(time) || time < Oldest || time > Newest) return false;
            int low = 0, high = count - 1;
            while (low < high)
            {
                int mid = (low + high + 1) >> 1;
                if (times[Index(mid)] <= time) low = mid; else high = mid - 1;
            }
            int a = Index(low);
            int b = low == count - 1 ? a : Index(low + 1);
            double ta = times[a], tb = times[b];
            bool blend = b != a && tb - ta <= MaxGapSeconds && tb > ta;
            float u = blend ? (float)((time - ta) / (tb - ta)) : 0;
            for (int i = 0; i < CarCount; i++)
            {
                ref readonly var p = ref cars[a * CarCount + i];
                ref readonly var q = ref cars[b * CarCount + i];
                carsOut[i] = blend && p.Visible && q.Visible && p.Epoch == q.Epoch ? Lerp(p, q, u) : p;
            }
            for (int i = 0; i < TramCount; i++)
            {
                ref readonly var p = ref trams[a * TramCount + i];
                ref readonly var q = ref trams[b * TramCount + i];
                var t = p;
                if (blend && p.Present && q.Present && p.Epoch == q.Epoch)
                {
                    t.Station = p.Station + (q.Station - p.Station) * u;
                    t.Doors = p.Doors + (q.Doors - p.Doors) * u;
                    t.PassengerClock = p.PassengerClock + (q.PassengerClock - p.PassengerClock) * u;
                    t.PassengerSpeed = p.PassengerSpeed + (q.PassengerSpeed - p.PassengerSpeed) * u;
                    t.PassengerForward = p.PassengerForward + (q.PassengerForward - p.PassengerForward) * u;
                    t.PassengerLateral = p.PassengerLateral + (q.PassengerLateral - p.PassengerLateral) * u;
                }
                tramsOut[i] = t;
            }
            return true;
        }

        static StreetCarPose Lerp(in StreetCarPose a, in StreetCarPose b, float u)
        {
            var r = a;
            r.X = a.X + (b.X - a.X) * u;
            r.Z = a.Z + (b.Z - a.Z) * u;
            float turn = (float)Math.IEEERemainder(b.Yaw - a.Yaw, 360);
            r.Yaw = a.Yaw + turn * u;
            r.Travel = a.Travel + (b.Travel - a.Travel) * u;
            r.Steer = a.Steer + (b.Steer - a.Steer) * u;
            return r;
        }

        void Cut(ref ushort epoch)
        {
            ++epoch;
            preserve = true;
        }

        int Index(int i) => (head + i) % times.Length;
    }
}
