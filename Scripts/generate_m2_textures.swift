import AppKit
import Foundation

let root = URL(fileURLWithPath: CommandLine.arguments[1])
let outDir = root.appendingPathComponent("RawAssets/Act1/Textures", isDirectory: true)
try FileManager.default.createDirectory(at: outDir, withIntermediateDirectories: true)

func makeFont(_ candidates: [String], size: CGFloat, bold: Bool = false) -> NSFont {
    for name in candidates {
        if let f = NSFont(name: name, size: size) { return f }
    }
    return bold ? NSFont.boldSystemFont(ofSize: size) : NSFont.systemFont(ofSize: size)
}

let sansBold = ["PingFangSC-Semibold", "STHeitiSC-Medium", "HiraginoSansGB-W6"]
let sansReg  = ["PingFangSC-Regular", "STHeitiSC-Light", "HiraginoSansGB-W3"]
let serifReg = ["SongtiSC-Regular", "STSongti-SC-Regular"]
let handFont = ["KaitiSC-Regular", "STKaiti", "SongtiSC-Regular"]
let monoBold = ["Menlo-Bold", "Courier-Bold"]

func renderImage(width: Int, height: Int, filename: String, draw: (CGContext, CGFloat, CGFloat) -> Void) {
    let rep = NSBitmapImageRep(
        bitmapDataPlanes: nil, pixelsWide: width, pixelsHigh: height,
        bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
        colorSpaceName: .calibratedRGB, bytesPerRow: 0, bitsPerPixel: 0
    )!
    rep.size = NSSize(width: width, height: height)
    NSGraphicsContext.saveGraphicsState()
    let rawCtx = NSGraphicsContext(bitmapImageRep: rep)!
    let cg = rawCtx.cgContext
    cg.translateBy(x: 0, y: CGFloat(height))
    cg.scaleBy(x: 1, y: -1)
    NSGraphicsContext.current = NSGraphicsContext(cgContext: cg, flipped: true)
    draw(cg, CGFloat(width), CGFloat(height))
    NSGraphicsContext.restoreGraphicsState()

    let data = rep.representation(using: .png, properties: [:])!
    let dst = outDir.appendingPathComponent(filename)
    try! data.write(to: dst)
    print("Wrote \(dst.path)")
}

func fillRect(_ cg: CGContext, _ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat, _ c: NSColor) {
    cg.setFillColor(c.cgColor); cg.fill(CGRect(x: x, y: y, width: w, height: h))
}
func strokeRect(_ cg: CGContext, _ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat, _ c: NSColor, width: CGFloat = 2) {
    cg.setStrokeColor(c.cgColor); cg.setLineWidth(width); cg.stroke(CGRect(x: x, y: y, width: w, height: h))
}
func drawLine(_ cg: CGContext, _ x1: CGFloat, _ y1: CGFloat, _ x2: CGFloat, _ y2: CGFloat, _ c: NSColor, width: CGFloat = 2, dashed: Bool = false) {
    cg.saveGState(); cg.setStrokeColor(c.cgColor); cg.setLineWidth(width)
    if dashed { cg.setLineDash(phase: 0, lengths: [10, 7]) }
    cg.move(to: CGPoint(x: x1, y: y1)); cg.addLine(to: CGPoint(x: x2, y: y2)); cg.strokePath(); cg.restoreGState()
}
func drawText(_ text: String, x: CGFloat, y: CGFloat, w: CGFloat, h: CGFloat, font: NSFont, color: NSColor, align: NSTextAlignment = .left, lineSpacing: CGFloat = 6) {
    let style = NSMutableParagraphStyle(); style.alignment = align; style.lineSpacing = lineSpacing
    NSAttributedString(string: text, attributes: [.font: font, .foregroundColor: color, .paragraphStyle: style])
        .draw(in: NSRect(x: x, y: y, width: w, height: h))
}
func grain(_ cg: CGContext, _ w: CGFloat, _ h: CGFloat, alpha: CGFloat = 0.035) {
    var seed: UInt64 = 987654321
    func rnd() -> CGFloat {
        seed = seed &* 6364136223846793005 &+ 1442695040888963407
        return CGFloat((seed >> 33) & 0xFFFF) / 65535.0
    }
    for _ in 0..<2400 {
        let rx = rnd() * w, ry = rnd() * h, rs = 1.0 + rnd() * 2.8
        fillRect(cg, rx, ry, rs, rs, rnd() > 0.5 ? NSColor(white: 0.1, alpha: alpha) : NSColor(white: 1.0, alpha: alpha * 0.7))
    }
}

