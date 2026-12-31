import Foundation

/// Per-stage state for the newer perks, commanders and set pieces.
struct Tactics {
    var charge: Float = 0          // phalanx or momentum build-up, 0...1
    var shots = 0
    var spite: Float = 0
    var echoed = false
    var twinned = false
    var revived = false
    var wounded: Float = 0
    var burstBudget: Float = 4
    var moment: Moment?
    var momentTick = -1000
    var pendingSpawns: [Enemy] = []
    var auras: [(Float, Float, Float)] = []
    var toll: Float = 0
    var glass: Float = 0
    var overflow: Float = 0
    var source = DamageSource.weapons
    var lastCue: [Cue: Int] = [:]
    var conscripts: Float = 0
    var recruited = 0
    var lateSpawns: [StageEvent] = []
    var reinforced = false
}

extension Simulation {
    // MARK: Setup

    func setupTactics(_ l: Loadout?) {
        if let l = l {
            tac.revived = l.revived
            tac.spite = l.spite
        } else if let c = leader {
            if let u = c.startSupport {
                var taken: [String] = []
                if let s = resolve(RewardDef(support: u), taken: &taken).support.flatMap({ content.supportIndex($0) }) { addSupport(s, instant: true) }
            }
            if let p = c.startPerk {
                var taken: [String] = []
                if let k = resolve(RewardDef(perk: p), taken: &taken).perk.flatMap({ content.perkIndex($0) }) { perks.append(k); rebuildMods(); gained(content.perkDefs[k]) }
            }
        }
        if l != nil && mods.has(.overdraft) {
            count = max(1, Int((Float(count) * (1 - mods.c(.overdraft))).rounded()))
        }
        stats.startCount = count
        evolve(silent: l == nil)
    }

    /// Soldiers shown on the road. A capped commander banks the rest as veterancy.
    public var headcount: Int { leader?.cap.map { min($0, count) } ?? count }
    /// Strength each shown soldier carries.
    public var veterancy: Float { count > 0 ? Float(count) / Float(max(1, headcount)) : 1 }
    public var stanceCharge: Float { tac.charge }
    var bodyCap: Int { leader?.bodies ?? rules.maxBodies }

    func cue(_ c: Cue, _ x: Float, _ z: Float, every: Int = 0) {
        guard recordEvents else { return }
        if every > 0 {
            if let t = tac.lastCue[c], tick - t < every { return }
            tac.lastCue[c] = tick
        }
        emit(.cue(c, x: x, z: z))
    }

    // MARK: Prototypes

    /// The prototype these parts would complete, if any.
    /// Prototypes only form once the run is far enough along.
    public var protosOpen: Bool { !has(.noProto) && (stage.plan?.tier ?? stage.route?.depth ?? 99) >= (content.director?.protoDepth ?? 0) }

    func prototype(weapon w: Int, attachments a: [Int], perks p: [Int]) -> Int? {
        guard protosOpen else { return nil }
        let base = content.weapons[content.baseWeapon(w)].id
        for (i, d) in content.weapons.enumerated() {
            guard let pr = d.proto, pr.base == base else { continue }
            if a.contains(where: { content.attachmentDefs[$0].id == pr.attachment }) && p.contains(where: { content.perkDefs[$0].id == pr.perk }) { return i }
        }
        return nil
    }

    func evolve(silent: Bool = false) {
        let want = prototype(weapon: weapon, attachments: attachments, perks: perks) ?? content.baseWeapon(weapon)
        guard want != weapon else { return }
        weapon = want
        if !silent && content.weapons[want].proto != nil {
            stats.weaponsTaken.append(want)
            tally("protos"); tally("proto_" + content.weapons[want].id)
            emit(.prototype(weapon: want))
        }
    }

    /// How close taking this reward brings the squad to a prototype: the prototype and the parts held after.
    public func protoProgress(_ r: RewardDef) -> (weapon: Int, parts: Int)? {
        var w = content.baseWeapon(weapon), a = attachments, p = perks
        var key = ""
        if let x = r.weapon.flatMap({ content.weaponIndex($0) }) { if x == w { return nil }; w = x; key = content.weapons[x].id }
        else if let x = r.attachment.flatMap({ content.attachmentIndex($0) }) { a.append(x); key = content.attachmentDefs[x].id }
        else if let x = r.perk.flatMap({ content.perkIndex($0) }) { p.append(x); key = content.perkDefs[x].id }
        else { return nil }
        if content.weapons[weapon].proto != nil { return nil }
        let base = content.weapons[w].id
        for (i, d) in content.weapons.enumerated() {
            guard let pr = d.proto, pr.base == base, key == pr.base || key == pr.attachment || key == pr.perk else { continue }
            var parts = 1
            if a.contains(where: { content.attachmentDefs[$0].id == pr.attachment }) { parts += 1 }
            if p.contains(where: { content.perkDefs[$0].id == pr.perk }) { parts += 1 }
            if parts >= 2 { return (i, parts) }
        }
        return nil
    }

