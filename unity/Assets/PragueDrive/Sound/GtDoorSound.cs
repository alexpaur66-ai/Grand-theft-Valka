using System;

namespace PragueDrive
{
    /// <summary>
    /// Where the listener hears the GT's two doors. Build it on the game thread
    /// from the normalized door openings and the car pose, and pass it to the
    /// audio thread by value. Each door is heard at two points: the hinge at
    /// the foot of the A-pillar and the trailing edge, where the handle and
    /// latch are. The trailing edge follows the door as it swings.
    /// </summary>
    internal readonly struct GtDoorListener
    {
        // Car frame, Unity metres, +X right, +Z forward. The hinge matches
        // GtDoorSwing (HingeX .87, HingeZ .881, 60 degrees). The trailing edge is
        // the latch end of the shut door, about x ±.909, z -.566, here relative
        // to the hinge. Range is a design value.
        const float HingeX = .87f, HingeZ = .881f, MaxAngle = 60, EdgeX = .039f, EdgeZ = -1.447f;
        const float Range = 30f;

        /// <summary>Normalized openings, 0 shut to 1 at 60 degrees.</summary>
        public readonly float Left, Right;
        /// <summary>Level and pan (-1 left, +1 right) at each door's hinge and trailing edge.</summary>
        public readonly float LeftHinge, LeftHingePan, LeftEdge, LeftEdgePan;
        public readonly float RightHinge, RightHingePan, RightEdge, RightEdgePan;
        /// <summary>Listener position, used to detect travel.</summary>
        public readonly float X, Z;

        internal GtDoorListener(float left, float right, float lh, float lhp, float le, float lep,
            float rh, float rhp, float re, float rep, float x, float z)
        {
            Left = left;
            Right = right;
            LeftHinge = lh;
            LeftHingePan = lhp;
            LeftEdge = le;
            LeftEdgePan = lep;
            RightHinge = rh;
            RightHingePan = rhp;
            RightEdge = re;
            RightEdgePan = rep;
            X = x;
            Z = z;
        }

        public static float Clamp(float open) => open > 0 ? Math.Min(open, 1) : 0;

        /// <summary>
        /// left, right: GtView.DoorOpen(false) and DoorOpen(true).
        /// carX, carZ, carYaw: DriveModel.X, Z and Yaw in degrees (Unity Euler).
        /// listener and rightX/Z: the AudioListener position and right vector,
        /// as already passed to DriveFrame.SetDistrict.
        /// </summary>
        public static GtDoorListener At(float left, float right, float carX, float carZ, float carYaw,
            float listenerX, float listenerZ, float rightX, float rightZ, bool crossover = false)
        {
            left = Clamp(left);
            right = Clamp(right);
            float yaw = carYaw * MathF.PI / 180, s = MathF.Sin(yaw), c = MathF.Cos(yaw);
            if (!(Finite(carX) && Finite(carZ) && Finite(s) && Finite(c) && Finite(listenerX)
                && Finite(listenerZ) && Finite(rightX) && Finite(rightZ)))
                return new GtDoorListener(left, right, 0, 0, 0, 0, 0, 0, 0, 0, float.NaN, float.NaN);
            var h = new Ear(carX, carZ, s, c, listenerX, listenerZ, rightX, rightZ);
            float hx = crossover ? DriveModel.CrossHingeX : HingeX;
            float hz = crossover ? DriveModel.CrossHingeZ : HingeZ;
            h.Hear(-hx, hz, out float lh, out float lhp);
            h.Hear(hx, hz, out float rh, out float rhp);
            Edge(false, left, out float lx, out float lz, crossover);
            Edge(true, right, out float rx, out float rz, crossover);
            h.Hear(lx, lz, out float le, out float lep);
            h.Hear(rx, rz, out float re, out float rep);
            return new GtDoorListener(left, right, lh, lhp, le, lep, rh, rhp, re, rep, listenerX, listenerZ);
        }

        /// <summary>Car-frame trailing edge of a door at this opening.</summary>
        public static void Edge(bool right, float open, out float x, out float z, bool crossover = false)
        {
            float a = (right ? -MaxAngle : MaxAngle) * Clamp(open) * MathF.PI / 180;
            float c = MathF.Cos(a), s = MathF.Sin(a), side = right ? 1 : -1;
            // The shorter crossover's latch is at the trailing seam, below the pane.
            float ex = side * (crossover ? .018f : EdgeX), ez = crossover ? -.92f : EdgeZ;
            x = side * (crossover ? DriveModel.CrossHingeX : HingeX) + ex * c + ez * s;
            z = (crossover ? DriveModel.CrossHingeZ : HingeZ) - ex * s + ez * c;
        }

        readonly struct Ear
        {
            readonly float x, z, s, c, lx, lz, rx, rz;

            public Ear(float x, float z, float s, float c, float lx, float lz, float rx, float rz)
            {
                this.x = x;
                this.z = z;
                this.s = s;
                this.c = c;
                this.lx = lx;
                this.lz = lz;
                this.rx = rx;
                this.rz = rz;
            }

            // Car right is (c, -s) in the world, forward is (s, c).
            public void Hear(float px, float pz, out float level, out float pan)
            {
                float dx = x + px * c + pz * s - lx, dz = z - px * s + pz * c - lz;
                float d2 = dx * dx + dz * dz;
                level = pan = 0;
                if (!(d2 < Range * Range)) return;
                float edge = 1 - d2 / (Range * Range);
                level = edge * edge / MathF.Sqrt(1 + d2 / 4);
                pan = .8f * Math.Clamp((dx * rx + dz * rz) / MathF.Sqrt(.09f + d2), -1, 1);
            }
        }

        static bool Finite(float v) => !float.IsNaN(v) && !float.IsInfinity(v);
    }

