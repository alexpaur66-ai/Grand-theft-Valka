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

    readonly struct Vector3
    {
        internal readonly float x, y, z;
        internal Vector3(float x, float y, float z) { this.x=x; this.y=y; this.z=z; }
    }
    readonly struct Quaternion
    {
        internal readonly float x, y, z, w;
        internal Quaternion(float x, float y, float z, float w)
        { this.x=x; this.y=y; this.z=z; this.w=w; }
        internal static Quaternion Euler(float x, float y, float z)
        {
            const float r = MathF.PI / 180;
            var q = System.Numerics.Quaternion.CreateFromYawPitchRoll(y*r, x*r, z*r);
            return new Quaternion(q.X, q.Y, q.Z, q.W);
        }
    }
    class Transform : Object
    {
        internal Transform parent;
        internal Vector3 localPosition;
        internal Vector3 localScale;
        internal Quaternion localRotation;
        internal void SetParent(Transform parent, bool preserve) => this.parent = parent;
    }
    static class AudioSettings { internal static int outputSampleRate => 48000; }
    enum AudioRolloffMode { Linear }
    class AudioClip : Object
    {
        internal static readonly List<AudioClip> Created = new();
        internal static AudioClip Create(string title, int length, int channels, int rate, bool stream)
        {
            var clip = new AudioClip { name = title };
            Created.Add(clip);
            return clip;
        }
        internal bool SetData(float[] data, int offset) => data.Length > offset;
    }
    class AudioSource : Object
    {
        internal static AudioSource Last;
        public AudioSource() => Last = this;
        internal float volume, spatialBlend, minDistance, maxDistance;
        internal bool playOnAwake, paused;
        internal AudioRolloffMode rolloffMode;
        internal AudioClip LastCue;
        internal bool isPlaying => !paused && LastCue != null;
        internal int Cues;
        internal void PlayOneShot(AudioClip clip)
        {
            if (paused || !(volume > 0) || !clip) throw new Exception("Inaudible latch play");
            LastCue = clip;
            Cues++;
        }
        internal void Pause() => paused = true;
        internal void UnPause() => paused = false;
        internal void Stop() { paused = false; LastCue = null; }
        internal bool loop;
        internal AudioClip clip;
        internal void Play() { if (!paused) LastCue = clip; }
    }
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
        internal void Clear() => Texture = null;
        internal void SetTexture(int key, Texture2D texture) => Texture = texture;
        internal void SetVector(int key, Vector4 value) { }
    }
    class MeshRenderer : Object
    {
        internal Transform transform = new() { parent = new Transform() };
        internal bool enabled;
        internal Texture2D Texture;
        internal void SetPropertyBlock(MaterialPropertyBlock props) => Texture = props?.Texture;
    }
    static class Mathf
    {
        internal static float Sqrt(float x) => MathF.Sqrt(x);
        internal const float PI = MathF.PI;
        internal static float Min(float a, float b) => MathF.Min(a, b);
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
        internal readonly Dictionary<string, MeshRenderer> Window = new();
        internal readonly Dictionary<string, MeshRenderer> Locker = new();
        internal GameObject Load(string key, Transform parent, Action<string, MeshRenderer> configure)
        {
            if (key == "Flats/PrintLocker")
            {
                foreach (var part in new[] { "housing", "cover", "paper", "image", "status" })
                {
                    var renderer = new MeshRenderer();
                    Locker.Add(part, renderer);
                    configure(part, renderer);
                }
                return new GameObject(key);
            }
            if (key == "Flats/GardenListening")
            {
                foreach (var part in new[] { "vent", "cord", "fixed" })
                {
                    Window.Add(part, new MeshRenderer());
                    configure(part,Window[part]);
                }
                return new GameObject(key);
            }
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

namespace PragueDrive
{
    // The photo hunt hook (PragueGame.PhotoHunt.cs) needs the camera and PlayerPrefs, which this shim does not model.
    // The checks that compile FlatView.PrintShop.cs only need the counter's pay line to pass through.
    internal static class PhotoHuntHook
    {
        internal static string Claim(string sold, object wallet) => sold;
    }
}
