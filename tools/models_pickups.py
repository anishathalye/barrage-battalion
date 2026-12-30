"""Drums, tires, gate posts, reward icons and small debris."""
import math, random
import numpy as np
from meshkit import Model, M, hexc, shade, octo, fbm, sstep, CONCRETE, METAL, FABRIC
from models_props import painted, steel
from models_soldiers import w_rifle, w_minigun, w_rocket, helmet

DARK = M('#2A2E36', 0.6, tex=METAL)


def wrap_decal(m, mat, poly, r, a0, y0, out=0.012):
    """Flat polygon (u, v) wrapped around a cylinder of radius r, centred at angle a0."""
    P = np.asarray(poly, float)
    c = P.mean(0)
    pts = np.vstack([c, P])
    a = a0 - pts[:, 0] / r
    V = np.stack([np.cos(a) * (r + out), y0 + pts[:, 1], np.sin(a) * (r + out)], 1)
    n = len(P)
    m.emit(V, [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)], mat, 180, closed=False, out=(math.cos(a0), 0, math.sin(a0)))


def drum(name, color, band, bomb=False):
    m = Model(name, scale=0.5)
    rnd = random.Random(len(name))
    body = painted(color, rough=0.42, metal=0.4, noise=0.1, wear=0, grime=0.5)
    rim = steel(shade(hexc(color), 0.7), wear=0)
    bnd = painted(band, rough=0.5, metal=0.2, wear=0)
    prof = [(0.94, 0), (1.0, 0.05), (1.0, 0.12), (0.97, 0.15), (0.97, 0.38), (0.97, 0.62), (1.02, 0.66), (1.02, 0.7), (0.97, 0.74),
            (0.97, 0.78), (0.975, 0.79), (0.975, 1.31), (0.97, 1.32), (0.97, 1.36), (1.02, 1.4), (1.02, 1.44), (0.97, 1.48),
            (0.97, 1.72), (0.97, 1.95), (1.0, 1.98), (1.0, 2.08), (0.95, 2.1), (0.92, 2.02), (0.5, 2.02), (0, 2.02)]
    mats = [rim, rim, rim, body, body, rim, rim, rim, body, bnd, bnd, bnd, body, rim, rim, rim, body, body, rim, rim, rim, rim, body, body]
    dents = [(rnd.uniform(0, 6.28), rnd.choice([0.38, 1.72]), rnd.uniform(0.04, 0.08)) for _ in range(4)]

    def dent(V, a):
        V = V.copy()
        for da, dy, dd in dents:
            ang = np.angle(np.exp(1j * (a - da)))[None]
            k = np.exp(-(ang / 0.35) ** 2 - ((V[..., 1] - dy) / 0.2) ** 2) * dd
            V[..., 0] *= 1 - k
            V[..., 2] *= 1 - k
        return V
    mk = m.mark()
    m.lathe(body, (0, 0, 0), prof, seg=24, smooth=50, mats=mats, disp=None if bomb else dent)
    # rust streaks running down from the hoops
    rc = np.array(hexc('#7A4630'))

    def rust(V, N, C):
        n = fbm(V * [3.0, 0.6, 3.0] + 3.1)
        w = (sstep(0.55, 0.7, n) * (0.35 if bomb else 0.7))[:, None]
        return C * (1 - w) + rc * w
    m.paint(rust, mk, [body, rim])
    m.grime(0.6, '#3A3028', 0.5, mk)
    # lid bungs and pressed ring
    m.cyl(rim, (0.5, 2.05, 0.3), 0.14, 0.07, seg=10, bevel=0.02)
    m.box(DARK, (0.5, 2.09, 0.3), (0.18, 0.02, 0.04))
    m.cyl(rim, (-0.55, 2.04, -0.25), 0.09, 0.05, seg=8)
    m.torus(rim, (0, 2.02, 0), 0.8, 0.025, seg=24, sides=3)

    if not bomb:
        lab = M('#B8B0A0', 0.8, tex=METAL, noise=0.1)
        ink = M('#3A3430', 0.8)
        for i in range(3):
            a = i * 2 * math.pi / 3
            wrap_decal(m, lab, [(-0.3, -0.2), (0, -0.2), (0.3, -0.2), (0.3, 0.2), (0, 0.2), (-0.3, 0.2)], 0.975, a, 1.05)
            wrap_decal(m, ink, [(0, 0.15), (0.13, 0), (0, -0.15), (-0.13, 0)], 0.975, a, 1.05, 0.02)
            # vertical weld seam
            with m.at(rot=(0, -math.degrees(a + 1.05), 0)):
                for y in (0.385, 1.715):
                    m.box(rim, (0.965, y, 0), (0.03, 0.46, 0.05))
        return m

    blk = M('#24262A', 0.6, tex=METAL)
    for i in range(14):
        a = i * 2 * math.pi / 14
        wrap_decal(m, blk, [(-0.2, -0.25), (-0.02, -0.25), (0.2, 0.25), (0.02, 0.25)], 0.975, a, 1.05)
    # detonator and beacon
    hot = M('#FF5020', 0.3, emit=1.0)
    m.lathe(DARK, (0, 2.02, 0), [(0.42, 0), (0.42, 0.08), (0.3, 0.12), (0.3, 0.26)], seg=12, smooth=40)
    m.ball(hot, (0, 2.4, 0), 0.24, seg=12, rings=7)
    for i in range(4):
        a = i * math.pi / 2 + 0.4
        d = np.array([math.cos(a), 0, math.sin(a)])
        m.tube(DARK, [d * 0.28 + [0, 2.25, 0], d * 0.28 + [0, 2.45, 0], d * 0.15 + [0, 2.63, 0], [0, 2.67, 0]], 0.025, seg=4, cap=None)
    # strapped charges
    red = M('#B02A20', 0.6, tex=FABRIC, noise=0.08)
    tape = M('#3A3C40', 0.7, tex=FABRIC)
    for i in range(4):
        with m.at(rot=(0, i * 90, 0)):
            for k in (-1, 0, 1):
                m.cyl(red, (k * 0.17, 1.72, 1.03 - abs(k) * 0.02), 0.085, 0.46, seg=6)
            m.box(tape, (0, 1.72, 1.04), (0.56, 0.1, 0.2))
            m.tube(M('#C8A040', 0.6), [(0, 1.95, 1.03), (0.05, 2.16, 1.0), (0.1, 2.12, 0.6), (0, 2.1, 0.35)], 0.025, seg=4, sub=2, cap=None)
        with m.at(rot=(0, i * 90 + 45, 0)):
            m.box(DARK, (0, 0.39, 0.97), (0.4, 0.26, 0.08))
            m.box(hot, (0, 0.39, 1.015), (0.26, 0.1, 0.02))
    return m


