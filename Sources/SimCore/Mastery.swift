import Foundation

/// Per-stage state for region hazards, the later perks and run rules.
struct Mastery {
    var rules = Set<Rule>()
    var dark = false
    var lessons: [StageEvent] = []
    var ambushes: [StageEvent] = []
    var nextMine = 0
    var nextDecoy = 0
    var nextMark = 0
    var gatesTaken = 0
    var refund = 0
    var refundAt = 0
    var heat: Float = 0
    var side: Int = -1
    var sideAccum: Float = 0
    var stages = 0
    var debt = 0
    var debtAt = 0
    var inDanger = false
    var moths: Float = 0
    var bossHitTaken = false
    var roadHit = false
    var queue: [(at: Int, x: Float, half: Float, loss: Float, warn: Float)] = []
    var staggers = 0
}

extension Simulation {
    // MARK: Setup

    func has(_ r: Rule) -> Bool { !mst.rules.isEmpty && mst.rules.contains(r) }
    public func rule(_ r: Rule) -> Bool { has(r) }

    func setupMastery(_ l: Loadout?) {
        if let r = stage.route != nil ? content.run?.active?.rules : stage.op?.rules { mst.rules = Set(r) }
        mst.dark = content.region(stage.region)?.dark == true || has(.fog)
        if let l = l {
            mst.side = l.side; mst.stages = l.stages; mst.debt = l.debt; mst.gatesTaken = l.gatesTaken
            if has(.attrition) { count = max(1, Int((Float(count) * 0.9).rounded())) }
        } else {
            if let w = leader?.startWeapon.flatMap({ content.weaponIndex($0) }) { weapon = w }
            let kit = (stage.op?.kit ?? []) + (stage.route?.kit ?? []) + (has(.contraband) ? [RewardDef(perk: "!")] : [])
            let rec = recordEvents
            recordEvents = false
            for r in kit {
                var taken: [String] = []
                grant(resolve(r, taken: &taken), x: 0, z: 0)
            }
            recordEvents = rec
            stats.weaponsTaken = []
            for i in supports.indices { supports[i].born = -1000 }
        }
        if mst.debt > 0 { mst.debtAt = ticks(20) }
        mst.nextMine = ticks(4); mst.nextDecoy = ticks(5); mst.nextMark = ticks(3)
    }

    /// Deep Endless legs follow part of the strength the squad brings, so a runaway build
    /// still meets resistance and a lagging one is not wiped out at once.
    func trackStrength() {
        guard var plan = stage.plan, let t = plan.track, t > 0 else { return }
        let n = max(1, Float(count) + armor * 0.5)
        let power = max(1, dps / effectiveShooters(count) * (weaponDef.crowdValue ?? 1))
        let kn = powf(clamp(n / plan.start, 0.25, 500), t)
        let kp = powf(clamp(power / plan.power, 0.25, 1e6), t)
        // Enemies follow the squad, but recruits keep to the authored plan, so a lead does not compound.
        // A lagging squad gets part of the boost, which helps it recover without feeding a loop.
        plan.recruits = 1 / max(kn, 0.8)
        plan.start *= kn; plan.end *= kn; plan.power *= kp
        guard let ev = content.direct(stage: stageIndex, seed: runSeed, tracked: plan) else { return }
        stage.plan = plan
        stage.events = ev
    }

    /// Scale on recruits from bosses and perks. 1 outside deep Endless legs.
    var supply: Float { (stage.plan?.supply ?? 1) * (stage.plan?.recruits ?? 1) }

    /// Soldiers a turned penalty gate is worth. In Endless this stays near the authored scale.
    func turned(_ n: Int) -> Int {
        guard let plan = stage.plan, plan.recruits != nil else { return n }
        return min(n, max(1, Int(plan.start * supply * 0.12)))
    }

    func tally(_ k: String, _ n: Int = 1) { stats.tally[k, default: 0] += n }
    func tallyMax(_ k: String, _ n: Int) { if n > (stats.tally[k] ?? 0) { stats.tally[k] = n } }

    /// How dark the road is, 0 to 1.
    public var darkness: Float {
        if let b = boss, inBossFight {
            if tick < b.darkUntil { return tick < b.litUntil ? 0.15 : 1 }
            return mst.dark ? 0.35 : 0
        }
        guard mst.dark, !exiting else { return 0 }
        return tick < litUntil ? 0.15 : 0.8
    }
    public var flareLit: Bool { tick < litUntil || (boss.map { tick < $0.litUntil } ?? false) }

    // MARK: Per-tick

