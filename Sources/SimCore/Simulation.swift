import Foundation

/// Fixed-tick, deterministic simulation of one stage. The only input is the
/// lateral steering target. Rendering, audio and haptics read state and events.
public final class Simulation {
    public let content: Content
    public let rules: Rules
    public let stageIndex: Int
    public internal(set) var stage: StageDef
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

    public internal(set) var attachments: [Int] = []
    public internal(set) var perks: [Int] = []
    public internal(set) var supports: [Support] = []
    public internal(set) var armor: Float = 0
    public internal(set) var carriedScore = 0
    public internal(set) var carriedStats = Stats()
    public internal(set) var path: [Int] = []
    public internal(set) var chosenRoute: Int?
    /// True between a boss's death and the fork that ends a run stage.
    public internal(set) var exiting = false
    public internal(set) var pace: Float = 1
    /// How far the formation reaches left and right of its centre, support units included.
    public internal(set) var reachL: Float = 0.4
    public internal(set) var reachR: Float = 0.4
    /// The seed of the whole run, and which layout of this stage it chose.
    public let runSeed: UInt64
    public let layoutIndex: Int
    var vengeanceUntil = 0
    let runDamage, runBlast, runReaction, runSupport: Float
    var mods = BuildMods()
    var offerRNG: RNG
    var countermandUsed = false
    var exitZ: Float = 0
    var exitAt = 0
    var pendingBursts: [(Float, Float, Float, Float)] = []
    var reactionBudget: Float = 6
    var lastBossReact = -100
    var rallyKills = 0
    var fireCursor = 0
    var splitSide: Float = 1
    var absorbedAccum: Float = 0
    var pendingStrikes: [StageEvent] = []
    var slotCache: [Int: [(Float, Float)]] = [:]

    public internal(set) var obstacles: [Obstacle] = []
    public internal(set) var amps: [AmpGate] = []
    public internal(set) var zones: [BurnZone] = []
    public let leader: CommanderDef?
    public let draw: RunDraw?
    public let intel: StageIntel?
    var tac = Tactics()
    var reactionBursts = false
    var mst = Mastery()
    public internal(set) var mines: [Mine] = []
    public internal(set) var decoy: Decoy?
    var litUntil = 0
    /// What this stage started from, and the steering since, for suspending a run.
    public internal(set) var origin: StageOrigin
    var tape: [UInt32] = []
    public var recordTape = false

    public var time: Float { Float(tick) * dt }
    public var weaponDef: WeaponDef { content.weapons[weapon] }
    public var speed: Float { stage.speed ?? rules.advanceSpeed }
    public var progress: Float { min(1, squadZ / stage.length) }
    public var inBossFight: Bool { if let b = boss { return b.mode != .approach && b.mode != .dead }; return false }

    public init(content: Content, stage: Int, seed: UInt64 = 1, loadout: Loadout? = nil) {
        self.content = content
        origin = StageOrigin(stage: stage, seed: seed, loadout: loadout)
        rules = content.rules
        stageIndex = stage
        let rs = loadout?.runSeed ?? seed
        runSeed = rs
        var st = content.stages[stage]
        layoutIndex = Simulation.layout(of: st, index: stage, seed: rs)
        if layoutIndex > 0, let v = st.variants { st.events = v[layoutIndex - 1] }
        st.variants = nil
        if let ev = content.direct(stage: stage, seed: rs) { st.events = ev }
        self.stage = st
        leader = st.route == nil ? st.op?.commander.flatMap { content.commanderIndex($0) }.map { content.commanderDefs[$0] } : content.commanderDef
        draw = st.plan == nil ? nil : content.draw(seed: rs)
        intel = st.plan == nil ? nil : content.intel(stage: stage, seed: rs)
        let rm = st.route == nil ? st.op?.commander.flatMap { content.commanderIndex($0) }.flatMap { content.commanderDefs[$0].mod } : content.run?.active
        runDamage = rm?.damage ?? 1; runBlast = rm?.blast ?? 1; runReaction = rm?.reaction ?? 1; runSupport = rm?.support ?? 1
        dt = 1 / Float(content.rules.tickRate)
        // Later stages of a run follow the run's seed, so one seed replays the same run.
        let seed = loadout?.runSeed.map { $0 &* 1_000_003 &+ UInt64(stage) } ?? seed
        rng = RNG(seed: seed)
        offerRNG = RNG(seed: seed &* 7919 &+ UInt64(stage) &* 104729)
        count = self.stage.startSquad
        weapon = content.weaponIndex(self.stage.startWeapon) ?? 0
        path = [stage]
        if let l = loadout {
            count = max(1, l.count); weapon = l.weapon; weaponLevel = l.weaponLevel
            damageMult = l.damageMult; rateMult = l.rateMult
            attachments = l.attachments; perks = l.perks; armor = l.armor
            carriedScore = l.score; carriedStats = l.stats; path = l.path + [stage]
            rebuildMods()
            for s in l.supports { addSupport(s, instant: true) }
        }
        setupMastery(loadout)
        setupTactics(loadout)
        if loadout != nil { trackStrength() }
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
        damageMult * (1 + weaponDef.levelBonus * Float(weaponLevel - 1)) * (tick < boostUntil ? rules.dodgeBoost : 1) * buildDamage
    }

    /// Single-target damage per second of the whole squad.
    public var dps: Float { effectiveShooters(count) * weaponDef.dps * currentDamageMult * currentRate }

    // MARK: Tick

