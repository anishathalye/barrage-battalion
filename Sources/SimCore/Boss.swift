import Foundation

extension Simulation {
    /// The part of the boss the squad is shooting at.
    func bossAimX(_ b: Boss) -> Float {
        guard !b.twins.isEmpty else { return b.x }
        var best = b.x, bd = Float.greatestFiniteMagnitude
        for t in b.twins where !t.down && abs(t.x - squadX) < bd { bd = abs(t.x - squadX); best = t.x }
        return best
    }

    func exposeTime(_ def: BossDef) -> Float { (def.exposeAfter ?? 30) * (stage.plan?.bossHold ?? stage.op?.hold ?? 1) }

    func damageBoss(_ dmg: Float, x: Float? = nil) {
        guard var b = boss, b.mode != .dead else { return }
        stats.damage[tac.source.rawValue] += max(0, min(dmg, b.hp))
        if !b.twins.isEmpty {
            let ax = x ?? bossAimX(b)
            var k = -1, bd = Float.greatestFiniteMagnitude
            for i in b.twins.indices where !b.twins[i].down && abs(b.twins[i].x - ax) < bd { bd = abs(b.twins[i].x - ax); k = i }
            guard k >= 0 else { return }
            b.twins[k].hp -= dmg
            b.twins[k].lastHit = tick
            if b.twins[k].hp <= 0 {
                b.twins[k].hp = 0
                b.twins[k].reviveAt = tick + ticks(content.bosses[b.def].pair ?? 8)
                cue(.twinDown, b.twins[k].x, b.z)
            }
            b.hp = b.twins.reduce(0) { $0 + $1.hp }
        } else { b.hp -= dmg }
        b.lastHit = tick
        boss = b
        if b.hp <= 0 { killBoss() }
    }

    func damageArm(_ dmg: Float) {
        guard var b = boss, b.mode != .dead, b.hasArm else { return }
        let def = content.bosses[b.def]
        stats.damage[tac.source.rawValue] += max(0, min(dmg, b.armHP))
        b.armHP -= dmg
        b.armLastHit = tick
        b.hp -= dmg * 0.5
        b.lastHit = tick
        boss = b
        if b.armHP <= 0 {
            emit(.armBroken(x: b.x + (def.armOffset ?? 2), z: b.z - def.radius))
            tally("arms")
            mst.queue.removeAll()
            hazards.removeAll { !$0.done }
            for g in gates.indices { gates[g].hijackAt = 0 }
            b.hp -= b.maxHP * (def.armBreakDamage ?? 0.1)
            b.mode = .recover
            b.modeStart = tick
            b.modeEnd = tick + ticks(2.5)
            b.current = nil
            boss = b
        }
        if b.hp <= 0 { killBoss() }
    }

    func killBoss() {
        guard var b = boss, b.mode != .dead else { return }
        b.hp = 0
        b.mode = .dead
        b.modeStart = tick
        boss = b
        stats.bossSeconds = Float(tick - bossStartTick) * dt
        hazards.removeAll()
        for i in enemies.indices where enemies[i].alive {
            enemies[i].alive = false
            let e = enemies[i]
            emit(.enemyDied(def: e.def, x: e.x, z: e.z, phase: e.phase, force: 8))
        }
        barrels.removeAll()
        gates.removeAll()
        emit(.bossDied(x: b.x, z: b.z))
        bossKilled(b)
        if mods.has(.medic) && !has(.noMedkits) {
            let lost = stats.lostToHorde + stats.lostToBarrels + stats.lostToBoss + stats.lostToStrikes + stats.lostToHazards
            let back = Int((Float(lost) * mods.p(.medic)).rounded())
            if back > 0 { addSoldiers(back); trigger(.medic) }
        }
        if let r = stage.route, !(r.next ?? []).isEmpty {
            exiting = true
            pace = 0
            exitAt = tick + ticks(1.8)
            for i in projectiles.indices { projectiles[i].alive = false }
            obstacles.removeAll(); amps.removeAll(); zones.removeAll(); tac.pendingSpawns.removeAll()
            openExit()
        }
    }

