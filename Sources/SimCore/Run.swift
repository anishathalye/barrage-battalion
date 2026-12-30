import Foundation

/// Seed 1 is the guided first run: handcrafted layouts, the first pair of routes, and no twist.
public let guidedSeed: UInt64 = 1

extension RunMod {
    static let multipliers: [WritableKeyPath<RunMod, Float?>] = [
        \.hordeHP, \.bite, \.speed, \.crowd, \.bossHP, \.escortBite, \.recover, \.expose, \.warn, \.loss,
        \.recruits, \.gates, \.barrelHP, \.blast, \.reaction, \.support, \.damage, \.dodge,
        \.elites, \.specials, \.supports, \.contraband,
    ]

    mutating func stack(_ o: RunMod) {
        for k in RunMod.multipliers { if let v = o[keyPath: k] { self[keyPath: k] = (self[keyPath: k] ?? 1) * v } }
        if let v = o.rolling { rolling = v }
        if let v = o.drift { drift = v }
        if o.armory == true { armory = true }
        if o.wreckage == true { wreckage = true }
        if let r = o.rules { rules = (rules ?? []) + r.filter { !(rules ?? []).contains($0) } }
        if let v = o.score { score = (score ?? 0) + v }
        if let v = o.maxChoices { maxChoices = min(maxChoices ?? v, v) }
        if let v = o.maxAttachments { maxAttachments = max(maxAttachments ?? v, v) }
    }
}

extension Content {
    public var threatLevels: [RunMod] { run?.threats ?? [] }
    public var twists: [RunMod] { run?.twists ?? [] }

    /// The twist a seed draws.
    public func twist(for seed: UInt64) -> Int {
        guard seed != guidedSeed, twists.count > 1 else { return 0 }
        var r = RNG(seed: seed &* 0x2545_F491_4F6C_DD1D &+ 99)
        return r.int(twists.count)
    }

    /// The shared seed for one calendar day, given as yyyymmdd. Every daily run has a twist.
    public func dailySeed(_ day: Int) -> UInt64 {
        var r = RNG(seed: UInt64(max(0, day)) &* 0xD1B5_4A32_D192_ED03)
        var s = r.next() >> 16
        while s <= guidedSeed || (twists.count > 1 && twist(for: s) == 0) { s = r.next() >> 16 }
        return s
    }

    public var dailyThreat: Int { min(threatLevels.count, run?.dailyThreat ?? 0) }

    /// The modifiers in effect for a threat level and twist, twist first.
    public func runMods(threat: Int, twist: Int) -> [RunMod] {
        (twist > 0 && twists.indices.contains(twist) ? [twists[twist]] : []) + threatLevels.prefix(max(0, threat))
    }

