"""Build the original 1974 Vltava GT driving compartment."""
from math import cos, sin, sqrt, tau
from pathlib import Path
import sys

import numpy as np

from finishes import BADGE, HORN, OIL, SPEED, STEREO, TACH, surfaces, transfers
from forms import Model

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'Smichov'))
from geometry import write_pack

ART = HERE.parents[1] / 'Assets/PragueDrive/Resources/Cabin'
RUBBER = '151618'
BLACK = '252527'
NICKEL = 'e1dcd0'
STEEL = 'a2a29d'
IVORY = 'e7cfaa'
SIDES = (-1, 1)


def wheel(model):
    # 382 mm laminated wood steering wheel. Own local origin on the steering shaft.
    rim = model.frame('wheel')
    rim.ring('wood', 'fff0da', (0, 0, 0), 176, 15, 128, 16)
    rim.ring('ebonite', '462519', (0, 0, -11), 167, 1.7, 128)
    rim.ring('alloy', 'e8b27c', (0, 0, -12.9), 169, 1, 128)
    rim.ring('ebonite', '422210', (0, 0, -12), 184, 1.25, 128)
    for i in range(20):
        stud = rim.at(z=18*i)
        stud.disc('ebonite', '53291d', (0, 176, -15), 3.55, 1, 12)
        stud.disc('chrome', NICKEL, (0, 176, -15.4), 2.5, 1.1, 12)
    for a in (-10, 190, 270):
        # Dished, stamped arms. Punch through the alloy and roll the hole edges.
        arm = rim.at((0, 0, -1), z=a).at(y=-6)
        holes = []
        for x, r in [(60, 10), (91, 8.8), (117, 7.5), (139, 5.5)]:
            holes.append([(x+r*cos(t), r*sin(t)) for t in np.arange(20)*tau/20])
            arm.ring('alloy', NICKEL, (x, 0, 0), r+.25, .8, 20, 5)
        arm.plate('alloy', 'b0ada4', [(18, -25), (177, -11), (177, 11), (18, 25)], 4, holes)
        for s in SIDES:
            arm.pipe('chrome', STEEL, [(22, s*24, .1), (177, s*10, .1)], 1.1)
    rim.disc('ebonite', RUBBER, (0, 0, 10), 47, 34, 60)
    rim.disc('alloy', '8d8b82', (0, 0, -8), 45, 5, 60)
    rim.ring('chrome', NICKEL, (0, 0, -11), 43, 2.6)
    for i in range(6):
        boss = rim.at(z=60*i)
        boss.disc('alloy', NICKEL, (0, 36, -12), 3.8, 4, 6)
        boss.disc('ebonite', RUBBER, (0, 36, -14.5), 1.95, 1, 6)
    rim.disc('ebonite', BLACK, (0, 0, -13), 30, 10, 60)
    rim.ring('chrome', NICKEL, (0, 0, -18), 25, 2.1)
    rim.label((0, 0, -18.9), (46, 46), HORN, True)

    column = model.frame().at((-361, 799, 338), x=23)
    column.disc('ebonite', BLACK, (0, 0, 128), 40, 204)
    for i in range(7):
        column.ring('ebonite', '393939', (0, 0, 43+7*i), 40, 3)
    for side in SIDES:
        # Wipers and turn signals are attached to the fixed column.
        path = [(side*25, -20, 80), (side*110, -28, 84), (side*189, -6, 59)]
        column.pipe('alloy', STEEL, path, 4.4)
        switch = column.at((side*195, -4, 58), z=side*19)
        switch.box('ebonite', BLACK, (0, 0, 0), (62, 22, 24), 8)
        for i in range(3):
            switch.box('alloy', STEEL, (side*(10+5*i), 0, -1), (2, 22, 24), .9)
        switch.box('alloy', IVORY, (-side*7, 0, -12), (18, 2, 2))


