"""Radlice Redline — original 120 BPM funk arrangement for Valka Radio.

A 48-bar live band score for the street races in Grand Theft Valka.
Regenerate the bundled stereo recording with Python, NumPy, SciPy and ffmpeg
with libmp3lame. No samples, soundfonts or network services are used.

Each row starts with a chord. For the lead and bass, 3F5:2 means start at
the fourth sixteenth (counting from zero), play F5 for two sixteenths.
Short notes occupy a single slot. '+' accents a note, '/' scoops into a
note, '-' drops off the end, and x is the bass player's muted string.
"""
import math
import random
import re

import numpy as np
from scipy import signal

from score_session import RATE, TAU, export, filtered, hz, midi, smooth

# The Cm9 bridge quotes the opening leap from Silver on the Vltava.
# D-F-G is both the start of the main hook and the victory call in the duel.
# Leave air between the three brass lines and the replies from the rhythm team.
SCORE = """
Gm9   0D5:2 3F5 5G5:4+
Gm9   7D5 10C5 12Bb4:2-
C9    4G4 6Bb4 7C5:4+
D7#9  0A4:2 5C5 7D5:3- 13F#4 14A4 15C5

Gm9   0D5:2 3F5 5G5:4+ 10D5 11C5 13Bb4:2
Gm9   1G4:2 4Bb4:2 7C5 8D5:4/ 14F5
C9    0E5:3+ 4C5:2 7G4 10Bb4 13C5:2
D7#9  0A4:3 7C5:2 10F#5 12D5:3-
Gm9   0D5:2 3F5 5G5:4+ 10A5 12G5 14F5
Bb13  0D5:4 7F5 10D5 11C5 13Bb4:2
EbM9  0G4 3Bb4 5D5:2 7G5:3/ 11F5 13D5 14Bb4
D7#9  0C5:3+ 4Eb5 6D5 7C5:2 11A4:2-

BbM9  0F4:3 4G4 6Bb4:5/ 12D5:2 14C5
Cm9   0G4:6 7F4 8G4 10C5:4 15G4
Dm7   0A4:2 3C5 5D5:5 11F5 13D5 15C5
G7#9  0B4:5/ 7D5 8F5:3 12D5:2
Cm9   0G4:2 2Eb5:6/ 8D5:2 10C5:4-
F13   0A4:2 3C5:4 8F5:3/ 11Eb5 13D5:2
EbM9  0Bb4:2 3D5 5G5:6+ 12F5 13D5 15C5
D7#9  0A4:3 5C5 7F#5 9D5:2- 14D4 15G4

Gm9   0D5:2 3F5 5G5:4+ 10D5 11C5 13Bb4:2
Gm9   1G4 4Bb4 6C5 7Db5 8D5:2 11F5 14D5
C9    0E5:4+ 7C5:2 11G4 13Bb4
D7#9  0A4 3C5 5D5:2 8F5 10F#5 13A5:2-
Gm9   0D5:2 3F5 5G5:4+ 10A5 12G5 14F5
Bb13  0D5:4 7Ab4:2 10G4 11Bb4 13D5
EbM9  0G5:4/ 6F5 7D5:2 10Bb4 12C5 14D5
D7#9  0F5:2 3D5 5C5 7A4:2 10D4:2-

Gm9
Gm9   11G4 12Bb4 14D5 15F5
C9    0G5:3/ 3E5 5C5 7Bb4 8C5:4 13E5 14G5
D7#9  0F5 1F#5:2 3D5:2 5C5 7A4:2 9F#4:3 12A4 13C5 15D5
Gm9   0G5:4+ 4D5 5F5:2 7G5 8Bb5:3- 12G5:2 14D5
Bb13  0C5 1Bb4:2 3G4:2 5F4:2 7D4:2 10F4 11G4 12Ab4:2 14Bb4 15C5
EbM9  0D5:4 4F5 5G5:2 7A5 8G5:2 10D5 12F5:2
D7#9  0F#5:2/ 3D5 5A4 6C5 7D5:4- 13G4 15A4

Gm9   0D5:2 3F5 5G5:4+ 10D5 11C5 13Bb4:2
Gm9   1G4:2 4Bb4:2 7C5 8D5:4/ 14F5
C9    0E5:3+ 4C5:2 7G4 9Bb4 11D5 13C5:2
D7#9  0A4:2 6A4 8C5:2 11F#5 13D5:2-
Gm9   0D5:2 3F5 5G5:2 8Bb5:2+ 11A5 12G5 14F5
Bb13  0D5:4 7F5 10D5 11C5 13Bb4:2
EbM9  0G4 3Bb4 5D5:2 7G5:3/ 11F5 13D5 14Bb4
D7#9  0C5:3+ 4Eb5 6D5 7C5:2 11A4:2-

Gm9   0D5:2 3F5 5G5:4+ 10D5 11C5 13Bb4
C9    0E5:3 6D5 7C5:2 10Bb4 12G4:2-
D7#9  0D5 3F5 5F#5:2 8A5:2+ 11F#5 13D5
Gm6   0G4:2 3Bb4 5D5:2 8G5:7-
"""
BARS = [line.split(maxsplit=1) for line in SCORE.splitlines() if line.strip()]
assert len(BARS) == 48

