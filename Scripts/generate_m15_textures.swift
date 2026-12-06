import AppKit
import Foundation

let root = URL(fileURLWithPath: CommandLine.arguments[1])
let outDir = root.appendingPathComponent("RawAssets/Props/Textures", isDirectory: true)
try FileManager.default.createDirectory(at: outDir, withIntermediateDirectories: true)

func makeFont(_ candidates: [String], size: CGFloat, bold: Bool = false) -> NSFont {
    for name in candidates {
        if let f = NSFont(name: name, size: size) {
            return f
        }
    }
    return bold ? NSFont.boldSystemFont(ofSize: size) : NSFont.systemFont(ofSize: size)
}

let sansBold = ["PingFangSC-Semibold", "STHeitiSC-Medium", "HiraginoSansGB-W6"]
let sansReg  = ["PingFangSC-Regular", "STHeitiSC-Light", "HiraginoSansGB-W3"]
let serifReg = ["SongtiSC-Regular", "STSongti-SC-Regular", "SongtiSC-Bold"]
let handFont = ["KaitiSC-Regular", "STKaiti", "SongtiSC-Regular"]
let monoBold = ["Menlo-Bold", "Courier-Bold"]

func renderImage(width: Int, height: Int, filename: String, draw: (CGContext, CGFloat, CGFloat) -> Void) {
    let rep = NSBitmapImageRep(
        bitmapDataPlanes: nil,
        pixelsWide: width,
        pixelsHigh: height,
        bitsPerSample: 8,
        samplesPerPixel: 4,
        hasAlpha: true,
        isPlanar: false,
        colorSpaceName: .calibratedRGB,
        bytesPerRow: 0,
        bitsPerPixel: 0
    )!
    rep.size = NSSize(width: width, height: height)
    NSGraphicsContext.saveGraphicsState()
    let rawCtx = NSGraphicsContext(bitmapImageRep: rep)!
    let cg = rawCtx.cgContext
    cg.translateBy(x: 0, y: CGFloat(height))
    cg.scaleBy(x: 1, y: -1)
    let flippedCtx = NSGraphicsContext(cgContext: cg, flipped: true)
    NSGraphicsContext.current = flippedCtx
    draw(cg, CGFloat(width), CGFloat(height))
    NSGraphicsContext.restoreGraphicsState()

    let data = rep.representation(using: .png, properties: [:])!
    let dst = outDir.appendingPathComponent(filename)
    try! data.write(to: dst)
    print("Wrote \(dst.path)")
}

func drawText(_ text: String, x: CGFloat, y: CGFloat, w: CGFloat, h: CGFloat, font: NSFont, color: NSColor, align: NSTextAlignment = .left, lineSpacing: CGFloat = 6) {
    let style = NSMutableParagraphStyle()
    style.alignment = align
    style.lineSpacing = lineSpacing
    let attrs: [NSAttributedString.Key: Any] = [
        .font: font,
        .foregroundColor: color,
        .paragraphStyle: style,
    ]
    NSAttributedString(string: text, attributes: attrs).draw(in: NSRect(x: x, y: y, width: w, height: h))
}

func fillRect(_ cg: CGContext, _ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat, _ color: NSColor) {
    cg.setFillColor(color.cgColor)
    cg.fill(CGRect(x: x, y: y, width: w, height: h))
}

func strokeRect(_ cg: CGContext, _ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat, _ color: NSColor, width: CGFloat = 2) {
    cg.setStrokeColor(color.cgColor)
    cg.setLineWidth(width)
    cg.stroke(CGRect(x: x, y: y, width: w, height: h))
}

func drawLine(_ cg: CGContext, _ x1: CGFloat, _ y1: CGFloat, _ x2: CGFloat, _ y2: CGFloat, _ color: NSColor, width: CGFloat = 2, dashed: Bool = false) {
    cg.saveGState()
    cg.setStrokeColor(color.cgColor)
    cg.setLineWidth(width)
    if dashed { cg.setLineDash(phase: 0, lengths: [10, 7]) }
    cg.move(to: CGPoint(x: x1, y: y1))
    cg.addLine(to: CGPoint(x: x2, y: y2))
    cg.strokePath()
    cg.restoreGState()
}

