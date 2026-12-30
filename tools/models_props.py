"""Gameplay props: cages, reward tokens, route-fork structures and effects."""
import math, random
import numpy as np
from meshkit import (Model, M, hexc, shade, mix, lerp, add, bez, sag, unit, spline, fbm, sstep, vnoise,
                     octo, sect, NONE, CONCRETE, METAL, RUST, FABRIC, WOOD, SKIN, LEATHER, CAMO)


def star(r, ri=None, n=5, rot=90):
    ri = ri or r * 0.45
    return [((r if i % 2 == 0 else ri) * math.cos(math.radians(rot + i * 180 / n)),
             (r if i % 2 == 0 else ri) * math.sin(math.radians(rot + i * 180 / n))) for i in range(2 * n)]


def painted(c, **kw):
    d = dict(rough=0.5, metal=0.25, tex=METAL, noise=0.06, wear=0.4, grime=0.4)
    d.update(kw)
    return M(c, **d)


def steel(c='#5A6068', **kw):
    d = dict(rough=0.42, metal=0.6, tex=METAL, noise=0.06, wear=0.35, grime=0.4)
    d.update(kw)
    return M(c, **d)


# ====================================================================== cage

def cage():
    m = Model('cage', scale=0.5)
    IR = steel('#4A5058')
    IR_L = steel('#8A929C', metal=0.7)
    IR_D = steel('#30343A', metal=0.4)
    YEL = painted('#E8B020', wear=0.2)
    BLK = M('#1E1F22', 0.6, tex=METAL)
    GOLD = M('#E0A830', 0.3, 0.8, tex=METAL)
    RED = M('#FF4030', 0.3, emit=1.0)
    H, top = 1.22, 2.6

    # low floor plate; occupants stand at y = 0.12
    m.hull(IR_D, [octo(0.0, 1.3, -1.3, 1.3, 0.03), octo(0.08, 1.3, -1.3, 1.3, 0.03), octo(0.11, 1.28, -1.28, 1.28, 0.03)])
    for i in range(7):
        m.box(IR, (-0.9 + i * 0.3, 0.112, 0), (0.14, 0.01, 2.1), skip=('-y',))
    for k in range(4):
        with m.at(rot=(0, k * 90, 0)):
            # hazard-striped skirt
            m.box(YEL, (0, 0.2, H), (2.4, 0.2, 0.1))
            m.stripes(BLK, (0, 0.2, H + 0.056), 2.3, 0.2, 11)
            m.stripes(BLK, (0, 0.2, H - 0.056), 2.3, 0.2, 11, rot=(0, 180, 0))
            # corner post
            m.box(IR, (H, 1.3, H), (0.16, 2.6, 0.16), 0.03)
            m.box(IR_L, (H, 0.38, H), (0.2, 0.12, 0.2))
            m.box(IR_L, (H, 2.3, H), (0.2, 0.12, 0.2))
            # bars, widely spaced
            for i in range(5):
                x = -0.8 + i * 0.4
                m.cyl(IR_L, (x, 1.4, H), 0.03, 2.2, seg=6, cap=False)
            # top frame
            m.box(IR, (0, top - 0.08, H), (2.6, 0.16, 0.16), 0.03)
            m.box(YEL, (0, top + 0.002, H), (2.2, 0.01, 0.1), skip=('-y',))
            m.stripes(BLK, (0, top + 0.012, H), 2.2, 0.1, 14, rot=(-90, 0, 0))
            # corner braces
            for s in (-1, 1):
                m.beam(IR, (s * H, top - 0.5, H), (s * (H - 0.4), top - 0.1, H), 0.06, ref=(0, 0, 1))
            if k != 0:
                m.box(IR, (0, 1.35, H), (2.4, 0.07, 0.07))
    # sparse roof bars keep the occupant visible from above
    for i in range(4):
        m.cyl(IR_L, (-0.9 + i * 0.6, top - 0.08, 0), 0.03, 2.4, rot=(90, 0, 0), seg=6, cap=False)
    m.box(IR, (0, top - 0.08, 0), (2.4, 0.07, 0.08))
    m.cyl(IR, (0, top - 0.06, 0), 0.16, 0.12, seg=8)
    m.torus(IR_L, (0, top + 0.08, 0), 0.12, 0.035, rot=(90, 0, 0), seg=10, sides=5)

    # door on +Z with a padlock
    z = H + 0.06
    for s in (-1, 1):
        m.box(IR, (s * 0.6, 1.3, z), (0.08, 2.0, 0.06))
    for y in (0.34, 1.2, 2.26):
        m.box(IR, (0, y, z), (1.28, 0.08, 0.06))
    for y in (0.6, 2.0):
        m.cyl(IR_L, (-0.66, y, z + 0.02), 0.05, 0.22, seg=6)
    m.box(IR_D, (0.6, 1.2, z + 0.03), (0.3, 0.36, 0.05))
    with m.at((0.6, 1.08, z + 0.12), scale=1.5):
        m.box(GOLD, (0, 0, 0), (0.26, 0.22, 0.1), 0.03)
        m.torus(IR_L, (0, 0.1, 0), 0.08, 0.025, rot=(90, 0, 0), seg=8, sides=5, arc=180, start=180)
        m.box(BLK, (0, 0.0, 0.052), (0.04, 0.1, 0.01))
        m.box(RED, (0, 0.07, 0.052), (0.14, 0.025, 0.01))
    return m


