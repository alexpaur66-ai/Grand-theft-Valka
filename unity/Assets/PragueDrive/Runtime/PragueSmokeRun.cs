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
        const float DriveSeconds = 2.25f;
        const int BootTimeoutSeconds = 120, DriveTimeoutSeconds = 15;
        const int Columns = 48, Rows = 27;

        [Serializable]
        sealed class Result
        {
            public string build;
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
        internal static KeyCode KeyDown { get; private set; }

        readonly Result result = new Result();
        readonly List<float> frameTimes = new List<float>(256);
        string output;
        string prefix;
        bool captureViews, checkCrossover;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void StartOptIn()
        {
            string[] args = Environment.GetCommandLineArgs();
            int flag = Array.IndexOf(args, PragueSmokeChecks.Flag);
            if (flag == -1) return;

            // Both modes use the same local directory and fresh run prefix.
            try
            {
                Require(PragueSmokeChecks.ReadOptions(args, flag, out bool views, out bool cross), "invalid_output_argument");
                Require(!Application.isBatchMode, "graphics_player_required");
                string path = LocalDirectory(args[flag + 1]);
                var smoke = new GameObject("Prague Drive smoke").AddComponent<PragueSmokeRun>();
                smoke.output = path;
                smoke.captureViews = views;
                smoke.checkCrossover = cross;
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
            KeyDown = KeyCode.None;
            Application.logMessageReceived -= CountRuntimeErrors;
            if (failure == null && result.runtimeErrors > 0) failure = "runtime_errors";
            result.timing = PragueSmokeChecks.MeasureTiming(frameTimes);
            result.build = BuildStamp.Label;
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

            // One command per Update. Keep these frames outside the drive
            // timings and run the iterator here so Start catches failures.
            double deadline = Time.realtimeSinceStartupAsDouble + DriveTimeoutSeconds;
            foreach (var key in CheckTransitions(game))
            {
                KeyDown = key;
                yield return null;
                KeyDown = KeyCode.None;
                Require(Application.isFocused, "lost_focus");
                Require(!Input.anyKey, "controls_interrupted");
                Require(Time.realtimeSinceStartupAsDouble < deadline, "transition_timeout");
            }

            if (checkCrossover)
            {
                deadline = Time.realtimeSinceStartupAsDouble + DriveTimeoutSeconds;
                foreach (var key in CheckCrossover(game))
                {
                    KeyDown = key;
                    yield return null;
                    KeyDown = KeyCode.None;
                    Require(Application.isFocused && !Input.anyKey, "crossover_interrupted");
                    Require(Time.realtimeSinceStartupAsDouble < deadline, "crossover_timeout");
                }
            }

            if (!captureViews) yield break;
            // Keep the optional images out of the timed drive sample. Run the
            // iterator here so Start records any exception in the same report.
            deadline = Time.realtimeSinceStartupAsDouble + 30;
            foreach (object wait in CompareViews(game))
            {
                yield return wait;
                Require(Application.isFocused, "lost_focus");
                Require(!Input.anyKey, "controls_interrupted");
                Require(game.State == PragueGame.Mode.Driving && !game.OnFoot, "view_interrupted");
                Require(Time.realtimeSinceStartupAsDouble < deadline, "view_timeout");
            }
        }

        IEnumerable<object> CompareViews(PragueGame game)
        {
            game.Pin.Clear();
            game.Travel(0);
            KeyDown = KeyCode.Tab;
            yield return null;
            KeyDown = KeyCode.None;
            Require(game.HideHud && game.InSeat, "view_setup_failed");
            game.ToggleRain();
            Require(game.Raining, "view_rain_unavailable");

            // Let the shower reach full strength. Capture from the player's
            // own view at end of frame, never from the operating system.
            float start = game.DriveTime;
            while (game.DriveTime - start < 1.45f) yield return null;
            yield return new WaitForEndOfFrame();
            Require(game.InSeat && game.Car.Wetness >= .99f &&
                    game.LightPreset == PragueAtmosphere.Look.Overcast, "view_rain_failed");
            CheckView(game, "rain-seat.png");

            game.ToggleRain();
            game.ChangeWeather();
            game.Travel(4);
            KeyDown = KeyCode.C;
            yield return null;
            KeyDown = KeyCode.None;
            start = game.DriveTime;
            while (game.DriveTime - start < 1.2f) yield return null;
            yield return new WaitForEndOfFrame();
            Require(!game.InSeat && game.Lights && game.Car.Wetness <= .01f &&
                    game.LightPreset == PragueAtmosphere.Look.BlueHour, "view_hill_failed");
            CheckView(game, "hill-dusk.png");

            // Compare the same parked GT and street in both light settings.
            game.ChangeWeather();
            game.Travel(0);
            start = game.DriveTime;
            while (game.DriveTime - start < .4f) yield return null;
            yield return new WaitForEndOfFrame();
            Require(!game.InSeat && game.Lights && !game.Raining &&
                    game.LightPreset == PragueAtmosphere.Look.Night, "view_night_failed");
            CheckView(game, "andel-night.png");

            // Night is followed by Clear morning, then the cycle returns to
            // Late afternoon.
            game.ChangeWeather();
            Require(game.LightPreset == PragueAtmosphere.Look.Morning && !game.Raining, "view_morning_failed");
            game.ChangeWeather();
            game.Travel(0);
            start = game.DriveTime;
            while (game.DriveTime - start < .4f) yield return null;
            yield return new WaitForEndOfFrame();
            Require(!game.InSeat && game.LightPreset == PragueAtmosphere.Look.Afternoon, "view_andel_failed");
            CheckView(game, "andel.png");
        }

        void CheckView(PragueGame game, string name)
        {
            Require(game.HideHud && Screen.width == result.width && Screen.height == result.height,
                "view_layout_changed");
            VisibleMeshes(game);
            RequireFrame(Capture(name));
        }

        // Optional, after the GT drive and outside its timing sample. Start
        // and finish in the GT seat for the standard comparison images.
        static IEnumerable<KeyCode> CheckCrossover(PragueGame game)
        {
            game.Travel(0);
            var car = game.Car;
            Require(car.Body == VehicleBody.Gt && game.InSeat, "crossover_setup_failed");
            var origin = (car.X, car.Z, car.Yaw);
            accelerating = true;
            yield return KeyCode.F5;
            yield return KeyCode.None;
            accelerating = false;
            Require(car.IsCrossover && game.InSeat && car.BodySpeed == 0 && car.Throttle == 0 &&
                (car.X, car.Z, car.Yaw) == origin, "crossover_switch_failed");
            var pivot = Vector3.up * .508f;
            var eye = new Vector3(car.X, car.BodyHeight, car.Z) + pivot +
                Quaternion.Euler(car.Pitch, car.Yaw, car.Roll) * (CrossoverCabin.Eye - pivot);
            Require(Vector3.Distance(Camera.main.transform.position, eye) < .002f, "crossover_eye_failed");
            yield return KeyCode.F;
            yield return KeyCode.F5;
            Require(car.IsCrossover && game.OnFoot && game.CanEnter, "crossover_walk_failed");
            yield return KeyCode.F;
            Require(car.IsCrossover && game.InSeat, "crossover_reentry_failed");
            yield return KeyCode.M;
            yield return KeyCode.F5;
            Require(car.IsCrossover && game.State == PragueGame.Mode.Map, "crossover_pause_failed");
            yield return KeyCode.M;
            yield return KeyCode.U;
            yield return KeyCode.F5;
            Require(car.IsCrossover && game.State == PragueGame.Mode.Photo, "crossover_photo_failed");
            yield return KeyCode.U;
            accelerating = true;
            float start = game.DriveTime;
            while (game.DriveTime - start < .45f) yield return KeyCode.None;
            yield return KeyCode.F5;
            accelerating = false;
            Require(car.IsCrossover && car.Speed > 1 && game.InSeat, "crossover_drive_failed");
            CheckMovingSeat(game);
            yield return KeyCode.X;
            Require(car.IsCrossover && car.BodySpeed == 0 && game.InSeat, "crossover_recovery_failed");
            yield return KeyCode.F5;
            Require(car.IsSaloon && game.InSeat && car.BodySpeed == 0, "saloon_switch_failed");
            CheckMovingSeat(game);
            yield return KeyCode.F;
            Require(game.OnFoot && game.CanEnter && car.IsSaloon, "saloon_exit_failed");
            yield return KeyCode.F;
            Require(game.InSeat && car.IsSaloon, "saloon_entry_failed");
            accelerating = true;
            start = game.DriveTime;
            while (game.DriveTime - start < .55f) yield return KeyCode.None;
            accelerating = false;
            Require(car.Speed > .6f, "saloon_drive_failed");
            CheckMovingSeat(game);
            yield return KeyCode.X;
            yield return KeyCode.F5;
            Require(car.Body == VehicleBody.Gt && game.InSeat && car.BodySpeed == 0, "saloon_return_failed");
        }

        static void CheckMovingSeat(PragueGame game)
        {
            var pose = game.Ride;
            var pivot = Vector3.up * .508f;
            var local = pose.Crossover ? CrossoverCabin.Eye : pose.Body == VehicleBody.Saloon ? SaloonCabin.Eye : GtCabin.Eye;
            var eye = new Vector3((float)pose.X, pose.BodyHeight, (float)pose.Z) + pivot +
                Quaternion.Euler(pose.Pitch, pose.Yaw, pose.Roll) * (local - pivot);
            Require(pose.Body == game.Car.Body && game.InSeat &&
                Vector3.Distance(Camera.main.transform.position, eye) < .001f, "moving_seat_out_of_sync");
        }

        static IEnumerable<KeyCode> CheckTransitions(PragueGame game)
        {
            var car = game.Car;
            var camera = Camera.main;
            Require(camera && camera.isActiveAndEnabled, "camera_unavailable");
            var recovery = game.Map.Recover(car.X, car.Z, car.Yaw);
            yield return KeyCode.X;
            Require(game.State == PragueGame.Mode.Driving && !game.OnFoot && car.BodySpeed == 0 &&
                Mathf.Abs(car.X - recovery.X) < .02f && Mathf.Abs(car.Z - recovery.Z) < .02f &&
                Mathf.Abs(Mathf.DeltaAngle(car.Yaw, recovery.Yaw)) < .1f, "recovery_failed");

            yield return KeyCode.F;
            Require(game.OnFoot && game.CanEnter && game.CarDistance > DriveModel.HalfWidth, "exit_failed");
            float x = game.PlayerX, z = game.PlayerZ;
            float start = game.DriveTime;
            accelerating = true;
            while (game.DriveTime - start < .05f) yield return KeyCode.None;
            var walkingEye = camera.transform.position;
            Require(game.OnFoot && game.CanEnter && (game.PlayerX != x || game.PlayerZ != z) &&
                walkingEye.x == game.PlayerX && walkingEye.z == game.PlayerZ, "walk_failed");

            // Keep forward down through re-entry. It must not operate the pedal.
            yield return KeyCode.F;
            Require(!game.OnFoot && !game.CanEnter, "entry_failed");
            for (int i = 0; i < 3; ++i) yield return KeyCode.C;
            var cabin = new Vector3(car.X, car.BodyHeight + 1, car.Z);
            Require(game.InSeat && Vector3.Distance(camera.transform.position, cabin) < .6f, "driver_view_failed");
            Require(car.Throttle == 0 && car.BodySpeed == 0 && car.X == recovery.X && car.Z == recovery.Z,
                "walking_input_moved_gt");
            accelerating = false;
            yield return KeyCode.None;
            accelerating = true;
            start = game.DriveTime;
            while (game.DriveTime - start < .1f) yield return KeyCode.None;
            accelerating = false;
            Require(car.Speed > 0 && car.Throttle > 0, "pedal_did_not_resume");

            var eye = camera.transform.position;
            var rotation = camera.transform.rotation;
            float fov = camera.fieldOfView;
            var moving = (game.DriveTime, car.X, car.Z, car.Yaw, car.Speed);
            CheckMovingSeat(game);
            var ride = game.Ride;
            bool Frozen() => moving == (game.DriveTime, car.X, car.Z, car.Yaw, car.Speed) && ride.Equals(game.Ride);
            yield return KeyCode.U;
            Require(game.State == PragueGame.Mode.Photo && Frozen() &&
                Vector3.Distance(camera.transform.position, eye) > 1, "photo_composition_failed");
            yield return KeyCode.U;
            Require(game.State == PragueGame.Mode.Driving && game.InSeat && Frozen() &&
                camera.transform.position == eye && camera.transform.rotation == rotation &&
                Mathf.Approximately(camera.fieldOfView, fov), "photo_restore_failed");

            yield return KeyCode.M;
            Require(game.State == PragueGame.Mode.Map && Frozen(), "map_pause_failed");
            yield return KeyCode.None;
            Require(game.State == PragueGame.Mode.Map && Frozen(), "map_advanced");
            yield return KeyCode.M;
            Require(game.State == PragueGame.Mode.Driving && game.InSeat && Frozen(), "map_return_failed");

            // Browse the directory without moving the GT. Down selects the hill
            // start. The first Enter sets the pin and the second resumes driving.
            yield return KeyCode.M;
            yield return KeyCode.Tab;
            Require(game.Exploring && Frozen() && !game.HideHud && !game.Pin.Active &&
                game.Places.Results.Count >= 2, "explorer_open_failed");
            var destination = game.Places.Results[1];
            yield return KeyCode.DownArrow;
            yield return KeyCode.Return;
            var pin = game.Pin;
            Require(game.Exploring && Frozen() && pin.Active && pin.Routed &&
                pin.Name == destination.Name && pin.X == destination.X && pin.Z == destination.Z,
                "explorer_pin_failed");
            yield return KeyCode.Return;
            Require(game.State == PragueGame.Mode.Driving && game.InSeat && Frozen() &&
                !game.HideHud && pin.Active && pin.Routed, "explorer_resume_failed");
            while (game.DriveTime - moving.DriveTime < .02f) yield return KeyCode.None;
            Require(game.InSeat && (car.X != moving.X || car.Z != moving.Z), "drive_did_not_resume");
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
            KeyDown = KeyCode.None;
            Application.logMessageReceived -= CountRuntimeErrors;
        }
    }
}
#endif
