using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace PragueDrive
{
    // Created only when the driver opts in. This component has no automatic
    // Update or camera-event hook. PragueGame schedules it once in LateUpdate.
    sealed class CabinMirror : MonoBehaviour
    {
        const int Width = 384, Height = 102;
        const double Interval = 1.0 / 15;
        List<Renderer> vehicleRenderers;
        Camera rear;
        MeshRenderer glass, housing, windows;
        Plane[] showFrustum;
        Material original, display;
        RenderTexture target;
        UniversalRenderPipeline.SingleCameraRequest request;
        bool rendering, failed, showing;
        double nextCapture;
        int lastFrame = -1;
        internal bool Failed => failed;
        bool Crossover => showFrustum != null;

        internal void ConfigureCrossover(MeshRenderer face, MeshRenderer bezel, MeshRenderer bodyWindows)
        {
            glass = face;
            housing = bezel;
            windows = bodyWindows;
            showFrustum = new Plane[6];
        }

        // Saloon and any later flat interior mirror: same pass, own lens.
        PlanarMirrorLens lens;

        internal void ConfigureLens(MeshRenderer face, MeshRenderer bezel, MeshRenderer bodyWindows, PlanarMirrorLens mirrorLens)
        {
            ConfigureCrossover(face, bezel, bodyWindows);
            lens = mirrorLens;
        }

        static Vector3 Point(System.Numerics.Vector3 p) => new Vector3(p.X, p.Y, p.Z);

        void Prepare()
        {
            // The wing mirrors and other chrome continue to use their original
            // material. This is the only mesh whose material slot can change.
            if (!Crossover)
            {
                var face = transform.Find("rearGlass/chrome");
                if (face) glass = face.GetComponent<MeshRenderer>();
            }
            var shader = Resources.Load<Shader>("Cabin/RearGlass");
            if (!glass || !shader || !shader.isSupported)
                throw new InvalidOperationException("Missing centre glass or unsupported mirror shader.");
            original = glass.sharedMaterial;
            var mount = new GameObject("Rear camera");
            mount.transform.SetParent(transform, false);
            rear = mount.AddComponent<Camera>();
            rear.enabled = false;
            rear.allowHDR = rear.allowMSAA = rear.allowDynamicResolution = false;
            rear.clearFlags = CameraClearFlags.Skybox;
            int width = lens != null ? lens.Width : Crossover ? ReverseMirrorShape.Width : Width;
            int height = lens != null ? lens.Height : Crossover ? ReverseMirrorShape.Height : Height;
            rear.aspect = (float)width / height;
            rear.farClipPlane = 110f;
            if (lens != null)
            {
                rear.fieldOfView = lens.VerticalFov;
                rear.nearClipPlane = lens.Near;
                mount.transform.SetLocalPositionAndRotation(Point(lens.VirtualEye),
                                                             Quaternion.LookRotation(Point(lens.Forward), Point(lens.Up)));
                var plane = lens.CameraClipPlane;
                rear.projectionMatrix = rear.CalculateObliqueMatrix(new Vector4(plane.X, plane.Y, plane.Z, plane.W));
            }
            else if (Crossover)
            {
                ReverseMirrorShape.LensBasis(out var ahead, out _, out var up);
                rear.fieldOfView = ReverseMirrorShape.VerticalFov;
                rear.nearClipPlane = ReverseMirrorShape.Near;
                mount.transform.SetLocalPositionAndRotation(Point(ReverseMirrorShape.VirtualEye),
                                                             Quaternion.LookRotation(Point(ahead), Point(up)));
                // Unity camera space looks down -Z. This plane clips the
                // front of the car while keeping the seats and rear pillars.
                var clip = ReverseMirrorShape.CameraClipPlane;
                rear.projectionMatrix = rear.CalculateObliqueMatrix(new Vector4(clip.X, clip.Y, clip.Z, clip.W));
            }
            else
            {
                rear.fieldOfView = Camera.HorizontalToVerticalFieldOfView(68f, rear.aspect);
                // Nearby garage walls and other obstacles must remain visible.
                rear.nearClipPlane = .08f;
                mount.transform.SetLocalPositionAndRotation(new Vector3(-.057f, 1.222f, .334f),
                                                             Quaternion.Euler(3.5f, 180f, 0));
            }
            var data = mount.AddComponent<UniversalAdditionalCameraData>();
            data.renderType = CameraRenderType.Base;
            data.renderPostProcessing = data.renderShadows = data.allowXRRendering = false;
            data.requiresColorOption = data.requiresDepthOption = CameraOverrideOption.Off;
            target = new RenderTexture(width, height, 16, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB)
            {
                name = Crossover ? "Crossover rear view" : "GT rear view",
                filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp,
                antiAliasing = 1, useMipMap = false, autoGenerateMips = false
            };
            request = new UniversalRenderPipeline.SingleCameraRequest { destination = target };
            if (data.scriptableRenderer == null || !RenderPipeline.SupportsRenderRequest(rear, request))
                throw new InvalidOperationException("The active renderer does not support a single camera request.");
            display = new Material(shader) { name = Crossover ? "Crossover centre mirror" : "GT centre mirror" };
            display.SetTexture("_BaseMap", target);
        }

        void Capture(Transform vehicle)
        {
            if (Crossover)
            {
                CaptureCrossover();
                return;
            }
            // A near plane behind the rear bumper also cuts through nearby walls.
            // Hide the one vehicle for this synchronous camera request instead.
            vehicleRenderers ??= new List<Renderer>(128);
            vehicle.GetComponentsInChildren<Renderer>(true, vehicleRenderers);
            int hidden = 0;
            try
            {
                for (int i = 0; i < vehicleRenderers.Count; ++i)
                {
                    var renderer = vehicleRenderers[i];
                    if (!renderer || renderer.forceRenderingOff) continue;
                    vehicleRenderers[hidden++] = renderer;
                    renderer.forceRenderingOff = true;
                }
                RenderPipeline.SubmitRenderRequest(rear, request);
            }
            finally
            {
                for (int i = 0; i < hidden; ++i)
                    if (vehicleRenderers[i]) vehicleRenderers[i].forceRenderingOff = false;
                vehicleRenderers.Clear();
            }
        }

        void CaptureCrossover()
        {
            bool glassHidden = glass.forceRenderingOff, housingHidden = housing.forceRenderingOff;
            bool windowsVisible = windows.enabled;
            try
            {
                glass.forceRenderingOff = housing.forceRenderingOff = true;
                // The seat camera hides the body glazing. In the reflection
                // the oblique plane rejects the front pane and the tailgate
                // still has its real tint. No mirror displays itself.
                windows.enabled = true;
                RenderPipeline.SubmitRenderRequest(rear, request);
            }
            finally
            {
                if (windows) windows.enabled = windowsVisible;
                if (housing) housing.forceRenderingOff = housingHidden;
                if (glass) glass.forceRenderingOff = glassHidden;
            }
        }

        public void UpdateGlass(Camera main, bool active, Transform vehicle)
        {
            if (rendering) return;
            if (!active || !isActiveAndEnabled || !vehicle || !main || !main.isActiveAndEnabled || main.targetTexture ||
                Application.isBatchMode || Camera.current || !(RenderPipelineManager.currentPipeline is UniversalRenderPipeline))
            {
                Suspend();
                return;
            }
            if (failed || lastFrame == Time.frameCount) return;
            if (Crossover)
            {
                GeometryUtility.CalculateFrustumPlanes(main, showFrustum);
                if (!glass || (main.cullingMask & (1 << glass.gameObject.layer)) == 0 ||
                    !GeometryUtility.TestPlanesAABB(showFrustum, glass.bounds))
                {
                    Restore();
                    return;
                }
            }
            double now = Time.unscaledTimeAsDouble;
            // The camera is parented to the cabin. Detect a jump even on a
            // throttled frame so a teleport never presents the previous street.
            if (showing && (!target.IsCreated() || (transform.position - lastPosition).sqrMagnitude > 9f ||
                            Quaternion.Angle(transform.rotation, lastRotation) > 24f))
                Restore();
            if ((showing || Crossover) && now < nextCapture) return;
            rendering = true;
            lastFrame = Time.frameCount;
            var previous = RenderTexture.active;
            try
            {
                if (!rear) Prepare();
                rear.cullingMask = main.cullingMask;
                if (!target.IsCreated() && !target.Create())
                    throw new InvalidOperationException("Unable to create the mirror texture.");
                Capture(vehicle);
                // Keep the probe material until the first fresh render returns.
                if (!isActiveAndEnabled)
                {
                    Suspend();
                    return;
                }
                if (!target.IsCreated()) throw new InvalidOperationException("Mirror texture was lost.");
                if (!showing) glass.sharedMaterial = display;
                showing = true;
                nextCapture = now + Interval;
                lastPosition = transform.position;
                lastRotation = transform.rotation;
            }
            catch (Exception error)
            {
                failed = true;
                Release();
                Debug.LogWarning("Live rear view unavailable. Using street reflections. " + error.Message);
            }
            finally
            {
                if (rear) rear.targetTexture = null;
                RenderTexture.active = previous;
                rendering = false;
            }
        }

        Vector3 lastPosition;
        Quaternion lastRotation;

        void Restore()
        {
            if (showing && glass) glass.sharedMaterial = original;
            showing = false;
        }

        void Suspend()
        {
            Restore();
            if (!Crossover) return;
            if (target && target.IsCreated()) target.Release();
            nextCapture = 0;
        }

        void Release()
        {
            Restore();
            if (rear)
            {
                rear.targetTexture = null;
                Destroy(rear.gameObject);
            }
            if (display) Destroy(display);
            if (target)
            {
                target.Release();
                Destroy(target);
            }
            request = null;
        }

        void OnDisable()
        {
            // A renderer callback can disable a view during a request. Keep
            // its target alive until the synchronous capture has unwound.
            if (rendering) Restore();
            else Suspend();
        }
        void OnDestroy() => Release();
    }
}
