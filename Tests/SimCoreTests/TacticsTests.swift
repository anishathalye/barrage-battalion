import XCTest
@testable import SimCore

final class TacticsTests: XCTestCase {
    func content() throws -> Content { try BuildTests().content() }
    func arena(_ n: Int = 20, attachments: [String] = [], perks: [String] = [], supports: [String] = []) throws -> Simulation {
        try BuildTests().arena(n, attachments: attachments, perks: perks, supports: supports)
    }
    func run(_ sim: Simulation, _ seconds: Float) { for _ in 0..<Int(seconds * 60) where sim.outcome == .running { sim.step() } }
    func spawn(_ sim: Simulation, _ id: String, x: Float = 0, z: Float, hp: Float = 1000) {
        sim.spawnHorde(def: sim.content.enemyIndex(id)!, n: 1, x: x, z: z, width: 0.1, depth: 0.1, hpScale: hp, active: true)
    }
    func led(_ id: String, depth: Int = 0, count: Int? = nil) throws -> Simulation {
        let c = try content()
        let rc = c.forRun(commander: c.commanderIndex(id)!)
        let st = c.stages.firstIndex { $0.route?.depth == depth }!
        return Simulation(content: rc, stage: st, seed: 7, loadout: count.map { Loadout(count: $0, weapon: 0) })
    }

    func testRoster() throws {
        let c = try content()
        XCTAssertGreaterThanOrEqual(c.enemies.count, 8)
        XCTAssertGreaterThanOrEqual(c.bosses.count, 5)
        XCTAssertGreaterThanOrEqual(c.weapons.filter { $0.proto == nil }.count, 7)
        XCTAssertGreaterThanOrEqual(c.weapons.filter { $0.proto != nil }.count, 5)
        XCTAssertGreaterThanOrEqual(c.commanderDefs.count, 3)
        XCTAssertEqual(c.run?.length, 6)
        XCTAssertEqual(c.run?.acts?.count, 3)
        XCTAssertEqual(Set(c.stages.compactMap { $0.region }).count, 2)
        for w in c.weapons { if let p = w.proto {
            XCTAssertNotNil(c.weaponIndex(p.base)); XCTAssertNotNil(c.attachmentIndex(p.attachment)); XCTAssertNotNil(c.perkIndex(p.perk))
        } }
    }

    func testDrawKeepsPrototypesReachable() throws {
        let c = try content()
        var rosters = Set<String>()
        for seed in UInt64(2)..<40 {
            let d = try XCTUnwrap(c.draw(seed: seed))
            XCTAssertEqual(d.foes.count, c.director!.rosterSize)
            rosters.insert(d.foes.sorted().joined())
            for w in c.weapons { if let p = w.proto, d.arsenal.contains(p.base) { XCTAssertTrue(d.perks.contains(p.perk)) } }
            XCTAssertLessThanOrEqual(c.caches(seed: seed).count, c.director!.maxCaches)
        }
        XCTAssertGreaterThan(rosters.count, 5)
    }

    func testPrototypeFormsFromThreeParts() throws {
        let sim = try arena(attachments: ["split"])
        sim.grant(RewardDef(weapon: "tesla"), x: 0, z: 0)
        XCTAssertEqual(sim.weaponDef.id, "tesla")
        XCTAssertEqual(sim.protoParts?.parts, [true, true, false])
        XCTAssertEqual(sim.protoProgress(RewardDef(perk: "amplifier"))?.parts, 3)
        sim.gain(RewardDef(perk: "amplifier"))
        XCTAssertEqual(sim.weaponDef.id, "stormcaller")
        sim.grant(RewardDef(weapon: "rocket"), x: 0, z: 0)
        XCTAssertEqual(sim.weaponDef.id, "rocket")
    }

    func testPrototypesWaitForTheSecondAct() throws {
        let sim = try led("captain", depth: 1, count: 50)
        sim.grant(RewardDef(weapon: "tesla"), x: 0, z: 0); sim.gain(RewardDef(attachment: "split")); sim.gain(RewardDef(perk: "amplifier"))
        XCTAssertEqual(sim.weaponDef.id, "tesla")
    }

