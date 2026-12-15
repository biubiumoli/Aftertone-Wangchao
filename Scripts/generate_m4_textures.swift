import AppKit
import CoreGraphics
import Foundation

let root = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent().appendingPathComponent("RawAssets/M4/Textures").path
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

// 1. T_Lift_BreakerPanel.png (1440 x 960)
savePNG("T_Lift_BreakerPanel.png", makeCanvas(1440, 960) { cg, w, h in
    NSColor(red: 0.08, green: 0.10, blue: 0.11, alpha: 1).setFill()
    cg.fill(CGRect(x: 0, y: 0, width: w, height: h))
    NSColor(red: 0.78, green: 0.44, blue: 0.10, alpha: 1).setFill()
    cg.fill(CGRect(x: 0, y: 0, width: w, height: 140))
    drawText("望潮号货运升降井 // PWR/06 // 48V 直流母线配电柜", x: 56, y: 40, w: w - 112, h: 72,
             size: 46, color: NSColor(red: 0.06, green: 0.07, blue: 0.08, alpha: 1), bold: true)

    NSColor(red: 0.30, green: 0.38, blue: 0.40, alpha: 1).setStroke()
    cg.setLineWidth(4)
    cg.stroke(CGRect(x: 36, y: 170, width: w - 72, height: h - 206))

    drawText("跳闸诊断与复电规程", x: 76, y: 208, w: w - 152, h: 56, size: 38,
             color: NSColor(red: 0.96, green: 0.78, blue: 0.32, alpha: 1), bold: true)
    drawText("第一阶段 · 绝缘电阻排查（安全阈值 ≥ 5.0 MΩ）\n  用兆欧表逐一测量四条支路对地绝缘，拉闸隔离漏电故障支路，解除保护跳闸。\n\n第二阶段 · 48V 直流母线功率减载（I = P / 48V，上限 30.0 A = 1440 W）\n  按右侧墙面铭牌核算各支路功率，断开非必要大功率负载，将总电流减载至\n  30.0 A 以内（健康工作负载 25.0 A / 1200 W）后合闸起升。\n\n※ 复电后，井下封存着事故黑匣母盘的档案货台将自动升至甲板平层。",
             x: 76, y: 294, w: w - 152, h: 520, size: 32, color: NSColor(white: 0.91, alpha: 1), lineSpacing: 14)
})

// 2. T_Lift_Manifest_Top.png (1024 x 1280) - 3D Inspectable Cargo Manifest Top Sheet
savePNG("T_Lift_Manifest_Top.png", makeCanvas(1024, 1280) { cg, w, h in
    NSColor(red: 0.93, green: 0.91, blue: 0.85, alpha: 1).setFill()
    cg.fill(CGRect(x: 0, y: 0, width: w, height: h))
    NSColor(red: 0.36, green: 0.24, blue: 0.10, alpha: 1).setFill()
    cg.fill(CGRect(x: 0, y: 0, width: w, height: 150))
    drawText("望潮号货运组 · 临时载重与供氧转乘票", x: 48, y: 46, w: w - 96, h: 72, size: 42, color: .white, bold: true)

    drawText("原货运单号：FRT-006-O2\n原登记品名：温控货六箱（须独立供氧）\n\n岑遥批注（铅笔小字）：\n「家属床位撤销后，六份生活氧先从货运走账。」",
             x: 56, y: 196, w: w - 112, h: 310, size: 32, color: NSColor(white: 0.16, alpha: 1), lineSpacing: 14)

    NSColor(red: 0.78, green: 0.22, blue: 0.18, alpha: 1).setStroke()
    cg.setLineWidth(6)
    cg.stroke(CGRect(x: 56, y: 540, width: w - 112, height: 240))
    drawText("撤离当晚紧急改填：\n原「温控货六箱」划改 → 「临时转乘六人」\n货运值班组已签章，待床位组来合册！",
             x: 84, y: 576, w: w - 168, h: 175, size: 34, color: NSColor(red: 0.72, green: 0.16, blue: 0.14, alpha: 1), bold: true, lineSpacing: 12)

    drawText("港务合册骑缝章栏： ［  空 白  ］\n\n提示：按鼠标左键揭开本页，查看下方蓝色复写底联压痕。",
             x: 56, y: 860, w: w - 112, h: 240, size: 32, color: NSColor(white: 0.22, alpha: 1), lineSpacing: 16)
})

