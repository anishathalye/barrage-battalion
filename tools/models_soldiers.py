"""Soldiers and their weapons. Bones: 0 torso, 1 head, 4/5 legs, 6 arms and weapon.
Soldiers stand 1.0 apart in X and 1.15 in Z, so each fits in |x| < 0.43 and z in [-0.85, 0.4]."""
import math
from meshkit import Model, M, lerp, add, unit, sect, METAL, FABRIC, SKIN, LEATHER, CAMO

GUN = M('#3A3F48', 0.38, 0.6, tex=METAL, wear=0.35)
GUN_L = M('#7C8592', 0.3, 0.75, tex=METAL)
POLY = M('#2A2E36', 0.6, tex=LEATHER)
TAN = M('#8C7650', 0.6, tex=METAL)
OLIVE = M('#5F7D3A', 0.5, 0.2, tex=METAL, wear=0.35, noise=0.05)
BRASS = M('#D8A040', 0.3, 0.85, tex=METAL)

# ------------------------------------------------------------------ weapons
# Barrel points -Z, origin at the grip. `reach` is the distance from grip to muzzle,
# `back` the distance from grip to the end of the stock.


def w_rifle(m, reach=0.56, back=0.26, fancy=False):
    body = M('#4C8A3A', 0.4, 0.3, tex=METAL, wear=0.4) if fancy else GUN
    furn = POLY if fancy else TAN
    lod = m.lod
    bv = 0.01 if fancy else 0
    if lod:
        m.box(body, (0, 0.03, -0.12), (0.09, 0.13, 0.46))
        m.box(POLY, (0, 0.01, (back + 0.1) / 2), (0.07, 0.12, back - 0.1))
        m.box(GUN_L, (0, 0.04, -reach + 0.1), (0.04, 0.04, 0.22))
        m.box(POLY, (0, -0.1, -0.13), (0.06, 0.16, 0.08))
        return
    # receiver
    m.side(body, 0, [(0.1, -0.03), (0.1, 0.08), (0.07, 0.1), (-0.22, 0.1), (-0.22, -0.02), (-0.18, -0.05), (-0.08, -0.05)], 0.085, bevel=bv)
    # handguard
    hg = reach * 0.72
    m.hull(furn, [sect(-0.22, 0.045, -0.015, 0.095, 0.02), sect(-hg, 0.042, -0.01, 0.09, 0.02)])
    for i in range(3):
        m.box(POLY, (0, 0.04, -0.26 - i * (hg - 0.28) / 2.5), (0.094, 0.03, 0.035))
    # barrel and muzzle
    m.cyl(GUN_L, (0, 0.045, -(hg + reach) / 2), 0.02, reach - hg, rot=(90, 0, 0), seg=6, cap=False)
    m.cyl(GUN, (0, 0.045, -reach + 0.04), 0.03, 0.08, rot=(90, 0, 0), seg=6)
    # rail and optic
    m.box(POLY, (0, 0.105, -(hg - 0.08) / 2), (0.04, 0.02, hg + 0.06))
    m.box(GUN, (0, 0.15, -0.06), (0.06, 0.07, 0.12), bv)
    m.box(M('#FFB040', 0.2, 0.4, emit=0.3), (0, 0.155, -0.122), (0.04, 0.04, 0.01))
    # curved magazine
    m.side(POLY, 0, [(-0.09, -0.04), (-0.17, -0.04), (-0.21, -0.22), (-0.13, -0.24)], 0.055, bevel=bv)
    m.box(POLY, (0, -0.09, 0.02), (0.05, 0.13, 0.065), bv, rot=(-18, 0, 0))
    # stock
    m.side(POLY, 0, [(0.09, 0.07), (back, 0.07), (back, -0.09), (back - 0.05, -0.09), (0.09, 0.0)], 0.065, bevel=bv)
    if fancy:
        m.box(GUN_L, (0, 0.04, -0.05), (0.09, 0.03, 0.1))