def gauge(model, frame, part, dial, radius):
    """Two rolled rings, recessed numeral ring, a glass lens and a free spindle."""
    r = radius
    frame.disc('ebonite', RUBBER, (0, 0, 5), r+10, 18, 80)
    frame.ring('alloy', '5b564d', (0, 0, -4), r+8, 2.5, 80)
    frame.ring('chrome', NICKEL, (0, 0, -8), r+4, 4.6, 80)
    frame.ring('ebonite', BLACK, (0, 0, -10), r+.6, 2.3, 80)
    frame.label((0, 0, -5), (2*r+2, 2*r+2), dial, True)
    frame.disc('lens', '82b3c90d', (0, 0, -11), r-.5, .45, 72)
    frame.disc('ebonite', RUBBER, (0, 0, -10), r*.132, 7, 28)
    frame.ring('alloy', STEEL, (0, 0, -13), r*.119, 1.1, 24)
    frame.disc('alloy', NICKEL, (0, 0, -14), r*.052, 1.6, 18)
    # The needle's zero pose points straight up. Its pivot is 8 mm ahead of
    # the reference plane, 3 mm above the printed dial.
    spindle = model.frame(part)
    spindle.plate('bulb', 'ff4b1c', [(-3, -.28*r), (-1.25, .90*r), (1.25, .90*r), (3, -.28*r)], 1.45)
    spindle.box('bulb', 'ffae69', (0, .63*r, -.5), (1.4, .5*r, .7))


def cluster(model):
    pod = model.frame().at((-361, 792, 503), x=23)
    pod.box('hide', 'd0d0d0', (0, 0, 88), (442, 215, 154), 48)
    pod.box('ebonite', BLACK, (0, 0, 38), (424, 200, 67), 31)
    pod.box('alloy', STEEL, (0, 0, 12), (410, 187, 13), 6)
    pod.box('ebonite', '333538', (0, 0, 7), (405, 182, 12), 6)
    # A padded hood shades the upper glass and meets the crash pad at the back.
    pod.box('hide', 'bcbcbc', (0, 96, 45), (400, 26, 156), 11)
    pod.pipe('ebonite', '745a42', [(-189, 97, -33), (189, 97, -33)], .9)
    gauge(model, pod.at((-95, 0, 0)), 'tach', TACH, 72)
    gauge(model, pod.at((95, 0, 0)), 'speed', SPEED, 72)
    pod.box('ebonite', RUBBER, (0, 3, -1), (28, 36, 5), 2)
    for i in range(5):
        frame = model.frame('gear'+str(i)).at((-361, 792, 503), x=23)
        frame.label((0, 3, -5), (24, 30), (31+110*i, 830, 98, 125))
    for s, part in [(-1, 'left'), (1, 'right')]:
        outline = [(s*x, 58+y) for x, y in
                   [(2, 4), (13, 4), (13, 9), (24, 0), (13, -9), (13, -4), (2, -4)]]
        pod.plate('bulb', '1f392c', outline, 3)
        model.frame(part).at((-361, 792, 503), x=23).at((0, 0, -2)).plate('bulb', '69ff9a', outline, 1)
    for y, part, tint, bright in [(-29, 'brake', '501b10', 'ff3614'), (33, 'lights', '112838', '48ceff')]:
        pod.ring('alloy', STEEL, (0, y, -3), 7.6, 1.3, 26)
        pod.disc('bulb', tint, (0, y, -2), 6.7, 3, 26)
        model.frame(part).at((-361, 792, 503), x=23).disc('bulb', bright, (0, y, -5), 6.7, 1, 26)
    for s in SIDES:
        for y in [-64, 64]:
            pod.disc('alloy', STEEL, (183*s, y, -1), 4.6, 5, 16)
            pod.box('ebonite', BLACK, (183*s, y, -4), (6, 1, 1))