    func updateMastery() {
        while let e = mst.lessons.first, e.at <= squadZ + 1 {
            mst.lessons.removeFirst()
            emit(.lesson(e.text ?? ""))
        }
        while let e = mst.ambushes.first, e.at <= squadZ {
            mst.ambushes.removeFirst()
            if !inBossFight && !exiting { springAmbush(e) }
        }
        if mst.dark && tick % 6 == 0 {
            let lit = tick < litUntil || mods.has(.spotlight)
            for i in gates.indices where gates[i].dark && (lit || gates[i].z - squadZ < 13) { gates[i].dark = false }
        }
        if !mines.isEmpty { updateMines() }
        if let d = decoy, tick >= d.until || d.hp <= 0 { decoy = nil }
        if !mst.queue.isEmpty { runQueue() }
        guard !exiting, count > 0 else { return }

        if let every = leader?.mines, tick >= mst.nextMine {
            mst.nextMine = tick + ticks(every)
            if inBossFight || enemies.contains(where: { $0.active && $0.z - squadZ < 30 }) { layMine(x: squadX, power: 0.9) }
        }
        if mst.debt > 0 && tick >= mst.debtAt {
            mst.debtAt = tick + ticks(15)
            let k = min(mst.debt, max(1, Int(Float(count) * 0.08)))
            mst.debt -= k
            trigger(.loan)
            removeSoldiers(min(k, count - 1), cause: .toll, near: (squadX, squadZ))
        }
        guard !perks.isEmpty else { return }
        if mods.has(.decoy) && tick >= mst.nextDecoy {
            mst.nextDecoy = tick + ticks(1)
            if !inBossFight && enemies.contains(where: { $0.active && $0.z - squadZ < 24 && $0.z > squadZ + 8 }) {
                mst.nextDecoy = tick + ticks(mods.t(.decoy, 12))
                let x: Float = squadX > 0 ? -3 : 3
                decoy = Decoy(x: x, z: squadZ + 9, until: tick + ticks(mods.p(.decoy)), hp: max(6, Float(count) * 0.3))
                cue(.decoy, x, squadZ + 9)
                trigger(.decoy)
            }
        }
        if mods.has(.quarry) && tick >= mst.nextMark {
            mst.nextMark = tick + ticks(1.5)
            if !enemies.contains(where: { $0.alive && $0.marked }) {
                var best = -1, bh: Float = 0
                for i in enemies.indices where enemies[i].alive && !enemies[i].hidden && enemies[i].z > squadZ + 8 && enemies[i].z < squadZ + 30 {
                    if enemies[i].maxHP > bh { bh = enemies[i].maxHP; best = i }
                }
                if best >= 0 {
                    enemies[best].marked = true
                    mst.nextMark = tick + ticks(mods.t(.quarry, 5))
                    cue(.mark, enemies[best].x, enemies[best].z)
                }
            }
        }
        if mst.refund > 0 && tick >= mst.refundAt {
            addSoldiers(mst.refund); mst.refund = 0
            trigger(.insurance)
        }
        if mst.heat > 0 { mst.heat = max(0, mst.heat - dt * 0.08) }
        if mods.has(.adrenaline) {
            mst.inDanger = hazards.contains { $0.live && abs($0.x - squadX) < $0.halfWidth + halfWidth * 0.5 }
                || obstacles.contains { $0.active && $0.kind != .wreck && $0.z - squadZ < 12 && abs($0.x - squadX) < $0.halfWidth }
        }
        if mods.has(.arsenal) && mst.side >= 0 && mst.side < content.weapons.count { sideFire() }
    }

    func springAmbush(_ e: StageEvent) {
        let x = e.x ?? 0
        // Ambushers come from the side the squad is not watching.
        let ax: Float = abs(squadX) < 0.5 ? x : (squadX > 0 ? -2.8 : 2.8)
        let z = squadZ + 17
        spawnHorde(def: content.enemyIndex(e.enemy ?? "") ?? 0, n: e.count ?? 20, x: ax, z: z, width: e.width ?? 5,
                   depth: e.depth ?? 4, hpScale: e.hpScale ?? 1, active: true, biteScale: e.biteScale ?? 1)
        cue(.ambush, ax, z)
        tally("ambushes")
    }

    func sideFire() {
        let w = content.weapons[mst.side]
        let rate = min(8, effectiveShooters(count) * w.fireRate * currentRate)
        mst.sideAccum += rate * dt
        guard mst.sideAccum >= 1 else { return }
        mst.sideAccum -= 1
        let dmg = effectiveShooters(count) * w.dps * currentDamageMult * currentRate / rate * mods.p(.arsenal)
        splitSide = -splitSide
        let x = squadX + splitSide * halfWidth
        var p = Projectile(x: x, z: squadZ + 0.5, vx: 0, vz: w.speed, startZ: squadZ + 0.5, range: max(w.range, 20), damage: dmg, weapon: mst.side, alive: true)
        p.pierce = w.pierce ?? 0
        if let b = boss, inBossFight {
            p.vx = (bossAimX(b) - x) * w.speed / max(4, b.z - p.z); p.range = 40
        } else if w.kind == .seeker || w.lobbed {
            p.range = rocketRange(x: x, from: p.z, max: p.range)
        }
        projectiles.append(p)
    }

    // MARK: Mines

    func layMine(x: Float, power: Float) {
        guard mines.count < 8 else { return }
        let z = squadZ + halfDepth + (inBossFight ? 6 : 10)
        let mx = clamp(x, -4.5, 4.5)
        mines.append(Mine(id: id(), x: mx, z: z, dmg: max(10, dps) * power, armed: tick + ticks(0.5), until: tick + ticks(inBossFight ? 2.5 : 8)))
        cue(.mine, mx, z, every: 15)
    }

    func updateMines() {
        var k = 0
        while k < mines.count {
            let m = mines[k]
            var boom = tick >= m.until && inBossFight
            if !boom && tick >= m.armed && tick % 3 == 0 {
                boom = enemies.contains { $0.alive && !$0.hidden && abs($0.x - m.x) < 1.8 && abs($0.z - m.z) < 1.8 }
            }
            if boom {
                mines.remove(at: k)
                pendingBlasts.append((m.x, m.z, 3.6, m.dmg, true))
                if inBossFight, let b = boss, abs(b.z - m.z) >= 3.6 + content.bosses[b.def].radius {
                    tac.source = .perks; damageBoss(m.dmg * 0.6); tac.source = .weapons
                }
                tally("mines")
                continue
            }
            if tick >= m.until || m.z < squadZ - 8 { mines.remove(at: k); continue }
            k += 1
        }
    }

    // MARK: Modifiers

