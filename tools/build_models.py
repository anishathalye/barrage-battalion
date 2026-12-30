"""Builds every mesh in the game. Run with Blender's Python:
    blender -b --python tools/build_models.py
or with the bpy module:  python tools/build_models.py
"""
import math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from meshkit import Model, M, hexc, shade, mix, save
import bmesh

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
models = []


def done(m, ao=0.5, rays=12, ground=True, strength=0.75):
    if ao:
        m.bake_ao(ao, rays, strength, ground)
    models.append(m)
    return m


BLUE = M('#2F7BFF', 0.45)
BLUE_D = M('#1F4FB8', 0.6)
BLUE_L = M('#6FA8FF', 0.4)
KHAKI = M('#C2A878', 0.85)
KHAKI_D = M('#8C7650', 0.85)
SKIN = M('#E8B48C', 0.6)
DARK = M('#2A2E36', 0.6)
GUN = M('#3A3F48', 0.35, 0.7)
GUN_L = M('#7C8592', 0.3, 0.8)
WHITE = M('#F2F4F7', 0.5)
BOOT = M('#3B3029', 0.7)

# ------------------------------------------------------------------ weapons (barrel points -Z, origin at grip)


def w_rifle(m, s=1.0, fancy=False):
    body = M('#4C8A3A', 0.4, 0.3) if fancy else GUN
    m.box(body, (0, 0.02, -0.12), (0.09, 0.13, 0.46), 0.015)
    m.box(DARK, (0, 0.0, 0.2), (0.07, 0.12, 0.24), 0.015)
    m.box(KHAKI_D if not fancy else DARK, (0, 0.02, -0.42), (0.08, 0.1, 0.24), 0.015)
    m.cyl(GUN_L, (0, 0.03, -0.64), 0.022, 0.26, rot=(90, 0, 0), seg=6)
    m.box(DARK, (0, -0.12, -0.18), (0.06, 0.2, 0.09), 0.01, rot=(12, 0, 0))
    m.box(DARK, (0, -0.09, 0.0), (0.06, 0.13, 0.07), 0.0, rot=(-15, 0, 0))
    m.box(GUN_L, (0, 0.12, -0.12), (0.05, 0.06, 0.16), 0.01)


def w_minigun(m, fancy=False):
    body = M('#D9A520', 0.35, 0.5) if fancy else M('#59606B', 0.35, 0.7)
    m.cyl(body, (0, 0, -0.05), 0.13, 0.36, rot=(90, 0, 0), seg=10, bevel=0.03)
    m.cyl(DARK, (0, 0, -0.26), 0.11, 0.06, rot=(90, 0, 0), seg=10)
    m.cyl(DARK, (0, 0, -0.66), 0.1, 0.04, rot=(90, 0, 0), seg=10)
    for i in range(6):
        a = i * math.pi / 3
        m.cyl(GUN_L, (math.cos(a) * 0.065, math.sin(a) * 0.065, -0.5), 0.024, 0.5, rot=(90, 0, 0), seg=5)
    m.box(M('#5E6B3A', 0.6), (0.17, -0.06, -0.02), (0.12, 0.2, 0.22), 0.02)
    m.box(DARK, (0, 0.17, -0.05), (0.04, 0.05, 0.24), 0.01)
    m.box(DARK, (0, 0, 0.2), (0.08, 0.1, 0.16), 0.01)


def w_rocket(m, fancy=False):
    body = M('#5F7D3A', 0.5, 0.2)
    m.cyl(body, (0, 0, -0.1), 0.1, 1.0, rot=(90, 0, 0), seg=10)
    m.cyl(DARK, (0, 0, -0.6), 0.125, 0.1, rot=(90, 0, 0), seg=10)
    m.cyl(DARK, (0, 0, 0.42), 0.14, 0.14, r2=0.1, rot=(-90, 0, 0), seg=10)
    m.cyl(M('#E8B020', 0.5), (0, 0, -0.35), 0.106, 0.07, rot=(90, 0, 0), seg=10)
    m.lathe(M('#C8452E', 0.4, 0.2), (0, 0, -0.64), [(0.07, 0), (0.1, 0.06), (0.06, 0.16), (0, 0.24)], rot=(-90, 0, 0), seg=8)
    m.box(DARK, (0, -0.14, -0.15), (0.05, 0.14, 0.07))
    m.box(GUN_L, (-0.13, 0.06, -0.2), (0.06, 0.1, 0.16), 0.01)


# ------------------------------------------------------------------ soldier
# bones: 0 torso, 1 head, 2 arm L, 3 arm R, 4 leg L, 5 leg R, 6 weapon