    /// The prototype for the weapon in hand and which of its three parts are held.
    public var protoParts: (weapon: Int, parts: [Bool])? {
        guard content.weapons[weapon].proto == nil else { return nil }
        let base = content.weapons[weapon].id
        var best: (weapon: Int, parts: [Bool])?
        for (i, d) in content.weapons.enumerated() {
            guard let pr = d.proto, pr.base == base else { continue }
            let parts = [true, attachments.contains { content.attachmentDefs[$0].id == pr.attachment },
                         perks.contains { content.perkDefs[$0].id == pr.perk }]
            if best == nil || parts.filter({ $0 }).count > best!.parts.filter({ $0 }).count { best = (i, parts) }
        }
        return best
    }

    /// Weapon level after taking weapon `w`.
    public func levelAfter(_ w: Int) -> Int {
        if w == content.baseWeapon(weapon) { return weaponLevel + 1 }
        guard isRun, let keep = content.run?.keepLevels else { return 1 }
        return 1 + Int((Float(weaponLevel - 1) * keep).rounded())
    }

    func drawWeapon() -> String? {
        let cur = content.weapons[content.baseWeapon(weapon)].id
        if has(.pistol) || mods.has(.onetrick) { return cur }
        var pool = draw?.arsenal ?? content.weapons.filter { $0.proto == nil }.dropFirst().map { $0.id }
        pool.removeAll { $0 == cur }
        return pool.isEmpty ? cur : offerRNG.pick(pool)
    }

    // MARK: Per-tick

    func updateTactics() {
        tac.burstBudget = min(6, tac.burstBudget + 0.1)
        let moving = abs(squadVX) > 1.5
        if mods.has(.phalanx) { tac.charge = clamp(tac.charge + (moving ? -1.5 : 0.6) * dt, 0, 1) }
        else if mods.has(.momentum) { tac.charge = clamp(tac.charge + (moving ? 1.2 : -0.35) * dt, 0, 1) }
        if mods.has(.hotBarrel) && !exiting && tick % ticks(6) == 0 && count > 10 {
            tac.toll += Float(count) * mods.c(.hotBarrel)
            let k = Int(tac.toll)
            if k > 0 { tac.toll -= Float(k); removeSoldiers(k, cause: .toll, near: (squadX, squadZ)) }
        }
        updateObstacles()
        if let plan = stage.plan, !tac.reinforced, tick % 30 == 0, !inBossFight, !exiting, boss == nil, squadZ > 30,
           content.director?.reinforce != nil, !mods.has(.famine), !has(.noMedkits), count > 0, Float(count) < plan.start * 0.4, squadZ < stage.length - 120 {
            reinforce(plan)
        }
        while let e = tac.lateSpawns.first, e.at - squadZ < 45 {
            tac.lateSpawns.removeFirst()
            spawn(e, now: true)
        }
        if !zones.isEmpty {
            zones.removeAll { $0.until < tick }
            spreadZones()
            if tick % 10 == 0 {
                tac.source = .blasts
                for zn in zones {
                    for j in enemies.indices where enemies[j].alive {
                        let dx = enemies[j].x - zn.x, dz = enemies[j].z - zn.z
                        if dx * dx + dz * dz < zn.r * zn.r { damageEnemy(j, zn.dps * dt * 10, knock: 0) }
                    }
                }
                tac.source = .weapons
            }
        }
    }

    /// A badly thinned squad finds one cheap barrel of reinforcements per stage.
    func reinforce(_ plan: PlanDef) {
        let z = squadZ + 40
        if gates.contains(where: { abs($0.z - z) < 8 }) || barrels.contains(where: { abs($0.z - z) < 8 })
            || obstacles.contains(where: { abs($0.z - z) < $0.halfLength + 8 }) { return }
        tac.reinforced = true
        let x: Float = squadX > 0 ? -2.4 : 2.4
        let troops = niceRound(plan.start * (content.director?.reinforce ?? 0.3))
        spawnBarrel(x: x, z: z, hp: Float(niceRound(max(10, dps * 0.6))), style: .drum, radius: 1.1, reward: RewardDef(troops: troops), drift: 0)
        cue(.reinforce, x, z)
    }

    var tacticDamage: Float {
        var m: Float = 1 + tac.spite
        if mods.has(.phalanx) { m *= 1 + mods.p(.phalanx) * tac.charge }
        if mods.has(.momentum) { m *= 1 + mods.p(.momentum) * tac.charge }
        if mods.has(.glass) { m *= 1 + mods.p(.glass) }
        return m * masteryDamage
    }

    var gateGain: Float {
        var m: Float = 1 + mods.p(.recruiter) + mods.p(.cursed)
        if mods.has(.blackMarket) { m *= 1 - mods.c(.blackMarket) }
        return m
    }

    /// Short-range weapons still reach barrels and gates from a useful distance.
    public var structureRange: Float { weaponDef.reachScale != nil ? max(weaponDef.range, 22) : weaponDef.range }

    var focusBonus: Float { (rules.focusBonus ?? 0) + (leader?.focus ?? 0) + mods.p(.tunnel) }

