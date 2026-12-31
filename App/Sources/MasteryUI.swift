import SwiftUI

func unlockText(_ f: FeatDef, _ c: Content) -> String? {
    let names = (f.unlocks ?? []).compactMap { u -> String? in
        guard let n = c.unlockName(u) else { return nil }
        switch u.split(separator: ":").first ?? "" {
        case "mode": return n + " mode"
        case "mutator": return n + " mutator"
        case "commander": return n + " commander"
        default: return n
        }
    }
    return names.isEmpty ? nil : names.joined(separator: ", ")
}

func regionHex(_ id: String?) -> UInt32 {
    switch id {
    case "desert": return 0xFFB04A
    case "frost": return 0x8FD8FF
    case "city": return 0xC58BFF
    case "dam": return 0x9BE05A
    default: return 0x35B6FF
    }
}

/// A run or operation put aside to finish later.
struct SavedGame: Codable {
    var stage: SavedStage
    var root: Int
    var plan: RunPlan?
    var locked: [String]
    var feats: [String]
    var label: String
}

struct BossHUD: Equatable {
    var enrageIn: Int?
    var enraged = false
    var stagger: Float = 0
    var staggered = false
    var hidden = false
}

struct GoalHUD: Equatable {
    var text: String
    var value: String
    var met: Bool
}

// MARK: Progress

extension GameModel {
    var content: Content? { base }

    func loadMastery(_ c: Content) {
        base = c
        chapters = []
        for i in operations {
            let ch = stages[i].op?.chapter ?? "harbor"
            if let k = chapters.firstIndex(where: { $0.id == ch }) { chapters[k].ops.append(i) } else { chapters.append((ch, [i])) }
        }
        stars = stages.indices.map { i in
            guard stages[i].route == nil else { return 0 }
            let s = d.integer(forKey: "stars." + stages[i].id)
            if s == 0 && best[i] > 0 { return best[i] >= stages[i].par ? 2 : 1 }
            return s
        }
        if let data = d.data(forKey: "feats"), let b = try? JSONDecoder().decode(FeatBook.self, from: data) { feats = b }
        else {
            // Players who won runs before feats existed keep that credit.
            var old: [String: Int] = [:]
            if runWon { old["runWins"] = 1; old["depth"] = c.run?.length ?? 6 }
            else if actReached > 1 { old["depth"] = (actReached - 1) * 2 }
            let t = d.object(forKey: savePrefix + "threatCleared") as? Int ?? -1
            if t > 0 { old["threatWon"] = t }
            for k in c.commanderDefs where records[k.id] != nil { old["win_" + k.id] = 1 }
            feats.bank(old)
            _ = feats.check(c, live: career([:]))
        }
        mode = d.string(forKey: "mode")
        if let m = mode, !isOpen("mode:" + m) || !c.modeDefs.contains(where: { $0.id == m }) { mode = nil }
        mutators = (d.stringArray(forKey: "mutators") ?? []).filter { id in c.mutators.contains { $0.id == id } && isOpen("mutator:" + id) }
        if let data = try? Data(contentsOf: GameModel.saveURL), let s = try? JSONDecoder().decode(SavedGame.self, from: data),
           stages.indices.contains(s.root) { saved = s }
    }

    static var saveURL: URL {
        FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("suspended.json")
    }

    func store(_ s: SavedGame?) {
        saved = s
        let u = GameModel.saveURL
        if let s = s, let data = try? JSONEncoder().encode(s) {
            try? FileManager.default.createDirectory(at: u.deletingLastPathComponent(), withIntermediateDirectories: true)
            try? data.write(to: u, options: .atomic)
        } else { try? FileManager.default.removeItem(at: u) }
    }

    var lockedItems: [String] { allOpen ? [] : (base.map { feats.locked($0) } ?? []) }
    func isOpen(_ u: String) -> Bool {
        guard !allOpen, let f = base?.feat(unlocking: u) else { return true }
        return feats.has(f.id)
    }
    func lockText(_ u: String) -> String { base?.feat(unlocking: u)?.desc ?? "" }

