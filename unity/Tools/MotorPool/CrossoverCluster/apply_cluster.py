"""Apply the crossover cluster edits to a checkout, or print them as a diff.

Every edit replaces one exact anchor, so a moved or already edited source
fails loudly instead of being patched twice. Run against a scratch copy:

    python3 -B unity/Tools/MotorPool/CrossoverCluster/apply_cluster.py --root /tmp/scratch
    python3 -B unity/Tools/MotorPool/CrossoverCluster/apply_cluster.py --check

--check applies the edits to a temporary copy of the touched files and
confirms cluster.diff is the zero-context (git diff -U0) form of the result.
"""
import argparse
import difflib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
COCKPIT = 'unity/Tools/PlayerCar/cockpit.py'
READINGS = 'unity/Assets/PragueDrive/Cabin/CabinReadings.cs'
CABIN = 'unity/Assets/PragueDrive/Cabin/CrossoverCabin.cs'
TEST_COCKPIT = 'unity/Tools/PlayerCar/test_cockpit.py'
TEST_RUNTIME = 'unity/Tools/PlayerCar/test_runtime.py'

GAUGE_OLD = '''    divisions, major = (32, 4) if speed else (35, 5)
    for k in range(divisions + 1):
        f = k / divisions
        large = k % major == 0
        color = RED if (not speed and k >= 30) else INK
        line(frame, MARKING, color, dial_point(f, 53.6), dial_point(f, 47.9 if large else 50.8),
             1.35 if large else .64, -1)
        if large:
            value = k * 5 if speed else k // major
            label(frame, str(value), dial_point(f, 38.6), 8.6, color)
    label(frame, 'KM/H' if speed else 'RPM', (0, -25), 5.0)
    if not speed:
        label(frame, '×1000', (0, -34), 4.6)
'''

GAUGE_NEW = '''    # 0-120 km/h in 5 km/h steps (the crossover tops out at 88 km/h), with a
    # longer tick every 10 and a number every 20. Tach 0-7 ×1000 as before.
    divisions, major = (SPEED_LIMIT // 5, 4) if speed else (35, 5)
    for k in range(divisions + 1):
        f = k / divisions
        large = k % major == 0
        medium = speed and not large and k % 2 == 0
        color = RED if (not speed and k >= 30) else INK
        line(frame, MARKING, color, dial_point(f, 53.6),
             dial_point(f, 47.9 if large else 49.8 if medium else 50.8),
             1.35 if large else .9 if medium else .64, -1)
        if large:
            value = k * 5 if speed else k // major
            label(frame, str(value), dial_point(f, 38.6), 8.6, color)
    # Units move above the hub (the needle passes over them, as over the
    # numbers). The wedge the needle never sweeps holds the telltales, in the
    # part of it the steering rim leaves visible at any wheel angle.
    label(frame, 'KM/H' if speed else 'RPM', (0, 15 if speed else 18), 5.0)
    if not speed:
        label(frame, '×1000', (0, 11), 4.6)


SPEED_LIMIT = 120
# Telltales in each dial's lower wedge, in dial millimetres: part, centre,
# lit colour and shape. Dim copies stay in the fixed cabin batch.
TELLTALES = {
    False: (('telltaleL', (-17, -35.5), '5fe07a', 'left'), ('telltaleBrake', (-4, -30), 'ff5a3c', 'brake')),
    True: (('telltaleLights', (4, -31), '5fe07a', 'lights'), ('telltaleR', (17, -35.5), '5fe07a', 'right')),
}
GEARS = ('R', '1', '2', '3', '4')
GEAR_CENTRE = (0, -22)
DIM_Z, LIT_Z = -.6, -1.4


def fan(frame, swatch, outline, z):
    """A flat convex polygon facing the driver."""
    xy = np.asarray(outline, float)
    points = np.column_stack((xy, np.full(len(xy), z)))
    indices = [i for k in range(1, len(xy) - 1) for i in (0, k, k + 1)]
    frame.add(MARKING, swatch, points, (0, 0, -1), indices)


def symbol(frame, shape, centre, swatch, z):
    """Original monoline telltale symbols about 10 mm across."""
    x, y = centre
    if shape in ('left', 'right'):
        s = -1 if shape == 'left' else 1
        fan(frame, swatch, [(x + s * 5.5, y), (x + s * .5, y + 4.5), (x + s * .5, y - 4.5)], z)
        fan(frame, swatch, [(x - s * 5, y - 1.7), (x + s * .6, y - 1.7), (x + s * .6, y + 1.7), (x - s * 5, y + 1.7)], z)
    elif shape == 'brake':
        ring = [np.array([x, y]) + 5 * np.array([cos(a), sin(a)]) for a in np.linspace(0, tau, 19)]
        for a, b in zip(ring, ring[1:]):
            line(frame, MARKING, swatch, a, b, 1.1, z)
        line(frame, MARKING, swatch, (x, y + 3), (x, y - .4), 1.3, z)
        fan(frame, swatch, [(x - .65, y - 1.7), (x + .65, y - 1.7), (x + .65, y - 3), (x - .65, y - 3)], z)
    else:
        arc = [np.array([x + 1, y]) + 3.6 * np.array([cos(a), sin(a)]) for a in np.linspace(-tau / 4, tau / 4, 10)]
        for a, b in zip(arc, arc[1:]):
            line(frame, MARKING, swatch, a, b, 1.1, z)
        line(frame, MARKING, swatch, (x + 1, y - 3.6), (x + 1, y + 3.6), 1.1, z)
        for dy in (-2.6, 0, 2.6):
            line(frame, MARKING, swatch, (x - .8, y + dy), (x - 5, y + dy - 1), 1.0, z)


def telltales(model, frame, pivot, speed):
    """Dim symbols on the fixed face and lit copies in their own parts."""
    for part, centre, lit, shape in TELLTALES[speed]:
        symbol(frame, shape, centre, '24302b' if lit != 'ff5a3c' else '3a2622', DIM_Z)
        symbol(model.frame(part).at(np.array(pivot) * 1000, x=DIAL_TILT), shape, centre, lit, LIT_Z)
    if speed:
        for gear in GEARS:
            label(model.frame('gear' + gear).at(np.array(pivot) * 1000, x=DIAL_TILT),
                  gear, GEAR_CENTRE, 6.5, 'f2c46a')
'''

