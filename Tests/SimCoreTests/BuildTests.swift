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
        XCTAssertGreaterThanOrEqual(c.perkDefs.count, 12)
        XCTAssertEqual(c.supportDefs.count, 2)
        XCTAssertNotNil(c.run)
        XCTAssertEqual(c.operations.count, 3)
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
        let sim = Simulation(content: c, stage: first, seed: 2)
        sim.recordEvents = false
        let bot = Bot(skill: .expert, seed: 2)
        bot.route = 1
        while sim.outcome == .running && sim.tick < 60 * 300 { bot.update(sim); sim.step() }
        XCTAssertTrue(sim.continuesRun)
        XCTAssertFalse(sim.attachments.isEmpty); XCTAssertFalse(sim.perks.isEmpty); XCTAssertFalse(sim.supports.isEmpty)
        let next = try XCTUnwrap(sim.nextStage(seed: 3))
        XCTAssertEqual(next.stage.id, c.stages[first].route?.next?[1])
        XCTAssertEqual(next.count, sim.count)
        XCTAssertEqual(next.attachments, sim.attachments)
        XCTAssertEqual(next.perks, sim.perks)
        XCTAssertEqual(next.supports.map { $0.def }, sim.supports.map { $0.def })
        XCTAssertEqual(next.path, [first, next.stageIndex])
    }
}
