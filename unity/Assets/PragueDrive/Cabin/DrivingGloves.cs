using System;
using UnityEngine;
using UnityEngine.Rendering;

namespace PragueDrive
{
    // The suspended cockpit controls visibility, including B, photo and walking.
    sealed class DrivingGloves
    {
        sealed class Arm
        {
            readonly Transform hand, thumb, fingers, sleeve;
            GloveMotion.Grip last;
            bool placed;

            public Arm(MeshLibrary library, Transform parent, int side)
            {
                var root = library.Load("Cabin/Glove", parent, (_, renderer) =>
                    renderer.shadowCastingMode = ShadowCastingMode.Off).transform;
                root.localScale = new Vector3(side, 1, 1);
                Transform Need(string part) => root.Find(part)
                    ?? throw new InvalidOperationException("Missing glove part " + part);
                hand = Need("hand");
                thumb = Need("thumb");
                fingers = Need("fingers");
                sleeve = Need("sleeve");
            }

            static void Set(Transform part, GloveMotion.Joint joint)
            {
                var p = joint.Point;
                var q = joint.Rotation;
                part.SetLocalPositionAndRotation(new Vector3(p.X, p.Y, p.Z), new Quaternion(q.X, q.Y, q.Z, q.W));
            }

            public void Show(GloveMotion.Grip grip)
            {
                if (placed && last.Angle == grip.Angle && last.Open == grip.Open) return;
                placed = true;
                last = grip;
                var pose = new GloveMotion.Pose(grip);
                Set(hand, pose.Palm);
                Set(thumb, pose.Thumb);
                Set(fingers, pose.Fingers);
                Set(sleeve, pose.Sleeve);
            }
        }

        readonly GameObject root;
        readonly Arm left, right;
        GloveMotion motion;

        public DrivingGloves(MeshLibrary library, Transform wheel, Quaternion column)
        {
            root = new GameObject("Driving gloves");
            root.SetActive(false);
            root.transform.SetParent(wheel.parent, false);
            root.transform.SetLocalPositionAndRotation(wheel.localPosition, column);
            left = new Arm(library, root.transform, -1);
            right = new Arm(library, root.transform, 1);
        }

        public bool Toggle(float wheel)
        {
            motion = motion == null ? new GloveMotion(wheel) : null;
            Present();
            root.SetActive(motion != null);
            return motion != null;
        }

        public void Step(float wheel) => motion?.Step(wheel, Time.unscaledDeltaTime);

        public void Present()
        {
            if (motion == null) return;
            left.Show(motion.Left);
            right.Show(motion.Right);
        }
    }
}
