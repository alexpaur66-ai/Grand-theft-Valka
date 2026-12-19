using System;

namespace PragueDrive
{
    // A synthesized city layer: a distant traffic bed, day birds near the
    // garden perches, and at night far dogs and an occasional far siren.
    // Nothing is loaded from disk; every sound and level is a design value,
    // not matched to a recording. Tram bells and rail noise already come
    // from the tram voices, and passage echo is not covered (no passage data).
    internal readonly struct CityAmbienceListener
    {
        public readonly bool Present;
        // 0 night … 1 full day, and how closed in the listener is (0 open, 1 shut).
        public readonly float Day, Muffle;
        // Nearest garden perch for day birds (0 when none within reach or the
        // dry Morning layer already supplies the birds).
        public readonly float Bird, BirdPan;
        public readonly int Perch;

        CityAmbienceListener(float day, float muffle, float bird, float pan, int perch)
        {
            Present = true;
            Day = day; Muffle = muffle; Bird = bird; BirdPan = pan; Perch = perch;
        }

        public static CityAmbienceListener At(bool on, bool morning, float daylight, float rain, float x, float z,
                                              float rightX, float rightZ, float closed)
        {
            if (!on || !Finite(x) || !Finite(z) || !Finite(rightX) || !Finite(rightZ)) return default;
            float day = Math.Clamp(Finite(daylight) ? daylight : 1, 0, 1);
            float bird = 0, pan = 0;
            int perch = 0;
            // Birds: daytime, dry, and not while the Morning layer has its own.
            if (!morning && day > .5f && rain < .02f)
            {
                for (int i = 0; i < MorningSites.SparrowX.Length; i++)
                {
                    float dx = MorningSites.SparrowX[i] - x, dz = MorningSites.SparrowZ[i] - z;
                    float square = dx * dx + dz * dz;
                    if (!(square < 80f * 80f)) continue;
                    float edge = 1 - square / (80f * 80f);
                    float level = edge * edge / MathF.Sqrt(1 + square / 420f);
                    if (level <= bird) continue;
                    bird = level; perch = i;
                    pan = Math.Clamp(.8f * (dx * rightX + dz * rightZ) / Math.Max(4, MathF.Sqrt(square)), -.8f, .8f);
                }
            }
            return new CityAmbienceListener(day, Math.Clamp(Finite(closed) ? closed : 0, 0, 1), bird, pan, perch);
        }

        static bool Finite(float v) => !float.IsNaN(v) && !float.IsInfinity(v);
    }

    internal sealed class CityAmbience
    {
        const double Tau = Math.PI * 2;
        const uint Seed = 0x3C6EF372;
        uint rng = Seed;
        CityAmbienceListener last;
        bool active;
        float presence;

        // Bed.
        float lowA, lowB, lowC, lowD, swell;
        // Bird: two-note whistles.
        float birdWait = 2.5f, noteTime, noteLength, noteHz, notePan, noteGain;
        int notesLeft; bool noteOn; double notePhase;
        // Dog: bark bursts, far away.
        float dogWait = 6, barkTime, barkWait, dogPan, dogPitch; int barksLeft; float barkEnv, dogBp1, dogBp2, dogBq1, dogBq2; double dogPhase;
        // Siren.
        float sirenWait = 20, sirenTime, sirenLength, sirenPan; double sirenPhase;
        // Closed-in filter.
        float outL, outR;

        public bool Active => active;

        public void Clear()
        {
            rng = Seed; active = false; last = default; presence = 0;
            lowA = lowB = lowC = lowD = swell = 0;
            birdWait = 2.5f; noteTime = noteLength = 0; notesLeft = 0; noteOn = false; notePhase = 0; noteGain = 0;
            dogWait = 6; barkTime = barkWait = 0; barksLeft = 0; barkEnv = 0; dogBp1 = dogBp2 = dogBq1 = dogBq2 = 0; dogPhase = 0;
            sirenWait = 20; sirenTime = sirenLength = 0; sirenPhase = 0;
            outL = outR = 0;
        }

