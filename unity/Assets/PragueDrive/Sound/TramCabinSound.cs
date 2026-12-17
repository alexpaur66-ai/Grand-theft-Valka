using System;

namespace PragueDrive
{
    /// <summary>
    /// Track facts the cabin sound uses, from the baked tram line
    /// (Resources/Transit/Track.csv, one row per metre). Build once on the
    /// game thread. Turn() gives the signed curvature at a station so the
    /// game can fill <see cref="TramCabinInput"/> without new StreetTram state.
    /// </summary>
    internal sealed class TramCabinTrack
    {
        /// <summary>
        /// Stations (metres along Track.csv) of the mapped way joints that
        /// Tools/Tram/bake.py welds the line from. Those are where the OSM tram
        /// ways split, so they stand in for turnouts and crossings. They are
        /// not surveyed rail joints. Checks/TramCabinSound recomputes them from
        /// the bake's key coordinates and fails if Track.csv moves.
        /// </summary>
        public static readonly float[] WayJoints = { 511.5f, 902.8f, 940.6f, 1105.2f, 1147.0f };
        // The mapped way joins on the northbound/westbound return track.
        public static readonly float[] ReturnWayJoints = { 53.74f, 115.61f, 132.43f, 136.37f, 147.54f,
                                                          150.58f, 160.95f, 166.81f, 206.63f };

        readonly float[] turn;

        public int Length => turn.Length;

        public TramCabinTrack(string csv)
        {
            var lines = csv.Split(new[] { '\n' }, StringSplitOptions.RemoveEmptyEntries);
            if (lines.Length < 80 || lines[0].Trim().TrimStart('\ufeff') != "x,z,wire,limit,andel")
                throw new FormatException("Expected Track.csv.");
            int n = lines.Length - 1;
            var x = new float[n];
            var z = new float[n];
            for (int i = 0; i < n; ++i)
            {
                var row = lines[i + 1].Split(',');
                x[i] = float.Parse(row[0], System.Globalization.CultureInfo.InvariantCulture);
                z[i] = float.Parse(row[1], System.Globalization.CultureInfo.InvariantCulture);
            }
            // Heading clockwise from +Z, as Unity yaw. Curvature is the heading
            // change over the 8.22 m between the outer axles, so a short kink
            // reads as the bend a whole coach feels. Positive turns right.
            var heading = new float[n];
            for (int i = 0; i < n; ++i)
            {
                int a = Math.Max(0, i - 1), b = Math.Min(n - 1, i + 1);
                heading[i] = MathF.Atan2(x[b] - x[a], z[b] - z[a]);
                if (i > 0)
                {
                    float d = heading[i] - heading[i - 1];
                    heading[i] -= 2 * MathF.PI * MathF.Round(d / (2 * MathF.PI));
                }
            }
            turn = new float[n];
            const int half = 4;
            for (int i = 0; i < n; ++i)
            {
                int a = Math.Max(0, i - half), b = Math.Min(n - 1, i + half);
                turn[i] = b > a ? (heading[b] - heading[a]) / (b - a) : 0;
            }
        }

        /// <summary>Signed curvature in 1/m at a station; + is a right-hand bend.</summary>
        public float Turn(float station)
        {
            if (!(station >= 0)) return turn.Length > 0 ? turn[0] : 0;
            int i = (int)station;
            if (i >= turn.Length - 1) return turn[turn.Length - 1];
            float t = station - i;
            return turn[i] + t * (turn[i + 1] - turn[i]);
        }
    }

    /// <summary>
    /// Game-thread latch for the passenger stop-request button. Press() is
    /// accepted once per stop. It clears when the doors open. Pass Chimes to
    /// <see cref="TramCabinInput"/>; the sound plays one chime per increase.
    /// </summary>
    internal struct TramStopRequest
    {
        public bool Requested { get; private set; }
        public int Chimes { get; private set; }

        /// <summary>doors: StreetTram.Doors. Returns true if this press was accepted.</summary>
        public bool Press(float doors)
        {
            if (Requested || doors > 0) return false;
            Requested = true;
            Chimes = unchecked(Chimes + 1);
            return true;
        }

        /// <summary>Call every game frame. The stop is served once the doors open.</summary>
        public void Update(float doors)
        {
            if (doors > .5f) Requested = false;
        }