# ====================================================================== reward tokens

def rw_perk():
    """Star medal. The tinted body takes the perk's colour."""
    m = Model('rw_perk')
    T = M('#FFFFFF', 0.35, 0.3, emit=0.15, tint=1)
    T_D = M('#8C8C8C', 0.4, 0.3, tint=1)
    T_G = M('#FFFFFF', 0.3, emit=0.7, tint=1)
    GOLD = M('#F2C040', 0.35, 0.5, emit=0.15)
    GOLD_D = M('#C8962A', 0.4, 0.5, emit=0.1)
    cy = -0.12

    def face(prof, mats, seg=24, smooth=40):
        m.lathe(T, (0, cy, 0), prof, rot=(90, 0, 0), seg=seg, mats=mats, smooth=smooth)
    # medal disc, symmetric front and back
    face([(0.0, -0.07), (0.42, -0.07), (0.46, -0.12), (0.56, -0.12), (0.6, -0.07), (0.6, 0.07),
          (0.56, 0.12), (0.46, 0.12), (0.42, 0.07), (0.0, 0.07)],
         [T_D, T, GOLD, GOLD, GOLD_D, GOLD, GOLD, T, T_D])
    # scalloped rosette behind the disc
    pts = [((0.7 if i % 2 == 0 else 0.62) * math.cos(i * math.pi / 12), (0.7 if i % 2 == 0 else 0.62) * math.sin(i * math.pi / 12)) for i in range(24)]
    m.prism(T, (0, cy, 0), pts, 0.08)
    # faceted star on both faces
    S = star(0.4, 0.17)
    for sgn in (1, -1):
        V = [(0, cy, sgn * 0.2)] + [(x, cy + y, sgn * 0.08) for x, y in S] + [(0, cy, sgn * 0.06)]
        F = [(0, 1 + i, 1 + (i + 1) % 10) for i in range(10)] + [(11, 1 + (i + 1) % 10, 1 + i) for i in range(10)]
        m.emit(V, F, T_G, 0)
        for i in range(12):
            a = i * math.pi / 6
            m.box(T_G, (math.cos(a) * 0.51, cy + math.sin(a) * 0.51, sgn * 0.125), (0.05, 0.05, 0.02), rot=(0, 0, i * 30 + 45))
    # ribbon
    m.box(GOLD, (0, 0.52, 0), (0.14, 0.16, 0.1), 0.02)
    m.prism(T, (0, 0, 0), [(-0.12, 0.55), (0.12, 0.55), (0.34, 0.82), (-0.34, 0.82)], 0.06)
    for s in (-1, 1):
        m.prism(GOLD, (0, 0, 0), [(s * 0.03, 0.55), (s * 0.07, 0.55), (s * 0.2, 0.82), (s * 0.1, 0.82)], 0.075)
    m.box(GOLD, (0, 0.83, 0), (0.76, 0.07, 0.1), 0.02)
    # shift so the whole token is centred on the origin
    m.deform(lambda V: V - [0, 0.02, 0])
    return m