LOOP_OLD = '''        gauge(frame.at(np.array(pivot) * 1000, x=DIAL_TILT), speed)
        needle(frame.model, part)
'''
LOOP_NEW = '''        gauge(frame.at(np.array(pivot) * 1000, x=DIAL_TILT), speed)
        telltales(frame.model, frame.at(np.array(pivot) * 1000, x=DIAL_TILT), pivot, speed)
        needle(frame.model, part)
'''

READINGS_EDITS = [
    ('        public readonly float Wheel, Tach, Speed, Oil;\n',
     '        public readonly float Wheel, Tach, Speed, Oil;\n'
     '        // The crossover dial reads 0-120 km/h (Tools/MotorPool/CrossoverCluster).\n'
     '        public readonly float CrossoverSpeed;\n'),
    ('            Speed = Dial(car.Kph, 160f);\n',
     '            Speed = Dial(car.Kph, 160f);\n'
     '            CrossoverSpeed = Dial(car.Kph, 120f);\n'),
]

CABIN_EDITS = [
    ('        readonly Transform wheel, tach, speed;\n',
     '        readonly Transform wheel, tach, speed;\n'
     '        readonly GameObject lampL, lampR, lampBrake, lampLights;\n'
     '        readonly GameObject[] gears = new GameObject[5];\n'
     '        int shownGear = -1;\n'),
    ('            speed = Mount("cabinSpeed", new Vector3(-.29165f, .948f, .837f));\n',
     '            speed = Mount("cabinSpeed", new Vector3(-.29165f, .948f, .837f));\n'
     '            GameObject Lamp(string part)\n'
     '            {\n'
     '                var lamp = Mount(part, Vector3.zero).gameObject;\n'
     '                lamp.SetActive(false);\n'
     '                return lamp;\n'
     '            }\n'
     '            lampL = Lamp("telltaleL");\n'
     '            lampR = Lamp("telltaleR");\n'
     '            lampBrake = Lamp("telltaleBrake");\n'
     '            lampLights = Lamp("telltaleLights");\n'
     '            for (int i = 0; i < gears.Length; i++) gears[i] = Lamp(i == 0 ? "gearR" : "gear" + i);\n'),
    ('            speed.localRotation = Dials * Quaternion.AngleAxis(readings.Speed, Vector3.forward);\n',
     '            speed.localRotation = Dials * Quaternion.AngleAxis(readings.CrossoverSpeed, Vector3.forward);\n'
     '            Show(lampL, readings.Left);\n'
     '            Show(lampR, readings.Right);\n'
     '            Show(lampBrake, readings.Brake);\n'
     '            Show(lampLights, readings.Lights);\n'
     '            int gear = Math.Clamp(readings.Gear, 0, gears.Length - 1);\n'
     '            if (gear != shownGear)\n'
     '            {\n'
     '                if (shownGear >= 0) gears[shownGear].SetActive(false);\n'
     '                gears[gear].SetActive(true);\n'
     '                shownGear = gear;\n'
     '            }\n'
     '        }\n'
     '\n'
     '        static void Show(GameObject lamp, bool on)\n'
     '        {\n'
     '            if (lamp.activeSelf != on) lamp.SetActive(on);\n'),
]

