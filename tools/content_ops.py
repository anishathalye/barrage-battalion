"""Handcrafted Operations. Each one teaches a mechanic with a fixed loadout."""
import json, os
import content_mastery as M
from content_run import env

# Par and goal numbers measured with the autoplay harness.
CAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ops_cal.json")


def build(B, names):
    T, W, D, F, X, A, P, U = B.T, B.W, B.D, B.F, B.X, B.A, B.P, B.U
    add, L, R = B.add, B.L, B.R
    spec, roller, doors, vent, flare, pod, ambush, lesson = M.spec, M.roller, M.doors, M.vent, M.flare, M.pod, M.ambush, M.lesson
    cal = json.load(open(CAL)) if os.path.exists(CAL) else {}
    out = []

    def op(i, name, region, lesson_, brief, goal, n=40, w="rifle", kit=(), diff=1.0, look=0, cmd=None, rules=None, terrain=None):
        m = 1.0 + sum(k.get("damage", 0) + k.get("fireRate", 0) + (0.2 if "attachment" in k or "perk" in k else 0)
                      + (0.3 if "support" in k else 0) for k in kit)
        k = len(out)
        o = dict(lesson=lesson_, brief=brief, chapter=region, goal=goal, hold=1.7, fury=round(0.1 + 0.03 * k, 2))
        if kit: o["kit"] = list(kit)
        if cmd: o["commander"] = cmd
        if rules: o["rules"] = rules
        s = B.Stage(diff * (1.2 + 0.015 * k) * env("OD", 1.0) * cal.get(i, {}).get("diff", 1.0), m=m, id=i, name=name,
                    subtitle=f"{names[region]} · {lesson_}", startSquad=n, startWeapon=w, look=look, region=region, op=o)
        s.biteCap = 6.0
        if terrain: s.d["terrain"] = terrain
        return s

    def G(stat, goal, desc, most=False):
        g = dict(stat=stat, goal=goal, desc=desc)
        if most: g["atMost"] = True
        return g

    def done(s, boss, scale=1.0, champ=False, more=None):
        # A closing stretch mixes the lesson with the region's other hazards.
        k = len(out)
        s.risk(0.15, 0.35, 0.55) if k % 2 else s.trio(0.2, 0.4, 0.6, 0.1)
        if more: more()
        [lambda: s.surge(240, 2.8, bloaters=2), lambda: B.pincer(s, 220, 2.6, 1.1), lambda: B.powder(s, 220, 2.6, 1.1),
         lambda: B.stampede(s, 220, 2.4, 1.1)][k % 4]()
        s.split([T(0.1), D(0.15) if k % 2 else F(0.15), T(0.1)], 130, 1.6)
        [lambda: s.wall(0.04), lambda: s.flank(40, 1.4), lambda: s.pair(T(0.12), D(0.15))][k % 3]()
        if more: more()
        s.surge(300, 3.0, bloaters=3, sprinters=20 if k % 2 else 0)
        s.pick(0.15, 0.08, dz=22)
        s.boss(boss, scale * env("OB", 1.5) * cal.get(s.d["id"], {}).get("boss", 1.0))
        if champ: M.last(s, elites=1)
        c = cal.get(s.d["id"], {})
        g = s.d["op"]["goal"]
        if "goal" in c:
            g["desc"] = g["desc"].replace(str(g["goal"]), str(c["goal"]), 1); g["goal"] = c["goal"]
        out.append(s.out(par=c.get("par", 20000)))

    def say(s, t, ahead=0): lesson(s, t, ahead)

    def fight(s, e, k, secs, crowd=120, cs=1.4, behind=8, gap=12, x=0, w=7, threat=None):
        """Specials with a crowd. `behind` < 0 puts the specials in front."""
        s.go(22)
        s.horde(crowd, cs, w=9, dz=max(0, -behind), depth=8, threat=0.9)
        if k > 1 and gap and e in ("leaper", "burrower", "charger"):
            for j in range(k):
                spec(s, e, 1, secs / k, x=(2.6 if j % 2 else -2.6), w=1.5, dz=max(0, behind) + j * gap, depth=1, threat=threat)
            s.z += max(0, behind) + (k - 1) * gap + 6
        else:
            spec(s, e, k, secs, x=x, w=w, dz=max(0, behind), depth=2.5, threat=threat)
            s.z += abs(behind) + 8

    def wreck(s, x, dz=0, w=2.0, ln=10.0): s.ev(dz, kind="obstacle", obstacle="wreck", x=x, width=w, depth=ln)
    def spikes(s, x, dz=0, w=3.2): s.ev(dz, kind="obstacle", obstacle="spikes", x=x, width=w, depth=3.0, loss=0.2)
    def amp(s, x, dz=0, m=1.6, slide=0): s.ev(dz, kind="amp", x=x, width=3.6, hpScale=m, depth=slide)
    def lane(s, x, v, dz):
        s.ev(dz, kind="gates", gates=[add(x, s.amt(v), w=4.0)]); s.n += s.amt(v) * 0.6
    def gamble(s, safe, v, dz=20):
        s.go(dz); k = s.flip(); n0 = s.n
        s.gates(add(-k * R, s.amt(safe)), M.mystery(s, k * R, v))
        s.n = n0 * (1 + v * 0.8 if v > 0 else 1 + safe * 0.3)
    def grow(s, k=0.3): s.pick(k, k * 0.4, dz=18)

    # ---- Harbor
    s = op("op-harbor4", "Dry Dock", "harbor", "Elemental reactions",
           "Combine fire and lightning. Shock detonates burning enemies and takes their neighbors with them.",
           G("reactions", 180, "Set off 180 reactions"), n=50, w="minigun", kit=[A("incendiary")], look=4)
    say(s, "Your rounds set enemies on fire", 2); grow(s)
    s.surge(120, 2.0, threat=0.8)
    say(s, "Take Shock to detonate burning enemies", 6); s.choose(A("shock"), D(0.1))
    s.surge(200, 2.2, threat=0.9); s.risk(0.15, 0.3, 0.5)
    B.powder(s, 200, 2.0, 0.9); s.choose(P("catalyst"), P("wildfire"))
    s.split([T(0.12), D(0.15), T(0.12)], 120, 1.5); s.surge(280, 3.0, bloaters=3)
    s.trio(0.2, 0.4, 0.6, -0.2); say(s, "The Dredger floods half the road. Move to dry ground", 8)
    s.surge(260, 2.6, sprinters=20)
    done(s, "dredger", more=lambda: s.strike(None, dz=16))

    # ---- Desert
    s = op("op-desert1", "Sandstorm Crossing", "desert", "Wrecks and spikes",
           "Wrecks split the highway into lanes. Commit early and steer around the spikes.",
           G("roadLost", 12, "Lose at most 12 soldiers to hazards", True), n=40, w="minigun", terrain="open")
    say(s, "Steer around the spikes", 2); grow(s)
    s.go(22); spikes(s, -3.6); spikes(s, 3.6, 18); spikes(s, -3.6, 36); s.z += 38
    grow(s); say(s, "Pick a lane before the wreck", 8)
    s.go(22); wreck(s, 0, ln=16); s.barrel(3.2, 0.6, dz=6, take=0.7, **D(0.2)); s.barrel(3.2, 0.5, dz=14, take=0.7, **T(0.1))
    s.horde(90, 1.3, x=-3.2, w=4, dz=6, depth=8, threat=0.7); lane(s, -3.2, 0.25, 18); s.z += 20
    s.surge(180, 2.4, threat=1.0)
    s.go(22); wreck(s, 4.3, ln=8); s.horde(80, 1.0, x=-2, w=6, dz=8, depth=5, threat=0.6)
    wreck(s, -4.3, 22, ln=8); s.horde(80, 1.0, x=2, w=6, dz=30, depth=5, threat=0.6); s.z += 36
    s.risk(0.15, 0.3, 0.5); s.choose(A("incendiary"), A("cryo"), A("shock"))
    s.go(22); wreck(s, 0, ln=12); spikes(s, 3.3, 2, w=4.0)
    s.horde(100, 1.3, x=-3.2, w=4, dz=10, depth=8, threat=0.8); s.z += 20
    say(s, "Shoot through the amplifier to hit harder", 6)
    s.go(22); amp(s, 2.5); s.horde(200, 2.6, dz=14, depth=12, threat=1.0); s.z += 26
    s.loot(1.0, alt=T(0.2), **W("minigun")); s.surge(240, 2.6, bloaters=2)
    done(s, "foreman", 1.2, more=lambda: (s.go(20), spikes(s, 3.6), spikes(s, -3.6, 18), s.go(20)))

    s = op("op-desert2", "Shield Line", "desert", "Breaking shields",
           "Riot shields stop bullets. Lob grenades over them and freeze the crowd to shatter it.",
           G("reactions", 175, "Shatter 175 chilled enemies"), n=50, w="grenade", kit=[A("cryo")], look=1, terrain="canyon")
    say(s, "Grenades fly over shields", 2); grow(s)
    fight(s, "riot", 5, 0.5, behind=-5); s.risk(0.15, 0.3, 0.5)
    say(s, "Blasts shatter chilled enemies", 6); fight(s, "riot", 6, 0.6, crowd=160, cs=1.8, behind=-5)
    s.choose(P("cryostasis"), P("shrapnel"), P("demolitions"))
    fight(s, "riot", 5, 0.5, behind=-4, x=2.6, w=4); s.horde(80, 0.8, x=-2.8, w=4, dz=4, depth=6, threat=0.6); s.z += 10
    s.split([T(0.12), F(0.15), T(0.12)], 120, 1.5)
    fight(s, "riot", 8, 0.8, crowd=200, cs=2.2, behind=-5); s.trio(0.2, 0.4, 0.6, 0.1)
    s.loot(1.0, alt=D(0.2), **W("grenade")); fight(s, "riot", 8, 0.8, crowd=220, cs=2.4, behind=-5)
    done(s, "hijacker", more=lambda: fight(s, "riot", 6, 0.6, crowd=160, cs=1.8, behind=-5))

    s = op("op-desert3", "Sinkhole Flats", "desert", "Burrowers and chargers",
           "Burrowers erupt under the squad and chargers stampede down lanes. Read the marks and move.",
           G("survivors", 200, "Finish with 200 soldiers"), n=50, w="sniper", kit=[P("minelayer")], look=2, diff=1.05)
    say(s, "Leave the mark when a burrower tunnels", 2); grow(s)
    fight(s, "burrower", 2, 0.8, gap=18); s.risk(0.15, 0.3, 0.5)
    say(s, "Dodging drops a mine", 6); fight(s, "charger", 2, 1.2, gap=18, threat=0.12)
    s.choose(P("sidestep"), P("airstrike"), P("hunter")); fight(s, "burrower", 3, 1.2, gap=16)
    s.loot(1.0, alt=T(0.2), **W("sniper")); fight(s, "charger", 3, 1.6, gap=14, threat=0.12)
    s.trio(0.2, 0.4, 0.6, -0.2); pod(s, -2.8, 16); pod(s, 2.8, 28); s.z += 30
    fight(s, "burrower", 2, 0.8, crowd=180, cs=2.0, gap=18)
    done(s, "broodmother", more=lambda: fight(s, "burrower", 2, 0.8, gap=18))

    s = op("op-desert4", "Smugglers' Mile", "desert", "Contraband and sacrifice",
           "The Quartermaster deals in dangerous goods. Every piece of contraband has a price.",
           G("sacrifices", 3, "Take all 3 sacrifice gates"), n=60, w="shotgun", cmd="quartermaster", look=3, diff=1.05, terrain="junk")
    say(s, "Contraband is strong and has a drawback", 2); grow(s)
    s.choose(P("glass"), P("hotbarrel"), P("shortfuse")); s.surge(180, 2.6, threat=1.0)
    say(s, "Sacrifice soldiers for lasting power", 6); s.sacrifice(0.25, 0.15, damage=0.5)
    s.wall(0.05, rows=3); B.stampede(s, 200, 2.2, 1.0)
    s.loot(1.0, alt=T(0.25), **F(0.3)); fight(s, "spitter", 3, 0.6, crowd=140, behind=12)
    s.sacrifice(0.25, 0.15, perk="gambit"); s.surge(260, 3.0, bloaters=3)
    s.choose(P("blackmarket"), P("famine"), dict(share=0.2)); s.sacrifice(0.2, 0.15, fireRate=0.45)
    s.surge(300, 3.2, bloaters=3, sprinters=20)
    done(s, "wrecker", more=lambda: fight(s, "spitter", 3, 0.6, crowd=140, behind=12))

    # ---- Frost
    s = op("op-frost1", "First Snow", "frost", "Rolling hazards",
           "Giant tires roll down the pass. Slip past them and catch the gates sliding on the ice.",
           G("evaded", 13, "Evade 13 rolling hazards"), n=40, w="disc", look=0)
    say(s, "Dodge the rolling tires", 2); grow(s)
    s.go(20); roller(s, 0.5); roller(s, -3.2, 14); roller(s, 3.2, 28); s.z += 32
    say(s, "Gates slide on the ice", 6); s.go(20); s.gates(M.slider(s, 0, 0.35, slide=3.2, sp=1.1))
    s.surge(160, 2.2, threat=0.9)
    s.go(20); roller(s, 3.2); roller(s, -3.2, 16); roller(s, 3.2, 32); roller(s, -3.2, 48); s.z += 52
    s.choose(P("overkill"), P("executioner"), P("momentum"))
    say(s, "Catch the barrels rolling downhill", 6); s.go(20)
    for i, rw in enumerate((T(0.12), D(0.15), T(0.12))): M.rolling(s, (2.4, -2.4, 1.0)[i], 0.45, dz=i * 12, **rw)
    s.z += 30; s.surge(220, 2.6, bloaters=2)
    s.go(20); roller(s, -4.0, w=2.6); roller(s, 4.0, w=2.6); roller(s, 0, 18); s.z += 22
    s.risk(0.15, 0.3, 0.5); s.surge(240, 2.6, sprinters=20)
    done(s, "plowman", 0.9, more=lambda: (s.go(20), roller(s, -3.2), roller(s, 3.2, 16), s.go(20)))

    s = op("op-frost2", "Thaw", "frost", "Fire against leapers",
           "Burn through the frozen horde at close range. Leapers pounce over your front ranks.",
           G("survivors", 200, "Finish with 200 soldiers"), n=60, w="flamer", kit=[P("closequarters")], look=1, diff=1.05)
    say(s, "Flames are short-ranged and set crowds burning", 2); grow(s)
    s.surge(200, 2.6, threat=1.0); s.risk(0.15, 0.3, 0.5)
    say(s, "Kill leapers before they jump, or step aside", 6); fight(s, "leaper", 3, 1.0, gap=16)
    s.choose(P("pyromaniac"), P("napalm"), P("wildfire")); fight(s, "leaper", 3, 1.0, gap=16)
    s.split([T(0.12), D(0.15), T(0.12)], 120, 1.5)
    s.go(20); roller(s, -3.0, 4, "snowball"); s.horde(140, 1.6, x=-2.5, w=5.5, dz=8, depth=10, threat=0.8); s.z += 20
    fight(s, "leaper", 3, 1.0, crowd=160, cs=1.8, gap=16); s.loot(1.0, alt=T(0.2), **W("flamer"))
    s.surge(300, 3.2, bloaters=3)
    done(s, "hijacker", more=lambda: fight(s, "leaper", 2, 0.8, gap=18))

    s = op("op-frost3", "Avalanche", "frost", "Using the terrain",
           "Snowballs flatten the horde too. Lure the crowd into their path, then get clear.",
           G("survivors", 260, "Finish with 260 soldiers"), n=60, w="tesla", kit=[A("concussive")], look=1, diff=1.1)
    def slide(x, n=160):
        s.go(22); s.horde(n, 2.0, x=x * 0.8, w=5.5, dz=6, depth=12, threat=1.0); roller(s, x, 6, "snowball"); s.z += 20
    say(s, "Snowballs crush enemies in their lane", 2); grow(s); slide(3.0)
    s.risk(0.15, 0.3, 0.5); slide(-3.0); s.choose(P("domino"), P("conductor"), P("decoy"))
    fight(s, "screamer", 2, 0.5, crowd=180, cs=2.0, behind=10); slide(3.0, 200)
    s.loot(1.0, alt=T(0.2), **D(0.3)); slide(-3.0, 200); s.trio(0.2, 0.4, 0.6, -0.2)
    fight(s, "leaper", 2, 0.8, crowd=180, cs=2.0, gap=18)
    done(s, "bruiser", more=lambda: slide(3.0 * s.flip(), 200))

    s = op("op-frost4", "Whiteout", "frost", "Champions",
           "Lead the Ranger's elite fireteam up the summit against a champion Plowman.",
           G("staggers", 2, "Stagger the boss 2 times"), n=80, w="sniper", cmd="ranger", kit=[A("impact"), P("marksman")], look=2, diff=1.1)
    say(s, "The Ranger turns extra recruits into veterancy", 2); grow(s)
    fight(s, "leaper", 2, 0.8, gap=18); s.go(20); roller(s, 3.2); roller(s, -3.2, 16); s.z += 20
    s.choose(P("hunter"), P("overwatch"), P("quarry")); s.surge(240, 2.8, bloaters=3)
    s.go(20); s.gates(M.slider(s, -2.2, 0.3), M.slider(s, 2.2, -0.2)); s.risk(0.15, 0.3, 0.5)
    M.elites(s, 3, "regen", 1.2, dz=20); s.z += 24; say(s, "Green elites regenerate. Keep firing", -6)
    s.loot(1.0, alt=T(0.2), **W("sniper")); fight(s, "charger", 2, 1.4, crowd=180, cs=2.0, gap=18, threat=0.12)
    say(s, "Hit the weak point to stagger the champion", 8)
    done(s, "plowman", champ=True, more=lambda: fight(s, "leaper", 2, 0.8, gap=18))

    # ---- City
    s = op("op-city1", "Lights Out", "city", "Darkness and flares",
           "The city is dark. Shoot flares to read the gates ahead and stun the horde.",
           G("flares", 6, "Light all 6 flares"), n=50, w="seeker", look=0)
    def lit(x=2.8):
        s.go(18); flare(s, x); s.z += 4
    def blind(v=30):
        s.go(18); k = s.flip()
        s.gates(add(-3.7 * k, s.amt(-0.2), w=3.5), add(0, s.amt(0.1), w=3.5), add(3.7 * k, s.amt(v / 100), w=3.5))
    say(s, "Shoot flares to light the road", 2); lit(); blind()
    s.surge(160, 2.2, threat=0.9); lit(-2.8); s.pick(0.3, -0.2, dz=16)
    say(s, "Ambushes come from the side", 6); s.go(20); ambush(s); ambush(s, dz=18, x=-2.5); s.z += 22
    s.choose(P("spotlight"), P("quarry"), P("executioner")); lit(0); s.surge(240, 2.8, bloaters=2, dz=14)
    blind(35); s.loot(1.0, alt=T(0.2), **D(0.3)); lit(2.8); s.surge(260, 2.8, sprinters=20, dz=14)
    done(s, "wrecker", more=lambda: (lit(-2.8), blind()))

    s = op("op-city2", "Triage", "city", "Priority targets",
           "Menders heal the crowd and carriers keep releasing sprinters. Cut down the source first.",
           G("specials", 12, "Kill 12 special enemies"), n=60, w="seeker", kit=[A("corrosive")], look=1, diff=1.05)
    say(s, "Menders heal the crowd. Kill them first", 2); grow(s)
    fight(s, "mender", 2, 0.5, crowd=140, cs=1.5, behind=8); s.risk(0.15, 0.3, 0.5)
    say(s, "Carriers release sprinters until they fall", 6); fight(s, "carrier", 2, 0.9, crowd=80, cs=0.8, behind=-6, threat=0.15)
    s.choose(P("meltdown"), P("conscript"), P("hunter")); fight(s, "mender", 3, 0.7, crowd=160, cs=1.7, behind=8)
    s.go(18); flare(s, -2.8); s.pick(0.3, -0.2, dz=16)
    fight(s, "carrier", 3, 1.3, crowd=80, cs=0.8, behind=-6, threat=0.2); s.loot(1.0, alt=T(0.2), **W("seeker"))
    fight(s, "mender", 2, 0.5, crowd=160, cs=1.7, behind=8); spec(s, "carrier", 1, 0.5, dz=-6, threat=0.1)
    done(s, "hijacker", more=lambda: fight(s, "mender", 2, 0.5, crowd=140, cs=1.5, behind=8))

    s = op("op-city3", "High Roller", "city", "Gambles",
           "The Gambler plays hidden gates. Most pay well. Decide when you can afford the risk.",
           G("gambles", 8, "Take 8 hidden gates"), n=60, w="disc", cmd="gambler", kit=[A("ricochet")], look=1, diff=1.05)
    say(s, "Hidden gates are a gamble", 2); gamble(s, 0.15, 0.3); gamble(s, 0.15, -0.15)
    s.surge(180, 2.4, threat=1.0); gamble(s, 0.15, 0.3)
    s.choose(P("momentum"), P("insurance"), P("toll")); s.go(20); ambush(s, 36, 0.8); s.z += 8
    gamble(s, 0.15, 0.3); fight(s, "saboteur", 1, 0.2, crowd=200, cs=2.2)
    gamble(s, 0.15, -0.15); s.loot(1.0, alt=T(0.2), **P("overkill")); gamble(s, 0.15, 0.3)
    s.surge(280, 3.0, bloaters=3); gamble(s, 0.15, 0.3)
    done(s, "bruiser", more=lambda: gamble(s, 0.15, 0.3))

    s = op("op-city4", "Convoy", "city", "Support units",
           "Escort a convoy through the blackout. Your engineer keeps the armor patched.",
           G("survivors", 190, "Bring 190 soldiers through"), n=70, w="rocket", kit=[U("engineer"), U("tank")], look=2, diff=1.1)
    say(s, "Your engineer repairs armor and lays mines", 2); grow(s)
    s.surge(260, 3.0, bloaters=2); s.choose(P("bodyguard"), P("commander"), P("entourage"))
    s.go(20); ambush(s, 40, 0.9); ambush(s, 40, 0.9, dz=18, x=-2.5); s.z += 22
    s.go(18); flare(s, 2.8); s.pick(0.3, -0.2, dz=16); fight(s, "carrier", 2, 1.2, crowd=160, cs=1.8, behind=-6, threat=0.2)
    s.rescue("drone"); M.elites(s, 4, "volatile", 1.2, dz=20); s.z += 24
    s.risk(0.15, 0.3, 0.5); s.surge(340, 3.4, bloaters=4, sprinters=20)
    done(s, "bruiser", champ=True, more=lambda: (s.go(20), ambush(s, 40, 0.9), s.go(8)))

    # ---- Dam
    s = op("op-dam1", "Blast Doors", "dam", "Blast doors",
           "Blast doors cycle along the crest. Watch which lane locks shut and take the open one.",
           G("doors", 11, "Pass through 11 open doors"), n=50, w="minigun", kit=[A("shock")], look=0)
    def lock(*rows, gap=22):
        s.go(22)
        for i, r in enumerate(rows): doors(s, r, i * gap)
        s.z += (len(rows) - 1) * gap + 4
    say(s, "Take the lane that stays open", 2); grow(s); lock("XO", "OX"); grow(s)
    s.surge(160, 2.0, threat=0.8); s.risk(0.15, 0.3, 0.5); lock("XOO", "OOX", "XOO"); grow(s, 0.25)
    s.choose(P("conductor"), P("flanker"), P("centerline")); s.surge(220, 2.6, bloaters=2)
    lock("OX", "XO", "OX", gap=20); s.loot(1.0, alt=T(0.2), **D(0.3))
    s.surge(260, 2.8, sprinters=20)
    done(s, "warden", 0.9, more=lambda: lock("OX", "XO"))

    s = op("op-dam2", "Furnace Row", "dam", "Fire vents",
           "Vents burn anything that crosses them, enemies included. Hold the horde over the flames.",
           G("roadLost", 12, "Lose at most 12 soldiers to fire", True), n=60, w="grenade", cmd="sapper", kit=[D(0.3)], look=1, diff=1.05)
    say(s, "Vents burn enemies and soldiers alike", 2); grow(s)
    s.go(20); vent(s, -3.6); vent(s, 3.6, 14); vent(s, -3.6, 28); s.z += 32
    s.risk(0.15, 0.3, 0.5)
    s.go(20); vent(s, -4.0, w=2.8); vent(s, 4.0, w=2.8); s.horde(180, 2.2, w=9, dz=8, depth=10, threat=1.0); s.z += 20
    s.choose(P("shrapnel"), P("demolitions"), P("minelayer"))
    s.go(20); vent(s, 0, w=3.4); vent(s, -3.8, 20, w=3.0); vent(s, 3.8, 20, w=3.0); s.z += 24
    fight(s, "carrier", 2, 1.2, crowd=140, cs=1.6, behind=-6, threat=0.2); s.loot(1.0, alt=T(0.2), **W("grenade"))
    s.go(20); vent(s, 3.0, w=4.5); s.horde(200, 2.4, x=2, w=6, dz=8, depth=12, threat=1.0); s.z += 22
    done(s, "dredger", more=lambda: (s.go(20), vent(s, 3.6), vent(s, -3.6, 14), s.go(18)))

    s = op("op-dam3", "Incubator", "dam", "Egg pods and mutations",
           "The brood is hatching. Destroy pods before they open and learn what each elite does.",
           G("roadPods", 16, "Destroy 16 egg pods on the road"), n=60, w="flamer", kit=[A("corrosive")], look=1, diff=1.1)
    def nest(k=3):
        s.go(20)
        for i in range(k): pod(s, (-2.4, 2.4, 0)[i % 3], i * 13, secs=0.4)
        s.z += k * 13
    def pack(mut, k=3):
        s.go(20); M.elites(s, k, mut, 1.2); s.z += 6
    say(s, "Destroy egg pods before they hatch", 2); grow(s); nest()
    s.risk(0.15, 0.3, 0.5); say(s, "Volatile elites explode. Kill them from afar", 6); pack("volatile")
    s.choose(P("meltdown"), P("pyromaniac"), P("napalm")); nest(4)
    say(s, "Fire stops regenerating elites", 6); pack("regen"); s.loot(0.7, alt=T(0.2), **D(0.3))
    nest(4); s.surge(260, 2.8, bloaters=3); pack("split")
    done(s, "broodmother", more=lambda: nest(3))

    s = op("op-dam4", "Patient Zero", "dam", "The final boss",
           "Everything you have learned, on one road. At the end waits the source of the outbreak.",
           G("staggers", 2, "Stagger Patient Zero 2 times"), n=90, w="rocket", kit=[A("cryo"), P("giantslayer"), U("mech")], look=2, diff=1.15)
    say(s, "This is the last road", 2); grow(s)
    lock("XO", "OX"); fight(s, "carrier", 2, 1.2, crowd=160, cs=1.8, behind=-6, threat=0.2)
    s.choose(P("marksman"), P("bulwark"), P("underdog")); nest(3); s.risk(0.15, 0.3, 0.5)
    fight(s, "leaper", 2, 0.8, crowd=180, cs=2.0, gap=18)
    s.go(20); vent(s, -3.6); vent(s, 3.6, 14); s.z += 18; s.choose(P("airstrike"), P("secondwind"), W("rocket"))
    s.surge(320, 3.2, bloaters=4); say(s, "When Patient Zero blacks out, light a flare", 8)
    done(s, "patientzero", more=lambda: fight(s, "mender", 2, 0.5, crowd=160, cs=1.7, behind=8))
    return out
