import Foundation

/// Fixed-tick, deterministic simulation of one stage. The only input is the
/// lateral steering target. Rendering, audio and haptics read state and events.
public final class Simulation {
    public let content: Content
    public let rules: Rules
    public let stageIndex: Int
    public let stage: StageDef
    public let dt: Float
    public var rng: RNG

    public internal(set) var tick = 0
    public internal(set) var outcome = Outcome.running
    public internal(set) var squadX: Float = 0
    public internal(set) var squadZ: Float = 0
    public internal(set) var squadVX: Float = 0
    public internal(set) var count: Int
    public internal(set) var halfWidth: Float = 0.4
    public internal(set) var halfDepth: Float = 0.4
    public internal(set) var weapon: Int
    public internal(set) var weaponLevel = 1
    public internal(set) var damageMult: Float = 1
    public internal(set) var rateMult: Float = 1
    public internal(set) var boostUntil = 0
    public internal(set) var streak = 0
    public internal(set) var score = 0
    public internal(set) var stats = Stats()
    public var targetX: Float = 0

    public internal(set) var soldiers: [Soldier] = []
    public internal(set) var gates: [Gate] = []
    public internal(set) var barrels: [Barrel] = []
    public internal(set) var enemies: [Enemy] = []
    public internal(set) var projectiles: [Projectile] = []
    public internal(set) var hazards: [Hazard] = []
    public internal(set) var boss: Boss?

    /// Events since the consumer last drained them.
    public var events: [SimEvent] = []
    public var recordEvents = true

    var nextEvent = 0
    var nextID = 1
    var fireAccum: Float = 0
    var lastKillTick = 0
    var biteAccum: Float = 0
    var bossStartTick = 0
    var grid = SpatialGrid()
    var pendingBlasts: [(Float, Float, Float, Float, Bool)] = []

    public var time: Float { Float(tick) * dt }
    public var weaponDef: WeaponDef { content.weapons[weapon] }
    public var speed: Float { stage.speed ?? rules.advanceSpeed }
    public var progress: Float { min(1, squadZ / stage.length) }
    public var inBossFight: Bool { if let b = boss { return b.mode != .approach && b.mode != .dead }; return false }

    public init(content: Content, stage: Int, seed: UInt64 = 1) {
        self.content = content
        rules = content.rules
        stageIndex = stage
        self.stage = content.stages[stage]
        dt = 1 / Float(content.rules.tickRate)
        rng = RNG(seed: seed)
        count = self.stage.startSquad
        weapon = content.weaponIndex(self.stage.startWeapon) ?? 0
        stats.peak = count
        syncSoldiers(instant: true)
        spawnAhead()
    }

    func id() -> Int { nextID += 1; return nextID }
    func ticks(_ s: Float) -> Int { max(1, Int(s / dt)) }
    @inline(__always) func emit(_ e: @autoclosure () -> SimEvent) { if recordEvents { events.append(e()) } }

    // MARK: Firepower

    public func effectiveShooters(_ n: Int) -> Float {
        let f = Float(max(0, n))
        return rules.firepowerExponent == 1 ? f : powf(f, rules.firepowerExponent)
    }

    public var currentDamageMult: Float {
        damageMult * (1 + weaponDef.levelBonus * Float(weaponLevel - 1)) * (tick < boostUntil ? rules.dodgeBoost : 1)
    }

    /// Single-target damage per second of the whole squad.
    public var dps: Float { effectiveShooters(count) * weaponDef.dps * currentDamageMult * rateMult }

    // MARK: Tick

    public func step() {
        guard outcome == .running else { return }
        tick += 1
        moveSquad()
        spawnAhead()
        updateObjects()
        updateEnemies()
        fire()
        updateProjectiles()
        resolveBlasts()
        updateBoss()
        cleanup()
        if tick % rules.tickRate == 0 { stats.timeline.append(count) }
        if streak > 0 && tick - lastKillTick > ticks(2.5) { streak = 0 }

        if count <= 0 {
            count = 0
            soldiers.removeAll()
            outcome = .lost
            emit(.lost)
        } else if nextEvent >= stage.events.count {
            let done: Bool
            if let b = boss { done = b.mode == .dead } else { done = squadZ > stage.length + 6 || (squadZ > stage.length - 20 && enemies.isEmpty && gates.allSatisfy { $0.used } && barrels.isEmpty) }
            if done {
                outcome = .won
                score += survivorScore
                stats.timeline.append(count)
                emit(.won)
            }
        }
    }

    /// Survivors are worth more when they carry better gear, so an elite squad and a
    /// mass army of equal strength score alike.
    public var survivorScore: Int {
        let base = content.weapons.first?.dps ?? 10
        let gear = weaponDef.dps * (weaponDef.crowdValue ?? 1) * (1 + weaponDef.levelBonus * Float(weaponLevel - 1)) * damageMult * rateMult / base
        return Int(Float(count * rules.scorePerSoldier) * gear)
    }