    /// A copy of the content with a threat level and a twist applied to the run.
    public func forRun(threat: Int = 0, twist: Int = 0, commander: Int = 0, mode: String? = nil,
                       mutators picked: [String] = [], locked: [String] = []) -> Content {
        guard var rd = run else { return self }
        let level = max(0, min(threat, threatLevels.count))
        let tw = twists.indices.contains(twist) ? twist : 0
        var m = RunMod(name: "", desc: "")
        for t in threatLevels.prefix(level) { m.stack(t) }
        if tw > 0 { m.stack(twists[tw]) }
        var c = self
        var led = false
        let extra = mutators.filter { picked.contains($0.id ?? "") }
        for x in extra { m.stack(x); led = true }
        if !extra.isEmpty { rd.picked = extra.compactMap { $0.id } }
        if let md = mode.flatMap({ id in modeDefs.first { $0.id == id } }) {
            rd.mode = md.id
            if let r = md.rules { var x = RunMod(name: "", desc: ""); x.rules = r; m.stack(x); led = true }
        }
        if !locked.isEmpty { c.locked = locked }
        if commanderDefs.indices.contains(commander) {
            c.commander = commander
            if let cm = commanderDefs[commander].mod { m.stack(cm); led = true }
        }
        rd.active = m; rd.level = level; rd.twist = tw
        c.run = rd
        if level == 0 && tw == 0 && !led { return c }

        let hp = m.hordeHP ?? 1, bite = m.bite ?? 1, crowd = m.crowd ?? 1
        let rec = m.recruits ?? 1, gateRec = rec * (m.gates ?? 1)
        let price = m.barrelHP ?? 1, warn = m.warn ?? 1, loss = m.loss ?? 1

        func gate(_ g: GateDef) -> GateDef {
            var g = g
            guard g.reward == nil else { return g }
            if let a = g.add, a > 0 { g.add = max(1, Int((Float(a) * gateRec).rounded())) }
            if let x = g.max, x > 0 { g.max = max(1, Int((Float(x) * gateRec).rounded())) }
            if let x = g.mult, x > 1 { g.mult = ((1 + (x - 1) * gateRec) * 100).rounded() / 100 }
            if let p = g.perPoint { g.perPoint = p * price / max(0.1, gateRec) }
            return g
        }
        func reward(_ r: RewardDef?) -> RewardDef? {
            guard var r = r else { return nil }
            if let t = r.troops { r.troops = max(1, Int((Float(t) * rec).rounded())) }
            return r
        }
        func events(_ es: [StageEvent]) -> [StageEvent] {
            es.map { e in
                var e = e
                switch e.kind {
                case .gates: e.gates = e.gates.map { trimChoices($0, m.maxChoices).map(gate) }
                case .barrel:
                    if e.style != .bomb { e.hp = e.hp.map { max(1, ($0 * price).rounded()) } }
                    e.reward = reward(e.reward)
                case .horde:
                    e.hpScale = (e.hpScale ?? 1) * hp
                    e.biteScale = (e.biteScale ?? 1) * bite * (crowd == 1 ? 1 : 1 / crowd)
                    if crowd != 1, let n = e.count, n > 8 {
                        e.count = Int((Float(n) * crowd).rounded())
                        e.depth = e.depth.map { $0 * crowd }
                    }
                case .strike:
                    e.warn = (e.warn ?? 1.6) * warn
                    e.loss = min(1, (e.loss ?? 0.4) * loss)
                case .boss: e.hpScale = (e.hpScale ?? 1) * (m.bossHP ?? 1)
                case .obstacle: e.loss = e.loss.map { min(1, $0 * loss) }
                case .amp, .lesson: break
                }
                return e
            }
        }

        let rules = m.rules ?? []
        func on(_ r: Rule) -> Bool { rules.contains(r) }
        if on(.enrage) { c.director?.enrage = (director?.enrage ?? 1) * 0.7 }
        if on(.brittle) { for i in (c.supports ?? []).indices { c.supports![i].regen = (c.supports![i].regen ?? 0.05) * 0.5 } }
        if on(.sliders) && m.drift == nil { m.drift = 1.1; c.run?.active = m }
        if on(.stampede) && m.rolling == nil { m.rolling = 3; c.run?.active = m }
        for i in c.stages.indices where c.stages[i].route != nil {
            if on(.champions) || on(.bossRush) { c.stages[i].plan?.champion = 1 }
            if on(.ambush) { let a = (c.stages[i].plan?.ambush ?? 0) + 2; c.stages[i].plan?.ambush = a }
            if on(.noSpoils), (c.stages[i].route?.threat ?? 1) < 3 { c.stages[i].route?.spoils = nil }
            c.stages[i].events = events(c.stages[i].events)
            c.stages[i].variants = c.stages[i].variants?.map(events)
            if let k = m.maxChoices, let sp = c.stages[i].route?.spoils, sp.count > k { c.stages[i].route?.spoils = Array(sp.prefix(k)) }
        }
        if let ch = c.director?.chunks {
            for i in ch.indices { c.director?.chunks[i].events = events(ch[i].events) }
        }
        for i in c.enemies.indices { c.enemies[i].speed *= m.speed ?? 1 }
        for i in c.bosses.indices {
            var b = c.bosses[i]
            // Escorts scale with boss health, so only the extra bite is applied here.
            b.summonBite = (b.summonBite ?? 1) * (m.escortBite ?? 1)
            b.exposeAfter = b.exposeAfter.map { $0 * (m.expose ?? 1) }
            if on(.barrage) {
                var at = AttackDef(kind: .barrage, windup: 1.5, recover: 1.2)
                at.loss = 0.4; at.count = 3
                for p in b.phases.indices where p > 0 || b.phases.count == 1 { b.phases[p].attacks.append(at) }
            }
            for p in b.phases.indices {
                if on(.lastCall) { b.phases[p].speed *= 1.5 }
                for a in b.phases[p].attacks.indices {
                    var at = b.phases[p].attacks[a]
                    if at.kind == .slam || at.kind == .sweep || at.kind == .flood || at.kind == .rush || at.kind == .barrage || at.kind == .furnace {
                        at.windup = max(0.9, at.windup * warn)
                        at.recover *= m.recover ?? 1
                        at.loss = at.loss.map { min(1, $0 * loss) }
                    }
                    at.gates = at.gates?.map(gate)
                    at.reward = reward(at.reward)
                    b.phases[p].attacks[a] = at
                }
            }
            c.bosses[i] = b
        }
        if let k = m.maxAttachments { c.rules.maxAttachments = k }
        if let d = m.dodge {
            c.rules.dodgeBoost = 1 + (c.rules.dodgeBoost - 1) * d
            c.rules.dodgeBoostTime *= d
        }
        return c
    }

