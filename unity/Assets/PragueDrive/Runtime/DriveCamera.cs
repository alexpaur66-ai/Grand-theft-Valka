using UnityEngine;

namespace PragueDrive
{
    sealed class DriveCamera
    {
        readonly Camera camera;
        readonly DistrictGround ground;
        readonly SightLine walls;
        int view;
        float heading, orbit, lift, extension, height, pitch, zoom;
        CabinLook seatLook;
        Vector3 drag;
        bool dragging, lastRear, haveSpeed;
        float lastSpeed, kick;
        ChaseFeel feel = ChaseFeel.Standard;

        /// <summary>Chase-camera feel preset (F12). Standard is the camera as built.</summary>
        public ChaseFeel Feel { get => feel; set => feel = value.Name == null ? ChaseFeel.Standard : value; }

        public bool Hood => view == 2;
        public bool Seat => view == 3 && !lastRear;
        public bool InteriorSound => !lastRear && (Hood || Seat);
        public string Name => view == 0 ? "Chase" : view == 1 ? "High chase" : Hood ? "Bonnet" : "Driver's seat";

        public DriveCamera(Camera camera, DistrictGround ground, SightLine sight)
        {
            this.camera = camera;
            this.ground = ground;
            walls = sight;
        }

        static Vector3 Direction(float degrees) =>
            new Vector3(Mathf.Sin(degrees * Mathf.Deg2Rad), 0, Mathf.Cos(degrees * Mathf.Deg2Rad));

        public void Snap(in RidePose pose)
        {
            dragging = lastRear = haveSpeed = false;
            kick = 0;
            seatLook = default;
            heading = pose.Yaw;
            orbit = lift = zoom = 0;
            extension = 1;
            height = pose.BodyHeight;
            pitch = pose.Pitch;
        }

        public void Cycle(in RidePose pose)
        {
            view = (view + 1) % 4;
            Snap(pose);
        }

        // A held button may have moved anywhere while the map was open.
        public void CancelDrag()
        {
            dragging = false;
            seatLook.CancelDrag();
        }

        // A fixed front three-quarter composition looks back at Zlatý Anděl.
        // Cut on throttle input so the driver sees the road immediately.
        public void Opening(in RidePose pose)
        {
            var p = new Vector3((float)pose.X, pose.BodyHeight, (float)pose.Z);
            var eye = p - Direction(pose.Yaw - 153) * 6.45f + Vector3.up * 1.42f;
            Point(eye, p - Direction(pose.Yaw) * .8f + Vector3.up * 1.32f, 44);
        }

