"""Cut and stitch a right leather glove in the column's local frame, in mm."""
from math import pi, tau
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from forms import FINISHES, Model, unit, swatch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'Smichov'))
from geometry import write_pack

ART = HERE.parents[1] / 'Assets/PragueDrive/Resources/Cabin'
FINISHES.update(nappa=(.415, .02, '', 'solid'), brass=(.53, .72, '', 'solid'),
                worsted=(.19, .0, '', 'solid'))
HIDE = '6c402a'
EDGE = 'a2623d'
LINING = '45231c'
STITCH = 'bb8c5a'
JACKET = '283640'
# Joint centres relative to the grip at three o'clock, directly on the rim.
FINGERS = np.array([24, 0, -14])
THUMB = np.array([3, -22, -43])


def xyz(*a):
    return np.stack(np.broadcast_arrays(*a), axis=-1)


def spline(table, x):
    """Non-uniform cubic Hermite through the cross sections."""
    knots = np.asarray(table, float)
    t, v = knots[:, 0], knots[:, 1:]
    i = (np.searchsorted(t, x)-1).clip(0, len(v)-2)
    h = (t[i+1]-t[i])[..., None]
    dx = (np.asarray(x)-t[i])[..., None] / h
    slope = np.gradient(v, t, axis=0)
    blend = dx * dx * (3-2*dx)
    return (1-blend)*v[i] + blend*v[i+1] + h*dx*(1-dx)*((1-dx)*slope[i]-dx*slope[i+1])


def tint(c, k):
    colour = np.asarray(swatch(c)[:3])
    rgb = np.clip(np.asarray(k)[..., None]*colour, 0, 255)
    return np.concatenate((rgb, np.full((*rgb.shape[:-1], 1), 255)), axis=-1)


def wall(frame, material, colour, p, shade=1):
    """Smooth the normals around the seam of each closed section."""
    x = np.roll(p[:, :-1], -1, axis=1)-np.roll(p[:, :-1], 1, axis=1)
    x = np.concatenate((x, x[:, :1]), axis=1)
    n = unit(np.cross(x, np.gradient(p, axis=0)))
    if np.mean(np.sum((p-p.mean(axis=1, keepdims=True))*n, axis=2)) < 0:
        n = -n
    frame.grid(material, tint(colour, shade), p, n)


def gauss(d):
    return np.exp(-d*d)


def wrap(x, y, z):
    """Compress the inside surface against the round timber section."""
    px = x+176
    radius = np.hypot(px, y)
    inward = radius-176
    distance = np.hypot(inward, z)
    pad = np.maximum(0, 14.68-distance)/np.maximum(1e-4, distance)
    scale = 1+pad*inward/radius
    return xyz(px*scale-176, y*scale, z*(1+pad))


# Cross sections through the wrist, heel and four knuckles. Columns are
# height, radial offset, depth, two semi-axes and roll in degrees.
PALM = [
    [-102, 42, -86, 1, 1, 3], [-96, 41, -83, 23, 18, 3], [-87, 40, -77, 31, 24, 3],
    [-76, 37, -70, 32, 25, 3], [-65, 34, -63, 31, 24, 5], [-54, 29, -54, 34, 25, 8],
    [-41, 25, -46, 36, 24, 9], [-31, 21, -40, 39, 24, 10], [-15, 15, -34, 38, 24, 13],
    [0, 12, -30, 35, 24, 15], [16, 10, -27, 34, 23, 18], [29, 11, -22, 33, 20, 20],
    [37, 12, -20, 30, 17, 19], [42, 15, -19, 21, 12, 16], [44, 17, -17, 11, 8, 16],
    [46, 18, -16, .4, .4, 16]]