def w_minigun(m, reach=0.56, back=0.22, fancy=False):
    body = M('#D9A520', 0.35, 0.5, tex=METAL, wear=0.4) if fancy else M('#59606B', 0.35, 0.65, tex=METAL, wear=0.4)
    can = M('#5E6B3A', 0.6, 0.2, tex=METAL)
    if m.lod:
        m.cyl(body, (0, 0, -0.04), 0.12, 0.32, rot=(90, 0, 0), seg=6, smooth=80)
        m.cyl(GUN_L, (0, 0, -(0.2 + reach) / 2), 0.085, reach - 0.2, rot=(90, 0, 0), seg=6, smooth=80)
        m.box(can, (0.12, -0.1, -0.02), (0.1, 0.16, 0.2))
        return
    with m.along((0, 0, 0), (0, 0, -1)):
        m.lathe(body, (0, 0, 0), [(0.08, -0.12), (0.12, -0.09), (0.12, 0.14), (0.1, 0.17)], seg=10, smooth=50)
        m.cyl(POLY, (0, 0.19, 0), 0.11, 0.05, seg=10)
        m.cyl(POLY, (0, reach - 0.08, 0), 0.1, 0.035, seg=10)
        m.cyl(GUN, (0, (0.2 + reach) / 2, 0), 0.03, reach - 0.2, seg=5, cap=False)
        for i in range(6):
            a = i * math.pi / 3
            m.cyl(GUN_L, (math.cos(a) * 0.065, (0.2 + reach) / 2, math.sin(a) * 0.065), 0.022, reach - 0.2, seg=5)
    # carry handle and rear grip
    m.box(POLY, (0, 0.19, -0.04), (0.04, 0.035, 0.22))
    for z in (0.05, -0.13):
        m.box(POLY, (0, 0.15, z), (0.035, 0.08, 0.035))
    m.box(POLY, (0, 0.02, (back + 0.1) / 2), (0.06, 0.1, back - 0.1))
    # ammo can and belt
    m.box(can, (0.12, -0.1, -0.02), (0.1, 0.16, 0.2), 0.012 if fancy else 0)
    for i in range(3):
        m.box(BRASS, (0.13 - i * 0.005, 0.0 + i * 0.03, -0.02), (0.03, 0.022, 0.1))


def w_rocket(m, reach=0.72, back=0.4, fancy=False):
    r = 0.09
    red = M('#C8452E', 0.4, 0.2, tex=METAL)
    yel = M('#E8B020', 0.5, tex=METAL)
    head = 0.2
    t1 = reach - head
    with m.along((0, 0, 0), (0, 0, -1)):
        if m.lod:
            m.lathe(OLIVE, (0, 0, 0), [(0.11, -back), (r, -back + 0.12), (r, t1), (0.095, t1 + 0.06), (0, reach)], seg=6, smooth=80,
                    mats=[POLY, OLIVE, red, red])
            return
        prof = [(0.07, -back + 0.06), (0.1, -back), (0.115, -back), (r, -back + 0.12), (r, t1 - 0.25), (r, t1 - 0.18), (r, t1 - 0.08),
                (0.108, t1 - 0.07), (0.108, t1), (0.07, t1)]
        m.lathe(OLIVE, (0, 0, 0), prof, seg=10, smooth=50, mats=[POLY, POLY, POLY, OLIVE, yel, OLIVE, POLY, POLY, POLY])
        m.lathe(red, (0, 0, 0), [(0.06, t1 - 0.01), (0.09, t1 + 0.05), (0.07, t1 + 0.12), (0, reach)], seg=8, smooth=70)
        m.cyl(GUN_L, (0, 0.0, 0), r + 0.008, 0.04, seg=10, cap=False)
    m.box(POLY, (0, -0.15, -0.08), (0.05, 0.15, 0.065), rot=(-12, 0, 0))
    m.box(POLY, (0, -0.15, -0.32), (0.05, 0.14, 0.06))
    m.box(GUN, (0.0 if not fancy else -0.11, 0.12 if not fancy else 0.07, -0.2), (0.05, 0.08, 0.14))
    m.box(POLY, (0, -0.1, 0.08), (0.1, 0.05, 0.16))


# ------------------------------------------------------------------ soldier

BLUE = M('#2F7BFF', 0.8, tex=CAMO, noise=0.06, grime=0.3)
BLUE_D = M('#1F4596', 0.85, tex=CAMO, noise=0.07, grime=0.3)
HELM = M('#3F8CFF', 0.4, tex=METAL, noise=0.04, wear=0.3)
HELM_D = M('#1A3C8C', 0.5, tex=METAL)
VEST = M('#B8A070', 0.9, tex=FABRIC, noise=0.07, grime=0.4)
VEST_D = M('#8C7650', 0.9, tex=FABRIC, noise=0.08, grime=0.4)
PACK = M('#2A5CC0', 0.9, tex=FABRIC, noise=0.08, grime=0.4)
SKIN_M = M('#E8B48C', 0.6, tex=SKIN)
DARK = M('#2A2E36', 0.7, tex=LEATHER)
WHITE = M('#F2F4F7', 0.5)
BOOT = M('#3B3029', 0.7, tex=LEATHER, noise=0.1)
LENS = M('#FFC860', 0.2, 0.5, emit=0.2)

