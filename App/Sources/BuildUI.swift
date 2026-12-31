import SwiftUI

/// How one build item is presented, shared by the HUD and the 3D scene.
struct BuildItem: Equatable, Identifiable {
    var id: String
    var kind: BuildKind
    var name: String
    var desc: String
    var icon: String
    var hex: UInt32
    var label: String?

    var color: Color { Color(hex: hex) }
    var tint: V3 { rgb(hex) }
    var kindName: String {
        if let l = label { return l }
        switch kind {
        case .attachment: return "ATTACHMENT"
        case .perk: return "PERK"
        case .support: return "SUPPORT"
        }
    }

    static func hex(_ k: AttachmentKind) -> UInt32 {
        switch k {
        case .incendiary: return 0xFF7A1A
        case .cryo: return 0x7FE3FF
        case .shock: return 0xC58BFF
        case .ricochet: return 0x6BF0A8
        case .split: return 0xFFE066
        case .impact: return 0xFF5C8A
        case .corrosive: return 0xA8E020
        case .concussive: return 0xE8C9A0
        }
    }

    init(_ c: Content, _ kind: BuildKind, _ i: Int) {
        self.kind = kind
        switch kind {
        case .attachment:
            let d = c.attachmentDefs[i]
            (id, name, desc, icon, hex) = (d.id, d.name, d.desc, d.icon, BuildItem.hex(d.kind))
        case .perk:
            let d = c.perkDefs[i]
            (id, name, desc, icon, hex) = (d.id, d.name, d.desc, d.icon, d.isContraband ? 0xFF5C8A : 0xFFC83A)
            if d.isContraband { label = "CONTRABAND" }
        case .support:
            let d = c.supportDefs[i]
            (id, name, desc, icon, hex) = (d.id, d.name, d.desc, d.icon, d.slot == .front ? 0x8FB8FF : 0x3DF5E0)
        }
    }

    init(weapon i: Int, _ c: Content) {
        let w = c.weapons[i]
        (id, kind, name, desc, icon) = ("w." + w.id, .attachment, w.name, w.desc ?? "New weapons for the whole squad.", w.icon ?? "scope")
        hex = w.proto == nil ? 0xFFC83A : 0x3DFFC0
        label = w.proto == nil ? "WEAPON" : "PROTOTYPE"
    }

    init(leader k: CommanderDef) {
        (id, kind, name, desc, icon) = ("c." + k.id, .perk, k.name, k.rules.joined(separator: " · "), k.icon)
        hex = hexOf(k.color)
        label = "COMMANDER"
    }

    init(feat f: FeatDef, _ c: Content) {
        (id, kind, name, icon) = ("f." + f.id, .perk, f.name, Icons.feat(f.icon, c))
        let u = unlockText(f, c)
        desc = u.map { f.desc + "\nUnlocked: " + $0 } ?? f.desc
        hex = u == nil ? 0xFFC83A : 0x3DFFC0
        label = "FEAT"
    }

    init?(_ c: Content, _ r: RewardDef?) {
        guard let r = r else { return nil }
        if let i = r.attachment.flatMap({ c.attachmentIndex($0) }) { self.init(c, .attachment, i) }
        else if let i = r.perk.flatMap({ c.perkIndex($0) }) { self.init(c, .perk, i) }
        else if let i = r.support.flatMap({ c.supportIndex($0) }) { self.init(c, .support, i) }
        else { return nil }
    }

    static func all(_ sim: Simulation) -> [BuildItem] {
        let c = sim.content
        return sim.supports.map { BuildItem(c, .support, $0.def) } + sim.attachments.map { BuildItem(c, .attachment, $0) }
            + sim.perks.map { BuildItem(c, .perk, $0) }
    }
}


struct ChoiceCard: Equatable, Identifiable {
    var id: Int
    var tag: String
    var name: String
    var desc: String
    var icon: String
    var hex: UInt32
    var note: String?
    var cost: String?
    var threat = 0
    var intel: Intel?
}

struct ChoiceRow: Equatable {
    var title: String
    var cards: [ChoiceCard]
    var selected: Int
}

func threatHex(_ t: Int) -> UInt32 { t >= 3 ? 0xFF4A3A : (t == 2 ? 0xFFB020 : 0x5CE08A) }