    /// <summary>
    /// Original procedural sounds for the GT's doors, without recorded
    /// samples: a handle click and unlatch as a shut door starts to open, a
    /// dry hinge while it swings, a check-strap detent at half and full
    /// opening, and a cushioned two-part latch (first catch, then the full
    /// catch against the seal) when it shuts. Every event comes from the
    /// normalized openings alone, so it follows GtView.SetDoor exactly. A door
    /// that is held still never re-triggers. Render on the audio thread. No
    /// allocation after construction.
    /// </summary>
    internal sealed class GtDoorSound
    {
        // Thresholds on the normalized opening. A door unlatches once it moves
        // past Unlatch, and must have opened past Arm before it latches again.
        public const float Unlatch = .004f, Shut = .0005f, Arm = .02f, Detent = .5f, Full = .995f, Rearm = .08f;
        /// <summary>Time from the first catch to the full catch.</summary>
        public const float CatchGap = .034f, UnlatchDelay = .028f;

        // Two-pole resonator: impulse response r^n sin((n+1)w), scaled to unit peak.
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

        // One door's mechanism and voices.
        struct Door
        {
            public float Open, Speed, Since, Peak, ClosingSpeed, ClosingInterval;
            // Each door has its own noise, so the two sides mirror exactly.
            public uint Seed;
            public bool Latched, Armed, PastDetent, PastFull;
            // Pending events, in samples from now. -1 when idle.
            public int UntilUnlatch, UntilCatch;
            public float CatchStrength;
            // Excitation envelopes.
            public float Click, Clack, Thump, ThumpAge, ThumpLength, Tick, Friction;
            public Ring ClickHigh, ClickLow, Metal, MetalLow, Body, Panel, Hinge, Strap;

            public bool Quiet => Click < 1e-6f && Clack < 1e-6f && ThumpLength == 0 && Tick < 1e-6f
                && Friction < 1e-6f && UntilUnlatch < 0 && UntilCatch < 0
                && ClickHigh.Quiet && ClickLow.Quiet && Metal.Quiet && MetalLow.Quiet
                && Body.Quiet && Panel.Quiet && Hinge.Quiet && Strap.Quiet;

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
                UntilUnlatch = UntilCatch = -1;
                ClickHigh.Reset();
                ClickLow.Reset();
                Metal.Reset();
                MetalLow.Reset();
                Body.Reset();
                Panel.Reset();
                Hinge.Reset();
                Strap.Reset();
            }
        }

        readonly float rate, dt, glide, follow, clickDecay, tickDecay, grain;
        readonly int unlatchDelay, catchGap;
        bool primed, active;
        float lastX, lastZ;
        float levelLH, panLH, levelLE, panLE, levelRH, panRH, levelRE, panRE;
        Door left, right;

        public GtDoorSound(int sampleRate)
        {
            rate = Math.Max(8000, sampleRate);
            dt = 1 / rate;
            glide = 1 - MathF.Exp(-dt / .02f);
            follow = 1 - MathF.Exp(-dt / .03f);
            clickDecay = MathF.Exp(-dt / .0012f);
            tickDecay = MathF.Exp(-dt / .0008f);
            // Noise into a resonator gains energy with the sample count.
            grain = MathF.Sqrt(48000 / rate);
            unlatchDelay = (int)(UnlatchDelay * rate);
            catchGap = (int)(CatchGap * rate);
            Tune(ref left);
            Tune(ref right);
            left.Silence();
            right.Silence();
        }

        void Tune(ref Door d)
        {
            d.Seed = 0x2545F491u;
            d.ClickHigh.Tune(2160, .0014f, rate);
            d.ClickLow.Tune(1090, .0028f, rate);
            d.Metal.Tune(1320, .0055f, rate);
            d.MetalLow.Tune(710, .010f, rate);
            d.Body.Tune(84, .033f, rate);
            d.Panel.Tune(181, .020f, rate);
            d.Hinge.Tune(640, .008f, rate);
            d.Strap.Tune(1020, .006f, rate);
        }

        /// <summary>True while any voice is sounding or an event is pending.</summary>
        public bool Sounding => active;

        /// <summary>Silence every voice. The next Mix adopts the door state quietly.</summary>
        public void Reset()
        {
            left.Silence();
            right.Silence();
            primed = active = false;
        }