    public var grade: String {
        guard outcome == .won else { return "F" }
        let r = Float(score) / Float(max(1, stage.par))
        if r >= 1.25 { return "S" }
        if r >= 1.0 { return "A" }
        if r >= 0.75 { return "B" }
        if r >= 0.5 { return "C" }
        return "D"
    }

    // MARK: Squad

    public var steerLimit: Float { max(0, rules.roadHalfWidth - 0.35 - halfWidth * 0.75) }

    func moveSquad() {
        if !inBossFight { squadZ += speed * dt }
        let goal = clamp(targetX, -steerLimit, steerLimit)
        let maxStep = rules.steerSpeed * dt
        let dx = clamp((goal - squadX) * min(1, dt * 18), -maxStep, maxStep)
        squadX += dx
        squadVX += (dx / dt - squadVX) * min(1, dt * 12)
        for i in soldiers.indices {
            let lag = 0.16 + Float(i % 7) * 0.012
            soldiers[i].x += (squadX + soldiers[i].slotX - soldiers[i].x) * lag
            soldiers[i].z += (squadZ + soldiers[i].slotZ - soldiers[i].z) * 0.3
            soldiers[i].x = clamp(soldiers[i].x, -rules.roadHalfWidth + 0.3, rules.roadHalfWidth - 0.3)
            if soldiers[i].fire > 0 { soldiers[i].fire -= dt }
        }
    }

    func syncSoldiers(instant: Bool = false) {
        let want = max(0, min(count, rules.maxBodies))
        if soldiers.count > want { soldiers.removeLast(soldiers.count - want) }
        let start = soldiers.count
        while soldiers.count < want {
            let delay = instant ? -1000 : tick + min(30, (soldiers.count - start) / 2)
            soldiers.append(Soldier(x: squadX + rng.range(-0.3, 0.3), z: squadZ + rng.range(-0.3, 0.3),
                                    slotX: 0, slotZ: 0, born: delay, id: id(), fire: 0))
        }
        layout()
        if instant {
            for i in soldiers.indices { soldiers[i].x = squadX + soldiers[i].slotX; soldiers[i].z = squadZ + soldiers[i].slotZ }
        }
    }

    /// Staggered ranks inside an ellipse, filled from the centre outward. Ranks keep
    /// each soldier readable, and the width cap turns a big army into a column.
    func layout() {
        let n = soldiers.count
        let sx = rules.bodySpacing, sz = rules.bodySpacing * 1.15
        let area = Float(n) * sx * sz
        let radius = (area / 3.14159).squareRoot()
        let hw = min(rules.maxSquadHalfWidth, radius * 1.2)
        let hd = max(radius * 0.85, area / (3.14159 * max(0.1, hw)))
        var slots: [(Float, Float, Float)] = []
        let rows = Int(hd / sz) + 3, cols = Int(hw / sx) + 2
        for r in -rows...rows {
            let off: Float = r & 1 == 0 ? 0 : sx / 2
            for c in -cols...cols {
                let x = Float(c) * sx + off, z = Float(r) * sz
                if abs(x) > rules.maxSquadHalfWidth + 0.01 { continue }
                let ex = x / (hw + 0.3), ez = z / (hd + 0.3)
                slots.append((ex * ex + ez * ez + x * 0.0001 - z * 0.0002, x, z))
            }
        }
        slots.sort { $0.0 < $1.0 }
        var mx: Float = 0, mz: Float = 0
        for i in 0..<n {
            let s = slots[min(i, slots.count - 1)]
            soldiers[i].slotX = s.1; soldiers[i].slotZ = s.2
            mx = max(mx, abs(s.1)); mz = max(mz, abs(s.2))
        }
        halfWidth = max(0.35, mx + 0.3)
        halfDepth = max(0.35, mz + 0.3)
    }

    func addSoldiers(_ n: Int) {
        guard n > 0 else { return }
        count += n
        stats.peak = max(stats.peak, count)
        syncSoldiers()
        emit(.squadGrew(amount: n))
    }

    func removeSoldiers(_ n: Int, cause: LossCause, near: (Float, Float)? = nil) {
        let n = min(n, count)
        guard n > 0 else { return }
        switch cause {
        case .horde: stats.lostToHorde += n
        case .barrel: stats.lostToBarrels += n
        case .gate: stats.lostToGates += n
        case .slam, .crush: stats.lostToBoss += n
        }
        count -= n
        let want = min(count, rules.maxBodies)
        var removed = 0
        while soldiers.count > want {
            var idx = soldiers.count - 1
            if let p = near {
                var best = Float.greatestFiniteMagnitude
                for i in soldiers.indices {
                    let dx = soldiers[i].x - p.0, dz = soldiers[i].z - p.1
                    let d = dx * dx + dz * dz
                    if d < best { best = d; idx = i }
                }
            }
            let s = soldiers[idx]
            soldiers[idx] = soldiers[soldiers.count - 1]
            soldiers.removeLast()
            emit(.soldierLost(x: s.x, z: s.z, cause: cause))
            removed += 1
        }
        if removed == 0, let p = near { emit(.soldierLost(x: p.0, z: p.1, cause: cause)) }
        if removed > 0 { layout() }
    }

