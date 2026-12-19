using System;
using System.Collections.Generic;

// Just enough of UnityEngine for PragueGame.Outer.cs. Signatures follow
// Unity 6000.3; behaviour is a stand-in for the check only.
namespace UnityEngine
{
    public enum RuntimeInitializeLoadType { AfterSceneLoad, BeforeSceneLoad }

    [AttributeUsage(AttributeTargets.Method)]
    public sealed class RuntimeInitializeOnLoadMethodAttribute : Attribute
    {
        public RuntimeInitializeOnLoadMethodAttribute(RuntimeInitializeLoadType type) { }
    }

    public class Object
    {
        internal static readonly List<Object> Live = new List<Object>();
        internal bool destroyed;
        public static void Destroy(Object target)
        {
            if (target == null) return;
            target.destroyed = true;
            Live.Remove(target);
            if (target is GameObject owner)
                foreach (var part in owner.Components) Destroy(part);
        }
        public static T FindFirstObjectByType<T>() where T : Object
        {
            foreach (var item in Live) if (item is T found && !item.destroyed) return found;
            return null;
        }
        public static implicit operator bool(Object item) => item != null && !item.destroyed;
    }

    public sealed class Transform { }

    public class Component : Object
    {
        public GameObject gameObject { get; internal set; }
        public Transform transform => gameObject.transform;
    }

    public class Behaviour : Component { }
    public class MonoBehaviour : Behaviour { }

    public sealed class GameObject : Object
    {
        public readonly string Name;
        public Transform transform { get; } = new Transform();
        internal readonly List<Component> Components = new List<Component>();
        public GameObject(string name) { Name = name; Live.Add(this); }
        public T AddComponent<T>() where T : Component, new()
        {
            var component = new T { gameObject = this };
            Live.Add(component);
            Components.Add(component);
            return component;
        }
    }

    public static class Time { public static float unscaledDeltaTime = .016f; }

    public static class Debug
    {
        public static readonly List<string> Warnings = new List<string>();
        public static void LogWarning(object message) => Warnings.Add(message?.ToString());
    }
}

namespace UnityEngine.SceneManagement
{
    public struct Scene { public string name { get; internal set; } }

    public static class SceneManager
    {
        public static string ActiveName = "Prague";
        public static Scene GetActiveScene() => new Scene { name = ActiveName };
    }
}

namespace PragueDrive
{
    using UnityEngine;

    // Stand-ins for the members of the real PragueGame that the loader reads.
    public sealed partial class PragueGame : MonoBehaviour
    {
        internal enum Mode { Loading, Ready, Driving, Photo, Map, Error, Replay }
        internal Mode State { get; set; }
        internal int Progress { get; set; }
        internal MeshLibrary art;
        internal static bool Scripted;
        static bool ScriptedRun => Scripted;
    }

    public sealed class MeshLibrary
    {
        public readonly List<string> Loaded = new List<string>();
        public bool Fail;
        public GameObject Load(string key, Transform parent, Action<string, object> onBatch = null)
        {
            if (Fail) throw new System.IO.FileNotFoundException($"Missing mesh pack Resources/{key}.bytes.");
            Loaded.Add(key);
            return new GameObject(key);
        }
    }
}