def stereo(radio):
    """Stamped radio tray. The glowing scale sits inside the glass, ahead of the keys."""
    radio.box('ebonite', RUBBER, (0, 0, 5), (293, 118, 18), 8)
    radio.box('alloy', STEEL, (0, 0, -5), (280, 106, 15), 6)
    radio.box('ebonite', BLACK, (0, 0, -10), (273, 99, 13), 4)
    radio.box('chrome', NICKEL, (0, 15, -16), (180, 53, 6), 2)
    radio.box('ebonite', RUBBER, (0, 15, -19), (175, 48, 4), 1.5)
    radio.label((0, 15, -22), (169, 41), STEREO)
    radio.box('bulb', 'ff4511', (26, 16, -24), (2.6, 43, 2))
    radio.box('lens', '89703813', (0, 15, -26), (174, 43, 1))
    for side in SIDES:
        knob = radio.at((side*111, 5, -21))
        knob.disc('chrome', NICKEL, (0, 0, 2), 22, 11)
        knob.disc('ebonite', RUBBER, (0, 0, -12), 18, 21)
        for i in range(24):
            knob.at(z=15*i).box('ebonite', '49474a', (0, 18, -12), (2, 2, 19))
        knob.ring('chrome', NICKEL, (0, 0, -22), 17, 2)
        knob.disc('ebonite', BLACK, (0, 0, -22), 14.5, 4)
        knob.at(z=side*32).box('bulb', IVORY, (0, 9, -24.8), (2.6, 11, 1))
    radio.box('ebonite', RUBBER, (0, -28, -19), (163, 23, 6))
    for i in range(-3, 4):
        key = radio.at((i*22, -27, -29 if i != 1 else -24))
        key.box('alloy', NICKEL if i != 1 else STEEL, (0, 0, 0), (20, 18, 18), 3)
        key.box('ebonite', '555251', (0, -2, -9), (15, 3, 2))


def vent(frame):
    frame.disc('ebonite', RUBBER, (0, 0, -4), 44, 17, 48)
    frame.ring('chrome', NICKEL, (0, 0, -12), 40, 3)
    frame.ring('ebonite', BLACK, (0, 0, -14), 35, 4)
    for i in range(-3, 4):
        w = 2*sqrt(33**2 - (i*9)**2)
        frame.at((0, i*9, -17), x=-25).box('ebonite', '393939', (0, 0, 0), (w, 3, 10))
    frame.box('alloy', STEEL, (0, 0, -25), (7, 25, 8), 2)


def ignition(frame):
    """Stamped key and a stitched leather fob below the auxiliary instrument."""
    frame.disc('ebonite', RUBBER, (0, 0, -6), 19, 11)
    frame.ring('chrome', NICKEL, (0, 0, -12), 15, 2.5, 28)
    frame.disc('alloy', STEEL, (0, 0, -11), 12, 7)
    frame.box('ebonite', BLACK, (0, 0, -15), (5, 17, 2))
    key = frame.at((0, 0, -33), z=22)
    key.box('alloy', NICKEL, (0, 0, 11), (3, 9, 21))
    key.box('ebonite', '403733', (0, 0, -12), (7, 26, 29), 3)
    fob = frame.at((0, -11, -56), x=-15, y=30)
    fob.ring('chrome', NICKEL, (0, -3, 1), 15, 1.6, 24)
    fob.box('ebonite', '7d3324', (0, -49, 0), (37, 71, 12), 6)
    fob.box('ebonite', 'ae4521', (0, -49, -5), (32, 64, 4), 2)
    fob.disc('chrome', NICKEL, (0, -23, -7), 3, 3, 12)
    fob.ring('chrome', STEEL, (0, -55, -8), 13, 1.3, 24)
    fob.label((0, -55, -8.5), (24, 24), HORN, True)