        /// <summary>On reset or teleport. Keeps Chimes so no chime replays.</summary>
        public void Clear() { Requested = false; }
    }

    /// <summary>
    /// One snapshot of the ride for the cabin sound. Build it on the game
    /// thread and pass it to the audio thread by value.
    /// </summary>
    internal readonly struct TramCabinInput
    {
        /// <summary>A default input means the listener is outside the tram.</summary>
        public readonly bool Active;
        public readonly bool Returning;
        /// <summary>StreetTram.Speed, m/s.</summary>
        public readonly float Speed;
        /// <summary>StreetTram.Station, metres along Track.csv. Wheel events follow it.</summary>
        public readonly float Station;
        /// <summary>Signed curvature, 1/m, + right. TramCabinTrack.Turn(Station).</summary>
        public readonly float Turn;
        /// <summary>StreetTram.Doors, 0 closed to 1 open.</summary>
        public readonly float Doors;
        /// <summary>TramStopRequest.Chimes. One chime per increase.</summary>
        public readonly int Chimes;
        /// <summary>Listener position along the coach, local z from the bogie midpoint, -7 to +7 m.</summary>
        public readonly float Seat;
        internal readonly float RightX, RightZ;

        public TramCabinInput(float speed, float station, float turn, float doors, int chimes,
                              float seat = 0, float rightX = 1, float rightZ = 0, bool returning = false)
        {
            Active = !float.IsNaN(station) && !float.IsInfinity(station);
            Returning = returning;
            Speed = speed > 0 && speed < 40 ? speed : 0;
            Station = station;
            Turn = turn > -1 && turn < 1 ? turn : 0;
            Doors = doors > 0 ? Math.Min(doors, 1) : 0;
            Chimes = chimes;
            Seat = seat > -7 && seat < 7 ? seat : 0;
            RightX = rightX >= -1.01f && rightX <= 1.01f ? Math.Clamp(rightX, -1, 1) : 0;
            RightZ = rightZ >= -1.01f && rightZ <= 1.01f ? Math.Clamp(rightZ, -1, 1) : 0;
        }

        // Project the camera's right axis into the coach's horizontal frame.
        internal TramCabinInput At(float headingS, float headingC, float rightX, float rightZ, bool? returning = null) =>
            Active ? new TramCabinInput(Speed, Station, Turn, Doors, Chimes, Seat,
                rightX * headingC - rightZ * headingS, rightX * headingS + rightZ * headingC, returning ?? Returning) : default;

        internal TramCabinInput WithChimes(int chimes) =>
            Active ? new TramCabinInput(Speed, Station, Turn, Doors, chimes, Seat, RightX, RightZ, Returning) : default;
    }

    /// <summary>
    /// Original procedural inside-the-car sound for a tram passenger, without
    /// recordings, sampled voices or speech: coach body resonance that rises
    /// with speed, light wheel clatter, a firmer wheel strike as each axle
    /// passes a way joint, a soft flange hiss and body groan in bends, and a
    /// two-tone stop-request chime. Additive: Mix adds into the buffer and
    /// never clears it. Audio thread only. No allocation after construction.
    /// All tunings are design values, not measurements of a real coach.
    /// </summary>
    internal sealed class TramCabinSound
    {
        /// <summary>Axle positions along the coach, from the trucks in src/tram.js (bogies ±3.35 m, axles ±0.76 m).</summary>
        public static readonly float[] Axles = { -4.11f, -2.59f, 2.59f, 4.11f };
        /// <summary>A station jump beyond this between blocks is a teleport, not travel.</summary>
        public const float MaxStep = 8;
        /// <summary>Chime tones in Hz and the gap from the first onset to the second, seconds.</summary>
        public const float ChimeHigh = 932.3f, ChimeLow = 698.5f, ChimeGap = .29f;
        /// <summary>Optional rail-joint spacing, metres. 0 (default) means welded rail: no periodic joints.</summary>
        public float JointSpacing { get; set; }

        struct Ring
        {
            float a1, a2, norm, y1, y2;

            public void Tune(float hz, float decaySeconds, float rate)
            {
                float w = 2 * MathF.PI * Math.Min(hz, .45f * rate) / rate;
                float r = MathF.Exp(-1 / (decaySeconds * rate));
                a1 = 2 * r * MathF.Cos(w);
                a2 = r * r;
                norm = MathF.Sin(w);
                y1 = y2 = 0;
            }