    // MARK: Squad bookkeeping

    func bank(_ n: Int) -> Int {
        guard let cap = leader?.cap, let k = leader?.overflow, count + n > cap else { return n }
        let free = max(0, cap - count)
        tac.overflow += Float(n - free) * k
        let got = Int(tac.overflow + 0.001)
        tac.overflow -= Float(got)
        return free + got
    }

    /// Adjusts a combat loss for drawbacks.
    func amplifyLoss(_ n: Int) -> Int {
        let x = lossExtra
        guard x != 0 else { return n }
        tac.glass += Float(n) * x
        let k = Int(tac.glass)
        tac.glass -= Float(k)
        return max(0, min(count, n + k))
    }

    func noteLoss(_ n: Int, _ cause: LossCause) {
        guard n > 0 else { return }
        stats.losses[cause, default: 0] += n
        switch cause {
        case .strike: stats.lostToStrikes += n
        case .sacrifice: stats.sacrificed += n
        case .horde: stats.lostToHorde += n
        case .barrel: stats.lostToBarrels += n
        case .gate: stats.lostToGates += n
        case .slam, .crush, .flood: stats.lostToBoss += n
        case .spit, .charge, .spikes, .toll, .road, .fire, .leap: stats.lostToHazards += n
        }
        if inBossFight && cause != .gate && cause != .toll && cause != .horde { mst.bossHitTaken = true }
        guard cause != .sacrifice else { return }
        if cause != .gate && cause != .toll {
            tac.wounded += Float(n)
            if mods.has(.martyr) && tac.burstBudget >= 1 {
                tac.burstBudget -= 1
                let dmg = max(10, dps) * mods.p(.martyr) * min(3, 0.5 + Float(n) / Float(max(1, count)) * 20)
                pendingBursts.append((squadX + rng.range(-halfWidth, halfWidth), squadZ + halfDepth + 1.5, 3, dmg))
                emit(.explosion(x: squadX, z: squadZ + halfDepth + 1.5, radius: 2, big: false))
            }
        }
        if var m = tac.moment, tick - tac.momentTick < ticks(2.5) {
            m.lost += n
            if m.cause != cause && n * 2 > m.lost { m.cause = cause }
            tac.moment = m
        } else {
            tac.moment = Moment(stage: stageIndex, cause: cause, lost: n, before: count, progress: progress, boss: inBossFight)
            tac.momentTick = tick
        }
        if let m = tac.moment, m.share > (stats.worst?.share ?? 0) { stats.worst = m }
    }

    func surviveWipe() -> Bool {
        guard mods.has(.secondWind), !tac.revived else { return false }
        tac.revived = true
        count = max(5, Int(Float(stats.peak) * mods.p(.secondWind)))
        soldiers.removeAll()
        syncSoldiers()
        for i in enemies.indices where enemies[i].z - squadZ < 14 { enemies[i].alive = false }
        hazards.removeAll()
        trigger(.secondWind)
        cue(.revive, squadX, squadZ)
        return true
    }

    public var stageLog: StageLog {
        let lost = stats.losses.filter { $0.key != .sacrifice }.values.reduce(0, +)
        return StageLog(stage: stageIndex, boss: boss?.def ?? intel?.boss, start: stats.startCount, end: count, lost: lost,
                        seconds: time, won: outcome == .won)
    }

    // MARK: Obstacles and amplifiers

    func spawnObstacle(_ e: StageEvent) {
        let kind = e.obstacle ?? .wreck
        let hl = (e.depth ?? (kind == .wreck ? 8 : 1)) / 2
        obstacles.append(Obstacle(id: id(), kind: kind, x: e.x ?? 0, z: e.at + hl, halfWidth: (e.width ?? 2) / 2, halfLength: hl,
                                  loss: e.loss ?? 0.3))
        dressObstacle(&obstacles[obstacles.count - 1], e)
    }

    func spawnAmp(_ e: StageEvent) {
        amps.append(AmpGate(id: id(), x: e.x ?? 0, z: e.at, width: e.width ?? 3.5, mult: e.hpScale ?? 1.5, baseX: e.x ?? 0, slide: e.depth ?? 0))
    }

    func addAmp(before z: Float) {
        guard !amps.contains(where: { abs($0.z - (z - 14)) < 30 }) else { return }
        let x = rng.range(-2.5, 2.5)
        amps.append(AmpGate(id: id(), x: x, z: z - 14, width: 3.2, mult: 1 + mods.p(.amplifier), baseX: x, slide: 1.5))
    }

    func overcharged(_ v: Int) -> Int { v >= 9999 ? v : v + max(2, Int(Float(abs(v)) * mods.p(.overcharge))) }

    /// The stretch of road the squad may occupy beside a wreck.
    var laneBounds: (Float, Float)? {
        for o in obstacles where o.kind == .wreck && o.side != 0 {
            let gap = o.halfWidth + 0.1
            if o.side < 0 { let hi = max(steerMin, o.x - gap - halfWidth * 0.6); return (steerMin, hi) }
            return (min(steerMax, o.x + gap + halfWidth * 0.6), steerMax)
        }
        return nil
    }