def tire():
    m = Model('tire', scale=0.4)
    rub = M('#2B2C30', 0.85, noise=0.12, grime=0.4)
    rub2 = M('#3A3B40', 0.8, noise=0.1)
    prof = [(0.55, 0.02), (0.85, 0.0), (0.96, 0.07), (0.98, 0.16), (0.98, 0.36), (0.96, 0.45), (0.85, 0.52), (0.55, 0.5), (0.5, 0.26), (0.55, 0.02)]
    m.lathe(rub, (0, 0, 0), prof, seg=24, smooth=60, cap=False)
    n = 24
    for i in range(n):
        with m.at(rot=(0, i * 360 / n, 0)):
            for y, t in ((0.17, 28), (0.35, -28)):
                m.box(rub2, (0.99, y, 0), (0.06, 0.15, 0.12), rot=(t, 0, 0), skip=('-x',))
    m.torus(M('#55565C', 0.7), (0, 0.515, 0), 0.72, 0.022, seg=24, sides=3)
    m.torus(rub2, (0, 0.5, 0), 0.6, 0.025, seg=24, sides=3)
    return m


def gatepost():
    m = Model('gatepost', scale=0.4)
    S = steel('#8A929E', rough=0.35, metal=0.7)
    D = steel('#3A3F48', rough=0.5, metal=0.5)
    G = M('#FFFFFF', 0.3, emit=1.0, tint=1)
    Y = painted('#E8B020', wear=0)
    # plinth
    m.hull(D, [octo(0, 0.3, -0.4, 0.4, 0.08), octo(0.24, 0.3, -0.4, 0.4, 0.08), octo(0.32, 0.24, -0.34, 0.34, 0.08)])
    m.box(Y, (0, 0.13, 0.405), (0.42, 0.14, 0.01))
    m.stripes(DARK, (0, 0.13, 0.415), 0.42, 0.14, 4)
    m.hull(S, [octo(0.32, 0.2, -0.26, 0.26, 0.06), octo(0.5, 0.14, -0.18, 0.18, 0.05)])
    # column
    m.hull(S, [octo(0.45, 0.13, -0.17, 0.17, 0.04), octo(3.0, 0.12, -0.16, 0.16, 0.04)])
    m.box(D, (0, 1.75, 0.165), (0.16, 2.5, 0.03))
    m.box(G, (0, 1.75, 0.185), (0.09, 2.4, 0.03))
    for s in (-1, 1):
        m.box(G, (s * 0.13, 1.75, 0), (0.03, 2.3, 0.1))
        for y in (0.8, 1.75, 2.7):
            m.box(D, (s * 0.14, y, 0), (0.08, 0.12, 0.24))
    for y in (0.55, 2.95):
        m.hull(D, [octo(y - 0.06, 0.16, -0.21, 0.21, 0.05), octo(y + 0.06, 0.16, -0.21, 0.21, 0.05)])
    # cap and beacon
    m.hull(D, [octo(3.0, 0.2, -0.23, 0.23, 0.06), octo(3.18, 0.2, -0.23, 0.23, 0.06), octo(3.24, 0.15, -0.17, 0.17, 0.05)])
    m.box(G, (0, 3.09, 0.235), (0.24, 0.06, 0.02))
    m.lathe(G, (0, 3.23, 0), [(0.13, 0), (0.13, 0.12), (0.08, 0.22), (0, 0.26)], seg=10, smooth=70)
    m.rivets(S, [(x, 0.32, z) for x in (-0.2, 0.2) for z in (-0.3, 0.3)], 0.03, (0, 1, 0))
    return m