            public float Next(float x)
            {
                float y = a1 * y1 - a2 * y2 + norm * x;
                y2 = y1;
                y1 = y;
                return y;
            }

            public void Reset() { y1 = y2 = 0; }
        }

        struct Tone
        {
            public float Phase, Step, Level, Decay, Age;
            public int Delay;
        }

        readonly float rate, dt, grain, follow, strikeDecay, clatterDecay;
        readonly float[] outwardJoints, returnJoints;
        readonly float[] strike = new float[4];
        Ring wheelHigh, wheelLow, wheelBody, bodyA, bodyB, bodyC, flangeA, flangeB, groan;
        Tone high, low;
        float rumble, bend, lowpass, clatter, travel, idleLevel;
        float lastStation, lastSpeed, lastTurn;
        float stationFrom, speedFrom, turnFrom, blockStep;
        float seat, rightX, rightZ;
        int sample;
        TramCabinInput target;
        int lastChimes;
        uint seed = 0x6C8E9CF5u, strikeSeed = 0x1B873593u;
        bool primed, lastReturning;

        public TramCabinSound(int sampleRate, float[] wayJoints = null, float[] returnWayJoints = null)
        {
            rate = Math.Max(8000, sampleRate);
            dt = 1 / rate;
            grain = MathF.Sqrt(48000 / rate);
            follow = 1 - MathF.Exp(-dt / .12f);
            strikeDecay = MathF.Exp(-dt / .0016f);
            clatterDecay = MathF.Exp(-dt / .0009f);
            outwardJoints = wayJoints == null ? Array.Empty<float>() : (float[])wayJoints.Clone();
            returnJoints = returnWayJoints == null ? Array.Empty<float>() : (float[])returnWayJoints.Clone();
            Array.Sort(outwardJoints);
            Array.Sort(returnJoints);
            wheelHigh.Tune(1730, .010f, rate);
            wheelLow.Tune(610, .022f, rate);
            wheelBody.Tune(96, .060f, rate);
            bodyA.Tune(58, .35f, rate);
            bodyB.Tune(117, .22f, rate);
            bodyC.Tune(236, .12f, rate);
            flangeA.Tune(2350, .05f, rate);
            flangeB.Tune(3120, .04f, rate);
            groan.Tune(171, .25f, rate);
        }

        /// <summary>True when the coach is silent apart from the idle hum.</summary>
        public bool Quiet => !(rumble > 1e-4f) && !(bend > 1e-4f) && high.Level == 0 && low.Level == 0;

        /// <summary>Silence everything. The next Mix adopts the ride quietly.</summary>
        public void Reset()
        {
            Silence();
            primed = false;
        }

        void Silence()
        {
            wheelHigh.Reset(); wheelLow.Reset(); wheelBody.Reset();
            bodyA.Reset(); bodyB.Reset(); bodyC.Reset();
            flangeA.Reset(); flangeB.Reset(); groan.Reset();
            high = low = default;
            for (int i = 0; i < strike.Length; ++i) strike[i] = 0;
            rumble = bend = lowpass = clatter = travel = idleLevel = 0;
        }

        /// <summary>
        /// Add one block into an interleaved buffer: channel 0 left, 1 right,
        /// mono gets the average, extra channels untouched. gain is linear; 0
        /// or NaN mutes and clears. paused clears every voice and pending
        /// chime. A station jump over MaxStep or backwards over 0.5 m adopts
        /// the new place without wheel strikes.
        /// </summary>
        public void Mix(float[] data, int channels, in TramCabinInput input, float gain, bool paused)
        {
            if (data == null || channels < 1) return;
            MixInto(data, channels, input, gain, paused);
        }

        internal void MixInto(Span<float> data, int channels, in TramCabinInput input, float gain, bool paused)
        {
            int frames = data.Length / channels;
            if (frames == 0 || !Listen(frames, input, paused || !(gain > 0))) return;
            for (int j = 0; j < frames * channels; j += channels)
            {
                Next(out float l, out float r);
                if (channels == 1) data[j] += .5f * (l * gain + r * gain);
                else
                {
                    data[j] += l * gain;
                    data[j + 1] += r * gain;
                }
            }
        }