def soldier(name, weapon, lod=False):
    m = Model(name)
    sg = 6 if lod else 10
    bv = 0 if lod else 0.04
    hip = 0.52
    for side, b in ((-1, 4), (1, 5)):
        x = side * 0.13
        m.bone(b, (x, hip, 0))
        m.limb(BLUE_D, (x, hip, 0), (x, 0.16, 0), 0.115, 0.1, seg=sg - 2 if not lod else 5)
        m.box(BOOT, (x, 0.08, -0.04), (0.2, 0.16, 0.3), bv)
        if not lod:
            m.box(DARK, (x, 0.32, -0.1), (0.13, 0.12, 0.06), 0.02)
    m.bone(0, (0, hip, 0))
    m.box(BLUE, (0, 0.76, 0), (0.5, 0.5, 0.32), bv * 2, seg=1 if lod else 2, taper=(1.12, 1.05))
    m.box(KHAKI, (0, 0.8, 0), (0.54, 0.34, 0.37), bv, taper=(1.05, 1.0))
    m.box(DARK, (0, 0.57, 0), (0.53, 0.08, 0.35), 0)
    # backpack, the side the camera sees most
    m.box(KHAKI_D, (0, 0.82, 0.27), (0.4, 0.4, 0.2), bv * 1.5, seg=1 if lod else 2)
    if not lod:
        m.box(KHAKI, (0, 0.76, 0.38), (0.26, 0.18, 0.06), 0.02)
        m.cyl(M('#6E7A55', 0.9), (0, 1.06, 0.27), 0.08, 0.44, rot=(0, 0, 90), seg=8, bevel=0.02)
        for i in (-1, 0, 1):
            m.box(KHAKI_D, (i * 0.14, 0.72, -0.2), (0.11, 0.13, 0.07), 0.015)
        m.box(BLUE_L, (0.0, 0.95, 0.375), (0.3, 0.05, 0.02))
    # head
    m.bone(1, (0, 1.02, 0))
    m.ball(SKIN, (0, 1.2, -0.01), (0.2, 0.21, 0.2), seg=sg, rings=4 if lod else 7)
    if not lod:
        m.box(DARK, (0, 1.22, -0.18), (0.26, 0.07, 0.06), 0.02)
        m.box(M('#FFC860', 0.2, 0.5), (0, 1.225, -0.205), (0.2, 0.04, 0.02))
    m.lathe(BLUE, (0, 1.25, 0.01), [(0.27, -0.03), (0.285, 0.0), (0.26, 0.05), (0.25, 0.14), (0.19, 0.24), (0.09, 0.29), (0, 0.3)],
            seg=8 if lod else 14, smooth=70)
    m.box(WHITE, (0, 1.535, 0.01), (0.07, 0.04, 0.3), 0 if lod else 0.015)
    if not lod:
        m.box(WHITE, (0, 1.47, 0.2), (0.07, 0.04, 0.16), rot=(50, 0, 0))
        m.box(WHITE, (0, 1.47, -0.18), (0.07, 0.04, 0.16), rot=(-50, 0, 0))
        m.box(DARK, (0, 1.36, -0.26), (0.1, 0.08, 0.05), 0.01)
    # arms and weapon share bone 6 so recoil moves them together
    sh = 0.93
    if weapon == 'rocket':
        gp = (0.3, 1.08, 0.0)
        hr, hl = (0.3, 0.94, -0.15), (0.2, 0.98, -0.38)
    elif weapon == 'minigun':
        gp = (0.2, 0.72, -0.3)
        hr, hl = (0.22, 0.72, -0.12), (0.16, 0.88, -0.36)
    else:
        gp = (0.14, 0.84, -0.3)
        hr, hl = (0.14, 0.76, -0.3), (0.1, 0.82, -0.62)
    m.bone(2, (-0.3, sh, 0)); m.bone(3, (0.3, sh, 0))
    m.bone(6, (0, sh, 0))
    for side, h in ((-1, hl), (1, hr)):
        s = (side * 0.31, sh, 0)
        e = (side * 0.36, 0.74, -0.12) if not (weapon == 'rocket' and side > 0) else (0.42, 0.8, -0.05)
        m.ball(BLUE, s, 0.13, seg=sg - 2 if not lod else 5, rings=4 if lod else 5)
        m.limb(BLUE, s, e, 0.1, 0.09, seg=6 if not lod else 4, round_=not lod)
        m.limb(BLUE_D, e, h, 0.09, 0.08, seg=6 if not lod else 4, round_=not lod)
        m.ball(DARK, h, 0.09, seg=6, rings=4)
    m.push(gp, scale=1.25)
    {'rifle': w_rifle, 'minigun': w_minigun, 'rocket': w_rocket}[weapon](m)
    m.pop()
    return done(m, 0.45, 10)


# ------------------------------------------------------------------ zombies