    var masteryDamage: Float {
        var m: Float = 1
        if has(.glassRoad) { m *= 2 }
    
        if mst.dark && tick < litUntil { m *= 1.15 + mods.p(.spotlight) }
        guard !perks.isEmpty else { return m }
        if mods.has(.flanker) && abs(squadX) > mods.t(.flanker, 1.8) { m *= 1 + mods.p(.flanker) }
        if mods.has(.centerline) && abs(squadX) < mods.t(.centerline, 1.2) { m *= 1 + mods.p(.centerline) }
        if mods.has(.snowball) { m *= 1 + min(1.5, mods.p(.snowball) * Float(mst.stages)) }
        if mods.has(.underdog) {
            let peak = Float(max(stats.peak, carriedStats.peak, 1))
            m *= 1 + mods.p(.underdog) * clamp((1 - Float(count) / peak) * 2, 0, 1)
        }
        m *= 1 + mods.p(.famine) + mods.p(.onetrick)
        return m
    }

    var masteryRate: Float {
        var m: Float = 1 + mst.heat
        if mst.inDanger && mods.has(.adrenaline) { m += mods.p(.adrenaline) }
        return m
    }

    var lossExtra: Float {
        var x = mods.c(.glass)
        if has(.glassRoad) { x += 1 }
        if mods.has(.bodyguard) && !supports.isEmpty { x -= min(0.6, mods.p(.bodyguard) * Float(supports.count)) }
        return x
    }

    public var supportSlots: Int { (rules.maxSupports ?? 2) + (mods.has(.entourage) ? 1 : 0) }

    // MARK: Gaining

    func gained(_ d: PerkDef) {
        switch d.kind {
        case .loan:
            let k = max(5, Int((Float(count) * d.power).rounded()))
            addSoldiers(k)
            mst.debt += Int(Float(k) * (d.cost ?? 1.3))
            mst.debtAt = tick + ticks(25)
        case .arsenal:
            if mst.side < 0 { mst.side = totalWeapons.last { $0 != content.baseWeapon(weapon) && content.weapons[$0].proto == nil } ?? 0 }
        case .spotlight:
            for i in gates.indices { gates[i].dark = false; gates[i].mystery = false }
        case .roulette:
            for i in gates.indices where !gates[i].used { gamble(i) }
        case .entourage: layout()
        default: break
        }
    }

    var totalWeapons: [Int] { carriedStats.weaponsTaken + stats.weaponsTaken }

    /// Whether a perk can do anything for this build.
    func perkFits(_ k: PerkKind) -> Bool {
        switch k {
        case .pyromaniac: return mods.burn > 0 || weaponDef.ignite != nil
        case .cryostasis: return mods.chill > 0
        case .conductor: return hasShock
        case .meltdown: return mods.corrode > 0
        case .domino: return mods.concuss > 0 || weaponDef.knockback >= 4
        case .shrapnel: return weaponDef.lobbed || mods.has(.minelayer) || leader?.mines != nil || hasHeavy
        case .napalm: return mods.burn > 0 || weaponDef.ignite != nil || weaponDef.lobbed
        case .bodyguard, .entourage: return !supports.isEmpty
        case .flanker: return !mods.has(.centerline)
        case .centerline: return !mods.has(.flanker)
        case .snowball: return isRun && (stage.route?.depth ?? 0) < content.runLength - 2
        case .locksmith: return leader?.unlinked != true
        case .gambit, .insurance, .jackpot: return !has(.bossRush)
        case .onetrick: return content.baseWeapon(weapon) != 0
        case .loan: return (stage.route?.depth ?? 0) < content.runLength - 1 && count >= 20
        default: return true
        }
    }

    // MARK: Gates

    func dressGate(_ i: Int, _ g: GateDef) {
        guard g.reward == nil, g.sacrifice == nil else { return }
        if g.mystery == true && !mods.has(.spotlight) { gates[i].mystery = true }
        if mst.dark && g.perPoint == nil && gates[i].drift == 0 && !mods.has(.spotlight) { gates[i].dark = true }
        if mods.has(.roulette) && gates[i].drift == 0 { gamble(i) }
    }

    func gamble(_ i: Int) {
        let g = gates[i]
        guard !g.isSpecial, !g.shootable, g.sacrifice == 0, g.drift == 0 else { return }
        let d = g.apply(count) - count
        let v = Float(max(2, abs(d)))
        let stake = d < 0 ? Float(max(2, turned(-d))) : v
        gates[i].mult = 0
        gates[i].value = rng.unit() < 0.65 ? Int((stake * mods.p(.roulette)).rounded()) + 1 : -max(1, Int(v * mods.c(.roulette)))
        gates[i].mystery = !mods.has(.spotlight)
    }

    func gateDelta(_ delta: Int, _ g: Gate) -> Int {
        var d = delta
        if g.mystery {
            cue(.gamble, g.x, g.z)
            tally("gambles")
            if d > 0 { tally("luckyGambles") }
        }
        if d > 0 && mods.has(.jackpot) {
            mst.gatesTaken += 1
            if mst.gatesTaken >= Int(mods.t(.jackpot, 5)) {
                mst.gatesTaken = 0
                d = Int((Float(d) * mods.p(.jackpot)).rounded())
                trigger(.jackpot); cue(.jackpot, g.x, g.z)
            }
        }
        if d > 0 && mods.has(.famine) { d = max(1, Int((Float(d) * (1 - mods.c(.famine))).rounded())) }
        if d < 0 && mods.has(.insurance) {
            mst.refund += max(1, Int((Float(-d) * mods.p(.insurance)).rounded()))
            mst.refundAt = tick + ticks(mods.t(.insurance, 6))
        }
        return d
    }

