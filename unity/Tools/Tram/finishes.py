"""Procedural finishes in the coordinate frame of our original Line 22 coach."""
import numpy as np
from PIL import Image, ImageDraw


def enamel(path):
    # Each side wraps into half the windscreen at each end. Keep the grime
    # aligned with the actual skirt, inspection panels and window mullions.
    rng = np.random.default_rng(7246)
    width, height = 2048, 512

    def noise(w, h):
        field = rng.standard_normal((h, w)).astype('f4')
        return np.array(Image.fromarray(field).resize((width, height), Image.Resampling.BICUBIC))

    y = np.linspace(3.4, 0, height)[:, None]
    z = np.linspace(-8.4, 8.4, width)[None, :]
    dust = np.exp(-np.maximum(0, y-.4) * 4.8)
    streaks = noise(530, 3)
    paint = 250 + noise(120, 26)*2.5 + noise(20, 11)*2 + noise(width, height)*1.4
    paint -= dust * (44 + noise(35, 24)*9 + streaks*6)
    paint -= np.exp(-np.maximum(0, 1.49-y)*4) * (y < 1.5) * (10 + streaks*4)
    paint -= (y > 2.83) * (9 + noise(320, 3)*4)
    for level, strength in [(.57, 16), (1.31, 19), (2.78, 14), (2.84, 25)]:
        paint -= strength * np.exp(-np.abs(y-level)/.016)
    for mullion in [-6.12, -4.68, -3.36, -2.04, -.72, .72, 2.04, 3.36, 4.68, 6.12]:
        paint -= 8 * np.exp(-np.abs(z-mullion)/.026) * np.exp(-np.abs(y-1.4)/.37)
    image = Image.fromarray(np.clip(paint, 0, 255).astype('u1'))
    draw = ImageDraw.Draw(image)

    def px(x, y):
        return round((.5+x/16.8)*width), round((1-y/3.4)*height)

    for edge in [-4.68, -.72, .72, 2.03, 3.38, 4.68]:
        x, y = px(edge, 1.292)
        bottom = px(edge, .593)[1]
        draw.line((x, y, x, bottom), fill=155)
        draw.line((x+1, y, x+1, bottom), fill=255)
        for level in [.644, 1.238]:
            u, v = px(edge+.028, level)
            draw.ellipse((u-1, v-1, u+1, v+1), fill=149)
            draw.point((u, v), fill=244)
    for x in [-3.42, 2.65]:
        for a in [-.09, .09]:
            u, v = px(x+a, .685)
            draw.rounded_rectangle((u-4, v-2, u+4, v+2), radius=1, fill=127, outline=171)
            draw.line((u-2, v+1, u+2, v+1), fill=254)
    image.convert('RGB').save(path, quality=92, optimize=True)


def panels(batch):
    x, y, z = batch['positions'].T
    end = np.clip((np.abs(z)-6.08)/.17, 0, 1)
    wrap = z + np.sign(z) * end * (1.25 - np.abs(x))
    batch.update(texture='Transit/Enamel', uvs=np.column_stack((.5+wrap/16.8, y/3.4)))


def curvature(batch):
    # The source uses separate quads for each livery stripe. Rejoin normals
    # along the curved ends, while retaining the edges of frames and sills.
    points, normals = batch['positions'], batch['normals']
    x, y, z = points.T
    mask = (np.abs(z) > 6.07) & (np.abs(normals[:, 1]) < .91)
    selected = np.flatnonzero(mask)
    corners, ids = np.unique(points[selected].round(4), axis=0, return_inverse=True)
    outward = normals[selected].copy()
    reversed_face = (x[selected]*outward[:, 0] + z[selected]*outward[:, 2] < 0)
    outward[reversed_face] *= -1
    smoothed = np.zeros_like(corners)
    np.add.at(smoothed, ids.ravel(), outward)
    smoothed /= np.maximum(1e-6, np.linalg.norm(smoothed, axis=1, keepdims=True))
    smoothed = smoothed[ids.ravel()]
    smoothed[reversed_face] *= -1
    normals[selected] = smoothed


def lenses(path):
    # Pressed glass, not a billboard glow. Two regions of a 512 x 256 atlas.
    y, x = np.mgrid[-1:1:256j, -1:1:256j]
    r = np.hypot(x, y)
    flute = .5 + .5*np.cos(x*65)
    beam = .37 + .49*np.exp(-r*r*1.7) + .1*flute + .05*np.cos(r*55)
    beam += .2*np.exp(-((y+.25)**2+x*x)*15)
    beam *= np.clip((.985-r)*13, .23, 1)
    head = beam[:, :, None] * [255, 247, 227]

    # Red marker and amber upper reflector, with screws and silver bevels.
    u, v = np.abs(x), np.abs(y)
    rim = np.maximum(u, v)
    wave = .5 + .19*np.cos(x*44) + .19*np.cos(y*35)
    lamp = (.52 + .27*wave + .26*np.exp(-r*r*4))[:, :, None] * [206, 29, 20]
    amber = y < -.46
    lamp[amber] = (.55 + .25*wave[amber, None]) * [151, 81, 15]
    lamp[np.abs(y+.46) < .044] = [64, 29, 16]
    lamp[rim > .87] = [53, 20, 18]
    lamp[rim > .92] = [139, 124, 105]
    lamp[rim > .97] = [26, 20, 18]
    for offset in [-.79, .79]:
        screw = np.hypot((x-offset)*1.4, y-.13)
        lamp[screw < .093] = [41, 37, 33]
        lamp[screw < .066] = [161, 137, 113]
    pixels = np.hstack((head, lamp))
    pixels[0:7, 0:7] = 255  # White sample for the interior ceiling lights.
    Image.fromarray(np.clip(pixels, 0, 255).astype('u1')).save(path)


def optics(batch):
    x, y, z = batch['positions'].T
    uv = np.tile([.006, .988], (len(x), 1))
    tail = z < -6.86
    bulb = z > 6.99
    uv[tail, 0] = .75 + (np.abs(x[tail])-.718)/.344
    uv[tail, 1] = .5 + (y[tail]-.918)/.125
    uv[bulb, 0] = .25 + (np.abs(x[bulb])-.526)/.418
    uv[bulb, 1] = .5 + (y[bulb]-1.029)/.209
    batch['colors'][tail | bulb] = 255
    batch.update(texture='Transit/Lenses', uvs=uv)
