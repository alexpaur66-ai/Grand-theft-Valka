#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Object = UnityEngine.Object;

namespace PragueDrive.Editor
{
    // To install temporarily, copy this file to Assets/Editor. See Reflections.md.
    public static class ReflectionCapture
    {
        const int Size = 512;
        static readonly int ProbePass = Shader.PropertyToID("_ProbePass");
        static readonly string[] Packs = { "Street", "Andel", "Houses", "Distance", "Fixtures", "Foliage" };

        // The same eight origins appear in PragueSurface.shader. Every capture
        // is 1.55 m above the local centreline, measured along Smichov/Route.csv.
        static readonly Vector3[] places = {
            new Vector3(-38.615f, 2.279f, 1.502f), new Vector3(-165.477f, 3.851f, -13.895f),
            new Vector3(-189.249f, 6.033f, -155.642f), new Vector3(-94.065f, 5.998f, -541.727f),
            new Vector3(133.176f, 12.364f, -1141.245f), new Vector3(64.334f, 31.482f, -1855.568f),
            new Vector3(-106.085f, 64.065f, -1950.588f), new Vector3(-20.261f, 85.330f, -1664.357f)
        };

        static readonly Vector3[] Forward = {
            Vector3.forward, Vector3.right, Vector3.back, Vector3.left, Vector3.up, Vector3.down
        };

        [MenuItem("Prague Drive/Capture District Reflections")]
        public static void Capture()
        {
            var game = Object.FindFirstObjectByType<PragueGame>();
            if (!Application.isPlaying || !game || !game.transform.Find("Vltava"))
                throw new InvalidOperationException("Enter Play and wait until the GT is visible before capturing.");

            string folder = Path.GetFullPath(Path.Combine(Application.dataPath, "..", "Library",
                "PragueReflections", DateTime.UtcNow.ToString("yyyyMMdd-HHmmss-ffff")));
            Directory.CreateDirectory(folder);

            var scenery = new HashSet<Renderer>();
            foreach (string pack in Packs)
            {
                var root = game.transform.Find(pack);
                if (!root) throw new InvalidOperationException("Missing static district pack " + pack);
                scenery.UnionWith(root.GetComponentsInChildren<MeshRenderer>());
            }

            var hidden = new List<Renderer>();
            var saved = new Dictionary<Material, float>();
            try
            {
                // Keep the GT, pedestrians and other moving objects out of the bake.
                foreach (var renderer in Object.FindObjectsByType<Renderer>(FindObjectsSortMode.None))
                {
                    if (!scenery.Contains(renderer))
                    {
                        if (renderer.forceRenderingOff) continue;
                        hidden.Add(renderer);
                        renderer.forceRenderingOff = true;
                        continue;
                    }
                    var mat = renderer.sharedMaterial;
                    if (!mat || !mat.HasProperty(ProbePass))
                        throw new InvalidOperationException("Missing capture shader on " + renderer.name);
                    if (saved.ContainsKey(mat)) continue;
                    saved.Add(mat, mat.GetFloat(ProbePass));
                    mat.SetFloat(ProbePass, 1); // Never read the old reflection atlas while baking.
                }
                CaptureFaces(folder);
                Debug.Log("Captured district reflections in " + folder);
            }
            finally
            {
                foreach (var entry in saved) if (entry.Key) entry.Key.SetFloat(ProbePass, entry.Value);
                foreach (var renderer in hidden) if (renderer) renderer.forceRenderingOff = false;
                EditorUtility.ClearProgressBar();
            }
        }

        static void CaptureFaces(string folder)
        {
            var old = RenderTexture.active;
            var mount = new GameObject("District reflection capture") { hideFlags = HideFlags.HideAndDontSave };
            RenderTexture target = null, resolved = null;
            Texture2D image = null;
            try
            {
                var camera = mount.AddComponent<Camera>();
                camera.enabled = false;
                camera.clearFlags = CameraClearFlags.Skybox;
                camera.nearClipPlane = .08f;
                camera.farClipPlane = 780;
                camera.aspect = 1;
                camera.fieldOfView = 90;
                camera.allowMSAA = true;
                camera.allowHDR = true;
                camera.useOcclusionCulling = false;
                camera.GetUniversalAdditionalCameraData().renderPostProcessing = false;

                target = RenderTexture.GetTemporary(Size, Size, 24, RenderTextureFormat.ARGB32,
                    RenderTextureReadWrite.sRGB, 4);
                resolved = RenderTexture.GetTemporary(Size, Size, 0, RenderTextureFormat.ARGB32,
                    RenderTextureReadWrite.sRGB);
                image = new Texture2D(Size, Size, TextureFormat.RGB24, false, false);
                var request = new UniversalRenderPipeline.SingleCameraRequest { destination = target };
                if (!RenderPipeline.SupportsRenderRequest(camera, request))
                    throw new InvalidOperationException("This project requires URP single-camera render requests.");

                for (int i = 0; i < places.Length; i++)
                for (int j = 0; j < Forward.Length; j++)
                {
                    int index = i * Forward.Length + j, total = places.Length * Forward.Length;
                    if (EditorUtility.DisplayCancelableProgressBar("Prague Drive",
                        $"Capturing reflection face {index + 1} of {total}", (float)index / total))
                        throw new OperationCanceledException("Incomplete captures in " + folder);

                    Vector3 up = j == 4 ? Vector3.back : j == 5 ? Vector3.forward : Vector3.up;
                    camera.transform.SetPositionAndRotation(places[i], Quaternion.LookRotation(Forward[j], up));
                    RenderPipeline.SubmitRenderRequest(camera, request);
                    Graphics.Blit(target, resolved);
                    RenderTexture.active = resolved;
                    image.ReadPixels(new Rect(0, 0, Size, Size), 0, 0, false);
                    RenderTexture.active = old;
                    File.WriteAllBytes(Path.Combine(folder, $"probe-{i}-{j}.png"), image.EncodeToPNG());
                }
            }
            finally
            {
                RenderTexture.active = old;
                if (target) RenderTexture.ReleaseTemporary(target);
                if (resolved) RenderTexture.ReleaseTemporary(resolved);
                if (image) Object.DestroyImmediate(image);
                Object.DestroyImmediate(mount);
            }
        }
    }
}
#endif
