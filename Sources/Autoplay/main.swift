import Foundation
import SimCore

// Headless balance harness.
//   autoplay [--content path] [--stage N] [--runs N] [--bots a,b] [--prefs a,b] [--trace] [--check]
//            [--run [--route 0|1] [--fav id,id] [--threat N] [--twist N] [--seed N] [--layouts]]

var args = Array(CommandLine.arguments.dropFirst())
func opt(_ name: String) -> String? {
    guard let i = args.firstIndex(of: name), i + 1 < args.count else { return nil }
    return args[i + 1]
}
let path = opt("--content") ?? "Content/content.json"
let runs = Int(opt("--runs") ?? "10") ?? 10
let trace = args.contains("--trace")
let check = args.contains("--check")
let skills = (opt("--bots") ?? "idle,random,novice,average,expert").split(separator: ",").compactMap { BotSkill(rawValue: String($0)) }
let prefs = (opt("--prefs") ?? "balanced").split(separator: ",").compactMap { BotPreference(rawValue: String($0)) }

let content: Content
do { content = try Content.load(from: URL(fileURLWithPath: path)) } catch {
    FileHandle.standardError.write("failed to load \(path): \(error)\n".data(using: .utf8)!)
    exit(2)
}
let stages: [Int] = opt("--stage").flatMap { Int($0) }.map { [$0 - 1] } ?? content.operations

func describe(_ r: RewardDef) -> String {
    r.weapon ?? r.attachment ?? r.perk ?? r.support ?? (r.blast != nil ? "bomb" : r.troops.map { "+\($0)" } ?? "boost")
}

func run(_ stage: Int, _ skill: BotSkill, _ pref: BotPreference, _ seed: UInt64, trace: Bool = false, sim given: Simulation? = nil) -> Simulation {
    let sim = given ?? Simulation(content: content, stage: stage, seed: seed)
    sim.recordEvents = trace
    let bot = Bot(skill: skill, preference: pref, seed: seed)
    bot.route = opt("--route").flatMap { Int($0) }
    bot.favorites = (opt("--fav") ?? "").split(separator: ",").map(String.init)
    let limit = content.rules.tickRate * 600
    while sim.outcome == .running && sim.tick < limit {
        bot.update(sim)
        sim.step()
        if trace {
            for e in sim.events {
                let t = String(format: "%6.1fs z=%5.0f n=%4d dps=%6.0f", sim.time, sim.squadZ, sim.count, sim.dps)
                switch e {
                case let .gateTaken(g, d): print(t, "gate", g.reward.map(describe) ?? (g.mult > 0 ? "x\(g.mult)" : "\(g.value)"), "delta", d)
                case let .barrelBroken(b): print(t, "barrel", Int(b.maxHP), describe(b.reward))
                case .closeDodge: print(t, "dodge")
                case let .strikeWarning(x): print(t, "strike warning", x)
                case let .strike(x, _, hw): print(t, "strike", x, "half", hw, "lost", sim.stats.lostToStrikes)
                case .bossExposed: print(t, "exposed")
                case let .routeChosen(r): print(t, "route", content.stages[r].id)
                case let .barrelCrash(b): print(t, "CRASH", Int(b.maxHP), "left", Int(b.hp), b.style.rawValue, "x", b.x, "sq", sim.squadX)
                case .bossArrived: print(t, "BOSS")
                case .armBroken: print(t, "arm broken")
                case let .bossPhase(p): print(t, "phase", p)
                default: break
                }
            }
            sim.events.removeAll()
            if sim.tick % 120 == 0 { print(String(format: "%6.1fs z=%5.0f n=%4d dps=%6.0f  enemies=%d hordeLoss=%d", sim.time, sim.squadZ, sim.count, sim.dps, sim.enemies.filter { $0.z - sim.squadZ < 30 }.count, sim.stats.lostToHorde)) }
        }
    }
    return sim
}

func pad(_ s: String, _ n: Int) -> String { s.count >= n ? s + " " : s + String(repeating: " ", count: n - s.count) }
func f(_ v: Double) -> String { String(format: "%.0f", v) }

var failed = false
let start = Date()
var simSeconds = 0.0
let threat = Int(opt("--threat") ?? "0") ?? 0
let forcedTwist = opt("--twist").flatMap { Int($0) }
let seedBase = UInt64(opt("--seed") ?? "2") ?? 2
var runCache: [Int: Content] = [:]
func runContent(_ seed: UInt64) -> Content {
    let t = forcedTwist ?? content.twist(for: seed)
    if let c = runCache[t] { return c }
    let c = content.forRun(threat: threat, twist: t)
    runCache[t] = c
    return c
}