def rw_weapon(name, fn, reach, back, sc):
    m = Model(name, scale=0.3)
    with m.at((0, 0, 0), (0, 90, 0), sc), m.at((0, 0, (reach - back) / 2), (18, 0, 0)):
        fn(m, reach, back, True)
    return m


def rw_damage():
    m = Model('rw_damage')
    brass = M('#D08A2A', 0.3, 0.9, tex=METAL)
    tip = M('#FF7A3A', 0.3, 0.6, emit=0.3, tex=METAL)
    for x, s in ((-0.42, 0.85), (0, 1.1), (0.42, 0.85)):
        with m.at((x, -0.6, 0), scale=s):
            m.lathe(brass, (0, 0, 0), [(0.2, 0), (0.2, 0.08), (0.17, 0.1), (0.19, 0.14), (0.19, 0.7), (0.14, 0.82), (0.14, 0.86)], seg=14)
            m.lathe(tip, (0, 0.85, 0), [(0.14, 0), (0.135, 0.12), (0.11, 0.24), (0.06, 0.36), (0, 0.44)], seg=14, smooth=70)
    # link holding the rounds together
    m.box(steel('#4A4F57'), (0, -0.25, 0), (1.25, 0.14, 0.44), 0.03)
    return m


def rw_firerate():
    m = Model('rw_firerate')
    bolt = [(0.15, 0.8), (-0.45, -0.1), (-0.05, -0.1), (-0.2, -0.8), (0.45, 0.15), (0.05, 0.15), (0.3, 0.8)]
    m.prism(M('#E89A20', 0.3, 0.5, emit=0.2, tex=METAL), (0, 0, 0), bolt, 0.2, bevel=0.04)
    inner = [(x * 0.72 + 0.01, y * 0.78) for x, y in bolt]
    m.prism(M('#FFE060', 0.3, 0.3, emit=0.6), (0, 0, 0), inner, 0.26, bevel=0.02)
    return m


