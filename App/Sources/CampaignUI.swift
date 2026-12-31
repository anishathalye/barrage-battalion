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
        case .leaper: return "figure.jumprope"
        case .burrower: return "arrow.up.to.line"
        case .mender: return "cross.fill"
        case .carrier: return "shippingbox.and.arrow.backward.fill"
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
        case .leaper: return 0xFF6A8A
        case .burrower: return 0xD9A066
        case .mender: return 0x3DFFB0
        case .carrier: return 0xB48CFF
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
        case .toll: return "Tolls"
        case .road: return "Road hazards"
        case .fire: return "Fire"
        case .leap: return "Ambushes"
        }
    }
    var advice: String? {
        switch self {
        case .spit: return "Spitters wore you down. Step out of the marked lane, or hunt them with a long-range weapon."
        case .charge: return "Chargers flattened your squad. Sidestep once they mark a lane."
        case .spikes: return "Spike strips cut through your squad. Steer clear of them."
        case .flood: return "The Dredger's floods drowned your squad. Stay off the flooded half until the water drains."
        case .toll: return "Tolls and contraband cost more than they gave. Take them only when your squad can pay."
        case .road: return "Road hazards flattened your squad. Watch the lanes ahead and move early."
        case .fire: return "Fire burned through your squad. Stay out of burning lanes until the flames die."
        case .leap: return "Leapers and burrowers caught your squad. Leave the marked lane as soon as it appears."
        case .crush: return "The boss wore you down before it fell. Bring more firepower and keep hitting its weak point."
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
        boss = i.boss.map {
            i.champion ? IntelLine(icon: Icons.pick("rule_champion"), name: "Champion " + c.bosses[$0].name.replacingOccurrences(of: "The ", with: ""),
                                   desc: (c.bosses[$0].desc ?? "") + " Champions attack faster and bring an extra attack.", hex: 0xFFC83A)
                : IntelLine(icon: Icons.pick("ui_skull"), name: c.bosses[$0].name, desc: c.bosses[$0].desc ?? "", hex: 0xFF4A3A)
        }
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
            Glyph(l.icon, 13, .bold).foregroundStyle(Color(hex: l.hex)).frame(width: 22)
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
                    Glyph(l.icon, 10, .bold).foregroundStyle(Color(hex: l.hex)).frame(width: 14)
                    Text(l.name).font(small(11)).foregroundStyle(.white.opacity(0.9)).lineLimit(1).minimumScaleFactor(0.75)
                }
            }
        }
    }
}

