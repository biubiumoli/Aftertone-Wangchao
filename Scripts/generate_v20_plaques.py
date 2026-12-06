"""Generate 5 high-resolution crisp diegetic engineering & physics reference plaques for AFTERTONE v2.0.
These give genuine real-world formulas, charts, and physical traits WITHOUT spoiling puzzle solutions!
"""
from pathlib import Path
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = (Path(__file__).resolve().parent.parent / "RawAssets/V20/Textures")
OUT.mkdir(parents=True, exist_ok=True)

W, H = 1536, 896
FONTS = [
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    str(Path(__file__).resolve().parent.parent / "Content/Fonts/AftertoneCJK.ttf"),
]


def font(sz: int, bold: bool = False):
    for fp in FONTS:
        if Path(fp).exists():
            for idx in ((2, 1, 0) if bold else (1, 0, 2)):
                try:
                    return ImageFont.truetype(fp, sz, index=idx)
                except Exception:
                    continue
    return ImageFont.load_default()


def base_board(header: str, accent=(72, 206, 198), bg=(16, 22, 26)):
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    d.rectangle([24, 24, W - 24, H - 24], outline=accent, width=4)
    d.rectangle([28, 28, W - 28, 118], fill=(24, 34, 40))
    d.rectangle([28, 116, W - 28, 122], fill=accent)
    d.text((54, 46), header, font=font(42, True), fill=accent)
    return img, d


def make_boyle():
    img, d = base_board("潮汐泵房工程铭牌 // HYD-04 双缸容积与等温气压方程", (92, 224, 206))
    f1, f2, f3 = font(34, True), font(28), font(24)
    d.text((56, 148), "玻意耳等温定律（T = 常数）：   P1 · V1 + P2 · V2  =  P_final · (V1 + V2)", font=f1, fill=(246, 208, 112))

    # Draw 3 tank spec cards
    cards = [
        ("主缸 A（高压侧）", "有效容积：V_A = 20 L", "初始压：8.0 MPa", "安全目标：4.0 MPa", (240, 186, 82)),
        ("副缸 B（低压侧）", "有效容积：V_B = 60 L", "初始压：0.0 MPa（抽空）", "解锁阈值：双缸 >= 4.0 MPa", (98, 226, 212)),
        ("氮气辅助储瓶 N2", "有效容积：V_N = 10 L", "充装压：16.0 MPa", "单次向副缸注气：+2.0 MPa", (142, 204, 255)),
    ]
    for i, (t, l1, l2, l3, col) in enumerate(cards):
        x0 = 56 + i * 482
        d.rectangle([x0, 220, x0 + 454, 486], fill=(22, 30, 35), outline=col, width=3)
        d.text((x0 + 24, 242), t, font=f1, fill=col)
        d.text((x0 + 24, 306), l1, font=f2, fill=(235, 240, 242))
        d.text((x0 + 24, 356), l2, font=f2, fill=(235, 240, 242))
        d.text((x0 + 24, 406), l3, font=f2, fill=(190, 226, 218))

    d.rectangle([56, 524, W - 56, 836], fill=(26, 22, 20), outline=(238, 112, 76), width=3)
    d.text((84, 548), "[警示] 工程规程（禁止盲目全开连通阀）", font=f1, fill=(248, 134, 96))
    lines = [
        "•  管路若存在外部蒸汽泄漏，任何升压均会持续泄空——请先用 [Q] 听诊耳机在泵房现场定位并关闭漏气红轮阀。",
        "•  因 V_B 是 V_A 的三倍（60 L vs 20 L），单靠主缸 A 的 20 L 气量直接连通，总气量 P·V = 160 MPa·L，",
        "   平摊到 80 L 总容积后仅余 2.0 MPa，无法达到 4.0 MPa 分流阀机械解锁线！",
        "•  请结合总气量守恒公式：目标总气量 = 4.0 MPa x (20 + 60) L = 320 MPa·L，合理关停旁通并借助 N2 辅助补压。",
    ]
    for k, ln in enumerate(lines):
        d.text((84, 608 + k * 50), ln, font=f3, fill=(236, 232, 226))
    img.save(OUT / "T_V20_Plaque_Boyle.png")