def rw_troops():
    m = Model('rw_troops', scale=0.5)
    with m.at((0, -0.06, 0), (0, 180, 0), 2.9):
        helmet(m, seg=18)
    plus = [(-0.1, -0.3), (0.1, -0.3), (0.1, -0.1), (0.3, -0.1), (0.3, 0.1), (0.1, 0.1), (0.1, 0.3),
            (-0.1, 0.3), (-0.1, 0.1), (-0.3, 0.1), (-0.3, -0.1), (-0.1, -0.1)]
    m.prism(M('#7CFF4F', 0.4, emit=0.6), (0, -0.47, 0), plus, 0.15, bevel=0.025)
    return m


def rocket_proj():
    m = Model('rocket_proj')
    body, red = M('#D8D8D0', 0.5, tex=METAL), M('#E04A2A', 0.4, tex=METAL)
    with m.along((0, 0, 0), (0, 0, -1)):
        m.lathe(body, (0, 0, 0), [(0.07, -0.27), (0.09, -0.2), (0.09, 0.25), (0.06, 0.38), (0, 0.47)], seg=8, smooth=60, mats=[DARK, body, red, red])
    for i in range(4):
        with m.at(rot=(0, 0, i * 90)):
            m.prism(DARK, (0, 0, 0), [(0.08, 0.1), (0.18, 0.2), (0.18, 0.27), (0.08, 0.25)], 0.025, rot=(90, 0, 0))
    return m


def shard():
    m = Model('shard')
    m.prism(M('#FFFFFF', 0.5, 0.4, tint=1, tex=METAL), (0, 0, 0), [(-0.2, -0.15), (0.15, -0.2), (0.22, 0.1), (-0.05, 0.2)], 0.05)
    return m


def chunk():
    m = Model('chunk')
    m.box(M('#FFFFFF', 0.9, tint=1, tex=CONCRETE), (0, 0, 0), (0.3, 0.22, 0.26), 0.05, taper=(0.7, 0.8))
    return m


def casing():
    m = Model('casing')
    m.cyl(M('#E0A83A', 0.3, 1.0, tex=METAL), (0, 0, 0), 0.025, 0.1, seg=5)
    return m


FLOAT = (0.4, 8, False)
MODELS = [('drum', lambda: drum('drum', '#6B5A48', '#3A3430'), (0.8, 10)),
          ('drum_bomb', lambda: drum('drum_bomb', '#C99A1E', '#E8C040', True), (0.8, 10)),
          ('tire', tire, (0.5, 8, False)), ('gatepost', gatepost, (0.5, 8)),
          ('rw_rifle', lambda: rw_weapon('rw_rifle', w_rifle, 0.75, 0.32, 2.0), FLOAT),
          ('rw_minigun', lambda: rw_weapon('rw_minigun', w_minigun, 0.75, 0.28, 1.9), FLOAT),
          ('rw_rocket', lambda: rw_weapon('rw_rocket', w_rocket, 0.88, 0.49, 1.6), FLOAT),
          ('rw_damage', rw_damage, FLOAT), ('rw_firerate', rw_firerate, None), ('rw_troops', rw_troops, FLOAT),
          ('rocket_proj', rocket_proj, None), ('shard', shard, None), ('chunk', chunk, None), ('casing', casing, None)]
