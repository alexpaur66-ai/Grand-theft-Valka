#if UNITY_STANDALONE_WIN && !UNITY_EDITOR
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using UnityEngine;

namespace PragueDrive
{
    public sealed class PragueSmokeRun : MonoBehaviour
    {
        const string Flag = "--prague-smoke";
        const float DriveSeconds = 2.25f;
        const int BootTimeoutSeconds = 120, DriveTimeoutSeconds = 15;
        const int Columns = 48, Rows = 27;

        [Serializable]
        sealed class Result
        {
            public string status;
            public string reason;
            public int width;
            public int height;
            public int runtimeErrors;
            public int openingVisibleMeshes;
            public int drivingVisibleMeshes;
            public PragueSmokeChecks.FrameEvidence opening;
            public PragueSmokeChecks.FrameEvidence driving;
            public PragueSmokeChecks.DriveEvidence drive;
            public PragueSmokeChecks.TimingEvidence timing;
        }

        sealed class CheckFailed : Exception
        {
            internal CheckFailed(string reason) : base(reason) { }
        }

        static bool accelerating;
        internal static bool Accelerating => accelerating;

        readonly Result result = new Result();
        readonly List<float> frameTimes = new List<float>(256);
        string output;
        string prefix;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void StartOptIn()
        {
            string[] args = Environment.GetCommandLineArgs();
            int flag = Array.IndexOf(args, Flag);
            if (flag == -1) return;

            // Require the only opt-in flag to have a local output directory.
            try
            {
                Require(flag + 1 < args.Length && Array.LastIndexOf(args, Flag) == flag,
                    "invalid_output_argument");
                Require(!Application.isBatchMode, "graphics_player_required");
                string path = LocalDirectory(args[flag + 1]);
                var smoke = new GameObject("Prague Drive smoke").AddComponent<PragueSmokeRun>();
                smoke.output = path;
                smoke.prefix = "prague-smoke-" + Guid.NewGuid().ToString("N");
                Application.logMessageReceived += smoke.CountRuntimeErrors;
                // The drive still needs the foreground. Keep the watchdog alive
                // if Windows focus changes during the opt-in run.
                Application.runInBackground = true;
                Debug.Log("PRAGUE_SMOKE started " + smoke.prefix);
            }
            catch (Exception error)
            {
                string reason = error is CheckFailed check ? check.Message : error.GetType().Name;
                Debug.LogError("PRAGUE_SMOKE invalid " + reason);
                Application.Quit(2);
            }
        }

        static string LocalDirectory(string supplied)
        {
            Require(Path.IsPathFullyQualified(supplied) && supplied.Length >= 3 && supplied[1] == ':',
                "absolute_local_output_required");
            string path = Path.GetFullPath(supplied);
            var drive = new DriveInfo(Path.GetPathRoot(path));
            Require(drive.DriveType == DriveType.Fixed || drive.DriveType == DriveType.Removable ||
                drive.DriveType == DriveType.Ram, "local_output_required");
            Require(Directory.Exists(path), "output_directory_missing");
            for (var dir = new DirectoryInfo(path); dir != null; dir = dir.Parent)
                Require((dir.Attributes & FileAttributes.ReparsePoint) == 0, "output_link_unsupported");
            return path;
        }

        static void Require(bool condition, string reason)
        {
            if (!condition) throw new CheckFailed(reason);
        }

        IEnumerator Start()
        {
            string failure = null;
            using (var checks = Checks())
            {
                while (true)
                {
                    object next;
                    try
                    {
                        if (!checks.MoveNext()) break;
                        next = checks.Current;
                    }
                    catch (Exception error)
                    {
                        failure = error is CheckFailed check ? check.Message : error.GetType().Name;
                        break;
                    }
                    yield return next;
                }
            }

            accelerating = false;
            Application.logMessageReceived -= CountRuntimeErrors;
            if (failure == null && result.runtimeErrors > 0) failure = "runtime_errors";
            result.timing = PragueSmokeChecks.MeasureTiming(frameTimes);
            result.status = failure == null ? "pass" : "fail";
            result.reason = failure ?? "";
            try
            {
                WriteNew("result.json", System.Text.Encoding.UTF8.GetBytes(JsonUtility.ToJson(result, true)));
            }
            catch (Exception error)
            {
                Debug.LogError("PRAGUE_SMOKE output_failed " + error.GetType().Name);
                Application.Quit(2);
                yield break;
            }

            if (failure == null) Debug.Log("PRAGUE_SMOKE pass " + prefix);
            else Debug.LogError("PRAGUE_SMOKE fail " + failure + " " + prefix);
            Application.Quit(failure == null ? 0 : 1);
        }