// ------------------------------------------------------------------
// 1. Evacuation Board in Commons (1536 x 1024) — 零人待撤 + 空钉孔 + 物资领用格
// ------------------------------------------------------------------
renderImage(width: 1536, height: 1024, filename: "T_Commons_EvacBoard.png") { cg, w, h in
    fillRect(cg, 0, 0, w, h, NSColor(calibratedRed: 0.14, green: 0.18, blue: 0.19, alpha: 1))
    grain(cg, w, h, alpha: 0.03)
    strokeRect(cg, 24, 24, w - 48, h - 48, NSColor(calibratedRed: 0.34, green: 0.42, blue: 0.43, alpha: 1), width: 6)

    // Left sheet: Port Authority Evacuation Order & Zero-Remaining Roster
    fillRect(cg, 64, 72, 680, 880, NSColor(calibratedRed: 0.90, green: 0.89, blue: 0.84, alpha: 1))
    let ink = NSColor(calibratedRed: 0.12, green: 0.15, blue: 0.17, alpha: 1)
    let sub = NSColor(calibratedRed: 0.34, green: 0.39, blue: 0.41, alpha: 1)
    let red = NSColor(calibratedRed: 0.72, green: 0.16, blue: 0.14, alpha: 0.92)

    fillRect(cg, 64, 72, 680, 108, NSColor(calibratedRed: 0.56, green: 0.16, blue: 0.13, alpha: 1))
    drawText("望潮号 · 紧急撤离令与有效床位核对表", x: 90, y: 102, w: 628, h: 52,
             font: makeFont(sansBold, size: 32, bold: true), color: NSColor.white)
    drawText("事由：轨道碎片击穿外侧散热回路，站长下达各舱撤离令。\n核对口径：按港务有效床位登记册逐舱点名结清。",
             x: 92, y: 204, w: 624, h: 92, font: makeFont(serifReg, size: 23), color: ink, lineSpacing: 8)
    drawLine(cg, 92, 304, 716, 304, ink, width: 2.5)

    let rows = [
        "轴心气闸 / 通讯甲板           有效床位 04     已撤离 04",
        "潮汐大厅 / 轮班宿舍           有效床位 12     已撤离 12",
        "医疗甲板 / 低温诊疗室         有效床位 02     已撤离 02",
        "货运升降井 / 泵房值班         有效床位 06     已撤离 06",
        "第七苗圃（家属床位已暂撤）    有效床位 00     已撤离 00",
    ]
    for (i, r) in rows.enumerated() {
        let yy = 328 + CGFloat(i) * 58
        drawText(r, x: 94, y: yy, w: 620, h: 42, font: makeFont(sansReg, size: 22), color: ink)
        drawLine(cg, 92, yy + 44, 716, yy + 44, NSColor(white: 0.65, alpha: 0.8), width: 1)
    }
    cg.saveGState()
    cg.translateBy(x: 520, y: 740)
    cg.rotate(by: -0.10)
    strokeRect(cg, -185, -52, 370, 104, red, width: 6)
    drawText("港务核验：零人待撤", x: -175, y: -26, w: 350, h: 52,
             font: makeFont(sansBold, size: 36, bold: true), color: red, align: .center)
    cg.restoreGState()
    drawText("站时 00:00 广播循环启动  ·  搜救艇收到报零返航", x: 92, y: 882, w: 624, h: 40,
             font: makeFont(sansReg, size: 21), color: sub)

    // Right top: Empty Nail Hole ("货运组另交转乘单" — MISSING SHEET!)
    fillRect(cg, 804, 88, 668, 300, NSColor(calibratedRed: 0.19, green: 0.24, blue: 0.25, alpha: 1))
    strokeRect(cg, 804, 88, 668, 300, NSColor(calibratedRed: 0.50, green: 0.56, blue: 0.55, alpha: 0.7), width: 3)
    // Metallic empty tack hole
    cg.setFillColor(NSColor(white: 0.06, alpha: 1).cgColor)
    cg.fillEllipse(in: CGRect(x: 1122, y: 120, width: 24, height: 24))
    strokeRect(cg, 940, 162, 390, 48, NSColor(calibratedRed: 0.88, green: 0.68, blue: 0.24, alpha: 0.9), width: 2.5)
    drawText("标签：货运组另交转乘单", x: 948, y: 170, w: 374, h: 36,
             font: makeFont(sansBold, size: 26, bold: true), color: NSColor(calibratedRed: 0.94, green: 0.76, blue: 0.30, alpha: 1), align: .center)
    drawText("［钉孔上什么也没有。临时转乘单未与有效床位表合册。］", x: 836, y: 256, w: 604, h: 86,
             font: makeFont(sansReg, size: 24), color: NSColor(calibratedRed: 0.74, green: 0.82, blue: 0.82, alpha: 0.9), align: .center)

    // Right bottom: 36-month supply tally sheet (应急干粮七吨 — 梁秋逐月划掉 36 格!)
    fillRect(cg, 804, 430, 668, 522, NSColor(calibratedRed: 0.87, green: 0.84, blue: 0.76, alpha: 1))
    drawText("货运组物资袋背面 · 应急干粮七吨（三十六个月领用格）", x: 832, y: 454, w: 616, h: 42,
             font: makeFont(sansBold, size: 24, bold: true), color: ink)
    for row in 0..<3 {
        for col in 0..<12 {
            let bx = 836 + CGFloat(col) * 50
            let by = 524 + CGFloat(row) * 76
            strokeRect(cg, bx, by, 42, 54, ink, width: 1.8)
            // Crossed off monthly tallies (all 36 months crossed!)
            drawLine(cg, bx + 5, by + 6, bx + 37, by + 48, NSColor(calibratedRed: 0.14, green: 0.24, blue: 0.42, alpha: 0.88), width: 3.0)
            drawLine(cg, bx + 37, by + 8, bx + 6, by + 46, NSColor(calibratedRed: 0.14, green: 0.24, blue: 0.42, alpha: 0.88), width: 2.5)
        }
    }
    drawText("梁秋铅笔小字：第 34–36 格旁注“滤芯清洗再用”。\n净水滤芯、补水袋与空气再生备件按月签领，已满三年。",
             x: 834, y: 774, w: 612, h: 160, font: makeFont(handFont, size: 25),
             color: NSColor(calibratedRed: 0.12, green: 0.20, blue: 0.36, alpha: 0.92), lineSpacing: 8)
}