        // Prepare one callback's station interpolation, then mix sample by
        // sample with the drive mixer's live faders and limiter.
        internal bool Listen(int frames, in TramCabinInput input, bool muted, bool chime = true)
        {
            float jump = input.Station - lastStation;
            bool teleport = !(jump <= MaxStep && jump >= -.5f);
            if (muted || !input.Active || !primed || teleport || lastReturning != input.Returning)
            {
                Silence();
                lastStation = input.Station;
                lastSpeed = input.Speed;
                lastTurn = input.Turn;
                lastChimes = input.Chimes;
                lastReturning = input.Returning;
                seat = input.Seat;
                rightX = input.RightX;
                rightZ = input.RightZ;
                primed = !muted && input.Active;
                return false;
            }
            if (input.Chimes != lastChimes)
            {
                // A new press. Only the latest one sounds, once.
                if (chime)
                {
                    Start(ref high, ChimeHigh, .55f, 0);
                    Start(ref low, ChimeLow, .62f, (int)(ChimeGap * rate));
                }
                lastChimes = input.Chimes;
            }
            stationFrom = lastStation;
            speedFrom = lastSpeed;
            turnFrom = lastTurn;
            lastStation = input.Station;
            lastSpeed = input.Speed;
            lastTurn = input.Turn;
            target = input;
            blockStep = 1f / frames;
            sample = 0;
            return true;
        }

        internal void Next(out float l, out float r, float motorFloor = 0)
        {
            float prev = stationFrom + (lastStation - stationFrom) * (sample * blockStep);
            float t = ++sample * blockStep;
            float station = stationFrom + (lastStation - stationFrom) * t;
            float speed = speedFrom + (lastSpeed - speedFrom) * t;
            float turn = turnFrom + (lastTurn - turnFrom) * t;
            seat += follow * (target.Seat - seat);
            rightX += follow * (target.RightX - rightX);
            rightZ += follow * (target.RightZ - rightZ);
            l = r = 0;
            Wheels(prev, station, speed, ref l, ref r);
            Body(speed, target.Doors, ref l, ref r);
            Bend(speed, turn, ref l, ref r);
            float c = Chime(ref high) + Chime(ref low);
            l += c;
            r += c;
            // Shared with the actual coach outside. The nearer bogie has a
            // small bias in side views, using the eased seat and listen axes.
            float motor = .48f * motorFloor;
            float pan = seat * rightZ * .021f;
            l += motor * (1 - pan);
            r += motor * (1 + pan);
        }

        internal void CancelPendingChime()
        {
            // Let an already ringing note taper with the listener gate.
            if (low.Delay > 0) low = default;
        }

        void Start(ref Tone tone, float hz, float level, int delay)
        {
            tone.Phase = 0;
            tone.Step = 2 * MathF.PI * hz / rate;
            tone.Level = level;
            tone.Decay = MathF.Exp(-dt / .38f);
            tone.Age = 0;
            tone.Delay = delay;
        }

        float Chime(ref Tone tone)
        {
            if (tone.Level == 0) return 0;
            if (tone.Delay > 0) { tone.Delay--; return 0; }
            // 6 ms raised attack, then an exponential decay. A soft third
            // partial gives a struck-plate colour without a sampled bell.
            float attack = tone.Age < .006f ? tone.Age / .006f : 1;
            tone.Age += dt;
            float v = tone.Level * attack * (.11f * MathF.Sin(tone.Phase) + .018f * MathF.Sin(3.01f * tone.Phase));
            tone.Phase += tone.Step;
            if (tone.Phase > 2 * MathF.PI * 100) tone.Phase -= 2 * MathF.PI * 100;
            if (tone.Age > .006f) tone.Level *= tone.Decay;
            if (tone.Level < 1e-4f) tone.Level = 0;
            return v;
        }

        float Noise()
        {
            uint x = seed;
            x ^= x << 13;
            x ^= x >> 17;
            x ^= x << 5;
            seed = x;
            return (int)x * (1f / 2147483648f);
        }