    func passedGate(_ g: Gate) {
        if mods.has(.toll) {
            let dmg = max(10, dps) * mods.p(.toll)
            let z = squadZ + 8
            cue(.shockwave, squadX, z)
            if inBossFight { tac.source = .perks; damageBoss(dmg * 0.5); tac.source = .weapons }
            for j in enemies.indices where enemies[j].alive && enemies[j].z > squadZ && enemies[j].z < squadZ + 16 {
                enemies[j].stun = max(enemies[j].stun, 0.6)
                tac.source = .perks; damageEnemy(j, dmg, knock: 8); tac.source = .weapons
            }
        }
        if has(.tithe) && g.isChoice && !exiting {
            removeSoldiers(min(count - 1, max(1, Int(Float(count) * 0.06))), cause: .toll, near: (squadX, squadZ))
        }
        if g.sacrifice > 0 {
            tally("sacrifices")
            if mods.has(.gambit) && count > 0 {
                var taken: [String] = []
                let r = resolve(RewardDef(perk: "*"), taken: &taken)
                trigger(.gambit)
                grant(r, x: g.x, z: g.z)
            }
        }
    }

    // MARK: Barrels

    func brokeBarrel(_ b: Barrel) {
        switch b.style {
        case .flare:
            lightFlare(b.x, b.z)
        case .pod:
            tally("pods")
            if !inBossFight { tally("roadPods") }
            cue(.hatch, b.x, b.z, every: 20)
        case .cage: tally("rescues")
        default: break
        }
        if mods.has(.shortfuse) && b.style != .bomb {
            pendingBlasts.append((b.x, b.z + 1, 4.5, max(10, dps) * mods.p(.shortfuse), true))
            if b.z - squadZ < 9 { removeSoldiers(min(count - 1, max(1, Int(Float(count) * mods.c(.shortfuse)))), cause: .barrel, near: (b.x, b.z)) }
        }
    }

    func missedBarrel(_ b: Barrel) {
        if b.style == .pod { hatchPod(b); return }
        guard mods.has(.vulture), b.style != .bomb, b.style != .barricade, b.style != .flare else { return }
        if let t = b.reward.troops { addSoldiers(max(1, Int((Float(t) * mods.p(.vulture)).rounded()))) }
        else { recruit(0.04 * mods.p(.vulture) * 2) }
    }

    func lightFlare(_ x: Float, _ z: Float) {
        let len = ticks(9 * (1 + mods.p(.spotlight)))
        litUntil = tick + len
        if inBossFight { boss?.litUntil = tick + len }
        for i in gates.indices where gates[i].dark { gates[i].dark = false }
        // The glare stuns whatever is close to it.
        for j in enemies.indices where enemies[j].alive && abs(enemies[j].z - z) < 10 && !enemies[j].hidden { enemies[j].stun = 1 }
        tally("flares")
        cue(.flare, x, z)
    }

    func spawnPod(x: Float, z: Float, hp: Float, brood: Int, fuse: Float, hpScale: Float, bite: Float, drift: Float) {
        spawnBarrel(x: x, z: z, hp: hp, style: .pod, radius: 1, reward: RewardDef(), drift: drift)
        let i = barrels.count - 1
        barrels[i].hatch = fuse > 0 ? tick + ticks(fuse) : 0
        barrels[i].brood = brood; barrels[i].broodHP = hpScale; barrels[i].broodBite = bite
    }

    func hatchPod(_ b: Barrel) {
        let def = min(1, content.enemies.count - 1)
        spawnHorde(def: def, n: max(1, b.brood), x: b.x, z: b.z, width: 3, depth: 2, hpScale: b.broodHP, active: true, biteScale: b.broodBite)
        cue(.hatch, b.x, b.z)
    }

    // MARK: Road hazards

    func dressObstacle(_ o: inout Obstacle, _ e: StageEvent) {
        switch o.kind {
        case .roller: o.speed = e.roll ?? 7
        case .snowball: o.speed = e.roll ?? 9
        case .door, .vent:
            // The phase says whether this lane is shut when the squad arrives.
            o.phase = e.roll ?? 0
            o.shutAtArrival = o.phase >= 0.5
            o.shut = o.shutAtArrival ? 0 : 1
        default: break
        }
    }

    /// Distance at which a door or vent settles into the state the squad will meet.
    static let settle: Float = 17

    func updateRoadHazard(_ o: inout Obstacle) {
        let dist = o.z - squadZ
        switch o.kind {
        case .roller, .snowball:
            if !o.moving && dist < 40 {
                o.moving = true
                o.seen = abs(squadX - o.x) < o.halfWidth + halfWidth * 0.5
                cue(o.kind == .snowball ? .avalanche : .roll, o.x, o.z, every: 40)
            }
            if o.moving {
                o.z -= o.speed * dt
                if o.kind == .snowball && tick % 4 == 0 {
                    for j in enemies.indices where enemies[j].alive && abs(enemies[j].x - o.x) < o.halfWidth && abs(enemies[j].z - o.z) < 1.5 {
                        damageEnemy(j, enemies[j].maxHP * 0.5, knock: 0)
                    }
                }
            }
            if !o.hit && o.z - o.halfLength < squadZ + halfDepth * 0.6 {
                o.hit = true
                roadContact(o, cause: inBossFight ? .slam : .road)
            }
        case .door, .vent:
            // Doors and vents cycle in the distance, then lock in with time to react.
            let want: Bool
            if dist < Simulation.settle { want = o.shutAtArrival }
            else {
                let c = Int((dist - Simulation.settle) / 14)
                want = c % 2 == 0 ? !o.shutAtArrival : o.shutAtArrival
            }
            o.warning = o.shutAtArrival && dist < Simulation.settle + 10 && !o.hit
            let target: Float = want ? 1 : 0
            if o.kind == .door {
                if dist < Simulation.settle && dist > Simulation.settle - 0.5 && o.shutAtArrival { cue(.door, o.x, o.z, every: 30) }
                o.shut += clamp(target - o.shut, -3 * dt, 3 * dt)
            } else {
                if want && o.shut < 0.5 && dist < 30 { cue(.vent, o.x, o.z, every: 40) }
                o.shut = target
                if want && tick % 10 == 0 {
                    for j in enemies.indices where enemies[j].alive && abs(enemies[j].x - o.x) < o.halfWidth && abs(enemies[j].z - o.z) < o.halfLength + 0.5 {
                        damageEnemy(j, enemies[j].maxHP * 0.3, knock: 0)
                    }
                }
            }
            if !o.seen && dist < Simulation.settle { o.seen = true; o.side = abs(squadX - o.x) < o.halfWidth ? 1 : 0 }
            if !o.hit && o.z - o.halfLength < squadZ + halfDepth * 0.4 {
                o.hit = true
                if o.shutAtArrival { roadContact(o, cause: o.kind == .vent ? .fire : .road) }
                else if o.kind == .door && abs(squadX - o.x) < o.halfWidth { tally("doors") }
            }
        default: break
        }
    }

