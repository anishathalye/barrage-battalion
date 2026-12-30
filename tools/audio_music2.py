"""Two 32-bar music tracks at 128 BPM, each as three synced stems that loop seamlessly.

harbor: heroic orchestral march in D minor (theme, answer, bridge, climax).
desert: hand drums, guitars and strings in D Phrygian dominant, with its own stingers.

Stem 0 carries the groove, the harmony and a low melody, so it stands alone.
Stem 1 adds the driving ostinato and snare. Stem 2 adds the lead melody and brass.
"""
import numpy as np
from audio_dsp import (n_, note, perc, swell, filt, body, comp, loopverb, wrap, rms, limit,
                       loudness, midi, fade, cut, mix, verb, active_rms, decay)

BPM = 128
BEAT = 60 / BPM
BARS = 32
N = n_(BARS * 4 * BEAT)
rng = np.random.default_rng(23)

PC = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)


def m(s):
    """'C#5' -> MIDI 73."""
    acc = 1 if '#' in s else -1 if 'b' in s[1:] else 0
    return 12 * (int(s[-1]) + 1) + PC[s[0]] + acc


# ------------------------------------------------------------------ score helpers
def melody(bars, first=0):
    """[(beat, midi, beats)] from bars of 'D5/1.5 -/0.5'. '~' ties into the next note."""
    out = []
    tie = False
    for i, bar in enumerate(bars):
        b = 0.0
        for tok in bar.split():
            t = tok.endswith('~')
            s, l = tok.rstrip('~').split('/')
            l = float(l)
            if s != '-':
                if tie and out and out[-1][1] == m(s): out[-1][2] += l
                else: out.append([(first + i) * 4 + b, m(s), l])
            tie = t
            b += l
        assert abs(b - 4) < 1e-6, (first + i, bar)
    return [tuple(e) for e in out]


def bars(text):
    return [b.strip() for b in text.replace('\n', '|').split('|') if b.strip()]


QUAL = {'': (0, 4, 7), 'm': (0, 3, 7)}


class Chord:
    def __init__(self, name, at, beats):
        self.name, self.at, self.beats = name, at, beats
        k = 2 if len(name) > 1 and name[1] in '#b' else 1
        self.pc = m(name[:k] + '0') % 12
        self.iv = QUAL[name[k:]]
        self.pcs = [(self.pc + i) % 12 for i in self.iv]

    def root(self, lo=45):
        return lo + (self.pc - lo) % 12

    def tones(self, lo, count=3, skip=0):
        """The lowest `count` chord tones at or above MIDI `lo`."""
        pcs = self.pcs[:3]
        out = [n for n in range(lo, lo + 36) if n % 12 in pcs]
        return out[skip:skip + count]

    def arp(self, lo=60, count=5):
        r = self.root(lo)
        seq = [r + i for i in self.iv[:3]] + [r + 12 + i for i in self.iv[:3]] + [r + 24]
        return seq[:count]


def progression(text):
    """One chord per bar; 'Bb,C' splits a bar in two."""
    out = []
    names = text.split()
    assert len(names) == BARS, len(names)
    for i, tok in enumerate(names):
        parts = tok.split(',')
        l = 4 / len(parts)
        out += [Chord(p, i * 4 + j * l, l) for j, p in enumerate(parts)]
    return out


def at(prog, beat):
    for c in prog:
        if c.at <= beat < c.at + c.beats: return c
    return prog[-1]


# ------------------------------------------------------------------ performance helpers
class Bus:
    def __init__(self):
        self.buf = np.zeros(N + n_(8))

    def put(self, beat, x, g=1.0, hum=0.0):
        t = beat * BEAT + (rng.uniform(-hum, hum) if hum else 0)
        i = n_(t)
        if i < 0: i += N
        k = min(len(x), len(self.buf) - i)
        self.buf[i:i + k] += g * x[:k]

    def play(self, beat, inst, n, beats, g=1.0, rel=0.12, att=0.0, hum=0.004, spread=0.06):
        self.put(beat, note(inst, int(n), round(beats * BEAT, 3), rel, att), g * rng.uniform(1 - spread, 1 + spread), hum)

    def done(self):
        return wrap(self.buf, N)


_rr = {}
_short = {}


def spic(bus, beat, inst, n, g=1.0, tight=True):
    """A short string note, alternating between its two recorded takes.

    The slow front of the bow stroke is trimmed and placed ahead of the beat so
    fast figures stay crisp and land on time."""
    if inst == 'va_spic' and n > 79: inst = 'vn_spic'  # above the viola samples
    _rr[inst] = _rr.get(inst, 0) ^ 1
    name = inst.replace('_spic', '2_spic') if _rr[inst] else inst
    key = (name, n, tight)
    if key not in _short:
        x = note(name, n, 0.3, 0.1)[n_(0.025):]
        x = decay(x[:n_(0.2 if tight else 0.32)], 16 if tight else 7, 0.04)
        _short[key] = fade(x, 0.05, 0.006)
    bus.put(beat - 0.03 / BEAT, _short[key], g * rng.uniform(0.93, 1.06), 0.004)


def sing(bus, line, inst, shift=0, g=1.0, rel=0.18, att=0.02, legato=1.0, shape=True, hum=0.005):
    """A sustained melodic line with a little phrasing: long notes swell and taper."""
    for i, (b, n, l) in enumerate(line):
        joined = i > 0 and abs(line[i - 1][0] + line[i - 1][2] - b) < 1e-6 and line[i - 1][1] != n
        nxt = i + 1 < len(line) and abs(line[i + 1][0] - (b + l)) < 1e-6
        hold = l * legato if nxt else l * 0.92
        if nxt and line[i + 1][1] == n: hold = l * 0.8
        x = note(inst, n + shift, round(hold * BEAT, 3), rel if not nxt else rel * 0.6, att if joined else att * 0.5)
        if shape and l >= 1.5:
            u = np.linspace(0, 1, len(x))
            x = x * (0.85 + 0.25 * np.sin(np.pi * np.minimum(1, u * 1.1)) - 0.15 * u)
        acc = 1.0 if b % 2 == 0 else 0.92 if b % 1 == 0 else 0.85
        bus.put(b, x, g * acc * rng.uniform(0.96, 1.04), hum)