def wing_mirror(frame):
    """The GT's original bullet metal door mirror with rolled lip."""
    metal = frame
    t, a = np.meshgrid(np.linspace(0, tau, 49), np.linspace(0, tau/4, 10))
    x, y, z = np.cos(t)*np.cos(a), np.sin(t)*np.cos(a), np.sin(a)
    shape = np.stack([85*x, 54*y, 74*z], axis=-1)
    n = np.stack([x/85, y/54, z/74], axis=-1)
    metal.grid('chrome', NICKEL, shape, n/np.linalg.norm(n, axis=-1, keepdims=True))
    # An elliptical tube rather than a square cover.
    profile = [(85, 54, -6, 5, 'chrome', NICKEL), (79, 48, -10, 4, 'ebonite', RUBBER)]
    for rx, ry, dz, r, mat, color in profile:
        t, a = np.meshgrid(np.linspace(0, tau, 49), np.linspace(0, tau, 9))
        circle = np.stack([rx*np.cos(t), ry*np.sin(t), dz+t*0], axis=-1)
        norm = np.stack([np.cos(t)*np.cos(a), np.sin(t)*np.cos(a), np.sin(a)], axis=-1)
        metal.grid(mat, color, circle+r*norm, norm)
    t, r = np.meshgrid(np.linspace(0, tau, 49), np.linspace(0, 1, 7))
    x, y = 78*r*np.cos(t), 47*r*np.sin(t)
    pts = np.stack([x, y, -14+(x*x+y*y)/1160], axis=-1)
    n = np.stack([x/580, y/580, x*0-1], axis=-1)
    metal.grid('chrome', 'adc4d8', pts, n/np.linalg.norm(n, axis=-1, keepdims=True))


def dashboard(model):
    car = model.frame()
    car.box('ebonite', RUBBER, (0, 502, 830), (1600, 613, 372), 35)
    # Close the footwell under the dash and both doors for sideways glances.
    car.box('ebonite', '131214', (0, 218, 240), (1480, 34, 1120))
    car.box('hide', 'efede6', (0, 812, 787), (1496, 64, 412), 26)
    car.pipe('ebonite', RUBBER, [(-736, 805, 581), (736, 805, 581)], 3.5)
    car.pipe('ebonite', '976c48', [(-736, 817, 581), (736, 817, 581)], 1.05)
    # Individual saddle stitches along the coaming.
    for x in range(-719, 717, 13):
        car.box('alloy', '967e65', (x, 823, 582), (7, 1.25, 1))
    for x in [-402, 402]:
        car.box('ebonite', RUBBER, (x, 844, 914), (407, 4, 48), 1)
        for k in range(-6, 7):
            car.box('ebonite', '4b4742', (x+30*k, 846, 914), (4, 4, 47))
        car.box('ebonite', '494644', (x, 846, 914), (405, 4, 4))
    car.box('ebonite', BLACK, (0, 845, 764), (240, 5, 125), 2)
    for k in range(-8, 9):
        car.box('ebonite', RUBBER, (0, 848, 764+6*k), (220, 3, 3))
    # Walnut veneer tilted back 15 degrees, chrome piping and lower knee bolster.
    dash = car.at((0, 701, 606), x=15)
    dash.box('wood', 'ffffff', (0, 0, 14), (1484, 192, 28), 9)
    for s in SIDES:
        dash.box('chrome', NICKEL, (0, s*89, -1), (1468, 6, 7), 2)
        dash.box('ebonite', RUBBER, (0, s*84, -1), (1460, 3, 4))
        vent(dash.at((s*654, 26, 0)))
    dash.box('hide', 'beb8b2', (0, -137, 48), (1465, 91, 135), 35)
    for i, color in enumerate(['474747', 'b83f24', '474747']):
        rocker = dash.at((-690+39*i, -51, 0))
        rocker.box('ebonite', RUBBER, (0, 0, -5), (36, 42, 16), 4)
        rocker.at(x=19).box('ebonite', color, (0, 0, -17), (25, 34, 18), 4)
        rocker.box('alloy', NICKEL, (0, -8, -30), (14, 3, 1.8))
    gauge(model, dash.at((-44, 26, -3)), 'oil', OIL, 42)
    ignition(dash.at((-29, -56, -1)))
    stereo(dash.at((161, 6, -4)))
    # Passenger-side storage compartment with a recessed keyhole.
    dash.box('ebonite', RUBBER, (455, 3, -.5), (280, 130, 5), 2)
    dash.box('wood', 'd2c7bd', (455, 3, -3), (274, 124, 6), 2)
    dash.box('chrome', NICKEL, (451, 31, -14), (113, 15, 20), 6)
    dash.disc('chrome', STEEL, (533, 31, -12), 12, 14)
    dash.box('ebonite', RUBBER, (533, 31, -20), (2, 10, 2))
    dash.box('alloy', NICKEL, (404, -21, -9), (162, 38, 10), 4)
    dash.label((404, -21, -15), (154, 28), BADGE)