# Four-note voicings / anchor tones from the brass section.
CHORDS = {
    'Gm9':  ('Bb3 D4 F4 A4',  'G Bb D F'),
    'Gm6':  ('Bb3 D4 E4 A4',  'G Bb D E'),
    'C9':   ('Bb3 D4 E4 G4',  'C E G Bb'),
    'D7#9': ('F#3 C4 F4 A4',  'D F# A C'),
    'Bb13': ('Ab3 C4 D4 G4',  'Bb D F Ab'),
    'EbM9': ('G3 Bb3 D4 F4',  'Eb G Bb D'),
    'BbM9': ('A3 C4 D4 F4',   'Bb D F A'),
    'Cm9':  ('Eb3 Bb3 D4 G4', 'C Eb G Bb'),
    'Dm7':  ('F3 A3 C4 F4',   'D F A C'),
    'G7#9': ('B3 D4 F4 Bb4',  'G B D F'),
    'F13':  ('A3 D4 Eb4 G4',  'F A C Eb'),
}

# Two turns around the same rising pickup. Keep the low G short and let
# the syncopation go right through the last beat into the next downbeat.
BASS = {
    'Gm9': (
        '0G1:2 2x 3G2 5F2 7D2:2 10G1 11Bb1 13C2 14C#2 15D2',
        '0G1:3 3x 4D2 6F2 7G2:2 10D2 12F2 14C2 15Bb1',
        '0G1:2 2x 3G2 5F2 7D2:2 10Bb1 12C2 13D2 15A1',
        '0G1:3 4Bb1 6D2 7F2:2 9G2 11D2:2 14E2 15F2',
    ),
    'C9':   ('0C2:2 3C3 5Bb2 7G2:2 9x 10C2 12E2 14F2 15F#2',),
    'D7#9': ('0D2:2 3A1 5C2 7D2:2 10F2 11F#2 13A2 14D2 15F#1',
             '0D2:3 4x 5F#2 7A2:2 10D2 12C2 14A1 15F#1'),
    'Bb13': ('0Bb1:3 4F2 6Ab2 7Bb2:2 10Ab2 12G2 14F2 15D2',),
    'EbM9': ('0Eb2:2 3Bb1 5D2 6Eb2 8G2:2 11Bb2 13G2 15Eb2',),
    'BbM9': ('0Bb1:3 3x 5D2 7F2:2 10A2 12Bb2 14D2 15B1',),
    'Cm9':  ('0C2:2 3G1 5Bb1 7C2:2 10Eb2 12G2 14Eb2 15C2',),
    'Dm7':  ('0D2:3 4F2 6A2 7C3:2 10A2 12F2 14D2 15C2',),
    'G7#9': ('0G1:3 4D2 6F2 7G2:2 11Bb1 12B1 14D2 15B1',),
    'F13':  ('0F1:3 4C2 6Eb2 7F2:2 10C2 12Eb2 14F2 15E2',),
    'Gm6':  ('0G1:2 3Bb1 5D2:2 8G1:7',),
}
# Short, close voicings answering the soloists in the middle eight.
ANSWERS = {
    12: '10D5 13F5', 13: '3Eb5 5D5', 14: '0F5 3A5', 15: '5G5 7F5',
    16: '10Eb5 13G5', 17: '4F5 6Eb5', 18: '0G5:2 3F5', 19: '5C5 7F#5 9D5:2-',
    30: '6G4 8Bb4', 31: '8F#4 11C5', 32: '3D5 6Bb4',
    33: '3Bb4 7D5', 34: '7Eb5:2 11D5', 35: '0D5 3F#5 7A5:3-',
}

TOKEN = re.compile(r'(\d+)([A-G][#b]?\d|x)(?::(\d+))?([+/-]?)')


def line(text):
    for word in text.split():
        slot, note, length, tag = TOKEN.fullmatch(word).groups()
        yield int(slot), None if note == 'x' else midi(note), int(length or 1), tag