def brass(bus, line, shift=0, g=1.0, sus='tpt_sus', stac='trumpet_stac'):
    """Tongued brass: staccato for short notes, a staccato attack under long ones."""
    for b, n, l in line:
        n += shift
        if l <= 0.5:
            bus.play(b, stac, n, l, g, 0.1)
            bus.play(b, sus, n, l * 0.8, g * 0.55, 0.08)
        else:
            sing(bus, [(b, n, l)], sus, 0, g, 0.16, 0.01, 0.94)
            bus.play(b, stac, n, 0.4, g * 0.45, 0.1)


_cache = {}


def drum(name, r=1.0, d=None, amt=0.4):
    key = (name, r, d, amt)
    if key not in _cache: _cache[key] = body(perc(name, r, d), amt) if amt else perc(name, r, d)
    return _cache[key]


TIMPS = (('timp_lo', 89.6), ('timpani1', 121.5), ('timp_mid', 143.6), ('timp_hi', 169.2))


def timp(n, d=1.4, amt=0.5):
    """Timpani tuned to note n between 110 and 220 Hz, from the nearest recorded drum."""
    f = midi(n)
    while f < 108: f *= 2
    while f >= 216: f /= 2
    name, f0 = min(TIMPS, key=lambda t: abs(np.log(f / t[1])))
    return drum(name, round(f / f0, 3), d, amt)


def grid(bus, beat, pat, kit, hum=0.004, g=1.0, step=0.25):
    """Step pattern: each character picks (samples, gain) from kit; '.' rests."""
    for j, ch in enumerate(pat):
        if ch in '. ': continue
        s, v = kit[ch]
        x = s[(j + int(beat)) % len(s)] if isinstance(s, list) else s
        bus.put(beat + j * step, x, g * v * rng.uniform(0.93, 1.05), hum)


def ramp(x, a=0.3, b=1.0):
    return x * np.linspace(a, b, len(x))


def roll(name, d, a=0.2, b=1.0, r=1.0):
    x = perc(name, r)
    return ramp(cut(x, d, 0.3, 0.06, 0.05), a, b)


def level(x, target):
    """Scale a part by its loudness while it plays, so sparse parts sit right."""
    return x * (target / max(active_rms(filt(x, lo=150, loop=True)), 1e-9))


def eq(bus, lo, hi, target, *bells, amt=0.0):
    x = bus.done() if isinstance(bus, Bus) else bus
    if amt: x = body(x, amt, loop=True)
    return level(filt(x, lo, hi, eq=bells, loop=True), target)


def arc(*levels):
    """Per-section gain curve over the loop, one value per 8 bars, eased at the joins."""
    pts = np.repeat(np.array(levels, float), 8)
    pts = np.convolve(np.concatenate([pts[-2:], pts, pts[:2]]), [0.2, 0.6, 0.2], 'same')[2:-2]
    pos = (np.arange(len(pts)) + 0.5) * N / len(pts)
    return np.interp(np.arange(N), pos, pts, period=N)


def echo(x, beats=0.75, fb=0.3, taps=3, hi=2500):
    y = x.copy()
    e = filt(x, 300, hi, loop=True)
    for k in range(1, taps + 1):
        y += fb ** k * np.roll(e, n_(beats * BEAT * k))
    return y


def amp(x, drive=6.0):
    """Overdriven guitar amp and speaker cabinet."""
    x = filt(x, 110, 5000, eq=[(800, 5, 1.0)], loop=True)
    x = x / (rms(x) * 4 + 1e-9)
    y = np.tanh(drive * x + 0.15) - np.tanh(0.15)
    y = np.tanh(1.5 * filt(y, 150, 6000, loop=True))
    return filt(y, 140, 4200, 3, [(400, -4, 0.6), (1100, 2, 0.8), (2800, -3, 0.6)], loop=True)


def section(bar): return bar // 8


def part(line, sec): return [e for e in line if sec * 32 <= e[0] < sec * 32 + 32]


# ================================================================== harbor
HARBOR = progression('''
    Dm Dm Bb C        Dm Dm Gm A
    Dm Dm Bb C        Gm Dm Bb,C A
    Bb Bb F C         Gm Dm Eb A
    Dm C Bb A         Gm Bb Gm,A A
''')

# lead theme, written in the trumpet's register
H_THEME = melody(bars('''
    D4/1.5 A4/1.5 G4/.5 F4/.5 | E4/.75 F4/.75 D4/1.5 -/1 | D4/1.5 Bb4/1.5 A4/.5 G4/.5 | G4/.75 A4/.75 E4/1.5 C4/.5 E4/.5
    D4/1.5 A4/1.5 G4/.5 A4/.5 | D5/1.5 C5/.5 A4/1.5 -/0.5 | Bb4/1.5 A4/.5 G4/1 Bb4/1 | A4/2.5 -/0.5 E4/.5 C#4/.5

    D4/1.5 A4/1.5 G4/.5 F4/.5 | E4/.75 F4/.75 D4/1.5 F4/.5 G4/.5 | F4/1.5 D5/1.5 C5/.5 Bb4/.5 | C5/.75 D5/.75 E5/1.5 D5/.5 C5/.5
    D5/1.5 Bb4/1.5 G4/1 | A4/1.5 F4/.5 D4/1 F4/1 | Bb4/1.5 D5/.5 C5/1 E5/1 | C#5/2.5 -/0.5 A4/1

    D5/3 C5/1 | Bb4/3 F4/1 | A4/3 G4/.5 A4/.5 | G4/3 E4/1
    Bb4/2 D5/2 | D5/2 E5/1 D5/1 | Eb5/3 Bb4/1 | C#5/2 E5/1.5 -/0.5

    D5/1.5 A4/.5 D5/1 E5/.5 D5/.5 | E5/.75 D5/.75 C5/1.5 G4/1 | Bb4/1.5 F4/.5 Bb4/1 C5/.5 D5/.5 | C#5/.75 D5/.75 E5/1.5 -/1
    D5/1.5 Bb4/.5 G4/1 Bb4/1 | D5/1.5 C5/.5 D5/1 Bb4/1 | Bb4/.75 C5/.75 D5/.5 C#5/1 E5/1 | E5/2 C#5/1 A4/.5 E4/.5
'''))

