import Foundation
import SimCore

// Headless balance harness.
//   autoplay [--content path] [--stage N] [--runs N] [--bots a,b] [--prefs a,b] [--trace] [--check]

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
let stages: [Int] = opt("--stage").flatMap { Int($0) }.map { [$0 - 1] } ?? Array(content.stages.indices)

func run(_ stage: Int, _ skill: BotSkill, _ pref: BotPreference, _ seed: UInt64, trace: Bool = false) -> Simulation {
    let sim = Simulation(content: content, stage: stage, seed: seed)
    sim.recordEvents = trace
    let bot = Bot(skill: skill, preference: pref, seed: seed)
    let limit = content.rules.tickRate * 600
    while sim.outcome == .running && sim.tick < limit {
        bot.update(sim)
        sim.step()
        if trace {
            for e in sim.events {
                let t = String(format: "%6.1fs z=%5.0f n=%4d dps=%6.0f", sim.time, sim.squadZ, sim.count, sim.dps)
                switch e {
                case let .gateTaken(g, d): print(t, "gate", g.mult > 0 ? "x\(g.mult)" : "\(g.value)", "delta", d)
                case let .barrelBroken(b): print(t, "barrel", Int(b.maxHP), b.reward.weapon ?? (b.reward.blast != nil ? "bomb" : b.reward.troops.map { "+\($0)" } ?? "boost"))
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
for st in stages {
    print("\n== Stage \(st + 1): \(content.stages[st].name) (\(Int(content.stages[st].length)) m) ==")
    print(pad("bot", 18) + ["win%", "time", "left", "peak", "@boss", "fight", "kills", "brl", "miss", "-horde", "-brl", "-gate", "-boss", "score", "s/rwd"].map { pad($0, 7) }.joined())
    for skill in skills {
        for pref in (skill == .idle || skill == .random ? [.balanced] : prefs) {
            let n = skill == .idle ? min(runs, 3) : runs
            var acc = [Double](repeating: 0, count: 15)
            for r in 0..<n {
                let sim = run(st, skill, pref, UInt64(r + 1), trace: trace && r == 0)
                let s = sim.stats
                simSeconds += Double(sim.time)
                let row: [Double] = [sim.outcome == .won ? 100 : 0, Double(sim.time), Double(sim.count), Double(s.peak),
                                     Double(s.squadAtBoss), Double(s.bossSeconds), Double(s.kills), Double(s.barrels),
                                     Double(s.barrelsMissed), Double(s.lostToHorde), Double(s.lostToBarrels),
                                     Double(s.lostToGates), Double(s.lostToBoss), Double(sim.score), Double(sim.time) / Double(max(1, s.rewards))]
                for i in row.indices { acc[i] += row[i] / Double(n) }
            }
            print(pad(prefs.count > 1 ? "\(skill.rawValue)/\(pref.rawValue)" : skill.rawValue, 18) + acc.enumerated().map { pad($0.offset == 14 ? String(format: "%.1f", $0.element) : f($0.element), 7) }.joined())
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