    func roadContact(_ o: Obstacle, cause: LossCause) {
        let inside = soldiers.filter { abs($0.x - o.x) < o.halfWidth }.count
        let watched = o.kind == .door || o.kind == .vent ? o.side > 0 : o.seen
        if inside == 0 {
            if !inBossFight { tally("evaded") }
            if watched { awardDodge(x: o.x) }
            return
        }
        mst.roadHit = true
        let per = Float(count) / Float(max(1, soldiers.count))
        var k = max(1, Int((Float(inside) * per * o.loss).rounded(.up)))
        if !inBossFight { tally("roadLost", k) }
        if supports.contains(where: { content.supportDefs[$0.def].role == .ram }) { k = max(1, k / 2) }
        if inBossFight { mst.bossHitTaken = true }
        cue(.spikes, o.x, o.z)
        removeSoldiers(k, cause: cause, near: (o.x, o.z))
    }

    // MARK: Enemies

    func roadClear(_ e: Enemy, holdZ: Float) -> Bool {
        holdZ > e.z && !inBossFight && !hazards.contains { $0.live }
            && !obstacles.contains { $0.z + $0.halfLength > squadZ - 4 && $0.z - $0.halfLength < squadZ + 24 }
    }

    func markLane(_ e: Enemy, half: Float, warn: Float, loss: Float) -> Float {
        let lim = rules.roadHalfWidth - half
        let aim = squadX + rng.range(-0.4, 0.4)
        let right = squadX > 0.1 || (squadX > -0.1 && aim >= squadX)
        var cx = right ? max(aim, steerMin + halfWidth + half) : min(aim, steerMax - halfWidth - half)
        cx = clamp(cx, -lim, lim)
        hazards.append(Hazard(id: id(), x: cx, halfWidth: half, start: tick, hitAt: tick + ticks(warn),
                              loss: min(1, loss * (isRun ? content.run?.active?.loss ?? 1 : 1)),
                              wasInside: abs(squadX - cx) < half + halfWidth * 0.6, done: false))
        let h = hazards.count - 1
        hazards[h].kind = .leap; hazards[h].z = squadZ + speed * warn
        hazards[h].owner = e.id; hazards[h].fromX = e.x; hazards[h].fromZ = e.z
        return cx
    }

    func behaveNew(_ e: inout Enemy, _ d: EnemyDef, dist: Float, holdZ: Float, vx: inout Float, vz: inout Float) {
        let reach = d.reach ?? 20
        if e.mode == 2 && (d.behavior == .leaper || d.behavior == .burrower) {
            e.timer -= dt
            vx = 0; vz = speed * pace + 10
            if e.timer <= 0 { e.mode = 3; e.stun = 0.8 }
            return
        }
        switch d.behavior {
        case .leaper:
            if e.mode == 0 && dist < reach && dist > 8 {
                if roadClear(e, holdZ: holdZ) {
                    e.mode = 1; e.timer = 1.4; e.fromZ = e.z
                    e.laneX = markLane(e, half: 1.5, warn: 1.4, loss: d.power ?? 0.3)
                    cue(.leap, e.x, e.z)
                } else if dist < 10 { e.mode = 3 }
            }
            if e.mode == 1 {
                e.timer -= dt; e.kz = 0; e.kx = 0
                let air: Float = 0.6
                if e.timer > air { vx = 0; vz = 0 } else {
                    let u = 1 - max(0, e.timer) / air
                    e.hidden = true
                    e.lift = dsin(u * 3.14159) * 3.5
                    let left = max(dt, e.timer)
                    vx = (e.laneX - e.x) / left
                    vz = (squadZ + halfDepth + 1.5 - e.z) / left
                }
                if e.timer <= 0 { land(&e); vz = 0; vx = 0 }
            }
        case .burrower:
            if e.mode == 0 && dist < reach && dist > 10 {
                if roadClear(e, holdZ: holdZ) {
                    e.mode = 1; e.timer = 1.6; e.hidden = true
                    e.laneX = markLane(e, half: 1.6, warn: 1.6, loss: d.power ?? 0.3)
                    cue(.burrow, e.x, e.z)
                } else if dist < 12 { e.mode = 3 }
            }
            if e.mode == 1 {
                e.timer -= dt; e.kz = 0; e.kx = 0
                let left = max(dt, e.timer)
                vx = (e.laneX - e.x) / left
                vz = (squadZ + halfDepth + 1.5 - e.z) / left
                if e.timer <= 0 {
                    land(&e); vz = 0; vx = 0
                    cue(.burrow, e.x, e.z)
                }
            }
        case .mender:
            if dist < reach { vz *= 0.45 }
            e.timer -= dt
            if e.timer <= 0 && dist < 30 {
                e.timer = 2
                var healed = false
                for j in enemies.indices where enemies[j].alive && enemies[j].id != e.id && abs(enemies[j].x - e.x) < 5 && abs(enemies[j].z - e.z) < 8 {
                    if enemies[j].hp < enemies[j].maxHP || enemies[j].burn > 0 {
                        enemies[j].hp = min(enemies[j].maxHP, enemies[j].hp + enemies[j].maxHP * (d.power ?? 0.5))
                        enemies[j].burn = 0; enemies[j].corrode = 0
                        healed = true
                    }
                }
                if healed || e.uses == 0 { cue(.mend, e.x, e.z, every: 50); e.uses += 1 }
            }
        case .carrier:
            e.timer -= dt
            if e.timer <= 0 && dist < reach && e.uses < 3 {
                e.timer = 3; e.uses += 1
                release(e, d, n: 3)
            }
        default: break
        }
    }

