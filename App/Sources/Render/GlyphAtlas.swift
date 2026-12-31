import Metal
import CoreGraphics
import CoreText
import UIKit

/// Coverage atlas of heavy numerals and capitals. R holds the fill, G the outline.
final class GlyphAtlas {
    struct Glyph { var uv: V4; var advance: Float }
    let texture: MTLTexture
    private var glyphs: [Character: Glyph] = [:]

    init(device: MTLDevice, queue: MTLCommandQueue) {
        let chars = Array("0123456789+-x×÷.,!%:/$ABCDEFGHIJKLMNOPQRSTUVWXYZ '&?")
        let cell = 96, cols = 8, size = cell * cols
        let base = UIFont.systemFont(ofSize: 64, weight: .black)
        let desc = base.fontDescriptor.withDesign(.rounded) ?? base.fontDescriptor
        let font = UIFont(descriptor: desc, size: 62)

        func ctx() -> CGContext {
            CGContext(data: nil, width: size, height: size, bitsPerComponent: 8, bytesPerRow: size,
                      space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue)!
        }
        let fill = ctx(), line = ctx()
        for c in [fill, line] { c.setFillColor(gray: 0, alpha: 1); c.fill(CGRect(x: 0, y: 0, width: size, height: size)) }

        for (i, ch) in chars.enumerated() {
            let cx = (i % cols) * cell, cy = (i / cols) * cell
            let attr = NSAttributedString(string: String(ch), attributes: [.font: font, .foregroundColor: UIColor.white])
            let l = CTLineCreateWithAttributedString(attr)
            let adv = CGFloat(CTLineGetTypographicBounds(l, nil, nil, nil))
            let x = CGFloat(cx) + (CGFloat(cell) - adv) / 2
            let y = CGFloat(size - cy - cell) + (CGFloat(cell) - font.capHeight) / 2
            fill.textPosition = CGPoint(x: x, y: y)
            CTLineDraw(l, fill)
            line.setTextDrawingMode(.fillStroke)
            line.setLineWidth(15); line.setLineJoin(.round)
            line.setStrokeColor(gray: 1, alpha: 1)
            let sattr = NSAttributedString(string: String(ch), attributes: [
                .font: font, NSAttributedString.Key(kCTForegroundColorFromContextAttributeName as String): true])
            line.setFillColor(gray: 1, alpha: 1)
            line.textPosition = CGPoint(x: x, y: y)
            CTLineDraw(CTLineCreateWithAttributedString(sattr), line)
            let s = Float(size)
            glyphs[ch] = Glyph(uv: V4(Float(cx) / s, Float(cy) / s, Float(cx + cell) / s, Float(cy + cell) / s),
                               advance: Float(adv) / Float(cell) + 0.02)
        }
        let f = fill.data!.assumingMemoryBound(to: UInt8.self), g = line.data!.assumingMemoryBound(to: UInt8.self)
        var px = [UInt8](repeating: 0, count: size * size * 2)
        for i in 0..<size * size { px[i * 2] = f[i]; px[i * 2 + 1] = g[i] }
        let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rg8Unorm, width: size, height: size, mipmapped: true)
        texture = device.makeTexture(descriptor: d)!
        texture.replace(region: MTLRegionMake2D(0, 0, size, size), mipmapLevel: 0, withBytes: px, bytesPerRow: size * 2)
        let cb = queue.makeCommandBuffer()!, b = cb.makeBlitCommandEncoder()!
        b.generateMipmaps(for: texture); b.endEncoding(); cb.commit()
    }

    func width(_ s: String, _ h: Float) -> Float { s.reduce(0) { $0 + (glyphs[$1]?.advance ?? 0.3) } * h }

    /// Appends camera-facing text centred on `p`. `h` is the cell height in world units.
    func draw(_ s: String, at p: V3, h: Float, color: V3 = V3(1, 1, 1), alpha: Float = 1, into out: inout [Sprite]) {
        let x0 = -width(s, h) / 2
        for layer in 0..<2 {
            var x = x0
            for ch in s {
                guard let g = glyphs[ch] else { continue }
                let adv = g.advance * h
                if ch != " " {
                    out.append(Sprite(pos: V4(p, h / 2), col: V4(color, alpha), ax: V4(h / 2, x + adv / 2, 0, SpriteShape.glyph.rawValue),
                                      uv: g.uv, ex: V4(0, 4, Float(layer), 0)))
                }
                x += adv
            }
        }
    }
}