def make_lifesupport():
    img, d = base_board("第七苗圃航天生命维持规范 // 密闭舱呼吸混气标准", (98, 234, 172))
    f1, f2, f3 = font(34, True), font(28), font(25)
    rows = [
        ("氧气分压比例 (O2)", "安全窗：19.5% – 23.5%", "过低（<18%）缺氧窒息；纯氧或过高（>30%）引发儿童氧中毒与电火花爆燃！", (96, 236, 178)),
        ("氮气缓冲稀释 (N2)", "安全窗：75.0% – 79.5%", "惰性背景气体，负责稳住 101 kPa 常压并稀释纯氧、防止肺泡萎陷。", (124, 198, 255)),
        ("二氧化碳浓度 (CO2)", "安全窗：< 0.5%（越低越好）", "超过 1.5% 出现头晕呼吸急促；须投入氢氧化锂 (LiOH) 吸附滤芯清除。", (250, 148, 92)),
        ("舱内总气压 (P_total)", "目标：95 – 105 kPa（1 标准大气压）", "总分压过低无法解除第七苗圃内隔门的气密压差联锁。", (246, 212, 114)),
    ]
    for i, (k, rng, desc, col) in enumerate(rows):
        y = 152 + i * 165
        d.rectangle([56, y, W - 56, y + 146], fill=(22, 30, 34), outline=col, width=3)
        d.text((84, y + 18), k, font=f1, fill=col)
        d.text((520, y + 22), rng, font=f1, fill=(248, 250, 246))
        d.text((84, y + 82), desc, font=f3, fill=(214, 226, 228))
    d.text((56, 822), "门禁声学暗号备注：苗圃儿童仅响应「三短一长」（· · · —）手敲节拍，须按真实长短节奏敲击。", font=f2, fill=(246, 206, 108))
    img.save(OUT / "T_V20_Plaque_LifeSupport.png")


def make_ohm():
    img, d = base_board("PWR/06 高压母线与欧姆定律铭牌 // 货运升降井供电规范", (246, 192, 74))
    f1, f2, f3 = font(34, True), font(28), font(25)
    d.text((56, 150), "核心电气公式：I = P / U   |   总电流上限 I_max = 30.0 A（48 V 直流母线，上限 1440 W）", font=font(30, True), fill=(116, 232, 226))
    d.text((56, 206), "对地绝缘安全标准：使用兆欧表检测各馈线，绝缘电阻 R_iso < 5.0 MΩ 判定为漏电短路，必须隔离断开！", font=f2, fill=(250, 134, 96))

    # Load table
    headers = ["支路编号", "设备名称", "额定功率 P", "工作电流 I = P / 48V", "升降任务必要性"]
    xs = [64, 260, 620, 860, 1160]
    d.rectangle([56, 276, W - 56, 336], fill=(32, 42, 48))
    for x, h in zip(xs, headers):
        d.text((x, 290), h, font=f2, fill=(246, 204, 102))

    loads = [
        ("L-01", "货梯卷扬主电机", "960 W", "20.0 A", "【必须通电】升降货台"),
        ("L-02", "货台轨道锁紧与照明", "240 W", "5.0 A", "【必须通电】安全解锁"),
        ("L-03", "深井辅助抽风机", "384 W", "8.0 A", "可临时断电减载"),
        ("L-04", "冷库备用除霜器", "432 W", "9.0 A", "可临时断电减载"),
    ]
    for i, row in enumerate(loads):
        y = 348 + i * 96
        d.rectangle([56, y, W - 56, y + 82], fill=(20, 27, 31), outline=(72, 92, 102), width=2)
        for j, (x, val) in enumerate(zip(xs, row)):
            col = (104, 238, 174) if j == 4 and "必须" in val else ((248, 224, 152) if j in (2, 3) else (232, 238, 240))
            d.text((x, y + 24), val, font=f2, fill=col)

    d.text((56, 770), "提示：若总电流超过 30.0 A 或未隔离对地漏电支路，主断路器将在合闸瞬间过载跳闸！", font=f2, fill=(252, 146, 98))
    img.save(OUT / "T_V20_Plaque_OhmBreaker.png")


