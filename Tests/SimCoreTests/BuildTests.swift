import XCTest
@testable import SimCore

final class BuildTests: XCTestCase {
    func content() throws -> Content {
        let root = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
        return try Content.load(from: root.appendingPathComponent("Content/content.json"))
    }

    /// An empty road with a fixed squad.
    func arena(_ n: Int = 20, attachments: [String] = [], perks: [String] = [], supports: [String] = []) throws -> Simulation {
        var c = try content()
        c.stages[0].events = [StageEvent(kind: .gates, at: 5000, gates: [GateDef(x: 0, width: 4, add: 1)])]
        var l = Loadout(count: n, weapon: 0)
        l.attachments = attachments.map { c.attachmentIndex($0)! }
        l.perks = perks.map { c.perkIndex($0)! }
        l.supports = supports.map { c.supportIndex($0)! }
        return Simulation(content: c, stage: 0, seed: 5, loadout: l)
    }

    func testContentHasFullBuildSet() throws {
        let c = try content()
        XCTAssertGreaterThanOrEqual(c.perkDefs.count, 40)
        XCTAssertGreaterThanOrEqual(c.supportDefs.count, 6)
        XCTAssertNotNil(c.run)
        XCTAssertGreaterThanOrEqual(c.operations.count, 3)
    }

    func testSoldiersDoNotOverlap() throws {
        let sim = try arena(10, supports: ["volt", "tank"])
        sim.addSoldiers(100)
        sim.targetX = 10
        for _ in 0..<90 { sim.step() }
        sim.removeSoldiers(sim.count - 12, cause: .horde, near: (sim.squadX, sim.squadZ + 5))
        sim.addSoldiers(6)
        for _ in 0..<120 { sim.step() }
        let s = sim.soldiers
        for i in s.indices {
            XCTAssertLessThanOrEqual(abs(s[i].x), sim.rules.roadHalfWidth)
            for j in s.indices where j > i {
                let d = ((s[i].x - s[j].x) * (s[i].x - s[j].x) + (s[i].z - s[j].z) * (s[i].z - s[j].z)).squareRoot()
                XCTAssertGreaterThan(d, sim.rules.bodySpacing * 0.8)
            }
            for u in sim.supports {
                let d = ((s[i].x - u.x) * (s[i].x - u.x) + (s[i].z - u.z) * (s[i].z - u.z)).squareRoot()
                XCTAssertGreaterThan(d, sim.content.supportDefs[u.def].radius + 0.3)
            }
        }
    }

    func testStraddlingSplitsFire() throws {
        let sim = try arena()
        sim.spawnBarrel(x: -1.5, z: 15, hp: 1000, style: .drum, radius: 1.1, reward: RewardDef(), drift: 0)
        sim.spawnBarrel(x: 1.5, z: 15, hp: 1000, style: .drum, radius: 1.1, reward: RewardDef(), drift: 0)
        let a = sim.fireShare(on: sim.barrels[0].id), b = sim.fireShare(on: sim.barrels[1].id)
        XCTAssertGreaterThan(a, 0.25); XCTAssertGreaterThan(b, 0.25)
        for _ in 0..<40 { sim.step() }
        XCTAssertLessThan(sim.barrels[0].hp, 1000); XCTAssertLessThan(sim.barrels[1].hp, 1000)
        sim.barrels.removeLast()
        sim.squadX = -1.5
        XCTAssertEqual(sim.fireShare(on: sim.barrels[0].id), 1)
    }

    func testChoiceRowGrantsOneItem() throws {
        let sim = try arena()
        sim.spawnGates([GateDef(x: -2.75, width: 5, reward: RewardDef(attachment: "cryo")),
                        GateDef(x: 2.75, width: 5, reward: RewardDef(perk: "*"))], z: 10, drift: 0)
        XCTAssertNotEqual(sim.gates[1].reward?.perk, "*")
        sim.targetX = -2
        for _ in 0..<200 { sim.step() }
        XCTAssertTrue(sim.hasAttachment(.cryo))
        XCTAssertTrue(sim.perks.isEmpty)
    }

    func testFourthAttachmentReplacesOldest() throws {
        let sim = try arena(attachments: ["cryo", "shock", "split"])
        sim.gain(RewardDef(attachment: "impact"))
        XCTAssertEqual(sim.attachments.count, 3)
        XCTAssertFalse(sim.hasAttachment(.cryo))
    }

