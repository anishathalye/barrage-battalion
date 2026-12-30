"""Bridge, roadside clutter, skyline and harbor."""
import math, random
import numpy as np
from meshkit import Model, M, hexc, mix, bez, octo, sect, fbm, CONCRETE, METAL, RUST, FABRIC, WOOD
from models_props import jersey

CONC = M('#8E8B86', 0.9, tex=CONCRETE, noise=0.08, grime=0.4)
CONC_D = M('#6E6C69', 0.9, tex=CONCRETE, noise=0.08, grime=0.4)
STEEL = M('#6A7886', 0.55, 0.4, tex=METAL)      # muted slate so gameplay colours stay clear
STEEL_D = M('#4C5866', 0.6, 0.4, tex=METAL)
STEEL_L = M('#86929C', 0.55, 0.4, tex=METAL)
DARK = M('#2A2E36', 0.6, tex=METAL)
WHITE = M('#E4E6E8', 0.5)
YEL = M('#D9B44A', 0.6, tex=METAL)
LAMP = M('#FFF4DC', 0.3, emit=0.5)
BEACON = M('#FF6040', 0.3, emit=1.0)
WOODM = M('#9C7B55', 0.9, tex=WOOD, noise=0.1, grime=0.4)
WOODD = M('#7A5E40', 0.9, tex=WOOD, noise=0.1, grime=0.4)


# ====================================================================== bridge

def bridge():
    """20 m of deck edge. Road surface itself is drawn by the road shader. Spans z in [-20, 0]."""
    m = Model('bridge', scale=2.0)
    L = 20
    rnd = random.Random(3)
    for s in (-1, 1):
        with m.mirror(s):
            # curb and walkway
            m.hull(CONC, [[(5.5, -0.05, z), (6.0, -0.05, z), (6.0, 0.25, z), (5.56, 0.25, z), (5.5, 0.19, z)] for z in (0, -L)])
            m.box(CONC_D, (7.0, 0.12, -L / 2), (2.0, 0.34, L), skip=('-y',))
            for i in range(1, 8):
                m.box(CONC_D.dark(0.8), (7.0, 0.292, -i * 2.5), (2.0, 0.006, 0.05), skip=('-y', '-x', '+x', '-z', '+z'))
            for i in range(5):
                m.box(CONC_D.dark(0.85), (5.78, 0.252, -2 - i * 4), (0.44, 0.006, 0.05), skip=('-y', '-x', '+x', '-z', '+z'))
            # jersey barrier
            prof = [(-0.35, 0), (0.35, 0), (0.3, 0.25), (0.14, 0.5), (0.12, 1.0), (-0.12, 1.0), (-0.14, 0.5), (-0.3, 0.25)]
            mk = m.mark()
            for i in range(5):
                z = -2 - i * 4
                m.prism(CONC.dark(rnd.uniform(0.94, 1.04)), (6.25, 0.25, z), prof, 3.9, bevel=0.03)
                m.box(YEL, (6.115, 1.0, z), (0.03, 0.12, 0.5), skip=('+x',))
                m.box(YEL, (6.25, 1.255, z + 1.2), (0.16, 0.01, 0.6), skip=('-y',))
                m.box(STEEL_D, (6.25, 0.9, z - 2.0), (0.1, 0.4, 0.14), skip=('-y', '+y'))
            m.grime(0.9, '#4E4A44', 0.35, mk)
            # drain grates
            for z in (-5, -15):
                m.box(DARK, (5.75, 0.253, z), (0.3, 0.008, 0.8), skip=('-y',))
            # railing
            m.box(STEEL_L, (7.9, 1.5, -L / 2), (0.14, 0.1, L), skip=('-z', '+z'))
            for y in (0.75, 1.12):
                m.box(STEEL, (7.9, y, -L / 2), (0.06, 0.06, L), skip=('-z', '+z'))
            for i in range(10):
                z = -1 - i * 2
                m.box(STEEL, (7.9, 0.9, z), (0.1, 1.3, 0.1), skip=('-y', '+y'))
                m.box(STEEL_D, (7.9, 0.32, z), (0.2, 0.06, 0.2), skip=('-y',))
                for k in (-0.5, 0.5):
                    m.box(STEEL_D, (7.9, 1.0, z + k), (0.04, 1.0, 0.04), skip=('-y', '+y'))
            # deck fascia and girder
            m.box(CONC_D, (8.1, -0.6, -L / 2), (0.4, 1.8, L), skip=('-z', '+z'))
            m.box(CONC, (8.32, 0.15, -L / 2), (0.08, 0.2, L), skip=('-z', '+z', '-x'))
            m.box(STEEL_D, (8.0, -2.2, -L / 2), (0.5, 1.4, L), skip=('-z', '+z'))
            m.box(STEEL, (8.0, -2.9, -L / 2), (0.8, 0.1, L), skip=('-z', '+z'))
            for i in range(10):
                m.box(STEEL, (8.28, -2.2, -1 - i * 2), (0.08, 1.3, 0.12), skip=('-x',))
            for i in range(5):
                m.beam(STEEL_D, (8.3, -1.6, -i * 4 - 0.1), (8.3, -4.0, -i * 4 - 2), 0.3)
                m.beam(STEEL_D, (8.3, -4.0, -i * 4 - 2), (8.3, -1.6, -i * 4 - 3.9), 0.3)
                m.box(STEEL, (8.3, -4.0, -i * 4 - 2), (0.44, 0.5, 0.7))
            m.box(STEEL_D, (8.3, -4.0, -L / 2), (0.4, 0.4, L), skip=('-z', '+z'))
            # lamp post
            z = -10
            m.box(CONC, (7.4, 0.45, z), (0.5, 0.4, 0.5), 0.05)
            m.cyl(STEEL_D, (7.4, 0.9, z), 0.18, 0.5, r2=0.13, seg=8)
            m.cyl(STEEL_D, (7.4, 2.95, z), 0.12, 3.7, r2=0.08, seg=8, cap=False)
            m.tube(STEEL_D, bez((7.4, 4.7, z), (7.4, 5.3, z), (6.8, 5.3, z), 5), 0.07, seg=6, cap=None)
            m.hull(STEEL_D, [octo(5.22, 0.38, z - 0.2, z + 0.2, 0.08, 6.65), octo(5.32, 0.38, z - 0.2, z + 0.2, 0.08, 6.65),
                             octo(5.39, 0.28, z - 0.12, z + 0.12, 0.06, 6.65)])
            m.box(LAMP, (6.65, 5.2, z), (0.55, 0.05, 0.28), skip=('+y',))
            m.box(STEEL, (7.4, 1.6, z + 0.13), (0.16, 0.3, 0.06))
    m.box(CONC_D, (0, -0.8, -L / 2), (16, 1.5, L), skip=('-z', '+z'))
    return m


