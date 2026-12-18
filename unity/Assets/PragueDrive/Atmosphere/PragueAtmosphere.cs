using System;
using UnityEngine;

namespace PragueDrive
{
    // One district, one sun. Shared uniforms let the whole street change
    // together without touching the materials owned by MeshLibrary.
    internal sealed class PragueAtmosphere : IDisposable
    {
        // Also the _PragueWeather values used by the sky and street shaders,
        // except Morning, which the shaders draw as dry daylight (0).
        internal enum Look { Afternoon, Overcast, BlueHour, Night, Morning }
        internal Look Current { get; private set; }

        // PresentLook thins every preset's haze by the same factor. One keeps
        // the original densities; apply the current look again after a change.
        internal float HazeScale { get; set; } = 1;
        internal string Name => Current switch
        {
            Look.Overcast => "After rain",
            Look.BlueHour => "Blue hour",
            Look.Night => "Moonlight",
            Look.Morning => "Clear morning",
            _ => "Late afternoon"
        };
        internal string RainName => Current switch
        {
            Look.Night => "Night rain",
            Look.BlueHour => "Rain at dusk",
            _ => "Rain shower"
        };

        // A shower thickens the same cloud field instead of moving the moon
        // or switching to the afternoon sky. Keep dusk's western glow intact.
        internal float Coverage(float rain) => Current == Look.Night ? .43f + .38f * rain : .43f;

        static readonly int Weather = Shader.PropertyToID("_PragueWeather");
        static readonly int Lamps = Shader.PropertyToID("_PragueLamps");
        static readonly int Head = Shader.PropertyToID("_PragueHead");
        static readonly int Forward = Shader.PropertyToID("_PragueForward");
        readonly Light sun;
        readonly Quaternion rotation;
        readonly Color light, sky, equator, ground, fog;
        readonly float intensity, strength, density;

        readonly LampField lamps = new LampField();
        readonly Vector4[] local = new Vector4[LampField.Slots];

        internal PragueAtmosphere(Light sun)
        {
            this.sun = sun;
            rotation = sun.transform.rotation;
            light = sun.color;
            intensity = sun.intensity;
            strength = sun.shadowStrength;
            sky = RenderSettings.ambientSkyColor;
            equator = RenderSettings.ambientEquatorColor;
            ground = RenderSettings.ambientGroundColor;
            fog = RenderSettings.fogColor;
            density = RenderSettings.fogDensity;
            Shader.SetGlobalFloat(Weather, 0);
        }

        internal void Collect(MeshPack.Geometry batch) => lamps.Collect(batch);

        internal string Cycle()
        {
            Apply(Current == Look.Morning ? Look.Afternoon : Current + 1);
            return Name;
        }

        internal void Apply(Look look)
        {
            if (look == Look.Afternoon) Set(rotation, light, intensity, strength, sky, equator, ground, fog, density);
            else if (look == Look.Overcast)
                Set(Quaternion.Euler(53, 63, 0), Rgb(231, 241, 255), .41f, .28f, Rgb(181, 195, 211),
                    Rgb(147, 155, 166), Rgb(96, 89, 85), Rgb(183, 197, 211), .006f);
            else if (look == Look.BlueHour)
                Set(Quaternion.Euler(18, 89, 0), Rgb(151, 181, 255), .085f, .33f, Rgb(74, 101, 139),
                    Rgb(68, 79, 106), Rgb(44, 40, 46), Rgb(94, 107, 150), .0036f);
            else if (look == Look.Night)
                Set(Quaternion.Euler(32, -122, 0), Rgb(149, 184, 255), .055f, .40f, Rgb(45, 61, 97),
                    Rgb(43, 48, 69), Rgb(31, 27, 34), Rgb(48, 57, 84), .0033f);
            else if (look == Look.Morning)
                Set(Quaternion.Euler(8.69f, -97.71f, 0), Rgb(255, 199, 146), 1.05f, .72f, Rgb(148, 179, 216),
                    Rgb(176, 161, 149), Rgb(92, 83, 77), Rgb(212, 204, 196), .0046f);
            else throw new ArgumentOutOfRangeException(nameof(look));
            Current = look;
            Shader.SetGlobalFloat(Weather, look == Look.Morning ? 0 : (float)look);
        }

        static Color Rgb(byte r, byte g, byte b) => new Color32(r, g, b, 255);

        void Set(Quaternion direction, Color tint, float power, float shadow,
                 Color upper, Color middle, Color lower, Color haze, float thickness)
        {
            if (sun)
            {
                sun.transform.rotation = direction;
                sun.color = tint;
                sun.intensity = power;
                sun.shadowStrength = shadow;
            }
            RenderSettings.ambientSkyColor = upper;
            RenderSettings.ambientEquatorColor = middle;
            RenderSettings.ambientGroundColor = lower;
            RenderSettings.fogColor = haze;
            RenderSettings.fogDensity = thickness * HazeScale;
        }

        internal void UpdateLights(Vector3 camera, in RidePose pose, bool headlights)
        {
            if (Current == Look.Afternoon || Current == Look.Morning) return;
            // Follow the actual shell, including pitch on the hillside.
            var forward = Quaternion.Euler(pose.Pitch, pose.Yaw, 0) * Vector3.forward;
            var head = new Vector3((float)pose.X, pose.BodyHeight + .508f, (float)pose.Z) + forward * (pose.Crossover ? 1.95f : pose.Body == VehicleBody.Saloon ? 2.085f : 2.12f);
            if (pose.Body != VehicleBody.Gt)
                head += Quaternion.Euler(pose.Pitch, pose.Yaw, pose.Roll) * Vector3.up * ((pose.Crossover ? .592f : .640f) - .508f);
            Shader.SetGlobalVector(Head, new Vector4(head.x, head.y, head.z, headlights ? 1 : 0));
            Shader.SetGlobalVector(Forward, forward);

            if (Current < Look.BlueHour) return;
            var nearby = lamps.Select(new System.Numerics.Vector3(camera.x, camera.y, camera.z));
            for (int i = 0; i < local.Length; i++)
            {
                var lamp = nearby[i];
                local[i] = new Vector4(lamp.X, lamp.Y, lamp.Z, lamp.W);
            }
            Shader.SetGlobalVectorArray(Lamps, local);
        }

        public void Dispose() => Apply(Look.Afternoon);
    }
}
