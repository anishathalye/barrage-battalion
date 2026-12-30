// Draws the app icon. Usage: swift tools/build_icon.swift
import CoreGraphics
import Foundation
import ImageIO

let S = 1024
let cs = CGColorSpace(name: CGColorSpace.sRGB)!
let c = CGContext(data: nil, width: S, height: S, bitsPerComponent: 8, bytesPerRow: 0, space: cs, bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
func col(_ h: UInt32, _ a: CGFloat = 1) -> CGColor {
    CGColor(colorSpace: cs, components: [CGFloat((h >> 16) & 255) / 255, CGFloat((h >> 8) & 255) / 255, CGFloat(h & 255) / 255, a])!
}
func grad(_ a: UInt32, _ b: UInt32) -> CGGradient { CGGradient(colorsSpace: cs, colors: [col(a), col(b)] as CFArray, locations: [0, 1])! }
func poly(_ pts: [(CGFloat, CGFloat)], _ color: CGColor) {
    c.beginPath(); c.move(to: CGPoint(x: pts[0].0, y: pts[0].1))
    for p in pts.dropFirst() { c.addLine(to: CGPoint(x: p.0, y: p.1)) }
    c.closePath(); c.setFillColor(color); c.fillPath()
}

c.drawLinearGradient(grad(0x1B4FD0, 0x0B1530), start: CGPoint(x: 0, y: 1024), end: CGPoint(x: 0, y: 0), options: [])
// Burst rays
for i in 0..<16 where i % 2 == 0 {
    let a0 = CGFloat(i) / 16 * 2 * .pi, a1 = CGFloat(i + 1) / 16 * 2 * .pi
    poly([(512, 560), (512 + cos(a0) * 900, 560 + sin(a0) * 900), (512 + cos(a1) * 900, 560 + sin(a1) * 900)], col(0xFFFFFF, 0.07))
}
let glow = CGGradient(colorsSpace: cs, colors: [col(0xFFB020, 0.95), col(0xFF6A10, 0)] as CFArray, locations: [0, 1])!
c.drawRadialGradient(glow, startCenter: CGPoint(x: 512, y: 600), startRadius: 0, endCenter: CGPoint(x: 512, y: 600), endRadius: 480, options: [])

// Three bullets
func bullet(_ x: CGFloat, _ y: CGFloat, _ s: CGFloat, _ rot: CGFloat) {
    c.saveGState(); c.translateBy(x: x, y: y); c.rotate(by: rot); c.scaleBy(x: s, y: s)
    func body(_ w: CGFloat) -> CGPath {
        let p = CGMutablePath()
        p.move(to: CGPoint(x: -70 - w, y: -w)); p.addLine(to: CGPoint(x: 70 + w, y: -w)); p.addLine(to: CGPoint(x: 70 + w, y: 260))
        p.addQuadCurve(to: CGPoint(x: 0, y: 460 + w * 1.5), control: CGPoint(x: 70 + w, y: 400))
        p.addQuadCurve(to: CGPoint(x: -70 - w, y: 260), control: CGPoint(x: -70 - w, y: 400)); p.closeSubpath(); return p
    }
    c.addPath(body(18)); c.setFillColor(col(0x0E1626)); c.fillPath()
    c.addPath(body(0)); c.clip()
    c.drawLinearGradient(grad(0xFFE27A, 0xE08A10), start: CGPoint(x: -60, y: 0), end: CGPoint(x: 70, y: 0), options: [])
    c.setFillColor(col(0xC8641E)); c.fill(CGRect(x: -80, y: 270, width: 160, height: 220))
    c.setFillColor(col(0x8A4A10)); c.fill(CGRect(x: -80, y: 40, width: 160, height: 22))
    c.setFillColor(col(0xFFFFFF, 0.45)); c.fill(CGRect(x: -45, y: 80, width: 22, height: 330))
    c.restoreGState()
}
bullet(330, 330, 0.95, 0.38); bullet(694, 330, 0.95, -0.38); bullet(512, 380, 1.15, 0)

// Helmet
func helmet() -> CGPath {
    let p = CGMutablePath()
    p.move(to: CGPoint(x: 150, y: 150))
    p.addQuadCurve(to: CGPoint(x: 230, y: 250), control: CGPoint(x: 210, y: 190))
    p.addCurve(to: CGPoint(x: 794, y: 250), control1: CGPoint(x: 230, y: 720), control2: CGPoint(x: 794, y: 720))
    p.addQuadCurve(to: CGPoint(x: 874, y: 150), control: CGPoint(x: 814, y: 190))
    p.addQuadCurve(to: CGPoint(x: 150, y: 150), control: CGPoint(x: 512, y: 230))
    p.closeSubpath(); return p
}
c.setLineJoin(.round)
c.addPath(helmet()); c.setStrokeColor(col(0x0E1626)); c.setLineWidth(44); c.strokePath()
c.saveGState(); c.addPath(helmet()); c.clip()
c.drawLinearGradient(grad(0x6FA8FF, 0x1A4CC0), start: CGPoint(x: 300, y: 600), end: CGPoint(x: 700, y: 150), options: [.drawsBeforeStartLocation, .drawsAfterEndLocation])
c.setFillColor(col(0xFFFFFF, 0.95)); c.fill(CGRect(x: 472, y: 100, width: 80, height: 600))
c.setFillColor(col(0x0E1626, 0.35)); c.fill(CGRect(x: 100, y: 100, width: 900, height: 150))
c.setFillColor(col(0xFFFFFF, 0.35)); c.fillEllipse(in: CGRect(x: 320, y: 400, width: 110, height: 70))
c.restoreGState()

let url = URL(fileURLWithPath: "App/Assets.xcassets/AppIcon.appiconset/icon.png")
let d = CGImageDestinationCreateWithURL(url as CFURL, "public.png" as CFString, 1, nil)!
CGImageDestinationAddImage(d, c.makeImage()!, nil)
CGImageDestinationFinalize(d)
