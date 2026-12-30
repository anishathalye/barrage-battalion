"""Zombies. Bones: 0 torso, 1 head, 2 arm on -X, 3 arm on +X, 4 leg on -X, 5 leg on +X."""
import math, random
import numpy as np
from meshkit import Model, M, Sculpt, lerp, add, unit, fbm, spline, METAL, FABRIC, SKIN, LEATHER

EYE = M('#FFD23A', 0.3, emit=1.0)
SOCKET = M('#2A1A1A', 0.9)
MOUTH = M('#3A1210', 0.9)
TOOTH = M('#E8DCC0', 0.6)
BLOOD = '#6A1410'
SHOE = M('#2E2624', 0.9, tex=LEATHER)


def cloth(c, **kw):
    d = dict(rough=0.9, tex=FABRIC, noise=0.12, grime=0.4)
    d.update(kw)
    return M(c, **d)


def flesh(c, **kw):
    d = dict(rough=0.7, tex=SKIN, noise=0.12, grime=0.4)
    d.update(kw)
    return M(c, **d)


def claw(m, skin, nail, wrist, d, up, r, fingers=3, length=1.0, side=1):
    """Clawed hand starting at `wrist`, reaching along d."""
    d = unit(d)
    x = unit(np.cross(d, up))
    u = np.cross(x, d)
    w = np.asarray(wrist, float)
    L = r * length
    palm = w + d * L * 1.1
    m.tube(skin, [w - d * r * 0.3, palm, palm + d * L * 0.7], [(r * 0.9, r * 0.8), (r * 1.35, r * 0.75), (r * 1.3, r * 0.6)],
           seg=6, cap=None, cap1='dome', ref=x)
    for i in range(fingers):
        o = (i - (fingers - 1) / 2) * r * 0.85
        a = palm + d * L * 0.6 + x * o
        b = a + d * L * 1.0 + x * o * 0.5 + u * r * 0.3
        c = b + d * L * 0.8 - u * r * 0.9
        m.tube(skin, [a, b, c], [r * 0.36, r * 0.3, r * 0.12], seg=4, cap=None, cap1='tip', mats=[skin, nail], ref=x)
    t = palm - x * side * r * 1.1
    m.tube(skin, [t, t + d * L * 0.7 - x * side * r * 0.8 - u * r * 0.3, t + d * L * 1.3 - x * side * r * 0.7 - u * r * 0.7],
           [r * 0.38, r * 0.3, r * 0.12], seg=4, cap=None, cap1='tip', mats=[skin, nail])


def head(m, skin, r, jaw=1.0, seg=10):
    """Gaunt head centred at the origin, facing -Z."""
    def warp(R, C):
        # hollow cheeks and sunken eye sockets
        P = R - C[:, None]
        front = np.clip(-P[..., 2] / r, 0, 1)
        y = C[:, 1:2] / r
        cheek = np.exp(-((y + 0.25) / 0.25) ** 2) * (np.abs(P[..., 0]) / r)
        R = R.copy()
        R[..., 0] -= P[..., 0] * 0.18 * cheek
        R[..., 2] += front * r * 0.06 * np.exp(-((y - 0.1) / 0.2) ** 2)
        return R
    secs = [(-0.95, 0.4, 0.45, -0.35), (-0.7, 0.62, 0.7, -0.25), (-0.3, 0.82, 0.9, -0.08), (0.1, 0.95, 1.0, 0.0),
            (0.5, 0.92, 1.0, 0.05), (0.85, 0.6, 0.7, 0.08)]
    mk = m.mark()
    m.body(skin, [(y * r, a * r, b * r, z * r) for y, a, b, z in secs], seg=seg, warp=warp)
    m.stain((0, -0.7 * r, -0.8 * r), 0.6 * r, BLOOD, 0.7, mk)
    # brow
    m.tube(skin.dark(0.9), [(-0.7 * r, 0.3 * r, -0.65 * r), (-0.3 * r, 0.28 * r, -0.95 * r), (0.3 * r, 0.28 * r, -0.95 * r), (0.7 * r, 0.3 * r, -0.65 * r)],
           [0.1 * r, 0.14 * r, 0.14 * r, 0.1 * r], seg=4, cap='dome', ref=(0, 1, 0))
    for s in (-1, 1):
        m.ball(SOCKET, (s * 0.38 * r, 0.05 * r, -0.84 * r), (0.26 * r, 0.22 * r, 0.16 * r), seg=6, rings=4)
        m.ball(EYE, (s * 0.38 * r, 0.05 * r, -0.97 * r), 0.13 * r, seg=5, rings=3)
    # nose
    m.spike(skin.dark(0.85), (0, -0.1 * r, -0.9 * r), (0, -0.22 * r, -1.15 * r), 0.13 * r, 4)
    # gaping mouth
    m.ball(MOUTH, (0, -0.55 * r, -0.86 * r), (0.36 * r, 0.2 * r * jaw, 0.14 * r), seg=6, rings=4)
    for i in (-1, 1):
        m.spike(TOOTH, (i * 0.16 * r, -0.4 * r, -0.97 * r), (i * 0.16 * r, -0.56 * r, -0.99 * r), 0.07 * r, 3)


