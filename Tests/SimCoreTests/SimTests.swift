import XCTest
@testable import SimCore

final class SimTests: XCTestCase {
    func content() throws -> Content {
        let root = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
        return try Content.load(from: root.appendingPathComponent("Content/content.json"))
    }

    func play(_ c: Content, stage: Int = 0, seed: UInt64 = 3, seconds: Int = 400, skill: BotSkill = .expert) -> Simulation {
        let sim = Simulation(content: c, stage: stage, seed: seed)
        sim.recordEvents = false
        let bot = Bot(skill: skill, seed: seed)
        while sim.outcome == .running && sim.tick < seconds * 60 { bot.update(sim); sim.step() }
        return sim
    }

    func testDeterminism() throws {
        let c = try content()
        let a = play(c, seconds: 40), b = play(c, seconds: 40)
        XCTAssertEqual(a.checksum, b.checksum)
        XCTAssertEqual(a.stats.timeline, b.stats.timeline)
    }

    func testGateMath() throws {
        let sim = Simulation(content: try content(), stage: 0)
        var g = sim.gates[0]
        g.mult = 0; g.value = 5
        XCTAssertEqual(g.apply(10), 15)
        g.value = -20
        XCTAssertEqual(g.apply(10), 0)
        g.mult = 2
        XCTAssertEqual(g.apply(10), 20)
    }

    func testShootingFlipsGate() throws {
        let sim = Simulation(content: try content(), stage: 0)
        sim.spawnGates([GateDef(x: 0, width: 4, add: -3, perPoint: 2, max: 4)], z: 20, drift: 0)
        let i = sim.gates.count - 1
        sim.damageGate(i, 8)
        XCTAssertEqual(sim.gates[i].value, 1)
        sim.damageGate(i, 1000)
        XCTAssertEqual(sim.gates[i].value, 4)
    }

    func testBodyCap() throws {
        let sim = Simulation(content: try content(), stage: 0)
        sim.addSoldiers(1000)
        XCTAssertEqual(sim.soldiers.count, sim.rules.maxBodies)
        let before = sim.dps
        sim.addSoldiers(500)
        XCTAssertGreaterThan(sim.dps, before)
    }

    func testLinkedBarrelsAreOneChoice() throws {
        let sim = Simulation(content: try content(), stage: 0)
        sim.barrels.removeAll()
        for (x, g) in [(-3, 1), (3, 1), (0, 2)] as [(Float, Int)] {
            sim.spawn(StageEvent(kind: .barrel, at: 20, x: x, hp: 10, reward: RewardDef(troops: 5), group: g))
        }
        let before = sim.count
        sim.damageBarrel(0, 100)
        XCTAssertEqual(sim.count, before + 5)
        XCTAssertEqual(sim.barrels.map { $0.alive }, [false, false, true])
    }

    func testExpertWinsFirstStageAndIdleLoses() throws {
        let c = try content()
        XCTAssertEqual(play(c).outcome, .won)
        XCTAssertEqual(play(c, skill: .idle).outcome, .lost)
    }
}