LAMP_PARTS = "{'telltaleL', 'telltaleR', 'telltaleBrake', 'telltaleLights', 'gearR', 'gear1', 'gear2', 'gear3', 'gear4'}"
TEST_COCKPIT_EDITS = [
    ("        cls.new = [b for b in cls.finished if b['part'] == 'cabin' or b['part'] in PIVOTS]\n",
     "        cls.new = [b for b in cls.finished if b['part'] in ('cabin', *PIVOTS, *LAMPS)]\n"),
    ("        self.assertEqual({b['part'] for b in self.new}, {'cabin', *PIVOTS})\n",
     "        self.assertEqual({b['part'] for b in self.new}, {'cabin', *PIVOTS, *LAMPS})\n"),
    ("        baked_exterior = [b for b in self.finished if b['part'] != 'cabin' and b['part'] not in PIVOTS]\n",
     "        baked_exterior = [b for b in self.finished if b['part'] not in ('cabin', *PIVOTS, *LAMPS)]\n"),
    ("        for part, divisions in (('cabinTach', 7), ('cabinSpeed', 8)):\n",
     "        for part, divisions in (('cabinTach', 7), ('cabinSpeed', cp.SPEED_LIMIT // 20)):\n"),
    ("\n\ndef place(batch, angle=0):\n",
     "\nLAMPS = " + LAMP_PARTS + "\n\n\ndef place(batch, angle=0):\n"),
]
TEST_RUNTIME_EDITS = [
    ("        fixed = {'body', 'driver', 'shadow', 'cabin', 'cabinWheel', 'cabinSpeed', 'cabinTach'}\n",
     "        fixed = {'body', 'driver', 'shadow', 'cabin', 'cabinWheel', 'cabinSpeed', 'cabinTach'}\n"
     "        fixed |= " + LAMP_PARTS + "\n"),
]

EDITS = {
    COCKPIT: [(GAUGE_OLD, GAUGE_NEW), (LOOP_OLD, LOOP_NEW)],
    READINGS: READINGS_EDITS,
    CABIN: CABIN_EDITS,
    TEST_COCKPIT: TEST_COCKPIT_EDITS,
    TEST_RUNTIME: TEST_RUNTIME_EDITS,
}


def edited(path, text):
    for old, new in EDITS[path]:
        if text.count(old) != 1:
            raise SystemExit(f'{path}: anchor not found exactly once: {old.splitlines()[0]!r}')
        text = text.replace(old, new)
    return text


def apply(root):
    root = Path(root)
    for path in EDITS:
        target = root / path
        target.write_text(edited(path, target.read_text(encoding='utf8')), encoding='utf8')


def zero_context_diff(base):
    """git diff -U0 of base against a temporary edited copy."""
    with tempfile.TemporaryDirectory() as folder:
        scratch = Path(folder)
        for path in EDITS:
            (scratch / 'a' / path).parent.mkdir(parents=True, exist_ok=True)
            (scratch / 'b' / path).parent.mkdir(parents=True, exist_ok=True)
            source = (Path(base) / path).read_text(encoding='utf8')
            (scratch / 'a' / path).write_text(source, encoding='utf8')
            (scratch / 'b' / path).write_text(edited(path, source), encoding='utf8')
        out = subprocess.run(['git', 'diff', '--no-index', '-U0', '--no-color', 'a', 'b'],
                             cwd=scratch, capture_output=True, text=True).stdout
    return out.replace('a/a/', 'a/').replace('b/b/', 'b/')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', help='checkout to edit in place (use a scratch copy)')
    parser.add_argument('--check', action='store_true', help='confirm cluster.diff is current')
    args = parser.parse_args()
    diff = zero_context_diff(REPO)
    if args.root:
        apply(args.root)
        print('Applied cluster edits to', args.root)
    elif args.check:
        stored = (HERE / 'cluster.diff').read_text(encoding='utf8')
        if stored != diff:
            sys.exit('cluster.diff is stale. Run apply_cluster.py with no arguments.')
        print('cluster.diff is current')
    else:
        (HERE / 'cluster.diff').write_text(diff, encoding='utf8')
        print('Wrote cluster.diff')


if __name__ == '__main__':
    main()