def rw_attach():
    """Elemental weapon module: a rail-mounted canister with a glowing tinted core."""
    m = Model('rw_attach')
    G = steel('#4A505A', grime=0)
    G_D = steel('#2E3238', grime=0, metal=0.4)
    G_L = steel('#A4ACB6', grime=0, metal=0.7)
    T = M('#FFFFFF', 0.4, 0.2, tint=1)
    T_D = M('#A0A0A0', 0.4, 0.2, tint=1)
    GLOW = M('#FFFFFF', 0.3, emit=1.0, tint=1)
    with m.at((0, 0, 0), (0, 0, 18)):
        # built along X, centred
        with m.at(rot=(0, 0, -90)):
            # end caps
            for s in (-1, 1):
                with m.at(scale=(1, s, 1)):
                    m.lathe(G, (0, 0, 0), [(0.3, 0.36), (0.34, 0.4), (0.34, 0.56), (0.28, 0.62), (0.2, 0.62), (0.2, 0.7), (0.12, 0.7)],
                            seg=12, mats=[G, T, G, G, G_D, G_L], smooth=40)
                    m.cyl(GLOW, (0, 0.705, 0), 0.11, 0.02, seg=10)
                    m.cyl(G_L, (0, 0.37, 0), 0.31, 0.04, seg=12)
            # glowing core
            m.lathe(GLOW, (0, 0, 0), [(0.2, -0.36), (0.25, -0.2), (0.25, 0.2), (0.2, 0.36)], seg=12, smooth=70)
            m.torus(G_D, (0, 0, 0), 0.26, 0.03, seg=12, sides=4)
            # cage struts
            for i in range(4):
                with m.at(rot=(0, i * 90 + 45, 0)):
                    m.box(G_D, (0.29, 0, 0), (0.06, 0.76, 0.08))
        # mounting rail underneath
        m.box(G_D, (0, -0.36, 0), (1.1, 0.12, 0.26), 0.02)
        m.box(G, (0, -0.28, 0), (0.8, 0.1, 0.2))
        for i in range(7):
            m.box(G, (-0.42 + i * 0.14, -0.44, 0), (0.08, 0.05, 0.3))
        for s in (-1, 1):
            m.box(G, (s * 0.48, -0.3, 0), (0.16, 0.16, 0.3))
            m.cyl(G_L, (s * 0.3, -0.36, 0.14), 0.045, 0.05, rot=(90, 0, 0), seg=8)
        # sight housing on top
        m.prism(T_D, (0, 0.3, 0), [(-0.42, -0.06), (0.42, -0.06), (0.42, 0.1), (0.32, 0.22), (-0.32, 0.22)], 0.24, bevel=0.02)
        m.box(T, (0, 0.525, 0), (0.5, 0.04, 0.16))
        for s in (-1, 1):
            for i in range(3):
                m.box(GLOW, (-0.16 + i * 0.16, 0.41, s * 0.122), (0.1, 0.07, 0.02))
    V, _, _ = m.arrays()
    c = (V.min(0) + V.max(0)) / 2
    k = 1.4 / (V[:, 0].max() - V[:, 0].min())
    m.deform(lambda V: (V - c) * k)
    return m


# ====================================================================== route fork

