// Minimal stand-ins for the UnityEngine members the street-event view, runner and bridge
// use, with Unity's real signatures. They keep a scene graph and a count of live objects;
// nothing renders. This proves the Unity files compile against that API surface and that
// the view destroys everything it creates. It does not prove how anything looks or that
// the real API behaves the same: that needs the Unity editor or a build.
using System;
using System.Collections.Generic;

namespace UnityEngine
{
    public struct Vector3
    {
        public float x, y, z;
        public Vector3(float x, float y, float z) { this.x = x; this.y = y; this.z = z; }
        public static Vector3 zero => new Vector3(0, 0, 0);
        public static Vector3 up => new Vector3(0, 1, 0);
        public static Vector3 right => new Vector3(1, 0, 0);
        public float magnitude => (float)Math.Sqrt(x * x + y * y + z * z);
        public static Vector3 operator +(Vector3 a, Vector3 b) => new Vector3(a.x + b.x, a.y + b.y, a.z + b.z);
        public static Vector3 operator -(Vector3 a, Vector3 b) => new Vector3(a.x - b.x, a.y - b.y, a.z - b.z);
        public static Vector3 operator *(Vector3 a, float f) => new Vector3(a.x * f, a.y * f, a.z * f);
        public static Vector3 operator /(Vector3 a, float f) => new Vector3(a.x / f, a.y / f, a.z / f);
    }
    public struct Vector4 { public float x, y, z, w; public Vector4(float x, float y, float z, float w) { this.x = x; this.y = y; this.z = z; this.w = w; } }
    public struct Color
    {
        public float r, g, b, a;
        public Color(float r, float g, float b, float a) { this.r = r; this.g = g; this.b = b; this.a = a; }
        public Color(float r, float g, float b) : this(r, g, b, 1) { }
        public Color linear => this;
    }
    public struct Rect
    {
        public float x, y, width, height;
        public Rect(float x, float y, float width, float height) { this.x = x; this.y = y; this.width = width; this.height = height; }
    }
    public struct Quaternion
    {
        public static Quaternion identity => default;
        public static Quaternion Euler(float x, float y, float z) => default;
        public static Quaternion AngleAxis(float angle, Vector3 axis) => default;
        public static Quaternion FromToRotation(Vector3 from, Vector3 to) => default;
        public static Quaternion LookRotation(Vector3 forward) => default;
        public static Quaternion operator *(Quaternion a, Quaternion b) => default;
    }

    public static class Mathf
    {
        public const float Deg2Rad = (float)(Math.PI / 180), Rad2Deg = (float)(180 / Math.PI);
        public static float Sin(float f) => (float)Math.Sin(f);
        public static float Cos(float f) => (float)Math.Cos(f);
        public static float Tan(float f) => (float)Math.Tan(f);
        public static float Atan(float f) => (float)Math.Atan(f);
        public static float Atan2(float y, float x) => (float)Math.Atan2(y, x);
        public static float Sqrt(float f) => (float)Math.Sqrt(f);
        public static float Abs(float f) => Math.Abs(f);
        public static float Min(float a, float b) => Math.Min(a, b);
        public static float Max(float a, float b) => Math.Max(a, b);
        public static int Max(int a, int b) => Math.Max(a, b);
        public static float Clamp(float v, float lo, float hi) => Math.Max(lo, Math.Min(hi, v));
        public static int Clamp(int v, int lo, int hi) => Math.Max(lo, Math.Min(hi, v));
        public static int RoundToInt(float f) => (int)Math.Round(f);
        public static float Repeat(float t, float length) => t - (float)Math.Floor(t / length) * length;
        public static float DeltaAngle(float a, float b) { float d = Repeat(b - a, 360); return d > 180 ? d - 360 : d; }
    }

    public class Object
    {
        public string name;
        public bool Destroyed;
        public static implicit operator bool(Object o) => o != null && !o.Destroyed;
        public static void Destroy(Object o)
        {
            if (o == null || o.Destroyed) return;
            o.Destroyed = true;
            if (o is GameObject g) foreach (var child in g.transform.children) Destroy(child.gameObject);
        }
        public static T FindFirstObjectByType<T>() where T : Object => null;
        public static Transform Instantiate(Transform original, Transform parent, bool worldPositionStays)
        {
            var copy = new GameObject(original.name).transform;
            copy.SetParent(parent, worldPositionStays);
            foreach (var renderer in original.gameObject.Components<MeshRenderer>()) copy.gameObject.AddComponent<MeshRenderer>();
            foreach (var child in original.children) Instantiate(child, copy, false);
            return copy;
        }
    }

    public class Shader : Object { public static int PropertyToID(string name) => name.GetHashCode(); }
    public class Texture : Object { }
    public sealed class Texture2D : Texture { public static Texture2D whiteTexture { get; } = new Texture2D(); }
    public sealed class Material : Object
    {
        public Material(Shader shader) { }
        public void SetTexture(string name, Texture t) { }
        public void SetColor(string name, Color c) { }
        public void SetFloat(string name, float f) { }
    }
    public sealed class MaterialPropertyBlock { public void SetVector(int id, Vector4 v) { } }

    public class Component : Object
    {
        public GameObject gameObject;
        public Transform transform => gameObject.transform;
        public T GetComponent<T>() where T : Component => gameObject.GetComponent<T>();
    }
    public class Behaviour : Component { }
    public class MonoBehaviour : Behaviour { }
    public class Collider : Component { }
    public class Renderer : Component { public Material sharedMaterial; }
    public sealed class MeshRenderer : Renderer
    {
        public bool enabled = true;
        public void SetPropertyBlock(MaterialPropertyBlock block) { }
    }

