using System;

namespace PragueDrive
{
    /// <summary>Which car's doors are heard.</summary>
    internal enum CarDoorBody : byte { Gt = 0, Crossover = 1, Saloon = 2 }

    /// <summary>
    /// The mechanical identity of one car's front doors: where they are heard,
    /// how far they swing, and how the handle, latch, hinge, check strap and
    /// panels ring. Every value is a design value, not a measurement of a real
    /// car. The GT entry repeats GtDoorSound's constants exactly, so the GT
    /// renders bit for bit as before.
    /// </summary>
    internal sealed class CarDoorVoicing
    {
        // Plan geometry, car frame, +X right, +Z forward.
        public float HingeX, HingeZ, EdgeX, EdgeZ, MaxAngle;
        // Resonators: frequency (Hz) and decay (s).
        public float ClickHighHz, ClickHighS, ClickLowHz, ClickLowS, MetalHz, MetalS, MetalLowHz, MetalLowS;
        public float BodyHz, BodyS, PanelHz, PanelS, HingeHz, HingeS, StrapHz, StrapS;
        // Envelope decays (s) and event timing (s).
        public float ClickDecay, TickDecay, FrictionGlide, UnlatchDelay, CatchGap;
        // Event strengths.
        public float UnlatchClack, FirstThump, FirstThumpS, FirstClack, CatchThumpS, CatchClack, DetentTick, FullTick;
        // Closing speed (openings per second) for a firm shut, softest shut, swing speed for full friction.
        public float FirmShut, SoftShut, FrictionSpeed;
        // Mix weights.
        public float MetalA, MetalB, BodyMix, PanelMix, PanelClack, HandleHigh, HandleLow;
        public float EdgeHandle, EdgeMetal, EdgeClack, EdgeClick, Creak, StrapMix;
        // Older-car extras; zero turns them off and keeps the noise sequence untouched.
        public float Squeak, SqueakHz, SqueakS, SqueakRate, Rattle, RattleHz, RattleS, RattleDecay;

        public static readonly CarDoorVoicing Gt = new CarDoorVoicing {
            HingeX = .87f, HingeZ = .881f, EdgeX = .039f, EdgeZ = -1.447f, MaxAngle = 60,
            ClickHighHz = 2160, ClickHighS = .0014f, ClickLowHz = 1090, ClickLowS = .0028f,
            MetalHz = 1320, MetalS = .0055f, MetalLowHz = 710, MetalLowS = .010f,
            BodyHz = 84, BodyS = .033f, PanelHz = 181, PanelS = .020f,
            HingeHz = 640, HingeS = .008f, StrapHz = 1020, StrapS = .006f,
            ClickDecay = .0012f, TickDecay = .0008f, FrictionGlide = .02f, UnlatchDelay = .028f, CatchGap = .034f,
            UnlatchClack = .7f, FirstThump = .34f, FirstThumpS = .006f, FirstClack = .44f, CatchThumpS = .012f,
            CatchClack = .82f, DetentTick = .5f, FullTick = .8f,
            FirmShut = 2.5f, SoftShut = .18f, FrictionSpeed = 1.5f,
            MetalA = .40f, MetalB = .58f, BodyMix = .60f, PanelMix = .22f, PanelClack = .012f,
            HandleHigh = .28f, HandleLow = .50f,
            EdgeHandle = .025f, EdgeMetal = .048f, EdgeClack = .003f, EdgeClick = .002f, Creak = .0012f, StrapMix = .02f,
        };