    // MARK: Spawning

    func spawnAhead() {
        while nextEvent < stage.events.count && stage.events[nextEvent].at < squadZ + rules.spawnAhead {
            spawn(stage.events[nextEvent])
            nextEvent += 1
        }
    }

    func spawn(_ e: StageEvent) {
        switch e.kind {
        case .gates: spawnGates(e.gates ?? [], z: e.at, drift: 0)
        case .barrel:
            spawnBarrel(x: e.x ?? 0, z: e.at, hp: e.hp ?? 10, style: e.style ?? .drum,
                        radius: e.radius ?? 1.05, reward: e.reward ?? RewardDef(), drift: 0)
            barrels[barrels.count - 1].group = e.group ?? 0
        case .horde:
            spawnHorde(def: content.enemyIndex(e.enemy ?? "") ?? 0, n: e.count ?? 1, x: e.x ?? 0, z: e.at,
                       width: e.width ?? 8, depth: e.depth ?? 6, hpScale: e.hpScale ?? 1, active: false, biteScale: e.biteScale ?? 1)
        case .boss:
            let d = content.bossIndex(e.boss ?? "") ?? 0
            let def = content.bosses[d]
            let s = e.hpScale ?? 1
            boss = Boss(def: d, x: 0, z: e.at + def.engageDistance, hp: def.hp * s, maxHP: def.hp * s,
                        armHP: (def.armHP ?? 0) * s, armMaxHP: (def.armHP ?? 0) * s, phase: 0, mode: .approach,
                        modeStart: tick, modeEnd: tick, attackIndex: 0, current: nil, lastHit: -100,
                        armLastHit: -100, crush: 0, hpScale: s, squadScale: (e.squad ?? 100) / 100)
        }
    }

    func spawnGates(_ defs: [GateDef], z: Float, drift: Float) {
        let row = id()
        for g in defs {
            gates.append(Gate(id: id(), row: row, baseX: g.x, x: g.x, z: z, width: g.width, value: g.add ?? 0,
                              mult: g.mult ?? 0, perPoint: g.perPoint ?? 0, maxValue: g.max ?? 9999, progress: 0,
                              slide: g.slide ?? 0, slideSpeed: g.slideSpeed ?? 1, drift: drift, used: false,
                              taken: false, lastHit: -100, born: tick))
        }
    }

    func spawnBarrel(x: Float, z: Float, hp: Float, style: BarrelStyle, radius: Float, reward: RewardDef, drift: Float) {
        barrels.append(Barrel(id: id(), x: x, z: z, radius: radius, hp: hp, maxHP: hp, style: style, reward: reward,
                              drift: drift, alive: true, lastHit: -100, born: tick))
    }

    func spawnHorde(def: Int, n: Int, x: Float, z: Float, width: Float, depth: Float, hpScale: Float, active: Bool, biteScale: Float = 1) {
        let d = content.enemies[def]
        let cols = max(1, Int((Float(n) * width / max(0.5, depth)).squareRoot().rounded()))
        let rows = max(1, (n + cols - 1) / cols)
        let cw = width / Float(cols), ch = depth / Float(rows)
        for i in 0..<n {
            let c = i % cols, r = i / cols
            let u = (Float(c) + 0.5) / Float(cols)
            let ex = clamp(x - width / 2 + (Float(c) + 0.5 + (r % 2 == 0 ? -0.25 : 0.25)) * cw + rng.range(-0.5, 0.5) * cw,
                           -rules.roadHalfWidth + 0.4, rules.roadHalfWidth - 0.4)
            // A wavy front edge keeps the crowd from reading as a grid.
            let wave = dsin(u * 9 + z) * min(1.2, depth * 0.15)
            let ez = z + wave + (Float(r) + rng.range(-0.1, 1.1)) * ch
            let hp = d.hp * hpScale
            enemies.append(Enemy(id: id(), def: def, x: ex, z: ez, kx: 0, kz: 0, hp: hp, maxHP: hp,
                                 phase: rng.range(0, 6.28), active: active, alive: true, lastHit: -100,
                                     bite: (d.bite ?? Float(d.cost)) * biteScale))
        }
    }

    // MARK: Gates and barrels