def zombie(name, kind, variant=0, lod=False):
    m = Model(name)
    rnd = random.Random(variant * 7 + len(kind))
    shirts = ['#C8402E', '#B5532F', '#A8323A', '#C9603A']
    pants = ['#5A3A36', '#4A4048', '#6B4A3A', '#553030']
    skins = ['#B9A58E', '#A8A48C', '#C2A090', '#9FA088']
    shirt = M(shirts[variant % 4], 0.9)
    shirt_d = M(shade(shirt.c, 0.7), 0.9)
    pant = M(pants[variant % 4], 0.9)
    skin = M(skins[variant % 4], 0.75)
    eye = M('#FFD23A', 0.3, emit=1.0)
    sg = 5 if lod else 8
    rg = 4 if lod else 5
    bv = 0 if lod else 0.04

    if kind == 'sprinter':
        hip, tw, th, td, lean, hr = 0.6, 0.36, 0.5, 0.24, -28, 0.19
        shirt = M('#E0562A', 0.85); shirt_d = M('#9A3420', 0.9); pant = M('#3E3A44', 0.9)
    elif kind == 'bloater':
        hip, tw, th, td, lean, hr = 0.42, 0.8, 0.7, 0.7, -6, 0.2
        shirt = M('#8E3B2E', 0.9); shirt_d = M('#6A2A24', 0.9); skin = M('#C9A07A', 0.55)
    else:
        hip, tw, th, td, lean, hr = 0.5, 0.46, 0.5, 0.3, -16, 0.21

    lw = 0.17 if kind == 'bloater' else 0.1
    for side, b in ((-1, 4), (1, 5)):
        x = side * tw * 0.27
        m.bone(b, (x, hip, 0))
        m.limb(pant, (x, hip, 0), (x, 0.12, 0), lw * 1.1, lw * 0.9, seg=sg)
        m.box(M('#2E2624', 0.9), (x, 0.07, -0.05), (lw * 1.8, 0.14, lw * 2.8), bv * 0.7)

    m.bone(0, (0, hip, 0))
    m.push((0, hip, 0), (lean, 0, 0))
    if kind == 'bloater':
        m.ball(skin, (0, 0.36, -0.08), (0.5, 0.48, 0.48), seg=12, rings=8)
        m.lathe(shirt, (0, 0.0, -0.04), [(0.4, -0.05), (0.47, 0.1), (0.5, 0.22)], seg=12, smooth=70)
        m.ball(shirt, (0, 0.62, 0.06), (0.46, 0.3, 0.4), seg=12, rings=6)
        glow = M('#FFB020', 0.4, emit=0.9)
        for i in range(9):
            a = i * 2.4
            y = 0.25 + (i % 4) * 0.13
            rr = 0.47 if y < 0.6 else 0.4
            m.ball(glow, (math.cos(a) * rr, y, -0.06 + math.sin(a) * rr), 0.07 + (i % 3) * 0.025, seg=6, rings=4)
        m.torus(DARK, (0, 0.2, -0.04), 0.49, 0.04, seg=14, sides=4)
    else:
        m.box(shirt, (0, th / 2, 0), (tw, th, td), bv * 1.5, seg=1 if lod else 2, taper=(1.15, 1.05))
        if not lod:
            # torn hem and exposed patches
            for i in range(4):
                x = -tw / 2 + tw * (i + 0.5) / 4
                m.prism(shirt_d, (x, -0.02, 0), [(-0.06, 0.04), (0.06, 0.04), (0.0, -0.1 - rnd.random() * 0.06)], td * 0.9)
            m.box(skin, (0.08 * (1 if variant % 2 else -1), th * 0.55, td / 2), (0.14, 0.1, 0.03), rot=(0, 0, 20))
            m.box(shirt_d, (0, th * 0.95, 0), (tw * 0.8, 0.08, td * 1.08), 0.02)
            if kind == 'sprinter':
                m.box(M('#F0E0C0', 0.8), (0, th * 0.6, 0), (tw * 1.12, 0.07, td * 1.1))
            elif variant % 2 == 0:
                m.box(M('#4A3A30', 0.9), (0, th * 0.5, 0), (0.08, th * 1.15, td * 1.12), rot=(0, 0, 35))
    m.pop()

    # positions after lean
    la = math.radians(lean)
    def L(x, y, z):
        return (x, hip + y * math.cos(la) - z * math.sin(la), y * math.sin(la) + z * math.cos(la))

    neck = L(0, th, 0)
    m.bone(1, neck)
    hc = (0.03 if variant % 2 else -0.02, neck[1] + hr * 0.85, neck[2] - 0.05)
    m.push(hc, (0, 0, 10 if variant % 2 else -8))
    m.ball(skin, (0, 0, 0), (hr, hr * 1.05, hr), seg=sg + 2, rings=rg + 1)
    m.box(skin, (0, -hr * 0.7, -hr * 0.35), (hr * 1.1, hr * 0.5, hr * 1.0), bv * 0.6)
    if not lod:
        m.box(M('#3A1A18', 0.9), (0, -hr * 0.5, -hr * 0.88), (hr * 0.8, hr * 0.28, 0.05))
        for s in (-1, 1):
            m.ball(M('#2A2020', 0.9), (s * hr * 0.4, hr * 0.1, -hr * 0.82), hr * 0.26, seg=6, rings=4)
            m.ball(eye, (s * hr * 0.4, hr * 0.1, -hr * 0.98), hr * 0.15, seg=5, rings=3)
        hair = M(['#3A2A22', '#5A5048', '#2A2A2A', '#7A4A2A'][variant % 4], 0.9)
        if kind == 'sprinter':
            for i in range(4):
                m.prism(M('#F2E6D0', 0.8), (0, hr * 0.8, -0.1 + i * 0.08), [(-0.04, 0), (0.04, 0), (0.06, 0.16)], 0.05, rot=(0, 90, 0))
        elif kind == 'shambler':
            if variant % 4 == 0:
                m.lathe(M('#D8A020', 0.5), (0, hr * 0.3, 0), [(hr * 1.3, 0), (hr * 1.3, 0.03), (hr * 1.05, 0.04), (hr * 0.9, hr * 0.6), (0, hr * 0.95)], seg=10)
            elif variant % 4 != 3:
                m.ball(hair, (0, hr * 0.25, 0.03), (hr * 1.06, hr * 0.95, hr * 1.06), seg=8, rings=6, cut=0.0)
    else:
        m.box(eye, (0, 0.02, -hr * 0.95), (hr * 1.1, 0.06, 0.04))
    m.pop()

    for side, b in ((-1, 2), (1, 3)):
        s = L(side * (tw / 2 + 0.06), th * 0.85, 0)
        m.bone(b, s)
        ar = 0.14 if kind == 'bloater' else (0.075 if kind == 'sprinter' else 0.09)
        if kind == 'bloater':
            e = (s[0] + side * 0.15, s[1] - 0.25, s[2] - 0.1); h = (e[0] + side * 0.02, e[1] - 0.15, e[2] - 0.25)
        elif kind == 'sprinter':
            e = (s[0] + side * 0.08, s[1] - 0.22, s[2] + 0.18); h = (e[0], e[1] - 0.05, e[2] + 0.25)
        else:
            reach = 0.5 if (side > 0 or variant % 2 == 0) else 0.4
            e = (s[0] + side * 0.05, s[1] - 0.05, s[2] - reach * 0.5); h = (e[0] - side * 0.03, e[1] + 0.02 - (0.12 if side < 0 else 0), s[2] - reach)
        m.limb(shirt, s, e, ar * 1.15, ar, seg=sg)
        m.limb(skin, e, h, ar * 0.9, ar * 0.8, seg=sg)
        m.ball(skin, h, ar * 1.25, seg=6, rings=4)
    return done(m, 0.45, 8)


# ------------------------------------------------------------------ boss: the Wrecker
# Built ~6.5 units tall, facing -Z. Bone 3 is the crane arm (on the model's right, +X).
# When the boss faces the camera (+Z in world) it is rotated 180, so model -X appears on screen right.
# The sim puts the arm at +X on screen, so the crane arm is modelled on model -X.


