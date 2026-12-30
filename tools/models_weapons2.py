"""Shotgun, grenade launcher, tesla gun and anti-materiel rifle, each carried by a
soldier and shown as a reward. The body comes from models_soldiers; only the arms
and the weapon on bone 6 are new."""
import math
import numpy as np
from meshkit import M, lerp, add, sect, NONE, METAL, WOOD, LEATHER
from models_soldiers import soldier, BLUE, BLUE_D, HELM_D, DARK, SH
from models_pickups import rw_weapon, FLOAT

STEEL = M('#98A2B0', 0.32, 0.65, tex=METAL)
IRON = M('#4E5562', 0.4, 0.5, tex=METAL, wear=0.3, noise=0.04)
BORE = M('#141518', 0.9)
RUBBER = M('#30333B', 0.75, tex=LEATHER, noise=0.05)
BRASS = M('#E0A840', 0.3, 0.8, tex=METAL)
# Only the muzzle may come closer than this to the barrel tip, because the
# renderer averages the frontmost vertices to find the muzzle.
CLEAR = 0.075


def paint(c, rough=0.45, metal=0.2, wear=0.3, clean=False):
    # Reward icons are drawn large, where the detail texture turns to grain.
    return M(c, rough, metal, tex=NONE if clean else METAL, wear=wear, noise=0.04, grad=(0.85, 1.08))


# ------------------------------------------------------------------ helpers
# Weapons point down -Z with the origin at the grip. `reach` runs from the grip to
# the muzzle and `back` from the grip to the end of the stock. The helpers take
# distances forward of the grip (f), so f = reach is the muzzle. Held and reward
# proportions are set in HOLDS and ICONS.


def turn(m, mat, prof, y=0.0, x=0.0, seg=8, mats=None, smooth=60, cap=True, phase=0.0, disp=None):
    """Lathe along the barrel. prof is (radius, f) from back to front."""
    with m.along((x, y, 0), (x, y, -1)):
        m.lathe(mat, (0, 0, 0), prof, seg=seg, mats=mats, smooth=smooth, cap=cap, phase=phase, disp=disp)


def pipe(m, mat, f0, f1, r, y=0.0, x=0.0, seg=8, r2=None, cap=True):
    turn(m, mat, [(r, f0), (r if r2 is None else r2, f1)], y, x, seg, cap=cap, smooth=80)


def loft(m, mat, secs, c=0.016, x=0.0, mats=None, smooth=50):
    """Chamfered hull through sections (f, half width, y0, y1)."""
    m.hull(mat, [sect(-f, hx, y0, y1, min(c, hx * 0.8, (y1 - y0) * 0.4), x) for f, hx, y0, y1 in secs], smooth=smooth, fmat=mats)


def sq(f, hx, y0, y1):
    return [(-hx, y0, -f), (hx, y0, -f), (hx, y1, -f), (-hx, y1, -f)]


def slab(m, mat, secs, mats=None):
    """Plain four-sided hull for distant models."""
    m.hull(mat, [sq(*s) for s in secs], smooth=0, fmat=mats)


def blk(m, mat, f0, f1, y0, y1, w, x=0.0, bevel=0.0, **kw):
    m.box(mat, (x, (y0 + y1) / 2, -(f0 + f1) / 2), (w, y1 - y0, f1 - f0), bevel, **kw)


def grip(m, mat, f=0.0, y=-0.02, h=0.14, w=0.065, bevel=0.0):
    m.box(mat, (0, y - h / 2 + 0.03, -f + 0.02), (w, h, 0.08), bevel, rot=(-16, 0, 0))


def guard(m, mat, f0, f1, y):
    m.tube(mat, [(0, y + 0.01, -f0), (0, y - 0.05, -f0 - 0.01), (0, y - 0.05, -f1), (0, y + 0.01, -f1 - 0.01)], 0.011, seg=4, cap=None)


