// Only storage, texture identity and release are modelled. The player must verify rendered pixels and physical input.
using System;
using System.Collections.Generic;
using System.IO;

namespace UnityEngine
{
    class Object
    {
        internal string name;
        internal int Destroyed { get; private set; }
        public static implicit operator bool(Object obj) => obj != null && obj.Destroyed == 0;
        internal static void Destroy(Object obj) { if (++obj.Destroyed != 1) throw new Exception("Double texture release."); }
    }

    class TextAsset : Object { internal string text; }
    class Resources
    {
        internal static string Root;
        internal static T Load<T>(string key) where T : Object =>
            (T)(Object)new TextAsset { text = File.ReadAllText(Path.Combine(Root, key + ".csv")) };
    }

    class Transform { internal void SetParent(Transform parent, bool preserve) { } }
    class GameObject : Object
    {
        internal Transform transform = new();
        internal GameObject(string title = null) => name = title;
        internal void SetActive(bool visible) { }
        internal T AddComponent<T>() where T : new() => new T();
    }
    class Camera : Object { internal float nearClipPlane = .2f; }
    class AudioLowPassFilter : Object { internal float cutoffFrequency, lowpassResonanceQ; internal bool enabled; }
    class Shader
    {
        internal static int PropertyToID(string name) => name.GetHashCode();
        internal static Vector4 Lamp;
        internal static void SetGlobalVector(int key, Vector4 value)
        {
            if (key == PropertyToID("_PragueRoomLamp")) Lamp = value;
        }
    }
    readonly struct Vector4
    {
        internal static Vector4 zero => default;
        internal readonly float x, y, z, w;
        internal Vector4(float x, float y, float z, float w)
        {
            this.x = x; this.y = y; this.z = z; this.w = w;
        }
    }
    readonly struct Rect { internal Rect(float x, float y, float w, float h) { } }
    enum TextureFormat { RGBA32 }
    enum TextureWrapMode { Clamp }
    enum RenderTextureFormat { ARGB32 }
    enum RenderTextureReadWrite { sRGB }
    enum ColorSpace { Linear }
    class Texture2D : Object
    {
        internal static readonly List<Texture2D> Created = new();
        internal readonly int width, height;
        internal TextureWrapMode wrapMode;
        internal Texture2D(int width, int height, TextureFormat format, bool mip, bool linear)
        {
            this.width = width;
            this.height = height;
            Created.Add(this);
        }
        internal void ReadPixels(Rect rect, int x, int y, bool mip) { }
        internal void Apply(bool mip, bool immutable) { }
        internal void LoadRawTextureData(byte[] bytes) { }
    }
    class RenderTexture : Object
    {
        internal static RenderTexture active;
        internal static RenderTexture GetTemporary(int w, int h, int d, RenderTextureFormat format, RenderTextureReadWrite space) => new();
        internal static void ReleaseTemporary(RenderTexture target) => Destroy(target);
    }
    static class GL { internal static bool sRGBWrite; }
    static class Graphics { internal static void Blit(Texture2D source, RenderTexture target) { } }
    static class QualitySettings { internal static ColorSpace activeColorSpace => ColorSpace.Linear; }
    class MaterialPropertyBlock
    {
        internal Texture2D Texture;
        internal void SetTexture(int key, Texture2D texture) => Texture = texture;
        internal void SetVector(int key, Vector4 value) { }
    }
    class MeshRenderer : Object
    {
        internal bool enabled;
        internal Texture2D Texture;
        internal void SetPropertyBlock(MaterialPropertyBlock props) => Texture = props?.Texture;
    }
    static class Mathf
    {
        internal const float PI = MathF.PI;
        internal static float Min(float a, float b, float c) => MathF.Min(a, MathF.Min(b,c));
        internal static int Max(int a, int b) => Math.Max(a,b);
        internal static int RoundToInt(float n) => (int)MathF.Round(n);
        internal static float MoveTowards(float a, float b, float delta) => a + Math.Clamp(b-a,-delta,delta);
        internal static float Repeat(float value, float period) => value - MathF.Floor(value/period)*period;
    }
}

namespace PragueDrive
{
    using UnityEngine;

    class MeshLibrary
    {
        internal readonly Dictionary<string, MeshRenderer> Frames = new();
        internal GameObject Load(string key, Transform parent, Action<string, MeshRenderer> configure)
        {
            var frame = new MeshRenderer();
            configure("print",frame);
            Frames.Add(key,frame);
            return new GameObject(key);
        }
    }

    class CarRadio : UnityEngine.Object
    {
        internal bool Powered { get; private set; }
        internal int TrackNumber => Powered ? 1 : 0;
        internal string Toggle() { Powered = !Powered; return Powered ? "Radio on" : "Radio off"; }
        internal string Next() => "Next track";
    }
    class DriveSound : UnityEngine.Object { internal GameObject gameObject = new(); }
    enum WalkFloor { Street, Rug, Oak, Terrazzo, Parquet }
}