def bonnet(frame):
    """Re-use the exact orange deck and front fender profile from the original car."""
    import gzip
    import json
    import struct

    with gzip.open(ART.parent/'Car/Vltava.bytes') as f:
        magic, size = struct.unpack('<4sI', f.read(8))
        assert magic == b'PD01'
        for item in json.loads(f.read(size))['batches']:
            count = item['nv']
            def read(what, dtype):
                return np.frombuffer(f.read(what), dtype)
            points = read(count*12, '<f4').reshape(-1, 3)
            normals = read(count*12, '<f4').reshape(-1, 3)
            if item['hasUV']:
                f.read(8*count)
            if item['hasColor']:
                colors = read(count*4, 'u1').reshape(-1, 4)
            triangles = read(item['ni']*4, '<u4').reshape(-1, 3)
            if item['part'] != 'body' or item['name'] != 'paint':
                continue
            # Exclude the exterior pillars, roof and all of the pilot.
            select = (points[:, 2] > .86) & (points[:, 1] > .42) & (points[:, 1] < .795)
            ids, remap = np.unique(triangles[select[triangles].all(axis=1)], return_inverse=True)
            frame.add('paint', colors[ids], 1000*points[ids], normals[ids], remap)
            return
    raise ValueError('Original Vltava GT front deck is missing')


def mirror(frame, width, height):
    # Wide-aspect bevels and a mildly convex reflecting surface. Uses the
    # car's district probes, so moving traffic is not reproduced.
    frame.box('ebonite', BLACK, (0, 0, 3), (width+16, height+16, 38), 16)
    frame.box('alloy', STEEL, (0, 0, -12), (width+7, height+7, 15), 6)
    frame.box('ebonite', RUBBER, (0, 0, -17), (width+4, height+4, 9), 4)
    x, y = np.meshgrid(np.linspace(-width/2, width/2, 29), np.linspace(-height/2, height/2, 13))
    # Gasket wraps over the glass at glancing angles from the driver.
    for side in SIDES:
        frame.box('ebonite', '232325', ((width/2+2)*side, 0, -24), (8, height+9, 11), 3)
        frame.box('ebonite', '232325', (0, (height/2+1)*side, -24), (width+7, 5, 11), 2)
    z = -26 + (x*x+y*y)/2960
    pts = np.stack((x, y, z), axis=-1)
    normals = np.stack((x/1480, y/1480, 0*x-1), axis=-1)
    normals /= np.linalg.norm(normals, axis=-1, keepdims=True)
    # A rear-facing camera reverses the driver's left and right. Mirror U once.
    uv = np.stack((.5-x/width, .5+y/height), axis=-1)
    frame.separate('rearGlass').grid('chrome', 'd6e2ef', pts, normals, uv)