extension ChoiceRow {
    init?(_ sim: Simulation) {
        let row = sim.upcomingChoice
        guard !row.isEmpty, let sel = sim.choiceIndex(row) else { return nil }
        let c = sim.content
        selected = sel
        let first = row.compactMap { BuildItem(c, $0.reward) }.first
        if row.contains(where: { $0.route >= 0 }) { title = "CHOOSE YOUR ROUTE" }
        else if row.contains(where: { $0.sacrifice > 0 }) { title = "MAKE A TRADE?" }
        else if first?.label == "CONTRABAND" { title = "CONTRABAND: POWER AT A PRICE" }
        else if row.allSatisfy({ $0.reward?.weapon != nil }) { title = "CHOOSE A WEAPON" }
        else if sim.exiting { title = "SPOILS OF WAR" }
        else if Set(row.map { BuildItem(c, $0.reward)?.kindName ?? "" }).count > 1 { title = "CHOOSE A REWARD" }
        else { title = "CHOOSE " + (first?.kind == .attachment ? "AN ATTACHMENT" : "A " + (first?.kindName ?? "REWARD")) }
        cards = row.map { g in
            if g.route >= 0 {
                let s = c.stages[g.route]
                let r = s.route
                let intel = sim.rule(.blind) ? nil : Intel(c, c.intel(stage: g.route, seed: sim.runSeed))
                var tag = (r?.threat ?? 1) >= 3 ? "ELITE ROUTE" : "ROUTE"
                if let reg = c.region(s.region), s.region != sim.stage.region { tag = (r?.threat ?? 1) >= 3 ? "ELITE · " + reg.name.uppercased() : reg.name.uppercased() }
                return ChoiceCard(id: g.id, tag: tag, name: s.name, desc: sim.rule(.blind) ? "No intel on this road." : r?.threatText ?? s.subtitle,
                                  icon: sim.rule(.blind) ? Icons.pick("ui_mystery") : (r?.threat ?? 1) >= 3 ? Icons.pick("ui_elite") : Icons.pick("ui_route"),
                                  hex: threatHex(r?.threat ?? 1), note: r?.rewardText, threat: r?.threat ?? 1, intel: intel)
            }
            var cost: String?
            if g.sacrifice > 0 {
                var gg = g
                gg.sacrifice *= 1 - sim.perkPower(.bloodPact)
                cost = "COSTS \(sim.count - gg.apply(sim.count)) SOLDIERS"
            } else if sim.rule(.tithe) && g.isChoice && !sim.exiting {
                cost = "TOLL: \(max(1, Int(Float(sim.count) * 0.06))) SOLDIERS"
            }
            if let item = BuildItem(c, g.reward) {
                var note = g.reward.flatMap { sim.synergy($0) }.map { $0 == "PROTOTYPE" ? "PROTOTYPE PART" : "COMBO: \($0)" }
                if note == nil, item.kind == .attachment, sim.attachments.count >= (sim.rules.maxAttachments ?? 3), let o = sim.attachments.first {
                    note = "REPLACES " + c.attachmentDefs[o].name.uppercased()
                }
                return ChoiceCard(id: g.id, tag: g.sacrifice == 0 ? item.kindName : "SACRIFICE", name: item.name, desc: item.desc, icon: item.icon,
                                  hex: g.sacrifice == 0 ? item.hex : 0xE0409A, note: note, cost: cost)
            }
            if let r = g.reward {
                var name = "Supplies", desc = "A boost for the rest of the run.", icon = "shippingbox.fill"
                if let w = r.weapon.flatMap({ c.weaponIndex($0) }) {
                    let it = BuildItem(weapon: w, c)
                    let same = c.baseWeapon(w) == c.baseWeapon(sim.weapon)
                    return ChoiceCard(id: g.id, tag: g.sacrifice == 0 ? it.kindName : "SACRIFICE", name: same ? sim.weaponDef.name : it.name,
                                      desc: same ? "Upgrade: +\(Int((c.weapons[w].levelBonus * 100).rounded()))% damage." : it.desc, icon: it.icon,
                                      hex: g.sacrifice == 0 ? it.hex : 0xE0409A, note: sim.synergy(r).map { $0 == "PROTOTYPE" ? "PROTOTYPE PART" : "COMBO: \($0)" }, cost: cost)
                }
                if let d = r.damage, let f = r.fireRate {
                    name = "Overdrive"; icon = Icons.pick("ui_damage")
                    desc = "+\(Int((d * 100).rounded()))% damage and +\(Int((f * 100).rounded()))% fire rate for the rest of the run."
                }
                else if let d = r.damage { name = "+\(Int((d * 100).rounded()))% Damage"; desc = "Every shot hits harder for the rest of the run."; icon = Icons.pick("ui_damage") }
                else if let d = r.fireRate { name = "+\(Int((d * 100).rounded()))% Fire Rate"; desc = "Every soldier fires faster for the rest of the run."; icon = Icons.pick("ui_firerate") }
                else if let sh = r.share { name = "+\(Int((sh * 100).rounded()))% Soldiers"; desc = "\(Int(Float(sim.headcount) * sh)) reinforcements join your squad."; icon = Icons.pick("ui_troops", "person.2.fill") }
                else if let t = r.troops { name = "+\(t) Soldiers"; desc = "Reinforcements join your squad."; icon = Icons.pick("ui_troops", "person.2.fill") }
                else if let w = r.weapon.flatMap({ c.weaponIndex($0) }) { name = c.weapons[w].name; desc = "New weapons for the whole squad."; icon = "scope" }
                return ChoiceCard(id: g.id, tag: g.sacrifice == 0 ? "SUPPLY" : "SACRIFICE", name: name, desc: desc, icon: icon,
                                  hex: g.sacrifice == 0 ? 0x7CFF4F : 0xE0409A, note: sim.synergy(r).map { "COMBO: \($0)" }, cost: cost)
            }
            let delta = g.apply(sim.count) - sim.count
            return ChoiceCard(id: g.id, tag: "SAFE", name: (delta >= 0 ? "+" : "") + "\(delta) Soldiers", desc: "Keep your squad together.",
                              icon: Icons.pick("ui_troops", "person.2.fill"), hex: 0x35B6FF)
        }
    }
}