def stock(m, mat, f0, back, top, low, hx=0.045, drop=0.1):
    """Solid stock running back from f0, ending in a rubber pad."""
    e = -back
    mid = f0 + (e + 0.04 - f0) * 0.35
    loft(m, mat, [(f0 + 0.01, hx, low, top), (mid, hx * 0.92, low - 0.02, top - 0.01), (e + 0.04, hx, low - drop, top),
                  (e, hx, low - drop, top)], c=0.018, mats=[mat, mat, RUBBER])


# ------------------------------------------------------------------ shotgun

def w_shotgun(m, reach=0.54, back=0.2, fancy=False):
    """Heavy breaching shotgun: twin barrels in a wide wooden forend, a flared
    spreader muzzle and a row of shells across the receiver."""
    wood = M('#B86A34' if fancy else '#9A5A30', 0.55, tex=NONE if fancy else WOOD, noise=0.08, grad=(0.82, 1.12))
    body = paint('#D23A2C' if fancy else '#B83A2C', 0.4, 0.3, clean=fancy)
    shell = M('#F0442E', 0.4, 0.1)
    y = 0.06
    f_rec = 0.16
    f_muz = reach - 0.11
    f_end = f_muz - 0.08              # front of the forend
    if m.lod:
        slab(m, body, [(-back, 0.045, -0.12, 0.08), (-0.08, 0.05, -0.02, 0.1), (f_rec, 0.07, -0.03, 0.12)], [wood, body])
        blk(m, shell, -0.04, 0.12, 0.12, 0.155, 0.15, skip=('-y',))
        slab(m, wood, [(f_rec, 0.085, -0.05, 0.06), (f_end, 0.08, -0.04, 0.06)])
        slab(m, STEEL, [(f_rec, 0.065, 0.05, 0.1), (f_muz, 0.065, 0.03, 0.1), (reach, 0.12, 0.025, 0.1)], [STEEL, body])
        return
    bv = 0.01 if fancy else 0
    n = 10 if fancy else 6
    # receiver
    loft(m, body, [(-0.1, 0.05, -0.02, 0.09), (-0.06, 0.072, -0.04, 0.12), (f_rec - 0.02, 0.072, -0.04, 0.12), (f_rec, 0.075, -0.03, 0.11)], c=0.022)
    blk(m, STEEL, 0.0, 0.11, 0.02, 0.065, 0.152)
    # shells lying across the top
    blk(m, RUBBER, -0.05, 0.13, 0.115, 0.135, 0.1, skip=('-y',))
    k = 4 if fancy else 3
    for i in range(k):
        f = -0.025 + i * 0.13 / (k - 1)
        r = 0.019 if fancy else 0.024
        m.lathe(shell, (0, 0.13 + r * 0.6, -f), [(r, -0.08), (r, -0.045), (r, 0.08)], rot=(0, 0, 90), seg=6 if fancy else 5, mats=[BRASS, shell], smooth=80)
    # twin barrels over a wide forend
    for s in (-1, 1):
        pipe(m, STEEL, f_rec - 0.01, f_muz + 0.01, 0.04, y + 0.015, s * 0.038, seg=n, cap=False)
    L = f_end - f_rec
    dark = wood.dark(0.72)
    secs = [(f_rec - 0.01, 0.075, -0.03, 0.06), (f_rec + 0.02, 0.088, -0.06, 0.065)]
    mats = [wood]
    for i in range(2):
        t = f_rec + L * (0.4 + 0.25 * i)
        secs += [(t, 0.088, -0.06, 0.065), (t + 0.022, 0.088, -0.06, 0.065)]
        mats += [wood, dark]
    secs += [(f_end - 0.02, 0.088, -0.06, 0.065), (f_end, 0.075, -0.04, 0.06)]
    mats += [wood, wood]
    loft(m, wood, secs, c=0.025, mats=mats)
    # spreader muzzle
    loft(m, body, [(f_muz - 0.01, 0.078, y - 0.035, y + 0.055), (f_muz + 0.03, 0.078, y - 0.035, y + 0.055),
                   (reach - 0.012, 0.125, y - 0.03, y + 0.05), (reach - 0.003, 0.118, y - 0.024, y + 0.044)], c=0.016, mats=[IRON, body, STEEL])
    m.emit([(-0.1, y - 0.012, -reach), (0.1, y - 0.012, -reach), (0.1, y + 0.032, -reach), (-0.1, y + 0.032, -reach), (0, y + 0.01, -reach)],
           [(4, i, (i + 1) % 4) for i in range(4)], BORE, 0, closed=False, out=(0, 0, -1))
    stock(m, wood, -0.1, back, 0.085, -0.02, 0.05, min(0.1, back * 0.35))
    grip(m, wood, 0.0, -0.02, 0.14, 0.07, bv)
    if fancy:
        guard(m, IRON, 0.03, 0.11, -0.04)
        blk(m, BRASS, f_end + 0.02, f_end + 0.05, y + 0.04, y + 0.075, 0.025)
        blk(m, IRON, f_end + 0.025, f_end + 0.055, y - 0.03, y + 0.06, 0.165, bevel=0.008)
        for i in range(3):
            f = -back + 0.08 + i * 0.045
            blk(m, shell, f, f + 0.032, -0.05, 0.03, 0.125)
            blk(m, BRASS, f, f + 0.032, 0.03, 0.05, 0.128)


