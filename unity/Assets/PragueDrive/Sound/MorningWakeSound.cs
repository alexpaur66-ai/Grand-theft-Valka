using System;

namespace PragueDrive
{
    // Dry Morning look only: sparrow-like chirps from garden perches on
    // Na Konvářce and a quiet shutter or delivery trolley at the Anděl shops.
    // Positions come from MorningSites.g.cs (see morning_sites.py). Every
    // sound is synthesized here; nothing is loaded from disk.
    internal readonly struct MorningListener
    {
        public readonly bool Present;
        public readonly float BirdA, PanA, BirdB, PanB, Shop, ShopPan, Muffle;
        public readonly int PerchA, PerchB;

        MorningListener(float birdA, float panA, int perchA, float birdB, float panB, int perchB,
                        float shop, float shopPan, float muffle)
        {
            Present = true;
            BirdA = birdA; PanA = panA; PerchA = perchA;
            BirdB = birdB; PanB = panB; PerchB = perchB;
            Shop = shop; ShopPan = shopPan; Muffle = muffle;
        }

        // closed: 0 in the open, 1 fully enclosed (flat window shut, car
        // doors shut), as computed by HillCourtsAcoustics.Enclosure.
        public static MorningListener At(bool dryMorning, float rain, float x, float z,
                                         float rightX, float rightZ, float closed)
        {
            if (!dryMorning || !(rain < .02f) || !Finite(x) || !Finite(z)
                || !Finite(rightX) || !Finite(rightZ)) return default;
            float a = 0, pa = 0, b = 0, pb = 0;
            int ia = -1, ib = -1;
            for (int i = 0; i < MorningSites.SparrowX.Length; i++)
            {
                var (level, pan) = Place(MorningSites.SparrowX[i] - x, MorningSites.SparrowZ[i] - z,
                                         rightX, rightZ, 70, 420);
                if (level > a)
                {
                    b = a; pb = pa; ib = ia;
                    a = level; pa = pan; ia = i;
                }
                else if (level > b)
                {
                    b = level; pb = pan; ib = i;
                }
            }
            float s = 0, ps = 0;
            for (int i = 0; i < MorningSites.ShopX.Length; i++)
            {
                var (level, pan) = Place(MorningSites.ShopX[i] - x, MorningSites.ShopZ[i] - z,
                                         rightX, rightZ, 85, 900);
                if (level > s) { s = level; ps = pan; }
            }
            if (a == 0 && s == 0) return default;
            float muffle = Math.Clamp(Finite(closed) ? closed : 0, 0, 1);
            return new MorningListener(a, pa, Math.Max(0, ia), b, pb, Math.Max(0, ib), s, ps, muffle);
        }

        static (float, float) Place(float dx, float dz, float rightX, float rightZ, float reach, float near)
        {
            float square = dx * dx + dz * dz;
            if (!(square < reach * reach)) return (0, 0);
            float edge = 1 - square / (reach * reach);
            float level = edge * edge / MathF.Sqrt(1 + square / near);
            float distance = MathF.Sqrt(square);
            float pan = (dx * rightX + dz * rightZ) / Math.Max(4, distance);
            if (!Finite(pan)) pan = 0;
            return (level, Math.Clamp(.8f * pan, -.8f, .8f));
        }

        static bool Finite(float v) => !float.IsNaN(v) && !float.IsInfinity(v);
    }

    internal sealed class MorningWake
    {
        const double Tau = Math.PI * 2;
        const uint Seed = 0x6A09E667;
        uint rng = Seed;
        bool active;
        MorningListener last;
        float presence;

        // Sparrow bout.
        float birdWait = 1.2f, gapLeft, sylTime, sylLength, sylFrom, sylTo, sylLevel, birdPan, birdGain;
        double birdPhase;
        int sylLeft;
        bool sylOn, fromB;

        // Shopfront event: 0 none, 1 roller shutter, 2 trolley.
        int shopKind;
        float shopWait = 7, shopTime, shopLength, clickWait, clickRate, clickEnv, thumpWait, thumpEnv;
        float bp1, bp2, rumble;

        // Window and cabin occlusion.
        float lowL, lowR;

        public bool Active => active;

        public void Clear()
        {
            rng = Seed;
            active = false;
            last = default;
            presence = 0;
            birdWait = 1.2f; gapLeft = 0; sylTime = sylLength = 0; sylLeft = 0; sylOn = false;
            birdPhase = 0; birdGain = 0;
            shopKind = 0; shopWait = 7; shopTime = shopLength = 0; clickEnv = thumpEnv = 0;
            bp1 = bp2 = rumble = 0;
            lowL = lowR = 0;
        }

        float Next()
        {
            rng ^= rng << 13;
            rng ^= rng >> 17;
            rng ^= rng << 5;
            return (rng >> 8) * (1f / 16777216f);
        }

        float Noise() => 2 * Next() - 1;

        // hold: paused or muted, so no new chirp or shop event starts.
        public void Mix(in MorningListener listener, bool hold, float ambience, float dt,
                        ref float l, ref float r)
        {
            if (!listener.Present && !active) return;
            if (listener.Present)
            {
                last = listener;
                active = true;
            }
            // Fade in on arrival, out over a quarter second when the look,
            // rain or position removes the sources.
            float target = listener.Present ? 1 : 0;
            presence += Math.Min(1, 4 * dt) * (target - presence);
            if (!listener.Present && presence < 1e-4f)
            {
                Clear();
                return;
            }

            float left = 0, right = 0;
            Birds(hold || !listener.Present, dt, ref left, ref right);
            Shopfront(hold || !listener.Present, dt, ref left, ref right);

            float muffle = last.Muffle;
            float cutoff = 9000 * (1 - muffle) + 1100 * muffle;
            float k = 1 - MathF.Exp(-(float)Tau * cutoff * dt);
            lowL += k * (left - lowL);
            lowR += k * (right - lowR);
            float gain = presence * ambience * (1 - .78f * muffle);
            l += lowL * gain;
            r += lowR * gain;
        }