    func updateBoss() {
        guard var b = boss, b.mode != .dead else { return }
        let def = content.bosses[b.def]

        if b.mode == .approach {
            if b.z - squadZ <= def.engageDistance {
                b.mode = .idle
                b.modeStart = tick
                b.modeEnd = tick + ticks(1.2)
                b.weakX = -def.radius * 0.5
                b.weakNext = tick + ticks(def.weakPeriod ?? 4)
                bossStartTick = tick
                stats.squadAtBoss = count
                emit(.bossArrived)
            }
            boss = b
            return
        }

        // Phase changes.
        let frac = b.hp / b.maxHP
        var phase = b.phase
        for (i, p) in def.phases.enumerated() where frac <= p.below && i > phase { phase = i }
        if phase != b.phase {
            b.phase = phase
            b.attackIndex = 0
            if isRun && runSeed != guidedSeed { b.attackIndex = rng.int(max(1, def.phases[phase].attacks.count)) }
            emit(.bossPhase(phase))
        }
        let ph = def.phases[b.phase]

        if let wr = def.weakRadius, tick >= b.weakNext {
            // The weak point always jumps to a different spot.
            let span = def.radius - wr
            let spots: [Float] = [-span, 0, span]
            let cur = spots.indices.min { abs(spots[$0] - b.weakX) < abs(spots[$1] - b.weakX) } ?? 0
            b.weakX = spots[(cur + 1 + rng.int(2)) % 3]
            b.weakNext = tick + ticks(def.weakPeriod ?? 4)
        }
        let fierce = self.fierce
        var rage: Float = 0
        if fierce {
            let limit = exposeTime(def) * (content.director?.enrage ?? 1)
            let t = Float(tick - bossStartTick) * dt - limit
            if t > 0 {
                if !b.enraged { b.enraged = true; cue(.enrage, b.x, b.z) }
                rage = t
            }
        } else if def.exposeAfter != nil, !b.exposed, Float(tick - bossStartTick) * dt > exposeTime(def) {
            b.exposed = true
            emit(.bossExposed)
        }
        var drain: Float = 0
        if b.exposed {
            // An exposed boss also crumbles on its own, which bounds the length of any fight.
            let t = Float(tick - bossStartTick) * dt - exposeTime(def)
            if t > 6 { drain += b.maxHP * 0.012 * (t - 6) * dt }
        }
        if b.chill > 0 { b.chill -= dt }
        if b.burn > 0 {
            b.burn -= dt
            drain += b.burnDPS * dt
            stats.damage[DamageSource.reactions.rawValue] += b.burnDPS * dt
            if b.burn <= 0 { b.burnDPS = 0 }
        }
        if b.twins.isEmpty { b.hp -= drain } else {
            for i in b.twins.indices {
                if !b.twins[i].down { b.twins[i].hp = max(0, b.twins[i].hp - drain) }
                if b.twins[i].down && b.twins[i].reviveAt == 0 { b.twins[i].reviveAt = tick + ticks(def.pair ?? 8) }
                if b.twins[i].down && tick >= b.twins[i].reviveAt && !b.exposed && rage < 15 && b.twins.contains(where: { !$0.down }) {
                    b.twins[i].hp = b.twins[i].maxHP * 0.4
                    b.twins[i].reviveAt = 0
                    cue(.twinUp, b.twins[i].x, b.z)
                }
                if !b.twins[i].down { b.twins[i].reviveAt = 0 }
                let home: Float = i == 0 ? -2.7 : 2.7
                b.twins[i].x = home + dsin(time * 0.7 + Float(i) * 2) * 0.6
            }
            b.hp = b.twins.reduce(0) { $0 + $1.hp }
        }
        if b.hp <= 0 { boss = b; killBoss(); return }

        // Advance and track.
        let gap = b.z - squadZ
        let rushing = b.current?.kind == .rush
        if rushing && b.mode == .windup, let h = hazards.last(where: { $0.kind == .rush && !$0.done }) {
            let left = Float(b.modeEnd - tick) * dt
            if left < 0.4 { b.z -= (b.z - (squadZ + def.radius + 2)) * min(1, dt / max(dt, left)) }
            b.x += (h.x - b.x) * min(1, dt * 6)
        } else if rushing && b.mode == .recover {
            b.z += (b.rushFrom - b.z) * min(1, dt * 3)
        } else {
            if gap > def.minDistance && b.mode != .windup && tick >= b.staggerUntil { b.z -= (ph.speed * (fierce ? 0.7 : 1) + (b.enraged ? 1.5 : 0)) * dt }
            if let hx = b.homeX { b.x += clamp(hx - b.x, -4 * dt, 4 * dt) }
            else if b.mode != .windup && b.twins.isEmpty { b.x += clamp(squadX * 0.5 - b.x, -1.2 * dt, 1.2 * dt) }
        }
        if has(.lastCall) && !b.enraged && gap > def.minDistance + 0.05 {
            b.crush += max(0.2, 100 * b.squadScale * def.crushPerSecond * 0.05) * dt
            if b.crush >= 1 { let n = Int(b.crush); b.crush -= Float(n); removeSoldiers(n, cause: .crush, near: (b.x, b.z)) }
        }
        if gap <= def.minDistance + 0.05 && !rushing {
            // An enraged boss grinds harder every second, so a fight that drags on is lost.
            let fury: Float = b.enraged ? 1.2 + rage * rage * 0.015 : (fierce ? 0.5 : 1)
            b.crush += max(2, 100 * b.squadScale * def.crushPerSecond) * fury * dt
            if b.crush >= 1 {
                let n = Int(b.crush)
                b.crush -= Float(n)
                removeSoldiers(n, cause: .crush, near: (b.x, b.z))
            }
        }

        if let e = def.escort, let rate = def.escortPerSecond, let ei = content.enemyIndex(e) {
            b.escort += rate * dt * (1 + Float(b.phase) * 0.25)
            if b.escort >= 20 {
                b.escort -= 20
                if enemies.count < 420 {
                    spawnHorde(def: ei, n: 20, x: rng.range(-1, 1), z: max(squadZ + 15, b.z + 3),
                               width: rules.roadHalfWidth * 1.9, depth: 1.6, hpScale: b.hpScale * (def.summonScale ?? 2),
                               active: true, biteScale: escortBite(def, b))
                }
            }
        }

        if tick >= b.modeEnd {
            switch b.mode {
            case .idle, .recover:
                var chosen: AttackDef?
                var attacks = ph.attacks
                if b.champion { attacks.insert(def.champion ?? Simulation.championAttack, at: min(1, attacks.count)) }
                for _ in 0..<attacks.count {
                    let a = attacks[b.attackIndex % attacks.count]
                    b.attackIndex += 1
                    if a.needsArm == true && !b.hasArm { continue }
                    chosen = a
                    break
                }
                if var a = chosen {
                    press(&a, champion: b.champion)
                    b.current = a
                    b.mode = .windup
                    b.modeStart = tick
                    b.modeEnd = tick + ticks(a.windup)
                    if a.kind == .rush { b.rushFrom = b.z }
                    if a.kind == .flood { b.homeX = squadX >= 0 ? 2.4 : -2.4 }
                    beginAttack(a, boss: b, hitAt: b.modeEnd)
                    beginNewAttack(a, boss: &b, hitAt: b.modeEnd)
                    emit(.bossWindup(kind: a.kind))
                } else {
                    b.modeEnd = tick + ticks(1)
                }
            case .windup:
                if let a = b.current { finishAttack(a, boss: b) }
                b.mode = .recover
                b.modeStart = tick
                b.modeEnd = tick + ticks((b.current?.recover ?? 1) * (b.enraged ? 0.6 : 1) * (b.champion ? 0.85 : 1))
                // Let a barrage or a rockslide finish before the next attack.
                if let q = mst.queue.last { b.modeEnd = max(b.modeEnd, q.at + ticks(q.warn + 0.5)) }
                if let o = obstacles.filter({ !$0.hit && $0.moving }).max(by: { $0.z < $1.z }) {
                    b.modeEnd = max(b.modeEnd, tick + ticks(max(0, (o.z - squadZ) / o.speed - 0.6)))
                }
            default: break
            }
        }
        boss = b
    }