struct ChoiceView: View {
    let row: ChoiceRow
    var body: some View {
        VStack(spacing: 8) {
            Outlined(s: row.title, size: 17, color: .gold).tracking(1.5)
            HStack(alignment: .bottom, spacing: 8) {
                ForEach(Array(row.cards.enumerated()), id: \.element.id) { i, card in
                    cardView(card, on: i == row.selected)
                }
            }
            .fixedSize(horizontal: false, vertical: true)
        }
        .padding(.horizontal, 10).padding(.bottom, 4)
        .animation(.spring(duration: 0.2), value: row.selected)
    }

    func cardView(_ c: ChoiceCard, on: Bool) -> some View {
        let col = Color(hex: c.hex)
        let narrow = row.cards.count > 2
        return VStack(spacing: 5) {
            Text(c.tag).font(heavy(9)).tracking(1).foregroundStyle(col).lineLimit(1).minimumScaleFactor(0.7)
            if c.intel == nil { Glyph(c.icon, narrow ? 22 : 26, .bold).foregroundStyle(col).frame(height: 30) }
            Text(c.name.uppercased()).font(heavy(narrow ? 13 : 16)).foregroundStyle(.white)
                .multilineTextAlignment(.center).lineLimit(2).minimumScaleFactor(0.75)
            if c.threat > 0 {
                HStack(spacing: 3) {
                    ForEach(0..<3, id: \.self) { k in
                        Image(systemName: "flame.fill").font(.system(size: 11, weight: .bold)).foregroundStyle(k < c.threat ? col : .white.opacity(0.2))
                    }
                }
            }
            if let cost = c.cost { Text(cost).font(heavy(11)).foregroundStyle(Color(hex: 0xFF6B6B)).lineLimit(1).minimumScaleFactor(0.7) }
            Text(c.desc).font(.system(size: narrow ? 11 : 12.5, weight: .semibold, design: .rounded)).foregroundStyle(.white.opacity(0.85))
                .multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)
            if let i = c.intel { IntelBrief(i: i).padding(.vertical, 2) }
            Spacer(minLength: 0)
            if let n = c.note {
                Text(n).font(heavy(c.threat > 0 ? 11 : 10)).foregroundStyle(c.threat > 0 ? Color.gold : Color.ink)
                    .multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)
                    .padding(.horizontal, 6).padding(.vertical, 3)
                    .background(Slant(k: 4).fill(c.threat > 0 ? Color.gold.opacity(0.15) : col))
            }
        }
        .padding(.horizontal, 7).padding(.vertical, 10)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Slant(k: 10).fill(LinearGradient(colors: [col.opacity(on ? 0.4 : 0.12), Color.ink.opacity(0.92)], startPoint: .top, endPoint: .bottom))
            .background(Slant(k: 10).fill(Color.ink.opacity(0.8))))
        .overlay(Slant(k: 10).stroke(on ? col : .white.opacity(0.18), lineWidth: on ? 3 : 1))
        .shadow(color: on ? col.opacity(0.6) : .clear, radius: 10)
        .scaleEffect(on ? 1.03 : 0.95, anchor: .bottom)
        .opacity(on ? 1 : 0.72)
        .accessibilityElement(children: .combine)
    }
}