class Session:
    def __init__(self, bars=48):
        self.bars = bars
        self.length = (2 * bars + 2) * RATE
        self.stems = {}
        self.seed(0)

    def seed(self, offset):
        self.r = random.Random(1976 + offset)
        self.gen = np.random.default_rng(8149 + offset)

    def add(self, stem, start, wave, level, pan):
        if stem not in self.stems:
            self.stems[stem] = np.zeros((self.length,2), np.float32)
        i = round(start * RATE)
        n = min(len(wave), self.length-i)
        if i < 0 or n <= 0:
            return
        angle = math.pi / 4 * (1 + pan)
        y = level * wave[:n]
        self.stems[stem][i:i+n,0] += y * math.cos(angle)
        self.stems[stem][i:i+n,1] += y * math.sin(angle)

    def timing(self, bar, slot, pocket=0, drift=.004):
        # The snare sits a few milliseconds behind the bass. The hats
        # and guitar pull the off-sixteenths forward into the next beat.
        position = bar + slot/16
        rubato = .014 * math.sin(TAU*position / 4) + .008 * math.sin(TAU*position / 8)
        swing = .017 if slot % 2 else 0
        return .073 + position*2 + swing + rubato + pocket + self.r.uniform(-drift,drift)

    def air(self, t, low, high):
        return filtered(self.gen.normal(0,1,len(t)), [low,high], 'bandpass')

    def bass_note(self, bar, slot, pitch, slots):
        when = self.timing(bar, slot, pocket=.002)
        muted = pitch is None
        duration = self.r.uniform(.672, .915) if slots==1 else self.r.uniform(.87,1.017)
        length = .045 if muted else slots*.125*duration
        t = np.arange(round(RATE * (length+.131))) / RATE
        root = 69 if muted else hz(pitch)
        # One slightly sharp cycle as the string pulls away from the fret,
        # then a round, full fundamental through a mildly overdriven DI.
        p = TAU*root*t + .126*(1-np.exp(-53*t))
        p += .043*np.sin(29*t) * smooth(t/.1)
        p -= .18*smooth((t-length+.029)/.062)
        if not muted and slot in (3,7,13) and bar%3==0:
            p += TAU*root*.12*.041*(np.exp(-t/.041)-1)
        finger = self.r.uniform(.147,.191)
        y = np.zeros(len(t))
        for mode in range(1,24):
            pickup = math.sin(math.pi * mode * .19)
            energy = pickup * math.sin(math.pi * mode * finger) * 2.71 / mode**1.31
            if mode == 1:
                energy *= 1.46
            energy *= self.r.uniform(.93,1.08)
            harmonic = mode * p * (1 + (mode*mode-1)*.000062)
            y += energy * np.sin(harmonic) * np.exp(-t*(1.12 + mode*.29 + .054*mode*mode))
        y += self.air(t,1300,5200) * (.87 if muted else .51) * np.exp(-118*t)
        y += np.sin(TAU*1490*t) * .127*np.exp(-157*t)
        y += .108 * self.air(t,600,3000) * np.exp(-79*np.abs(t-length))
        if muted:
            y *= .39*np.exp(-41*t)
        else:
            y *= .69+.31*smooth(t/.011)
        y *= smooth(t/.00161) * smooth((length+.064-t)/.097)
        y = .62*(np.tanh(1.21*y+.113)-.1125) + .34*y
        energy = (1.16 if slot in (0,8) else .979) * self.r.uniform(.88,1.091)
        self.add('bass',when,y,energy,.012)

    def bass(self):
        self.seed(1)
        for bar in range(self.bars):
            chord = BARS[bar][0]
            riffs = BASS[chord]
            riff = riffs[bar % len(riffs)]
            if bar in (28,36):
                riff = '0G1:2 2x 3G2 5F2 7D2:2 10G1 11D2 12F2 14G2'
            elif bar == 21:
                riff = '0G1:3 4D2:2 6F2 7G2:2 10D2:2 12G1 13A1 14Bb1 15B1'
            elif bar == 27:
                riff = '0D2:2 3A1 5C2 7D2:2 10F#2:2'
            elif bar in (3,19,35,46):
                riff = '0D2:3 4x 5F#2 7A2:2 10D2'
            elif bar == 43:
                riff = '0D2:2 3A1 5C2 7D2:2 10F2 11F#2 13A2'
            for slot, note, length, _ in line(riff):
                self.bass_note(bar,slot,note,length)

    def drum_head(self, kind, pitch):
        n = .51 if kind != 'floor' else .74
        t = np.arange(round(n*RATE)) / RATE
        f = pitch * {'kick':57, 'snare':187, 'high':168, 'mid':135, 'floor':101}[kind]
        if kind == 'kick':
            p = TAU*f*t + 8.1*(1-np.exp(-63*t)) + 2.75*(1-np.exp(-21*t))
            y = np.sin(p)*np.exp(-13.8*t)
            y += .31*np.sin(2.23*p)*np.exp(-31*t)
            y += .23*np.sin(3.43*p)*np.exp(-47*t)
            y += .89*self.air(t,1050,3900)*np.exp(-234*t)
            y += .36*self.air(t,250,1340)*np.exp(-71*t)
            y = 1.1*np.tanh(1.16*y)
        else:
            # Coupled membranes. Give each mode its own decay constant
            # and let the tuning settle in the first few milliseconds.
            snare = kind=='snare'
            p = TAU*f*t + (1-np.exp(-89*t)) * (2.1 if snare else 4.77)
            y = np.zeros(len(t))
            for ratio, level, decay in [(1,.81,19), (1.65,.36,24), (2.47,.31,28), (3.4,.33,34),
                                       (4.11,.26,46), (5.45,.19,73), (7.19,.15,82)]:
                phase = p * ratio * self.r.uniform(.983,1.017)
                ring = decay * (1 if snare else .62) * self.r.uniform(.89,1.12)
                y += level * np.sin(phase+self.r.uniform(-1.3,1.3)) * np.exp(-t*ring)
            y += .86*self.air(t,1400,7800)*np.exp(-182*t)
            if snare:
                wire = self.air(t,980,11000)
                y += wire * (.731*np.exp(-24*t)+.361*np.exp(-17*t)) * (1+.12*np.sin(7.43*p))
                y += .52*self.air(t,540,2910)*np.exp(-17*t)
                y += .53*np.sin(1.38*p) * np.exp(-26*t)
            else:
                y += .314*self.air(t,316,3400)*np.exp(-24*t)
            y = np.tanh(.94*y)
        return y * smooth(t/.00084) * smooth((t[-1]-t)/.039)

    def cymbal(self, kind):
        # The ride and hats share the familiar broad bands of bronze, but
        # their inharmonic modes and lengths vary between strokes.
        duration = dict(hat=.16,open=.45,ride=1.36,crash=2.31,jingle=.182)[kind]
        t = np.arange(round(duration*RATE)) / RATE
        decay = dict(hat=51,open=13,ride=4.2,crash=2.7,jingle=32)[kind]
        low = 1790 if kind in ('ride','crash') else 4210
        y = .82*self.air(t,low,14700) + .33*self.air(t,6360,11000)
        ring = np.zeros(len(t))
        for i in range(32):
            pitch = self.r.uniform(low*.62,12000)
            phase = TAU*pitch*t + self.r.uniform(0,6)
            strength = min(1,pitch/4200) * self.r.uniform(.057,.134)
            ring += strength * np.sin(phase) * np.exp(-t*self.r.uniform(.31, .76)*decay)
        y = y * np.exp(-decay*t) + ring
        if kind == 'ride':
            y += .46*np.sin(TAU*1546*t) * np.exp(-11*t)
        if kind == 'jingle':
            y *= (1+.38*np.sin(442*t))
        return y * smooth(t/(.011 if kind=='crash' else .00096)) * smooth((duration-t)/min(.14,duration*.32))

    def drums(self):
        self.seed(2)
        kit = {}
        for drum in ('kick','snare','high','mid','floor'):
            kit[drum] = [self.drum_head(drum,1+pitch) for pitch in (-.032,.021,.006,.003)]
        for drum in ('hat','open','ride','crash','jingle'):
            kit[drum] = [self.cymbal(drum) for _ in range(4)]

        # Locations from the front row, in the same room as the band.
        channels = {
            'kick':('kick',0,.001), 'snare':('snare',-.092,.016),
            'high':('tom',-.26,.006), 'mid':('tom',.14,.005), 'floor':('tom',.47,.009),
            'hat':('hat',-.43,.001), 'open':('hat',-.43,.002), 'ride':('hat',.54,.006),
            'crash':('metal',.37,-.008), 'jingle':('metal',.65,.014),
        }

        def hit(kind, slot, level):
            stem,pan,pocket = channels[kind]
            when = self.timing(bar,slot,pocket,.0037)
            y = self.r.choice(kit[kind])
            dynamics = .83 if 12<=bar<18 or 28<=bar<31 else 1
            self.add(stem, when, y, level*dynamics*self.r.uniform(.864,1.087),pan)

        for bar in range(self.bars):
            fill = bar in (3,11,19,27,35,43,46)
            bridge = 12 <= bar < 20
            if bar in (4,12,20,30,36,44,47):
                hit('crash',0,.23 if bar != 30 else .161)
            if bar == 47:
                for slot in (0,3,5,8):
                    hit('kick',slot,1)
                    hit('snare',slot,.69)
                hit('crash',8,.274)
                break
            kicks = [[0,3,7,10], [0,6,8,11,15], [0,3,7,10,14], [0,5,7,10,15]][bar%4]
            if bridge:
                kicks = [0,6,8,13] if bar%2==0 else [0,3,7,9,14]
            if bar == 28:
                kicks = [0,7,12]
            for slot in kicks:
                if not (fill and slot >= 11):
                    hit('kick',slot,1.19 if slot in (0,8) else .816)
            hit('snare',4,.907 if bar%2 else .968)
            if not fill:
                hit('snare',12,1.02)
                if bar%2 == 0:
                    hit('snare',9,.184)
                if bar%3 == 1:
                    hit('snare',14,.17)
                    hit('snare',15,.21)
            else:
                hit('snare',10,.35)
                if bar in (3,19,35,46):
                    hit('snare',11,.431)
                hit('snare',12,.92)
                if bar in (3,46):
                    for step,drum in enumerate(('high','mid','floor')):
                        hit(drum,13+step,.69+.073*step)
                elif bar in (19,35):
                    hit('high',12.83,.711)
                    hit('mid',14,.75)
                    hit('floor',15,.863)
                elif bar != 27:
                    hit('floor',14,.64)
                    hit('snare',15,.57)
            for k in range(0,12 if fill else 16,2):
                if bridge:
                    hit('ride', k, .078 if k%4 else .139)
                    if k in (4,12):
                        hit('hat',k,.133)
                elif k == 14 and bar%2:
                    hit('open',k,.174)
                else:
                    hit('hat',k,.212 if k%4 else .159)
                if k in ((2,10) if bar%2 else (0,6,12)):
                    hit('hat',k+1,.084)
                if 20 <= bar < 27 or 36 <= bar < 46:
                    hit('jingle',k,.209 if k in (4,12) else .074)
                    if k in (2,10):
                        hit('jingle',k+1,.083)

    def comp(self, bar, slot, voice, notes, length, level, up=False, scratch=False):
        clav, soft = voice == 'clav', voice == 'piano'
        on = self.timing(bar,slot,.011 if clav else -.003,.006)
        width = .0026 if clav else (.008 if soft else .00652)
        duration = length*.125
        extra = .34 if soft else .087
        t = np.arange(round((duration+extra)*RATE)) / RATE
        chord = np.zeros(len(t))
        for i,note in enumerate(reversed(notes) if up else notes):
            f = hz(note) * self.r.uniform(.997,1.003)
            lag = max(0, i*width + self.r.uniform(-.002,.002))
            u = np.maximum(0,t-lag)
            p = TAU*f*u
            if soft:
                # The electric piano is only in the bridge.
                y = np.sin(p+.72*np.sin(3.018*p)*np.exp(-7*u))
                y += .15*np.sin(2.003*p) + .21*np.sin(.997*p)
                y *= .64*np.exp(-1.88*u) * (1+.126*np.sin(TAU*5.31*u))
            else:
                p += .36*(1-np.exp(-65*u))
                if scratch:
                    p *= self.r.uniform(.76,1.34)
                y = np.zeros(len(u))
                pick = self.r.uniform(.076,.124)
                for k in range(1,16):
                    pickup = math.sin(math.pi*k*(.19 if clav else .132))
                    mode = k*p*(1+(k*k-1)*.000067)
                    weight = math.sin(k*math.pi*pick)*pickup / k**.94
                    y += weight*np.sin(mode) * np.exp(-u*(2.34+.42*k+.073*k*k))
                y += (.48 if clav else .918)*self.air(t,1410,6810)*np.exp(-81*u)
                if scratch:
                    y = (.37*y+.68*self.air(t,640,4700)) * np.exp(-36*u)
                y *= 1.21
            chord += self.r.uniform(.89,1.1) * y * smooth(u/.00135)
        if not soft:
            # Envelope-controlled filter. Two resonances open together
            # as the pick crosses the last strings of the chord.
            pedal = .5 + .5*math.sin(1.51*bar + slot*.38)
            frequency = (633 + 1282*pedal) * (.61 if clav else 1)
            def wah(f):
                b,a = signal.iirpeak(f,2.77,fs=RATE)
                return signal.lfilter(b,a,chord)
            opening = smooth(t/.047) * np.exp(-3.2*t)
            formant = wah(frequency)* (1-opening) + wah(frequency*1.69)*opening
            chord = np.tanh(.83*(chord*.68 + formant*1.74))
            if not clav:
                chord += self.air(t,1910,7200)*.51*np.exp(-61*t)
            chord = filtered(chord,[142,6510],'bandpass')
            chord += .094*self.air(t,700,3900)*np.exp(-123*np.abs(t-duration))
        chord *= smooth((duration + extra*.86 - t) / (extra+.018))
        self.add(voice,on,chord,level,dict(guitar=-.51,clav=.466,piano=.26)[voice])

    def keys(self):
        self.seed(3)
        guitar = [
            [2,-3,6,9,-11,14], [1,3,-4,-7,8,11,-12,14], [2,5,-6,9,10,-13], [2,-3,6,9,-10,14],
        ]
        for bar in range(self.bars):
            chord = BARS[bar][0]
            pitches = [midi(note) for note in CHORDS[chord][0].split()]
            strings = sorted(n if n>54 else n+12 for n in pitches)
            bridge = 12 <= bar < 20
            if bar == 47:
                for slot in (0,3,5,8):
                    self.comp(bar,slot,'guitar',strings,4.2 if slot==8 else .68,1)
                    self.comp(bar,slot,'clav',pitches,3 if slot==8 else .72,.91)
                break
            for event in guitar[bar%4]:
                slot = abs(event)
                if (bar == 0 and slot<8) or (bar==28 and slot<12):
                    continue
                if bar in (3,19,27,35,46) and slot>9:
                    continue
                up = bool(slot%2)
                level = .765 if event>0 else .847
                duration = self.r.uniform(.35,.691) if event>0 else .42
                if bridge and up:
                    continue
                self.comp(bar,slot,'guitar',strings,duration,level,up,event<0)
            if bridge:
                for slot in ((0,10) if bar%2==0 else (3,8)):
                    self.comp(bar,slot,'piano',pitches,5.5,.71)
            elif bar in (28,29):
                for slot,note,duration,_ in line([
                    '0G3:2 3Bb3 5D4 6F4 7G4:2 10D4 12Bb3 15G3',
                    '0Bb3 2C4 3D4:2 6F4 7G4 9D4 10Db4 12C4:2 15G3',
                ][bar-28]):
                    self.comp(bar,slot,'clav',[note],duration*.84,1.31)
            elif bar >= 2 and bar not in (3,46):
                for i,slot in enumerate([(0,5,11), (0,6,10), (3,7,12), (0,7)][bar%4]):
                    shape = pitches[1:] if i else pitches[:3]
                    self.comp(bar,slot,'clav',shape,1.32 if i==0 else .78,.67+.04*i)

    def horn(self, name, bar, slot, pitch, slots, tag, level, pan, previous=None, joined=False):
        # The first trumpet anticipates a hair. The second and the reeds
        # follow, taking a little longer to release the note on the cutoff.
        pocket = dict(trumpet=-.008, second=.006, alto=.003, tenor=.004, bone=.012, solo=.008)[name]
        when = self.timing(bar,slot,pocket,.009)
        solo = name == 'solo'
        reed = name in ('tenor','alto','solo')
        bone = name == 'bone'
        held = slots >= 2
        duration = .125*slots
        extension = self.r.uniform(.82,.973) if held or solo else self.r.uniform(.53,.789)
        duration *= 1.017 if joined else extension * (1.035 if name in ('solo','trumpet') else .974)
        t = np.arange(round((duration+.142)*RATE))/RATE
        attack = self.r.uniform(.024,.052) if held else self.r.uniform(.014,.029)
        release = self.r.uniform(.046,.085) * (1.06 if reed else 1)
        if previous is not None:
            attack = .011
        if joined:
            release = .029
        env = smooth(t/attack) * smooth((duration+release-t)/(release+.025))
        shimmer = np.sin(TAU*self.r.uniform(4.9,6.6)*t + self.r.uniform(-3,3) + .22*np.sin(29*t))
        accent = {'+':1.16,'/':1.08,'-':1.05,'':1}[tag] * self.r.uniform(.858,1.121)
        # Breath pressure wanders independently of the player's vibrato.
        def drift(period):
            grid = np.arange(0,t[-1]+period,period)
            return np.interp(t,grid,self.gen.normal(0,1,len(grid)))
        breath = drift(.029)
        vibrato = shimmer * self.r.uniform(16,31) * smooth(t/.114)
        pitch_noise = 5.3 * drift(.0087) + 6.2 * drift(.041) + 2.1 * np.sin(t*47)
        cents = self.r.uniform(-8,8) + vibrato + pitch_noise - 7*(name=='second')
        bend = self.r.uniform(161,230) if tag=='/' else self.r.uniform(28,97)
        if self.r.random() < .17 and tag != '/':
            bend *= -.63
        cents -= bend*np.exp(-t*(25 if tag=='/' else self.r.uniform(39,71)))
        if previous is not None and tag!='/':
            cents += (previous-pitch)*76*(1-smooth(t/.054))
        if solo:
            cents += .86*vibrato + 7.76*drift(.055)
        fall = self.r.uniform(307,751) if tag=='-' else self.r.uniform(18,89)
        if not joined:
            cents -= fall * smooth((t-duration+.033)/(release+.033))
        f = hz(pitch)
        p = np.cumsum((f*TAU/RATE)*np.exp2(cents/1200))
        pressure = (1+.051*shimmer+.045*breath) * (1+.197*np.exp(-t*17))
        pressure *= .796+.248*np.sin(np.pi * np.minimum(1,t/duration))
        pressure *= 1 - .076*smooth(t/.133)
        # Frequency response of the bore and the upper harmonics that
        # come into focus as the tongue releases against the mouthpiece.
        if reed:
            spectrum = [.96,.61,.55,.46,.32,.22,.18,.171,.121,.093,.087,.055,.057,.038,.029,.019]
            formants = [(519,216,.66),(1180,397,.41),(2162,500,.43)]
        elif bone:
            spectrum = [.81,.68,.54,.47,.39,.35,.315,.237,.217,.208,.151,.112,.096,.071,.039,.036]
            formants = [(476,201,.83),(1378,275,.89)]
        else:
            spectrum = [.86,.69,.59,.46,.38,.37,.28,.261,.163,.149,.138,.089,.081,.057,.046,.032]
            formants = [(1190,368,.63),(2320,626,.69)]
        bright = smooth(t/(attack*1.51)) * pressure * self.r.uniform(.89,1.14) * accent
        bright *= smooth((duration+.038-t)/.073)
        if name=='second':
            bright *= .76
        if solo:
            bright *= .84 + .14*np.sin(14*t + self.r.random())
        body, edge, air = np.zeros((3,len(t)))
        for k,energy in enumerate(spectrum,1):
            partial = f*k
            if partial>12100:
                break
            power = 1+sum(a*math.exp(-((partial-mid)/width)**2) for mid,width,a in formants)
            power *= min(1,(4140/partial)**2) * self.r.uniform(.84,1.162)
            shift = (.096 if reed else -.211)*k + self.r.uniform(-.38,.38)
            shift += .54*sum(math.atan((partial-mid)/width) for mid,width,a in formants)
            tone = energy * power * np.sin(k*p+shift+.039*k*breath)
            if k==1 or (k==2 and bone):
                body += tone
            elif k<=4:
                edge += tone
            else:
                air += tone
        y = body + (.41+.6*bright)*edge + bright**1.68*air
        y += self.air(t,1250,6900)*(.117 if reed else .077)
        y += .974*self.air(t,f*.89,f*1.16)
        y += (.219 if reed else .131)*self.air(t,1450,3170) * (1+.71*bright)
        y = (.169*y + .55*np.tanh(.471*y)) * pressure * env
        tongue = (.19 if previous else .342)*self.air(t,660,4500)*np.exp(-81*t)*smooth(t/.003)
        y += tongue + .061*self.air(t,610,3800)*np.exp(-98*np.abs(t-duration))
        if solo:
            y += self.air(t,1100,4700) * np.exp(-33*t) * .143 * smooth(t/.005)
        self.add(name,when,y,level*accent,pan)

    def brass(self):
        self.seed(4)
        for bar in range(self.bars):
            chord, *notes = BARS[bar]
            bridge = 12 <= bar < 20
            solo = 28 <= bar < 36
            if bridge or solo:
                if notes:
                    phrase = list(line(notes[0]))
                    previous = None
                    for i,(slot,note,duration,tag) in enumerate(phrase):
                        # Let the player carry a breath across neighboring
                        # notes instead of tonguing every quick sixteenth.
                        joined = (i+1<len(phrase) and slot+duration == phrase[i+1][0]
                                  and abs(phrase[i+1][1]-note)<=4 and tag!='-')
                        pitch = note-(12 if solo else 0)
                        self.horn('solo',bar,slot,pitch,duration,tag,1.08,.099,previous,joined)
                        previous = pitch if joined else None
                lead = ANSWERS.get(bar,'')
            else:
                lead = notes[0]
            pitches = {midi(k+'4')%12 for k in CHORDS[chord][1].split()}
            for slot,note,duration,tag in line(lead):
                under = [n for n in range(note-3,note-26,-1) if n%12 in pitches]
                weight = .55 if bridge or solo else 1
                accent = slot in (0,7,8,13) or duration>1 or tag=='+'
                if bar not in (1,9,21,25):
                    self.horn('trumpet',bar,slot,note,duration,tag,.81*weight,-.111)
                else:
                    self.horn('solo',bar,slot,note-12,duration,tag,.91,-.12)
                if (accent or bar>=36) and weight==1 and bar not in (1,9,21,25):
                    self.horn('second',bar,slot,note,duration,tag,.436*weight,.176)
                self.horn('tenor',bar,slot,note-12,duration,tag,.726*weight,.32)
                if accent or bar>=36:
                    self.horn('alto',bar,slot,under[0],duration,tag,.569*weight,-.467)
                if accent:
                    low = next(n for n in under if n<=note-15)
                    self.horn('bone',bar,slot,low,duration,tag,.693*weight,.471)