def foot(m, mat, x, z, r):
    m.tube(mat, [(x, r * 0.75, z + r), (x, r * 0.8, z), (x, r * 0.6, z - r * 1.4), (x, r * 0.5, z - r * 2.1)],
           [(r * 0.85, r * 0.75), (r, r * 0.8), (r * 1.05, r * 0.6), (r * 0.85, r * 0.45)], seg=6, cap='dome', sq=2.6)


def tatters(m, mat, cx, y, cz, rx, rz, n, length, rnd, arc=(0, 360)):
    """Hanging strips of torn cloth around an ellipse."""
    for i in range(n):
        a = math.radians(arc[0] + (arc[1] - arc[0]) * (i + 0.5) / n)
        o = np.array([math.cos(a), 0, math.sin(a)])
        t = np.array([-o[2], 0, o[0]])
        c = np.array([cx + o[0] * rx, y, cz + o[2] * rz])
        w = (rx + rz) * math.pi / n * (arc[1] - arc[0]) / 360 * 0.55
        L = length * rnd.uniform(0.5, 1.3)
        V = [c - t * w + [0, 0.03, 0], c + t * w + [0, 0.03, 0], c + t * w * 0.6 + o * 0.02 - [0, L * 0.6, 0],
             c + t * w * rnd.uniform(-0.5, 0.5) + o * 0.03 - [0, L, 0], c - t * w * 0.7 + o * 0.02 - [0, L * 0.5, 0]]
        m.quad(mat, V, out=o)


class Surface:
    """Samples the surface of a lofted torso. t runs 0..1 along the spine; angle 90 is the front."""

    def __init__(self, m, spine, rad):
        self.m = m
        R, C = m.rings(spine, rad, seg=4, sub=6)
        self.C = C
        self.X = R[:, 0] - C
        self.Y = R[:, 1] - C

    def _i(self, t):
        f = min(max(t, 0), 1) * (len(self.C) - 1)
        i = min(int(f), len(self.C) - 2)
        return i, f - i

    def _g(self, A, t):
        i, f = self._i(t)
        return A[i] * (1 - f) + A[i + 1] * f

    def c(self, t):
        return self._g(self.C, t)

    def r(self, t, off=0.0):
        return (np.linalg.norm(self._g(self.X, t)) + off, np.linalg.norm(self._g(self.Y, t)) + off)

    def n(self, t, a):
        a = math.radians(a)
        return unit(self._g(self.X, t) * math.cos(a) + self._g(self.Y, t) * math.sin(a))

    def at(self, t, a, off=0.0):
        r = math.radians(a)
        return self.c(t) + self._g(self.X, t) * math.cos(r) + self._g(self.Y, t) * math.sin(r) + self.n(t, a) * off

    def rip(self, mat, t, a, dt, da, rnd, n=9):
        V = [self.at(t, a, 0.014)]
        ks = [rnd.uniform(0.6, 1.1) if i % 2 else 1.0 for i in range(n)]
        for f, off in ((0.55, 0.014), (1.0, 0.008)):
            for i in range(n):
                q = i * 2 * math.pi / n
                V.append(self.at(t + math.sin(q) * dt * ks[i] * f, a + math.cos(q) * da * ks[i] * f, off))
        T = []
        for i in range(n):
            a0, a1, b0, b1 = 1 + i, 1 + (i + 1) % n, 1 + n + i, 1 + n + (i + 1) % n
            T += [(0, a0, a1), (a0, b0, b1), (a0, b1, a1)]
        self.m.emit(V, T, mat, 180, closed=False, out=self.n(t, a))

    def strap(self, mat, path, w, off=0.014):
        P = spline(path, 2)
        self.m.strap(mat, [self.at(t, a, off) for t, a in P], w, 0.016, normals=[self.n(t, a) for t, a in P])

    def strip(self, mat, path, off=0.008):
        G = np.array([[self.at(t, a - w, off), self.at(t, a, off), self.at(t, a + w, off)] for t, a, w in path])
        self.m.shell(mat, G, 0, out=[self.n(t, a) for t, a, _ in path for _ in range(3)])


