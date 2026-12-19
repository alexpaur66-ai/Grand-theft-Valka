// Stand-ins for the UnityEngine, SRP core and URP members PresentLook.cs uses.
// Names, member kinds and signatures follow Unity 6000.3 / URP 17.3 sources
// (Graphics repository, branch 6000.3/staging). They store values only.
using System;
using System.Collections.Generic;

namespace UnityEngine
{
    public class Object
    {
        public static implicit operator bool(Object o) => o != null;
    }

    public class ScriptableObject : Object
    {
        public static T CreateInstance<T>() where T : ScriptableObject, new() => new T();
    }

    public class Component : Object
    {
        internal readonly List<Component> siblings = new List<Component>();
        public bool TryGetComponent<T>(out T component) where T : Component
        {
            foreach (var c in siblings)
                if (c is T t) { component = t; return true; }
            component = null;
            return false;
        }
    }

    public class Behaviour : Component { }
    public class MonoBehaviour : Behaviour { }
    public sealed class Camera : Behaviour { }
}

namespace UnityEngine.Rendering
{
    public struct ScriptableRenderContext { }

    public abstract class RenderPipelineAsset : ScriptableObject { }

    public static class GraphicsSettings
    {
        public static RenderPipelineAsset currentRenderPipeline { get; set; }
    }

    public static class RenderPipelineManager
    {
        public static event Action<ScriptableRenderContext, Camera> beginCameraRendering;
        // Test hook: what URP does before rendering each camera.
        public static void Begin(Camera camera) => beginCameraRendering?.Invoke(default, camera);
        public static int Listeners => beginCameraRendering?.GetInvocationList().Length ?? 0;
    }

    public abstract class VolumeParameter<T>
    {
        public bool overrideState;
        public T value;
        protected VolumeParameter(T value) { this.value = value; }
        public void Override(T x) { overrideState = true; value = x; }
    }

    public class FloatParameter : VolumeParameter<float> { public FloatParameter(float v) : base(v) { } }
    public class MinFloatParameter : FloatParameter { public MinFloatParameter(float v, float min) : base(v) { } }
    public class ClampedFloatParameter : FloatParameter { public ClampedFloatParameter(float v, float min, float max) : base(v) { } }

    public class VolumeComponent : ScriptableObject
    {
        public bool active = true;
    }

    public sealed class VolumeProfile : ScriptableObject
    {
        public List<VolumeComponent> components = new List<VolumeComponent>();
        public T Add<T>(bool overrides = false) where T : VolumeComponent, new()
        {
            if (components.Exists(c => c is T)) throw new InvalidOperationException("Component already exists in the volume");
            var c = new T();
            components.Add(c);
            return c;
        }
        public bool Has<T>() where T : VolumeComponent => components.Exists(c => c is T);
        public bool TryGet<T>(out T component) where T : VolumeComponent
        {
            foreach (var c in components)
                if (c is T t) { component = t; return true; }
            component = null;
            return false;
        }
    }
}

namespace UnityEngine.Rendering.Universal
{
    public enum TonemappingMode { None, Neutral, ACES, Custom }
    public enum ColorGradingMode { LowDynamicRange, HighDynamicRange }

    public sealed class TonemappingModeParameter : VolumeParameter<TonemappingMode>
    {
        public TonemappingModeParameter(TonemappingMode v) : base(v) { }
    }

    public sealed class Tonemapping : VolumeComponent
    {
        public TonemappingModeParameter mode = new TonemappingModeParameter(TonemappingMode.None);
    }

    public sealed class ColorAdjustments : VolumeComponent
    {
        public FloatParameter postExposure = new FloatParameter(0);
        public ClampedFloatParameter contrast = new ClampedFloatParameter(0, -100, 100);
        public ClampedFloatParameter saturation = new ClampedFloatParameter(0, -100, 100);
    }

    public sealed class Bloom : VolumeComponent
    {
        public MinFloatParameter threshold = new MinFloatParameter(.9f, 0);
        public MinFloatParameter intensity = new MinFloatParameter(0, 0);
        public ClampedFloatParameter scatter = new ClampedFloatParameter(.7f, 0, 1);
    }

    public sealed class FilmGrain : VolumeComponent { }
    public sealed class Vignette : VolumeComponent { }

    public abstract class ScriptableRendererFeature : ScriptableObject
    {
        bool m_Active = true;
        public bool isActive => m_Active;
        public void SetActive(bool active) { m_Active = active; }
    }

    public class ScreenSpaceAmbientOcclusion : ScriptableRendererFeature { }

    public abstract class ScriptableRendererData : ScriptableObject
    {
        public List<ScriptableRendererFeature> rendererFeatures { get; } = new List<ScriptableRendererFeature>();
    }

    public class UniversalRendererData : ScriptableRendererData { }

    public class UniversalRenderPipelineAsset : RenderPipelineAsset
    {
        internal ScriptableRendererData[] m_RendererDataList = new ScriptableRendererData[1];
        public ReadOnlySpan<ScriptableRendererData> rendererDataList => m_RendererDataList;
        float m_ShadowDistance = 90;
        int m_ShadowCascadeCount = 2;
        public float shadowDistance { get => m_ShadowDistance; set => m_ShadowDistance = Math.Max(0, value); }
        public int shadowCascadeCount
        {
            get => m_ShadowCascadeCount;
            set
            {
                if (value < 1 || value > 4) throw new ArgumentException($"Value ({value}) needs to be between 1 and 4.");
                m_ShadowCascadeCount = value;
            }
        }
        public Vector3 cascade4Split { get; set; } = new Vector3(.067f, .2f, .467f);
        public float cascadeBorder { get; set; } = .12f;
        public int mainLightShadowmapResolution { get; set; } = 2048;
        public ColorGradingMode colorGradingMode { get; set; } = ColorGradingMode.LowDynamicRange;
    }

    public sealed class UniversalAdditionalCameraData : MonoBehaviour
    {
        public bool renderPostProcessing;
    }
}