def space(send, plate=False):
    # Early room reflections for the rhythm section, a second denser and
    # slightly brighter plate return for the brass and the snare accents.
    rand = np.random.default_rng(591 if plate else 231)
    time = np.arange(round(RATE * (2.27 if plate else 1.18))) / RATE
    wet = np.empty_like(send)
    for channel in (0,1):
        scatter = rand.normal(0,1,len(time))
        early = [.008,.015,.029,.045] if not channel else [.011,.019,.033,.052]
        if plate:
            ir = filtered(scatter,[210,6900],'bandpass') * np.exp(-5.3*time)
            ir += filtered(scatter,[475,2950],'bandpass') * .55*np.exp(-3.1*time)
            ir *= smooth((time-.026)/.037)
            ir *= .606/np.linalg.norm(ir)
        else:
            ir = filtered(scatter,[130,5350],'bandpass') * np.exp(-8.1*time)
            ir *= smooth((time-.014)/.016)
            ir *= .42/np.linalg.norm(ir)
            for s, amp in zip(early,[.44,-.37,.28,-.176]):
                ir[round(s*RATE)] += amp
        direct = .62*send[:,channel]+.38*send[:,1-channel]
        wet[:,channel] = signal.oaconvolve(direct, ir)[:len(direct)]
    return filtered(wet,[174,7580],'bandpass')


