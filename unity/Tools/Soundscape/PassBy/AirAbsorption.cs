using System;

// Atmospheric absorption of sound, following the pure-tone formula of
// ISO 9613-1:1993 (equations 3 to 5 and B.1 for the saturation pressure).
// Written from the published equations; no third-party code.
static class AirAbsorption
{
    const double ReferencePressure = 101.325;   // kPa
    const double ReferenceTemperature = 293.15; // K
    const double TriplePoint = 273.16;          // K

    /// <summary>Attenuation in dB per metre.</summary>
    public static double DecibelsPerMetre(double hz, double celsius = 20, double humidity = 50,
                                          double kilopascal = ReferencePressure)
    {
        double t = celsius + 273.15;
        double pr = kilopascal / ReferencePressure;
        double c = -6.8346 * Math.Pow(TriplePoint / t, 1.261) + 4.6151;
        double h = humidity * Math.Pow(10, c) / pr; // molar concentration of water vapour, %
        double tr = t / ReferenceTemperature;
        double fo = pr * (24 + 4.04e4 * h * (.02 + h) / (.391 + h));
        double fn = pr / Math.Sqrt(tr) * (9 + 280 * h * Math.Exp(-4.170 * (Math.Pow(tr, -1.0 / 3) - 1)));
        double f2 = hz * hz;
        return 8.686 * f2 * (1.84e-11 / pr * Math.Sqrt(tr)
            + Math.Pow(tr, -2.5) * (.01275 * Math.Exp(-2239.1 / t) / (fo + f2 / fo)
                                  + .1068 * Math.Exp(-3352.0 / t) / (fn + f2 / fn)));
    }
}
