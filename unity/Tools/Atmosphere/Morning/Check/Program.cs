// Prints one line per preset: every value PragueAtmosphere writes, with floats
// as exact hexadecimal bit patterns so "unchanged" means bit-identical.
using System;
using System.Globalization;
using System.Text;
using UnityEngine;

namespace PragueDrive
{
    static class Program
    {
        static string F(float v) => BitConverter.SingleToInt32Bits(v).ToString("x8") + "(" + v.ToString("R", CultureInfo.InvariantCulture) + ")";
        static string C(Color c) => F(c.r) + "," + F(c.g) + "," + F(c.b) + "," + F(c.a);

        static int Main()
        {
            // The scene values PragueGame sets before creating the atmosphere.
            var sun = new Light { color = new Color32(255, 223, 177, 255), intensity = 1.45f, shadowStrength = .9f };
            sun.transform.rotation = Quaternion.Euler(31, 55, 0);
            RenderSettings.ambientSkyColor = new Color32(177, 201, 223, 255);
            RenderSettings.ambientEquatorColor = new Color32(184, 151, 124, 255);
            RenderSettings.ambientGroundColor = new Color32(104, 83, 69, 255);
            RenderSettings.fogColor = new Color32(231, 199, 157, 255);
            RenderSettings.fogDensity = .004f;
            var atmosphere = new PragueAtmosphere(sun);
            int weather = Shader.PropertyToID("_PragueWeather");

            foreach (PragueAtmosphere.Look look in Enum.GetValues(typeof(PragueAtmosphere.Look)))
            {
                atmosphere.Apply(look);
                var q = sun.transform.rotation;
                var toward = q * Vector3.forward;
                var line = new StringBuilder();
                line.Append("look=").Append(look).Append(" value=").Append((int)look)
                    .Append(" name=").Append(atmosphere.Name.Replace(' ', '_'))
                    .Append(" rain=").Append(atmosphere.RainName.Replace(' ', '_'))
                    .Append(" weather=").Append(F(Shader.Floats[weather]))
                    .Append(" euler=").Append(F(q.Angles.x)).Append(',').Append(F(q.Angles.y)).Append(',').Append(F(q.Angles.z))
                    .Append(" light_dir=").Append(F(toward.x)).Append(',').Append(F(toward.y)).Append(',').Append(F(toward.z))
                    .Append(" tint=").Append(C(sun.color))
                    .Append(" intensity=").Append(F(sun.intensity))
                    .Append(" shadow=").Append(F(sun.shadowStrength))
                    .Append(" sky=").Append(C(RenderSettings.ambientSkyColor))
                    .Append(" equator=").Append(C(RenderSettings.ambientEquatorColor))
                    .Append(" ground=").Append(C(RenderSettings.ambientGroundColor))
                    .Append(" fog=").Append(C(RenderSettings.fogColor))
                    .Append(" density=").Append(F(RenderSettings.fogDensity))
                    .Append(" coverage0=").Append(F(atmosphere.Coverage(0)))
                    .Append(" coverage1=").Append(F(atmosphere.Coverage(1)));
                Console.WriteLine(line);
            }

            atmosphere.Apply(PragueAtmosphere.Look.Afternoon);
            var cycle = new StringBuilder("cycle=Afternoon");
            int count = Enum.GetValues(typeof(PragueAtmosphere.Look)).Length;
            for (int i = 0; i < count; i++) { atmosphere.Cycle(); cycle.Append('>').Append(atmosphere.Current); }
            Console.WriteLine(cycle);
            atmosphere.Dispose();
            Console.WriteLine("dispose=" + atmosphere.Current + " weather=" + F(Shader.Floats[weather]));
            return 0;
        }
    }
}