SHIRTS = ['#D8352A', '#C24A2C', '#B8263A', '#D85A30']
PANTS = ['#4A2E2C', '#3E3640', '#5A3A30', '#4A2828']
SKINS = ['#D09A84', '#C4A08A', '#D8A090', '#BE9C88']
HAIR = ['#3A2A22', '#5A5048', '#2A2A2A', '#7A4A2A']


def shambler(name, v=0):
    m = Model(name, scale=0.15)
    rnd = random.Random(v * 7 + 8)
    shirt = cloth(SHIRTS[v]); shirt_d = shirt.dark(0.72)
    pant = cloth(PANTS[v]); skin = flesh(SKINS[v])
    nail = M('#4A3A30', 0.6)
    hip = 0.56
    bulk = [1.0, 1.1, 0.92, 1.04][v]

    # legs with bent knees
    for s, b in ((-1, 4), (1, 5)):
        x = s * 0.12
        m.bone(b, (x, hip, 0))
        k = (x * 1.1, 0.32, -0.09 - (0.03 if s > 0 else 0))
        a = (x * 1.15, 0.1, 0.03)
        torn = (s > 0) == (v % 2 == 0)
        mk = m.mark()
        m.tube(pant, [(x, hip + 0.03, 0), lerp((x, hip, 0), k, 0.5), k, lerp(k, a, 0.45), a],
               [0.1 * bulk, 0.095 * bulk, 0.075, 0.07 if not torn else 0.055, 0.065 if not torn else 0.045],
               seg=7, cap='dome', cap1='flat', mats=[pant, pant, pant, skin if torn else pant])
        if torn:
            m.tube(pant, [lerp(k, a, 0.2), lerp(k, a, 0.55)], [0.082, 0.08], seg=7, cap=None, jag=(1, 0.06, v))
        m.grime(0.4, '#2A201C', 0.5, mk)
        foot(m, skin.dark(0.85) if (torn and v >= 2) else SHOE, a[0], a[2], 0.075)

    # hunched torso
    m.bone(0, (0, hip, 0))
    tw = 0.03 if v % 2 else -0.03
    spine = [(0, hip - 0.06, 0.02), (0, hip + 0.06, 0.02), (tw * 0.5, hip + 0.18, 0.0), (tw, hip + 0.3, -0.04), (tw, hip + 0.4, -0.1), (tw, hip + 0.45, -0.16)]
    rad = [(0.15, 0.11), (0.19, 0.135), (0.18, 0.13), (0.22, 0.15), (0.235, 0.145), (0.12, 0.1)]
    rad = [(a * bulk, b * bulk) for a, b in rad]
    S = Surface(m, spine, rad)
    mk = m.mark()
    m.tube(shirt, spine, rad, seg=10, sub=2, mats=[pant, shirt, shirt, shirt, shirt], cap='dome')
    # torn hem
    m.tube(shirt_d, [spine[2], (0, hip + 0.03, 0.02)], [(rad[2][0] * 1.04, rad[2][1] * 1.06), (rad[1][0] * 1.12, rad[1][1] * 1.15)],
           seg=10, cap=None, jag=(1, 0.08, v + 3), fixed=(0, 1, 0))
    m.stain(S.at(0.6, 80), 0.17, BLOOD, 0.75, mk, [shirt, shirt_d])
    m.stain(S.at(0.4, 300), 0.12, BLOOD, 0.6, mk, [shirt, shirt_d])
    # exposed skin through rips
    flip = 1 if v % 2 else -1

    def ang(a):
        return a if flip > 0 else 180 - a
    S.rip(skin, 0.66, ang(240), 0.13, 22, rnd)
    S.rip(skin, 0.5, ang(125), 0.08, 20, rnd)
    tatters(m, shirt_d, 0, hip + 0.04, 0.02, rad[1][0] * 1.05, rad[1][1] * 1.08, 6, 0.12, rnd)
    strap = M('#4A3A30', 0.8, tex=LEATHER)
    if v == 0:      # dock worker: suspenders
        for s in (-1, 1):
            f, b = (65, 295) if s > 0 else (115, 245)
            S.strap(strap, [(0.38, f), (0.55, f), (0.72, f), (0.86, f + (b - f) * 0.25), (0.9, (f + b) / 2), (0.86, f + (b - f) * 0.75), (0.72, b), (0.55, b), (0.38, b)], 0.045)
    elif v == 1:    # open vest over a gut
        S.rip(skin, 0.52, 90, 0.14, 30, rnd)
        m.band(cloth('#5A4A3A'), [S.c(t) for t in (0.25, 0.45, 0.65, 0.85)], [S.r(t, 0.035) for t in (0.25, 0.45, 0.65, 0.85)],
               (125, 415), seg=8, thick=0.015, jag=(0, 0.06, 4))
    elif v == 2:    # office worker with a tie
        S.strip(M('#E0D8C8', 0.9, tex=FABRIC), [(0.88, 90, 30), (0.7, 90, 22), (0.55, 90, 12), (0.45, 90, 3)], 0.012)
        S.strip(M('#3A3040', 0.8, tex=FABRIC), [(0.88, 90, 7), (0.7, 88, 6), (0.55, 85, 9), (0.45, 83, 11), (0.4, 82, 2)], 0.02)
    else:           # diagonal strap
        S.strap(strap, [(0.85, 140), (0.72, 115), (0.6, 85), (0.5, 55), (0.4, 25)], 0.06)
        S.strap(strap, [(0.85, 220), (0.72, 245), (0.6, 275), (0.5, 305), (0.4, 335)], 0.06)

    # head
    neck = (tw, hip + 0.44, -0.15)
    m.bone(1, neck)
    hr = 0.175
    hc = (tw * 1.5, hip + 0.64, -0.25)
    m.tube(skin, [add(neck, (0, -0.08, 0.05)), add(hc, (0, -0.06, 0.04))], [0.085, 0.075], seg=6, cap=None)
    with m.at(hc, (10, 0, 12 if v % 2 else -10)):
        head(m, skin, hr, jaw=1.0 + 0.3 * (v % 2))
        hair = M(HAIR[v], 0.9, tex=FABRIC, noise=0.15)
        if v == 0:      # battered hard hat
            hat = M('#B8742A', 0.5, tex=METAL, noise=0.15)
            with m.at((0, hr * 0.4, 0), (-10, 0, -12)):
                m.lathe(hat, (0, 0, 0), [(hr * 1.3, 0), (hr * 1.3, 0.025), (hr * 1.05, 0.035), (hr * 0.95, hr * 0.5), (hr * 0.55, hr * 0.85), (0, hr * 0.95)], seg=10, smooth=60)
        elif v == 1:    # fringe of hair
            m.band(hair, [(0, -0.2 * hr, 0.05 * hr), (0, 0.45 * hr, 0.05 * hr)], [(1.02 * hr, 1.08 * hr), (1.0 * hr, 1.08 * hr)], (165, 375), seg=6, thick=0.02, fixed=(0, 1, 0), jag=(0, 0.04, 2))
        elif v == 2:    # long messy hair
            m.ball(hair, (0, 0.3 * hr, 0.15 * hr), (1.05 * hr, 0.85 * hr, 1.08 * hr), seg=8, rings=6, cut=0)
            m.band(hair, [(0, 0.3 * hr, 0.15 * hr), (0, -0.55 * hr, 0.25 * hr)], [(1.05 * hr, 1.08 * hr), (1.1 * hr, 1.08 * hr)], (155, 385), seg=7, thick=0, fixed=(0, 1, 0), jag=(1, 0.08, 5))
        else:           # bandage
            m.tube(cloth('#D8CCB0'), [(0, 0.42 * hr, 0.04 * hr), (0, 0.66 * hr, 0.06 * hr)], [(1.0 * hr, 1.08 * hr), (0.86 * hr, 0.95 * hr)], seg=10, cap=None, fixed=(0, 1, 0))

    # reaching arms
    for s, b in ((-1, 2), (1, 3)):
        S = (tw + s * 0.25 * bulk, hip + 0.37, -0.09)
        m.bone(b, S)
        reach = 0.5 if (s > 0 or v % 2 == 0) else 0.4
        drop = 0.0 if s > 0 else (0.14 if v % 2 else 0.06)
        E = (S[0] + s * 0.06, S[1] - 0.08 - drop * 0.5, S[2] - reach * 0.5)
        H = (E[0] - s * 0.04, E[1] + 0.04 - drop * 0.6, S[2] - reach)
        ar = 0.07 * bulk
        bare = (v == 3 and s < 0)
        m.tube(skin, [S, lerp(S, E, 0.5), E, lerp(E, H, 0.4), H], [ar * 1.15, ar, ar * 0.8, ar * 0.85, ar * 0.6], seg=6, cap='round' if bare else None, cap1=None)
        if not bare:
            end = lerp(S, E, 0.9 if s > 0 else 0.6)
            m.tube(shirt, [S, lerp(S, end, 0.5), end], [ar * 1.35, ar * 1.25, ar * 1.25], seg=7, cap='round', cap1=None, jag=(2, 0.05, v * 2 + b))
        claw(m, skin, nail, H, np.subtract(H, E), (0, 1, 0), 0.05, side=s)
    return m


