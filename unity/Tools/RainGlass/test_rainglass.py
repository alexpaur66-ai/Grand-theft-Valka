"""Offline checks for PragueRainGlass.hlsl through its float32 mirror.

    python3 -I -m unittest discover -s unity/Tools/RainGlass -p 'test_*.py'
"""
import math
import re
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rainglass as rg  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]


def drive(rain, rate, until, speed_drive=None):
    w = rg.Wiper()
    t, crossings = 0.0, []
    while t < until:
        t += 1 / rate
        w.presented()
        w.step(rain, t)
        # The cleared interval since the last frame, as WindscreenWater reads it.
        crossings.append((t, w.low, w.high))
    return w, t, crossings


class Geometry(unittest.TestCase):
    def test_constants_match_wiper_drive(self):
        src = (ROOT / 'unity/Assets/PragueDrive/Cabin/WiperDrive.cs').read_text()
        self.assertIn('Height = .082f', src)
        self.assertIn('Driver = -.107f, Passenger = .540f', src)
        self.assertIn('(driver ? 105 : 90)', src)
        self.assertIn('radius2 < .108f * .108f || radius2 > .572f * .572f', src)
        self.assertIn('return new Vector3(x, .801f + .507f * v - .008f * side * side,', src)
        self.assertIn('.985f - .671f * v - .080f * side * side * (1 - v));', src)
        self.assertAlmostEqual(rg.C['RG_LIMIT_DRIVER'], math.radians(105), places=6)
        self.assertAlmostEqual(rg.C['RG_LIMIT_PASSENGER'], math.radians(90), places=6)

    def test_constants_match_windscreen_water(self):
        src = (ROOT / 'unity/Assets/PragueDrive/Cabin/WindscreenWater.cs').read_text()
        self.assertIn('drop.Start = now + .12f + 2.6f * delay * delay;', src)
        self.assertIn('drop.End = drop.Start + 1.3f + 3.5f * RandomUnit();', src)

    def test_lens_grid_lies_on_pane(self):
        src = (ROOT / 'unity/Tools/Cabin/bake.py').read_text()
        self.assertIn("p = np.stack([u*(785-149*v), 793+507*v+8*(1-u*u), 905-591*v+80*(1-u*u)*(1-v)], axis=-1)", src)
        grid, _, _ = rg.bake_grid()
        off = rg.pane(grid)[2]
        self.assertLess(float(off.max()), 1e-5)

    def test_pane_round_trip(self):
        p, X, S = rg.pane_samples(.01)
        x, s, off = rg.pane(p)
        inside = off < 1
        self.assertGreater(inside.mean(), .9)
        self.assertLess(float(np.abs(s - S)[inside].max()), 2e-5)

    def test_gate_rejects_off_glass(self):
        p = rg.pane_point(np.array([0., .3]), np.array([.4, .2]))
        n = np.array([0, .797855, .60285])
        self.assertTrue(np.all(rg.pane(p + n * .0003)[2] <= rg.C['RG_GATE']))
        self.assertTrue(np.all(rg.pane(p + n * .02)[2] > rg.C['RG_GATE']))
        # A dial lens in the fascia, well below and behind the windscreen.
        dial = np.array([[-.36, .70, .60]])
        drop = rg.evaluate(dial, 1, 0, 5, 4, 2)[0]
        self.assertEqual(float(drop[0]), 0)


