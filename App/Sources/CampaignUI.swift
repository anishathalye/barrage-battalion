import SwiftUI

func hexOf(_ c: [Float]) -> UInt32 {
    guard c.count >= 3 else { return 0xFFFFFF }
    func b(_ v: Float) -> UInt32 { UInt32(max(0, min(1, v)) * 255) }
    return b(c[0]) << 16 | b(c[1]) << 8 | b(c[2])
}

func small(_ s: CGFloat = 12) -> Font { .system(size: s, weight: .semibold, design: .rounded) }

extension EnemyBehavior {
    var icon: String {
        switch self {
        case .shambler: return "figure.walk"
        case .sprinter: return "figure.run"
        case .bloater: return "burst.fill"
        case .riot: return "shield.fill"
        case .saboteur: return "wrench.and.screwdriver.fill"
        case .spitter: return "drop.fill"
        case .charger: return "arrow.down.to.line"
        case .screamer: return "megaphone.fill"
        }
    }
    var hex: UInt32 {
        switch self {
        case .riot: return 0x5C9DFF
        case .saboteur: return 0xFF4DD8
        case .spitter: return 0x8CFF3A
        case .charger: return 0xFF5A2A
        case .screamer: return 0xFFD83A
        case .bloater: return 0xFF9A3A
        default: return 0xB0B8C8
        }
    }
}

extension LossCause {
    var label: String {
        switch self {
        case .horde: return "Horde"
        case .barrel: return "Barrels"
        case .gate: return "Red gates"
        case .slam: return "Boss slams"
        case .crush: return "Boss crush"
        case .strike: return "Mortar fire"
        case .sacrifice: return "Sacrifices"
        case .spit: return "Spitter acid"
        case .charge: return "Chargers"
        case .spikes: return "Spikes"
        case .flood: return "Floods"
        case .toll: return "Contraband"
        }
    }
    var advice: String? {
        switch self {
        case .spit: return "Spitters wore you down. Step out of the marked lane, or hunt them with a long-range weapon."
        case .charge: return "Chargers flattened your squad. Sidestep once they mark a lane."
        case .spikes: return "Spike strips cut through your squad. Steer clear of them."
        case .flood: return "The Dredger's floods drowned your squad. Stay off the flooded half until the water drains."
        case .toll: return "Your contraband cost more than it gave. Take it only when your squad can pay."
        case .crush: return "The boss closed in and crushed you. Bring more firepower and aim for its weak point."
        default: return nil
        }
    }
}

extension DamageSource {
    var label: String {
        switch self {
        case .weapons: return "Gunfire"
        case .blasts: return "Blasts"
        case .reactions: return "Reactions"
        case .support: return "Support"
        case .perks: return "Perks"
        }
    }
    var color: Color {
        switch self {
        case .weapons: return .amber
        case .blasts: return Color(hex: 0xFF7A1A)
        case .reactions: return Color(hex: 0xC58BFF)
        case .support: return Color(hex: 0x3DF5E0)
        case .perks: return .lime
        }
    }
}

// MARK: Intel

struct IntelLine: Equatable, Identifiable {
    var id: String { name }
    var icon: String
    var name: String
    var desc: String = ""
    var hex: UInt32
}

struct Intel: Equatable {
    var boss: IntelLine?
    var foes: [IntelLine] = []
    var extras: [IntelLine] = []

    init?(_ c: Content, _ i: StageIntel?) {
        guard let i = i else { return nil }
        boss = i.boss.map { IntelLine(icon: "exclamationmark.shield.fill", name: c.bosses[$0].name, desc: c.bosses[$0].desc ?? "", hex: 0xFF4A3A) }
        foes = i.foes.map { let e = c.enemies[$0]; return IntelLine(icon: e.behavior.icon, name: e.name, desc: e.desc ?? "", hex: e.behavior.hex) }
        if i.cache { extras.append(IntelLine(icon: "person.badge.shield.checkmark.fill", name: "Support cache", hex: 0x3DF5E0)) }
        if i.contraband { extras.append(IntelLine(icon: "lock.rectangle.stack.fill", name: "Contraband", hex: 0xFF5C8A)) }
    }
}

