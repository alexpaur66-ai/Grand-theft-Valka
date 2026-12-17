using System;

namespace PragueDrive
{
    // An original voice for the city saloon: a small carburetted inline four
    // mounted at the rear, driving the rear wheels through a four-speed box.
    // Every value here is a design choice, not a measurement of a real car.
    //
    // Adapted from Tools/Soundscape/SaloonEngine/SaloonVoice.cs. Road and
    // combustion have separate state so a stopped motor can still roll.
    internal struct SaloonEngineVoice
    {
        const float Tau = 2 * MathF.PI;
        const float Idle = 900;
        // Sets the voice level against CrossoverVoice at part load (Check).
        const float Level = .19f;

        DriveNoise air, grit, chance, tyre;
        Pole muffler, intakeTone, bulkhead, shelf, liftHiss;
        Res pipe, box, intake, fan, mount, clunkBody, rattle, tread;
        double firing, hunt, meshPhase, axlePhase, thudPhase;
        float charge, lifted, overrun, shiftDip, clunk, clunkGrit, reverseGrind, clunkAge;
        float pulse, pulseStep, wobble, wobbleTarget, pop, valve;
        float takeUp, release, fastDecay, clunkDecay, shiftDecay, popDecay, valveDecay, grindDecay, gritDecay, grain;
        int lastGear;
        bool wasRunning;

        public void Init(float dt, float noiseScale)
        {
            air = new DriveNoise(52021);
            grit = new DriveNoise(30941);
            chance = new DriveNoise(11117);
            tyre = new DriveNoise(48119);
            grain = noiseScale;
            takeUp = 1 - MathF.Exp(-dt / .11f);
            release = 1 - MathF.Exp(-dt / .65f);
            fastDecay = MathF.Exp(-dt / .035f);
            clunkDecay = MathF.Exp(-dt / .060f);
            shiftDecay = MathF.Exp(-dt / .20f);
            popDecay = MathF.Exp(-dt / .018f);
            valveDecay = MathF.Exp(-dt / .0016f);
            grindDecay = MathF.Exp(-dt / .045f);
            gritDecay = MathF.Exp(-dt / .004f);
            // Fixed body and pipe resonances. The short tail pipe and the
            // transverse silencer box behind the rear valance.
            pipe.Tune(96, dt, 1.4f);
            box.Tune(232, dt, 2.2f);
            mount.Tune(58, dt, 1.2f);
            clunkBody.Tune(84, dt, 3.5f);
            rattle.Tune(1850, dt, 6f);
            tread.Tune(410, dt, .8f);
            bulkhead.Tune(560, dt);
            shelf.Tune(900, dt);
            liftHiss.Tune(2600, dt);
            Tune(dt, 0, 0);
            ResetEngine();
        }

        // Call at control rate, like CrossoverVoice.Tune.
        public void Tune(float dt, float rev, float pedal)
        {
            muffler.Tune(420 + 980 * rev + 760 * pedal, dt);
            intakeTone.Tune(1100 + 1500 * rev, dt);
            intake.Tune(760 + 820 * rev + 300 * pedal, dt, 1.3f);
            fan.Tune(520 + 1250 * rev, dt, 1.1f);
        }