    func updateObstacles() {
        guard !obstacles.isEmpty || !amps.isEmpty else { return }
        // A hazard's damage can chain into the boss's death, which clears every obstacle.
        for i in obstacles.indices where i < obstacles.count {
            var o = obstacles[i]
            switch o.kind {
            case .wreck:
                let inside = o.z - o.halfLength < squadZ + halfDepth + 1 && o.z + o.halfLength > squadZ - halfDepth
                if inside && o.side == 0 {
                    o.side = squadX < o.x ? -1 : 1
                    // A wreck near one rail leaves only the wide side.
                    if o.x - o.halfWidth + rules.roadHalfWidth < 2.5 { o.side = 1 }
                    if rules.roadHalfWidth - (o.x + o.halfWidth) < 2.5 { o.side = -1 }
                }
                if !inside { o.side = 0 }
            case .spikes:
                if !o.hit && o.z - o.halfLength < squadZ + halfDepth * 0.5 {
                    o.hit = true
                    let inside = soldiers.filter { abs($0.x - o.x) < o.halfWidth }.count
                    let jeep = supports.contains { content.supportDefs[$0.def].role == .ram }
                    if inside > 0 && !jeep {
                        let per = Float(count) / Float(max(1, soldiers.count))
                        let k = max(1, Int((Float(inside) * per * o.loss).rounded(.up)))
                        cue(.spikes, o.x, o.z)
                        mst.roadHit = true
                        removeSoldiers(k, cause: .spikes, near: (o.x, o.z))
                    }
                }
            default: updateRoadHazard(&o)
            }
            guard i < obstacles.count else { break }
            obstacles[i] = o
        }
        for i in amps.indices where amps[i].slide > 0 { amps[i].x = amps[i].baseX + dsin(time * 1.3) * amps[i].slide }
        let z = squadZ
        obstacles.removeAll { $0.z + $0.halfLength < z - 14 }
        amps.removeAll { $0.z < z - 10 }
    }

    func amplify(_ p: inout Projectile, from z0: Float) {
        guard !p.amped, !amps.isEmpty else { return }
        for i in amps.indices where amps[i].z >= z0 - 0.3 && amps[i].z <= p.z && abs(p.x - amps[i].x) <= amps[i].width / 2 {
            p.damage *= amps[i].mult; p.amped = true
            amps[i].lastHit = tick
            cue(.amp, p.x, amps[i].z, every: 20)
            return
        }
    }

    /// Ramming perks and the jeep break weakened barrels on contact.
    func ramBarrel(_ i: Int) -> Bool {
        let b = barrels[i]
        guard b.style != .bomb else { return false }
        var limit = mods.p(.ram)
        for s in supports where content.supportDefs[s.def].role == .ram { limit = max(limit, content.supportDefs[s.def].power ?? 0.5) }
        if b.style == .barricade && supports.contains(where: { content.supportDefs[$0.def].role == .ram }) { limit = 1 }
        guard limit > 0, b.hp <= b.maxHP * limit else { return false }
        cue(.ram, b.x, b.z)
        if mods.has(.ram) { trigger(.ram) }
        damageBarrel(i, b.hp + 1)
        return true
    }

    // MARK: Enemies

    func prepare(_ e: inout Enemy, _ d: EnemyDef) {
        if d.behavior == .riot { e.shield = e.maxHP * (d.power ?? 2); e.maxShield = e.shield }
        if d.behavior == .spitter { e.timer = rng.range(0.2, 1.6) }
        if d.behavior == .screamer { e.timer = 0.3 }
        if d.behavior == .mender || d.behavior == .carrier { e.timer = rng.range(0.5, 1.5) }
    }

    func mutate(_ i: Int, _ m: Mutation?) {
        let m = m ?? pickMutation()
        enemies[i].mutation = m
        enemies[i].maxHP *= m == .armor ? 10 : (m == .split ? 14 : 12)
        enemies[i].hp = enemies[i].maxHP
        enemies[i].bite *= 6
    }

    func gatherAuras() {
        tac.auras.removeAll(keepingCapacity: true)
        for e in enemies where e.alive && e.active && e.stun <= 0 && content.enemies[e.def].behavior == .screamer {
            tac.auras.append((e.x, e.z, content.enemies[e.def].power ?? 0.6))
        }
    }

