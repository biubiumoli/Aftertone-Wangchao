import AppKit
import CoreGraphics
import Foundation

let root = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent().appendingPathComponent("RawAssets/M3/Textures").path
try? FileManager.default.createDirectory(atPath: root, withIntermediateDirectories: true)

func makeCanvas(_ w: Int, _ h: Int, draw: (CGContext, CGFloat, CGFloat) -> Void) -> Data? {
    guard let rep = NSBitmapImageRep(
        bitmapDataPlanes: nil, pixelsWide: w, pixelsHigh: h,
        bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
        colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0
    ) else { return nil }
    guard let rawCtx = NSGraphicsContext(bitmapImageRep: rep) else { return nil }
    let cg = rawCtx.cgContext
    cg.saveGState()
    cg.translateBy(x: 0, y: CGFloat(h))
    cg.scaleBy(x: 1, y: -1)
    let flippedCtx = NSGraphicsContext(cgContext: cg, flipped: true)
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = flippedCtx
    draw(cg, CGFloat(w), CGFloat(h))
    NSGraphicsContext.restoreGraphicsState()
    cg.restoreGState()
    return rep.representation(using: .png, properties: [:])
}

func fontCN(_ size: CGFloat, bold: Bool = false) -> NSFont {
    let name = bold ? "PingFangSC-Semibold" : "PingFangSC-Regular"
    return NSFont(name: name, size: size) ?? NSFont.systemFont(ofSize: size, weight: bold ? .semibold : .regular)
}

func drawText(_ str: String, x: CGFloat, y: CGFloat, w: CGFloat, h: CGFloat, size: CGFloat,
              color: NSColor, bold: Bool = false, align: NSTextAlignment = .left, lineSpacing: CGFloat = 6) {
    let p = NSMutableParagraphStyle()
    p.alignment = align
    p.lineSpacing = lineSpacing
    let attrs: [NSAttributedString.Key: Any] = [
        .font: fontCN(size, bold: bold),
        .foregroundColor: color,
        .paragraphStyle: p
    ]
    NSAttributedString(string: str, attributes: attrs).draw(in: NSRect(x: x, y: y, width: w, height: h))
}

func savePNG(_ name: String, _ data: Data?) {
    guard let d = data else { fatalError("Failed to render \(name)") }
    try! d.write(to: URL(fileURLWithPath: "\(root)/\(name)"))
    print("Generated \(name) (\(d.count) bytes)")
}