        // Modern crossover: heavier, well-damped door, short tight latch, quiet hinge.
        public static readonly CarDoorVoicing Crossover = new CarDoorVoicing {
            HingeX = DriveModel.CrossHingeX, HingeZ = DriveModel.CrossHingeZ, EdgeX = .018f, EdgeZ = -.92f, MaxAngle = 60,
            ClickHighHz = 2600, ClickHighS = .0010f, ClickLowHz = 1320, ClickLowS = .0022f,
            MetalHz = 1450, MetalS = .0040f, MetalLowHz = 820, MetalLowS = .007f,
            BodyHz = 72, BodyS = .042f, PanelHz = 158, PanelS = .016f,
            HingeHz = 700, HingeS = .006f, StrapHz = 1250, StrapS = .005f,
            ClickDecay = .0010f, TickDecay = .0007f, FrictionGlide = .03f, UnlatchDelay = .022f, CatchGap = .026f,
            UnlatchClack = .55f, FirstThump = .40f, FirstThumpS = .007f, FirstClack = .32f, CatchThumpS = .014f,
            CatchClack = .66f, DetentTick = .35f, FullTick = .6f,
            FirmShut = 2.8f, SoftShut = .18f, FrictionSpeed = 1.5f,
            MetalA = .40f, MetalB = .58f, BodyMix = .70f, PanelMix = .16f, PanelClack = .008f,
            HandleHigh = .34f, HandleLow = .42f,
            EdgeHandle = .022f, EdgeMetal = .036f, EdgeClack = .002f, EdgeClick = .002f, Creak = .0007f, StrapMix = .014f,
        };

        // Older family saloon: lighter door with a thin ringing skin, a chrome
        // push-button handle, a slow two-stage latch with separate clanks, a dry
        // hinge that squeaks at slow swings, a clunky check strap and a short
        // glass and trim rattle after a shut. Geometry from the #308 contract v3
        // (2cbda45): hinge (∓.81, .80), rear edge about 1.003 m behind it, 68°.
        public static readonly CarDoorVoicing Saloon = new CarDoorVoicing {
            HingeX = .81f, HingeZ = .80f, EdgeX = 0, EdgeZ = -1.003f, MaxAngle = 68,
            ClickHighHz = 1750, ClickHighS = .0018f, ClickLowHz = 860, ClickLowS = .0040f,
            MetalHz = 1180, MetalS = .009f, MetalLowHz = 560, MetalLowS = .016f,
            BodyHz = 118, BodyS = .020f, PanelHz = 236, PanelS = .045f,
            HingeHz = 520, HingeS = .012f, StrapHz = 760, StrapS = .010f,
            ClickDecay = .0016f, TickDecay = .0013f, FrictionGlide = .02f, UnlatchDelay = .040f, CatchGap = .062f,
            UnlatchClack = .85f, FirstThump = .30f, FirstThumpS = .007f, FirstClack = .60f, CatchThumpS = .014f,
            CatchClack = 1f, DetentTick = .75f, FullTick = 1f,
            FirmShut = 2.0f, SoftShut = .18f, FrictionSpeed = 1.2f,
            MetalA = .44f, MetalB = .62f, BodyMix = .46f, PanelMix = .34f, PanelClack = .02f,
            HandleHigh = .22f, HandleLow = .58f,
            EdgeHandle = .030f, EdgeMetal = .066f, EdgeClack = .004f, EdgeClick = .002f, Creak = .0018f, StrapMix = .032f,
            Squeak = .010f, SqueakHz = 1380, SqueakS = .025f, SqueakRate = 26,
            Rattle = .35f, RattleHz = 2900, RattleS = .006f, RattleDecay = .09f,
        };

        public static CarDoorVoicing For(CarDoorBody body) =>
            body == CarDoorBody.Saloon ? Saloon : body == CarDoorBody.Crossover ? Crossover : Gt;
    }

    /// <summary>Door listener for any of the three cars. GT and crossover are GtDoorListener.At unchanged.</summary>
    internal static class CarDoorListener
    {
        const float Range = 30f;