def boss(name, variant):
    m = Model(name)
    skin = M('#B98A78' if variant == 0 else '#A89A86', 0.6)
    skin_d = M(shade(skin.c, 0.8), 0.65)
    vest = M('#E07A1E' if variant == 0 else '#C9A227', 0.7)
    vest_d = M(shade(vest.c, 0.7), 0.8)
    refl = M('#E6E6D8', 0.3, 0.3)
    jeans = M('#4B4F5C' if variant == 0 else '#5C5048', 0.9)
    hat = M('#F0B81E' if variant == 0 else '#E8E4DA', 0.35)
    steel = M('#D9A21B', 0.45, 0.4)
    iron = M('#4A4E55', 0.4, 0.7)
    hip = 2.3
    for side, b in ((-1, 4), (1, 5)):
        x = side * 0.85
        m.bone(b, (x, hip, 0))
        m.limb(jeans, (x, hip, 0), (x * 1.1, 1.3, -0.1), 0.72, 0.6, seg=12)
        m.limb(jeans, (x * 1.1, 1.3, -0.1), (x * 1.15, 0.5, 0), 0.6, 0.52, seg=12)
        m.box(BOOT, (x * 1.15, 0.3, -0.25), (1.15, 0.6, 1.7), 0.18, seg=2)
        m.box(iron, (x * 1.15, 0.28, -1.0), (1.0, 0.4, 0.4), 0.12)
    m.bone(0, (0, hip, 0))
    m.ball(jeans, (0, 2.5, 0), (1.5, 0.8, 1.05), seg=14, rings=8)
    m.ball(skin, (0, 3.5, -0.15), (1.75, 1.5, 1.35), seg=18, rings=12)
    m.ball(skin, (0, 4.6, 0.05), (2.2, 1.35, 1.4), seg=18, rings=12)
    m.ball(skin, (0, 5.3, 0.35), (1.5, 0.8, 1.0), seg=14, rings=8)
    for s in (-1, 1):
        m.ball(skin, (s * 0.85, 4.75, -0.95), (0.85, 0.6, 0.5), seg=12, rings=8)
    # open hi-vis vest
    for s in (-1, 1):
        m.push((0, 0, 0), scale=(s, 1, 1))
        m.lathe(vest, (0, 0, 0.02), [(1.72, 2.9), (1.86, 3.5), (2.05, 4.2), (2.28, 4.7), (2.05, 5.3), (1.4, 5.85)],
                rot=(0, 55, 0), arc=148, seg=12, scale=(1, 1, 0.72), smooth=70)
        m.lathe(refl, (0, 0, 0.02), [(1.93, 3.6), (1.99, 3.85)], rot=(0, 55, 0), arc=148, seg=12, scale=(1, 1, 0.73))
        m.lathe(refl, (0, 0, 0.02), [(2.2, 4.4), (2.3, 4.62)], rot=(0, 55, 0), arc=148, seg=12, scale=(1, 1, 0.73))
        m.pop()
    m.torus(M('#3A2C22', 0.7), (0, 2.85, -0.05), 1.62, 0.2, seg=20, sides=6, scale=(1, 1, 0.74))
    m.box(steel, (0, 2.85, -1.32), (0.7, 0.5, 0.2), 0.06)
    for s in (-1, 1):
        m.box(M('#6B4A2E', 0.8), (s * 1.3, 2.6, -0.85), (0.5, 0.6, 0.4), 0.08, rot=(0, s * -40, 0))
    # head
    m.bone(1, (0, 5.6, -0.5))
    m.push((0, 6.05, -0.75))
    m.ball(skin, (0, 0, 0), (0.72, 0.75, 0.72), seg=14, rings=10)
    m.box(skin_d, (0, -0.5, -0.25), (1.15, 0.55, 0.9), 0.18, seg=2)
    m.box(M('#2A1210', 0.9), (0, -0.36, -0.7), (0.7, 0.18, 0.1))
    for i in range(5):
        m.box(WHITE, (-0.26 + i * 0.13, -0.33 + (i % 2) * -0.08, -0.75), (0.09, 0.12, 0.05))
    m.box(skin_d, (0, 0.2, -0.62), (1.0, 0.2, 0.3), 0.08)
    for s in (-1, 1):
        m.ball(M('#FF4A1A', 0.3, emit=1.0), (s * 0.27, 0.05, -0.66), (0.13, 0.09, 0.08), seg=8, rings=5)
    m.lathe(hat, (0, 0.32, 0), [(1.0, -0.04), (1.02, 0.03), (0.82, 0.08), (0.8, 0.35), (0.62, 0.65), (0.3, 0.8), (0, 0.83)],
            seg=18, scale=(1, 1, 1.12), smooth=70)
    m.box(hat, (0, 1.08, 0), (0.2, 0.2, 1.3), 0.08)
    m.cyl(M('#FFF2C0', 0.2, emit=1.0), (0, 0.7, -0.86), 0.16, 0.12, rot=(90, 0, 0), seg=10)
    m.pop()
    # flesh arm on model +X
    s = (2.15, 4.9, 0)
    m.bone(2, s)
    m.ball(skin, s, 0.95, seg=14, rings=10)
    m.limb(skin, s, (2.75, 3.6, -0.3), 0.75, 0.62, seg=12)
    m.limb(skin, (2.75, 3.6, -0.3), (2.7, 2.5, -1.0), 0.65, 0.6, seg=12)
    m.ball(M('#7A5A3A', 0.8), (2.7, 2.2, -1.2), (0.75, 0.7, 0.75), seg=12, rings=8)
    m.torus(iron, (2.72, 2.85, -0.8), 0.62, 0.12, rot=(-30, 0, 0), seg=12)
    # crane arm on model -X
    s = (-2.15, 4.9, 0)
    m.bone(3, s)
    m.ball(iron, s, 0.9, seg=12, rings=8)
    m.box(steel, (-2.4, 5.5, 0), (1.5, 0.6, 1.7), 0.15, seg=2, rot=(0, 0, 15))
    for i in range(4):
        m.box(DARK, (-2.0 - i * 0.3 + 0.15, 5.5 - i * 0.08 + 0.05, -0.86), (0.14, 0.5, 0.05), rot=(0, 0, 30))
    e = (-2.9, 3.7, -0.4)
    h = (-2.9, 2.3, -1.6)
    for (a, b) in ((s, e), (e, h)):
        for ox, oz in ((-0.3, -0.3), (0.3, -0.3), (-0.3, 0.3), (0.3, 0.3)):
            m.beam(steel, (a[0] + ox, a[1], a[2] + oz), (b[0] + ox, b[1], b[2] + oz), 0.16)
        for k in range(4):
            t0, t1 = k / 4, (k + 1) / 4
            p0 = [a[i] + (b[i] - a[i]) * t0 for i in range(3)]
            p1 = [a[i] + (b[i] - a[i]) * t1 for i in range(3)]
            sg = 0.3 if k % 2 else -0.3
            m.beam(steel, (p0[0] - sg, p0[1], p0[2] - 0.3), (p1[0] + sg, p1[1], p1[2] - 0.3), 0.09)
            m.beam(steel, (p0[0] - 0.3, p0[1], p0[2] - sg), (p1[0] - 0.3, p1[1], p1[2] + sg), 0.09)
            m.beam(steel, (p0[0] + 0.3, p0[1], p0[2] + sg), (p1[0] + 0.3, p1[1], p1[2] - sg), 0.09)
    m.cyl(iron, e, 0.55, 1.0, rot=(0, 0, 90), seg=12, bevel=0.08)
    m.cyl(M('#FFB020', 0.3, emit=1.0), (e[0], e[1], e[2] - 0.5), 0.25, 0.2, rot=(90, 0, 0), seg=10)
    m.limb(GUN_L, (-2.3, 5.0, -0.7), (-2.8, 3.9, -0.9), 0.12, 0.12, seg=8)
    # wrecking ball
    m.limb(iron, h, (h[0], h[1] - 0.5, h[2]), 0.12, 0.12, seg=6, round_=False)
    m.ball(M('#3C3F45', 0.45, 0.8), (h[0], h[1] - 1.2, h[2]), 1.0, seg=16, rings=10)
    m.torus(steel, (h[0], h[1] - 1.2, h[2]), 0.98, 0.1, seg=18)
    m.cyl(steel, (h[0], h[1] - 0.25, h[2]), 0.35, 0.3, seg=10)
    # shoulder stump stays with the torso
    m.bone(0)
    m.cyl(iron, (-2.0, 4.9, 0), 0.6, 0.6, rot=(0, 0, 90), seg=10)
    return done(m, 2.0, 12)