# Gain, room send, plate send, low and high cut (Hz).
MIX = {
    'bass':    (.399,.163,0,34,4170),
    'kick':    (.774,.144,0,34,4620),
    'snare':   (.951,.574,.437,104,7410),
    'hat':     (1.23,.413,0,1120,11320),
    'metal':   (1.36,.41,.13,620,11470),
    'tom':     (.974,.511,.24,72,6860),
    'guitar':  (.514,.475,.133,151,6590),
    'clav':    (.416,.361,.08,128,6310),
    'piano':   (.284,.326,.168,98,7200),
    'trumpet': (.579,.427,.532,221,7130),
    'second':  (.52,.443,.461,259,6410),
    'tenor':   (.533,.432,.419,131,5020),
    'alto':    (.473,.447,.483,152,6400),
    'bone':    (.538,.511,.251,78,4660),
    'solo':    (.593,.463,.562,101,5670),
}


def mix(stems):
    tape = np.zeros_like(stems['bass'])
    room, plate = np.zeros_like(tape),np.zeros_like(tape)
    for name, dry in stems.items():
        level, room_send, plate_send, lowcut, highcut = MIX[name]
        y = filtered(dry,[lowcut,highcut],'bandpass') * level
        if name == 'bass':
            # Leave a little space under the kick drum.
            foot = filtered(abs(stems['kick'][:,0]),8)
            y *= 1 - .41*np.clip(foot[:,None],0,.56)
        tape += y
        if room_send:
            room += y*room_send
        if plate_send:
            plate += y*plate_send
    tape += space(room)
    tape += space(plate,True)
    # Centre the bottom end as on a stereo 45 and soften the busiest hits.
    low = filtered((tape[:,0]-tape[:,1])*.5,121)
    tape[:,0] -= low
    tape[:,1] += low
    tape = filtered(tape,[31,14500],'bandpass')
    block = RATE//100
    rms = np.sqrt(np.mean(tape.reshape((-1,block,2))**2,axis=(1,2)))
    db = 20 * np.log10(rms+1e-8)
    db = signal.sosfiltfilt(signal.butter(1,2.1,fs=100,output='sos'),np.maximum(-34,db))
    trim = -.211 * np.maximum(0,db+16)
    trim += np.interp(np.arange(len(db))/100,
        [0,4,8,15,22,25,29,35,40,46,54,56,59,60,67,72,78,85,92,95,98],
        [-.43,-1.27,.12,.85,.44,-1.7,-2.15,-1.25,.46,.83,.227,-3.21,-2.52,-1.69,-.61,.91,1.68,.874,.46,.938,-2])
    levels = np.interp(np.arange(len(tape)), block*(np.arange(len(db))+.5),trim)
    tape *= 10**((levels[:,None]-9.1)/20)
    tape = .825*np.tanh(tape/.825)
    tape[-RATE:] *= smooth(np.arange(RATE,0,-1)/RATE)[:,None]
    return tape


def render(show=False):
    session = Session()
    for section in (session.bass, session.drums, session.keys, session.brass):
        if show:
            print('Recording', section.__name__, flush=True)
        section()
    return mix(session.stems)


if __name__ == '__main__':
    export(render, 'Radlice Redline', 'radlice-redline.mp3', __doc__)
