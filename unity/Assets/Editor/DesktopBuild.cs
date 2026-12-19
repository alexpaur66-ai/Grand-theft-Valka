using System;
using System.IO;
using System.Text;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace PragueDrive.Editor
{
    // These are also -executeMethod entry points for an installed, licensed editor.
    public static class DesktopBuild
    {
        const string Street = "Assets/Scenes/Prague.unity";
        const string Art = "Assets/PragueDrive/Resources/";
        static readonly string[] Notices = { "CREDITS.txt", "barlow-OFL.txt" };
        static string Notice(string name) => Path.Combine(Application.dataPath, "..", "Notices", name);

        [MenuItem("Prague Drive/Open Street")]
        public static void Open()
        {
            if (EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo())
                EditorSceneManager.OpenScene(Street);
        }

        static T Require<T>(string path) where T : UnityEngine.Object
        {
            var asset = AssetDatabase.LoadAssetAtPath<T>(path);
            if (asset == null)
                throw new BuildFailedException($"Missing or invalid {typeof(T).Name} at {path}.");
            return asset;
        }

        static void CheckShader(string file, string directory = "Shaders")
        {
            var shader = Require<Shader>(Art + directory + "/" + file + ".shader");
            if (ShaderUtil.ShaderHasError(shader))
                throw new BuildFailedException($"Fix compiler errors in {shader.name} before building.");
        }

        static void CheckData(string file)
        {
            if (Require<TextAsset>(Art + file).dataSize == 0)
                throw new BuildFailedException($"Empty resource at {Art}{file}.");
        }

        // The skyline stores metre samples and water channels in the first
        // ten rows. Check the imported asset including any platform override.
        static void CheckValleyAtlas()
        {
            const string path = Art + "Smichov/ValleyAtlas.png";
            var atlas = Require<Texture2D>(path);
            bool rgba8 = atlas.format == TextureFormat.RGBA32 || atlas.format == TextureFormat.ARGB32 ||
                         atlas.format == TextureFormat.BGRA32;
            if (atlas.width != 4096 || atlas.height != 512 || atlas.mipmapCount != 1 || !rgba8 ||
                atlas.isDataSRGB || atlas.filterMode != FilterMode.Bilinear ||
                atlas.wrapModeU != TextureWrapMode.Clamp || atlas.wrapModeV != TextureWrapMode.Clamp)
                throw new BuildFailedException($"Check the import settings for {path}. Expected linear 4096 × 512 " +
                    "uncompressed RGBA8 with bilinear filtering, clamp wrapping and no mipmaps.");
        }

        [MenuItem("Prague Drive/Check Project")]
        public static void Check()
        {
            foreach (string name in Notices)
                if (!File.Exists(Notice(name)))
                    throw new BuildFailedException($"Required player notice is missing: {name}.");
            Require<SceneAsset>(Street);
            var scenes = EditorBuildSettings.scenes;
            if (scenes.Length == 0 || !scenes[0].enabled || scenes[0].path != Street)
                throw new BuildFailedException($"Enable {Street} as the first scene in Build Profiles.");
            Require<MonoScript>("Assets/PragueDrive/Runtime/PragueGame.cs");
            var pipeline = Require<UniversalRenderPipelineAsset>("Assets/Settings/PragueURP.asset");
            var renderer = Require<UniversalRendererData>("Assets/Settings/PragueRenderer.asset");
            if (GraphicsSettings.defaultRenderPipeline != pipeline || GraphicsSettings.currentRenderPipeline != pipeline ||
                pipeline.rendererDataList.Length != 1 || pipeline.rendererDataList[0] != renderer)
                throw new BuildFailedException("Assign PragueURP in Graphics and Quality, with PragueRenderer in slot zero.");
            if (PlayerSettings.colorSpace != ColorSpace.Linear)
                throw new BuildFailedException("Select Linear color space in Player Settings.");

            CheckShader("PragueSurface");
            CheckShader("PragueSky");
            CheckValleyAtlas();
            CheckShader("PragueShower");
            CheckShader("PragueSkids");
            CheckShader("RearGlass", "Cabin");
            CheckData("Names/Streets.txt");
            CheckData("Names/Places.txt");
            CheckData("Flats/HillPlan.csv");
            CheckData("Flats/CityPlan.csv");
            for (int i = 0; i < CarRadio.TrackCount; ++i)
            {
                string path = Art + CarRadio.ResourcePath(i) + ".ogg";
                var clip = Require<AudioClip>(path);
                if (clip.channels != 2 || clip.samples <= 0 || clip.loadType != AudioClipLoadType.Streaming)
                    throw new BuildFailedException($"Check stereo streaming audio at {path}.");
            }
            CheckData("Smichov/Route.csv");
            CheckData("Smichov/Ground.bytes");
            CheckData("Transit/Track.csv");
            CheckData("Traffic/Lanes.csv");
            CheckData("Crowd/Promenades.csv");
            Require<Texture2D>(Art + "Shaders/Reflections.jpg");
            Require<Texture2D>(Art + "Shaders/StreetMask.png");
            Require<Texture2D>(Art + "Smichov/TactilePaving.png");
            Require<Texture2D>(Art + "Cabin/Nappa.png");
            Require<Texture2D>(Art + "Hud/District.png");
            Require<Texture2D>(Art + "Hud/Pointer.png");
            Require<Font>(Art + "Hud/Barlow-Medium.ttf");
            Require<Font>(Art + "Hud/BarlowCondensed-BoldItalic.ttf");
            Require<Font>(Art + "Hud/BarlowCondensed-SemiBold.ttf");
            foreach (string key in MeshCatalog.Required) CheckData(key + ".bytes");
#if ENABLE_LEGACY_INPUT_MANAGER
            Debug.Log("Prague Drive scene, URP, input and game assets are ready for a playtest.");
#else
            throw new BuildFailedException("Enable Input Manager (Old) or Both in Player Settings and restart Unity.");
#endif
        }

        [MenuItem("Prague Drive/Build Desktop")]
        public static void Build()
        {
            Check();
            BuildTarget target = EditorUserBuildSettings.activeBuildTarget;
            string file;
            switch (target)
            {
                case BuildTarget.StandaloneWindows64: file = "Windows/Prague Drive.exe"; break;
                case BuildTarget.StandaloneOSX: file = "macOS/Prague Drive.app"; break;
                case BuildTarget.StandaloneLinux64: file = "Linux/Prague Drive.x86_64"; break;
                default: throw new BuildFailedException("Select Windows x64, macOS or Linux x64 in Build Profiles.");
            }
            if (!BuildPipeline.IsBuildTargetSupported(BuildTargetGroup.Standalone, target))
                throw new BuildFailedException($"Install the {target} build module for this editor in Unity Hub.");

            WriteBuildStamp();
            string output = Path.GetFullPath(Path.Combine(Application.dataPath, "..", "Builds", file));
            Directory.CreateDirectory(Path.GetDirectoryName(output));
            BuildReport report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = new[] { Street },
                locationPathName = output,
                targetGroup = BuildTargetGroup.Standalone,
                target = target,
                subtarget = (int)StandaloneBuildSubtarget.Player,
                options = BuildOptions.StrictMode
            });
            AssetDatabase.DeleteAsset(Art + BuildStamp.Resource + ".txt");
            if (report.summary.result != BuildResult.Succeeded)
                throw new BuildFailedException($"Desktop build ended with {report.summary.result}. See the Unity editor log.");
            string credits = Path.Combine(Path.GetDirectoryName(output), "Notices");
            Directory.CreateDirectory(credits);
            foreach (string name in Notices) File.Copy(Notice(name), Path.Combine(credits, name), true);
            Debug.Log($"Built Prague Drive at {output}");
        }

        // Commit and date for the pause screen and the Smoke report. The file
        // is ignored by Git and removed again once the build has run.
        static void WriteBuildStamp()
        {
            string commit = "unknown";
            try
            {
                var git = System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo("git", "rev-parse --short=8 HEAD")
                {
                    WorkingDirectory = Application.dataPath,
                    RedirectStandardOutput = true,
                    UseShellExecute = false,
                    CreateNoWindow = true
                });
                string line = git.StandardOutput.ReadLine();
                git.WaitForExit();
                if (git.ExitCode == 0 && !string.IsNullOrWhiteSpace(line)) commit = line.Trim();
            }
            catch (Exception) { }
            File.WriteAllText(Application.dataPath + "/PragueDrive/Resources/" + BuildStamp.Resource + ".txt",
                commit + "  " + DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm") + " UTC");
            AssetDatabase.Refresh();
        }

        public static void BatchCheck() => RunWindowsBatch(nameof(Check), Check);

        public static void BatchBuild() => RunWindowsBatch(nameof(Build), Build);

        static void RunWindowsBatch(string action, Action run)
        {
            if (!Application.isBatchMode || EditorUserBuildSettings.activeBuildTarget != BuildTarget.StandaloneWindows64)
                throw new BuildFailedException("Run the Prague Drive batch command with the Windows x64 target.");

            string[] arguments = Environment.GetCommandLineArgs();
            if (!Guid.TryParseExact(BatchArgument(arguments, "-pragueDriveBatchId"), "N", out Guid runId))
                throw new BuildFailedException("Prague Drive batch run ID is invalid.");
            string expectedVersion = BatchArgument(arguments, "-pragueDriveEditorVersion");
            if (Application.unityVersion != expectedVersion)
                throw new BuildFailedException($"This checkout requires Unity {expectedVersion}. Running {Application.unityVersion}.");

            run();

            string receipt = Path.Combine(Application.dataPath, "..", "Logs", $"PragueDrive-{action}-{runId:N}.receipt");
            byte[] contents = Encoding.ASCII.GetBytes($"Prague Drive {action} {runId:N}");
            using var output = new FileStream(receipt, FileMode.CreateNew, FileAccess.Write);
            output.Write(contents, 0, contents.Length);
        }

        static string BatchArgument(string[] arguments, string option)
        {
            int index = Array.IndexOf(arguments, option);
            if (index < 0 || index + 1 >= arguments.Length || arguments[index + 1].StartsWith("-", StringComparison.Ordinal))
                throw new BuildFailedException($"Prague Drive batch requires {option}.");
            return arguments[index + 1];
        }
    }
}