def wipers(car):
    # The radial templates point along +Y. The clocked spindle and the
    # spring carrier use separate tangents to follow the screen's crown.
    for side, anchor in [('L', (-107, 850, 919)), ('R', (540, 831, 905))]:
        socket = car.at(anchor, x=-52.93)
        socket.disc('ebonite', RUBBER, (0, 0, 2), 14, 8, 18)
        socket.disc('alloy', '7b7771', (0, 0, 7), 11.6, 3.2, 8)
        socket.disc('ebonite', BLACK, (0, 0, 11), 9, 6, 14)
        arm = car.separate('spindle'+side)
        arm.disc('ebonite', '25282a', (0, 0, 17), 10.5, 12, 14)
        arm.disc('ebonite', '9c9890', (0, 0, 23), 6.4, 3, 6)
        arm.disc('ebonite', '303336', (0, 0, 25), 3.5, 2, 10)
        # Pressed box at the pivot, hinge pin, narrow enamelled spring.
        arm.box('ebonite', '303337', (0, 34, 17), (15, 64, 10), 3)
        arm.box('ebonite', '1d2022', (0, 80, 16), (11, 42, 8), 2)
        arm.at((0, 56, 17), y=90).disc('ebonite', '818182', (0, 0, 0), 3.7, 17, 10)
        arm.box('ebonite', '343638', (0, 214, 17), (7, 241, 5), 1.2)
        arm.box('ebonite', '6e6e69', (3, 215, 15), (1, 237, 1))
        arm.box('ebonite', '1e2123', (0, 333, 17), (11, 28, 8), 2)

        blade = car.separate('blade'+side)
        # A continuous tapered rubber lip, bowed toward the pane at both ends.
        y = np.linspace(-230, 230, 17)
        crown = -2.3*(y/230)**2
        for sign in SIDES:
            lip = blade.at(y=0 if sign == 1 else 180)
            z = crown[:, None] + [0, 4, 5, 8]
            x = np.broadcast_to([.65, 1.7, 3, 3], z.shape)
            pts = np.stack((x, np.broadcast_to(y[:, None], z.shape), z*sign), axis=-1)
            lip.grid('ebonite', '16191c', pts, np.broadcast_to([1, 0, 0], pts.shape))
        z = np.broadcast_to(crown[:, None], (len(y), 2))
        for height, width, tint, face in [(0, .66, RUBBER, -1), (8, 3, '4b4d50', 1)]:
            p = np.stack((np.broadcast_to([-width, width], z.shape),
                          np.broadcast_to(y[:, None], z.shape), z+height), axis=-1)
            blade.grid('ebonite', tint, p, np.broadcast_to([0, 0, face], p.shape))

        # Stamped bridge, two rocking yokes and four little ferrules.
        for sign in SIDES:
            half = blade.at(z=0 if sign == 1 else 180)
            for x in (-2.4, 2.4):
                half.pipe('ebonite', '383b3c', [(x, 0, 16), (x, 22, 16), (x, 115, 11)], 1.45, 5)
                half.pipe('ebonite', '303337', [(x, 33, 7.7), (x, 105, 11.4), (x, 128, 11),
                                                 (x, 201, 6.3)], 1.35, 5)
            half.at((0, 115, 11), y=90).disc('ebonite', '90908b', (0, 0, 0), 2.6, 9, 8)
            for station in (33, 201):
                half.box('ebonite', '212326', (0, station, 7), (8.5, 12, 5))
            half.box('ebonite', '1c1e20', (0, 228, 2.5), (7, 5, 8))
        blade.box('ebonite', '292c2f', (0, 0, 12), (9, 17, 10), 2)
        blade.at((0, 0, 16), y=90).disc('ebonite', '8c8d88', (0, 0, 0), 3.2, 13, 8)