    /// Later bosses attack faster and hit harder.
    func press(_ a: inout AttackDef, champion: Bool) {
        guard fierce else { return }
        let f = (stage.plan?.fury ?? stage.op?.fury ?? 0) + (champion ? 0.25 : 0)
        guard f > 0 else { return }
        switch a.kind {
        case .slam, .sweep, .flood, .rush, .barrage, .furnace, .roll:
            if a.kind != .roll { a.windup = max(min(a.windup, 1.05), a.windup * (1 - 0.18 * f)) }
            a.recover *= max(0.5, 1 - 0.35 * f)
            a.loss = a.loss.map { min(1, $0 * (1 + 0.2 * f)) }
            if a.kind == .barrage { a.duration = max(1.05, (a.duration ?? 1.2) * (1 - 0.1 * f)) }
        case .dropGates, .dropBarrel, .summon, .pods, .blackout, .hijack:
            a.recover *= max(0.6, 1 - 0.3 * f)
        }
    }

    static let championAttack = AttackDef(kind: .barrage, windup: 1.4, recover: 2.2, loss: 0.45, count: 2, duration: 1.2)

    /// Escort bites and supply drops are authored for a squad of 100. Each stage fixes the
    /// scale in its data, so the numbers never depend on how the player is doing.
    func escortBite(_ def: BossDef, _ b: Boss) -> Float { (def.summonBite ?? 1) * b.squadScale * (stage.plan?.bossBite ?? 1) }