    private func trimChoices(_ gs: [GateDef], _ limit: Int?) -> [GateDef] {
        guard let k = limit, k > 0, gs.count > k, gs.allSatisfy({ $0.reward != nil && $0.sacrifice == nil }) else { return gs }
        let w = rules.roadHalfWidth * 2 / Float(k)
        return gs.prefix(k).enumerated().map { i, g in
            var g = g
            g.x = -rules.roadHalfWidth + w * (Float(i) + 0.5); g.width = w - 0.2
            return g
        }
    }
}

extension Simulation {
    static func layoutRNG(_ seed: UInt64, _ stage: Int, _ salt: UInt64) -> RNG {
        var r = RNG(seed: seed &* 0x9E37_79B9 &+ UInt64(stage) &* 0x85EB_CA6B &+ salt &* 0xC2B2_AE35)
        _ = r.next()
        return r
    }

    /// Which layout of a stage a run seed plays. 0 is the handcrafted one.
    public static func layout(of s: StageDef, index: Int, seed: UInt64) -> Int {
        guard seed != guidedSeed, s.layoutCount > 1 else { return 0 }
        var r = layoutRNG(seed, index, 1)
        return r.int(s.layoutCount)
    }

    public var threatLevel: Int { stage.route == nil ? 0 : (content.run?.level ?? 0) }
    public var twist: RunMod? {
        guard stage.route != nil, let t = content.run?.twist, t > 0, content.twists.indices.contains(t) else { return nil }
        return content.twists[t]
    }
    var threatScore: Float { 1 + Float(threatLevel) * (content.run?.threatScore ?? 0) + (isRun ? content.run?.active?.score ?? 0 : 0) }

    /// The routes offered at the fork: one safer route on the left and one elite route on the right.
    func forkOptions(_ all: [Int]) -> [Int] {
        if content.has(.oneWay) && all.count > 1 {
            var r = Simulation.layoutRNG(runSeed, stageIndex, 3)
            return [all[r.int(all.count)]]
        }
        let safe = all.filter { (content.stages[$0].route?.threat ?? 1) < 3 }
        let elite = all.filter { (content.stages[$0].route?.threat ?? 1) >= 3 }
        if content.has(.eliteOnly) && !elite.isEmpty {
            var r = Simulation.layoutRNG(runSeed, stageIndex, 3)
            return Array(r.shuffled(elite).prefix(2))
        }
        guard all.count > 2 else { return all }
        guard !safe.isEmpty, !elite.isEmpty else { return Array(all.prefix(2)) }
        if runSeed == guidedSeed { return [safe[0], elite[0]] }
        var r = Simulation.layoutRNG(runSeed, stageIndex, 2)
        let a = safe[r.int(safe.count)]
        // Where an act crosses two regions, each fork offers one of each.
        let other = elite.filter { content.stages[$0].region != content.stages[a].region }
        let pool = other.isEmpty ? elite : other
        return [a, pool[r.int(pool.count)]]
    }
}
