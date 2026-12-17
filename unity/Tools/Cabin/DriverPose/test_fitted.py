"""Verify the installed driver pose against both production car packs."""
import gzip
import math
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build
import fitted
import pack
import pose

WARDROBE = pose.residents()[2*fitted.STYLE:2*fitted.STYLE+2]
BAKED = list(fitted.baked())


def first_hit(tris, origin, direction):
    distances = pose.ray_hits(tris, origin, direction)
    return distances[0] if len(distances) else np.inf


def seat_surfaces(fit):
    """Select the pan and back cushion by finish and their authored envelopes."""
    gt = fit.car.name == 'gt'
    part, name = ('body', 'trim') if gt else ('cabin', 'ebonite')
    rgb = [63,38,30] if gt else [83,100,114]
    b = next(b for b in pack.read(pack.RES / fit.car.pack)
             if (b['info']['part'], b['info']['name']) == (part, name))
    indices = b['I']
    triangles = b['P'][indices]
    centre = triangles.mean(1)
    driver_trim = ((b['C'][indices,:3] == rgb).all((1,2))
                   & (np.abs(centre[:,0]-fit.hip[0]) < .30))
    pan = ((triangles[:,:,1].max(1) < (.65 if gt else .78))
           & (centre[:,2] > (-.25 if gt else .045)))
    back = ((centre[:,1] > (.65 if gt else .77))
            & (centre[:,2] < (.13 if gt else .40)))
    return triangles[driver_trim & pan], triangles[driver_trim & back]


def wheel_surface(car):
    """Samples of the exterior GT torus and the crossover moulded rim."""
    batches = pack.read(pack.RES / car.pack)
    if car.name == 'gt':
        body = next(b['P'] for b in batches if (b['info']['part'], b['info']['name']) == ('body', 'trim'))
        wheel = (body-car.wheel) @ pose.rot((1,0,0), math.radians(car.column_deg))
    else:
        wheel = next(b['P'] for b in batches if (b['info']['part'], b['info']['name']) == ('cabinWheel', 'ebonite'))
    radius = np.hypot(wheel[:,0], wheel[:,1])
    depth = np.hypot(radius-car.rim, wheel[:,2])
    return wheel[(radius > car.rim-.020) & (np.abs(depth-car.tube) < .007)]


