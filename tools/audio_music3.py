"""Four 32-bar music tracks at 128 BPM, each as three synced stems that loop seamlessly.

frost: driving low strings, big taiko-like drums and glassy bells in D minor.
city:  a tense nocturnal pulse on analog bass and ticking percussion, with brass on top.
dam:   heavy industrial percussion, struck metal and growling low brass in D Phrygian.
boss:  the most intense track, with choir-like pads and full percussion.

Stem 0 carries the groove, the harmony and a melody, so it stands alone.
Stem 1 adds the driving ostinato and backbeat. Stem 2 adds the lead and the brass.
"""
import numpy as np
import audio_music2
from audio_dsp import (SR, n_, T, raw, rate, note, perc, swell, filt, body, comp, loopverb, rms, limit,
                       loudness, midi, fade, cut, decay, _onset, _level)
from audio_music2 import (BPM, BEAT, BARS, N, QUAL, m, melody, bars, progression, at, Bus, spic, sing, brass,
                          drum, grid, roll, eq, arc, echo, amp, section, part, _ev, _ch, _finish)

QUAL.update({'m7': (0, 3, 7, 10), '7': (0, 4, 7, 10), 'M7': (0, 4, 7, 11), 'dim': (0, 3, 6)})


# ------------------------------------------------------------------ helpers
def score(text): return melody(bars(text))


_kit = {}


def k(name, r=1.0, d=None, amt=0.0):
    """One hit from the percussion kit in orch/kit3."""
    key = (name, r, d, amt)
    if key not in _kit:
        x = raw('orch/kit3/' + name)
        if not name.startswith(('chimes', 'ratchet')): x = x[_onset(x, 0.15, 0.003):]
        x = rate(x, r)
        if d is not None: x = cut(x, d, out=d * 0.5)
        x = _level(x)
        _kit[key] = body(x, amt) if amt else x
    return _kit[key]


def ks(names, r=1.0, d=None, amt=0.0): return [k(n, r, d, amt) for n in names.split()]


def timp(n, d=1.4, amt=0.5):
    """Timpani tuned to note n between 100 and 200 Hz."""
    f = midi(n)
    while f < 100: f *= 2
    while f >= 200: f /= 2
    name, f0 = min((('timpani1', 121.5), ('timp_mid', 143.6), ('timp_hi', 169.2)), key=lambda t: abs(np.log(f / t[1])))
    return drum(name, round(f / f0, 3), d, amt)


def fold(n, lo):
    """Note n moved by octaves into [lo, lo + 12)."""
    return lo + (n - lo) % 12


def steps(bar):
    return [(j, bar * 4 + j / 4) for j in range(16)]


