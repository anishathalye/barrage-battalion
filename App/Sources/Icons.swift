import SwiftUI
import UIKit

/// Custom glyphs from icons.bin. Names the pack lacks fall back to SF Symbols.
enum Icons {
    private(set) static var size = 128
    private static let masks: [String: [UInt8]] = load()
    private static var images: [String: UIImage] = [:]
    private static var greys: [String: CGImage] = [:]

    static var names: [String] { masks.keys.sorted() }
    static func has(_ n: String) -> Bool { masks[n] != nil }

    /// The custom icon when it exists, otherwise the given symbol or the one listed for that name.
    static func pick(_ n: String, _ fallback: String? = nil) -> String {
        masks[n] != nil ? n : (fallback ?? symbols[n] ?? "questionmark.circle.fill")
    }

    private static func load() -> [String: [UInt8]] {
        guard let u = Bundle.main.url(forResource: "icons", withExtension: "bin"), let d = try? Data(contentsOf: u), d.count > 12,
              String(decoding: d.prefix(4), as: UTF8.self) == "BBIC" else { return [:] }
        var out: [String: [UInt8]] = [:]
        d.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in
            var o = 4
            func u32() -> Int { defer { o += 4 }; return Int(raw.loadUnaligned(fromByteOffset: o, as: UInt32.self)) }
            let s = u32(), n = u32()
            size = s
            for _ in 0..<n {
                guard o + 4 <= raw.count else { break }
                let len = u32()
                guard o + len <= raw.count else { break }
                let name = String(decoding: UnsafeRawBufferPointer(rebasing: raw[o..<o + len]), as: UTF8.self)
                o += (len + 3) & ~3
                guard o + s * s <= raw.count else { break }
                out[name] = Array(UnsafeRawBufferPointer(rebasing: raw[o..<o + s * s]))
                o += s * s
            }
        }
        return out
    }

    /// White glyph on black, for the scene atlas.
    static func grey(_ n: String) -> CGImage? {
        if let g = greys[n] { return g }
        guard let m = masks[n], let p = CGDataProvider(data: Data(m) as CFData) else { return nil }
        let g = CGImage(width: size, height: size, bitsPerComponent: 8, bitsPerPixel: 8, bytesPerRow: size, space: CGColorSpaceCreateDeviceGray(),
                        bitmapInfo: CGBitmapInfo(rawValue: 0), provider: p, decode: nil, shouldInterpolate: true, intent: .defaultIntent)
        greys[n] = g
        return g
    }

    /// Tintable glyph cropped to the central area the artwork uses.
    static func image(_ n: String) -> UIImage? {
        if let i = images[n] { return i }
        guard let m = masks[n] else { return nil }
        let pad = size * 14 / 128, w = size - 2 * pad
        var px = [UInt8](repeating: 0, count: w * w * 4)
        for y in 0..<w { for x in 0..<w {
            let a = m[(y + pad) * size + x + pad], k = (y * w + x) * 4
            px[k] = a; px[k + 1] = a; px[k + 2] = a; px[k + 3] = a
        } }
        guard let p = CGDataProvider(data: Data(px) as CFData),
              let g = CGImage(width: w, height: w, bitsPerComponent: 8, bitsPerPixel: 32, bytesPerRow: w * 4, space: CGColorSpaceCreateDeviceRGB(),
                              bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.premultipliedLast.rawValue), provider: p, decode: nil,
                              shouldInterpolate: true, intent: .defaultIntent) else { return nil }
        let i = UIImage(cgImage: g).withRenderingMode(.alwaysTemplate)
        images[n] = i
        return i
    }

    static let symbols: [String: String] = [
        "ui_run": "point.topleft.down.to.point.bottomright.curvepath.fill", "ui_operation": "map.fill", "ui_endless": "infinity",
        "ui_bossrush": "crown.fill", "ui_daily": "calendar", "ui_mutator": "slider.horizontal.3", "ui_threat": "flame.fill",
        "ui_feat": "rosette", "ui_lock": "lock.fill", "ui_unlock": "lock.open.fill", "ui_resume": "play.fill", "ui_manual": "book.closed.fill",
        "ui_settings": "gearshape.fill", "ui_troops": "person.3.fill", "ui_damage": "scope", "ui_firerate": "gauge.with.dots.needle.100percent",
        "ui_elite": "exclamationmark.triangle.fill", "ui_route": "arrow.triangle.turn.up.right.diamond.fill", "ui_skull": "exclamationmark.shield.fill",
        "ui_trophy": "trophy.fill", "ui_medal": "medal.fill", "ui_star": "star.fill", "ui_mystery": "questionmark.diamond.fill",
        "ui_timer": "timer", "ui_target": "target", "ui_kills": "burst.fill",
        "region_harbor": "water.waves", "region_desert": "sun.max.fill", "region_frost": "snowflake", "region_city": "building.2.fill",
        "region_dam": "bolt.trianglebadge.exclamationmark.fill",
        "rule_horde": "person.3.fill", "rule_boss": "exclamationmark.shield.fill", "rule_gate": "door.left.hand.open", "rule_barrel": "cylinder.fill",
        "rule_hazard": "exclamationmark.triangle.fill", "rule_darkness": "moon.fill", "rule_scarcity": "minus.circle.fill", "rule_mutation": "allergens",
        "rule_speed": "hare.fill", "rule_attrition": "heart.slash.fill", "rule_ambush": "eye.trianglebadge.exclamationmark.fill", "rule_champion": "crown.fill",
    ]

    /// Icon for a feat, whose icon field uses the pack's names.
    static func feat(_ n: String?, _ c: Content) -> String {
        guard let n = n else { return pick("ui_feat") }
        if has(n) { return n }
        let p = n.split(separator: "_", maxSplits: 1).map(String.init)
        guard p.count == 2 else { return n }
        switch p[0] {
        case "weapon": return c.weaponIndex(p[1]).flatMap { c.weapons[$0].icon } ?? "scope"
        case "attach": return c.attachmentIndex(p[1]).map { c.attachmentDefs[$0].icon } ?? "wrench.fill"
        case "commander": return c.commanderIndex(p[1]).map { c.commanderDefs[$0].icon } ?? "star.fill"
        case "support": return c.supportIndex(p[1]).map { c.supportDefs[$0].icon } ?? "shield.fill"
        case "perk": return c.perkIndex(p[1]).map { c.perkDefs[$0].icon } ?? "star.fill"
        default: return pick(n)
        }
    }
}