    /// After a pounce the attacker bounds back up the road, winded and open to fire.
    func land(_ e: inout Enemy) {
        e.hidden = false; e.lift = 0; e.mode = 2; e.timer = 0.5
    }

    func release(_ e: Enemy, _ d: EnemyDef, n: Int) {
        guard enemies.count < 500 else { return }
        let k = min(1, content.enemies.count - 1)
        let sd = content.enemies[k]
        let scale = e.maxHP / d.hp
        let hp = sd.hp * scale * (d.power ?? 1)
        for i in 0..<n {
            let a = Float(i) / Float(n) * 6.28
            tac.pendingSpawns.append(Enemy(id: id(), def: k, x: clamp(e.x + dcos(a) * 0.8, -5, 5), z: e.z + dsin(a) * 0.8,
                                           kx: dcos(a) * 4, kz: dsin(a) * 4, hp: hp, maxHP: hp, phase: a, active: true, alive: true,
                                           lastHit: -100, bite: e.bite * 0.15))
        }
        cue(.hatch, e.x, e.z, every: 20)
    }

    func pickMutation() -> Mutation {
        if has(.volatile) && rng.unit() < 0.6 { return .volatile }
        if has(.regen) && rng.unit() < 0.6 { return .regen }
        let deep = (stage.plan?.tier ?? stage.route?.depth ?? (stage.op != nil ? 3 : 0))
        let u = rng.unit()
        if deep >= 2 { return Mutation.allCases[min(3, Int(u * 4))] }
        return u < 0.5 ? .armor : .split
    }

    func killed(_ e: Enemy, _ d: EnemyDef) {
        if d.behavior == .leaper { endCharge(e, dodged: false) }
        if d.special { tally("specials"); tally("kill_" + d.id) }
        if d.behavior == .carrier { release(e, d, n: 3) }
        if e.mutation == .volatile {
            pendingBlasts.append((e.x, e.z, 3.5, e.maxHP * 0.4, true))
            if e.z - squadZ < 8 && !inBossFight && !hazards.contains(where: { $0.live }) {
                addHazard(x: e.x, half: 1.8, hitAt: tick + ticks(1.4), loss: 0.25)
                hazards[hazards.count - 1].kind = .fire
                hazards[hazards.count - 1].z = squadZ + speed * 1.4
            }
        }
        if streak % 50 == 0 { tallyMax("streak", streak) }
        guard !perks.isEmpty else { return }
        if e.marked {
            recruit(mods.p(.quarry)); score += 200
            trigger(.quarry); cue(.jackpot, e.x, e.z)
        }
        if mods.has(.conscript) && d.special && !inBossFight { recruit(mods.p(.conscript)) }
        if mods.has(.pyromaniac) && e.burn > 0 { mst.heat = min(mods.t(.pyromaniac, 0.5), mst.heat + mods.p(.pyromaniac)) }
        if mods.has(.moths) && !inBossFight {
            score += 3
            mst.moths += mods.p(.moths)
            if mst.moths >= 0.02 { recruit(mst.moths); mst.moths = 0 }
        }
        let unit = min(e.maxHP, max(5, dps * 0.2))
        if mods.has(.meltdown) && e.corrode > 0 && tac.burstBudget >= 1 {
            tac.burstBudget -= 1
            pendingBursts.append((e.x, e.z, 2.6 * blastScale, unit * mods.p(.meltdown)))
            grid.forEach(x: e.x, z: e.z, radius: 2.6) { j in if j < enemies.count && enemies[j].alive { enemies[j].corrode = 2 } }
            emit(.reaction(kind: .corrode, x: e.x, z: e.z, radius: 2.2))
        }
        if mods.has(.napalm) && e.burn > 0 && zones.count < 8 && rng.unit() < 0.08 {
            addZone(e.x, e.z, r: 1.8, dps: unit * 0.8, time: 2)
        }
    }

    func addZone(_ x: Float, _ z: Float, r: Float, dps: Float, time: Float) {
        let nap = mods.has(.napalm)
        guard zones.count < (nap ? 14 : 10) else { return }
        var zn = BurnZone(x: x, z: z, r: r, dps: dps, until: tick + ticks(time * (1 + mods.p(.napalm))))
        if nap { zn.spreadAt = tick + ticks(1) }
        zones.append(zn)
    }

    func spreadZones() {
        guard mods.has(.napalm) else { return }
        for i in zones.indices where zones[i].spreadAt > 0 && tick >= zones[i].spreadAt {
            zones[i].spreadAt = 0
            let zn = zones[i]
            if zones.count < 14 {
                zones.append(BurnZone(x: clamp(zn.x + rng.range(-2, 2), -5, 5), z: zn.z + 2.5, r: zn.r * 0.9, dps: zn.dps * 0.7, until: zn.until))
            }
        }
    }