HIP, SH, NECK = 0.62, 1.02, 1.1


def helmet(m, seg=12, lod=False):
    """Combat helmet centred on the head; rim at y = 0."""
    R = 0.2
    if lod:
        m.lathe(HELM, (0, 0, 0), [(R * 1.08, -0.03), (R, 0.08), (R * 0.65, 0.19), (0, 0.23)], seg=8, smooth=80, scale=(1, 1, 1.08))
        m.box(WHITE, (0, 0.2, 0.02), (0.06, 0.06, 0.26), skip=('-y',))
        return
    prof = [(R * 0.95, -0.04), (R * 1.1, -0.04), (R * 1.1, -0.01), (R * 1.03, 0.01), (R * 1.0, 0.08), (R * 0.88, 0.15), (R * 0.62, 0.205), (R * 0.3, 0.228), (0, 0.232)]
    m.lathe(HELM, (0, 0, 0), prof, seg=seg, smooth=60, scale=(1, 1, 1.08), mats=[HELM_D, HELM_D, HELM_D, HELM, HELM, HELM, HELM, HELM])
    # white stripe following the dome
    pts = [(0, y + 0.004, -r * 1.08) for r, y in prof[4:-1]] + [(0, 0.236, 0)] + [(0, y + 0.004, r * 1.08) for r, y in prof[4:-1][::-1]]
    nrm = [unit((0, p[1] + 0.02, p[2])) for p in pts]
    m.strap(WHITE, pts, 0.07, 0.016, normals=nrm)
    # night-vision mount and side rails
    m.box(DARK, (0, 0.07, -R * 1.1), (0.08, 0.07, 0.04), rot=(10, 0, 0))
    for s in (-1, 1):
        m.box(DARK, (s * R * 1.0, 0.05, 0.0), (0.03, 0.04, 0.16))
        m.box(DARK, (s * R * 0.88, -0.08, 0.01), (0.05, 0.1, 0.1))
    # strobe on the back
    m.box(M('#9AD0FF', 0.3, emit=0.6), (0, 0.05, R * 1.12), (0.06, 0.035, 0.03))