def outer(a, y):
    x, z, w, d, b = np.moveaxis(spline(PALM, y), -1, 0)
    b = np.deg2rad(b)
    side = w*np.sin(a)
    back = d*np.cos(a)
    valley = np.zeros_like(y, dtype=float)
    for start, slope, amp, length in [(-55, .32, 2, 36), (-49, .43, 1.4, 24), (-26, -.28, .65, 15),
                                  (-62, -.12, 1, 25), (-39, .38, 1.75, 19), (-36, .51, .95, 20), (10, -.3, .5, 15),
                                  (-11, .71, .72, 9), (1, .56, .9, 12), (17, -.7, .85, 13)]:
        t = (y-start-slope*side-.005*side**2)/1.85
        valley += amp*(gauss(t)-.45*gauss(t+1.7))*gauss(side/length)
    flat = np.clip(np.cos(a)+.1, 0, 1)
    knuckle = sum(gauss((y-i)/7)*gauss((side-j)/11) for i, j in [(31, 7), (10, 8), (-11, 8), (-31, 10)])
    groove = sum(gauss((y-i-side*.14)/1.8)*gauss((side-13)/12) for i in (19, -2, -22))
    notch = sum(gauss((y-i-side*.11)/2.35) for i in (19, -2, -22)) * gauss((side-29)/16)
    k = 3.6*knuckle - valley - 2.1*groove + .21*np.sin(y*.72+.12*side)*np.sin(y*.27-.49*side)
    back += flat*k
    xx = x+np.cos(b)*side+np.sin(b)*back - 3.5*notch
    zz = z+np.sin(b)*side-np.cos(b)*back
    # Roll the transverse sections into the steeper cuff plane.
    t = np.clip((-y-13)/64, 0, 1)
    roll = .64*t*t*(3-2*t)
    yy = y-(zz-z)*np.sin(roll)
    zz = z+(zz-z)*np.cos(roll)
    p = wrap(xx, yy, zz)
    contact = np.hypot(np.hypot(p[..., 0]+176, p[..., 1])-176, p[..., 2])
    edge = 1+.073*k*flat + .04*np.cos(a) - .19*groove - .22*notch
    base = 1 - .32*gauss((side+20)/12)*gauss((y+13)/26)
    return p, edge * base * (1-.47*gauss((contact-14)/11))


def surface(a, y, depth=0):
    # Keep the applied details flush over the raised knuckles and folds.
    a, y, depth = np.broadcast_arrays(a, y, depth)
    p = outer(a, y)[0]
    n = unit(np.cross(outer(a, y+.01)[0]-p, outer(a+.001, y)[0]-p))
    return p+n*depth[..., None]


def seam(hand, path, offset=.42, lace=STITCH):
    hand.pipe('nappa', LINING, path, offset*1.42, 5)
    if not lace:
        return
    distance = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=-1))]
    thread = np.arange(1, distance[-1]-2.8, 4.1)

    def points(x):
        return np.column_stack([np.interp(x, distance, a) for a in path.T])

    for a, b in zip(points(thread), points(thread+2.65)):
        hand.pipe('nappa', lace, [a, b], offset*1.82, 4)


def stitchwork(hand):
    # Knuckle vents and three smaller hand-punched holes per finger.
    def punch(a, y, width, height, small=False):
        phi = np.linspace(0, tau, 11 if small else 21)
        rings = np.array([[0, 1.27], [.45, 1.35], [.735, 1.4], [.8, 1.81], [.91, 1.96], [1, 1.1], [1.14, .28]])
        r = rings[:, 0, None]
        p = surface(a+r*np.cos(phi)*width, y+r*np.sin(phi)*height, rings[:, 1, None])
        n = unit(np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0)))
        outward = surface(a, y, 1)-surface(a, y)
        n = unit(outward*.82+n*np.sign(np.sum(n*outward, axis=-1, keepdims=True))*.34)
        col = np.array([swatch(c) for c in ('6a3823', '552719', '2d1914', '3d211a', EDGE, '7f472e', '5c3423')])
        hand.grid('nappa', np.broadcast_to(col[:, None], (*p.shape[:2], 4)), p, n)

    for a, y, w, h in [(-.055, 29, .185, 5.2), (-.005, 9, .191, 5.6),
                     (.045, -10, .177, 5.1), (.10, -29, .161, 5.7)]:
        punch(a, y, w, h)
        for shift in (.292, .43, .568):
            punch(a+shift, y+.88, .046, 1.36, True)
    for y in (19, -2, -22):
        a = np.linspace(.07, .9, 14)
        seam(hand, surface(a, y+4.5*a+.2*np.cos(a*11), .49), .45, None)
        seam(hand, surface(a, y+4.5*a+1.65, .56), .33, EDGE)
    # Bias-cut panels join over the index and tuck under the wrist strap.
    y = np.linspace(-69, 32, 58)
    inner = -.75+.445*gauss((y+20)/36)
    outside = .895+.125*gauss((y+27)/32)
    phi = np.linspace(0, pi, 17)

    def binding(offset, height):
        centre = .5*(inner[-1]+outside[-1])
        arc = centre-(outside[-1]-centre-offset)*np.cos(phi)
        return np.vstack([surface(inner+offset, y, height),
                          surface(arc[1:-1], 32+8*np.sin(phi[1:-1]), height),
                          surface(outside[::-1]-offset, y[::-1], height)])

    seam(hand, binding(0, .44), .57, None)
    seam(hand, binding(.074, .51), .32)
    for y, slope in [(-49, .17), (-55, .24)]:
        a = np.linspace(-.26, .42, 24)
        seam(hand, surface(a, y+a*33*slope, .56), .28, '976142')


