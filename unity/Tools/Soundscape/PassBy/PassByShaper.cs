using System;

// The prototype change, as a self-contained per-voice stage.
//
// 1. Equal-power normalisation of the existing linear pan. PassingCar mixes
//    a voice as l = v(1 - p), r = v(1 + p) with |p| <= 0.71, which is
//    (1 + p^2) times louder in total at the side than in front: +1.77 dB
//    at full pan. Dividing both gains by sqrt(1 + p^2) keeps the left/right
//    ratio, and so the bearing, and removes the level bump.
// 2. Optional air absorption: a one-pole split at SplitHz, with the upper
//    band attenuated by the ISO 9613-1 rate at BandHz over the distance.
//
// Process works in place on an interleaved stereo block, allocates nothing
// and keeps its own smoothing so it can follow game-rate targets.
struct PassByShaper
{
    public const float SplitHz = 2000, BandHz = 4000;

    float pan, distance, lowL, lowR, split, smooth, airPerMetre;
    int rate;
    bool air;

    public PassByShaper(int sampleRate, bool airAbsorption)
    {
        rate = sampleRate;
        air = airAbsorption;
        pan = 0;
        distance = 0;
        lowL = lowR = 0;
        split = 1 - MathF.Exp(-2 * MathF.PI * SplitHz / sampleRate);
        // About 10 ms to settle, at any device rate.
        smooth = 1 - MathF.Exp(-1f / (.01f * sampleRate));
        airPerMetre = (float)AirAbsorption.DecibelsPerMetre(BandHz) / 20;
    }

    public static float PanNormal(float p) => 1 / MathF.Sqrt(1 + p * p);

    public static float AirGain(float metres) =>
        MathF.Pow(10, -(float)AirAbsorption.DecibelsPerMetre(BandHz) * metres / 20);

    /// <summary>Target pan as PassingCar.Pan; metres from the listener.</summary>
    public void Process(float[] stereo, int offset, int frames, float targetPan, float metres)
    {
        if (!(MathF.Abs(targetPan) <= 1)) targetPan = 0;
        if (!(metres >= 0 && metres < 1000)) metres = 0;
        int end = offset + 2 * frames;
        for (int i = offset; i < end; i += 2)
        {
            pan += smooth * (targetPan - pan);
            distance += smooth * (metres - distance);
            float g = PanNormal(pan);
            float l = stereo[i] * g, r = stereo[i + 1] * g;
            if (air)
            {
                lowL += split * (l - lowL);
                lowR += split * (r - lowR);
                float high = MathF.Pow(10, -airPerMetre * distance);
                l = lowL + (l - lowL) * high;
                r = lowR + (r - lowR) * high;
            }
            stereo[i] = l;
            stereo[i + 1] = r;
        }
    }

    public void Reset() => this = new PassByShaper(rate, air);
}
