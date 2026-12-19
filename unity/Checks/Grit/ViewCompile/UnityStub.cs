// Minimal stand-ins for the UnityEngine members GritView.cs uses, with Unity's real
// signatures. They record state only; nothing renders. This proves the view compiles and
// runs against that API surface, not that it looks right in the player.
using System;
using System.Collections.Generic;

namespace UnityEngine
{
    public struct Vector3 { public float x, y, z; public Vector3(float x, float y, float z) { this.x = x; this.y = y; this.z = z; } }
    public struct Vector2 { public float x, y; public Vector2(float x, float y) { this.x = x; this.y = y; } }
    public struct Color { public float r, g, b, a; public Color(float r, float g, float b, float a) { this.r = r; this.g = g; this.b = b; this.a = a; } }
    public struct Color32 { public byte r, g, b, a; public Color32(byte r, byte g, byte b, byte a) { this.r = r; this.g = g; this.b = b; this.a = a; } }

    public class Object
    {
        public string name;
        public bool Destroyed;
        public static implicit operator bool(Object o) => o != null && !o.Destroyed;
        public static void Destroy(Object o) { if (o != null) o.Destroyed = true; }
    }

    public class Shader : Object { }
    public class Component : Object { public GameObject gameObject; public Transform transform => gameObject.transform; }
    public class Behaviour : Component { }

    public class Transform : Component
    {
        public Transform parent;
        public void SetParent(Transform p, bool worldPositionStays) { parent = p; }
    }

    public sealed class GameObject : Object
    {
        readonly List<Component> components = new List<Component>();
        public Transform transform { get; }
        public bool activeSelf { get; private set; } = true;
        public GameObject(string name) { this.name = name; transform = new Transform { gameObject = this }; }
        public void SetActive(bool value) { activeSelf = value; }
        public T AddComponent<T>() where T : Component, new()
        {
            var c = new T { gameObject = this };
            components.Add(c);
            return c;
        }
    }

    public sealed class MeshFilter : Component { public Mesh sharedMesh; }

    public sealed class MeshRenderer : Component
    {
        public Material[] sharedMaterials;
        public Rendering.ShadowCastingMode shadowCastingMode;
        public bool receiveShadows;
    }

    public sealed class Mesh : Object
    {
        public Rendering.IndexFormat indexFormat;
        public Vector3[] vertices, normals;
        public Vector2[] uv;
        public Color32[] colors32;
        public int subMeshCount;
        public Dictionary<int, int[]> Triangles = new Dictionary<int, int[]>();
        public void SetTriangles(int[] triangles, int submesh) { Triangles[submesh] = triangles; }
        public void RecalculateBounds() { }
        public void UploadMeshData(bool markNoLongerReadable) { }
    }

    public enum TextureFormat { RGBA32 = 4 }
    public enum TextureWrapMode { Repeat, Clamp }
    public enum FilterMode { Point, Bilinear, Trilinear }

    public class Texture : Object
    {
        public TextureWrapMode wrapMode;
        public FilterMode filterMode;
        public int anisoLevel;
    }

    public sealed class Texture2D : Texture
    {
        public static Texture2D whiteTexture { get; } = new Texture2D(1, 1, TextureFormat.RGBA32, false, false);
        public readonly int width, height;
        public bool Applied;
        public Texture2D(int width, int height, TextureFormat textureFormat, bool mipChain, bool linear) { this.width = width; this.height = height; }
        public void SetPixelData<T>(T[] data, int mipLevel, int sourceDataStartIndex = 0) where T : struct
        {
            if (data.Length * System.Runtime.InteropServices.Marshal.SizeOf<T>() != width * height * 4) throw new ArgumentException("Wrong size");
        }
        public void Apply(bool updateMipmaps, bool makeNoLongerReadable) { Applied = true; }
    }

    public sealed class Material : Object
    {
        public readonly Dictionary<string, float> Floats = new Dictionary<string, float>();
        public readonly Dictionary<string, Object> Textures = new Dictionary<string, Object>();
        public int renderQueue;
        public Material(Shader shader) { }
        public void SetTexture(string property, Texture value) { Textures[property] = value; }
        public void SetFloat(string property, float value) { Floats[property] = value; }
        public void SetColor(string property, Color value) { }
        public void SetOverrideTag(string tag, string value) { }
    }
}

namespace UnityEngine.Rendering
{
    public enum IndexFormat { UInt16, UInt32 }
    public enum ShadowCastingMode { Off, On, TwoSided, ShadowsOnly }
    public enum CullMode { Off, Front, Back }
    public enum BlendMode { Zero, One, DstColor, SrcColor, OneMinusDstColor, SrcAlpha, OneMinusSrcColor, DstAlpha, OneMinusDstAlpha, SrcAlphaSaturate, OneMinusSrcAlpha }
    public enum RenderQueue { Geometry = 2000, Transparent = 3000 }
}
