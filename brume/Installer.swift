import AppKit

let destination = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
let scene = NSImage(contentsOfFile: "browser/components/abouttor/content/coast.svg")!
let width = 680
let height = 408

func centered(_ text: String, y: CGFloat, size: CGFloat, weight: NSFont.Weight, color: NSColor) {
    let label = NSAttributedString(string: text, attributes: [
        .font: NSFont.systemFont(ofSize: size, weight: weight),
        .foregroundColor: color,
    ])
    label.draw(at: NSPoint(x: (CGFloat(width) - label.size().width) / 2, y: y))
}

for scale in [1, 2] {
    let bitmap = NSBitmapImageRep(
        bitmapDataPlanes: nil, pixelsWide: width * scale, pixelsHigh: height * scale,
        bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
        colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: bitmap)
    let context = NSGraphicsContext.current!.cgContext
    context.scaleBy(x: CGFloat(scale), y: CGFloat(scale))
    context.interpolationQuality = .high
    scene.draw(in: NSRect(x: 0, y: 0, width: width, height: height))

    centered("Install Brume", y: 335, size: 29, weight: .semibold, color: .white)
    centered("Drag Brume to the Applications folder.", y: 307, size: 15, weight: .regular,
             color: NSColor(srgbRed: 0.82, green: 0.94, blue: 0.95, alpha: 1))
    let arrow = NSBezierPath()
    arrow.move(to: NSPoint(x: 305, y: 236))
    arrow.line(to: NSPoint(x: 375, y: 236))
    arrow.move(to: NSPoint(x: 360, y: 251))
    arrow.line(to: NSPoint(x: 375, y: 236))
    arrow.line(to: NSPoint(x: 360, y: 221))
    arrow.lineWidth = 4
    arrow.lineCapStyle = .round
    arrow.lineJoinStyle = .round
    NSColor(srgbRed: 0.59, green: 0.96, blue: 0.87, alpha: 1).setStroke()
    arrow.stroke()
    NSGraphicsContext.restoreGraphicsState()
    bitmap.size = NSSize(width: width, height: height)
    let name = scale == 1 ? "install.png" : "install@2x.png"
    try bitmap.representation(using: .png, properties: [:])!.write(
        to: destination.appendingPathComponent(name))
}