func addPaperGrain(_ cg: CGContext, _ w: CGFloat, _ h: CGFloat, alpha: CGFloat = 0.04) {
    var seed: UInt64 = 123456789
    func nextRand() -> CGFloat {
        seed = seed &* 6364136223846793005 &+ 1442695040888963407
        return CGFloat((seed >> 33) & 0xFFFF) / 65535.0
    }
    for _ in 0..<2600 {
        let rx = nextRand() * w
        let ry = nextRand() * h
        let rs = 1.0 + nextRand() * 3.0
        let shade = nextRand() > 0.5 ? NSColor(white: 0.1, alpha: alpha) : NSColor(white: 1.0, alpha: alpha * 0.8)
        fillRect(cg, rx, ry, rs, rs, shade)
    }
}

// ------------------------------------------------------------
// 1. Old Lanyard ID Pass — FRONT (1024 x 1536)
// ------------------------------------------------------------
renderImage(width: 1024, height: 1536, filename: "T_Pass_Front.png") { cg, w, h in
    fillRect(cg, 0, 0, w, h, NSColor(calibratedRed: 0.90, green: 0.88, blue: 0.82, alpha: 1))
    addPaperGrain(cg, w, h, alpha: 0.035)
    // Header navy-teal industrial band
    fillRect(cg, 0, 0, w, 300, NSColor(calibratedRed: 0.10, green: 0.21, blue: 0.24, alpha: 1))
    fillRect(cg, 0, 300, w, 18, NSColor(calibratedRed: 0.82, green: 0.58, blue: 0.18, alpha: 1))
    // Lanyard slot visual outline at top center
    fillRect(cg, w/2 - 110, 42, 220, 34, NSColor(calibratedRed: 0.04, green: 0.07, blue: 0.08, alpha: 1))
    strokeRect(cg, w/2 - 110, 42, 220, 34, NSColor(white: 0.55, alpha: 0.7), width: 3)

    drawText("东海近地轨道民用局 · 轮班通行证", x: 64, y: 108, w: w - 128, h: 46,
             font: makeFont(sansReg, size: 28), color: NSColor(calibratedRed: 0.76, green: 0.86, blue: 0.86, alpha: 1))
    drawText("望潮号民用转运及检修站", x: 64, y: 168, w: w - 128, h: 74,
             font: makeFont(sansBold, size: 54, bold: true), color: NSColor(white: 0.96, alpha: 1))
    drawText("ORBITAL STATION WANGCHAO · LEO 420 KM", x: 64, y: 244, w: w - 128, h: 36,
             font: makeFont(monoBold, size: 22), color: NSColor(calibratedRed: 0.85, green: 0.67, blue: 0.28, alpha: 1))

    // Left badge emblem / avatar block
    fillRect(cg, 72, 378, 310, 400, NSColor(calibratedRed: 0.17, green: 0.24, blue: 0.25, alpha: 1))
    strokeRect(cg, 72, 378, 310, 400, NSColor(calibratedRed: 0.30, green: 0.38, blue: 0.39, alpha: 1), width: 4)
    // Minimal orbital ring emblem inside badge frame
    cg.setStrokeColor(NSColor(calibratedRed: 0.75, green: 0.83, blue: 0.80, alpha: 0.75).cgColor)
    cg.setLineWidth(5)
    cg.strokeEllipse(in: CGRect(x: 132, y: 452, width: 190, height: 190))
    cg.strokeEllipse(in: CGRect(x: 187, y: 507, width: 80, height: 80))
    drawLine(cg, 227, 452, 227, 642, NSColor(calibratedRed: 0.75, green: 0.83, blue: 0.80, alpha: 0.65), width: 4)
    drawLine(cg, 132, 547, 322, 547, NSColor(calibratedRed: 0.75, green: 0.83, blue: 0.80, alpha: 0.65), width: 4)
    drawText("COMMS / 报务", x: 72, y: 684, w: 310, h: 48,
             font: makeFont(monoBold, size: 28), color: NSColor(calibratedRed: 0.86, green: 0.68, blue: 0.25, alpha: 1), align: .center)

    // Right personnel metadata
    let ink = NSColor(calibratedRed: 0.12, green: 0.16, blue: 0.18, alpha: 1)
    let sub = NSColor(calibratedRed: 0.36, green: 0.42, blue: 0.43, alpha: 1)
    drawText("姓名 / NAME", x: 430, y: 382, w: 520, h: 34, font: makeFont(sansReg, size: 24), color: sub)
    drawText("阿澄", x: 430, y: 418, w: 520, h: 86, font: makeFont(sansBold, size: 70, bold: true), color: ink)
    drawLine(cg, 430, 514, 946, 514, NSColor(white: 0.55, alpha: 0.6), width: 2)

    drawText("岗位 / ASSIGNMENT", x: 430, y: 540, w: 520, h: 34, font: makeFont(sansReg, size: 24), color: sub)
    drawText("站内值班报务员（借调）", x: 430, y: 578, w: 520, h: 52, font: makeFont(sansBold, size: 38, bold: true), color: ink)
    drawLine(cg, 430, 648, 946, 648, NSColor(white: 0.55, alpha: 0.6), width: 2)

    drawText("工号 / SERIAL", x: 430, y: 672, w: 520, h: 34, font: makeFont(sansReg, size: 24), color: sub)
    drawText("WC-COM-0419", x: 430, y: 710, w: 520, h: 52, font: makeFont(monoBold, size: 42), color: ink)

    // Temporary badge stamp + access rows
    fillRect(cg, 72, 838, 880, 118, NSColor(calibratedRed: 0.84, green: 0.80, blue: 0.72, alpha: 1))
    strokeRect(cg, 72, 838, 880, 118, NSColor(calibratedRed: 0.25, green: 0.30, blue: 0.31, alpha: 0.55), width: 2)
    drawText("通行等级：轴心气闸 / 潮汐大厅 / 通信甲板 / 轮班宿舍", x: 98, y: 860, w: 828, h: 42,
             font: makeFont(sansBold, size: 30, bold: true), color: ink)
    drawText("签发单位：东海回收港值班室  ·  原证借出留用", x: 98, y: 906, w: 828, h: 38,
             font: makeFont(sansReg, size: 26), color: sub)

    // Red stamp
    cg.saveGState()
    cg.translateBy(x: 750, y: 1120)
    cg.rotate(by: -0.14)
    strokeRect(cg, -165, -56, 330, 112, NSColor(calibratedRed: 0.72, green: 0.16, blue: 0.14, alpha: 0.82), width: 6)
    drawText("临时轮班凭证", x: -155, y: -26, w: 310, h: 54,
             font: makeFont(sansBold, size: 42, bold: true), color: NSColor(calibratedRed: 0.72, green: 0.16, blue: 0.14, alpha: 0.82), align: .center)
    cg.restoreGState()

    // Barcode / footer
    for i in 0..<46 {
        let bw: CGFloat = (i % 3 == 0) ? 10 : ((i % 2 == 0) ? 5 : 3)
        fillRect(cg, 88 + CGFloat(i) * 18.5, 1300, bw, 118, ink)
    }
    drawText("DONGHAI RECOVERY PORT  //  RETAIN ON PERSON AT ALL TIMES", x: 72, y: 1440, w: 880, h: 40,
             font: makeFont(monoBold, size: 22), color: sub, align: .center)
}

