import SwiftUI

/// One planned run: its seed and the modifiers that go with it.
struct RunPlan: Equatable {
    var seed: UInt64 = guidedSeed
    var threat = 0
    var twist = 0
    /// The calendar day as yyyymmdd for a daily run, otherwise 0.
    var day = 0
    var commander = 0

    static func today(_ now: Date = Date()) -> Int {
        let c = Calendar(identifier: .gregorian).dateComponents([.year, .month, .day], from: now)
        return (c.year ?? 2026) * 10000 + (c.month ?? 1) * 100 + (c.day ?? 1)
    }
}

/// Progress on the threat ladder, kept on the device.
extension GameModel {
    var maxThreat: Int { run?.threats?.count ?? 0 }
    /// The first runs follow the handcrafted road. Variety starts after a win or two losses.
    var guided: Bool { runsPlayed < 2 && !runWon }
    var runWon: Bool { runStart.map { best[$0] > 0 } ?? false }
    var ladderOpen: Bool { runWon && maxThreat > 0 }

    func loadLadder() {
        runsPlayed = d.integer(forKey: savePrefix + "runsPlayed")
        threatOpen = min(maxThreat, max(d.integer(forKey: savePrefix + "threatOpen"), runWon ? 1 : 0))
        threat = min(threatOpen, d.integer(forKey: savePrefix + "threat"))
        threatCleared = d.object(forKey: savePrefix + "threatCleared") as? Int ?? -1
    }

    func saveLadder() {
        guard !debugUnlock else { return }
        d.set(runsPlayed, forKey: savePrefix + "runsPlayed"); d.set(threatOpen, forKey: savePrefix + "threatOpen")
        d.set(threat, forKey: savePrefix + "threat"); d.set(threatCleared, forKey: savePrefix + "threatCleared")
    }

    /// Records a finished run. Returns the threat level it opened, if any.
    func finishRun(_ p: RunPlan, won: Bool, score: Int) -> Int? {
        runsPlayed += 1
        defer { saveLadder() }
        guard won else { return nil }
        if p.day > 0 {
            if score > dailyBest(p.day) && !debugUnlock { d.set(p.day, forKey: savePrefix + "dailyDay"); d.set(score, forKey: savePrefix + "dailyBest") }
            return nil
        }
        threatCleared = max(threatCleared, p.threat)
        let next = min(maxThreat, p.threat + 1)
        guard next > threatOpen else { return nil }
        threatOpen = next
        threat = next
        return next
    }

    func dailyBest(_ day: Int) -> Int { d.integer(forKey: savePrefix + "dailyDay") == day ? d.integer(forKey: savePrefix + "dailyBest") : 0 }
}

func levelHex(_ t: Int) -> Color { t == 0 ? .sky : (t <= 3 ? .amber : (t <= 6 ? Color(hex: 0xFF7A1A) : .danger)) }

