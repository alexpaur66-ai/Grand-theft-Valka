using System;
using System.Numerics;

namespace PragueDrive
{
    // Rows of Transit/PlatformDisplay, in Tools/TramRide/ArrivalBoard/bake.py order.
    internal enum PlatformScreen
    {
        Destination, Boarding, AtStop, Arriving, PullingIn, Delayed, OnTrip, OnRequest,
        Minute, TwoMinutes, ThreeMinutes, MoreThanThreeMinutes
    }

    internal static class PlatformSites
    {
        // Each of the twelve screen rows fits in a nibble. Record what was
        // actually displayed, including dwell and hold hysteresis, for F9.
        internal static byte Capture(PlatformScreen andel, PlatformScreen nadrazni) =>
            (byte)((int)andel | (int)nadrazni << 4);
        internal static PlatformScreen Read(byte screens, bool returning) =>
            (PlatformScreen)(returning ? screens >> 4 : screens & 15);

        // The live Anděl stop flag and the estimated mount on the outer edge
        // of the Nádražní pavement, beside the existing tree.
        internal static readonly Vector2 Andel = new Vector2(-14.674923f, -8.270143f);
        internal static readonly Vector2 Nadrazni = new Vector2(59.68f, -109.36f);
        internal const float AndelYaw = 83.13547f, NadrazniYaw = 23;

        internal static Vector4 ScreenUv(PlatformScreen screen, bool returning) =>
            new Vector4(239f / 512, 55f / 1024, (8.5f + (returning ? 256 : 0)) / 512,
                1 - ((int)screen * 72 + 63.5f) / 1024);
    }

    internal sealed class PlatformBoard
    {
        const float Interval = 1, HaltTime = .75f, ResumeTime = .35f, Near = 30, Hysteresis = 2;
        readonly StreetTram tram;
        TramPlatformPhase last;
        float untilRefresh, stopped, moving;

        internal PlatformBoard(StreetTram tram)
        {
            this.tram = tram;
            Reset();
        }

        internal PlatformScreen Screen { get; private set; }
        internal float Estimate { get; private set; }

        internal void Reset()
        {
            Screen = PlatformScreen.Destination;
            last = tram.PlatformPhase;
            untilRefresh = stopped = moving = 0;
            Read(last, 0);
        }

        internal void Step(float seconds)
        {
            if (!(seconds > 0) || float.IsInfinity(seconds)) return;
            var phase = tram.PlatformPhase;
            if (phase != last)
            {
                untilRefresh = stopped = moving = 0;
                last = phase;
            }
            Read(phase, Math.Min(seconds, .25f));
        }

        void Read(TramPlatformPhase phase, float dt)
        {
            switch (phase)
            {
                case TramPlatformPhase.Boarding: Show(PlatformScreen.Boarding); return;
                case TramPlatformPhase.AtStop: Show(PlatformScreen.AtStop); return;
                case TramPlatformPhase.OnTrip: Show(PlatformScreen.OnTrip); return;
                case TramPlatformPhase.OnRequest: Show(PlatformScreen.OnRequest); return;
            }

            if (phase != TramPlatformPhase.Turnaround)
            {
                if (tram.Speed <= .08f) { stopped += dt; moving = 0; }
                else { moving += dt; stopped = 0; }
                if (stopped >= HaltTime) { Show(PlatformScreen.Delayed); return; }
                if (Screen == PlatformScreen.Delayed && moving < ResumeTime) return;
            }

            untilRefresh -= dt;
            if (untilRefresh > 0) return;
            untilRefresh = Interval;
            Estimate = tram.PickupEstimate(phase);
            bool approach = phase == TramPlatformPhase.Approach;
            var near = approach ? PlatformScreen.Arriving : PlatformScreen.PullingIn;
            float nearLimit = Screen == near ? Near + Hysteresis : Near - Hysteresis;
            if (Estimate <= nearLimit) { Screen = near; return; }
            int minutes = Math.Clamp((int)MathF.Ceiling(Estimate / 60), 1, 4);
            int previous = Screen - PlatformScreen.Minute + 1;
            if (previous >= 1 && previous <= 4 && minutes != previous &&
                MathF.Abs(Estimate - 60 * Math.Min(minutes, previous)) < Hysteresis) return;
            Screen = PlatformScreen.Minute + (minutes - 1);
        }

        void Show(PlatformScreen screen)
        {
            Screen = screen;
            Estimate = float.NaN;
            untilRefresh = 0;
        }
    }
}