        // The model still supplies speed and the vehicle dimensions.
        public void Follow(DriveModel car, in RidePose pose, float dt, bool rear)
        {
            var p = new Vector3((float)pose.X, pose.BodyHeight, (float)pose.Z);
            if (rear != lastRear)
            {
                extension = 1;
                lastRear = rear;
                seatLook.CancelDrag();
            }
            float follow = 1 - Mathf.Exp(-dt * feel.Follow);
            // Lead into a turn and, in a slide, drift toward the way the car is
            // travelling. Both are zero in Standard.
            float lead = feel.SteerLead * Mathf.Clamp(pose.SteerAngle / 36f, -1, 1) * Mathf.Clamp01(car.Kph / 20f);
            heading = Mathf.LerpAngle(heading, pose.Yaw + lead + feel.SlipFollow * car.SlideAngle, follow);
            height = Mathf.Lerp(height, pose.BodyHeight, 1 - Mathf.Exp(-dt * 16));
            pitch = Mathf.Lerp(pitch, pose.Pitch, follow);

            if (Seat)
            {
                var pointer = Input.mousePosition;
                seatLook.Step(dt, Input.GetMouseButton(0), pointer.x, pointer.y, Screen.width, camera.aspect);
                GtCabin.Aim(camera, pose, seatLook);
                return;
            }

            if (Hood && !rear)
            {
                // In front of the windscreen, outside the driver's head.
                var lean = Quaternion.Euler(pitch, pose.Yaw, pose.Roll * .48f);
                var eye = p + lean * (car.IsCrossover
                    ? new Vector3(-.371f, 1.30f, 1.14f)
                    : car.IsSaloon ? new Vector3(-.34f, 1.17f, 1.02f) : new Vector3(-.32f, 1.19f, .67f));
                Point(eye, eye + lean * new Vector3(0, -.45f, 12), 68);
                return;
            }

            var mouse = Input.mousePosition;
            if (Input.GetMouseButton(0) && !rear)
            {
                if (dragging)
                {
                    float scale = 275f / Mathf.Max(Screen.width, 320);
                    orbit = Mathf.Repeat(orbit + (mouse.x - drag.x) * scale + 180, 360) - 180;
                    lift = Mathf.Clamp(lift - (mouse.y - drag.y) * scale * .024f, -1.05f, 3.2f);
                }
                drag = mouse;
                dragging = true;
            }
            else
            {
                dragging = false;
                float decay = Mathf.Exp(-dt * 5);
                orbit *= decay;
                lift *= decay;
            }
            zoom = Mathf.Clamp(zoom - .45f * Input.mouseScrollDelta.y, -1.1f, 2.35f);
            bool high = view == 1;
            Vector3 forward = Direction(heading - orbit + (rear ? 180 : 0));
            float speed = Mathf.Clamp01(car.Kph / 90);
            float distance = (high ? 8.3f : 6.05f) + .55f * speed + zoom + feel.Distance + feel.SpeedPullBack * speed;
            var arm = -forward * distance;
            var end = p + arm;
            // Tilt with the road grade but filter individual wheel impacts.
            float grade = Mathf.Sin(pitch * Mathf.Deg2Rad) * Vector3.Dot(Direction(pose.Yaw), forward);
            float baseLift = (high ? 3.95f : 2.45f) + lift + feel.Lift;
            if (car.IsCrossover) baseLift += .22f;
            float clear = walls.CameraFraction(p.x, p.y + .9f, p.z,
                end.x, height + baseLift + grade * distance, end.z);
            extension = Mathf.Min(clear, extension + dt * 1.6f);
            Vector3 position = p + extension * arm;
            float up = baseLift + grade * distance * extension;
            float tight = 1 - Mathf.SmoothStep(0, 1, Mathf.InverseLerp(.16f, .77f, extension));
            position.y = Mathf.Max(height + up + tight * 1.8f,
                                   ground.Sample(position.x, position.z).Height + 1.15f);
            // Rise over the roof if there is less than a car length of sight.
            position.y = Mathf.Max(position.y, p.y + tight * 3.5f);
            position.y = walls.CameraY(p.x, p.y + .9f, p.z, position.x, position.y, position.z);
            float look = (high ? 4.8f : 4.2f) + speed * 1.6f;
            Vector3 target = p + forward * look;
            target.y = height + (car.IsCrossover ? 1.07f : .9f) - grade * look;
            // The view opens on the throttle and narrows on the brake.
            float push = haveSpeed && dt > 0 ? Mathf.Clamp((Mathf.Abs(car.Speed) - lastSpeed) / dt / 5f, -1, 1) : 0;
            haveSpeed = true;
            lastSpeed = Mathf.Abs(car.Speed);
            kick += (push * feel.FovKick - kick) * (1 - Mathf.Exp(-dt * 4));
            Point(position, target, (high ? 55f : 57f) + speed * 4.5f + feel.Fov + feel.FovSpeed * speed + kick);
        }

        void Point(Vector3 eye, Vector3 target, float fov)
        {
            camera.transform.SetPositionAndRotation(eye, Quaternion.LookRotation(target - eye, Vector3.up));
            camera.fieldOfView = fov;
        }
    }
}