        public static GtDoorListener At(CarDoorBody body, float left, float right, float carX, float carZ, float carYaw,
            float listenerX, float listenerZ, float rightX, float rightZ)
        {
            if (body != CarDoorBody.Saloon)
                return GtDoorListener.At(left, right, carX, carZ, carYaw, listenerX, listenerZ, rightX, rightZ,
                    body == CarDoorBody.Crossover);
            var v = CarDoorVoicing.Saloon;
            left = GtDoorListener.Clamp(left);
            right = GtDoorListener.Clamp(right);
            float yaw = carYaw * MathF.PI / 180, s = MathF.Sin(yaw), c = MathF.Cos(yaw);
            if (!(Finite(carX) && Finite(carZ) && Finite(s) && Finite(c) && Finite(listenerX)
                && Finite(listenerZ) && Finite(rightX) && Finite(rightZ)))
                return new GtDoorListener(left, right, 0, 0, 0, 0, 0, 0, 0, 0, float.NaN, float.NaN);
            Hear(carX, carZ, s, c, listenerX, listenerZ, rightX, rightZ, -v.HingeX, v.HingeZ, out float lh, out float lhp);
            Hear(carX, carZ, s, c, listenerX, listenerZ, rightX, rightZ, v.HingeX, v.HingeZ, out float rh, out float rhp);
            Edge(v, false, left, out float lx, out float lz);
            Edge(v, true, right, out float rx, out float rz);
            Hear(carX, carZ, s, c, listenerX, listenerZ, rightX, rightZ, lx, lz, out float le, out float lep);
            Hear(carX, carZ, s, c, listenerX, listenerZ, rightX, rightZ, rx, rz, out float re, out float rep);
            return new GtDoorListener(left, right, lh, lhp, le, lep, rh, rhp, re, rep, listenerX, listenerZ);
        }

        /// <summary>Car-frame trailing edge of a door at this opening.</summary>
        public static void Edge(CarDoorVoicing v, bool right, float open, out float x, out float z)
        {
            float a = (right ? -v.MaxAngle : v.MaxAngle) * GtDoorListener.Clamp(open) * MathF.PI / 180;
            float c = MathF.Cos(a), s = MathF.Sin(a), side = right ? 1 : -1;
            float ex = side * v.EdgeX, ez = v.EdgeZ;
            x = side * v.HingeX + ex * c + ez * s;
            z = v.HingeZ - ex * s + ez * c;
        }

        // Same law as GtDoorListener's ear.
        static void Hear(float x, float z, float s, float c, float lx, float lz, float rx, float rz,
            float px, float pz, out float level, out float pan)
        {
            float dx = x + px * c + pz * s - lx, dz = z - px * s + pz * c - lz;
            float d2 = dx * dx + dz * dz;
            level = pan = 0;
            if (!(d2 < Range * Range)) return;
            float edge = 1 - d2 / (Range * Range);
            level = edge * edge / MathF.Sqrt(1 + d2 / 4);
            pan = .8f * Math.Clamp((dx * rx + dz * rz) / MathF.Sqrt(.09f + d2), -1, 1);
        }

        static bool Finite(float v) => !float.IsNaN(v) && !float.IsInfinity(v);
    }

    /// <summary>
    /// GtDoorSound generalised to three voicings. Same events and envelopes;
    /// the voicing sets the timbre and timing. A change of car is applied only
    /// once every voice is quiet (at once when the doors are silent), so a swap
    /// never cuts a ringing latch. No allocation after construction.
    /// </summary>
    internal sealed class CarDoorSound
    {
        public const float Unlatch = GtDoorSound.Unlatch, Shut = GtDoorSound.Shut, Arm = GtDoorSound.Arm;
        public const float Detent = GtDoorSound.Detent, Full = GtDoorSound.Full, Rearm = GtDoorSound.Rearm;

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

            public bool Quiet => Math.Abs(y1) < 1e-5f && Math.Abs(y2) < 1e-5f;
            public void Reset() { y1 = y2 = 0; }
        }

        struct Door
        {
            public float Open, Speed, Since, Peak, ClosingSpeed, ClosingInterval;
            public uint Seed;
            public bool Latched, Armed, PastDetent, PastFull;
            public int UntilUnlatch, UntilCatch;
            public float CatchStrength;
            public float Click, Clack, Thump, ThumpAge, ThumpLength, Tick, Friction;
            public float Phase, Stick, Shake;
            public Ring ClickHigh, ClickLow, Metal, MetalLow, Body, Panel, Hinge, Strap, Squeal, Glass;