    func addHazard(x: Float, half: Float, hitAt: Int, loss: Float) {
        // Always leave a gap the whole formation fits through, on the roomier side.
        let need = reachL + reachR + 0.6
        let half = min(half, max(1, rules.roadHalfWidth - need / 2))
        let lim = rules.roadHalfWidth - half
        var cx = clamp(x, -lim, lim)
        let left = cx - half + rules.roadHalfWidth, right = rules.roadHalfWidth - (cx + half)
        if max(left, right) < need {
            cx = left > right ? rules.roadHalfWidth - half : -rules.roadHalfWidth + half
        }
        hazards.append(Hazard(id: id(), x: cx, halfWidth: half, start: tick, hitAt: hitAt, loss: loss,
                              wasInside: abs(squadX - cx) < half, done: false))
    }

    func beginAttack(_ a: AttackDef, boss b: Boss, hitAt: Int) {
        switch a.kind {
        case .slam:
            let half = (a.width ?? 3) / 2
            addHazard(x: squadX, half: half, hitAt: hitAt, loss: a.loss ?? 0.5)
            if (a.lanes ?? 1) > 1, let h = hazards.last {
                // The second lane pins the far rail, leaving one gap wide enough for the formation.
                let road = rules.roadHalfWidth, need = reachL + reachR + 0.8
                let left = h.x - h.halfWidth + road, right = road - (h.x + h.halfWidth)
                let room = max(left, right) - need
                if room > 1.5 {
                    let w = min(half, room / 2)
                    addHazard(x: left > right ? -road + w : road - w, half: w, hitAt: hitAt, loss: a.loss ?? 0.5)
                }
            }
        case .sweep:
            let half = rules.roadHalfWidth / 2
            addHazard(x: squadX >= 0 ? half : -half, half: half, hitAt: hitAt, loss: a.loss ?? 0.5)
        case .flood:
            // Water covers the half of the road the boss climbed onto and stays for a while.
            let half = rules.roadHalfWidth / 2
            let cx: Float = (b.homeX ?? squadX) >= 0 ? half : -half
            addHazard(x: cx, half: half, hitAt: hitAt, loss: a.loss ?? 0.3)
            hazards[hazards.count - 1].kind = .flood
            hazards[hazards.count - 1].linger = ticks(a.duration ?? 4)
        case .rush:
            addHazard(x: squadX, half: (a.width ?? 4) / 2, hitAt: hitAt, loss: a.loss ?? 0.5)
            hazards[hazards.count - 1].kind = .rush
        case .hijack:
            // One wide gate drifts in. The boss marks it, then rewrites it as a penalty.
            let k = b.squadScale * supply
            let v = max(3, Int(Float(a.gates?.first?.add ?? 15) * k))
            let top = max(v, Int(Float(a.gates?.first?.max ?? 20) * k))
            let per = (a.gates?.first?.perPoint ?? 20) * b.hpScale / k
            let def = content.bosses[b.def]
            let z = max(b.z - def.radius - 1, squadZ + 16)
            spawnGates([GateDef(x: clamp(squadX, -2.5, 2.5), width: 4.5, add: v, perPoint: per, max: top)], z: z, drift: 3.2)
            gates[gates.count - 1].hijackAt = hitAt
        default: break
        }
    }

    func hijack(_ i: Int) {
        gates[i].hijackAt = 0
        gates[i].hijacked = true
        gates[i].value = -max(3, abs(gates[i].maxValue))
        gates[i].progress = 0
        cue(.hijack, gates[i].x, gates[i].z)
    }

