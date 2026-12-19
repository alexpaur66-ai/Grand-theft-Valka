// Drives PresentLook the way PragueGame does and checks every value it
// writes, the F4 switch both ways and the restore on exit. Exit 0 = pass.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace PragueDrive
{
    static class Program
    {
        static readonly List<string> failures = new List<string>();
        static void Expect(bool ok, string what) { if (!ok) failures.Add(what); }
        static bool Near(float a, float b) => Math.Abs(a - b) <= 1e-7f * Math.Max(1, Math.Abs(b));

        static int Main(string[] args)
        {
            bool startOriginal = Array.IndexOf(Environment.GetCommandLineArgs(), PresentLook.OriginalFlag) >= 0;

            // The scene PragueGame.SetScene builds before PresentLook.
            var sun = new Light { color = new Color32(255, 223, 177, 255), intensity = 1.45f, shadowStrength = .9f };
            sun.transform.rotation = Quaternion.Euler(31, 55, 0);
            RenderSettings.fogColor = new Color32(231, 199, 157, 255);
            RenderSettings.fogDensity = .004f;
            var film = ScriptableObject.CreateInstance<VolumeProfile>();
            var bloom = film.Add<Bloom>();
            bloom.threshold.Override(.95f);
            bloom.intensity.Override(.19f);
            bloom.scatter.Override(.48f);
            var grain = film.Add<FilmGrain>();
            var vignette = film.Add<Vignette>();
            var atmosphere = new PragueAtmosphere(sun);

            // PragueURP.asset and PragueRenderer.asset as committed.
            var renderer = ScriptableObject.CreateInstance<UniversalRendererData>();
            var ssao = ScriptableObject.CreateInstance<ScreenSpaceAmbientOcclusion>();
            renderer.rendererFeatures.Add(ssao);
            var pipeline = ScriptableObject.CreateInstance<UniversalRenderPipelineAsset>();
            pipeline.m_RendererDataList[0] = renderer;
            pipeline.shadowDistance = 90;
            pipeline.shadowCascadeCount = 2;
            var splits = pipeline.cascade4Split;
            GraphicsSettings.currentRenderPipeline = pipeline;

            var street = new Camera();
            var lens = new UniversalAdditionalCameraData { renderPostProcessing = true };
            street.siblings.Add(lens);
            var mirror = new Camera();
            int linear = Shader.PropertyToID("_PragueLinearOut");

            var look = new PresentLook(film, atmosphere);
            Expect(RenderPipelineManager.Listeners == 1, "one camera hook");

            void CheckPresent(string when)
            {
                Expect(look.Present && look.Name == "Present-day light", when + ": present name");
                Expect(Near(RenderSettings.fogDensity, .004f * .42f), when + ": haze density " + RenderSettings.fogDensity);
                Expect(!grain.active && !vignette.active, when + ": grain and vignette off");
                film.TryGet(out Tonemapping tone);
                film.TryGet(out ColorAdjustments colour);
                Expect(tone != null && tone.active && tone.mode.overrideState && tone.mode.value == TonemappingMode.ACES, when + ": ACES on");
                Expect(colour != null && colour.active && colour.postExposure.overrideState, when + ": colour adjustments on");
                Expect(Near(bloom.threshold.value, 1.05f) && Near(bloom.intensity.value, .32f), when + ": bloom");
                Expect(pipeline.colorGradingMode == ColorGradingMode.HighDynamicRange, when + ": HDR grading");
                Expect(pipeline.shadowDistance == 260 && pipeline.shadowCascadeCount == 4, when + ": shadow reach and cascades");
                Expect(pipeline.mainLightShadowmapResolution == 4096, when + ": shadow map");
                Expect(ssao.isActive, when + ": SSAO on");
                RenderPipelineManager.Begin(street);
                Expect(Shader.Floats[linear] == 1, when + ": street camera gets linear output");
                RenderPipelineManager.Begin(mirror);
                Expect(Shader.Floats[linear] == 0, when + ": camera without post keeps the shader curve");
                lens.renderPostProcessing = false;
                RenderPipelineManager.Begin(street);
                Expect(Shader.Floats[linear] == 0, when + ": clear lens keeps the shader curve");
                lens.renderPostProcessing = true;
            }

            void CheckOriginal(string when)
            {
                Expect(!look.Present && look.Name == "Original light", when + ": original name");
                Expect(RenderSettings.fogDensity == .004f, when + ": haze density " + RenderSettings.fogDensity);
                Expect(grain.active && vignette.active, when + ": grain and vignette on");
                film.TryGet(out Tonemapping tone);
                film.TryGet(out ColorAdjustments colour);
                Expect(!tone.active && !colour.active, when + ": no post tone mapping");
                Expect(bloom.threshold.value == .95f && bloom.intensity.value == .19f && bloom.scatter.value == .48f, when + ": bloom restored");
                Expect(pipeline.colorGradingMode == ColorGradingMode.LowDynamicRange, when + ": LDR grading");
                Expect(pipeline.shadowDistance == 90 && pipeline.shadowCascadeCount == 2, when + ": shadows restored");
                Expect(pipeline.cascade4Split.x == splits.x && pipeline.mainLightShadowmapResolution == 2048, when + ": splits and map restored");
                Expect(!ssao.isActive, when + ": SSAO off");
                RenderPipelineManager.Begin(street);
                Expect(Shader.Floats[linear] == 0, when + ": shader curve");
            }

            if (startOriginal) CheckOriginal("start"); else CheckPresent("start");
            Console.WriteLine(look.Toggle());
            if (startOriginal) CheckPresent("after F4"); else CheckOriginal("after F4");
            Console.WriteLine(look.Toggle());
            if (startOriginal) CheckOriginal("after F4 twice"); else CheckPresent("after F4 twice");

            // A preset change keeps the scale; Y cycles through all five.
            // Densities from PragueAtmosphere.Apply.
            var preset = new Dictionary<PragueAtmosphere.Look, float>
            {
                [PragueAtmosphere.Look.Afternoon] = .004f, [PragueAtmosphere.Look.Overcast] = .006f,
                [PragueAtmosphere.Look.BlueHour] = .0036f, [PragueAtmosphere.Look.Night] = .0033f,
                [PragueAtmosphere.Look.Morning] = .0046f
            };
            for (int i = 0; i < 5; i++)
            {
                atmosphere.Cycle();
                float expected = preset[atmosphere.Current] * (look.Present ? .42f : 1);
                Expect(Near(RenderSettings.fogDensity, expected), "preset " + atmosphere.Current + " density " + RenderSettings.fogDensity + ", expected " + expected);
            }

            look.Dispose();
            Expect(RenderPipelineManager.Listeners == 0, "hook removed");
            Expect(Shader.Floats[linear] == 0, "linear output cleared");
            Expect(pipeline.shadowDistance == 90 && pipeline.shadowCascadeCount == 2 && pipeline.mainLightShadowmapResolution == 2048
                   && pipeline.colorGradingMode == ColorGradingMode.LowDynamicRange, "pipeline asset restored on exit");
            Expect(ssao.isActive, "SSAO left active in the renderer asset so builds keep its variants");
            atmosphere.Dispose();

            foreach (var f in failures) Console.WriteLine("FAIL " + f);
            Console.WriteLine(failures.Count == 0 ? (startOriginal ? "ok original start" : "ok present start") : failures.Count + " failed");
            return failures.Count == 0 ? 0 : 1;
        }
    }
}