// 1. T_Pumps_Hydraulics.png (1440 x 960) - Scheme B Dual-Cylinder Leak Balancing Schematic
savePNG("T_Pumps_Hydraulics.png", makeCanvas(1440, 960) { cg, w, h in
    NSColor(red: 0.08, green: 0.11, blue: 0.12, alpha: 1).setFill()
    cg.fill(CGRect(x: 0, y: 0, width: w, height: h))

    // Header bar
    NSColor(red: 0.12, green: 0.22, blue: 0.23, alpha: 1).setFill()
    cg.fill(CGRect(x: 0, y: 0, width: w, height: 136))
    drawText("望潮号潮汐泵房 // HYD-04 // 双缸压差均压台", x: 56, y: 40, w: w - 112, h: 72,
             size: 46, color: NSColor(red: 0.44, green: 0.92, blue: 0.82, alpha: 1), bold: true)

    // Outer frame
    NSColor(red: 0.28, green: 0.42, blue: 0.44, alpha: 1).setStroke()
    cg.setLineWidth(4)
    cg.stroke(CGRect(x: 34, y: 164, width: w - 68, height: h - 198))

    // Tank A, Tank B, Bypass schematic boxes
    let boxes: [(CGFloat, String, String, NSColor)] = [
        (82,  "主缸 A · 高压侧", "初始 8.0 MPa（顶格闭锁）\n目标：4.0 MPa", NSColor(red: 0.95, green: 0.56, blue: 0.24, alpha: 1)),
        (522, "副缸 B · 低压侧", "初始 0.0 MPa（见底）\n目标：4.0 MPa", NSColor(red: 0.26, green: 0.88, blue: 0.72, alpha: 1)),
        (962, "旁通回路 · 泄压警报", "状态：旁通阀漏气嘶响！\n目标：先关阀再排空至 0.0", NSColor(red: 0.94, green: 0.30, blue: 0.24, alpha: 1))
    ]
    for (bx, title, body, col) in boxes {
        NSColor(red: 0.11, green: 0.15, blue: 0.16, alpha: 1).setFill()
        cg.fill(CGRect(x: bx, y: 206, width: 396, height: 320))
        col.setStroke()
        cg.setLineWidth(4)
        cg.stroke(CGRect(x: bx, y: 206, width: 396, height: 320))
        drawText(title, x: bx + 24, y: 232, w: 348, h: 52, size: 32, color: col, bold: true)
        drawText(body, x: bx + 24, y: 312, w: 348, h: 170, size: 28, color: NSColor(white: 0.90, alpha: 1), lineSpacing: 12)
    }

    // Steps footer
    NSColor(red: 0.12, green: 0.18, blue: 0.19, alpha: 1).setFill()
    cg.fill(CGRect(x: 82, y: 572, width: w - 164, height: 300))
    drawText("标准均压解锁步骤（分流阀联锁条件）", x: 116, y: 600, w: w - 232, h: 50,
             size: 34, color: NSColor(red: 0.96, green: 0.82, blue: 0.38, alpha: 1), bold: true)
    drawText("1. 先关闭旁通漏气支路，止住高压液压油向外泄压。\n2. 排空旁通回流罐残留油压，使旁通表归零（0.0 MPa）。\n3. 操作阶梯卸荷阀，将主缸 A 液压匀速导入副缸 B，令两缸齐平于 4.0 MPa 红线。\n※ 双缸对齐且旁通归零瞬间，右侧储气分流阀机械联锁自动解除。",
             x: 116, y: 668, w: w - 232, h: 190, size: 28, color: NSColor(white: 0.90, alpha: 1), lineSpacing: 10)
})

// 2. T_Pumps_Diverter.png (1440 x 960) - Yellow Emergency Diverter Manifold Warning Plate
savePNG("T_Pumps_Diverter.png", makeCanvas(1440, 960) { cg, w, h in
    NSColor(red: 0.10, green: 0.12, blue: 0.12, alpha: 1).setFill()
    cg.fill(CGRect(x: 0, y: 0, width: w, height: h))

    // Hazard top stripe
    NSColor(red: 0.88, green: 0.66, blue: 0.14, alpha: 1).setFill()
    cg.fill(CGRect(x: 0, y: 0, width: w, height: 146))
    drawText("开舱转运专用气罐 // 单次保压分流阀", x: 56, y: 42, w: w - 112, h: 72,
             size: 50, color: NSColor(red: 0.08, green: 0.09, blue: 0.09, alpha: 1), bold: true)

    // Left card: Well
    NSColor(red: 0.10, green: 0.22, blue: 0.26, alpha: 1).setFill()
    cg.fill(CGRect(x: 68, y: 196, width: 620, height: 500))
    NSColor(red: 0.30, green: 0.78, blue: 0.94, alpha: 1).setStroke()
    cg.setLineWidth(6)
    cg.stroke(CGRect(x: 68, y: 196, width: 620, height: 500))
    drawText("左路 · 检修井底", x: 108, y: 234, w: 540, h: 60, size: 42,
             color: NSColor(red: 0.42, green: 0.88, blue: 1.0, alpha: 1), bold: true)
    drawText("拾音特征：成年人咳嗽与扳手敲壁\n受困人员：保育员 梁秋\n\n选择后果：\n恢复井口保压，可取双锁牵引绳操作绞盘\n亲手拉出梁秋；但苗圃内圈三名儿童将\n失去直接转运所需的气压。",
             x: 108, y: 312, w: 540, h: 375, size: 26, color: NSColor(white: 0.92, alpha: 1), lineSpacing: 10)

    // Right card: Nursery
    NSColor(red: 0.22, green: 0.16, blue: 0.08, alpha: 1).setFill()
    cg.fill(CGRect(x: 752, y: 196, width: 620, height: 500))
    NSColor(red: 0.96, green: 0.74, blue: 0.28, alpha: 1).setStroke()
    cg.setLineWidth(6)
    cg.stroke(CGRect(x: 752, y: 196, width: 620, height: 500))
    drawText("右路 · 第七苗圃", x: 792, y: 234, w: 540, h: 60, size: 42,
             color: NSColor(red: 0.98, green: 0.80, blue: 0.34, alpha: 1), bold: true)
    drawText("拾音特征：六根小手指轻点钢板\n受困人员：六名轮班职工子女\n\n选择后果：\n立即稳住苗圃内外两圈气压，六名孩子\n均可直接撤离；但检修井气柱排空，\n梁秋将无法离开泵井。",
             x: 792, y: 312, w: 540, h: 375, size: 26, color: NSColor(white: 0.92, alpha: 1), lineSpacing: 10)

    drawText("警告：保压灯只够亮一次！切换 [Q] 接触拾音贴近南侧双管监听两侧回响后再落铅封。",
             x: 68, y: 760, w: w - 136, h: 120, size: 32,
             color: NSColor(red: 0.98, green: 0.44, blue: 0.34, alpha: 1), bold: true, align: .center)
})