        void Birds(bool hold, float dt, ref float l, ref float r)
        {
            if (sylOn)
            {
                sylTime += dt;
                float u = sylTime / sylLength;
                if (u >= 1)
                {
                    sylOn = false;
                    gapLeft = .085f + .075f * Next();
                }
                else
                {
                    // A fast downward chirp with a short upward flick at the start.
                    float hz = sylFrom + (sylTo - sylFrom) * u + 900 * MathF.Max(0, .18f - u);
                    birdPhase += Tau * hz * dt;
                    if (birdPhase > Tau) birdPhase -= Tau;
                    float env = MathF.Sin(MathF.PI * u);
                    env *= env;
                    float voice = (float)(Math.Sin(birdPhase) + .16 * Math.Sin(2 * birdPhase + .5));
                    float target = fromB ? last.BirdB : last.BirdA;
                    birdGain += Math.Min(1, 30 * dt) * (target - birdGain);
                    float v = voice * env * sylLevel * birdGain;
                    l += v * (1 - birdPan);
                    r += v * (1 + birdPan);
                }
                return;
            }
            if (sylLeft > 0)
            {
                gapLeft -= dt;
                if (gapLeft <= 0)
                {
                    if (hold) { sylLeft = 0; return; }
                    StartSyllable();
                }
                return;
            }
            birdWait -= dt;
            if (birdWait > 0 || hold || last.BirdA <= .02f) return;
            // Pick a perch by level, so the nearer garden calls more often.
            fromB = last.BirdB > .02f && Next() * (last.BirdA + last.BirdB) > last.BirdA;
            birdPan = fromB ? last.PanB : last.PanA;
            birdGain = fromB ? last.BirdB : last.BirdA;
            int perch = fromB ? last.PerchB : last.PerchA;
            sylLeft = 3 + (int)(5 * Next());
            // Each perch has its own register so the gardens differ.
            sylFrom = 4300 + 160 * (perch % 4) + 500 * Next();
            sylTo = 2700 + 120 * (perch % 3) + 600 * Next();
            StartSyllable();
            birdWait = 2.4f + 4.8f * Next();
        }

        void StartSyllable()
        {
            sylLeft--;
            sylOn = true;
            sylTime = 0;
            sylLength = .042f + .034f * Next();
            sylLevel = .02f * (.8f + .3f * Next());
            sylFrom *= .97f + .06f * Next();
            sylTo *= .97f + .06f * Next();
        }

        void Shopfront(bool hold, float dt, ref float l, ref float r)
        {
            float v = 0;
            if (shopKind == 0)
            {
                shopWait -= dt;
                if (shopWait > 0 || hold || last.Shop <= .02f) return;
                shopKind = Next() < .6f ? 1 : 2;
                shopTime = 0;
                shopLength = shopKind == 1 ? 2.6f + 1.2f * Next() : 3.2f + 1.8f * Next();
                clickRate = 16 + 6 * Next();
                clickWait = 0;
                thumpWait = .2f;
                shopWait = 26 + 30 * Next();
            }
            shopTime += dt;
            float u = shopTime / shopLength;
            if (u >= 1)
            {
                // Let the last click and rumble ring out before ending.
                clickEnv *= MathF.Exp(-60 * dt);
                thumpEnv *= MathF.Exp(-25 * dt);
                rumble *= MathF.Exp(-20 * dt);
                if (clickEnv < 1e-5f && thumpEnv < 1e-5f && Math.Abs(rumble) < 1e-5f) shopKind = 0;
            }
            float fade = u >= 1 ? 0 : MathF.Min(1, MathF.Min(shopTime / .35f, (shopLength - shopTime) / .5f));
            float n = Noise();
            // Resonant band near 2.3 kHz for the metal slats.
            float f = 2 * MathF.Sin(MathF.PI * MathF.Min(2300 * dt, .45f));
            float hp = n - bp2 - .25f * bp1;
            bp1 += f * hp;
            bp2 += f * bp1;
            float lowK = 1 - MathF.Exp(-(float)Tau * 160 * dt);
            rumble += lowK * (n - rumble) * fade;
            if (shopKind == 1)
            {
                if (u < 1)
                {
                    clickWait -= dt;
                    if (clickWait <= 0)
                    {
                        clickEnv = .6f + .4f * Next();
                        clickWait = (1 + .25f * Noise()) / clickRate;
                    }
                }
                clickEnv *= MathF.Exp(-60 * dt);
                v = .016f * (bp1 * clickEnv) + .05f * rumble * fade;
            }
            else
            {
                if (u < 1)
                {
                    thumpWait -= dt;
                    if (thumpWait <= 0)
                    {
                        thumpEnv = .7f + .3f * Next();
                        thumpWait = .55f + .25f * Next();
                    }
                }
                thumpEnv *= MathF.Exp(-25 * dt);
                v = .06f * rumble * (.35f * fade + thumpEnv) + .004f * bp1 * thumpEnv;
            }
            v *= last.Shop;
            l += v * (1 - last.ShopPan);
            r += v * (1 + last.ShopPan);
        }
    }

    internal sealed partial class DriveSynth
    {
        readonly MorningWake morning = new MorningWake();

        void MixMorning(in DriveFrame frame, ref float l, ref float r) =>
            morning.Mix(frame.Morning, frame.Paused || frame.Volume <= 0, ambience.Value, dt, ref l, ref r);

        void ClearMorning() => morning.Clear();
    }
}