// ------------------------------------------------------------
// 2. Old Lanyard ID Pass — BACK (Curled tape vs Pressed flat)
// ------------------------------------------------------------
func renderPassBack(pressed: Bool, filename: String) {
    renderImage(width: 1024, height: 1536, filename: filename) { cg, w, h in
        fillRect(cg, 0, 0, w, h, NSColor(calibratedRed: 0.88, green: 0.86, blue: 0.80, alpha: 1))
        addPaperGrain(cg, w, h, alpha: 0.04)
        fillRect(cg, 0, 0, w, 170, NSColor(calibratedRed: 0.15, green: 0.24, blue: 0.26, alpha: 1))
        fillRect(cg, w/2 - 110, 42, 220, 34, NSColor(calibratedRed: 0.04, green: 0.07, blue: 0.08, alpha: 1))
        drawText("望潮号换班路线与安全须知", x: 64, y: 98, w: w - 128, h: 52,
                 font: makeFont(sansBold, size: 40, bold: true), color: NSColor(white: 0.94, alpha: 1), align: .center)

        let ink = NSColor(calibratedRed: 0.14, green: 0.18, blue: 0.20, alpha: 1)
        let sub = NSColor(calibratedRed: 0.35, green: 0.40, blue: 0.42, alpha: 1)

        // Route diagram box
        fillRect(cg, 72, 230, 880, 470, NSColor(calibratedRed: 0.84, green: 0.83, blue: 0.77, alpha: 1))
        strokeRect(cg, 72, 230, 880, 470, NSColor(calibratedRed: 0.28, green: 0.34, blue: 0.35, alpha: 0.6), width: 3)
        drawText("东海回收港 → 望潮号 轮班换乘路径", x: 102, y: 256, w: 820, h: 42,
                 font: makeFont(sansBold, size: 32, bold: true), color: ink)

        let stops = ["东海回收港", "静止轴心\n(回收气闸)", "辐条升降\n(低重力过渡)", "旋转生活环\n(潮汐大厅)"]
        for (idx, title) in stops.enumerated() {
            let cx = 175 + CGFloat(idx) * 224
            let cy: CGFloat = 420
            if idx < stops.count - 1 {
                drawLine(cg, cx + 38, cy, cx + 186, cy, NSColor(calibratedRed: 0.16, green: 0.42, blue: 0.44, alpha: 1), width: 6)
            }
            cg.setFillColor(NSColor(calibratedRed: 0.14, green: 0.34, blue: 0.37, alpha: 1).cgColor)
            cg.fillEllipse(in: CGRect(x: cx - 32, y: cy - 32, width: 64, height: 64))
            drawText("\(idx + 1)", x: cx - 32, y: cy - 20, w: 64, h: 40,
                     font: makeFont(monoBold, size: 32), color: NSColor.white, align: .center)
            drawText(title, x: cx - 95, y: cy + 48, w: 190, h: 86,
                     font: makeFont(sansBold, size: 24, bold: true), color: ink, align: .center)
        }
        drawText("※ 班艇停靠不转轴心，乘员沿辐条换乘进入旋转生活环。\n    出电梯后请确认磁力靴锁止。",
                 x: 102, y: 598, w: 820, h: 86, font: makeFont(sansReg, size: 22), color: sub)

        // Printed "临时" line that tape covers
        drawText("证件类别： 临时  ／  轮班代岗", x: 112, y: 816, w: 800, h: 58,
                 font: makeFont(sansBold, size: 44, bold: true), color: NSColor(calibratedRed: 0.25, green: 0.25, blue: 0.25, alpha: 0.55))

        // Masking tape strip across the card
        cg.saveGState()
        cg.translateBy(x: 512, y: 896)
        cg.rotate(by: -0.04)
        // Subtle shadow beneath tape
        fillRect(cg, -410, -76, 820, 162, NSColor(white: 0.0, alpha: 0.16))
        // Cream yellowed medical adhesive tape
        let tapeLen: CGFloat = pressed ? 820 : 690
        fillRect(cg, -412, -84, tapeLen, 160, NSColor(calibratedRed: 0.94, green: 0.89, blue: 0.72, alpha: 0.94))
        strokeRect(cg, -412, -84, tapeLen, 160, NSColor(calibratedRed: 0.72, green: 0.64, blue: 0.46, alpha: 0.6), width: 2)

        // Cen Yao's handwritten blue-black ink message
        let penInk = NSColor(calibratedRed: 0.10, green: 0.19, blue: 0.36, alpha: 0.92)
        let msg = pressed ? "末班到港，叫我接你" : "末班到港，叫我接"
        drawText(msg, x: -372, y: -38, w: 760, h: 92,
                 font: makeFont(handFont, size: 70), color: penInk, align: .left)

        if !pressed {
            // Curled-up folded corner of tape hiding the final "你"
            fillRect(cg, 278, -84, 130, 160, NSColor(calibratedRed: 0.76, green: 0.70, blue: 0.54, alpha: 0.98))
            drawLine(cg, 278, -84, 278, 76, NSColor(white: 0.22, alpha: 0.5), width: 5)
            drawText("◀ 卷起胶带", x: 282, y: -14, w: 124, h: 42,
                     font: makeFont(sansReg, size: 22), color: NSColor(white: 0.28, alpha: 0.85), align: .center)
        }
        cg.restoreGState()

        // Bottom instructions
        drawText(pressed ? "胶带已压平。是岑遥当年留下的字。" : "［按住鼠标左键压平卷起的胶带边缘］",
                 x: 72, y: 1095, w: 880, h: 52,
                 font: makeFont(sansBold, size: 30, bold: true),
                 color: pressed ? NSColor(calibratedRed: 0.14, green: 0.36, blue: 0.38, alpha: 1) : NSColor(calibratedRed: 0.65, green: 0.34, blue: 0.10, alpha: 1),
                 align: .center)

        drawText("遗失请交回潮汐大厅值班台 · 东海母港 29.4°N 125.2°E", x: 72, y: 1380, w: 880, h: 44,
                 font: makeFont(sansReg, size: 26), color: sub, align: .center)
    }
}

