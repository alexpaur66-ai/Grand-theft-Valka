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
        readonly List<Renderer> vehicleRenderers = new List<Renderer>(128);
        Camera rear;
        MeshRenderer glass;
        Material original, display;
        RenderTexture target;
        UniversalRenderPipeline.SingleCameraRequest request;
        bool rendering, failed, showing;
        double nextCapture;
        int lastFrame = -1;
        internal bool Failed => failed;

        void Prepare()
        {
            // The wing mirrors and other chrome continue to use their original
            // material. This is the only mesh whose material slot can change.
            var face = transform.Find("rearGlass/chrome");
            var shader = Resources.Load<Shader>("Cabin/RearGlass");
            if (!face || !shader || !shader.isSupported)
                throw new InvalidOperationException("Missing centre glass or unsupported mirror shader.");
            glass = face.GetComponent<MeshRenderer>();
            original = glass.sharedMaterial;
            var mount = new GameObject("Rear camera");
            mount.transform.SetParent(transform, false);
            rear = mount.AddComponent<Camera>();
            rear.enabled = false;
            rear.allowHDR = rear.allowMSAA = rear.allowDynamicResolution = false;
            rear.clearFlags = CameraClearFlags.Skybox;
            rear.aspect = (float)Width / Height;
            rear.fieldOfView = Camera.HorizontalToVerticalFieldOfView(68f, rear.aspect);
            rear.farClipPlane = 110f;
            // Nearby garage walls and other obstacles must remain visible.
            rear.nearClipPlane = .08f;
            mount.transform.SetLocalPositionAndRotation(new Vector3(-.057f, 1.222f, .334f),
                                                         Quaternion.Euler(3.5f, 180f, 0));
            var data = mount.AddComponent<UniversalAdditionalCameraData>();
            data.renderType = CameraRenderType.Base;
            data.renderPostProcessing = data.renderShadows = data.allowXRRendering = false;
            data.requiresColorOption = data.requiresDepthOption = CameraOverrideOption.Off;
            target = new RenderTexture(Width, Height, 16, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB)
            {
                name = "GT rear view", filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp,
                antiAliasing = 1, useMipMap = false, autoGenerateMips = false
            };
            request = new UniversalRenderPipeline.SingleCameraRequest { destination = target };
            if (data.scriptableRenderer == null || !RenderPipeline.SupportsRenderRequest(rear, request))
                throw new InvalidOperationException("The active renderer does not support a single camera request.");
            display = new Material(shader) { name = "GT centre mirror" };
            display.SetTexture("_BaseMap", target);
        }

        void Capture(Transform vehicle)
        {
            // A near plane behind the rear bumper also cuts through nearby walls.
            // Hide the one vehicle for this synchronous camera request instead.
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

        public void UpdateGlass(Camera main, bool active, Transform vehicle)
        {
            if (rendering) return;
            if (!active || !isActiveAndEnabled || !vehicle || !main || !main.isActiveAndEnabled || main.targetTexture ||
                Application.isBatchMode || Camera.current || !(RenderPipelineManager.currentPipeline is UniversalRenderPipeline))
            {
                Restore();
                return;
            }
            if (failed || lastFrame == Time.frameCount) return;
            double now = Time.unscaledTimeAsDouble;
            // The camera is parented to the cabin. Detect a jump even on a
            // throttled frame so a teleport never presents the previous street.
            if (showing && (!target.IsCreated() || (transform.position - lastPosition).sqrMagnitude > 9f ||
                            Quaternion.Angle(transform.rotation, lastRotation) > 24f))
                Restore();
            if (showing && now < nextCapture) return;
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
                if (!target.IsCreated()) throw new InvalidOperationException("Mirror texture was lost.");
                if (!isActiveAndEnabled) return;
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

        void OnDisable() => Restore();
        void OnDestroy() => Release();
    }
}