def shambler_lod():
    m = Model('shambler_lod', lod=True)
    shirt, pant, skin = cloth(SHIRTS[0], noise=0), cloth(PANTS[0], noise=0), flesh(SKINS[0], noise=0)
    hip = 0.56
    for s, b in ((-1, 4), (1, 5)):
        x = s * 0.12
        m.bone(b, (x, hip, 0))
        m.tube(pant, [(x, hip + 0.04, 0.01), (x * 1.1, 0.32, -0.1), (x * 1.15, 0.06, 0.02)], [0.1, 0.08, 0.07], seg=5, cap=None, cap1='flat')
        m.box(SHOE, (x * 1.15, 0.05, -0.03), (0.13, 0.1, 0.22), skip=('-y',))
    m.bone(0, (0, hip, 0))
    m.tube(shirt, [(0, hip - 0.04, 0.02), (0, hip + 0.12, 0.01), (0, hip + 0.32, -0.05), (0, hip + 0.44, -0.14)],
           [(0.19, 0.12), (0.19, 0.135), (0.25, 0.15), (0.17, 0.11)], seg=8, cap='flat', cap1='dome', mats=[pant, shirt, shirt])
    m.bone(1, (0, hip + 0.44, -0.15))
    hc = (0, hip + 0.63, -0.24)
    m.tube(skin, [(0, hip + 0.42, -0.13), hc], 0.08, seg=4, cap=None)
    m.ball(skin, hc, (0.17, 0.19, 0.18), seg=8, rings=5)
    m.quad(EYE, [add(hc, p) for p in ((-0.1, -0.02, -0.19), (0.1, -0.02, -0.19), (0.1, 0.04, -0.19), (-0.1, 0.04, -0.19))], out=(0, 0, -1))
    for s, b in ((-1, 2), (1, 3)):
        S = (s * 0.25, hip + 0.37, -0.09)
        m.bone(b, S)
        m.tube(shirt, [add(S, (-s * 0.07, 0, 0)), add(S, (s * 0.05, -0.08, -0.25)), add(S, (s * 0.02, -0.06, -0.6))], [0.1, 0.07, 0.06], seg=5, cap='dome', mats=[shirt, skin])
    return m