struct IntelRow: View {
    let l: IntelLine
    var detail = true
    var body: some View {
        HStack(alignment: .top, spacing: 8) {
            Image(systemName: l.icon).font(.system(size: 13, weight: .bold)).foregroundStyle(Color(hex: l.hex)).frame(width: 22)
            VStack(alignment: .leading, spacing: 1) {
                Text(l.name.uppercased()).font(heavy(12)).foregroundStyle(Color(hex: l.hex))
                if detail && !l.desc.isEmpty {
                    Text(l.desc).font(.system(size: 11.5, weight: .medium, design: .rounded)).foregroundStyle(.white.opacity(0.75))
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            Spacer(minLength: 0)
        }
    }
}

struct IntelView: View {
    let i: Intel
    var detail = true
    var body: some View {
        VStack(alignment: .leading, spacing: 7) {
            ForEach(i.foes) { IntelRow(l: $0, detail: detail) }
            if let b = i.boss { IntelRow(l: b, detail: detail) }
            if !i.extras.isEmpty { HStack(spacing: 8) { ForEach(i.extras) { IntelRow(l: $0, detail: false) } } }
        }
    }
}

/// Compact intel inside a route card.
struct IntelBrief: View {
    let i: Intel
    var body: some View {
        VStack(alignment: .leading, spacing: 3) {
            ForEach((i.boss.map { [$0] } ?? []) + i.foes + i.extras) { l in
                HStack(spacing: 4) {
                    Image(systemName: l.icon).font(.system(size: 10, weight: .bold)).foregroundStyle(Color(hex: l.hex)).frame(width: 14)
                    Text(l.name).font(small(11)).foregroundStyle(.white.opacity(0.9)).lineLimit(1).minimumScaleFactor(0.75)
                }
            }
        }
    }
}

// MARK: Records

struct Medal: Identifiable {
    var id: String
    var name: String
    var desc: String
    var icon: String
    var test: (RunRecord) -> Bool

    static let all: [Medal] = [
        Medal(id: "desert", name: "Dusty Boots", desc: "Reach the second act.", icon: "sun.max.fill") { $0.act >= 2 },
        Medal(id: "stand", name: "Hold the Line", desc: "Reach the third act.", icon: "flag.fill") { $0.act >= 3 },
        Medal(id: "win", name: "Long Hauler", desc: "Win a run.", icon: "trophy.fill") { $0.won },
        Medal(id: "proto", name: "Test Pilot", desc: "Assemble a prototype weapon.", icon: "wand.and.stars") { $0.protos > 0 },
        Medal(id: "protowin", name: "Field Proven", desc: "Win a run holding a prototype.", icon: "checkmark.seal.fill") { $0.won && $0.holdingProto },
        Medal(id: "elite", name: "Thrill Seeker", desc: "Win after taking three elite routes.", icon: "flame.fill") { $0.won && $0.eliteRoutes >= 3 },
        Medal(id: "army", name: "Battalion", desc: "Field 900 soldiers at once.", icon: "person.3.fill") { $0.stats.peak >= 900 },
        Medal(id: "dodge", name: "Untouchable", desc: "Dodge 50 attacks in one run.", icon: "wind") { $0.stats.dodges >= 50 },
        Medal(id: "combo", name: "Chain Reaction", desc: "Set off 1,000 reactions in one run.", icon: "bolt.fill") { $0.stats.reactions >= 1000 },
        Medal(id: "hunter", name: "Big Game", desc: "Kill 50 elites in one run.", icon: "pawprint.fill") { $0.stats.eliteKills >= 50 },
        Medal(id: "contra", name: "Smuggler", desc: "Win holding two contraband perks.", icon: "lock.rectangle.stack.fill") { $0.won && $0.contraband >= 2 },
        Medal(id: "clean", name: "No Deals", desc: "Win without sacrificing a soldier.", icon: "hand.raised.fill") { $0.won && $0.stats.sacrificed == 0 },
        Medal(id: "grade", name: "Decorated", desc: "Win with an S grade.", icon: "star.circle.fill") { $0.won && $0.grade == "S" },
        Medal(id: "t4", name: "Hardened", desc: "Win at Threat 4 or higher.", icon: "shield.lefthalf.filled") { $0.won && $0.threat >= 4 },
        Medal(id: "t8", name: "Veteran", desc: "Win at Threat 8 or higher.", icon: "shield.fill") { $0.won && $0.threat >= 8 },
        Medal(id: "t12", name: "Legend", desc: "Win at Threat 12.", icon: "crown.fill") { $0.won && $0.threat >= 12 },
    ]
}

/// What one finished run contributes to the records.
struct RunRecord {
    var won: Bool
    var commander: Int
    var threat: Int
    var act: Int
    var grade: String
    var stats: Stats
    var protos = 0
    var holdingProto = false
    var eliteRoutes = 0
    var contraband = 0
    var found: [String] = []

    init(_ sim: Simulation) {
        let c = sim.content
        won = sim.outcome == .won
        commander = c.commander ?? 0
        threat = sim.threatLevel
        act = c.act(of: sim.stage.route?.depth ?? 0) + 1
        grade = sim.runGrade
        stats = sim.totalStats
        let used = Set(stats.weaponsTaken + [sim.weapon])
        protos = used.filter { c.weapons[$0].proto != nil }.count
        holdingProto = sim.weaponDef.proto != nil
        eliteRoutes = sim.path.filter { (c.stages[$0].route?.threat ?? 0) >= 3 }.count
        contraband = sim.perks.filter { c.perkDefs[$0].isContraband }.count
        found = used.map { "w." + c.weapons[$0].id } + sim.perks.map { "p." + c.perkDefs[$0].id } + sim.supports.map { "s." + c.supportDefs[$0.def].id }
        found += stats.log.filter { $0.won }.compactMap { $0.boss.map { "b." + c.bosses[$0].id } }
    }
}

extension GameModel {
    func commanderOpen(_ i: Int) -> Bool {
        guard commanders.indices.contains(i) else { return false }
        return debugUnlock || (commanders[i].unlockAct ?? 0) <= actReached
    }
    func cleared(_ i: Int) -> Int { records[commanders[i].id] ?? -1 }

    func loadRecords(_ c: Content) {
        commanders = c.commanderDefs
        actReached = d.integer(forKey: savePrefix + "act")
        commander = d.integer(forKey: savePrefix + "commander")
        if !commanderOpen(commander) { commander = 0 }
        for k in commanders { if let v = d.object(forKey: savePrefix + "cleared." + k.id) as? Int { records[k.id] = v } }
        medals = Set(d.stringArray(forKey: savePrefix + "medals") ?? [])
        found = Set(d.stringArray(forKey: savePrefix + "found") ?? [])
    }

    /// Files a finished run and returns what it earned.
    func file(_ r: RunRecord) -> [IntelLine] {
        var out: [IntelLine] = []
        let before = commanders.indices.filter { commanderOpen($0) }
        actReached = max(actReached, r.act)
        for i in commanders.indices where commanderOpen(i) && !before.contains(i) {
            out.append(IntelLine(icon: commanders[i].icon, name: "New commander: " + commanders[i].name, hex: hexOf(commanders[i].color)))
        }
        if r.won, commanders.indices.contains(r.commander) { records[commanders[r.commander].id] = max(cleared(r.commander), r.threat) }
        for m in Medal.all where !medals.contains(m.id) && m.test(r) {
            medals.insert(m.id)
            out.append(IntelLine(icon: m.icon, name: "Medal: " + m.name, hex: 0xFFC83A))
        }
        found.formUnion(r.found)
        guard !debugUnlock else { return out }
        d.set(actReached, forKey: savePrefix + "act")
        for (k, v) in records { d.set(v, forKey: savePrefix + "cleared." + k) }
        d.set(Array(medals), forKey: savePrefix + "medals")
        d.set(Array(found), forKey: savePrefix + "found")
        return out
    }

    func seen(_ key: String) -> Bool { debugUnlock || found.contains(key) }
}

// MARK: Commander picker

struct CommanderPicker: View {
    @ObservedObject var m: GameModel
    var body: some View {
        let daily = m.plan.day > 0
        let shown = daily ? m.plan.commander : m.browsing ?? m.commander
        let c = m.commanders[shown]
        let col = Color(hex: hexOf(c.color))
        let open = daily || m.commanderOpen(shown)
        VStack(alignment: .leading, spacing: 7) {
            if !daily {
                HStack(spacing: 6) {
                    ForEach(m.commanders.indices, id: \.self) { i in
                        let k = m.commanders[i], kc = Color(hex: hexOf(k.color)), on = i == shown, ok = m.commanderOpen(i)
                        Button { m.game?.pickCommander(i) } label: {
                            ZStack(alignment: .topTrailing) {
                                Image(systemName: ok ? k.icon : "lock.fill").font(.system(size: 17, weight: .bold))
                                    .foregroundStyle(on && ok ? Color.ink : (ok ? kc : .white.opacity(0.4)))
                                    .frame(maxWidth: .infinity).frame(height: 36)
                                    .background(Slant(k: 6).fill(on ? (ok ? kc : .white.opacity(0.2)) : .white.opacity(0.08)))
                                if m.cleared(i) >= 0 {
                                    Text(m.cleared(i) > 0 ? "\(m.cleared(i))" : "✓").font(heavy(9)).foregroundStyle(Color.ink)
                                        .frame(width: 15, height: 15).background(Circle().fill(Color.gold)).offset(x: 2, y: -3)
                                }
                            }
                        }.buttonStyle(.plain).accessibilityLabel("Commander \(k.name)\(ok ? "" : ", locked")")
                    }
                }
            }
            HStack(spacing: 6) {
                if daily { Image(systemName: c.icon).font(.system(size: 13, weight: .bold)).foregroundStyle(col) }
                Text(c.name.uppercased()).font(heavy(15)).italic().foregroundStyle(col)
                Text(open ? c.desc : "Reach act \(c.unlockAct ?? 1) of a run to unlock.").font(small(11)).foregroundStyle(.white.opacity(0.7))
                    .lineLimit(1).minimumScaleFactor(0.75)
            }
            VStack(alignment: .leading, spacing: 2) {
                ForEach(c.rules, id: \.self) { r in
                    HStack(spacing: 5) {
                        Image(systemName: "chevron.right").font(.system(size: 8, weight: .black)).foregroundStyle(col)
                        Text(r).font(small(11.5)).foregroundStyle(.white.opacity(open ? 0.9 : 0.5)).lineLimit(1).minimumScaleFactor(0.8)
                    }
                }
            }
        }
        .padding(10).frame(maxWidth: .infinity, alignment: .leading)
        .background(Slant().fill(Color.ink.opacity(0.8)))
        .overlay(Slant().stroke(col.opacity(0.5)))
    }
}

// MARK: Field manual

struct ManualView: View {
    @ObservedObject var m: GameModel
    let c: Content
    @State private var tab = 0
    let tabs = ["MEDALS", "ARSENAL", "PERKS", "FOES"]

    var body: some View {
        ZStack {
            Color.ink.ignoresSafeArea()
            VStack(spacing: 12) {
                HStack {
                    Outlined(s: "FIELD MANUAL", size: 28)
                    Spacer()
                    IconButton(icon: "xmark", label: "Close") { m.game?.click(); m.showManual = false }
                }
                HStack(spacing: 6) {
                    ForEach(tabs.indices, id: \.self) { i in
                        Button { m.game?.click(); tab = i } label: {
                            Text(tabs[i]).font(heavy(12)).foregroundStyle(tab == i ? Color.ink : .white)
                                .frame(maxWidth: .infinity).frame(height: 32)
                                .background(Slant(k: 6).fill(tab == i ? Color.amber : .white.opacity(0.1)))
                        }.buttonStyle(.plain)
                    }
                }
                ScrollView {
                    VStack(alignment: .leading, spacing: 12) {
                        switch tab {
                        case 0: medals
                        case 1: arsenal
                        case 2: perks
                        default: foes
                        }
                    }.padding(.bottom, 20)
                }.id(tab)
            }.padding(.horizontal, 18).padding(.top, 8)
        }
    }

    func head(_ s: String) -> some View { Text(s).font(heavy(12)).tracking(2).foregroundStyle(.white.opacity(0.55)).padding(.top, 6) }
    func entry(_ icon: String, _ name: String, _ desc: String, _ hex: UInt32, on: Bool = true, tag: String? = nil) -> some View {
        HStack(alignment: .top, spacing: 10) {
            Image(systemName: icon).font(.system(size: 16, weight: .bold)).foregroundStyle(on ? Color(hex: hex) : .white.opacity(0.3))
                .frame(width: 34, height: 34).background(Slant(k: 6).fill(.white.opacity(0.07)))
            VStack(alignment: .leading, spacing: 2) {
                HStack(spacing: 6) {
                    Text(name.uppercased()).font(heavy(13)).foregroundStyle(.white.opacity(on ? 1 : 0.5))
                    if let t = tag { Text(t).font(heavy(9)).foregroundStyle(Color(hex: hex)) }
                }
                Text(desc).font(.system(size: 12, weight: .medium, design: .rounded)).foregroundStyle(.white.opacity(on ? 0.75 : 0.45))
                    .fixedSize(horizontal: false, vertical: true)
            }
            Spacer(minLength: 0)
        }
    }

    @ViewBuilder var medals: some View {
        head("COMMANDERS")
        ForEach(m.commanders.indices, id: \.self) { i in
            let k = m.commanders[i], best = m.cleared(i)
            entry(k.icon, k.name, !m.commanderOpen(i) ? "Reach act \(k.unlockAct ?? 1) to unlock." : best < 0 ? "No wins yet." : "Highest threat cleared: \(best) of \(m.maxThreat)",
                  hexOf(k.color), on: best >= 0)
        }
        head("MEDALS \(m.medals.count)/\(Medal.all.count)")
        ForEach(Medal.all) { md in entry(md.icon, md.name, md.desc, 0xFFC83A, on: m.medals.contains(md.id)) }
    }

    @ViewBuilder var arsenal: some View {
        head("WEAPONS")
        ForEach(c.weapons.filter { $0.proto == nil }, id: \.id) { w in entry(w.icon ?? "scope", w.name, w.desc ?? "", 0xFFC83A) }
        let protos = c.weapons.filter { $0.proto != nil }
        head("PROTOTYPES \(protos.filter { m.seen("w." + $0.id) }.count)/\(protos.count)")
        Text("Hold all three parts from act 2 onward to assemble one.").font(small()).foregroundStyle(.white.opacity(0.6))
        ForEach(protos, id: \.id) { w in
            let p = w.proto!
            let parts = [c.weaponIndex(p.base).map { c.weapons[$0].name }, c.attachmentIndex(p.attachment).map { c.attachmentDefs[$0].name },
                         c.perkIndex(p.perk).map { c.perkDefs[$0].name }].compactMap { $0 }.joined(separator: " + ")
            let on = m.seen("w." + w.id)
            entry(w.icon ?? "scope", on ? w.name : "Unknown prototype", on ? (w.desc ?? "") + "\n" + parts : parts, 0x3DFFC0, on: on)
        }
        head("SUPPORT UNITS")
        ForEach(c.supportDefs, id: \.id) { s in entry(s.icon, s.name, s.desc, 0x3DF5E0) }
    }

    @ViewBuilder var perks: some View {
        head("PERKS FOUND \(c.perkDefs.filter { m.seen("p." + $0.id) }.count)/\(c.perkDefs.count)")
        ForEach(c.perkDefs, id: \.id) { p in
            entry(p.icon, p.name, p.desc, p.isContraband ? 0xFF5C8A : 0xFFC83A, on: m.seen("p." + p.id), tag: p.isContraband ? "CONTRABAND" : nil)
        }
    }

    @ViewBuilder var foes: some View {
        head("ENEMIES")
        ForEach(c.enemies, id: \.id) { e in entry(e.behavior.icon, e.name, e.desc ?? "", e.behavior.hex) }
        entry("shield.checkered", "Armored elite", "Plates blunt most hits. Blasts and heavy rounds cut through.", 0xFFC83A)
        entry("circle.hexagongrid.fill", "Splitting elite", "Bursts into a pack of shamblers when killed.", 0xC8FF3A)
        head("BOSSES")
        ForEach(c.bosses, id: \.id) { b in entry("exclamationmark.shield.fill", b.name, b.desc ?? "", 0xFF4A3A, tag: m.seen("b." + b.id) ? "DEFEATED" : nil) }
    }
}

// MARK: Results breakdown

struct RunReport: View {
    let c: Content
    let s: Stats
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 10) {
                if let w = s.worst, w.lost > 0 {
                    head("COSTLIEST MOMENT")
                    Text("\(w.cause.label) took \(w.lost) soldiers at \(c.stages[w.stage].name)\(w.boss ? " during the boss fight" : ", \(Int(w.progress * 100))% in").")
                        .font(small(12.5)).foregroundStyle(.white.opacity(0.9)).fixedSize(horizontal: false, vertical: true)
                }
                let total = s.damage.reduce(0, +)
                if total > 0 {
                    head("DAMAGE")
                    GeometryReader { g in
                        HStack(spacing: 1) {
                            ForEach(DamageSource.allCases, id: \.rawValue) { d in
                                Rectangle().fill(d.color).frame(width: max(0, g.size.width * CGFloat(s.damage[d.rawValue] / total) - 1))
                            }
                        }
                    }.frame(height: 10).clipShape(Capsule())
                    LazyVGrid(columns: [GridItem(.flexible()), GridItem(.flexible())], spacing: 3) {
                        ForEach(DamageSource.allCases.filter { s.damage[$0.rawValue] / total >= 0.005 }, id: \.rawValue) { d in
                            HStack(spacing: 5) {
                                Circle().fill(d.color).frame(width: 8, height: 8)
                                Text(d.label).font(small(11.5)).foregroundStyle(.white.opacity(0.8))
                                Spacer(minLength: 0)
                                Text("\(Int((s.damage[d.rawValue] / total * 100).rounded()))%").font(heavy(11.5)).foregroundStyle(.white)
                            }
                        }
                    }
                }
                let losses = s.losses.sorted { $0.value > $1.value }.prefix(4)
                if let top = losses.first?.value {
                    head("LOSSES")
                    ForEach(Array(losses), id: \.key) { l in
                        HStack(spacing: 8) {
                            Text(l.key.label).font(small(11.5)).foregroundStyle(.white.opacity(0.8)).frame(width: 86, alignment: .leading)
                            GeometryReader { g in Capsule().fill(Color.danger.opacity(0.8)).frame(width: max(4, g.size.width * CGFloat(l.value) / CGFloat(top))) }.frame(height: 7)
                            Text("\(l.value)").font(heavy(11.5)).foregroundStyle(.white).frame(width: 40, alignment: .trailing)
                        }
                    }
                }
                head("ROUTE")
                ForEach(Array(s.log.enumerated()), id: \.offset) { _, l in
                    HStack(spacing: 6) {
                        Image(systemName: l.won ? "checkmark" : "xmark").font(.system(size: 10, weight: .black)).foregroundStyle(l.won ? Color.lime : .danger).frame(width: 14)
                        VStack(alignment: .leading, spacing: 0) {
                            Text(c.stages[l.stage].name.uppercased()).font(heavy(11.5)).foregroundStyle(.white)
                            if let b = l.boss { Text(c.bosses[b].name).font(small(10.5)).foregroundStyle(.white.opacity(0.55)) }
                        }
                        Spacer(minLength: 0)
                        Text("\(l.start) › \(l.end)").font(heavy(11.5)).foregroundStyle(Color.sky)
                        Text(String(format: "%d:%02d", Int(l.seconds) / 60, Int(l.seconds) % 60)).font(small(11)).foregroundStyle(.white.opacity(0.55)).frame(width: 32, alignment: .trailing)
                    }
                }
                HStack {
                    mini("\(s.dodges)", "DODGES"); mini("\(s.eliteKills)", "ELITES"); mini("\(s.barrels)", "BARRELS")
                    let t = Int(s.log.reduce(0) { $0 + $1.seconds })
                    mini(String(format: "%d:%02d", t / 60, t % 60), "TIME")
                }.padding(.top, 4)
            }
        }.frame(height: 360).scrollIndicatorsFlash(onAppear: true)
    }
    func head(_ t: String) -> some View { Text(t).font(heavy(10)).tracking(1.5).foregroundStyle(.white.opacity(0.5)) }
    func mini(_ v: String, _ l: String) -> some View {
        VStack(spacing: 1) { Text(v).font(heavy(15)).foregroundStyle(.white); Text(l).font(heavy(9)).foregroundStyle(.white.opacity(0.5)) }.frame(maxWidth: .infinity)
    }
}