renderPassBack(pressed: false, filename: "T_Pass_Back_Curled.png")
renderPassBack(pressed: true,  filename: "T_Pass_Back_Pressed.png")

// ------------------------------------------------------------
// 3. Medical Chart — TOP SHEET (1024 x 1408)
// ------------------------------------------------------------
renderImage(width: 1024, height: 1408, filename: "T_Chart_Top.png") { cg, w, h in
    fillRect(cg, 0, 0, w, h, NSColor(calibratedRed: 0.92, green: 0.91, blue: 0.86, alpha: 1))
    addPaperGrain(cg, w, h, alpha: 0.04)
    let ink = NSColor(calibratedRed: 0.13, green: 0.16, blue: 0.18, alpha: 1)
    let sub = NSColor(calibratedRed: 0.34, green: 0.39, blue: 0.40, alpha: 1)
    let red = NSColor(calibratedRed: 0.68, green: 0.17, blue: 0.15, alpha: 0.88)
    let pen = NSColor(calibratedRed: 0.10, green: 0.20, blue: 0.38, alpha: 0.92)

    // Header
    fillRect(cg, 56, 56, w - 112, 110, NSColor(calibratedRed: 0.15, green: 0.25, blue: 0.27, alpha: 1))
    drawText("望潮号 · 低温诊疗室 C-07 维持与物资交接记录", x: 80, y: 84, w: w - 160, h: 54,
             font: makeFont(sansBold, size: 36, bold: true), color: NSColor.white)
    drawText("表单编号：MED-C07-044  ｜  舱段：医疗甲板  ｜  页次：第 1 联（存根）", x: 64, y: 184, w: w - 128, h: 36,
             font: makeFont(sansReg, size: 24), color: sub)
    drawLine(cg, 56, 232, w - 56, 232, ink, width: 3)

    // Section 1: Cryo status
    drawText("一、低温维持日志", x: 64, y: 254, w: 600, h: 42, font: makeFont(sansBold, size: 32, bold: true), color: ink)
    drawText("舱内人员：岑遥（轮机工程师 · 自主转入低温维持）\n能源方案：断开高耗能系统；太阳翼与蓄电池维持冷眠、净水与空气再生。",
             x: 64, y: 306, w: w - 128, h: 102, font: makeFont(serifReg, size: 25), color: ink, lineSpacing: 10)
    drawLine(cg, 56, 418, w - 56, 418, NSColor(white: 0.55, alpha: 0.7), width: 2)

    // Section 2: Oxygen allocation ledger
    drawText("二、货运回路供氧与拨付明细", x: 64, y: 440, w: 700, h: 42, font: makeFont(sansBold, size: 32, bold: true), color: ink)
    strokeRect(cg, 64, 498, w - 128, 300, ink, width: 2.5)
    fillRect(cg, 64, 498, w - 128, 56, NSColor(calibratedRed: 0.83, green: 0.82, blue: 0.76, alpha: 1))
    drawLine(cg, 64, 554, w - 64, 554, ink, width: 2)
    drawLine(cg, 64, 636, w - 64, 636, NSColor(white: 0.55, alpha: 0.7), width: 1.5)
    drawLine(cg, 64, 718, w - 64, 718, NSColor(white: 0.55, alpha: 0.7), width: 1.5)

    drawText("科目名目                    数量       备注与用途", x: 86, y: 512, w: 850, h: 36,
             font: makeFont(sansBold, size: 26, bold: true), color: ink)
    drawText("温控货（货运供氧配额）       六箱       续领六份生活用氧（第七苗圃）", x: 86, y: 580, w: 860, h: 40,
             font: makeFont(serifReg, size: 27), color: ink)
    drawText("诊疗室低压夜灯               一盏       拨往苗圃 · 理由：怕黑", x: 86, y: 662, w: 860, h: 40,
             font: makeFont(serifReg, size: 27), color: ink)
    drawText("便携折叠转运气囊             两具       存于轮班宿舍工具柜（须留声签领）", x: 86, y: 742, w: 860, h: 40,
             font: makeFont(serifReg, size: 27), color: ink)

    // Handwritten Cen Yao note in margin
    drawText("岑遥批注：\n“家属床位撤了，苗圃生活氧随床位停配，\n  只能挂在温控货六箱名下续领。”",
             x: 84, y: 836, w: 850, h: 150, font: makeFont(handFont, size: 34), color: pen, lineSpacing: 12)

    // Evacuation addendum stamp
    cg.saveGState()
    cg.translateBy(x: 720, y: 1090)
    cg.rotate(by: -0.09)
    strokeRect(cg, -210, -64, 420, 128, red, width: 5)
    drawText("撤离改签：六人转乘", x: -200, y: -44, w: 400, h: 44,
             font: makeFont(sansBold, size: 36, bold: true), color: red, align: .center)
    drawText("港务核对签收栏：［空白］", x: -200, y: 12, w: 400, h: 38,
             font: makeFont(sansReg, size: 28), color: red, align: .center)
    cg.restoreGState()

    // Bottom blue edge peeking out
    fillRect(cg, 56, h - 102, w - 112, 46, NSColor(calibratedRed: 0.17, green: 0.34, blue: 0.56, alpha: 0.88))
    drawText("下页粘有蓝色复写交接底联  ▶  ［点击左键揭开查看］", x: 76, y: h - 94, w: w - 152, h: 34,
             font: makeFont(sansBold, size: 24, bold: true), color: NSColor(calibratedRed: 0.90, green: 0.95, blue: 1.0, alpha: 1), align: .center)
}