def gantry():
    """Slim overhead truss at a route fork. The renderer draws route names just above the beam."""
    m = Model('gantry', scale=1.0)
    S = steel('#6A7886', metal=0.4, rough=0.55, grime=0.2)
    S_D = steel('#4C5866', metal=0.4, rough=0.6, grime=0.2)
    S_L = steel('#8A96A0', metal=0.4, rough=0.5, grime=0.2)
    C = M('#8E8B86', 0.9, tex=CONCRETE, noise=0.08)
    YEL = painted('#D9A82A', wear=0)
    BLK = M('#26282C', 0.6)
    AMB = M('#FFB030', 0.3, emit=1.0)
    GRN = M('#3F6B55', 0.5, tex=METAL)
    WH = M('#E8ECEF', 0.5)
    X, Y = 6.3, 5.5
    for s in (-1, 1):
        with m.mirror(s):
            m.box(C, (X, 0.3, 0), (0.4, 0.6, 0.8), 0.05)
            m.box(S_D, (X, 0.63, 0), (0.34, 0.06, 0.7))
            for z in (-0.22, 0.22):
                m.cyl(S, (X, 3.2, z), 0.1, 5.2, seg=8, cap=False)
            for i in range(6):
                y0 = 0.8 + i * 0.75
                a, b = (-0.22, 0.22) if i % 2 else (0.22, -0.22)
                m.beam(S_D, (X, y0, a), (X, y0 + 0.75, b), 0.06)
            m.box(S_D, (X, Y, 0), (0.3, 0.6, 0.7), 0.04)
            m.beam(S_D, (X, Y - 1.0, 0), (X - 0.9, Y - 0.2, 0), 0.08)
            # hazard marker on the leg
            m.box(YEL, (X, 1.5, 0.34), (0.3, 0.8, 0.04))
            m.stripes(BLK, (X, 1.5, 0.365), 0.3, 0.8, 3, slant=0.3)
            # beacon
            m.cyl(S_D, (X, Y + 0.35, 0), 0.1, 0.1, seg=8)
            m.ball(AMB, (X, Y + 0.42, 0), (0.1, 0.12, 0.1), seg=8, rings=6, cut=0)
    # box truss
    h, d = 0.18, 0.2
    for y in (Y - h, Y + h):
        for z in (-d, d):
            m.box(S_L if y > Y else S, (0, y, z), (2 * X, 0.08, 0.08))
    n = 18
    for i in range(n):
        x0, x1 = -X + 2 * X * i / n, -X + 2 * X * (i + 1) / n
        y0, y1 = (Y - h, Y + h) if i % 2 else (Y + h, Y - h)
        for z in (-d, d):
            m.beam(S, (x0, y0, z), (x1, y1, z), 0.05, ref=(0, 0, 1))
        m.beam(S_D, (x0, Y + h, -d), (x1, Y + h, d), 0.04, ref=(0, 1, 0))
    # small direction sign over the median, clear of the lane labels
    m.box(GRN, (0, Y - 0.05, d + 0.08), (1.0, 0.6, 0.05), 0.015)
    m.box(WH, (0, Y - 0.05, d + 0.108), (0.92, 0.52, 0.01))
    m.box(GRN, (0, Y - 0.05, d + 0.116), (0.86, 0.46, 0.01))
    for s in (-1, 1):
        m.prism(WH, (s * 0.2, Y - 0.05, d + 0.125), [(s * 0.16, 0), (0, 0.14), (0, 0.05), (-s * 0.14, 0.05), (-s * 0.14, -0.05), (0, -0.05), (0, -0.14)], 0.01)
    # lane lamps
    for s in (-1, 1):
        for k in (-1, 1):
            x = s * 2.9 + k * 2.2
            m.box(S_D, (x, Y - h - 0.1, d), (0.26, 0.24, 0.16))
            m.cyl(AMB, (x, Y - h - 0.1, d + 0.09), 0.08, 0.03, rot=(90, 0, 0), seg=8)
    return m