        /// <summary>
        /// Add one block of door sound into an interleaved buffer: channel 0
        /// left, 1 right, mono gets the average, extra channels are untouched.
        /// gain is linear; 0 or NaN mutes and clears. cabin 0 to 1 dulls the
        /// clicks and keeps more of the body thump, as heard from the seat.
        /// A paused game, an invalid pose or a jump of the listener over 8 m
        /// clears the voices and adopts the doors as they are.
        /// </summary>
        public void Mix(float[] data, int channels, in GtDoorListener at, float gain, float cabin, bool paused)
        {
            if (data == null || channels < 1) return;
            MixInto(data, channels, at, gain, cabin, paused);
        }

        internal void MixInto(Span<float> data, int channels, in GtDoorListener at, float gain, float cabin, bool paused)
        {
            int frames = data.Length / channels;
            if (frames == 0) return;
            float dxl = at.X - lastX, dzl = at.Z - lastZ;
            bool travelled = !(dxl * dxl + dzl * dzl <= 64);
            if (paused || !(gain > 0) || float.IsNaN(at.X) || !primed || travelled)
            {
                left.Silence();
                right.Silence();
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
                // Doors held still and nothing ringing: track levels and return.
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

        // Use the time between input changes while the door is moving.
        // Beyond the stillness window, a hold isn't part of the next swing.
        static void Measure(ref Door d, float target, float block)
        {
            const float stillTime = .05f;
            // A 10 Hz publisher can wait 100 ms between updates without stopping.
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
                    // The last update may be clipped to zero before its full
                    // travel. Keep the recent closing pace through that catch.
                    if (!continuing) d.ClosingSpeed = measured;
                    else if (target <= Shut) d.ClosingSpeed = Math.Max(d.ClosingSpeed, measured);
                    // Audio blocks can observe different numbers of game frames.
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
            // Events, at the sample where the interpolated opening crosses.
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
                        // A closing speed of 2.5 openings per second, about
                        // 150 degrees per second at the trailing edge, is a firm shut.
                        float s = Math.Clamp(d.ClosingSpeed / 2.5f, .18f, 1);
                        d.CatchStrength = s;
                        Thump(ref d, .34f * s, .006f);
                        d.Clack = .44f * s;
                        d.UntilCatch = catchGap;
                    }
                    d.Armed = false;
                    d.UntilUnlatch = -1;
                }
            }
            if (!d.PastDetent && open >= Detent && d.Speed > 0) { d.PastDetent = true; d.Tick = .5f; }
            else if (d.PastDetent && open < Detent - Rearm) d.PastDetent = false;
            if (!d.PastFull && open >= Full && d.Speed > 0) { d.PastFull = true; d.Tick = .8f; }
            else if (d.PastFull && open < Full - Rearm) d.PastFull = false;

            if (d.UntilUnlatch >= 0 && d.UntilUnlatch-- == 0) d.Clack = .7f;
            if (d.UntilCatch >= 0 && d.UntilCatch-- == 0)
            {
                Thump(ref d, d.CatchStrength, .012f);
                d.Clack = Math.Max(d.Clack, .82f * d.CatchStrength);
            }

            float n = Noise(ref d);
            // Handle: a short plastic-on-metal click.
            float click = d.Click * n * grain;
            d.Click *= clickDecay;
            // Latch tongue: a heavier metallic clack.
            float clack = d.Clack * Noise(ref d) * grain;
            d.Clack *= clickDecay;
            // Seal-cushioned thump: a raised-cosine push, no sharp edge.
            float push = 0;
            if (d.ThumpLength > 0)
            {
                float p = d.ThumpAge / d.ThumpLength;
                push = d.Thump * .5f * (1 - MathF.Cos(2 * MathF.PI * p)) * dt / d.ThumpLength;
                d.ThumpAge += dt;
                if (d.ThumpAge >= d.ThumpLength) d.Thump = d.ThumpAge = d.ThumpLength = 0;
            }
            // Check strap detent tick.
            float tick = d.Tick * n * grain;
            d.Tick *= tickDecay;
            // Hinge: dry friction that follows the swing speed.
            float target = Math.Min(1, Math.Abs(d.Speed) / 1.5f);
            if (d.Latched) target = 0;
            d.Friction += glide * (target - d.Friction);
            if (target == 0 && d.Friction < 1e-4f) d.Friction = 0;

            float metal = .40f * d.Metal.Next(clack) + .58f * d.MetalLow.Next(clack);
            float body = .60f * d.Body.Next(push);
            float panel = .22f * d.Panel.Next(push + .012f * clack);
            float handle = .28f * d.ClickHigh.Next(click) + .50f * d.ClickLow.Next(click);
            edge = bright * (.025f * handle + .048f * metal + .003f * clack + .002f * click + panel) + heavy * body;
            float creak = d.Hinge.Next(n * grain * d.Friction * (.7f + .3f * MathF.Abs(Noise(ref d))));
            hinge = bright * (.0012f * creak + .02f * d.Strap.Next(tick));
        }

        static void Thump(ref Door d, float strength, float seconds)
        {
            d.Thump = strength;
            d.ThumpAge = 0;
            d.ThumpLength = seconds;
        }
    }
}