def tower():
    m = Model('tower', scale=8.0)
    S = STEEL.but(noise=0.06, grad=(0.85, 1.08))
    for s in (-1, 1):
        x = s * 11
        m.box(CONC_D, (x, -16, 0), (7, 10, 10), 0.4)
        m.box(CONC, (x, -11.2, 0), (6, 1.0, 8.5), 0.2)
        m.box(CONC_D.dark(0.85), (x, -19.5, 0), (7.1, 2.5, 10.1), skip=('-y',))
        # stepped, fluted leg
        for y0, y1, w, d in ((-12, 14, 3.2, 4.0), (14, 36, 2.9, 3.7), (36, 56, 2.6, 3.4)):
            m.box(S, (x, (y0 + y1) / 2, 0), (w, y1 - y0, d), 0.2)
            m.box(STEEL_L, (x, y1, 0), (w + 0.3, 0.8, d + 0.3))
            for f in (-1, 1):
                for k in (-0.8, 0, 0.8):
                    m.box(STEEL_D, (x + k, (y0 + y1) / 2, f * d / 2), (0.3, y1 - y0 - 1, 0.3), skip=('-y', '+y'))
                for k in (-1.0, 1.0):
                    m.box(STEEL_D, (x + f * w / 2, (y0 + y1) / 2, k), (0.3, y1 - y0 - 1, 0.3), skip=('-y', '+y'))
        m.box(STEEL_L, (x, 57, 0), (3.0, 2.5, 3.8), 0.3)
        m.box(STEEL, (x, 59.3, 0), (2.0, 2.2, 2.6), 0.3, taper=(0.7, 0.8))
        m.cyl(STEEL_D, (x, 60.6, 0), 0.3, 1.0, seg=5)
        m.ball(BEACON, (x, 61.2, 0), 0.5, seg=8, rings=5)
    for y, h in ((-6, 4), (30, 3.5), (44, 3), (54, 3)):
        m.box(STEEL, (0, y, 0), (22, h, 2.4), 0.2)
        for f in (-1, 1):
            m.box(STEEL_D, (0, y, f * 1.22), (18, h * 0.45, 0.15))
            for i in range(-4, 5):
                m.box(STEEL_L, (i * 2.0, y, f * 1.28), (0.3, h * 0.45, 0.15), skip=('-y', '+y'))
        if y > 0:
            # arched knees under the portals
            for s in (-1, 1):
                yb = y - h / 2
                arc = [(s * (9.8 - 4 * (1 - math.cos(a))), yb - 4 * (1 - math.sin(a))) for a in np.linspace(0, math.pi / 2, 6)]
                m.prism(STEEL, (0, 0, 0), [(s * 9.8, yb + 0.2)] + arc + [(s * 5.8, yb + 0.2)], 1.8)
    for y0, y1 in ((32, 42.5), (45.5, 52.5)):
        m.beam(STEEL_D, (-10, y0, 0), (10, y1, 0), 0.9, ref=(0, 0, 1))
        m.beam(STEEL_D, (10, y0, 0), (-10, y1, 0), 0.9, ref=(0, 0, 1))
        m.box(STEEL_L, (0, (y0 + y1) / 2, 0), (2.0, 2.0, 1.2), rot=(0, 0, 45))
    return m