    /// Movement for special enemies and shared status.
    func behave(_ e: inout Enemy, _ d: EnemyDef, dist: Float, holdZ: Float, vx: inout Float, vz: inout Float) {
        if !tac.auras.isEmpty && d.behavior != .screamer {
            e.hasted = false
            for a in tac.auras where abs(a.0 - e.x) < 6 && abs(a.1 - e.z) < 9 { vz *= 1 + a.2; vx *= 1 + a.2; e.hasted = true; break }
        } else { e.hasted = false }
        if e.pinned > 0 { e.pinned -= dt; vz *= 0.5; vx *= 0.5 }
        if e.stun > 0 && !(e.mode == 1 && (d.behavior == .leaper || d.behavior == .burrower)) { e.stun -= dt; vx = 0; vz = 0; return }
        let reach = d.reach ?? 20
        switch d.behavior {
        case .riot:
            if e.shield <= 0 { vz *= 1.5 }
        case .saboteur:
            if e.mode == 0 {
                // Head for the best gate standing ahead of the squad.
                var best = 0, bv = 0
                for g in gates where !g.used && !g.isSpecial && g.z > squadZ + 6 && g.z < e.z + 2 && g.z > e.z - 30 && !g.drained {
                    let v = g.apply(count) - count
                    if v > bv { bv = v; best = g.id }
                }
                if best != 0 { e.target = best; e.mode = 1 }
            }
            if e.mode == 1 || e.mode == 2 {
                guard let gi = gates.firstIndex(where: { $0.id == e.target && !$0.used }) else { e.mode = 3; break }
                let g = gates[gi]
                let tx = clamp(e.x, g.x - g.width / 2 + 0.6, g.x + g.width / 2 - 0.6)
                if e.mode == 1 {
                    vx = clamp((tx - e.x) * 3, -6, 6)
                    vz = -d.speed * 1.3
                    if e.z <= g.z + 0.8 { e.mode = 2; gates[gi].drained = true; e.timer = 0 }
                } else {
                    vx = 0; vz = -g.drift; e.kz = 0
                    e.timer += dt * (d.power ?? 0.08)
                    cue(.sabotage, e.x, e.z, every: 40)
                    if g.mult > 0 {
                        if e.timer >= 0.03 { gates[gi].mult = max(0.6, ((g.mult - 0.03) * 100).rounded() / 100); e.timer = 0 }
                    } else {
                        let step = max(1, Int(Float(max(count, 10)) * 0.02))
                        if e.timer >= 0.02 {
                            e.timer = 0
                            let floor = -max(2, count / 4)
                            gates[gi].value = max(floor, g.value - step)
                            emit(.gateTick(id: g.id, value: gates[gi].value, x: g.x, z: g.z))
                        }
                    }
                }
            }
        case .spitter:
            if e.mode == 0 && dist < reach && e.z > squadZ + 8 && holdZ > e.z { e.mode = 1 }
            if e.mode == 1 && holdZ < e.z + 4 { e.mode = 3 }
            if e.mode == 1 {
                // Keep pace with the squad while spitting.
                vz = inBossFight ? 0 : speed * pace
                vx = 0; e.kz = 0
                e.timer -= dt
                if e.timer <= 0 {
                    // One mark at a time and none beside a wreck, so there is always a way out.
                    let busy = hazards.contains { $0.live } || obstacles.contains { $0.z + $0.halfLength > squadZ - 4 && $0.z - $0.halfLength < squadZ + 22 }
                    if !busy && !inBossFight {
                        let warn: Float = 1.3
                        // Aim at the squad, leaning toward the nearer rail so the far side stays clear.
                        let half: Float = 1.6, lim = rules.roadHalfWidth - half
                        let aim = squadX + rng.range(-0.5, 0.5)
                        let right = squadX > 0.1 || (squadX > -0.1 && aim >= squadX)
                        var cx = right ? max(aim, steerMin + halfWidth + half) : min(aim, steerMax - halfWidth - half)
                        cx = clamp(cx, -lim, lim)
                        hazards.append(Hazard(id: id(), x: cx, halfWidth: half, start: tick, hitAt: tick + ticks(warn),
                                              loss: min(1, (d.power ?? 0.25) * (content.run?.active?.loss ?? 1)),
                                              wasInside: abs(squadX - cx) < half + halfWidth * 0.6, done: false))
                        let h = hazards.count - 1
                        hazards[h].kind = .spit; hazards[h].z = squadZ + speed * warn
                        hazards[h].fromX = e.x; hazards[h].fromZ = e.z
                        cue(.spit, e.x, e.z)
                        e.uses += 1
                    }
                    e.timer = 2.6
                    if e.uses >= 2 || inBossFight { e.mode = 3 }
                }
            }
        case .charger:
            if e.mode == 0 && dist < reach && dist > 6 && holdZ > e.z && !inBossFight && !hazards.contains(where: { $0.live })
                && !obstacles.contains(where: { $0.kind == .wreck && $0.z + $0.halfLength > squadZ - 4 && $0.z - $0.halfLength < squadZ + 22 }) {
                e.mode = 1; e.timer = 1.1
                e.laneX = clamp(squadX + rng.range(-0.6, 0.6), -4.3, 4.3)
                hazards.append(Hazard(id: id(), x: e.laneX, halfWidth: 1.3, start: tick, hitAt: tick + ticks(1.1 + dist / 26), loss: 0,
                                      wasInside: abs(squadX - e.laneX) < 1.3 + halfWidth, done: false))
                let h = hazards.count - 1
                hazards[h].kind = .charge; hazards[h].owner = e.id; hazards[h].z = squadZ
                cue(.charge, e.x, e.z)
            }
            if e.mode == 1 {
                vx = clamp((e.laneX - e.x) * 5, -9, 9); vz = 0; e.kz = 0
                e.timer -= dt
                if e.timer <= 0 { e.mode = 2 }
            } else if e.mode == 2 {
                vx = 0; vz = -26; e.kz = 0; e.kx = 0; e.x = e.laneX
            }
        case .screamer:
            if dist < reach { vz *= 0.5 }
            e.timer -= dt
            if e.timer <= 0 && dist < 26 { e.timer = 3.5; cue(.scream, e.x, e.z, every: 60) }
        case .leaper, .burrower, .mender, .carrier: behaveNew(&e, d, dist: dist, holdZ: holdZ, vx: &vx, vz: &vz)
        default: break
        }
    }

