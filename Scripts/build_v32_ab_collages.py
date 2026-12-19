#!/usr/bin/env python3
"""Generate crisp locked-camera Before/After HD comparison collages for v3.2 Phase 1."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

PROJ = Path("/Users/luolingrui/codex_project/AftertoneUE")
BEFORE = PROJ / "Saved/V32/Before"
AFTER = PROJ / "Saved/V32/After"
OUT_DIR = Path("/Users/luolingrui/.gemini/antigravity/brain/517a054f-a871-4729-89bf-f30e4af7c3db/v32_phase1_ab")
OUT_DIR.mkdir(parents=True, exist_ok=True)

FONT_BOLD = str(PROJ / "Content/Fonts/SourceHanSansSC-Bold.otf")
FONT_REG = str(PROJ / "Content/Fonts/SourceHanSansSC-Regular.otf")
FONT_MONO = str(PROJ / "Content/Fonts/JetBrainsMono-SemiBold.ttf")

BG = (11, 15, 22)
PANEL_BG = (18, 24, 34)
BORDER = (52, 74, 98)
ACCENT_BEFORE = (214, 118, 86)
ACCENT_AFTER = (86, 204, 178)
TEXT_MAIN = (236, 242, 248)
TEXT_DIM = (162, 178, 196)


def font(path, size):
    return ImageFont.truetype(path, size)


def fit_img(path: Path, w: int, h: int) -> Image.Image:
    im = Image.open(path).convert("RGB")
    if im.size != (w, h):
        im = im.resize((w, h), Image.Resampling.LANCZOS)
    return im


def draw_badge(draw: ImageDraw.ImageDraw, x: int, y: int, tag: str, label: str, accent):
    f_tag = font(FONT_MONO, 19)
    f_lbl = font(FONT_BOLD, 21)
    tb = draw.textbbox((0, 0), tag, font=f_tag)
    tw = tb[2] - tb[0] + 22
    draw.rounded_rectangle([x, y, x + tw, y + 32], radius=4, fill=accent)
    draw.text((x + 11, y + 4), tag, font=f_tag, fill=(10, 14, 20))
    draw.text((x + tw + 12, y + 3), label, font=f_lbl, fill=TEXT_MAIN)


def make_header(canvas: Image.Image, title: str, subtitle: str):
    d = ImageDraw.Draw(canvas)
    w = canvas.width
    d.rectangle([0, 0, w, 92], fill=(15, 21, 30))
    d.line([0, 92, w, 92], fill=(64, 112, 138), width=2)
    d.text((32, 16), title, font=font(FONT_BOLD, 30), fill=TEXT_MAIN)
    d.text((32, 56), subtitle, font=font(FONT_REG, 19), fill=TEXT_DIM)


def paste_panel(canvas: Image.Image, im: Image.Image, x: int, y: int, tag: str, label: str, accent):
    d = ImageDraw.Draw(canvas)
    pw, ph = im.size
    header_h = 44
    d.rounded_rectangle([x - 2, y - 2, x + pw + 2, y + ph + header_h + 2], radius=6, fill=PANEL_BG, outline=BORDER, width=2)
    draw_badge(d, x + 10, y + 6, tag, label, accent)
    canvas.paste(im, (x, y + header_h))


def build_01_pause_and_settings():
    cw, ch = 1200, 675
    pad = 24
    header_h = 44
    W = pad * 3 + cw * 2
    H = 92 + pad + (ch + header_h) * 3 + pad * 3
    canvas = Image.new("RGB", (W, H), BG)
    make_header(
        canvas,
        "v3.2 阶段一对比 01 ｜ 暂停菜单重构与商业级 4 页签系统设置中心",
        "左：v3.1.0 原版暂停菜单（画质按钮文字裁切、单字重 DroidSansFallback） ｜ 右及下方：v3.2 实机 1600×900（SIL OFL 多字重 + 4 页签独立持久化设置）",
    )
    y0 = 92 + pad
    paste_panel(canvas, fit_img(BEFORE / "hd16x9_01_pause_menu.png", cw, ch), pad, y0, "BEFORE v3.1", "暂停菜单：画质按钮文字裁切 / 无独立设置入口", ACCENT_BEFORE)
    paste_panel(canvas, fit_img(AFTER / "hd16x9_01_pause_menu.png", cw, ch), pad * 2 + cw, y0, "AFTER v3.2", "暂停菜单：清晰主标题 + ◆ 系统设置入口（0 裁切）", ACCENT_AFTER)

    y1 = y0 + ch + header_h + pad
    paste_panel(canvas, fit_img(AFTER / "settings_hd16x9_tab0_display.png", cw, ch), pad, y1, "SETTINGS TAB 1", "显示与画质：4 档 Shipping CVar / 显示模式 / 分辨率 / 字幕字号", ACCENT_AFTER)
    paste_panel(canvas, fit_img(AFTER / "settings_hd16x9_tab1_audio.png", cw, ch), pad * 2 + cw, y1, "SETTINGS TAB 2", "音频混音：总音量 / 背景音乐 / 语音 / 音效 4 轨独立增益", ACCENT_AFTER)

    y2 = y1 + ch + header_h + pad
    paste_panel(canvas, fit_img(AFTER / "settings_hd16x9_tab2_controls.png", cw, ch), pad, y2, "SETTINGS TAB 3", "操控与镜头：灵敏度 / Y 轴反转 / FOV 75°–100°（手部锁定 58°）", ACCENT_AFTER)
    paste_panel(canvas, fit_img(AFTER / "settings_hd16x9_tab3_keybinds.png", cw, ch), pad * 2 + cw, y2, "SETTINGS TAB 4", "键位自定义：10 项核心动作冲突自动互换 + 准星/底栏实时联动", ACCENT_AFTER)

    out = OUT_DIR / "01_ab_pause_and_settings.png"
    canvas.save(out, quality=95)
    print("Saved:", out)


def build_02_hud_anti_overlap():
    cw, ch = 1200, 675
    pad = 24
    header_h = 44
    W = pad * 3 + cw * 2
    H = 92 + pad + (ch + header_h) * 2 + pad * 2
    canvas = Image.new("RGB", (W, H), BG)
    make_header(
        canvas,
        "v3.2 阶段一对比 02 ｜ Slate HUD 字体体系升级与全局防遮挡互斥布局",
        "同机位实测 CopperSeal 拓印检查 + 声学回响同时激活：上排 1600×900（16:9 HD）｜ 下排 1280×720（最严苛小屏分辨率）",
    )
    y0 = 92 + pad
    paste_panel(canvas, fit_img(BEFORE / "hd16x9_02_copper_echo_hud.png", cw, ch), pad, y0, "BEFORE 1600x900", "声学回响滞留底部，与拓印操作条直接重叠遮挡", ACCENT_BEFORE)
    paste_panel(canvas, fit_img(AFTER / "hd16x9_02_copper_echo_hud.png", cw, ch), pad * 2 + cw, y0, "AFTER 1600x900", "Slot 8B 自动上移至顶部安全走廊，0 重叠 + 多字重排版", ACCENT_AFTER)

    y1 = y0 + ch + header_h + pad
    paste_panel(canvas, fit_img(BEFORE / "720p_02_copper_echo_hud.png", cw, ch), pad, y1, "BEFORE 1280x720", "720p 下底部拓印提示与回响严重互压，单字重偏糊", ACCENT_BEFORE)
    paste_panel(canvas, fit_img(AFTER / "720p_02_copper_echo_hud.png", cw, ch), pad * 2 + cw, y1, "AFTER 1280x720", "720p 下自动缩窄安全区并停靠顶部，0 遮挡 0 溢出", ACCENT_AFTER)

    out = OUT_DIR / "02_ab_hud_typography_and_anti_overlap.png"
    canvas.save(out, quality=95)
    print("Saved:", out)


def build_03_nursery_kids():
    cw, ch = 1200, 675
    pad = 24
    header_h = 44
    W = pad * 3 + cw * 2
    H = 92 + pad + (ch + header_h) * 2 + pad * 2
    canvas = Image.new("RGB", (W, H), BG)
    make_header(
        canvas,
        "v3.2 阶段一对比 03 ｜ 第七苗圃儿童角色三槽位 PBR 材质重构（SSP 皮肤 / 哑光发丝 / 湿润眼球）",
        "上排：同机位全景（1600×900）｜ 下排：2.6× 局部 1:1 头部微距裁切（对比消除塑料反光发顶与皮肤次表面质感）",
    )
    im_b = Image.open(BEFORE / "hd16x9_03_nursery_kids_macro.png").convert("RGB")
    im_a = Image.open(AFTER / "hd16x9_03_nursery_kids_macro.png").convert("RGB")

    y0 = 92 + pad
    paste_panel(canvas, im_b.resize((cw, ch), Image.Resampling.LANCZOS), pad, y0, "BEFORE v3.1", "单一 Head 材质槽：头顶塑料白条反光 + 皮肤扁平干涩", ACCENT_BEFORE)
    paste_panel(canvas, im_a.resize((cw, ch), Image.Resampling.LANCZOS), pad * 2 + cw, y0, "AFTER v3.2", "Skin(SSP_skin_unified) + Hair(R=0.58–0.72) + Eyes(R=0.05)", ACCENT_AFTER)

    # 2.6x macro crop focused on Xiao Sui + background kids' heads
    crop_box = (500, 20, 1140, 380)  # 640x360 exact 16:9 crop!
    cb = im_b.crop(crop_box).resize((cw, ch), Image.Resampling.LANCZOS)
    ca = im_a.crop(crop_box).resize((cw, ch), Image.Resampling.LANCZOS)

    y1 = y0 + ch + header_h + pad
    paste_panel(canvas, cb, pad, y1, "BEFORE 2.5x MACRO", "发顶明显塑料高光带；五官与耳部缺乏皮肤次表面通透感", ACCENT_BEFORE)
    paste_panel(canvas, ca, pad * 2 + cw, y1, "AFTER 2.5x MACRO", "塑料发顶高光完全消除；肤质柔和过渡 + 独立眼球槽（受顶光角限制眼神光克制）", ACCENT_AFTER)

    out = OUT_DIR / "03_ab_nursery_kids_macro.png"
    canvas.save(out, quality=95)
    print("Saved:", out)


def build_04_uv_decals():
    cw, ch = 1200, 675
    pad = 24
    header_h = 44
    W = pad * 3 + cw * 2
    H = 92 + pad + (ch + header_h) * 3 + pad * 3
    canvas = Image.new("RGB", (W, H), BG)
    make_header(
        canvas,
        "v3.2 阶段一对比 04 ｜ 全船 UV 荧光贴花 90° 朝向修正、手印磨损与墙面避让",
        "同机位 1600×900 实机对比：公告板盖章（BoardStamp）、档案室印章（ArchiveSeal）、苗圃星图（NurseryStars），未开 UV 时仍 100% 不可见",
    )
    rows = [
        ("hd16x9_04_uv_board_stamp.png", "BEFORE BoardStamp", "90° 竖排侧翻、硬边矢量块感", "AFTER BoardStamp", "水平正向 + 9° 自然手盖倾角 + 斑驳荧光油墨与墙面颗粒"),
        ("hd16x9_06_uv_archive_seal.png", "BEFORE ArchiveSeal", "90° 竖排侧翻、人工贴图感强", "AFTER ArchiveSeal", "水平正向 + -7° 档案盖章倾角 + 柔和锥形距离衰减"),
        ("hd16x9_05_uv_nursery_stars.png", "BEFORE NurseryStars", "90° 侧翻且右侧跨缝溢出木条框", "AFTER NurseryStars", "水平正向，六颗星与“六个人一起走”居中落于空木板"),
    ]
    for idx, (fname, bt, bl, at, al) in enumerate(rows):
        y = 92 + pad + idx * (ch + header_h + pad)
        paste_panel(canvas, fit_img(BEFORE / fname, cw, ch), pad, y, bt, bl, ACCENT_BEFORE)
        paste_panel(canvas, fit_img(AFTER / fname, cw, ch), pad * 2 + cw, y, at, al, ACCENT_AFTER)

    out = OUT_DIR / "04_ab_uv_decals_orientation_and_wear.png"
    canvas.save(out, quality=95)
    print("Saved:", out)


def build_05_corridor_micro_wear():
    cw, ch = 1200, 675
    pad = 24
    header_h = 44
    W = pad * 3 + cw * 2
    H = 92 + pad + (ch + header_h) * 2 + pad * 2
    canvas = Image.new("RGB", (W, H), BG)
    make_header(
        canvas,
        "v3.2 阶段一对比 05 ｜ 气闸与过渡廊道克制型微磨损贴花（零阴影 VSM 开销）",
        "同机位 1600×900 实机对比：门框磕漆、舱壁竖向冷凝油渍、踢脚刮擦、开关与抽屉拉手长期指油包浆（DeferredDecal, cast_shadow=False）",
    )
    y0 = 92 + pad
    paste_panel(canvas, fit_img(BEFORE / "hd16x9_07_airlock_wall_wear.png", cw, ch), pad, y0, "BEFORE Airlock", "气闸内门框与舱壁接缝过于洁净，缺少长期服役痕迹", ACCENT_BEFORE)
    paste_panel(canvas, fit_img(AFTER / "hd16x9_07_airlock_wall_wear.png", cw, ch), pad * 2 + cw, y0, "AFTER Airlock", "补齐门锁磕漆、舱壁焊缝油渍渗流与门槛刮擦（克制不花屏）", ACCENT_AFTER)

    y1 = y0 + ch + header_h + pad
    paste_panel(canvas, fit_img(BEFORE / "hd16x9_08_quarters_corridor_wear.png", cw, ch), pad, y1, "BEFORE Quarters", "船员宿舍开关面板、抽屉边沿与墙角木板偏崭新", ACCENT_BEFORE)
    paste_panel(canvas, fit_img(AFTER / "hd16x9_08_quarters_corridor_wear.png", cw, ch), pad * 2 + cw, y1, "AFTER Quarters", "新增开关指油包浆、柜体边缘磨损与墙角细微水渍", ACCENT_AFTER)

    out = OUT_DIR / "05_ab_corridor_micro_wear.png"
    canvas.save(out, quality=95)
    print("Saved:", out)


if __name__ == "__main__":
    build_01_pause_and_settings()
    build_02_hud_anti_overlap()
    build_03_nursery_kids()
    build_04_uv_decals()
    build_05_corridor_micro_wear()
    print("ALL 5 V3.2 A/B COLLAGES GENERATED!")
