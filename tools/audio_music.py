"""Three synced 16-bar music stems in D minor, played on VSCO samples.

music0: drums and low strings. music1: string ostinato and snare. music2: brass and melody.
"""
import numpy as np
from audio_dsp import n_, note, perc, swell, filt, body, comp, loopverb, rms, peak, limit, loudness, midi

BPM = 128
BEAT = 60 / BPM
BARS = 16
N = n_(BARS * 4 * BEAT)
rng = np.random.default_rng(5)

PC = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)


def m(s):
    """'C#5' -> MIDI 73."""
    acc = 1 if '#' in s else -1 if 'b' in s[1:] else 0
    return 12 * (int(s[-1]) + 1) + PC[s[0]] + acc


# chord: (bass root, chord tones for the pad, ostinato tones)
CH = {
    'Dm': (50, (57, 62, 65), (62, 65, 69, 74)),
    'Bb': (46, (58, 62, 65), (62, 65, 70, 74)),
    'F': (53, (57, 60, 65), (60, 65, 69, 72)),
    'C': (48, (55, 60, 64), (60, 64, 67, 72)),
    'A': (45, (57, 61, 64), (61, 64, 69, 73)),
    'Gm': (43, (58, 62, 67), (62, 67, 70, 74)),
}
PROG = 'Dm Bb F A Dm Bb Gm A Bb C Dm Dm Gm Dm Bb A'.split()

# melody per bar: note/beats, '-' is a rest
MEL = [
    'D5/1.5 A4/.5 D5/.75 F5/.25 A5/1',
    'Bb5/1.5 A5/.5 F5/2',
    'A5/1.5 G5/.5 F5/.75 G5/.25 A5/1',
    'E5/2.5 -/0.5 A4/.5 C#5/.5',
    'D5/1.5 A4/.5 D5/.75 F5/.25 A5/1',
    'Bb5/1.5 C6/.5 D6/2',
    'D6/1 Bb5/1 G5/1 Bb5/1',
    'A5/3 -/.5 A4/.5',
    'F5/1.5 F5/.5 Bb5/1.5 A5/.5',
    'G5/1.5 E5/.5 C6/2',
    'D6/1.5 C6/.5 A5/1 F5/1',
    'A5/2.5 -/.5 A5/.5 A5/.5',
    'Bb5/1.5 A5/.5 G5/1 D5/1',
    'F5/1.5 E5/.5 D5/1 A5/1',
    'Bb5/1.5 Bb5/.5 D6/1 Bb5/1',
    'C#6/2 A5/1 E5/.5 C#5/.5',
]

# horn counter-line under the melody, kept inside the sampled horn range
HORN = [
    'D3/2 F3/2', 'F3/2 D3/2', 'C3/2 F3/2', 'E3/3 C#3/1',
    'D3/2 F3/2', 'F3/2 Bb3/2', 'Bb3/2 G3/2', 'A3/3 E3/1',
    'D3/2 F3/2', 'E3/2 G3/2', 'F3/2 A3/2', 'A3/3 F3/1',
    'G3/2 Bb3/2', 'A3/2 F3/2', 'F3/2 Bb3/2', 'A3/2 E3/2',
]


def parse(bar):
    """Yield (offset, midi, beats) for each note of a bar."""
    b = 0.0
    for tok in bar.split():
        s, l = tok.split('/')
        l = float(l)
        if s != '-': yield b, m(s), l
        b += l
    assert abs(b - 4) < 1e-6, bar


class Bus:
    def __init__(self):
        self.buf = np.zeros(N)

    def put(self, beat, x, g=1.0, hum=0.0):
        t = beat * BEAT + (rng.uniform(-hum, hum) if hum else 0)
        i = n_(t) % N
        x = x * g
        k = min(len(x), N - i)
        self.buf[i:i + k] += x[:k]
        if k < len(x): self.buf[:len(x) - k] += x[k:]

    def play(self, beat, inst, n, beats, g=1.0, rel=0.12, att=0.0, hum=0.004):
        self.put(beat, note(inst, n, round(beats * BEAT, 3), rel, att), g * rng.uniform(0.92, 1.05), hum)


def level(x, target):
    return x * (target / max(rms(filt(x, lo=150, loop=True)), 1e-9))


_drums = {}


def drum(name, r=1.0, d=None, amt=0.4):
    key = (name, r, d, amt)
    if key not in _drums: _drums[key] = body(perc(name, r, d), amt)
    return _drums[key]


def timp(root, d=1.2):
    # timpani1 rings near 121.5 Hz; tune it to the chord root around 105-210 Hz
    f = midi(root)
    while f < 105: f *= 2
    while f >= 210: f /= 2
    return drum('timpani1', round(f / 121.5, 3), d)