def band(hand):
    # Raised saddle strap and turned brass popper.
    a, y = np.meshgrid(np.linspace(-pi, pi, 61), [-85, -84, -83, -81, -78, -74, -70, -67, -65, -64, -63])
    lift = np.array([.12, 1.2, 2.2, 2.3, 2.4, 2.4, 2.4, 2.3, 2.2, 1.2, .12])[:, None]
    wall(hand, 'nappa', '573421', surface(a, y, lift), 1+.08*lift+0*a)
    for y in (-82, -66):
        seam(hand, surface(np.linspace(-1.51, 1.4, 66), y, 2.85), .35)
    pos = surface(-.21, -74, 2.6)
    n = unit(pos-surface(-.21, -74))
    side = unit(np.cross(n, [0, 1, 0]))
    axis = np.cross(n, side)
    a = np.linspace(0, tau, 29)
    for name, tone, section in [
        ('nappa', '3c2019', [(8.8, -1.2), (9.3, 1.2), (8.6, 2.1), (1, 2.1)]),
        ('brass', 'd8aa65', [(7.6, 1.5), (7.5, 2.6), (6.8, 3.2), (5.9, 3.2), (5.8, 2.7),
                             (5, 2.6), (4.6, 3.1), (2, 3.7), (.1, 3.8)])]:
        r, h = np.asarray(section).T[:, :, None, None]
        p = pos+r*(np.cos(a)[:, None]*side+np.sin(a)[:, None]*axis)+h*n
        wall(hand, name, tone, p)


def palm(hand):
    a, y = np.meshgrid(np.linspace(-pi, pi, 65), np.linspace(-102, 46, 103))
    p, k = outer(a, y)
    wall(hand, 'nappa', HIDE, p, k)
    stitchwork(hand)
    band(hand)


def tube(hand, c, profile, normal, rows=22, cols=13, is_thumb=False):
    a, t = np.meshgrid(np.linspace(-pi, pi, cols+1), np.linspace(profile[0][0], profile[-1][0], rows))
    centre = spline(profile, t)
    track = centre[..., :3]
    tangent = unit(np.gradient(track, axis=0))
    axis = unit(np.cross(tangent, normal))
    second = np.cross(axis, tangent)
    x = centre[..., 3, None]*np.cos(a)[..., None]
    y = centre[..., 4, None]*np.sin(a)[..., None]
    points = track+axis*x+second*y
    shade = .96+.055*np.cos(a)+.02*np.sin(t*.63+a*.96)
    if is_thumb:
        crease = sum(gauss((t-i-np.sin(a)*2.3)/1.65) for i in (45, 51, 72, 77))
        shade -= crease*.18
        radial = unit(points-track)
        points -= crease[..., None]*radial*.8
        points = wrap(*np.moveaxis(points, -1, 0))
        for i in (4, 11):
            seam(hand, (points+.47*radial)[2:-1, i], .36)
        seam(hand, (points+.42*radial)[-9, :], .32, EDGE)
        seam(hand, (points+.49*radial)[-15, :], .31, None)
        shade = shade*(1-.25*gauss((t-28)/15))
    else:
        # The dished spokes end 21.5 mm forward of the timber centre.
        inner = np.hypot(points[..., 0]+176, points[..., 1])
        clearance = np.clip((inner-177.5)/6.5, 0, 1)
        points[..., 2] = np.where(t > 54, np.maximum(points[..., 2], 23-10*clearance), points[..., 2])
        shade = shade*(1-.23*gauss((t-81)/16))
    points = wrap(*np.moveaxis(points, -1, 0))
    wall(hand, 'nappa', c, points, shade)


def fingers(hand):
    for i, (y, r) in enumerate([(31, 11), (10, 11), (-11, 10), (-30, 9.5)]):
        q = i/3
        profile = [
            [0, 14, y-2, -22, 4, 6], [10, 24, y, -20, 12, r],
            [24, 27, y, -12, 13, r], [36, 26, y, 0, 11, r],
            [50, 20, y, 15, 10, r], [59, 13, y, 24, 9, r*.93],
            [71, 0, y-2, 30.5, 8, r*.95], [82, -10, y-3, 30, 8, r*.9],
            [90, -16+5*q, y-4, 29+q, 7, r*.86], [94, -19+5*q, y-5, 28+q, 5, r*.71],
            [98, -22+5*q, y-6, 25+2*q, .35, .35]]
        # Curve each phalanx around the same circle as the timber.
        for row in profile:
            row[1] -= (row[2]**2)/350
        tube(hand, '76432d', profile, [0, 1, 0])