    var totalStars: Int { operations.reduce(0) { $0 + stars[$1] } }
    var opsCleared: Int { operations.filter { stars[$0] > 0 }.count }

    /// Adds the counters that span the whole career.
    func career(_ live: [String: Int]) -> [String: Int] {
        var m = live
        m["opStars"] = totalStars
        m["opsCleared"] = opsCleared
        m["commandersWon"] = commanders.filter { (feats.totals["win_" + $0.id] ?? 0) + (live["win_" + $0.id] ?? 0) > 0 }.count
        return m
    }

    func award(_ live: [String: Int]) -> [FeatDef] {
        guard let c = base else { return [] }
        var b = feats
        let got = b.check(c, live: career(live))
        if !got.isEmpty { feats = b; saveFeats() }
        return got
    }

    func bank(_ live: [String: Int]) {
        feats.bank(career(live))
        saveFeats()
    }

    func saveFeats() {
        guard !debugUnlock, let data = try? JSONEncoder().encode(feats) else { return }
        d.set(data, forKey: "feats")
    }

    func recordStars(_ i: Int, _ n: Int) {
        guard n > stars[i] else { return }
        stars[i] = n
        if !debugUnlock { d.set(n, forKey: "stars." + stages[i].id) }
    }

    func saveSetup() {
        guard !debugUnlock else { return }
        d.set(mode, forKey: "mode"); d.set(mutators, forKey: "mutators")
    }

    func chapter(of i: Int) -> Int { chapters.firstIndex { $0.ops.contains(i) } ?? 0 }
    func chapterName(_ k: Int) -> String { base?.region(chapters[k].id)?.name ?? "Operations" }

    /// Each chapter opens after the first operation of the one before it, or once a run has crossed that region.
    func chapterOpen(_ k: Int) -> Bool {
        if k == 0 || allOpen { return true }
        return stars[chapters[k - 1].ops[0]] > 0 || (feats.totals["clear_" + chapters[k].id] ?? 0) > 0 || chapters[k].ops.contains { stars[$0] > 0 }
    }
    func opOpen(_ i: Int) -> Bool {
        if allOpen || stars[i] > 0 { return true }
        let k = chapter(of: i)
        guard chapterOpen(k), let n = chapters[k].ops.firstIndex(of: i) else { return false }
        return n == 0 || stars[chapters[k].ops[n - 1]] > 0
    }
    func opLockText(_ i: Int) -> String {
        let k = chapter(of: i)
        if !chapterOpen(k) { return "Clear \(stages[chapters[k - 1].ops[0]].name) or cross this region in a run." }
        let n = chapters[k].ops.firstIndex(of: i) ?? 0
        return n > 0 ? "Clear \(stages[chapters[k].ops[n - 1]].name) first." : ""
    }
    func nextOp(_ i: Int) -> Int? {
        guard let n = operations.firstIndex(of: i), n + 1 < operations.count else { return nil }
        return operations[n + 1]
    }
    /// The operation to suggest in a chapter.
    func suggested(_ ops: [Int]) -> Int { ops.first { stars[$0] == 0 && opOpen($0) } ?? ops.last { opOpen($0) } ?? ops[0] }

    var modeDef: ModeDef? { mode.flatMap { m in base?.modeDefs.first { $0.id == m } } }
    func start(of mode: String?) -> Int? {
        guard let c = base else { return runStart }
        return mode.flatMap { m in c.modeDefs.first { $0.id == m } }.flatMap { c.stageIndex($0.start) } ?? runStart
    }
    func deepest(_ mode: String) -> Int { feats.totals[mode + "Depth"] ?? 0 }
    var mutatorBonus: Int { Int(((base?.mutators ?? []).filter { mutators.contains($0.id ?? "") }.reduce(0) { $0 + ($1.score ?? 0) } * 100).rounded()) }
}

// MARK: Menu

struct Stars: View {
    let n: Int
    var size: CGFloat = 11
    var body: some View {
        HStack(spacing: size * 0.2) {
            ForEach(0..<3, id: \.self) { k in
                Glyph(Icons.pick("ui_star"), size).foregroundStyle(k < n ? Color.gold : .white.opacity(0.2))
            }
        }.accessibilityElement().accessibilityLabel("\(n) of 3 stars")
    }
}

