"""Support units: the Bulldog light tank and Sgt. Volt."""
import math
import numpy as np
from meshkit import (Model, M, hexc, shade, mix, lerp, add, bez, sag, unit, spline, fbm, sstep,
                     octo, sect, NONE, METAL, RUST, FABRIC, WOOD, SKIN, LEATHER, CAMO)
from models_props import star


# ====================================================================== tank
# Bones: 0 hull and treads, 1 turret, 6 barrel (slides +Z for recoil).
TANK_MUZZLE = (0.0, 1.25, -2.3)


def tank():
    m = Model('tank', scale=0.35)
    kw = dict(rough=0.5, metal=0.25, tex=METAL, noise=0.07, wear=0.4, grime=0.5)
    BL = M('#2F6FD8', **kw)
    BL_D = M('#234C96', **kw)
    BL_L = M('#5C93E6', **kw)
    ST = M('#7D8794', 0.4, 0.6, tex=METAL, noise=0.06, wear=0.3)
    ST_D = M('#454B55', 0.45, 0.55, tex=METAL, noise=0.08)
    TR = M('#2E3034', 0.7, 0.3, tex=METAL, noise=0.12)
    TR_L = M('#4A4D53', 0.6, 0.4, tex=METAL)
    RUB = M('#25262A', 0.85, tex=LEATHER)
    WH = M('#EEF1F5', 0.5, tex=METAL)
    CAN = M('#8C8468', 0.9, tex=FABRIC, noise=0.1)
    LAMP = M('#FFF0C8', 0.3, emit=0.9)
    TAIL = M('#FF4030', 0.3, emit=0.8)
    GLASS = M('#7FD8FF', 0.15, 0.3, emit=0.35)

    m.bone(0, (0, 0, 0))
    # treads
    path = [(-1.05, 0.04), (1.05, 0.04), (1.42, 0.3), (1.46, 0.5), (1.3, 0.64), (-1.3, 0.64), (-1.48, 0.5), (-1.44, 0.3)]
    P = np.array(path + path[:1])
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    for s in (-1, 1):
        with m.mirror(s):
            x = 0.8
            inner = [(z * 0.97, 0.34 + (y - 0.34) * 0.9) for z, y in path]
            m.side(TR, x, inner, 0.4)
            n = 34
            for i in range(n):
                t = (i + 0.5) / n * d[-1]
                k = min(np.searchsorted(d, t, 'right') - 1, len(path) - 1)
                q = P[k] + (P[k + 1] - P[k]) * (t - d[k]) / (d[k + 1] - d[k])
                dz, dy = P[k + 1] - P[k]
                ang = math.degrees(math.atan2(-dy, dz))
                m.box(TR_L if i % 2 else TR, (x, q[1], q[0]), (0.46, 0.07, 0.12), rot=(ang, 0, 0))
            # road wheels
            for i in range(5):
                z = -0.92 + i * 0.46
                m.cyl(RUB, (x + 0.2, 0.25, z), 0.19, 0.06, rot=(0, 0, 90), seg=12)
                m.cyl(ST, (x + 0.225, 0.25, z), 0.13, 0.04, rot=(0, 0, 90), seg=10)
                m.cyl(ST_D, (x + 0.245, 0.25, z), 0.06, 0.05, r2=0.04, rot=(0, 0, -90), seg=6)
            for z in (-1.25, 1.25):
                m.cyl(ST_D, (x + 0.2, 0.45, z), 0.15, 0.06, rot=(0, 0, 90), seg=8)
                m.cyl(ST, (x + 0.23, 0.45, z), 0.07, 0.03, rot=(0, 0, 90), seg=6)
            # fender and side skirt
            m.side(BL, 0.8, [(-1.55, 0.62), (-1.35, 0.76), (1.4, 0.76), (1.52, 0.66), (1.52, 0.6), (1.38, 0.7), (-1.33, 0.7), (-1.5, 0.58)], 0.52)
            for i in range(4):
                z = -0.93 + i * 0.62
                m.box(BL_D if i % 2 else BL, (1.035, 0.6, z), (0.05, 0.26, 0.58), 0.015)
            m.box(WH, (1.062, 0.62, -0.93), (0.01, 0.06, 0.4))
            # stowage on the fender
            m.box(ST_D, (0.82, 0.84, 0.95), (0.3, 0.16, 0.6), 0.03)
            m.box(BL_D, (0.82, 0.82, -0.75), (0.26, 0.12, 0.4), 0.02)
            # headlamp
            m.cyl(ST_D, (0.8, 0.86, -1.22), 0.09, 0.14, rot=(90, 0, 0), seg=10)
            m.cyl(LAMP, (0.8, 0.86, -1.295), 0.07, 0.02, rot=(90, 0, 0), seg=10)
            m.box(TAIL, (0.8, 0.8, 1.44), (0.16, 0.07, 0.05))

    # hull
    m.hull(BL_D, [sect(-1.5, 0.55, 0.42, 0.6, 0.05), sect(-1.1, 0.58, 0.25, 0.7, 0.05), sect(1.3, 0.58, 0.25, 0.7, 0.05), sect(1.48, 0.55, 0.4, 0.7, 0.05)])
    m.hull(BL, [octo(0.66, 0.72, -1.52, 1.5, 0.12), octo(0.74, 0.72, -1.52, 1.5, 0.12), octo(1.0, 0.62, -0.95, 1.4, 0.12)])
    # glacis: spare track links and a dozer-like bumper
    gl = math.degrees(math.atan2(0.26, 0.57))
    with m.at((0, 0.87, -1.235), (-(90 - gl), 0, 0)):
        m.box(BL_L, (0, 0, 0.01), (1.0, 0.46, 0.04), 0.015)
        for i in range(4):
            m.box(TR_L, (-0.22, -0.15 + i * 0.1, 0.05), (0.4, 0.08, 0.05))
        m.box(ST_D, (0.28, 0.08, 0.06), (0.26, 0.16, 0.08), 0.02)
        m.box(GLASS, (0.28, 0.0, 0.07), (0.2, 0.02, 0.04))
    m.box(ST_D, (0, 0.5, -1.5), (1.1, 0.16, 0.14), 0.03)
    for s in (-1, 1):
        m.torus(ST, (s * 0.38, 0.48, -1.58), 0.06, 0.02, rot=(0, 0, 90), seg=8, sides=4)
    # engine deck
    m.box(ST_D, (0, 1.0, 1.08), (0.9, 0.04, 0.5))
    for i in range(5):
        m.box(ST, (0, 1.03, 0.9 + i * 0.09), (0.84, 0.03, 0.04))
    for s in (-1, 1):
        m.cyl(ST_D, (s * 0.35, 0.82, 1.5), 0.09, 0.16, rot=(90, 0, 0), seg=8)
        m.cyl(RUB, (s * 0.35, 0.82, 1.585), 0.06, 0.01, rot=(90, 0, 0), seg=8)
    m.tube(CAN, [(-0.5, 1.08, 1.42), (0.5, 1.08, 1.42)], 0.1, seg=8, cap='dome', ref=(0, 1, 0))
    for s in (-1, 1):
        m.cyl(M('#4A3A2C', 0.8, tex=LEATHER), (s * 0.3, 1.08, 1.42), 0.108, 0.05, rot=(0, 0, 90), seg=8)
    # turret ring
    tz = 0.0
    m.cyl(ST_D, (0, 1.02, tz), 0.55, 0.08, seg=18)

    # turret
    m.bone(1, (0, 1.02, tz))

    def tring(y, k, dz=0.0):
        pts = [(0.3, -0.72), (0.62, -0.42), (0.68, 0.1), (0.58, 0.62), (0.4, 0.8)]
        pts = pts + [(-px, pz) for px, pz in reversed(pts)]
        return [(px * k, y, tz + pz * k + dz) for px, pz in pts]
    m.hull(BL, [tring(1.04, 0.88), tring(1.16, 1.0), tring(1.34, 0.98, 0.02), tring(1.5, 0.8, 0.06)])
    m.hull(BL_L, [tring(1.5, 0.7, 0.06), tring(1.53, 0.66, 0.06)])
    # white recognition band on the roof, readable from above
    m.box(WH, (0, 1.535, tz + 0.42), (0.7, 0.012, 0.1))
    m.box(WH, (0, 1.535, tz + 0.42), (0.1, 0.014, 0.36))
    # cupola and hatch
    m.cyl(BL_D, (-0.24, 1.58, tz + 0.05), 0.2, 0.12, seg=12, bevel=0.02)
    m.cyl(BL, (-0.24, 1.66, tz + 0.05), 0.17, 0.05, seg=12, bevel=0.015)
    for i in range(5):
        a = math.radians(-150 + i * 30)
        m.box(GLASS, (-0.24 + math.cos(a) * 0.2, 1.58, tz + 0.05 + math.sin(a) * 0.2), (0.03, 0.04, 0.08), rot=(0, -math.degrees(a), 0))
    m.cyl(BL_D, (0.26, 1.55, tz + 0.1), 0.15, 0.05, seg=10, bevel=0.01)
    m.box(ST_D, (0.26, 1.59, tz - 0.28), (0.16, 0.12, 0.2), 0.02)
    m.box(GLASS, (0.26, 1.6, tz - 0.385), (0.1, 0.06, 0.02))
    # pintle machine gun
    m.rod(ST_D, (0.26, 1.56, tz + 0.0), (0.26, 1.66, tz + 0.0), 0.02, seg=5)
    m.box(ST_D, (0.26, 1.68, tz - 0.02), (0.06, 0.07, 0.24))
    m.rod(ST, (0.26, 1.68, tz - 0.1), (0.26, 1.68, tz - 0.45), 0.018, seg=5)
    # cheek armour and smoke launchers
    for s in (-1, 1):
        with m.mirror(s):
            m.box(BL_D, (0.5, 1.25, tz - 0.58), (0.42, 0.24, 0.1), 0.03, rot=(0, -44, 0))
            m.box(BL_D, (0.69, 1.24, tz + 0.15), (0.08, 0.2, 0.5), 0.02)
            m.prism(WH, (0.735, 1.24, tz + 0.15), star(0.09), 0.01, rot=(0, 90, 0))
            m.box(BL_D, (0.6, 1.36, tz - 0.21), (0.14, 0.1, 0.3))
            for i in range(3):
                a = (0.6, 1.36, tz - 0.3 + i * 0.09)
                m.rod(ST_D, a, add(a, (0.08, 0.1, -0.1)), 0.035, seg=6)
    # bustle rack
    m.box(ST_D, (0, 1.22, tz + 0.88), (0.8, 0.05, 0.36))
    for s in (-1, 1):
        m.rod(ST, (s * 0.4, 1.36, tz + 0.65), (s * 0.4, 1.36, tz + 1.05), 0.02, seg=4)
        m.rod(ST, (s * 0.4, 1.22, tz + 1.05), (s * 0.4, 1.36, tz + 1.05), 0.02, seg=4)
    m.rod(ST, (-0.4, 1.36, tz + 1.05), (0.4, 1.36, tz + 1.05), 0.02, seg=4)
    m.box(CAN, (-0.15, 1.32, tz + 0.93), (0.36, 0.18, 0.2), 0.04)
    m.box(M('#5E6B4A', 0.6, 0.2, tex=METAL), (0.22, 1.33, tz + 0.93), (0.2, 0.2, 0.16), 0.02)
    # antenna
    m.cyl(ST_D, (-0.4, 1.52, tz + 0.55), 0.04, 0.1, seg=6)
    m.rod(RUB, (-0.4, 1.55, tz + 0.55), (-0.42, 1.9, tz + 0.65), 0.018, 0.01, seg=4)
    # mantlet
    mz = tz - 0.72
    m.box(BL_D, (0, 1.25, mz), (0.5, 0.3, 0.24), 0.06)
    m.cyl(ST_D, (0, 1.25, mz - 0.12), 0.14, 0.08, rot=(90, 0, 0), seg=12)

    # barrel
    m.bone(6, (0, 1.25, mz))
    L = mz - TANK_MUZZLE[2]
    with m.along((0, 1.25, mz), TANK_MUZZLE):
        m.lathe(BL_D, (0, 0, 0), [(0.12, -0.1), (0.12, 0.3), (0.095, 0.36)], seg=12)
        m.lathe(ST, (0, 0, 0), [(0.085, 0.3), (0.08, 0.7), (0.115, 0.76), (0.115, 0.98), (0.075, 1.04), (0.07, L - 0.25)],
                seg=12, mats=[ST, BL, BL, BL, ST])
        m.cyl(WH, (0, 1.2, 0), 0.078, 0.07, seg=12)
        # muzzle brake
        m.lathe(ST_D, (0, 0, 0), [(0.07, L - 0.28), (0.12, L - 0.25), (0.12, L - 0.02), (0.1, L), (0.06, L), (0.05, L - 0.1)],
                seg=12, mats=[ST_D, ST_D, ST_D, ST_D, RUB], smooth=40)
        for s in (-1, 1):
            for k in (0.08, 0.17):
                m.box(RUB, (s * 0.115, L - k, 0), (0.02, 0.05, 0.1))
    m.grime(0.6, '#5A4C3E', 0.45)
    return m


