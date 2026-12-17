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
        public T GetComponentInChildren<T>() where T : Component => gameObject.GetComponentInChildren<T>();
    }

    class MonoBehaviour : Component { public bool isActiveAndEnabled = true; }
    class Transform : Component
    {
        internal readonly List<Transform> Children = new();
        Transform parent;
        internal Transform Parent => parent;
        public Vector3 position, localPosition;
        public Quaternion rotation, localRotation;
        public void SetParent(Transform target, bool local)
        {
            parent?.Children.Remove(this);
            parent = target;
            target.Children.Add(this);
        }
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
        public int layer = 0;
        public bool activeSelf { get; private set; } = true;
        public bool activeInHierarchy => activeSelf && (transform.Parent?.gameObject.activeInHierarchy ?? true);
        public GameObject(string name) { this.name = name; transform = AddComponent<Transform>(); }
        public void SetActive(bool active) => activeSelf = active;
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

        public T GetComponentInChildren<T>() where T : Component
        {
            var match = GetComponent<T>();
            if (match != null) return match;
            foreach (var child in transform.Children)
                if (child.GetComponentInChildren<T>() is T found) return found;
            return null;
        }
    }
    class Renderer : Component { public bool forceRenderingOff; public Bounds bounds => default; }
    readonly struct LOD
    {
        public readonly float screenRelativeTransitionHeight;
        public readonly Renderer[] renderers;
        public LOD(float height, Renderer[] renderers)
        {
            screenRelativeTransitionHeight = height;
            this.renderers = renderers;
        }
    }
    class LODGroup : Component
    {
        public LOD[] Levels { get; private set; }
        public void SetLODs(LOD[] levels) => Levels = levels;
        public void RecalculateBounds() {}
    }
    class MeshRenderer : Renderer
    {
        public Material sharedMaterial;
        public bool enabled = true;
        public Rendering.ShadowCastingMode shadowCastingMode;
        internal MaterialPropertyBlock Block { get; private set; }
        public void SetPropertyBlock(MaterialPropertyBlock block) => Block = block;
    }
    class MaterialPropertyBlock
    {
        readonly Dictionary<int, Vector4> vectors = new();
        public void SetVector(int id, Vector4 vector) => vectors[id] = vector;
        public Vector4 GetVector(int id) => vectors[id];
    }
    class Material : Object { public Material(Shader shader) {} public void SetTexture(string name, RenderTexture texture) {} }
    class Shader : Object
    {
        public bool isSupported = true;
        public static int PropertyToID(string name) => StringComparer.Ordinal.GetHashCode(name);
    }
    static class Resources { public static T Load<T>(string name) where T : new() => new T(); }
    class Camera : Component
    {
        public static Camera current;
        public bool enabled = true, isActiveAndEnabled = true, allowHDR, allowMSAA, allowDynamicResolution;
        public float aspect, fieldOfView, nearClipPlane, farClipPlane;
        public CameraClearFlags clearFlags;
        public int cullingMask;
        public RenderTexture targetTexture;
        public Matrix4x4 projectionMatrix;
        public Matrix4x4 CalculateObliqueMatrix(Vector4 clip) => new Matrix4x4 { Clip = clip };
        public static float HorizontalToVerticalFieldOfView(float h, float aspect) =>
            (float)(Math.Atan(Math.Tan(h * Math.PI / 360) / aspect) * 360 / Math.PI);
    }
    class RenderTexture : Object
    {
        bool created;
        public static RenderTexture active;
        public bool autoGenerateMips, useMipMap;
        public int antiAliasing;
        public readonly int width, height;
        public FilterMode filterMode;
        public TextureWrapMode wrapMode;
        public RenderTexture(int w,int h,int d,RenderTextureFormat f,RenderTextureReadWrite r) { width = w; height = h; }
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
    struct Bounds {}
    struct Plane {}
    struct Matrix4x4 { public Vector4 Clip; }
    static class GeometryUtility
    {
        internal static bool OnScreen = true;
        public static void CalculateFrustumPlanes(Camera camera, Plane[] planes) {}
        public static bool TestPlanesAABB(Plane[] planes, Bounds bounds) => OnScreen;
    }
    struct Vector2
    {
        public readonly float x, y;
        public Vector2(float x, float y) { this.x = x; this.y = y; }
    }
    class Mesh : Object
    {
        public int[] Triangles;
        public bool Uploaded;
        public Color32[] colors32;
        public void SetVertices(Vector3[] v) {}
        public void SetNormals(Vector3[] n) {}
        public void SetUVs(int channel, Vector2[] uv) {}
        public void SetTriangles(List<int> t, int sub) => Triangles = t.ToArray();
        public void RecalculateBounds() {}
        public void UploadMeshData(bool unreadable) => Uploaded = unreadable;
    }
    struct Color32
    {
        public readonly byte r, g, b, a;
        public Color32(byte r, byte g, byte b, byte a) { this.r = r; this.g = g; this.b = b; this.a = a; }
    }
    class MeshFilter : Component { public Mesh sharedMesh; }
    struct Vector3
    {
        public readonly float x,y,z;
        public static Vector3 zero => default;
        public static Vector3 forward => new Vector3(0, 0, 1);
        public Vector3(float x,float y,float z) { this.x=x; this.y=y; this.z=z; }
        public float sqrMagnitude => x*x+y*y+z*z;
        public Vector3 normalized => new Vector3(x / MathF.Sqrt(sqrMagnitude), y / MathF.Sqrt(sqrMagnitude), z / MathF.Sqrt(sqrMagnitude));
        public static Vector3 operator -(Vector3 a,Vector3 b) => new Vector3(a.x-b.x,a.y-b.y,a.z-b.z);
    }
    readonly struct Vector4
    {
        public readonly float x, y, z, w;
        public Vector4(float x, float y, float z, float w) { this.x=x; this.y=y; this.z=z; this.w=w; }
    }
    struct Quaternion
    {
        public Vector3 LookForward, LookUp;
        // Record the command angles on the cockpit's fixed X tilt and local Z pivots.
        internal float Pitch, Twist;
        public Quaternion(float x, float y, float z, float w) { LookForward = LookUp = default; Pitch = Twist = 0; }
        public static Quaternion LookRotation(Vector3 f, Vector3 up) => new Quaternion { LookForward = f, LookUp = up };
        public static Quaternion Euler(float p,float y,float r) => new Quaternion { Pitch = p, Twist = r };
        public static float Angle(Quaternion a,Quaternion b) => 0;
        public static Quaternion AngleAxis(float angle, Vector3 axis) => new Quaternion { Twist = axis.z * angle };
        public static Quaternion operator *(Quaternion a, Quaternion b) => new Quaternion { Pitch = a.Pitch + b.Pitch, Twist = a.Twist + b.Twist };
    }
}

namespace UnityEngine.Rendering
{
    using Universal;
    enum ShadowCastingMode { Off, On }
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
