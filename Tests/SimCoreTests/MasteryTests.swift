import XCTest
@testable import SimCore

final class MasteryTests: XCTestCase {
    func content() throws -> Content { try BuildTests().content() }
    func play(_ sim: Simulation, _ bot: Bot, seconds: Float = 400) {
        let end = sim.tick + Int(seconds * 60)
        while sim.outcome == .running && sim.tick < end { bot.update(sim); sim.step() }
    }
    func roundTrip(_ s: SavedStage) throws -> SavedStage {
        try JSONDecoder().decode(SavedStage.self, from: JSONEncoder().encode(s))
    }

    func testContentIsComplete() throws {
        let c = try content()
        XCTAssertGreaterThanOrEqual(c.operations.count, 20)
        XCTAssertGreaterThanOrEqual(c.threatLevels.count, 20)
        XCTAssertGreaterThanOrEqual(c.mutators.count, 20)
        for i in c.operations {
            let op = try XCTUnwrap(c.stages[i].op, c.stages[i].id)
            XCTAssertNotNil(op.goal, c.stages[i].id)
            XCTAssertNotNil(c.region(op.chapter), op.chapter)
            if let k = op.commander { XCTAssertNotNil(c.commanderIndex(k), k) }
        }
        XCTAssertEqual(Set(c.featDefs.map(\.id)).count, c.featDefs.count)
        XCTAssertEqual(Set(c.lockable).count, c.lockable.count)
        for u in c.lockable { XCTAssertNotNil(c.unlockName(u), u) }
        for m in c.modeDefs {
            let s = try XCTUnwrap(c.stageIndex(m.start), m.id)
            XCTAssertEqual(c.stages[s].route?.mode, m.id)
        }
    }

    func testFeatsUnlockItems() throws {
        let c = try content()
        var book = FeatBook()
        let total = try XCTUnwrap(c.featDefs.first { $0.stat == "barrels" && $0.total == true })
        let once = try XCTUnwrap(c.featDefs.first { $0.stat == "dodges" && $0.total != true })
        let item = try XCTUnwrap(total.unlocks?.first)
        XCTAssertTrue(book.locked(c).contains(item))

        // A one-outing feat ignores earlier outings; a lifetime feat adds them up.
        book.bank(["barrels": total.goal - 1, "dodges": once.goal - 1])
        XCTAssertTrue(book.check(c, live: ["dodges": 1]).isEmpty)
        XCTAssertEqual(book.check(c, live: ["barrels": 1, "dodges": once.goal]).map(\.id).sorted(), [total.id, once.id].sorted())
        XCTAssertTrue(book.check(c, live: ["barrels": 1]).isEmpty)
        XCTAssertFalse(book.locked(c).contains(item))

        book.bank(["depth": 4]); book.bank(["depth": 2])
        XCTAssertEqual(book.totals["depth"], 4)
    }

    func testLockedItemsStayOutOfRuns() throws {
        let c = try content()
        let rc = c.forRun(locked: c.lockable)
        for seed in UInt64(2)..<20 {
            let d = try XCTUnwrap(rc.draw(seed: seed))
            XCTAssertFalse(d.arsenal.isEmpty)
            for w in d.arsenal { XCTAssertFalse(rc.isLocked("weapon", w), w) }
            // Only the parts of a prototype in this run's arsenal get past a lock.
            let parts = Set(c.weapons.compactMap { $0.proto }.filter { d.arsenal.contains($0.base) }.map(\.perk))
            for p in d.perks.subtracting(parts) { XCTAssertFalse(rc.isLocked("perk", p), p) }
        }
    }

    func testSuspendAndResume() throws {
        let c = try content()
        let rc = c.forRun(threat: 3, twist: 2, commander: 1, mutators: ["fog", "ambush"], locked: c.lockable)
        let sim = Simulation(content: rc, stage: try XCTUnwrap(rc.runStart), seed: 11)
        sim.recordTape = true
        sim.recordEvents = false
        let bot = Bot(skill: .expert, seed: 11)
        play(sim, bot, seconds: 40)
        let back = try XCTUnwrap(Simulation.resume(try roundTrip(sim.suspend()), content: rc))
        XCTAssertEqual(back.tick, sim.tick)
        XCTAssertEqual(back.checksum, sim.checksum)
        XCTAssertEqual(back.featStats, sim.featStats)
        // Both carry on identically.
        for _ in 0..<600 { bot.update(sim); back.targetX = sim.targetX; sim.step(); back.step() }
        XCTAssertEqual(back.checksum, sim.checksum)

        // A later stage resumes with the build it carried in.
        play(sim, bot)
        let next = try XCTUnwrap(sim.nextStage(seed: 12))
        next.recordTape = true
        next.recordEvents = false
        play(next, bot, seconds: 30)
        var saved = try roundTrip(next.suspend())
        let again = try XCTUnwrap(Simulation.resume(saved, content: rc))
        XCTAssertEqual(again.tick, next.tick)
        XCTAssertEqual(again.checksum, next.checksum)
        XCTAssertEqual(again.perks, next.perks)

        // A replay that no longer matches restarts the stage.
        saved.checksum &+= 1
        XCTAssertEqual(Simulation.resume(saved, content: rc)?.tick, 0)
        saved.stageID = "gone"
        XCTAssertNil(Simulation.resume(saved, content: rc))
    }