    /// A charger ploughing into the squad. Returns true when it has been handled.
    func chargeContact(_ e: Enemy, _ d: EnemyDef) -> Bool {
        guard d.behavior == .charger, e.mode == 2 else { return false }
        let inside = soldiers.filter { abs($0.x - e.x) < 1.4 }.count
        let per = Float(count) / Float(max(1, soldiers.count))
        let k = max(1, Int((Float(max(1, inside)) * per * (d.power ?? 0.4) * (1 - mods.p(.bulwark))).rounded(.up)))
        cue(.chargeHit, e.x, e.z)
        removeSoldiers(k, cause: .charge, near: (e.x, e.z))
        streak = 0
        return true
    }

    func endCharge(_ e: Enemy, dodged: Bool) {
        guard let h = hazards.firstIndex(where: { $0.owner == e.id && !$0.done }) else { return }
        hazards[h].done = true; hazards[h].hitAt = tick
        if dodged && hazards[h].wasInside { awardDodge(x: e.x) }
    }

    func awardDodge(x: Float) {
        stats.dodges += 1
        score += rules.scorePerDodge
        boostUntil = tick + ticks(rules.dodgeBoostTime * (1 + mods.p(.sidestep)))
        emit(.closeDodge)
        if mods.has(.minelayer) { layMine(x: squadX, power: mods.p(.minelayer)) }
        if mods.has(.airstrike) {
            let dmg = max(10, dps) * mods.p(.airstrike)
            cue(.airstrike, x, squadZ + 12)
            if inBossFight { tac.source = .perks; damageBoss(dmg); tac.source = .weapons }
            else { pendingBlasts.append((clamp(x, -3, 3), squadZ + 12, 6, dmg, true)) }
        }
    }

    /// Damage that gets through a shield or armor plates.
    func shieldHit(_ i: Int, _ dmg: Float, _ w: WeaponDef, angle: Float) -> Float {
        var dmg = dmg
        let brk = (w.breaker ?? 1) * (mods.impact > 0 ? 1.6 : 1) * (mods.corrode > 0 ? 2 : 1)
        if enemies[i].mutation == .armor { dmg *= min(1, 0.45 * brk) }
        guard enemies[i].shield > 0 else { return dmg }
        // Shots from a steep angle and arcs slip past the shield.
        if w.kind == .arc || w.kind == .flame || abs(angle) > 0.3 { return dmg }
        enemies[i].shield -= dmg * brk
        enemies[i].lastHit = tick
        enemies[i].active = true
        if enemies[i].shield <= 0 {
            enemies[i].shield = 0
            enemies[i].stun = 0.8
            cue(.shieldBreak, enemies[i].x, enemies[i].z)
        } else { cue(.shield, enemies[i].x, enemies[i].z - 0.4, every: 6) }
        return dmg * 0.1
    }

    /// Recruits earned by perks. On a run they are measured against the squad the stage expects
    /// and stop after a fixed budget, so they cannot compound without limit.
    func recruit(_ share: Float) {
        guard let plan = stage.plan else { addSoldiers(max(1, Int((Float(count) * share).rounded()))); return }
        let base = max(20, min(Float(count), plan.end)) * supply
        let budget = Int(max(20, plan.end) * supply * (content.director?.recruitCap ?? 0.2))
        let k = min(budget - tac.recruited, max(1, Int((base * share).rounded())))
        guard k > 0 else { return }
        tac.recruited += k
        addSoldiers(k)
    }