// ------------------------------------------------------------
// 4. Medical Chart — BLUE CARBON COPY UNDERNEATH (1024 x 1408)
// ------------------------------------------------------------
renderImage(width: 1024, height: 1408, filename: "T_Chart_Carbon.png") { cg, w, h in
    // Authentic Prussian-blue carbon paper sheet
    fillRect(cg, 0, 0, w, h, NSColor(calibratedRed: 0.14, green: 0.26, blue: 0.44, alpha: 1))
    addPaperGrain(cg, w, h, alpha: 0.06)

    let lightBlue = NSColor(calibratedRed: 0.72, green: 0.85, blue: 0.97, alpha: 0.86)
    let dimBlue   = NSColor(calibratedRed: 0.56, green: 0.72, blue: 0.88, alpha: 0.55)
    let stampBlue = NSColor(calibratedRed: 0.88, green: 0.95, blue: 1.0, alpha: 0.95)

    strokeRect(cg, 52, 52, w - 104, h - 104, dimBlue, width: 3)
    drawText("望潮号 · 撤离当夜物资交接底联（蓝纸复写）", x: 80, y: 88, w: w - 160, h: 48,
             font: makeFont(sansBold, size: 36, bold: true), color: lightBlue)
    drawLine(cg, 72, 154, w - 72, 154, dimBlue, width: 2, dashed: true)

    // Timestamp 00:17 (KEY EVIDENCE!)
    fillRect(cg, 80, 198, 460, 124, NSColor(calibratedRed: 0.10, green: 0.20, blue: 0.36, alpha: 0.9))
    strokeRect(cg, 80, 198, 460, 124, stampBlue, width: 3)
    drawText("站时戳 / STATION TIME", x: 102, y: 212, w: 416, h: 30, font: makeFont(monoBold, size: 22), color: dimBlue)
    drawText("00:17  (+17 MIN)", x: 102, y: 252, w: 430, h: 58, font: makeFont(monoBold, size: 38), color: stampBlue)

    drawText("※ 报零广播播放于 00:00。\n    十七分钟后，站内仍在签收\n    六份儿童应急呼吸面罩。",
             x: 568, y: 204, w: 380, h: 120, font: makeFont(sansReg, size: 23), color: lightBlue, lineSpacing: 6)

    // Transfer items
    drawText("交接品项：儿童用应急呼吸面罩（小号）", x: 84, y: 386, w: 860, h: 48, font: makeFont(serifReg, size: 36), color: stampBlue)
    drawText("签收数量：陆份（6 具）", x: 84, y: 454, w: 860, h: 48, font: makeFont(serifReg, size: 36), color: stampBlue)
    drawText("领用去向：第七苗圃 避难隔舱", x: 84, y: 522, w: 860, h: 48, font: makeFont(serifReg, size: 36), color: stampBlue)
    drawLine(cg, 72, 608, w - 72, 608, dimBlue, width: 2)

    drawText("改签批注：温控货六箱  →  临时转乘六人", x: 84, y: 642, w: 860, h: 48, font: makeFont(sansBold, size: 34, bold: true), color: lightBlue)
    drawText("港务核验合册章：   ［  未 盖 章  ］", x: 84, y: 716, w: 860, h: 48, font: makeFont(sansReg, size: 32), color: dimBlue)

    // Left-handed slanted pressed signature "梁秋"
    strokeRect(cg, 84, 836, 856, 260, dimBlue, width: 2)
    drawText("现场签收人（左手压痕，倾斜可见）：", x: 110, y: 860, w: 800, h: 36, font: makeFont(sansReg, size: 26), color: dimBlue)
    cg.saveGState()
    cg.translateBy(x: 420, y: 985)
    cg.rotate(by: -0.07)
    // Subtle embossed highlight + shadow for raking light legibility
    drawText("梁  秋", x: -162, y: -62, w: 360, h: 120, font: makeFont(handFont, size: 96), color: NSColor(calibratedRed: 0.05, green: 0.12, blue: 0.24, alpha: 0.7))
    drawText("梁  秋", x: -165, y: -65, w: 360, h: 120, font: makeFont(handFont, size: 96), color: NSColor(calibratedRed: 0.84, green: 0.94, blue: 1.0, alpha: 0.88))
    cg.restoreGState()

    drawText("另：宿舍工具柜存折叠气囊两具，柜锁认工程师岑遥留声签名。",
             x: 84, y: 1170, w: 856, h: 80, font: makeFont(sansReg, size: 28), color: lightBlue)
    drawText("CARBON COPY // EVI-0017-CLINIC // 拖动鼠标倾斜角度可细察压痕",
             x: 84, y: 1296, w: 856, h: 38, font: makeFont(monoBold, size: 22), color: dimBlue, align: .center)
}

