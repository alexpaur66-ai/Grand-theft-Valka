using System;
using System.Numerics;

namespace PragueDrive
{
    /// <summary>
    /// The garden flat's top-light vent (tasks 383-385): a bottom-hinged
    /// sash in the right-hand top light of the Na Konvářce window, pulled
    /// open by a cord. Owns E near the cord, animates the sash and the cord,
    /// gives the room's outdoor-sound filter and enclosure, and synthesises
    /// a restrained latch. Plain C#: no Unity types, no allocation after
    /// construction. Geometry constants come from Tools/Flats/GardenListening/vent.py.
    /// </summary>
    internal sealed class GardenVent
    {
        internal enum Cue : byte { None, Release, Stay, Seat }

        // Local frame of the Hill plan (+Z into the room), metres.
        internal const float UseX = -3.33038f, UseZ = .248f, Reach = .85f;
        internal const float HingeY = 2.4628f, HingeZ = .145f, OpenDegrees = 22f, Travel = .1075f;
        internal const float Seconds = .75f;
        // FlatView sets the wall low-pass to 2150 Hz on entry today.
        internal const float ClosedCutoff = 2150f, OpenCutoff = 5200f, OpenEnclosure = .45f;

        internal bool Open { get; private set; }
        internal float Fraction { get; private set; }
        float progress;
        Cue pending;

        internal static bool Applies(FlatPlan plan) => plan != null && plan.Key == "Hill";

        /// <summary>True when the cord is the nearest interaction within reach.
        /// The caller checks this before the lamp, print and stereo.</summary>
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

        internal string Prompt => Open ? "E    Pull cord · Close the window" : "E    Pull cord · Open the window";

        /// <summary>Reverse the vent. A release click plays when the catch lets go.</summary>
        internal string Toggle()
        {
            Open = !Open;
            pending = Open && progress <= 0 ? Cue.Release : Cue.None;
            return Open ? "Window opening" : "Window closing";
        }

        /// <summary>Advance by the simulation step. Pause passes nothing, so the
        /// sash and any pending cue wait. Returns the cue to play this frame.</summary>
        internal Cue Step(float dt)
        {
            if (!(dt > 0) || float.IsInfinity(dt)) return Cue.None;
            float before = progress;
            progress = Math.Clamp(progress + (Open ? dt : -dt) / Seconds, 0, 1);
            Fraction = progress * progress * (3 - 2 * progress);
            var cue = pending;
            pending = Cue.None;
            if (before < 1 && progress >= 1) cue = Cue.Stay;
            else if (before > 0 && progress <= 0) cue = Cue.Seat;
            return cue;
        }

        /// <summary>Leaving, travel or reset: finish the movement silently.
        /// The state survives until the game closes.</summary>
        internal void Settle()
        {
            progress = Open ? 1 : 0;
            Fraction = progress;
            pending = Cue.None;
        }

        /// <summary>Wall low-pass for the street mix while inside this flat.</summary>
        internal float WallCutoff(FlatPlan plan) =>
            Applies(plan) ? ClosedCutoff + (OpenCutoff - ClosedCutoff) * Fraction : ClosedCutoff;

        /// <summary>Room enclosure for HillCourts (1 closed room, 0 outdoors).</summary>
        internal float Enclosure(FlatPlan plan) => Applies(plan) ? 1 - (1 - OpenEnclosure) * Fraction : 1;

        /// <summary>World pose of the sash part: rotate pack positions by
        /// Rotation, then add Offset (both in the parent's space).</summary>
        internal void SashPose(FlatPlan plan, out Quaternion rotation, out Vector3 offset)
        {
            var axis = new Vector3(-plan.Outward.Y, 0, plan.Outward.X);
            var hinge2 = plan.At(0, HingeZ);
            var pivot = new Vector3(hinge2.X, plan.FloorY + HingeY, hinge2.Y);
            rotation = Quaternion.CreateFromAxisAngle(axis, OpenDegrees * Fraction * MathF.PI / 180);
            offset = pivot - Vector3.Transform(pivot, rotation);
        }

        internal Vector3 CordOffset => new Vector3(0, -Travel * Fraction, 0);

        /// <summary>Where the latch sound comes from, in district metres.</summary>
        internal static Vector3 LatchPoint(FlatPlan plan)
        {
            var p = plan.At(UseX, .16f);
            return new Vector3(p.X, plan.FloorY + 2.40f, p.Y);
        }

        // ---------------------------------------------------------------- sound
        internal const float ReleasePeak = .050f, StayPeak = .032f, SeatPeak = .063f;   // -26, -30, -24 dBFS

        internal static int Length(int rate) => (int)(.25f * rate);

        /// <summary>Fill a mono buffer with one cue: modal brass and timber hits,
        /// deterministic, peak-normalised to the cue's level.</summary>
        internal static void Render(Cue cue, float[] buffer, int rate)
        {
            Array.Clear(buffer, 0, buffer.Length);
            switch (cue)
            {
                case Cue.Release:
                    Metal(buffer, rate, 0, 1);
                    Wood(buffer, rate, .004f, .12f, 1.35f);
                    Normalise(buffer, ReleasePeak);
                    break;
                case Cue.Stay:
                    Wood(buffer, rate, 0, 1, 1.2f);
                    Metal(buffer, rate, .003f, .25f);
                    Normalise(buffer, StayPeak);
                    break;
                case Cue.Seat:
                    Wood(buffer, rate, 0, 1, 1);
                    Metal(buffer, rate, .028f, .7f);
                    Normalise(buffer, SeatPeak);
                    break;
            }
        }

        static void Metal(float[] b, int rate, float at, float gain)
        {
            Modes(b, rate, at, gain, 2830, 1, .009f);
            Modes(b, rate, at, gain, 4410, .6f, .006f);
            Modes(b, rate, at, gain, 6950, .35f, .004f);
            // A 1.5 ms scrape of the catch: first-difference white noise.
            uint seed = 383;
            int start = (int)(at * rate), n = (int)(.0015f * rate);
            float last = 0;
            for (int i = 0; i < n && start + i < b.Length; ++i)
            {
                seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5;
                float white = seed / (float)uint.MaxValue * 2 - 1;
                b[start + i] += gain * .35f * (white - last) * (1 - i / (float)n) * Math.Min(1, i / (.0003f * rate));
                last = white;
            }
        }

        static void Wood(float[] b, int rate, float at, float gain, float pitch)
        {
            Modes(b, rate, at, gain, 310 * pitch, 1, .028f);
            Modes(b, rate, at, gain, 720 * pitch, .5f, .016f);
            Modes(b, rate, at, gain, 1180 * pitch, .3f, .010f);
        }

        static void Modes(float[] b, int rate, float at, float gain, float hz, float amp, float tau)
        {
            int start = (int)(at * rate);
            double w = 2 * Math.PI * hz / rate, decay = Math.Exp(-1.0 / (tau * rate));
            double env = gain * amp;
            // 0.5 ms attack ramp avoids a click at the first sample.
            int attack = Math.Max(1, (int)(.0005f * rate));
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