    public func step() {
        guard outcome == .running else { return }
        if recordTape { record() }
        tick += 1
        moveSquad()
        spawnAhead()
        updateTactics()
        updateMastery()
        updateObjects()
        updateEnemies()
        if !exiting { fire() }
        updateSupports()
        updateProjectiles()
        resolveBlasts()
        resolveBursts()
        updateBoss()
        updateHazards()
        cleanup()
        if tick % rules.tickRate == 0 { stats.timeline.append(count) }
        if streak > 0 && tick - lastKillTick > ticks(2.5) { streak = 0 }

        if count <= 0 && !surviveWipe() {
            count = 0
            soldiers.removeAll()
            outcome = .lost
            emit(.lost)
        } else if nextEvent >= stage.events.count && tac.lateSpawns.isEmpty {
            let done: Bool
            if exiting { done = chosenRoute != nil || (exitZ == 0 && !gates.contains { !$0.used }) }
            else if let b = boss { done = b.mode == .dead } else { done = squadZ > stage.length + 6 || (squadZ > stage.length - 20 && enemies.isEmpty && gates.allSatisfy { $0.used } && barrels.isEmpty) }
            if done {
                outcome = .won
                stageCleared()
                if let m = stage.route?.scoreMult { score = Int(Float(score) * m) }
                if threatScore != 1 { score = Int(Float(score) * threatScore) }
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
        var gear = weaponDef.dps * (weaponDef.crowdValue ?? 1) * (1 + weaponDef.levelBonus * Float(weaponLevel - 1)) * damageMult * rateMult / base
        for a in attachments { gear *= 1 + content.attachmentDefs[a].value * 0.5 }
        for s in supports { gear *= 1 + content.supportDefs[s.def].share }
        // Each hard route taken on the way raises the worth of the survivors.
        for p in path { gear *= 1 + ((content.stages[p].route?.scoreMult ?? 1) - 1) * 0.4 }
        // Deep in Endless, compounding gear would otherwise swamp every other source of points.
        var n = Float(count)
        if stage.plan?.track != nil { gear = min(gear, 30); n = min(n, 600) + max(0, n - 600).squareRoot() * 10 }
        return Int(min(1e15, n * Float(rules.scorePerSoldier) * gear * threatScore))
    }

    public var grade: String {
        guard outcome == .won else { return "F" }
        return Simulation.grade(Float(score) / Float(max(1, stage.par)))
    }

    static func grade(_ r: Float) -> String {
        if r >= 1.25 { return "S" }
        if r >= 1.0 { return "A" }
        if r >= 0.75 { return "B" }
        if r >= 0.5 { return "C" }
        return "D"
    }

    // MARK: Squad

    /// The formation always fits between the rails, so soldiers never pile up against them.
    public var steerLimit: Float { max(0, rules.roadHalfWidth - max(reachL, reachR)) }
    public var steerMin: Float { min(0, -rules.roadHalfWidth + reachL) }
    public var steerMax: Float { max(0, rules.roadHalfWidth - reachR) }

    func moveSquad() {
        var want: Float = 1
        if exiting && tick < exitAt { want = 0 }
        else if !inBossFight, let cp = rules.choicePace {
            for g in gates where !g.used && g.isSpecial && g.z > squadZ + 4 && g.z - squadZ < 24 { want = cp; break }
        }
        pace += (want - pace) * min(1, dt * (want < pace ? 4 : 2.5))
        if !inBossFight { squadZ += speed * pace * dt }
        var goal = clamp(targetX, steerMin, steerMax)
        if !obstacles.isEmpty, let (lo, hi) = laneBounds { goal = clamp(goal, lo, hi) }
        let maxStep = rules.steerSpeed * (leader?.steer ?? 1) * dt
        let dx = clamp((goal - squadX) * min(1, dt * 18), -maxStep, maxStep)
        squadX += dx
        squadVX += (dx / dt - squadVX) * min(1, dt * 12)
        // Offsets ease toward their slots; the formation itself moves rigidly.
        var settling = false
        for i in soldiers.indices {
            let ex = soldiers[i].slotX - soldiers[i].ox, ez = soldiers[i].slotZ - soldiers[i].oz
            if abs(ex) + abs(ez) > 0.001 {
                let d = (ex * ex + ez * ez).squareRoot()
                let k = min(1, max(0.12, min(1, 4 * dt / d)))
                soldiers[i].ox += ex * k; soldiers[i].oz += ez * k
                settling = true
            }
            if soldiers[i].fire > 0 { soldiers[i].fire -= dt }
        }
        if settling {
            // Movers trade slots with anyone in their way, so nobody has to walk through a neighbour.
            if tick % 4 == 0 { tradeSlots() }
            separate()
        }
        for i in supports.indices {
            let (tx, tz) = supportSpot(i)
            supports[i].ox += (tx - supports[i].ox) * 0.1
            // Move out quickly when the squad grows, so new recruits never stand inside a support unit.
            supports[i].oz += (tz - supports[i].oz) * (tz > supports[i].oz ? 0.25 : 0.1)
        }
        placeFormation()
    }

    func placeFormation() {
        for i in soldiers.indices { soldiers[i].x = squadX + soldiers[i].ox; soldiers[i].z = squadZ + soldiers[i].oz }
        for i in supports.indices { supports[i].x = squadX + supports[i].ox; supports[i].z = squadZ + supports[i].oz }
    }

    func tradeSlots() {
        func d2(_ i: Int, _ j: Int) -> Float {
            let dx = soldiers[i].ox - soldiers[j].slotX, dz = soldiers[i].oz - soldiers[j].slotZ
            return dx * dx + dz * dz
        }
        let n = soldiers.count
        for i in 0..<n where d2(i, i) > 0.01 {
            for j in 0..<n where j != i && d2(i, j) + d2(j, i) < d2(i, i) + d2(j, j) - 0.01 {
                (soldiers[i].slotX, soldiers[j].slotX) = (soldiers[j].slotX, soldiers[i].slotX)
                (soldiers[i].slotZ, soldiers[j].slotZ) = (soldiers[j].slotZ, soldiers[i].slotZ)
            }
        }
    }

    func separate() {
        let minD = (leader?.spacing ?? rules.bodySpacing) * 0.85
        let n = soldiers.count
        for i in 0..<n {
            for j in (i + 1)..<max(i + 1, n) {
                let dx = soldiers[j].ox - soldiers[i].ox, dz = soldiers[j].oz - soldiers[i].oz
                let d2 = dx * dx + dz * dz
                guard d2 < minD * minD else { continue }
                let d = max(0.01, d2.squareRoot())
                let push = (minD - d) / d * 0.5
                let ux = d2 < 0.0001 ? minD * 0.5 : dx * push, uz = dz * push
                soldiers[i].ox -= ux; soldiers[i].oz -= uz
                soldiers[j].ox += ux; soldiers[j].oz += uz
            }
        }
    }

    func supportSpot(_ i: Int) -> (Float, Float) {
        let d = content.supportDefs[supports[i].def]
        switch d.slot {
        case .front: return (0, halfDepth + d.radius + 0.5)
        case .flank:
            if supports[..<i].contains(where: { content.supportDefs[$0.def].slot == .flank }) {
                let (x, z) = supportSpot(supports.firstIndex { content.supportDefs[$0.def].slot == .flank }!)
                return (-x, z)
            }
            // The hero holds the front corner. Beside a tank she steps out to its side.
            let tank = supports.contains { content.supportDefs[$0.def].slot == .front }
            if tank { return (max(halfWidth - 0.2, 1.3 + d.radius + 0.3), halfDepth + d.radius + 0.6) }
            return (max(0.9, halfWidth - d.radius), halfDepth + d.radius + 0.4)
        }
    }

    func syncSoldiers(instant: Bool = false) {
        let want = max(0, min(count, bodyCap))
        if soldiers.count > want { soldiers.removeLast(soldiers.count - want) }
        let start = soldiers.count
        while soldiers.count < want {
            let delay = instant ? -1000 : tick + min(30, (soldiers.count - start) / 2)
            soldiers.append(Soldier(x: squadX, z: squadZ, slotX: 0, slotZ: 0, born: delay, id: id(), fire: 0))
        }
        layout(fresh: start)
        if instant {
            for i in soldiers.indices { soldiers[i].ox = soldiers[i].slotX; soldiers[i].oz = soldiers[i].slotZ }
            for i in supports.indices { (supports[i].ox, supports[i].oz) = supportSpot(i) }
        }
        placeFormation()
    }

    /// Slots on one fixed lattice, ordered from the centre outward. Because the order never
    /// changes, growing only adds slots and shrinking only frees the outermost ones.
    func slots(_ n: Int) -> [(Float, Float)] {
        if let s = slotCache[n] { return s }
        let sx = leader?.spacing ?? rules.bodySpacing, sz = sx * 1.15
        let hw = leader?.width ?? rules.maxSquadHalfWidth
        var all: [(Float, Float, Float)] = []
        let cols = Int(hw / sx) + 2
        for r in -12...12 {
            let off: Float = r & 1 == 0 ? 0 : sx / 2
            for c in -cols...cols {
                let x = Float(c) * sx + off, z = Float(r) * sz
                if abs(x) > hw + 0.01 { continue }
                all.append((x * x * 0.8 + z * z * 1.3 + x * 0.001 - z * 0.002, x, z))
            }
        }
        all.sort { $0.0 < $1.0 }
        let out = all.prefix(n).map { ($0.1, $0.2) }
        slotCache[n] = out
        return out
    }

    func layout(fresh: Int? = nil) {
        let n = soldiers.count
        let old = fresh ?? n
        let want = slots(n)
        var free = [Bool](repeating: true, count: want.count)
        var movers: [Int] = []
        for i in 0..<min(old, n) {
            if let k = want.firstIndex(where: { $0.0 == soldiers[i].slotX && $0.1 == soldiers[i].slotZ }), free[k] { free[k] = false }
            else { movers.append(i) }
        }
        // The nearest displaced soldier fills each hole.
        for k in want.indices where free[k] && !movers.isEmpty {
            var bi = 0, bd = Float.greatestFiniteMagnitude
            for (m, i) in movers.enumerated() {
                let dx = soldiers[i].ox - want[k].0, dz = soldiers[i].oz - want[k].1
                if dx * dx + dz * dz < bd { bd = dx * dx + dz * dz; bi = m }
            }
            let i = movers.remove(at: bi)
            soldiers[i].slotX = want[k].0; soldiers[i].slotZ = want[k].1
            free[k] = false
        }
        var k = 0
        for i in min(old, n)..<n {
            while k < want.count - 1 && !free[k] { k += 1 }
            free[k] = false
            soldiers[i].slotX = want[k].0; soldiers[i].slotZ = want[k].1
            soldiers[i].ox = want[k].0; soldiers[i].oz = want[k].1
        }
        var mx: Float = 0, mz: Float = 0
        for s in want { mx = max(mx, abs(s.0)); mz = max(mz, abs(s.1)) }
        halfWidth = max(0.4, mx + 0.4)
        halfDepth = max(0.4, mz + 0.4)
        reachL = halfWidth; reachR = halfWidth
        for i in supports.indices {
            let d = content.supportDefs[supports[i].def]
            let (x, _) = supportSpot(i)
            reachR = max(reachR, x + d.radius); reachL = max(reachL, -x + d.radius)
        }
    }

    func addSoldiers(_ n: Int) {
        guard n > 0 else { return }
        var n = bank(n)
        guard n > 0 else { return }
        if mods.has(.reserves) {
            let cap = Int(mods.t(.reserves, 150))
            let over = max(0, count + n - max(cap, count))
            if over > 0 { armor += Float(over) * mods.p(.reserves); n -= over }
            if n == 0 { return }
        }
        count += n
        stats.peak = max(stats.peak, count)
        syncSoldiers()
        emit(.squadGrew(amount: n))
    }

    func removeSoldiers(_ n: Int, cause: LossCause, near: (Float, Float)? = nil) {
        var n = min(n, count)
        guard n > 0 else { return }
        let combat = cause != .gate && cause != .sacrifice && cause != .toll
        if combat { n = soak(amplifyLoss(n), at: near) }
        guard n > 0 else { return }
        noteLoss(n, cause)
        if combat { provoke() }
        count -= n
        let want = min(count, bodyCap)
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

    func spawn(_ e: StageEvent, now: Bool = false) {
        // Offers that depend on the weapon in hand are drawn closer to the squad.
        if !now && stage.plan != nil && e.at - squadZ > 46 {
            let ws = e.kind == .barrel ? [e.reward?.weapon] : (e.gates ?? []).map { $0.reward?.weapon }
            if ws.contains(where: { $0 == "*" || $0 == "^" }) { tac.lateSpawns.append(e); return }
        }
        switch e.kind {
        case .gates:
            spawnGates(e.gates ?? [], z: e.at, drift: 0)
        case .lesson: mst.lessons.append(e)
        case .obstacle: spawnObstacle(e)
        case .amp: spawnAmp(e)
        case .strike:
            pendingStrikes.append(e)
        case .barrel:
            if e.style == .pod {
                spawnPod(x: e.x ?? 0, z: e.at, hp: e.hp ?? 10, brood: e.count ?? 10, fuse: 0, hpScale: e.hpScale ?? 1, bite: e.biteScale ?? 1, drift: 0)
                return
            }
            var taken: [String] = []
            if let g = e.group {
                for b in barrels where b.group == g {
                    taken += [b.reward.attachment, b.reward.perk, b.reward.support, b.reward.weapon.map { "w:" + $0 }].compactMap { $0 }
                }
            }
            let reward = resolve(e.reward ?? RewardDef(), taken: &taken)
            spawnBarrel(x: e.x ?? 0, z: e.at, hp: e.hp ?? 10, style: e.style ?? .drum,
                        radius: e.radius ?? 1.05, reward: reward, drift: 0)
            barrels[barrels.count - 1].group = e.group ?? 0
            if let roll = e.roll ?? (isRun ? content.run?.active?.rolling : nil), e.style != .bomb, e.style != .barricade, e.style != .flare {
                barrels[barrels.count - 1].drift = roll
                barrels[barrels.count - 1].rolling = true
            }
        case .horde:
            if e.ambush == true { mst.ambushes.append(e); return }
            let first = enemies.count
            if mods.has(.amplifier) && (e.count ?? 0) >= 80 && !inBossFight && e.at - squadZ > 30 { addAmp(before: e.at) }
            spawnHorde(def: content.enemyIndex(e.enemy ?? "") ?? 0, n: e.count ?? 1, x: e.x ?? 0, z: e.at,
                       width: e.width ?? 8, depth: e.depth ?? 6, hpScale: e.hpScale ?? 1, active: false, biteScale: e.biteScale ?? 1)
            let n = enemies.count - first
            if let k = e.elites, n > 0 { for j in 0..<min(k, n) { mutate(first + (j * n / k + n / (2 * k)) % n, e.mutation) } }
        case .boss:
            let d = content.bossIndex(e.boss ?? "") ?? 0
            let def = content.bosses[d]
            let s = e.hpScale ?? 1
            boss = Boss(def: d, x: 0, z: e.at + def.engageDistance, hp: def.hp * s, maxHP: def.hp * s,
                        armHP: (def.armHP ?? 0) * s, armMaxHP: (def.armHP ?? 0) * s, phase: 0, mode: .approach,
                        modeStart: tick, modeEnd: tick, attackIndex: 0, current: nil, lastHit: -100,
                        armLastHit: -100, crush: 0, hpScale: s, squadScale: (e.squad ?? 100) / 100)
            if e.elites != nil || has(.champions) { boss?.champion = true }
            if def.pair != nil, let hp = boss?.hp {
                boss?.twins = [Twin(x: -2.7, hp: hp / 2, maxHP: hp / 2), Twin(x: 2.7, hp: hp / 2, maxHP: hp / 2)]
            }
            if isRun && runSeed != guidedSeed {
                // Each run meets the boss at a different point in its attack pattern.
                var r = Simulation.layoutRNG(runSeed, stageIndex, 3)
                boss?.attackIndex = r.int(max(1, def.phases[0].attacks.count))
            }
        }
    }

    func spawnGates(_ defs: [GateDef], z: Float, drift: Float) {
        let row = id()
        var taken: [String] = defs.compactMap { $0.reward }.flatMap { [$0.attachment, $0.perk, $0.support].compactMap { $0 } }.filter { $0 != "*" && $0 != "!" }
        for g in defs {
            gates.append(Gate(id: id(), row: row, baseX: g.x, x: g.x, z: z, width: g.width, value: g.add ?? 0,
                              mult: g.mult ?? 0, perPoint: g.perPoint ?? 0, maxValue: g.max ?? 9999, progress: 0,
                              slide: g.slide ?? 0, slideSpeed: g.slideSpeed ?? 1, drift: drift, used: false,
                              taken: false, lastHit: -100, born: tick, sacrifice: g.sacrifice ?? 0))
            if mods.has(.overcharge) && g.perPoint != nil { gates[gates.count - 1].maxValue = overcharged(g.max ?? 9999) }
            if let r = g.reward { gates[gates.count - 1].reward = resolve(r, taken: &taken) } else { dressGate(gates.count - 1, g) }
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
            let hp = d.hp * hpScale * (1 + mods.c(.cursed))
            var e = Enemy(id: id(), def: def, x: ex, z: ez, kx: 0, kz: 0, hp: hp, maxHP: hp,
                          phase: rng.range(0, 6.28), active: active, alive: true, lastHit: -100,
                          bite: (d.bite ?? Float(d.cost)) * biteScale)
            if d.special { prepare(&e, d) }
            enemies.append(e)
        }
    }

    // MARK: Gates and barrels

    func updateObjects() {
        while let e = pendingStrikes.first, e.at - squadZ <= speed * (e.warn ?? 1.6) {
            pendingStrikes.removeFirst()
            let half = (e.width ?? 4) / 2
            addHazard(x: e.x ?? squadX, half: half, hitAt: tick + ticks(e.warn ?? 1.6), loss: e.loss ?? 0.4)
            hazards[hazards.count - 1].z = e.at
            emit(.strikeWarning(x: hazards[hazards.count - 1].x))
        }
        for i in gates.indices where i < gates.count {
            if gates[i].slide != 0 {
                gates[i].x = gates[i].baseX + dsin(time * gates[i].slideSpeed) * gates[i].slide
            }
            gates[i].z -= gates[i].drift * dt
            if gates[i].hijackAt > 0 && tick >= gates[i].hijackAt && !gates[i].used { hijack(i) }
            guard !gates[i].used, gates[i].z <= squadZ else { continue }
            let row = gates[i].row
            if gates[i].isSpecial {
                // A choice row always yields exactly one pick: the gate nearest the squad.
                var pick = i
                for j in gates.indices where gates[j].row == row {
                    gates[j].used = true
                    if abs(gates[j].x - squadX) < abs(gates[pick].x - squadX) { pick = j }
                }
                takeGate(pick)
                continue
            }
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
            if pick >= 0 { takeGate(pick) }
            else if gates[i].hijacked && inBossFight {
                // A hijacked gate that slips past the squad backfires on the boss.
                let g = gates[i]
                if g.value < 0, let b = boss {
                    cue(.backfire, g.x, g.z)
                    tac.source = .perks
                    damageBoss(b.maxHP * min(0.08, 0.03 + Float(-g.value) / Float(max(20, count)) * 0.1))
                    tac.source = .weapons
                    score += rules.scorePerDodge
                }
            }
        }
        for i in barrels.indices where i < barrels.count && barrels[i].alive {
            if !barrels[i].rolling || barrels[i].z - squadZ < 32 { barrels[i].z -= barrels[i].drift * dt }
            if barrels[i].fuse > 0 && tick >= barrels[i].fuse { damageBarrel(i, barrels[i].hp + 1); continue }
            let b = barrels[i]
            if b.style == .pod {
                if (b.hatch > 0 && tick >= b.hatch) || (b.hatch == 0 && b.z - squadZ < 9) { barrels[i].alive = false; hatchPod(b) }
                continue
            }
            if b.style == .flare {
                // Flares are harmless to run over.
                if b.z < squadZ - halfDepth - 3 || (b.drift > 0 && b.z < squadZ + 3) { barrels[i].alive = false }
                continue
            }
            if b.z < squadZ - halfDepth - 3 { barrels[i].alive = false; stats.barrelsMissed += 1; missedBarrel(b); continue }
            guard b.z - b.radius < squadZ + halfDepth + 4, abs(b.x - squadX) < halfWidth + b.radius + 2.5 else { continue }
            let r2 = (b.radius - 0.1) * (b.radius - 0.1)
            let solid = b.drift == 0 || b.rolling
            if solid, let t = supports.firstIndex(where: { s in
                let d = content.supportDefs[s.def]
                return d.slot == .front && abs(s.x - b.x) < b.radius + d.radius * 0.7 && abs(s.z - b.z) < b.radius + d.radius
            }) {
                if ramBarrel(i) { continue }
                // The tank rams through and takes the hit on its armor.
                if b.style == .bomb || supports[t].armor >= supports[t].maxArmor * 0.3 {
                    barrels[i].alive = false
                    if b.style == .bomb { pendingBlasts.append((b.x, b.z + 2, 4, b.reward.blast ?? 0, true)) }
                    else {
                        stats.barrelsMissed += 1
                        supports[t].armor = max(0, supports[t].armor - supports[t].maxArmor * 0.5)
                        supports[t].lastHit = tick
                    }
                    emit(.barrelCrash(barrel: b))
                    continue
                }
            }
            let touched = soldiers.contains { s in
                let dx = s.x - b.x, dz = s.z - b.z
                return dx * dx + dz * dz < r2
            }
            guard touched else { continue }
            if !solid {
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
            if ramBarrel(i) { continue }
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
        gates[i].progress += dmg * (1 + mods.p(.banker)) * (gates[i].hijacked ? 1.5 : 1)
        let before = gates[i].value
        while gates[i].progress >= gates[i].perPoint && gates[i].value < gates[i].maxValue {
            gates[i].progress -= gates[i].perPoint
            gates[i].value += 1
        }
        if gates[i].value != before {
            let g = gates[i]
            emit(.gateTick(id: g.id, value: g.value, x: g.x, z: g.z))
            if before < 0 && g.value >= 0 { tally("flips"); emit(.gateFlipped(id: g.id, x: g.x, z: g.z)) }
        }
    }

    func damageBarrel(_ i: Int, _ dmg: Float) {
        guard i < barrels.count, barrels[i].alive else { return }
        barrels[i].hp -= dmg * (1 + mods.p(.salvage))
        barrels[i].lastHit = tick
        let b = barrels[i]
        if b.hp > 0 { emit(.hitBarrel(id: b.id, x: b.x, z: b.z - b.radius)); return }
        barrels[i].alive = false
        stats.barrels += 1
        let loot = b.style != .bomb && b.style != .barricade && b.style != .flare && b.style != .pod
        if loot { stats.rewards += 1 }
        score += rules.scorePerBarrel
        emit(.barrelBroken(barrel: b))
        grant(b.reward, x: b.x, z: b.z)
        brokeBarrel(b)
        if loot && mods.has(.scavenger) { recruit(mods.p(.scavenger)) }
        if b.group != 0 && leader?.unlinked != true {
            for j in barrels.indices where j < barrels.count && barrels[j].alive && barrels[j].group == b.group {
                if mods.has(.locksmith) {
                    barrels[j].group = 0
                    barrels[j].hp = min(barrels[j].hp, barrels[j].maxHP * (1 - mods.p(.locksmith)))
                    trigger(.locksmith)
                    continue
                }
                barrels[j].alive = false
                emit(.barrelForfeited(barrel: barrels[j]))
            }
        }
    }

    func grant(_ r: RewardDef, x: Float, z: Float) {
        if let w = r.weapon, var wi = content.weaponIndex(w) {
            if mods.has(.onetrick) { wi = content.baseWeapon(weapon) }
            weaponLevel = levelAfter(wi)
            if wi != content.baseWeapon(weapon) { mst.side = content.baseWeapon(weapon); weapon = wi }
            stats.weaponsTaken.append(wi)
            emit(.weaponChanged(weapon: weapon, level: weaponLevel))
            evolve()
        }
        if let t = r.troops { addSoldiers(mods.has(.famine) ? max(1, Int(Float(t) * (1 - mods.c(.famine)))) : t) }
        if let s = r.share { addSoldiers(max(3, Int((Float(count) * s * (1 - mods.c(.famine))).rounded()))) }
        if r.damage != nil || r.fireRate != nil {
            let k = 1 + mods.p(.blackMarket)
            damageMult += (r.damage ?? 0) * k
            rateMult += (r.fireRate ?? 0) * k
            emit(.boost(damage: (r.damage ?? 0) * k, fireRate: (r.fireRate ?? 0) * k))
        }
        if let blast = r.blast { pendingBlasts.append((x, z, 5, blast, true)) }
        if r.isBuild { gain(r) }
    }

    // MARK: Enemies

    func updateEnemies() {
        grid.rebuild(enemies, originZ: squadZ - 8, halfWidth: rules.roadHalfWidth + 1)
        let front = squadZ + halfDepth
        let tank = supports.firstIndex { content.supportDefs[$0.def].slot == .front }
        let tankFront = tank.map { supports[$0].z + 2 } ?? front
        // Hordes queue up behind standing gate rows, so each gate choice stays readable.
        var holdZ = Float.greatestFiniteMagnitude
        if !inBossFight {
            for g in gates where !g.used && g.z > squadZ && g.z < holdZ { holdZ = g.z }
        }
        gatherAuras()
        let chase = 1 + mods.c(.moths)
        let cryo = mods.p(.cryostasis)
        for i in enemies.indices where enemies[i].alive {
            var e = enemies[i]
            let d = content.enemies[e.def]
            let dist = e.z - squadZ
            if !e.active {
                if dist < rules.activateAhead { e.active = true } else { continue }
            }
            if e.burn > 0 {
                e.burn -= dt
                e.hp -= e.burnDPS * dt
                stats.damage[DamageSource.reactions.rawValue] += e.burnDPS * dt
                if e.hp <= 0 { enemies[i] = e; damageEnemy(i, 0, knock: 1); continue }
            }
            if e.shock > 0 { e.shock -= dt }
            if e.corrode > 0 { e.corrode -= dt }
            if e.mutation == .regen && e.hp < e.maxHP && tick - e.lastHit > 50 && e.burn <= 0 && e.corrode <= 0 { e.hp = min(e.maxHP, e.hp + e.maxHP * 0.12 * dt) }
            var vx: Float = 0
            var vz = -d.speed
            var slow: Float = 1
            if e.chill > 0 {
                e.chill -= dt * (cryo > 0 ? 1 / (1 + cryo) : 1); slow = 1 - (mods.chill > 0 ? mods.chill : 0.4)
                if cryo > 0 { slow *= 0.4 }
            }
            let toX = squadX - e.x
            if dist < 16 * chase {
                let urgency = clamp(1.4 - dist / 14, 0.1, 1.3)
                vx = clamp(toX * 0.8, -1, 1) * d.homing * urgency * chase
            }
            if let dc = decoy, !d.special, e.z > dc.z - 2, e.z - dc.z < 16 {
                vx = clamp((dc.x - e.x) * 1.5, -4, 4)
                if abs(dc.x - e.x) < 1 && e.z - dc.z < 1 {
                    decoy?.hp -= e.bite
                    enemies[i].alive = false
                    emit(.enemyDied(def: e.def, x: e.x, z: e.z, phase: e.phase, force: 1))
                    continue
                }
            }
            switch d.behavior {
            case .sprinter:
                vx += dsin(time * 4 + e.phase) * (d.weave ?? 2) * clamp(dist / 12, 0.2, 1)
            case .shambler:
                vz *= 0.9 + 0.2 * dsin(e.phase * 3)
            case .saboteur:
                vx += dsin(time * 5 + e.phase) * (d.weave ?? 2) * clamp(dist / 12, 0.2, 1)
            default:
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
            vx *= slow; vz *= slow
            if d.special || e.pinned > 0 || e.stun > 0 || e.hasted || !tac.auras.isEmpty {
                behave(&e, d, dist: dist, holdZ: holdZ, vx: &vx, vz: &vz)
                if e.mode == 1 || e.mode == 2 { px = 0; pz = 0 }
                if !e.alive { enemies[i] = e; continue }
            }
            e.x += (vx + e.kx + clamp(px * 6, -3, 3)) * dt
            let prevZ = e.z
            e.z += (vz + e.kz + clamp(pz * 6, -3, 3)) * dt
            for o in obstacles where o.kind == .wreck && abs(e.z - o.z) < o.halfLength + 1 {
                // The horde parts around a wreck.
                let gap = o.halfWidth + d.radius
                let off = e.x - o.x
                if abs(off) < gap {
                    var dir: Float = off < 0 ? -1 : 1
                    if o.x - gap < -rules.roadHalfWidth + 0.8 { dir = 1 } else if o.x + gap > rules.roadHalfWidth - 0.8 { dir = -1 }
                    e.x += dir * 5 * dt
                    if abs(e.z - o.z) < o.halfLength { e.x = o.x + dir * gap }
                }
            }
            if !(d.behavior == .saboteur && (e.mode == 1 || e.mode == 2)) && prevZ >= holdZ && e.z < holdZ + 1.5 + (e.phase * 0.4) { e.z = max(e.z, min(prevZ, holdZ + 1.5 + e.phase * 0.4)) }
            e.kx *= 0.86; e.kz *= 0.86
            if !e.hidden { for b in barrels where b.alive {
                let dx = e.x - b.x, dz = e.z - b.z
                let minD = b.radius + d.radius
                let d2 = dx * dx + dz * dz
                if d2 < minD * minD {
                    let dd = max(0.01, d2.squareRoot())
                    e.x = b.x + dx / dd * minD
                    e.z = b.z + dz / dd * minD
                    e.x += (dx >= 0 ? 2.5 : -2.5) * dt
                }
            } }
            e.x = clamp(e.x, -rules.roadHalfWidth + 0.3, rules.roadHalfWidth - 0.3)

            if let t = tank, e.z < tankFront, !e.hidden {
                let tr = content.supportDefs[supports[t].def].radius + d.radius
                if abs(e.x - supports[t].x) < tr + 0.4 && abs(e.z - supports[t].z) < tr + 0.3 && supports[t].armor > 0 {
                    supports[t].armor = max(0, supports[t].armor - e.bite)
                    supports[t].lastHit = tick
                    absorbedAccum += e.bite
                    if absorbedAccum >= 1 { stats.absorbed += Int(absorbedAccum); absorbedAccum -= absorbedAccum.rounded(.down) }
                    e.alive = false
                    enemies[i] = e
                    if d.behavior == .charger { endCharge(e, dodged: false) }
                    emit(.armorHit(x: e.x, z: e.z))
                    if d.behavior == .bloater { emit(.explosion(x: e.x, z: e.z, radius: d.blastRadius ?? 2, big: true)) }
                    else { emit(.enemyDied(def: e.def, x: e.x, z: e.z, phase: e.phase, force: 3)) }
                    continue
                }
            }
            if e.z < front + d.radius && !e.hidden {
                let ex = (e.x - squadX) / (halfWidth + d.radius + 0.1)
                let ez = (e.z - squadZ) / (halfDepth + d.radius + 0.1)
                if ex * ex + ez * ez < 1 {
                    e.alive = false
                    enemies[i] = e
                    if d.behavior == .charger && chargeContact(e, d) {
                        endCharge(e, dodged: false)
                        emit(.enemyDied(def: e.def, x: e.x, z: e.z, phase: e.phase, force: 0))
                        continue
                    }
                    biteAccum += e.bite * (1 - mods.p(.bulwark))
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
                if e.mode == 2 && d.behavior == .charger && e.z < squadZ - halfDepth - 1 { endCharge(e, dodged: true) }
                if e.z < squadZ - halfDepth - 6 { e.alive = false }
            }
            enemies[i] = e
        }
    }

    func damageEnemy(_ i: Int, _ dmg: Float, knock: Float) {
        guard enemies[i].alive, !enemies[i].hidden else { return }
        let d = content.enemies[enemies[i].def]
        var dmg = dmg
        if enemies[i].corrode > 0 { dmg *= 1 + (mods.corrode > 0 ? mods.corrode : 0.25) }
        if mods.has(.executioner) && enemies[i].hp - dmg < enemies[i].maxHP * mods.p(.executioner) { dmg = max(dmg, enemies[i].hp + 0.01) }
        stats.damage[tac.source.rawValue] += max(0, min(dmg, enemies[i].hp))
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
            if !inBossFight {
                score += rules.scorePerKill * d.cost + min(3, streak / 100)
                if mods.has(.rally) {
                    rallyKills += 1
                    if Float(rallyKills) >= mods.t(.rally, 100) {
                        rallyKills = 0
                        recruit(mods.p(.rally))
                        trigger(.rally)
                    }
                }
            }
            emit(.enemyDied(def: e.def, x: e.x, z: e.z, phase: e.phase, force: knock))
            onKill(e, d)
            if d.behavior == .bloater {
                pendingBlasts.append((e.x, e.z, d.blastRadius ?? 3, (d.blastDamage ?? 20) * e.maxHP / d.hp, true))
            }
        } else {
            emit(.hitEnemy(x: enemies[i].x, z: enemies[i].z))
        }
    }

    // MARK: Weapons

    struct Aim { var x: Float; var z: Float; var half: Float; var focus: Float; var id: Int }

    /// Barrels and shootable gates in range, nearest first.
    func aimTargets(_ range: Float) -> [Aim] {
        var out: [Aim] = []
        for b in barrels where b.alive && b.style != .bomb && b.z > squadZ && b.z - squadZ < range + 2 {
            out.append(Aim(x: b.x, z: b.z, half: b.radius, focus: b.radius * 0.7, id: b.id))
        }
        for g in gates where g.absorbs && g.z > squadZ && g.z - squadZ < range {
            out.append(Aim(x: g.x, z: g.z, half: g.width / 2, focus: g.width / 2 - 0.4, id: g.id))
        }
        out.sort { $0.z != $1.z ? $0.z < $1.z : $0.id < $1.id }
        return out
    }

    /// Assigns each soldier a target. When the squad straddles several targets in the same
    /// rank, each soldier shoots the one in its own lane. With a single target on the centre
    /// line the whole squad concentrates on it.
    func assignTargets(_ targets: [Aim]) -> [Int] {
        let n = soldiers.count
        var out = [Int](repeating: -1, count: n)
        guard !targets.isEmpty else { return out }
        let reach = rules.laneReach ?? 0.8
        var used: [Int] = []
        var front = Float.greatestFiniteMagnitude
        // The front rank is the nearest target that anyone in the squad covers.
        for t in targets where t.x + t.half > squadX - halfWidth && t.x - t.half < squadX + halfWidth { front = t.z; break }
        guard front < Float.greatestFiniteMagnitude else { return out }
        for i in 0..<n {
            let x = squadX + soldiers[i].slotX
            var best = -1, bd = Float.greatestFiniteMagnitude
            for (k, t) in targets.enumerated() {
                if t.z > front + 5 { break }
                let d = abs(t.x - x) - t.half
                if d < reach && d + (t.z - front) * 0.1 < bd { bd = d + (t.z - front) * 0.1; best = k }
            }
            out[i] = best
            if best >= 0 && !used.contains(best) { used.append(best) }
        }
        if used.count == 1 {
            let t = targets[used[0]]
            let covered = out.filter { $0 >= 0 }.count
            if abs(t.x - squadX) < t.half + 0.4 || covered * 2 >= n {
                return [Int](repeating: used[0], count: n)
            }
            return out
        }
        if used.count > 1 {
            for i in 0..<n where out[i] < 0 {
                let x = squadX + soldiers[i].slotX
                out[i] = used.min { abs(targets[$0].x - x) < abs(targets[$1].x - x) } ?? -1
            }
        }
        return out
    }

    /// Share of the squad's fire that would land on the target at `x` from where it stands now.
    public func fireShare(on id: Int) -> Float {
        let t = aimTargets(structureRange)
        guard let k = t.firstIndex(where: { $0.id == id }), !soldiers.isEmpty else { return 0 }
        return Float(assignTargets(t).filter { $0 == k }.count) / Float(soldiers.count)
    }

    func fire() {
        guard !soldiers.isEmpty else { return }
        let w = weaponDef
        let rate = effectiveShooters(count) * w.fireRate * currentRate
        let streams = min(rate, min(w.maxStreams, rules.maxProjectilesPerSecond) * (mods.split > 0 ? 0.6 : 1))
        let dmg = w.damage * currentDamageMult * rate / streams
        fireAccum += streams * dt
        guard fireAccum >= 1 else { return }
        let bossFight = inBossFight
        let sRange = structureRange
        let targets = aimTargets(sRange)
        let aims = assignTargets(targets)
        var fanTargets: [Int] = []
        if aims.contains(-1), let fan = rules.hordeFan {
            let fanReach: Float = bossFight ? 6 : fan * min(1, 0.5 + Float(soldiers.count) / 24) * (1 - mods.c(.tunnel))
            var first = Float.greatestFiniteMagnitude
            for e in enemies where e.alive && !e.hidden && e.z > squadZ && abs(e.x - squadX) < fanReach + halfWidth { first = min(first, e.z) }
            if first < squadZ + (bossFight ? 11 : w.range) {
                let band: Float = w.lobbed ? 7 : 4
                for i in enemies.indices where enemies[i].alive && !enemies[i].hidden && enemies[i].z > squadZ && enemies[i].z < first + band && abs(enemies[i].x - squadX) < fanReach + halfWidth { fanTargets.append(i) }
            }
        }
        // Enemies about to reach the squad pull some fire off a distant structure.
        let defend = !bossFight && (targets.first.map { $0.z - squadZ > 8 } ?? false)
            && enemies.contains { $0.alive && $0.z > squadZ && $0.z - squadZ < halfDepth + 7 && abs($0.x - squadX) < halfWidth + 1 }
        if defend && fanTargets.isEmpty {
            for i in enemies.indices where enemies[i].alive && enemies[i].z > squadZ && enemies[i].z - squadZ < halfDepth + 9 && abs(enemies[i].x - squadX) < halfWidth + 1.5 { fanTargets.append(i) }
        }
        var prey: Int?
        if w.hunter != nil && !bossFight { prey = huntTarget(range: w.range) }
        let pierce = (w.pierce ?? 0) + (leader?.pierce ?? 0)
        while fireAccum >= 1 {
            fireAccum -= 1
            // Round-robin with jitter keeps both halves of a split squad firing evenly.
            fireCursor = (fireCursor + 1 + rng.int(2)) % soldiers.count
            let si = fireCursor
            soldiers[si].fire = 0.08
            let s = soldiers[si]
            let z0 = s.z + 0.5
            var range = w.range + (squadZ - s.z)
            if bossFight { range = max(range, 34) }
            var vx = (squadX - s.x) * (rules.aimConverge ?? 0) * w.speed / 16 + rng.range(-w.spread, w.spread)
            let focused = aims[si] >= 0 && !(defend && rng.unit() < 0.5)
            if focused {
                let t = targets[aims[si]]
                let tx = clamp(s.x, t.x - t.focus, t.x + t.focus)
                vx = (tx - s.x) * w.speed / max(3, t.z - z0)
                if w.lobbed || sRange > w.range { range = max(range, t.z - z0 + 2) }
            }
            // In a boss fight a share of the squad holds off the escort while the rest hit the boss.
            let clearing = !focused && !fanTargets.isEmpty && (!bossFight || rng.unit() < 0.25)
            if clearing {
                // Prefer a target roughly ahead of this soldier so streams stay readable.
                var t = enemies[fanTargets[rng.int(fanTargets.count)]]
                let t2 = enemies[fanTargets[rng.int(fanTargets.count)]]
                if abs(t2.x - s.x) < abs(t.x - s.x) { t = t2 }
                let dz = max(2, t.z - z0)
                vx = clamp((t.x - s.x) / dz, -0.6, 0.6) * w.speed
                if w.lobbed { range = max(1, dz - 1) }
                if let k = prey, enemies[k].alive, rng.unit() < 0.7 {
                    let q = enemies[k]
                    vx = clamp((q.x - s.x) / max(2, q.z - z0), -0.6, 0.6) * w.speed
                }
                if w.kind == .grenade && !bossFight, !defend, let (gx, gz) = lobTarget(x: s.x, from: z0, range: w.range, front: t.z, speed: w.speed) {
                    let gd = max(1.5, gz - z0)
                    vx = clamp((gx - s.x) / gd, -0.6, 0.6) * w.speed
                    range = gd
                }
            } else if w.lobbed && !focused { range = rocketRange(x: s.x, from: z0, max: range) }
            if bossFight && !clearing && !focused, let b = boss {
                // Pull stray edge shots onto the boss. Soldiers lined up with the arm or the
                // weak point take that; the rest hit the body.
                let def = content.bosses[b.def]
                let r = def.radius
                if !b.twins.isEmpty {
                    let bx = bossAimX(b)
                    let tx = clamp(s.x, bx - r * 0.7, bx + r * 0.7)
                    vx = (tx - s.x) * w.speed / max(4, b.z - r * 0.6 - z0)
                } else {
                let ax = b.x + (def.armOffset ?? 2), ar = def.armRadius ?? 1
                let wx = b.x + b.weakX, wr = def.weakRadius ?? 0
                let onArm = b.hasArm && (abs(squadX - ax) < ar * 0.6 || abs(s.x - ax) < ar)
                let onWeak = wr > 0 && (abs(squadX - wx) < wr || abs(s.x - wx) < wr * 0.8)
                if onArm && !(onWeak && abs(squadX - wx) < wr) {
                    vx = (clamp(s.x, ax - ar * 0.7, ax + ar * 0.7) - s.x) * w.speed / max(4, b.z - r * 0.8 - z0)
                } else if onWeak {
                    vx = (clamp(s.x, wx - wr * 0.6, wx + wr * 0.6) - s.x) * w.speed / max(4, b.z - r * 0.6 - z0)
                } else if abs(squadX - b.x) < r + 0.5 {
                    let tx = clamp(s.x, b.x - r * 0.8, b.x + r * 0.8)
                    vx = (tx - s.x) * w.speed / max(4, b.z - r * 0.6 - z0)
                }
                }
            }
            var p = Projectile(x: s.x, z: z0, vx: vx, vz: w.speed,
                               startZ: z0, range: range, damage: dmg, weapon: weapon, alive: true, bounces: mods.bounces)
            p.pierce = pierce
            if w.kind == .disc && !focused && !bossFight && (!clearing || rng.unit() < 0.4) {
                // Some discs leave at an angle and carom off the rails.
                splitSide = -splitSide
                p.vx = vx + splitSide * (w.fan ?? 0.25) * w.speed
            }
            if w.kind == .seeker && !focused && (!bossFight || clearing), let k = seekTarget(from: s.x, range: w.range) {
                p.seek = enemies[k].id
                p.vx = (enemies[k].x - s.x) * w.speed / max(3, enemies[k].z - z0)
                p.range = max(1, enemies[k].z - z0)
            }
            p.hops = w.bounces ?? 0
            if mods.has(.slug) {
                tac.shots += 1
                if tac.shots >= max(2, Int(mods.t(.slug, 10) * min(1, w.maxStreams / 60))) {
                    tac.shots = 0
                    p.slug = true; p.damage *= mods.p(.slug); p.pierce += 6
                }
            }
            if let n = w.pellets, n > 1 {
                // Pellets fan out over a crowd and stay tight on a structure or boss.
                let spread = (focused || (bossFight && !clearing) ? 0.04 : (w.fan ?? 0.2)) * w.speed
                p.damage /= Float(n)
                for k in 0..<n {
                    var q = p
                    q.vx = vx + (Float(k) / Float(n - 1) * 2 - 1) * spread
                    projectiles.append(q)
                }
            } else { projectiles.append(p) }
            if w.kind == .arc && rng.unit() < 0.5 {
                let len = min(range, 12)
                emit(.arc(x0: s.x, z0: z0, x1: s.x + vx / w.speed * len, z1: z0 + len))
            }
            if mods.split > 0 {
                // Side shots peel off alternately. Against a structure they stay on target at half value.
                splitSide = -splitSide
                let off: Float = focused || bossFight ? 0.03 : 0.22
                projectiles.append(Projectile(x: s.x, z: z0, vx: vx + splitSide * off * w.speed, vz: w.speed, startZ: z0, range: range,
                                              damage: dmg * mods.split * (focused || bossFight ? 0.5 : 1), weapon: weapon, alive: true, bounces: mods.bounces))
            }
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
        for i in projectiles.indices where projectiles[i].alive {
            var p = projectiles[i]
            let w = content.weapons[p.weapon]
            let z0 = p.z
            if p.support < 0 && (w.kind == .disc || w.kind == .seeker) { guide(&p, w) }
            p.z += p.vz * dt
            p.x += p.vx * dt
            let sup = p.support >= 0 ? content.supportDefs[p.support] : nil
            let rocket = sup.map { $0.heavy == true } ?? w.lobbed
            if sup == nil { amplify(&p, from: z0) }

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
                // Support fire never makes a linked choice for the player.
                if sup != nil && bb.group != 0 { continue }
                let bz = bb.z - bb.radius * 0.6
                if bz <= p.z && bb.z + bb.radius >= z0 && abs(p.x - bb.x) <= bb.radius + 0.15 && bz < hitZ {
                    hitZ = bz; kind = 2; idx = b
                }
            }
            if !rocket {
                let mid = (z0 + p.z) / 2
                let girth: Float = sup != nil ? 0.12 : w.kind == .disc ? 0.7 : w.kind == .flame ? 0.55 : 0.12
                grid.forEach(x: p.x, z: mid, radius: max(1.2 + girth, (p.z - z0) / 2 + 0.8 + girth)) { j in
                    let e = enemies[j]
                    guard e.alive, !e.hidden, e.id != p.skip else { return }
                    let r = content.enemies[e.def].radius + girth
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
                if b.twins.isEmpty {
                    if bz <= p.z && abs(p.x - b.x) <= def.radius && bz < hitZ { hitZ = bz; kind = 4 }
                } else {
                    for t in b.twins where !t.down && bz <= p.z && abs(p.x - t.x) <= def.radius && bz < hitZ { hitZ = bz; kind = 4 }
                }
            }

            if sup != nil {
                if kind == 3 && (inBossFight || structureAhead(x: p.x, z: hitZ, within: p.startZ + p.range - hitZ)) {
                    supportImpact(p, kind: kind, idx: idx, z: hitZ)
                    p.damage *= 0.9; p.z = hitZ + 0.3; p.skip = enemies[idx].id
                } else if kind != 0 || p.z - p.startZ >= p.range {
                    p.alive = false
                    if kind != 0 || rocket { supportImpact(p, kind: kind, idx: idx, z: kind != 0 ? hitZ : p.z) }
                }
                projectiles[i] = p
                continue
            }
            if kind != 0 {
                p.alive = false
                switch kind {
                case 1: damageGate(idx, p.damage * (w.reachScale ?? 1))
                case 2: damageBarrel(idx, p.damage * w.structureMultiplier * (w.reachScale ?? 1))
                case 3:
                    if !inBossFight && structureAhead(x: p.x, z: hitZ, within: p.startZ + p.range - hitZ) {
                        // Fire aimed at a barrel or gate punches through the crowd in front of it,
                        // so a horde never makes a priced target unreachable.
                        var through = p.damage * (w.hunter != nil ? 1 : 0.25)
                        if w.hunter != nil { through *= hitScale(idx, p, w) }
                        if enemies[idx].shield > 0 || enemies[idx].mutation != nil { through = shieldHit(idx, through, w, angle: p.vx / max(1, p.vz)) }
                        if attachments.isEmpty && w.kind != .arc { damageEnemy(idx, through, knock: w.knockback) }
                        else { strike(idx, through, knock: w.knockback, heavy: mods.impact > 0, shock: w.kind == .arc, squad: true) }
                        p.damage *= 0.96; p.alive = true; p.z = hitZ + 0.3
                        projectiles[i] = p
                        continue
                    }
                    let carried = p.damage
                    if p.skip == 0 || p.bounces < mods.bounces {
                        if !inBossFight, abs(enemies[idx].x - squadX) < 1.6 { p.damage *= 1 + focusBonus }
                        if mods.has(.overwatch) && !inBossFight && hitZ - squadZ > mods.t(.overwatch, 10) {
                            p.damage *= 1 + mods.p(.overwatch)
                        }
                    }
                    var hit = p.damage * hitScale(idx, p, w)
                    var blocked = false
                    if enemies[idx].shield > 0 || enemies[idx].mutation != nil {
                        blocked = enemies[idx].shield > 0
                        hit = shieldHit(idx, hit, w, angle: p.vx / max(1, p.vz))
                        blocked = blocked && enemies[idx].shield > 0
                    }
                    preHit(idx, hit, w)
                    let over = hit - enemies[idx].hp
                    if attachments.isEmpty && w.kind != .arc { damageEnemy(idx, hit, knock: w.knockback) } else { squadHit(idx, hit, w) }
                    if over > 0 && mods.has(.overkill) && tac.burstBudget >= 0.3 {
                        tac.burstBudget -= 0.3
                        _ = cleave(x: p.x, z: hitZ + 1, r: 2.5, dmg: over * mods.p(.overkill), knock: 1)
                    }
                    if w.proto != nil { protoHit(idx, hit, w) }
                    if p.pierce > 0 && !inBossFight && (!blocked || w.proto?.effect == .rail) {
                        p.pierce -= 1
                        p.damage = carried * (w.kind == .disc || w.kind == .flame ? 0.95 : (w.pierce != nil ? 0.85 : 0.6))
                        p.alive = true; p.z = hitZ + 0.3; p.skip = enemies[idx].id
                        projectiles[i] = p
                        continue
                    }
                    if blocked && !inBossFight { projectiles[i] = p; continue }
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
                    } else if p.bounces > 0 {
                        bounce(&p, from: idx)
                    }
                case 4: bossHit(p.damage, x: p.x, heavy: mods.impact > 0 || w.heavy == true, squad: true, shock: mods.shock > 0 || w.kind == .arc)
                case 5: damageArm(p.damage * (1 + mods.p(.giantSlayer)))
                default: break
                }
                if rocket {
                    pendingBlasts.append((p.x, hitZ + 0.5, w.splash * blastScale, p.damage * blastScale * (kind == 2 ? 0.6 : (kind >= 4 ? 0.2 : 0.5)), false))
                    if w.proto != nil && kind < 4 { protoBlast(p.x, hitZ + 0.5, p.damage * 0.6, w) }
                }
            } else if p.z - p.startZ >= p.range {
                p.alive = false
                if rocket {
                    var fb = !inBossFight && abs(p.x - squadX) < 1.6 ? 1 + focusBonus : 1
                    if mods.has(.overwatch) && !inBossFight && p.z - squadZ > mods.t(.overwatch, 10) { fb *= 1 + mods.p(.overwatch) }
                    if mods.has(.closeQuarters) && !inBossFight && p.z - squadZ < mods.t(.closeQuarters) { fb *= 1 + mods.p(.closeQuarters) }
                    pendingBlasts.append((p.x, p.z, w.splash * blastScale, p.damage * blastScale * fb, false))
                    if w.proto != nil { protoBlast(p.x, p.z, p.damage, w) }
                    if mods.has(.napalm) && w.proto?.effect != .inferno && zones.count < 6 && rng.unit() < 0.3 { addZone(p.x, p.z, r: w.splash, dps: p.damage * 0.3, time: 1.5) }
                    if p.hops > 0 {
                        // Grenades skip onward and burst again.
                        p.hops -= 1; p.alive = true; p.startZ = p.z; p.range = 4; p.damage *= 0.6; p.vx *= 0.5
                    }
                }
            }
            projectiles[i] = p
        }
    }

    func bounce(_ p: inout Projectile, from i: Int) {
        let r = mods.ricochetRadius
        var best = -1, bd = r * r
        let x = enemies[i].x, z = enemies[i].z
        grid.forEach(x: x, z: z, radius: r) { j in
            guard j != i, enemies[j].alive, enemies[j].z > z + 0.3 else { return }
            let dx = enemies[j].x - x, dz = enemies[j].z - z
            let d = dx * dx + dz * dz
            if d < bd && d > 0.3 { bd = d; best = j }
        }
        guard best >= 0 else { return }
        let d = bd.squareRoot(), sp: Float = 45
        p.x = x; p.z = z; p.startZ = z
        p.vx = (enemies[best].x - x) / d * sp; p.vz = (enemies[best].z - z) / d * sp
        p.range = max(0.5, enemies[best].z - z + 1)
        p.damage *= mods.ricochet
        p.bounces -= 1; p.skip = enemies[i].id; p.alive = true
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
            var (x, z, r, dmg, big) = pendingBlasts[n]
            if big { r *= blastScale; dmg *= blastScale }
            n += 1
            tac.source = .blasts
            let hunt = 1 + mods.p(.hunter)
            emit(.explosion(x: x, z: z, radius: r, big: big))
            if mods.has(.shrapnel) && !inBossFight { shrapnel(x, z, dmg) }
            for j in enemies.indices where enemies[j].alive {
                let dx = enemies[j].x - x, dz = enemies[j].z - z
                let d2 = dx * dx + dz * dz
                if d2 < r * r {
                    var f = 1 - 0.5 * d2.squareRoot() / r
                    if hunt > 1 && (enemies[j].mutation != nil || content.enemies[enemies[j].def].special) { f *= hunt }
                    enemies[j].kx += dx * 2
                    if attachments.isEmpty { damageEnemy(j, dmg * f, knock: 6) }
                    else if big { strike(j, dmg * f, knock: 6, heavy: true, shock: false, squad: false) }
                    else {
                        // A rocket both chills and shatters when the squad carries cryo.
                        if mods.chill > 0 && enemies[j].chill <= 0 && (enemies[j].id + tick) % 3 == 0 { enemies[j].chill = mods.chillTime }
                        if mods.burn > 0 && mods.shock > 0 && enemies[j].burn <= 0 && (enemies[j].id + tick) % 3 == 0 {
                            enemies[j].burn = mods.burnTime; enemies[j].burnDPS = dmg * 0.3
                        }
                        strike(j, dmg * f, knock: 6, heavy: true, shock: mods.shock > 0, squad: true)
                    }
                }
            }
            if big {
                for j in barrels.indices where j < barrels.count && barrels[j].alive {
                    let dx = barrels[j].x - x, dz = barrels[j].z - z
                    let d2 = dx * dx + dz * dz
                    guard d2 < (r + barrels[j].radius) * (r + barrels[j].radius) else { continue }
                    if barrels[j].style == .bomb {
                        // Staggered fuses make a chain reaction ripple outward.
                        if barrels[j].fuse == 0 { barrels[j].fuse = tick + ticks(0.12 + d2.squareRoot() * 0.03) }
                    } else { damageBarrel(j, dmg) }
                }
                if let b = boss, inBossFight, abs(b.z - z) < r + content.bosses[b.def].radius { damageBoss(dmg * 0.5) }
                if mods.has(.volatile) && abs(z - squadZ) < r + halfDepth && abs(x - squadX) < r + halfWidth * 0.5 {
                    removeSoldiers(max(1, Int(Float(count) * mods.c(.volatile))), cause: .barrel, near: (x, z))
                }
            }
        }
        tac.source = .weapons
        pendingBlasts.removeAll(keepingCapacity: true)
    }

    func cleanup() {
        enemies.removeAll { !$0.alive }
        projectiles.removeAll { !$0.alive }
        barrels.removeAll { !$0.alive }
        let z = squadZ
        gates.removeAll { $0.z < z - 12 }
        let t = tick
        hazards.removeAll { $0.done && $0.linger <= 0 && t > $0.hitAt + 30 }
        if !tac.pendingSpawns.isEmpty { enemies += tac.pendingSpawns; tac.pendingSpawns.removeAll() }
    }

    /// Order-sensitive hash of the simulation state, for determinism checks.
    public var checksum: UInt64 {
        var h: UInt64 = 0xcbf2_9ce4_8422_2325
        func mix(_ v: UInt64) { h = (h ^ v) &* 0x100_0000_01b3 }
        mix(UInt64(tick)); mix(UInt64(count)); mix(UInt64(score)); mix(UInt64(squadX.bitPattern)); mix(UInt64(squadZ.bitPattern))
        for e in enemies { mix(UInt64(e.x.bitPattern)); mix(UInt64(e.hp.bitPattern)) }
        for b in barrels { mix(UInt64(b.hp.bitPattern)) }
        if let b = boss { mix(UInt64(b.hp.bitPattern)) }
        for a in attachments + perks + supports.map({ $0.def }) { mix(UInt64(a + 1)) }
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