// 3. T_Lift_Manifest_Carbon.png (1024 x 1280) - Blue Carbon Copy underneath!
savePNG("T_Lift_Manifest_Carbon.png", makeCanvas(1024, 1280) { cg, w, h in
    NSColor(red: 0.12, green: 0.24, blue: 0.42, alpha: 1).setFill()
    cg.fill(CGRect(x: 0, y: 0, width: w, height: h))
    NSColor(red: 0.30, green: 0.56, blue: 0.84, alpha: 0.75).setStroke()
    cg.setLineWidth(4)
    cg.stroke(CGRect(x: 36, y: 36, width: w - 72, height: h - 72))

    drawText("蓝色复写底联 // 过磅与舱内交货压痕", x: 64, y: 78, w: w - 128, h: 64, size: 42,
             color: NSColor(red: 0.74, green: 0.90, blue: 1.0, alpha: 1), bold: true)
    drawText("站时记录：  00 : 17 （全员撤离报零后 17 分钟）\n\n交接物资：  儿童应急呼吸面罩 × 6 份\n交接去向：  第七苗圃避难隔舱（非空舱）\n\n左手签收压痕：  梁 秋\n（最后一笔写得很轻，斜过冷光清晰可辨）\n\n※ 凭此原始交接底联 + 陆禾实名撤回，\n   在逃生艇坞联签即可令港务署立刻派出复搜船。",
             x: 64, y: 204, w: w - 128, h: 900, size: 35,
             color: NSColor(red: 0.82, green: 0.94, blue: 1.0, alpha: 0.96), lineSpacing: 18)
})

// 4. T_Archive_ReaderPanel.png (1440 x 960)
savePNG("T_Archive_ReaderPanel.png", makeCanvas(1440, 960) { cg, w, h in
    NSColor(red: 0.07, green: 0.10, blue: 0.11, alpha: 1).setFill()
    cg.fill(CGRect(x: 0, y: 0, width: w, height: h))
    NSColor(red: 0.12, green: 0.24, blue: 0.26, alpha: 1).setFill()
    cg.fill(CGRect(x: 0, y: 0, width: w, height: 140))
    drawText("声纹档案库 // ARC-03 // 外环单次出站信道分配台", x: 56, y: 40, w: w - 112, h: 72,
             size: 46, color: NSColor(red: 0.44, green: 0.92, blue: 0.84, alpha: 1), bold: true)

    // Left: Broadcast
    NSColor(red: 0.08, green: 0.18, blue: 0.22, alpha: 1).setFill()
    cg.fill(CGRect(x: 64, y: 192, width: 628, height: 520))
    NSColor(red: 0.30, green: 0.82, blue: 0.92, alpha: 1).setStroke()
    cg.setLineWidth(5)
    cg.stroke(CGRect(x: 64, y: 192, width: 628, height: 520))
    drawText("信道 A · 公开事故取证链", x: 100, y: 228, w: 556, h: 56, size: 38,
             color: NSColor(red: 0.42, green: 0.90, blue: 1.0, alpha: 1), bold: true)
    drawText("用途：向十二座近岸港口广播事故母盘\n\n前置流程：\n1. 返回货运升降井，拓取 00:17 铜盘齿痕签章\n2. 回到档案库，将签章与事故母盘合验闭合\n3. 前往外环天线测向发报（持身高册+演习带\n   可匿名剥离六个孩子姓名）",
             x: 100, y: 310, w: 556, h: 360, size: 27, color: NSColor(white: 0.92, alpha: 1), lineSpacing: 12)

    // Right: Ferry
    NSColor(red: 0.20, green: 0.15, blue: 0.07, alpha: 1).setFill()
    cg.fill(CGRect(x: 748, y: 192, width: 628, height: 520))
    NSColor(red: 0.95, green: 0.72, blue: 0.24, alpha: 1).setStroke()
    cg.setLineWidth(5)
    cg.stroke(CGRect(x: 748, y: 192, width: 628, height: 520))
    drawText("信道 B · 伪装货运引航（潮汛号）", x: 784, y: 230, w: 564, h: 56, size: 33,
             color: NSColor(red: 0.98, green: 0.80, blue: 0.34, alpha: 1), bold: true)
    drawText("用途：把最后载波交给陆禾的货驳立即靠站\n\n前置流程：\n1. 在档案库引航卷带上录制“认船的歌”\n   生成潮汛号临时进场应答信标\n2. 前往外环天线完成双站测向\n3. 指定潮汛号靠泊苗圃外轴或检修井外舷",
             x: 784, y: 310, w: 556, h: 360, size: 27, color: NSColor(white: 0.92, alpha: 1), lineSpacing: 12)

    drawText("警告：外环天线剩余电容仅够一次长发射！信道分配后即刻锁定不可更改。",
             x: 64, y: 774, w: w - 128, h: 110, size: 32, color: NSColor(red: 0.98, green: 0.44, blue: 0.34, alpha: 1), bold: true, align: .center)
})