def jersey(w=0.8, h=1.0):
    k = w / 0.8
    return [(-0.4 * k, 0), (0.4 * k, 0), (0.4 * k, 0.12 * h), (0.2 * k, 0.42 * h), (0.14 * k, 0.95 * h), (0.1 * k, h),
            (-0.1 * k, h), (-0.14 * k, 0.95 * h), (-0.2 * k, 0.42 * h), (-0.4 * k, 0.12 * h)]


def divider():
    """12 m median running from z = 0 to z = -12, crash cushion at the near end."""
    m = Model('divider', scale=0.8)
    C = M('#9A978F', 0.9, tex=CONCRETE, noise=0.1, grime=0.5)
    C2 = C.dark(0.92)
    YEL = painted('#E0AA22', wear=0.2)
    BLK = M('#24262A', 0.6, tex=METAL)
    S = steel('#7A828C')
    AMB = M('#FFA020', 0.3, emit=0.9)
    prof = jersey()
    z0 = -2.4
    n = 4
    L = (12 + z0) / n
    for i in range(n):
        zc = z0 - (i + 0.5) * L
        m.prism(C if i % 2 else C2, (0, 0, zc), prof, L - 0.06, bevel=0.03)
        if i < n - 1:
            m.box(S, (0, 0.6, zc - L / 2), (0.12, 0.5, 0.1))
        for s in (-1, 1):
            m.box(YEL, (s * 0.175, 0.72, zc), (0.03, 0.14, 1.2), rot=(0, 0, s * 6))
        m.box(YEL, (0, 1.0, zc), (0.14, 0.012, 1.0), skip=('-y',))
        m.box(S, (0, 1.08, zc), (0.05, 0.16, 0.05))
        m.box(AMB, (0, 1.2, zc), (0.1, 0.12, 0.04))
    m.grime(0.6, '#4A443C', 0.5)

    # crash cushion: telescoping bays with a striped nose
    for i in range(4):
        z = -2.15 + i * 0.5
        w = 0.82 - i * 0.02
        m.box(BLK, (0, 0.45, z), (w * 0.8, 0.7, 0.46))
        for s in (-1, 1):
            m.box(YEL, (s * w / 2 - s * 0.03, 0.5, z), (0.07, 0.62, 0.52), 0.015)
            m.stripes(BLK, (s * (w / 2 + 0.012), 0.5, z), 0.46, 0.5, 2, rot=(0, s * 90, 0))
        m.box(YEL if i % 2 == 0 else BLK, (0, 0.83, z), (w, 0.06, 0.44))
        m.box(S, (0, 0.06, z), (w, 0.12, 0.12))
    # rounded nose ending at z = 0
    nose = [(math.cos(a) * 0.39, -0.4 + math.sin(a) * 0.4) for a in np.linspace(0, math.pi, 9)]
    m.slab(YEL, 0.48, nose, 0.8, bevel=0.04)
    for s in (-1, 1):
        for k in range(2):
            y = 0.32 + k * 0.3
            m.prism(BLK, (0, y, 0.0), [(0, 0.1), (s * 0.2, -0.04), (s * 0.2, -0.14), (0, 0.0)], 0.03)
    m.box(S, (0, 0.95, -0.3), (0.08, 0.2, 0.08))
    m.cyl(BLK, (0, 1.05, -0.3), 0.12, 0.06, seg=8)
    m.cyl(AMB, (0, 1.15, -0.3), 0.1, 0.14, r2=0.08, seg=8)
    return m


# ====================================================================== effects