def cables():
    """Main cables and hangers for one 240 m span, centred on the midpoint between towers."""
    m = Model('cables')
    span, top, low = 240.0, 57.0, 6.0

    def y(t):
        u = (t - 0.5) * 2
        return low + (top - low) * u * u
    N = 48
    for s in (-1, 1):
        x = s * 11
        pts = [(x, y(i / N), -span / 2 + i / N * span) for i in range(N + 1)]
        m.tube(STEEL_D, pts, 0.45, seg=6, cap='flat')
        for i in range(1, N):
            _, h, z = pts[i]
            m.box(STEEL_L, (x, h / 2 - 0.5, z), (0.16, h + 1, 0.16), skip=('-y', '+y'))
            if i % 2 == 0:
                m.box(STEEL, (x, h, z), (1.05, 1.05, 1.0))
            m.box(STEEL_D, (x - s * 1.4, -1.0, z), (3.0, 0.6, 1.0))
            if i % 4 == 0:
                m.box(LAMP, (x, h + 0.7, z), (0.4, 0.4, 0.4), skip=('-y',))
    return m


# ====================================================================== clutter

def cone():
    m = Model('cone')
    o = M('#E07A2A', 0.6, noise=0.05)
    m.hull(DARK, [octo(0, 0.225, -0.225, 0.225, 0.06), octo(0.05, 0.225, -0.225, 0.225, 0.06), octo(0.07, 0.19, -0.19, 0.19, 0.06)])

    def r(y):
        return 0.17 - 0.13 * (y - 0.05) / 0.7
    ys = [0.06, 0.24, 0.31, 0.4, 0.54, 0.74]
    m.lathe(o, (0, 0, 0), [(r(y), y) for y in ys] + [(0, 0.75)], seg=10, smooth=60, cap=False, mats=[o, WHITE, o, WHITE, o, o])
    return m


def crate():
    m = Model('crate', scale=0.4)
    rnd = random.Random(4)
    m.box(WOODD.dark(0.6), (0, 0.5, 0), (0.94, 0.94, 0.94), skip=('-y',))
    for i in range(4):
        with m.at(rot=(0, i * 90, 0)):
            for k in range(4):
                m.box(WOODM.dark(rnd.uniform(0.88, 1.08)), (0, 0.2 + k * 0.2, 0.48), (0.84, 0.18, 0.03), skip=('-z',))
            m.beam(WOODD, (-0.38, 0.16, 0.5), (0.38, 0.84, 0.5), 0.1, 0.04, ref=(0.7, -0.7, 0))
    for k in range(4):
        m.box(WOODM.dark(rnd.uniform(0.88, 1.08)), (-0.3 + k * 0.2, 0.975, 0), (0.18, 0.03, 0.84), skip=('-y',))
    for y in (0.07, 0.93):
        for f in (-1, 1):
            m.box(WOODD, (0, y, f * 0.47), (1.04, 0.14, 0.1))
            m.box(WOODD, (f * 0.47, y, 0), (0.1, 0.14, 0.84), skip=('-z', '+z'))
    for x in (-0.46, 0.46):
        for z in (-0.46, 0.46):
            m.box(WOODD, (x, 0.5, z), (0.13, 0.74, 0.13), skip=('-y', '+y'))
            m.box(STEEL_D, (x * 1.02, 0.95, z * 1.02), (0.12, 0.12, 0.12), skip=('-y',))
    return m


def sandbag(m, mat, pos, size, yaw=0.0, seg=8):
    w, h, d = size
    with m.at(pos, (0, yaw, 0)):
        m.tube(mat, [(-w / 2, 0, 0), (-w * 0.38, 0, 0), (0, 0, 0), (w * 0.38, 0, 0), (w / 2, 0, 0)],
               [(d * 0.36, h * 0.12), (d * 0.48, h * 0.42), (d / 2, h / 2), (d * 0.48, h * 0.42), (d * 0.36, h * 0.12)],
               seg=seg, cap='dome', ref=(0, 0, 1), sq=3)


def sandbags():
    m = Model('sandbags', scale=0.3)
    rnd = random.Random(9)
    bag = M('#A89A78', 0.95, tex=FABRIC, noise=0.1, grime=0.5)
    for r in range(3):
        for i in range(4 - (r % 2)):
            sandbag(m, bag.dark(rnd.uniform(0.86, 1.08)), (-1.0 + i * 0.66 + (r % 2) * 0.33, 0.15 + r * 0.27, rnd.uniform(-0.02, 0.02)),
                    (0.64, 0.32, 0.5), rnd.uniform(-4, 4))
    m.grime(0.4, '#5A5040', 0.4)
    return m


def sign():
    m = Model('sign', scale=0.5)
    g = M('#3F6B55', 0.5, tex=METAL)
    for x in (-0.55, 0.55):
        m.box(STEEL_D, (x, 1.6, -0.03), (0.1, 3.2, 0.08), skip=('-y',))
        m.box(CONC, (x, 0.1, -0.03), (0.3, 0.2, 0.3), 0.03)
    for y in (2.7, 3.3):
        m.box(STEEL_D, (0, y, -0.04), (1.6, 0.08, 0.05))
    m.box(g, (0, 3.0, 0.01), (1.8, 1.0, 0.06), 0.02)
    m.box(WHITE, (0, 3.0, 0.043), (1.7, 0.9, 0.006), skip=('-z',))
    m.box(g, (0, 3.0, 0.049), (1.62, 0.82, 0.006), skip=('-z',))
    rnd = random.Random(2)
    for y, x0, n in ((3.18, -0.68, 6), (2.88, -0.68, 4)):
        x = x0
        for _ in range(n):
            w = rnd.uniform(0.1, 0.16)
            m.box(WHITE, (x + w / 2, y, 0.055), (w, 0.15, 0.006), skip=('-z',))
            x += w + 0.05
    m.prism(WHITE, (0.55, 3.0, 0.055), [(0, 0.25), (0.17, 0.05), (0.06, 0.05), (0.06, -0.22), (-0.06, -0.22), (-0.06, 0.05), (-0.17, 0.05)], 0.008)
    return m