        IEnumerator<object> Checks()
        {
            double bootDeadline = Time.realtimeSinceStartupAsDouble + BootTimeoutSeconds;
            PragueGame game = null;
            while (true)
            {
                if (!game) game = FindFirstObjectByType<PragueGame>();
                if (game)
                {
                    Require(game.State != PragueGame.Mode.Error, "district_load_error");
                    if (game.State == PragueGame.Mode.Ready && Application.isFocused) break;
                    Require(game.State == PragueGame.Mode.Loading || game.State == PragueGame.Mode.Ready,
                        "unexpected_opening_state");
                }
                Require(Time.realtimeSinceStartupAsDouble < bootDeadline, "bootstrap_or_focus_timeout");
                yield return null;
            }

            // Let the first postprocessed frames settle while the GT is parked.
            for (int i = 0; i < 10; ++i) yield return null;
            yield return new WaitForEndOfFrame();
            Require(Application.isFocused && game.State == PragueGame.Mode.Ready, "opening_interrupted");
            var origin = game.Map.Starts[0];
            var car = game.Car;
            Require(Mathf.Abs(car.X - origin.X) < .02f && Mathf.Abs(car.Z - origin.Z) < .02f &&
                Mathf.Abs(Mathf.DeltaAngle(car.Yaw, origin.Yaw)) < .1f && Mathf.Abs(car.Speed) < .01f,
                "gt_not_at_andel_start");
            result.opening = Capture("opening.png");
            result.openingVisibleMeshes = VisibleMeshes(game);
            RequireFrame(result.opening);

            float startTime = game.DriveTime;
            double driveDeadline = Time.realtimeSinceStartupAsDouble + DriveTimeoutSeconds;
            accelerating = true;
            bool firstFrame = true;
            while (game.DriveTime - startTime < DriveSeconds)
            {
                Require(Application.isFocused, "lost_focus");
                Require(game.State == PragueGame.Mode.Ready || game.State == PragueGame.Mode.Driving,
                    "drive_interrupted");
                Require(Time.realtimeSinceStartupAsDouble < driveDeadline, "drive_timeout");
                yield return null;
                // The preceding PNG encode can delay the first drive frame.
                if (!firstFrame) frameTimes.Add(Time.unscaledDeltaTime * 1000);
                firstFrame = false;
            }

            accelerating = false;
            yield return new WaitForEndOfFrame();
            Require(Application.isFocused && game.State == PragueGame.Mode.Driving, "drive_interrupted");
            result.drive = PragueSmokeChecks.MeasureDrive(origin.X, origin.Z, origin.Yaw,
                car.X, car.Z, car.Speed, game.DriveTime - startTime);
            result.driving = Capture("driving.png");
            result.drivingVisibleMeshes = VisibleMeshes(game);
            RequireFrame(result.driving);
            Require(result.drive.Passed, "gt_did_not_drive_forward");
        }

        static int VisibleMeshes(PragueGame game)
        {
            var camera = Camera.main;
            Require(camera && camera.isActiveAndEnabled && camera.pixelWidth >= 64 && camera.pixelHeight >= 64,
                "camera_unavailable");

            var planes = GeometryUtility.CalculateFrustumPlanes(camera);
            int visible = 0;
            foreach (var renderer in game.GetComponentsInChildren<Renderer>())
            {
                if (!renderer.enabled || !renderer.isVisible ||
                    !GeometryUtility.TestPlanesAABB(planes, renderer.bounds)) continue;
                var material = renderer.sharedMaterial;
                Require(material && material.shader && material.shader.isSupported, "visible_shader_unsupported");
                if (material.shader.name == "Prague Drive/Surface") ++visible;
            }
            Require(visible >= 8, "street_meshes_not_visible");
            return visible;
        }

        PragueSmokeChecks.FrameEvidence Capture(string name)
        {
            var image = ScreenCapture.CaptureScreenshotAsTexture();
            Require(image, "screenshot_unavailable");
            try
            {
                result.width = image.width;
                result.height = image.height;
                var pixels = image.GetPixels32();
                var rgb = new byte[Columns * Rows * 3];
                int offset = 0;
                for (int row = 0; row < Rows; row++)
                {
                    int y = (int)((.22f + .62f * row / (Rows - 1)) * (image.height - 1));
                    for (int column = 0; column < Columns; column++)
                    {
                        int x = (int)((.15f + .70f * column / (Columns - 1)) * (image.width - 1));
                        var pixel = pixels[y * image.width + x];
                        rgb[offset++] = pixel.r;
                        rgb[offset++] = pixel.g;
                        rgb[offset++] = pixel.b;
                    }
                }
                byte[] png = image.EncodeToPNG();
                Require(png != null && png.Length != 0, "screenshot_encoding_failed");
                WriteNew(name, png);
                return PragueSmokeChecks.MeasureFrame(rgb);
            }
            finally
            {
                Destroy(image);
            }
        }

        static void RequireFrame(PragueSmokeChecks.FrameEvidence frame)
        {
            Require(!frame.HasErrorPink, "error_pink_visible");
            Require(frame.HasSceneDetail, "camera_image_blank_or_flat");
        }

        void WriteNew(string name, byte[] data)
        {
            using var file = new FileStream(Path.Combine(output, prefix + "-" + name),
                FileMode.CreateNew, FileAccess.Write, FileShare.Read);
            file.Write(data, 0, data.Length);
        }

        void CountRuntimeErrors(string message, string stack, LogType type)
        {
            if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert)
                ++result.runtimeErrors;
        }

        void OnDestroy()
        {
            accelerating = false;
            Application.logMessageReceived -= CountRuntimeErrors;
        }
    }
}
#endif