    // MARK: Hits

    /// Status from the newer attachments and weapons, applied before a squad hit lands.
    func preHit(_ i: Int, _ dmg: Float, _ w: WeaponDef) {
        if let ig = w.ignite {
            let cur = enemies[i].burn > 0 ? enemies[i].burnDPS : 0
            enemies[i].burnDPS = min(enemies[i].maxHP * 0.5, cur + dmg * ig / 2)
            enemies[i].burn = max(enemies[i].burn, 2)
        }
        if mods.corrode > 0 {
            if enemies[i].corrode <= 0 { cue(.corrode, enemies[i].x, enemies[i].z, every: 45) }
            enemies[i].corrode = 3
            if enemies[i].shield > 0 { enemies[i].shield = max(0, enemies[i].shield - dmg * 2) }
        }
        if mods.concuss > 0 {
            enemies[i].kz = min(10, enemies[i].kz + mods.concuss / content.enemies[enemies[i].def].mass)
            if rng.unit() < 0.08 { enemies[i].stun = max(enemies[i].stun, 0.4) }
        }
        if mods.has(.domino) && !enemies[i].shoved && (mods.concuss > 0 || w.knockback >= 4) && tac.burstBudget >= 0.5 {
            enemies[i].shoved = true
            tac.burstBudget -= 0.5
            pendingBursts.append((enemies[i].x, enemies[i].z + 1.6, 1.5, dmg * mods.p(.domino)))
        }
    }

    func shrapnel(_ x: Float, _ z: Float, _ dmg: Float) {
        guard mods.has(.shrapnel), tac.burstBudget >= 1 else { return }
        tac.burstBudget -= 1
        for k in -1...1 {
            var p = Projectile(x: x, z: z + 0.5, vx: Float(k) * 14, vz: 40, startZ: z + 0.5, range: 9,
                               damage: dmg * mods.p(.shrapnel), weapon: 0, alive: true)
            p.pierce = 3
            projectiles.append(p)
        }
    }

    /// Steering for discs and seekers.
    func guide(_ p: inout Projectile, _ w: WeaponDef) {
        if w.kind == .disc {
            let lim = rules.roadHalfWidth
            if abs(p.x) > lim {
                p.x = clamp(p.x, -lim, lim); p.vx = -p.vx; p.walls += 1
                cue(.ricochet, p.x, p.z, every: 12)
            }
        } else if w.kind == .seeker && p.seek != 0 {
            if let e = enemies.first(where: { $0.id == p.seek && $0.alive }) {
                let dz = e.z - p.z
                if dz > 0.5 {
                    p.vx += (clamp((e.x - p.x) / dz, -1, 1) * p.vz - p.vx) * 0.2
                    p.range = e.z - p.startZ
                }
            } else { p.seek = 0 }
        }
    }

    func seekTarget(from x: Float, range: Float) -> Int? {
        var best: Int?, bs = -Float.greatestFiniteMagnitude
        var k = rng.int(5)
        while k < enemies.count {
            let e = enemies[k]
            defer { k += 5 }
            guard e.alive, !e.hidden, e.z > squadZ + 3, e.z - squadZ < range, abs(e.x - squadX) < 6.5 else { continue }
            var s = -abs(e.x - x) * 0.3 - (e.z - squadZ) * 0.6
            if e.mutation != nil || e.marked || content.enemies[e.def].special { s += 7 }
            if s > bs { bs = s; best = k }
        }
        return best
    }

    // MARK: Bosses

    /// Bosses on runs and in the later operations enrage instead of crumbling.
    var fierce: Bool { content.director?.enrage != nil && (stage.plan != nil || (stage.op != nil && stage.op?.gentle != true)) }

    /// Seconds until the boss enrages. Nil when it never will.
    public var enrageIn: Float? {
        guard fierce, let b = boss, inBossFight else { return nil }
        return max(0, exposeTime(content.bosses[b.def]) * (content.director?.enrage ?? 1) - Float(tick - bossStartTick) * dt)
    }

    /// Progress toward staggering the boss, 0 to 1.
    public var staggerMeter: Float {
        guard fierce, let b = boss, let need = content.director?.stagger else { return 0 }
        if tick < b.staggerUntil { return 1 }
        return min(1, b.stagger / (need * (1 + Float(mst.staggers) * 0.6)))
    }

    /// The boss is hidden in darkness and takes half damage.
    public var bossHidden: Bool { boss.map { tick < $0.darkUntil && tick >= $0.litUntil } ?? false }

    func runQueue() {
        while let q = mst.queue.first, q.at <= tick {
            mst.queue.removeFirst()
            guard inBossFight else { mst.queue.removeAll(); return }
            addHazard(x: q.x, half: q.half, hitAt: tick + ticks(q.warn), loss: q.loss)
        }
    }