struct ModeTabs: View {
    @ObservedObject var m: GameModel
    var body: some View {
        HStack(spacing: 5) {
            tab("RUN", Icons.mode(nil), on: m.runSelected && m.mode == nil, open: true) { m.game?.selectMode(nil) }
            tab("OPS", Icons.pick("ui_operation"), on: !m.runSelected, open: true) { m.game?.select(m.selected) }
            modeTabs
        }
    }
    @ViewBuilder var modeTabs: some View {
        ForEach(m.content?.modeDefs ?? [], id: \.id) { md in
            tab(md.id == "rush" ? "BOSS RUSH" : md.name.uppercased(), Icons.mode(md.id), on: m.runSelected && m.mode == md.id, open: m.isOpen("mode:" + md.id)) {
                m.game?.selectMode(md.id)
            }
        }
    }
    func tab(_ t: String, _ icon: String, on: Bool, open: Bool, _ act: @escaping () -> Void) -> some View {
        Button(action: act) {
            HStack(spacing: 4) {
                Glyph(open ? icon : Icons.pick("ui_lock"), 12)
                Text(t).font(heavy(11.5)).lineLimit(1).minimumScaleFactor(0.7)
            }
            .foregroundStyle(on ? Color.ink : .white.opacity(open ? 0.9 : 0.6))
            .padding(.horizontal, 6).frame(maxWidth: .infinity).frame(height: 38)
            .background(Slant(k: 7).fill(on ? Color.amber : Color.ink.opacity(0.75)))
            .overlay(Slant(k: 7).stroke(.white.opacity(on ? 0 : 0.18)))
        }.buttonStyle(.plain).accessibilityLabel(t == "OPS" ? "Operations" : t.capitalized + (open ? "" : ", locked"))
    }
}

struct OperationsView: View {
    @ObservedObject var m: GameModel
    var body: some View {
        let k = m.chapter(of: m.selected)
        let ch = m.chapters[k]
        let col = Color(hex: regionHex(ch.id))
        VStack(spacing: 9) {
            HStack(spacing: 5) {
                ForEach(m.chapters.indices, id: \.self) { j in
                    let c = Color(hex: regionHex(m.chapters[j].id)), open = m.chapterOpen(j)
                    let got = m.chapters[j].ops.reduce(0) { $0 + m.stars[$1] }
                    Button { m.game?.selectChapter(j) } label: {
                        VStack(spacing: 2) {
                            Glyph(open ? Icons.pick("region_" + m.chapters[j].id) : Icons.pick("ui_lock"), 15)
                                .foregroundStyle(open ? c : .white.opacity(0.4)).frame(height: 20)
                            Text("\(got)/\(m.chapters[j].ops.count * 3)").font(heavy(9.5)).foregroundStyle(.white.opacity(open ? 0.75 : 0.35))
                        }
                        .frame(maxWidth: .infinity).frame(height: 44)
                        .background(Slant(k: 6).fill(j == k ? c.opacity(0.3) : Color.ink.opacity(0.7)).background(Slant(k: 6).fill(Color.ink.opacity(0.6))))
                        .overlay(Slant(k: 6).stroke(j == k ? c : .white.opacity(0.15), lineWidth: j == k ? 2 : 1))
                    }.buttonStyle(.plain).accessibilityLabel("Chapter \(j + 1), \(m.chapterName(j))\(open ? "" : ", locked")")
                }
            }
            VStack(spacing: 1) {
                Text("CHAPTER \(k + 1) · \(m.chapterName(k).uppercased())").font(heavy(13)).tracking(1.5).foregroundStyle(col)
                Text(m.content?.region(ch.id)?.desc ?? "").font(small(11)).foregroundStyle(.white.opacity(0.7)).lineLimit(1).minimumScaleFactor(0.75)
            }.shadow(color: .black, radius: 3)
            VStack(spacing: 5) { ForEach(Array(ch.ops.enumerated()), id: \.element) { n, i in row(i, n, col) } }
            brief(col)
        }
    }