def thumb(frame):
    tube(frame, HIDE, [
        [0, 23, -40, -45, 4, 6], [12, 10, -32, -43, 13, 14], [20, 1, -26, -41, 17, 18],
        [36, -10, -13, -36, 17.5, 17.5], [45, -17, -6, -32, 16, 15], [54, -21, 1, -28, 14.5, 13.5],
        [66, -23, 13, -22, 11.8, 12.5], [76, -24, 23, -18, 12.8, 12.6], [85, -23, 32, -15, 11.9, 11.8],
        [93, -21, 39, -13, 10.8, 11.4], [98, -21, 43, -12, 8, 8], [102, -20, 46, -11, .35, .35]
    ], [-1, 0, 0], 48, 24, True)


def sleeve(frame):
    # Local -Y follows the solved elbow direction. Keep the end well
    # below the frame even at the limit of the driver's downward glance.
    table = [
        [-395, 57, 57], [-255, 56, 55], [-200, 56, 52], [-158, 55, 49], [-128, 54, 50], [-100, 50, 46],
        [-85, 49, 46], [-71, 51, 48], [-63, 46, 42], [-53, 49, 45], [-44, 44, 43],
        [-32, 44, 42], [-27, 43, 40], [-24, 38, 36], [-22, 32, 31], [-20, 30, 29]]
    a, y = np.meshgrid(np.linspace(-pi, pi, 33), np.r_[np.linspace(-395, -163, 15), np.linspace(-156, -20, 45)])
    w, d = np.moveaxis(spline(table, y), -1, 0)
    lump = 2.8*np.cos(a*7+y*.06)*np.sin(y*.07+a)
    fold = 2.9*np.cos(y*.23+np.sin(a)*2)*np.sin(a*3+1+y*.06)*gauss((y+86)/46)
    pin = gauss((y+66+12*np.cos(a*3))/5)+gauss((y+92-8*np.cos(a*2+.4))/6)
    h = fold+lump-3.4*pin
    p = xyz((w+h)*np.sin(a), y, -(d+h)*np.cos(a))
    wall(frame, 'worsted', JACKET, p, 1+.051*h-.19*pin)
    for col in (10, 22):
        frame.pipe('worsted', '16232b', p[:-4, col], 1.12, 5)
    a, y = np.meshgrid(np.linspace(-pi, pi, 33), [-37, -28, -25, -21, -19, -17, -15, -14, -12, -10, -9])
    width = np.array([31, 38, 38, 38, 38, 37, 37, 37, 37, 35, 28])[:, None]
    wall(frame, 'worsted', 'b6a083', xyz(width*np.sin(a), y, -.92*width*np.cos(a)))


def material():
    """Leather grain over a herringbone swatch with room for mip filtering."""
    rng = np.random.default_rng(1974)
    width = height = 512
    y, x = np.indices((height, width))

    def noise(sx, sy):
        n = Image.fromarray(rng.normal(size=(sy, sx)).astype('f4'))
        return np.array(n.resize((width, height), Image.Resampling.BICUBIC))

    pores = noise(238, 215)
    grain = 222+15*pores-12*np.roll(pores, 1, axis=0)+7*noise(width, height)+12*noise(94, 60)+6*noise(12, 15)
    chevron = np.abs(x%22-11)
    thread = np.sin((x+y+chevron)*np.pi)+np.sin((chevron+y)*np.pi*.58)
    twill = 224+14*thread+noise(width, height)*16+noise(45, 20)*5
    maps = np.where(y < 192, twill, grain)
    pixels = np.repeat(maps[..., None], 3, axis=2)
    Image.fromarray(pixels.clip(0, 255).astype('u1')).save(ART/'Nappa.png')


def bake():
    model = Model()
    hand = model.frame('hand')
    palm(hand)
    fingers(model.frame('fingers').at(-FINGERS))
    thumb(model.frame('thumb').at(-THUMB))
    sleeve(model.frame('sleeve'))
    material()
    meshes = list(model.meshes())
    for m in meshes:
        if m['part'] == 'thumb':
            # The stitched cap is also compressed against the timber.
            p = m['positions'].astype(float)*1000 + THUMB
            m['positions'] = ((wrap(*p.T)-THUMB)*.001).astype('f4')
        x, y, z = m['positions'].T
        # Keep the weave in the upper 3/8 of the atlas and grain below.
        if m['part'] == 'sleeve':
            u = .5+x*6-z*.55
            v = .985+y*.875
            v = .69+np.abs((v-.69)%.58-.29)
        else:
            u = .43+x*5.7-z*.78
            v = .35+y*2.5
        m['uvs'] = np.column_stack((u, v)).clip(.005, .995)
        m['texture'] = 'Cabin/Nappa'
        m['colors'][:, :3] = (m['colors'][:, :3]*1.17).clip(0, 255)
    write_pack(ART/'Glove.bytes', meshes)


if __name__ == '__main__':
    bake()