// ------------------------------------------------------------------
// 2. Quarters Height Roster (1024 x 1408) — 合同换签背面 + 六个孩子铅笔身高刻度
// ------------------------------------------------------------------
renderImage(width: 1024, height: 1408, filename: "T_Quarters_Roster.png") { cg, w, h in
    fillRect(cg, 0, 0, w, h, NSColor(calibratedRed: 0.91, green: 0.88, blue: 0.81, alpha: 1))
    grain(cg, w, h, alpha: 0.045)
    let ink = NSColor(calibratedRed: 0.16, green: 0.18, blue: 0.20, alpha: 1)
    let faint = NSColor(calibratedRed: 0.38, green: 0.40, blue: 0.42, alpha: 0.58)
    let pencil = NSColor(calibratedRed: 0.18, green: 0.22, blue: 0.28, alpha: 0.92)
    let red = NSColor(calibratedRed: 0.68, green: 0.18, blue: 0.16, alpha: 0.78)

    // Faded official notice underneath
    strokeRect(cg, 58, 56, w - 116, 178, faint, width: 2.5)
    drawText("东海民用轨道承运合同变更通知（旧页复用）", x: 84, y: 76, w: w - 168, h: 42,
             font: makeFont(sansBold, size: 30, bold: true), color: faint)
    drawText("自本轮换班周期起，第七苗圃轮班工人随行家属床位暂时撤销，\n按床位配发之生活供氧同步停配。",
             x: 84, y: 128, w: w - 168, h: 90, font: makeFont(serifReg, size: 25), color: red, lineSpacing: 8)

    // Hand-drawn vertical height ruler on left + 6 kids' names, parent serials, voiceprints!
    drawText("梁秋手记 · 第七苗圃六个孩子身高与报数声纹册", x: 74, y: 274, w: w - 148, h: 52,
             font: makeFont(handFont, size: 40), color: pencil)
    drawLine(cg, 74, 340, w - 74, 340, pencil, width: 2.5)

    let kids: [(String, String, String, String)] = [
        ("01  小穗", "最初 118 cm → 满三年 135 cm", "母：陆禾（潮汛号）", "报数声纹：清亮，停半拍"),
        ("02  小南", "最初 106 cm → 满三年 124 cm", "父：轮班工号 0217", "报数声纹：尾音微扬"),
        ("03  晏晏", "最初 098 cm → 满三年 115 cm", "母：轮班工号 0304", "报数声纹：喜欢数两遍"),
        ("04  豆子", "最初 091 cm → 满三年 109 cm", "父：轮班工号 0189", "报数声纹：气短，轻声"),
        ("05  虾米", "最初 084 cm → 满三年 102 cm", "父：轮班工号 0411", "报数声纹：爱笑场"),
        ("06  阿照", "最初 072 cm → 满三年 093 cm", "母：轮班工号 0356", "报数声纹：最小，走路偏左"),
    ]
    for (idx, k) in kids.enumerated() {
        let y = 376 + CGFloat(idx) * 142
        // Crayon color mark bar on left
        let colors = [
            NSColor(calibratedRed: 0.85, green: 0.34, blue: 0.28, alpha: 0.85),
            NSColor(calibratedRed: 0.90, green: 0.68, blue: 0.20, alpha: 0.85),
            NSColor(calibratedRed: 0.25, green: 0.65, blue: 0.45, alpha: 0.85),
            NSColor(calibratedRed: 0.24, green: 0.52, blue: 0.82, alpha: 0.85),
            NSColor(calibratedRed: 0.60, green: 0.38, blue: 0.74, alpha: 0.85),
            NSColor(calibratedRed: 0.88, green: 0.52, blue: 0.26, alpha: 0.85),
        ]
        fillRect(cg, 76, y + 6, 18, 96, colors[idx])
        drawText(k.0, x: 116, y: y, w: 280, h: 52, font: makeFont(handFont, size: 44), color: ink)
        drawText(k.1, x: 400, y: y + 8, w: 540, h: 42, font: makeFont(sansBold, size: 27, bold: true), color: pencil)
        drawText("\(k.2)   ｜   \(k.3)", x: 116, y: y + 62, w: 820, h: 42,
                 font: makeFont(sansReg, size: 25), color: NSColor(calibratedRed: 0.28, green: 0.33, blue: 0.35, alpha: 1))
        drawLine(cg, 76, y + 122, w - 76, y + 122, NSColor(white: 0.60, alpha: 0.7), width: 1.5, dashed: true)
    }

    drawText("※ 配合床头演习原带的独立报时声轨，可在公开事故母盘时\n    精准剥离六名儿童声纹，仅保留铁证时刻（00:00 → 00:17）。",
             x: 76, y: 1244, w: w - 152, h: 110, font: makeFont(sansBold, size: 25, bold: true),
             color: NSColor(calibratedRed: 0.14, green: 0.34, blue: 0.37, alpha: 1), lineSpacing: 8)
}