    func updateObjects() {
        for i in gates.indices {
            if gates[i].slide != 0 {
                gates[i].x = gates[i].baseX + dsin(time * gates[i].slideSpeed) * gates[i].slide
            }
            gates[i].z -= gates[i].drift * dt
            guard !gates[i].used, gates[i].z <= squadZ else { continue }
            let row = gates[i].row
            var pick = -1
            var best = Float.greatestFiniteMagnitude
            for j in gates.indices where gates[j].row == row {
                gates[j].used = true
                // Distance past the pane's edge. Straddling the seam exactly takes the worse gate,
                // so the player has to commit to a side.
                let d = max(0, abs(gates[j].x - squadX) - gates[j].width / 2)
                guard d <= 0.6 else { continue }
                if d < best - 0.001 || (pick >= 0 && d < best + 0.001 && gates[j].apply(count) < gates[pick].apply(count)) { best = d; pick = j }
            }
            if pick >= 0 {
                gates[pick].taken = true
                let delta = gates[pick].apply(count) - count
                emit(.gateTaken(gate: gates[pick], delta: delta))
                if delta > 0 { stats.rewards += 1; addSoldiers(delta) } else if delta < 0 { removeSoldiers(-delta, cause: .gate) }
            }
        }
        for i in barrels.indices where barrels[i].alive {
            barrels[i].z -= barrels[i].drift * dt
            if barrels[i].fuse > 0 && tick >= barrels[i].fuse { damageBarrel(i, barrels[i].hp + 1); continue }
            let b = barrels[i]
            if b.z < squadZ - halfDepth - 3 { barrels[i].alive = false; stats.barrelsMissed += 1; continue }
            guard b.z - b.radius < squadZ + halfDepth + 0.5, abs(b.x - squadX) < halfWidth + b.radius + 1 else { continue }
            let r2 = (b.radius - 0.1) * (b.radius - 0.1)
            let touched = soldiers.contains { s in
                let dx = s.x - b.x, dz = s.z - b.z
                return dx * dx + dz * dz < r2
            }
            guard touched else { continue }
            if b.drift > 0 {
                // Supply drops during boss fights roll past harmlessly.
                barrels[i].alive = false
                continue
            }
            if b.style == .bomb {
                // Ramming a bomb still sets it off, with a weaker blast than shooting it.
                barrels[i].alive = false
                stats.barrelsMissed += 1
                emit(.barrelCrash(barrel: b))
                pendingBlasts.append((b.x, b.z + 2, 4, (b.reward.blast ?? 0) * 0.5, true))
                continue
            }
            // The barrel bursts on impact and takes a share of the soldiers in its path.
            var inPath = 0
            for s in soldiers where abs(s.x - b.x) < b.radius + 0.2 { inPath += 1 }
            let per = Float(count) / Float(max(1, soldiers.count))
            let share = rules.barrelContactLoss
            let loss = max(1, min(Int((Float(count) * 0.2).rounded(.up)), Int((Float(max(1, inPath)) * per * share).rounded(.up))))
            barrels[i].alive = false
            stats.barrelsMissed += 1
            emit(.barrelCrash(barrel: b))
            removeSoldiers(loss, cause: .barrel, near: (b.x, b.z))
        }
    }

    func damageGate(_ i: Int, _ dmg: Float) {
        guard gates[i].shootable, !gates[i].used, gates[i].value < gates[i].maxValue else { return }
        gates[i].lastHit = tick
        gates[i].progress += dmg
        let before = gates[i].value
        while gates[i].progress >= gates[i].perPoint && gates[i].value < gates[i].maxValue {
            gates[i].progress -= gates[i].perPoint
            gates[i].value += 1
        }
        if gates[i].value != before {
            let g = gates[i]
            emit(.gateTick(id: g.id, value: g.value, x: g.x, z: g.z))
            if before < 0 && g.value >= 0 { emit(.gateFlipped(id: g.id, x: g.x, z: g.z)) }
        }
    }

    func damageBarrel(_ i: Int, _ dmg: Float) {
        guard barrels[i].alive else { return }
        barrels[i].hp -= dmg
        barrels[i].lastHit = tick
        let b = barrels[i]
        if b.hp > 0 { emit(.hitBarrel(id: b.id, x: b.x, z: b.z - b.radius)); return }
        barrels[i].alive = false
        stats.barrels += 1
        if b.style != .bomb { stats.rewards += 1 }
        score += rules.scorePerBarrel
        emit(.barrelBroken(barrel: b))
        grant(b.reward, x: b.x, z: b.z)
        if b.group != 0 {
            for j in barrels.indices where barrels[j].alive && barrels[j].group == b.group {
                barrels[j].alive = false
                emit(.barrelForfeited(barrel: barrels[j]))
            }
        }
    }

    func grant(_ r: RewardDef, x: Float, z: Float) {
        if let w = r.weapon, let wi = content.weaponIndex(w) {
            if wi == weapon { weaponLevel += 1 } else { weapon = wi; weaponLevel = 1 }
            stats.weaponsTaken.append(wi)
            emit(.weaponChanged(weapon: wi, level: weaponLevel))
        }
        if let t = r.troops { addSoldiers(t) }
        if r.damage != nil || r.fireRate != nil {
            damageMult += r.damage ?? 0
            rateMult += r.fireRate ?? 0
            emit(.boost(damage: r.damage ?? 0, fireRate: r.fireRate ?? 0))
        }
        if let blast = r.blast { pendingBlasts.append((x, z, 5, blast, true)) }
    }

    // MARK: Enemies