/// A glyph at a given point size, from the custom pack or SF Symbols.
struct Glyph: View {
    let name: String
    let size: CGFloat
    var weight: Font.Weight = .bold
    init(_ name: String, _ size: CGFloat, _ weight: Font.Weight = .bold) { self.name = name; self.size = size; self.weight = weight }
    var body: some View {
        if let img = Icons.image(name) {
            Image(uiImage: img).renderingMode(.template).resizable().interpolation(.high).scaledToFit().frame(width: size * 1.3, height: size * 1.3)
        } else {
            Image(systemName: name).font(.system(size: size, weight: weight))
        }
    }
}

extension Icons {
    /// Swaps in custom icons wherever the pack has one.
    static func dress(_ c: inout Content) {
        guard !masks.isEmpty else { return }
        for i in c.weapons.indices { c.weapons[i].icon = pick("weapon_" + c.weapons[i].id, c.weapons[i].icon ?? "scope") }
        for i in c.attachmentDefs.indices { c.attachments![i].icon = pick("attach_" + c.attachments![i].id, c.attachments![i].icon) }
        for i in c.perkDefs.indices { c.perks![i].icon = pick("perk_" + c.perks![i].id, c.perks![i].icon) }
        for i in c.supportDefs.indices { c.supports![i].icon = pick("support_" + c.supports![i].id, c.supports![i].icon) }
        for i in c.commanderDefs.indices { c.commanders![i].icon = pick("commander_" + c.commanders![i].id, c.commanders![i].icon) }
    }

    static func rule(_ m: RunMod, _ fallback: String = "flame.fill") -> String {
        guard let n = m.icon.map({ "rule_" + $0 }) else { return fallback }
        return pick(n, m.id.flatMap { mutatorSymbols[$0] })
    }

    /// Mutators share icon categories, so without the pack each gets a symbol of its own.
    static let mutatorSymbols: [String: String] = [
        "fog": "moon.fill", "mystery": "questionmark.diamond.fill", "allin": "multiply.circle.fill", "glass": "diamond.fill",
        "lone": "person.slash.fill", "noproto": "xmark.circle.fill", "pistol": "scope", "contraband": "shippingbox.fill",
        "stampede": "arrow.down.circle.fill", "sliders": "snowflake", "minefield": "flame.fill", "ambush": "eye.trianglebadge.exclamationmark.fill",
        "hunters": "pawprint.fill", "volatile": "burst.fill", "champions": "crown.fill", "enrage": "stopwatch.fill",
        "elite": "road.lanes", "oneway": "arrow.up", "attrition": "bandage.fill", "swarm": "water.waves",
    ]

    static func mode(_ id: String?) -> String {
        switch id {
        case "endless": return pick("ui_endless")
        case "rush": return pick("ui_bossrush")
        default: return pick("ui_run")
        }
    }
}