// 5. T_Antenna_RadarPanel.png (1280 x 880)
savePNG("T_Antenna_RadarPanel.png", makeCanvas(1280, 880) { cg, w, h in
    NSColor(red: 0.05, green: 0.09, blue: 0.11, alpha: 1).setFill()
    cg.fill(CGRect(x: 0, y: 0, width: w, height: h))
    NSColor(red: 0.24, green: 0.72, blue: 0.82, alpha: 1).setStroke()
    cg.setLineWidth(6)
    cg.stroke(CGRect(x: 24, y: 24, width: w - 48, height: h - 48))

    drawText("RF / 17 · 外环双基线远距测向仪", x: 56, y: 54, w: w - 112, h: 66, size: 46,
             color: NSColor(red: 0.38, green: 0.90, blue: 1.0, alpha: 1), bold: true)
    drawText("三个回波（K03 / K07 / K11）中混杂着两处电离层镜像。\n\n• 分别转动 阵列 A 与 阵列 B 的方位角（窗外天线骨架实时同步偏转）\n• 场强达到 82% 以上时点击「记录方位」留下测向射线\n• 找出两条采样线在雷达上交会的唯一真实活载波，完成锁相核验！",
             x: 64, y: 170, w: w - 128, h: 480, size: 34, color: NSColor(white: 0.90, alpha: 1), lineSpacing: 18)
    drawText("按 [E] 接入 RF/17 测向舵轮控制台", x: 64, y: 720, w: w - 128, h: 70, size: 36,
             color: NSColor(red: 0.96, green: 0.82, blue: 0.36, alpha: 1), bold: true, align: .center)
})

// 6. T_Antenna_DishPanel.png (1280 x 800)
savePNG("T_Antenna_DishPanel.png", makeCanvas(1280, 800) { cg, w, h in
    NSColor(red: 0.06, green: 0.11, blue: 0.14, alpha: 1).setFill()
    cg.fill(CGRect(x: 0, y: 0, width: w, height: h))
    NSColor(red: 0.30, green: 0.84, blue: 0.94, alpha: 1).setStroke()
    cg.setLineWidth(6)
    cg.stroke(CGRect(x: 24, y: 24, width: w - 48, height: h - 48))
    drawText("高增益下行发报碟 // 十二港口事故公开台", x: 60, y: 64, w: w - 120, h: 68, size: 46,
             color: NSColor(red: 0.42, green: 0.92, blue: 1.0, alpha: 1), bold: true)
    drawText("状态：等待 RF/17 测向锁相与合验母盘\n\n可选发报方式：\n• 公开完整母盘 —— 十二座港口立即收到原件，孩子声纹同时公开\n• 脱敏隐去六个名字 —— 需持有轮班宿舍的「身高册」与「演习原带」，\n  抽掉儿童姓名同时保留 00:00 与 00:17 铁证时间线！",
             x: 60, y: 190, w: w - 120, h: 480, size: 32, color: NSColor(white: 0.91, alpha: 1), lineSpacing: 16)
})

// 7. T_Antenna_BeaconPanel.png (1280 x 800)
savePNG("T_Antenna_BeaconPanel.png", makeCanvas(1280, 800) { cg, w, h in
    NSColor(red: 0.12, green: 0.10, blue: 0.06, alpha: 1).setFill()
    cg.fill(CGRect(x: 0, y: 0, width: w, height: h))
    NSColor(red: 0.96, green: 0.74, blue: 0.24, alpha: 1).setStroke()
    cg.setLineWidth(6)
    cg.stroke(CGRect(x: 24, y: 24, width: w - 48, height: h - 48))
    drawText("货运进场引航信标 // 潮汛号单次靠泊", x: 60, y: 64, w: w - 120, h: 68, size: 46,
             color: NSColor(red: 0.98, green: 0.80, blue: 0.34, alpha: 1), bold: true)
    drawText("窗外绿灯航迹：陆禾的货驳「潮汛号」仅剩一次靠站轨道窗口\n\n必须指定唯一进场舷口：\n• 引向第七苗圃外轴 —— 立刻接出全部六名儿童（含陆禾的女儿小穗）\n• 引向检修井外舷 —— 立刻接出梁秋与老严等两名受困轮机员",
             x: 60, y: 190, w: w - 120, h: 480, size: 32, color: NSColor(white: 0.92, alpha: 1), lineSpacing: 16)
})