    func beginNewAttack(_ a: AttackDef, boss b: inout Boss, hitAt: Int) {
        let def = content.bosses[b.def]
        let front = max(b.z - def.radius - 1, squadZ + 12)
        switch a.kind {
        case .barrage:
            // A marching line of strikes. The gap walks across the road, so the squad walks with it.
            let n = a.count ?? 3
            let dir: Float = squadX > 0 ? -1 : 1
            let gap = (a.duration ?? 1.1)
            let half = rules.roadHalfWidth / 2
            for k in 0..<n {
                let side: Float = (k % 2 == 0 ? -dir : dir)
                if k == 0 { addHazard(x: side * half, half: half, hitAt: hitAt, loss: a.loss ?? 0.4) }
                else {
                    // Each later strike shows up just before the one ahead of it lands.
                    let warn = gap + 0.3
                    mst.queue.append((hitAt + ticks(gap * Float(k) - warn), side * half, half, a.loss ?? 0.4, warn))
                }
            }
        case .roll:
            let n = a.count ?? 2
            let w = (a.width ?? 3)
            var lanes: [Float] = [clamp(squadX, -4, 4)]
            for k in 1..<max(1, n) {
                let x = lanes[0] + (lanes[0] > 0 ? -1 : 1) * Float(k) * 4.5
                if abs(x) < 5 { lanes.append(x) }
            }
            for (k, x) in lanes.enumerated() {
                var o = Obstacle(id: id(), kind: .snowball, x: x, z: max(front, squadZ + 16) + Float(k) * 7, halfWidth: w / 2, halfLength: 1.2, loss: a.loss ?? 0.4)
                o.speed = 9; o.moving = true; o.seen = k == 0
                obstacles.append(o)
            }
            cue(.avalanche, b.x, b.z)
        case .blackout:
            let len = ticks(a.duration ?? 8)
            b.darkUntil = tick + len
            b.litUntil = 0
            cue(.blackout, b.x, b.z)
            let x: Float = squadX > 0 ? -3.2 : 3.2
            spawnBarrel(x: x, z: max(squadZ + 11, front - 3), hp: (a.hp ?? 300) * b.hpScale, style: .flare, radius: 1, reward: RewardDef(), drift: 0.6)
        case .pods:
            let n = a.count ?? 2
            for k in 0..<n {
                let x: Float = n == 1 ? 0 : -3 + 6 * Float(k) / Float(n - 1)
                spawnPod(x: x, z: max(squadZ + 11, front - 2) + Float(k % 2) * 2, hp: (a.hp ?? 400) * b.hpScale, brood: 14,
                         fuse: a.duration ?? 6, hpScale: b.hpScale * (def.summonScale ?? 2), bite: escortBite(def, b) * 1.5, drift: 0.4)
            }
            cue(.hatch, b.x, front)
        case .furnace:
            // Fire covers one lane and keeps burning.
            addHazard(x: squadX, half: (a.width ?? 4) / 2, hitAt: hitAt, loss: a.loss ?? 0.35)
            hazards[hazards.count - 1].kind = .fire
            hazards[hazards.count - 1].linger = ticks(a.duration ?? 3.5)
            cue(.vent, squadX, squadZ + 6)
        default: break
        }
    }

    /// Damage scaling for fierce bosses. Returns the multiplier and records stagger.
    func fierceHit(_ b: inout Boss, _ def: BossDef, dmg: Float, weak: Bool, squad: Bool) -> Float {
        var m: Float = 1
        let d = content.director
        let blind = tick < b.darkUntil && tick >= b.litUntil
        if blind { m *= mods.has(.spotlight) ? 0.8 : 0.5 }
        else if def.weakRadius != nil && !weak && squad && tick >= b.staggerUntil { m *= d?.hide ?? 1 }
        if tick < b.staggerUntil { m *= 1.5 }
        if weak && !blind, let need = d?.stagger, tick >= b.staggerUntil {
            b.stagger += dmg / b.maxHP
            if b.stagger >= need * (1 + Float(mst.staggers) * 0.6) && b.current?.kind != .rush {
                b.stagger = 0
                b.staggerUntil = tick + ticks(2.5)
                mst.staggers += 1
                hazards.removeAll { !$0.done && $0.kind != .charge }
                mst.queue.removeAll()
                for g in gates.indices { gates[g].hijackAt = 0 }
                b.mode = .recover; b.current = nil; b.modeStart = tick; b.modeEnd = b.staggerUntil
                b.z += 2
                cue(.stagger, b.x, b.z)
                tally("staggers")
                score += 300
            }
        }
        return m
    }

    func bossKilled(_ b: Boss) {
        let def = content.bosses[b.def]
        tally("bosses"); tally("boss_" + def.id)
        if b.champion { tally("champions") }
        if !mst.bossHitTaken { tally("flawless") }
        if !b.enraged && fierce { tally("quickKills") }
        if stats.bossSeconds < 20 { tally("blitz") }
        if weaponDef.proto != nil { tally("protoBoss") }
        mst.queue.removeAll()
        obstacles.removeAll()
        mines.removeAll()
    }

    func stageCleared() {
        mst.stages += 1
        tally("cleared")
        tally("clear_" + (stage.region ?? "harbor"))
        if (stage.route?.threat ?? 0) >= 3 { tally("eliteRoutes") }
        if !mst.roadHit && stage.events.filter({ $0.kind == .obstacle && $0.obstacle != .wreck }).count >= 3 { tally("cleanRoad") }
        if !isRun { tally("ops"); tally("op_" + stage.id) }
        if isRun {
            tallyMax("depth", (stage.route?.depth ?? 0) + 1)
            if let m = stage.route?.mode { tallyMax(m + "Depth", (stage.route?.depth ?? 0) + 1) }
            if chosenRoute == nil {
                let m = stage.route?.mode ?? "run"
                tally(m + "Wins")
                guard stage.route?.mode == nil else { return }
                if let c = leader { tally("win_" + c.id) }
                tally("winw_" + content.weapons[content.baseWeapon(weapon)].id)
                tallyMax("threatWon", threatLevel)
                tallyMax("mutatorsWon", content.run?.picked?.count ?? 0)
                if weaponDef.proto != nil { tally("protoWins") }
                if supports.isEmpty { tally("soloWins") }
                if perks.filter({ content.perkDefs[$0].isContraband }).count >= 3 { tally("contraWins") }
                if path.filter({ (content.stages[$0].route?.threat ?? 0) >= 3 }).count >= 3 { tally("gauntlet") }
            }
        }
    }
}