    func testCommanders() throws {
        XCTAssertEqual(try led("captain").perks.count, 1)
        XCTAssertEqual(try led("marshal").supports.count, 1)
        let r = try led("ranger", count: 90)
        XCTAssertEqual(r.headcount, 30)
        XCTAssertEqual(r.veterancy, 3)
        XCTAssertLessThanOrEqual(r.soldiers.count, 12)
        let q = try led("quartermaster", count: 10)
        q.barrels.removeAll()
        for x: Float in [-3, 3] { q.spawn(StageEvent(kind: .barrel, at: 20, x: x, hp: 10, reward: RewardDef(troops: 5), group: 1)) }
        q.damageBarrel(0, 100)
        XCTAssertEqual(q.barrels.map { $0.alive }, [false, true])
        for k in try content().commanderDefs.indices { try content().forRun(threat: 12, twist: 3, commander: k).validate() }
    }

    func testShieldAndArmor() throws {
        let sim = try arena()
        spawn(sim, "riot", z: 15)
        let w = sim.weaponDef, shield = sim.enemies[0].shield
        XCTAssertGreaterThan(shield, 0)
        XCTAssertLessThan(sim.shieldHit(0, 10, w, angle: 0), 10)
        XCTAssertLessThan(sim.enemies[0].shield, shield)
        XCTAssertEqual(sim.shieldHit(0, 10, w, angle: 0.5), 10)
        _ = sim.shieldHit(0, shield * 2, w, angle: 0)
        XCTAssertEqual(sim.enemies[0].shield, 0)
        XCTAssertEqual(sim.shieldHit(0, 10, w, angle: 0), 10)
        spawn(sim, "shambler", z: 20, hp: 1)
        sim.mutate(1, .armor)
        XCTAssertLessThan(sim.shieldHit(1, 10, w, angle: 0), 10)
    }

    func testSplitterAndScreamer() throws {
        let sim = try arena()
        spawn(sim, "screamer", z: 20)
        spawn(sim, "shambler", x: 1, z: 20)
        sim.updateEnemies()
        XCTAssertTrue(sim.enemies[1].hasted)
        sim.damageEnemy(0, 1e9, knock: 0)
        XCTAssertGreaterThan(sim.enemies[1].stun, 0)
        let s2 = try arena()
        spawn(s2, "shambler", z: 20, hp: 1)
        s2.mutate(0, .split)
        s2.damageEnemy(0, 1e9, knock: 0)
        s2.step()
        XCTAssertGreaterThan(s2.enemies.filter { $0.alive }.count, 3)
    }

    func testSaboteurDrainsGates() throws {
        let sim = try arena()
        sim.spawnGates([GateDef(x: 3, width: 4, add: 20)], z: 25, drift: 0)
        spawn(sim, "saboteur", x: 3, z: 28)
        run(sim, 2)
        XCTAssertLessThan(sim.gates[0].value, 20)
    }

    func testSpitterAndCharger() throws {
        let a = try arena(40)
        spawn(a, "spitter", z: 18)
        run(a, 5)
        XCTAssertGreaterThan(a.stats.losses[.spit] ?? 0, 0)
        let b = try arena(40)
        spawn(b, "charger", z: 18)
        run(b, 4)
        XCTAssertGreaterThan(b.stats.losses[.charge] ?? 0, 0)
        let c = try arena(10)
        spawn(c, "charger", z: 18)
        while c.hazards.isEmpty && c.tick < 200 { c.step() }
        c.targetX = c.hazards[0].x > 0 ? -5 : 5
        run(c, 3)
        XCTAssertEqual(c.stats.losses[.charge] ?? 0, 0)
        XCTAssertEqual(c.stats.dodges, 1)
    }

    func testObstacles() throws {
        var spikes = StageEvent(kind: .obstacle, at: 10)
        spikes.obstacle = .spikes; spikes.width = 6; spikes.loss = 0.5
        let a = try arena(40)
        a.spawnObstacle(spikes); run(a, 2)
        XCTAssertLessThan(a.count, 40)
        let b = try arena(40, supports: ["jeep"])
        b.spawnObstacle(spikes); run(b, 2)
        XCTAssertEqual(b.count, 40)
        var wreck = StageEvent(kind: .obstacle, at: 6)
        wreck.obstacle = .wreck; wreck.width = 2; wreck.depth = 30
        let c = try arena(10)
        c.targetX = -3; c.squadX = -3
        c.spawnObstacle(wreck); run(c, 1)
        c.targetX = 4; run(c, 1)
        XCTAssertLessThan(c.squadX, -1)
    }