class Wipe(unittest.TestCase):
    def test_missing_strokes_do_not_seed_a_wipe_epoch_at_startup(self):
        never = rg.C['RG_NEVER']
        fraction = np.array([.0, .5, 1.0, 2.0])
        for now in (0., .2, 1., 60.):
            np.testing.assert_array_equal(rg.age(fraction, now, -never, -never, 1.18), never)
        age = rg.age(fraction, .2, 0, -never, 1.18)
        np.testing.assert_allclose(age, [.2, never, never, never], atol=1e-6)
        age = rg.age(np.array([.5]), .4, 0, -never, 1.18)
        np.testing.assert_allclose(age, [.105], atol=1e-6)

    def test_age_matches_stepped_wipers(self):
        rng = np.random.default_rng(7)
        x = rng.uniform(-.68, .68, 400)
        s = rng.uniform(.1, .8, 400)
        p = rg.pane_point(x, s)
        px, ps, _ = rg.pane(p)
        for rate in (10, 60, 144):
            w, now, frames = drive(.8, rate, 9.0)
            start, previous = w.uniforms()
            for pivot, limit in ((rg.C['RG_DRIVER'], rg.C['RG_LIMIT_DRIVER']),
                                 (rg.C['RG_PASSENGER'], rg.C['RG_LIMIT_PASSENGER'])):
                c = rg.contact(pivot, limit, px, ps)
                a = rg.age(c, now, start, previous, rg.Wiper.STROKE)
                checked = 0
                for ci, ai in zip(c, a):
                    if ci > 1:
                        self.assertEqual(ai, rg.C['RG_NEVER'])
                        continue
                    last = None
                    for t, b, e in frames:
                        if b <= ci <= e and b != e:
                            last = t
                    if last is None or now - last > 2 * rg.Wiper.STROKE + 3:
                        continue
                    # The analytic crossing precedes the frame that showed it.
                    self.assertGreaterEqual(ai + 1e-3, now - last, (rate, ci))
                    self.assertLessEqual(ai, now - last + 1 / rate + 2e-3, (rate, ci))
                    checked += 1
                self.assertGreater(checked, 20)

    def test_fresh_wipe_is_clear(self):
        p, X, S = rg.pane_samples(.004)
        w, now, _ = drive(1, 60, 6.0)
        start, previous = w.uniforms()
        drop, rim, run, film = rg.evaluate(p, 1, 0, now, start, previous)
        x, s, _ = rg.pane(p)
        a = np.minimum(rg.age(rg.contact(rg.C['RG_DRIVER'], rg.C['RG_LIMIT_DRIVER'], x, s), now, start, previous, 1.18),
                       rg.age(rg.contact(rg.C['RG_PASSENGER'], rg.C['RG_LIMIT_PASSENGER'], x, s), now, start, previous, 1.18))
        fresh = a < rg.C['RG_DELAY_MIN']
        self.assertGreater(fresh.sum(), 100)
        self.assertEqual(float(drop[fresh].max()), 0)
        self.assertEqual(float(run[fresh].max()), 0)
        self.assertGreater(float(film[fresh].min()), .7)

    def test_film_decays(self):
        p = rg.pane_point(np.array([.2]), np.array([.4]))
        values = []
        for k in range(1, 5):
            values.append(float(rg.evaluate(p, 1, 0, 10 + .5 * k, 10 - 1.18 / 2 - 2, -1000)[3][0]))
        self.assertTrue(all(b < a for a, b in zip(values, values[1:])), values)


