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
    }

    func updateBoss() {
        guard var b = boss, b.mode != .dead else { return }
        let def = content.bosses[b.def]

        if b.mode == .approach {
            if b.z - squadZ <= def.engageDistance {
                b.mode = .idle
                b.modeStart = tick
                b.modeEnd = tick + ticks(1.6)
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
            emit(.bossPhase(phase))
        }
        let ph = def.phases[b.phase]

        // Advance and track.
        let gap = b.z - squadZ
        if gap > def.minDistance && b.mode != .windup { b.z -= ph.speed * dt }
        if b.mode != .windup { b.x += clamp(squadX * 0.5 - b.x, -1.2 * dt, 1.2 * dt) }
        if gap <= def.minDistance + 0.05 {
            b.crush += max(2, Float(max(stats.squadAtBoss, 10)) * def.crushPerSecond) * dt
            if b.crush >= 1 {
                let n = Int(b.crush)
                b.crush -= Float(n)
                removeSoldiers(n, cause: .crush, near: (b.x, b.z))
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
        updateHazards()
    }

    func addHazard(x: Float, half: Float, hitAt: Int, loss: Float) {
        let lim = rules.roadHalfWidth - half
        let cx = clamp(x, -lim, lim)
        hazards.append(Hazard(id: id(), x: cx, halfWidth: half, start: tick, hitAt: hitAt, loss: loss,
                              wasInside: abs(squadX - cx) < half, done: false))
    }

    func beginAttack(_ a: AttackDef, boss b: Boss, hitAt: Int) {
        switch a.kind {
        case .slam:
            let half = (a.width ?? 3) / 2
            addHazard(x: squadX, half: half, hitAt: hitAt, loss: a.loss ?? 0.5)
            if (a.lanes ?? 1) > 1 {
                let other = squadX > 0 ? squadX - 2 * half - 3.2 : squadX + 2 * half + 3.2
                if abs(other) < rules.roadHalfWidth - 0.5 {
                    addHazard(x: other, half: half, hitAt: hitAt, loss: a.loss ?? 0.5)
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
        let front = max(b.z - def.radius, squadZ + 15)
        switch a.kind {
        case .summon:
            let n = a.count ?? 10
            spawnHorde(def: content.enemyIndex(a.enemy ?? "") ?? 0, n: n, x: 0, z: max(squadZ + 12, b.z - 1),
                       width: rules.roadHalfWidth * 1.8, depth: max(2, Float(n) / 8), hpScale: b.hpScale * (def.summonScale ?? 2), active: true)
        case .dropGates:
            let gs = (a.gates ?? []).map { g -> GateDef in var g = g; g.perPoint = g.perPoint.map { $0 * b.hpScale }; return g }
            spawnGates(gs, z: front, drift: 4.5)
        case .dropBarrel:
            let side: Float = squadX > 0 ? -3 : 3
            spawnBarrel(x: side, z: front, hp: (a.hp ?? 100) * b.hpScale, style: .drum,
                        radius: 1.15, reward: a.reward ?? RewardDef(), drift: 3.5)
        default: break
        }
    }

    func updateHazards() {
        for i in hazards.indices where !hazards[i].done && tick >= hazards[i].hitAt {
            hazards[i].done = true
            let h = hazards[i]
            emit(.bossSlam(x: h.x, halfWidth: h.halfWidth))
            guard !soldiers.isEmpty else { continue }
            let per = Float(count) / Float(soldiers.count)
            var inside: [Int] = []
            for (j, s) in soldiers.enumerated() where abs(s.x - h.x) < h.halfWidth { inside.append(j) }
            if inside.isEmpty {
                if h.wasInside {
                    stats.dodges += 1
                    score += rules.scorePerDodge
                    boostUntil = tick + ticks(rules.dodgeBoostTime)
                    emit(.closeDodge)
                }
                continue
            }
            let loss = min(count, max(1, Int((Float(inside.count) * per * h.loss).rounded(.up))))
            let bodies = min(inside.count, soldiers.count - min(count - loss, rules.maxBodies))
            var drop = Set<Int>()
            for k in 0..<max(0, bodies) {
                let j = inside[k * inside.count / max(1, bodies)]
                drop.insert(j)
                emit(.soldierLost(x: soldiers[j].x, z: soldiers[j].z, cause: .slam))
            }
            soldiers = soldiers.enumerated().filter { !drop.contains($0.offset) }.map { $0.element }
            count -= loss
            stats.lostToBoss += loss
            syncSoldiers()
        }
    }
}