# ------------------------------------------------------------------ grenade launcher

def w_grenade(m, reach=0.52, back=0.2, fancy=False):
    """Revolving grenade launcher: a fat fluted drum behind a short, wide barrel."""
    drum = paint('#F2BC20' if fancy else '#E8B020', 0.45, 0.15, clean=fancy)
    rim = drum.dark(0.62)
    frame = paint('#5E6672', 0.45, 0.4, clean=fancy)
    R = 0.14
    f0, f1 = 0.06, 0.27
    yd = -0.01
    yb = yd + 0.07                    # bore axis, through the top chamber
    fg = f1 - 0.08
    if m.lod:
        turn(m, drum, [(R, f0), (R, f1)], yd, seg=8, smooth=80)
        turn(m, frame, [(0.07, f1), (0.07, reach - 0.07), (0.085, reach)], yb, seg=6, smooth=80, mats=[frame, drum])
        slab(m, frame, [(-back, 0.045, -0.12, 0.07), (f0, 0.045, -0.06, 0.08)])
        return
    bv = 0.01 if fancy else 0
    n = 12 if fancy else 8
    k = 18 if fancy else 12

    def flute(V, a):
        V = V.copy()
        g = 1 - 0.1 * (0.5 + 0.5 * np.cos(6 * (a - math.pi / 2 + math.pi / 6)))
        for i in (2, 3):
            V[i, :, 0] *= g
            V[i, :, 2] *= g
        return V
    turn(m, drum, [(R * 0.92, f0), (R, f0 + 0.012), (R, f0 + 0.035), (R, f1 - 0.035), (R, f1 - 0.012), (R * 0.92, f1)], yd, seg=k,
         mats=[IRON, rim, drum, rim, rim], smooth=70, disp=flute, phase=0.5)
    # brass bases of the loaded rounds on the rear face
    for i in range(6):
        a = math.pi / 2 + i * math.pi / 3
        cx, cy = math.cos(a) * 0.085, yd + math.sin(a) * 0.085
        if fancy:
            pipe(m, BRASS, f0 - 0.01, f0 + 0.005, 0.032, cy, cx, seg=8)
        else:
            m.quad(BRASS, [(cx + 0.034 * math.cos(t), cy + 0.034 * math.sin(t), -f0 + 0.004) for t in np.linspace(0, 2 * math.pi, 7)[:-1]], out=(0, 0, 1))
    # wide barrel with a flared lip and a dark bore
    turn(m, frame, [(0.082, f1 - 0.01), (0.07, f1 + 0.04), (0.07, reach - 0.08), (0.088, reach - 0.06), (0.088, reach),
                    (0.062, reach), (0.056, reach - 0.07)], yb, seg=n, mats=[IRON, frame, drum, drum, STEEL, BORE], smooth=50)
    # frame around the back and underside of the drum, leaving its top clear
    bot = yd - R
    loft(m, frame, [(-0.08, 0.045, -0.06, 0.07), (-0.04, 0.05, -0.08, 0.09), (f0 + 0.005, 0.05, -0.08, 0.09)], c=0.016)
    m.beam(frame, (0, -0.06, 0.02), (0, bot - 0.008, -f0 - 0.02), 0.06, 0.035)
    blk(m, frame, f0 + 0.01, f1 + 0.03, bot - 0.025, bot + 0.01, 0.06)
    blk(m, frame, f1 - 0.005, f1 + 0.025, bot - 0.02, yb - 0.04, 0.055)
    blk(m, RUBBER, fg - 0.035, fg + 0.035, bot - 0.11, bot - 0.015, 0.065, bevel=bv)
    # sight on the rear frame
    blk(m, drum, -0.03, 0.04, 0.085, 0.13, 0.06)
    grip(m, RUBBER, 0.0, -0.06, 0.14, 0.065, bv)
    stock(m, frame, -0.08, back, 0.07, -0.05, 0.045, min(0.08, back * 0.3))
    if fancy:
        for s in (-1, 1):
            m.cyl(STEEL, (s * 0.052, 0.01, -0.01), 0.028, 0.012, rot=(0, 0, 90), seg=8)
        pipe(m, drum, f1 + 0.1, f1 + 0.13, 0.072, yb, seg=n, cap=False)