    public sealed class Transform : Component
    {
        public Transform parent;
        public readonly List<Transform> children = new List<Transform>();
        public Vector3 localPosition, localScale, position;
        public Quaternion localRotation, rotation;
        public Vector3 up => Vector3.up;
        public Vector3 forward => new Vector3(0, 0, 1);
        public void SetParent(Transform p, bool worldPositionStays)
        {
            parent?.children.Remove(this);
            parent = p;
            p?.children.Add(this);
        }
        public void SetPositionAndRotation(Vector3 p, Quaternion r) { position = p; rotation = r; }
        public void SetLocalPositionAndRotation(Vector3 p, Quaternion r) { localPosition = p; localRotation = r; }
        public Transform Find(string n) => children.Find(c => c.name == n && !c.Destroyed);
    }

    public enum PrimitiveType { Sphere, Capsule, Cylinder, Cube }

    public sealed class GameObject : Object
    {
        public static readonly List<GameObject> All = new List<GameObject>();
        readonly List<Component> components = new List<Component>();
        public Transform transform { get; }
        public bool activeSelf { get; private set; } = true;
        public GameObject(string name)
        {
            this.name = name;
            transform = new Transform { gameObject = this, name = name };
            All.Add(this);
        }
        public static GameObject CreatePrimitive(PrimitiveType type)
        {
            var go = new GameObject(type.ToString());
            go.AddComponent<Collider>();
            go.AddComponent<MeshRenderer>();
            return go;
        }
        public void SetActive(bool value) { activeSelf = value; }
        public T AddComponent<T>() where T : Component, new()
        {
            var c = new T { gameObject = this };
            components.Add(c);
            return c;
        }
        public T GetComponent<T>() where T : Component => components.Find(c => c is T && !c.Destroyed) as T;
        public IEnumerable<T> Components<T>() where T : Component { foreach (var c in components) if (c is T t) yield return t; }
        public static int Live() => All.FindAll(g => !g.Destroyed).Count;
    }

    public sealed class Camera : Component
    {
        public static Camera main { get; set; }
        public float fieldOfView = 60, aspect = 1.78f;
    }
    public static class Time { public static float unscaledDeltaTime => .016f; }
    public static class Debug
    {
        public static void Log(object o) { }
        public static void LogWarning(object o) { }
    }
    public static class Resources
    {
        public static T Load<T>(string path) where T : Object, new() => new T();
    }
    public static class Screen { public static int height = 1080; }
    public enum TextAnchor { LowerLeft, UpperRight }
    public class GUIStyleState { public Color textColor; }
    public sealed class GUIStyle
    {
        public int fontSize;
        public TextAnchor alignment;
        public bool richText;
        public GUIStyleState normal = new GUIStyleState();
        public GUIStyle() { }
        public GUIStyle(GUIStyle other) { }
    }
    public sealed class GUISkin { public GUIStyle label = new GUIStyle(); }
    public static class GUI
    {
        public static GUISkin skin = new GUISkin();
        public static void Label(Rect r, string text, GUIStyle style) { }
    }
    public sealed class RuntimeInitializeOnLoadMethodAttribute : Attribute
    {
        public RuntimeInitializeOnLoadMethodAttribute(RuntimeInitializeLoadType type) { }
    }
    public enum RuntimeInitializeLoadType { AfterSceneLoad }
}

namespace UnityEngine.SceneManagement
{
    public struct Scene { public string name; }
    public static class SceneManager { public static Scene GetActiveScene() => new Scene { name = "Prague" }; }
}

namespace PragueDrive
{
    // The mesh library: the one template set the cars are copied from.
    public sealed class MeshLibrary
    {
        public UnityEngine.GameObject Load(string key, UnityEngine.Transform parent)
        {
            var root = new UnityEngine.GameObject("Motors");
            root.transform.SetParent(parent, false);
            for (int model = 0; model < 6; model++)
            {
                var template = new UnityEngine.GameObject("m" + model);
                template.transform.SetParent(root.transform, false);
                foreach (var part in new[] { "Paint", "wheelFL", "wheelFR", "wheelRL", "wheelRR", "turnL", "turnR", "stop", "front" })
                {
                    var child = new UnityEngine.GameObject(part);
                    child.transform.SetParent(template.transform, false);
                    child.AddComponent<UnityEngine.MeshRenderer>();
                }
            }
            return root;
        }
    }

    // The members of the game the bridge and the runner read.
    public sealed partial class PragueGame : UnityEngine.MonoBehaviour
    {
        internal enum Mode { Loading, Ready, Driving, Photo, Map, Error, Replay }
        internal const int Steps = 12;
        internal int Progress = Steps;
        internal Mode State = Mode.Driving;
        internal FreeDriveMap Map { get; set; }
        DistrictGround ground;
        MeshLibrary art;
        bool Indoors => false;
        bool InTransit => false;
        internal bool HideHud => false;
        static bool ScriptedRun => false;
        internal float PlayerX => 0;
        internal float PlayerZ => 0;
        internal float PlayerYaw => 0;
        internal void Provide(FreeDriveMap map, DistrictGround g, MeshLibrary library) { Map = map; ground = g; art = library; }
    }
}
