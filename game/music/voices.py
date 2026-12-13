"""Render a four-part score to the CGB's own envelope, period and length registers."""

from math import pi, sin, tanh
from typing import NamedTuple

NAMES = dict(C=0, Cs=1, D=2, Eb=3, E=4, F=5, Fs=6, G=7, Ab=8, A=9, Bb=10, B=11)


def midi(name, octave=2):
    if isinstance(name, int):
        return name
    if name[-1].isdigit():
        octave, name = int(name[-1]), name[:-1]
    return 12*(octave+1) + NAMES[name.capitalize()]


def period(note, wave=False):
    hz = 440 * 2**((note - 69)/12)
    n = round(2048 - (65536 if wave else 131072)/hz)
    assert 0 <= n < 2048, (note, n)
    return (n & 255, n >> 8)


def pickup():
    """One cycle of the bass, two of the low string, three of its fifth."""
    points = []
    for i in range(32):
        x = i*pi/16
        string = sin(2*x) + .81*sin(3*x) + .47*sin(5*x) + .25*sin(4*x) - .34*sin(9*x) + .18*sin(11*x)
        y = .24*sin(x) + .76*tanh(2.1*string)
        points.append(round(7.5 + 7.5*y))
    return [a*16+b for a,b in zip(points[::2], points[1::2])]


def clean():
    """A round string with a quieter octave for the dialogue and elegy."""
    points = []
    for i in range(32):
        x = i*pi/16
        y = .69*sin(x) + .24*sin(2*x) + .16*sin(3*x) + .09*sin(5*x)
        points.append(round(7.5 + 7.5*y))
    return [a*16+b for a,b in zip(points[::2], points[1::2])]


class Tone(NamedTuple):
    note: float
    env: int
    duty: int = 2
    gate: int = 0    # 1/256 s, zero lets the envelope run
    sweep: int = 0


def cut():
    return Tone(38, 0, 2, 1)


def frame(one=None, two=None, wave=None, kit=None, pick=False):
    """Optional 2nd writes with env=-1 bend the ringing string without retriggering."""
    values = [128 if pick else 0] + [0]*17
    for j, tone in enumerate((one, two, wave)):
        if tone is None:
            continue
        note, env, duty, ticks, sweep = tone
        lo, hi = period(note, j == 2)
        flag = 1 << j
        values[0] |= flag
        if env < 0:
            values[0] |= flag << 4
        elif env:
            hi |= 0xc0 if ticks else 0x80
        else:
            hi = 0x40
        assert 0 <= ticks <= (255 if j == 2 else 63)
        if j == 0:
            values[1] = sweep
        pos = 2 + 4*j
        a = (-ticks) % 256 if j == 2 else (duty << 6) | (-ticks % 64)
        values[pos:pos+4] = a, max(0,env) if env else (0x08 if j < 2 else 0), lo, hi
    if kit:
        values[0] |= 8
        envelope, pitch, gate = kit
        values[14:] = [-gate % 64, envelope, pitch, 0xc0 if gate else 0x80]
    assert len(values) == 18 and all(0 <= n <= 255 for n in values)
    return bytes(values)


# Noise parameters are velocity, clock/divider and gate. The round part of
# the kick is a pulse sweep. Noise only supplies the beater, or the cymbal.
KIT = {
    'C': (0x72, 0x15, 47), 'K': (0x51, 0x35, 6), 'k': (0x41, 0x44, 5),
    'S': (0x91, 0x34, 22), 's': (0x61, 0x35, 12), 'x': (0x31, 0x12, 5),
    'X': (0x52, 0x14, 13), 'h': (0x41, 0x23, 10), 'O': (0x62, 0x13, 37),
    '1': (0x71, 0x3a, 20), '2': (0x81, 0x49, 22), '3': (0x82, 0x58, 28),
    '4': (0x82, 0x59, 28), '.': None
}


def drums(code):
    low = None
    if code in 'KkCh':
        low = Tone(57, 0xa1 if code != 'k' else 0x81, 2, 17, 0x1a)
    elif code == 'S':
        low = Tone(56, 0x61, 2, 9, 0x2b)
    elif code in '1234':
        low = Tone(57-int(code)*3, 0x72, 2, 23, 0x2c)
    return low, KIT[code]


def phrase(token, harmony=False):
    """^ bend, / scoop, : brief grace note, = legato, ~ vibrato, ? echo."""
    if token == '-':
        return None, None
    if token == '.':
        return cut(), None
    name, _, end = token.partition(':')
    pitch = midi(name.lstrip('^/?=~>*'), 4)
    color = 2 if harmony else 1
    env = 0x43 if harmony else 0x64
    follow = None
    if name[0] == '~':
        return Tone(pitch+.18, -1), Tone(pitch-.13, -1)
    if name[0] == '=':
        env = -1
    if name[0] == '?':
        env = 0x32
        color = 2
    if name[0] == '*':
        env = 0x36 if harmony else 0x57
        color = 1 if harmony else 2
    if name[0] == '>':
        env = 0x75
    if name[0] in '^/':
        follow = Tone(pitch, -1)
        pitch -= 1 if name[0] == '^' else 2
    if end:
        follow = Tone(midi(end,4), -1)
    return Tone(pitch,env,color), follow


def band(code, beat, lead=None, twin=None):
    """Power chords, dead strokes and pedal notes on the two guitar voices."""
    one, kit = drums(beat)
    tail = [None]*4
    pick = code not in ('-', '.')
    if pick:
        name = code.lstrip('>/_')
        base = midi(name)
        palm = name.islower()
        accent = code.startswith('>')
        scoop = code.startswith('/')
        wave = Tone(base, 0x20, gate=17 if palm else 0)
        if code.startswith('_'):
            wave = Tone(base+12, 0x40, gate=188)
            if code.startswith('__'):
                wave = Tone(base+12, 0x60, gate=122)
        two = Tone(base+12, 0x71 if accent else 0x51, 0, 14) if palm else Tone(base+19, 0x53, 2)
        if not one and not palm:
            one = Tone(base+(19 if lead else 24), 0x42, 1)
        if scoop:
            wave = wave._replace(note=base-2)
            two = two._replace(note=base+17)
            tail[1] = Tone(base+19, -1)
            tail[2] = Tone(base, -1)
    else:
        two = wave = cut() if code == '.' else None
    if lead:
        two, tail[1] = phrase(lead)
    if twin:
        one, tail[0] = phrase(twin,True)
    if beat=='S':
        tail[3] = (0x51,0x43,18)
    return frame(one,two,wave,kit,pick)+frame(*tail)
