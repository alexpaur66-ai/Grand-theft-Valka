using System;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace PragueDrive
{
    // Respray garage. Stop in the Pod Děvínem garage bay (HillGarage) and press
    // Return: the finish on offer cycles with each press, and two seconds after
    // the last press the wallet is charged, the body is repainted and the dents
    // from Vehicles/Damage are cleared. Driving off cancels. Starts itself after
    // the scene loads, skips batch and Smoke runs, and has an off switch
    // (RespraySite.Enabled). Rules and prices: Economy/Respray/RespraySession.
    // Not compiled in Unity from the cloud.
    public sealed partial class PragueGame
    {
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void BootRespray()
        {
            if (Application.isBatchMode || SceneManager.GetActiveScene().name != "Prague") return;
            if (Array.IndexOf(Environment.GetCommandLineArgs(), "--prague-smoke") >= 0) return;
            if (!FindFirstObjectByType<RespraySite>()) new GameObject("Respray garage").AddComponent<RespraySite>();
        }

        internal bool RespraySafe => State == Mode.Driving && !OnFoot && !OnTram && !Indoors && Progress >= Steps;
        internal void RespraySay(string text) => Show(text);

        internal sealed class RespraySite : MonoBehaviour
        {
            public bool Enabled = true;
            // Seconds after the last Return before the job is paid (design).
            const float Wait = RespraySession.RespraySeconds;
            const float MoveCancel = .4f;

            PragueGame game;
            RespraySession session;
            VehicleBody body;
            float timer, startX, startZ, hintAt;

            void Update()
            {
                if (!game) game = FindFirstObjectByType<PragueGame>();
                if (!game || !Enabled || !game.RespraySafe) { session = null; return; }
                var car = game.Car;
                bool inBay = HillGarage.AtEntrance(car.X, car.Z) && car.BodySpeed <= DriveModel.Stopped;
                if (session != null)
                {
                    float dx = car.X - startX, dz = car.Z - startZ;
                    if (car.Body != body || dx * dx + dz * dz > MoveCancel * MoveCancel || !inBay)
                    {
                        session = null;
                        game.RespraySay("Respray cancelled");
                        return;
                    }
                }
                if (!inBay) return;
                if (Pressed(KeyCode.Return) || Input.GetKeyDown(KeyCode.KeypadEnter))
                {
                    if (session == null) Open(car);
                    else session.Next();
                    timer = Wait;
                    game.RespraySay(session.Offer + "    /    paid in " + Wait + " s, Return for another finish");
                    return;
                }
                if (session == null)
                {
                    if (Time.time >= hintAt)
                    {
                        hintAt = Time.time + 6f;
                        game.RespraySay("Return    Respray garage");
                    }
                    return;
                }
                timer -= Time.deltaTime;
                if (timer > 0) return;
                game.RespraySay(session.Pay());
                if (session.Done) session = null;
                else timer = 1e9f;
            }

            void Open(DriveModel car)
            {
                var gt = game.gt;
                body = car.Body;
                startX = car.X;
                startZ = car.Z;
                var names = RespraySession.Names(gt.CyclePaint, () => gt.Paint, gt.SetPaint);
                session = new RespraySession(Wallet.Session, names, gt.Paint, gt.SetPaint, RepairDents);
            }
        }
    }
}
