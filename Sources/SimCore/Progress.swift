import Foundation

/// Where a stage began, enough to rebuild it.
public struct StageOrigin: Codable {
    public var stage: Int
    public var seed: UInt64
    public var loadout: Loadout?
    public var x: Float?
}

/// A suspended stage: its starting point and every steering input since.
public struct SavedStage: Codable {
    public var origin: StageOrigin
    public var stageID: String
    /// Pairs of tick and the bit pattern of the new steering target.
    public var tape: [UInt32]
    public var tick: Int
    public var checksum: UInt64
}

extension Simulation {
    func record() {
        let bits = targetX.bitPattern
        if tape.isEmpty || tape[tape.count - 1] != bits { tape.append(UInt32(tick)); tape.append(bits) }
    }

    public func suspend() -> SavedStage {
        SavedStage(origin: origin, stageID: stage.id, tape: tape, tick: tick, checksum: checksum)
    }

    /// Rebuilds a suspended stage by replaying it. If the replay drifts, as after a content
    /// update, the stage restarts from its beginning.
    public static func resume(_ s: SavedStage, content: Content) -> Simulation? {
        guard content.stages.indices.contains(s.origin.stage), content.stages[s.origin.stage].id == s.stageID else { return nil }
        if let l = s.origin.loadout {
            guard content.weapons.indices.contains(l.weapon), l.attachments.allSatisfy({ content.attachmentDefs.indices.contains($0) }),
                  l.perks.allSatisfy({ content.perkDefs.indices.contains($0) }), l.supports.allSatisfy({ content.supportDefs.indices.contains($0) }),
                  l.path.allSatisfy({ content.stages.indices.contains($0) }) else { return nil }
        }
        func fresh() -> Simulation {
            let sim = Simulation(content: content, stage: s.origin.stage, seed: s.origin.seed, loadout: s.origin.loadout)
            if let x = s.origin.x { sim.origin.x = x; sim.squadX = x; sim.targetX = x; sim.placeFormation() }
            sim.recordTape = true
            return sim
        }
        let sim = fresh()
        sim.recordEvents = false
        var k = 0
        while sim.tick < s.tick && sim.outcome == .running {
            if k + 1 < s.tape.count && Int(s.tape[k]) == sim.tick { sim.targetX = Float(bitPattern: s.tape[k + 1]); k += 2 }
            sim.step()
        }
        sim.recordEvents = true
        sim.events.removeAll()
        return sim.checksum == s.checksum && sim.outcome == .running ? sim : fresh()
    }
}

/// Feats earned and the counters behind them.
public struct FeatBook: Codable, Equatable {
    public var earned: [String] = []
    public var totals: [String: Int] = [:]
    public init() {}

    static let peaks: Set<String> = ["streak", "depth", "endlessDepth", "rushDepth", "threatWon", "mutatorsWon", "peak", "perksHeld", "score", "opStars", "opsCleared", "commandersWon"]
    static func isPeak(_ k: String) -> Bool { peaks.contains(k) }

    public func has(_ id: String) -> Bool { earned.contains(id) }

    /// Items still locked.
    public func locked(_ c: Content) -> [String] {
        c.featDefs.filter { !earned.contains($0.id) }.flatMap { $0.unlocks ?? [] }
    }

    public func progress(_ f: FeatDef, live: [String: Int] = [:]) -> Int {
        let l = live[f.stat] ?? 0
        let v = f.total == true ? (FeatBook.isPeak(f.stat) ? max(totals[f.stat] ?? 0, l) : (totals[f.stat] ?? 0) + l) : max(l, 0)
        return min(f.goal, v)
    }

    /// Awards every feat these counters satisfy and returns the new ones.
    public mutating func check(_ c: Content, live: [String: Int]) -> [FeatDef] {
        var out: [FeatDef] = []
        for f in c.featDefs where !earned.contains(f.id) && progress(f, live: live) >= f.goal {
            earned.append(f.id); out.append(f)
        }
        return out
    }

    /// Folds a finished run into the lifetime totals.
    public mutating func bank(_ live: [String: Int]) {
        for (k, v) in live { totals[k] = FeatBook.isPeak(k) ? max(totals[k] ?? 0, v) : (totals[k] ?? 0) + v }
    }
}

extension Simulation {
    /// Every counter a feat or goal can read.
    public var featStats: [String: Int] {
        let t = totalStats
        var m = t.tally
        m["kills"] = t.kills; m["barrels"] = t.barrels; m["dodges"] = t.dodges; m["peak"] = t.peak
        m["reactions"] = t.reactions; m["elites"] = t.eliteKills; m["absorbed"] = t.absorbed
        m["perksHeld"] = perks.count
        m["lost"] = t.losses.filter { $0.key != .sacrifice }.values.reduce(0, +)
        m["roadLost"] = (t.losses[.road] ?? 0) + (t.losses[.fire] ?? 0) + (t.losses[.spikes] ?? 0)
        m["bossLost"] = t.lostToBoss
        m["missed"] = t.barrelsMissed
        m["seconds"] = Int(t.log.reduce(0) { $0 + $1.seconds })
        m["survivors"] = count
        m["score"] = carriedScore + score
        return m
    }

    public func met(_ g: GoalDef) -> Bool {
        let v = featStats[g.stat] ?? 0
        return g.atMost == true ? v <= g.goal : v >= g.goal
    }

    /// Stars for an operation: one for clearing, one for par, one for its goal.
    public var stars: Int {
        guard outcome == .won else { return 0 }
        var s = 1
        if score >= stage.par { s += 1 }
        if let g = stage.op?.goal { if met(g) { s += 1 } } else if Float(score) >= Float(stage.par) * 1.25 { s += 1 }
        return s
    }
}