// MARK: Records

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
    var standard = true

    init(_ sim: Simulation) {
        let c = sim.content
        won = sim.outcome == .won
        standard = c.mode == nil
        commander = c.commander ?? 0
        threat = sim.threatLevel
        act = standard ? c.act(of: sim.stage.route?.depth ?? 0) + 1 : 0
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
        return allOpen || ((commanders[i].unlockAct ?? 0) <= actReached && isOpen("commander:" + commanders[i].id))
    }
    func commanderLock(_ i: Int) -> String {
        let u = "commander:" + commanders[i].id
        return isOpen(u) ? "Reach act \(commanders[i].unlockAct ?? 1) of a run to unlock." : "Unlock: " + lockText(u)
    }
    func cleared(_ i: Int) -> Int { records[commanders[i].id] ?? -1 }

    func loadRecords(_ c: Content) {
        commanders = c.commanderDefs
        actReached = d.integer(forKey: savePrefix + "act")
        commander = d.integer(forKey: savePrefix + "commander")
        for k in commanders { if let v = d.object(forKey: savePrefix + "cleared." + k.id) as? Int { records[k.id] = v } }
        found = Set(d.stringArray(forKey: savePrefix + "found") ?? [])
        loadMastery(c)
        if !commanderOpen(commander) { commander = 0 }
    }

    /// Files a finished run and returns what it earned.
    func file(_ r: RunRecord) -> [IntelLine] {
        var out: [IntelLine] = []
        let before = commanders.indices.filter { commanderOpen($0) }
        actReached = max(actReached, r.act)
        for i in commanders.indices where commanderOpen(i) && !before.contains(i) {
            out.append(IntelLine(icon: commanders[i].icon, name: "New commander: " + commanders[i].name, hex: hexOf(commanders[i].color)))
        }
        if r.won && r.standard, commanders.indices.contains(r.commander) { records[commanders[r.commander].id] = max(cleared(r.commander), r.threat) }
        found.formUnion(r.found)
        guard !debugUnlock else { return out }
        d.set(actReached, forKey: savePrefix + "act")
        for (k, v) in records { d.set(v, forKey: savePrefix + "cleared." + k) }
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
                                Glyph(ok ? k.icon : Icons.pick("ui_lock"), 17, .bold)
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
                if daily { Glyph(c.icon, 13, .bold).foregroundStyle(col) }
                Text(c.name.uppercased()).font(heavy(15)).italic().foregroundStyle(col)
                Text(open ? c.desc : m.commanderLock(shown)).font(small(11)).foregroundStyle(.white.opacity(0.7))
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
    let tabs = ["FEATS", "ARSENAL", "PERKS", "FOES", "RECORD"]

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
                            Text(tabs[i]).font(heavy(11)).lineLimit(1).minimumScaleFactor(0.8).foregroundStyle(tab == i ? Color.ink : .white)
                                .frame(maxWidth: .infinity).frame(height: 32)
                                .background(Slant(k: 6).fill(tab == i ? Color.amber : .white.opacity(0.1)))
                        }.buttonStyle(.plain)
                    }
                }
                ScrollView {
                    VStack(alignment: .leading, spacing: 12) {
                        switch tab {
                        case 0: FeatList(m: m, c: c)
                        case 1: arsenal
                        case 2: perks
                        case 3: foes
                        default: medals
                        }
                    }.padding(.bottom, 20)
                }.id(tab)
            }.padding(.horizontal, 18).padding(.top, 8)
        }
    }

    func head(_ s: String) -> some View { Text(s).font(heavy(12)).tracking(2).foregroundStyle(.white.opacity(0.55)).padding(.top, 6) }
    func entry(_ icon: String, _ name: String, _ desc: String, _ hex: UInt32, on: Bool = true, tag: String? = nil) -> some View {
        HStack(alignment: .top, spacing: 10) {
            Glyph(icon, 16, .bold).foregroundStyle(on ? Color(hex: hex) : .white.opacity(0.3))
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
            entry(k.icon, k.name, !m.commanderOpen(i) ? m.commanderLock(i) : best < 0 ? "No wins yet." : "Highest threat cleared: \(best) of \(m.maxThreat)",
                  hexOf(k.color), on: best >= 0)
        }
        head("MODES")
        ForEach(c.modeDefs, id: \.id) { md in
            let open = m.isOpen("mode:" + md.id)
            entry(Icons.mode(md.id), md.name, open ? "Furthest reached: \(m.deepest(md.id)) of \(md.length)" : "Unlock: " + m.lockText("mode:" + md.id), 0xFFC83A, on: open)
        }
        head("THREAT LEVELS")
        ForEach(Array(c.threatLevels.enumerated()), id: \.offset) { i, t in
            entry(Icons.rule(t), "\(i + 1). \(t.name)", t.desc, 0xFF7A1A, on: i < m.threatOpen, tag: i < m.threatCleared ? "CLEARED" : nil)
        }
    }

    func item(_ u: String, _ icon: String, _ name: String, _ desc: String, _ hex: UInt32, on: Bool = true, tag: String? = nil) -> some View {
        let open = m.isOpen(u)
        return entry(open ? icon : Icons.pick("ui_lock"), name, open ? desc : desc + "\nUnlock: " + m.lockText(u), hex, on: open && on, tag: open ? tag : "LOCKED")
    }

    @ViewBuilder var arsenal: some View {
        head("WEAPONS")
        ForEach(c.weapons.filter { $0.proto == nil }, id: \.id) { w in item("weapon:" + w.id, w.icon ?? "scope", w.name, w.desc ?? "", 0xFFC83A) }
        head("ATTACHMENTS")
        ForEach(c.attachmentDefs, id: \.id) { a in item("attachment:" + a.id, a.icon, a.name, a.desc, BuildItem.hex(a.kind)) }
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
        ForEach(c.supportDefs, id: \.id) { s in item("support:" + s.id, s.icon, s.name, s.desc, 0x3DF5E0) }
    }

    @ViewBuilder var perks: some View {
        head("PERKS FOUND \(c.perkDefs.filter { m.seen("p." + $0.id) }.count)/\(c.perkDefs.count)")
        ForEach(c.perkDefs, id: \.id) { p in
            item("perk:" + p.id, p.icon, p.name, p.desc, p.isContraband ? 0xFF5C8A : 0xFFC83A, on: m.seen("p." + p.id), tag: p.isContraband ? "CONTRABAND" : nil)
        }
    }

    @ViewBuilder var foes: some View {
        head("ENEMIES")
        ForEach(c.enemies, id: \.id) { e in entry(e.behavior.icon, e.name, e.desc ?? "", e.behavior.hex) }
        entry("shield.checkered", "Armored elite", "Plates blunt most hits. Blasts and heavy rounds cut through.", 0xFFC83A)
        entry("circle.hexagongrid.fill", "Splitting elite", "Bursts into a pack of shamblers when killed.", 0xC8FF3A)
        entry("cross.fill", "Regenerating elite", "Heals quickly when left alone. Burning and corrosion stop it.", 0x3DFFB0)
        entry("burst.fill", "Volatile elite", "Explodes when killed. Pop it inside the crowd, far from your squad.", 0xFF5A2A)
        head("REGIONS")
        ForEach(c.regions ?? [], id: \.id) { r in entry(Icons.pick("region_" + r.id), r.name, r.desc ?? "", regionHex(r.id)) }
        head("BOSSES")
        Text("Hit a weak point to fill the stagger meter. A staggered boss drops its attack and takes 50% more damage. Bosses that last too long enrage.")
            .font(small()).foregroundStyle(.white.opacity(0.6))
        ForEach(c.bosses, id: \.id) { b in entry(Icons.pick("ui_skull"), b.name, b.desc ?? "", 0xFF4A3A, tag: m.seen("b." + b.id) ? "DEFEATED" : nil) }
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
                        Glyph(l.won ? "checkmark" : "xmark", 10, .black).foregroundStyle(l.won ? Color.lime : .danger).frame(width: 14)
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
