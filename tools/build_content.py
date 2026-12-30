#!/usr/bin/env python3
"""Authoring script for Content/content.json.

The game and the harness read only the JSON. This script is a convenience for
laying out the handcrafted stages; edit either, but rerunning it overwrites the JSON.
"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

rules = dict(tickRate=60, roadHalfWidth=5.5, advanceSpeed=8.0, steerSpeed=18.0, maxBodies=32,
             bodySpacing=0.95, maxSquadHalfWidth=2.4, spawnAhead=80, activateAhead=30,
             firepowerExponent=0.85, maxProjectilesPerSecond=100, barrelContactLoss=0.4,
             scorePerSoldier=10, scorePerKill=1, scorePerBarrel=50, scorePerDodge=100,
             dodgeBoost=1.5, dodgeBoostTime=2.5, aimConverge=0.45, hordeFan=3.0)

weapons = [
    dict(id="rifle", name="Assault Rifle", kind="bullet", damage=2, fireRate=5, range=22, speed=55,
         spread=0.3, splash=0, knockback=1.2, maxStreams=70, structureMultiplier=1.0, levelBonus=0.3, cleave=0.9, crowdValue=1.0),
    dict(id="minigun", name="Minigun", kind="bullet", damage=1.3, fireRate=12, range=21, speed=62,
         spread=1.4, splash=0, knockback=0.8, maxStreams=100, structureMultiplier=1.0, levelBonus=0.3, cleave=1.3, crowdValue=1.1),
    dict(id="rocket", name="Rocket Launcher", kind="rocket", damage=18, fireRate=1.0, range=24, speed=32,
         spread=0.8, splash=2.0, knockback=5, maxStreams=10, structureMultiplier=1.0, levelBonus=0.3, crowdValue=1.3),
]

enemies = [
    dict(id="shambler", name="Shambler", behavior="shambler", hp=10, speed=2.6, radius=0.31, homing=1.6,
         cost=1, bite=0.5, mass=1, scale=1.0),
    dict(id="sprinter", name="Sprinter", behavior="sprinter", hp=7, speed=5.5, radius=0.3, homing=2.4,
         cost=1, bite=0.5, mass=0.8, weave=2.5, scale=0.95),
    dict(id="bloater", name="Bloater", behavior="bloater", hp=100, speed=2.2, radius=0.75, homing=1.2,
         cost=5, bite=5, mass=4, blastRadius=3.8, blastDamage=40, scale=1.6),
]

L, R = -2.75, 2.75
WDPS = {w["id"]: w["damage"] * w["fireRate"] for w in weapons}
EHP = {e["id"]: e["hp"] for e in enemies}
EBITE = {e["id"]: e["bite"] for e in enemies}
DENSITY = 2.3  # shamblers per square metre
THREAT = float(os.environ.get("THREAT", 0.6))
TOUGH = float(os.environ.get("TOUGH", 1.0))
RK = float(os.environ.get("RK", 1.4))


def nice(v):
    v = max(1, v)
    step = 1 if v < 30 else 5 if v < 200 else 10 if v < 1000 else 50 if v < 5000 else 100
    return int(max(step, round(v / step) * step))


def add(x, v, w=5.2, **k): return dict(x=x, width=w, add=int(v), **k)
def mult(x, v, w=5.2, **k): return dict(x=x, width=w, mult=v, **k)


def boss(bid, name, phases, **k):
    # Base numbers assume 1000 dps; each stage scales them with hpScale.
    return dict(id=bid, name=name, hp=1000 * k.get("secs", 30), radius=2.6, engageDistance=19, minDistance=10,
                crushPerSecond=k.get("crush", 0.06), armHP=1000 * 3.5, armOffset=2.9, armRadius=1.1,
                armBreakDamage=0.1, summonScale=k.get("ss", 0.6), summonBite=k.get("bite", 0.1),
                escort="shambler", escortPerSecond=k.get("escort", 30), phases=phases)


def slam(w=1.5, r=1.2, loss=0.5, lanes=1, width=3.4):
    return dict(kind="slam", windup=w, recover=r, width=width, lanes=lanes, loss=round(loss * 0.7, 2), needsArm=True)
def sweep(w=1.6, r=1.2, loss=0.5): return dict(kind="sweep", windup=w, recover=r, loss=round(loss * 0.7, 2))
def summon(n, e="shambler", r=1.0): return dict(kind="summon", windup=0.6, recover=r, enemy=e, count=n)
def dropg(a, b, r=1.2):
    return dict(kind="dropGates", windup=0.4, recover=r,
                gates=[add(L, a), dict(x=R, width=5.2, add=0, perPoint=round(1000 * 1.2 / b, 1), max=b)])
def dropb(**rw): return dict(kind="dropBarrel", windup=0.4, recover=1.2, hp=1000, reward=rw)


foreman = boss("foreman", "The Foreman", [
    dict(below=1.0, speed=0.28, attacks=[slam(1.7, 1.3, 0.4), dropg(4, 8), slam(1.6, 1.2, 0.4), summon(60), sweep(1.8, 1.3, 0.4)]),
    dict(below=0.5, speed=0.32, attacks=[dropb(troops=8), sweep(1.6, 1.1, 0.45), slam(1.5, 1.0, 0.45), dropg(4, 8)]),
], secs=22, escort=65, bite=0.1, ss=1.0, crush=0.08)
wrecker = boss("wrecker", "The Wrecker", [
    dict(below=1.0, speed=0.28, attacks=[slam(1.5, 1.1), dropg(4, 8), summon(80), slam(1.4, 1.0), sweep(1.6, 1.1)]),
    dict(below=0.65, speed=0.32, attacks=[summon(40, "sprinter"), slam(1.4, 0.9, 0.55, 2, 3.0), dropb(damage=0.15),
                                          sweep(1.5, 1.0), dropg(4, 9), summon(100)]),
    dict(below=0.3, speed=0.42, attacks=[sweep(1.3, 0.8, 0.55), slam(1.2, 0.8, 0.6, 2, 3.0), dropg(5, 10, 0.9),
                                         summon(100), sweep(1.2, 0.8, 0.55)]),
], secs=30, crush=0.1, escort=65, bite=0.14, ss=1.1)


class Stage:
    """Handcrafted layout built from chunks. `n` tracks the squad a decent player is
    expected to have. Prices are seconds of that squad's fire, and rewards given as
    floats are fractions of that squad."""

    def __init__(self, diff=1.0, beat=20, **kw):
        self.d = dict(kw, events=[])
        self.z = 0.0
        self.n = float(kw["startSquad"])
        self.w = kw["startWeapon"]
        self.m = 1.0
        self.diff = diff
        self.beat = beat
        self.side = 1
        self.track = {}
        self.group = 0

    def dps(self):
        base = WDPS["rifle"] + (WDPS[self.w] - WDPS["rifle"]) * 0.6
        return (self.n ** rules["firepowerExponent"]) * base * (1 + (self.m - 1) * 0.7)

    def go(self, dz=None):
        self.z += self.beat if dz is None else dz
        return self

    def ev(self, dz=0, **k):
        e = dict(at=round(self.z + dz, 1), **k)
        self.d["events"].append(e)
        self.track[id(e)] = (self.n, self.w, self.m)
        return self

    def amt(self, v):
        """Ints are absolute; floats are a share of the expected squad."""
        if isinstance(v, int): return v
        a = nice(max(1, self.n * abs(v)))
        return a if v >= 0 else -a

    def flip(self):
        self.side = -self.side
        return self.side

    # ---- primitives
    def gates(self, *g):
        self.ev(kind="gates", gates=list(g))
        best = 0
        for q in g:
            if "mult" in q: v = self.n * (q["mult"] - 1)
            elif "perPoint" in q: v = q["add"] + (q["max"] - q["add"]) * 0.75
            else: v = q["add"]
            best = max(best, v)
        self.n += best * 0.95
        return self

    def deep(self, x, lo, hi, secs=1.8, w=5.2):
        """Shootable gate that needs `secs` seconds of fire to max out."""
        lo, hi = self.amt(lo), self.amt(hi)
        return dict(x=x, width=w, add=lo, perPoint=round(self.dps() * secs * self.diff / (hi - lo), 2), max=hi)

    def barrel(self, x, secs, style="drum", dz=0, take=1.0, r=1.1, group=None, **reward):
        if "troops" in reward: reward["troops"] = self.amt(reward["troops"])
        self.ev(dz, kind="barrel", x=round(x, 2), hp=nice(self.dps() * secs * self.diff * 0.9), style=style,
                radius=r, reward=reward, **({"group": group} if group else {}))
        if take:
            if "troops" in reward: self.n += reward["troops"] * 0.9 * take
            if "weapon" in reward:
                if reward["weapon"] == self.w: self.m += 0.3 * take
                else: self.w = reward["weapon"]
            self.m += (reward.get("damage", 0) + reward.get("fireRate", 0)) * take
        return self

    def bomb(self, x, dz=0, power=0.5):
        return self.ev(dz, kind="barrel", x=x, hp=nice(self.dps() * 0.12), style="bomb", radius=1.0,
                       reward=dict(blast=nice(self.dps() * power)))

    def horde(self, n, secs, enemy="shambler", x=0, w=10.4, dz=0, depth=None, threat=1.0):
        """`threat` is the share of the expected squad lost if every enemy connects."""
        depth = depth or max(1.5, n / (w * DENSITY))
        rk = 1.0 if enemy == "bloater" else RK
        total = self.dps() * secs * TOUGH * self.diff * (rk if self.w == "rocket" else 1.0)
        hp = max(0.05, round(total / n / EHP[enemy], 3))
        bite = round(max(0.05, min(3.0, self.n * threat * THREAT * self.diff / n / EBITE[enemy])), 3)
        return self.ev(dz, kind="horde", enemy=enemy, count=n, x=x, width=w, depth=round(depth, 1), hpScale=hp, biteScale=bite)

    def bloat(self, n, secs=0.5, dz=0, x=0, w=8):
        return self.horde(n, secs, "bloater", x=x, w=w, dz=dz, depth=2.5, threat=0.12 * n)

    # ---- chunks. Each advances one beat.
    def pick(self, a, b, dz=None):
        """Two fixed gates. Ints and floats add troops; ('x', 2) multiplies."""
        self.go(dz)
        s = self.flip()
        def g(x, v):
            if isinstance(v, tuple): return mult(x, v[1])
            return add(x, self.amt(v) if v > 0 else -self.amt(-v))
        return self.gates(g(s * R, a), g(-s * R, b))

    def risk(self, safe, lo, hi, secs=1.8, dz=None):
        self.go(dz)
        s = self.flip()
        g = mult(-s * R, safe[1]) if isinstance(safe, tuple) else add(-s * R, self.amt(safe))
        return self.gates(self.deep(s * R, -lo, hi, secs), g)

    def trio(self, a, lo, hi, c, secs=1.8, dz=None):
        self.go(dz)
        s = self.flip()
        def g(x, v):
            if isinstance(v, tuple): return mult(x, v[1], w=3.5)
            return add(x, self.amt(v) if v > 0 else -self.amt(-v), w=3.5)
        return self.gates(g(s * 3.7, a), self.deep(0, -lo, hi, secs, w=3.5), g(-s * 3.7, c))

    def loot(self, secs=1.3, alt=None, dz=None, **rw):
        """One upgrade barrel, or a linked pair where only one can be claimed."""
        self.go(dz)
        s = self.flip()
        style = "tires" if "weapon" in rw else "drum"
        if not alt: return self.barrel(s * 2.6, secs, style, **rw)
        self.group += 1
        self.barrel(-s * 3.0, secs, "tires" if "weapon" in alt else "drum", take=0, group=self.group, **alt)
        return self.barrel(s * 3.0, secs, style, group=self.group, **rw)

    def split(self, rewards, n, secs=1.6, each=0.6, dz=None):
        """A column of barrels down one side and a horde down the other."""
        self.go(dz)
        s = self.flip()
        self.horde(n, secs, x=-s * 2.2, w=6.2, dz=4, threat=0.8)
        for i, rw in enumerate(rewards):
            self.barrel(s * 3.4, each, "tires" if "weapon" in rw else "drum", dz=i * 7, take=0.8, **rw)
        self.z += (len(rewards) - 1) * 7
        return self

    def wall(self, each, rows=2, dz=None):
        """Rows of barrels with a bomb in the middle that sets the rest off."""
        self.go(dz)
        t = self.amt(each)
        self.bomb(0, 0, power=1.2)
        for r in range(rows):
            xs = [-3.6, 3.6] if r == 0 else [-2.6, 0, 2.6]
            for x in xs:
                if r == 1 and x == 0 and rows > 2: self.bomb(0, 4, power=1.2)
                else: self.barrel(x, 0.6, dz=r * 4, take=0.8, r=1.0, troops=t)
        self.z += (rows - 1) * 4
        return self

    def surge(self, n, secs=2.6, bloaters=0, sprinters=0, bombs=0, threat=1.2, dz=None):
        """A rail-to-rail carpet."""
        self.go(dz if dz is not None else 20)
        depth = n / (10.4 * DENSITY)
        if sprinters: self.horde(sprinters, 0.6, "sprinter", depth=3, threat=0.5)
        off = 6 if sprinters else 0
        self.horde(n, secs, dz=off, depth=depth, threat=threat)
        if bloaters: self.bloat(bloaters, 0.25 * bloaters, dz=off + depth * 0.5)
        for i in range(bombs):
            self.bomb([-2.2, 2.2, 0][i % 3], off + 2 + i * 4, power=0.8)
        self.z += off + depth
        return self

    def trickle(self, n, secs=0.6, dz=8, x=0, w=9):
        return self.horde(n, secs, x=x, w=w, dz=dz, threat=0.4)

    def fill(self):
        """Light fodder in the gaps between chunks, so the road rarely sits empty."""
        evs = sorted(self.d["events"], key=lambda e: e["at"])
        marks = [(e["at"], e["at"] + (e.get("depth") or 0), e) for e in evs]
        end = 0
        for a, b, e in marks:
            gap = a - end
            if gap >= 14 and end > 30 and e["kind"] != "boss":
                self.n, self.w, self.m = self.track[id(e)]
                depth = min(6, gap - 10)
                n = int(depth * 10 * min(2.0, 0.7 + self.n / 30))
                self.z = end + 6
                self.horde(n, 0.18 * depth, w=10.2, depth=depth, threat=0.2)
            end = max(end, b)

    def boss(self, b, scale=1.0, n=200):
        self.go(22)
        self.horde(n, 3.0, dz=16, depth=11, threat=0.15)
        return self.ev(kind="boss", boss=b, hpScale=round(self.dps() / 1000 * scale, 3), squad=nice(self.n))

    def out(self, par=1.0):
        self.d["par"] = par
        print(f"{self.d['id']}: {self.z:.0f} m, {self.z / rules['advanceSpeed']:.0f} s, expected squad {self.n:.0f}, dps {self.dps():.0f}")
        self.fill()
        self.d["events"].sort(key=lambda e: e["at"])
        return self.d


def T(v): return dict(troops=v)
def W(w): return dict(weapon=w)
def D(v=0.15): return dict(damage=v)
def F(v=0.15): return dict(fireRate=v)
def X(v): return ("x", v)


def stage1():
    s = Stage(0.8, id="toll-plaza", name="Toll Plaza", subtitle="Harbor Span · Approach", startSquad=1,
              startWeapon="rifle", hint="Drag anywhere to steer")
    s.pick(4, 2, dz=16)
    s.pick(X(2), 3, dz=16)
    s.loot(0.9, dz=18, **W("rifle"))
    s.risk(4, 5, 12, 1.5, dz=24)
    s.loot(1.0, **W("minigun"))
    s.surge(110, 3.6, threat=0.6)
    s.pick(X(1.5), 8)
    s.split([T(5), T(5), D()], 60, 1.2)
    s.risk(0.25, 0.4, 0.7, 1.6)
    s.wall(0.08)
    s.surge(180, 4.0, bombs=1, threat=0.8)
    s.loot(1.1, alt=T(0.25), dz=22, **W("rocket"))
    s.surge(200, 3.4, bloaters=2, threat=0.9)
    s.risk(X(1.3), 0.4, 0.7, 1.7, dz=22)
    s.split([T(0.12), F(), T(0.12)], 100, 1.4)
    s.pick(X(1.3), 0.2)
    s.wall(0.06)
    s.surge(240, 2.6, bloaters=2, bombs=2)
    s.loot(1.1, alt=T(0.2), dz=22, **W("rocket"))
    s.risk(0.2, 0.3, 0.5, 1.7)
    s.surge(260, 2.5, bloaters=3, threat=0.7)
    s.pick(X(1.3), 0.2, dz=22)
    s.boss("foreman", 0.95)
    return s.out(par=16500)


def stage2():
    s = Stage(0.96, id="midspan", name="Midspan", subtitle="Harbor Span · Cable Run", startSquad=1, startWeapon="rifle")
    s.pick(5, 2, dz=16)
    s.pick(X(2), 4, dz=16)
    s.loot(1.0, **W("minigun"))
    s.surge(100, 2.8, sprinters=10, threat=0.7)
    s.risk(6, 6, 16, 1.5)
    s.split([T(5), D(), T(6)], 70, 1.3)
    s.trio(0.3, 0.5, 0.9, -0.3)
    s.surge(170, 2.7, bloaters=2, threat=0.9)
    s.loot(1.1, alt=T(0.25), dz=22, **W("rocket"))
    s.wall(0.07, rows=3)
    s.surge(180, 2.2, sprinters=20, bombs=1)
    s.risk(X(1.3), 0.5, 0.8, 1.8, dz=22)
    s.split([F(), T(0.12), T(0.12)], 120, 1.5)
    s.pick(X(1.3), X(0.5))
    s.surge(240, 2.6, bloaters=3)
    s.trio(0.2, 0.5, 0.7, X(1.25), dz=22)
    s.loot(1.1, alt=T(0.2), **W("rocket"))
    s.wall(0.05, rows=3)
    s.surge(280, 2.8, sprinters=25, bombs=2)
    s.risk(0.2, 0.4, 0.6, 1.8, dz=22)
    s.split([T(0.1), D(0.2), T(0.1)], 140, 1.6)
    s.surge(300, 3.0, bloaters=4)
    s.pick(X(1.3), 0.2, dz=22)
    s.boss("foreman", 1.15)
    return s.out(par=28000)


def stage3():
    s = Stage(1.0, id="north-tower", name="North Tower", subtitle="Harbor Span · The Wrecker", startSquad=1, startWeapon="rifle")
    s.pick(5, 2, dz=16)
    s.pick(X(2), 4, dz=16)
    s.loot(1.0, **W("minigun"))
    s.surge(110, 2.9, sprinters=12, threat=0.7)
    s.risk(6, 8, 18, 1.6)
    s.split([T(5), T(5), F()], 80, 1.3)
    s.pick(X(1.5), 0.3)
    s.surge(180, 2.9, bloaters=2, threat=0.9)
    s.loot(1.1, alt=T(0.25), dz=22, **W("rocket"))
    s.trio(0.25, 0.6, 0.9, -0.3)
    s.surge(200, 2.4, sprinters=24, bombs=1)
    s.wall(0.06, rows=3, dz=22)
    s.risk(X(1.3), 0.5, 0.8, 1.8)
    s.split([T(0.12), D(0.2), T(0.12)], 130, 1.5)
    s.surge(260, 2.7, bloaters=4)
    s.trio(X(1.25), 0.5, 0.7, X(0.5), dz=22)
    s.loot(1.1, alt=T(0.2), **W("rocket"))
    s.surge(300, 2.8, sprinters=30, bombs=2)
    s.wall(0.05, rows=3, dz=22)
    s.split([T(0.1), F(0.2), T(0.1)], 150, 1.6)
    s.risk(0.2, 0.5, 0.6, 1.9)
    s.surge(340, 3.0, bloaters=4, sprinters=20)
    s.pick(X(1.3), 0.2, dz=22)
    s.surge(200, 1.6, bombs=2)
    s.risk(0.15, 0.3, 0.4, 1.6, dz=22)
    s.boss("wrecker", 1.2, n=240)
    return s.out(par=38000)


content = dict(rules=rules, weapons=weapons, enemies=enemies, bosses=[foreman, wrecker],
               stages=[stage1(), stage2(), stage3()])
with open(os.path.join(ROOT, "Content", "content.json"), "w") as f:
    json.dump(content, f, indent=1)
    f.write("\n")