    func row(_ i: Int, _ n: Int, _ col: Color) -> some View {
        let open = m.opOpen(i), sel = i == m.selected
        return Button { m.game?.select(i) } label: {
            HStack(spacing: 10) {
                ZStack {
                    if open { Text("\(n + 1)").font(heavy(20)).italic().foregroundStyle(sel ? col : .white.opacity(0.8)) }
                    else { Glyph(Icons.pick("ui_lock"), 14).foregroundStyle(.white.opacity(0.4)) }
                }.frame(width: 26)
                VStack(alignment: .leading, spacing: 0) {
                    Text(m.stages[i].name.uppercased()).font(heavy(14)).foregroundStyle(.white.opacity(open ? 1 : 0.45))
                    Text(m.stages[i].op?.lesson ?? m.stages[i].subtitle).font(small(11)).foregroundStyle(.white.opacity(open ? 0.65 : 0.35))
                }.lineLimit(1)
                Spacer(minLength: 0)
                if open { Stars(n: m.stars[i], size: 12) }
            }
            .padding(.horizontal, 12).frame(height: 44)
            .background(Slant(k: 8).fill(sel ? col.opacity(0.28) : .clear).background(Slant(k: 8).fill(Color.ink.opacity(0.78))))
            .overlay(Slant(k: 8).stroke(sel ? col : .white.opacity(0.12), lineWidth: sel ? 2 : 1))
        }.buttonStyle(.plain).accessibilityLabel("\(m.stages[i].name)\(open ? "" : ", locked")")
    }

    func brief(_ col: Color) -> some View {
        let i = m.selected, s = m.stages[i]
        return VStack(alignment: .leading, spacing: 5) {
            if !m.opOpen(i) {
                HStack(spacing: 6) { Glyph(Icons.pick("ui_lock"), 12); Text(m.opLockText(i)).font(small(12)) }.foregroundStyle(.white.opacity(0.7))
            } else {
                Text(s.op?.brief ?? s.subtitle).font(small(12.5)).foregroundStyle(.white.opacity(0.9)).fixedSize(horizontal: false, vertical: true)
                if let g = s.op?.goal {
                    HStack(spacing: 5) {
                        Glyph(Icons.pick("ui_target"), 11); Text(g.desc).font(small(11.5))
                        Spacer(minLength: 4)
                        Glyph(Icons.pick("ui_star"), 10); Text("PAR \(s.par)").font(heavy(10.5))
                    }.foregroundStyle(Color.gold).lineLimit(1).minimumScaleFactor(0.8)
                }
                if let c = m.content, let op = s.op {
                    let kit = (op.kit ?? []).compactMap { BuildItem(c, $0) }
                    let lead = op.commander.flatMap { c.commanderIndex($0) }.map { BuildItem(leader: c.commanderDefs[$0]) }
                    let w = c.weaponIndex(s.startWeapon).flatMap { $0 == 0 ? nil : BuildItem(weapon: $0, c) }
                    let items = [lead, w].compactMap { $0 } + kit
                    if !items.isEmpty {
                        HStack(spacing: 5) {
                            Text("KIT").font(heavy(10)).foregroundStyle(.white.opacity(0.55))
                            ForEach(items) { BuildChip(item: $0, size: 22) }
                            Text(items.map(\.name).joined(separator: ", ")).font(small(10.5)).foregroundStyle(.white.opacity(0.6)).lineLimit(1).minimumScaleFactor(0.7)
                        }
                    }
                }
            }
        }
        .padding(10).frame(maxWidth: .infinity, minHeight: 50, alignment: .leading)
        .background(Slant().fill(Color.ink.opacity(0.8)))
        .overlay(Slant().stroke(col.opacity(0.35)))
    }
}

