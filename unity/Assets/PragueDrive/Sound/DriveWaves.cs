using System;

namespace PragueDrive
{
    // All recordings are generated in memory before audio starts. The GT has
    // four cylinders, two firings per revolution and a slightly uneven idle.
    internal sealed class DriveWaves
    {
        public const int PerFire = 256;
        public const int PerMetre = 768;
        public const int SampleRate = 24000;
        const double Tau = Math.PI * 2;
        const int Cycle = 128 * PerFire;
        const int Street = 32 * PerMetre;

        public readonly float[] Exhaust = new float[Cycle];
        public readonly float[] Intake = new float[Cycle];
        public readonly float[] StoneL = new float[Street], StoneR = new float[Street];
        public readonly float[] TileL = new float[Street], TileR = new float[Street];
        public readonly float[] Starter, Shift, Overrun, Curb, Impact, Bird, Bell, Rail;
        public readonly float[] RelayOn, RelayOff;

        public DriveWaves()
        {
            var random = new DriveNoise(1974);
            var pulse = new double[PerFire * 2];
            var valve = new double[PerFire];
            var breath = new double[PerFire];
            for (int i = 0; i < pulse.Length; i++)
            {
                double t = (double)i / PerFire;
                // Pressure at the manifold, followed by successively weaker
                // rarefactions and reflections at the collector and silencer.
                pulse[i] = Pressure(t) - .78 * Pressure(t - .205)
                    + .36 * Pressure(t - .406) - .23 * Pressure(t - .61);
                if (i >= PerFire) continue;
                valve[i] = Ring(t, 4.82, 4.9) + .61 * Ring(t, 7.7, 5.6)
                    + .32 * Ring(t, 13.45, 7.3) + .43 * Ring(t, 22.7, 23);
                breath[i] = Math.Exp(-3.1 * t) * Math.Min(1, t * 60) * Math.Min(1, (1 - t) * 9);
            }
            double[] pressure = { 1, .76, 1.08, .81 }, path = { .03, -.028, .013, -.006 };
            for (int n = 0; n < Cycle / PerFire; n++)
            {
                int start = Cycle + (int)Math.Round((n + path[n % 4] + .017 * random.Next()) * PerFire);
                double force = pressure[n % 4] * (1 + .132 * random.Next());
                double lash = 1 + .19 * random.Next(), hiss = 0;
                for (int j = 0; j < pulse.Length; j++)
                {
                    int i = (start + j) % Cycle;
                    Exhaust[i] += (float)(force * pulse[j]);
                    if (j >= PerFire) continue;
                    hiss = .66 * hiss + .34 * random.Next();
                    Exhaust[i] += (float)(force * .21 * hiss * breath[j]);
                    Intake[(i + 53) % Cycle] += (float)(lash * (.53 * valve[j] + .63 * hiss * breath[j]));
                }
            }
            for (int i = 0; i < Cycle; i++)
            {
                double order = i * Tau / PerFire;
                Intake[i] += (float)(.092 * Math.Sin(.5 * order) + .051 * Math.Sin(1.5 * order + .29));
            }
            Joints(StoneL, 192, 1127);
            Joints(StoneR, 192, 1131);
            Joints(TileL, 64, 672);
            Joints(TileR, 64, 689);

            // A relay and a geared starter that fights the compression
            // strokes. A short pressure pulse marks the engine catching.
            Starter = Record(.52, t => {
                double crank = Tau * (7.4 * t + 3.08 * t * t);
                double teeth = 46.5 * crank + 1.57 * Math.Sin(crank);
                double spin = .34 * Math.Sin(teeth) + .17 * Math.Sin(2 * teeth) + .18 * random.Next();
                double windup = Math.Max(0, Math.Min(1, Math.Min(t * 48, (.36 - t) * 15)));
                return .59 * Ring(t, 735, 160) + .32 * Ring(t - .012, 130, 75)
                    + (spin * (.68 + .28 * Math.Sin(crank)) + .34 * Math.Sin(8 * crank)) * windup
                    + .82 * Pop(t - .262);
            });

            // A lever click and delayed clutch take-up. Overrun has a softer
            // second pulse, separate from the wheel and body impacts.
            Shift = Record(.24, t => .45 * Ring(t, 725, 148) + .57 * random.Next() * Math.Exp(-155 * t)
                + Ring(t - .049, 144, 49) + .31 * Ring(t - .051, 796, 64));
            Overrun = Record(.42, t => Pop(t - .021) + .44 * Pop((t - .139) * 1.18)
                + .33 * random.Next() * Math.Exp(-83 * Math.Abs(t - .024)));
            Curb = Record(.32, t => .85 * Ring(t, 97, 30) + .49 * Ring(t, 179, 49)
                + .6 * Ring(t - .044, 75, 29) + .43 * random.Next() * Math.Exp(-65 * t));
            Impact = Record(.53, t => Math.Sin(Tau * 58 * t + 14 * (1 - Math.Exp(-38 * t))) * Math.Exp(-15 * t)
                + .31 * Ring(t, 182, 24) + .29 * Ring(t - .074, 71, 23)
                + random.Next() * (.18 + .11 * Math.Sin(Tau * 33 * t)) * Math.Exp(-14 * t));
            // Two short, breathy cheeps. Use a separate noise stream so the
            // calls do not change the rail impacts recorded below.
            var air = new DriveNoise(487);
            double phase = 0, flutter = 0;
            Bird = Record(.46, t => {
                double u = t < .26 ? t / .114 : (t - .26) / .078;
                if (u > 1) return 0;
                flutter = .84 * flutter + .16 * air.Next();
                double hz = (t < .26 ? 2850 + 610 * Math.Sin(5.7 * u) : 3570 - 960 * u)
                    - 540 * u + 420 * flutter + 112 * Math.Sin(52 * u);
                phase += hz * Tau / SampleRate;
                double envelope = Math.Min(1, 10 * u) * Math.Pow(1 - u, .72);
                double voice = Math.Sin(phase) + .23 * Math.Sin(2 * phase) + .29 * flutter;
                return envelope * voice * (.84 + .16 * Math.Sin(32 * u) + .36 * flutter);
            });
            // A pair of impacts excites the same casting. Slightly split
            // partials beat against each other as the upper modes decay.
            Bell = Record(1.93, t => Strike(t) + .79 * Strike(t - .217));
            // A short rubber knock, then the bright, damped rail head.
            Rail = Record(.078, t => .56 * Ring(t, 182, 76)
                + .47 * Ring(t, 913, 143) + .34 * Ring(t, 2153, 184)
                + .29 * Ring(t, 3271, 287) + .28 * Ring(t - .0041, 321, 128)
                + .43 * random.Next() * Math.Exp(-393 * t));

            // The flasher closes against a metal contact, bounces once,
            // then springs back to a duller stop in the same dash housing.
            RelayOn = Record(.046, t => Contact(t) + .38 * Contact(t - .0023)
                + .33 * Ring(t - .0011, 621, 166) + .26 * random.Next() * Math.Exp(-620 * t));
            RelayOff = Record(.046, t => .52 * Contact(t * .79)
                + .56 * Ring(t - .0008, 621, 192) + .31 * Ring(t - .0044, 937, 255)
                + .17 * random.Next() * Math.Exp(-513 * t));
        }