# ------------------------------------------------------------------ props


def drum(name, color, band, bomb=False):
    m = Model(name)
    body = M(color, 0.4, 0.45)
    rim = M(shade(hexc(color), 0.7), 0.4, 0.6)
    R, H = 1.0, 2.1
    prof = [(0.94, 0), (1.0, 0.05), (1.0, 0.12), (0.97, 0.15), (0.97, 0.62), (1.02, 0.68), (0.97, 0.74),
            (0.97, 1.36), (1.02, 1.42), (0.97, 1.48), (0.97, 1.95), (1.0, 1.98), (1.0, 2.08), (0.95, 2.1), (0.92, 2.02), (0, 2.02)]
    m.lathe(body, (0, 0, 0), prof, seg=24, smooth=50)
    m.cyl(M(band, 0.5, 0.2), (0, 1.05, 0), 0.985, 0.56, seg=24)
    m.cyl(rim, (0.45, 2.05, 0.3), 0.13, 0.08, seg=8)
    m.cyl(rim, (-0.5, 2.04, -0.2), 0.08, 0.06, seg=8)
    # dents and scuffs
    rnd = random.Random(len(name))
    for i in range(7):
        a = rnd.uniform(0, 6.28); y = rnd.choice([0.38, 1.7]) + rnd.uniform(-0.1, 0.1)
        m.box(M('#6A4A38', 0.9), (math.cos(a) * 0.965, y, math.sin(a) * 0.965), (0.03, rnd.uniform(0.08, 0.2), rnd.uniform(0.15, 0.4)),
              rot=(0, -math.degrees(a), 0))
    if bomb:
        for i in range(12):
            a = i * 30
            m.push(rot=(0, a, 0))
            m.box(DARK, (0, 1.05, 0.99), (0.2, 0.5, 0.03), rot=(0, 0, 30))
            m.pop()
        m.cyl(DARK, (0, 2.15, 0), 0.3, 0.25, seg=10)
        m.ball(M('#FF5020', 0.3, emit=1.0), (0, 2.4, 0), 0.25, seg=10, rings=6)
        for i in range(6):
            m.push(rot=(0, i * 60, 0))
            m.cyl(M('#B02A20', 0.6), (0, 1.7, 1.02), 0.1, 0.5, seg=6)
            m.pop()
    return done(m, 0.8, 10)


def tire():
    m = Model('tire')
    rub = M('#2B2C30', 0.85)
    rub2 = M('#3A3B40', 0.8)
    prof = [(0.55, 0.02), (0.85, 0.0), (0.98, 0.08), (1.0, 0.2), (1.0, 0.32), (0.98, 0.44), (0.85, 0.52), (0.55, 0.5), (0.5, 0.26), (0.55, 0.02)]
    m.lathe(rub, (0, 0, 0), prof, seg=22, smooth=60, cap=False)
    for i in range(22):
        m.push(rot=(0, i * 360 / 22, 0))
        m.box(rub2, (1.0, 0.26, 0), (0.06, 0.3, 0.13), rot=(25, 0, 0))
        m.pop()
    m.torus(M('#55565C', 0.7), (0, 0.52, 0), 0.72, 0.025, seg=22, sides=4)
    return done(m, 0.5, 8, ground=False)


def gate_post():
    m = Model('gatepost')
    steel = M('#8A929E', 0.35, 0.8)
    m.box(M('#3A3F48', 0.5, 0.5), (0, 0.15, 0), (0.6, 0.3, 0.8), 0.06)
    m.box(steel, (0, 1.6, 0), (0.26, 3.0, 0.34), 0.05)
    m.box(M('#FFFFFF', 0.3, emit=1.0, tint=1), (0, 1.65, 0.18), (0.1, 2.6, 0.04))
    m.box(M('#3A3F48', 0.5, 0.5), (0, 3.15, 0), (0.4, 0.25, 0.46), 0.06)
    m.ball(M('#FFFFFF', 0.3, emit=1.0, tint=1), (0, 3.35, 0), 0.14, seg=8, rings=5)
    m.box(M('#E8B020', 0.6), (0, 0.17, 0.41), (0.5, 0.1, 0.02))
    return done(m, 0.5, 8)