    func testOperationResumesAndEarnsStars() throws {
        let c = try content()
        let i = try XCTUnwrap(c.stageIndex("op-frost1"))
        let oc = c.forOperation(i)
        let sim = Simulation(content: oc, stage: i, seed: 1)
        sim.recordTape = true
        sim.recordEvents = false
        let bot = Bot(skill: .expert, seed: 1)
        play(sim, bot, seconds: 30)
        XCTAssertEqual(sim.stars, 0)
        XCTAssertEqual(Simulation.resume(try roundTrip(sim.suspend()), content: oc)?.tick, sim.tick)
        play(sim, bot)
        XCTAssertEqual(sim.outcome, .won)
        XCTAssertGreaterThanOrEqual(sim.stars, 1)
        XCTAssertGreaterThan(sim.featStats["evaded"] ?? 0, 0)
        XCTAssertEqual(sim.featStats["bosses"], 1)
    }

    func testModesAndMutators() throws {
        let c = try content()
        for m in c.modeDefs {
            let rc = c.forRun(mode: m.id)
            XCTAssertEqual(rc.runLength, m.length)
            let sim = Simulation(content: rc, stage: try XCTUnwrap(rc.runStart), seed: 5)
            sim.recordEvents = false
            play(sim, Bot(skill: .expert, seed: 5))
            XCTAssertTrue(sim.continuesRun, m.id)
            XCTAssertEqual(sim.featStats[m.id + "Depth"], 1)
            XCTAssertEqual(sim.nextStage(seed: 6)?.stage.route?.mode, m.id)
        }
        for m in c.mutators {
            let rc = c.forRun(mutators: [try XCTUnwrap(m.id)])
            for r in m.rules ?? [] { XCTAssertTrue(rc.has(r), m.name) }
            let sim = Simulation(content: rc, stage: try XCTUnwrap(rc.runStart), seed: 5)
            sim.recordEvents = false
            play(sim, Bot(skill: .average, seed: 5), seconds: 8)
        }
        let dark = c.forRun(mutators: ["fog"])
        XCTAssertGreaterThan(Simulation(content: dark, stage: try XCTUnwrap(dark.runStart), seed: 5).darkness, 0.5)
    }

    func testOnlyEndlessFollowsSquadStrength() throws {
        let c = try content()
        let rc = c.forRun(mode: "endless")
        let i = try XCTUnwrap(rc.stageIndex("end-10a"))
        let plan = try XCTUnwrap(rc.stages[i].plan)
        func leg(_ k: Float) -> Simulation {
            var l = Loadout(count: Int(plan.start * k), weapon: 0)
            l.damageMult = plan.power / 10 * k
            return Simulation(content: rc, stage: i, seed: 7, loadout: l)
        }
        let weak = try XCTUnwrap(leg(1).stage.plan), strong = try XCTUnwrap(leg(4).stage.plan)
        // Part of the lead is matched and part is kept.
        XCTAssertGreaterThan(strong.start, weak.start * 1.5)
        XCTAssertLessThan(strong.start, weak.start * 4)
        XCTAssertGreaterThan(strong.power, weak.power * 1.5)
        XCTAssertLessThan(strong.power, weak.power * 4)
        // Recruits stay at the authored size, so a lead does not compound.
        func recruits(_ s: Simulation) -> Int {
            s.stage.events.flatMap { $0.gates ?? [] }.reduce(0) { $0 + max(0, $1.max ?? $1.add ?? 0) }
        }
        XCTAssertEqual(Double(recruits(leg(4))), Double(recruits(leg(1))), accuracy: Double(recruits(leg(1))) * 0.25)
        for s in c.stages where s.route != nil && s.route?.mode == nil { XCTAssertNil(s.plan?.track, s.id) }
    }

    func testWeakPointHitsStaggerBosses() throws {
        let c = try content()
        let sim = Simulation(content: c.forRun(), stage: try XCTUnwrap(c.runStart), seed: 5)
        let def = try XCTUnwrap(c.bosses.first { $0.weakRadius != nil })
        sim.spawn(StageEvent(kind: .boss, at: 30, hpScale: 3, boss: def.id))
        var b = try XCTUnwrap(sim.boss)
        let body = sim.fierceHit(&b, def, dmg: 1, weak: false, squad: true)
        XCTAssertLessThan(body, 1)
        _ = sim.fierceHit(&b, def, dmg: b.maxHP * 0.5, weak: true, squad: true)
        XCTAssertGreaterThan(b.staggerUntil, sim.tick)
        XCTAssertEqual(sim.fierceHit(&b, def, dmg: 1, weak: false, squad: true), 1.5)
        XCTAssertEqual(sim.featStats["staggers"], 1)
    }
}
