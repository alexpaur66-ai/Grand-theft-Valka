"""Small, original screen prints. Keep these inside the 3:2 mount.

Each colour is laid down separately, with a little room between layers.
All surfaces face local negative Z.
"""
from math import cos, sin, tau

CREAM = "#ffe6b5"
INK = "#143842"
SUN = "#ffc553"


def rectangle(m, x, y, w, h, z, ink):
    m.face(((x-w/2, y-h/2, -z), (x-w/2, y+h/2, -z),
            (x+w/2, y+h/2, -z), (x+w/2, y-h/2, -z)), ink, "paper")


def oval(m, x, y, rx, ry, z, col, angle=0, segments=24):
    def on_ring(k):
        a = tau*k/segments
        u, v = rx*cos(a), ry*sin(a)
        return x+cos(angle)*u-sin(angle)*v, y+sin(angle)*u+cos(angle)*v, -z
    for i in range(segments):
        m.face(((x, y, -z), on_ring(i+1), on_ring(i)), col, "paper")


def flowers(m):
    # A pitcher of tulips in the garden flat, drawn from the curved
    # outlines of the tables and shades.
    rectangle(m, 0, 0, .978, .652, .063, "#d4ad73")
    oval(m, -.083, .087, .246, .226, .064, "#ffe3ae", segments=40)
    rectangle(m, 0, -.221, .978, .21, .065, "#235552")
    for i in range(9):
        rectangle(m, i*.109-.435, -.22, .023, .204, .066, "#396861")
    for i, (x, y, color) in enumerate(((-.16, .183, "#c94828"), (.015, .225, "#b63b2c"),
                                        (.164, .131, "#df522e"))):
        slope = (x*.817)/(y+.072)
        def p(value, side):
            return x+(value-y)*slope+.006*side, value, -.067
        m.face((p(-.093,-1), p(y,-1), p(y,1), p(-.093,1)), INK, "paper")
        oval(m, x, y, .064, .06, .068, color)
        for k in (-1, 0, 1):
            oval(m, x+k*.038, y+.026, .024, .044, .069+k*.00075, color)
        oval(m, x*.641+.052, y*.21, .069, .019, .0705, "#37635b", .58)
    oval(m, .11, -.141, .085, .064, .071, INK)
    oval(m, .10, -.141, .063, .045, .072, "#d4ad73")
    oval(m, 0, -.157, .127, .116, .073, "#af4826")
    rectangle(m, 0, -.064, .126, .083, .074, "#af4826")
    rectangle(m, 0, -.029, .145, .019, .075, "#743934")
    rectangle(m, -.004, -.185, .241, .019, .076, CREAM)
    for dx in (-.359, -.288, .21):
        oval(m, dx, -.185, .033, .031, .077, SUN)


def camera(m):
    # A circle of orange light behind a vintage twin-ring camera.
    rectangle(m, 0, 0, .978, .652, .063, "#25525a")
    oval(m, -.047, .026, .285, .285, .064, "#d46a36", segments=44)
    for j in range(6):
        x = -.445 + .042*j
        rectangle(m, x, 0, .016, .612, .065, "#cab074")
    rectangle(m, .03, -.026, .614, .31, .066, INK)
    rectangle(m, .03, .109, .614, .068, .067, CREAM)
    rectangle(m, -.183, .15, .091, .037, .068, INK)
    rectangle(m, .202, .159, .143, .044, .068, INK)
    rectangle(m, .255, .011, .075, .052, .069, "#d46a36")
    rectangle(m, -.151, .109, .078, .033, .069, INK)
    for j, (r, color) in enumerate(((.184, INK), (.163, CREAM), (.147, INK),
                                     (.118, "#547d74"), (.098, INK), (.053, "#284b53"))):
        oval(m, .03, -.039, r, r, .07+j*.001, color, segments=40)
    oval(m, -.01, .012, .023, .023, .078, CREAM)
    oval(m, .062, -.086, .011, .011, .078, SUN)
    for j in range(12):
        rectangle(m, -.429+.078*j, -.285, .041, .018, .078, "#d1b275")


def moon(m):
    # Layered Dívčí hrady ridges and a pale moon.
    rectangle(m, 0, 0, .978, .652, .063, "#223950")
    oval(m, .217, .146, .105, .105, .064, "#ffdda4", segments=40)
    for j in range(24):
        x = -.45 + ((j*31)%24)*.036
        y = .126 + (j*7%13)*.014
        if x < .09:
            oval(m, x, y, .004, .004, .065, CREAM, segments=5)
    for j, col in enumerate(("#a8746a", "#c89e74", "#456366", "#23454d", "#172e39")):
        def edge(i, base):
            x = .978*(i/32-.5)
            y = .021-.062*j + .077*cos(7*x + j*1.77) + .014*sin(22*x+j*.65)
            return x, -.326 if base else y, -.066-.002*j
        for i in range(32):
            m.face((edge(i,1), edge(i,0), edge(i+1,0), edge(i+1,1)), col, "paper")
    for i in range(6):
        x = -.414 + .046*i
        top = -.023+.046*sin(i*1.921)
        m.face(((x-.023,-.235,-.077), (x,top,-.077), (x+.023,-.235,-.077)), INK, "paper")


PRINTS = {"flowers": flowers, "camera": camera, "moon": moon}