// ------------------------------------------------------------------
// 3. Airlock Locker Inspection Tag (1024 x 768)
// ------------------------------------------------------------------
renderImage(width: 1024, height: 768, filename: "T_Dock_LockerTag.png") { cg, w, h in
    fillRect(cg, 0, 0, w, h, NSColor(calibratedRed: 0.88, green: 0.86, blue: 0.80, alpha: 1))
    grain(cg, w, h, alpha: 0.04)
    let ink = NSColor(calibratedRed: 0.13, green: 0.17, blue: 0.19, alpha: 1)
    fillRect(cg, 0, 0, w, 130, NSColor(calibratedRed: 0.14, green: 0.24, blue: 0.26, alpha: 1))
    drawText("望潮号轴心气闸 · 例行轨道维护与封存工单", x: 56, y: 40, w: w - 112, h: 52,
             font: makeFont(sansBold, size: 36, bold: true), color: NSColor.white)
    drawText("1. 上周：无人姿控完成最近一次近地抬轨（420 km）［已签收］\n\n2. 隔离期状态：外环长距上行损坏，例行靠泊撤销，\n   仅浮标独立电池循环播报“全员撤离”。\n\n3. 本次封存回收工单：取回通讯浮标即返航\n   指派取件人：阿澄（原站内值班报务员）",
             x: 64, y: 184, w: w - 128, h: 480, font: makeFont(serifReg, size: 28), color: ink, lineSpacing: 12)
}