/// Threat picker, daily toggle, and the twist waiting in the next run.
struct RunSetupView: View {
    @ObservedObject var m: GameModel
    var body: some View {
        let p = m.plan
        let levels = m.run?.threats ?? []
        let twists = m.run?.twists ?? []
        VStack(spacing: 8) {
            HStack(spacing: 8) {
                if p.day > 0 {
                    VStack(spacing: 1) {
                        Text("DAILY RUN · THREAT \(p.threat)").font(heavy(14)).foregroundStyle(levelHex(p.threat))
                        Text(m.dailyBest(p.day) > 0 ? "TODAY'S BEST \(m.dailyBest(p.day))" : "Same road for everyone today")
                            .font(.system(size: 11, weight: .semibold, design: .rounded)).foregroundStyle(.white.opacity(0.7))
                    }.frame(maxWidth: .infinity, minHeight: 40)
                } else {
                    step("chevron.left", "Lower threat", -1, on: p.threat > 0)
                    VStack(spacing: 1) {
                        HStack(spacing: 4) {
                            Image(systemName: "flame.fill").font(.system(size: 12, weight: .bold))
                            Text(p.threat == 0 ? "THREAT 0" : "THREAT \(p.threat) · \(levels[p.threat - 1].name.uppercased())").font(heavy(14))
                        }.foregroundStyle(levelHex(p.threat)).lineLimit(1).minimumScaleFactor(0.7)
                        Text(detail(p.threat, levels)).font(.system(size: 11, weight: .semibold, design: .rounded))
                            .foregroundStyle(.white.opacity(0.75)).multilineTextAlignment(.center).lineLimit(2).minimumScaleFactor(0.75).fixedSize(horizontal: false, vertical: true)
                    }.frame(maxWidth: .infinity, minHeight: 40)
                    .accessibilityElement(children: .combine)
                    step(p.threat == m.threatOpen && p.threat < m.maxThreat ? "lock.fill" : "chevron.right", "Raise threat", 1, on: p.threat < m.threatOpen)
                }
                Button { m.game?.toggleDaily() } label: {
                    VStack(spacing: 2) {
                        Image(systemName: "calendar").font(.system(size: 15, weight: .bold))
                        Text("DAILY").font(heavy(9))
                    }
                    .foregroundStyle(p.day > 0 ? Color.ink : .white)
                    .frame(width: 48, height: 40)
                    .background(Slant(k: 6).fill(p.day > 0 ? Color.gold : Color.white.opacity(0.12)))
                }.buttonStyle(.plain).accessibilityLabel(p.day > 0 ? "Leave daily run" : "Daily run")
            }
            if p.twist > 0 && twists.indices.contains(p.twist) {
                HStack(alignment: .top, spacing: 8) {
                    Image(systemName: "dice.fill").font(.system(size: 14, weight: .bold)).foregroundStyle(Color(hex: 0xC58BFF)).frame(width: 20)
                    (Text(twists[p.twist].name.uppercased() + "  ").font(heavy(11)).foregroundColor(Color(hex: 0xC58BFF))
                        + Text(twists[p.twist].desc).font(.system(size: 11.5, weight: .semibold, design: .rounded)).foregroundColor(.white.opacity(0.85)))
                        .fixedSize(horizontal: false, vertical: true)
                    Spacer(minLength: 0)
                }
            }
        }
        .padding(10)
        .background(Slant().fill(Color.ink.opacity(0.8)))
        .overlay(Slant().stroke(.white.opacity(0.15)))
    }

    func detail(_ t: Int, _ levels: [RunMod]) -> String {
        if t == 0 { return "Standard difficulty" }
        return levels[t - 1].desc
    }

    func step(_ icon: String, _ label: String, _ by: Int, on: Bool) -> some View {
        Button { m.game?.setThreat(m.threat + by) } label: {
            Image(systemName: icon).font(.system(size: 15, weight: .heavy)).foregroundStyle(.white.opacity(on ? 1 : 0.3))
                .frame(width: 34, height: 40).background(Slant(k: 6).fill(Color.white.opacity(on ? 0.14 : 0.05)))
        }.buttonStyle(.plain).disabled(!on).accessibilityLabel(label)
    }
}

/// The twist and threat rules in effect, for the pause screen.
struct RunModList: View {
    let mods: [RunMod]
    let hasTwist: Bool
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            ForEach(Array(mods.enumerated()), id: \.offset) { i, mod in
                let tw = hasTwist && i == 0
                HStack(alignment: .top, spacing: 10) {
                    Image(systemName: tw ? "dice.fill" : "flame.fill").font(.system(size: 13, weight: .bold))
                        .foregroundStyle(tw ? Color(hex: 0xC58BFF) : Color.danger).frame(width: 30)
                    (Text(mod.name.uppercased() + "  ").font(heavy(11)).foregroundColor(.white)
                        + Text(mod.desc).font(.system(size: 11.5, weight: .medium, design: .rounded)).foregroundColor(.white.opacity(0.7)))
                        .fixedSize(horizontal: false, vertical: true)
                    Spacer(minLength: 0)
                }
            }
        }
    }
}