        // rpm, rev (0 at 900, 1 at 5800), pedal 0..1, speed m/s, gear
        // (-1 reverse, 0 neutral, 1..4), braking 0..1, cabin 0 outside to 1
        // in the driver's seat. Returns the engine; roadSound is the rear
        // axle and tread, for the road bus.
        public float Next(float dt, float rpm, float rev, float pedal, float speed, int gear,
                          float braking, float cabin, float power, out float roadSound)
        {
            // Rear axle and tyres for the road bus. A stopped engine can roll.
            float pace = Unit(speed / 24f);
            roadSound = 0;
            if (pace > 0)
            {
                axlePhase += dt * (8.1f * speed + 40);
                axlePhase -= (int)axlePhase;
                float drag = 1 + .5f * Unit(braking);
                roadSound = pace * (.09f * pace * drag * tread.Band(grain * tyre.Next())
                    + .006f * MathF.Sin((float)axlePhase * Tau)) * (1 - .4f * cabin);
            }

            if (power <= 0)
            {
                if (wasRunning) ResetEngine();
                return 0;
            }
            if (!wasRunning)
            {
                charge = pedal;
                lastGear = gear;
                wasRunning = true;
            }
            // Gear changes: a long rear linkage gives a soft double clunk; the
            // unsynchronised reverse adds a short grind as it engages.
            if (gear != lastGear)
            {
                clunk = clunkGrit = 1;
                clunkAge = 0;
                thudPhase = 0;
                if (gear < 0) reverseGrind = 1;
                shiftDip = 1;
                lastGear = gear;
            }
            shiftDip *= shiftDecay;
            float fill = pedal * (1 - .85f * shiftDip);
            charge += takeUp * (fill - charge);
            // Lift-off: the charge falls slower than the pedal. The gap gives
            // a short intake suck and then, if the wheels drive the engine
            // (a gear and some speed), the overrun state with a lean burble.
            float gap = Math.Max(0, charge - pedal);
            lifted = Math.Max(lifted * fastDecay, gap);
            bool driven = gear != 0 && speed > 1.5f && pedal < .08f && rpm > 1400;
            overrun += release * ((driven ? 1 : 0) - overrun);

            // Imperfect idle: a slow hunt plus a random wander, only near idle.
            float idling = Unit(1 - (rpm - Idle) / 500) * (1 - pedal);
            hunt += dt * .62;
            if (hunt >= 1) hunt -= 1;
            float sway = idling * (.022f * MathF.Sin((float)hunt * Tau) + wobble);
            wobble += dt * 1.6f * (wobbleTarget - wobble);

            int before = (int)firing;
            firing += dt * rpm / 30 * (1 + sway);
            if (firing >= 4) firing -= 4;
            if ((int)firing != before)
            {
                // One firing per quarter cycle. Cylinder three runs a little
                // lean; near idle a firing is sometimes weak.
                int cylinder = (int)firing;
                float strength = cylinder == 2 ? .84f : cylinder == 0 ? 1.04f : cylinder == 1 ? .96f : 1f;
                float roll = .5f + .5f * chance.Next();
                if (idling > .5f && roll > .955f) strength *= .45f;
                strength *= 1 + (.05f + .07f * idling) * chance.Next();
                float load = .62f + .80f * charge + .20f * rev;
                // Overrun: thin firings and the odd burble.
                load *= 1 - .62f * overrun;
                if (overrun > .4f && roll > 1 - .12f * gap - .05f * overrun * rev) pop = .9f + .4f * roll;
                pulse = strength * load;
                pulseStep = 0;
                valve = 1;
                wobbleTarget = idling > 0 ? .02f * chance.Next() : 0;
            }
            // A short half-sine pressure pulse, about 2.4 ms or a third of the
            // firing interval at high rpm.
            float width = Math.Min(.0024f, 10f / Math.Max(rpm, 1));
            float shape = 0;
            if (pulseStep < width)
            {
                shape = MathF.Sin(MathF.PI * pulseStep / width);
                pulseStep += dt;
            }
            float burble = pop * (shape + .6f * grit.Next() * grain);
            pop *= popDecay;
            float kick = pulse * shape;

            float pipeSound = pipe.Band(kick + .5f * burble);
            float boxSound = box.Band(kick);
            float exhaust = muffler.Low(1.6f * pipeSound + .55f * boxSound + .35f * kick + .7f * burble);

            float flow = grain * air.Next();
            float draw = intake.Band(flow) * (.05f + .38f * charge * (.4f + rev) + .9f * lifted);
            float hiss = liftHiss.High(flow) * .05f * lifted;
            // Rear engine: a belt-driven cooling fan and a light valve-train
            // tick are part of what you hear behind the car.
            float fanSound = fan.Band(grain * grit.Next()) * (.012f + .05f * rev * rev);
            valve *= valveDecay;
            float tick = valve * intakeTone.Low(grit.Next()) * (.03f + .02f * idling);

            // Gearbox. The separate engagement grind can sound at rest, but
            // steady straight-cut reverse whine rises only as the car rolls.
            meshPhase += dt * (rpm / 60) * (gear < 0 ? 13.5f : 19f);
            meshPhase -= (int)meshPhase;
            float mesh = MathF.Sin((float)meshPhase * Tau) * (gear < 0 ? .028f : gear > 0 ? .0035f + .006f * overrun : 0)
                * Unit(speed / 1.2f);
            float grind = reverseGrind * rattle.Band(grain * grit.Next()) * .12f;
            reverseGrind *= grindDecay;
            // Two thuds 70 ms apart: out of the old gate, into the new one.
            if (clunkAge < .07f)
            {
                clunkAge += dt;
                if (clunkAge >= .07f)
                {
                    clunk = .52f;
                    clunkGrit = .68f;
                    thudPhase = 0;
                }
            }
            thudPhase += dt * 70;
            thudPhase -= (int)thudPhase;
            float lever = clunk * MathF.Sin((float)thudPhase * Tau) * .5f
                + clunkBody.Band(clunkGrit) * .4f + .05f * clunkGrit * rattle.Band(grit.Next());
            clunk *= clunkDecay;
            clunkGrit *= gritDecay;

            float structure = mount.Band(kick) * (.25f + .45f * cabin);
            float engine = exhaust + draw + hiss + fanSound + tick + mesh + grind + lever;
            // The driver sits ahead of the engine bay: the rear bulkhead and
            // parcel shelf take the top off, the body carries the low boom.
            float inside = shelf.Low(bulkhead.Low(engine)) * 1.25f + structure;
            float output = engine * (1 - cabin) + inside * cabin * .45f + structure * (1 - cabin) * .4f;

            return output * Level * power;
        }