    func finishAttack(_ a: AttackDef, boss b: Boss) {
        let def = content.bosses[b.def]
        let front = max(b.z - def.radius - 1, squadZ + 13)
        switch a.kind {
        case .summon:
            let n = a.count ?? 10
            spawnHorde(def: content.enemyIndex(a.enemy ?? "") ?? 0, n: n, x: 0, z: max(squadZ + 11, b.z - 2),
                       width: rules.roadHalfWidth * 1.8, depth: max(2, Float(n) / 20), hpScale: b.hpScale * (def.summonScale ?? 2),
                       active: true, biteScale: escortBite(def, b))
        case .dropGates:
            let k = b.squadScale * supply
            let gs = (a.gates ?? []).map { g -> GateDef in
                var g = g
                g.perPoint = g.perPoint.map { $0 * b.hpScale / k }
                g.add = g.add.map { Int((Float($0) * ($0 < 0 ? b.squadScale : k)).rounded()) }
                g.max = g.max.map { Int((Float($0) * ($0 < 0 ? b.squadScale : k)).rounded()) }
                return g
            }
            spawnGates(gs, z: front, drift: 4)
        case .dropBarrel:
            let side: Float = squadX > 0 ? -3 : 3
            var r = a.reward ?? RewardDef()
            r.troops = r.troops.map { Int((Float($0) * b.squadScale * supply).rounded()) }
            spawnBarrel(x: side, z: front, hp: (a.hp ?? 100) * b.hpScale, style: .drum,
                        radius: 1.15, reward: r, drift: 3)
        default: break
        }
    }

    func updateHazards() {
        // An airstrike earned by a dodge can kill the boss, which clears every hazard.
        for i in hazards.indices where i < hazards.count && hazards[i].done && hazards[i].linger > 0 {
            hazards[i].linger -= 1
            let h = hazards[i]
            if h.linger == 0 { hazards[i].hitAt = tick; continue }
            let inside = soldiers.filter { abs($0.x - h.x) < h.halfWidth }.count
            guard inside > 0 else { continue }
            hazards[i].accum += Float(inside) / Float(max(1, soldiers.count)) * Float(count) * h.loss * 0.5 * dt
            if hazards[i].accum >= 1 {
                let n = Int(hazards[i].accum)
                hazards[i].accum -= Float(n)
                removeSoldiers(n, cause: h.kind == .fire ? .fire : .flood, near: (h.x, squadZ))
            }
        }
        for i in hazards.indices where !hazards[i].done && hazards[i].kind == .charge {
            // The telegraph lasts until the charger is through.
            if tick > hazards[i].hitAt + ticks(2) { hazards[i].done = true }
        }
        for i in hazards.indices where i < hazards.count && !hazards[i].done && hazards[i].kind != .charge && tick >= hazards[i].hitAt {
            hazards[i].done = true
            let h = hazards[i]
            let cause: LossCause = h.kind == .spit ? .spit : h.kind == .flood ? .flood : h.kind == .leap ? .leap : h.kind == .fire ? .fire : (h.z == nil ? .slam : .strike)
            if h.kind == .spit { cue(.acid, h.x, squadZ) }
            else if h.kind == .flood { cue(.flood, h.x, squadZ) }
            else if h.kind == .leap { cue(.chargeHit, h.x, squadZ) }
            else if h.kind == .fire { cue(.vent, h.x, squadZ) }
            else if let z = h.z { emit(.strike(x: h.x, z: z, halfWidth: h.halfWidth)) }
            else { emit(.bossSlam(x: h.x, halfWidth: h.halfWidth)) }
            guard !soldiers.isEmpty else { continue }
            let per = Float(count) / Float(soldiers.count)
            var inside: [Int] = []
            for (j, s) in soldiers.enumerated() where abs(s.x - h.x) < h.halfWidth { inside.append(j) }
            if inside.isEmpty {
                if h.wasInside { awardDodge(x: h.x) }
                continue
            }
            var raw = min(count, max(1, Int((Float(inside.count) * per * h.loss).rounded(.up))))
            if let t = supports.firstIndex(where: { content.supportDefs[$0.def].slot == .front && $0.armor > 0 }) {
                let s = min(raw / 2, Int(supports[t].armor))
                supports[t].armor -= Float(s); supports[t].lastHit = tick
                stats.absorbed += s; raw -= s
            }
            let loss = soak(amplifyLoss(raw), at: (h.x, squadZ))
            let bodies = min(inside.count, soldiers.count - min(count - loss, bodyCap))
            var drop = Set<Int>()
            for k in 0..<max(0, bodies) {
                let j = inside[k * inside.count / max(1, bodies)]
                drop.insert(j)
                emit(.soldierLost(x: soldiers[j].x, z: soldiers[j].z, cause: cause))
            }
            soldiers = soldiers.enumerated().filter { !drop.contains($0.offset) }.map { $0.element }
            noteLoss(loss, cause)
            count -= loss
            if loss > 0 { provoke() }
            syncSoldiers()
        }
    }
}