    func testSacrificeAndCountermand() throws {
        let sim = try arena(40, perks: ["countermand", "bloodpact"])
        sim.spawnGates([GateDef(x: 0, width: 5, sacrifice: 0.5, reward: RewardDef(damage: 0.5))], z: 1, drift: 0)
        sim.takeGate(0)
        XCTAssertEqual(sim.count, 30)
        XCTAssertEqual(sim.damageMult, 1.5)
        sim.spawnGates([GateDef(x: 0, width: 5, add: -10)], z: 2, drift: 0)
        sim.takeGate(1)
        XCTAssertEqual(sim.count, 40)
        sim.spawnGates([GateDef(x: 0, width: 5, add: -10)], z: 3, drift: 0)
        sim.takeGate(2)
        XCTAssertEqual(sim.count, 30)
    }

    func testReactions() throws {
        let sim = try arena(attachments: ["cryo", "incendiary"])
        sim.spawnHorde(def: 0, n: 2, x: 0, z: 15, width: 2, depth: 1, hpScale: 100, active: true)
        sim.strike(0, 10, knock: 0, heavy: false, shock: false, squad: true)
        XCTAssertGreaterThan(sim.enemies[0].chill, 0)
        sim.strike(0, 10, knock: 0, heavy: true, shock: false, squad: false)
        XCTAssertEqual(sim.stats.reactions, 1)
        sim.strike(0, 10, knock: 0, heavy: false, shock: true, squad: false)
        XCTAssertEqual(sim.stats.reactions, 2)
        XCTAssertEqual(sim.synergy(RewardDef(support: "tank")), "SHATTER")
        XCTAssertEqual(sim.synergy(RewardDef(support: "volt")), "DETONATE")
    }

    func testTankSoaksBites() throws {
        let sim = try arena(40, supports: ["tank"])
        sim.supports[0].cooldown = 100
        sim.spawnHorde(def: 0, n: 1, x: 0, z: sim.supports[0].z + 1, width: 0.1, depth: 0.1, hpScale: 1000, active: true)
        let armor = sim.supports[0].armor
        sim.updateEnemies()
        XCTAssertLessThan(sim.supports[0].armor, armor)
        XCTAssertEqual(sim.count, 40)
    }

    func testHazardsLeaveAnEscape() throws {
        let sim = try arena(200, supports: ["volt", "tank"])
        for x: Float in [-3, -1, 0, 1, 3] {
            sim.hazards.removeAll()
            sim.addHazard(x: x, half: 2.75, hitAt: 100, loss: 0.5)
            let h = sim.hazards[0]
            let safe = [sim.steerMin, sim.steerMax].contains { abs($0 - h.x) >= h.halfWidth + sim.halfWidth - 0.4 }
            XCTAssertTrue(safe)
        }
    }

    func testRunCarriesBuildAcrossFork() throws {
        let c = try content()
        let first = c.stageIndex(c.run!.start)!
        let sim = Simulation(content: c, stage: first, seed: guidedSeed)
        sim.recordEvents = false
        let bot = Bot(skill: .expert, seed: 1)
        bot.route = 1
        while sim.outcome == .running && sim.tick < 60 * 300 { bot.update(sim); sim.step() }
        XCTAssertTrue(sim.continuesRun)
        XCTAssertFalse(sim.attachments.isEmpty); XCTAssertFalse(sim.perks.isEmpty)
        let next = try XCTUnwrap(sim.nextStage(seed: 3))
        XCTAssertEqual(next.stage.id, c.stages[first].route?.next?[1])
        XCTAssertEqual(next.count, sim.count)
        XCTAssertEqual(next.attachments, sim.attachments)
        XCTAssertEqual(next.perks, sim.perks)
        XCTAssertEqual(next.supports.map { $0.def }, sim.supports.map { $0.def })
        XCTAssertEqual(next.path, [first, next.stageIndex])
    }

    func runStages(_ c: Content) -> [Int] { c.stages.indices.filter { c.stages[$0].route != nil } }

    func testEveryLayoutEndsInABoss() throws {
        let c = try content()
        for i in runStages(c) {
            let s = c.stages[i]
            for seed in UInt64(1)...12 {
                let l = try XCTUnwrap(c.direct(stage: i, seed: seed), s.id)
                XCTAssertEqual(l.filter { $0.kind == .boss }.count, 1, s.id)
                // Boss Rush legs are only a short approach.
                XCTAssertGreaterThan(l.filter { $0.kind == .gates }.count, s.route?.mode == "rush" ? 1 : 3, s.id)
                XCTAssertEqual(l.first { $0.kind == .boss }?.boss, c.intel(stage: i, seed: seed)?.boss.map { c.bosses[$0].id })
            }
        }
    }

