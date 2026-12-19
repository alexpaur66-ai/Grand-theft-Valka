using System;
using System.Collections.Generic;

namespace UnityEngine
{
    public enum KeyCode { None, B, G, F8, F9, M, P, Home, W, S, A, D, E, Q, U, F, C, R, V, Y, F3, F4, F6, K, Alpha1, Alpha2, Alpha3, Alpha4, Alpha5, Alpha6, Return, KeypadEnter, X, Tab, LeftShift, RightShift, F5, T, N, Z, O, I, L, J, H, Escape, F2, UpArrow, DownArrow, LeftArrow, RightArrow, Space, Slash, Delete }
    public struct Vector3
    {
        public float x,y,z;
        public Vector3(float x,float y,float z) { this.x=x;this.y=y;this.z=z; }
        public static Vector3 zero => default;
        public static Vector3 up => new(0, 1, 0);
        public static Vector3 operator -(Vector3 a,Vector3 b) => new(a.x-b.x,a.y-b.y,a.z-b.z);
        public static Vector3 operator *(Vector3 a,float b) => new(a.x*b,a.y*b,a.z*b);
    }
    public struct Quaternion
    {
        public static Quaternion LookRotation(Vector3 forward, Vector3 up) => default;
    }
    public static class Input
    {
        static HashSet<KeyCode> keys = new(), press = new();
        public static void Set(params KeyCode[] next) { press = new(next); press.ExceptWith(keys); keys=new(next); }
        public static bool GetKey(KeyCode key) => keys.Contains(key);
        public static bool GetKeyDown(KeyCode key) => press.Contains(key);
        public static bool GetMouseButton(int _) => false;
        public static Vector3 mousePosition, mouseScrollDelta;
        public static string inputString = "";
    }
    public static class Mathf
    {
        public static float Min(float a,float b) => Math.Min(a,b);
        public static float Max(float a,float b) => Math.Max(a,b);
        public static float Clamp(float x,float a,float b) => Math.Clamp(x,a,b);
        public static int Clamp(int x,int a,int b) => Math.Clamp(x,a,b);
        public static float Abs(float x) => Math.Abs(x);
    }
    public static class Time { public static float unscaledDeltaTime; public static double realtimeSinceStartupAsDouble; public static int frameCount; }
    public static class Screen { public static int width=1280,height=720; }
    public enum RuntimePlatform { WindowsPlayer, OSXPlayer, LinuxPlayer, LinuxEditor }
    public static class Application
    {
        public static bool isFocused => true;
        public static bool isEditor => true;
        public static RuntimePlatform platform => RuntimePlatform.LinuxEditor;
    }
    public static class Shader { public static void SetGlobalFloat(int a,float b) {} }
    public static class Debug { public static void LogException(Exception error) => throw error; }
}