struct MutatorView: View {
    @ObservedObject var m: GameModel
    let c: Content
    var body: some View {
        ZStack {
            Color.ink.ignoresSafeArea()
            VStack(spacing: 12) {
                HStack {
                    Outlined(s: "MUTATORS", size: 28)
                    Spacer()
                    IconButton(icon: "xmark", label: "Close") { m.game?.click(); m.showMutators = false }
                }
                HStack {
                    Text("\(m.mutators.count) ACTIVE").font(heavy(13)).foregroundStyle(.white.opacity(0.7))
                    Spacer()
                    Text("+\(m.mutatorBonus)% SCORE").font(heavy(14)).foregroundStyle(Color.lime)
                    if !m.mutators.isEmpty {
                        Button("CLEAR") { m.game?.clearMutators() }.font(heavy(12)).foregroundStyle(Color.danger).padding(.leading, 10)
                    }
                }
                ScrollView {
                    LazyVStack(spacing: 7) {
                        ForEach(c.mutators.filter { m.isOpen("mutator:" + ($0.id ?? "")) } + c.mutators.filter { !m.isOpen("mutator:" + ($0.id ?? "")) }, id: \.id) { row($0) }
                    }.padding(.bottom, 20)
                }
            }.padding(.horizontal, 18).padding(.top, 8)
        }
    }
    func row(_ r: RunMod) -> some View {
        let id = r.id ?? "", open = m.isOpen("mutator:" + id), on = m.mutators.contains(id)
        let col = Color(hex: 0xC58BFF)
        return Button { m.game?.toggleMutator(id) } label: {
            HStack(spacing: 10) {
                Glyph(open ? Icons.rule(r) : Icons.pick("ui_lock"), 17).foregroundStyle(open ? col : .white.opacity(0.35)).frame(width: 30)
                VStack(alignment: .leading, spacing: 2) {
                    Text(r.name.uppercased()).font(heavy(13)).foregroundStyle(.white.opacity(open ? 1 : 0.5))
                    Text(open ? r.desc : "Unlock: " + m.lockText("mutator:" + id)).font(small(11.5)).foregroundStyle(.white.opacity(open ? 0.85 : 0.55))
                        .multilineTextAlignment(.leading).fixedSize(horizontal: false, vertical: true)
                }
                Spacer(minLength: 0)
                Text("+\(Int(((r.score ?? 0) * 100).rounded()))%").font(heavy(12)).foregroundStyle(on ? Color.lime : .white.opacity(0.4))
            }
            .padding(11).frame(maxWidth: .infinity)
            .background(Slant(k: 8).fill(on ? col.opacity(0.28) : .white.opacity(0.06)))
            .overlay(Slant(k: 8).stroke(on ? col : .clear, lineWidth: 2))
        }.buttonStyle(.plain).disabled(!open)
    }
}