// 3. T_Garden_WhaleMural.png (2048 x 1152) - Hand-painted White Whale + 6 Colored Portholes + 3-Year Height Marks
savePNG("T_Garden_WhaleMural.png", makeCanvas(2048, 1152) { cg, w, h in
    // Chalkboard dark slate nursery wall
    NSColor(red: 0.09, green: 0.11, blue: 0.14, alpha: 1).setFill()
    cg.fill(CGRect(x: 0, y: 0, width: w, height: h))

    // Subtle starry night crayon dots
    let stars: [(CGFloat, CGFloat, CGFloat)] = [
        (160, 140, 6), (310, 95, 5), (520, 165, 8), (740, 110, 6), (980, 140, 9),
        (1190, 95, 5), (1380, 160, 7), (240, 290, 5), (1440, 290, 6), (420, 240, 4),
        (860, 200, 5), (1090, 220, 6), (620, 120, 4), (1280, 210, 5)
    ]
    NSColor(red: 0.98, green: 0.92, blue: 0.64, alpha: 0.85).setFill()
    for (sx, sy, sr) in stars {
        cg.fillEllipse(in: CGRect(x: sx - sr, y: sy - sr, width: sr * 2, height: sr * 2))
    }

    // Gentle white chalk whale silhouette swimming left-to-right across the wall
    let whale = CGMutablePath()
    whale.move(to: CGPoint(x: 210, y: 660))
    whale.addCurve(to: CGPoint(x: 680, y: 310), control1: CGPoint(x: 180, y: 400), control2: CGPoint(x: 420, y: 300))
    whale.addCurve(to: CGPoint(x: 1210, y: 580), control1: CGPoint(x: 960, y: 320), control2: CGPoint(x: 1120, y: 450))
    // Tail fluke
    whale.addCurve(to: CGPoint(x: 1420, y: 430), control1: CGPoint(x: 1290, y: 560), control2: CGPoint(x: 1360, y: 460))
    whale.addCurve(to: CGPoint(x: 1345, y: 615), control1: CGPoint(x: 1410, y: 530), control2: CGPoint(x: 1370, y: 585))
    whale.addCurve(to: CGPoint(x: 1445, y: 740), control1: CGPoint(x: 1390, y: 660), control2: CGPoint(x: 1445, y: 700))
    whale.addCurve(to: CGPoint(x: 1190, y: 680), control1: CGPoint(x: 1350, y: 745), control2: CGPoint(x: 1265, y: 705))
    // Belly curve back to mouth
    whale.addCurve(to: CGPoint(x: 650, y: 830), control1: CGPoint(x: 1050, y: 785), control2: CGPoint(x: 840, y: 840))
    whale.addCurve(to: CGPoint(x: 210, y: 660), control1: CGPoint(x: 410, y: 820), control2: CGPoint(x: 235, y: 760))
    whale.closeSubpath()

    NSColor(red: 0.89, green: 0.91, blue: 0.93, alpha: 0.92).setFill()
    cg.addPath(whale)
    cg.fillPath()
    NSColor(red: 0.97, green: 0.98, blue: 0.99, alpha: 1).setStroke()
    cg.setLineWidth(10)
    cg.addPath(whale)
    cg.strokePath()

    // Whale gentle smiling mouth & eye (valve cap reminder!)
    NSColor(red: 0.14, green: 0.22, blue: 0.28, alpha: 1).setFill()
    cg.fillEllipse(in: CGRect(x: 315, y: 545, width: 32, height: 32))
    NSColor(red: 0.20, green: 0.34, blue: 0.42, alpha: 1).setStroke()
    cg.setLineWidth(6)
    cg.move(to: CGPoint(x: 212, y: 665))
    cg.addQuadCurve(to: CGPoint(x: 390, y: 675), control: CGPoint(x: 300, y: 715))
    cg.strokePath()

    // Warm glowing room drawn inside whale's belly + 6 colored crayon portholes!
    NSColor(red: 0.20, green: 0.25, blue: 0.30, alpha: 0.22).setFill()
    cg.fill(CGRect(x: 425, y: 470, width: 640, height: 245))
    let portholeColors: [NSColor] = [
        NSColor(red: 0.94, green: 0.38, blue: 0.32, alpha: 1),
        NSColor(red: 0.96, green: 0.72, blue: 0.26, alpha: 1),
        NSColor(red: 0.34, green: 0.82, blue: 0.56, alpha: 1),
        NSColor(red: 0.30, green: 0.74, blue: 0.94, alpha: 1),
        NSColor(red: 0.68, green: 0.50, blue: 0.92, alpha: 1),
        NSColor(red: 0.95, green: 0.54, blue: 0.74, alpha: 1)
    ]
    for (idx, col) in portholeColors.enumerated() {
        let px = 470 + CGFloat(idx) * 96
        let py: CGFloat = 560
        NSColor(red: 0.98, green: 0.94, blue: 0.78, alpha: 1).setFill()
        cg.fillEllipse(in: CGRect(x: px - 32, y: py - 32, width: 64, height: 64))
        col.setStroke()
        cg.setLineWidth(9)
        cg.strokeEllipse(in: CGRect(x: px - 32, y: py - 32, width: 64, height: 64))
        // Tiny smiling stick child head inside each porthole
        NSColor(red: 0.18, green: 0.20, blue: 0.24, alpha: 1).setFill()
        cg.fillEllipse(in: CGRect(x: px - 10, y: py - 14, width: 20, height: 20))
        cg.setLineWidth(4)
        NSColor(red: 0.18, green: 0.20, blue: 0.24, alpha: 1).setStroke()
        cg.move(to: CGPoint(x: px, y: py + 6)); cg.addLine(to: CGPoint(x: px, y: py + 24))
        cg.strokePath()
    }

    // Chalk caption under whale pointing to the secret slingBag clue
    drawText("“鲸的肚子里是带窗的房间 · 宿舍工具柜底下，会呼吸的白鲸”", x: 160, y: 920, w: 1260, h: 72,
             size: 36, color: NSColor(red: 0.94, green: 0.92, blue: 0.80, alpha: 0.92), bold: false)

    // Right panel: 6 vertical crayon height growth marks over 3 years ("满三年")
    NSColor(red: 0.14, green: 0.17, blue: 0.20, alpha: 1).setFill()
    cg.fill(CGRect(x: 1520, y: 86, width: 472, height: 980))
    NSColor(red: 0.42, green: 0.50, blue: 0.54, alpha: 0.6).setStroke()
    cg.setLineWidth(3)
    cg.stroke(CGRect(x: 1520, y: 86, width: 472, height: 980))

    drawText("门边身高刻度 · 满三年", x: 1554, y: 118, w: 404, h: 52, size: 36,
             color: NSColor(red: 0.98, green: 0.86, blue: 0.52, alpha: 1), bold: true)

    let kids: [(String, CGFloat, NSColor)] = [
        ("小穗", 230, portholeColors[0]),
        ("小南", 345, portholeColors[1]),
        ("晏晏", 460, portholeColors[2]),
        ("豆子", 575, portholeColors[3]),
        ("虾米", 690, portholeColors[4]),
        ("阿照", 805, portholeColors[5])
    ]
    for (kname, ky, kcol) in kids {
        kcol.setStroke()
        cg.setLineWidth(6)
        cg.move(to: CGPoint(x: 1560, y: ky + 36))
        cg.addLine(to: CGPoint(x: 1940, y: ky + 36))
        cg.strokePath()
        // 3 yearly tick notches
        for yr in 0..<3 {
            let tx = 1720 + CGFloat(yr) * 72
            cg.move(to: CGPoint(x: tx, y: ky + 16))
            cg.addLine(to: CGPoint(x: tx, y: ky + 56))
            cg.strokePath()
        }
        drawText(kname, x: 1560, y: ky - 8, w: 150, h: 46, size: 34, color: kcol, bold: true)
    }
    drawText("梁秋记：六把小椅子都长高了一截", x: 1554, y: 960, w: 404, h: 60, size: 26,
             color: NSColor(white: 0.82, alpha: 1))
})