def windows(car):
    # From the original curved coupe, with the headlining and gaskets built
    # for the inside. Inset pillars keep intersections visible while turning.
    bonnet(car)
    car.box('ebonite', '1f2023', (0, 1298, 92), (1368, 65, 550), 32)
    car.box('ebonite', RUBBER, (0, 1290, 331), (1320, 64, 73), 22)
    car.pipe('ebonite', '48464a', [(-658, 1264, 352), (658, 1264, 352)], 7)
    car.box('ebonite', BLACK, (0, 748, 959), (1552, 147, 166), 18)
    car.box('ebonite', RUBBER, (0, 827, 997), (1501, 21, 44), 7)
    wipers(car)
    for s in SIDES:
        delta = (s*149, -507, 591)
        origin = (s*636, 1300, 314)
        for mat, color, dx, dz, radius in [('paint', 'ff870e', 6, 17, 37), ('ebonite', RUBBER, 0, 5, 38),
                                          ('ebonite', '504745', 2, -12, 33), ('ebonite', '161617', -26, -24, 6),
                                          ('alloy', '8d7e70', -32, -26, 2.5)]:
            a = np.add(origin, (dx*s, 0, dz))
            car.pipe(mat, color, [a, a+delta], radius, 14)
        # Door top, weatherstrip, look-through quarter light, wood rub strip.
        door = car.at((s*754, 778, 295), y=90*s)
        door.box('ebonite', BLACK, (0, -300, 5), (1230, 626, 74), 25)
        door.box('hide', 'd1d1d1', (0, 0, 2), (1238, 46, 86), 21)
        door.box('wood', 'c9b9b3', (0, -73, -33), (1210, 94, 20), 7)
        door.box('chrome', STEEL, (0, -25, -43), (1212, 5, 7), 2)
        door.box('ebonite', '715042', (0, -197, -27), (1219, 148, 25), 12)
        door.box('ebonite', RUBBER, (0, 19, 22), (1212, 22, 13), 6)
        door.box('chrome', NICKEL, (0, 31, 22), (1212, 5, 9), 2)
        door.box('ebonite', RUBBER, (-s*67, -80, -46), (185, 51, 12), 5)
        door.box('alloy', STEEL, (-s*67, -80, -50), (175, 42, 9), 4)
        door.box('ebonite', RUBBER, (-s*67, -80, -54), (157, 34, 8), 3)
        door.box('chrome', NICKEL, (-s*83, -79, -66), (117, 14, 26), 6)
        door.box('ebonite', '443933', (-s*180, 24, 20), (22, 15, 20), 6)
        door.disc('alloy', STEEL, (-s*180, -69, -44), 9, 5)
        # Small quarter-light catch.
        door.box('chrome', STEEL, (-s*184, 56, 19), (17, 60, 18), 6)
        door.box('ebonite', BLACK, (-s*196, 68, 3), (39, 16, 21), 7)
        car.pipe('ebonite', RUBBER, [(s*773, 788, 477), (s*680, 1178, 477)], 9)
        car.pipe('chrome', STEEL, [(s*766, 788, 478), (s*673, 1178, 478)], 3)
        # A little wing mirror sits outside the side glass.
        car.pipe('alloy', STEEL, [(s*760, 771, 590), (s*860, 812, 590), (s*930, 904, 573)], 14)
        wing_mirror(car.at((s*942, 916, 551), y=s*22, x=7))
    # Low-opacity laminated screen with slightly stronger tint at the top edge.
    u, v = np.meshgrid(np.linspace(-1, 1, 23), np.linspace(0, 1, 13))
    p = np.stack([u*(785-149*v), 793+507*v+8*(1-u*u), 905-591*v+80*(1-u*u)*(1-v)], axis=-1)
    n = np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1))
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    color = np.stack((82+u*0, 132+u*0, 144+u*0, 5+19*v**10), axis=-1)
    car.grid('lens', color, p, n)
    car.pipe('ebonite', '16191a', [(0, 1290, 290), (0, 1253, 366), (-16, 1214, 355)], 9)
    middle = car.at((-57, 1222, 334), y=19, x=-8)
    mirror(middle, 207, 55)
    middle.box('ebonite', BLACK, (0, -39, -14), (33, 11, 13), 5)


def main():
    ART.mkdir(parents=True, exist_ok=True)
    surfaces(ART)
    transfers(ART)
    model = Model()
    windows(model.frame())
    dashboard(model)
    wheel(model)
    cluster(model)
    write_pack(ART / 'Cockpit.bytes', model.meshes())


if __name__ == '__main__':
    main()
