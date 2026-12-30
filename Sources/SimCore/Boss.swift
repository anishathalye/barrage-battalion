import Foundation

extension Simulation {
    func damageBoss(_ dmg: Float) {
        guard var b = boss, b.mode != .dead else { return }
        b.hp -= dmg
        b.lastHit = tick
        boss = b
        if b.hp <= 0 { killBoss() }
    }

    func damageArm(_ dmg: Float) {
        guard var b = boss, b.mode != .dead, b.hasArm else { return }
        let def = content.bosses[b.def]
        b.armHP -= dmg
        b.armLastHit = tick
        b.hp -= dmg * 0.5
        b.lastHit = tick
        boss = b
        if b.armHP <= 0 {
            emit(.armBroken(x: b.x + (def.armOffset ?? 2), z: b.z - def.radius))
            hazards.removeAll { !$0.done }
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
        if mods.has(.medic) {
            let lost = stats.lostToHorde + stats.lostToBarrels + stats.lostToBoss + stats.lostToStrikes
            let back = Int((Float(lost) * mods.p(.medic)).rounded())
            if back > 0 { addSoldiers(back); trigger(.medic) }
        }
        if let r = stage.route, !(r.next ?? []).isEmpty {
            exiting = true
            pace = 0
            exitAt = tick + ticks(1.8)
            for i in projectiles.indices { projectiles[i].alive = false }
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
        if let t = def.exposeAfter, !b.exposed, Float(tick - bossStartTick) * dt > t {
            b.exposed = true
            emit(.bossExposed)
        }
        if b.exposed {
            // An exposed boss also crumbles on its own, which bounds the length of any fight.
            let t = Float(tick - bossStartTick) * dt - (def.exposeAfter ?? 30)
            if t > 6 {
                b.hp -= b.maxHP * 0.012 * (t - 6) * dt
                if b.hp <= 0 { boss = b; killBoss(); return }
            }
        }
        if b.chill > 0 { b.chill -= dt }
        if b.burn > 0 {
            b.burn -= dt
            b.hp -= b.burnDPS * dt
            if b.burn <= 0 { b.burnDPS = 0 }
            if b.hp <= 0 { boss = b; killBoss(); return }
        }

        // Advance and track.
        let gap = b.z - squadZ
        if gap > def.minDistance && b.mode != .windup { b.z -= ph.speed * dt }
        if b.mode != .windup { b.x += clamp(squadX * 0.5 - b.x, -1.2 * dt, 1.2 * dt) }
        if gap <= def.minDistance + 0.05 {
            b.crush += max(2, 100 * b.squadScale * def.crushPerSecond) * dt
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
                for _ in 0..<ph.attacks.count {
                    let a = ph.attacks[b.attackIndex % ph.attacks.count]
                    b.attackIndex += 1
                    if a.needsArm == true && !b.hasArm { continue }
                    chosen = a
                    break
                }
                if let a = chosen {
                    b.current = a
                    b.mode = .windup
                    b.modeStart = tick
                    b.modeEnd = tick + ticks(a.windup)
                    beginAttack(a, boss: b, hitAt: b.modeEnd)
                    emit(.bossWindup(kind: a.kind))
                } else {
                    b.modeEnd = tick + ticks(1)
                }
            case .windup:
                if let a = b.current { finishAttack(a, boss: b) }
                b.mode = .recover
                b.modeStart = tick
                b.modeEnd = tick + ticks(b.current?.recover ?? 1)
            default: break
            }
        }
        boss = b
    }

    /// Escort bites and supply drops are authored for a squad of 100. Each stage fixes the
    /// scale in its data, so the numbers never depend on how the player is doing.
    func escortBite(_ def: BossDef, _ b: Boss) -> Float { (def.summonBite ?? 1) * b.squadScale }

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
        default: break
        }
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
            let k = b.squadScale
            let gs = (a.gates ?? []).map { g -> GateDef in
                var g = g
                g.perPoint = g.perPoint.map { $0 * b.hpScale / k }
                g.add = g.add.map { Int((Float($0) * k).rounded()) }
                g.max = g.max.map { Int((Float($0) * k).rounded()) }
                return g
            }
            spawnGates(gs, z: front, drift: 4)
        case .dropBarrel:
            let side: Float = squadX > 0 ? -3 : 3
            var r = a.reward ?? RewardDef()
            r.troops = r.troops.map { Int((Float($0) * b.squadScale).rounded()) }
            spawnBarrel(x: side, z: front, hp: (a.hp ?? 100) * b.hpScale, style: .drum,
                        radius: 1.15, reward: r, drift: 3)
        default: break
        }
    }

    func updateHazards() {
        for i in hazards.indices where !hazards[i].done && tick >= hazards[i].hitAt {
            hazards[i].done = true
            let h = hazards[i]
            if let z = h.z { emit(.strike(x: h.x, z: z, halfWidth: h.halfWidth)) }
            else { emit(.bossSlam(x: h.x, halfWidth: h.halfWidth)) }
            guard !soldiers.isEmpty else { continue }
            let per = Float(count) / Float(soldiers.count)
            var inside: [Int] = []
            for (j, s) in soldiers.enumerated() where abs(s.x - h.x) < h.halfWidth { inside.append(j) }
            if inside.isEmpty {
                if h.wasInside {
                    stats.dodges += 1
                    score += rules.scorePerDodge
                    boostUntil = tick + ticks(rules.dodgeBoostTime * (1 + mods.p(.sidestep)))
                    emit(.closeDodge)
                }
                continue
            }
            var raw = min(count, max(1, Int((Float(inside.count) * per * h.loss).rounded(.up))))
            if let t = supports.firstIndex(where: { content.supportDefs[$0.def].slot == .front && $0.armor > 0 }) {
                let s = min(raw / 2, Int(supports[t].armor))
                supports[t].armor -= Float(s); supports[t].lastHit = tick
                stats.absorbed += s; raw -= s
            }
            let loss = soak(raw, at: (h.x, squadZ))
            let bodies = min(inside.count, soldiers.count - min(count - loss, rules.maxBodies))
            var drop = Set<Int>()
            for k in 0..<max(0, bodies) {
                let j = inside[k * inside.count / max(1, bodies)]
                drop.insert(j)
                emit(.soldierLost(x: soldiers[j].x, z: soldiers[j].z, cause: h.z == nil ? .slam : .strike))
            }
            soldiers = soldiers.enumerated().filter { !drop.contains($0.offset) }.map { $0.element }
            count -= loss
            if h.z == nil { stats.lostToBoss += loss } else { stats.lostToStrikes += loss }
            if loss > 0 { provoke() }
            syncSoldiers()
        }
    }
}