    func updateEnemies() {
        grid.rebuild(enemies, originZ: squadZ - 8, halfWidth: rules.roadHalfWidth + 1)
        let front = squadZ + halfDepth
        // Hordes queue up behind standing gate rows, so each gate choice stays readable.
        var holdZ = Float.greatestFiniteMagnitude
        if !inBossFight {
            for g in gates where !g.used && g.z > squadZ && g.z < holdZ { holdZ = g.z }
        }
        for i in enemies.indices where enemies[i].alive {
            var e = enemies[i]
            let d = content.enemies[e.def]
            let dist = e.z - squadZ
            if !e.active {
                if dist < rules.activateAhead { e.active = true } else { continue }
            }
            var vx: Float = 0
            var vz = -d.speed
            let toX = squadX - e.x
            if dist < 16 {
                let urgency = clamp(1.4 - dist / 14, 0.1, 1.3)
                vx = clamp(toX * 0.8, -1, 1) * d.homing * urgency
            }
            switch d.behavior {
            case .sprinter:
                vx += dsin(time * 4 + e.phase) * (d.weave ?? 2) * clamp(dist / 12, 0.2, 1)
            case .shambler:
                vz *= 0.9 + 0.2 * dsin(e.phase * 3)
            case .bloater:
                break
            }
            // Separation from a few neighbours keeps the horde a dense but readable mass.
            var px: Float = 0, pz: Float = 0
            grid.forEach(x: e.x, z: e.z, radius: d.radius * 2) { j in
                if j == i { return }
                let o = enemies[j]
                let minD = d.radius + content.enemies[o.def].radius
                let dx = e.x - o.x, dz = e.z - o.z
                let d2 = dx * dx + dz * dz
                if d2 < minD * minD && d2 > 0.00001 {
                    let dd = d2.squareRoot()
                    let push = (minD - dd) / dd
                    px += dx * push; pz += dz * push
                }
            }
            e.x += (vx + e.kx + clamp(px * 6, -3, 3)) * dt
            let prevZ = e.z
            e.z += (vz + e.kz + clamp(pz * 6, -3, 3)) * dt
            if prevZ >= holdZ && e.z < holdZ + 1.5 + (e.phase * 0.4) { e.z = max(e.z, min(prevZ, holdZ + 1.5 + e.phase * 0.4)) }
            e.kx *= 0.86; e.kz *= 0.86
            for b in barrels where b.alive {
                let dx = e.x - b.x, dz = e.z - b.z
                let minD = b.radius + d.radius
                let d2 = dx * dx + dz * dz
                if d2 < minD * minD {
                    let dd = max(0.01, d2.squareRoot())
                    e.x = b.x + dx / dd * minD
                    e.z = b.z + dz / dd * minD
                    e.x += (dx >= 0 ? 2.5 : -2.5) * dt
                }
            }
            e.x = clamp(e.x, -rules.roadHalfWidth + 0.3, rules.roadHalfWidth - 0.3)

            if e.z < front + d.radius {
                let ex = (e.x - squadX) / (halfWidth + d.radius + 0.1)
                let ez = (e.z - squadZ) / (halfDepth + d.radius + 0.1)
                if ex * ex + ez * ez < 1 {
                    e.alive = false
                    enemies[i] = e
                    biteAccum += e.bite
                    if biteAccum >= 0.999 {
                        let n = Int(biteAccum + 0.001)
                        biteAccum -= Float(n)
                        removeSoldiers(n, cause: .horde, near: (e.x, e.z))
                        streak = 0
                    }
                    if d.behavior == .bloater { emit(.explosion(x: e.x, z: e.z, radius: d.blastRadius ?? 2, big: true)) }
                    else { emit(.enemyDied(def: e.def, x: e.x, z: e.z, phase: e.phase, force: 0)) }
                    continue
                }
                if e.z < squadZ - halfDepth - 6 { e.alive = false }
            }
            enemies[i] = e
        }
    }

    func damageEnemy(_ i: Int, _ dmg: Float, knock: Float) {
        guard enemies[i].alive else { return }
        let d = content.enemies[enemies[i].def]
        enemies[i].hp -= dmg
        enemies[i].lastHit = tick
        enemies[i].active = true
        enemies[i].kz = min(8, enemies[i].kz + knock / d.mass)
        if enemies[i].hp <= 0 {
            enemies[i].alive = false
            let e = enemies[i]
            stats.kills += 1
            streak += 1
            lastKillTick = tick
            // Escort kills don't score, so stalling a boss fight never pays.
            if !inBossFight { score += rules.scorePerKill * d.cost + min(1, streak / 150) }
            emit(.enemyDied(def: e.def, x: e.x, z: e.z, phase: e.phase, force: knock))
            if d.behavior == .bloater {
                pendingBlasts.append((e.x, e.z, d.blastRadius ?? 3, (d.blastDamage ?? 20) * e.maxHP / d.hp, true))
            }
        } else {
            emit(.hitEnemy(x: enemies[i].x, z: enemies[i].z))
        }
    }

    // MARK: Weapons