def soldier(name, weapon, lod=False):
    m = Model(name, scale=0.15, lod=lod)
    sg = 5 if lod else 10

    # legs
    for s, b in ((-1, 4), (1, 5)):
        x = s * 0.115
        m.bone(b, (x, HIP, 0))
        if lod:
            m.tube(BLUE_D, [(x, HIP, 0), (x, 0.36, -0.02), (x, 0.1, 0.01)], [0.1, 0.085, 0.075], seg=5, cap=None, cap0='dome')
            m.box(BOOT, (x, 0.065, -0.04), (0.15, 0.13, 0.26), skip=('-y',))
            continue
        m.tube(BLUE_D, [(x, HIP + 0.02, 0), (x, 0.5, -0.01), (x, 0.37, -0.025), (x, 0.26, 0.0), (x, 0.15, 0.01)],
               [(0.1, 0.11), (0.098, 0.105), (0.08, 0.085), (0.082, 0.088), (0.075, 0.08)], seg=sg, cap='dome', cap1=None)
        m.box(BLUE_D.dark(0.85), (x + s * 0.095, 0.5, 0.0), (0.03, 0.11, 0.11))
        # knee pad
        m.tube(DARK, [(x, 0.4, -0.025), (x, 0.35, -0.025)], [(0.086, 0.09)] * 2, seg=sg, cap=None)
        m.soft(VEST_D, (x, 0.37, -0.105), (0.12, 0.13, 0.06), 0.025, seg=1)
        # boot
        m.tube(BOOT, [(x, 0.19, 0.01), (x, 0.08, 0.01)], [(0.08, 0.085), (0.078, 0.085)], seg=sg, cap='flat', cap1=None)
        m.tube(BOOT, [(x, 0.07, 0.09), (x, 0.075, 0.0), (x, 0.06, -0.1), (x, 0.055, -0.16)],
               [(0.07, 0.065), (0.08, 0.075), (0.082, 0.058), (0.065, 0.045)], seg=6, cap='dome', sq=3)
        m.box(DARK, (x, 0.018, -0.035), (0.165, 0.036, 0.3))

    # torso
    m.bone(0, (0, HIP, 0))
    torso = [(0.56, 0.17, 0.12), (0.66, 0.2, 0.135), (0.8, 0.195, 0.135), (0.95, 0.235, 0.15), (1.05, 0.22, 0.135), (1.11, 0.11, 0.1)]
    if lod:
        m.body(BLUE, [torso[0], torso[1], torso[3], torso[4], torso[5]], seg=8, mats=[BLUE_D, BLUE, BLUE], cap='flat', cap1='dome')
        m.body(VEST, [(0.76, 0.225, 0.17), (0.98, 0.25, 0.175), (1.02, 0.2, 0.13)], seg=8, cap=None)
        m.box(PACK, (0, 0.88, 0.24), (0.3, 0.32, 0.16))
        m.box(VEST, (0, 1.07, 0.24), (0.34, 0.1, 0.1))
    else:
        m.body(BLUE, torso, seg=12, mats=[BLUE_D, BLUE, BLUE, BLUE, BLUE])
        # belt
        m.body(DARK, [(0.68, 0.212, 0.147), (0.735, 0.21, 0.147)], seg=12, cap=None)
        m.box(GUN_L, (0, 0.707, -0.15), (0.07, 0.05, 0.02))
        # plate carrier
        m.soft(VEST, (0, 0.89, -0.14), (0.32, 0.28, 0.08), 0.025, seg=1, taper=(0.85, 1))
        m.soft(VEST, (0, 0.9, 0.14), (0.32, 0.28, 0.08), 0.025, seg=1, taper=(0.85, 1))
        m.body(VEST_D, [(0.77, 0.225, 0.165), (0.88, 0.235, 0.17)], seg=12, cap=None)
        for s in (-1, 1):
            m.strap(VEST, [(s * 0.12, 1.0, -0.16), (s * 0.13, 1.1, -0.08), (s * 0.13, 1.115, 0.04), (s * 0.12, 1.02, 0.16)], 0.07, 0.03,
                    normals=[(0, 0.3, -1), (0, 1, -0.5), (0, 1, 0.3), (0, 0.3, 1)])
        for i in (-1, 0, 1):
            m.box(VEST_D, (i * 0.1, 0.82, -0.2), (0.085, 0.12, 0.06))
            m.box(DARK, (i * 0.1, 0.895, -0.2), (0.06, 0.04, 0.035))
        m.box(WHITE, (0.07, 0.97, -0.183), (0.08, 0.035, 0.01))
        # collar
        m.body(BLUE_D, [(1.07, 0.14, 0.125), (1.14, 0.11, 0.105)], seg=8, cap=None)
        # backpack, the side the camera sees most
        m.soft(PACK, (0, 0.88, 0.235), (0.3, 0.32, 0.17), 0.045, seg=2)
        m.soft(PACK.dark(1.2), (0, 1.02, 0.25), (0.31, 0.08, 0.17), 0.025, seg=1)
        m.soft(VEST_D, (0, 0.84, 0.335), (0.2, 0.15, 0.06), 0.02, seg=1)
        for s in (-1, 1):
            m.strap(DARK, [(s * 0.07, 1.065, 0.25), (s * 0.07, 1.04, 0.335), (s * 0.07, 0.95, 0.325), (s * 0.07, 0.91, 0.368), (s * 0.07, 0.77, 0.368)],
                    0.03, 0.012, normals=[(0, 1, 0), (0, 0.5, 1), (0, 0, 1), (0, 0, 1), (0, 0, 1)])
            m.box(GUN_L, (s * 0.07, 0.95, 0.335), (0.045, 0.03, 0.015))
            m.soft(VEST, (s * 0.175, 0.85, 0.24), (0.06, 0.16, 0.11), 0.02, seg=1)
        m.box(WHITE, (0, 0.85, 0.367), (0.08, 0.05, 0.01))
        if weapon == 'minigun':
            m.box(M('#5E6B3A', 0.6, 0.2, tex=METAL), (0, 1.1, 0.25), (0.28, 0.1, 0.13))
        elif weapon == 'rocket':
            m.cyl(OLIVE, (0, 1.11, 0.26), 0.055, 0.36, rot=(0, 0, 90), seg=6)
        else:
            m.tube(VEST, [(-0.17, 1.11, 0.25), (0.17, 1.11, 0.25)], 0.055, seg=6, cap='dome', ref=(0, 1, 0))
            for s in (-1, 1):
                m.cyl(DARK, (s * 0.1, 1.11, 0.25), 0.06, 0.025, rot=(0, 0, 90), seg=6, cap=False)
            m.rod(DARK, (-0.12, 1.05, 0.3), (-0.14, 1.45, 0.33), 0.01, 0.006, seg=3, cap=False)

    # head
    m.bone(1, (0, NECK, 0))
    hc = (0, 1.27, -0.01)
    tilt = (0, 0, 9 if weapon == 'rocket' else 0)
    if lod:
        m.push((0, NECK, 0), tilt); m.push((0, -NECK, 0))
        m.ball(SKIN_M, hc, (0.16, 0.18, 0.16), seg=6, rings=4)
        with m.at((0, 1.33, 0.0)):
            helmet(m, lod=True)
        m.pop(); m.pop()
    else:
        m.tube(SKIN_M, [(0, 1.08, 0), (0, 1.2, -0.01)], 0.07, seg=6, cap=None)
        m.push((0, NECK, 0), tilt); m.push((0, -NECK, 0))
        with m.at(hc):
            m.body(SKIN_M, [(-0.17, 0.07, 0.08, -0.04), (-0.12, 0.12, 0.13, -0.03), (-0.03, 0.155, 0.16, -0.01), (0.06, 0.16, 0.165), (0.13, 0.12, 0.13)],
                   seg=10, cap='dome')
            # goggles and gaiter
            m.band(DARK, [(0, -0.02, -0.005), (0, 0.06, -0.005)], [(0.172, 0.18)] * 2, (20, 160), seg=6, thick=0.015, fixed=(0, 1, 0))
            m.band(LENS, [(0, -0.005, -0.005), (0, 0.045, -0.005)], [(0.178, 0.186)] * 2, (45, 135), seg=4, thick=0, fixed=(0, 1, 0))
            m.band(BLUE_D, [(0, -0.18, -0.03), (0, -0.08, -0.02)], [(0.11, 0.12), (0.158, 0.168)], (0, 180), seg=6, thick=0.01, fixed=(0, 1, 0))
        with m.at((0, 1.33, 0.0)):
            helmet(m)
        m.pop(); m.pop()

    # arms and weapon share bone 6 so recoil moves them together
    if weapon == 'rocket':
        gp, reach, back = (0.305, 1.15, -0.1), 0.72, 0.46
        hr, hl = (0.305, 0.98, -0.18), (0.29, 0.98, -0.42)
        er, el = (0.33, 0.82, -0.02), (-0.02, 0.86, -0.3)
    elif weapon == 'minigun':
        gp, reach, back = (0.17, 0.78, -0.34), 0.5, 0.2
        hr, hl = (0.17, 0.8, -0.17), (0.16, 0.97, -0.38)
        er, el = (0.32, 0.82, 0.0), (-0.12, 0.9, -0.28)
    else:
        gp, reach, back = (0.14, 0.86, -0.3), 0.54, 0.2
        hr, hl = (0.14, 0.78, -0.28), (0.13, 0.84, -0.58)
        er, el = (0.32, 0.82, -0.04), (-0.12, 0.8, -0.3)
    m.bone(2, (-0.25, SH, 0)); m.bone(3, (0.25, SH, 0))
    m.bone(6, (0, SH, 0))
    for s, E, H in ((-1, el, hl), (1, er, hr)):
        S = (s * 0.25, SH, 0)
        if lod:
            m.tube(BLUE, [add(S, (-s * 0.05, 0.01, 0)), S, E, H], [0.08, 0.085, 0.07, 0.065], seg=5, cap='dome', mats=[BLUE, BLUE, BLUE_D])
            continue
        m.tube(BLUE, [S, lerp(S, E, 0.5), E, lerp(E, H, 0.5), lerp(E, H, 0.9)], [0.085, 0.078, 0.068, 0.066, 0.055],
               seg=8, sub=2, cap='round', cap1=None, mats=[BLUE, BLUE, BLUE_D, BLUE_D])
        # shoulder pad
        if not (weapon == 'rocket' and s > 0):
            m.ball(HELM_D, add(S, (s * 0.015, 0.01, 0)), (0.105, 0.09, 0.11), rot=(0, 0, -s * 30), seg=8, rings=6, cut=-0.01)
        m.tube(DARK, [lerp(E, H, 0.8), lerp(E, H, 0.92)], [0.064, 0.062], seg=8, cap=None)
        m.ball(DARK, H, (0.065, 0.07, 0.075), seg=8, rings=5)
    with m.at(gp):
        {'rifle': w_rifle, 'minigun': w_minigun, 'rocket': w_rocket}[weapon](m, reach, back)
    if not lod:
        m.grime(0.35, '#4A4038', 0.35)
    return m


MODELS = []
for _w in ('rifle', 'minigun', 'rocket'):
    MODELS.append(('soldier_' + _w, lambda w=_w: soldier('soldier_' + w, w), (0.4, 10)))
    MODELS.append(('soldier_' + _w + '_lod', lambda w=_w: soldier('soldier_' + w + '_lod', w, True), (0.4, 8)))
