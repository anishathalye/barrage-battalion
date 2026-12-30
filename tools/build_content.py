#!/usr/bin/env python3
"""Authoring script for Content/content.json.

The game and the harness read only the JSON. This script is a convenience for
laying out the handcrafted stages; edit either, but rerunning it overwrites the JSON.
"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def env(k, d): return float(os.environ.get(k, d))


rules = dict(tickRate=60, roadHalfWidth=5.5, advanceSpeed=8.0, steerSpeed=18.0, maxBodies=22,
             bodySpacing=1.0, maxSquadHalfWidth=2.05, spawnAhead=80, activateAhead=30,
             firepowerExponent=0.85, maxProjectilesPerSecond=100, barrelContactLoss=0.4,
             scorePerSoldier=10, scorePerKill=2, scorePerBarrel=100, scorePerDodge=250,
             dodgeBoost=1.75, dodgeBoostTime=3.0, aimConverge=0.45, hordeFan=float(os.environ.get("FAN", 1.6)),
             laneReach=0.8, focusBonus=env("FOCUS", 0.6), choicePace=0.55, maxAttachments=3, maxSupports=2)

weapons = [
    dict(id="rifle", name="Assault Rifle", kind="bullet", damage=2, fireRate=5, range=22, speed=55,
         spread=0.3, splash=0, knockback=1.2, maxStreams=70, structureMultiplier=1.0, levelBonus=0.3, cleave=0.9, crowdValue=1.0),
    dict(id="minigun", name="Minigun", kind="bullet", damage=1.3, fireRate=12, range=21, speed=62,
         spread=1.4, splash=0, knockback=0.8, maxStreams=100, structureMultiplier=1.0, levelBonus=0.3, cleave=1.3, crowdValue=1.1),
    dict(id="rocket", name="Rocket Launcher", kind="rocket", damage=18, fireRate=1.0, range=24, speed=32,
         spread=0.8, splash=2.0, knockback=5, maxStreams=10, structureMultiplier=1.0, levelBonus=0.3, crowdValue=1.3, heavy=True),
]

enemies = [
    dict(id="shambler", name="Shambler", behavior="shambler", hp=10, speed=2.6, radius=0.31, homing=1.2,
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
THREAT = env("THREAT", 0.8)
HEAVY = env("HEAVY", 2.0)
TOUGH = env("TOUGH", 1.6)
BOSSK = env("BOSSK", 1.3)
LOSSK = env("LOSSK", 1.15)
RK = float(os.environ.get("RK", 1.4))


def nice(v):
    v = max(1, v)
    step = 1 if v < 30 else 5 if v < 200 else 10 if v < 1000 else 50 if v < 5000 else 100
    return int(max(step, round(v / step) * step))


def add(x, v, w=5.2, **k): return dict(x=x, width=w, add=int(v), **k)
def mult(x, v, w=5.2, **k): return dict(x=x, width=w, mult=v, **k)


def boss(bid, name, phases, **k):
    # Base numbers assume 1000 dps; each stage scales them with hpScale.
    secs = k.get("secs", 20)
    return dict(id=bid, name=name, hp=1000 * secs * BOSSK, radius=2.6, engageDistance=19, minDistance=10,
                crushPerSecond=k.get("crush", 0.06), armHP=1000 * 2.5, armOffset=2.9, armRadius=1.1,
                armBreakDamage=0.15, summonScale=k.get("ss", 0.6), summonBite=k.get("bite", 0.1),
                escort="shambler", escortPerSecond=k.get("escort", 30), phases=phases,
                weakRadius=0.9, weakMultiplier=1.8, weakPeriod=3.5, exposeAfter=k.get("expose", 14), exposeRamp=0.25,
                armName=k.get("arm", "ARM"), height=k.get("height", 8.2))


def slam(w=1.5, r=1.2, loss=0.5, lanes=1, width=3.4):
    return dict(kind="slam", windup=w, recover=r, width=width, lanes=lanes, loss=round(loss * LOSSK, 2), needsArm=True)
def sweep(w=1.6, r=1.2, loss=0.5): return dict(kind="sweep", windup=w, recover=r, loss=round(loss * LOSSK, 2))
def summon(n, e="shambler", r=1.0): return dict(kind="summon", windup=0.6, recover=r, enemy=e, count=n)
def dropg(a, b, r=1.2):
    return dict(kind="dropGates", windup=0.4, recover=r,
                gates=[add(L, a), dict(x=R, width=5.2, add=0, perPoint=round(1000 * 1.2 / b, 1), max=b)])
def dropb(**rw): return dict(kind="dropBarrel", windup=0.4, recover=1.2, hp=1000, reward=rw)


foreman = boss("foreman", "The Foreman", [
    dict(below=1.0, speed=0.5, attacks=[slam(1.5, 0.8, 0.4), sweep(1.6, 0.8, 0.4), dropg(4, 8, 0.8), slam(1.4, 0.7, 0.4)]),
    dict(below=0.5, speed=0.6, attacks=[sweep(1.4, 0.7, 0.45), slam(1.3, 0.7, 0.45, 2, 3.0), dropb(troops=8), summon(60, r=0.7)]),
], secs=16, escort=55, bite=0.1, ss=1.0, crush=0.1, arm="DRILL", height=7.0, expose=13)
wrecker = boss("wrecker", "The Wrecker", [
    dict(below=1.0, speed=0.4, attacks=[slam(1.4, 0.7), sweep(1.5, 0.7), dropg(4, 8, 0.8), slam(1.3, 0.7)]),
    dict(below=0.65, speed=0.45, attacks=[slam(1.3, 0.6, 0.55, 2, 3.0), summon(40, "sprinter", r=0.6), sweep(1.4, 0.7),
                                           dropb(damage=0.15), dropg(4, 9, 0.8)]),
    dict(below=0.3, speed=0.55, attacks=[sweep(1.25, 0.6, 0.55), slam(1.15, 0.6, 0.6, 2, 3.0), sweep(1.2, 0.6, 0.55),
                                          dropg(5, 10, 0.7), summon(100, r=0.6)]),
], secs=24, expose=18, crush=0.12, escort=55, bite=0.14, ss=1.1)


class Stage:
    """Handcrafted layout built from chunks. `n` tracks the squad a decent player is
    expected to have. Prices are seconds of that squad's fire, and rewards given as
    floats are fractions of that squad."""

    def __init__(self, diff=1.0, beat=20, m=1.0, **kw):
        self.d = dict(kw, events=[])
        self.z = 0.0
        self.n = float(kw["startSquad"])
        self.w = kw["startWeapon"]
        self.m = m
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
            if "reward" in q: v = 0
            elif "mult" in q: v = self.n * (q["mult"] - 1)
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
        # The opening stretch eases in, so one early slip does not end the stage.
        ease = min(1.0, 0.55 + self.z / 400) if self.d["startSquad"] == 1 else 1.0
        total = self.dps() * secs * TOUGH * self.diff * ease * (rk if self.w == "rocket" else 1.0)
        hp = max(0.05, round(total / n / EHP[enemy], 3))
        bite = round(max(0.05, min(3.0, self.n * threat * THREAT * self.diff * ease / n / EBITE[enemy])), 3)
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
        self.horde(n, secs, x=-s * 2.8, w=5.0, dz=4 + len(rewards) * 3, threat=0.8)
        for i, rw in enumerate(rewards):
            self.barrel(s * 3.4, each, "tires" if "weapon" in rw else "drum", dz=i * 7, take=0.8, **rw)
        self.z += (len(rewards) - 1) * 7 + 6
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
        """Staggered blocks of horde. Each block packs one side of the road and leaves the
        other thin, so steering to meet or slip past each block pays off."""
        self.go(dz if dz is not None else 22)
        if sprinters: self.horde(sprinters, 0.6, "sprinter", depth=3, threat=0.5)
        off = 6 if sprinters else 0
        blocks = 2 if n < 280 else 3
        per = n // blocks
        heavy = int(per * 0.75)
        bd = max(3.0, heavy / (6.0 * DENSITY))
        s = self.flip()
        for b in range(blocks):
            z = off + b * (bd + 5)
            k = 1 / blocks
            self.horde(heavy, secs * k * 0.75, x=s * 2.3, w=6.0, dz=z, depth=bd, threat=threat * k * 0.75 * HEAVY)
            self.horde(per - heavy, secs * k * 0.25, x=-s * 3.0, w=4.4, dz=z, depth=bd, threat=threat * k * 0.25)
            nb = bloaters // blocks + (1 if b < bloaters % blocks else 0)
            if nb: self.bloat(nb, 0.25 * nb, dz=z + bd * 0.5, x=s * 2.3, w=4.5)
            if b < bombs: self.bomb(s * 2.3, z + 1.5, power=0.8)
            s = -s
        self.z += off + blocks * (bd + 5) - 5
        return self

    def trickle(self, n, secs=0.6, dz=8, x=0, w=9):
        return self.horde(n, secs, x=x, w=w, dz=dz, threat=0.4)

    def strike(self, *xs, width=4.0, loss=0.6, gap=10, dz=None, warn=1.5):
        """Telegraphed mortar strikes. A None position lands wherever the squad is."""
        self.go(dz)
        for i, x in enumerate(xs):
            k = dict(kind="strike", width=width, loss=loss, warn=warn)
            if x is not None: k["x"] = x
            self.ev(i * gap, **k)
        self.z += (len(xs) - 1) * gap
        return self

    def flank(self, n=40, secs=1.0, dz=None):
        """Sprinter packs on alternating sides. The player has to swing across to meet them."""
        self.go(dz)
        s = self.flip()
        self.horde(n, secs / 2, "sprinter", x=s * 3.4, w=3.6, depth=4, threat=0.5)
        self.horde(n, secs / 2, "sprinter", x=-s * 3.4, w=3.6, dz=12, depth=4, threat=0.5)
        self.z += 14
        return self

    def pair(self, a, b, each=0.7, dz=None):
        """Two unlinked barrels close together. Straddling them splits fire across both."""
        self.go(dz)
        s = self.flip()
        self.barrel(s * 1.2 - 1.4, each, take=0.8, **a)
        return self.barrel(s * 1.2 + 1.4, each, take=0.8, **b)

    def choose(self, *offers, dz=None, gain=0.25):
        """A row of free build choices."""
        self.go(dz if dz is not None else 26)
        w = 11.0 / len(offers)
        self.ev(kind="gates", gates=[dict(x=round(-5.5 + w * (i + 0.5), 2), width=round(w - 0.2, 2), reward=o)
                                     for i, o in enumerate(offers)])
        self.m += gain
        self.z += 6
        return self

    def sacrifice(self, cost=0.3, safe=0.1, dz=None, **reward):
        self.go(dz if dz is not None else 26)
        s = self.flip()
        self.ev(kind="gates", gates=[dict(x=s * R, width=5.2, sacrifice=cost, reward=reward), add(-s * R, self.amt(safe))])
        self.m += 0.15
        self.z += 6
        return self

    def rescue(self, unit, secs=1.0, dz=None):
        self.go(dz if dz is not None else 22)
        s = self.flip()
        self.barrel(s * 2.2, secs, "cage", r=1.4, support=unit)
        self.m += 0.35
        return self

    def fill(self):
        """Light fodder in the gaps between chunks, so the road rarely sits empty."""
        evs = sorted(self.d["events"], key=lambda e: e["at"])
        marks = [(e["at"], e["at"] + (e.get("depth") or 0), e) for e in evs]
        end = 0
        for a, b, e in marks:
            gap = a - end
            special = e["kind"] == "strike" or any("reward" in g for g in e.get("gates", []))
            if gap >= 16 and end > 30 and e["kind"] != "boss" and not special:
                self.n, self.w, self.m = self.track[id(e)]
                depth = min(5, gap - 13)
                n = int(depth * 10 * min(2.0, 0.7 + self.n / 30))
                self.z = end + 10
                self.horde(n, 0.1 * depth, w=10.2, depth=depth, threat=0.08)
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


def A(a="*"): return dict(attachment=a)
def P(p="*"): return dict(perk=p)
def U(u="*"): return dict(support=u)


def att(i, kind, name, icon, desc, power, value, **k):
    return dict(id=i, kind=kind, name=name, icon=icon, desc=desc, power=power, value=value, **k)


attachments = [
    att("incendiary", "incendiary", "Incendiary", "flame.fill", "Hits set enemies burning. Shock detonates them.", 0.4, 0.25, duration=2.0),
    att("cryo", "cryo", "Cryo", "snowflake", "Hits chill and slow enemies. Heavy hits shatter them.", 0.4, 0.2, duration=2.5),
    att("shock", "shock", "Shock", "bolt.fill", "Hits arc to nearby enemies. Detonates burning ones.", 0.15, 0.25, count=2, radius=3.0),
    att("ricochet", "ricochet", "Ricochet", "arrow.triangle.branch", "Bullets bounce on to another enemy.", 0.5, 0.2, count=1, radius=4.0),
    att("split", "split", "Split Shot", "arrow.up.left.and.arrow.down.right", "Every shot fires an extra round to the side.", 0.35, 0.25),
    att("impact", "impact", "High Impact", "burst.fill", "Heavy rounds: +20% damage. Shatters chilled enemies.", 0.2, 0.25),
]
reactions = dict(shatter=0.6, shatterRadius=1.6, detonate=0.6, detonateRadius=2.0, bossShare=0.15)


def perk(i, kind, name, icon, desc, power, value, **k):
    return dict(id=i, kind=kind, name=name, icon=icon, desc=desc, power=power, value=value, **k)


perks = [
    perk("countermand", "countermand", "Countermand", "arrow.uturn.up", "The first red gate you take each stage turns blue.", 1, 0.25),
    perk("laststand", "lastStand", "Last Stand", "flag.fill", "Double damage while you have fewer than 20 soldiers.", 2.0, 0.15, threshold=20),
    perk("reserves", "reserves", "Reserves", "shield.lefthalf.filled", "Gain armor now. Soldiers beyond 250 become armor worth 1.5 each.", 1.5, 0.2, threshold=250),
    perk("recruiter", "recruiter", "Recruiter", "person.3.fill", "Blue gates give 25% more soldiers.", 0.25, 0.3),
    perk("salvage", "salvage", "Salvage Crew", "wrench.and.screwdriver.fill", "+50% damage to barrels.", 0.5, 0.2),
    perk("banker", "banker", "Gate Banker", "chart.line.uptrend.xyaxis", "Shootable gates climb 60% faster.", 0.6, 0.25),
    perk("sidestep", "sidestep", "Sidestep", "figure.run", "The damage boost after a dodge lasts twice as long.", 1.0, 0.2),
    perk("frenzy", "frenzy", "Frenzy", "hare.fill", "Kill streaks raise fire rate, up to +40%.", 0.002, 0.25, threshold=0.4),
    perk("demolitions", "demolitions", "Demolitions", "sparkles", "Explosions are 35% bigger and stronger.", 0.35, 0.2),
    perk("catalyst", "catalyst", "Catalyst", "atom", "Shatter and Detonate deal double damage.", 1.0, 0.2),
    perk("bloodpact", "bloodPact", "Blood Pact", "drop.fill", "Sacrifice gates cost half as many soldiers.", 0.5, 0.15),
    perk("rally", "rally", "Rally", "megaphone.fill", "Every 150 kills recruits 5% more soldiers.", 0.05, 0.25, threshold=150),
    perk("giantslayer", "giantSlayer", "Giant Slayer", "scope", "+35% damage to bosses.", 0.35, 0.25),
    perk("bulwark", "bulwark", "Bulwark", "shield.fill", "Lose 30% fewer soldiers to the horde.", 0.3, 0.25),
]

supports = [
    dict(id="volt", name="Sgt. Volt", icon="bolt.shield.fill", slot="flank",
         desc="Hero at your front. Her arc cannon shocks crowds and detonates burning enemies.",
         share=0.2, minDPS=40, fireRate=3, range=20, splash=3.5, shock=True, radius=0.6, value=0.4),
    dict(id="tank", name="Bulldog Tank", icon="shield.checkered", slot="front",
         desc="Leads the charge. Soaks up bites and fires heavy shells that shatter chilled enemies.",
         share=0.2, minDPS=40, fireRate=0.8, range=22, splash=2.4, heavy=True, armor=0.25, regen=0.03, radius=1.3, value=0.45),
]


def stage1():
    s = Stage(env("D1", 0.95), id="toll-plaza", name="Toll Plaza", subtitle="Harbor Span · Approach", startSquad=1,
              startWeapon="rifle", hint="Drag anywhere to steer", look=0)
    s.pick(4, 2, dz=16)
    s.pick(X(2), 3, dz=16)
    s.loot(0.9, dz=18, **W("rifle"))
    s.risk(4, 5, 14, 1.6, dz=24)
    s.loot(1.0, **W("minigun"))
    s.surge(110, 3.6, threat=0.7)
    s.pick(X(1.5), 8)
    s.split([T(5), T(5), D()], 60, 1.2)
    s.risk(0.2, 0.4, 0.8, 1.8)
    s.wall(0.08)
    s.surge(180, 4.0, bombs=1, threat=0.9)
    s.loot(1.1, alt=T(0.25), dz=22, **W("rocket"))
    s.strike(None, dz=16)
    s.surge(200, 3.4, bloaters=2, threat=1.0)
    s.risk(X(1.2), 0.4, 0.8, 1.9, dz=22)
    s.split([T(0.12), F(), T(0.12)], 100, 1.4)
    s.pair(T(0.1), T(0.1))
    s.surge(240, 2.6, bloaters=2, bombs=2)
    s.loot(1.1, alt=T(0.2), dz=22, **W("rocket"))
    s.risk(0.15, 0.3, 0.6, 1.9)
    s.strike(-2.75, 2.75, width=5.5, gap=14, dz=16)
    s.surge(260, 2.5, bloaters=3, threat=0.8)
    s.pick(X(1.15), 0.1, dz=22)
    s.boss("foreman", 1.0)
    return s.out(par=env("PAR1", 19000))


def stage2():
    s = Stage(env("D2", 1.12), id="midspan", name="Midspan", subtitle="Harbor Span · Cable Run", startSquad=1, startWeapon="rifle", look=1)
    s.pick(5, 2, dz=16)
    s.pick(X(2), 4, dz=16)
    s.loot(1.0, **W("minigun"))
    s.surge(100, 2.8, sprinters=10, threat=0.8)
    s.risk(5, 6, 18, 1.7)
    s.split([T(5), D(), T(6)], 70, 1.3)
    s.trio(0.25, 0.5, 1.0, -0.3, 1.9)
    s.surge(170, 2.7, bloaters=2, threat=1.0)
    s.loot(1.1, alt=T(0.25), dz=22, **W("rocket"))
    s.strike(None, None, gap=14, dz=16)
    s.wall(0.05, rows=3)
    s.flank(30, 1.2)
    s.risk(X(1.2), 0.5, 0.9, 2.0, dz=22)
    s.split([F(), T(0.12), T(0.12)], 120, 1.5)
    s.pick(X(1.3), X(0.5))
    s.surge(240, 2.6, bloaters=3)
    s.trio(0.15, 0.5, 0.8, X(1.2), 2.0, dz=22)
    s.loot(1.1, alt=T(0.12), **W("rocket"))
    s.surge(280, 2.8, sprinters=25, bombs=2)
    s.risk(0.1, 0.4, 0.5, 2.0, dz=22)
    s.strike(-2.75, 2.75, None, width=5.0, gap=13, dz=16)
    s.split([T(0.1), D(0.2), T(0.1)], 140, 1.6)
    s.surge(300, 3.0, bloaters=4)
    s.strike(None, width=5.0, dz=16)
    s.pick(X(1.15), 0.1, dz=22)
    s.boss("foreman", 1.15)
    return s.out(par=env("PAR2", 27000))


def stage3():
    s = Stage(env("D3", 1.22), id="north-tower", name="North Tower", subtitle="Harbor Span · The Wrecker", startSquad=1, startWeapon="rifle", look=2)
    s.pick(5, 2, dz=16)
    s.pick(X(2), 4, dz=16)
    s.loot(1.0, **W("minigun"))
    s.surge(110, 2.9, sprinters=12, threat=0.8)
    s.risk(5, 8, 20, 1.8)
    s.split([T(5), T(5), F()], 80, 1.3)
    s.pick(X(1.5), 0.3)
    s.surge(180, 2.9, bloaters=2, threat=1.0)
    s.loot(1.1, alt=T(0.25), dz=22, **W("rocket"))
    s.trio(0.2, 0.6, 1.0, -0.3, 2.0)
    s.flank(36, 1.3)
    s.wall(0.04, rows=3, dz=22)
    s.risk(X(1.2), 0.5, 0.9, 2.0)
    s.strike(None, -2.75, width=5.0, gap=13, dz=16)
    s.split([T(0.12), D(0.2), T(0.12)], 130, 1.5)
    s.surge(260, 2.7, bloaters=4)
    s.trio(X(1.2), 0.5, 0.8, X(0.5), 2.0, dz=22)
    s.loot(1.1, alt=T(0.2), **W("rocket"))
    s.strike(None, 2.75, width=5.0, gap=12, dz=16)
    s.surge(300, 2.8, sprinters=30, bombs=2)
    s.split([T(0.1), F(0.2), T(0.1)], 150, 1.6)
    s.risk(0.1, 0.5, 0.5, 2.0)
    s.strike(2.75, -2.75, None, width=5.0, gap=12, dz=16)
    s.surge(340, 3.0, bloaters=4, sprinters=20)
    s.pick(X(1.15), 0.1, dz=22)
    s.boss("wrecker", 1.15, n=240)
    return s.out(par=env("PAR3", 30000))


# ---- The run. Later stages lean on flat gates, so a battered squad can recover and a
# strong one keeps its lead without snowballing out of reach.

def route(depth, threat, tt, rt, nxt=None, spoils=None):
    r = dict(depth=depth, threat=threat, threatText=tt, rewardText=rt)
    if threat >= 3: r["scoreMult"] = 2.0
    if nxt: r["next"] = nxt
    if spoils: r["spoils"] = spoils
    return r


def run1():
    s = Stage(env("R1", 1.1), id="run-onramp", name="On-Ramp", subtitle="Run · Stage 1", startSquad=1, startWeapon="rifle",
              hint="Drag anywhere to steer", look=0,
              route=route(0, 1, "Light hordes", "Starter kit", ["run-supply", "run-gauntlet"], [P(), P(), P()]))
    s.pick(5, 3, dz=14)
    s.pick(X(2), 4, dz=14)
    s.choose(A("incendiary"), A("cryo"), dz=24)
    s.surge(70, 2.6, threat=0.5, dz=14)
    s.choose(P("recruiter"), P("frenzy"), P("countermand"), dz=22)
    s.loot(0.9, dz=20, **W("minigun"))
    s.risk(5, 5, 15, 1.6)
    s.rescue("tank", 0.9)
    s.surge(140, 3.2, threat=0.8)
    s.sacrifice(0.3, 0.2, damage=0.5)
    s.split([T(0.2), F(), T(0.2)], 80, 1.3)
    s.strike(None, dz=16)
    s.wall(0.08)
    s.surge(200, 3.0, bloaters=2, bombs=1, threat=1.0)
    s.risk(0.25, 0.4, 0.8, 1.9, dz=22)
    s.boss("foreman", env("RB", 2.0), n=150)
    return s.out(par=8000)


def run2a(n, m):
    s = Stage(env("R2", 1.35), m=m, id="run-supply", name="Supply Lane", subtitle="Run · Stage 2", startSquad=n, startWeapon="minigun", look=1,
              route=route(1, 1, "Light hordes, few strikes", "Extra troops, a perk, and a support unit", ["run-anchorage", "run-breach"], [A(), A(), A()]))
    s.pick(0.2, 0.1, dz=24)
    s.surge(140, 2.6, threat=0.8)
    s.choose(A(), A(), A(), dz=22)
    s.loot(1.0, alt=T(0.2), dz=20, **W("rocket"))
    s.split([T(0.1), T(0.1), D()], 100, 1.4)
    s.rescue("*", 0.9)
    s.risk(0.1, 0.3, 0.4, 1.8)
    s.surge(200, 2.8, bloaters=2, bombs=1, threat=1.0)
    s.choose(P(), P(), P(), dz=22)
    s.wall(0.04)
    s.strike(-2.75, 2.75, width=5.5, gap=14, dz=16)
    s.pair(T(0.08), F())
    s.surge(240, 2.8, bloaters=2, threat=1.0)
    s.pick(0.15, 0.08, dz=22)
    s.boss("foreman", env("RB", 2.0))
    return s.out(par=12000)


def run2b(n, m):
    s = Stage(env("R2", 1.35) * env("ELITE", 1.15), m=m, id="run-gauntlet", name="The Gauntlet", subtitle="Run · Stage 2", startSquad=n,
              startWeapon="minigun", look=3,
              route=route(1, 3, "Sprinters and mortar fire", "Two perks, a support unit, double score", ["run-anchorage", "run-breach"], [A(), A(), A()]))
    s.pick(0.2, 0.1, dz=24)
    s.flank(30, 1.2)
    s.choose(A(), A(), A(), dz=22)
    s.surge(180, 2.8, sprinters=20, threat=1.1)
    s.choose(P(), P(), P(), dz=22)
    s.strike(None, None, gap=13, dz=16)
    s.rescue("*", 1.1)
    s.sacrifice(0.3, 0.1, fireRate=0.5)
    s.surge(240, 3.0, bloaters=3, threat=1.2)
    s.risk(0.15, 0.5, 0.7, 2.0, dz=22)
    s.choose(P(), P(), P())
    s.loot(1.1, alt=D(0.25), dz=20, **W("rocket"))
    s.strike(-2.75, 2.75, None, width=5.0, gap=12, dz=16)
    s.surge(280, 3.0, sprinters=25, bloaters=2, threat=1.2)
    s.pick(0.2, -0.2, dz=22)
    s.boss("foreman", env("RB", 2.0) * 1.15)
    return s.out(par=16000)


def run3a(n, m):
    s = Stage(env("R3", 1.4), m=m, id="run-anchorage", name="Anchorage", subtitle="Run · Stage 3", startSquad=n, startWeapon="rocket", look=2,
              route=route(2, 2, "Heavy hordes", "Reinforcements before the Wrecker"))
    s.pick(0.15, 0.08, dz=24)
    s.surge(200, 2.8, bloaters=2, threat=1.0)
    s.choose(P(), P(), P(), dz=22)
    s.split([T(0.06), D(), T(0.06)], 140, 1.5)
    s.wall(0.02, rows=2)
    s.risk(0.08, 0.3, 0.3, 2.0)
    s.surge(280, 3.0, bloaters=3, bombs=2)
    s.sacrifice(0.3, 0.1, damage=0.5)
    s.strike(None, 2.75, width=5.0, gap=13, dz=16)
    s.loot(1.1, alt=T(0.2), **W("rocket"))
    s.surge(320, 3.0, bloaters=4, sprinters=20)
    s.pick(0.15, 0.08, dz=22)
    s.boss("wrecker", env("RB", 2.0), n=240)
    return s.out(par=20000)


def run3b(n, m):
    s = Stage(env("R3", 1.4) * env("ELITE", 1.15), m=m, id="run-breach", name="The Breach", subtitle="Run · Stage 3", startSquad=n,
              startWeapon="rocket", look=3,
              route=route(2, 3, "Barrage and bloaters", "Two perks, an attachment, double score"))
    s.pick(0.15, 0.08, dz=24)
    s.flank(40, 1.3)
    s.choose(P(), P(), P(), dz=22)
    s.surge(260, 3.0, bloaters=4, threat=1.2)
    s.strike(None, -2.75, 2.75, width=5.0, gap=12, dz=16)
    s.choose(A(), A(), A())
    s.risk(0.15, 0.5, 0.7, 2.0)
    s.surge(300, 3.0, sprinters=30, bloaters=3, threat=1.3)
    s.choose(P(), P(), P(), dz=22)
    s.sacrifice(0.3, 0.1, damage=0.6)
    s.strike(2.75, None, width=5.5, gap=12, dz=16)
    s.surge(340, 3.2, bloaters=5, bombs=2, threat=1.3)
    s.pick(0.15, -0.25, dz=22)
    s.boss("wrecker", env("RB", 2.0) * 1.15, n=240)
    return s.out(par=28000)


N2, M2 = int(env("N2", 70)), env("M2", 2.6)
N3, M3 = int(env("N3", 180)), env("M3", 3.6)
content = dict(rules=rules, weapons=weapons, enemies=enemies, bosses=[foreman, wrecker],
               attachments=attachments, perks=perks, supports=supports, reactions=reactions,
               run=dict(name="Harbor Breakout", start="run-onramp", length=3, par=int(env("RPAR", 75000))),
               stages=[stage1(), stage2(), stage3(), run1(), run2a(N2, M2), run2b(N2, M2), run3a(N3, M3), run3b(N3, M3)])
for s in content["stages"]: s["par"] = int(s["par"])
with open(os.environ.get("OUT", os.path.join(ROOT, "Content", "content.json")), "w") as f:
    json.dump(content, f, indent=1)
    f.write("\n")