if args.contains("--run"), let rd = content.run, let first = content.stageIndex(rd.start) {
    print("\n== Run: \(rd.name), threat \(threat) ==")
    print(pad("bot", 18) + ["win%", "clear", "time", "left", "n@2", "n@3", "dps@2", "dps@3", "fight", "maxF", "react", "dodge", "-horde", "-strk", "-boss", "score"].map { pad($0, 7) }.joined())
    var picks: [String: (Int, Int)] = [:]
    var layouts: [String: (Int, Int)] = [:]
    for skill in skills {
        for pref in (skill == .idle || skill == .random ? [.balanced] : prefs) {
            let n = skill == .idle ? min(runs, 3) : runs
            var acc = [Double](repeating: 0, count: 16)
            var fights = 0.0, maxF = 0.0, at2 = 0.0, at3 = 0.0
            for r in 0..<n {
                let seed = seedBase &+ UInt64(r)
                var sim = run(first, skill, pref, seed, trace: trace && r == 0, sim: Simulation(content: runContent(seed), stage: first, seed: seed))
                var cleared = 0, fight = 0.0
                while true {
                    if args.contains("--layouts") {
                        let k = "\(sim.stage.id)#\(sim.layoutIndex)"
                        let o = layouts[k] ?? (0, 0); layouts[k] = (o.0 + 1, o.1 + (sim.outcome == .won ? 1 : 0))
                    }
                    simSeconds += Double(sim.time); acc[2] += Double(sim.time)
                    if sim.stats.bossSeconds > 0 { fight += Double(sim.stats.bossSeconds); fights += 1; maxF = max(maxF, Double(sim.stats.bossSeconds)) }
                    if sim.outcome == .won { cleared += 1 }
                    guard let next = sim.nextStage(seed: seed &+ UInt64(cleared) &* 1000) else { break }
                    if cleared == 1 { acc[4] += Double(next.count); acc[6] += Double(next.dps); at2 += 1 }
                    if cleared == 2 { acc[5] += Double(next.count); acc[7] += Double(next.dps); at3 += 1 }
                    sim = run(next.stageIndex, skill, pref, seed &+ UInt64(cleared), trace: trace && r == 0, sim: next)
                }
                let won = sim.outcome == .won
                let s = sim.totalStats
                acc[0] += won ? 100 : 0; acc[1] += Double(cleared); acc[3] += Double(sim.count); acc[8] += fight
                acc[10] += Double(s.reactions); acc[11] += Double(s.dodges); acc[12] += Double(s.lostToHorde)
                acc[13] += Double(s.lostToStrikes); acc[14] += Double(s.lostToBoss); acc[15] += Double(sim.carriedScore + sim.score)
                var ids = sim.attachments.map { content.attachmentDefs[$0].id } + sim.perks.map { content.perkDefs[$0].id }
                    + sim.supports.map { content.supportDefs[$0.def].id } + sim.path.dropFirst().map { content.stages[$0].id }
                ids.append("~" + (sim.twist?.name ?? "none"))
                for i in ids { let o = picks[i] ?? (0, 0); picks[i] = (o.0 + 1, o.1 + (won ? 1 : 0)) }
            }
            let row = acc.enumerated().map { i, v -> String in
                switch i {
                case 1: return pad(String(format: "%.1f", v / Double(n)), 7)
                case 4, 6: return pad(f(v / max(1, at2)), 7)
                case 5, 7: return pad(f(v / max(1, at3)), 7)
                case 8: return pad(f(v / max(1, fights)), 7)
                case 9: return pad(f(maxF), 7)
                default: return pad(f(v / Double(n)), 7)
                }
            }
            print(pad(prefs.count > 1 ? "\(skill.rawValue)/\(pref.rawValue)" : skill.rawValue, 18) + row.joined())
            if check {
                if skill == .expert && acc[0] / Double(n) < 80 { print("FAIL: expert run win rate below 80%"); failed = true }
                if skill == .idle && acc[0] > 0 { print("FAIL: idle bot wins"); failed = true }
            }
        }
    }
    print("\npicks (taken, win%):")
    for (k, v) in picks.sorted(by: { $0.key < $1.key }) + layouts.sorted(by: { $0.key < $1.key }) { print("  " + pad(k, 16) + pad("\(v.0)", 6) + "\(v.1 * 100 / v.0)%") }
}

for st in (args.contains("--run") ? [] : stages) {
    print("\n== Stage \(st + 1): \(content.stages[st].name) (\(Int(content.stages[st].length)) m) ==")
    print(pad("bot", 18) + ["win%", "time", "left", "peak", "@boss", "fight", "maxF", "dodge", "miss", "-horde", "-brl", "-gate", "-boss", "score", "-strk"].map { pad($0, 7) }.joined())
    for skill in skills {
        for pref in (skill == .idle || skill == .random ? [.balanced] : prefs) {
            let n = skill == .idle ? min(runs, 3) : runs
            var acc = [Double](repeating: 0, count: 15)
            var wins = 0.0, maxF = 0.0
            for r in 0..<n {
                let sim = run(st, skill, pref, UInt64(r + 1), trace: trace && r == 0)
                let s = sim.stats
                simSeconds += Double(sim.time)
                let row: [Double] = [sim.outcome == .won ? 100 : 0, Double(sim.time), Double(sim.count), Double(s.peak),
                                     Double(s.squadAtBoss), Double(s.bossSeconds), 0, Double(s.dodges),
                                     Double(s.barrelsMissed), Double(s.lostToHorde), Double(s.lostToBarrels),
                                     Double(s.lostToGates), Double(s.lostToBoss), Double(sim.score), Double(s.lostToStrikes)]
                for i in row.indices { acc[i] += row[i] / Double(n) }
                if s.bossSeconds > 0 { wins += 1; maxF = max(maxF, Double(s.bossSeconds)) }
            }
            // Fight length is averaged over the fights that were won.
            acc[5] = acc[5] * Double(n) / max(1, wins); acc[6] = maxF
            print(pad(prefs.count > 1 ? "\(skill.rawValue)/\(pref.rawValue)" : skill.rawValue, 18) + acc.map { pad(f($0), 7) }.joined())
            if check {
                if skill == .expert && acc[0] < 90 { print("FAIL: expert win rate below 90%"); failed = true }
                if skill == .idle && acc[0] > 0 { print("FAIL: idle bot wins"); failed = true }
            }
        }
    }
}
let wall = Date().timeIntervalSince(start)
print(String(format: "\nSimulated %.0f s in %.1f s (%.0fx realtime)", simSeconds, wall, simSeconds / max(wall, 0.001)))
exit(failed ? 1 : 0)