// ------------------------------------------------------------
// 5. Towline Name Tag (1024 x 512)
// ------------------------------------------------------------
renderImage(width: 1024, height: 512, filename: "T_Towline_Tag.png") { cg, w, h in
    fillRect(cg, 0, 0, w, h, NSColor(calibratedRed: 0.88, green: 0.74, blue: 0.24, alpha: 1))
    addPaperGrain(cg, w, h, alpha: 0.04)
    let ink = NSColor(calibratedRed: 0.11, green: 0.12, blue: 0.12, alpha: 1)
    fillRect(cg, 0, 0, w, 92, ink)
    drawText("救生柜 #02 · 双锁牵引绳（防滑改装）", x: 48, y: 20, w: w - 96, h: 52,
             font: makeFont(sansBold, size: 40, bold: true), color: NSColor(calibratedRed: 0.96, green: 0.82, blue: 0.28, alpha: 1))

    drawText("使用人标记：梁秋（教幼儿打结用）", x: 52, y: 132, w: w - 104, h: 62,
             font: makeFont(sansBold, size: 46, bold: true), color: ink)
    drawLine(cg, 52, 214, w - 52, 214, ink, width: 3)
    drawText("• 全长每隔一米打有一处防滑单结，便于低温湿手抓握。\n• 第二枚黄铜锁爪已由岑遥缠绕防滑带（适配左手旧伤单手扣合）。",
             x: 52, y: 242, w: w - 104, h: 170, font: makeFont(sansReg, size: 32), color: ink, lineSpacing: 14)
    drawText("WANGCHAO RESCUE GEAR // DUAL-LOCK CARABINER", x: 52, y: 444, w: w - 104, h: 36,
             font: makeFont(monoBold, size: 24), color: NSColor(white: 0.22, alpha: 0.85))
}