# ====================================================================== hero
# Same bones as the soldiers: 0 torso, 1 head, 4/5 legs, 6 arms and weapon.
HERO_GRIP = (0.15, 1.2, -0.28)
HERO_MUZZLE = (0.15, 1.23, -1.1)


def hero():
    m = Model('hero', scale=0.15)
    AR = M('#E9EEF2', 0.35, 0.1, tex=METAL, noise=0.03, wear=0.25, wear_c='#9AA6B0', grime=0.4)
    TE = M('#14A3A0', 0.4, 0.15, tex=METAL, noise=0.05, wear=0.3, grime=0.4)
    TE_D = M('#0E5F66', 0.5, 0.1, tex=METAL, noise=0.05)
    SUIT = M('#2A3238', 0.8, tex=FABRIC, noise=0.08)
    GUN = M('#3C444C', 0.35, 0.65, tex=METAL, wear=0.3)
    GUN_L = M('#A8B2BC', 0.3, 0.8, tex=METAL)
    CU = M('#C87A3A', 0.3, 0.85, tex=METAL)
    CY = M('#30F0FF', 0.3, emit=1.0)
    CY_D = M('#20C8E0', 0.3, emit=0.6)
    VIS = M('#10181E', 0.15, 0.5)

    hip, sh = 0.95, 1.45
    for s, b in ((-1, 4), (1, 5)):
        m.bone(b, (s * 0.12, hip, 0))
        with m.mirror(s):
            x = 0.12
            m.tube(SUIT, [(x, hip + 0.02, 0), (x + 0.01, 0.75, -0.01), (x + 0.01, 0.53, -0.03), (x + 0.01, 0.35, 0.0), (x + 0.01, 0.12, 0.02)],
                   [(0.1, 0.11), (0.095, 0.105), (0.07, 0.075), (0.072, 0.08), (0.055, 0.06)], seg=8)
            # thigh plate
            m.tube(AR, [(x + 0.01, 0.9, -0.005), (x + 0.012, 0.78, -0.012), (x + 0.012, 0.64, -0.02)],
                   [(0.112, 0.122), (0.11, 0.12), (0.092, 0.1)], seg=8, cap=None, cap1='flat', smooth=70)
            m.box(TE, (x + 0.115, 0.77, -0.01), (0.03, 0.2, 0.1), 0.01, rot=(0, 0, 4))
            # knee
            m.ball(TE, (x + 0.01, 0.54, -0.09), (0.075, 0.085, 0.05), seg=8, rings=4)
            m.box(CY, (x + 0.01, 0.54, -0.138), (0.05, 0.018, 0.012))
            # greave
            m.tube(AR, [(x + 0.01, 0.47, -0.02), (x + 0.01, 0.36, -0.005), (x + 0.01, 0.14, 0.02)],
                   [(0.082, 0.09), (0.088, 0.098), (0.07, 0.078)], seg=8, cap='flat', cap1=None, smooth=70)
            m.box(TE, (x + 0.01, 0.32, -0.085), (0.05, 0.26, 0.04), rot=(-6, 0, 0))
            # boot
            m.tube(SUIT, [(x + 0.01, 0.07, 0.1), (x + 0.01, 0.08, 0.02), (x + 0.01, 0.06, -0.1), (x + 0.01, 0.05, -0.19)],
                   [(0.06, 0.06), (0.075, 0.08), (0.078, 0.06), (0.06, 0.045)], seg=8, cap='dome', sq=3)
            m.box(SUIT.dark(0.7), (x + 0.01, 0.02, -0.04), (0.14, 0.04, 0.3))
            m.tube(SUIT, [(x + 0.01, 0.06, 0.03), (x + 0.01, 0.18, 0.02)], [(0.07, 0.08), (0.068, 0.075)], seg=8, cap=None)
            m.ball(AR, (x + 0.01, 0.07, -0.15), (0.075, 0.05, 0.08), seg=6, rings=4)

    m.bone(0, (0, hip, 0))
    # undersuit torso
    m.body(SUIT, [(0.86, 0.15, 0.11), (0.95, 0.2, 0.13), (1.1, 0.165, 0.115), (1.28, 0.21, 0.14), (1.42, 0.24, 0.14), (1.52, 0.12, 0.1)], seg=10)
    # pelvis armour and belt
    m.body(AR, [(0.87, 0.17, 0.125), (0.95, 0.215, 0.145), (1.0, 0.21, 0.14)], seg=10, cap='dome', cap1=None, smooth=60)
    m.body(TE_D, [(1.0, 0.222, 0.152), (1.07, 0.205, 0.145)], seg=10, cap='flat', smooth=60)
    m.box(GUN_L, (0, 1.035, -0.15), (0.1, 0.07, 0.03))
    m.box(CY, (0, 1.035, -0.167), (0.05, 0.03, 0.01))
    for s in (-1, 1):
        m.box(TE, (s * 0.15, 1.03, -0.12), (0.08, 0.1, 0.06), rot=(0, -s * 40, 0))
        m.box(TE, (s * 0.225, 0.93, 0.0), (0.04, 0.16, 0.18), 0.015, rot=(0, 0, s * 10))
    # abdomen plates
    for i in range(2):
        y = 1.1 + i * 0.08
        m.body(AR if i != 1 else TE, [(y, 0.18 + i * 0.012, 0.13 + i * 0.006), (y + 0.06, 0.195 + i * 0.012, 0.14 + i * 0.006)], seg=10, cap=None, smooth=60)
    # chest plate
    m.body(AR, [(1.25, 0.215, 0.15, -0.005), (1.33, 0.245, 0.175, -0.015), (1.42, 0.26, 0.17, -0.01), (1.49, 0.21, 0.14), (1.53, 0.13, 0.11)],
           seg=12, cap='flat', cap1=None, smooth=60, sq=2.4)
    for s in (-1, 1):
        m.prism(TE, (s * 0.12, 1.39, -0.178), [(s * -0.08, 0.06), (s * 0.09, 0.07), (s * 0.08, -0.03), (s * -0.08, -0.07)], 0.03, rot=(0, -s * 14, 0))
    # chest core
    m.cyl(GUN, (0, 1.36, -0.19), 0.05, 0.03, rot=(90, 0, 0), seg=10)
    m.cyl(CY, (0, 1.36, -0.207), 0.034, 0.01, rot=(90, 0, 0), seg=10)
    # collar
    m.body(TE_D, [(1.5, 0.14, 0.125), (1.57, 0.12, 0.11)], seg=10, cap='flat', smooth=60)
    # back plate with a chevron, visible around the pack
    for s in (-1, 1):
        m.box(TE, (s * 0.17, 1.36, 0.15), (0.1, 0.22, 0.05), rot=(0, s * 25, 0))
        m.box(CY_D, (s * 0.2, 1.36, 0.172), (0.02, 0.16, 0.02), rot=(0, s * 25, 0))

    # tesla coil backpack
    m.box(GUN, (0.04, 1.3, 0.24), (0.32, 0.4, 0.16), 0.03)
    m.box(AR, (0.04, 1.2, 0.325), (0.26, 0.16, 0.04))
    for i in range(3):
        m.box(CY, (-0.04 + i * 0.08, 1.2, 0.348), (0.04, 0.1, 0.01))
    for s in (-1, 1):
        cx = 0.04 + s * 0.1
        m.cyl(CY, (cx, 1.42, 0.33), 0.05, 0.26, seg=8)
        for k in range(3):
            m.cyl(CU, (cx, 1.35 + k * 0.07, 0.33), 0.068, 0.025, seg=8)
        m.cyl(GUN, (cx, 1.56, 0.33), 0.072, 0.04, seg=8)
    # central coil mast rising over the right shoulder
    mx, mz = 0.2, 0.27
    m.cyl(GUN, (mx, 1.5, mz), 0.05, 0.2, seg=8)
    m.cyl(CY, (mx, 1.75, mz), 0.03, 0.36, seg=6)
    for k in range(5):
        m.cyl(CU, (mx, 1.63 + k * 0.055, mz), 0.052 - k * 0.003, 0.022, seg=8)
    m.torus(GUN_L, (mx, 1.92, mz), 0.075, 0.03, seg=12, sides=5)
    m.ball(CY, (mx, 1.98, mz), 0.045, seg=8, rings=4)
    m.cyl(GUN, (-0.08, 1.52, 0.26), 0.03, 0.06, seg=6)
    m.rod(GUN_L, (-0.08, 1.5, 0.26), (-0.12, 1.95, 0.3), 0.01, 0.006, seg=4)
    m.ball(CY, (-0.12, 1.96, 0.3), 0.02, seg=6, rings=4)

    # head: full helmet
    m.bone(1, (0, 1.55, 0))
    m.tube(SUIT, [(0, 1.5, 0), (0, 1.62, -0.01)], 0.07, seg=8, cap=None)
    with m.at((0, 1.71, -0.01)):
        m.body(AR, [(-0.15, 0.1, 0.12, -0.03), (-0.1, 0.135, 0.16, -0.025), (0.0, 0.155, 0.175, -0.01), (0.08, 0.15, 0.17), (0.14, 0.11, 0.13, 0.01), (0.175, 0.05, 0.07, 0.01)],
               seg=12, cap='flat', cap1='dome')
        # T visor
        m.band(VIS, [(0, -0.035, -0.01), (0, 0.045, -0.01)], [(0.163, 0.183), (0.162, 0.182)], (35, 145), seg=8, thick=0.01, fixed=(0, 1, 0))
        m.band(CY, [(0, -0.008, -0.01), (0, 0.018, -0.01)], [(0.168, 0.188), (0.168, 0.188)], (48, 132), seg=6, thick=0, fixed=(0, 1, 0))
        m.box(VIS, (0, -0.07, -0.185), (0.04, 0.08, 0.02))
        # brow and jaw vents
        m.band(TE, [(0, 0.045, -0.01), (0, 0.08, -0.005)], [(0.17, 0.192), (0.16, 0.18)], (30, 150), seg=8, thick=0.015, fixed=(0, 1, 0))
        for s in (-1, 1):
            m.cyl(GUN, (s * 0.085, -0.1, -0.15), 0.035, 0.05, rot=(90, -s * 35, 0), seg=8)
            m.cyl(TE, (s * 0.155, -0.01, 0.01), 0.055, 0.03, rot=(0, 0, 90), seg=8)
            m.cyl(CY, (s * 0.172, -0.01, 0.01), 0.025, 0.01, rot=(0, 0, 90), seg=6)
        # crest
        m.tube(TE, [(0, 0.1, -0.15), (0, 0.17, -0.06), (0, 0.185, 0.05), (0, 0.13, 0.15), (0, 0.02, 0.18)],
               [(0.03, 0.015), (0.035, 0.03), (0.035, 0.035), (0.03, 0.025), (0.025, 0.012)], seg=6, cap='dome')
        m.tube(CY, [(0, 0.195, -0.07), (0, 0.222, 0.04), (0, 0.16, 0.15)], [(0.012, 0.01)] * 3, seg=4, cap='flat')

    # arms and tesla rifle
    m.bone(2, (-0.28, sh, 0)); m.bone(3, (0.28, sh, 0))
    m.bone(6, (0, sh, 0))
    gx, gy, gz = HERO_GRIP
    hands = {-1: (gx, gy - 0.1, gz - 0.34), 1: (gx + 0.01, gy - 0.1, gz + 0.03)}
    elbows = {-1: (-0.24, 1.2, -0.3), 1: (0.34, 1.2, -0.02)}
    for s in (-1, 1):
        S = (s * 0.28, sh, 0)
        E, H = elbows[s], hands[s]
        m.tube(SUIT, [S, E, H], [0.08, 0.062, 0.05], seg=8, cap1='flat')
        m.tube(AR, [lerp(S, E, 0.3), lerp(S, E, 0.85)], [0.085, 0.075], seg=8, cap=None, cap1='flat', smooth=70)
        m.tube(AR, [lerp(E, H, 0.15), lerp(E, H, 0.5), lerp(E, H, 0.9)], [0.075, 0.078, 0.065], seg=8, cap='flat', smooth=70)
        m.tube(CY, [lerp(E, H, 0.55), lerp(E, H, 0.62)], [0.082, 0.081], seg=8, cap=None)
        m.soft(SUIT, H, (0.12, 0.13, 0.13), 0.035, seg=1)
        # pauldron
        big = 1.1 if s < 0 else 1.0
        with m.at((s * 0.3, sh + 0.03, 0), (0, 0, -s * 22), big):
            m.lathe(AR, (0, 0, 0), [(0.08, -0.12), (0.15, -0.07), (0.155, -0.03), (0.13, 0.05), (0.07, 0.1), (0, 0.11)], seg=10, scale=(0.9, 1, 1.1), smooth=60)
            m.lathe(TE, (0, 0, 0), [(0.158, -0.09), (0.162, -0.05)], seg=10, scale=(0.9, 1, 1.1), smooth=60, cap=False)
            m.box(CY, (s * 0.02, 0.1, 0), (0.025, 0.02, 0.14), rot=(0, 0, -s * 10))

    with m.at(HERO_GRIP):
        L = gz - HERO_MUZZLE[2]   # distance forward to the muzzle
        y = 0.03
        m.side(GUN, 0, [(0.12, -0.04), (0.12, 0.08), (0.05, 0.11), (-0.3, 0.11), (-0.36, 0.06), (-0.36, -0.04), (-0.1, -0.05)], 0.09)
        m.side(AR, 0, [(0.1, 0.02), (0.1, 0.09), (0.04, 0.125), (-0.28, 0.125), (-0.34, 0.07), (-0.2, 0.02)], 0.105)
        m.side(TE, 0, [(0.1, 0.07), (0.34, 0.05), (0.36, -0.1), (0.28, -0.1), (0.12, -0.03)], 0.07)
        m.box(SUIT, (0, -0.1, 0.03), (0.055, 0.14, 0.07), rot=(-15, 0, 0))
        m.box(GUN, (0, -0.09, -0.34), (0.05, 0.12, 0.06))
        for s in (-1, 1):
            m.box(CY, (s * 0.055, 0.07, -0.1), (0.01, 0.022, 0.26))
        # power cell
        m.cyl(CY, (0, -0.1, -0.16), 0.04, 0.14, seg=8)
        m.cyl(GUN, (0, -0.18, -0.16), 0.048, 0.03, seg=8)
        # coil barrel
        with m.along((0, y, -0.3), (0, y, -L)):
            B = L - 0.3
            m.cyl(GUN, (0, 0.08, 0), 0.06, 0.16, seg=8)
            m.cyl(CY, (0, B * 0.5, 0), 0.03, B * 0.9, seg=8)
            for k in range(4):
                m.torus(CU if k % 2 == 0 else GUN_L, (0, 0.2 + k * 0.06, 0), 0.06 - k * 0.004, 0.02, seg=10, sides=4)
            m.cyl(GUN, (0, B - 0.1, 0), 0.055, 0.06, seg=8)
            for k in range(3):
                with m.at(rot=(0, k * 120, 0)):
                    m.prism(GUN_L, (0, 0, 0), [(0.03, B - 0.12), (0.09, B - 0.08), (0.085, B), (0.05, B - 0.04)], 0.02)
            m.ball(CY, (0, B - 0.03, 0), 0.035, seg=6, rings=4)
        m.box(GUN, (0, 0.15, -0.1), (0.04, 0.05, 0.14))
        m.box(CY, (0, 0.155, -0.172), (0.025, 0.025, 0.01))
    return m


MODELS = [('tank', tank, (0.6, 12)), ('hero', hero, (0.4, 12))]