        float Next()
        {
            rng ^= rng << 13; rng ^= rng >> 17; rng ^= rng << 5;
            return (rng >> 8) * (1f / 16777216f);
        }

        float Noise() => 2 * Next() - 1;

        public void Mix(in CityAmbienceListener listener, bool hold, float ambience, float dt,
                        ref float l, ref float r)
        {
            if (!listener.Present && !active) return;
            if (listener.Present) { last = listener; active = true; }
            float target = listener.Present ? 1 : 0;
            presence += Math.Min(1, 4 * dt) * (target - presence);
            if (!listener.Present && presence < 1e-4f) { Clear(); return; }

            float left = 0, right = 0;
            Bed(dt, ref left, ref right);
            float night = Math.Clamp(1 - last.Day / .3f, 0, 1);
            bool quiet = hold || !listener.Present;
            if (last.Bird > .02f || noteOn || notesLeft > 0) Birds(quiet || last.Bird <= .02f, dt, ref left, ref right);
            if (night > 0 || barksLeft > 0 || barkEnv > 1e-4f) Dogs(quiet || night <= 0, night, dt, ref left, ref right);
            if (night > 0 || sirenLength > 0) Siren(quiet || night <= 0, night, dt, ref left, ref right);

            float cutoff = 9000 * (1 - last.Muffle) + 900 * last.Muffle;
            float k = 1 - MathF.Exp(-(float)Tau * cutoff * dt);
            outL += k * (left - outL);
            outR += k * (right - outR);
            float gain = presence * ambience * (1 - .7f * last.Muffle);
            l += outL * gain;
            r += outR * gain;
        }

        // Distant traffic and ventilation: low-passed noise with a slow swell.
        void Bed(float dt, ref float l, ref float r)
        {
            float nl = Noise(), nr = Noise();
            float k1 = 1 - MathF.Exp(-(float)Tau * 170 * dt), k2 = 1 - MathF.Exp(-(float)Tau * 620 * dt);
            lowA += k1 * (nl - lowA); lowB += k1 * (nr - lowB);
            lowC += k2 * (nl - lowC); lowD += k2 * (nr - lowD);
            swell += (float)(Tau * .06 * dt);
            if (swell > Tau) swell -= (float)Tau;
            float s = 1 + .22f * MathF.Sin(swell) + .1f * MathF.Sin(2.7f * swell + 1.3f);
            // Slightly quieter at night when there is less traffic.
            float level = .027f * s * (.6f + .4f * last.Day);
            l += level * (lowA + .35f * lowC);
            r += level * (lowB + .35f * lowD);
        }

        void Birds(bool hold, float dt, ref float l, ref float r)
        {
            if (noteOn)
            {
                noteTime += dt;
                float u = noteTime / noteLength;
                if (u >= 1) { noteOn = false; barkWaitGuard(); return; }
                // Clear, slightly rising whistle with a faint overtone.
                float hz = noteHz * (1 + .06f * u);
                notePhase += Tau * hz * dt;
                if (notePhase > Tau) notePhase -= Tau;
                float env = MathF.Sin(MathF.PI * u); env *= env;
                noteGain += Math.Min(1, 30 * dt) * (last.Bird - noteGain);
                float v = (float)(Math.Sin(notePhase) + .12 * Math.Sin(2 * notePhase)) * env * .018f * noteGain;
                l += v * (1 - notePan); r += v * (1 + notePan);
                return;
            }
            if (notesLeft > 0)
            {
                noteWait -= dt;
                if (noteWait <= 0) { if (hold) notesLeft = 0; else StartNote(); }
                return;
            }
            birdWait -= dt;
            if (birdWait > 0 || hold) return;
            notePan = last.BirdPan; noteGain = last.Bird;
            // Each perch gets its own pitch so the gardens differ.
            noteHz = 3000 + 140 * (last.Perch % 5) + 300 * Next();
            notesLeft = 2 + (int)(2 * Next());
            StartNote();
            birdWait = 5 + 11 * Next();
        }