        // Strikes draw from their own stream, so a strike never shifts the
        // clatter or body noise that follows it.
        float StrikeNoise()
        {
            uint x = strikeSeed;
            x ^= x << 13;
            x ^= x >> 17;
            x ^= x << 5;
            strikeSeed = x;
            return (int)x * (1f / 2147483648f);
        }

        void Wheels(float from, float to, float speed, ref float l, ref float r)
        {
            float pace = Math.Min(speed / 8f, 1);
            if (to != from)
            {
                var joints = target.Returning ? returnJoints : outwardJoints;
                for (int a = 0; a < Axles.Length; ++a)
                {
                    float p0 = from + Axles[a], p1 = to + Axles[a];
                    float lo = Math.Min(p0, p1), hi = Math.Max(p0, p1);
                    for (int j = 0; j < joints.Length; ++j)
                        if (joints[j] > lo && joints[j] <= hi) strike[a] = Math.Max(strike[a], .25f + .75f * pace);
                    if (JointSpacing > 1)
                    {
                        if (MathF.Floor(hi / JointSpacing) != MathF.Floor(lo / JointSpacing))
                            strike[a] = Math.Max(strike[a], .12f + .4f * pace);
                    }
                }
                // Light irregular clatter: on average one small tick per
                // 1.6 m of travel, from a seeded generator.
                travel += Math.Abs(to - from);
                if (travel > 1.6f * (.5f + .5f * (Noise() + 1)))
                {
                    travel = 0;
                    clatter = .1f + .1f * pace * Math.Abs(Noise());
                }
            }
            float hit = 0, pan = 0;
            for (int a = 0; a < Axles.Length; ++a)
            {
                if (strike[a] < 1e-5f) { strike[a] = 0; continue; }
                // Nearer axles are louder. When facing a side window, the
                // coach's front and rear lie on opposite sides of the listener.
                float d = Axles[a] - seat, near = 1 / MathF.Sqrt(1 + d * d / 4);
                float e = strike[a] * near * StrikeNoise() * grain;
                hit += e;
                pan += e * (.12f * rightX + .11f * d * near * rightZ);
                strike[a] *= strikeDecay;
            }
            float tick = clatter * Noise() * grain;
            clatter *= clatterDecay;
            float x = hit + .35f * tick;
            float v = .025f * wheelHigh.Next(x) + .045f * wheelLow.Next(x) + .06f * wheelBody.Next(x);
            l += v - pan * .02f;
            r += v + pan * .02f;
        }

        void Body(float speed, float doors, ref float l, ref float r)
        {
            // Rolling noise darkened by a one-pole low-pass whose corner rises
            // with speed, then three coach body modes. The idle floor is a
            // design value for the stopped car's air and electrics.
            float target = MathF.Pow(Math.Min(speed / 11.6f, 1), 1.3f);
            rumble += follow * (target - rumble);
            idleLevel += follow * ((doors > 0 ? .06f : .09f) - idleLevel);
            float corner = 140 + 900 * rumble;
            float k = 1 - MathF.Exp(-2 * MathF.PI * corner * dt);
            lowpass += k * (Noise() * grain - lowpass);
            float drive = lowpass * (rumble + idleLevel);
            float body = .0009f * bodyA.Next(drive) + .0011f * bodyB.Next(drive) + .0008f * bodyC.Next(drive);
            float air = .012f * rumble * Noise();
            l += body + air;
            r += body - air;
        }

        void Bend(float speed, float turn, ref float l, ref float r)
        {
            // Starts below a 120 m radius, full at 25 m, and needs motion.
            float sharp = Math.Clamp((Math.Abs(turn) - 1f / 120) / (1f / 25 - 1f / 120), 0, 1);
            float moving = Math.Clamp((speed - .3f) / 2.5f, 0, 1);
            float target = sharp * sharp * (3 - 2 * sharp) * moving;
            bend += follow * (target - bend);
            if (bend < 1e-5f) { bend = 0; return; }
            float n = Noise() * grain * bend;
            float hiss = .0022f * flangeA.Next(n) + .0015f * flangeB.Next(n * (.6f + .4f * Math.Abs(Noise())));
            float g = .00022f * groan.Next(n);
            // The flange works on the outer rail: left in a right-hand bend.
            float side = (turn > 0 ? -.35f : .35f) * rightX;
            l += hiss * (1 - side) + g;
            r += hiss * (1 + side) + g;
        }
    }
}