def sprinter():
    m = Model('sprinter', scale=0.15)
    rnd = random.Random(8)
    shirt = cloth('#E0562A'); shirt_d = shirt.dark(0.7)
    pant = cloth('#3E3A44'); skin = flesh('#D09A84')
    bone = M('#F2E6D0', 0.6, noise=0.08)
    hip = 0.64
    for s, b in ((-1, 4), (1, 5)):
        x = s * 0.1
        m.bone(b, (x, hip, 0))
        k = (x * 1.1, 0.37, -0.14)
        a = (x * 1.1, 0.1, 0.06)
        m.tube(skin, [(x, hip + 0.02, 0), lerp((x, hip, 0), k, 0.45), k, lerp(k, a, 0.35), a],
               [0.085, 0.085, 0.06, 0.068, 0.042], seg=7, cap='dome', cap1='flat', mats=[pant, pant, skin, skin])
        m.tube(pant, [lerp((x, hip, 0), k, 0.7), lerp(k, a, 0.1)], [0.085, 0.08], seg=7, cap=None, jag=(1, 0.06, b))
        foot(m, M('#C8C0B0', 0.8, tex=LEATHER), a[0], a[2], 0.065)
    m.bone(0, (0, hip, 0))
    spine = [(0, hip - 0.05, 0.03), (0, hip + 0.06, 0.0), (0, hip + 0.18, -0.06), (0, hip + 0.3, -0.13), (0, hip + 0.39, -0.21), (0, hip + 0.43, -0.27)]
    rad = [(0.12, 0.1), (0.15, 0.11), (0.13, 0.1), (0.19, 0.13), (0.21, 0.12), (0.1, 0.09)]
    mk = m.mark()
    m.tube(shirt, spine, rad, seg=10, sub=2, mats=[pant, skin, shirt, shirt, shirt])
    m.stain((0.04, hip + 0.3, -0.27), 0.13, BLOOD, 0.7, mk, [shirt])
    # racing stripe
    S = Surface(m, spine, rad)
    m.tube(cloth('#F0E0C0'), [S.c(0.56), S.c(0.64)], [S.r(0.56, 0.008), S.r(0.64, 0.008)], seg=10, cap=None)
    m.tube(shirt_d, [S.c(0.48), S.c(0.4)], [S.r(0.48, 0.008), S.r(0.4, 0.03)], seg=10, cap=None, jag=(1, 0.07, 3))
    S.rip(skin, 0.72, 110, 0.07, 20, rnd)
    tatters(m, shirt_d, 0, hip + 0.2, -0.06, 0.13, 0.11, 4, 0.14, rnd, (20, 160))
    # bony spines down the back
    for i, t in enumerate((0.85, 0.72, 0.6, 0.48)):
        n = S.n(t, 270)
        m.spike(bone, S.at(t, 270, -0.03), S.at(t, 270) + n * (0.13 - i * 0.02), 0.035, 4)
    neck = (0, hip + 0.42, -0.25)
    m.bone(1, neck)
    hr = 0.16
    hc = (0, hip + 0.6, -0.36)
    m.tube(skin, [add(neck, (0, -0.07, 0.06)), add(hc, (0, -0.06, 0.05))], [0.075, 0.065], seg=6, cap=None)
    with m.at(hc, (10, 0, -6)):
        head(m, skin, hr, jaw=1.5)
        for i in range(5):
            a = math.radians(-40 + i * 30)
            p = np.array([0, math.cos(a) * hr * 0.9, math.sin(a) * hr + 0.01])
            d = unit((0, math.cos(a) + 0.3, math.sin(a) + 0.6))
            m.tube(bone, [p, p + d * 0.14], [(0.025, 0.05), (0.005, 0.01)], seg=4, cap=None, cap1='tip')
    for s, b in ((-1, 2), (1, 3)):
        S = (s * 0.22, hip + 0.37, -0.2)
        m.bone(b, S)
        E = (S[0] + s * 0.08, S[1] - 0.24, S[2] + 0.14)
        H = (E[0], E[1] - 0.1, E[2] + 0.22)
        m.tube(skin, [S, lerp(S, E, 0.5), E, lerp(E, H, 0.4), H], [0.075, 0.062, 0.05, 0.058, 0.04], seg=6, cap='round', cap1=None)
        m.tube(shirt, [S, lerp(S, E, 0.4)], [0.09, 0.08], seg=7, cap='round', cap1=None, jag=(1, 0.04, b))
        m.spike(bone, E, add(E, (0, 0.06, 0.12)), 0.03, 4)
        claw(m, skin, bone, H, np.subtract(H, E), (0, 1, 0), 0.05, length=1.4, side=s)
    return m