def rewards():
    for nm, fn, sc in (('rw_rifle', lambda m: w_rifle(m, fancy=True), 2.0), ('rw_minigun', lambda m: w_minigun(m, True), 1.9),
                       ('rw_rocket', lambda m: w_rocket(m, True), 1.6)):
        m = Model(nm)
        m.push((0, 0, 0), (0, 90, 0), sc)
        m.push((0, 0, 0.2), (18, 0, 0))
        fn(m)
        m.pop(); m.pop()
        done(m, 0.4, 8, ground=False)
    # ammo crate for damage
    m = Model('rw_damage')
    gold = M('#F2B632', 0.25, 0.9)
    brass = M('#D08A2A', 0.3, 0.9)
    for i, (x, s) in enumerate(((-0.42, 0.85), (0, 1.1), (0.42, 0.85))):
        m.push((x, -0.6, 0), scale=s)
        m.lathe(brass, (0, 0, 0), [(0.2, 0), (0.2, 0.08), (0.17, 0.1), (0.19, 0.14), (0.19, 0.7), (0.14, 0.82)], seg=12)
        m.lathe(M('#FF7A3A', 0.3, 0.6, emit=0.3), (0, 0.82, 0), [(0.14, 0), (0.13, 0.15), (0.07, 0.35), (0, 0.45)], seg=12, smooth=70)
        m.pop()
    done(m, 0.4, 8, ground=False)
    m = Model('rw_firerate')
    bolt = [(0.15, 0.8), (-0.45, -0.1), (-0.05, -0.1), (-0.2, -0.8), (0.45, 0.15), (0.05, 0.15), (0.3, 0.8)]
    m.prism(M('#FFD23A', 0.3, 0.3, emit=0.5), (0, 0, 0), bolt, 0.25, bevel=0.04)
    done(m, 0)
    m = Model('rw_troops')
    m.lathe(BLUE, (0, -0.1, 0), [(0.62, -0.06), (0.65, 0.0), (0.58, 0.1), (0.56, 0.32), (0.42, 0.55), (0.2, 0.66), (0, 0.68)], seg=16, smooth=70)
    m.box(WHITE, (0, 0.56, 0), (0.14, 0.08, 0.7), 0.03)
    m.prism(M('#7CFF4F', 0.4, emit=0.6), (0, -0.45, 0), [(-0.1, -0.3), (0.1, -0.3), (0.1, -0.1), (0.3, -0.1), (0.3, 0.1), (0.1, 0.1), (0.1, 0.3),
                                                         (-0.1, 0.3), (-0.1, 0.1), (-0.3, 0.1), (-0.3, -0.1), (-0.1, -0.1)], 0.15)
    done(m, 0.4, 8, ground=False)
    m = Model('rocket_proj')
    m.cyl(M('#D8D8D0', 0.5), (0, 0, 0), 0.09, 0.5, rot=(90, 0, 0), seg=6)
    m.lathe(M('#E04A2A', 0.4), (0, 0, -0.25), [(0.09, 0), (0, 0.22)], rot=(-90, 0, 0), seg=6)
    m.box(DARK, (0, 0, 0.2), (0.36, 0.03, 0.14)); m.box(DARK, (0, 0, 0.2), (0.03, 0.36, 0.14))
    done(m, 0)


def debris():
    m = Model('shard')
    m.prism(M('#FFFFFF', 0.5, 0.4, tint=1), (0, 0, 0), [(-0.2, -0.15), (0.15, -0.2), (0.22, 0.1), (-0.05, 0.2)], 0.05)
    done(m, 0)
    m = Model('chunk')
    m.box(M('#FFFFFF', 0.9, tint=1), (0, 0, 0), (0.3, 0.22, 0.26), 0.05, taper=(0.7, 0.8))
    done(m, 0)
    m = Model('casing')
    m.cyl(M('#E0A83A', 0.3, 1.0), (0, 0, 0), 0.025, 0.1, seg=5)
    done(m, 0)


# ------------------------------------------------------------------ bridge

CONC = M('#B9B4AA', 0.9)
CONC_D = M('#8F8B84', 0.9)
STEEL = M('#7D8C99', 0.5, 0.5)      # muted slate so gameplay colours stay clear
STEEL_D = M('#5C6A77', 0.55, 0.5)
STEEL_L = M('#A3AFB8', 0.5, 0.5)


def bridge_segment():
    """20 m of deck edge. Road surface itself is drawn by the road shader. Spans z in [-20, 0]."""
    m = Model('bridge')
    L = 20
    for s in (-1, 1):
        m.push(scale=(s, 1, 1))
        # curb and walkway
        m.box(CONC, (5.75, 0.1, -L / 2), (0.5, 0.3, L))
        m.box(CONC_D, (7.0, 0.12, -L / 2), (2.0, 0.34, L))
        # jersey barrier
        for i in range(5):
            z = -2 - i * 4
            m.prism(CONC, (6.25, 0.25, z), [(-0.35, 0), (0.35, 0), (0.3, 0.25), (0.14, 0.5), (0.12, 1.0), (-0.12, 1.0), (-0.14, 0.5), (-0.3, 0.25)], 3.9, bevel=0.03)
            m.box(M('#D9B44A', 0.6), (6.1, 1.0, z), (0.04, 0.12, 0.5))
        # railing
        m.box(STEEL_L, (7.9, 1.5, -L / 2), (0.12, 0.12, L))
        m.box(STEEL, (7.9, 1.0, -L / 2), (0.08, 0.08, L))
        for i in range(10):
            m.box(STEEL, (7.9, 0.9, -1 - i * 2), (0.1, 1.3, 0.1))
        # deck fascia and girder
        m.box(CONC_D, (8.1, -0.6, -L / 2), (0.4, 1.8, L))
        m.box(STEEL_D, (8.0, -2.2, -L / 2), (0.5, 1.4, L))
        for i in range(5):
            m.beam(STEEL_D, (8.3, -1.6, -i * 4), (8.3, -4.0, -i * 4 - 2), 0.3)
            m.beam(STEEL_D, (8.3, -4.0, -i * 4 - 2), (8.3, -1.6, -i * 4 - 4), 0.3)
        m.box(STEEL_D, (8.3, -4.0, -L / 2), (0.4, 0.4, L))
        # lamp post
        m.cyl(STEEL_D, (7.4, 3.5, -10), 0.13, 6.6, r2=0.09, seg=8)
        m.beam(STEEL_D, (7.4, 6.7, -10), (6.0, 7.2, -10), 0.12)
        m.box(STEEL_D, (5.7, 7.2, -10), (0.9, 0.18, 0.4), 0.05)
        m.box(M('#FFF4DC', 0.3, emit=0.6), (5.7, 7.1, -10), (0.7, 0.05, 0.3))
        m.box(CONC, (7.4, 0.45, -10), (0.5, 0.4, 0.5), 0.05)
        m.pop()
    m.box(CONC_D, (0, -0.8, -L / 2), (16, 1.5, L))
    return done(m, 1.5, 8, ground=False, strength=0.6)


