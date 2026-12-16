using System;

namespace PragueDrive
{
    internal partial struct DriveFrame
    {
        void SetGardenBirds(float x, float z, float rightX, float rightZ)
        {
            // Terminal/hillplots.py plants an east-side hedge at the bend
            // and a thicket just downhill of the west garden gate.
            BendBird = GardenBirdAt(5.45f - x, -2031.2f - z, rightX, rightZ);
            GateBird = GardenBirdAt(11.6f - x, -2078f - z, rightX, rightZ);
        }

        static (float Level, float Pan) GardenBirdAt(float dx, float dz, float rightX, float rightZ)
        {
            const float reach = 63;
            float square = dx * dx + dz * dz;
            if (!(square < reach * reach)) return default;
            float edge = 1 - square / (reach * reach);
            float level = edge * edge / MathF.Sqrt(1 + square / 590);
            float pan = Finite((dx * rightX + dz * rightZ) / Math.Max(5, MathF.Sqrt(square)));
            return (level, Math.Clamp(.78f * pan, -.78f, .78f));
        }
    }

    internal sealed partial class DriveSynth
    {
        // The procedural bank is prepared when the synth is constructed.
        // The listener's clock and private RNG are separate from the generic bird.
        readonly float[][] gardenSongs = GardenBirdWaves.Songs;
        DriveNoise gardenRhythm = new DriveNoise(8513);
        Shot gardenPhrase;
        int gardenWait, answerWait, gardenVoice, gardenTake;
        float gardenGain, gardenPan, gardenRain, gardenTone;
        bool gardenHere;

        int GardenFrames(float seconds) => (int)(sampleRate * seconds);
        float GardenChoice() => .5f * (gardenRhythm.Next() + 1);

        void ClearGardenBirds()
        {
            gardenHere = false;
            gardenPhrase = default;
            answerWait = 0;
        }

        void GardenBirds(in DriveFrame frame, ref float l, ref float r)
        {
            var bend = frame.BendBird;
            var gateBird = frame.GateBird;
            if (bend.Level == 0 && gateBird.Level == 0)
            {
                if (gardenHere) ClearGardenBirds();
                return;
            }

            if (!gardenHere)
            {
                gardenHere = true;
                gardenWait = GardenFrames(.49f + .19f * GardenChoice());
                gardenRain = frame.Rain;
            }
            gardenRain += slow * (frame.Rain - gardenRain);
            if (gardenPhrase.Playing)
            {
                var place = gardenVoice == 0 ? bend : gateBird;
                gardenGain += slow * (place.Level - gardenGain);
                gardenPan += mid * (place.Pan - gardenPan);
                float call = gardenPhrase.PlayNext(dt * GardenBirdWaves.Rate);
                gardenTone += Math.Min(1, 6750 * dt) * (call - gardenTone);
                call += cabin * (gardenTone - call);
                float value = call * gardenGain * ambience.Value * (1 - .93f * gardenRain) * (1 - .85f * cabin);
                l += value * (1 - gardenPan);
                r += value * (1 + gardenPan);
                return;
            }
            if (frame.Paused || frame.Volume <= 0) return;

            if (answerWait > 0)
            {
                if (--answerWait > 0) return;
                gardenVoice = 1 - gardenVoice;
                var place = gardenVoice == 0 ? bend : gateBird;
                if (place.Level > .025f) StartGardenPhrase(place, true);
                gardenWait = GardenFrames(13 + 13 * GardenChoice());
                return;
            }

            if (gardenWait > 0) gardenWait--;
            // Reserve enough time for both songs and the gap. A passing
            // generic call keeps its original shot, panning and random clock.
            if (gardenWait > 0 || bird.Playing || untilBird <= GardenFrames(3.2f)
                || Math.Max(bend.Level, gateBird.Level) <= .045f)
                return;
            gardenVoice = GardenChoice() * (bend.Level + gateBird.Level) < bend.Level ? 0 : 1;
            gardenTake = Math.Min(2, (int)(3 * GardenChoice()));
            StartGardenPhrase(gardenVoice == 0 ? bend : gateBird, false);
            answerWait = GardenFrames(.27f + .39f * GardenChoice());
        }

        void StartGardenPhrase((float Level, float Pan) place, bool answer)
        {
            gardenGain = place.Level;
            gardenPan = place.Pan;
            gardenTone = 0;
            float level = (answer ? .0165f : .0205f) * (.87f + .22f * GardenChoice());
            gardenPhrase.Play(gardenSongs[2 * gardenTake + (answer ? 1 : 0)], level,
                              .94f + .13f * GardenChoice());
        }
    }

    internal static class GardenBirdWaves
    {
        public const int Rate = 24000;
        const double Tau = Math.PI * 2;
        public static readonly float[][] Songs = Create();

        static float[][] Create()
        {
            var songs = new float[6][];
            for (int take = 0; take < 3; take++)
            {
                songs[2 * take] = Phrase(take, false);
                songs[2 * take + 1] = Phrase(take, true);
            }
            return songs;
        }

        static float[] Phrase(int take, bool answer)
        {
            // Original contour, density and timing variations. The answer
            // begins high and resolves down, leaving more air between notes.
            var wave = new float[(int)(Rate * 1.13)];
            int shift = take - 1;
            if (answer)
            {
                Note(wave, .024, .17 + .022 * shift, 2070 + shift * 83, 2420, 130, .84);
                Note(wave, .30 - .023 * shift, .31, 2060, 1475 + 51 * shift, -80, .91);
                if (take != 1)
                    Note(wave, .71, .12 + .014 * take, 2130, 2230 + shift * 149, 270, .62);
            }
            else
            {
                Note(wave, .018, .27 + .018 * shift, 1430, 1880 + shift * 110, 230, .91);
                Note(wave, .348 + .014 * shift, .20, 2200 + shift * 75, 1810, 170, .82);
                Note(wave, .626, .15 + .014 * shift, 2320, 2720 - 129 * shift, 280, .74);
                if (take == 2)
                    Note(wave, .82, .095, 2720, 2180, 190, .53);
            }
            // Two short, softened reflections off garden walls. Work backwards
            // so the taps read the dry waveform and cannot feed back.
            int first = (int)(Rate * .034), second = (int)(Rate * .073);
            for (int i = wave.Length - 1; i > first; i--)
            {
                wave[i] += .15f * (.57f * wave[i - first] + .43f * wave[i - first - 1]);
                if (i > second)
                    wave[i] += .071f * (.43f * wave[i - second] + .57f * wave[i - second - 1]);
            }
            return wave;
        }

        static void Note(float[] wave, double at, double duration, double from, double to, double arch, double level)
        {
            int start = (int)(Rate * at), count = (int)(Rate * duration);
            for (int i = 0; i < count; i++)
            {
                double u = (double)i / count, time = i / (double)Rate;
                double cycle = duration * (from * u + .5 * (to - from) * u * u
                                         + arch * u * u * (2 - (4.0 / 3) * u));
                double phase = Tau * cycle + .16 * Math.Sin(Tau * (19 + 6 * u) * time);
                double attack = Math.Min(1, time / .022);
                double release = Math.Min(1, (duration - time) / .062);
                double breath = (.7 + .30 * Math.Sin(Math.PI * u)) * attack * release * release;
                double colour = .075 + .069 * u;
                wave[start + i] += (float)(level * breath * (Math.Sin(phase)
                    + colour * Math.Sin(2 * phase + .34)
                    + .028 * Math.Sin(3 * phase - .4)));
            }
        }
    }
}