def bloater():
    m = Model('bloater', scale=0.2)
    rnd = random.Random(7)
    shirt = cloth('#6A2E5A'); shirt_d = shirt.dark(0.7)
    pant = cloth('#4A2E2C'); skin = flesh('#E0A860', rough=0.5, noise=0.15)
    glow = M('#FFB020', 0.4, emit=0.9)
    sore = M('#B8503A', 0.5, tex=SKIN)
    hip = 0.42
    for s, b in ((-1, 4), (1, 5)):
        x = s * 0.22
        m.bone(b, (x, hip, 0))
        k = (x * 1.15, 0.26, -0.07)
        a = (x * 1.15, 0.1, 0.02)
        m.tube(pant, [(x, hip + 0.05, 0), k, a], [0.17, 0.15, 0.12], seg=8, cap='dome', cap1='flat')
        m.tube(pant, [lerp(k, a, 0.3), lerp(k, a, 0.8)], [0.155, 0.15], seg=8, cap=None, jag=(1, 0.05, b))
        foot(m, SHOE, a[0], a[2], 0.11)

    m.bone(0, (0, hip, 0))
    sc = Sculpt(0.04, 0.12)
    sc.ball((0, 0.76, -0.1), (0.5, 0.44, 0.47))
    sc.ball((0, 0.62, -0.25), (0.36, 0.25, 0.3))
    sc.ball((0, 1.02, 0.05), (0.44, 0.28, 0.36))
    sc.ball((0, 1.12, 0.18), (0.28, 0.2, 0.22))
    sc.ball((0.2, 0.95, -0.3), (0.2, 0.15, 0.15), mirror=True)
    sc.ball((0.4, 1.02, -0.04), 0.17, mirror=True)

    def fm(C):
        n = fbm(C * 9) - 0.5
        out = []
        for (x, y, z), e in zip(C, n):
            if y < 0.56:
                out.append(pant)
            elif y > 0.98 + z * 0.5 + e * 0.2:
                out.append(shirt)
            else:
                out.append(skin)
        return out
    mk = m.mark()
    m.sculpt(skin, sc, 800, fmat=fm)
    m.blotch('#C06A48', 0.5, 1.2, 0.55, mk, [skin])
    # glowing pustules
    for i in range(10):
        a = i * 2.4
        y = 0.62 + (i % 5) * 0.13
        d = np.array([math.cos(a), 0.1 + (i % 5) * 0.12, math.sin(a)])
        c = np.array([0, y, -0.05])
        p = sc.hit(c + d * 1.2, -d)
        n = sc.grad(p[None])[0]
        r = 0.06 + (i % 3) * 0.025
        m.stain(p, r * 2.2, '#A83A2A', 0.7, mk, [skin])
        with m.along(p - n * r * 0.2, p + n):
            m.lathe(glow, (0, 0, 0), [(r * 1.3, -0.02), (r, r * 0.25), (r * 0.75, r * 0.7), (0, r * 0.95)], seg=7, smooth=80, cap=False, mats=[sore, glow, glow])
    # rope belt
    pts = []
    for i in range(17):
        a = i * 2 * math.pi / 16
        d = np.array([math.cos(a), 0, math.sin(a)])
        pts.append(sc.hit(np.array([0, 0.56, -0.08]) + d * 1.2, -d) + d * 0.01)
    m.tube(M('#2A2E36', 0.7, tex=LEATHER), pts, 0.035, seg=4, cap=None, ref=(0, 1, 0))
    tatters(m, shirt_d, 0, 0.56, -0.1, 0.46, 0.43, 7, 0.14, rnd, (10, 170))

    neck = (0, 1.12, -0.07)
    m.bone(1, neck)
    hr = 0.19
    with m.at((0, 1.3, -0.2), (10, 0, -8)):
        m.ball(skin, (0, -0.55 * hr, 0.0), (0.95 * hr, 0.55 * hr, 0.75 * hr), seg=8, rings=5)
        head(m, skin, hr, jaw=1.3)
        m.ball(glow, (0.5 * hr, 0.75 * hr, 0.2 * hr), 0.3 * hr, seg=6, rings=4)
    for s, b in ((-1, 2), (1, 3)):
        S = (s * 0.46, 1.01, -0.06)
        m.bone(b, S)
        E = (S[0] + s * 0.15, S[1] - 0.25, S[2] - 0.1)
        H = (E[0] + s * 0.02, E[1] - 0.13, E[2] - 0.24)
        m.tube(skin, [S, lerp(S, E, 0.5), E, lerp(E, H, 0.5), H], [0.15, 0.14, 0.11, 0.115, 0.075], seg=8, cap=None)
        m.tube(shirt, [S, lerp(S, E, 0.6)], [0.17, 0.165], seg=8, cap='round', cap1=None, jag=(1, 0.06, b))
        m.ball(glow, add(lerp(E, H, 0.5), (s * 0.08, 0.06, 0)), 0.05, seg=6, rings=4)
        claw(m, skin, M('#4A3A30', 0.6), H, np.subtract(H, E), (0, 1, 0), 0.075, side=s)
    return m


MODELS = [(f'shambler{v}', lambda v=v: shambler(f'shambler{v}', v), (0.4, 8)) for v in range(4)] + [
    ('shambler_lod', shambler_lod, (0.4, 8)), ('sprinter', sprinter, (0.4, 8)), ('bloater', bloater, (0.5, 10))]
