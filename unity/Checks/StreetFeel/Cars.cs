using System;
using PragueDrive;
using PragueDrive.Prototype;
using static System.MathF;

// The same harness drives the production GT and the prototype copy.
interface ICar
{
    float X { get; }
    float Z { get; }
    float Yaw { get; }
    float Speed { get; }
    float Kph { get; }
    float BodyHeight { get; }
    float Pitch { get; }
    float Roll { get; }
    float SteerAngle { get; }
    float Bump { get; }
    float Impact { get; }
    float Wetness { set; }
    float WheelHeight(int i);
    void SetEnvironment(Func<float, float, DriveSurface> ground);
    void SetObstacles(DriveObstacle[] obstacles);
    void Reset(float x, float z, float yaw);
    void Step(float seconds, float gas, float brake, float steer, bool handbrake);
}

static class CarExtensions
{
    // Body height above each wheel (FL, FR, RL, RR), following pitch and roll.
    public static float Corner(this ICar car, int i)
    {
        float side = (i & 1) == 0 ? -DriveModel.Track : DriveModel.Track, end = i < 2 ? DriveModel.Axle : -DriveModel.Axle;
        return car.BodyHeight - Sin(car.Pitch * PI / 180) * end + Sin(car.Roll * PI / 180) * side;
    }

    public static FeelTrace.Frame Pose(this ICar car, float t, float s) => new FeelTrace.Frame
    {
        T = t, S = s, X = car.X, Z = car.Z, Heave = car.BodyHeight, Pitch = car.Pitch, Roll = car.Roll, Yaw = car.Yaw,
        Steer = car.SteerAngle, Speed = car.Speed, Bump = car.Bump, Impact = car.Impact,
        C0 = car.Corner(0), C1 = car.Corner(1), C2 = car.Corner(2), C3 = car.Corner(3),
    };

    // How far any wheel's contact sits above the body corner's 5.8 cm rigid
    // stop: positive values are visible wheel intrusion into the arch.
    public static float Intrusion(this ICar car)
    {
        float tilt = Sin(car.Pitch * PI / 180), lean = Sin(car.Roll * PI / 180), worst = float.NegativeInfinity;
        for (int i = 0; i < 4; ++i)
        {
            float side = (i & 1) == 0 ? -DriveModel.Track : DriveModel.Track, end = i < 2 ? DriveModel.Axle : -DriveModel.Axle;
            float contact = car.WheelHeight(i) - DriveModel.TyreRadius;
            worst = Max(worst, contact - .058f - (car.BodyHeight - tilt * end + lean * side));
        }
        return worst;
    }
}

sealed class Production : ICar
{
    readonly DriveModel m = new();
    public float X => m.X; public float Z => m.Z; public float Yaw => m.Yaw; public float Speed => m.Speed;
    public float Kph => m.Kph; public float BodyHeight => m.BodyHeight; public float Pitch => m.Pitch;
    public float Roll => m.Roll; public float SteerAngle => m.SteerAngle; public float Bump => m.Bump;
    public float Impact => m.Impact; public float Wetness { set => m.Wetness = value; }
    public float WheelHeight(int i) => m.WheelHeight(i);
    public void SetEnvironment(Func<float, float, DriveSurface> g) => m.SetEnvironment(g);
    public void SetObstacles(DriveObstacle[] o) => m.SetObstacles(o);
    public void Reset(float x, float z, float yaw) => m.Reset(x, z, yaw);
    public void Step(float s, float g, float b, float st, bool h) => m.Step(s, g, b, st, h);
}

sealed class Rubber : ICar
{
    readonly StreetFeelModel m = new();
    public float X => m.X; public float Z => m.Z; public float Yaw => m.Yaw; public float Speed => m.Speed;
    public float Kph => m.Kph; public float BodyHeight => m.BodyHeight; public float Pitch => m.Pitch;
    public float Roll => m.Roll; public float SteerAngle => m.SteerAngle; public float Bump => m.Bump;
    public float Impact => m.Impact; public float Wetness { set => m.Wetness = value; }
    public float WheelHeight(int i) => m.WheelHeight(i);
    public void SetEnvironment(Func<float, float, DriveSurface> g) => m.SetEnvironment(g);
    public void SetObstacles(DriveObstacle[] o) => m.SetObstacles(o);
    public void Reset(float x, float z, float yaw) => m.Reset(x, z, yaw);
    public void Step(float s, float g, float b, float st, bool h) => m.Step(s, g, b, st, h);
}