def barrier():
    """Water-filled plastic road barrier, long axis along Z."""
    m = Model('barrier', scale=0.4)
    o = M('#C8743A', 0.6, noise=0.08, grime=0.5)
    w = M('#C8C8C4', 0.6, noise=0.08, grime=0.5)
    prof = jersey(0.6, 0.9)
    for i, mat in enumerate((o, w)):
        z = -0.75 + i * 1.5
        m.prism(mat, (0, 0, z), prof, 1.42, bevel=0.04)
        m.cyl(DARK, (0, 0.92, z + 0.4), 0.06, 0.05, seg=8)
        for s in (-1, 1):
            for k in (-0.4, 0, 0.4):
                m.box(mat.dark(0.8), (s * 0.13, 0.6, z + k), (0.03, 0.36, 0.08), rot=(0, 0, s * 5))
            m.box(DARK, (s * 0.3, 0.06, z), (0.02, 0.08, 0.3))
    m.cyl(DARK, (0, 0.45, 0), 0.07, 0.8, seg=6)
    m.box(DARK, (0, 0.98, -1.2), (0.06, 0.16, 0.06))
    m.box(DARK, (0, 1.14, -1.2), (0.08, 0.2, 0.2))
    m.cyl(M('#FFB030', 0.3, emit=0.9), (0, 1.14, -1.2), 0.08, 0.12, rot=(0, 0, 90), seg=8)
    m.grime(0.4, '#4A443C', 0.5)
    return m


def car_wreck():
    """Burnt-out compact car, long axis along Z."""
    m = Model('car_wreck', scale=0.5)
    body = M('#5E6A72', 0.7, 0.3, tex=RUST, noise=0.15, grime=0.6)
    burnt = M('#2E2C2C', 0.9, tex=RUST, noise=0.2)
    glass = M('#1E2428', 0.3, 0.4)
    tyre = M('#26262A', 0.9)
    W = 0.68
    mk = m.mark()
    m.hull(body, [sect(-1.75, W * 0.85, 0.3, 0.62, 0.1), sect(-1.55, W, 0.22, 0.78, 0.1), sect(-0.7, W, 0.22, 0.86, 0.08),
                  sect(1.2, W, 0.22, 0.88, 0.08), sect(1.65, W * 0.97, 0.25, 0.84, 0.1), sect(1.78, W * 0.85, 0.32, 0.7, 0.1)], smooth=35)
    # crushed cabin
    m.hull(glass, [octo(0.84, W * 0.92, -0.75, 1.25, 0.1), octo(1.24, W * 0.72, -0.25, 0.85, 0.1, 0.03)])
    m.hull(body, [octo(1.22, W * 0.75, -0.28, 0.88, 0.1, 0.03), octo(1.3, W * 0.68, -0.2, 0.8, 0.1, 0.03)])
    for s in (-1, 1):
        for z0, z1 in ((-0.72, -0.24), (0.3, 0.3), (1.22, 0.84)):
            m.beam(body, (s * W * 0.9, 0.84, z0), (0.03 + s * W * 0.71, 1.25, z1), 0.07, 0.09)
        m.box(burnt, (s * (W + 0.005), 0.55, 0.3), (0.01, 0.5, 0.02))
        m.box(burnt, (s * (W + 0.005), 0.55, -0.6), (0.01, 0.5, 0.02))
        m.box(DARK, (s * (W + 0.01), 0.74, 0.12), (0.02, 0.04, 0.14))
    # buckled hood
    m.hull(body.dark(0.9), [[(-0.55, 0.8, -1.5), (0.55, 0.8, -1.5), (0.55, 0.83, -1.5), (-0.55, 0.83, -1.5)],
                            [(-0.58, 0.82, -1.15), (0.58, 0.82, -1.15), (0.58, 0.92, -1.15), (-0.58, 0.88, -1.15)],
                            [(-0.6, 0.84, -0.78), (0.6, 0.84, -0.78), (0.6, 0.88, -0.78), (-0.6, 0.88, -0.78)]])
    m.blotch('#7A4630', 0.7, 1.5, 0.52, mk, [body])
    m.stain((0.2, 0.9, -1.1), 1.5, '#262424', 0.85, mk)
    m.stain((-0.5, 1.2, 0.4), 0.8, '#2E2A28', 0.7, mk)
    # bumpers, grille, lamps
    m.box(DARK, (0.03, 0.36, -1.76), (1.25, 0.16, 0.14), 0.04, rot=(0, 4, 5))
    m.box(DARK, (0, 0.38, 1.78), (1.25, 0.16, 0.12), 0.04)
    m.box(burnt, (0, 0.53, -1.755), (0.5, 0.12, 0.03))
    for s in (-1, 1):
        m.box(M('#A8A8A0', 0.4), (s * 0.42, 0.54, -1.755), (0.22, 0.1, 0.03))
        m.box(M('#7A3A34', 0.5), (s * 0.42, 0.62, 1.785), (0.24, 0.1, 0.03))
    for s in (-1, 1):
        for z in (-1.1, 1.1):
            flat = s > 0 and z < 0
            r = 0.3
            c = (s * 0.6, 0.26 if flat else r, z)
            m.cyl(tyre, c, r, 0.22, rot=(0, 0, 90), seg=12, bevel=0.05, scale=(0.87 if flat else 1, 1, 1))
            m.cyl(STEEL_L, (s * 0.715, c[1], z), 0.16, 0.02, rot=(0, 0, 90), seg=8)
    m.grime(0.5, '#3A3430', 0.5)
    return m


