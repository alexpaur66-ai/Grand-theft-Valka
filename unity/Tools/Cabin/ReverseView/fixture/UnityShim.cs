// Copy of Checks/Cabin/MirrorUnityShim.cs (main 5c8d8d5) with the few extra types
// CrossoverRearMirror needs: Mesh, MeshFilter, Vector2, LookRotation and readable vectors.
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
        public bool activeSelf { get; private set; } = true;
        public GameObject(string name) { this.name = name; transform = AddComponent<Transform>(); }
        public bool activeInHierarchy => activeSelf;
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
    class Renderer : Component { public bool forceRenderingOff; }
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
    struct Vector2
    {
        public readonly float x, y;
        public static Vector2 zero => default;
        public Vector2(float x, float y) { this.x = x; this.y = y; }
    }
    class Mesh : Object
    {
        public Vector3[] Vertices, Normals; public Vector2[] Uvs; public int[] Triangles; public bool Uploaded;
        public void SetVertices(Vector3[] v) => Vertices = v;
        public void SetNormals(Vector3[] n) => Normals = n;
        public void SetUVs(int channel, Vector2[] uv) => Uvs = uv;
        public void SetTriangles(List<int> t, int sub) => Triangles = t.ToArray();
        public void RecalculateBounds() {}
        public void UploadMeshData(bool unreadable) => Uploaded = unreadable;
    }
    class MeshFilter : Component { public Mesh sharedMesh; }
    struct Vector3
    {
        public readonly float x,y,z;
        public static Vector3 zero => default;
        public static Vector3 forward => new Vector3(0, 0, 1);
        public Vector3(float x,float y,float z) { this.x=x; this.y=y; this.z=z; }
        public float sqrMagnitude => x*x+y*y+z*z;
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
        public static Quaternion LookRotation(Vector3 f, Vector3 up) => new Quaternion { LookForward = f, LookUp = up };
        public Quaternion(float x, float y, float z, float w) { LookForward = LookUp = default; }
        public static Quaternion Euler(float p,float y,float r) => default;
        public static float Angle(Quaternion a,Quaternion b) => 0;
        public static Quaternion AngleAxis(float angle, Vector3 axis) => default;
        public static Quaternion operator *(Quaternion a, Quaternion b) => default;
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