def stem0():
    drums, low, pad = Bus(), Bus(), Bus()
    tk = [drum('taiko1', 1.0, 0.8), drum('taiko2', 1.0, 0.8)]
    ts = drum('taiko3', 1.1, 0.6)
    bd = drum('bassdrum', 1.0, 1.0, 0.8)
    tn = [drum(f'tenor{i}', 1.0, 0.5, 0.4) for i in (1, 2, 3, 4)]
    for bar, c in enumerate(PROG):
        o = bar * 4
        root, tones, _ = CH[c]
        b_sec = bar >= 8
        fill = bar % 4 == 3
        groove = [(0, 1.0), (1.5, 0.75), (2, 0.9), (3, 0.7)] if not b_sec else [(0, 1.0), (0.75, 0.55), (1.5, 0.8), (2, 0.9), (2.75, 0.5), (3.5, 0.75)]
        for j, (b, g) in enumerate(groove):
            if fill and b >= 3: continue
            drums.put(o + b, tk[(bar + j) % 2], g)
        drums.put(o, bd, 0.7)
        drums.put(o, timp(root), 0.6)
        if not fill:
            for j, (b, g) in enumerate([(1, 0.6), (2.5, 0.45), (3.5, 0.55), (3.75, 0.4)]):
                drums.put(o + b, tn[2 + (j + bar) % 2] if j % 2 else tn[(j // 2 + bar) % 2], g, 0.004)
            drums.put(o + 2, ts, 0.5)
        else:
            drums.put(o + 1, tn[0], 0.6)
            seq = [(2.5, 2), (2.75, 3), (3, 2), (3.25, 3), (3.5, 0), (3.75, 1)]
            for j, (b, i) in enumerate(seq):
                drums.put(o + b, tn[i], 0.5 + j * 0.08)
        # cello pulse in a 3+3+2 pattern
        pat = [(0, 0, 1.0), (0.5, 0, 0.6), (1, 0, 0.65), (1.5, 0, 0.95), (2, 0, 0.6), (2.5, 7, 0.7), (3, 0, 0.95), (3.5, 12 if root < 48 else 7, 0.7)]
        for b, iv, g in pat:
            low.play(o + b, 'cello_spic', root + iv, 0.45, g, 0.08)
        low.play(o, 'cello_sus', root, 3.9, 0.45, 0.25, 0.05)
        for t in tones[:3]:
            pad.play(o, 'viola_sus', t, 3.9, 0.5, 0.3, 0.15)
    d = filt(drums.buf, 140, 9000, eq=[(350, -3, 0.7), (1500, 4, 1.2)], loop=True)
    l = filt(body(low.buf, 0.25, loop=True), 135, 6000, eq=[(300, -2, 0.7), (1200, 2, 1)], loop=True)
    p = filt(pad.buf, 200, 4000, loop=True)
    return loopverb(level(d, 1.0) + level(l, 0.8) + level(p, 0.3), 0.22, 1.6, 3)


def stem1():
    sn, ost, ost2 = Bus(), Bus(), Bus()
    hard = [perc('snare1', 1.0, 0.4), perc('snare2', 1.0, 0.4)]
    soft = [perc('snare3', 1.0, 0.25), perc('snare4', 1.0, 0.25)]
    # 16th-note snare cadence: 2 accent, 1 medium, g ghost
    cad = ['2.g.1.gg2.g.1.g1', '2.g.1.gg2.1.1gg1']
    cad_b = ['2.g11.g.2.g11.11', '2.g11.g12.g.1g11']
    for bar, c in enumerate(PROG):
        o = bar * 4
        root, tones, arp = CH[c]
        b_sec = bar >= 8
        line = (cad_b if b_sec else cad)[bar % 2]
        if bar % 4 == 3: line = line[:8] + '1g1g1g22'
        if bar % 8 == 7: line = line[:8] + 'gggg1112'
        for j, ch in enumerate(line):
            if ch == '.': continue
            b = o + j / 4
            if ch == '2':
                sn.put(b - 0.05, soft[j % 2], 0.35)
                sn.put(b, hard[(j // 4 + bar) % 2], 1.0)
            elif ch == '1': sn.put(b, hard[j % 2], 0.6, 0.003)
            else: sn.put(b, soft[j % 2], 0.35 + (0.04 * (j - 8) if bar % 8 == 7 and j >= 8 else 0), 0.003)
        # driving 16th ostinato, accented 3+3+2
        pat = [0, 0, 2, 0, 0, 2, 1, 2, 0, 0, 2, 0, 3, 2, 1, 2] if not b_sec else [0, 2, 1, 2, 0, 2, 3, 2, 0, 2, 1, 2, 3, 2, 1, 2]
        for j, p in enumerate(pat):
            acc = 1.0 if j in (0, 3, 6, 8, 11, 14) else 0.55
            ost.play(o + j / 4, 'viola_spic', arp[p], 0.2, acc, 0.07)
            if b_sec or j % 2 == 0:
                ost2.play(o + j / 4, 'violin_spic', arp[p] + 12 if arp[p] + 12 <= 84 else arp[p], 0.2, acc, 0.07)
    for bar in (0, 8):
        sn.put(bar * 4, perc('cymbal_short', 1.0, 1.0), 0.35)
    s = filt(sn.buf, 180, 10000, eq=[(260, -3, 0.6), (4500, 2, 1.2)], loop=True)
    a = filt(ost.buf, 180, 7000, eq=[(350, -2, 0.7)], loop=True)
    v = filt(ost2.buf, 300, 7000, loop=True)
    return loopverb(level(s, 0.75) + level(a, 1.0) + level(v, 0.6), 0.22, 1.6, 4)


def stem2():
    mel, strings, horns, brass, cym = Bus(), Bus(), Bus(), Bus(), Bus()
    for bar, c in enumerate(PROG):
        o = bar * 4
        root, tones, _ = CH[c]
        b_sec = bar >= 8
        for b, hi, l in parse(MEL[bar]):
            # trumpets sing an octave below the written line, in their warm register
            n = hi - 12
            if l <= 0.5:
                mel.play(o + b, 'trumpet_stac', n, l, 1.0, 0.1)
                mel.play(o + b, 'trumpet_sus', n, l * 0.8, 0.6, 0.08)
            else:
                mel.play(o + b, 'trumpet_sus', n, l * 0.93, 1.0, 0.15)
                mel.play(o + b, 'trumpet_stac', n, 0.4, 0.45, 0.1)
            # violins double an octave above, fuller in the second half
            strings.play(o + b, 'violin_sus', hi, l * 0.97, 1.0 if b_sec else 0.55, 0.2, 0.03)
        for b, n, l in parse(HORN[bar]):
            horns.play(o + b, 'horn_sus', n, l * 0.95, 1.0, 0.2, 0.03)
        # low brass stabs
        stabs = [(0, 1.0), (1.5, 0.8), (3, 0.7)] if not b_sec else [(0, 1.0), (0.75, 0.6), (1.5, 0.85), (3, 0.7), (3.5, 0.6)]
        for bb, g in stabs:
            for t in (root, root + 7):
                brass.play(o + bb, 'trombone_stac', t, 0.5, g, 0.12)
            brass.play(o + bb, 'horn_stac', tones[1] - 12 if tones[1] - 12 >= 46 else tones[1], 0.5, g * 0.7, 0.12)
        for t in tones[:2]:
            brass.play(o, 'trombone_sus', t, 3.8, 0.25, 0.3, 0.08)
        if bar % 4 == 0: cym.put(o, perc('cymbal', 1.0, 2.4), 1.0 if bar % 8 == 0 else 0.7)
        if bar % 8 == 7: cym.put(o + 4 - 1.2 / BEAT, swell(1.2), 0.8)
    me = filt(mel.buf, 180, 8000, eq=[(300, -2, 0.7), (1400, 2, 1.0)], loop=True)
    st = filt(strings.buf, 300, 7000, eq=[(3000, -2, 0.8)], loop=True)
    ho = filt(horns.buf, 130, 5000, loop=True)
    br = filt(brass.buf, 130, 6000, eq=[(300, -2, 0.8)], loop=True)
    cy = filt(cym.buf, 500, 10000, loop=True)
    return loopverb(level(me, 1.0) + level(st, 0.5) + level(ho, 0.4) + level(br, 0.55) + level(cy, 0.12), 0.3, 2.0, 5)


def build(targets):
    stems = []
    for fn, tgt in zip((stem0, stem1, stem2), targets):
        x = fn()
        x = comp(x, -14, 2.0, 0.15, loop=True)
        x = x * (tgt / loudness(x))
        stems.append(x)
    # one shared gain so the three stems keep their balance and never clip together
    total = peak(sum(stems))
    g = min(1.0, 1.5 / total)
    out = []
    for x, tgt in zip(stems, targets):
        y = x * g
        for _ in range(6):
            z = limit(y, 0.89, 0.1, loop=True)
            err = tgt * g / loudness(z)
            if abs(err - 1) < 0.01: break
            y = y * err
        out.append(z)
    return out