def make_morse_orbital():
    img, d = base_board("外环观景廊 // 国际光信号摩斯码表 & 开普勒轨道交会图解", (92, 218, 248))
    f1, f2, f3 = font(32, True), font(26), font(23)

    # Left half: International Morse Code Reference
    d.rectangle([52, 148, 720, 840], fill=(20, 28, 34), outline=(246, 198, 92), width=3)
    d.text((78, 170), "一、近距光学信号灯 · 国际摩斯码", font=f1, fill=(246, 198, 92))
    d.text((78, 224), "短闪 ( · ) ：按住 < 0.35 秒    |    长闪 ( — ) ：按住 ≥ 0.35 秒", font=f3, fill=(208, 224, 232))
    codes = [
        ("C（潮）", "— · — ·"),
        ("X（汛）", "— · · —"),
        ("R（收到 / 应答）", "· — ·"),
        ("K（请靠泊 / 交会）", "— · —"),
        ("S（短三连）", "· · ·"),
        ("O（长三连）", "— — —"),
    ]
    for i, (ltr, mc) in enumerate(codes):
        y = 286 + i * 74
        d.rectangle([78, y, 692, y + 60], fill=(28, 38, 46))
        d.text((100, y + 14), ltr, font=f2, fill=(238, 244, 246))
        d.text((430, y + 12), mc, font=font(32, True), fill=(112, 240, 214))
    d.text((78, 756), "潮汛号进场校验暗号：回闪「R (· — ·)」确认己方在位。", font=f3, fill=(248, 210, 118))

    # Right half: Kepler Orbital Rendezvous Physics Diagram!
    d.rectangle([752, 148, W - 52, 840], fill=(20, 28, 34), outline=(92, 226, 248), width=3)
    d.text((778, 170), "二、近地轨道交会法则（开普勒第三定律）", font=f1, fill=(92, 226, 248))

    # Draw Earth + Outer High Orbit (Slow) + Inner Low Orbit (Fast)
    cx, cy = 1118, 430
    d.ellipse([cx - 64, cy - 64, cx + 64, cy + 64], fill=(26, 78, 138), outline=(112, 204, 255), width=3)
    d.text((cx - 26, cy - 16), "地球", font=f3, fill=(235, 248, 255))
    # Inner fast orbit
    d.ellipse([cx - 145, cy - 120, cx + 145, cy + 120], outline=(98, 242, 168), width=4)
    # Outer slow orbit
    d.ellipse([cx - 245, cy - 185, cx + 245, cy + 185], outline=(246, 186, 86), width=3)
    # Station & Ship markers
    d.ellipse([cx + 132, cy - 16, cx + 158, cy + 10], fill=(98, 242, 168))
    d.text((cx + 166, cy - 22), "望潮号", font=f3, fill=(98, 242, 168))
    d.ellipse([cx + 172, cy - 142, cx + 198, cy - 116], fill=(246, 186, 86))
    d.text((cx + 204, cy - 148), "潮汛号(高轨慢)", font=f3, fill=(246, 186, 86))

    notes = [
        "•  反直觉规律：轨道越低角速度越快，高轨反而跑得更慢！",
        "•  若直接向前加速，只会抬高轨道令两船越拉越远。",
        "•  正确交会：先打【逆向降轨 Retrograde】追上相位，",
        "   相位对齐后再打【顺向抬轨 Prograde】锁速靠泊！",
    ]
    for i, ln in enumerate(notes):
        d.text((778, 636 + i * 46), ln, font=f3, fill=(224, 238, 244))
    img.save(OUT / "T_V20_Plaque_MorseOrbital.png")


def make_nursery_roster():
    img, d = base_board("第七苗圃 // 六名儿童体征速查与折叠气囊安全限重卡", (246, 202, 108))
    f1, f2, f3 = font(32, True), font(26), font(24)
    d.text((56, 148), "折叠转运气囊安全规程：单具气囊承重上限 45 kg  |  内圈压力不稳，严禁将最小儿童（阿照）单独留守！", font=f2, fill=(252, 144, 96))

    kids = [
        ("小穗（9岁）", "128 cm  |  24 kg", "姜黄长袖针织衫，九岁大姐头，能安抚弟弟妹妹"),
        ("小南（8岁）", "124 cm  |  22 kg", "浅蓝印花长袖卫衣，短寸头，外圈最稳重"),
        ("晏晏（7岁）", "118 cm  |  19 kg", "珊瑚粉拼接长袖衫，长发扎马尾"),
        ("豆子（6岁）", "115 cm  |  17 kg", "草绿卫衣 + 砖红色针织毛线帽，好动"),
        ("虾米（5岁）", "110 cm  |  15 kg", "橘黄短袖叠穿白内搭，牛仔长裤"),
        ("阿照（4岁）", "104 cm  |  13 kg", "蓝白条纹针织衫 + 深蓝鸭舌帽，走路略微偏左，怕黑"),
    ]
    for i, (nm, hw, trait) in enumerate(kids):
        y = 216 + i * 98
        d.rectangle([56, y, W - 56, y + 84], fill=(24, 30, 34), outline=(104, 184, 178), width=2)
        d.text((82, y + 24), nm, font=f1, fill=(248, 214, 124))
        d.text((310, y + 26), hw, font=f2, fill=(118, 234, 214))
        d.text((620, y + 26), trait, font=f3, fill=(228, 234, 236))

    d.text((56, 820), "核对须知：现场辨认衣着特征与体重，按两具气囊（各 ≤ 45 kg）完成分批护送编组。", font=f2, fill=(138, 236, 178))
    img.save(OUT / "T_V20_Plaque_NurseryRoster.png")


if __name__ == "__main__":
    make_boyle()
    make_lifesupport()
    make_ohm()
    make_morse_orbital()
    make_nursery_roster()
    print("ALL 5 V2.0 ENGINEERING PLAQUES GENERATED!")