            public bool Quiet => Click < 1e-6f && Clack < 1e-6f && ThumpLength == 0 && Tick < 1e-6f
                && Friction < 1e-6f && UntilUnlatch < 0 && UntilCatch < 0 && Stick < 1e-6f && Shake < 1e-6f
                && ClickHigh.Quiet && ClickLow.Quiet && Metal.Quiet && MetalLow.Quiet
                && Body.Quiet && Panel.Quiet && Hinge.Quiet && Strap.Quiet && Squeal.Quiet && Glass.Quiet;

            public void Adopt(float open)
            {
                Open = open;
                Latched = open < Unlatch;
                Armed = !Latched && open >= Arm;
                PastDetent = open >= Detent;
                PastFull = open >= Full;
                Speed = Since = ClosingSpeed = ClosingInterval = 0;
                Peak = open;
            }

            public void Silence()
            {
                Click = Clack = Thump = ThumpAge = ThumpLength = Tick = Friction = CatchStrength = 0;
                Phase = Stick = Shake = 0;
                UntilUnlatch = UntilCatch = -1;
                ClickHigh.Reset();
                ClickLow.Reset();
                Metal.Reset();
                MetalLow.Reset();
                Body.Reset();
                Panel.Reset();
                Hinge.Reset();
                Strap.Reset();
                Squeal.Reset();
                Glass.Reset();
            }
        }

        readonly float rate, dt, follow, grain, unitRate;
        float glide, clickDecay, tickDecay, stickDecay, shakeDecay;
        int unlatchDelay, catchGap;
        CarDoorVoicing v;
        CarDoorBody body, pending;
        bool primed, active;
        float lastX, lastZ;
        float levelLH, panLH, levelLE, panLE, levelRH, panRH, levelRE, panRE;
        Door left, right;

        public CarDoorSound(int sampleRate, CarDoorBody initial = CarDoorBody.Gt)
        {
            rate = Math.Max(8000, sampleRate);
            dt = 1 / rate;
            follow = 1 - MathF.Exp(-dt / .03f);
            grain = MathF.Sqrt(48000 / rate);
            unitRate = 48000 / rate;
            body = pending = initial;
            Apply(initial);
        }

        /// <summary>The voicing in use. Changes to a requested car once the doors are quiet.</summary>
        public CarDoorBody Body => body;
        public bool Sounding => active;

        void Apply(CarDoorBody b)
        {
            body = b;
            v = CarDoorVoicing.For(b);
            glide = 1 - MathF.Exp(-dt / v.FrictionGlide);
            clickDecay = MathF.Exp(-dt / v.ClickDecay);
            tickDecay = MathF.Exp(-dt / v.TickDecay);
            stickDecay = MathF.Exp(-dt / .002f);
            shakeDecay = v.RattleDecay > 0 ? MathF.Exp(-dt / v.RattleDecay) : 0;
            unlatchDelay = (int)(v.UnlatchDelay * rate);
            catchGap = (int)(v.CatchGap * rate);
            Tune(ref left);
            Tune(ref right);
            left.Silence();
            right.Silence();
        }

        void Tune(ref Door d)
        {
            d.Seed = 0x2545F491u;
            d.ClickHigh.Tune(v.ClickHighHz, v.ClickHighS, rate);
            d.ClickLow.Tune(v.ClickLowHz, v.ClickLowS, rate);
            d.Metal.Tune(v.MetalHz, v.MetalS, rate);
            d.MetalLow.Tune(v.MetalLowHz, v.MetalLowS, rate);
            d.Body.Tune(v.BodyHz, v.BodyS, rate);
            d.Panel.Tune(v.PanelHz, v.PanelS, rate);
            d.Hinge.Tune(v.HingeHz, v.HingeS, rate);
            d.Strap.Tune(v.StrapHz, v.StrapS, rate);
            d.Squeal.Tune(v.Squeak > 0 ? v.SqueakHz : 1000, v.Squeak > 0 ? v.SqueakS : .01f, rate);
            d.Glass.Tune(v.Rattle > 0 ? v.RattleHz : 1000, v.Rattle > 0 ? v.RattleS : .01f, rate);
        }