def pallet():
    """Pallet stacked with supply crates, long axis along Z."""
    m = Model('pallet', scale=0.4)
    rnd = random.Random(6)
    for x in (-0.5, 0, 0.5):
        m.box(WOODD, (x, 0.06, 0), (0.1, 0.12, 1.6), skip=('-y',))
    for i in range(7):
        m.box(WOODM.dark(rnd.uniform(0.85, 1.05)), (0, 0.14, -0.72 + i * 0.24), (1.15, 0.04, 0.17), skip=('-y',))
    olive = M('#5C6650', 0.7, 0.1, tex=WOOD, noise=0.08, grime=0.4)
    card = M('#A08A68', 0.9, tex=FABRIC, noise=0.08, grime=0.4)

    def case(p, size, yaw):
        with m.at(p, (0, yaw, 0)):
            w, h, d = size
            m.box(olive, (0, h / 2, 0), size, 0.02)
            m.box(olive.dark(0.8), (0, h - 0.06, 0), (w + 0.03, 0.08, d + 0.03))
            for s in (-1, 1):
                m.box(STEEL_L, (s * (w / 2 + 0.01), h - 0.12, 0), (0.02, 0.1, 0.08))
                m.box(YEL, (s * (w / 2 + 0.005), h * 0.4, 0), (0.01, 0.06, d * 0.4))
    case((0, 0.16, -0.4), (1.0, 0.42, 0.72), 2)
    case((0, 0.16, 0.4), (1.0, 0.42, 0.72), -2)
    case((0.04, 0.58, -0.45), (0.76, 0.36, 0.6), 0)
    m.box(card, (-0.2, 0.78, 0.42), (0.5, 0.4, 0.5), 0.015, rot=(0, -6, 0))
    m.box(card.dark(1.15), (-0.2, 0.985, 0.42), (0.1, 0.01, 0.5), rot=(0, -6, 0), skip=('-y',))
    m.box(card.dark(0.92), (0.3, 0.73, 0.45), (0.36, 0.3, 0.45), 0.015, rot=(0, 5, 0))
    # tarp over the far end
    tarp = M('#56606A', 0.9, tex=FABRIC, noise=0.1, grime=0.4)
    G = []
    for j, z in enumerate(np.linspace(-0.82, -0.25, 5)):
        row = []
        for x, y in ((-0.56, 0.3), (-0.55, 0.6), (-0.4, 0.98), (0.05, 1.0), (0.47, 0.98), (0.56, 0.6), (0.57, 0.3)):
            row.append((x + rnd.uniform(-0.02, 0.02), y + rnd.uniform(0.0, 0.02) - (0.03 if j == 0 else 0), z))
        G.append(row)
    G = np.array(G)
    m.shell(tarp, G, 0, out=G - [0, 0.4, 0] - G * [0, 0, 1])
    m.strap(M('#B08A3A', 0.8, tex=FABRIC), [(-0.59, 0.15, -0.5), (-0.58, 0.61, -0.5), (-0.41, 1.03, -0.5), (0.49, 1.03, -0.5), (0.59, 0.61, -0.5), (0.59, 0.15, -0.5)],
            0.05, 0.015, normals=[(-1, 0, 0), (-1, 0.3, 0), (-0.5, 1, 0), (0.5, 1, 0), (1, 0.3, 0), (1, 0, 0)])
    return m


# ====================================================================== skyline