    func testSeedsVaryLayoutsAndForks() throws {
        let c = try content()
        let first = c.stageIndex(c.run!.start)!
        let all = c.stages[first].route!.next!.map { c.stageIndex($0)! }
        let guided = Simulation(content: c, stage: first, seed: guidedSeed)
        XCTAssertEqual(guided.layoutIndex, 0)
        XCTAssertEqual(guided.forkOptions(all), Array(all.prefix(2)))
        var layouts = Set<Float>(), routes = Set<Int>()
        for seed in UInt64(2)..<60 {
            let sim = Simulation(content: c, stage: first, seed: seed)
            layouts.insert(sim.stage.events.last!.at)
            let f = sim.forkOptions(all)
            XCTAssertEqual(f.count, 2)
            XCTAssertLessThan(c.stages[f[0]].route!.threat, 3)
            XCTAssertGreaterThanOrEqual(c.stages[f[1]].route!.threat, 3)
            routes.formUnion(f)
        }
        XCTAssertGreaterThan(layouts.count, 10)
        XCTAssertEqual(routes, Set(all))
    }

    func testRunSeedFixesLaterStages() throws {
        let c = try content()
        let first = c.stageIndex(c.run!.start)!
        let a = Simulation(content: c, stage: first, seed: 77)
        a.chosenRoute = c.stageIndex(c.stages[first].route!.next![0])
        a.outcome = .won
        let x = try XCTUnwrap(a.nextStage(seed: 5)), y = try XCTUnwrap(a.nextStage(seed: 900))
        XCTAssertEqual(x.runSeed, 77)
        XCTAssertEqual(x.stage.events.map { $0.at }, y.stage.events.map { $0.at })
        x.spawnGates([GateDef(x: 0, width: 4, reward: RewardDef(perk: "*"))], z: 50, drift: 0)
        y.spawnGates([GateDef(x: 0, width: 4, reward: RewardDef(perk: "*"))], z: 50, drift: 0)
        XCTAssertEqual(x.gates.last?.reward, y.gates.last?.reward)
    }

    func testThreatLevelsStack() throws {
        let c = try content()
        XCTAssertGreaterThanOrEqual(c.threatLevels.count, 10)
        let first = c.stageIndex(c.run!.start)!
        let hard = c.forRun(threat: c.threatLevels.count)
        func horde(_ c: Content) -> Float { c.director!.chunks.first { $0.role == "F" }!.events.first { $0.kind == .horde }!.hpScale! }
        XCTAssertGreaterThan(horde(hard), horde(c))
        XCTAssertEqual(hard.stages[0].events.first { $0.kind == .horde }?.hpScale, c.stages[0].events.first { $0.kind == .horde }?.hpScale)
        for e in hard.direct(stage: first, seed: 3)! where e.kind == .gates { XCTAssertLessThanOrEqual(e.gates!.count, 2) }
        let a = Simulation(content: c, stage: first, seed: 3), b = Simulation(content: hard, stage: first, seed: 3)
        XCTAssertEqual(b.threatLevel, c.threatLevels.count)
        XCTAssertGreaterThan(b.threatScore, a.threatScore)
        XCTAssertEqual(c.forRun(threat: 99).run?.level, c.threatLevels.count)
        try hard.validate()
    }

    func testTwistsAndDailySeed() throws {
        let c = try content()
        let first = c.stageIndex(c.run!.start)!
        XCTAssertEqual(c.twist(for: guidedSeed), 0)
        let k = try XCTUnwrap(c.twists.firstIndex { $0.maxAttachments == 4 })
        let sim = Simulation(content: c.forRun(twist: k), stage: first, seed: 3)
        for a in ["cryo", "shock", "split", "impact"] { sim.gain(RewardDef(attachment: a)) }
        XCTAssertEqual(sim.attachments.count, 4)
        XCTAssertEqual(sim.twist?.name, c.twists[k].name)
        for t in c.twists.indices { try c.forRun(threat: 5, twist: t).validate() }
        var seen = Set<UInt64>()
        for day in 20270101..<20270129 {
            let s = c.dailySeed(day)
            XCTAssertEqual(s, c.dailySeed(day))
            XCTAssertGreaterThan(c.twist(for: s), 0)
            seen.insert(s)
        }
        XCTAssertEqual(seen.count, 28)
    }

    func testNewPerks() throws {
        let sim = try arena(100, perks: ["scavenger", "vengeance", "medic"])
        sim.spawnBarrel(x: 0, z: 15, hp: 10, style: .drum, radius: 1.1, reward: RewardDef(troops: 0), drift: 0)
        sim.damageBarrel(0, 100)
        XCTAssertEqual(sim.count, 102)
        let base = sim.buildDamage
        sim.removeSoldiers(50, cause: .horde)
        XCTAssertGreaterThan(sim.buildDamage, base)
        sim.spawn(StageEvent(kind: .boss, at: 40, boss: "foreman"))
        sim.killBoss()
        XCTAssertEqual(sim.count, 72)
    }
}
