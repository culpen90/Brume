import AppKit

let base = URL(fileURLWithPath: "browser/branding/tb-release", isDirectory: true)
let svg = base.appendingPathComponent("content/about-logo.svg")
let mark = NSImage(contentsOf: svg)!
let fm = FileManager.default
let temp = fm.temporaryDirectory.appendingPathComponent(UUID().uuidString + ".iconset")
try fm.createDirectory(at: temp, withIntermediateDirectories: true)
defer { try? fm.removeItem(at: temp) }

func png(_ n: Int, tile: Bool) throws -> Data {
    let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: n, pixelsHigh: n,
        bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
        colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    NSGraphicsContext.saveGraphicsState()
    defer { NSGraphicsContext.restoreGraphicsState() }
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: bitmap)
    let ctx = NSGraphicsContext.current!.cgContext
    ctx.scaleBy(x: CGFloat(n) / 1024, y: CGFloat(n) / 1024)
    ctx.interpolationQuality = .high
    if tile {
        let rect = NSRect(x: 100, y: 100, width: 824, height: 824)
        let box = NSBezierPath(roundedRect: rect, xRadius: 185, yRadius: 185)
        ctx.saveGState()
        ctx.setShadow(offset: CGSize(width: 0, height: -12), blur: 23,
                      color: NSColor.black.withAlphaComponent(0.28).cgColor)
        NSColor.black.setFill()
        box.fill()
        ctx.restoreGState()
        NSGradient(starting: NSColor(srgbRed: 0.065, green: 0.33, blue: 0.4, alpha: 1),
                   ending: NSColor(srgbRed: 0.027, green: 0.095, blue: 0.17, alpha: 1))!
            .draw(in: box, angle: -78)
        NSColor.white.withAlphaComponent(0.18).setStroke()
        box.lineWidth = 3
        box.stroke()
    }
    let margin: CGFloat = tile ? 158 : 0
    mark.draw(in: NSRect(x: margin, y: margin, width: 1024 - 2 * margin, height: 1024 - 2 * margin))
    return bitmap.representation(using: .png, properties: [:])!
}

for size in [16, 32, 128, 256, 512] {
    for scale in [1, 2] {
        let suffix = scale == 1 ? "" : "@2x"
        try png(size * scale, tile: true).write(
            to: temp.appendingPathComponent("icon_\(size)x\(size)\(suffix).png"))
    }
}
for size in [16, 22, 24, 32, 48, 64, 128, 256] {
    try png(size, tile: true).write(to: base.appendingPathComponent("default\(size).png"))
}
for (size, suffix) in [(192, ""), (384, "@2x")] {
    try png(size, tile: false).write(to: base.appendingPathComponent("content/about-logo\(suffix).png"))
}
let proc = Process()
proc.executableURL = URL(fileURLWithPath: "/usr/bin/iconutil")
proc.arguments = ["-c", "icns", "-o", base.appendingPathComponent("firefox.icns").path, temp.path]
try proc.run()
proc.waitUntilExit()
exit(proc.terminationStatus)