struct BuildChip: View {
    let item: BuildItem
    var size: CGFloat = 28
    var body: some View {
        Glyph(item.icon, size * 0.5, .bold).foregroundStyle(item.color)
            .frame(width: size, height: size)
            .background(Slant(k: 6).fill(Color.ink.opacity(0.7)))
            .overlay(Slant(k: 6).stroke(item.color.opacity(0.8), lineWidth: 1.5))
            .accessibilityLabel(item.name)
    }
}

struct BuildStrip: View {
    let items: [BuildItem]
    var armor: Int
    var body: some View {
        let size: CGFloat = items.count > 9 ? 24 : 28
        let per = 11
        return VStack(alignment: .leading, spacing: 3) {
        HStack(spacing: items.count > 9 ? 2 : 4) {
            ForEach(items.prefix(per)) { BuildChip(item: $0, size: size).transition(.scale(scale: 2).combined(with: .opacity)) }
            if armor > 0 {
                HStack(spacing: 3) {
                    Image(systemName: "shield.fill").font(.system(size: 12, weight: .bold))
                    Text("\(armor)").font(heavy(13)).monospacedDigit()
                }
                .foregroundStyle(Color(hex: 0xB8D4FF)).padding(.horizontal, 7).frame(height: size).fixedSize()
                .background(Slant(k: 6).fill(Color.ink.opacity(0.7)))
            }
            Spacer(minLength: 0)
        }
        if items.count > per {
            HStack(spacing: 2) { ForEach(items.dropFirst(per).prefix(13)) { BuildChip(item: $0, size: size) } }
        }
        }
        .animation(.spring(duration: 0.4, bounce: 0.5), value: items)
    }
}

struct Toast: Equatable { var item: BuildItem; var sub: String; var id: Int }

struct ToastView: View {
    let t: Toast
    @State private var on = false
    var body: some View {
        HStack(spacing: 12) {
            Glyph(t.item.icon, 26, .bold).foregroundStyle(t.item.color).frame(width: 40)
            VStack(alignment: .leading, spacing: 2) {
                Text(t.sub).font(heavy(10)).tracking(1.2).foregroundStyle(t.item.color)
                Text(t.item.name.uppercased()).font(heavy(20)).italic().foregroundStyle(.white)
                Text(t.item.desc).font(.system(size: 12, weight: .semibold, design: .rounded)).foregroundStyle(.white.opacity(0.8))
                    .fixedSize(horizontal: false, vertical: true)
            }
            Spacer(minLength: 0)
        }
        .padding(12).frame(maxWidth: 320)
        .background(Slant(k: 10).fill(Color.ink.opacity(0.85)))
        .overlay(Slant(k: 10).stroke(t.item.color, lineWidth: 2))
        .scaleEffect(on ? 1 : 0.6).opacity(on ? 1 : 0)
        .onAppear { withAnimation(.spring(duration: 0.35, bounce: 0.45)) { on = true } }
        .transition(.opacity)
    }
}

/// Full list of the build, for the pause screen and the stage transition.
struct BuildList: View {
    let items: [BuildItem]
    var detail = true
    var body: some View {
        VStack(alignment: .leading, spacing: detail ? 8 : 5) {
            ForEach(items) { it in
                HStack(alignment: .center, spacing: 10) {
                    BuildChip(item: it, size: detail ? 30 : 26)
                    VStack(alignment: .leading, spacing: 1) {
                        HStack(spacing: 6) {
                            Text(it.name.uppercased()).font(heavy(13)).foregroundStyle(.white)
                            Text(it.kindName).font(heavy(9)).foregroundStyle(it.color)
                        }
                        if detail {
                            Text(it.desc).font(.system(size: 11.5, weight: .medium, design: .rounded)).foregroundStyle(.white.opacity(0.7))
                                .fixedSize(horizontal: false, vertical: true)
                        }
                    }
                    Spacer(minLength: 0)
                }
            }
        }
    }
}