        /// <summary>Silence every voice. The next Mix adopts the door state quietly.</summary>
        public void Reset()
        {
            left.Silence();
            right.Silence();
            primed = active = false;
            if (pending != body) Apply(pending);
        }

        public void Mix(float[] data, int channels, in GtDoorListener at, CarDoorBody car, float gain, float cabin, bool paused)
        {
            if (data == null || channels < 1) return;
            MixInto(data, channels, at, car, gain, cabin, paused);
        }

        /// <summary>As GtDoorSound.MixInto, for the car given.</summary>
        internal void MixInto(Span<float> data, int channels, in GtDoorListener at, CarDoorBody car, float gain, float cabin, bool paused)
        {
            pending = car;
            if (pending != body && !active) Apply(pending);
            int frames = data.Length / channels;
            if (frames == 0) return;
            float dxl = at.X - lastX, dzl = at.Z - lastZ;
            bool travelled = !(dxl * dxl + dzl * dzl <= 64);
            if (paused || !(gain > 0) || float.IsNaN(at.X) || !primed || travelled)
            {
                left.Silence();
                right.Silence();
                if (pending != body) Apply(pending);
                left.Adopt(at.Left);
                right.Adopt(at.Right);
                active = false;
                primed = !paused && !float.IsNaN(at.X);
                lastX = at.X;
                lastZ = at.Z;
                levelLH = at.LeftHinge; panLH = at.LeftHingePan;
                levelLE = at.LeftEdge; panLE = at.LeftEdgePan;
                levelRH = at.RightHinge; panRH = at.RightHingePan;
                levelRE = at.RightEdge; panRE = at.RightEdgePan;
                return;
            }
            lastX = at.X;
            lastZ = at.Z;
            cabin = cabin > 0 ? Math.Min(cabin, 1) : 0;
            float block = frames * dt;
            float startL = left.Open, startR = right.Open;
            float targetL = GtDoorListener.Clamp(at.Left), targetR = GtDoorListener.Clamp(at.Right);
            Measure(ref left, targetL, block);
            Measure(ref right, targetR, block);
            bool any = active || targetL != startL || targetR != startR || left.Friction > 1e-6f || right.Friction > 1e-6f;
            if (!any)
            {
                Glide(at, frames);
                return;
            }
            float bright = 1 - .62f * cabin, heavy = 1 + .35f * cabin, narrow = 1 - .5f * cabin;
            float invFrames = 1f / frames;
            for (int i = 0; i < frames; ++i)
            {
                float t = (i + 1) * invFrames;
                levelLH += follow * (at.LeftHinge - levelLH); panLH += follow * (at.LeftHingePan - panLH);
                levelLE += follow * (at.LeftEdge - levelLE); panLE += follow * (at.LeftEdgePan - panLE);
                levelRH += follow * (at.RightHinge - levelRH); panRH += follow * (at.RightHingePan - panRH);
                levelRE += follow * (at.RightEdge - levelRE); panRE += follow * (at.RightEdgePan - panRE);
                Voice(ref left, startL + (targetL - startL) * t, bright, heavy, out float lHinge, out float lEdge);
                Voice(ref right, startR + (targetR - startR) * t, bright, heavy, out float rHinge, out float rEdge);
                float l = 0, r = 0;
                Place(lHinge * levelLH, panLH * narrow, ref l, ref r);
                Place(lEdge * levelLE, panLE * narrow, ref l, ref r);
                Place(rHinge * levelRH, panRH * narrow, ref l, ref r);
                Place(rEdge * levelRE, panRE * narrow, ref l, ref r);
                l *= gain;
                r *= gain;
                int k = i * channels;
                if (channels == 1) data[k] += .5f * (l + r);
                else
                {
                    data[k] += l;
                    data[k + 1] += r;
                }
            }
            left.Open = targetL;
            right.Open = targetR;
            active = !left.Quiet || !right.Quiet;
            if (!active)
            {
                left.Silence();
                right.Silence();
                if (pending != body)
                {
                    Apply(pending);
                    left.Adopt(targetL);
                    right.Adopt(targetR);
                }
            }
        }