    func fire() {
        guard !soldiers.isEmpty else { return }
        let w = weaponDef
        let rate = effectiveShooters(count) * w.fireRate * rateMult
        let streams = min(rate, min(w.maxStreams, rules.maxProjectilesPerSecond))
        let dmg = w.damage * currentDamageMult * rate / streams
        fireAccum += streams * dt
        guard fireAccum >= 1 else { return }
        // With no barrel or gate in the line of fire, the squad fans out into the horde.
        let bossFight = inBossFight
        // The nearest structure on the centre line draws the whole squad's fire.
        var focusX: Float = 0, focusZ = Float.greatestFiniteMagnitude, focusR: Float = 0
        for b in barrels where b.alive && b.style != .bomb && b.z > squadZ && b.z - squadZ < w.range + 2 && b.z < focusZ && abs(b.x - squadX) < b.radius + 0.4 {
            focusX = b.x; focusZ = b.z; focusR = b.radius * 0.7
        }
        for g in gates where g.absorbs && g.z > squadZ && g.z - squadZ < w.range && g.z < focusZ && abs(g.x - squadX) < g.width / 2 {
            focusX = g.x; focusZ = g.z; focusR = g.width / 2 - 0.4
        }
        let focused = focusZ < Float.greatestFiniteMagnitude
        var fanTargets: [Int] = []
        var fanReach: Float = 0
        if !focused, let fan = rules.hordeFan {
            fanReach = bossFight ? 6 : fan * min(1, 0.4 + Float(soldiers.count) / 24)
            var first = Float.greatestFiniteMagnitude
            for e in enemies where e.alive && e.z > squadZ && abs(e.x - squadX) < fanReach + halfWidth { first = min(first, e.z) }
            if first < squadZ + (bossFight ? 11 : w.range) {
                let band: Float = w.kind == .rocket ? 7 : 4
                for i in enemies.indices where enemies[i].alive && enemies[i].z > squadZ && enemies[i].z < first + band && abs(enemies[i].x - squadX) < fanReach + halfWidth { fanTargets.append(i) }
            }
        }
        while fireAccum >= 1 {
            fireAccum -= 1
            let si = rng.int(soldiers.count)
            soldiers[si].fire = 0.08
            let s = soldiers[si]
            let z0 = s.z + 0.5
            var range = w.range + (squadZ - s.z)
            var vx = (squadX - s.x) * (rules.aimConverge ?? 0) * w.speed / 16 + rng.range(-w.spread, w.spread)
            if focused {
                let tx = clamp(s.x, focusX - focusR, focusX + focusR)
                vx = (tx - s.x) * w.speed / max(3, focusZ - z0)
                if w.kind == .rocket { range = max(range, focusZ - z0 + 2) }
            }
            // In a boss fight a share of the squad holds off the escort while the rest hit the boss.
            let clearing = !fanTargets.isEmpty && (!bossFight || rng.unit() < 0.3)
            if clearing {
                // Prefer a target roughly ahead of this soldier so streams stay readable.
                var t = enemies[fanTargets[rng.int(fanTargets.count)]]
                let t2 = enemies[fanTargets[rng.int(fanTargets.count)]]
                if abs(t2.x - s.x) < abs(t.x - s.x) { t = t2 }
                let dz = max(2, t.z - z0)
                vx = clamp((t.x - s.x) / dz, -0.6, 0.6) * w.speed
                if w.kind == .rocket { range = max(1, dz - 1) }
            } else if w.kind == .rocket && !focused { range = rocketRange(x: s.x, from: z0, max: range) }
            if bossFight && !clearing, let b = boss {
                // Pull stray edge shots onto the boss.
                let r = content.bosses[b.def].radius
                let def = content.bosses[b.def]
                let ax = b.x + (def.armOffset ?? 2)
                if !focused && b.hasArm && abs(squadX - ax) < (def.armRadius ?? 1) {
                    let ar = (def.armRadius ?? 1) * 0.7
                    vx = (clamp(s.x, ax - ar, ax + ar) - s.x) * w.speed / max(4, b.z - r * 0.8 - z0)
                } else if !focused && abs(squadX - b.x) < r {
                    let tx = clamp(s.x, b.x - r * 0.8, b.x + r * 0.8)
                    vx = (tx - s.x) * w.speed / max(4, b.z - r * 0.6 - z0)
                }
            }
            projectiles.append(Projectile(x: s.x, z: z0, vx: vx, vz: w.speed,
                                          startZ: z0, range: range, damage: dmg, weapon: weapon, alive: true))
            emit(.shot(x: s.x, z: z0, weapon: weapon))
        }
    }

    /// Rockets aim past the front rank into the thick of the crowd in their lane.
    func rocketRange(x: Float, from z0: Float, max range: Float) -> Float {
        var first = Float.greatestFiniteMagnitude
        var sum: Float = 0, n: Float = 0
        for e in enemies where e.alive && abs(e.x - x) < 1.6 {
            let d = e.z - z0
            if d > 0 && d < range { first = min(first, d); sum += d; n += 1 }
        }
        guard n > 0 else { return range }
        if inBossFight { return range }
        for g in gates where g.absorbs && abs(g.x - x) < g.width / 2 && g.z - z0 < first + 14 && g.z > z0 { return range }
        let aim = min(range, min(sum / n, first + 4))
        for b in barrels where b.alive && abs(b.x - x) < b.radius && b.z - z0 < max(aim + 6, first + 14) && b.z > z0 { return range }
        return aim
    }