def tower():
    m = Model('tower')
    for s in (-1, 1):
        x = s * 11
        m.box(CONC_D, (x, -16, 0), (7, 10, 10), 0.4)
        m.box(STEEL, (x, 22, 0), (3.2, 68, 4.0), 0.2, taper=(0.75, 0.8))
        for k in (-0.8, 0.8):
            m.box(STEEL_D, (x + k, 22, 2.0), (0.3, 66, 0.3))
            m.box(STEEL_D, (x + k, 22, -2.0), (0.3, 66, 0.3))
        m.box(STEEL_L, (x, 57, 0), (3.0, 2.5, 3.8), 0.3)
        m.box(STEEL, (x, 59.5, 0), (2.0, 2.5, 2.6), 0.3)
        m.ball(M('#FF6040', 0.3, emit=1.0), (x, 61.2, 0), 0.5)
    for y, h in ((-6, 4), (30, 3.5), (44, 3), (54, 3)):
        m.box(STEEL, (0, y, 0), (22, h, 2.4), 0.2)
        m.box(STEEL_D, (0, y, 1.25), (18, h * 0.4, 0.2))
    for y0, y1 in ((32, 42.5), (45.5, 52.5)):
        m.beam(STEEL_D, (-10, y0, 0), (10, y1, 0), 0.9)
        m.beam(STEEL_D, (10, y0, 0), (-10, y1, 0), 0.9)
    return done(m, 0)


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
        for i in range(N):
            t0, t1 = i / N, (i + 1) / N
            m.limb(STEEL_D, (x, y(t0), -span / 2 + t0 * span), (x, y(t1), -span / 2 + t1 * span), 0.45, 0.45, seg=6, round_=False)
            if i % 1 == 0 and i > 0:
                z = -span / 2 + t0 * span
                m.box(STEEL_L, (x, y(t0) / 2 - 0.5, z), (0.14, y(t0) + 1, 0.14))
                m.box(STEEL_D, (x - s * 1.4, -1.0, z), (3.0, 0.6, 0.6))
    return done(m, 0)


def car(name, color, kind=0):
    m = Model(name)
    paint = M(color, 0.35, 0.4)
    glass = M('#2C3640', 0.15, 0.6)
    if kind == 0:
        m.box(paint, (0, 0.7, 0), (1.9, 0.65, 4.2), 0.18, seg=2)
        m.box(glass, (0, 1.25, 0.2), (1.7, 0.6, 2.3), 0.1, taper=(0.85, 0.7))
        m.box(paint, (0, 1.56, 0.2), (1.45, 0.1, 1.55), 0.04)
    else:
        m.box(paint, (0, 0.9, 0), (2.0, 1.0, 4.6), 0.15, seg=2)
        m.box(paint, (0, 1.75, 0.6), (1.95, 0.9, 3.2), 0.15)
        m.box(glass, (0, 1.7, -1.25), (1.8, 0.7, 0.8), 0.08, taper=(0.95, 0.6))
    m.box(DARK, (0, 0.45, -2.15 - kind * 0.2), (1.9, 0.25, 0.2), 0.05)
    m.box(DARK, (0, 0.45, 2.15 + kind * 0.2), (1.9, 0.25, 0.2), 0.05)
    for s in (-1, 1):
        m.box(M('#F4EEDC', 0.2), (s * 0.65, 0.8, -2.1 - kind * 0.3), (0.4, 0.18, 0.06))
        m.box(M('#8A2A22', 0.3), (s * 0.65, 0.85, 2.1 + kind * 0.3), (0.4, 0.16, 0.06))
        for z in (-1.3, 1.3):
            m.cyl(M('#222326', 0.9), (s * 0.92, 0.38, z), 0.38, 0.3, rot=(0, 0, 90), seg=12)
            m.cyl(GUN_L, (s * 1.08, 0.38, z), 0.2, 0.02, rot=(0, 0, 90), seg=8)
    return done(m, 1.0, 8)


def clutter():
    m = Model('cone')
    m.box(DARK, (0, 0.03, 0), (0.45, 0.06, 0.45))
    m.cyl(M('#E07A2A', 0.6), (0, 0.4, 0), 0.17, 0.7, r2=0.04, seg=10)
    m.cyl(WHITE, (0, 0.45, 0), 0.125, 0.14, r2=0.1, seg=10)
    done(m, 0.3, 6)
    m = Model('crate')
    wood = M('#9C7B55', 0.9); wd = M('#7A5E40', 0.9)
    m.box(wood, (0, 0.5, 0), (1, 1, 1), 0.03)
    for y in (0.08, 0.92):
        m.box(wd, (0, y, 0), (1.04, 0.14, 1.04))
    for x in (-0.46, 0.46):
        for z in (-0.46, 0.46):
            m.box(wd, (x, 0.5, z), (0.13, 1.0, 0.13))
    done(m, 0.6, 8)
    m = Model('sandbags')
    bag = M('#A89A78', 0.95)
    for r in range(3):
        for i in range(4 - (r % 2)):
            m.ball(M(shade(bag.c, 0.9 + 0.1 * ((i + r) % 3)), 0.95), (-1.0 + i * 0.66 + (r % 2) * 0.33, 0.16 + r * 0.27, 0), (0.38, 0.17, 0.26), seg=8, rings=5)
    done(m, 0.5, 8)
    m = Model('sign')
    m.box(STEEL_D, (0, 1.5, 0), (0.12, 3, 0.12))
    m.box(M('#3F6B55', 0.5), (0, 3.0, 0), (1.8, 1.0, 0.08), 0.03)
    m.box(WHITE, (0, 3.15, 0.05), (1.3, 0.14, 0.02)); m.box(WHITE, (-0.2, 2.85, 0.05), (0.9, 0.12, 0.02))
    done(m, 0)