    func onKill(_ e: Enemy, _ d: EnemyDef) {
        if d.behavior == .charger { endCharge(e, dodged: false) }
        killed(e, d)
        if d.behavior == .screamer {
            for j in enemies.indices where enemies[j].alive && abs(enemies[j].x - e.x) < 6 && abs(enemies[j].z - e.z) < 9 {
                enemies[j].stun = 1.2
            }
            cue(.elite, e.x, e.z)
        }
        if e.mutation == .split {
            cue(.split, e.x, e.z)
            let sd = content.enemies[0]
            for k in 0..<6 {
                let a = Float(k) * 1.047
                let hp = e.maxHP / 14
                tac.pendingSpawns.append(Enemy(id: id(), def: 0, x: clamp(e.x + dcos(a) * 0.9, -5, 5), z: e.z + dsin(a) * 0.9,
                                               kx: dcos(a) * 5, kz: dsin(a) * 5, hp: hp, maxHP: hp, phase: a, active: true, alive: true,
                                               lastHit: -100, bite: max(e.bite / 6, (sd.bite ?? 0.5) * 0.1)))
            }
        }
        let notable = d.special || e.mutation != nil
        if e.mutation != nil { stats.eliteKills += 1 }
        if notable && !inBossFight {
            score += 50
            if mods.has(.bounty) {
                recruit(mods.p(.bounty))
            }
        }
        guard !perks.isEmpty || weaponDef.proto != nil else { return }
        if mods.has(.bloodMoney) && !inBossFight {
            tac.conscripts += mods.p(.bloodMoney)
            if tac.conscripts >= 0.02 { recruit(tac.conscripts); tac.conscripts = 0 }
        }
        let unit = min(e.maxHP, max(5, dps * 0.2))
        if mods.has(.corpseBomb) && tac.burstBudget >= 1 && rng.unit() < mods.p(.corpseBomb) {
            tac.burstBudget -= 1
            pendingBursts.append((e.x, e.z, 2.2 * blastScale, unit * 1.2))
            emit(.explosion(x: e.x, z: e.z, radius: 1.8, big: false))
        }
        if mods.has(.wildfire) && e.burn > 0 && tac.burstBudget >= 0.5 {
            tac.burstBudget -= 0.5
            var left = 4
            grid.forEach(x: e.x, z: e.z, radius: 2.5) { j in
                guard left > 0, j < enemies.count, enemies[j].alive, enemies[j].burn <= 0 else { return }
                enemies[j].burn = 2; enemies[j].burnDPS = max(e.burnDPS, unit * mods.p(.wildfire)); left -= 1
            }
        }
        if let pr = weaponDef.proto, pr.effect == .venom, tac.burstBudget >= 1, rng.unit() < 0.2 {
            tac.burstBudget -= 1
            pendingBursts.append((e.x, e.z, 2.4, unit * pr.power))
            emit(.reaction(kind: .shatter, x: e.x, z: e.z, radius: 2))
        }
    }

    // MARK: Weapons

    /// Extra effects of a squad hit on an enemy.
    func hitScale(_ i: Int, _ p: Projectile, _ w: WeaponDef) -> Float {
        var m: Float = 1
        let e = enemies[i]
        if let f = w.falloff, !inBossFight { m *= 1 + f * 0.5 - f * clamp((p.z - squadZ) / w.range, 0, 1) }
        if mods.has(.closeQuarters) && !inBossFight && p.z - squadZ < mods.t(.closeQuarters) { m *= 1 + mods.p(.closeQuarters) }
        if e.mutation != nil || content.enemies[e.def].special { m *= (w.hunter ?? 1) * (1 + mods.p(.hunter)) }
        return m
    }

    func protoHit(_ i: Int, _ dmg: Float, _ w: WeaponDef) {
        guard let pr = w.proto else { return }
        let x = enemies[i].x, z = enemies[i].z
        switch pr.effect {
        case .storm:
            if rng.unit() < 0.35 { arc(from: i, x: x, z: z, n: 3, r: 4, dmg: dmg * pr.power) }
        case .flak:
            if tac.burstBudget >= 1 && rng.unit() < 0.25 {
                tac.burstBudget -= 0.5
                pendingBursts.append((x, z, 1.8 * blastScale, dmg * pr.power))
                emit(.explosion(x: x, z: z, radius: 1.3, big: false))
            }
        case .shatter:
            if enemies[i].alive { enemies[i].chill = max(enemies[i].chill, 1) }
            if tac.burstBudget >= 1 && rng.unit() < 0.3 {
                tac.burstBudget -= 1
                react(.shatter, x, z, 2.2, dmg * pr.power)
            }
        case .dragon:
            if zones.count < 10 && rng.unit() < 0.04 { addZone(x, z, r: 2, dps: dmg * pr.power, time: 2.5) }
        case .saw:
            if tac.burstBudget >= 1 && rng.unit() < 0.2 {
                tac.burstBudget -= 0.5
                _ = cleave(x: x, z: z, r: 2.2, dmg: dmg * pr.power, knock: 2)
            }
        case .inferno, .cluster, .rail, .venom, .swarm: break
        }
    }