# ------------------------------------------------------------------ tesla gun

SHOCK = M('#B98BFF', 0.3, emit=0.7)
SHOCK_D = M('#9458F5', 0.3, emit=0.55)


def w_tesla(m, reach=0.55, back=0.2, fancy=False):
    """Tesla gun: an angular housing, a tapering stack of copper coils around a
    glowing core, and an emitter orb held between two prongs."""
    shell = paint('#DCD6E8' if fancy else '#C4BCD4', 0.35, 0.15, 0.2, clean=fancy)
    trim = paint('#7C48D0', 0.4, 0.3, clean=fancy)
    copper = M('#D88440', 0.3, 0.75, tex=METAL)
    y = 0.05
    f_h = 0.14
    orb = 0.058
    f_o = reach - orb
    f_c = reach - 0.155               # collar ahead of the coils
    if m.lod:
        slab(m, shell, [(-back, 0.05, -0.07, 0.12), (-0.1, 0.065, -0.04, 0.12), (f_h, 0.065, -0.04, 0.12)], [trim, shell])
        m.quad(SHOCK, [(-0.035, 0.125, 0.07), (0.035, 0.125, 0.07), (0.035, 0.125, -0.1), (-0.035, 0.125, -0.1)], out=(0, 1, 0))
        L = f_c - f_h
        P, mats = [(0.12, f_h), (0.05, f_h + L * 0.3)], [copper]
        for i in (1, 2):
            t = f_h + L * i / 3
            P += [(0.12 - i * 0.02, t + L * 0.1), (0.05, t + L / 3)]
            mats += [SHOCK_D, copper]
        turn(m, copper, P[:-1] + [(orb * 1.15, f_o), (0, reach)], y, seg=5, mats=mats[:-1] + [SHOCK, SHOCK], smooth=90, cap=False)
        return
    bv = 0.01 if fancy else 0
    n = 12 if fancy else 8
    # housing with a glowing cell set into the top
    loft(m, shell, [(-0.11, 0.05, -0.03, 0.1), (-0.08, 0.068, -0.05, 0.13), (f_h - 0.03, 0.068, -0.05, 0.13), (f_h, 0.058, -0.02, 0.115)], c=0.02)
    blk(m, trim, -0.075, f_h - 0.035, -0.02, 0.06, 0.146)
    blk(m, SHOCK, -0.05, f_h - 0.06, 0.008, 0.034, 0.154)
    blk(m, SHOCK, -0.06, f_h - 0.05, 0.125, 0.155, 0.07, skip=('-y',))
    # coil stack on a thick core
    k = 3
    L = f_c - f_h - 0.02
    P, mats = [(0.075, f_h - 0.01), (0.075, f_h + 0.02)], [IRON]
    if not fancy:
        P, mats = [(0.055, f_h - 0.01)], []
    for i in range(k):
        t = f_h + 0.02 + L * i / k
        s_ = L / k
        r = 0.115 - 0.02 * i
        if fancy:
            P += [(0.05, t + s_ * 0.1), (r, t + s_ * 0.3), (r, t + s_ * 0.65), (0.05, t + s_ * 0.85)]
            mats += [SHOCK_D, copper, copper, copper]
        else:
            P += [(r, t + s_ * 0.25), (r, t + s_ * 0.6), (0.05, t + s_ * 0.9)]
            mats += [copper, copper, SHOCK_D]
    P += [(0.065, f_c + 0.01), (0.065, f_c + 0.045), (0.02, f_c + 0.06)]
    mats += [IRON, IRON, IRON]
    turn(m, copper, P, y, seg=n, mats=mats, smooth=55, cap=False)
    # emitter orb between two prongs
    m.ball(SHOCK, (0, y, -f_o), orb, rot=(-90, 0, 0), seg=n, rings=6 if fancy else 4)
    tipf = reach - CLEAR - 0.01
    for s in (-1, 1):
        m.tube(STEEL, [(s * 0.05, y, -(f_c + 0.015)), (s * 0.09, y, -(f_c + 0.04)), (s * 0.085, y, -tipf)], [(0.022, 0.016), (0.022, 0.016), (0.012, 0.008)],
               seg=4, cap='flat', cap0=None, ref=(0, 1, 0))
    stock(m, trim, -0.11, back, 0.095, -0.025, 0.048, min(0.07, back * 0.3))
    grip(m, RUBBER, 0.0, -0.03, 0.14, 0.065, bv)
    blk(m, RUBBER, f_h - 0.07, f_h - 0.005, -0.15, -0.04, 0.065, bevel=bv)
    if fancy:
        for i in range(2):
            blk(m, copper, -0.03 + i * 0.06, -0.015 + i * 0.06, 0.14, 0.165, 0.08)