        void Glide(in GtDoorListener at, int frames)
        {
            float k = 1 - MathF.Pow(1 - follow, frames);
            levelLH += k * (at.LeftHinge - levelLH); panLH += k * (at.LeftHingePan - panLH);
            levelLE += k * (at.LeftEdge - levelLE); panLE += k * (at.LeftEdgePan - panLE);
            levelRH += k * (at.RightHinge - levelRH); panRH += k * (at.RightHingePan - panRH);
            levelRE += k * (at.RightEdge - levelRE); panRE += k * (at.RightEdgePan - panRE);
        }

        static void Measure(ref Door d, float target, float block)
        {
            const float stillTime = .05f;
            float maxCloseGap = Math.Max(.13f, block);
            float closeWindow = Math.Clamp(d.ClosingInterval + 1.5f * block, stillTime, maxCloseGap);
            d.Since = Math.Min(d.Since + block, maxCloseGap + block);
            if (target != d.Open)
            {
                float change = target - d.Open;
                d.Speed = change / Math.Max(Math.Min(d.Since, stillTime), block);
                if (change > 0) d.ClosingSpeed = d.ClosingInterval = 0;
                else
                {
                    bool continuing = d.ClosingSpeed > 0 && d.Since <= closeWindow;
                    float measured = continuing ? -change / d.Since : -d.Speed;
                    if (!continuing) d.ClosingSpeed = measured;
                    else if (target <= Shut) d.ClosingSpeed = Math.Max(d.ClosingSpeed, measured);
                    else d.ClosingSpeed += Math.Min(d.Since / .045f, 1) * (measured - d.ClosingSpeed);
                    d.ClosingInterval = Math.Min(d.Since, maxCloseGap);
                }
                d.Since = 0;
            }
            else
            {
                if (d.Since >= stillTime) d.Speed = 0;
                if (d.Since > closeWindow) d.ClosingSpeed = 0;
            }
        }

        static void Place(float v, float pan, ref float l, ref float r)
        {
            l += v * (1 - pan);
            r += v * (1 + pan);
        }

        static float Noise(ref Door d)
        {
            uint x = d.Seed;
            x ^= x << 13;
            x ^= x >> 17;
            x ^= x << 5;
            d.Seed = x;
            return (int)x * (1f / 2147483648f);
        }

