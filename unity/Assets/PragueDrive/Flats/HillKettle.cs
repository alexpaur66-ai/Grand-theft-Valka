using System;
using System.Numerics;

namespace PragueDrive
{
    /// <summary>
    /// The garden flat's breakfast kettle (tasks 497-499): an electric jug on
    /// the pantry counter of the Na Konvářce flat. Owns E near its switch,
    /// heats the water, clicks itself off at the boil and cools again. Gives
    /// the steam strength, the rocker pose, the indicator and a heating
    /// rumble level, and synthesises its clicks and a short simmer loop.
    /// Plain C#: no Unity types, no allocation after construction.
    /// Geometry constants come from Tools/Flats/HillBreakfast/kettle.py.
    /// </summary>
    internal sealed class HillKettle
    {
        internal enum Cue : byte { None, On, Off, Boiled }

        // Local frame of the Hill plan (+Z into the room), metres.
        internal const float UseX = -1.147f, UseZ = 6.287f, Reach = .85f;
        internal const float SwitchY = .986f, HingeY = .980f, HingeZ = 6.287f, SwitchDegrees = 14f;
        internal const float SteamX = -1.135f, SteamY = 1.137f, SteamZ = 6.530f;
        // Design values, not measurements: a game-time boil of 40 s from
        // 18 °C, Newtonian cooling with a 300 s time constant.
        internal const float Room = 18f, Boil = 100f, BoilSeconds = 40f, CoolTau = 300f;

        internal bool On { get; private set; }
        internal float Water { get; private set; } = Room;
        internal float Steam { get; private set; }
        internal float Simmer { get; private set; }
        internal float Rocker { get; private set; }
        Cue pending;

        internal static bool Applies(FlatPlan plan) => plan != null && plan.Key == "Hill";

        /// <summary>True when the switch is the nearest interaction within reach.</summary>
        internal bool Owns(FlatPlan plan)
        {
            if (!Applies(plan) || !plan.Walker.Active || plan.Walker.GroundY <= plan.FloorY - .01f) return false;
            var me = new Vector2(plan.Walker.X, plan.Walker.Z);
            float mine = Vector2.DistanceSquared(me, plan.At(UseX, UseZ));
            if (mine > Reach * Reach) return false;
            foreach (var place in plan.Places)
                if (Vector2.DistanceSquared(me, place.Value) < mine) return false;
            return true;
        }

        internal string Prompt => On ? "E    Switch off the kettle"
            : Water > 80 ? "E    Boil the kettle again" : "E    Switch on the kettle";

        /// <summary>Press the rocker. Switching off early keeps the water's heat.</summary>
        internal string Toggle()
        {
            On = !On;
            pending = On ? Cue.On : Cue.Off;
            return On ? "Kettle on" : "Kettle off";
        }

        /// <summary>Advance by the simulation step. Pause passes nothing, so the
        /// water, steam and any pending click wait. Returns the cue to play.</summary>
        internal Cue Step(float dt)
        {
            if (!(dt > 0) || float.IsInfinity(dt)) return Cue.None;
            dt = Math.Min(dt, .25f);
            var cue = pending;
            pending = Cue.None;
            if (On)
            {
                Water = Math.Min(Boil, Water + (Boil - Room) / BoilSeconds * dt);
                if (Water >= Boil)
                {
                    On = false;
                    cue = Cue.Boiled;
                }
            }
            else Water = Room + (Water - Room) * MathF.Exp(-dt / CoolTau);
            // Steam follows the water: none below 70 °C, full at the boil.
            // A just-boiled kettle keeps a plume that thins as it cools.
            float target = Math.Clamp((Water - 70) / 30, 0, 1);
            target *= target * (3 - 2 * target);
            if (!On) target *= .6f;
            Steam += (target - Steam) * (1 - MathF.Exp(-dt / .6f));
            // Rumble: rises from 40 °C, strongest just before the boil, then the
            // element's ticking dies away over about a second after the click.
            float rumble = On ? Math.Clamp((Water - 40) / 55, 0, 1) * .9f + .1f : 0;
            Simmer += (rumble - Simmer) * (1 - MathF.Exp(-dt / (On ? .3f : .45f)));
            float rocker = On ? 1 : 0;
            Rocker += Math.Clamp(rocker - Rocker, -dt / .06f, dt / .06f);
            return cue;
        }

        /// <summary>Leaving, travel or reset: switch off silently and let the
        /// water reach room temperature. The kettle is never left heating.</summary>
        internal void Leave()
        {
            On = false;
            Water = Room;
            Steam = Simmer = Rocker = 0;
            pending = Cue.None;
        }

        /// <summary>Rocker part pose: rotate pack positions by Rotation, then add Offset.</summary>
        internal void SwitchPose(FlatPlan plan, out Quaternion rotation, out Vector3 offset)
        {
            var axis = new Vector3(-plan.Outward.Y, 0, plan.Outward.X);
            var hinge2 = plan.At(UseX, HingeZ);
            var pivot = new Vector3(hinge2.X, plan.FloorY + HingeY, hinge2.Y);
            rotation = Quaternion.CreateFromAxisAngle(axis, -SwitchDegrees * Rocker * MathF.PI / 180);
            offset = pivot - Vector3.Transform(pivot, rotation);
        }