# ------------------------------------------------------------------ sniper rifle

def w_sniper(m, reach=0.56, back=0.4, fancy=False):
    """Anti-materiel rifle: long heavy barrel, arrowhead brake, big scope and bipod."""
    body = paint('#E2D2AA' if fancy else '#D2C096', 0.5, 0.15, clean=fancy)
    acc = paint('#2E9C84' if fancy else '#34887A', 0.45, 0.2, clean=fancy)
    lens = M('#70E4FF', 0.15, 0.3, emit=0.5)
    y = 0.06
    f_rec = min(0.2, reach * 0.28)
    f_hg = reach * 0.52
    f_br = reach - 0.11
    ys = 0.185
    fb = f_hg - 0.02
    if m.lod:
        slab(m, body, [(-back, 0.045, -0.1, 0.11), (-0.12, 0.045, -0.01, 0.11), (f_hg, 0.045, 0.01, 0.11)])
        slab(m, IRON, [(f_hg, 0.033, y - 0.033, y + 0.033), (f_br, 0.033, y - 0.033, y + 0.033), (f_br + 0.035, 0.08, y - 0.035, y + 0.035),
                       (reach, 0.04, y - 0.03, y + 0.03)], [IRON, acc, acc])
        blk(m, acc, -0.1, f_rec + 0.08, 0.11, ys + 0.045, 0.085, skip=('-y',))
        blk(m, IRON, 0.07, f_rec + 0.08, -0.12, 0.02, 0.065, skip=('+y',))
        for s in (-1, 1):
            m.rod(IRON, (s * 0.03, 0.02, -fb), (s * 0.1, -0.15, -fb - 0.05), 0.02, seg=3, cap=False)
        return
    bv = 0.01 if fancy else 0
    n = 12 if fancy else 8
    # one run from the butt pad to the end of the handguard
    e = -back
    loft(m, body, [(e, 0.05, -0.12, 0.12), (e + 0.045, 0.05, -0.12, 0.12), (e + 0.045, 0.046, -0.11, 0.112), (-0.14, 0.046, -0.03, 0.112),
                   (-0.11, 0.052, -0.03, 0.125), (f_rec, 0.052, -0.03, 0.125), (f_rec + 0.03, 0.05, 0.0, 0.12), (f_hg, 0.045, 0.01, 0.11)],
         c=0.018, mats=[RUBBER, RUBBER, body, body, body, acc, body])
    blk(m, acc, e + 0.08, -0.16, 0.105, 0.145, 0.085, bevel=bv)
    span = f_hg - f_rec - 0.06
    nv = max(1, min(3, int(span / 0.06)))
    for i in range(nv):
        f = f_rec + 0.05 + i * span / nv
        blk(m, BORE, f, f + min(0.035, span / nv * 0.6), 0.045, 0.085, 0.1)
    # barrel and arrowhead brake
    pipe(m, IRON, f_hg - 0.01, f_br + 0.01, 0.033, y, seg=n - 2, r2=0.029, cap=False)
    loft(m, IRON, [(f_br, 0.035, y - 0.035, y + 0.035), (f_br + 0.03, 0.085, y - 0.038, y + 0.038), (f_br + 0.07, 0.085, y - 0.038, y + 0.038),
                   (reach, 0.042, y - 0.034, y + 0.034)], c=0.012, mats=[IRON, acc, IRON])
    # scope
    fs = f_rec + 0.09
    turn(m, IRON, [(0.04, -0.1), (0.046, -0.1), (0.046, -0.04), (0.033, -0.01), (0.033, fs - 0.14), (0.055, fs - 0.08), (0.055, fs), (0.046, fs)], ys, seg=n,
         mats=[lens, IRON, IRON, acc, IRON, IRON, lens], smooth=60)
    blk(m, IRON, 0.0, fs - 0.14, 0.12, ys, 0.045, skip=('-y', '+y'))
    m.cyl(IRON, (0, ys + 0.045, -0.07), 0.022, 0.04, seg=6)
    # bipod
    spread = 0.13 if fancy else 0.085
    blk(m, IRON, fb - 0.03, fb + 0.03, -0.02, 0.03, 0.11)
    for s in (-1, 1):
        a, b = (s * 0.04, 0.0, -fb), (s * spread, -0.18, -fb - 0.06)
        m.rod(STEEL, a, b, 0.024, seg=6 if fancy else 5, cap=False)
        m.box(RUBBER, b, (0.055, 0.04, 0.065))
    blk(m, IRON, 0.08, f_rec, -0.15, -0.02, 0.068, bevel=bv)
    if not fancy:
        blk(m, RUBBER, f_rec + 0.02, f_rec + 0.08, -0.11, 0.02, 0.06, skip=('+y',))
    grip(m, RUBBER, 0.0, -0.02, 0.16, 0.065, bv)
    m.rod(STEEL, (0.045, 0.08, 0.05), (0.1, 0.05, 0.07), 0.015, seg=5)
    if fancy:
        guard(m, IRON, 0.03, 0.075, -0.03)
        m.cyl(IRON, (-0.045, ys, -0.07), 0.022, 0.04, rot=(0, 0, 90), seg=8)
        blk(m, BORE, f_br + 0.04, f_br + 0.06, y - 0.022, y + 0.022, 0.176)
        blk(m, STEEL, -0.06, 0.06, 0.04, 0.08, 0.112)