    func updateProjectiles() {
        grid.rebuild(enemies, originZ: squadZ - 8, halfWidth: rules.roadHalfWidth + 1)
        for i in projectiles.indices {
            var p = projectiles[i]
            let w = content.weapons[p.weapon]
            let z0 = p.z
            p.z += p.vz * dt
            p.x += p.vx * dt
            let rocket = w.kind == .rocket

            var hitZ = Float.greatestFiniteMagnitude
            var kind = 0, idx = -1
            for g in gates.indices where gates[g].absorbs {
                let gz = gates[g].z
                if gz >= z0 - 0.3 && gz <= p.z + 0.01 && abs(p.x - gates[g].x) <= gates[g].width / 2 && gz < hitZ {
                    hitZ = gz; kind = 1; idx = g
                }
            }
            for b in barrels.indices where barrels[b].alive {
                let bb = barrels[b]
                let bz = bb.z - bb.radius * 0.6
                if bz <= p.z && bb.z + bb.radius >= z0 && abs(p.x - bb.x) <= bb.radius + 0.15 && bz < hitZ {
                    hitZ = bz; kind = 2; idx = b
                }
            }
            if !rocket {
                let mid = (z0 + p.z) / 2
                grid.forEach(x: p.x, z: mid, radius: 1.2) { j in
                    let e = enemies[j]
                    guard e.alive else { return }
                    let r = content.enemies[e.def].radius + 0.12
                    if abs(e.x - p.x) <= r && e.z - r <= p.z && e.z + r >= z0 && e.z < hitZ {
                        hitZ = e.z; kind = 3; idx = j
                    }
                }
            }
            if let b = boss, b.mode != .dead, b.mode != .approach {
                let def = content.bosses[b.def]
                if b.hasArm {
                    let ax = b.x + (def.armOffset ?? 2)
                    let az = b.z - def.radius * 0.8
                    if az <= p.z && abs(p.x - ax) <= (def.armRadius ?? 1) && az < hitZ { hitZ = az; kind = 5 }
                }
                let bz = b.z - def.radius * 0.6
                if bz <= p.z && abs(p.x - b.x) <= def.radius && bz < hitZ { hitZ = bz; kind = 4 }
            }

            if kind != 0 {
                p.alive = false
                switch kind {
                case 1: damageGate(idx, p.damage)
                case 2: damageBarrel(idx, p.damage * w.structureMultiplier)
                case 3:
                    if !inBossFight && structureAhead(x: p.x, z: hitZ, within: p.startZ + p.range - hitZ) {
                        // Fire aimed at a barrel or gate punches through the crowd in front of it,
                        // so a horde never makes a priced target unreachable.
                        damageEnemy(idx, p.damage * 0.25, knock: w.knockback)
                        p.damage *= 0.96; p.alive = true; p.z = hitZ + 0.3
                        projectiles[i] = p
                        continue
                    }
                    let over = p.damage - enemies[idx].hp
                    damageEnemy(idx, p.damage, knock: w.knockback)
                    if inBossFight {
                        // The boss's escort soaks up only a little fire, so the fight keeps moving.
                        if let c = w.cleave, c > 0 { _ = cleave(x: p.x, z: hitZ, r: c * 1.3, dmg: p.damage * 0.3, knock: w.knockback) }
                        p.damage *= 0.92; p.alive = true; p.z = hitZ + 0.3
                        projectiles[i] = p
                        continue
                    }
                    // Heavy rounds carry leftover damage into the next rank.
                    if over > p.damage * 0.1 {
                        if let c = w.cleave, c > 0 {
                            let left = cleave(x: p.x, z: hitZ, r: c, dmg: over * 0.5, knock: w.knockback)
                            p.damage = over * 0.5 + left
                        } else { p.damage = over * 0.8 }
                        p.alive = true; p.z = hitZ + 0.3
                    }
                case 4: damageBoss(p.damage)
                case 5: damageArm(p.damage)
                default: break
                }
                if rocket {
                    pendingBlasts.append((p.x, hitZ + 0.5, w.splash, p.damage * (kind == 2 ? 0.6 : (kind >= 4 ? 0.2 : 0.5)), false))
                }
            } else if p.z - p.startZ >= p.range {
                p.alive = false
                if rocket { pendingBlasts.append((p.x, p.z, w.splash, p.damage, false)) }
            }
            projectiles[i] = p
        }
    }

    func structureAhead(x: Float, z: Float, within: Float) -> Bool {
        for b in barrels where b.alive && b.z > z && b.z - z < within + b.radius && abs(b.x - x) < b.radius + 0.15 { return true }
        for g in gates where g.absorbs && g.z > z && g.z - z < within && abs(g.x - x) < g.width / 2 { return true }
        return false
    }