// 4. T_Garden_ResonancePanel.png (1280 x 880) - ACU/12 Acoustic Coupler CRT Faceplate
savePNG("T_Garden_ResonancePanel.png", makeCanvas(1280, 880) { cg, w, h in
    NSColor(red: 0.06, green: 0.09, blue: 0.08, alpha: 1).setFill()
    cg.fill(CGRect(x: 0, y: 0, width: w, height: h))
    NSColor(red: 0.16, green: 0.44, blue: 0.30, alpha: 1).setStroke()
    cg.setLineWidth(6)
    cg.stroke(CGRect(x: 24, y: 24, width: w - 48, height: h - 48))

    drawText("ACU / 12 · 隔门声纹耦合器", x: 56, y: 54, w: w - 112, h: 66, size: 46,
             color: NSColor(red: 0.36, green: 0.96, blue: 0.64, alpha: 1), bold: true)

    // Phosphor oscilloscope box
    NSColor(red: 0.03, green: 0.14, blue: 0.09, alpha: 1).setFill()
    cg.fill(CGRect(x: 64, y: 146, width: w - 128, height: 360))
    NSColor(red: 0.12, green: 0.38, blue: 0.24, alpha: 0.5).setStroke()
    cg.setLineWidth(2)
    for gx in stride(from: 64, through: Int(w - 64), by: 80) {
        cg.move(to: CGPoint(x: CGFloat(gx), y: 146)); cg.addLine(to: CGPoint(x: CGFloat(gx), y: 506))
    }
    for gy in stride(from: 146, through: 506, by: 60) {
        cg.move(to: CGPoint(x: 64, y: CGFloat(gy))); cg.addLine(to: CGPoint(x: w - 64, y: CGFloat(gy)))
    }
    cg.strokePath()

    // Draw sample glowing sine wave
    NSColor(red: 0.34, green: 0.98, blue: 0.66, alpha: 1).setStroke()
    cg.setLineWidth(5)
    for i in 0...200 {
        let frac = CGFloat(i) / 200.0
        let px = 74 + frac * (w - 148)
        let py = 326 - 95 * sin(frac * .pi * 8.0) - 24 * sin(frac * .pi * 16.0 + 0.5)
        if i == 0 { cg.move(to: CGPoint(x: px, y: py)) } else { cg.addLine(to: CGPoint(x: px, y: py)) }
    }
    cg.strokePath()

    drawText("步骤 1：对齐双通道频率与相位，消除钢板差频杂音\n步骤 2：按门内孩子的约定手动回敲「三短一长」（· · · ━）",
             x: 64, y: 556, w: w - 128, h: 140, size: 34, color: NSColor(white: 0.88, alpha: 1), lineSpacing: 14)
    drawText("“我们每次进门都敲这个。我们也想知道，外面是谁。”",
             x: 64, y: 742, w: w - 128, h: 64, size: 32,
             color: NSColor(red: 0.96, green: 0.84, blue: 0.46, alpha: 1))
})

