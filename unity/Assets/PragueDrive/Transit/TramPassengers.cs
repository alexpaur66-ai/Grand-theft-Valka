using System;
using System.IO;
using UnityEngine;

namespace PragueDrive
{
    // One shared skin, twelve local joints and one draw per coach. The
    // source riders, clothing, tint and lighting stay in the original pack.
    internal sealed class TramPassengers
    {
        const float HipY = 1.364f, NeckY = 1.856f;
        readonly Transform root;
        readonly Transform[] bones = new Transform[1 + PassengerMotion.Seats.Length * 3];
        readonly bool returnService;
        PassengerMotion.Coach last;
        float lastStrength = -1;

        static Transform Joint(string name, Transform parent, Vector3 position)
        {
            var joint = new GameObject(name).transform;
            joint.SetParent(parent, false);
            joint.localPosition = position;
            return joint;
        }

        internal TramPassengers(MeshRenderer source, bool returnService)
        {
            this.returnService = returnService;
            root = source.transform.parent;
            var geometry = source.GetComponent<MeshFilter>().sharedMesh;
            var skinRoot = Joint("Rider skin", root, Vector3.zero);
            bones[0] = Joint("Fixed lower body", skinRoot, Vector3.zero);
            for (int i = 0; i < PassengerMotion.Seats.Length; ++i)
            {
                ref readonly var seat = ref PassengerMotion.Seats[i];
                int body = 1 + i*3;
                bones[body] = Joint("Seat " + (i + 1), bones[0], new Vector3(seat.X, HipY, seat.Z));
                bones[body+1] = Joint("Neck", bones[body], new Vector3(0, NeckY-HipY, 0));
                bones[body+2] = Joint("Forearm", bones[body], Vector3.zero);
            }
            if (geometry.isReadable) Bind(geometry, skinRoot);

            var skin = skinRoot.gameObject.AddComponent<SkinnedMeshRenderer>();
            skin.sharedMesh = geometry;
            skin.sharedMaterial = source.sharedMaterial;
            skin.rootBone = bones[0];
            skin.bones = bones;
            skin.quality = SkinQuality.Bone2;
            skin.shadowCastingMode = source.shadowCastingMode;
            skin.receiveShadows = source.receiveShadows;
            var bounds = geometry.bounds;
            bounds.Expand(.18f); // covers the full tested motion envelope
            skin.localBounds = bounds;
            source.gameObject.SetActive(false);
        }

        void Bind(Mesh geometry, Transform skinRoot)
        {
            var vertices = geometry.vertices;
            var markers = geometry.uv;
            if (vertices.Length != markers.Length) throw new InvalidDataException("Missing tram rider skin weights.");
            var weights = new BoneWeight[vertices.Length];
            var bind = new Matrix4x4[bones.Length];
            for (int i = 0; i < bones.Length; ++i) bind[i] = bones[i].worldToLocalMatrix * skinRoot.localToWorldMatrix;
            for (int i = 0; i < vertices.Length; ++i)
            {
                int slot = (int)markers[i].x, region = (int)markers[i].y;
                if (region == 3)
                {
                    weights[i] = Blend(0, 0, 0);
                    continue;
                }
                if ((uint)slot >= PassengerMotion.Seats.Length || region < -1 || region > 2)
                    throw new InvalidDataException("Invalid tram rider skin region.");
                int body = 1 + slot*3;
                float y = vertices[i].y;
                switch (region)
                {
                    case -1: weights[i] = Blend(body, body+1, PassengerMotion.NeckWeight(y)); break;
                    case 1: weights[i] = Blend(body+1, body, 0); break;
                    case 2: weights[i] = Blend(body, body+2, PassengerMotion.HandWeight(y)); break;
                    default: weights[i] = Blend(0, body, PassengerMotion.BodyWeight(y)); break;
                }
            }
            geometry.bindposes = bind;
            geometry.boneWeights = weights;
            geometry.UploadMeshData(true);
        }

        static BoneWeight Blend(int a, int b, float t) => t <= .5f
            ? new BoneWeight { boneIndex0 = a, weight0 = 1-t, boneIndex1 = b, weight1 = t }
            : new BoneWeight { boneIndex0 = b, weight0 = t, boneIndex1 = a, weight1 = 1-t };

        internal void Show(Vector3 eye, in PassengerMotion.Coach coach, bool photoFreeze)
        {
            // Distance to the occupied part of the long coach. Far riders
            // retain the exact rest geometry and their single renderer.
            float strength = photoFreeze && lastStrength >= 0 ? lastStrength : Strength(eye);
            if (strength == lastStrength && (strength == 0 || coach.SamePose(in last))) return;
            last = coach;
            lastStrength = strength;
            const float degrees = Mathf.Rad2Deg;
            for (int i = 0; i < PassengerMotion.Seats.Length; ++i)
            {
                ref readonly var seat = ref PassengerMotion.Seats[i];
                var pose = PassengerMotion.Evaluate(in seat, in coach, returnService, strength);
                int body = 1 + i*3;
                bones[body].localRotation = Quaternion.Euler(pose.Lean*degrees, 0, pose.Roll*degrees);
                bones[body].localScale = new Vector3(1 + .55f*pose.Breath, 1, 1 + pose.Breath);
                bones[body+1].localRotation = Quaternion.Euler(pose.Pitch*degrees, (seat.RestYaw + pose.Yaw)*degrees, 0)
                    * Quaternion.Euler(0, -seat.RestYaw*degrees, 0);
                bones[body+2].localPosition = new Vector3(0, pose.Hand, 0);
            }
        }

        float Strength(Vector3 eye)
        {
            if ((eye - root.position).sqrMagnitude >= 34*34) return 0;
            Vector3 local = root.InverseTransformPoint(eye);
            local.y -= 1.8f;
            local.z -= Mathf.Clamp(local.z, -4.25f, 4.55f);
            return PassengerMotion.NearStrength(local.magnitude);
        }
    }
}