/// SF Symbols rasterized for use in the 3D scene. R holds the fill, G a soft halo.
final class IconAtlas {
    let texture: MTLTexture
    private var cells: [String: V4] = [:]

    init(device: MTLDevice, queue: MTLCommandQueue, names: [String]) {
        let cell = 128, cols = Set(names).count > 64 ? 16 : 8, size = cell * cols
        func ctx() -> CGContext {
            CGContext(data: nil, width: size, height: size, bitsPerComponent: 8, bytesPerRow: size,
                      space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue)!
        }
        let fill = ctx(), halo = ctx()
        let cfg = UIImage.SymbolConfiguration(pointSize: 80, weight: .bold)
        for (i, n) in Array(Set(names)).sorted().prefix(cols * cols).enumerated() {
            let cx = (i % cols) * cell, cy = (i / cols) * cell
            let cg: CGImage
            if let g = Icons.grey(n) { cg = g } else {
            guard let img = UIImage(systemName: n, withConfiguration: cfg) else { continue }
            let k = 88 / max(img.size.width, img.size.height)
            let w = img.size.width * k, h = img.size.height * k
            let fmt = UIGraphicsImageRendererFormat(); fmt.scale = 1; fmt.opaque = true
            let pic = UIGraphicsImageRenderer(size: CGSize(width: cell, height: cell), format: fmt).image { c in
                UIColor.black.setFill(); c.fill(CGRect(x: 0, y: 0, width: cell, height: cell))
                img.withTintColor(.white, renderingMode: .alwaysOriginal)
                    .draw(in: CGRect(x: (CGFloat(cell) - w) / 2, y: (CGFloat(cell) - h) / 2, width: w, height: h))
            }
            guard let g = pic.cgImage else { continue }
            cg = g
            }
            let rect = CGRect(x: cx, y: size - cy - cell, width: cell, height: cell)
            fill.draw(cg, in: rect)
            halo.saveGState(); halo.clip(to: rect); halo.setBlendMode(.lighten)
            for a in 0..<16 {
                let t = CGFloat(a) / 16 * 2 * .pi
                halo.draw(cg, in: rect.offsetBy(dx: cos(t) * 7, dy: sin(t) * 7))
            }
            halo.restoreGState()
            let s = Float(size)
            cells[n] = V4(Float(cx) / s, Float(cy) / s, Float(cx + cell) / s, Float(cy + cell) / s)
        }
        let f = fill.data!.assumingMemoryBound(to: UInt8.self), g = halo.data!.assumingMemoryBound(to: UInt8.self)
        var px = [UInt8](repeating: 0, count: size * size * 2)
        for i in 0..<size * size { px[i * 2] = f[i]; px[i * 2 + 1] = max(f[i], g[i]) }
        let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rg8Unorm, width: size, height: size, mipmapped: true)
        texture = device.makeTexture(descriptor: d)!
        texture.replace(region: MTLRegionMake2D(0, 0, size, size), mipmapLevel: 0, withBytes: px, bytesPerRow: size * 2)
        let cb = queue.makeCommandBuffer()!, b = cb.makeBlitCommandEncoder()!
        b.generateMipmaps(for: texture); b.endEncoding(); cb.commit()
    }

    func draw(_ n: String, at p: V3, h: Float, color: V3, alpha: Float = 1, into out: inout [Sprite]) {
        guard let uv = cells[n] else { return }
        out.append(Sprite(pos: V4(p, h / 2), col: V4(color, alpha), ax: V4(h / 2, 0, 0, SpriteShape.icon.rawValue), uv: uv, ex: V4(0, 4, 0, 0)))
    }
}