# ------------------------------------------------------------------ soldiers

# builder, grip position, reach, back, right and left hands as (x, y, f) from the grip,
# right and left elbows, and whether the right shoulder pad fits under the weapon.
HOLDS = {
    'shotgun': (w_shotgun, (0.24, 0.86, -0.3), 0.54, 0.2, (0, -0.08, -0.02), (-0.02, -0.04, 0.23), (0.325, 0.8, -0.06), (-0.14, 0.77, -0.3), True),
    'grenade': (w_grenade, (0.26, 0.88, -0.3), 0.52, 0.2, (0, -0.12, -0.02), (-0.01, -0.2, 0.19), (0.325, 0.8, -0.06), (-0.16, 0.74, -0.3), True),
    'tesla': (w_tesla, (0.25, 0.88, -0.29), 0.55, 0.2, (0, -0.09, -0.02), (-0.01, -0.1, 0.1), (0.325, 0.8, -0.06), (-0.14, 0.79, -0.28), True),
    'sniper': (w_sniper, (0.295, 1.13, -0.28), 0.56, 0.4, (0, -0.11, -0.03), (-0.01, -0.07, 0.205), (0.33, 0.86, -0.05), (-0.15, 0.9, -0.33), False),
}


def arms(m, hr, hl, er, el, pad_r=True):
    """The soldier's arms, shaped like those in models_soldiers."""
    for s, E, H in ((-1, el, hl), (1, er, hr)):
        S = (s * 0.25, SH, 0)
        if m.lod:
            m.tube(BLUE, [add(S, (-s * 0.05, 0.01, 0)), S, E, H], [0.08, 0.085, 0.07, 0.065], seg=5, cap='dome', mats=[BLUE, BLUE, BLUE_D])
            continue
        m.tube(BLUE, [add(S, (-s * 0.02, 0, 0)), E, lerp(E, H, 0.5), lerp(E, H, 0.92)], [0.085, 0.072, 0.067, 0.06],
               seg=8, sub=2, cap='round', cap1=None, mats=[BLUE, BLUE_D, BLUE_D])
        m.tube(DARK, [lerp(E, H, 0.8), lerp(E, H, 0.94)], [0.066, 0.064], seg=8, cap=None)
        if s < 0 or pad_r:
            m.ball(HELM_D, add(S, (s * 0.015, 0.01, 0)), (0.105, 0.09, 0.11), rot=(0, 0, -s * 30), seg=8, rings=6, cut=-0.01)
        m.ball(DARK, H, (0.068, 0.07, 0.075), seg=8, rings=4)