class Droplets(unittest.TestCase):
    def test_deterministic(self):
        p, _, _ = rg.pane_samples(.003)
        a = rg.evaluate(p, .7, 12, 20.5, 19.3, 16.0)
        b = rg.evaluate(p, .7, 12, 20.5, 19.3, 16.0)
        for u, v in zip(a, b):
            self.assertTrue(np.array_equal(u, v))

    def test_hash_is_uniform(self):
        cx, cy = np.meshgrid(np.arange(-60, 60), np.arange(0, 70))
        for salt in (0, 1.5, 2.5, 3.5, 413):
            h = rg.hash2(cx, cy, salt).ravel()
            counts = np.histogram(h, bins=10, range=(0, 1))[0]
            expected = h.size / 10
            chi2 = float(((counts - expected) ** 2 / expected).sum())
            self.assertLess(chi2, 40, (salt, counts))
        self.assertLess(abs(np.corrcoef(rg.hash2(cx, cy, 0).ravel(), rg.hash2(cx, cy, 1.5).ravel())[0, 1]), .1)

    def test_drop_stays_inside_cell(self):
        r = rg.C['RG_RADIUS_MIN'] + rg.C['RG_RADIUS_RANGE']
        half = .5 * (1 - 2 * (r / rg.C['RG_CELL'] + .02))
        self.assertLess(half * rg.C['RG_CELL'] + r, .5 * rg.C['RG_CELL'] + 1e-9)

    def test_cover_close_to_current_mesh(self):
        report = rg.check()
        self.assertGreater(report['drop_cover_at_rain_0.8'], .5 * report['mesh_cover_upper_bound'])
        self.assertLess(report['drop_cover_at_rain_0.8'], 1.5 * report['mesh_cover_upper_bound'])

    def test_drops_creep_up_at_speed(self):
        # Unswept glass by the driver's pillar: creep is a pure shift along S.
        step = .0005
        X, S = np.meshgrid(np.arange(-.62, -.56, step), np.arange(.55, .75, step))
        p = rg.pane_point(X, S)
        shift = rg.C['RG_CREEP_RATE'] * (12 - rg.C['RG_CREEP_START']) * 8
        still = rg.evaluate(p, 1, 0, 30, -1000, -1000)[0]
        fast = rg.evaluate(p, 1, 12, 30, -1000, -1000, creep=shift)[0]
        self.assertGreater(int((still > .05).sum()), 50)
        self.assertFalse(np.array_equal(still, fast))
        k = int(round(shift / step))
        # The fast picture is the still picture moved up the rake by `shift`.
        matched = np.abs(fast[k:] - still[:-k])
        self.assertLess(float(matched.mean()), .01)
        self.assertGreater(float(np.abs(fast - still).mean()), 3 * float(matched.mean()))

    def test_unswept_glass_changes_at_same_speed(self):
        # Codex P2 on #196: outside both blades the age is always RG_NEVER.
        # At one speed, two times must give different drops on that glass.
        p, X, S = rg.pane_samples(.002)
        x, s, _ = rg.pane(p)
        never = rg.C['RG_NEVER']
        unswept = (rg.age(rg.contact(rg.C['RG_DRIVER'], rg.C['RG_LIMIT_DRIVER'], x, s), 31, -1000, -1000, 1.18) >= never) & \
                  (rg.age(rg.contact(rg.C['RG_PASSENGER'], rg.C['RG_LIMIT_PASSENGER'], x, s), 31, -1000, -1000, 1.18) >= never)
        self.assertGreater(int(unswept.sum()), 2000)
        for speed in (0., 12.):
            pictures = []
            for when in (30., 33.):
                creep, t = 0., 0.
                while t < when - 1e-9:
                    creep = rg.creep_step(creep, speed, 1 / 60)
                    t += 1 / 60
                pictures.append(rg.evaluate(p, 1, speed, when, -1000, -1000, creep=creep)[0][unswept])
            a, b = pictures
            self.assertGreater(float((a > .05).mean()), .003, speed)
            self.assertGreater(float((b > .05).mean()), .003, speed)
            changed = float(np.mean((a > .05) != (b > .05)))
            self.assertGreater(changed, .5 * float((a > .05).mean()), speed)

    def test_drop_cycles_reshuffle(self):
        # A cell's next drop has its own size and presence, so a long dry
        # stretch of unswept glass does not loop one pattern every life.
        p, _, _ = rg.pane_samples(.002)
        a = rg.evaluate(p, .8, 0, 100.0, -1000, -1000)[0] > .05
        b = rg.evaluate(p, .8, 0, 100.0 + 4.8 * 3, -1000, -1000)[0] > .05
        self.assertGreater(float(np.mean(a != b)), .5 * float(a.mean()))

    def test_speed_change_does_not_jump(self):
        # The creep distance is integrated, so a step in speed moves drops by
        # one frame of travel, not by speed times age.
        step = .0005
        X, S = np.meshgrid(np.arange(-.62, -.56, step), np.arange(.55, .75, step))
        p = rg.pane_point(X, S)
        creep, t, dt, worst = 0., 0., 1 / 144, 0.
        for i in range(144 * 4):
            speed = 12. if i < 144 * 2 else 20.
            before = creep
            creep = rg.creep_step(creep, speed, dt)
            t += dt
            worst = max(worst, creep - before)
        self.assertLessEqual(worst, rg.C['RG_CREEP_RATE'] * 12 * dt + 1e-9)
        a = rg.evaluate(p, 1, 20, t, -1000, -1000, creep=creep)[0]
        b = rg.evaluate(p, 1, 20, t, -1000, -1000, creep=rg.creep_step(creep, 20, dt))[0]
        self.assertLess(float(np.abs(a - b).mean()), .02)

    def test_creep_wrap_is_seamless(self):
        p, _, _ = rg.pane_samples(.002)
        wrap = rg.C['RG_CREEP_WRAP']
        self.assertAlmostEqual(wrap, rg.C['RG_CELL'] * rg.C['RG_CREEP_ROWS'], places=9)
        self.assertGreater(wrap, .84)  # taller than the pane, so no visible repeat
        a = rg.evaluate(p, 1, 12, 40, -1000, -1000, creep=wrap - 1e-4)[0]
        b = rg.evaluate(p, 1, 12, 40, -1000, -1000, creep=-1e-4)[0]
        self.assertLess(float(np.abs(a - b).mean()), 1e-3)
        self.assertLess(rg.creep_step(wrap - 1e-6, 20, .1), wrap)

    def test_long_drive_time(self):
        # A day of drive time in float32: drops still form and change, no NaN.
        p, _, _ = rg.pane_samples(.003)
        a = rg.evaluate(p, 1, 0, 86400.25, -1000, -1000)[0]
        b = rg.evaluate(p, 1, 0, 86403.25, -1000, -1000)[0]
        self.assertTrue(np.isfinite(a).all() and np.isfinite(b).all())
        self.assertGreater(float((a > .05).mean()), .002)
        self.assertFalse(np.array_equal(a, b))

    def test_runoff_only_when_slow(self):
        p, _, _ = rg.pane_samples(.002)
        slow = rg.evaluate(p, 1, 0, 30, -1000, -1000)[2]
        fast = rg.evaluate(p, 1, 5, 30, -1000, -1000)[2]
        self.assertGreater(float((slow > 0).mean()), 0)
        self.assertEqual(float(fast.max()), 0)


