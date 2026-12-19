using System;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace PragueDrive
{
    // Present-day light for the street camera. The haze thins to distant air,
    // shadows reach the far end of the street, screen-space ambient occlusion
    // grounds walls, kerbs and cars, and the film grain and vignette go. The
    // surfaces keep their own tone curve (Expose in PragueSurface). URP's ACES
    // darkens night shadows, and its HDR grading is stripped from builds
    // whose pipeline asset grades in LDR (Build 3 on the PC came out crushed). F4 switches back to the original
    // look; "--prague-look-original" starts a player in it.
    //
    // The numbers below are first estimates. Tune them on the Windows PC,
    // where the frame cost of each change can be measured.
    internal sealed class PresentLook : IDisposable
    {
        internal const string OriginalFlag = "--prague-look-original";

        // Afternoon haze .004 becomes .00168: about 37 % at 400 m instead of 92 %.
        const float Haze = .42f;
        // Four cascades, ending at roughly 16, 47, 117 and 260 m.
        const float ShadowReach = 260;
        static readonly Vector3 Splits = new Vector3(.06f, .18f, .45f);
        const int ShadowMap = 4096;
        // Saturation only. Contrast around mid grey pushes night shadows to
        // black: an offline estimate put 15 % of a night frame below 10 of 255
        // at +8, against none in the original look.
        const float Saturation = 10;

        readonly PragueAtmosphere atmosphere;
        readonly UniversalRenderPipelineAsset pipeline;
        readonly ScriptableRendererFeature occlusion;
        readonly ColorAdjustments colour;
        readonly FilmGrain grain;
        readonly Vignette vignette;

        readonly float reach, border;
        readonly int cascades, shadowMap;
        readonly Vector3 splits;
        readonly bool occluding;

        internal bool Present { get; private set; }
        internal string Name => Present ? "Present-day light" : "Original light";

        internal PresentLook(VolumeProfile profile, PragueAtmosphere atmosphere)
        {
            this.atmosphere = atmosphere;
            profile.TryGet(out grain);
            profile.TryGet(out vignette);
            colour = profile.Add<ColorAdjustments>();
            colour.saturation.Override(Saturation);

            pipeline = GraphicsSettings.currentRenderPipeline as UniversalRenderPipelineAsset;
            if (pipeline)
            {
                reach = pipeline.shadowDistance;
                cascades = pipeline.shadowCascadeCount;
                splits = pipeline.cascade4Split;
                border = pipeline.cascadeBorder;
                shadowMap = pipeline.mainLightShadowmapResolution;
                foreach (var data in pipeline.rendererDataList)
                {
                    if (!data) continue;
                    foreach (var feature in data.rendererFeatures)
                        if (feature is ScreenSpaceAmbientOcclusion) occlusion = feature;
                }
                if (occlusion) occluding = occlusion.isActive;
            }

            Set(Array.IndexOf(Environment.GetCommandLineArgs(), OriginalFlag) < 0);
        }

        internal string Toggle()
        {
            Set(!Present);
            return Name;
        }

        void Set(bool present)
        {
            Present = present;
            colour.active = present;
            if (grain) grain.active = !present;
            if (vignette) vignette.active = !present;
            atmosphere.HazeScale = present ? Haze : 1;
            atmosphere.Apply(atmosphere.Current);

            if (!pipeline) return;
            pipeline.shadowDistance = present ? ShadowReach : reach;
            pipeline.shadowCascadeCount = present ? 4 : cascades;
            pipeline.cascade4Split = present ? Splits : splits;
            pipeline.cascadeBorder = present ? .1f : border;
            pipeline.mainLightShadowmapResolution = present ? ShadowMap : shadowMap;
            // The feature stays active in the renderer asset so a build keeps
            // its shader variants. The original look switches it off here.
            if (occlusion) occlusion.SetActive(present && occluding);
        }

        // The pipeline and renderer assets outlive Play mode in the editor.
        public void Dispose()
        {
            if (!pipeline) return;
            pipeline.shadowDistance = reach;
            pipeline.shadowCascadeCount = cascades;
            pipeline.cascade4Split = splits;
            pipeline.cascadeBorder = border;
            pipeline.mainLightShadowmapResolution = shadowMap;
            if (occlusion) occlusion.SetActive(occluding);
        }
    }
}