# broad counter-line in the cellos' upper register
H_LOW = melody(bars('''
    A3/2 D4/2 | F3/1.5 A3/2.5 | Bb3/2 D4/2 | C4/3 G3/1
    A3/2 D4/2 | F4/2 D4/2 | D4/2 Bb3/2 | C#4/3 A3/1

    F3/1.5 A3/1.5 D4/1 | A3/1.5 F3/1.5 A3/1 | D4/2 F4/2 | E4/2 C4/2
    Bb3/2 D4/2 | F4/2 D4/2 | D4/2 E4/2 | E4/2 C#4/2

    F3/2 D4/2 | D4/3 Bb3/1 | C4/2 A3/2 | C4/2 G3/2
    G3/2 Bb3/2 | A3/2 D4/2 | Eb4/2 Bb3/2 | A3/2 C#4/2

    F4/2 D4/2 | C4/2 E4/2 | D4/2 F4/2 | E4/2 C#4/2
    Bb3/2 D4/2 | D4/2 F4/2 | D4/2 C#4/2 | A3/2 E3/1 A3/1
'''))


def harbor0():
    dr, low, pad, mel, air = Bus(), Bus(), Bus(), Bus(), Bus()
    big = [drum('bigdrum1', 1.0, 0.9, 0.6), drum('bigdrum2', 1.0, 0.9, 0.6), drum('bigdrum3', 1.0, 0.9, 0.6)]
    tk = [drum('taiko1', 1.0, 0.7), drum('taiko2', 1.0, 0.7)]
    lo = [drum('tomlo1', 1.0, 0.6), drum('tomlo2', 1.0, 0.6)]
    hi = [drum('tomhi1', 1.0, 0.5), drum('tomhi2', 1.0, 0.5)]
    kit = {'B': (big, 1.0), 'b': (big, 0.7), 'T': (tk, 0.85), 't': (tk, 0.55), 'L': (lo, 0.7), 'l': (lo, 0.45),
           'H': (hi, 0.65), 'h': (hi, 0.4)}
    groove = [
        ['B..h..T.b.h.T.h.', 'B..h..T.b..lT.hl'],
        ['B..h.lT.B.h.T.lh', 'B..h.lT.b.l.T.hh'],
        ['B.......t...l...', 'B.......t..l..l.'],
        ['B..T..T.B..T..T.', 'B..T..T.b.lT.lTh'],
    ]
    fills = {3: 'B..h..T.b.hHhlLl', 7: 'B..h..T.HhHlLlLL', 11: 'B..h.lT.b.hHHlLL', 15: 'B.......HhHlLlLL',
             19: 'B.......t...l.ll', 23: 'l.l.l.llLlLlLLLL', 27: 'B..T..T.HhHlLlLL', 31: 'B..T..HhLlLlLLLL'}
    for bar in range(BARS):
        o, s = bar * 4, section(bar)
        grid(dr, o, fills.get(bar, groove[s][bar % 2]), kit)
        dr.put(o, drum('kick2', 1.0, 1.2, 0.8), 0.7)
        if bar % 8 == 0: dr.put(o, drum('impact', 1.0, 0.8), 0.6)
        if bar in (15, 23, 31): dr.put(o + 4 - 1.6 / BEAT, roll('timpani_roll', 1.6, 0.15, 0.9), 0.6)
    for c in HARBOR:
        bar = int(c.at // 4)
        s = section(bar)
        r = c.root(45)
        dr.put(c.at, timp(r), 0.5 if c.at % 4 == 0 else 0.35)
        if s == 3 and c.beats == 4: dr.put(c.at + 2.5, timp(r + 7, 0.8), 0.4)
        fifth = r + 7 if r + 7 <= 60 else r - 5
        octv = r + 12
        # low string ostinato
        if s == 2:
            pat = [(0, r, 1.0), (1.5, r, 0.6), (2, fifth, 0.7), (3, r, 0.6), (3.5, octv, 0.5)]
        elif s == 3:
            pat = [(j / 4, r if j % 4 != 2 else (octv if j % 8 == 6 else r), 1.0 if j in (0, 3, 6, 8, 11, 14) else 0.5)
                   for j in range(16)]
        else:
            pat = [(0, r, 1.0), (0.5, r, 0.55), (1, r, 0.6), (1.5, r, 0.95), (2, r, 0.55), (2.5, fifth, 0.7),
                   (3, r, 0.9), (3.5, octv, 0.7)]
            if s == 1: pat += [(1.25, r, 0.45), (2.75, r, 0.45), (3.75, r, 0.5)]
        for b, n, g in pat:
            if b < c.beats: spic(low, c.at + b, 'vc_spic', n, g, s == 3)
        low.play(c.at, 'vc_sus', r, c.beats - 0.1, 0.4 if s != 2 else 0.7, 0.25, 0.06)
        for t in c.tones(57, 3):
            pad.play(c.at, 'va_sus', t, c.beats - 0.1, 0.5, 0.35, 0.15)
        if s in (2, 3):
            for t in c.tones(69, 2):
                air.play(c.at, 'vn_trem_sus' if s == 3 else 'vn_sus', t, c.beats - 0.1, 0.5, 0.4, 0.3)
    sing(mel, H_LOW, 'vc_sus', 0, 1.0, 0.25, 0.04)
    sing(mel, part(H_LOW, 2) + part(H_LOW, 3), 'va_sus', 12, 0.5, 0.25, 0.06)
    d = eq(dr, 135, 8000, 1.0, (350, -3, 0.7), (1200, 2, 1.0))
    l = eq(low, 130, 5000, 0.8, (300, -2, 0.7), amt=0.25)
    p = eq(pad, 200, 3500, 0.3)
    me = eq(mel, 160, 4500, 0.6, (2500, -2, 0.8))
    a = eq(air, 350, 5000, 0.18)
    x = d * arc(0.95, 1.0, 0.85, 1.1) + l * arc(1, 1, 0.8, 1.05) + (p + me) * arc(1, 1, 0.85, 1.05) + a
    return loopverb(x, 0.24, 1.8, 3)


def harbor1():
    sn, ost, ost2, metal = Bus(), Bus(), Bus(), Bus()
    hard = [perc('march1', 1.0, 0.4), perc('march2', 1.0, 0.35)]
    mid = [perc('march3', 1.0, 0.3), perc('march4', 1.0, 0.3)]
    soft = [perc('snare3', 1.0, 0.2), perc('snare4', 1.0, 0.2)]
    kit = {'X': (hard, 1.0), 'x': (mid, 0.65), 'g': (soft, 0.35)}
    cad = [
        ['X..g.gx.X.g.x.gg', 'X..g.gx.X.gxx.g.'],
        ['X.gg.xX.X.g.x.xg', 'X.gg.xX.x.gxxgX.'],
        ['X.......x...g.g.', 'X.......x.g...gg'],
        ['X.gx.gX.X.gx.gXx', 'X.gx.gX.Xgxx.gXx'],
    ]
    for bar in range(BARS):
        o, s = bar * 4, section(bar)
        line = cad[s][bar % 2]
        if bar % 4 == 3: line = line[:8] + ('....g.gg' if s == 2 else 'xgxxgxxX')
        if bar % 8 == 7:
            line = line[:8] + '........'
            sn.put(o + 2, roll('snare_roll', 2 * BEAT, 0.25, 1.0), 0.7)
        grid(sn, o, line, kit, 0.003)
        for j, ch in enumerate(line):
            if ch == 'X': sn.put(o + j / 4 - 0.05, soft[j % 2], 0.35)
        if s in (1, 3):
            for b in (1, 3): metal.put(o + b, perc('anvil1', 1.0, 0.4), 0.5)
        if s == 2:
            for b in range(4): metal.put(o + b + 0.5, perc('ride1', 1.0, 0.4), 0.5)
        if bar % 8 == 0: metal.put(o, perc('crash_tight', 1.0, 1.1), 1.2)
        for j in range(16):
            b = o + j / 4
            c = at(HARBOR, b)
            a = c.arp(57, 6)
            if s == 0:
                p = [0, 2, -1, 3, 2, -1, 3, 2, 0, 2, -1, 4, 3, -1, 2, 1][j]
            elif s == 1:
                p = [0, 3, 2, 3, -1, 3, 2, 3, 0, 4, 3, 4, -1, 3, 2, 1][j]
            elif s == 2:
                if j % 2: continue
                p = [0, 2, 3, 4, 5, 4, 3, 2][j // 2]
            else:
                p = [0, 0, 3, 0, 0, 4, 0, 3, 0, 0, 3, 0, 5, 4, 3, 2][j]
            if p < 0: continue
            acc = 1.0 if j in (0, 3, 6, 8, 11, 14) else 0.55
            if s == 2: acc = 0.9 if j % 4 == 0 else 0.6
            spic(ost, b, 'va_spic', a[p], acc, s != 2)
            top = a[p] + 12
            if top > 86: top -= 12
            if s in (1, 3) or j % 2 == 0:
                spic(ost2, b, 'vn_spic', top, acc, s != 2)
            if s == 3 and j in (0, 3, 6, 8, 11, 14):
                spic(ost, b, 'va_spic', a[p + 2] if p < 4 else a[p - 2], 0.6)
    s_ = eq(sn, 180, 9000, 1.0, (260, -3, 0.6), (2500, -2, 0.8))
    a_ = eq(ost, 180, 6000, 1.0, (350, -2, 0.7), (2500, -2, 0.8))
    v_ = eq(ost2, 300, 6500, 0.55, (3000, -3, 0.8))
    mt = eq(metal, 600, 9000, 0.2)
    return loopverb((s_ + a_ + v_) * arc(0.95, 1.0, 0.85, 1.08) + mt, 0.22, 1.7, 4)


def harbor2():
    lead, strings, horns, low, cym = Bus(), Bus(), Bus(), Bus(), Bus()
    A, A2, B, C = (part(H_THEME, i) for i in range(4))
    # A: trombones an octave under a restrained trumpet; A2: trumpets take over
    sing(lead, A, 'tbn_sus', -12, 0.9, 0.16, 0.015)
    brass(lead, A, 0, 0.8)
    sing(strings, A, 'vn_sus', 12, 0.5, 0.2, 0.04)
    brass(lead, A2, 0, 1.0)
    sing(lead, A2, 'tbn_sus', -12, 0.6, 0.16, 0.015)
    sing(strings, A2, 'vn_sus', 12, 0.8, 0.2, 0.03)
    # bridge: singing violins over sustained brass
    sing(strings, B, 'vn_sus', 12, 1.0, 0.3, 0.06)
    sing(strings, B, 'va_sus', 0, 0.8, 0.3, 0.06)
    sing(lead, B, 'tbn_sus', -12, 0.8, 0.3, 0.08)
    # climax: full brass and strings
    brass(lead, C, 0, 1.0)
    sing(lead, C, 'tbn_sus', -12, 0.7, 0.16, 0.015)
    sing(strings, C, 'vn_sus', 12, 0.9, 0.2, 0.03)
    sing(strings, C, 'va_sus', 0, 0.6, 0.2, 0.03)
    for c in HARBOR:
        bar = int(c.at // 4)
        s = section(bar)
        r = c.root(41)
        voic = c.tones(52, 3)
        if s == 2:
            for t in voic: horns.play(c.at, 'fhorn_sus', t if t <= 62 else t - 12, c.beats - 0.1, 0.6, 0.4, 0.3)
            low.play(c.at, 'tuba_sus', r, c.beats - 0.2, 0.8, 0.3, 0.1)
            low.play(c.at, 'tbn_sus', r + 7, c.beats - 0.2, 0.5, 0.3, 0.2)
            continue
        stabs = {0: [(0, 1.0), (1.5, 0.8)], 1: [(0, 1.0), (1.5, 0.8), (3, 0.7)],
                 3: [(0, 1.0), (0.75, 0.7), (1.5, 0.9), (2.75, 0.6), (3.5, 0.8)]}[s]
        for b, g in stabs:
            if b >= c.beats: continue
            low.play(c.at + b, 'tuba_stac', r, 0.5, g, 0.12)
            for t in (r + 12 if r < 46 else r, (r + 12 if r < 46 else r) + 7):
                low.play(c.at + b, 'tbn_stac', t, 0.5, g * 0.8, 0.12)
            for t in voic[:2]:
                horns.play(c.at + b, 'fhorn_stac', t, 0.5, g * 0.7, 0.12)
        for t in voic:
            horns.play(c.at, 'fhorn_sus', t if t <= 62 else t - 12, c.beats - 0.15, 0.35 if s == 0 else 0.5, 0.3, 0.1)
    # answering brass figures in the gaps of the theme
    for b, seq in ((7, (57, 60, 62)), (23, (57, 62, 65)), (31, (57, 61, 64)), (63, (57, 61, 64)), (111, (57, 61, 64))):
        for j, n in enumerate(seq):
            horns.play(b + j / 4, 'fhorn_stac', n if n <= 62 else n - 12, 0.3, 0.9, 0.1)
            low.play(b + j / 4, 'tbn_stac', n, 0.3, 0.8, 0.1)
    for bar in range(0, BARS, 4):
        cym.put(bar * 4, perc('crash2' if bar % 8 == 0 else 'cymbal', 1.0, 2.6), 1.0 if bar % 8 == 0 else 0.6)
    for bar in (7, 15, 23, 31):
        cym.put(bar * 4 + 4 - 1.4 / BEAT, swell(1.4), 0.8)
    cym.put(64, perc('gong2', 1.0, 3.5), 0.5)
    cym.put(96, perc('gong2', 1.0, 3.5), 0.6)
    me = eq(lead, 150, 6500, 1.0, (300, -2, 0.7), (2500, -2.5, 0.8))
    st = eq(strings, 250, 6000, 0.55, (3000, -3, 0.8))
    ho = eq(horns, 130, 4500, 0.4)
    br = eq(low, 130, 5000, 0.5, (300, -2, 0.8), amt=0.3)
    cy = eq(cym, 400, 9000, 0.3)
    return loopverb((me + st + ho + br) * arc(0.95, 1.0, 0.9, 1.08) + cy, 0.3, 2.1, 5)


# ================================================================== desert
DESERT = progression('''
    D D Eb D          D D Cm D
    Gm Gm D D         Eb Eb D D
    Cm Cm Gm Gm       Eb Cm Eb A
    D Eb D D          Gm Eb Cm,Eb D
''')

D_THEME = melody(bars('''
    D5/.5 Eb5/.5 F#5/1.5 G5/.5 F#5/.5 Eb5/.5 | D5/2.5 -/.5 A4/.5 C5/.5 | Bb4/.5 C5/.5 Eb5/1.5 D5/.5 C5/.5 Bb4/.5 | A4/2.5 -/1.5
    D5/.5 Eb5/.5 F#5/1.5 G5/.5 A5/1 | Bb5/.75 A5/.75 G5/.5 F#5/1.5 -/.5 | G5/1 Eb5/.5 F5/.5 G5/1 Eb5/1 | D5/3 -/1

    G5/1.5 A5/.5 Bb5/1.5 A5/.5 | G5/.5 A5/.5 G5/.5 F5/.5 D5/2 | F#5/1.5 G5/.5 A5/1.5 G5/.5 | F#5/.5 G5/.5 F#5/.5 Eb5/.5 D5/2
    Eb5/1.5 F5/.5 G5/1 Bb5/1 | Bb5/1.5 A5/.5 G5/1 Eb5/1 | F#5/.75 G5/.75 F#5/.5 Eb5/.5 D5/.5 A4/1 | D5/3 -/1

    C5/3 D5/1 | Eb5/2 G5/2 | G5/3 F5/1 | D5/3 -/1
    Eb5/2 G5/2 | G5/1.5 F5/.5 Eb5/2 | Bb5/3 G5/1 | A5/3 -/1

    A5/.5 Bb5/.5 A5/1.5 G5/.5 F#5/.5 G5/.5 | G5/1.5 F5/.5 Eb5/1.5 -/.5 | D5/.5 Eb5/.5 F#5/1.5 G5/.5 A5/1 | D6/2 C6/.5 Bb5/.5 A5/1
    Bb5/1.5 A5/.5 G5/1 D5/1 | Eb5/.5 F5/.5 G5/1 Bb5/1.5 G5/.5 | G5/.75 F5/.75 Eb5/.5 G5/1 Eb5/1 | D5/2.5 -/1.5
'''))

# the guitar riff that anchors stem 0, relative to the chord root: (beat, semitones, beats)
D_RIFF = {
    'D': [(0, 0, .75), (.75, 0, .25), (1, 7, .5), (1.5, 8, .5), (2, 7, .5), (2.5, 4, .5), (3, 1, .5), (3.5, 0, .5)],
    'D2': [(0, 0, .75), (.75, 0, .25), (1, 7, .5), (1.5, 12, .5), (2, 10, .5), (2.5, 8, .5), (3, 7, .5), (3.5, 4, .5)],
    'Eb': [(0, 0, .75), (.75, 0, .25), (1, 7, .5), (1.5, 12, .5), (2, 9, .5), (2.5, 7, .5), (3, 4, .5), (3.5, 7, .5)],
    'm': [(0, 0, .75), (.75, 0, .25), (1, 7, .5), (1.5, 12, .5), (2, 10, .5), (2.5, 7, .5), (3, 3, .5), (3.5, 7, .5)],
}


def desert0():
    dr, gtr, low, mel = Bus(), Bus(), Bus(), Bus()
    kit = {'F': ([drum('frame1', 1.0, 0.8, 0.6), drum('frame2', 1.0, 0.8, 0.6)], 1.0),
           'D': ([drum('darb1a', 1.0, 0.4, 0.5), drum('darb1b', 1.0, 0.4, 0.5)], 0.8),
           'T': ([perc('darb2a', 1.0, 0.3), perc('darb2b', 1.0, 0.3)], 0.6),
           'k': ([perc('darb3a', 1.0, 0.25), perc('darb3b', 1.0, 0.25)], 0.35),
           'S': (perc('frame4', 1.0, 0.3), 0.6),
           'M': (drum('frame3', 1.0, 0.5, 0.3), 0.6)}
    groove = [
        ['F.k.T.k.D.k.T.kk', 'F.k.T.kDD.k.TkTk'],
        ['F.kTT.kDF.k.T.Tk', 'F.kTT.kDF.DkTkTk'],
        ['F.....k.D...T...', 'F.....k.D.k.T.k.'],
        ['F.kT.kDDF.kT.kTT', 'F.kT.kDDF.DkTkTk'],
    ]
    for bar in range(BARS):
        o, s = bar * 4, section(bar)
        line = groove[s][bar % 2]
        if bar % 4 == 3: line = line[:8] + ('D...TkTk' if s == 2 else 'TkTkSMSM')
        if bar % 8 == 7: line = line[:8] + 'TkTkMMFF'
        grid(dr, o, line, kit, 0.005)
        if s != 2 or bar % 2 == 0: dr.put(o, drum('bigdrum2', 1.0, 0.9, 0.6), 0.6 if s != 3 else 0.8)
        if bar % 8 == 0: dr.put(o, perc('zill', 1.0, 1.2), 0.12)
        if bar in (15, 23, 31): dr.put(o + 4 - 1.5 / BEAT, roll('timpani_roll', 1.5, 0.15, 0.9), 0.5)
    for c in DESERT:
        bar = int(c.at // 4)
        s = section(bar)
        r = c.root(45)
        if s == 2:
            a = c.arp(c.root(48), 6)
            for j, p in enumerate([0, 2, 3, 4, 5, 4, 3, 2]):
                if j / 2 < c.beats: gtr.play(c.at + j / 2, 'nylon', a[p], 1.0, 1.0 if j == 0 else 0.7, 0.4)
        else:
            key = 'm' if c.name.endswith('m') else 'Eb' if c.name != 'D' else ('D2' if bar % 2 else 'D')
            for b, iv, l in D_RIFF[key]:
                if b >= c.beats: continue
                g = 1.0 if b in (0, 1.5, 3) else 0.75
                gtr.play(c.at + b, 'nylon', r + iv, l, g, 0.25)
                if s == 3 and r + iv + 12 <= 79: gtr.play(c.at + b, 'nylon', r + iv + 12, l, 0.45, 0.2)
                if b in (0, 1.5, 2.5, 3): spic(low, c.at + b, 'vc_spic', r + (iv if iv < 12 else 0), g * 0.8, False)
        low.play(c.at, 'vc_sus', r, c.beats - 0.1, 0.5 if s != 2 else 0.8, 0.3, 0.08)
        low.play(c.at, 'va_sus', c.tones(57, 1)[0], c.beats - 0.1, 0.3, 0.35, 0.2)
        low.play(c.at, 'va_sus', c.tones(57, 2)[1], c.beats - 0.1, 0.3, 0.35, 0.2)
        if c.at % 8 == 0 or s == 3: dr.put(c.at, timp(r, 1.2), 0.45)
    # a low clarinet states the theme an octave down, so the base stem has a tune of its own
    sing(mel, D_THEME, 'clar_sus', -12, 1.0, 0.15, 0.02)
    sing(mel, part(D_THEME, 2), 'vc_sus', -12, 0.7, 0.25, 0.05)
    d = eq(dr, 135, 8000, 1.0, (350, -2, 0.7), (2500, -2, 0.8))
    g = eq(gtr, 150, 7000, 1.1, (250, -3, 0.7), (1500, 2, 1.0))
    l = eq(low, 130, 4500, 0.55, (300, -2, 0.7), amt=0.25)
    me = eq(echo(mel.done(), 0.75, 0.22), 180, 4500, 0.6)
    return loopverb((d + g + l + me) * arc(0.95, 1.0, 0.8, 1.08), 0.26, 2.0, 6)


def desert1():
    sn, perc_, gtr, ost, ost2 = Bus(), Bus(), Bus(), Bus(), Bus()
    kit = {'X': ([perc('snare1', 1.0, 0.35), perc('snare2', 1.0, 0.35)], 1.0),
           'g': ([perc('snare3', 1.0, 0.2), perc('snare4', 1.0, 0.2)], 0.35),
           'x': ([perc('march3', 1.0, 0.3), perc('march4', 1.0, 0.3)], 0.6)}
    hand = {'C': ([perc('clap1', 1.0, 0.3), perc('clap2', 1.0, 0.3)], 0.8),
            's': ([perc('shaker2', 1.0, 0.15)], 0.35), 'S': ([perc('shaker1', 1.0, 0.15)], 0.5),
            'j': ([perc('tamb1', 1.0, 0.3), perc('tamb2', 1.0, 0.3)], 0.4)}
    cad = ['..g.X..g.g..X.g.', '..g.X..g.gx.X.gg', '........X.......', 'x.g.X.gxx.g.X.gx']
    for bar in range(BARS):
        o, s = bar * 4, section(bar)
        line = cad[s]
        if bar % 4 == 3: line = line[:8] + ('........' if s == 2 and bar == 19 else 'x.gxgxXX')
        grid(sn, o, line, kit, 0.003)
        grid(perc_, o, '....C.......C...' if s != 2 else '............C...', hand, 0.006)
        grid(perc_, o, 'SsSsSsSsSsSsSsSs' if s != 2 else 'S.s.S.s.S.s.S.s.', hand, 0.006)
        if s in (1, 3): grid(perc_, o, '..j...j...j...j.', hand)
        if bar % 8 == 0: perc_.put(o, perc('crash_tight', 1.0, 1.1), 1.5)
        for j in range(16):
            b = o + j / 4
            c = at(DESERT, b)
            r = c.root(45)
            # palm-muted power chords
            chug = ['X..x.xx.X..x.x..', 'X.xx.xX.x.xx.xX.', 'X...............', 'X.xxX.xxX.xxX.x.'][s][j]
            if c.beats < 4 and b == c.at: chug = 'X'
            if chug != '.':
                ln = 3.5 if s == 2 else 0.6 if chug == 'X' else 0.2
                for iv in (0, 7, 12):
                    gtr.play(b + iv * 0.002, 'eguitar', r + iv, ln, 1.0 if chug == 'X' else 0.6, 0.06, hum=0.003)
            a = c.arp(57, 6)
            if s == 2:
                if j % 2: continue
                p = [0, 2, 4, 3, 5, 3, 4, 2][j // 2]
            elif s == 0:
                p = [0, -1, 1, 2, -1, 2, 3, 2, 0, -1, 1, 2, -1, 3, 2, 1][j]
            else:
                p = [3, 2, 3, 4, -1, 2, 1, 2, 3, 2, 3, 5, -1, 3, 2, 1][j]
            if p < 0: continue
            acc = 1.0 if j in (0, 3, 6, 8, 11, 14) else 0.55
            spic(ost, b, 'va_spic', a[p], acc, s != 2)
            if s != 0 or j % 2 == 0:
                top = a[p] + 12 if a[p] + 12 <= 86 else a[p]
                spic(ost2, b, 'vn_spic', top, acc, s != 2)
    s_ = eq(sn, 180, 9000, 0.85, (260, -3, 0.6), (2500, -2, 0.8))
    h_ = eq(perc_, 400, 10000, 0.3, (2500, -3, 0.8))
    g_ = level(amp(gtr.done(), 5.0), 0.7)
    a_ = eq(ost, 180, 6000, 0.9, (350, -2, 0.7), (2500, -2, 0.8))
    v_ = eq(ost2, 300, 6500, 0.5, (3000, -3, 0.8))
    return loopverb((s_ + g_ + a_ + v_) * arc(0.95, 1.0, 0.85, 1.08) + h_, 0.2, 1.7, 7)


def desert2():
    lead, strings, low, cym, twang = Bus(), Bus(), Bus(), Bus(), Bus()
    A, B, C, D = (part(D_THEME, i) for i in range(4))
    sing(lead, A, 'solo_vn_sus', 0, 1.0, 0.15, 0.02)
    sing(lead, A, 'oboe_sus', 0, 0.6, 0.12, 0.015)
    brass(lead, B, -12, 1.0)
    sing(strings, B, 'vn_sus', 0, 0.9, 0.2, 0.03)
    # bridge: a lone trumpet with a canyon echo doubled by the violins
    brass(twang, C, -12, 1.0)
    sing(strings, C, 'vn_sus', 0, 0.7, 0.35, 0.1)
    brass(lead, D, -12, 1.0)
    sing(lead, D, 'solo_vn_sus', 0, 0.6, 0.15, 0.02)
    sing(strings, D, 'vn_sus', 0, 1.0, 0.2, 0.03)
    sing(strings, D, 'va_sus', -12, 0.7, 0.2, 0.03)
    # low twangy guitar answers in the rests
    for b, seq in ((14.5, (57, 58, 57, 54)), (31, (50, 51)), (63, (50, 51)), (79, (55, 57)), (95, (57, 58)), (126.5, (57, 54, 51, 50))):
        for j, n in enumerate(seq):
            twang.play(b + j / 4, 'eguitar', n, 0.5 if j < len(seq) - 1 else 1.0, 1.0, 0.4)
    for c in DESERT:
        bar = int(c.at // 4)
        s = section(bar)
        r = c.root(41)
        rr = r + 12 if r < 46 else r
        voic = [t if t <= 62 else t - 12 for t in c.tones(52, 3)]
        if s == 2:
            for t in voic: low.play(c.at, 'fhorn_sus', t, c.beats - 0.1, 0.6, 0.4, 0.3)
            low.play(c.at, 'tuba_sus', r, c.beats - 0.2, 0.7, 0.3, 0.15)
            continue
        stabs = {0: [(0, 1.0), (1.5, 0.7)], 1: [(0, 1.0), (0.75, 0.6), (1.5, 0.85), (3, 0.7)],
                 3: [(0, 1.0), (0.75, 0.7), (1.5, 0.9), (2.5, 0.6), (3, 0.8), (3.5, 0.7)]}[s]
        for b, g in stabs:
            if b >= c.beats: continue
            low.play(c.at + b, 'tuba_stac', r, 0.5, g, 0.12)
            low.play(c.at + b, 'tbn_stac', rr, 0.5, g * 0.8, 0.12)
            low.play(c.at + b, 'tbn_stac', rr + 7, 0.5, g * 0.7, 0.12)
            low.play(c.at + b, 'fhorn_stac', voic[1] if voic[1] >= 50 else voic[2], 0.5, g * 0.6, 0.12)
        if s in (1, 3):
            for t in voic: low.play(c.at, 'fhorn_sus', t, c.beats - 0.15, 0.4, 0.3, 0.1)
    for bar in range(0, BARS, 8):
        cym.put(bar * 4, perc('crash2', 1.0, 2.6), 1.0)
        cym.put(bar * 4 + 16, perc('cymbal', 1.0, 2.4), 0.6)
        cym.put(bar * 4 - 1.4 / BEAT, swell(1.4), 0.8)
    cym.put(64, perc('gong2', 1.0, 3.5), 0.5)
    me = eq(lead, 160, 6500, 1.0, (300, -2, 0.7), (2500, -3, 0.8))
    tw = eq(echo(twang.done(), 0.75, 0.4, 4), 160, 5500, 0.9, (2500, -2, 0.8))
    st = eq(strings, 250, 6000, 0.5, (3000, -3, 0.8))
    br = eq(low, 130, 5000, 0.55, (300, -2, 0.8), amt=0.3)
    cy = eq(cym, 400, 9000, 0.3)
    return loopverb((me + st + br) * arc(0.95, 1.0, 0.9, 1.08) + tw + cy, 0.3, 2.2, 8)


# ================================================================== desert stingers
def _ev(t, inst, seq, g=1.0, rel=0.15, att=0.0):
    out = []
    for s, d in seq:
        if s != '-': out.append((t, note(inst, m(s), d * 0.95, rel, att), g))
        t += d
    return out


def _ch(t, inst, names, d, g=1.0, rel=0.3, att=0.0):
    return [(t, note(inst, m(s), d, rel, att), g) for s in names.split()]


def _strum(t, names, d, g=1.0):
    return [(t + j * 0.015, note('nylon', m(s), d, 0.5), g) for j, s in enumerate(names.split())]


def _finish(d, ev, amt=0.3, dec=1.8):
    return fade(verb(mix(d, *ev), amt, dec)[:n_(d)], min(0.7, d * 0.3), 0.001)


def stingers():
    """Win, lose and clear cues in the desert track's mode and instrumentation."""
    out = {}
    call = [('D5', .14), ('Eb5', .14), ('F#5', .14), ('A5', .45), ('G5', .15), ('F#5', .15), ('Eb5', .2), ('D5', 1.3)]
    end = 1.37
    ev = _ev(0, 'solo_vn_sus', call, 1.0, 0.25) + _ev(0, 'oboe_sus', call, 0.6, 0.25)
    ev += _ev(0, 'tpt_sus', [(s[:-1] + str(int(s[-1]) - 1), d) for s, d in call], 0.9, 0.25)
    ev += _ch(0.42, 'tbn_sus', 'D3 A3', 0.45, 0.7) + _ch(0.87, 'tbn_sus', 'Eb3 Bb3', 0.5, 0.7)
    ev += _ch(end, 'tbn_sus', 'D3 A3 D4', 1.3, 0.8, 0.4) + _ch(end, 'fhorn_sus', 'F#3 A3', 1.3, 0.7, 0.4)
    ev += _ch(end, 'vn_sus', 'F#5 A5 D6', 1.3, 0.4, 0.4, 0.05) + _ch(end, 'vc_sus', 'D3', 1.3, 0.8, 0.4)
    ev += _strum(end, 'D3 A3 D4 F#4 A4 D5', 1.2, 0.7) + _strum(0.42, 'D3 A3 D4 F#4', 0.4, 0.5)
    ev += [(0, perc('darb2a'), 0.5), (0.14, perc('darb3a'), 0.4), (0.28, perc('darb2b'), 0.5),
           (0.42, drum('frame1', 1.0, 0.8, 0.6), 1.0), (0.42, timp(50), 0.9),
           (0.87, drum('frame2', 1.0, 0.8, 0.6), 0.8), (1.02, perc('darb2a'), 0.5), (1.17, perc('darb2b'), 0.6),
           (end, timp(50, 1.8), 1.2), (end, drum('bigdrum1', 1.0, 1.1, 0.6), 1.0), (end, perc('crash2', 1.0, 2.2), 0.4),
           (end, perc('zill', 1.0, 1.4), 0.25)]
    out['desert_win'] = _finish(3.7, ev)

    fall = [('A4', .45), ('G4', .3), ('F#4', .45), ('Eb4', .45), ('D4', 1.2)]
    end = 1.65
    ev = _ev(0, 'solo_vn_sus', fall, 1.0, 0.35, 0.02) + _ev(0, 'clar_sus', fall, 0.7, 0.35, 0.02)
    ev += _ch(0, 'va_sus', 'D4 F#4', 1.1, 0.4, 0.3, 0.1) + _ch(1.2, 'va_sus', 'Eb4 G4', 0.45, 0.4, 0.2)
    ev += _ch(end, 'vc_sus', 'D3 A3', 1.2, 0.9, 0.5, 0.08) + _ch(end, 'tbn_sus', 'D3 A3', 1.1, 0.5, 0.5, 0.05)
    ev += _strum(end, 'D3 A3 D4', 1.2, 0.8)
    ev += [(0, drum('frame1', 0.9, 0.9, 0.6), 0.8), (end, timp(50, 1.8), 1.0), (end, perc('gong2', 0.9, 1.8), 0.4)]
    out['desert_lose'] = _finish(3.6, ev)

    call = [('A4', .12), ('D5', .12), ('Eb5', .12), ('F#5', .12), ('A5', .6)]
    end = 0.48
    ev = _ev(0, 'solo_vn_sus', call, 1.0, 0.25) + _ev(0, 'oboe_sus', call, 0.6, 0.25)
    ev += [(0, note('trumpet_stac', 62, 0.12, 0.1), 0.7), (0.24, note('trumpet_stac', 66, 0.12, 0.1), 0.7),
           (end, note('tpt_sus', 69, 0.6, 0.25), 0.9), (end, note('trumpet_stac', 69, 0.2, 0.1), 0.5)]
    ev += _ch(end, 'fhorn_sus', 'D3 F#3 A3', 0.6, 0.7) + _ch(end, 'tbn_stac', 'D3 A3', 0.4, 0.8, 0.15)
    ev += _strum(end, 'D3 A3 D4 F#4 A4', 0.7, 0.7)
    ev += [(j * 0.12, perc(('darb2a', 'darb3a', 'darb2b', 'darb3b')[j]), 0.5) for j in range(4)]
    ev += [(end, drum('frame1', 1.0, 0.8, 0.6), 1.0), (end, timp(50, 1.0), 1.0), (end, perc('crash_tight', 1.0, 1.0), 0.35)]
    out['desert_clear'] = _finish(1.6, ev, 0.28, 1.3)
    return out


# ================================================================== mastering
TRACKS = {'desert': (desert0, desert1, desert2), 'harbor': (harbor0, harbor1, harbor2)}
# leave room for gunfire in the upper midrange
POCKET = [(2200, -2.5, 0.9)]


def build(track, targets):
    global rng
    rng = np.random.default_rng(23)  # each track renders the same in any order
    _rr.clear()
    stems = []
    for fn, tgt in zip(TRACKS[track], targets):
        x = filt(fn(), 110, 11000, eq=POCKET, loop=True)
        x = comp(x, -14, 2.0, 0.15, loop=True)
        stems.append(x * (tgt / loudness(x)))
    out = []
    for x, tgt in zip(stems, targets):
        # cap each stem well under 0.89 so that 0.6 x the sum keeps headroom
        ceil = min(0.85, max(0.5, 5.5 * tgt))
        y = x
        for _ in range(8):
            z = limit(y, ceil, 0.1, loop=True)
            err = tgt / loudness(z)
            if abs(err - 1) < 0.01: break
            y = y * err
        out.append(z)
    return out