def sec(c): return section(int(c.at // 4))


def long_(bus, b, inst, n, beats, g=1.0, rel=0.3, att=0.1, most=4.0):
    """A held note, re-bowed or re-breathed when it outlasts the sample."""
    while beats > 0.2:
        l = min(beats, most)
        bus.play(b, inst, n, l, g, rel, att)
        b += l
        beats -= l


def counter(prog, lead, lo, hi, step=2.0, seed=1):
    """A smooth inner line on chord tones that keeps clear of seconds against the lead."""
    g = np.random.default_rng(seed)
    out, prev = [], (lo + hi) // 2
    b = 0.0
    while b < BARS * 4:
        c = at(prog, b)
        l = min(step, c.at + c.beats - b)
        over = [(n, min(b + l, b2 + l2) - max(b, b2)) for b2, n, l2 in lead if b2 < b + l and b2 + l2 > b]
        best = None
        for n in range(lo, hi + 1):
            if n % 12 not in c.pcs[:3]: continue
            cost = abs(n - prev) * 0.8 + (1.5 if n == prev else 0) + g.uniform(0, 1.2)
            if n % 12 == c.pcs[1]: cost -= 1.2
            for o, w in over:
                iv = (o - n) % 12
                if iv in (1, 11): cost += 6 * w
                elif iv in (2, 10): cost += 2.5 * w
                elif iv == 6: cost += 3 * w
                elif iv == 0: cost += 1.0 * w
                if o - n < 3: cost += 3 * w
            if best is None or cost < best[0]: best = (cost, n)
        out.append((b, best[1], l))
        prev = best[1]
        b += l
    return out


_syn = {}


def pluck(n, d=0.2, bright=1.0):
    """A short analog-style synth pluck: two detuned saws through a closing filter."""
    key = ('pluck', n, d, bright)
    if key not in _syn:
        t = T(d + 0.08)
        f = midi(n)
        x = np.zeros(len(t))
        for det in (-0.004, 0.004):
            ff = f * (1 + det)
            for h in range(1, int(min(24, 9000 / ff)) + 1):
                x += np.sin(2 * np.pi * ff * h * t + h) / h * np.exp(-t * (6 + 5 * h / bright))
        _syn[key] = _level(fade(x * np.minimum(1, t / 0.003) * np.exp(-t * 5), 0.06, 0))
    return _syn[key]


def hiss(d=0.25):
    """A burst of steam for the industrial kit."""
    key = ('hiss', d)
    if key not in _syn:
        x = filt(np.random.default_rng(5).standard_normal(n_(d)), 2500, 9000)
        _syn[key] = _level(fade(decay(x, 4 / d), d * 0.3, 0.01))
    return _syn[key]


def grit(x, drive=2.5):
    """Parallel saturation that thickens brass and bass."""
    s = rms(x) * 4 + 1e-9
    return x + 0.6 * s * np.tanh(drive * x / s) / drive * 1.5


def cymbals(bus, g=1.0, every=8, half=True, swells=True):
    for bar in range(0, BARS, every):
        bus.put(bar * 4, perc('crash2', 1.0, 2.6), g)
        if half and every == 8: bus.put(bar * 4 + 16, perc('cymbal', 1.0, 2.2), 0.6 * g)
        if swells: bus.put(bar * 4 - 1.4 / BEAT, swell(1.4), 0.8 * g)


def stabs(bus, c, pat, g=1.0, tuba=True, horn=True):
    """Low brass stabs on (beat, gain) pairs."""
    r = c.root(40)
    rr = fold(r, 48)
    voic = [fold(t, 52) for t in c.tones(52, 3)]
    for b, v in pat:
        if b >= c.beats: continue
        if tuba: bus.play(c.at + b, 'tuba_stac', r, 0.5, g * v, 0.12)
        bus.play(c.at + b, 'tbn_stac', rr, 0.5, g * v * 0.8, 0.12)
        bus.play(c.at + b, 'tbn_stac', rr + c.iv[1], 0.5, g * v * 0.6, 0.12)
        if horn: bus.play(c.at + b, 'fhorn_stac', voic[2], 0.5, g * v * 0.6, 0.12)


def horns(bus, c, g=0.5, att=0.12, lo=51):
    for t in c.tones(lo, 3):
        bus.play(c.at, 'fhorn_sus', fold(t, 50), c.beats - 0.12, g, 0.35, att)


# ================================================================== frost
FROST = progression('''
    Dm Dm C C         Bb Bb A A
    Dm Dm F C         Gm Gm Bb A
    Bb Bb F F         Gm Dm Eb A
    Dm C Bb A         Dm F Gm,Bb A
''')

F_THEME = score('''
    D5/2 E5/.5 F5/1.5 | A5/2.5 G5/.5 F5/.5 E5/.5 | E5/2 F5/.5 G5/1.5 | G5/2.5 -/.5 E5/.5 C5/.5
    D5/2 C5/.5 D5/1.5 | F5/2.5 E5/.5 D5/.5 Bb4/.5 | C#5/2 D5/.5 E5/1.5 | A4/2.5 -/1.5

    A5/1.5 G5/.5 F5/1 D5/1 | F5/.75 E5/.75 D5/.5 A4/1.5 -/.5 | C6/1.5 A5/.5 F5/1 A5/1 | G5/.75 F5/.75 E5/.5 C5/1.5 -/.5
    Bb5/1.5 A5/.5 G5/1 D5/1 | G5/.75 A5/.75 Bb5/.5 A5/1 G5/1 | F5/1.5 D5/.5 F5/1 Bb5/1 | A5/3 -/1

    F5/3 D5/1 | Bb4/4 | A5/3 F5/1 | C5/4
    Bb4/2 D5/2 | F5/3 D5/1 | G5/3 Eb5/1 | E5/3 -/1

    D6/1.5 A5/.5 A5/1 F5/.5 G5/.5 | G5/1.5 E5/.5 C6/1.5 -/.5 | Bb5/1.5 F5/.5 F5/1 D5/.5 F5/.5 | E5/1.5 C#5/.5 A5/1.5 -/.5
    D6/1.5 A5/.5 A5/1 C6/.5 D6/.5 | C6/1.5 A5/.5 F5/1 A5/1 | Bb5/1.5 G5/.5 F5/1 D5/1 | E5/2.5 -/.5 A4/.5 C#5/.5
''')
F_LOW = counter(FROST, F_THEME, 50, 64, 2.0, 3)


def taiko():
    big = ks('odaiko1 odaiko2 odaiko3', 1.0, 0.9, 0.7)
    mid = ks('chudaiko1 chudaiko2', 0.9, 0.6, 0.5)
    hi = ks('shime1 shime2', 1.15, 0.3, 0.2)
    ka = ks('ka1 ka2', 1.0, 0.25)
    return {'B': (big, 1.0), 'b': (big, 0.7), 'M': (mid, 0.85), 'm': (mid, 0.55), 'H': (hi, 0.7), 'h': (hi, 0.4),
            'K': (ka, 0.4), 'k': (ka, 0.25)}


def frost0():
    dr, low, mel, bell, pad = Bus(), Bus(), Bus(), Bus(), Bus()
    kit = taiko()
    groove = [['B..m..M.b.m.M.h.', 'B..m..M.b..mM.hm'], ['B.hM.hM.B.h.M.hm', 'B.hM.hM.b.hMM.hm'],
              ['B.......b...m...', 'B.......b..m..m.'], ['B.mM.mM.B.mM.mMm', 'B.mM.mM.B.mMM.MM']]
    for bar in range(BARS):
        o, s = bar * 4, section(bar)
        line = groove[s][bar % 2]
        if bar % 4 == 3: line = line[:8] + ('b...m.mm' if s == 2 else 'M.mMMmMM')
        if bar % 8 == 7: line = line[:8] + 'MmMMMmBB'
        grid(dr, o, line, kit)
        dr.put(o, drum('kick2', 1.0, 1.0, 0.8), 0.6)
        if bar % 8 == 0: dr.put(o, drum('impact', 1.0, 0.8), 0.5)
        if bar in (15, 23, 31): dr.put(o + 4 - 1.5 / BEAT, roll('timpani_roll', 1.5, 0.15, 0.9), 0.5)
    for c in FROST:
        s, r, bar = sec(c), c.root(46), int(c.at // 4)
        if c.at % 8 == 0 or s == 3: dr.put(c.at, timp(r), 0.45)
        third, fifth = c.iv[1], c.iv[2]
        fig = [[0, 0, 12, 0, 0, 12, 0, fifth], [0, 0, 12, 0, fifth, 0, 12, fifth], [0, -1, -1, fifth, -1, -1, 12, -1],
               [0, 0, 12, 0, fifth, 12, third, fifth]][s]
        for j, iv in enumerate(fig):
            b = j / 2
            if iv < 0 or b >= c.beats: continue
            g = 1.0 if j in (0, 3, 6) else 0.6
            spic(low, c.at + b, 'vc_spic', r + iv if r + iv <= 66 else r + iv - 12, g, s != 2)
            if j in (0, 3, 6): low.play(c.at + b, 'cb_spic', fold(r, 36), 0.6, g, 0.1)
            if s in (1, 3) and j in (2, 5, 7): spic(low, c.at + b + 0.25, 'vc_spic', r, 0.45)
        low.play(c.at, 'vc_trem_sus', fold(r, 47), c.beats - 0.1, 0.5, 0.3, 0.08)
        for t in c.tones(62, 2):
            long_(pad, c.at, 'bowvibe_sus', t, c.beats - 0.1, 0.6, 0.5, 0.3)
        # glassy bell figure
        a = c.arp(69, 6)
        pat = [(0, 0), (0.75, 2), (1.5, 3), (2.5, 4), (3, 2)] if s != 2 else [(0, 3), (1.5, 4), (3, 2)]
        for b, p in pat:
            if b < c.beats: bell.play(c.at + b, 'glass', fold(a[p], 72), 1.0, 1.0 if b == 0 else 0.7, 0.6)
        if bar % 2 == 0 and c.at % 4 == 0: bell.play(c.at, 'chime', fold(r, 64), 2, 0.8, 0.8)
    # cellos carry the theme an octave down so the base stem has its tune
    sing(mel, F_THEME, 'vc_sus', -12, 1.0, 0.25, 0.04)
    sing(mel, part(F_THEME, 2) + part(F_THEME, 3), 'va_sus', -12, 0.5, 0.25, 0.05)
    d = eq(dr, 135, 8000, 1.0, (350, -3, 0.7), (1200, 2, 1.0))
    l = eq(low, 130, 5000, 0.95, (300, -2, 0.7), amt=0.3)
    me = eq(mel, 160, 4500, 0.6, (2500, -2, 0.8))
    be = eq(echo(bell.done(), 0.75, 0.35, 3, 4000), 400, 8000, 0.32)
    p = eq(pad, 250, 4000, 0.22)
    return loopverb((d + l + me + p) * arc(0.95, 1.0, 0.85, 1.08) + be, 0.28, 2.2, 11)


def frost1():
    sn, ost, ost2, bell, ice = Bus(), Bus(), Bus(), Bus(), Bus()
    kit = taiko()
    kit.update({'X': ([perc('march1', 1.0, 0.4), perc('march2', 1.0, 0.35)], 1.0),
                'x': ([perc('march3', 1.0, 0.3), perc('march4', 1.0, 0.3)], 0.6),
                'g': ([perc('snare3', 1.0, 0.2), perc('snare4', 1.0, 0.2)], 0.35)})
    ice_kit = {'j': (ks('jingle1 jingle2', 1.0, 0.3), 0.5), 't': (k('tri1', 1.0, 0.3), 0.4), 'T': (k('tri2', 1.0, 1.0), 0.5)}
    cad = ['..h.X.hH..h.X.hh', 'h.hHX.hH.hhHX.hH', '........x.....h.', 'HhhHX.hHH.hhX.xX']
    figs = [[0, 2, 3, -1, 2, 3, 4, -1, 0, 2, 3, -1, 4, 3, 2, -1], [0, 3, 2, 3, 1, 3, 2, 3, 0, 4, 3, 4, 2, 4, 3, 2],
            [4, -1, 3, -1, 2, -1, 3, -1, 5, -1, 4, -1, 3, -1, 2, -1], [0, 2, 3, 4, 3, 2, 0, 3, 0, 2, 3, 5, 4, 3, 2, 1]]
    for bar in range(BARS):
        o, s = bar * 4, section(bar)
        line = cad[s]
        if bar % 4 == 3: line = line[:8] + ('x.....hh' if s == 2 else 'xhHhxhxX')
        if bar % 8 == 7:
            line = line[:8] + '........'
            sn.put(o + 2, roll('snare_roll', 2 * BEAT, 0.25, 1.0), 0.7)
        grid(sn, o, line, kit, 0.003)
        grid(ice, o, 'T.j.t.j.t.j.t.j.' if s != 2 else 'T.......t.......', ice_kit)
        if bar % 8 == 0: ice.put(o, perc('crash_tight', 1.0, 1.1), 1.2)
        for j, b in steps(bar):
            c = at(FROST, b)
            p = figs[s][j]
            if p < 0: continue
            a = c.arp(57, 6)
            acc = 1.0 if j in (0, 3, 6, 8, 11, 14) else 0.55
            spic(ost, b, 'va_spic', a[p], acc, s != 2)
            if s != 0 or j % 2 == 0: spic(ost2, b, 'vn_spic', fold(a[p] + 12, 72), acc, s != 2)
            if (s in (1, 3) and j in (0, 6, 12)) or (s == 2 and j % 4 == 0):
                bell.play(b, 'chime', fold(a[p], 72), 0.8, 0.9, 0.5)
            if s == 3 and j in (3, 11): bell.play(b, 'glock', fold(a[p], 84), 0.5, 0.5, 0.4)
    s_ = eq(sn, 180, 9000, 0.95, (260, -3, 0.6), (2500, -2, 0.8))
    a_ = eq(ost, 180, 6000, 1.0, (350, -2, 0.7), (2500, -2, 0.8))
    v_ = eq(ost2, 300, 6500, 0.55, (3000, -3, 0.8))
    be = eq(echo(bell.done(), 0.75, 0.3, 3, 4000), 500, 8000, 0.35)
    i_ = eq(ice, 2000, 10000, 0.16)
    return loopverb((s_ + a_ + v_ + be) * arc(0.95, 1.0, 0.85, 1.08) + i_, 0.24, 2.0, 12)


def frost2():
    lead, strings, low, bell, cym = Bus(), Bus(), Bus(), Bus(), Bus()
    A, B, C, D = (part(F_THEME, i) for i in range(4))
    sing(lead, A, 'vn_sus', 0, 1.0, 0.25, 0.04)
    sing(lead, A, 'air_sus', 0, 0.6, 0.2, 0.03)
    sing(strings, A, 'trombone_sus', -24, 0.6, 0.2, 0.03)
    sing(lead, B, 'vn_sus', 0, 1.0, 0.2, 0.03)
    brass(strings, B, -12, 0.9)
    sing(strings, B, 'va_sus', -12, 0.6, 0.2, 0.03)
    sing(lead, C, 'air_sus', 0, 1.0, 0.35, 0.08)
    sing(lead, C, 'solo_vn_sus', 0, 0.6, 0.35, 0.1)
    sing(strings, C, 'choir_sus', -12, 0.8, 0.4, 0.15)
    sing(lead, D, 'vn_sus', 0, 1.0, 0.2, 0.03)
    sing(lead, D, 'air_sus', 0, 0.5, 0.2, 0.03)
    brass(strings, D, -12, 1.0)
    sing(strings, D, 'va_sus', -12, 0.7, 0.2, 0.03)
    sing(strings, part(F_LOW, 3), 'tbn_sus', 0, 0.6, 0.25, 0.05)
    for b, n, l in A + C + D:
        if l >= 1.5:
            bell.play(b, 'chime', fold(n, 72), 1.5, 1.0, 0.8)
            bell.play(b, 'glock', fold(n, 84), 1.0, 0.5, 0.6)
    for c in FROST:
        s, r = sec(c), c.root(40)
        horns(low, c, 0.6 if s == 2 else 0.4, 0.3 if s == 2 else 0.1)
        if s == 2:
            low.play(c.at, 'tuba_sus', r, c.beats - 0.2, 0.7, 0.3, 0.15)
            continue
        stabs(low, c, {0: [(0, 1.0), (2.5, 0.7)], 1: [(0, 1.0), (1.5, 0.8), (3, 0.7)],
                       3: [(0, 1.0), (0.75, 0.7), (1.5, 0.9), (2.5, 0.7), (3.5, 0.8)]}[s])
    cymbals(cym)
    for bar in (0, 8, 24): cym.put(bar * 4 - 0.5, k('chimes_up'), 0.5)
    cym.put(64, k('chimes_dn'), 0.6)
    me = eq(lead, 250, 6500, 1.0, (2800, -3, 0.8))
    st = eq(strings, 150, 6000, 0.7, (300, -2, 0.7), (2500, -2.5, 0.8))
    br = eq(low, 130, 5000, 0.55, (300, -2, 0.8), amt=0.3)
    be = eq(echo(bell.done(), 0.75, 0.3, 3, 4000), 500, 8000, 0.3)
    cy = eq(cym, 400, 9000, 0.3)
    return loopverb((me + st + br + be) * arc(0.95, 1.0, 0.9, 1.08) + cy, 0.32, 2.4, 13)


# ================================================================== city
CITY = progression('''
    Dm7 Dm7 BbM7 A7      Dm7 Dm7 Gm7 A7
    Gm7 Gm7 Dm7 Dm7      BbM7 Gm7 EbM7 A7
    BbM7 BbM7 Am7 Am7    Gm7 Gm7 A7 A7
    Dm7 C BbM7 A7        Dm7 F Gm7,Bb A7
''')

C_THEME = score('''
    -/.5 A4/.5 C5/.5 D5/1.5 C5/.5 A4/.5 | F4/2.5 -/1.5 | -/.5 A4/.5 Bb4/.5 D5/1.5 C5/.5 Bb4/.5 | A4/2.5 -/1.5
    -/.5 A4/.5 C5/.5 D5/1 F5/1 E5/.5 | D5/1.5 C5/.5 A4/1.5 -/.5 | Bb4/1.5 A4/.5 G4/1 F4/1 | E4/2.5 -/1.5

    D5/1.5 C5/.5 Bb4/1 G4/1 | -/.5 G4/.5 Bb4/.5 D5/1.5 -/1 | C5/1.5 A4/.5 F4/1 A4/1 | -/.5 A4/.5 C5/.5 D5/1.5 -/1
    D5/1.5 C5/.5 Bb4/1 A4/1 | Bb4/1.5 A4/.5 G4/1 Bb4/1 | D5/1.5 Bb4/.5 G4/2 | G4/1.5 E4/.5 C#5/1.5 -/.5

    A4/3 F4/1 | D5/3 -/1 | C5/3 A4/1 | E4/3 -/1
    F4/2 G4/2 | Bb4/3 A4/1 | G4/3 E4/1 | A4/3 -/1

    D5/.75 D5/.75 C5/.5 A4/1 C5/1 | E5/.75 D5/.75 C5/.5 G4/1.5 -/.5 | D5/.75 D5/.75 C5/.5 Bb4/1 A4/1 | G4/.75 A4/.75 C#5/.5 E5/1.5 -/.5
    F5/.75 E5/.75 D5/.5 A4/1 D5/1 | C5/.75 A4/.75 F4/.5 A4/1 C5/1 | Bb4/1 D5/1 D5/.5 C5/.5 Bb4/1 | A4/2.5 -/1.5
''')
C_LOW = counter(CITY, C_THEME, 50, 62, 2.0, 5)

# analog bass riff: (step, semitones, beats); 't' marks the chord's third, 's' its seventh
C_RIFF = [
    [(0, 0, .5), (3, 0, .25), (6, 12, .4), (8, 0, .5), (10, 0, .25), (11, 7, .4), (14, 's', .4)],
    [(0, 0, .5), (2, 0, .25), (3, 12, .4), (6, 0, .4), (8, 0, .25), (9, 0, .25), (11, 't', .4), (12, 7, .4), (14, 12, .4)],
    [(0, 0, 1.5), (6, 0, .5), (8, 7, 1.0), (14, 12, .4)],
    [(0, 0, .4), (2, 12, .25), (3, 0, .4), (6, 12, .4), (8, 0, .4), (10, 12, .25), (11, 0, .4), (13, 7, .25), (14, 's', .4)],
]


def iv_of(c, iv):
    if iv == 't': return c.iv[1]
    if iv == 's': return c.iv[3] if len(c.iv) > 3 else 12
    return iv


def city0():
    dr, tick, bass, mel, pad = Bus(), Bus(), Bus(), Bus(), Bus()
    kick = k('kick', 1.0, 0.45, 0.9)
    kit = {'K': (kick, 1.0), 'k': (kick, 0.7), 'R': (ks('rim1 rim2', 1.0, 0.25), 0.7),
           'L': (ks('pound1 pound2', 1.0, 0.5, 0.5), 0.6)}
    tk = {'t': (ks('tick1 tick2', 1.0, 0.15), 0.6), 'T': (k('tick3', 0.9, 0.15), 0.7),
          'h': (k('hat3', 1.0, 0.1), 0.35), 'H': (ks('hat1 hat2', 1.0, 0.12), 0.6), 's': (k('stick1', 1.0, 0.15), 0.6)}
    groove = ['K.....k.K.k.....', 'K..k..k.K.k..k..', 'K.......k.......', 'K..k..K.K.k..K..']
    for bar in range(BARS):
        o, s = bar * 4, section(bar)
        line = groove[s]
        if bar % 8 == 7: line = line[:8] + 'K.k.LLLL'
        grid(dr, o, line, kit, 0.002)
        grid(dr, o, '....R.......R...' if s != 2 else '........R.......', kit, 0.003)
        grid(tick, o, 'T.h.t.h.T.h.t.hh' if s != 2 else 'T...t...T...t...', tk, 0.002)
        if s in (1, 3): grid(tick, o, '..s....s..s...s.', tk, 0.002)
        if bar % 8 == 0: dr.put(o, drum('impact', 1.0, 0.8), 0.5)
    for c in CITY:
        s, r = sec(c), c.root(36)
        for j, iv, l in C_RIFF[s]:
            b = j / 4
            if b >= c.beats: continue
            n = r + iv_of(c, iv)
            bass.play(c.at + b, 'sbass_sus', n if n <= 52 else n - 12, min(l, c.beats - b), 1.0 if j % 8 == 0 else 0.8, 0.06, hum=0.002)
        tones = c.tones(57, 3) + ([fold(c.pc + c.iv[3], 60)] if len(c.iv) > 3 else [])
        for t in tones: pad.play(c.at, 'va_sus', t, c.beats - 0.1, 0.5, 0.4, 0.25)
        if c.at % 8 == 0: pad.put(c.at + 1.5, pluck(fold(c.pc + 7, 69), 0.3, 0.7), 0.5)
    # a smoky tenor sax states the theme in the base stem
    sing(mel, C_THEME, 'sax_sus', 0, 1.0, 0.15, 0.02)
    d = eq(dr, 135, 8000, 0.9, (350, -3, 0.7), (1200, 2, 1.0))
    t_ = eq(tick, 800, 10000, 0.28)
    b_ = eq(grit(bass.done(), 3), 120, 4000, 1.15, (300, -2, 0.7), (700, 3, 1.0), amt=0.5)
    me = eq(echo(mel.done(), 0.75, 0.25), 180, 4500, 0.6, (2500, -2, 0.8))
    p = eq(pad, 200, 3000, 0.28)
    return loopverb((d + b_ + me + p) * arc(0.95, 1.0, 0.85, 1.08) + t_, 0.22, 1.9, 21)


def city1():
    sn, hat, syn, ost, pizz = Bus(), Bus(), Bus(), Bus(), Bus()
    kit = {'X': (ks('snare1 snare2', 1.0, 0.4, 0.3), 1.0), 'g': ([perc('snare3', 1.0, 0.2), perc('snare4', 1.0, 0.2)], 0.35),
           'x': ([perc('march3', 1.0, 0.3), perc('march4', 1.0, 0.3)], 0.6)}
    hk = {'h': (k('hat3', 1.0, 0.1), 0.4), 'H': (ks('hat1 hat2', 1.0, 0.12), 0.8), 'O': (k('ohat', 1.0, 0.35), 0.7),
          'C': ([perc('clap1', 1.0, 0.3), perc('clap2', 1.0, 0.3)], 1.0), 't': (k('tick3', 1.1, 0.12), 0.6)}
    cad = ['....X..g.g..X..g', '..g.X..g.g.gX.gx', '....X..g....X..g', 'x.g.X.gx.gx.X.gx']
    figs = [[0, -1, 2, 3, -1, 2, 4, -1, 0, -1, 2, 3, -1, 4, 3, 2], [0, 2, 3, 4, 3, 2, 0, 2, 3, 5, 4, 3, 2, 3, 4, 2],
            [0, -1, 2, -1, 3, -1, 4, -1, 5, -1, 4, -1, 3, -1, 2, -1], [0, 3, 2, 4, 0, 3, 2, 5, 0, 3, 2, 4, 5, 4, 3, 2]]
    for bar in range(BARS):
        o, s = bar * 4, section(bar)
        line = cad[s]
        if bar % 4 == 3: line = line[:8] + ('X.....gg' if s == 2 else 'x.gxgxXX')
        grid(sn, o, line, kit, 0.002)
        grid(hat, o, 'HhHhHhHhHhHhHhO.' if s != 2 else 'H.h.H.h.H.h.H.O.', hk, 0.002)
        if s in (1, 3): grid(hat, o, '....C.......C...', hk, 0.004)
        if s == 3: grid(hat, o, 't..t..t...t..t..', hk, 0.002)
        if bar % 8 == 0: hat.put(o, k('choke'), 1.5)
        for j, b in steps(bar):
            c = at(CITY, b)
            p = figs[s][j]
            a = c.arp(60, 6)
            acc = 1.0 if j in (0, 3, 6, 10, 12) else 0.6
            if p >= 0:
                syn.put(b, pluck(a[p], 0.18, 1.3 if s == 3 else 1.0), acc)
                if s in (1, 3): spic(ost, b, 'va_spic', a[p] if a[p] <= 79 else a[p] - 12, acc)
            if j in (0, 3, 6, 8, 11, 14) and (s != 2 or j in (0, 6, 8, 14)):
                pizz.play(b, 'vc_pizz', fold(a[[0, 2, 1][j % 3]], 50), 0.5, acc, 0.2)
    s_ = eq(sn, 170, 9000, 1.0, (260, -3, 0.6), (2500, -2, 0.8))
    h_ = eq(hat, 1500, 11000, 0.25)
    y_ = eq(echo(syn.done(), 0.75, 0.35, 3, 3000), 200, 6000, 0.9, (2500, -2, 0.8))
    a_ = eq(ost, 180, 6000, 0.7, (350, -2, 0.7), (2500, -2, 0.8))
    p_ = eq(pizz, 150, 5000, 0.5, amt=0.2)
    return loopverb((s_ + y_ + a_ + p_) * arc(1.0, 1.0, 1.15, 1.05) + h_, 0.2, 1.7, 22)


def city2():
    lead, low, strings, cym = Bus(), Bus(), Bus(), Bus()
    A, B, C, D = (part(C_THEME, i) for i in range(4))
    brass(lead, A, 0, 1.0)
    brass(lead, A, -12, 0.7, 'trombone_sus', 'trombone_stac')
    brass(lead, B, 0, 1.0)
    brass(lead, B, -12, 0.8, 'trombone_sus', 'trombone_stac')
    sing(strings, B, 'vn_sus', 12, 0.7, 0.2, 0.03)
    sing(lead, C, 'tpt_sus', 0, 1.0, 0.3, 0.06)
    sing(low, C, 'trombone_sus', -12, 0.7, 0.3, 0.08)
    sing(strings, C, 'vn_sus', 12, 0.6, 0.35, 0.1)
    brass(lead, D, 0, 1.0)
    brass(lead, D, -12, 0.8, 'trombone_sus', 'trombone_stac')
    sing(strings, D, 'vn_sus', 12, 0.9, 0.2, 0.03)
    sing(strings, part(C_LOW, 3), 'va_sus', 12, 0.6, 0.25, 0.05)
    for c in CITY:
        s = sec(c)
        if s == 2:
            horns(low, c, 0.6, 0.3)
            continue
        pat = {0: [(0, 1.0), (2.75, 0.7)], 1: [(0, 1.0), (0.75, 0.6), (2.75, 0.8), (3.5, 0.7)],
               3: [(0, 1.0), (0.75, 0.8), (1.5, 0.9), (2.75, 0.7), (3.5, 0.8)]}[s]
        stabs(low, c, pat)
        # tight trumpet section hits answer the lead
        if s in (1, 3) or int(c.at // 4) % 2:
            for b, v in pat[1:]:
                if b < c.beats:
                    for t in c.tones(62, 3): low.play(c.at + b, 'trumpet_stac', t, 0.4, v * 0.4, 0.1)
        if s == 3: horns(low, c, 0.35)
    cymbals(cym)
    me = eq(lead, 150, 4800, 1.0, (300, -2, 0.7), (2200, -5, 1.0))
    br = eq(low, 130, 4500, 0.8, (300, -2, 0.8), (2200, -4, 1.0), amt=0.3)
    st = eq(strings, 250, 5000, 0.35, (2500, -4, 0.9))
    cy = eq(cym, 400, 9000, 0.28)
    return loopverb((me + st + br) * arc(0.95, 1.0, 0.9, 1.08) + cy, 0.26, 2.0, 23)


# ================================================================== dam
DAM = progression('''
    Dm Dm Eb Dm       Dm Dm Cm Dm
    Gm Gm Eb Eb       Dm Dm Bb A
    Bb Bb Cm Cm       Gm Gm Eb A
    Dm Eb Dm Cm       Bb Gm Eb,Cm A
''')

# written in the trombones' register
D_THEME = score('''
    D3/1.5 D3/.5 F3/1 E3/.5 Eb3/.5 | D3/2.5 -/1.5 | Eb3/1.5 Eb3/.5 G3/1 F3/.5 Eb3/.5 | D3/2.5 -/1.5
    D3/1.5 D3/.5 F3/1 G3/.5 A3/.5 | A3/1.5 G3/.5 F3/1.5 -/.5 | G3/1.5 F3/.5 Eb3/1 C3/1 | D3/2.5 -/1.5

    G3/1.5 G3/.5 Bb3/1 A3/.5 G3/.5 | D4/2.5 Bb3/.5 A3/.5 G3/.5 | G3/1.5 G3/.5 Bb3/1 Ab3/.5 G3/.5 | Eb4/2.5 -/1.5
    D4/1.5 A3/.5 A3/1 F3/1 | F3/.75 G3/.75 A3/.5 D4/1.5 -/.5 | D4/1.5 Bb3/.5 F3/1 Bb3/1 | A3/2.5 -/1.5

    F3/3 D3/1 | Bb3/4 | G3/3 Eb3/1 | C4/4
    Bb3/2 A3/1 G3/1 | D4/3 -/1 | Eb4/2 Bb3/2 | C#4/3 -/1

    D4/.75 D4/.75 A3/.5 D4/1 C4/.5 A3/.5 | Bb3/.75 Bb3/.75 G3/.5 Eb4/1.5 -/.5 | D4/.75 D4/.75 A3/.5 F4/1 E4/.5 D4/.5 | Eb4/1.5 C4/.5 G3/1.5 -/.5
    D4/1.5 C4/.5 Bb3/1 F3/1 | G3/.75 Bb3/.75 D4/.5 D4/1 Bb3/1 | Bb3/1 G3/1 C4/1 Eb4/1 | C#4/2.5 -/1.5
''')


def growl(bus, line, shift=0, g=1.0):
    """Flutter-tongued low trombone, re-attacked on long notes."""
    for b, n, l in line:
        n = n + shift
        while n > 55: n -= 12
        while n < 41: n += 12
        if l <= 0.5: bus.play(b, 'trombone_stac', n, l, g, 0.1)
        long_(bus, b, 'buzz_sus', n, l * 0.95, g * (0.6 if l <= 0.5 else 1.0), 0.12, 0.0, 2.0)


def dam0():
    dr, metal, low, mel = Bus(), Bus(), Bus(), Bus()
    kick = k('kickb', 1.0, 0.5, 1.0)
    pound = ks('pound1 pound2', 0.85, 0.6, 0.7)
    kit = {'K': (kick, 1.0), 'k': (kick, 0.75), 'P': (pound, 0.9), 'p': (pound, 0.55), 'S': (k('slam', 1.0, 0.7, 0.4), 0.8)}
    mk = {'A': (ks('anvil2 anvil3', 0.8, 0.5), 0.8), 'a': (k('anvil3', 1.0, 0.25), 0.4),
          'B': (ks('brake1 brake2', 0.8, 0.5), 0.8), 'c': (k('cowbell', 0.8, 0.2), 0.5),
          'C': (ks('clang3 clang5', 0.8, 0.6), 0.8), 'h': (hiss(0.3), 0.5)}
    groove = [['K..k..K.P...k.p.', 'K..k..K.P..kp.p.'], ['K.kk..K.P.k.K.pp', 'K.kk..K.P.k.PpP.'],
              ['K.......P.......', 'K.......P.....p.'], ['K.kkP.k.K.kkP.pp', 'K.kkP.k.K.kPPpPP']]
    for bar in range(BARS):
        o, s = bar * 4, section(bar)
        line = groove[s][bar % 2]
        if bar % 8 == 7: line = line[:8] + 'PpPPpPSS'
        grid(dr, o, line, kit, 0.002)
        dr.put(o, k('odaiko1', 0.9, 0.9, 0.8), 0.7)
        grid(metal, o, ['....A..c....B.c.', '..c.A..c..c.B.cA', '....C.......h...', 'c.c.A.cBc.c.A.cB'][s], mk, 0.002)
        if bar % 4 == 3: metal.put(o + 3, hiss(0.5), 0.6)
        if bar % 8 == 7: metal.put(o + 2.5, k('ratchet'), 0.5)
        if bar % 8 == 0:
            dr.put(o, k('slam', 0.9, 0.8, 0.5), 0.8)
            metal.put(o, k('boom', 1.0, 2.2), 0.8)
    for c in DAM:
        s, r = sec(c), c.root(40)
        fig = [[(0, 0, 1.2), (1.5, 0, .4), (3, 0, .4), (3.5, 1 if c.pc == 2 else 7, .4)],
               [(0, 0, .6), (.75, 0, .4), (1.5, 0, .5), (2.5, 7, .4), (3, 0, .4), (3.5, 12, .4)],
               [(0, 0, 3.8)],
               [(0, 0, .5), (.5, 0, .2), (.75, 0, .5), (1.5, 7, .4), (2, 0, .5), (2.5, 0, .2), (2.75, 0, .5), (3.5, 12, .4)]][s]
        for b, iv, l in fig:
            if b >= c.beats: continue
            n = r + iv if r + iv <= 53 else r + iv - 12
            g = 1.0 if b in (0, 1.5, 2) else 0.75
            if s == 2: long_(low, c.at, 'tuba_sus', r, l, 0.9, 0.3, 0.1)
            else:
                low.play(c.at + b, 'sbass_sus', n, l, g, 0.06, hum=0.002)
                low.play(c.at + b, 'trombone_stac', fold(n, 43), 0.4, g * 0.7, 0.1)
                low.play(c.at + b, 'cb_spic', fold(n, 36), 0.5, g * 0.8, 0.1)
        low.play(c.at, 'vc_trem_sus', fold(r, 47), c.beats - 0.1, 0.5, 0.3, 0.1)
        low.play(c.at, 'vc_trem_sus', fold(r + 7, 50), c.beats - 0.1, 0.35, 0.3, 0.1)
    # growling trombones and cellos carry the theme
    growl(mel, D_THEME, 0, 0.8)
    sing(mel, D_THEME, 'vc_sus', 0, 0.8, 0.2, 0.03)
    d = eq(grit(dr.done(), 2), 130, 8000, 1.1, (350, -3, 0.7), (1200, 2, 1.0))
    mt = eq(metal, 400, 8000, 0.32, (3000, -3, 0.8))
    l = eq(grit(low.done(), 3), 125, 4500, 0.95, (300, -2, 0.7), (700, 2, 1.0), amt=0.5)
    me = eq(mel, 140, 4500, 0.75, (2500, -2, 0.8), amt=0.3)
    return loopverb((d + l + me) * arc(0.95, 1.0, 0.85, 1.08) + mt, 0.24, 2.0, 31)


def dam1():
    sn, metal, gtr, ost = Bus(), Bus(), Bus(), Bus()
    kit = {'X': (ks('snare1 snare2', 0.9, 0.45, 0.3), 1.0), 'x': ([perc('march1', 0.9, 0.4), perc('march2', 0.9, 0.35)], 0.7),
           'g': ([perc('snare3', 1.0, 0.2), perc('snare4', 1.0, 0.2)], 0.4)}
    mk = {'A': (ks('anvil2 anvil3', 1.0, 0.4), 0.9), 'B': (ks('brake2 brake3', 1.0, 0.5), 0.8),
          'C': (ks('clang1 clang2 clang4', 1.0, 0.5), 0.9), 'c': (k('cowbell', 1.0, 0.2), 0.5),
          'r': (k('ride', 1.0, 0.4), 0.5), 'R': (k('bellride', 1.0, 0.5), 0.6)}
    cad = ['....X..g..x.X..g', '..g.X.xg.gx.X.xg', '........X.......', 'x.g.X.xgx.gxX.xX']
    chug = ['X..x..X.x..x.x..', 'X.xx..X.x.xx.xX.', 'X...............', 'X.xxX.xxX.xxXxX.']
    for bar in range(BARS):
        o, s = bar * 4, section(bar)
        line = cad[s]
        if bar % 4 == 3: line = line[:8] + ('X.....gg' if s == 2 else 'xgxgxXXX')
        grid(sn, o, line, kit, 0.002)
        grid(metal, o, ['..c...C...c...A.', 'c.c.A.cC.cB.c.A.', 'C.......B.......', 'R.cCA.cBR.cCA.CB'][s], mk, 0.002)
        if s in (1, 3): grid(metal, o, 'r.r.r.r.r.r.r.r.', mk, 0.002)
        if bar % 8 == 0: metal.put(o, k('smack', 1.0, 1.6), 1.2)
        for j, b in steps(bar):
            c = at(DAM, b)
            r = c.root(45)
            ch = chug[s][j]
            if c.beats < 4 and b == c.at: ch = 'X'
            if ch != '.':
                ln = 3.5 if s == 2 else 0.6 if ch == 'X' else 0.2
                for iv in (0, 7, 12): gtr.play(b + iv * 0.002, 'eguitar', r + iv, ln, 1.0 if ch == 'X' else 0.6, 0.06, hum=0.003)
            a = c.arp(57, 6)
            p = [[0, -1, 0, 2, -1, 0, 3, -1, 0, -1, 0, 2, -1, 3, 2, -1], [0, 0, 3, 0, 0, 2, 0, 3, 0, 0, 4, 0, 3, 2, 1, 2],
                 [0, -1, -1, -1, 2, -1, -1, -1, 3, -1, -1, -1, 2, -1, -1, -1], [0, 3, 0, 3, 1, 4, 1, 4, 2, 5, 2, 5, 4, 3, 2, 1]][s][j]
            if p >= 0: spic(ost, b, 'va_spic', a[p], 1.0 if j in (0, 3, 6, 8, 11, 14) else 0.6, s != 2)
    s_ = eq(grit(sn.done(), 2), 170, 9000, 1.0, (260, -3, 0.6), (2500, -2, 0.8))
    mt = eq(metal, 500, 8500, 0.45, (3000, -3, 0.8))
    g_ = eq(amp(gtr.done(), 8.0), 140, 4500, 0.85)
    a_ = eq(ost, 180, 6000, 0.7, (350, -2, 0.7), (2500, -2, 0.8))
    return loopverb((s_ + g_ + a_) * arc(0.95, 1.0, 0.85, 1.08) + mt, 0.22, 1.9, 32)


def dam2():
    lead, low, strings, bell, cym = Bus(), Bus(), Bus(), Bus(), Bus()
    A, B, C, D = (part(D_THEME, i) for i in range(4))
    brass(lead, A, 0, 1.0, 'trombone_sus', 'trombone_stac')
    brass(lead, A, 12, 0.8, 'trombone_sus', 'trombone_stac')
    brass(lead, B, 0, 1.0, 'trombone_sus', 'trombone_stac')
    brass(lead, B, 12, 1.0)
    sing(strings, B, 'vn_sus', 24, 0.8, 0.2, 0.03)
    sing(lead, C, 'trombone_sus', 0, 1.0, 0.3, 0.06)
    sing(lead, C, 'tpt_sus', 12, 0.6, 0.3, 0.08)
    sing(strings, C, 'vn_sus', 24, 0.7, 0.35, 0.1)
    brass(lead, D, 0, 1.0, 'trombone_sus', 'trombone_stac')
    brass(lead, D, 12, 1.0)
    sing(strings, D, 'vn_sus', 24, 1.0, 0.2, 0.03)
    sing(strings, D, 'va_sus', 12, 0.7, 0.2, 0.03)
    for c in DAM:
        s, r = sec(c), c.root(40)
        if c.at % 8 == 0 or s == 3: bell.play(c.at, 'toll', fold(r, 60), 3, 1.0, 0.8)
        if s == 2:
            horns(low, c, 0.6, 0.3)
            low.play(c.at, 'trombone_sus', fold(r, 46), c.beats - 0.2, 0.7, 0.3, 0.15)
            continue
        pat = {0: [(0, 1.0), (1.5, 0.8)], 1: [(0, 1.0), (0.75, 0.7), (1.5, 0.9), (3, 0.8)],
               3: [(0, 1.0), (0.75, 0.8), (1.5, 0.9), (2, 0.8), (2.75, 0.7), (3.5, 0.8)]}[s]
        stabs(low, c, pat)
        for b, v in pat[:2]:
            if b < c.beats: low.play(c.at + b, 'buzz_sus', fold(r, 43), 1.0, v * 0.8, 0.15)
        if s in (1, 3): horns(low, c, 0.4)
    cymbals(cym)
    for bar in (0, 16, 24): cym.put(bar * 4, k('timpcym'), 0.8)
    cym.put(64, perc('gong2', 0.9, 3.5), 0.6)
    me = eq(grit(lead.done(), 1.5), 140, 6000, 1.0, (300, -2, 0.7), (2500, -2.5, 0.8), amt=0.25)
    br = eq(grit(low.done(), 2), 130, 5000, 0.65, (300, -2, 0.8), amt=0.35)
    st = eq(strings, 250, 6000, 0.4, (3000, -3, 0.8))
    be = eq(bell, 300, 6000, 0.25)
    cy = eq(cym, 400, 9000, 0.3)
    return loopverb((me + st + br + be) * arc(0.95, 1.0, 0.9, 1.08) + cy, 0.28, 2.2, 33)


# ================================================================== boss
BOSS = progression('''
    Dm Bb Gm A        Dm Bb Edim A
    Dm F C A          Gm Dm Eb A
    Bb Gm Dm Dm       Eb Cm Gm A
    Dm Bb F C         Gm Bb Edim,Gm A
''')

B_THEME = score('''
    D5/.5 D5/.5 A4/.5 D5/1 E5/.5 F5/1 | F5/.5 F5/.5 D5/.5 F5/1 E5/.5 D5/1 | G5/.5 G5/.5 D5/.5 G5/1 A5/.5 Bb5/1 | A5/1.5 G5/.5 E5/1 C#5/1
    D5/.5 D5/.5 A4/.5 D5/1 E5/.5 F5/1 | Bb5/1.5 A5/.5 F5/1 D5/1 | E5/.5 G5/.5 Bb5/1 G5/1 E5/1 | C#5/1 E5/1 A5/1.5 -/.5

    A5/1.5 F5/.5 D5/1 A5/1 | C6/1.5 A5/.5 F5/1 A5/1 | G5/1.5 E5/.5 C5/1 G5/1 | A5/.75 G5/.75 E5/.5 C#5/1 E5/1
    Bb5/1.5 A5/.5 G5/1 D5/1 | A5/1.5 G5/.5 F5/1 D5/1 | G5/.75 Bb5/.75 G5/.5 Eb5/1 G5/1 | A5/3 -/1

    D5/3 F5/1 | G5/3 D5/1 | F5/2 E5/1 D5/1 | A4/4
    Bb4/2 Eb5/2 | G5/3 Eb5/1 | Bb5/2 A5/1 G5/1 | A5/2 C#6/1.5 -/.5

    D6/.5 D6/.5 A5/.5 D6/1 C6/.5 A5/1 | Bb5/.5 Bb5/.5 F5/.5 Bb5/1 C6/.5 D6/1 | C6/.5 C6/.5 A5/.5 C6/1 A5/.5 F5/1 | G5/1.5 E5/.5 C5/1 E5/1
    G5/.5 G5/.5 D5/.5 G5/1 A5/.5 Bb5/1 | D6/1.5 C6/.5 Bb5/1 F5/1 | G5/.5 Bb5/.5 G5/1 Bb5/1 D6/1 | C#6/1.5 A5/.5 E5/1 C#5/.5 E5/.5
''')
B_LOW = counter(BOSS, B_THEME, 50, 62, 2.0, 7)


def choir(bus, c, g=0.6, lo=55, att=0.12, men=True):
    for t in c.tones(lo, 3): bus.play(c.at, 'choir_sus', t, c.beats - 0.05, g, 0.4, att)
    if men: long_(bus, c.at, 'voice_sus', fold(c.pc, 46), c.beats - 0.1, g * 0.8, 0.3, att)


def chant(bus, line, g=1.0):
    """Short choral stabs for quick notes, held voices for long ones."""
    for b, n, l in line:
        bus.play(b, 'choir_sus', n, l * (0.7 if l <= 0.5 else 0.95), g, 0.15 if l <= 0.5 else 0.3, 0.01)


def boss0():
    dr, low, ch, mel = Bus(), Bus(), Bus(), Bus()
    big = [drum('bigdrum1', 1.0, 0.9, 0.6), drum('bigdrum2', 1.0, 0.9, 0.6), drum('bigdrum3', 1.0, 0.9, 0.6)]
    tk = ks('odaiko1 odaiko2', 1.1, 0.7, 0.6)
    lo = [drum('tomlo1', 1.0, 0.6), drum('tomlo2', 1.0, 0.6)]
    hi = [drum('tomhi1', 1.0, 0.5), drum('tomhi2', 1.0, 0.5)]
    kit = {'B': (big, 1.0), 'b': (big, 0.75), 'T': (tk, 0.85), 'L': (lo, 0.75), 'l': (lo, 0.5), 'H': (hi, 0.7), 'h': (hi, 0.45)}
    groove = [['B.hl.lT.B.hlT.lh', 'B.hl.lT.b.lLT.Ll'], ['B.lT.lT.B.lT.lTh', 'B.lT.lT.b.lTLlLL'],
              ['B.....l.B...l...', 'B.....l.B..l..ll'], ['BhlT.lThBhlT.lTL', 'BhlT.lThB.lTLlLL']]
    for bar in range(BARS):
        o, s = bar * 4, section(bar)
        line = groove[s][bar % 2]
        if bar % 4 == 3: line = line[:8] + ('B...l.lL' if s == 2 else 'HhHlLlLL')
        if bar % 8 == 7: line = 'B.lTHhHlLlLLTLTT'
        grid(dr, o, line, kit)
        dr.put(o, drum('kick2', 1.0, 1.0, 0.8), 0.7)
        if s != 2: dr.put(o + 2, drum('kick2', 1.0, 0.8, 0.8), 0.5)
        if bar % 4 == 0: dr.put(o, drum('impact', 1.0, 0.8), 0.6 if bar % 8 == 0 else 0.4)
        if bar % 8 == 7: dr.put(o + 4 - 1.6 / BEAT, roll('timpani_roll', 1.6, 0.15, 0.9), 0.6)
    for c in BOSS:
        s, r = sec(c), c.root(46)
        dr.put(c.at, timp(r), 0.55)
        if s != 2:
            for b in (1.5, 2.5, 3.5):
                if b < c.beats: dr.put(c.at + b, timp(r + (c.iv[2] if b == 2.5 else 0), 0.7), 0.35)
        fig = [0, 0, 12, 0, 0, 12, 0, 0, 0, 0, 12, 0, c.iv[2], 0, c.iv[1], 0]
        for j in range(16):
            b = j / 4
            if b >= c.beats: continue
            if s == 2 and j % 4 and j not in (6, 14): continue
            if s == 0 and j in (4, 9, 13): continue
            acc = 1.0 if j in (0, 3, 6, 8, 11, 14) else 0.55
            spic(low, c.at + b, 'vc_spic', r + fig[j] if r + fig[j] <= 66 else r, acc)
            if acc == 1.0: low.play(c.at + b, 'cb_spic', fold(r, 36), 0.5, 1.0, 0.1)
        low.play(c.at, 'vc_trem_sus', fold(r, 47), c.beats - 0.1, 0.45, 0.25, 0.06)
        choir(ch, c, 0.6 if s != 2 else 0.8, 55, 0.1 if s != 2 else 0.25)
    sing(mel, B_THEME, 'vc_sus', -12, 1.0, 0.2, 0.03)
    sing(mel, part(B_THEME, 2) + part(B_THEME, 3), 'va_sus', -12, 0.5, 0.2, 0.04)
    d = eq(dr, 135, 8000, 1.1, (350, -3, 0.7), (1200, 2, 1.0))
    l = eq(low, 130, 5000, 0.9, (300, -2, 0.7), amt=0.3)
    c_ = eq(ch, 180, 5000, 0.55, (300, -2, 0.7))
    me = eq(mel, 160, 4500, 0.55, (2500, -2, 0.8))
    return loopverb((d + l + me) * arc(1.0, 1.02, 0.88, 1.08) + c_ * arc(0.9, 1.0, 1.2, 1.05), 0.26, 2.0, 41)


def boss1():
    sn, ost, ost2, metal, gtr = Bus(), Bus(), Bus(), Bus(), Bus()
    hard = [perc('march1', 1.0, 0.4), perc('march2', 1.0, 0.35)]
    kit = {'X': (hard, 1.0), 'x': ([perc('march3', 1.0, 0.3), perc('march4', 1.0, 0.3)], 0.65),
           'g': ([perc('snare3', 1.0, 0.2), perc('snare4', 1.0, 0.2)], 0.4),
           'T': ([perc('tenor1', 1.0, 0.4), perc('tenor2', 1.0, 0.4)], 0.7)}
    cad = [['X.g.x.Xg.gX.x.gx', 'X.g.x.Xg.gX.xgXx'], ['X.gx.gX.Xgxx.gXx', 'X.gx.gX.X.gxTxTX'],
           ['X.....x.X...g.gx', 'X.....x.X.g.x.gx'], ['XgxxgXXgXgxxgXxX', 'XgxxgXXgXgxTTxTX']]
    figs = [[0, 3, 2, 3, 0, 3, 4, 3, 0, 3, 2, 3, 4, 3, 2, 1], [0, 2, 3, 4, 3, 2, 3, 4, 5, 4, 3, 2, 3, 2, 1, 2],
            [0, -1, 2, -1, 3, -1, 4, 3, 0, -1, 2, -1, 3, -1, 4, 5], [0, 0, 3, 0, 0, 4, 0, 3, 0, 0, 5, 0, 4, 3, 2, 1]]
    for bar in range(BARS):
        o, s = bar * 4, section(bar)
        line = cad[s][bar % 2]
        if bar % 8 == 7:
            line = line[:8] + '........'
            sn.put(o + 2, roll('snare_roll', 2 * BEAT, 0.3, 1.0), 0.8)
        grid(sn, o, line, kit, 0.003)
        if s != 2:
            for b in (1, 3):
                sn.put(o + b, k('snare1' if b == 1 else 'snare2', 1.0, 0.4, 0.3), 0.7)
                metal.put(o + b, k('anvil2' if b == 1 else 'anvil3', 1.0, 0.4), 0.5)
            grid(metal, o, 'r.r.r.r.r.r.r.r.', {'r': (k('ride', 1.0, 0.4), 0.4)})
        if bar % 4 == 0: metal.put(o, perc('crash_tight', 1.0, 1.1), 1.2)
        for j, b in steps(bar):
            c = at(BOSS, b)
            a = c.arp(57, 6)
            p = figs[s][j]
            acc = 1.0 if j in (0, 3, 6, 8, 11, 14) else 0.6
            if p >= 0:
                spic(ost, b, 'va_spic', a[p], acc)
                spic(ost2, b, 'vn_spic', fold(a[p] + 12, 72), acc)
                if s == 3 and acc == 1.0: spic(ost, b, 'va_spic', a[p + 2] if p < 4 else a[p - 2], 0.6)
            if s in (1, 3) and (j % 2 == 0 or acc == 1.0):
                r = c.root(45)
                for iv in (0, c.iv[2]): gtr.play(b, 'eguitar', r + iv, 0.5 if acc == 1.0 else 0.2, acc, 0.06, hum=0.003)
    s_ = eq(sn, 180, 9000, 1.0, (260, -3, 0.6), (2500, -2, 0.8))
    a_ = eq(ost, 180, 6000, 1.0, (350, -2, 0.7), (2500, -2, 0.8))
    v_ = eq(ost2, 300, 6500, 0.6, (3000, -3, 0.8))
    g_ = eq(amp(gtr.done(), 7.0), 150, 4500, 0.45)
    mt = eq(metal, 600, 9000, 0.22)
    return loopverb((s_ + a_ + v_ + g_) * arc(1.0, 1.02, 0.88, 1.08) + mt, 0.22, 1.8, 42)


def boss2():
    lead, strings, ch, low, cym = Bus(), Bus(), Bus(), Bus(), Bus()
    A, B, C, D = (part(B_THEME, i) for i in range(4))
    for line in (A, B, D):
        brass(lead, line, -12, 1.0)
        brass(lead, line, -24, 0.7, 'trombone_sus', 'trombone_stac')
        sing(strings, line, 'vn_sus', 0, 0.9, 0.2, 0.03)
        chant(ch, [(b, n - 12, l) for b, n, l in line], 0.9)
    sing(strings, B + D, 'va_sus', -12, 0.6, 0.2, 0.03)
    sing(ch, C, 'choir_sus', -12, 1.2, 0.4, 0.1)
    sing(ch, C, 'choir_sus', 0, 0.6, 0.4, 0.1)
    sing(strings, C, 'vn_sus', 0, 0.9, 0.3, 0.06)
    sing(lead, C, 'trombone_sus', -24, 0.9, 0.3, 0.06)
    sing(low, part(B_LOW, 1) + part(B_LOW, 3), 'fhorn_sus', 0, 0.8, 0.25, 0.05)
    for c in BOSS:
        s, r = sec(c), c.root(40)
        choir(ch, c, 0.5, 62, 0.1, men=False)
        if c.at % 8 == 0: cym.play(c.at, 'toll', fold(r, 60), 3, 0.8, 0.8)
        if s == 2:
            horns(low, c, 0.6, 0.25)
            low.play(c.at, 'tuba_sus', r, c.beats - 0.2, 0.8, 0.3, 0.1)
            stabs(low, c, [(0, 0.9), (2, 0.7)])
            continue
        stabs(low, c, {0: [(0, 1.0), (0.75, 0.7), (1.5, 0.9), (3, 0.8)],
                       1: [(0, 1.0), (0.75, 0.7), (1.5, 0.9), (2.75, 0.7), (3.5, 0.8)],
                       3: [(0, 1.0), (0.75, 0.8), (1.5, 0.9), (2, 0.9), (2.75, 0.8), (3.5, 0.9)]}[s])
        low.play(c.at, 'buzz_sus', fold(r, 43), 1.2, 0.7, 0.15)
    cymbals(cym, 1.0, 4)
    for bar in (0, 16, 24): cym.put(bar * 4, perc('gong2', 1.0, 3.5), 0.6)
    me = eq(lead, 150, 6500, 1.0, (300, -2, 0.7), (2500, -2.5, 0.8))
    st = eq(strings, 250, 6000, 0.55, (3000, -3, 0.8))
    c_ = eq(ch, 200, 5500, 0.6, (300, -2, 0.7))
    br = eq(low, 130, 5000, 0.6, (300, -2, 0.8), amt=0.3)
    cy = eq(cym, 400, 9000, 0.3)
    return loopverb((me + st + c_ + br) * arc(1.0, 1.02, 0.92, 1.08) + cy, 0.3, 2.2, 43)


# ================================================================== stingers
def _sh(seq, octv):
    return [(s if s == '-' else s[:-1] + str(int(s[-1]) + octv), d) for s, d in seq]


def _len(seq): return sum(d for _, d in seq)


def _bells(t, names, step, g=0.6, inst='glass'):
    return [(t + j * step, note(inst, m(s), 0.6, 0.6), g) for j, s in enumerate(names.split())]


def _tongued(t, seq, g=1.0, sus='tpt_sus', stac='trumpet_stac'):
    return _ev(t, sus, seq, g, 0.25) + _ev(t, stac, seq, g * 0.5, 0.1)


def frost_stingers():
    out = {}
    big, mid, hi = k('odaiko1', 1.0, 0.9, 0.7), k('chudaiko1', 0.9, 0.6, 0.5), k('shime1', 1.15, 0.3, 0.2)
    call = [('D5', .3), ('E5', .15), ('F5', .3), ('A5', .45), ('G5', .15), ('E5', .2), ('F#5', 1.2)]
    end = _len(call[:-1])
    ev = _ev(0, 'vn_sus', call, 1.0, 0.3) + _ev(0, 'air_sus', call, 0.6, 0.3) + _tongued(0, _sh(call, -1), 0.8)
    ev += _ev(0, 'vc_sus', _sh(call, -2), 0.7, 0.3)
    ev += _ch(0, 'tbn_sus', 'D3 A3', 0.7, 0.7) + _ch(0.75, 'tbn_sus', 'C3 G3', 0.4, 0.7) + _ch(1.2, 'tbn_sus', 'C#3 E3 A3', 0.35, 0.7)
    ev += _ch(end, 'tbn_sus', 'D3 A3 D4', 1.2, 0.8, 0.4) + _ch(end, 'fhorn_sus', 'F#3 A3', 1.2, 0.7, 0.4)
    ev += _ch(end, 'vn_sus', 'A5 D6', 1.2, 0.45, 0.4, 0.05) + _ch(end, 'choir_sus', 'D4 F#4 A4', 1.2, 0.4, 0.4, 0.05)
    ev += _bells(end, 'D5 F#5 A5 D6', 0.07, 0.7) + _bells(end, 'D5 A5', 0, 0.6, 'chime') + _bells(0.75, 'A5', 0, 0.5, 'chime')
    ev += [(0, big, 1.0), (0.3, hi, 0.5), (0.45, mid, 0.8), (0.75, big, 0.9), (0.75, timp(48), 0.8), (1.2, mid, 0.8),
           (1.35, hi, 0.6), (1.45, mid, 0.7), (end, big, 1.1), (end, timp(50, 1.8), 1.1), (end, perc('crash2', 1.0, 2.0), 0.35),
           (end, k('chimes_up'), 0.3)]
    out['frost_win'] = _finish(3.7, ev, 0.32, 2.0)

    fall = [('A4', .5), ('G4', .35), ('F4', .45), ('E4', .4), ('D4', 1.2)]
    end = _len(fall[:-1])
    ev = _ev(0, 'vc_sus', fall, 1.0, 0.35, 0.02) + _ev(0, 'air_sus', _sh(fall, 1), 0.6, 0.35, 0.03)
    ev += _ch(0, 'va_sus', 'D4 F4', 0.85, 0.4, 0.3, 0.1) + _ch(0.85, 'va_sus', 'Bb3 D4', 0.45, 0.4, 0.2) + _ch(1.3, 'va_sus', 'C#4', 0.4, 0.4, 0.2)
    ev += _ch(end, 'vc_trem_sus', 'D3 A3', 1.2, 0.9, 0.5, 0.08) + _ch(end, 'bowvibe_sus', 'F4 A4', 1.2, 0.6, 0.5, 0.05)
    ev += _bells(0, 'A5', 0, 0.5, 'chime') + _bells(end, 'D5', 0, 0.7, 'chime') + _bells(end + 0.3, 'A5 F5 D5', 0.2, 0.4)
    ev += [(0, big, 0.9), (end, timp(50, 1.8), 1.0), (end, big, 0.8), (end, perc('gong2', 0.9, 1.8), 0.35)]
    out['frost_lose'] = _finish(3.6, ev, 0.32, 2.0)

    call = [('A4', .12), ('D5', .12), ('E5', .12), ('F#5', .12), ('A5', .6)]
    end = 0.48
    ev = _ev(0, 'vn_sus', call, 1.0, 0.25) + _ev(0, 'air_sus', call, 0.6, 0.25) + _tongued(0, _sh(call, -1), 0.8)
    ev += _ch(end, 'fhorn_sus', 'D3 F#3 A3', 0.6, 0.7) + _ch(end, 'tbn_stac', 'D3 A3', 0.4, 0.8, 0.15)
    ev += _bells(0, 'D5 E5 F#5 A5', 0.12, 0.6) + _bells(end, 'D6', 0, 0.6) + _bells(end, 'A5', 0, 0.5, 'chime')
    ev += [(j * 0.12, hi if j % 2 else mid, 0.6) for j in range(4)]
    ev += [(end, big, 1.0), (end, timp(50, 1.0), 1.0), (end, perc('crash_tight', 1.0, 1.0), 0.3)]
    out['frost_clear'] = _finish(1.6, ev, 0.28, 1.4)
    return out


def _bass(t, s, d, g=1.0): return [(t, body(note('sbass_sus', m(s), d, 0.1), 0.6), g)]


def city_stingers():
    out = {}
    kick, snare = k('kick', 1.0, 0.45, 0.9), k('snare1', 1.0, 0.4, 0.3)
    call = [('A4', .15), ('C5', .15), ('D5', .4), ('C5', .15), ('D5', .15), ('E5', .4), ('D5', 1.3)]
    end = _len(call[:-1])
    ev = _tongued(0, call, 1.0) + _ev(0, 'sax_sus', call, 0.6, 0.25) + _tongued(0, _sh(call, -1), 0.7, 'trombone_sus', 'trombone_stac')
    ev += _ch(0.3, 'trumpet_stac', 'F4 A4', 0.3, 0.6, 0.1) + _ch(0.3, 'tbn_stac', 'D3 A3', 0.3, 0.8, 0.1)
    ev += _ch(1.0, 'tpt_sus', 'G4 C#5', 0.38, 0.6) + _ch(1.0, 'tbn_sus', 'E3 G3', 0.38, 0.7)
    ev += _ch(end, 'tpt_sus', 'F#4 A4', 1.3, 0.7, 0.4) + _ch(end, 'tbn_sus', 'D3 A3 E4', 1.3, 0.7, 0.4)
    ev += _ch(end, 'trumpet_stac', 'F#4 A4 D5', 0.3, 0.6, 0.1) + _ch(end, 'vn_sus', 'F#5 A5 D6', 1.3, 0.35, 0.4, 0.05)
    ev += _bass(0, 'A2', .25) + _bass(0.3, 'D2', .6) + _bass(1.0, 'A2', .35) + _bass(end, 'D2', 1.2, 1.2)
    ev += [(end + j * 0.07, pluck(m(s), 0.4), 0.5) for j, s in enumerate('D4 F#4 A4 E5'.split())]
    ev += [(0, kick, 0.9), (0.15, k('tick1'), 0.4), (0.3, kick, 1.0), (0.3, snare, 0.7), (0.7, k('tick2'), 0.4), (0.85, snare, 0.5),
           (1.0, kick, 1.0), (1.2, snare, 0.6), (1.3, snare, 0.7), (end, kick, 1.1), (end, snare, 0.8), (end, timp(50, 1.8), 0.9),
           (end, perc('crash2', 1.0, 2.0), 0.4)]
    out['city_win'] = _finish(3.7, ev, 0.28, 1.8)

    fall = [('D5', .45), ('C5', .3), ('A4', .45), ('G4', .25), ('F4', .25), ('E4', .3), ('D4', 1.0)]
    end = _len(fall[:-1])
    ev = _ev(0, 'sax_sus', fall, 1.0, 0.35, 0.02) + _ev(0, 'trombone_sus', _sh(fall, -1), 0.5, 0.35, 0.03)
    ev += _ch(0, 'va_sus', 'F4 A4 C5', 0.75, 0.4, 0.3, 0.1) + _ch(0.75, 'va_sus', 'F4 A4 D5', 0.7, 0.4, 0.3, 0.05)
    ev += _ch(1.45, 'va_sus', 'G4 C#5', 0.55, 0.4, 0.2) + _ch(end, 'trombone_sus', 'D3 A3', 1.0, 0.7, 0.4, 0.05)
    ev += _ch(end, 'va_sus', 'F4 A4', 1.0, 0.4, 0.4, 0.05)
    ev += _bass(0, 'D2', .7) + _bass(0.75, 'Bb1', .65) + _bass(1.45, 'A1', .5) + _bass(end, 'D2', 1.0)
    ev += [(j * 0.25, k('tick1' if j % 2 else 'tick3', 0.9), 0.35 * (1 - j / 9)) for j in range(8)]
    ev += [(0, kick, 0.9), (end, kick, 1.0), (end, timp(50, 1.5), 0.9)]
    out['city_lose'] = _finish(3.6, ev, 0.3, 1.8)

    call = [('D5', .16), ('D5', .16), ('C5', .12), ('D5', .65)]
    end = _len(call[:-1])
    ev = _tongued(0, call, 1.0) + _ev(0, 'sax_sus', call, 0.5, 0.25)
    ev += _ch(0, 'trumpet_stac', 'F4 A4', 0.15, 0.6, 0.1) + _ch(0.16, 'trumpet_stac', 'F4 A4', 0.15, 0.6, 0.1)
    ev += _ch(0.32, 'trumpet_stac', 'E4 G4', 0.12, 0.6, 0.1) + _ch(end, 'tpt_sus', 'F#4 A4', 0.65, 0.7)
    ev += _ch(end, 'tbn_sus', 'D3 A3', 0.65, 0.8) + _ch(end, 'tbn_stac', 'D3 A3', 0.3, 0.8, 0.15)
    ev += _bass(0, 'D2', .14) + _bass(0.16, 'D2', .14) + _bass(0.32, 'C2', .1) + _bass(end, 'D2', .65)
    ev += [(0, kick, 1.0), (0.16, snare, 0.7), (0.32, snare, 0.6), (end, kick, 1.1), (end, snare, 0.8), (end, k('choke'), 0.35)]
    out['city_clear'] = _finish(1.6, ev, 0.25, 1.2)
    return out


def dam_stingers():
    out = {}
    kick, pound = k('kickb', 1.0, 0.5, 1.0), k('pound1', 0.85, 0.6, 0.7)
    anvil, slam = k('anvil2', 0.8, 0.6), k('slam', 0.9, 0.8, 0.5)
    call = [('D3', .35), ('D3', .15), ('F3', .35), ('G3', .3), ('Bb3', .3), ('A3', 1.3)]
    end = _len(call[:-1])
    ev = _tongued(0, call, 1.0, 'trombone_sus', 'trombone_stac') + _tongued(0, _sh(call, 1), 0.8)
    ev += _ev(0, 'buzz_sus', call[:-1], 0.5, 0.1) + _ch(end, 'buzz_sus', 'D3', 1.1, 0.7, 0.3)
    ev += _ch(0.85, 'tbn_sus', 'Eb3 Bb3', 0.58, 0.7) + _ch(end, 'tbn_sus', 'D3 A3 D4', 1.3, 0.8, 0.4)
    ev += _ch(end, 'tpt_sus', 'D4 F#4 D5', 1.3, 0.6, 0.4) + _ch(end, 'tuba_sus', 'D2', 1.3, 0.8, 0.4)
    ev += _ch(end, 'vn_sus', 'A5 D6', 1.3, 0.35, 0.4, 0.05) + _ch(end, 'toll', 'D4 A4', 1.2, 0.5, 0.6)
    ev += [(0, kick, 1.0), (0, slam, 0.7), (0.35, pound, 0.7), (0.5, anvil, 0.4), (0.5, kick, 0.9), (0.85, slam, 0.8),
           (1.15, pound, 0.8), (1.3, pound, 0.8), (end, slam, 1.1), (end, kick, 1.0), (end, anvil, 0.4),
           (end, k('boom', 1.0, 2.0), 0.5), (end, perc('crash2', 1.0, 2.0), 0.35)]
    out['dam_win'] = _finish(3.7, ev)

    fall = [('A3', .5), ('G3', .35), ('F3', .45), ('Eb3', .45), ('D3', 1.15)]
    end = _len(fall[:-1])
    ev = _ev(0, 'trombone_sus', fall, 1.0, 0.35, 0.02) + _ev(0, 'buzz_sus', _sh(fall, -1), 0.5, 0.3, 0.02)
    ev += _ev(0, 'vc_sus', fall, 0.6, 0.35, 0.03) + _ch(1.3, 'va_sus', 'G4 Bb4', 0.45, 0.35, 0.2)
    ev += _ch(end, 'vc_trem_sus', 'D3 A3', 1.15, 0.9, 0.5, 0.08) + _ch(end, 'tuba_sus', 'D2', 1.1, 0.7, 0.4)
    ev += _ch(0, 'toll', 'A4', 1.0, 0.5, 0.5) + _ch(end, 'toll', 'D4', 1.0, 0.6, 0.6)
    ev += [(0, slam, 0.8), (end, kick, 1.0), (end, perc('gong2', 0.85, 1.8), 0.45), (end, k('clang3', 0.7, 1.0), 0.3)]
    out['dam_lose'] = _finish(3.6, ev)

    call = [('D3', .16), ('D3', .16), ('F3', .16), ('A3', .65)]
    end = 0.48
    ev = _tongued(0, call, 1.0, 'trombone_sus', 'trombone_stac') + _tongued(0, _sh(call, 1), 0.8)
    ev += _ch(end, 'tbn_sus', 'D3 D4', 0.65, 0.8) + _ch(end, 'tpt_sus', 'F#4 D5', 0.65, 0.6) + _ch(end, 'buzz_sus', 'D3', 0.6, 0.6, 0.2)
    ev += _ch(end, 'toll', 'D4', 0.6, 0.4, 0.4)
    ev += [(0, kick, 1.0), (0.16, pound, 0.8), (0.32, pound, 0.8), (end, slam, 1.1), (end, anvil, 0.45), (end, k('choke'), 0.3)]
    out['dam_clear'] = _finish(1.6, ev, 0.28, 1.3)
    return out


def stingers():
    """Win, lose and clear cues in each region's mode and instrumentation."""
    return {**frost_stingers(), **city_stingers(), **dam_stingers()}


# ================================================================== mastering
TRACKS = {'frost': (frost0, frost1, frost2), 'city': (city0, city1, city2),
          'dam': (dam0, dam1, dam2), 'boss': (boss0, boss1, boss2)}


def build(track, targets):
    audio_music2.rng = np.random.default_rng(31)  # each track renders the same in any order
    audio_music2._rr.clear()
    stems = []
    for fn, tgt in zip(TRACKS[track], targets):
        x = filt(fn(), 110, 11000, eq=audio_music2.POCKET, loop=True)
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