    func testRulePerks() throws {
        let a = try arena(20, perks: ["twingate"])
        a.spawnGates([GateDef(x: 0, width: 5, add: 10)], z: 1, drift: 0); a.takeGate(0)
        XCTAssertEqual(a.count, 40)
        a.spawnGates([GateDef(x: 0, width: 5, add: 10)], z: 2, drift: 0); a.takeGate(1)
        XCTAssertEqual(a.count, 50)
        let b = try arena(100, perks: ["secondwind"])
        b.removeSoldiers(100, cause: .horde); b.step()
        XCTAssertEqual(b.outcome, .running)
        XCTAssertGreaterThan(b.count, 0)
        b.removeSoldiers(1000, cause: .horde); b.step()
        XCTAssertEqual(b.outcome, .lost)
        let c = try arena(100, perks: ["glass"])
        c.removeSoldiers(10, cause: .horde)
        XCTAssertLessThan(c.count, 90)
        let d = try arena(100)
        d.gain(RewardDef(perk: "overdraft"))
        XCTAssertEqual(d.count, 150)
    }

    func testContrabandOnlyFromItsOwnOffers() throws {
        let sim = try arena()
        for _ in 0..<10 {
            var t: [String] = []
            let bad = sim.content.perkIndex(sim.resolve(RewardDef(perk: "!"), taken: &t).perk!)!
            let good = sim.content.perkIndex(sim.resolve(RewardDef(perk: "*"), taken: &t).perk!)!
            XCTAssertTrue(sim.content.perkDefs[bad].isContraband)
            XCTAssertFalse(sim.content.perkDefs[good].isContraband)
        }
    }

    func testFallenTwinRevives() throws {
        let sim = try arena(5)
        sim.spawn(StageEvent(kind: .boss, at: 30, hpScale: 50, boss: "bruiser"))
        while !sim.inBossFight && sim.tick < 600 { sim.step() }
        let t = sim.boss!.twins
        XCTAssertEqual(t.count, 2)
        sim.damageBoss(t[0].hp + 1, x: t[0].x)
        XCTAssertTrue(sim.boss!.twins[0].down)
        sim.boss!.twins[0].reviveAt = sim.tick + 5
        run(sim, 0.5)
        XCTAssertFalse(sim.boss!.twins[0].down)
        for k in 0..<2 { sim.damageBoss(1e12, x: t[k].x) }
        XCTAssertEqual(sim.boss?.mode, .dead)
    }

    func testEveryWeaponAndBossRuns() throws {
        let c = try content()
        for w in c.weapons.indices {
            let sim = try arena(60, perks: ["airstrike"])
            sim.weapon = w
            sim.spawnHorde(def: 0, n: 40, x: 0, z: 14, width: 8, depth: 6, hpScale: 3, active: true)
            run(sim, 4)
            XCTAssertGreaterThan(sim.stats.kills, 0, c.weapons[w].id)
            XCTAssertGreaterThan(sim.stats.damage.reduce(0, +), 0, c.weapons[w].id)
        }
        for b in c.bosses {
            let sim = try arena(150)
            sim.spawn(StageEvent(kind: .boss, at: 30, hpScale: 3, boss: b.id))
            let bot = Bot(skill: .average, seed: 2)
            while sim.outcome == .running && sim.boss?.mode != .dead && sim.tick < 60 * 120 { bot.update(sim); sim.step() }
            XCTAssertEqual(sim.boss?.mode, .dead, b.id)
        }
    }

    func testHeadStartCarriesABuild() throws {
        let c = try content()
        XCTAssertNil(Bot.headStart(content: c, depth: 0, seed: 3))
        let l = try XCTUnwrap(Bot.headStart(content: c, depth: 2, seed: 3))
        XCTAssertGreaterThan(l.count, 10)
        XCTAssertEqual(l.runSeed, 3)
        XCTAssertEqual(l.score, 0)
    }

    func testStatsRecordLosses() throws {
        let sim = try arena(50)
        sim.removeSoldiers(20, cause: .spikes)
        XCTAssertEqual(sim.stats.losses[.spikes], 20)
        XCTAssertEqual(sim.stats.worst?.cause, .spikes)
        XCTAssertEqual(sim.stageLog.lost, 20)
    }
}