        void ResetEngine()
        {
            wasRunning = false;
            firing = hunt = meshPhase = thudPhase = 0;
            charge = lifted = overrun = shiftDip = clunk = clunkGrit = reverseGrind = 0;
            pulse = wobble = wobbleTarget = pop = valve = 0;
            pulseStep = .003f;
            clunkAge = .07f;
            muffler.Reset(); intakeTone.Reset(); bulkhead.Reset(); shelf.Reset(); liftHiss.Reset();
            pipe.Reset(); box.Reset(); intake.Reset(); fan.Reset(); mount.Reset(); clunkBody.Reset(); rattle.Reset();
        }

        static float Unit(float v) => v < 0 ? 0 : v > 1 ? 1 : v;

        struct Pole
        {
            float k, z;
            public void Tune(float hz, float dt) => k = 1 - MathF.Exp(-Tau * Math.Min(hz, .45f / dt) * dt);
            public float Low(float v) => z += k * (v - z);
            public float High(float v) => v - Low(v);
            public void Reset() => z = 0;
        }

        // The same topology-preserving state variable filter as DriveSynth.
        struct Res
        {
            float a1, a2, a3, damping, m1, m2;

            public void Tune(float hz, float dt, float q = .7071f)
            {
                float g = MathF.Tan(MathF.PI * Math.Min(.42f, hz * dt));
                damping = 1 / q;
                a1 = 1 / (1 + g * (g + damping));
                a2 = g * a1;
                a3 = g * a2;
            }

            public float Band(float v)
            {
                float v3 = v - m2;
                float v1 = a1 * m1 + a2 * v3;
                float low = m2 + a2 * m1 + a3 * v3;
                m1 = 2 * v1 - m1;
                m2 = 2 * low - m2;
                return v1 * damping;
            }

            public void Reset() => m1 = m2 = 0;
        }
    }
}