def facade(m, wall, glass, w, d, y0, h, rnd, style, x=0.0, z=0.0, floor=5.0):
    """One building mass. style: 'grid', 'band', 'fin' or 'curtain'."""
    lit = M('#D8C8A0', 0.4, emit=0.25)
    core = glass if style in ('fin', 'curtain') else wall
    m.box(core, (x, y0 + h / 2, z), (w, h, d), skip=('-y',))
    nf = max(1, int((h - 1) // floor))
    for f in range(4):
        fw, fd = (w, d) if f % 2 == 0 else (d, w)
        with m.at((x, y0, z), (0, f * 90, 0)):
            def q(mat, cx, cy, qw, qh, o=0.12):
                m.quad(mat, [(cx - qw / 2, cy - qh / 2, fd / 2 + o), (cx + qw / 2, cy - qh / 2, fd / 2 + o),
                             (cx + qw / 2, cy + qh / 2, fd / 2 + o), (cx - qw / 2, cy + qh / 2, fd / 2 + o)], out=(0, 0, 1))
            nc = max(2, int(fw // 4))
            cw = fw / nc
            for i in range(nf):
                cy = (i + 0.6) * floor
                if style == 'band':
                    q(glass, 0, cy, fw - 1.5, floor * 0.5)
                    if rnd.random() < 0.3:
                        q(lit, rnd.uniform(-fw / 3, fw / 3), cy, cw, floor * 0.5, 0.2)
                elif style == 'grid':
                    for c in range(nc):
                        q(lit if rnd.random() < 0.08 else glass, -fw / 2 + (c + 0.5) * cw, cy, cw * 0.6, floor * 0.55)
                else:
                    q(wall if style == 'curtain' else wall.dark(0.85), 0, cy + floor * 0.45, fw, 0.8 if style == 'curtain' else 1.2)
                    if rnd.random() < 0.35:
                        q(lit, -fw / 2 + (rnd.randrange(nc) + 0.5) * cw, cy, cw * 0.8, floor * 0.6, 0.08)
            if style == 'fin':
                for c in range(nc + 1):
                    m.box(wall, (-fw / 2 + c * cw, h / 2, fd / 2 + 0.2), (0.7, h, 0.6), skip=('-y', '-z'))
            elif style == 'curtain':
                for c in range(1, nc):
                    q(wall.dark(0.9), -fw / 2 + c * cw, h / 2, 0.4, h, 0.16)
    m.box(wall.dark(0.82), (x, y0 + h + 0.4, z), (w + 0.6, 0.8, d + 0.6), skip=('-y',))


def rooftop(m, x, y, z, rnd, tank=False):
    m.box(CONC_D, (x, y + 2, z), (5, 4, 5), skip=('-y',))
    m.box(STEEL_L, (x + 4.5, y + 1, z + 1), (2.5, 2, 3), skip=('-y',))
    if tank:
        tx, tz = x - 5, z - 3
        for a in (-1, 1):
            for b in (-1, 1):
                m.box(STEEL_D, (tx + a * 1.2, y + 1.5, tz + b * 1.2), (0.3, 3, 0.3), skip=('-y', '+y'))
        m.lathe(WOODD, (tx, y + 3, tz), [(2.0, 0), (2.0, 3.5), (2.2, 3.5), (0, 5.2)], seg=8, smooth=30)


def bldg(k):
    r0 = random.Random(11)
    for _ in range(k + 1):
        w, d = r0.uniform(14, 24), r0.uniform(14, 22)
    rnd = random.Random(100 + k)
    m = Model(f'bldg{k}', scale=10)
    base = ['#8C96A3', '#A39C92', '#7E8894', '#9AA3A8', '#B0A898', '#86909A'][k]
    h = [70, 45, 95, 55, 35, 80][k]
    wall = M(base, 0.8, tex=CONCRETE, grad=(0.78, 1.05))
    glass = M(mix(base, '#3E4C5C', 0.6), 0.25, 0.5, grad=(0.8, 1.15))
    if k == 0:      # stepped deco tower
        y = 0
        for f, th in ((1.0, 0.55), (0.75, 0.3), (0.5, 0.15)):
            facade(m, wall, glass, w * f, d * f, y, h * th, rnd, 'fin')
            y += h * th
        m.cyl(wall, (0, y + 3, 0), w * 0.22, 6, r2=w * 0.08, seg=4, phase=0.5, smooth=0)
        m.cyl(STEEL_L, (0, y + 10, 0), 0.7, 12, r2=0.1, seg=6)
    elif k == 1:    # office slab
        facade(m, wall, glass, w, d, 0, h, rnd, 'band')
        rooftop(m, 0, h + 0.8, 0, rnd)
    elif k == 2:    # chamfered glass skyscraper with a spire
        for f, y0, y1 in ((1.0, 0, 60), (0.78, 60, 85), (0.55, 85, 95)):
            hx, hz = w / 2 * f, d / 2 * f
            m.hull(glass, [octo(y0, hx, -hz, hz, 3 * f), octo(y1, hx, -hz, hz, 3 * f)], smooth=0)
            for y in np.arange(y0 + 5, y1, 5):
                m.hull(wall, [octo(y, hx + 0.15, -hz - 0.15, hz + 0.15, 3 * f), octo(y + 0.9, hx + 0.15, -hz - 0.15, hz + 0.15, 3 * f)], smooth=0, cap=False)
            for sx in (-1, 1):
                m.box(wall, (sx * hx, (y0 + y1) / 2, 0), (0.6, y1 - y0, 1.5), skip=('-y',))
                m.box(wall, (0, (y0 + y1) / 2, sx * hz), (1.5, y1 - y0, 0.6), skip=('-y',))
        m.hull(wall, [octo(95, w * 0.27, -d * 0.27, d * 0.27, 1.5), octo(102, 1.2, -1.2, 1.2, 0.4)], smooth=0)
        m.cyl(STEEL_L, (0, 106, 0), 0.6, 10, r2=0.1, seg=6)
        m.ball(BEACON, (0, 111, 0), 0.8, seg=6, rings=4)
    elif k == 3:    # curtain-wall tower with a sloped crown
        facade(m, wall, glass, w, d, 0, h - 12, rnd, 'curtain')
        y = h - 12
        m.hull(wall, [[(-w / 2, y, -d / 2), (w / 2, y, -d / 2), (w / 2, y, d / 2), (-w / 2, y, d / 2)],
                      [(-w / 2, y + 12, -d / 2), (w / 2, y + 2, -d / 2), (w / 2, y + 2, d / 2), (-w / 2, y + 12, d / 2)]], smooth=0)
        m.cyl(STEEL_L, (-w / 2 + 1, y + 13, 0), 0.3, 5, seg=5)
    elif k == 4:    # mid-rise block with a water tower
        facade(m, wall, glass, w, d, 0, h * 0.7, rnd, 'grid')
        facade(m, wall, glass, w * 0.7, d * 0.7, h * 0.7, h * 0.3, rnd, 'grid', x=1.5)
        rooftop(m, 2, h + 0.8, 0, rnd, tank=True)
    else:           # round tower on a podium
        facade(m, wall, glass, w * 1.2, d * 1.2, 0, 15, rnd, 'band')
        R = min(w, d) * 0.55
        m.cyl(glass, (0, 15 + (h - 15) / 2, 0), R, h - 15, seg=14, smooth=40)
        for y in np.arange(20, h, 5):
            m.cyl(wall, (0, y, 0), R + 0.25, 1.4, seg=14, smooth=40, cap=False)
        m.lathe(wall, (0, h, 0), [(R + 0.4, 0), (R + 0.4, 2), (R * 0.6, 2), (R * 0.6, 5), (0, 5)], seg=14, smooth=40)
        m.cyl(STEEL_L, (0, h + 9, 0), 0.4, 8, r2=0.1, seg=5)
    return m


def hill(k):
    m = Model(f'hill{k}')
    r = random.Random(40 + k)
    N, R = 72, 14
    ph = [r.uniform(0, 6) for _ in range(4)]
    u = np.linspace(0, 1, N + 1)[:, None]
    v = np.linspace(-1, 1, R + 1)[None]
    env = np.sin(u * math.pi) ** 0.8
    ridge = env * (40 + 14 * np.sin(u * 9 + ph[0]) + 7 * np.sin(u * 23 + ph[1]) + 3 * np.sin(u * 51 + ph[2]))
    X = np.broadcast_to((u - 0.5) * 400, (N + 1, R + 1))
    Z = np.broadcast_to(v * 70, X.shape)
    P = np.stack([X, np.full_like(X, k * 50.), Z], -1).reshape(-1, 3)
    n = fbm(P / 35).reshape(X.shape)
    gully = 1 - np.abs(fbm(P / [18, 18, 40] + 9).reshape(X.shape) * 2 - 1)
    prof = np.maximum(0, 1 - np.abs(v)) ** 1.3
    Y = ridge * prof * (0.97 + 0.3 * n) + (gully - 0.7) * 10 * prof * env
    Y = np.maximum(Y, 0) - 4
    G = np.stack([X, Y, Z], -1)
    lo, mid, hi = (('#5E6E66', '#6F7F72', '#8A8F88') if k == 0 else ('#6A7680', '#7C8790', '#9AA2A8'))
    t = np.clip((Y + 4) / 55 + (n - 0.5) * 0.6, 0, 1)[..., None]
    lo, mid, hi = (np.array(hexc(c)) for c in (lo, mid, hi))
    C = np.where(t < 0.5, lo + (mid - lo) * t * 2, mid + (hi - mid) * (t - 0.5) * 2)
    C = C * (0.9 + 0.2 * gully[..., None])
    m.shell(M(mid, 1.0), G, 0, out=(0, 1, 0), col=C)
    return m


# ====================================================================== harbor

def hull_rings(stations):
    """stations: (x, half-beam, keel y, deck y). Returns rings for a hull running along X."""
    out = []
    for x, b, k, t in stations:
        out.append([(x, t, -b), (x, k + (t - k) * 0.35, -b * 0.97), (x, k, -b * 0.7), (x, k, b * 0.7), (x, k + (t - k) * 0.35, b * 0.97), (x, t, b)])
    return out


def ship():
    m = Model('ship', scale=6)
    rnd = random.Random(11)
    hullc = M('#4A5560', 0.7, 0.2, tex=METAL, noise=0.06)
    red = M('#7A4A40', 0.8, tex=METAL)
    deck = M('#6A6E70', 0.8, tex=METAL)
    white = M('#D8DADC', 0.6, tex=METAL)
    win = M('#34404C', 0.3, 0.5)
    st = [(-30, 4.2, 1.5, 6), (-27, 5, -2, 6), (-15, 5, -2, 6), (15, 5, -2, 6), (22, 4.3, -2, 6.3), (27, 2.5, -1.5, 6.8), (30.5, 0.3, 2, 7.2)]
    m.hull(hullc, hull_rings(st), smooth=40)
    m.hull(red, hull_rings([(x * 0.99, b + 0.08, k - 0.05, 0.6) for x, b, k, t in st[1:-1]]), smooth=40)
    m.box(white, (0, 5.4, 0), (30, 0.4, 10.1), skip=('-y', '+y', '-x', '+x'))
    m.box(deck, (-2, 6.05, 0), (48, 0.1, 9.6), skip=('-y',))
    # superstructure
    m.box(white, (-22, 9, 0), (6, 6, 8), skip=('-y',))
    m.box(white, (-21.5, 13, 0), (5, 2, 8.5))
    m.box(white, (-20.5, 14.6, 0), (3.5, 1.6, 10.5))
    m.box(win, (-20.5, 14.8, 0), (3.6, 0.7, 10.6), skip=('-y', '+y'))
    for y in (8, 10.5, 13):
        m.box(win, (-22 if y < 12 else -21.5, y, 0), ((6.1 if y < 12 else 5.1), 0.6, (8.1 if y < 12 else 8.6)), skip=('-y', '+y'))
    m.box(M('#8A5A48', 0.7, tex=METAL), (-26.5, 11, 0), (2.5, 10, 3), taper=(0.8, 0.9), shift=(-0.4, 0))
    m.box(DARK, (-26.9, 16.2, 0), (2.1, 0.8, 2.8))
    m.box(STEEL_D, (-21, 17, 0), (0.3, 3.5, 0.3))
    m.box(STEEL_D, (-21, 17.5, 0), (0.3, 0.3, 3))
    m.box(M('#C8743A', 0.6), (-22, 9.5, 4.4), (3.5, 1.2, 1.0), 0.3)
    m.box(M('#C8743A', 0.6), (-22, 9.5, -4.4), (3.5, 1.2, 1.0), 0.3)
    # containers
    cols = [M(c, 0.8, 0.1, tex=METAL) for c in ('#8A5A48', '#5A7080', '#7C7A5A', '#6A6F78', '#94806A', '#5E6E60')]
    for i in range(7):
        x = -15 + i * 6
        nj = 4 if i < 6 else 2
        for j in range(nj):
            z = (j - (nj - 1) / 2) * 2.4
            for k in range(rnd.randint(2, 4) if i < 5 else rnd.randint(1, 3)):
                m.box(rnd.choice(cols), (x, 7.35 + k * 2.5, z), (5.6, 2.45, 2.3), skip=('-y',))
    # deck cranes and foremast
    cr = M('#A89A78', 0.7, tex=METAL)
    for x in (-6, 6):
        m.cyl(cr, (x, 11, 0), 0.7, 10, seg=6)
        m.box(cr, (x, 16.5, 0), (2, 1.8, 2))
        m.beam(cr, (x, 16.5, 0), (x + 7, 20, 0), 0.6, ref=(0, 0, 1))
    m.box(STEEL_L, (26, 9.5, 0), (0.4, 6, 0.4))
    m.box(white, (24, 6.8, 0), (3, 1.2, 5))
    return m


def sail(m, mat, a, b, c, bulge=0.35, n=5):
    """Billowing triangular sail between tack a, head b and clew c."""
    a, b, c = map(np.array, (a, b, c))
    G = []
    for i in range(n + 1):
        t = i / n * 0.97
        l, r = a + (b - a) * t, c + (b - c) * t
        G.append([l + (r - l) * s + [0, 0, bulge * math.sin(s * math.pi) * (1 - t * 0.8)] for s in np.linspace(0, 1, 4)])
    m.shell(mat, G, 0, out=(0, 0, 1))
    m.shell(mat, G, 0, out=(0, 0, -1))


def sailboat():
    m = Model('sailboat')
    white = M('#ECEEF0', 0.5)
    st = [(-3, 0.8, 0.2, 1.1), (-2, 1.0, -0.1, 1.05), (0, 1.0, -0.1, 1.05), (1.8, 0.7, 0.0, 1.15), (3.5, 0.05, 0.6, 1.3)]
    m.hull(white, hull_rings(st), smooth=50)
    m.paint(lambda V, N, C: np.where(V[:, 1:2] < 0.5, np.array(hexc('#4A5A70')), C))
    m.hull(white.dark(0.9), [[(-1.2, 1.0, -0.6), (-1.2, 1.0, 0.6), (-1.2, 1.5, 0.45), (-1.2, 1.5, -0.45)],
                             [(0.8, 1.0, -0.6), (0.8, 1.0, 0.6), (0.8, 1.5, 0.45), (0.8, 1.5, -0.45)],
                             [(1.5, 1.05, -0.5), (1.5, 1.05, 0.5), (1.5, 1.1, 0.4), (1.5, 1.1, -0.4)]])
    m.box(M('#34404C', 0.3, 0.5), (-0.2, 1.3, 0), (1.4, 0.15, 1.08))
    m.box(WOODD, (-2.1, 1.08, 0), (1.2, 0.06, 1.0))
    m.cyl(STEEL_L, (0.3, 5.3, 0), 0.08, 8.4, r2=0.05, seg=5)
    m.beam(STEEL_D, (0.3, 2.1, 0), (-2.6, 2.1, 0), 0.1, ref=(0, 0, 1))
    sail(m, M('#F4F0E6', 0.8, tex=FABRIC), (0.2, 2.2, 0), (0.2, 9.2, 0), (-2.6, 2.2, 0))
    sail(m, M('#E6DCC8', 0.8, tex=FABRIC), (3.2, 1.5, 0), (0.45, 8.4, 0), (0.8, 2.0, 0.1), 0.3)
    return m


MODELS = [('bridge', bridge, (1.5, 8, False, 0.6)), ('tower', tower, None), ('cables', cables, None),
          ('cone', cone, (0.3, 6)), ('crate', crate, (0.6, 8)), ('sandbags', sandbags, (0.5, 8)), ('sign', sign, None),
          ('barrier', barrier, (0.5, 8)), ('car_wreck', car_wreck, (0.6, 8)), ('pallet', pallet, (0.5, 8))]
MODELS += [(f'bldg{k}', lambda k=k: bldg(k), None) for k in range(6)]
MODELS += [('hill0', lambda: hill(0), None), ('hill1', lambda: hill(1), None), ('ship', ship, None), ('sailboat', sailboat, None)]