struct StageCarry: Equatable {
    var title: String
    var stage: String
    var squad: Int
    var weapon: String
    var items: [BuildItem]
    var act: String?
    var intel: Intel?
    var leader: BuildItem?
    var weaponIcon = "scope"
}

struct WeaponBadge: View {
    let w: WeaponHUD
    var body: some View {
        HStack(spacing: 6) {
            Glyph(w.item.icon, 13, .bold).foregroundStyle(w.item.color)
            VStack(alignment: .leading, spacing: 2) {
                if let k = w.leader { Text(k.name.uppercased()).font(heavy(9)).tracking(1).foregroundStyle(k.color) }
                Text(w.item.name.uppercased()).font(heavy(10.5)).foregroundStyle(.white)
                if !w.parts.isEmpty {
                    HStack(spacing: 3) {
                        ForEach(0..<w.parts.count, id: \.self) { i in
                            Image(systemName: "diamond.fill").font(.system(size: 7)).foregroundStyle(w.parts[i] ? Color(hex: 0x3DFFC0) : .white.opacity(0.25))
                        }
                        Text("PROTO").font(heavy(8)).foregroundStyle(Color(hex: 0x3DFFC0).opacity(0.8))
                    }
                }
                if w.stance > 0 {
                    Capsule().fill(.white.opacity(0.2)).frame(width: 60, height: 4)
                        .overlay(alignment: .leading) { Capsule().fill(Color.lime).frame(width: 60 * CGFloat(min(1, w.stance)), height: 4) }
                }
            }
        }
        .padding(.horizontal, 11).padding(.vertical, 7)
        .background(Slant(k: 6).fill(Color.ink.opacity(0.85)))
    }
}

struct CarryView: View {
    let c: StageCarry
    var body: some View {
        ZStack {
            Color.ink.opacity(0.82).ignoresSafeArea()
            VStack(spacing: 16) {
                VStack(spacing: 2) {
                    if let a = c.act { Text(a).font(heavy(20)).italic().tracking(2).foregroundStyle(Color.amber).padding(.bottom, 8) }
                    HStack(spacing: 10) {
                        Text(c.stage).font(heavy(14)).tracking(3).foregroundStyle(Color.gold)
                        if let k = c.leader { HStack(spacing: 5) { Glyph(k.icon, 13); Text(k.name.uppercased()) }.font(heavy(14)).foregroundStyle(k.color) }
                    }
                    Outlined(s: c.title, size: 40).lineLimit(1).minimumScaleFactor(0.5)
                }
                HStack(spacing: 18) {
                    HStack(spacing: 6) { Glyph(Icons.pick("ui_troops"), 14); Text("\(c.squad)") }
                    HStack(spacing: 6) { Glyph(c.weaponIcon, 14); Text(c.weapon.uppercased()) }
                }.font(heavy(15)).foregroundStyle(Color.sky)
                if let i = c.intel {
                    VStack(alignment: .leading, spacing: 10) {
                        Text("INTEL").font(heavy(11)).tracking(2).foregroundStyle(.white.opacity(0.6))
                        IntelView(i: i)
                    }
                    .padding(16).frame(maxWidth: 320)
                    .background(Slant(k: 14).fill(Color.white.opacity(0.06)))
                    .overlay(Slant(k: 14).stroke(.white.opacity(0.15)))
                }
                if !c.items.isEmpty {
                    VStack(alignment: .leading, spacing: 10) {
                        Text("CARRYING OVER").font(heavy(11)).tracking(2).foregroundStyle(.white.opacity(0.6))
                        if c.items.count > 6 || (c.intel != nil && c.items.count > 4) {
                            LazyVGrid(columns: Array(repeating: GridItem(.fixed(28), spacing: 4), count: 9), alignment: .leading, spacing: 4) {
                                ForEach(c.items) { BuildChip(item: $0) }
                            }
                        } else { BuildList(items: c.items, detail: c.intel == nil) }
                    }
                    .padding(16).frame(maxWidth: 320)
                    .background(Slant(k: 14).fill(Color.white.opacity(0.06)))
                    .overlay(Slant(k: 14).stroke(.white.opacity(0.15)))
                }
            }.padding(24)
        }
    }
}