        /// <summary>Steam part: uniform scale about the spout. Hidden below 2 %.</summary>
        internal bool SteamPose(FlatPlan plan, out float scale, out Vector3 offset)
        {
            scale = .35f + .65f * Steam;
            var root2 = plan.At(SteamX, SteamZ);
            var root = new Vector3(root2.X, plan.FloorY + SteamY, root2.Y);
            offset = root - scale * root;
            return Steam > .02f;
        }

        /// <summary>Where the kettle sounds from, in district metres.</summary>
        internal static Vector3 SoundPoint(FlatPlan plan)
        {
            var p = plan.At(-1.135f, 6.40f);
            return new Vector3(p.X, plan.FloorY + 1.03f, p.Y);
        }

        // ---------------------------------------------------------------- sound
        internal const float OnPeak = .056f, OffPeak = .045f, BoiledPeak = .089f, SimmerPeak = .040f;   // -25, -27, -21, -28 dBFS

        internal static int CueLength(int rate) => (int)(.20f * rate);
        internal static int LoopLength(int rate) => 2 * rate;

        /// <summary>Plastic rocker clicks: a stiff high mode with a body thump.</summary>
        internal static void Render(Cue cue, float[] buffer, int rate)
        {
            Array.Clear(buffer, 0, buffer.Length);
            switch (cue)
            {
                case Cue.On:
                    Modes(buffer, rate, 0, 1, 3150, 1, .004f);
                    Modes(buffer, rate, 0, .5f, 1720, 1, .006f);
                    Modes(buffer, rate, .002f, .35f, 240, 1, .018f);
                    Normalise(buffer, OnPeak);
                    break;
                case Cue.Off:
                    Modes(buffer, rate, 0, 1, 2650, 1, .004f);
                    Modes(buffer, rate, 0, .45f, 1500, 1, .005f);
                    Normalise(buffer, OffPeak);
                    break;
                case Cue.Boiled:
                    // The thermostat snaps the rocker up: a sharper click with
                    // a second, smaller one as the switch lands.
                    Modes(buffer, rate, 0, 1, 3600, 1, .005f);
                    Modes(buffer, rate, 0, .6f, 1980, 1, .007f);
                    Modes(buffer, rate, .001f, .45f, 210, 1, .022f);
                    Modes(buffer, rate, .019f, .35f, 3300, 1, .003f);
                    Normalise(buffer, BoiledPeak);
                    break;
            }
        }

        /// <summary>A two-second loop of low rumble, hiss and small bubble taps.
        /// Rendered once at load (one scratch array): the clip is periodic, its
        /// last sample runs straight on into its first.</summary>
        internal static void RenderSimmer(float[] buffer, int rate)
        {
            int n = buffer.Length, fade = rate / 10;
            var s = new float[n + fade];
            uint seed = 497;
            float low = 0, band = 0, prev = 0;
            float aLow = 1 - MathF.Exp(-2 * MathF.PI * 140f / rate);
            float aBand = 1 - MathF.Exp(-2 * MathF.PI * 2400f / rate);
            for (int i = 0; i < s.Length; ++i)
            {
                seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5;
                float white = seed / (float)uint.MaxValue * 2 - 1;
                low += aLow * (white - low);
                band += aBand * (white - band);
                s[i] = 2.4f * low + .22f * (band - prev);
                prev = band;
            }
            // Bubble taps: short decaying sines at irregular times and pitches.
            for (int k = 0; k < 26; ++k)
            {
                seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5;
                float at = seed / (float)uint.MaxValue * 1.9f;
                seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5;
                float hz = 520 + seed / (float)uint.MaxValue * 900;
                Modes(s, rate, at, .18f, hz, 1, .012f);
            }
            // Fold the extra tail onto the head: buffer[0] continues buffer[n-1].
            for (int i = 0; i < n; ++i) buffer[i] = s[i];
            for (int i = 0; i < fade; ++i)
            {
                float w = i / (float)fade;
                buffer[i] = s[i] * w + s[n + i] * (1 - w);
            }
            float mean = 0;
            for (int i = 0; i < n; ++i) mean += buffer[i];
            mean /= n;
            for (int i = 0; i < n; ++i) buffer[i] -= mean;
            Normalise(buffer, SimmerPeak);
        }

        static void Modes(float[] b, int rate, float at, float gain, float hz, float amp, float tau)
        {
            int start = (int)(at * rate);
            double w = 2 * Math.PI * hz / rate, decay = Math.Exp(-1.0 / (tau * rate));
            double env = gain * amp;
            int attack = Math.Max(1, (int)(.0004f * rate));
            for (int i = 0; start + i < b.Length && env > 1e-6; ++i)
            {
                float ramp = i < attack ? i / (float)attack : 1;
                b[start + i] += (float)(env * Math.Sin(w * i)) * ramp;
                env *= decay;
            }
        }

        static void Normalise(float[] b, float peak)
        {
            float top = 0;
            foreach (float x in b) top = Math.Max(top, Math.Abs(x));
            if (top <= 0) return;
            float g = peak / top;
            for (int i = 0; i < b.Length; ++i) b[i] *= g;
        }
    }
}
