// Minimal stand-in for the URP capture API used by CabinMirror. See MirrorFixture for state and fault checks.
using System;
using System.Collections.Generic;

namespace UnityEngine
{
    class Object
    {
        public string name;
        public bool destroyed;
        public static implicit operator bool(Object o) => o != null && !o.destroyed;
        public static void Destroy(Object o)
        {
            o.destroyed = true;
            if (o is GameObject sceneObject)
                foreach (var component in sceneObject.Components) component.destroyed = true;
        }
    }

    class Component : Object
    {
        public GameObject gameObject;
        public Transform transform => gameObject.transform;
        public T GetComponent<T>() where T : Component => gameObject.GetComponent<T>();
    }

    class MonoBehaviour : Component { public bool isActiveAndEnabled = true; }
    class Transform : Component
    {
        internal readonly List<Transform> Children = new();
        public Vector3 position;
        public Quaternion rotation;
        public void SetParent(Transform parent, bool local) => parent.Children.Add(this);
        public void SetLocalPositionAndRotation(Vector3 p, Quaternion q) { position = p; rotation = q; }
        public Transform Find(string path)
        {
            int slash = path.IndexOf('/');
            if (slash < 0)
                return Children.Find(t => t.gameObject.name == path);
            string head = path.Substring(0, slash);
            return Children.Find(t => t.gameObject.name == head)?.Find(path.Substring(slash + 1));
        }
        public void GetComponentsInChildren<T>(bool inactive, List<T> target) where T : Component
        {
            foreach (var component in gameObject.Components)
                if (component is T match) target.Add(match);
            foreach (var child in Children) child.GetComponentsInChildren(inactive, target);
        }
    }

    class GameObject : Object
    {
        public readonly List<Component> Components = new();
        public Transform transform;
        public GameObject(string name) { this.name = name; transform = AddComponent<Transform>(); }
        public T AddComponent<T>() where T : Component, new()
        {
            var c = new T {gameObject = this};
            Components.Add(c);
            return c;
        }
        public T GetComponent<T>() where T : Component
        {
            foreach (var c in Components) if (c is T match) return match;
            return null;
        }
    }
    class Renderer : Component { public bool forceRenderingOff; }
    class MeshRenderer : Renderer { public Material sharedMaterial; }
    class Material : Object { public Material(Shader shader) {} public void SetTexture(string name, RenderTexture texture) {} }
    class Shader : Object { public bool isSupported = true; }
    static class Resources { public static T Load<T>(string name) where T : new() => new T(); }
    class Camera : Component
    {
        public static Camera current;
        public bool enabled = true, isActiveAndEnabled = true, allowHDR, allowMSAA, allowDynamicResolution;
        public float aspect, fieldOfView, nearClipPlane, farClipPlane;
        public CameraClearFlags clearFlags;
        public int cullingMask;
        public RenderTexture targetTexture;
        public static float HorizontalToVerticalFieldOfView(float h, float aspect) => h / aspect;
    }
    class RenderTexture : Object
    {
        bool created;
        public static RenderTexture active;
        public bool autoGenerateMips, useMipMap;
        public int antiAliasing;
        public FilterMode filterMode;
        public TextureWrapMode wrapMode;
        public RenderTexture(int w,int h,int d,RenderTextureFormat f,RenderTextureReadWrite r) {}
        public bool IsCreated() => created;
        public bool Create() => created = true;
        public void Release() => created = false;
    }
    static class Time { public static int frameCount; public static double unscaledTimeAsDouble; }
    static class Application { public static bool isBatchMode; }
    static class Debug { public static void LogWarning(string value) {} }
    enum CameraClearFlags { Skybox }
    enum RenderTextureFormat { ARGB32 }
    enum RenderTextureReadWrite { sRGB }
    enum FilterMode { Bilinear }
    enum TextureWrapMode { Clamp }
    struct Vector3
    {
        readonly float x,y,z;
        public Vector3(float x,float y,float z) { this.x=x; this.y=y; this.z=z; }
        public float sqrMagnitude => x*x+y*y+z*z;
        public static Vector3 operator -(Vector3 a,Vector3 b) => new Vector3(a.x-b.x,a.y-b.y,a.z-b.z);
    }
    struct Quaternion
    {
        public static Quaternion Euler(float p,float y,float r) => default;
        public static float Angle(Quaternion a,Quaternion b) => 0;
    }
}

namespace UnityEngine.Rendering
{
    using Universal;
    static class RenderPipeline
    {
        public static bool Available = true;
        public static Action<Camera, UniversalRenderPipeline.SingleCameraRequest> OnRender;
        public static bool SupportsRenderRequest(Camera camera, UniversalRenderPipeline.SingleCameraRequest request) => Available;
        public static void SubmitRenderRequest(Camera camera, UniversalRenderPipeline.SingleCameraRequest request) => OnRender(camera,request);
    }
    static class RenderPipelineManager { public static Object currentPipeline = new UniversalRenderPipeline(); }
}

namespace UnityEngine.Rendering.Universal
{
    class UniversalRenderPipeline : Object
    {
        public class SingleCameraRequest { public RenderTexture destination; }
    }
    class UniversalAdditionalCameraData : Component
    {
        public object scriptableRenderer = new();
        public CameraRenderType renderType;
        public bool renderPostProcessing, renderShadows, allowXRRendering;
        public CameraOverrideOption requiresColorOption, requiresDepthOption;
    }
    enum CameraRenderType { Base }
    enum CameraOverrideOption { Off }
}