def skyline():
    rnd = random.Random(11)
    for k in range(6):
        m = Model(f'bldg{k}')
        base = ['#8C96A3', '#A39C92', '#7E8894', '#9AA3A8', '#B0A898', '#86909A'][k]
        wall = M(base, 0.8)
        win = M(shade(mix(hexc(base), hexc('#3E4C5C'), 0.6), 1.0), 0.25, 0.5)
        w, d, h = rnd.uniform(14, 24), rnd.uniform(14, 22), [70, 45, 95, 55, 35, 80][k]
        tiers = [(w, d, h * 0.6), (w * 0.75, d * 0.75, h * 0.3), (w * 0.45, d * 0.45, h * 0.1)] if k % 2 == 0 else [(w, d, h)]
        y = 0
        for (tw, td, th) in tiers:
            m.box(wall, (0, y + th / 2, 0), (tw, th, td))
            fl = int(th // 5)
            for f in range(fl):
                m.box(win, (0, y + 3 + f * 5, 0), (tw + 0.2, 2.2, td + 0.2))
            for i in range(1, 5):
                m.box(wall, (-tw / 2 + tw * i / 5, y + th / 2, 0), (0.8, th, td + 0.5))
                m.box(wall, (0, y + th / 2, -td / 2 + td * i / 5), (tw + 0.5, th, 0.8))
            m.box(M(shade(hexc(base), 0.8), 0.8), (0, y + th, 0), (tw + 0.6, 1.0, td + 0.6))
            y += th
        if k in (0, 2):
            m.cyl(STEEL_L, (0, y + 8, 0), 0.8, 16, r2=0.1, seg=6)
        else:
            m.box(CONC_D, (w * 0.1, y + 2, 0), (5, 4, 5))
        done(m, 0)
    # hills
    for k in range(2):
        m = Model(f'hill{k}')
        r = random.Random(40 + k)
        bm = bmesh.new()
        N, R = 40, 8
        ph = [r.uniform(0, 6) for _ in range(4)]
        grid = []
        for i in range(N + 1):
            u = i / N
            env = math.sin(u * math.pi) ** 0.8
            ridge = env * (40 + 14 * math.sin(u * 9 + ph[0]) + 7 * math.sin(u * 23 + ph[1]) + 3 * math.sin(u * 51 + ph[2]))
            row = []
            for j in range(R + 1):
                v = j / R * 2 - 1
                hgt = ridge * max(0, 1 - abs(v)) ** 1.3 * (1 + 0.15 * math.sin(u * 40 + v * 5 + ph[3]))
                row.append(bm.verts.new(((u - 0.5) * 400, hgt - 4, v * 70)))
            grid.append(row)
        for i in range(N):
            for j in range(R):
                bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        for f in bm.faces:
            if f.normal.y < 0:
                f.normal_flip()
        m._fin(bm, M('#6F7F72' if k == 0 else '#7C8790', 1.0), m._xf((0, 0, 0), (0, 0, 0)), 80)
        done(m, 0)
    # cargo ship and crane for the harbor
    m = Model('ship')
    m.prism(M('#4A5560', 0.7), (0, 2, 0), [(-30, 4), (30, 4), (26, -4), (-27, -4)], 10)
    m.box(M('#7A4A40', 0.8), (0, -0.5, 0), (54, 2, 10.2))
    m.box(WHITE, (-22, 10, 0), (6, 8, 8))
    cols = ['#8A5A48', '#5A7080', '#7C7A5A', '#6A6F78', '#94806A']
    for i in range(7):
        for j in range(3):
            for k in range(rnd.randint(1, 3)):
                m.box(M(rnd.choice(cols), 0.8), (-14 + i * 6, 7.3 + k * 2.6, -3 + j * 3), (5.6, 2.5, 2.7))
    done(m, 0)
    m = Model('sailboat')
    m.prism(WHITE, (0, 0.5, 0), [(-3, 0.6), (3.5, 0.6), (2.5, -0.6), (-2.5, -0.6)], 2)
    m.box(STEEL_D, (0, 5, 0), (0.15, 9, 0.15))
    m.prism(M('#F4F0E6', 0.8), (0, 0, 0), [(0.2, 1.8), (0.2, 9), (3.2, 1.8)], 0.08)
    m.prism(M('#E6DCC8', 0.8), (0, 0, 0), [(-0.2, 2), (-0.2, 8.5), (-2.8, 2)], 0.08)
    done(m, 0)


for w in ('rifle', 'minigun', 'rocket'):
    soldier('soldier_' + w, w)
    soldier('soldier_' + w + '_lod', w, lod=True)
for v in range(4):
    zombie(f'shambler{v}', 'shambler', v)
zombie('shambler_lod', 'shambler', 1, lod=True)
zombie('sprinter', 'sprinter', 0)
zombie('bloater', 'bloater', 0)
boss('wrecker', 0)
boss('foreman', 1)
drum('drum', '#5E6E52', '#C9B98A')
drum('drum_bomb', '#C99A1E', '#E8C040', bomb=True)
tire()
gate_post()
rewards()
debris()
bridge_segment()
tower()
cables()
car('car0', '#8E949A'); car('car1', '#A89A80'); car('car2', '#6F7F78', 1); car('car3', '#C8C6C0', 1)
clutter()
skyline()
os.makedirs(os.path.join(ROOT, 'App', 'Resources'), exist_ok=True)
save(models, os.path.join(ROOT, 'App', 'Resources', 'models.bin'))