class Controls(unittest.TestCase):
    def test_wired_into_glass_branch(self):
        surface = rg.SURFACE.read_text()
        self.assertEqual(surface.count('#include "PragueRainGlass.hlsl"'), 1)
        branch = surface[surface.index('if (_Mode == 2)\n'):]
        branch = branch[:branch.index('return half4(Atmosphere(window')]
        self.assertIn('UNITY_BRANCH if (_PragueRainGlass.x > 0 && _Finish == 0)', branch)
        self.assertIn('RainGlassApply(window, alpha, env, TransformWorldToObject(pos),', branch)
        self.assertIn('TransformWorldToObjectNormal(input.normalWS), input.uv);', branch)
        # One source of truth: the mirror reads the shipped include.
        self.assertEqual(list(Path(rg.HERE).glob('*.hlsl')), [])
        self.assertTrue(rg.HLSL.with_suffix('.hlsl.meta').exists())
        self.assertIn('#pragma target 3.5', surface)
        self.assertIn('Target: shader model 3.5', rg.HLSL.read_text())

    def test_steering_and_traffic_glass_do_not_receive_rain_uniforms(self):
        path = ROOT / 'unity/Assets/PragueDrive/Cabin'
        cabin = (path / 'GtCabin.cs').read_text()
        surface = rg.SURFACE.read_text()
        self.assertIn('cabin.transform.Find("fixed/lens").GetComponent<MeshRenderer>()', cabin)
        self.assertIn('lensGlass.SetPropertyBlock(rainBlock)', cabin)
        self.assertIn('lensGlass.SetPropertyBlock(null)', cabin)
        self.assertNotIn('Shader.SetGlobal', cabin)
        for field in ('_PragueRainGlass', '_PragueRainWipe'):
            line = next(row for row in surface.splitlines() if field + '(' in row)
            self.assertIn('[PerRendererData]', line)
            self.assertTrue(line.endswith('= (0,0,0,0)'))
        wiper = (path / 'WiperDrive.cs').read_text()
        for name in ('Start', 'Rate', 'Wrap'):
            match = re.search(r'Creep' + name + r' = ([.0-9]+)f', wiper)
            self.assertEqual(float(match[1]), rg.C['RG_CREEP_' + name.upper()])

    def test_crossover_selects_its_screen_and_linkage_oracle(self):
        import json
        layout = json.loads((ROOT / 'unity/Tools/PlayerCar/WetCabin/layout.json').read_text())
        fit = layout['layout']
        for field, value in {
            'HEIGHT': layout['pivotS'],
            'DRIVER': fit['driver'],
            'PASSENGER': fit['passenger'],
            'LIMIT_DRIVER': np.deg2rad(fit['driverLimit']),
            'LIMIT_PASSENGER': np.deg2rad(fit['passengerLimit']),
            'INNER': fit['hinge'] - fit['half'],
            'OUTER': fit['hinge'] + fit['half'],
        }.items():
            self.assertAlmostEqual(rg.C['RG_CROSS_' + field], value, places=6)
        # The straight-ahead crossover ray stays under the driver's blade.
        q = np.array([layout['sightline']], np.float32)
        f = rg.contact(fit['driver'], rg.C['RG_CROSS_LIMIT_DRIVER'], q[:, 0], q[:, 1], 'RG_CROSS_')[0]
        crossed = .8 + 1.18 * np.arccos(1 - 2 * f) / (2 * np.pi)
        values = dict(start=.8, previous=-1000, speed=0, crossover=True)
        before = rg.evaluate(q, 1, now=crossed - .005, **values)[3]
        at = rg.evaluate(q, 1, now=crossed + .005, **values)[3]
        self.assertEqual(float(before[0]), 0)
        self.assertGreater(float(at[0]), .98)
        cabin = (ROOT / 'unity/Assets/PragueDrive/Cabin/CrossoverCabin.cs').read_text()
        self.assertIn('Mount("wetScreen", Vector3.zero)', cabin)
        self.assertIn('wetScreen.SetPropertyBlock(rainBlock)', cabin)
        self.assertIn('wetScreen.SetPropertyBlock(null)', cabin)
        self.assertIn('if (!seated || wipers.Rain < .02f)', cabin)
        self.assertNotIn('Shader.SetGlobal', cabin)

    def test_facing_matches_baked_lens(self):
        grid, _, _ = rg.bake_grid()
        n = np.cross(np.gradient(grid, axis=0), np.gradient(grid, axis=1))
        self.assertTrue(np.all(rg.facing(n)))
        self.assertTrue(np.all(rg.facing(-n)))
        # Glass standing upright across the car or along it is not windscreen.
        self.assertFalse(bool(rg.facing(np.array([0., 0., 1.]))))
        self.assertFalse(bool(rg.facing(np.array([1., 0., 0.]))))
        self.assertIn('if (!RainGlassFacing(objectNormal)) return;', rg.HLSL.read_text())

    def test_dry_is_bit_identical(self):
        p, _, _ = rg.pane_samples(.01)
        rng = np.random.default_rng(3)
        window = rng.random(p.shape).astype(np.float32)
        alpha = rng.random(p.shape[:-1]).astype(np.float32)
        env = rng.random(p.shape).astype(np.float32)
        for night_env in (env, env * np.float32(.02)):
            w, a = rg.apply(window, alpha, night_env, p, 0, speed=20, now=50, start=49, previous=46)
            self.assertIs(w, window)
            self.assertIs(a, alpha)
        self.assertIn('if (_PragueRainGlass.x <= 0) return;', rg.HLSL.read_text())

    def test_night_wet_stays_bounded(self):
        p, _, _ = rg.pane_samples(.004)
        env = np.full(p.shape, .02, np.float32)
        window = np.full(p.shape, .01, np.float32)
        alpha = np.full(p.shape[:-1], .1, np.float32)
        w, a = rg.apply(window, alpha, env, p, 1, speed=0, now=30, start=29.5, previous=26)
        self.assertLessEqual(float(w.max()), .52)
        self.assertLessEqual(float(a.max()), .45)

    def test_budget(self):
        b = rg.budget()
        self.assertEqual(b['texture_samples'], 0)
        self.assertEqual(b['keywords'], 0)
        self.assertEqual(b['loops'], 0)
        self.assertEqual(b['derivatives'], 0)
        self.assertLessEqual(b['hashes'], 5)
        self.assertEqual(b['uniform_vectors'], 2)
        text = re.sub(r'//.*', '', rg.HLSL.read_text())
        # Per pixel: two atan2 and two acos (one per blade), one sin, one exp.
        evaluate = text[text.index('RainGlassSample RainGlassEvaluate'):text.index('void RainGlassApply')]
        self.assertEqual(len(re.findall(r'RainGlassContact\(', evaluate)), 2)
        self.assertEqual(len(re.findall(r'RainGlassAge\(', evaluate)), 2)
        self.assertEqual(len(re.findall(r'\bsin\(', evaluate)), 1)
        self.assertEqual(len(re.findall(r'\bexp\(', evaluate)), 1)


if __name__ == '__main__':
    unittest.main()