        float noteWait;
        void barkWaitGuard() { noteWait = .06f + .05f * Next(); }

        void StartNote()
        {
            notesLeft--;
            noteOn = true; noteTime = 0;
            noteLength = .08f + .05f * Next();
            noteHz *= notesLeft % 2 == 0 ? 1.12f : .9f;
        }

        // Far dogs: a run of 2–4 barks, formant-filtered and kept quiet.
        void Dogs(bool hold, float night, float dt, ref float l, ref float r)
        {
            if (barksLeft == 0 && barkEnv < 1e-4f)
            {
                dogWait -= dt;
                if (dogWait > 0 || hold) return;
                barksLeft = 2 + (int)(3 * Next());
                dogPan = (2 * Next() - 1) * .85f;
                dogPitch = 340 + 160 * Next();
                barkWait = 0; barkTime = 0;
                dogWait = 12 + 28 * Next();
            }
            if (barksLeft > 0)
            {
                barkWait -= dt;
                if (barkWait <= 0)
                {
                    barkEnv = .7f + .3f * Next();
                    barksLeft--;
                    barkWait = .38f + .2f * Next();
                    dogPhase = 0;
                    dogPitch *= .97f + .05f * Next();
                }
            }
            barkEnv *= MathF.Exp(-13 * dt);
            dogPhase += Tau * dogPitch * (1 - .25f * (1 - barkEnv)) * dt;
            if (dogPhase > Tau) dogPhase -= Tau;
            // Glottal pulse train through two vowel-ish bands.
            float pulse = (float)(Math.Sin(dogPhase) + .5 * Math.Sin(2 * dogPhase) + .3 * Math.Sin(3 * dogPhase)) + .25f * Noise();
            float f1 = 2 * MathF.Sin(MathF.PI * MathF.Min(650 * dt, .4f));
            float f2 = 2 * MathF.Sin(MathF.PI * MathF.Min(1250 * dt, .4f));
            float h1 = pulse - dogBp2 - .35f * dogBp1; dogBp1 += f1 * h1; dogBp2 += f1 * dogBp1;
            float h2 = pulse - dogBq2 - .4f * dogBq1; dogBq1 += f2 * h2; dogBq2 += f2 * dogBq1;
            float v = (.7f * dogBp1 + .35f * dogBq1) * barkEnv * barkEnv * .016f * night;
            l += v * (1 - dogPan); r += v * (1 + dogPan);
        }

        // Far two-tone siren: nine seconds of rise and fall, panned across.
        void Siren(bool hold, float night, float dt, ref float l, ref float r)
        {
            if (sirenLength == 0)
            {
                sirenWait -= dt;
                if (sirenWait > 0 || hold) return;
                sirenLength = 8 + 4 * Next();
                sirenTime = 0;
                sirenPan = (Next() < .5f ? -1 : 1) * .8f;
                sirenWait = 70 + 80 * Next();
            }
            sirenTime += dt;
            float u = sirenTime / sirenLength;
            if (u >= 1) { sirenLength = 0; return; }
            float env = MathF.Sin(MathF.PI * u); env *= env;
            // High–low two-tone, 0.55 s per tone, short glide between.
            float phase = (sirenTime / .55f) % 2;
            float hz = phase < 1 ? 960 : 770;
            sirenPhase += Tau * hz * dt;
            if (sirenPhase > Tau) sirenPhase -= (float)Tau;
            float tone = (float)(Math.Sin(sirenPhase) + .3 * Math.Sin(2 * sirenPhase) + .15 * Math.Sin(3 * sirenPhase));
            float pan = sirenPan * (1 - 2 * u);
            float v = tone * env * .0045f * night;
            l += v * (1 - pan); r += v * (1 + pan);
        }
    }

    internal sealed partial class DriveSynth
    {
        readonly CityAmbience city = new CityAmbience();

        void MixCity(in DriveFrame frame, ref float l, ref float r) =>
            city.Mix(frame.City, frame.Paused || frame.Volume <= 0, ambience.Value, dt, ref l, ref r);

        void ClearCity() => city.Clear();
    }
}