    /// Spreads `dmg` over the neighbours of an impact and returns what is left.
    func cleave(x: Float, z: Float, r: Float, dmg: Float, knock: Float) -> Float {
        var left = dmg
        grid.forEach(x: x, z: z, radius: r) { j in
            guard left > 0, enemies[j].alive else { return }
            let dx = enemies[j].x - x, dz = enemies[j].z - z
            guard dx * dx + dz * dz < r * r else { return }
            let d = min(left, max(enemies[j].hp, dmg * 0.25))
            left -= d
            damageEnemy(j, d, knock: knock)
        }
        return max(0, left)
    }

    func resolveBlasts() {
        var n = 0
        while n < pendingBlasts.count {
            let (x, z, r, dmg, big) = pendingBlasts[n]
            n += 1
            emit(.explosion(x: x, z: z, radius: r, big: big))
            for j in enemies.indices where enemies[j].alive {
                let dx = enemies[j].x - x, dz = enemies[j].z - z
                let d2 = dx * dx + dz * dz
                if d2 < r * r {
                    let f = 1 - 0.5 * d2.squareRoot() / r
                    enemies[j].kx += dx * 2
                    damageEnemy(j, dmg * f, knock: 6)
                }
            }
            if big {
                for j in barrels.indices where barrels[j].alive {
                    let dx = barrels[j].x - x, dz = barrels[j].z - z
                    let d2 = dx * dx + dz * dz
                    guard d2 < (r + barrels[j].radius) * (r + barrels[j].radius) else { continue }
                    if barrels[j].style == .bomb {
                        // Staggered fuses make a chain reaction ripple outward.
                        if barrels[j].fuse == 0 { barrels[j].fuse = tick + ticks(0.12 + d2.squareRoot() * 0.03) }
                    } else { damageBarrel(j, dmg) }
                }
                if let b = boss, inBossFight, abs(b.z - z) < r + content.bosses[b.def].radius { damageBoss(dmg * 0.5) }
            }
        }
        pendingBlasts.removeAll(keepingCapacity: true)
    }

    func cleanup() {
        enemies.removeAll { !$0.alive }
        projectiles.removeAll { !$0.alive }
        barrels.removeAll { !$0.alive }
        let z = squadZ
        gates.removeAll { $0.z < z - 12 }
        let t = tick
        hazards.removeAll { $0.done && t > $0.hitAt + 30 }
    }

    /// Order-sensitive hash of the simulation state, for determinism checks.
    public var checksum: UInt64 {
        var h: UInt64 = 0xcbf2_9ce4_8422_2325
        func mix(_ v: UInt64) { h = (h ^ v) &* 0x100_0000_01b3 }
        mix(UInt64(tick)); mix(UInt64(count)); mix(UInt64(score)); mix(UInt64(squadX.bitPattern)); mix(UInt64(squadZ.bitPattern))
        for e in enemies { mix(UInt64(e.x.bitPattern)); mix(UInt64(e.hp.bitPattern)) }
        for b in barrels { mix(UInt64(b.hp.bitPattern)) }
        if let b = boss { mix(UInt64(b.hp.bitPattern)) }
        return h
    }
}

struct SpatialGrid {
    let cell: Float = 1.5
    var cols = 10, rows = 60
    var minX: Float = -7, minZ: Float = 0
    var head: [Int32] = []
    var next: [Int32] = []

    mutating func rebuild(_ enemies: [Enemy], originZ: Float, halfWidth: Float) {
        minX = -halfWidth; minZ = originZ
        cols = Int(halfWidth * 2 / cell) + 1
        rows = 70
        if head.count != cols * rows { head = [Int32](repeating: -1, count: cols * rows) }
        else { for i in head.indices { head[i] = -1 } }
        if next.count < enemies.count { next = [Int32](repeating: -1, count: enemies.count * 2) }
        for i in enemies.indices where enemies[i].alive {
            let c = index(enemies[i].x, enemies[i].z)
            next[i] = head[c]
            head[c] = Int32(i)
        }
    }

    @inline(__always) func cx(_ x: Float) -> Int { max(0, min(cols - 1, Int((x - minX) / cell))) }
    @inline(__always) func cz(_ z: Float) -> Int { max(0, min(rows - 1, Int((z - minZ) / cell))) }
    @inline(__always) func index(_ x: Float, _ z: Float) -> Int { cz(z) * cols + cx(x) }

    @inline(__always) func forEach(x: Float, z: Float, radius: Float, _ body: (Int) -> Void) {
        if head.isEmpty { return }
        let c0 = cx(x - radius), c1 = cx(x + radius), r0 = cz(z - radius), r1 = cz(z + radius)
        for r in r0...r1 {
            for c in c0...c1 {
                var j = head[r * cols + c]
                while j >= 0 { body(Int(j)); j = next[Int(j)] }
            }
        }
    }
}