        void Voice(ref Door d, float open, float bright, float heavy, out float hinge, out float edge)
        {
            if (d.Latched && open > Unlatch)
            {
                d.Latched = false;
                d.Armed = false;
                d.Peak = open;
                d.Click = 1;
                d.UntilUnlatch = unlatchDelay;
            }
            else if (!d.Latched)
            {
                if (open > d.Peak) d.Peak = open;
                if (!d.Armed && open >= Arm) d.Armed = true;
                if (open <= Shut)
                {
                    d.Latched = true;
                    if (d.Armed)
                    {
                        float s = Math.Clamp(d.ClosingSpeed / v.FirmShut, v.SoftShut, 1);
                        d.CatchStrength = s;
                        Thump(ref d, v.FirstThump * s, v.FirstThumpS);
                        d.Clack = v.FirstClack * s;
                        d.UntilCatch = catchGap;
                    }
                    d.Armed = false;
                    d.UntilUnlatch = -1;
                }
            }
            if (!d.PastDetent && open >= Detent && d.Speed > 0) { d.PastDetent = true; d.Tick = v.DetentTick; }
            else if (d.PastDetent && open < Detent - Rearm) d.PastDetent = false;
            if (!d.PastFull && open >= Full && d.Speed > 0) { d.PastFull = true; d.Tick = v.FullTick; }
            else if (d.PastFull && open < Full - Rearm) d.PastFull = false;

            if (d.UntilUnlatch >= 0 && d.UntilUnlatch-- == 0) d.Clack = v.UnlatchClack;
            if (d.UntilCatch >= 0 && d.UntilCatch-- == 0)
            {
                Thump(ref d, d.CatchStrength, v.CatchThumpS);
                d.Clack = Math.Max(d.Clack, v.CatchClack * d.CatchStrength);
                if (v.Rattle > 0) d.Shake = v.Rattle * d.CatchStrength;
            }

            float n = Noise(ref d);
            float click = d.Click * n * grain;
            d.Click *= clickDecay;
            float clack = d.Clack * Noise(ref d) * grain;
            d.Clack *= clickDecay;
            float push = 0;
            if (d.ThumpLength > 0)
            {
                float p = d.ThumpAge / d.ThumpLength;
                push = d.Thump * .5f * (1 - MathF.Cos(2 * MathF.PI * p)) * dt / d.ThumpLength;
                d.ThumpAge += dt;
                if (d.ThumpAge >= d.ThumpLength) d.Thump = d.ThumpAge = d.ThumpLength = 0;
            }
            float tick = d.Tick * n * grain;
            d.Tick *= tickDecay;
            float target = Math.Min(1, Math.Abs(d.Speed) / v.FrictionSpeed);
            if (d.Latched) target = 0;
            d.Friction += glide * (target - d.Friction);
            if (target == 0 && d.Friction < 1e-4f) d.Friction = 0;

            float metal = v.MetalA * d.Metal.Next(clack) + v.MetalB * d.MetalLow.Next(clack);
            float body = v.BodyMix * d.Body.Next(push);
            float panel = v.PanelMix * d.Panel.Next(push + v.PanelClack * clack);
            float handle = v.HandleHigh * d.ClickHigh.Next(click) + v.HandleLow * d.ClickLow.Next(click);
            edge = bright * (v.EdgeHandle * handle + v.EdgeMetal * metal + v.EdgeClack * clack + v.EdgeClick * click + panel) + heavy * body;
            float creak = d.Hinge.Next(n * grain * d.Friction * (.7f + .3f * MathF.Abs(Noise(ref d))));
            hinge = bright * (v.Creak * creak + v.StrapMix * d.Strap.Next(tick));

            if (v.Squeak > 0)
            {
                // Stick-slip: the dry pin catches and lets go at a rate that
                // rises with slow swing speed and fades out at a brisk swing.
                float sp = Math.Abs(d.Speed);
                float drive = d.Latched ? 0 : d.Friction * Math.Clamp(1.6f - sp, 0, 1);
                if (drive > 0)
                {
                    d.Phase += dt * v.SqueakRate * (.4f + sp);
                    if (d.Phase >= 1) { d.Phase -= 1; d.Stick = drive; }
                }
                float slip = unitRate * d.Stick * (1 + .25f * Noise(ref d));
                d.Stick *= stickDecay;
                if (d.Stick < 1e-5f) d.Stick = 0;
                hinge += bright * v.Squeak * d.Squeal.Next(slip);
            }
            if (v.Rattle > 0)
            {
                // Loose glass and trim chatter after the final catch: about
                // 450 random taps a second, each a unit impulse into the ring.
                float rn = .5f + .5f * Noise(ref d);
                float hit = rn < 450 * dt ? d.Shake : 0;
                d.Shake *= shakeDecay;
                if (d.Shake < 1e-4f) d.Shake = 0;
                edge += bright * .01f * d.Glass.Next(hit);
            }
        }

        static void Thump(ref Door d, float strength, float seconds)
        {
            d.Thump = strength;
            d.ThumpAge = 0;
            d.ThumpLength = seconds;
        }
    }
}
