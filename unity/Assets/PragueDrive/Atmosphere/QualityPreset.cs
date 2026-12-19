using System;
using UnityEngine;
using UnityEngine.Rendering.Universal;

namespace PragueDrive
{
    // Low / High / Ultra picture quality, switched at run time with F12. It sets
    // only properties that URP exposes on the live pipeline asset and on
    // QualitySettings, so PragueURP.asset and the URP global settings are not
    // edited. The shadow distance, cascades and shadow map stay with
    // PresentLook (F4), which already sets them. High equals what the build
    // ships with. The Low and Ultra values are choices to try on the Windows
    // PC (RTX 4060); their frame cost has not been measured yet.
    internal sealed class QualityPreset : IDisposable
    {
        internal const string Key = "PragueDrive.Quality.v1";
        internal const string Flag = "--prague-quality=";
        internal static readonly string[] Names = { "Low", "High", "Ultra" };

        // msaa, softShadowQuality (1 Low .. 3 High), lodBias, anisotropic, mip streaming budget in MB.
        static readonly (int msaa, int soft, float lod, AnisotropicFiltering aniso, float budget)[] Table =
        {
            (2, 1, .7f, AnisotropicFiltering.Enable, 256),
            (4, 2, 1f,  AnisotropicFiltering.Enable, 512),
            (8, 3, 1.5f, AnisotropicFiltering.ForceEnable, 1024),
        };

        readonly UniversalRenderPipelineAsset pipeline;
        readonly int msaa;
        readonly SoftShadowQuality soft;
        readonly float lod, budget;
        readonly AnisotropicFiltering aniso;

        // URP 17.3 made softShadowQuality internal, so it is reached by reflection;
        // when it is missing the setting is left alone.
        static readonly System.Reflection.PropertyInfo SoftProperty = typeof(UniversalRenderPipelineAsset).GetProperty(
            "softShadowQuality",
            System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic);

        SoftShadowQuality SoftShadows
        {
            get => SoftProperty != null && SoftProperty.GetValue(pipeline) is SoftShadowQuality q ? q : SoftShadowQuality.Medium;
            set { if (SoftProperty != null && SoftProperty.CanWrite) SoftProperty.SetValue(pipeline, value); }
        }

        internal int Level { get; private set; } = 1;
        internal string Name => Names[Level];

        internal QualityPreset()
        {
            pipeline = UnityEngine.Rendering.GraphicsSettings.currentRenderPipeline as UniversalRenderPipelineAsset;
            if (pipeline)
            {
                msaa = pipeline.msaaSampleCount;
                soft = SoftShadows;
            }
            lod = QualitySettings.lodBias;
            aniso = QualitySettings.anisotropicFiltering;
            budget = QualitySettings.streamingMipmapsMemoryBudget;
            Set(Start());
        }

        // A command-line flag wins over the saved choice: --prague-quality=Low|High|Ultra.
        static int Start()
        {
            foreach (string arg in Environment.GetCommandLineArgs())
            {
                if (!arg.StartsWith(Flag, StringComparison.Ordinal)) continue;
                int found = Array.FindIndex(Names, n => string.Equals(n, arg.Substring(Flag.Length), StringComparison.OrdinalIgnoreCase));
                if (found >= 0) return found;
            }
            int saved = PlayerPrefs.GetInt(Key, 1);
            return saved >= 0 && saved < Names.Length ? saved : 1;
        }

        internal string Cycle()
        {
            Set((Level + 1) % Names.Length);
            PlayerPrefs.SetInt(Key, Level);
            return Name;
        }

        void Set(int level)
        {
            Level = level;
            var row = Table[level];
            if (pipeline)
            {
                pipeline.msaaSampleCount = row.msaa;
                SoftShadows = (SoftShadowQuality)row.soft;
            }
            QualitySettings.lodBias = row.lod;
            QualitySettings.anisotropicFiltering = row.aniso;
            QualitySettings.streamingMipmapsMemoryBudget = row.budget;
        }

        // The pipeline asset outlives Play mode in the editor.
        public void Dispose()
        {
            if (pipeline)
            {
                pipeline.msaaSampleCount = msaa;
                SoftShadows = soft;
            }
            QualitySettings.lodBias = lod;
            QualitySettings.anisotropicFiltering = aniso;
            QualitySettings.streamingMipmapsMemoryBudget = budget;
        }
    }
}