class FittedDrivers(unittest.TestCase):
    def test_reproducible_pack_and_budget(self):
        installed = pack.RES / 'Car/Drivers.bytes'
        has_saloon = any(b['info']['part'] == 'saloon' for b in pack.read(installed))
        contract = Path(__file__).resolve().parents[2]/'PlayerSaloon/Coachwork/contract.json'
        saloon = fitted.saloon_fit(contract) if has_saloon else None
        self.assertEqual(gzip.decompress(installed.read_bytes()), gzip.decompress(fitted.fitted_pack(saloon)))
        self.assertLess(len(fitted.fitted_pack()), 660_000)
        for fit, _, (near, far) in BAKED:
            self.assertLess(len(near[-1]), 17000, fit.car.name)
            self.assertLess(len(far[-1]), 2000, fit.car.name)
            for info, P, N, UV, C, I in (near, far):
                a,b,c = P[I].transpose(1,0,2)
                self.assertTrue(np.all(np.sum(np.cross(b-a,c-a)*N[I].sum(1),axis=1) > 0))
                self.assertEqual(info['texture'], 'Crowd/Cloth')
                self.assertTrue((C[:,3] == 255).all())

    def test_seat_and_floor_support(self):
        for fit, _, batches in BAKED:
            pan, back = seat_surfaces(fit)
            interior = pose.interior(fit.car)
            self.assertGreater(len(pan), 50)
            self.assertGreater(len(back), 50)
            for src, (info, p, *_) in zip(WARDROBE, batches):
                with self.subTest(car=fit.car.name, detail=info['name']):
                    group = fitted.weights(src)
                    lower = np.isin(group, (0,4,5,9,15)) & (p[:,1] < fit.hip[1]-.022)
                    depth = []
                    for x,y,z in p[lower]:
                        top = 1-first_hit(pan, (x,1,z), (0,-1.,0))
                        if np.isfinite(top):
                            depth.append(top-y)
                    self.assertTrue(-.014 < max(depth) < .020, 'Pelvis misses or sinks into the seat pan')
                    self.assertGreaterEqual(sum(abs(d) < .016 for d in depth), 2)
                    torso = (np.isin(group, (0,4,5,6,12))
                             & (abs(p[:,0]-fit.hip[0]) < .145)
                             & (p[:,1] > fit.hip[1]+.12)
                             & (p[:,1] < fit.hip[1]+.31))
                    shoulder = p[torso]
                    probe = shoulder.copy()
                    probe[:,2] = .9
                    back_depth = .9-build.first_hits(back,probe,(0,0,-1.))-shoulder[:,2]
                    self.assertTrue(-.043 < back_depth.max() < .023,
                                    'Torso hangs ahead of the backrest or sinks through it')
                    for joint in (11,17):
                        boot = p[group == joint]
                        soles = boot[np.argsort(boot[:,1])[:6]]
                        clearance = []
                        for x,y,z in soles:
                            start = fit.floor + .035
                            floor = start-first_hit(interior, (x,start,z), (0,-1.,0))
                            clearance.append(y-floor)
                        self.assertTrue(np.isfinite(clearance).all(), 'Shoe hangs outside the footwell')
                        self.assertGreater(min(clearance), -.013, 'Shoe penetrates the floor')
                        self.assertLess(min(clearance), .016, 'Heel floats above the floor')

    def test_headroom_and_windows(self):
        for fit, driver, batches in BAKED:
            car = fit.car
            inside = pose.interior(car)
            closed = pose.interior(car, glass=True)
            for src, (info,p,_,_,_,tri) in zip(WARDROBE, batches):
                with self.subTest(car=car.name, detail=info['name']):
                    group = fitted.weights(src)
                    head = np.isin(group, (1,2,3))
                    high = p[head][np.argsort(-p[head,1])[:32]]
                    clearance = build.first_hits(inside,high,(0,1.,0))
                    self.assertTrue(np.isfinite(clearance).all())
                    self.assertGreater(clearance.min(), .014, 'Driver touches the roof')
                    side = p[(p[:,0]<car.eye[0]) & (p[:,1]>build.SILL[car.name])][::9]
                    self.assertTrue(np.isfinite(build.first_hits(closed,side,(-1.,0,0))).all(),
                                    'Figure escapes through the roof or door')
                    portrait = p[tri[head[tri].all(1)]]
                    for camera in ((-4.2,1.57,1.03),(-2.,1.48,4.8)):
                        visible = 0
                        for offset in ((-.04,0,0),(0,0,0),(.04,0,0),(0,.045,0),(0,-.028,0)):
                            ray = driver.eye + offset - camera
                            face = first_hit(portrait,camera,ray)
                            pane = first_hit(closed,camera,ray)
                            frame = first_hit(inside,camera,ray)
                            visible += pane < face < frame
                        self.assertGreater(visible, 0, 'No sight line through the exterior glass to the driver')

    def test_grip_and_reach_on_the_actual_wheels(self):
        for fit, driver, batches in BAKED:
            car = fit.car
            samples = wheel_surface(car)
            column = pose.rot((1,0,0),math.radians(car.column_deg))
            self.assertGreater(len(samples), 100, 'The measured rim does not match the car')
            self.assertLess(max(side['grip_error'] for side in driver.reach.values()), .001)
            self.assertTrue(all(24 < side['elbow_bend_deg'] < 120 for side in driver.reach.values()))
            for src, (_,P,*_) in zip(WARDROBE,batches):
                g = fitted.weights(src)
                other = ~np.isin(g,(8,14,18,19))
                gap = build.rim_distance(P, car)
                self.assertGreater(gap[other].min(), -.002)
                knees = np.isin(g, (9,10,15,16))
                self.assertGreater(gap[knees].min(), .003, 'The lower rim touches the trousers')
                # The crossover's moulded wheel turns through these angles.
                # The GT has a separate fixed rim in its exterior body mesh.
                readings = (0,) if car.name=='gt' else range(-438,439,73)
                for reading in readings:
                    spin = pose.rot((0,0,1),math.radians(reading))
                    rim = samples @ (column @ spin).T + car.wheel
                    for hand in ((8,18),(14,19)):
                        grip = P[np.isin(g,hand)]
                        d2 = ((rim[:,None,:]-grip[None,:,:])**2).sum(2)
                        self.assertLess(d2.min(), .010**2, 'A hand lost the exterior rim')


if __name__ == '__main__':
    unittest.main()