struct FeatList: View {
    @ObservedObject var m: GameModel
    let c: Content
    var body: some View {
        let done = c.featDefs.filter { m.feats.has($0.id) }
        let todo = c.featDefs.filter { !m.feats.has($0.id) }
        let unlocks = todo.filter { $0.unlocks != nil }, rest = todo.filter { $0.unlocks == nil }
        LazyVStack(alignment: .leading, spacing: 12) {
            HStack {
                stat("\(done.count)/\(c.featDefs.count)", "FEATS")
                stat("\(m.totalStars)/\(m.operations.count * 3)", "STARS")
                stat("\(m.feats.totals["kills"] ?? 0)", "KILLS")
            }
            if !unlocks.isEmpty { head("UNLOCKS TO EARN"); ForEach(unlocks, id: \.id) { row($0, false) } }
            if !rest.isEmpty { head("FEATS TO EARN"); ForEach(rest, id: \.id) { row($0, false) } }
            if !done.isEmpty { head("EARNED"); ForEach(done, id: \.id) { row($0, true) } }
        }
    }
    func head(_ s: String) -> some View { Text(s).font(heavy(12)).tracking(2).foregroundStyle(.white.opacity(0.55)).padding(.top, 6) }
    func stat(_ v: String, _ l: String) -> some View {
        VStack(spacing: 1) { Text(v).font(heavy(18)).foregroundStyle(.white); Text(l).font(heavy(10)).foregroundStyle(.white.opacity(0.5)) }.frame(maxWidth: .infinity)
    }
    func row(_ f: FeatDef, _ on: Bool) -> some View {
        let col = on ? Color.gold : Color(hex: 0x3DFFC0)
        let v = m.feats.progress(f)
        return HStack(alignment: .top, spacing: 10) {
            Glyph(Icons.feat(f.icon, c), 16).foregroundStyle(on ? Color.gold : .white.opacity(0.55))
                .frame(width: 34, height: 34).background(Slant(k: 6).fill(.white.opacity(on ? 0.12 : 0.06)))
            VStack(alignment: .leading, spacing: 3) {
                HStack {
                    Text(f.name.uppercased()).font(heavy(13)).foregroundStyle(.white.opacity(on ? 1 : 0.85))
                    Spacer(minLength: 0)
                    if on { Image(systemName: "checkmark").font(.system(size: 11, weight: .black)).foregroundStyle(Color.gold) }
                    else if f.total == true && f.goal > 1 { Text("\(v)/\(f.goal)").font(heavy(11)).foregroundStyle(.white.opacity(0.55)) }
                }
                Text(f.desc).font(.system(size: 12, weight: .medium, design: .rounded)).foregroundStyle(.white.opacity(0.7)).fixedSize(horizontal: false, vertical: true)
                if !on && f.total == true && f.goal > 1 {
                    GeometryReader { g in
                        Capsule().fill(.white.opacity(0.1)).overlay(alignment: .leading) { Capsule().fill(col).frame(width: g.size.width * CGFloat(v) / CGFloat(f.goal)) }
                    }.frame(height: 4)
                }
                if let u = unlockText(f, c) {
                    HStack(spacing: 4) { Glyph(Icons.pick(on ? "ui_unlock" : "ui_lock"), 9); Text(u.uppercased()).font(heavy(10)) }.foregroundStyle(col.opacity(on ? 0.8 : 1))
                }
            }
        }
    }
}

// MARK: HUD

struct BossMeter: View {
    let b: BossHUD
    var body: some View {
        HStack(spacing: 10) {
            if b.hidden {
                tag("moon.fill", "HIDDEN · LIGHT A FLARE", Color(hex: 0xC58BFF))
            } else if b.staggered {
                tag("burst.fill", "STAGGERED · +50%", .lime)
            } else if b.enrageIn != nil {
                HStack(spacing: 5) {
                    Text("STAGGER").font(heavy(9.5)).foregroundStyle(.white.opacity(0.7))
                    Capsule().fill(.white.opacity(0.2)).frame(width: 70, height: 6)
                        .overlay(alignment: .leading) { Capsule().fill(Color.gold).frame(width: 70 * CGFloat(b.stagger), height: 6) }
                }
            }
            if b.enraged { tag("flame.fill", "ENRAGED", .danger) }
            else if let t = b.enrageIn { tag(Icons.pick("ui_timer"), "ENRAGE \(t)s", t <= 8 ? .danger : .white.opacity(0.8)) }
        }
        .padding(.horizontal, 12).padding(.vertical, 5).background(Slant(k: 5).fill(Color.ink.opacity(0.85)))
    }
    func tag(_ i: String, _ t: String, _ c: Color) -> some View {
        HStack(spacing: 4) { Glyph(i, 10); Text(t).font(heavy(10.5)).monospacedDigit() }.foregroundStyle(c)
    }
}

struct GoalBadge: View {
    let g: GoalHUD
    var body: some View {
        HStack(spacing: 7) {
            Glyph(g.met ? "checkmark.circle.fill" : Icons.pick("ui_target"), 11)
            Text(g.text).font(small(11.5)).foregroundStyle(.white).lineLimit(1).minimumScaleFactor(0.8)
            Text(g.value).font(heavy(12)).monospacedDigit().fixedSize()
        }
        .foregroundStyle(g.met ? Color.lime : .gold)
        .padding(.horizontal, 11).padding(.vertical, 5).background(Slant(k: 5).fill(Color.ink.opacity(0.88)))
        .padding(.horizontal, 16)
    }
}