def shell():
    m = Model('shell')
    B = steel('#5C6450', grime=0, metal=0.4)
    D = steel('#3A3E44', grime=0)
    CU = M('#C8783A', 0.3, 0.85)
    YEL = M('#E8B820', 0.5)
    HOT = M('#FF6A20', 0.3, emit=1.0)
    prof = [(0, -0.6), (0.05, -0.55), (0.11, -0.42), (0.16, -0.26), (0.18, -0.12), (0.18, -0.04), (0.18, 0.04),
            (0.18, 0.3), (0.195, 0.31), (0.195, 0.38), (0.18, 0.39), (0.18, 0.46), (0.14, 0.6), (0, 0.6)]
    m.lathe(B, (0, 0, 0), prof, seg=14, smooth=60, mats=[HOT, HOT, B, B, YEL, B, B, CU, CU, CU, B, D, D])
    return m


def crystal(m, mat, base, tip, r, rnd, lo='#3C8CD8', hi='#E4F8FF'):
    base, tip = np.asarray(base, float), np.asarray(tip, float)
    L = np.linalg.norm(tip - base)
    n = 6
    ph = rnd.uniform(0, 6.28)
    rr = [r * rnd.uniform(0.8, 1.15) for _ in range(n)]
    sh = L * rnd.uniform(0.6, 0.75)
    ring = lambda y, k: [(math.cos(ph + i * math.pi / 3) * rr[i] * k, y, math.sin(ph + i * math.pi / 3) * rr[i] * k) for i in range(n)]
    V = np.array(ring(-0.12, 0.8) + ring(sh, 1.0) + [(r * 0.2, L, 0), (0, -0.12, 0)])
    F = []
    for i in range(n):
        j = (i + 1) % n
        F += [(i, n + i, n + j), (i, n + j, j), (n + i, 2 * n, n + j), (2 * n + 1, i, j)]
    a, b = np.array(hexc(lo)), np.array(hexc(hi))
    t = np.clip(V[:, 1] / L, 0, 1)[:, None]
    col = a + (b - a) * t ** 1.2
    col[:2 * n] *= np.array([0.85 + 0.15 * ((i % 3) / 2) for i in range(2 * n)])[:, None]
    with m.along(base, tip):
        m.emit(V, F, mat, 0, col=col)


def ice():
    """Ring of crystals around a chilled enemy's feet."""
    m = Model('ice')
    rnd = random.Random(3)
    I = M('#9AD8FF', 0.12, 0.1, emit=0.25)
    # frosted ground patch
    n = 12
    V = [(0, 0.06, 0)] + [(math.cos(i * math.pi / 6) * rnd.uniform(0.55, 0.72), 0.01, math.sin(i * math.pi / 6) * rnd.uniform(0.55, 0.72)) for i in range(n)]
    col = [hexc('#D8F2FF')] + [hexc('#6AAEE0')] * n
    m.emit(V, [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)], I, 0, closed=False, out=(0, 1, 0), col=col)
    k = 9
    for i in range(k):
        a = i * 2 * math.pi / k + rnd.uniform(-0.2, 0.2)
        d = np.array([math.cos(a), 0, math.sin(a)])
        h = [1.0, 0.55, 0.75, 0.45, 0.9, 0.5, 0.7, 0.4, 0.8][i]
        r0 = rnd.uniform(0.3, 0.38)
        base = d * r0
        tip = d * (r0 + 0.12 + h * 0.25) + [0, h, 0]
        crystal(m, I, base, tip, 0.07 + h * 0.07, rnd)
        if i % 2 == 0:
            a2 = a + 0.35
            d2 = np.array([math.cos(a2), 0, math.sin(a2)])
            crystal(m, I, d2 * 0.42, d2 * 0.68 + [0, 0.28, 0], 0.07, rnd)
    return m


MODELS = [('cage', cage, (0.5, 8)), ('rw_perk', rw_perk, (0.3, 8, False, 0.5)), ('rw_attach', rw_attach, (0.3, 8, False, 0.6)),
          ('gantry', gantry, (0.6, 6, True, 0.5)), ('divider', divider, (0.8, 8)), ('shell', shell, None), ('ice', ice, None)]