def armed(wid, lod=False):
    """The standard soldier with its arms and weapon replaced."""
    fn, gp, reach, back, hr, hl, er, el, pad = HOLDS[wid]
    m = soldier('soldier_' + wid + ('_lod' if lod else ''), 'rifle', lod)
    m.chunks = [c for c in m.chunks if c.part != 6]
    m.ntri = sum(len(c.T) for c in m.chunks)
    m.bone(6, (0, SH, 0))
    hr, hl = [(gp[0] + x, gp[1] + y, gp[2] - f) for x, y, f in (hr, hl)]
    arms(m, hr, hl, er, el, pad)
    with m.at(gp):
        fn(m, reach, back)
    return m


def reward(wid, reach, back, length=2.0):
    """Reward icon posed like rw_rifle, scaled to `length` and centred on the origin."""
    m = rw_weapon('rw_' + wid, HOLDS[wid][0], reach, back, 1.0)
    V = m.arrays()[0]
    lo, hi = V.min(0), V.max(0)
    k = length / (hi[0] - lo[0])
    m.deform(lambda P: (P - (lo + hi) / 2) * k)
    return m


ICONS = {'shotgun': (0.64, 0.36, 2.0), 'grenade': (0.6, 0.38, 1.95), 'tesla': (0.66, 0.32, 2.0), 'sniper': (0.85, 0.42, 2.2)}

MODELS = []
for _w in HOLDS:
    MODELS.append(('soldier_' + _w, lambda w=_w: armed(w), (0.4, 10)))
    MODELS.append(('soldier_' + _w + '_lod', lambda w=_w: armed(w, True), (0.4, 8)))
for _w in HOLDS:
    MODELS.append(('rw_' + _w, lambda w=_w: reward(w, *ICONS[w]), FLOAT))