// ------------------------------------------------------------------
// 4. Distributor Panel Schematic (1024 x 768)
// ------------------------------------------------------------------
renderImage(width: 1024, height: 768, filename: "T_Commons_Distributor.png") { cg, w, h in
    fillRect(cg, 0, 0, w, h, NSColor(calibratedRed: 0.08, green: 0.11, blue: 0.12, alpha: 1))
    strokeRect(cg, 24, 24, w - 48, h - 48, NSColor(calibratedRed: 0.34, green: 0.44, blue: 0.45, alpha: 1), width: 4)
    drawText("望潮号主配电台 // PWR-MAIN // 单保险片烧结警示", x: 54, y: 52, w: w - 108, h: 48,
             font: makeFont(sansBold, size: 34, bold: true), color: NSColor(calibratedRed: 0.92, green: 0.72, blue: 0.28, alpha: 1))
    drawLine(cg, 48, 118, w - 48, 118, NSColor(white: 0.35, alpha: 1), width: 2)

    // Left: Medical Green Branch
    fillRect(cg, 64, 160, 420, 460, NSColor(calibratedRed: 0.06, green: 0.18, blue: 0.16, alpha: 1))
    strokeRect(cg, 64, 160, 420, 460, NSColor(calibratedRed: 0.18, green: 0.78, blue: 0.58, alpha: 1), width: 4)
    drawText("A 路 · 低温诊疗室 C-07", x: 90, y: 192, w: 368, h: 48,
             font: makeFont(sansBold, size: 32, bold: true), color: NSColor(calibratedRed: 0.30, green: 0.92, blue: 0.72, alpha: 1))
    drawText("状态：低温维持中\n对象：岑遥（轮机工程师）\n评估：仍可复温唤醒\n\n※ 接通后货运升降井永久离线。",
             x: 90, y: 274, w: 368, h: 310, font: makeFont(sansReg, size: 25), color: NSColor(white: 0.90, alpha: 1), lineSpacing: 12)

    // Right: Relay Amber Branch
    fillRect(cg, 540, 160, 420, 460, NSColor(calibratedRed: 0.19, green: 0.12, blue: 0.06, alpha: 1))
    strokeRect(cg, 540, 160, 420, 460, NSColor(calibratedRed: 0.92, green: 0.56, blue: 0.18, alpha: 1), width: 4)
    drawText("B 路 · 货运升降井 PWR-06", x: 566, y: 192, w: 368, h: 48,
             font: makeFont(sansBold, size: 32, bold: true), color: NSColor(calibratedRed: 0.98, green: 0.72, blue: 0.28, alpha: 1))
    drawText("状态：制动锁定\n尽头：事故母盘与外环天线钥匙\n去向：通往档案库与地面发报\n\n※ 接通后冷眠舱继续低温休眠。",
             x: 566, y: 274, w: 368, h: 310, font: makeFont(sansReg, size: 25), color: NSColor(white: 0.90, alpha: 1), lineSpacing: 12)

    drawText("警告：两侧共用一枚熔断保险片，插入电芯通电瞬间即永久烧结！", x: 54, y: 668, w: w - 108, h: 46,
             font: makeFont(sansBold, size: 26, bold: true), color: NSColor(calibratedRed: 0.95, green: 0.36, blue: 0.26, alpha: 1), align: .center)
}
