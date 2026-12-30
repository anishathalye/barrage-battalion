"""More support units: a heavy gunner, a field medic, an armed jeep and a bipedal walker."""
import math
import numpy as np
from meshkit import Model, M, lerp, add, unit, spline, octo, sect, METAL, FABRIC, SKIN, LEATHER, CAMO
from models_props import star

FRONT = (0, 180, 0)   # turns a +Z-facing decal toward -Z
UP = (-90, 0, 0)      # turns a +Z-facing decal upward
AX_X = (0, 0, -90)    # turns a lathe's +Y axis to +X
AX_F = (-90, 0, 0)    # turns a lathe's +Y axis to -Z


def paint(c, **kw):
    d = dict(rough=0.45, metal=0.2, tex=METAL, noise=0.06, wear=0.45, grime=0.45)
    d.update(kw)
    return M(c, **d)


def steel(c='#7D8794', **kw):
    d = dict(rough=0.38, metal=0.65, tex=METAL, noise=0.06, wear=0.35, grime=0.4)
    d.update(kw)
    return M(c, **d)


def cloth(c, tex=FABRIC, **kw):
    d = dict(rough=0.9, tex=tex, noise=0.08, grime=0.4)
    d.update(kw)
    return M(c, **d)


# Shared palette
BL = paint('#2F6FE0')
BL_D = paint('#1F479C')
BL_L = paint('#5A96F0')
KH = paint('#B59C6C', metal=0.1)
KH_D = paint('#8A7350', metal=0.1)
ST = steel('#8A94A2')
ST_D = steel('#454B55', rough=0.45, metal=0.55)
GUN = steel('#353A42', rough=0.4, metal=0.6)
CHROME = M('#C8CED6', 0.22, 0.9, tex=METAL)
RUB = M('#26272B', 0.85, tex=LEATHER, noise=0.08)
BLK = M('#15171B', 0.7)
WH = M('#F0F2F5', 0.5, tex=METAL)
BRASS = M('#E0A83A', 0.3, 0.8, tex=METAL)
GOLD = M('#F2C040', 0.3, 0.7, tex=METAL)
AMBER = M('#FFB020', 0.3, emit=0.8)
LAMP = M('#FFF0C8', 0.3, emit=0.9)
TAIL = M('#FF4030', 0.3, emit=0.8)
GLASS = M('#7FD0FF', 0.12, 0.4, emit=0.25)
GLASS_D = M('#1C3448', 0.1, 0.6)
COPPER = M('#C8703A', 0.35, 0.7, tex=METAL)
HAZ = M('#F0B020', 0.5, tex=METAL)

UNI = cloth('#2F72F0', CAMO, noise=0.06)
UNI_D = cloth('#21489C', CAMO)
VEST = cloth('#BBA374')
VEST_D = cloth('#8E7852')
VEST_L = cloth('#D2BE92')
WEB = M('#2E3138', 0.75, tex=LEATHER, noise=0.06)
BOOT = M('#4A3B2E', 0.7, tex=LEATHER, noise=0.1)
SKIN_A = M('#C68A62', 0.6, tex=SKIN)
SKIN_B = M('#EDBE9A', 0.6, tex=SKIN)


# ====================================================================== helpers

def cross_pts(r, w):
    return [(w, w), (w, r), (-w, r), (-w, w), (-r, w), (-r, -w), (-w, -w), (-w, -r), (w, -r), (w, -w), (r, -w), (r, w)]


def decal(m, mat, pos, pts, rot=(0, 0, 0), lift=0.006):
    """Flat emblem just off a surface facing local +Z."""
    with m.at(pos, rot):
        c = np.mean(pts, 0)
        V = [(c[0], c[1], lift)] + [(x, y, lift) for x, y in pts]
        n = len(pts)
        m.emit(V, [(0, i + 1, (i + 1) % n + 1) for i in range(n)], mat, 0, closed=False, out=(0, 0, 1))


def chevron(m, mat, pos, r, t, rot=(0, 0, 0)):
    with m.at(pos, rot):
        for s in (-1, 1):
            m.quad(mat, [(0, r * 0.6, 0.006), (s * r, 0, 0.006), (s * r, -t, 0.006), (0, r * 0.6 - t, 0.006)], out=(0, 0, 1))


def disc(m, mat, pos, r, n=(0, 0, -1), seg=10):
    """Flat filled circle facing `n`."""
    with m.along(pos, add(pos, n)):
        m.quad(mat, [(r * math.cos(a), 0, r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, seg, endpoint=False)], out=(0, 1, 0))