    func protoBlast(_ x: Float, _ z: Float, _ dmg: Float, _ w: WeaponDef) {
        guard let pr = w.proto else { return }
        switch pr.effect {
        case .inferno:
            addZone(x, z, r: w.splash * 1.2, dps: dmg * pr.power, time: 2.5)
        case .swarm:
            // Each missile releases two more that hunt fresh targets.
            for _ in 0..<2 where projectiles.count < 400 {
                guard let k = seekTarget(from: x + rng.range(-3, 3), range: w.range + 10), enemies[k].z > z + 1 else { continue }
                var p = Projectile(x: x, z: z, vx: rng.range(-10, 10), vz: w.speed, startZ: z, range: enemies[k].z - z,
                                   damage: dmg * pr.power, weapon: content.baseWeapon(weapon), alive: true)
                p.seek = enemies[k].id
                projectiles.append(p)
            }
        case .cluster:
            for k in 0..<3 {
                let a = Float(k) * 2.09 + Float(tick)
                pendingBursts.append((x + dcos(a) * 2.6, z + 1 + dsin(a) * 2.6, 1.6, dmg * pr.power))
                emit(.explosion(x: x + dcos(a) * 2.6, z: z + 1 + dsin(a) * 2.6, radius: 1.4, big: false))
            }
        default: break
        }
    }

    /// Where a grenade lands: past the front rank, on a special if one is near.
    func lobTarget(x: Float, from z0: Float, range: Float, front: Float, speed sp: Float) -> (Float, Float)? {
        var best: (Float, Float)?, bs = -Float.greatestFiniteMagnitude
        let reach = halfWidth + 2
        var k = rng.int(4)
        while k < enemies.count {
            let e = enemies[k]
            k += 4
            let dz = e.z - z0
            guard e.alive, dz > 1, dz < range, abs(e.x - squadX) < reach else { continue }
            var s = -abs(e.z - front - 3) - abs(e.x - x) * 1.2
            let special = e.mutation != nil || content.enemies[e.def].special
            if special { s += 9 } else if e.z > front + 9 { continue }
            if s > bs {
                bs = s
                // Lead the target, which keeps walking while the shell is in the air.
                let walk = e.mode == 1 ? 0 : content.enemies[e.def].speed
                best = (e.x, e.z - walk * dz / sp)
            }
        }
        return best
    }

    /// Snipers pick out specials and elites near the squad's lane.
    func huntTarget(range: Float) -> Int? {
        var best: Int?, bz = Float.greatestFiniteMagnitude
        for i in enemies.indices {
            let e = enemies[i]
            guard e.alive, !e.hidden, e.z > squadZ + 2, e.z - squadZ < range, abs(e.x - squadX) < halfWidth + 2 else { continue }
            if (e.mutation != nil || content.enemies[e.def].special) && e.z < bz { bz = e.z; best = i }
        }
        return best
    }

    // MARK: Support abilities

    func supportAbility(_ s: inout Support, _ d: SupportDef) {
        guard let role = d.role, !exiting else { return }
        s.ability -= dt
        guard s.ability <= 0 else { return }
        let boost = (1 + mods.p(.commander)) * runSupport
        switch role {
        case .medic:
            s.ability = 3
            let back = Int((tac.wounded * min(0.9, (d.power ?? 0.4) * boost)).rounded())
            tac.wounded = 0
            if back > 0 && !has(.noMedkits) { addSoldiers(back); cue(.heal, s.x, s.z) }
        case .stomp:
            let cx = s.x, cz = s.z + 2
            var near = 0
            for e in enemies where e.alive && abs(e.x - cx) < 4.5 && abs(e.z - cz) < 6 { near += 1; if near > 5 { break } }
            guard near > 5 else { s.ability = 0.3; return }
            s.ability = 3.5
            let dmg = max(d.minDPS, dps) * (d.power ?? 1) * boost
            tac.source = .support
            for j in enemies.indices where enemies[j].alive && abs(enemies[j].x - cx) < 5 && abs(enemies[j].z - cz) < 7 {
                enemies[j].stun = 0.8
                strike(j, dmg, knock: 10, heavy: true, shock: false, squad: false)
            }
            tac.source = .weapons
            cue(.stomp, cx, cz)
        case .engineer:
            // Plates the squad with armor and patches up the vehicle.
            s.ability = 4
            let cap = max(6, Float(max(count, stats.peak)) * (d.power ?? 0.2) * boost)
            var did = false
            if armor < cap { armor = min(cap, armor + cap * 0.35); did = true }
            for i in supports.indices where supports[i].armor < supports[i].maxArmor {
                supports[i].armor = min(supports[i].maxArmor, supports[i].armor + supports[i].maxArmor * 0.3); did = true
            }
            if did { cue(.repair, s.x, s.z) }
            if enemies.contains(where: { $0.active && $0.z - squadZ < 26 }) && !inBossFight { layMine(x: s.x, power: 0.6 * boost) }
        case .drone:
            // Marks the toughest enemy in sight, which then takes extra damage.
            s.ability = 2
            var best = -1, bh: Float = 0
            for i in enemies.indices where enemies[i].alive && !enemies[i].hidden && enemies[i].z > squadZ && enemies[i].z < squadZ + 30 {
                if enemies[i].hp > bh { bh = enemies[i].hp; best = i }
            }
            if best >= 0 {
                enemies[best].corrode = 4
                enemies[best].pinned = 2
                cue(.mark, enemies[best].x, enemies[best].z, every: 200)
            }
        case .gun, .ram: s.ability = 1000
        }
    }
}