        static double Contact(double t) => .48 * Ring(t, 1373, 286)
            + .57 * Ring(t, 2657, 443) + .29 * Ring(t, 4259, 690);

        static double Strike(double t) => t <= 0 ? 0 :
            (.44 * Ring(t, 888, 3.2) + .23 * Ring(t, 892.2, 4.6)
              + .39 * Ring(t, 1523, 4.4) + .32 * Ring(t, 2279, 6.8)
              + .15 * Ring(t, 3198, 9) + .116 * Ring(t, 4352, 19)
              + .23 * Ring(t, 573, 78)) * Math.Min(1, t * 670);

        static double Pressure(double t) => t > 0 ? Math.Exp(-5.4 * t) - Math.Exp(-48 * t) : 0;
        static double Ring(double t, double hz, double decay) =>
            t > 0 ? Math.Sin(Tau * hz * t) * Math.Exp(-decay * t) : 0;
        static double Pop(double t) =>
            t > 0 ? Math.Sin(Tau * 89 * t + 5.2 * (1 - Math.Exp(-120 * t))) * Math.Exp(-23 * t) : 0;

        static void Joints(float[] track, int count, uint seed)
        {
            var noise = new DriveNoise(seed);
            var strike = new float[240];
            for (int j = 0; j < strike.Length; j++)
            {
                double t = j / (PerMetre * 12.0);
                strike[j] = (float)(Ring(t, 152, 196) + .37 * Ring(t, 411, 196));
            }
            for (int i = 0; i < count; i++)
            {
                int at = Street + (int)((i + noise.Next() * (count == 64 ? .064f : .38f)) * Street / count);
                float load = 1 + noise.Next();
                for (int j = 0; j < strike.Length; j++)
                {
                    float kick = strike[j] * (.15f + .21f * load * load) * (1 + .22f * noise.Next());
                    track[(at + j) % Street] += kick;
                    // Sample in distance so both axles hit the same joint at
                    // the correct interval regardless of road speed.
                    track[(at + j + (int)(2.48 * PerMetre)) % Street] += .74f * kick;
                }
            }
        }

        static float[] Record(double seconds, Func<double, double> sample)
        {
            var wave = new float[(int)(SampleRate * seconds)];
            for (int i = 0; i < wave.Length; i++)
                wave[i] = (float)(sample((double)i / SampleRate)
                    * Math.Min(1, Math.Min(i / 13.0, (wave.Length - 1 - i) / 80.0)));
            return wave;
        }
    }

    internal struct DriveNoise
    {
        uint state;
        public DriveNoise(uint seed) { state = seed; }

        public float Next()
        {
            state ^= state << 13;
            state ^= state >> 17;
            state ^= state << 5;
            return (state >> 8) * (1f / 8388608f) - 1;
        }
    }
}