def plate(m, mat, pos, w, h, rot=(0, 0, 0)):
    """Flat rectangle facing local +Z."""
    with m.at(pos, rot):
        m.quad(mat, [(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], out=(0, 0, 1))


def muzzle(m, mat, tip, r, L, bore=0.55, seg=10, inner=BLK):
    """Muzzle device ending at `tip`, pointing -Z. The rings near the tip are
    symmetric so their centroid lies on the bore axis."""
    with m.along(add(tip, (0, 0, L)), tip):
        c = min(r * 0.25, 0.03)
        m.lathe(mat, (0, 0, 0), [(r * 0.8, 0), (r, c), (r, L), (r * bore, L), (r * bore, L - 0.08)],
                seg=seg, mats=[mat, mat, mat, inner], smooth=40)


def zcyl(m, mat, x, y, z0, z1, r, r2=None, seg=8, cap=True, **kw):
    """Cylinder along Z from z0 to z1."""
    if z1 < z0:
        m.lathe(mat, (x, y, z0), [(r, 0), (r if r2 is None else r2, z0 - z1)], AX_F, seg=seg, cap=cap, **kw)
    else:
        m.lathe(mat, (x, y, z0), [(r, 0), (r if r2 is None else r2, z1 - z0)], (90, 0, 0), seg=seg, cap=cap, **kw)


def xcyl(m, mat, pos, r, w, seg=10, bevel=0.0, **kw):
    m.cyl(mat, pos, r, w, rot=AX_X, seg=seg, bevel=bevel, **kw)


def resample(pts, n, sub=6):
    """n points evenly spaced along a smooth path, with tangents."""
    P = spline(pts, sub)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    s = np.linspace(0, d[-1], n)
    Q = np.stack([np.interp(s, d, P[:, i]) for i in range(3)], 1)
    return Q, unit(np.gradient(Q, axis=0))


def belt(m, pts, n, L=0.11, r=0.02, across=(1, 0, 0)):
    """Belt of brass cartridges lying across a path."""
    Q, T = resample(pts, n)
    m.tube(GUN, [tuple(q) for q in Q[::2]] + ([tuple(Q[-1])] if n % 2 == 0 else []), [(r * 1.2, r * 0.7)], seg=4, cap=None, ref=across, phase=0.5)
    for q, t in zip(Q, T):
        a = np.asarray(across, float)
        a = unit(a - t * (a @ t))
        with m.along(q - a * L / 2, q + a * L / 2, ref=tuple(t)):
            m.lathe(BRASS, (0, 0, 0), [(r, 0), (r, L * 0.68), (0, L)], seg=4, phase=0.5, smooth=100, mats=[BRASS, COPPER])


def chute(m, pts, n, w=0.07, t=0.035, ref=(1, 0, 0)):
    """Segmented ammunition feed chute with alternating links."""
    Q, _ = resample(pts, n + 1)
    a, b = BRASS, GUN
    m.tube(a, [tuple(q) for q in Q], [(w * 1.3, t * 1.3)], seg=4, phase=0.5, cap=None, ref=ref, smooth=60, mats=[a if i % 2 == 0 else b for i in range(n)])


def hazard(m, pos, w, h, n=4, rot=(0, 0, 0)):
    with m.at(pos, rot):
        plate(m, HAZ, (0, 0, 0), w, h)
        m.stripes(BLK, (0, 0, 0.006), w, h, n)


# ====================================================================== shared hero parts

def hero_legs(m, hip, x, k, pants, pad, pad2, pouch=None):
    """Legs for a hero. k scales thickness."""
    for s, b in ((-1, 4), (1, 5)):
        m.bone(b, (s * x, hip, 0))
        with m.mirror(s):
            kn = hip * 0.56
            m.tube(pants, [(x, hip + 0.03, 0), (x + 0.005, hip * 0.8, -0.01), (x + 0.01, kn, -0.03), (x + 0.01, hip * 0.38, 0.0), (x + 0.01, 0.2, 0.015)],
                   [(0.105 * k, 0.115 * k), (0.105 * k, 0.112 * k), (0.082 * k, 0.088 * k), (0.088 * k, 0.096 * k), (0.08 * k, 0.086 * k)],
                   seg=8, cap='dome', cap1=None, phase=0.5)
            # knee pad and strap
            m.tube(WEB, [(x + 0.01, kn + 0.03, -0.03), (x + 0.01, kn - 0.03, -0.03)], [(0.092 * k, 0.098 * k)] * 2, seg=8, cap=None, phase=0.5)
            m.soft(pad, (x + 0.01, kn, -0.03 - 0.085 * k), (0.14 * k, 0.16, 0.07), 0.028, seg=1)
            m.box(pad2, (x + 0.01, kn + 0.005, -0.03 - 0.085 * k - 0.036), (0.08 * k, 0.08, 0.012))
            if pouch:
                m.soft(pouch, (x + 0.105 * k, hip * 0.78, 0.0), (0.06, 0.15, 0.14), 0.02, seg=1)
                m.box(WEB, (x + 0.105 * k + 0.03, hip * 0.78 + 0.03, 0.0), (0.012, 0.04, 0.1))
            # boot
            w = 0.085 * k
            m.tube(BOOT, [(x + 0.01, 0.27, 0.015), (x + 0.01, 0.22, 0.015), (x + 0.01, 0.1, 0.02)],
                   [(w * 1.1, w * 1.17), (w * 1.02, w * 1.1), (w, w * 1.1)], seg=8, phase=0.5, cap='flat', cap1=None, mats=[pad2, BOOT])
            m.tube(BOOT, [(x + 0.01, 0.085, 0.1), (x + 0.01, 0.09, 0.02), (x + 0.01, 0.075, -0.1), (x + 0.01, 0.065, -0.18)],
                   [(w * 0.85, 0.075), (w, 0.085), (w * 1.03, 0.065), (w * 0.85, 0.052)], seg=8, cap='dome', sq=3)
            m.hull(WEB, [octo(0.0, w * 1.05, -0.225, 0.14, 0.04, x + 0.01), octo(0.045, w * 1.05, -0.225, 0.14, 0.04, x + 0.01)])


def hero_arm(m, S, E, H, k, sleeve, fore, glove=WEB, cuff=None):
    m.tube(sleeve, [S, lerp(S, E, 0.5), lerp(S, E, 0.9), lerp(E, H, 0.1), lerp(E, H, 0.45), lerp(E, H, 0.88)],
           [0.085 * k, 0.08 * k, 0.078 * k, 0.078 * k, 0.07 * k, 0.058 * k], seg=8, cap='dome', cap1=None, mats=[sleeve, sleeve, sleeve, fore, fore])
    m.ball(WEB, E, 0.08 * k, seg=8, rings=4)
    m.tube(cuff or glove, [lerp(E, H, 0.74), lerp(E, H, 0.92)], [0.07 * k, 0.066 * k], seg=8, cap=None)
    m.ball(glove, H, (0.07 * k, 0.074 * k, 0.08 * k), seg=8, rings=4)


def face(m, skin, hair, mask):
    """Masked head centred on the origin, facing -Z."""
    m.body(skin, [(-0.17, 0.08, 0.09, -0.04), (-0.12, 0.13, 0.14, -0.03), (-0.05, 0.155, 0.163, -0.015), (-0.03, 0.156, 0.162, -0.01), (0.08, 0.16, 0.165)],
           seg=12, cap='dome', cap1=None, mats=[mask, mask, skin, skin])
    m.band(hair, [(0, -0.12, -0.02), (0, -0.03, -0.01), (0, 0.08, 0)], [(0.14, 0.145), (0.166, 0.172), (0.168, 0.174)], (170, 370), seg=7, thick=0, fixed=(0, 1, 0))


# ====================================================================== heavy gunner
# Bones as for soldiers: 0 torso, 1 head, 4/5 legs, 6 arms and weapon.
GUNNER_MUZZLE = (0.24, 1.04, -1.2)


def hero_gunner():
    m = Model('hero_gunner', scale=0.15)
    hip, sh, neck = 0.84, 1.38, 1.5
    AR = paint('#2F6FE0', rough=0.38, wear=0.5)
    AR_D = paint('#1E4498')
    AR_L = paint('#5A96F0', rough=0.38)
    TRIM = paint('#E8B030', rough=0.4, wear=0.3)
    CAN = paint('#A08C60', rough=0.55, metal=0.15)
    CAN_D = paint('#76664A', rough=0.55, metal=0.15)
    VIS = M('#FFA020', 0.15, 0.4, emit=0.5)
    gx, gy, gz = GUNNER_MUZZLE

    hero_legs(m, hip, 0.145, 1.18, UNI_D, AR, TRIM)
    for s, b in ((-1, 4), (1, 5)):
        m.bone(b)
        with m.mirror(s):
            x = 0.155
            # thigh and shin armour
            m.band(AR, [(x, 0.6, -0.02), (x, 0.77, -0.008)], [(0.122, 0.132), (0.14, 0.15)], (-30, 140), seg=6, thick=0.02, fixed=(0, 1, 0))
            m.box(AR_L, (x + 0.138, 0.69, -0.01), (0.025, 0.11, 0.1), rot=(0, 0, -6))
            m.box(TRIM, (x + 0.152, 0.69, -0.01), (0.01, 0.03, 0.1), rot=(0, 0, -6))
            m.band(AR_D, [(x, 0.27, 0.01), (x, 0.4, -0.018)], [(0.115, 0.125), (0.118, 0.126)], (20, 160), seg=5, thick=0.02, fixed=(0, 1, 0))
            m.box(AR_L, (x, 0.335, -0.128), (0.05, 0.11, 0.02), rot=(-12, 0, 0))
            m.box(AR_D, (x, 0.115, -0.15), (0.17, 0.05, 0.11), rot=(-18, 0, 0), taper=(0.8, 0.8))

    # ------------------------------------------------------------ torso
    m.bone(0, (0, hip, 0))
    m.body(UNI, [(0.77, 0.19, 0.14), (0.86, 0.24, 0.165), (1.04, 0.235, 0.165)],
           seg=12, mats=[UNI_D, UNI_D], sq=2.3, cap1=None)
    m.body(WEB, [(0.9, 0.252, 0.178), (0.97, 0.25, 0.178)], seg=12, cap=None, sq=2.3)
    m.box(GOLD, (0, 0.935, -0.18), (0.1, 0.07, 0.03))
    for s in (-1, 1):
        m.soft(VEST, (s * 0.16, 0.95, -0.16), (0.1, 0.11, 0.07), 0.02, rot=(0, -s * 35, 0), seg=1)
        m.box(WEB, (s * 0.18, 0.98, -0.19), (0.1, 0.03, 0.02), rot=(0, -s * 35, 0))
    # heavy carrier
    m.body(VEST, [(0.99, 0.255, 0.19), (1.2, 0.285, 0.205)], seg=12, cap='flat', cap1=None, sq=2.6)
    for i in range(2):
        y = 1.04 + i * 0.07
        m.body(VEST_D, [(y, 0.27 + i * 0.01, 0.201 + i * 0.005), (y + 0.028, 0.274 + i * 0.01, 0.203 + i * 0.005)], seg=12, cap=None, sq=2.6)
    # chest armour
    m.body(AR, [(1.17, 0.29, 0.215, -0.01), (1.28, 0.305, 0.235, -0.02), (1.39, 0.3, 0.22, -0.01), (1.46, 0.24, 0.18), (1.5, 0.16, 0.14)],
           seg=12, cap='flat', cap1=None, smooth=55, sq=2.8)
    for s in (-1, 1):
        with m.at((s * 0.13, 1.3, -0.245), (0, -s * 12, 0)):
            m.prism(AR_D, (0, 0, 0), [(s * -0.1, 0.09), (s * 0.12, 0.1), (s * 0.11, -0.04), (s * -0.1, -0.1)], 0.04, bevel=0.012)
            if s < 0:
                chevron(m, GOLD, (0, 0.03, -0.02), 0.065, 0.032, FRONT)
                chevron(m, GOLD, (0, -0.02, -0.02), 0.065, 0.032, FRONT)
            else:
                for i in range(3):
                    plate(m, BLK, (0, 0.05 - i * 0.04, -0.026), 0.12, 0.018, FRONT)
    # armoured gorget
    m.body(AR_D, [(1.45, 0.21, 0.185, 0.01), (1.53, 0.195, 0.178, 0.018), (1.555, 0.19, 0.173, 0.02), (1.575, 0.15, 0.14, 0.02)],
           seg=12, cap=None, cap1='flat', smooth=55, mats=[AR_D, TRIM, AR_D])
    belt(m, [(-0.27, 1.2, -0.12), (-0.16, 1.14, -0.215), (0.0, 1.09, -0.225), (0.16, 1.04, -0.205), (0.26, 1.01, -0.1)], 10, 0.1, 0.021, across=(0.3, 1, 0))

    # ------------------------------------------------------------ ammo pack
    pz = 0.31
    m.box(CAN, (0, 1.2, pz), (0.5, 0.56, 0.3), 0.04)
    m.box(WEB, (0, 1.22, 0.17), (0.4, 0.46, 0.16))
    m.box(CAN_D, (0, 1.5, pz), (0.53, 0.08, 0.33), 0.025)
    m.box(GUN, (0, 0.92, pz), (0.46, 0.06, 0.27))
    fz = pz + 0.15
    m.box(BLK, (0, 1.22, fz), (0.36, 0.3, 0.02), skip=('-z',))
    for i in range(6):
        y = 1.1 + i * 0.048
        m.box(BRASS, (-0.04, y, fz + 0.015), (0.22, 0.034, 0.03), skip=('-z', '-y'))
        m.box(COPPER, (0.11, y, fz + 0.015), (0.08, 0.026, 0.024), skip=('-z', '-y'))
    m.box(GUN, (-0.06, 1.22, fz + 0.032), (0.03, 0.3, 0.012), skip=('-z',))
    for s in (-1, 1):
        m.box(ST_D, (s * 0.2, 1.22, fz + 0.01), (0.04, 0.36, 0.04), skip=('-z',))
        m.box(ST, (s * 0.15, 1.44, fz + 0.01), (0.06, 0.07, 0.03), skip=('-z',))
        m.box(CAN_D, (s * 0.255, 1.2, pz), (0.03, 0.4, 0.06))
        # harness anchors
        m.box(WEB, (s * 0.17, 1.48, 0.12), (0.09, 0.07, 0.24), rot=(-15, 0, 0))
        m.box(WEB, (s * 0.25, 1.12, 0.12), (0.07, 0.08, 0.26))
    for y in (1.05, 1.39):
        m.box(ST_D, (0, y, fz + 0.01), (0.44, 0.04, 0.045), skip=('-z',))
    hazard(m, (0, 0.985, fz + 0.006), 0.36, 0.06, 6)
    xcyl(m, CAN_D, (-0.3, 1.12, pz), 0.13, 0.1, seg=10, bevel=0.02)
    disc(m, TRIM, (-0.356, 1.12, pz), 0.06, n=(-1, 0, 0), seg=8)
    m.tube(GUN, [(-0.16, 1.53, pz), (-0.14, 1.6, pz), (0.0, 1.6, pz), (0.02, 1.53, pz)], 0.018, seg=4, cap=None, ref=(0, 0, 1))
    m.cyl(GUN, (-0.2, 1.58, pz + 0.09), 0.04, 0.1, seg=6)
    m.rod(RUB, (-0.2, 1.6, pz + 0.09), (-0.25, 1.96, pz + 0.14), 0.024, 0.016, seg=5, cap=False)
    m.ball(AMBER, (-0.25, 1.97, pz + 0.14), 0.03, seg=6, rings=4)
    # The feed leaves the pack and enters a drum centred on the arm pivot,
    # so it stays joined however the arms turn.
    fx = 0.37
    m.box(ST_D, (0.16, 1.56, pz), (0.17, 0.08, 0.16), 0.02)
    chute(m, [(0.16, 1.57, pz), (0.25, 1.62, 0.25), (0.34, 1.59, 0.15), (fx, 1.52, 0.09), (fx, sh + 0.06, 0.05)], 10, 0.06, 0.03, ref=(1, 0, -0.3))

    # ------------------------------------------------------------ head
    m.bone(1, (0, neck, 0))
    m.tube(WEB, [(0, 1.5, 0), (0, 1.62, -0.01)], 0.09, seg=8, cap=None)
    with m.at((0, 1.71, -0.02), scale=1.08):
        m.body(WEB, [(-0.17, 0.08, 0.09, -0.04), (-0.1, 0.14, 0.15, -0.02), (0.02, 0.16, 0.165)], seg=10, cap='dome', cap1=None)
        R = 0.2
        prof = [(R * 0.9, 0.0), (R * 1.1, 0.0), (R * 1.1, 0.04), (R * 1.04, 0.06), (R * 1.0, 0.12), (R * 0.86, 0.19), (R * 0.58, 0.245), (0, 0.265)]
        m.lathe(AR, (0, 0, 0), prof, seg=12, smooth=60, scale=(1, 1, 1.08), mats=[AR_D, AR_D, AR_D, AR, AR, AR, AR])
        m.band(AR_D, [(0, -0.13, 0.0), (0, 0.02, 0)], [(0.195, 0.21), (0.205, 0.22)], (150, 390), seg=9, thick=0.03, fixed=(0, 1, 0))
        pts = [(0, y + 0.006, -r * 1.08) for r, y in prof[3:-1]] + [(0, 0.27, 0)] + [(0, y + 0.006, r * 1.08) for r, y in prof[3:-1][::-1]]
        m.strap(WH, pts, 0.08, 0.018, normals=[unit((0, p[1], p[2])) for p in pts])
        m.band(BLK, [(0, -0.06, -0.005), (0, 0.02, -0.005)], [(0.18, 0.195), (0.185, 0.2)], (25, 155), seg=7, thick=0.03, fixed=(0, 1, 0))
        m.band(VIS, [(0, -0.04, -0.005), (0, -0.005, -0.005)], [(0.188, 0.204), (0.19, 0.206)], (40, 140), seg=6, thick=0, fixed=(0, 1, 0))
        m.band(AR, [(0, -0.19, -0.03), (0, -0.12, -0.025), (0, -0.06, -0.015)], [(0.13, 0.15), (0.17, 0.19), (0.19, 0.205)], (20, 160), seg=7, thick=0.03, fixed=(0, 1, 0))
        for i in (-1, 0, 1):
            m.box(BLK, (i * 0.045, -0.115, -0.222 + abs(i) * 0.008), (0.02, 0.06, 0.015), rot=(10, -i * 15, 0))
        for s in (-1, 1):
            xcyl(m, TRIM, (s * 0.205, -0.04, 0.0), 0.055, 0.04, seg=8)
        m.box(AMBER, (0, -0.05, 0.222), (0.1, 0.035, 0.03))

    # ------------------------------------------------------------ arms and gun
    m.bone(2, (-0.29, sh, 0)); m.bone(3, (0.29, sh, 0))
    m.bone(6, (0, sh, 0))
    g0 = -0.4
    hr, hl = (gx, gy - 0.03, g0 + 0.2), (gx - 0.03, gy + 0.18, g0 - 0.14)
    er, el = (0.33, 1.12, 0.0), (-0.2, 1.07, -0.4)
    for s, E, H in ((-1, el, hl), (1, er, hr)):
        S = (s * 0.29, sh, 0)
        hero_arm(m, S, E, H, 1.1, UNI, UNI_D)
        m.tube(AR, [lerp(E, H, 0.22), lerp(E, H, 0.7)], [0.092, 0.086], seg=8, cap='flat', smooth=70)
    with m.at((-0.3, sh + 0.04, 0), (0, 0, 28)):
        m.lathe(AR, (0, 0, 0), [(0.1, -0.1), (0.16, -0.08), (0.165, -0.03), (0.14, 0.05), (0.08, 0.1), (0, 0.115)], seg=12, scale=(0.85, 1, 1.15), smooth=60,
                mats=[AR_D, TRIM, AR, AR, AR])
        m.lathe(AR_D, (-0.01, -0.1, 0), [(0.1, -0.07), (0.15, -0.05), (0.145, 0.03)], seg=10, scale=(0.85, 1, 1.1), smooth=60)
        decal(m, WH, (0, 0.11, 0), star(0.06), UP)
    # feed drum on the right shoulder
    with m.at((fx, sh, 0), AX_X):
        m.lathe(ST_D, (0, 0, 0), [(0.09, -0.1), (0.125, -0.06), (0.125, 0.04), (0.1, 0.065), (0.05, 0.065)], seg=12, smooth=40, mats=[GUN, AR, TRIM, ST_D])
    chute(m, [(fx, sh - 0.03, -0.08), (fx + 0.015, sh - 0.16, -0.2), (fx + 0.015, gy - 0.01, g0 + 0.08), (fx - 0.005, gy + 0.0, g0 - 0.06), (gx + 0.08, gy + 0.04, g0 - 0.12)],
          12, 0.055, 0.03, ref=(0, 1, -0.5))

    with m.at((gx, gy, g0)):
        L = g0 - gz
        m.hull(GUN, [sect(0.14, 0.06, -0.06, 0.06, 0.02), sect(0.1, 0.085, -0.1, 0.09, 0.025), sect(-0.3, 0.085, -0.1, 0.09, 0.025), sect(-0.34, 0.07, -0.07, 0.07, 0.02)])
        m.hull(AR, [sect(0.08, 0.093, 0.02, 0.115, 0.025), sect(-0.24, 0.093, 0.02, 0.115, 0.025), sect(-0.3, 0.075, 0.02, 0.08, 0.02)])
        m.box(TRIM, (0, 0.117, 0.03), (0.12, 0.012, 0.04))
        # feed gate
        m.box(ST, (0.11, 0.04, -0.12), (0.1, 0.17, 0.2), 0.015)
        m.box(TRIM, (0.162, 0.04, -0.12), (0.012, 0.05, 0.14))
        m.box(ST, (-0.09, -0.03, -0.12), (0.02, 0.05, 0.2))
        m.box(GUN, (0, 0.0, 0.17), (0.05, 0.05, 0.1))
        m.box(WEB, (0, -0.03, 0.21), (0.06, 0.16, 0.06))
        m.tube(GUN, [(-0.03, 0.1, -0.03), (-0.03, 0.17, -0.06), (-0.03, 0.17, -0.22), (-0.03, 0.1, -0.25)], 0.022, seg=5, cap=None)
        m.box(CAN, (0, -0.16, -0.12), (0.14, 0.14, 0.22), 0.02)
        with m.along((0, 0, -0.32), (0, 0, -L)):
            B = L - 0.32
            m.lathe(ST_D, (0, 0, 0), [(0.08, 0), (0.08, 0.04), (0.08, 0.09), (0.08, 0.12), (0.08, 0.16), (0.08, 0.19), (0.078, 0.25), (0.05, 0.28)],
                    seg=8, phase=0.5, smooth=50, mats=[TRIM, ST_D, BLK, ST_D, BLK, ST_D, ST_D])
            m.cyl(ST, (0, (0.27 + B - 0.1) / 2, 0), 0.038, B - 0.37, seg=8, cap=False)
        muzzle(m, GUN, (0, 0, -L), 0.062, 0.14, seg=8)
        m.box(BLK, (0, 0, -L + 0.095), (0.13, 0.04, 0.03))
    m.grime(0.4, '#4A4038', 0.35)
    return m


# ====================================================================== field medic
MEDIC_MUZZLE = (0.23, 1.12, -1.04)


def medic_panel(m, green, white, pos, size, rot=(0, 0, 0), depth=0.03):
    """White cross on a green panel facing local +Z."""
    with m.at(pos, rot):
        m.box(green, (0, 0, 0), (size, size, depth), min(0.01, size * 0.03) if size > 0.2 else 0)
        decal(m, white, (0, 0, depth / 2 + 0.002), cross_pts(size * 0.38, size * 0.13))


def hero_medic():
    m = Model('hero_medic', scale=0.15)
    hip, sh, neck = 0.88, 1.4, 1.52
    GRN = M('#1FA84A', 0.55, emit=0.12, noise=0.03)
    GRN_D = paint('#157A38', rough=0.5, metal=0.1, wear=0.3)
    CRS = M('#FFFFFF', 0.5, emit=0.22)
    GLOW = M('#3CE070', 0.3, emit=0.4)
    SHELL = paint('#E6E8E4', rough=0.4, metal=0.05, wear=0.2, wear_c='#A0A8B0', grime=0.3)
    AR = paint('#2F6FE0', rough=0.4)
    AR_D = paint('#1E4498')
    GLOVE = M('#D8DCE0', 0.6, tex=LEATHER)
    gx, gy, gz = MEDIC_MUZZLE

    hero_legs(m, hip, 0.13, 1.1, UNI_D, VEST_D, WEB, pouch=VEST)
    m.bone(5)
    m.box(GRN, (0.13 + 0.115 + 0.034, hip * 0.78 - 0.02, 0), (0.012, 0.07, 0.09))

    # ------------------------------------------------------------ torso
    m.bone(0, (0, hip, 0))
    m.body(UNI, [(0.8, 0.17, 0.125), (0.9, 0.215, 0.145), (1.1, 0.21, 0.15), (1.38, 0.255, 0.155), (1.47, 0.19, 0.13), (1.52, 0.11, 0.1)],
           seg=12, mats=[UNI_D, UNI_D, UNI, UNI, UNI], sq=2.2, cap1=None)
    m.body(WEB, [(0.93, 0.226, 0.158), (0.995, 0.222, 0.156)], seg=12, cap=None, sq=2.2)
    m.box(ST, (0, 0.962, -0.16), (0.08, 0.055, 0.025))
    # vest
    m.body(VEST_D, [(1.04, 0.222, 0.165), (1.2, 0.25, 0.18)], seg=12, cap='flat', cap1=None, sq=2.5)
    m.body(VEST, [(1.14, 0.25, 0.185, -0.005), (1.28, 0.265, 0.195, -0.01), (1.38, 0.25, 0.18), (1.44, 0.18, 0.15)], seg=12, cap='flat', cap1=None, sq=2.8, smooth=70)
    for s in (-1, 1):
        m.strap(VEST, [(s * 0.12, 1.37, -0.17), (s * 0.13, 1.45, -0.1), (s * 0.13, 1.475, 0.03), (s * 0.12, 1.42, 0.16)], 0.08, 0.035,
                normals=[(0, 0.3, -1), (0, 1, -0.5), (0, 1, 0.3), (0, 0.3, 1)])
    medic_panel(m, GRN, CRS, (-0.08, 1.3, -0.205), 0.17, FRONT)
    # stim vials on the chest and belt
    for i in range(3):
        x = 0.06 + i * 0.055
        z = -0.215 + i * 0.012
        m.cyl(GLOW, (x, 1.29, z), 0.02, 0.09, seg=6, cap=False)
        m.cyl(ST, (x, 1.345, z), 0.023, 0.025, seg=6)
    m.box(WEB, (0.115, 1.25, -0.205), (0.17, 0.04, 0.05), rot=(0, -12, 0))
    for i in (-1, 0, 1):
        m.soft(VEST_L if i == 0 else VEST_D, (i * 0.12, 1.11, -0.2 + abs(i) * 0.02), (0.1, 0.12, 0.07), 0.02, rot=(0, -i * 18, 0), seg=1)
    for s in (-1, 1):
        m.soft(SHELL if s < 0 else VEST, (s * 0.25, 0.99, -0.02), (0.08, 0.13, 0.15), 0.025, seg=1)
    decal(m, GRN_D, (-0.29, 0.99, -0.02), cross_pts(0.05, 0.017), (0, -90, 0))
    # scarf
    m.body(VEST_L, [(1.45, 0.17, 0.155), (1.52, 0.16, 0.15), (1.57, 0.12, 0.115)], seg=10, cap=None, cap1='flat')

    # ------------------------------------------------------------ medical pack
    # The main panel leans back 35 degrees so it faces the camera behind and above.
    m.soft(VEST, (0, 1.2, 0.29), (0.5, 0.56, 0.32), 0.06, seg=2)
    m.box(VEST_D, (0, 1.22, 0.16), (0.38, 0.46, 0.16))
    m.side(VEST_L, 0, [(0.16, 1.3), (0.16, 1.72), (0.24, 1.76), (0.56, 1.3), (0.56, 1.2)], 0.54, bevel=0.03)
    ang = math.degrees(math.atan2(0.46, 0.32))   # slope from horizontal
    tilt = -(90 - ang)
    with m.at((0, 1.53, 0.4), (tilt, 0, 0)):
        m.box(WEB, (0, 0, 0.0), (0.52, 0.52, 0.05), 0.015)
        medic_panel(m, GRN, CRS, (0, 0, 0.025), 0.46, depth=0.03)
    # lower pouch and bedroll
    m.soft(VEST_D, (0, 1.06, 0.47), (0.4, 0.2, 0.1), 0.03, seg=1)
    m.box(CRS, (0, 1.07, 0.522), (0.3, 0.035, 0.01), skip=('-z',))
    for s in (-1, 1):
        m.box(WEB, (s * 0.12, 1.06, 0.525), (0.035, 0.21, 0.015), skip=('-z',))
        m.box(ST, (s * 0.12, 1.0, 0.535), (0.05, 0.035, 0.015))
    m.tube(AR_D.but(rough=0.9, metal=0, tex=FABRIC, wear=0), [(-0.26, 0.9, 0.36), (0.26, 0.9, 0.36)], 0.085, seg=8, cap='dome', ref=(0, 1, 0))
    for s in (-1, 1):
        xcyl(m, WEB, (s * 0.15, 0.9, 0.36), 0.092, 0.035, seg=8, cap=False)
    # glowing canisters on both flanks
    for s in (-1, 1):
        cx, cz = s * 0.31, 0.33
        m.lathe(ST, (cx, 1.02, cz), [(0.05, 0), (0.075, 0.03), (0.075, 0.08), (0.062, 0.09), (0.062, 0.33), (0.075, 0.34), (0.075, 0.39), (0.04, 0.43)],
                seg=10, mats=[ST_D, SHELL, SHELL, GLOW, SHELL, SHELL, ST_D])
        m.box(WEB, (s * 0.27, 1.23, cz), (0.1, 0.4, 0.17))
        m.box(ST_D, (cx, 1.01, cz), (0.15, 0.04, 0.15))
        for y in (1.16, 1.3):
            m.cyl(WEB, (cx, y, cz), 0.072, 0.04, seg=10, cap=False)
            m.box(ST_D, (s * 0.27, y, cz), (0.1, 0.04, 0.12))
        m.tube(RUB, [(cx, 1.43, cz), (cx, 1.5, cz - 0.03), (s * 0.24, 1.5, 0.26)], 0.022, seg=5, cap=None)
    # folded stretcher poles and a beacon mast on the left
    for dz in (0.0, 0.06):
        m.rod(ST, (-0.3, 1.4, 0.2 + dz), (-0.3, 1.86, 0.2 + dz), 0.022, seg=6)
    m.cyl(GRN_D, (-0.3, 1.62, 0.23), 0.05, 0.3, seg=8, scale=(0.8, 1, 1.3))
    m.box(WEB, (-0.29, 1.62, 0.23), (0.1, 0.04, 0.15))
    m.rod(GUN, (0.22, 1.66, 0.2), (0.24, 1.93, 0.2), 0.016, 0.012, seg=5)
    m.cyl(ST_D, (0.24, 1.92, 0.2), 0.04, 0.03, seg=8)
    m.ball(GLOW, (0.24, 1.96, 0.2), 0.04, seg=8, rings=4)

    # ------------------------------------------------------------ head
    m.bone(1, (0, neck, 0))
    m.tube(SKIN_B, [(0, 1.5, 0), (0, 1.64, -0.01)], 0.075, seg=8, cap=None)
    with m.at((0, 1.72, -0.02), scale=1.05):
        hair = M('#6A3E24', 0.7, tex=SKIN)
        face(m, SKIN_B, hair, mask=M('#DDE6EA', 0.8, tex=FABRIC))
        # eyes and brows under the brim
        for s in (-1, 1):
            m.box(BLK, (s * 0.058, -0.005, -0.158), (0.03, 0.04, 0.02), rot=(0, -s * 20, 0))
            m.box(hair, (s * 0.06, 0.03, -0.16), (0.055, 0.014, 0.02), rot=(0, -s * 20, 0))
        R = 0.2
        prof = [(R * 0.95, 0.04), (R * 1.12, 0.04), (R * 1.12, 0.07), (R * 1.04, 0.09), (R * 1.0, 0.14), (R * 0.86, 0.2), (R * 0.58, 0.245), (0, 0.262)]
        m.lathe(SHELL, (0, 0, 0), prof, seg=12, smooth=60, scale=(1, 1, 1.08), mats=[AR_D, AR, AR, SHELL, SHELL, SHELL, SHELL])
        # cross on the crown, built from two straps over the dome
        def dome(a):
            # point on the dome at signed arc offset a (metres from the crown)
            rr = abs(a)
            y = np.interp(rr, [0, R * 0.58, R * 0.86, R], [0.262, 0.245, 0.2, 0.14])
            return rr, y + 0.008
        offs = np.linspace(-0.13, 0.13, 7)
        p1 = [(0, dome(a)[1] + 0.004, a * 1.08) for a in offs]
        m.strap(GRN, p1, 0.085, 0.016, normals=[unit((0, 0.2, p[2])) for p in p1])
        p2 = [(a, dome(a)[1], 0) for a in offs]
        m.strap(GRN, p2, 0.085, 0.016, normals=[unit((p[0], 0.2, 0)) for p in p2])
        # goggles pushed up on the front
        m.band(WEB, [(0, 0.1, 0), (0, 0.14, 0)], [(0.212, 0.229), (0.207, 0.224)], (0, 360 - 1), seg=12, thick=0, fixed=(0, 1, 0))
        for s in (-1, 1):
            with m.at((s * 0.07, 0.125, -0.215), (15, -s * 18, 0)):
                zcyl(m, WEB, 0, 0, 0.02, -0.03, 0.05, seg=8)
                disc(m, M('#60E8A0', 0.15, 0.4, emit=0.4), (0, 0, -0.034), 0.038, seg=8)
            m.soft(AR_D, (s * 0.175, -0.03, 0.01), (0.06, 0.12, 0.11), 0.02, seg=1)
        m.rod(WEB, (-0.18, -0.06, -0.02), (-0.09, -0.12, -0.18), 0.01, seg=4)

    # ------------------------------------------------------------ arms and dart launcher
    m.bone(2, (-0.26, sh, 0)); m.bone(3, (0.26, sh, 0))
    m.bone(6, (0, sh, 0))
    g0 = -0.3
    hr, hl = (gx, gy - 0.12, g0 + 0.03), (gx - 0.04, gy - 0.1, g0 - 0.16)
    er, el = (0.33, 1.15, -0.06), (-0.16, 1.1, -0.3)
    for s, E, H in ((-1, el, hl), (1, er, hr)):
        S = (s * 0.26, sh, 0)
        hero_arm(m, S, E, H, 1.0, UNI, UNI_D, glove=GLOVE, cuff=GRN_D)
        m.ball(AR, add(S, (s * 0.03, 0.01, 0)), (0.105, 0.095, 0.115), rot=(0, 0, -s * 25), seg=10, rings=6, cut=-0.01)
    # armband on the left arm
    S = (-0.26, sh, 0)
    m.tube(GRN, [lerp(S, el, 0.4), lerp(S, el, 0.75)], [0.09, 0.086], seg=8, cap=None)
    m.tube(CRS, [lerp(S, el, 0.53), lerp(S, el, 0.62)], [0.093, 0.092], seg=8, cap=None)
    # wrist display on the right
    m.tube(SHELL, [lerp(er, hr, 0.25), lerp(er, hr, 0.65)], [0.08, 0.076], seg=8, cap='flat', smooth=60)

    with m.at((gx, gy, g0)):
        L = g0 - gz
        m.hull(SHELL, [sect(0.12, 0.045, -0.05, 0.05, 0.015), sect(0.06, 0.06, -0.07, 0.08, 0.02), sect(-0.36, 0.06, -0.06, 0.08, 0.02), sect(-0.44, 0.045, -0.04, 0.05, 0.015)], smooth=40)
        m.hull(AR, [sect(0.08, 0.066, -0.08, -0.01, 0.015), sect(-0.4, 0.066, -0.07, -0.01, 0.015)])
        m.side(GUN, 0, [(0.1, 0.05), (0.17, 0.04), (0.18, -0.08), (0.15, -0.08), (0.1, -0.04)], 0.06)
        m.box(GUN, (0, -0.12, 0.03), (0.055, 0.14, 0.07), rot=(-15, 0, 0))
        m.box(GUN, (0, -0.1, -0.16), (0.05, 0.1, 0.06))
        # glowing reservoir on top
        with m.along((0, 0.12, -0.04), (0, 0.12, -0.38)):
            m.lathe(GLOW, (0, 0, 0), [(0.05, 0), (0.055, 0.04), (0.048, 0.05), (0.048, 0.27), (0.055, 0.28), (0.055, 0.32), (0.03, 0.34)], seg=10,
                    mats=[ST_D, ST_D, GLOW, ST_D, ST_D, ST_D])
            m.cyl(ST, (0, 0.16, 0), 0.054, 0.025, seg=10, cap=False)
        m.box(ST_D, (0, 0.08, -0.2), (0.06, 0.04, 0.26))
        for s in (-1, 1):
            decal(m, GRN_D, (s * 0.062, 0.035, -0.14), cross_pts(0.04, 0.014), (0, s * 90, 0))
        # barrel
        zcyl(m, ST, 0, 0, -0.42, -L + 0.1, 0.03, seg=8, cap=False)
        zcyl(m, GRN_D, 0, 0, -0.46, -0.52, 0.05, seg=8)
        zcyl(m, GLOW, 0, 0, -0.54, -0.57, 0.04, seg=8)
        muzzle(m, ST_D, (0, 0, -L), 0.048, 0.12, bore=0.6, seg=8, inner=GLOW)
    m.grime(0.4, '#4A4038', 0.3)
    return m


# ====================================================================== jeep
# Bones: 0 hull, 1 turret, 6 barrel (slides 0.4 m along +Z for recoil).
JEEP_PIVOT = (0.0, 1.66, -0.05)
JEEP_MUZZLE = (0.0, 2.02, -1.96)


def tire(m, pos, R, W, rot=AX_X, seg=14, rim=KH):
    """Off-road tire; the outer face looks along local +Y."""
    TREAD = M('#4A4C53', 0.85, tex=LEATHER, noise=0.1)
    h = W / 2
    with m.at(pos, rot):
        r0 = R - 0.05
        m.lathe(RUB, (0, 0, 0), [(R * 0.6, -h * 0.95), (r0, -h * 0.9), (r0, h * 0.88), (R * 0.8, h), (R * 0.6, h * 0.92),
                                 (R * 0.48, h * 0.72), (R * 0.22, h * 0.76), (R * 0.14, h * 0.98)],
                seg=seg, smooth=60, mats=[RUB, RUB, RUB, RUB, rim, ST_D, rim])
        # staggered tread blocks
        V, T = [], []
        for i in range(seg):
            a0 = 2 * math.pi * (i + 0.15) / seg
            a1 = 2 * math.pi * (i + 0.8) / seg
            o = 0.3 * h * (1 if i % 2 else -1)
            k = len(V)
            for r in (r0 - 0.04, R):
                for a, y in ((a0, o - 0.72 * h), (a1, o - 0.72 * h), (a1, o + 0.72 * h), (a0, o + 0.72 * h)):
                    V.append((r * math.cos(a), y, r * math.sin(a)))
            for q in ((4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
                T += [(k + q[0], k + q[2], k + q[1]), (k + q[0], k + q[3], k + q[2])]
        m.emit(V, T, TREAD, 0, closed=False)


def veh_jeep():
    m = Model('veh_jeep', scale=0.35)
    SEAT = M('#5A4634', 0.75, tex=LEATHER, noise=0.1)
    CANV = cloth('#A8956C')
    JERRY = paint('#6E7A48', rough=0.55)
    m.bone(0, (0, 0, 0))
    R, W, wx = 0.43, 0.4, 0.88
    zf, zr = -1.12, 1.08

    # chassis
    m.box(GUN, (0, 0.5, 0.0), (1.1, 0.16, 3.0))
    for z in (zf, zr):
        xcyl(m, GUN, (0, R, z), 0.06, 1.6, seg=6, cap=False)
        m.ball(ST_D, (0, R, z), 0.13, seg=6, rings=3)
    for s in (-1, 1):
        with m.mirror(s):
            for z in (zf, zr):
                tire(m, (wx, R, z), R, W)
                m.rod(ST, (0.55, 0.75, z + 0.1), (0.72, R, z), 0.04, seg=5, cap=False)
            # fender flares
            for z in (zf, zr):
                arc = [(z + 0.55 * math.cos(a), R + 0.55 * math.sin(a)) for a in np.radians(np.linspace(15, 165, 7))]
                arc2 = [(z + 0.48 * math.cos(a), R + 0.48 * math.sin(a)) for a in np.radians(np.linspace(165, 15, 7))]
                m.side(ST_D, 0.88, arc + arc2, 0.42)
            # side step and mud flap
            m.box(ST_D, (0.88, 0.52, -0.02), (0.28, 0.06, 0.96))
            for z in (-0.4, 0.3):
                m.box(GUN, (0.72, 0.55, z), (0.3, 0.06, 0.08))
            m.box(RUB, (0.88, 0.4, zr + 0.55), (0.36, 0.4, 0.03))

    # tub: lower body between the wheels and upper body over them
    m.hull(BL_D, [sect(-1.62, 0.66, 0.6, 1.0, 0.05), sect(-1.5, 0.7, 0.52, 1.0, 0.05), sect(1.5, 0.7, 0.52, 1.0, 0.05), sect(1.62, 0.68, 0.62, 1.0, 0.05)])
    # hood
    m.hull(BL, [sect(-1.68, 0.62, 0.78, 1.08, 0.06), sect(-1.6, 0.7, 0.78, 1.16, 0.07), sect(-0.6, 0.8, 0.8, 1.24, 0.07)])
    m.hull(BL_L, [sect(-1.5, 0.3, 1.14, 1.2, 0.03, top=0.85), sect(-0.75, 0.36, 1.2, 1.29, 0.03, top=0.85)])
    hood = -math.degrees(math.atan2(0.09, 0.75))
    with m.at((0, 1.248, -1.12), (hood, 0, 0)):
        decal(m, WH, (0, 0.0, 0), star(0.2), UP)
    for s in (-1, 1):
        for i in range(3):
            plate(m, BLK, (s * 0.5, 1.197 + i * 0.012, -1.25 + i * 0.15), 0.16, 0.07, (hood - 90, 0, 0))
    # grille, lamps, bumper
    m.box(BLK, (0, 0.92, -1.685), (0.62, 0.26, 0.03))
    for i in range(6):
        m.box(BL_D, (-0.25 + i * 0.1, 0.92, -1.7), (0.045, 0.24, 0.03), skip=('+z',))
    for s in (-1, 1):
        zcyl(m, ST_D, s * 0.47, 0.95, -1.64, -1.72, 0.11, seg=8)
        disc(m, LAMP, (s * 0.47, 0.95, -1.726), 0.085, seg=8)
        m.box(AMBER, (s * 0.47, 0.8, -1.69), (0.12, 0.04, 0.03))
    m.box(ST_D, (0, 0.64, -1.72), (1.8, 0.18, 0.18), 0.04)
    hazard(m, (0, 0.64, -1.815), 0.7, 0.1, 6, FRONT)
    m.tube(ST_D, [(-0.36, 0.7, -1.78), (-0.34, 1.08, -1.8), (0.34, 1.08, -1.8), (0.36, 0.7, -1.78)], 0.035, seg=6, cap=None, ref=(0, 0, 1))
    for s in (-1, 1):
        m.rod(ST_D, (s * 0.62, 0.7, -1.78), (s * 0.35, 1.0, -1.8), 0.03, seg=5, cap=False)
        m.box(HAZ, (s * 0.6, 0.62, -1.82), (0.06, 0.1, 0.06))

    # cabin tub sides
    for s in (-1, 1):
        with m.mirror(s):
            m.side(BL, 0.8, [(-0.68, 0.55), (-0.68, 1.22), (1.62, 1.22), (1.66, 1.12), (1.66, 0.92), (0.6, 0.92), (0.52, 0.55)], 0.1, bevel=0.025)
            # door armour
            m.side(KH, 0.865, [(-0.55, 0.66), (-0.55, 1.14), (0.4, 1.14), (0.48, 1.06), (0.48, 0.74), (0.4, 0.66)], 0.05, bevel=0.015)
            decal(m, BL_D, (0.89, 0.92, -0.08), star(0.14), (0, 90, 0))
            m.box(ST_D, (0.9, 1.06, 0.3), (0.03, 0.04, 0.14))
            plate(m, KH_D, (0.896, 0.74, -0.05), 0.86, 0.05, (0, 90, 0))
            for y in (0.8, 1.04):
                m.box(ST_D, (0.9, y, -0.52), (0.04, 0.06, 0.12))
            for z in (-0.45, 0.38):
                for y in (0.72, 1.08):
                    disc(m, ST_D, (0.897, y, z + (0.08 if z < 0 else -0.02)), 0.022, n=(1, 0, 0), seg=5)
            # hood side stripe and latch
            m.quad(WH, [(0.712, 1.0, -1.5), (0.795, 1.04, -0.7), (0.795, 1.1, -0.7), (0.712, 1.06, -1.5)], out=(1, 0, 0))
            m.box(GUN, (0.79, 1.0, -0.8), (0.04, 0.1, 0.05))
            # rear quarter stowage
            m.box(CANV, (0.9, 1.11, 1.15), (0.14, 0.18, 0.6), 0.04)
            for z in (0.98, 1.32):
                m.box(WEB, (0.9, 1.11, z), (0.155, 0.195, 0.04))
            m.box(ST_D, (0.8, 1.24, 0.5), (0.13, 0.05, 2.2))
            # mirror
            m.rod(ST_D, (0.8, 1.22, -0.55), (0.98, 1.34, -0.58), 0.03, seg=4, cap=False)
            m.box(ST_D, (1.0, 1.37, -0.58), (0.16, 0.18, 0.08))
            plate(m, GLASS, (1.0, 1.37, -0.534), 0.12, 0.14)
    m.box(GUN, (0, 1.0, 0.5), (1.52, 0.04, 2.2))
    m.box(BL, (0, 1.07, 1.62), (1.66, 0.32, 0.1), 0.03)

    px, py, pz = JEEP_PIVOT
    ry_ = py - 0.06
    # windshield
    ws = 20
    with m.at((0, 1.22, -0.68), (ws, 0, 0)):
        m.box(GLASS_D, (0, 0.22, 0), (1.4, 0.42, 0.03))
        plate(m, M('#3E6A8C', 0.1, 0.5, emit=0.15), (-0.35, 0.26, -0.02), 0.5, 0.08, FRONT)
        plate(m, M('#3E6A8C', 0.1, 0.5, emit=0.15), (0.35, 0.2, -0.02), 0.4, 0.05, FRONT)
        for s in (-1, 0, 1):
            m.box(BL_D, (s * 0.72, 0.22, 0), (0.08 if s else 0.05, 0.48, 0.07))
        m.box(BL_D, (0, 0.45, 0), (1.52, 0.08, 0.09), 0.02)
        m.box(BL_D, (0, 0.01, 0), (1.52, 0.07, 0.08))
        for s in (-1, 1):
            m.box(LAMP, (s * 0.5, 0.45, -0.05), (0.3, 0.04, 0.02), skip=('+z',))
    # seats and driver
    for s in (-1, 1):
        m.box(SEAT, (s * 0.38, 1.06, -0.14), (0.46, 0.1, 0.42))
        m.box(SEAT, (s * 0.38, 1.26, 0.1), (0.44, 0.42, 0.1), rot=(10, 0, 0))
    m.box(GUN, (0, 1.2, -0.58), (1.5, 0.14, 0.2))
    m.torus(RUB, (-0.38, 1.3, -0.42), 0.12, 0.02, rot=(60, 0, 0), seg=8, sides=4)
    m.rod(GUN, (-0.38, 1.22, -0.52), (-0.38, 1.3, -0.42), 0.025, seg=4, cap=False)
    dx = -0.38
    m.body(UNI, [(1.06, 0.17, 0.12, -0.08, dx), (1.27, 0.19, 0.13, -0.06, dx), (1.32, 0.1, 0.09, -0.06, dx)], seg=8, cap=None, cap1='dome', mats=[VEST, UNI])
    m.ball(SKIN_A, (dx, 1.39, -0.08), (0.11, 0.12, 0.11), seg=8, rings=4)
    m.lathe(BL, (dx, 1.42, -0.07), [(0.15, -0.02), (0.14, 0.05), (0.09, 0.11), (0, 0.13)], seg=10, smooth=70)
    m.band(M('#FFC860', 0.2, 0.5, emit=0.3), [(dx, 1.36, -0.08), (dx, 1.4, -0.08)], [(0.118, 0.12)] * 2, (40, 140), seg=4, thick=0, fixed=(0, 1, 0))
    for s in (-1, 1):
        m.tube(UNI, [(dx + s * 0.17, 1.25, -0.06), (dx + s * 0.2, 1.2, -0.24), (dx + s * 0.12, 1.3, -0.4)], 0.05, seg=6, cap=None, cap1='flat')

    # roll cage and armoured roof
    for s in (-1, 1):
        m.tube(ST_D, [(s * 0.78, 1.2, 0.3), (s * 0.72, ry_, 0.3)], 0.07, seg=6, cap=None, ref=(0, 0, 1))
        m.tube(ST_D, [(s * 0.78, 1.2, 1.5), (s * 0.7, ry_, 0.75), (s * 0.7, ry_, -0.52)], 0.07, seg=6, cap=None)
        m.rod(ST_D, (s * 0.76, 1.24, 0.32), (s * 0.71, ry_ - 0.02, 0.75), 0.045, seg=5, cap=False)
    m.rod(ST_D, (-0.7, ry_, 0.75), (0.7, ry_, 0.75), 0.06, seg=6, cap=False)
    m.hull(KH, [octo(ry_ - 0.05, 0.78, -0.56, 0.82, 0.14), octo(ry_ + 0.03, 0.78, -0.56, 0.82, 0.14), octo(ry_ + 0.06, 0.74, -0.52, 0.78, 0.12)], fmat=[KH_D, KH])
    top = ry_ + 0.066
    for s in (-1, 1):
        plate(m, KH_D, (s * 0.62, top, 0.12), 0.04, 1.0, UP)
        plate(m, WH, (s * 0.45, top, 0.62), 0.3, 0.08, UP)
        plate(m, KH_D, (s * 0.3, top, 0.52), 0.6, 0.03, UP)
        for z in (-0.4, 0.2, 0.7):
            disc(m, ST_D, (s * 0.69, top, z), 0.025, n=(0, 1, 0), seg=5)
        m.box(ST_D, (s * 0.79, ry_, 0.15), (0.04, 0.05, 0.9))
    # fixed turret ring
    m.lathe(KH_D, (0, ry_ + 0.04, pz), [(0.52, 0), (0.48, 0.07), (0.4, 0.1)], seg=16, smooth=50, cap=False)

    # rear bed stowage, seen from above
    OL = JERRY.dark(0.78)
    for x, z in ((-0.4, 1.3), (-0.4, 0.84)):
        m.box(JERRY, (x, 1.18, z), (0.52, 0.34, 0.42), 0.03 if z > 1 else 0)
        m.box(OL, (x, 1.36, z), (0.54, 0.05, 0.44))
        plate(m, WH, (x, 1.391, z), 0.28, 0.07, UP)
        for k in (-1, 1):
            m.box(ST, (x + k * 0.16, 1.3, z + 0.215), (0.06, 0.08, 0.03), skip=('-z',))
    m.box(KH_D, (0.36, 1.2, 1.25), (0.6, 0.38, 0.5), 0.04)
    m.box(KH, (0.36, 1.41, 1.25), (0.62, 0.07, 0.52), 0.02)
    for x in (0.2, 0.52):
        m.box(WEB, (x, 1.23, 1.25), (0.05, 0.45, 0.54))
    for s in (-1, 1):
        m.box(ST_D, (s * 0.72, 1.3, 1.2), (0.05, 0.16, 0.7))
    m.box(ST_D, (0, 1.27, 1.58), (1.5, 0.1, 0.06))
    m.tube(cloth('#2A55B0'), [(0.05, 1.15, 0.75), (0.68, 1.15, 0.75)], 0.13, seg=8, cap='dome', ref=(0, 1, 0))
    for x in (0.22, 0.52):
        xcyl(m, WEB, (x, 1.15, 0.75), 0.138, 0.04, seg=8, cap=False)
    # tailgate: spare, jerrycan, lamps, bumper
    tire(m, (-0.25, 1.0, 1.78), 0.34, 0.24, rot=(90, 0, 0), seg=12)
    m.box(GUN, (-0.25, 1.0, 1.7), (0.3, 0.3, 0.14))
    m.box(ST_D, (-0.25, 0.72, 1.72), (0.12, 0.2, 0.12))
    m.box(JERRY, (0.42, 1.0, 1.77), (0.36, 0.46, 0.17), 0.03)
    m.box(GUN, (0.42, 0.76, 1.76), (0.4, 0.05, 0.22))
    m.box(OL, (0.42, 1.0, 1.855), (0.05, 0.4, 0.02), rot=(0, 0, 35))
    m.box(OL, (0.42, 1.0, 1.855), (0.05, 0.4, 0.02), rot=(0, 0, -35))
    m.box(ST_D, (0.48, 1.26, 1.76), (0.14, 0.06, 0.06))
    m.box(WEB, (0.42, 0.95, 1.77), (0.38, 0.05, 0.21))
    for s in (-1, 1):
        m.box(GUN, (s * 0.72, 1.08, 1.675), (0.16, 0.2, 0.04))
        m.box(TAIL, (s * 0.72, 1.08, 1.7), (0.11, 0.14, 0.02), skip=('-z',))
    m.box(ST_D, (0, 0.62, 1.7), (1.7, 0.16, 0.2), 0.03)
    hazard(m, (0, 0.62, 1.806), 1.2, 0.09, 9)
    m.box(GUN, (0, 0.8, 1.64), (0.5, 0.24, 0.06))

    # ------------------------------------------------------------ turret
    m.bone(1, JEEP_PIVOT)
    gy = JEEP_MUZZLE[1]
    with m.at((0, 0, pz)):
        b0 = py + 0.05
        m.lathe(BL_D, (0, b0, 0), [(0.44, 0), (0.44, 0.07), (0.38, 0.12), (0, 0.12)], seg=16, smooth=50, cap=False)
        # armoured pedestal
        m.hull(BL_D, [octo(b0 + 0.1, 0.34, -0.34, 0.36, 0.1), octo(gy - 0.08, 0.24, -0.28, 0.32, 0.08)])
        for s in (-1, 1):
            xcyl(m, ST, (s * 0.2, gy, 0), 0.1, 0.06, seg=8)
        # receiver housing, long enough to swallow the recoiling barrel
        m.hull(BL, [sect(-0.62, 0.14, gy - 0.13, gy + 0.12, 0.04), sect(-0.5, 0.2, gy - 0.17, gy + 0.17, 0.06),
                    sect(0.42, 0.2, gy - 0.17, gy + 0.17, 0.06), sect(0.52, 0.15, gy - 0.12, gy + 0.12, 0.05)])
        m.box(BL_L, (0, gy + 0.18, 0.0), (0.26, 0.04, 0.7), 0.015)
        plate(m, WH, (0, gy + 0.206, 0.18), 0.24, 0.1, UP)
        plate(m, WH, (0, gy + 0.206, 0.02), 0.24, 0.05, UP)
        for i in range(3):
            plate(m, BLK, (0, gy + 0.206, -0.12 - i * 0.07), 0.18, 0.035, UP)
        # barrel collar
        with m.along((0, gy, -0.58), (0, gy, -0.9)):
            m.lathe(ST_D, (0, 0, 0), [(0.15, 0), (0.15, 0.12), (0.13, 0.15), (0.13, 0.32), (0.09, 0.32), (0.09, 0.2)], seg=10, smooth=40,
                    mats=[ST_D, HAZ, ST_D, GUN, BLK])
        plate(m, ST_D, (0, gy, 0.526), 0.2, 0.14)
        plate(m, AMBER, (0, gy + 0.02, 0.532), 0.12, 0.04)
        # gun shield wings, bolted to the housing
        for s in (-1, 1):
            with m.mirror(s):
                m.box(GUN, (0.24, gy, -0.4), (0.16, 0.16, 0.1))
                with m.at((0.38, gy + 0.02, -0.4), (-12, -22, 0)):
                    m.prism(KH, (0, 0, 0), [(-0.2, -0.17), (0.14, -0.17), (0.22, 0.0), (0.12, 0.22), (-0.2, 0.22)], 0.05, bevel=0.015)
                    plate(m, GLASS_D, (0.0, 0.1, -0.031), 0.2, 0.06, FRONT)
                    plate(m, BL_D, (0.0, -0.07, -0.031), 0.3, 0.06, FRONT)
                    plate(m, KH_D, (0.0, 0.02, 0.031), 0.3, 0.04)
                    plate(m, KH_D, (0.0, 0.02, 0.032), 0.04, 0.3)
        # ammo box on the left, sight on the right
        m.box(JERRY, (-0.36, gy - 0.03, 0.15), (0.26, 0.28, 0.44), 0.03)
        m.box(OL, (-0.36, gy + 0.12, 0.15), (0.28, 0.04, 0.46))
        m.box(GUN, (-0.24, gy - 0.12, 0.15), (0.2, 0.08, 0.3))
        plate(m, HAZ, (-0.496, gy - 0.03, 0.15), 0.3, 0.07, (0, -90, 0))
        plate(m, WH, (-0.36, gy - 0.03, 0.376), 0.16, 0.06)
        chute(m, [(-0.3, gy + 0.12, 0.0), (-0.24, gy + 0.2, -0.02), (-0.12, gy + 0.17, -0.04)], 5, 0.07, 0.025, ref=(0, 0, 1))
        m.box(GUN, (0.32, gy + 0.04, 0.1), (0.2, 0.22, 0.32), 0.03)
        m.box(GUN, (0.22, gy + 0.02, 0.1), (0.12, 0.1, 0.14))
        disc(m, GLASS, (0.32, gy + 0.06, -0.066), 0.065, seg=8)
        disc(m, AMBER, (0.32, gy + 0.02, 0.266), 0.035, n=(0, 0, 1), seg=6)
        m.rod(GUN, (0.36, gy + 0.14, 0.2), (0.38, gy + 0.5, 0.26), 0.016, 0.01, seg=4, cap=False)

    # ------------------------------------------------------------ barrel
    # Everything within 0.4 m ahead of the collar is plain tube, and the tail
    # stays inside the housing over the full stroke.
    m.bone(6, (0, gy, pz - 0.6))
    mz = JEEP_MUZZLE[2]
    z0 = pz - 0.9    # collar mouth
    zcyl(m, ST, 0, gy, pz - 0.4, mz + 0.2, 0.075, seg=10)
    zs = z0 - 0.44
    with m.along((0, gy, zs), (0, gy, mz)):
        m.lathe(GUN, (0, 0, 0), [(0.075, 0), (0.11, 0.03), (0.11, 0.1), (0.11, 0.15), (0.11, 0.2), (0.11, 0.25), (0.1, 0.3)],
                seg=10, cap=False, mats=[GUN, GUN, BL, GUN, BL, GUN])
    muzzle(m, GUN, JEEP_MUZZLE, 0.12, 0.28, seg=10)
    for k in (0.11, 0.2):
        m.box(BLK, (0, gy, mz + k), (0.25, 0.08, 0.04))
    m.stain(JEEP_MUZZLE, 0.35, '#1A1612', 0.4)
    m.grime(0.9, '#6A5A48', 0.45)
    return m


# ====================================================================== walker
# Soldier rig: 0 torso, 1 sensor head, 4/5 legs, 6 both arm guns.
MECH_MUZZLE = (0.86, 1.64, -1.4)


def veh_mech():
    m = Model('veh_mech', scale=0.3)
    hip, sh = 1.25, 1.9
    EYE = M('#50D8FF', 0.2, emit=0.85)
    HOT = M('#E0601A', 0.4, emit=0.35)

    # ------------------------------------------------------------ legs
    lx = 0.45
    for s, b in ((-1, 4), (1, 5)):
        m.bone(b, (s * lx, hip, 0))
        with m.mirror(s):
            x = lx
            knee, ank = (x, 0.8, -0.28), (x, 0.32, 0.08)
            xcyl(m, GUN, (x - 0.03, hip, 0), 0.22, 0.32, seg=10)
            # outer hip shield, round about the pivot
            xcyl(m, BL, (x + 0.16, hip, 0), 0.25, 0.1, seg=12, bevel=0.03)
            xcyl(m, KH, (x + 0.22, hip, 0), 0.12, 0.04, seg=8)
            # thigh
            with m.along((x, hip, 0), knee):
                L = math.dist((x, hip, 0), knee)
                m.box(GUN, (0, L / 2, 0), (0.24, L, 0.26))
                m.hull(BL, [octo(0.06, 0.18, -0.2, 0.18, 0.06), octo(0.2, 0.21, -0.25, 0.22, 0.07), octo(L - 0.08, 0.18, -0.21, 0.18, 0.06)])
                m.box(BL_L, (0.21, L * 0.62, -0.01), (0.04, 0.22, 0.24))
                m.box(WH, (0, L * 0.6, -0.24), (0.18, 0.06, 0.03), rot=(8, 0, 0))
            xcyl(m, ST_D, knee, 0.17, 0.4, seg=10, bevel=0.02)
            xcyl(m, ST, add(knee, (0.21, 0, 0)), 0.09, 0.04, seg=8)
            # knee guard
            with m.at(add(knee, (0, 0.04, -0.2)), (15, 0, 0)):
                m.prism(KH, (0, 0, 0), [(-0.2, 0.18), (0.2, 0.18), (0.23, -0.02), (0.12, -0.22), (-0.12, -0.22), (-0.23, -0.02)], 0.12, bevel=0.03)
                hazard(m, (0, 0.05, -0.066), 0.3, 0.09, 3, FRONT)
                plate(m, KH_D, (0, -0.09, -0.066), 0.2, 0.05, FRONT)
            # shin
            with m.along(knee, ank):
                L = math.dist(knee, ank)
                m.box(GUN, (0, L / 2, 0), (0.2, L, 0.22))
                m.hull(BL_D, [octo(0.1, 0.16, -0.19, 0.13, 0.05), octo(0.24, 0.2, -0.24, 0.17, 0.06), octo(L - 0.05, 0.16, -0.18, 0.14, 0.05)])
                m.box(BL, (0, 0.32, -0.225), (0.22, 0.26, 0.05), rot=(-10, 0, 0))
                m.box(KH, (0.2, 0.3, -0.03), (0.04, 0.2, 0.2))
            # calf block and a short ram behind the knee
            m.hull(BL, [octo(0.42, 0.15, 0.0, 0.26, 0.05, x), octo(0.62, 0.18, -0.12, 0.24, 0.06, x), octo(0.74, 0.14, -0.2, 0.08, 0.05, x)])
            plate(m, WH, (x, 0.52, 0.262), 0.16, 0.05, (-6, 0, 0))
            for k in (-1, 1):
                a, b = (x + k * 0.09, hip - 0.1, 0.2), (x + k * 0.09, 0.66, 0.14)
                m.rod(ST, a, lerp(a, b, 0.55), 0.05, seg=6)
                m.rod(CHROME, lerp(a, b, 0.5), b, 0.03, seg=5, cap=False)
            m.box(GUN, (x, hip - 0.1, 0.17), (0.3, 0.12, 0.16))
            xcyl(m, ST_D, ank, 0.13, 0.34, seg=8)
            # foot
            m.hull(GUN, [octo(0.0, 0.27, -0.32, 0.32, 0.08, x), octo(0.1, 0.27, -0.32, 0.32, 0.08, x), octo(0.3, 0.17, -0.12, 0.22, 0.05, x)])
            for k in (-1, 1):
                m.box(BL, (x + k * 0.135, 0.09, -0.38), (0.23, 0.18, 0.32), 0.03, taper=(0.85, 0.6), shift=(0, 0.05))
            m.box(ST_D, (x, 0.08, 0.38), (0.28, 0.16, 0.26), 0, taper=(0.8, 0.6), shift=(0, -0.04))
            m.box(KH, (x, 0.23, -0.21), (0.36, 0.07, 0.22), 0.02, rot=(-42, 0, 0))

    # ------------------------------------------------------------ torso
    m.bone(0, (0, hip, 0))
    xcyl(m, ST_D, (0, hip, 0), 0.17, 0.7, seg=10, cap=False)
    m.hull(BL_D, [octo(1.02, 0.2, -0.2, 0.2, 0.06), octo(1.2, 0.28, -0.3, 0.28, 0.08), octo(1.44, 0.28, -0.3, 0.28, 0.08)], fmat=[GUN, BL_D])
    m.box(KH_D, (0, 1.28, 0.3), (0.3, 0.2, 0.06), 0.015)
    m.prism(KH, (0, 1.24, -0.31), [(-0.18, 0.14), (0.18, 0.14), (0.12, -0.16), (-0.12, -0.16)], 0.06, bevel=0.015)
    m.cyl(ST, (0, 1.46, 0), 0.27, 0.1, seg=12)
    m.cyl(RUB, (0, 1.53, 0), 0.24, 0.1, seg=10, cap=False)

    # main hull, kept inside |x| < 0.6 so the arms swing clear
    m.hull(BL, [octo(1.56, 0.32, -0.36, 0.36, 0.1), octo(1.72, 0.54, -0.62, 0.5, 0.16), octo(2.02, 0.56, -0.66, 0.52, 0.18),
                octo(2.24, 0.46, -0.42, 0.46, 0.14)], fmat=[BL_D, BL, BL])
    m.hull(BL_L, [octo(2.24, 0.4, -0.36, 0.4, 0.12), octo(2.28, 0.36, -0.32, 0.36, 0.1)])
    # cockpit glacis
    gl = math.degrees(math.atan2(0.22, 0.24))
    with m.at((0, 2.13, -0.54), (-(90 - gl), 0, 0)):
        m.box(GUN, (0, 0, 0.0), (0.62, 0.3, 0.06), 0.02)
        m.box(GLASS_D, (0, 0, 0.03), (0.52, 0.22, 0.02))
        plate(m, EYE, (0, 0.02, 0.045), 0.4, 0.06)
        m.box(GUN, (0, 0, 0.045), (0.04, 0.24, 0.02))
    # chest plate
    m.prism(KH, (0, 1.86, -0.66), [(-0.34, 0.13), (0.34, 0.13), (0.3, -0.06), (0.16, -0.16), (-0.16, -0.16), (-0.3, -0.06)], 0.08, bevel=0.02)
    m.box(BLK, (0, 1.85, -0.705), (0.3, 0.18, 0.02), skip=('+z',))
    for i in range(3):
        m.box(ST, (0, 1.795 + i * 0.055, -0.725), (0.32, 0.03, 0.04), rot=(20, 0, 0), skip=('+z',))
    for s in (-1, 1):
        m.box(GUN, (s * 0.17, 1.85, -0.72), (0.04, 0.22, 0.06))
    for s in (-1, 1):
        with m.mirror(s):
            zcyl(m, GUN, 0.26, 1.92, -0.68, -0.73, 0.05, seg=8)
            disc(m, LAMP, (0.26, 1.92, -0.735), 0.038, seg=8)
            # cheek armour
            m.box(BL_D, (0.47, 1.86, -0.56), (0.22, 0.26, 0.06), 0.02, rot=(0, -45, 0))
            # shoulder axle
            xcyl(m, ST_D, (0.62, sh, 0), 0.12, 0.2, seg=10)
    # roof markings
    for s in (-1, 1):
        plate(m, WH, (s * 0.31, 2.286, 0.02), 0.05, 0.4, UP)
    # engine pack on the back
    m.hull(ST_D, [octo(1.62, 0.32, 0.4, 0.7, 0.06), octo(1.72, 0.4, 0.4, 0.8, 0.08), octo(2.14, 0.4, 0.4, 0.8, 0.08), octo(2.24, 0.32, 0.4, 0.7, 0.06)])
    m.box(BLK, (0, 1.9, 0.805), (0.44, 0.26, 0.02))
    for i in range(3):
        plate(m, HOT, (0, 1.83 + i * 0.07, 0.82), 0.36, 0.025)
    for i in range(4):
        m.box(GUN, (0, 1.795 + i * 0.07, 0.83), (0.46, 0.03, 0.03), skip=('-z',))
    m.box(BL, (0, 2.1, 0.8), (0.62, 0.12, 0.06), 0.02)
    plate(m, WH, (0, 2.1, 0.836), 0.24, 0.05)
    for s in (-1, 1):
        with m.mirror(s):
            m.box(KH, (0.43, 1.93, 0.62), (0.1, 0.38, 0.32), 0.025)
            plate(m, KH_D, (0.486, 1.93, 0.62), 0.22, 0.06, (0, 90, 0))
            # fuel cell
            m.lathe(KH_D, (0.33, 1.74, 0.82), [(0.05, 0), (0.07, 0.03), (0.07, 0.12), (0.07, 0.16), (0.07, 0.26), (0.05, 0.29)], seg=8,
                    mats=[ST_D, KH, ST_D, KH, ST_D])
            # exhaust stack
            with m.along((0.2, 2.18, 0.6), (0.22, 2.44, 0.76)):
                m.lathe(ST, (0, 0, 0), [(0.09, 0), (0.09, 0.2), (0.1, 0.22), (0.1, 0.32), (0.07, 0.32), (0.06, 0.24)], seg=8,
                        mats=[ST_D, ST, GUN, GUN, BLK], smooth=50)
            m.box(TAIL, (0.24, 2.1, 0.835), (0.08, 0.05, 0.02))
            # hoses from pack to hull
            m.tube(RUB, [(0.3, 1.66, 0.6), (0.34, 1.58, 0.5), (0.3, 1.6, 0.3)], 0.035, seg=5, cap=None)

    # ------------------------------------------------------------ sensor head
    m.bone(1, (0, 2.26, -0.08))
    m.cyl(GUN, (0, 2.31, -0.08), 0.17, 0.16, seg=10, cap=False)
    with m.at((0, 2.44, -0.1), scale=(1.3, 1.1, 1.15)):
        m.hull(KH, [sect(0.22, 0.12, -0.07, 0.07, 0.03), sect(0.12, 0.2, -0.12, 0.13, 0.05), sect(-0.14, 0.21, -0.12, 0.12, 0.05), sect(-0.27, 0.15, -0.1, 0.05, 0.03)], smooth=20)
        m.hull(BL, [sect(0.2, 0.06, 0.06, 0.12, 0.02), sect(0.1, 0.08, 0.1, 0.17, 0.02), sect(-0.14, 0.08, 0.09, 0.16, 0.02), sect(-0.3, 0.07, 0.02, 0.08, 0.02)], smooth=20)
        m.box(GUN, (0, 0.07, -0.25), (0.36, 0.035, 0.12), rot=(-18, 0, 0))
        m.box(BLK, (0, -0.025, -0.27), (0.28, 0.12, 0.03))
        zcyl(m, ST, -0.05, -0.025, -0.27, -0.31, 0.06, seg=10)
        disc(m, EYE, (-0.05, -0.025, -0.316), 0.045, seg=10)
        disc(m, AMBER, (0.08, -0.01, -0.291), 0.028, seg=6)
        disc(m, EYE, (0.08, -0.06, -0.291), 0.015, seg=6)
        for s in (-1, 1):
            xcyl(m, ST_D, (s * 0.215, 0, 0.02), 0.075, 0.05, seg=8)
            m.box(BL_D, (s * 0.2, -0.07, -0.12), (0.05, 0.1, 0.2), rot=(0, s * 10, 0))
        m.box(EYE, (0, 0.0, 0.225), (0.18, 0.05, 0.02))
        m.rod(GUN, (0.22, 0.05, 0.06), (0.24, 0.22, 0.16), 0.02, 0.014, seg=4)

    # ------------------------------------------------------------ arm guns
    m.bone(2, (-0.86, sh, 0)); m.bone(3, (0.86, sh, 0))
    m.bone(6, (0, sh, 0))
    ax, gy, mz = MECH_MUZZLE
    for s in (-1, 1):
        with m.mirror(s):
            xcyl(m, GUN, (0.82, sh, 0), 0.17, 0.24, seg=10)
            # pauldron, arched about the pivot
            arc = [(0.27 * math.cos(a), sh + 0.27 * math.sin(a)) for a in np.radians(np.linspace(10, 170, 7))]
            arc2 = [(0.2 * math.cos(a), sh + 0.2 * math.sin(a)) for a in np.radians(np.linspace(170, 10, 7))]
            m.side(BL, 0.88, arc + arc2, 0.38, smooth=60)
            xcyl(m, BL_D, (1.0, sh, 0), 0.22, 0.08, seg=12, bevel=0.02)
            decal(m, WH, (1.04, sh, 0), star(0.13), (0, 90, 0))
            m.box(WH, (0.88, sh + 0.27, 0), (0.28, 0.012, 0.07), skip=('-y',))
            m.box(GUN, (ax, sh - 0.15, 0), (0.2, 0.3, 0.26))
    # right: long autocannon
    m.hull(KH, [sect(0.38, 0.12, gy - 0.1, gy + 0.1, 0.04, ax), sect(0.3, 0.16, gy - 0.15, gy + 0.15, 0.05, ax),
                sect(-0.38, 0.16, gy - 0.15, gy + 0.15, 0.05, ax), sect(-0.5, 0.12, gy - 0.11, gy + 0.1, 0.04, ax)])
    m.box(KH_D, (ax + 0.165, gy, -0.05), (0.03, 0.18, 0.5), 0.01)
    hazard(m, (ax + 0.186, gy, -0.05), 0.4, 0.09, 4, (0, 90, 0))
    m.box(BL, (ax, gy + 0.16, -0.32), (0.2, 0.05, 0.22), 0.02)
    xcyl(m, ST_D, (ax, gy - 0.19, 0.1), 0.13, 0.2, seg=10, bevel=0.02)
    xcyl(m, BRASS, (ax + 0.105, gy - 0.19, 0.1), 0.06, 0.02, seg=8)
    m.box(GUN, (ax, gy, 0.41), (0.18, 0.14, 0.08))
    plate(m, AMBER, (ax, gy, 0.456), 0.1, 0.03)
    zcyl(m, GUN, ax, gy, -0.48, -0.78, 0.105, 0.09, seg=10)
    zcyl(m, ST, ax, gy, -0.76, mz + 0.2, 0.058, seg=10, cap=False)
    for z in (-0.9, -1.04):
        zcyl(m, BL, ax, gy, z, z - 0.06, 0.078, seg=10)
    zcyl(m, GUN, ax, gy + 0.11, -0.42, -0.92, 0.032, seg=6)
    muzzle(m, GUN, MECH_MUZZLE, 0.1, 0.26, seg=10)
    for k in (0.1, 0.18):
        m.box(BLK, (ax, gy, mz + k), (0.21, 0.07, 0.04))
    m.stain(MECH_MUZZLE, 0.3, '#1A1612', 0.4)
    # left: rotary gun, shorter than the cannon
    lx2 = -ax
    with m.along((lx2, gy, 0.34), (lx2, gy, -1.0)):
        m.lathe(BL_D, (0, 0, 0), [(0.11, 0), (0.17, 0.07), (0.17, 0.3), (0.17, 0.4), (0.17, 0.6), (0.14, 0.7)], seg=12, smooth=40, mats=[GUN, BL_D, KH, BL_D, KH])
        m.cyl(GUN, (0, 1.05, 0), 0.035, 0.75, seg=6, cap=False)
        for i in range(6):
            a = i * math.pi / 3
            m.cyl(ST, (math.cos(a) * 0.085, 1.07, math.sin(a) * 0.085), 0.03, 0.8, seg=6)
        for y in (0.8, 1.32):
            m.cyl(GUN, (0, y, 0), 0.13, 0.06, seg=10)
    m.box(KH_D, (lx2, gy - 0.2, 0.1), (0.2, 0.14, 0.34), 0.03)
    m.box(GUN, (lx2, gy, 0.37), (0.14, 0.14, 0.08))
    plate(m, AMBER, (lx2, gy, 0.416), 0.08, 0.03)
    m.grime(0.8, '#5A4C3E', 0.45)
    return m


MODELS = [('hero_gunner', hero_gunner, (0.4, 12)), ('hero_medic', hero_medic, (0.4, 12)),
          ('veh_jeep', veh_jeep, (0.6, 12)), ('veh_mech', veh_mech, (0.5, 12))]