// 5. T_Cradle_Manifest.png (1024 x 1280) - Boarding Manifest & Harbor Correction Form
savePNG("T_Cradle_Manifest.png", makeCanvas(1024, 1280) { cg, w, h in
    NSColor(red: 0.93, green: 0.91, blue: 0.86, alpha: 1).setFill()
    cg.fill(CGRect(x: 0, y: 0, width: w, height: h))
    NSColor(red: 0.11, green: 0.25, blue: 0.27, alpha: 1).setFill()
    cg.fill(CGRect(x: 0, y: 0, width: w, height: 150))
    drawText("东海回收港 · 逃生艇乘员与复搜更正单", x: 52, y: 46, w: w - 104, h: 70, size: 42,
             color: NSColor.white, bold: true)

    drawText("航次编号：WCH-POD04 // 近地轨道 420 km 返航\n核对人：望潮号原值班报务员 阿澄",
             x: 56, y: 188, w: w - 112, h: 110, size: 30, color: NSColor(white: 0.18, alpha: 1), lineSpacing: 10)

    // Grid lines for crew manifest
    NSColor(white: 0.55, alpha: 1).setStroke()
    cg.setLineWidth(2)
    for row in 0..<8 {
        let ry = 340 + CGFloat(row) * 72
        cg.move(to: CGPoint(x: 56, y: ry)); cg.addLine(to: CGPoint(x: w - 56, y: ry))
        drawText(String(format: "%02d.", row + 1), x: 64, y: ry - 48, w: 68, h: 42, size: 28,
                 color: NSColor(white: 0.35, alpha: 1), bold: true)
    }
    cg.strokePath()

    // Bottom harbor correction counter-signature box
    NSColor(red: 0.85, green: 0.89, blue: 0.92, alpha: 1).setFill()
    cg.fill(CGRect(x: 56, y: 928, width: w - 112, height: 286))
    NSColor(red: 0.14, green: 0.34, blue: 0.42, alpha: 1).setStroke()
    cg.setLineWidth(4)
    cg.stroke(CGRect(x: 56, y: 928, width: w - 112, height: 286))
    drawText("港务署复搜联签栏（附 00:17 蓝纸交接底联）", x: 84, y: 956, w: w - 168, h: 48, size: 32,
             color: NSColor(red: 0.10, green: 0.26, blue: 0.34, alpha: 1), bold: true)
    drawText("在场人一（潮汛号船长）： 陆禾  [已实名撤回报零]\n在场人二（原值班报务员）： ______________（待联签）",
             x: 84, y: 1034, w: w - 168, h: 140, size: 30, color: NSColor(white: 0.16, alpha: 1), lineSpacing: 18)
})

