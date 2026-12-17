// Minimal stand-ins for the UnityEngine members PragueAtmosphere.cs uses.
// They record values only; nothing here renders.
using System;
using System.Collections.Generic;

namespace UnityEngine
{
    public struct Vector3
    {
        public float x, y, z;
        public Vector3(float x, float y, float z) { this.x = x; this.y = y; this.z = z; }
        public static Vector3 forward => new Vector3(0, 0, 1);
        public static Vector3 up => new Vector3(0, 1, 0);
        public static Vector3 operator +(Vector3 a, Vector3 b) => new Vector3(a.x + b.x, a.y + b.y, a.z + b.z);
        public static Vector3 operator *(Vector3 a, float s) => new Vector3(a.x * s, a.y * s, a.z * s);
    }

    public struct Vector4
    {
        public float x, y, z, w;
        public Vector4(float x, float y, float z, float w) { this.x = x; this.y = y; this.z = z; this.w = w; }
        public static implicit operator Vector4(Vector3 v) => new Vector4(v.x, v.y, v.z, 0);
    }

    public struct Quaternion
    {
        public float x, y, z, w;
        public Vector3 Angles;
        // Unity applies Z, then X, then Y.
        public static Quaternion Euler(float ex, float ey, float ez)
        {
            double hx = ex * Math.PI / 360, hy = ey * Math.PI / 360, hz = ez * Math.PI / 360;
            double cx = Math.Cos(hx), sx = Math.Sin(hx), cy = Math.Cos(hy), sy = Math.Sin(hy), cz = Math.Cos(hz), sz = Math.Sin(hz);
            return new Quaternion
            {
                w = (float)(cy * cx * cz + sy * sx * sz),
                x = (float)(cy * sx * cz + sy * cx * sz),
                y = (float)(sy * cx * cz - cy * sx * sz),
                z = (float)(cy * cx * sz - sy * sx * cz),
                Angles = new Vector3(ex, ey, ez)
            };
        }
        public static Vector3 operator *(Quaternion q, Vector3 v)
        {
            float x2 = q.x * 2, y2 = q.y * 2, z2 = q.z * 2;
            float xx = q.x * x2, yy = q.y * y2, zz = q.z * z2, xy = q.x * y2, xz = q.x * z2, yz = q.y * z2;
            float wx = q.w * x2, wy = q.w * y2, wz = q.w * z2;
            return new Vector3((1 - (yy + zz)) * v.x + (xy - wz) * v.y + (xz + wy) * v.z,
                               (xy + wz) * v.x + (1 - (xx + zz)) * v.y + (yz - wx) * v.z,
                               (xz - wy) * v.x + (yz + wx) * v.y + (1 - (xx + yy)) * v.z);
        }
    }

    public struct Color
    {
        public float r, g, b, a;
        public Color(float r, float g, float b, float a) { this.r = r; this.g = g; this.b = b; this.a = a; }
    }

    public struct Color32
    {
        public byte r, g, b, a;
        public Color32(byte r, byte g, byte b, byte a) { this.r = r; this.g = g; this.b = b; this.a = a; }
        public static implicit operator Color(Color32 c) => new Color(c.r / 255f, c.g / 255f, c.b / 255f, c.a / 255f);
    }

    public sealed class Transform { public Quaternion rotation; }

    public sealed class Light
    {
        public readonly Transform transform = new Transform();
        public Color color;
        public float intensity, shadowStrength;
        public static implicit operator bool(Light l) => l != null;
    }

    public static class RenderSettings
    {
        public static Color ambientSkyColor, ambientEquatorColor, ambientGroundColor, fogColor;
        public static float fogDensity;
    }

    public static class Shader
    {
        static readonly Dictionary<string, int> ids = new Dictionary<string, int>();
        public static readonly Dictionary<int, float> Floats = new Dictionary<int, float>();
        public static int PropertyToID(string name)
        {
            if (!ids.TryGetValue(name, out var id)) ids[name] = id = ids.Count + 1;
            return id;
        }
        public static void SetGlobalFloat(int id, float value) => Floats[id] = value;
        public static void SetGlobalVector(int id, Vector4 value) { }
        public static void SetGlobalVectorArray(int id, Vector4[] values) { }
    }
}

namespace PragueDrive
{
    // Only the fields UpdateLights reads; never called by this check.
    public struct RidePose
    {
        public double X, Z;
        public float BodyHeight, Pitch, Yaw, Roll;
        public VehicleBody Body;
        public bool Crossover => Body == VehicleBody.Crossover;
    }

    // Mirrors Simulation/DriveModel.cs.
    public enum VehicleBody { Gt, Crossover, Saloon }
}
