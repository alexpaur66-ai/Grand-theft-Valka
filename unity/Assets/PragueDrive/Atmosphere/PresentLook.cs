using System;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace PragueDrive
{
    // Present-day light for the street camera. The surfaces hand linear light
    // to URP's tone mapping, so bloom sees real highlights. The haze thins to
    // distant air, shadows reach the far end of the street and screen-space
    // ambient occlusion grounds walls, kerbs and cars. F4 switches back to
    // the original look; "--prague-look-original" starts a player in it.
    //
    // The numbers below are first estimates. Tune them on the Windows PC,
    // where the frame cost of each change can be measured.
    internal sealed class PresentLook : IDisposable
    {
        internal const string OriginalFlag = "--prague-look-original";
        static readonly int LinearOut = Shader.PropertyToID("_PragueLinearOut");

        // Afternoon haze .004 becomes .00168: about 37 % at 400 m instead of 92 %.
        const float Haze = .42f;
        // Four cascades, ending at roughly 16, 47, 117 and 260 m.
        const float ShadowReach = 260;
        static readonly Vector3 Splits = new Vector3(.06f, .18f, .45f);
        const int ShadowMap = 4096;
        // URP's ACES curve sits darker than the in-shader curve it replaces.
        const float Exposure = .5f;

        readonly PragueAtmosphere atmosphere;
        readonly UniversalRenderPipelineAsset pipeline;
        readonly ScriptableRendererFeature occlusion;
        readonly Tonemapping tone;
        readonly ColorAdjustments colour;
        readonly Bloom bloom;
        readonly FilmGrain grain;
        readonly Vignette vignette;

        readonly float reach, border, threshold, glow, scatter;
        readonly int cascades, shadowMap;
        readonly Vector3 splits;
        readonly ColorGradingMode grading;
        readonly bool occluding;

        internal bool Present { get; private set; }
        internal string Name => Present ? "Present-day light" : "Original light";

        internal PresentLook(VolumeProfile profile, PragueAtmosphere atmosphere)
        {
            this.atmosphere = atmosphere;
            profile.TryGet(out bloom);
            profile.TryGet(out grain);
            profile.TryGet(out vignette);
            tone = profile.Add<Tonemapping>();
            tone.mode.Override(TonemappingMode.ACES);
            colour = profile.Add<ColorAdjustments>();
            colour.postExposure.Override(Exposure);
            colour.contrast.Override(12);
            colour.saturation.Override(14);
            if (bloom)
            {
                threshold = bloom.threshold.value;
                glow = bloom.intensity.value;
                scatter = bloom.scatter.value;
            }

            pipeline = GraphicsSettings.currentRenderPipeline as UniversalRenderPipelineAsset;
            if (pipeline)
            {
                reach = pipeline.shadowDistance;
                cascades = pipeline.shadowCascadeCount;
                splits = pipeline.cascade4Split;
                border = pipeline.cascadeBorder;
                shadowMap = pipeline.mainLightShadowmapResolution;
                grading = pipeline.colorGradingMode;
                foreach (var data in pipeline.rendererDataList)
                {
                    if (!data) continue;
                    foreach (var feature in data.rendererFeatures)
                        if (feature is ScreenSpaceAmbientOcclusion) occlusion = feature;
                }
                if (occlusion) occluding = occlusion.isActive;
            }

            Set(Array.IndexOf(Environment.GetCommandLineArgs(), OriginalFlag) < 0);
            RenderPipelineManager.beginCameraRendering += BeforeCamera;
        }

        // Linear output needs the camera's tone mapping. A camera without
        // post-processing (K's clear lens, the rear-view mirror) keeps the
        // in-shader curve. URP submits each camera before starting the next.
        void BeforeCamera(ScriptableRenderContext context, Camera camera)
        {
            bool post = camera.TryGetComponent(out UniversalAdditionalCameraData data) && data.renderPostProcessing;
            Shader.SetGlobalFloat(LinearOut, Present && post ? 1 : 0);
        }

        internal string Toggle()
        {
            Set(!Present);
            return Name;
        }

        void Set(bool present)
        {
            Present = present;
            tone.active = present;
            colour.active = present;
            if (grain) grain.active = !present;
            if (vignette) vignette.active = !present;
            if (bloom)
            {
                // Linear output lets highlights pass 1, so bloom can start there.
                bloom.threshold.Override(present ? 1.05f : threshold);
                bloom.intensity.Override(present ? .32f : glow);
                bloom.scatter.Override(present ? .62f : scatter);
            }
            atmosphere.HazeScale = present ? Haze : 1;
            atmosphere.Apply(atmosphere.Current);

            if (!pipeline) return;
            pipeline.colorGradingMode = present ? ColorGradingMode.HighDynamicRange : grading;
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
            RenderPipelineManager.beginCameraRendering -= BeforeCamera;
            Shader.SetGlobalFloat(LinearOut, 0);
            if (!pipeline) return;
            pipeline.colorGradingMode = grading;
            pipeline.shadowDistance = reach;
            pipeline.shadowCascadeCount = cascades;
            pipeline.cascade4Split = splits;
            pipeline.cascadeBorder = border;
            pipeline.mainLightShadowmapResolution = shadowMap;
            if (occlusion) occlusion.SetActive(occluding);
        }
    }
}