// 6. T_Cradle_LaunchPanel.png (1280 x 800) - Escape Pod Departure Console
savePNG("T_Cradle_LaunchPanel.png", makeCanvas(1280, 800) { cg, w, h in
    NSColor(red: 0.08, green: 0.11, blue: 0.12, alpha: 1).setFill()
    cg.fill(CGRect(x: 0, y: 0, width: w, height: h))
    NSColor(red: 0.14, green: 0.72, blue: 0.56, alpha: 1).setStroke()
    cg.setLineWidth(8)
    cg.stroke(CGRect(x: 26, y: 26, width: w - 52, height: h - 52))

    drawText("POD-04 // 逃生艇离港闭锁终端", x: 64, y: 66, w: w - 128, h: 72, size: 50,
             color: NSColor(red: 0.34, green: 0.94, blue: 0.74, alpha: 1), bold: true)
    drawText("返回目标：东海回收港 · 海面回收区\n发射窗口：单次轨道离泊（解锁后不可逆）\n\n离港前请核对：\n• 乘员舱已全部就座并系紧着陆背带\n• 港务复搜更正单联签 / 潮汛号舷侧信号灯（如有）",
             x: 64, y: 184, w: w - 128, h: 410, size: 34, color: NSColor(white: 0.90, alpha: 1), lineSpacing: 16)
    NSColor(red: 0.12, green: 0.34, blue: 0.28, alpha: 1).setFill()
    cg.fill(CGRect(x: 64, y: 626, width: w - 128, height: 102))
    drawText("按 [E] 执行最后清点与离港程序", x: 64, y: 652, w: w - 128, h: 56, size: 38,
             color: NSColor(red: 0.48, green: 1.0, blue: 0.82, alpha: 1), bold: true, align: .center)
})
