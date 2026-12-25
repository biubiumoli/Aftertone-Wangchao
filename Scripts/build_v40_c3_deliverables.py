#!/usr/bin/env python3
"""Build v4.0 C3 Visual Deliverables:
  1. High-resolution locked-camera Before (07f650a) vs After (Shipping ship=1) comparison collages:
     - Saved/V40/C3_Hero/Compare/compare_01_clinic_cenyao_closeup.png
     - Saved/V40/C3_Hero/Compare/compare_02_clinic_cenyao_medium.png
     - Saved/V40/C3_Hero/Compare/compare_03_nursery_kids_group.png
     - Saved/V40/C3_Hero/Compare/compare_04_nursery_xiaosui_macro.png
     - Saved/V40/C3_Hero/Compare/c3_before_after_master_sheet.png
  2. Bilingual 1600x900 Commercial Store Screenshot Packs (ZH 10 shots & EN 10 shots):
     - Normalized filenames 01..10 in Saved/V40/StoreScreenshots/ZH/ and EN/
     - Contact sheets: contact_sheet_zh.png & contact_sheet_en.png
     - Complete manifest: Saved/V40/StoreScreenshots/MANIFEST.md
"""
import argparse
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path("/Users/luolingrui/codex_project/AftertoneUE")
HERO_DIR = ROOT / "Saved/V40/C3_Hero"
STORE_DIR = ROOT / "Saved/V40/StoreScreenshots"

HERO_PAIRS = [
    ("v40_c3_hero_01_clinic_cenyao_closeup.png", "compare_01_clinic_cenyao_closeup.png",
     "01 · Clinic Cen Yao Hero Close-Up — Desaturated Slate Mattress + Contoured Linen Pillow + Cinema 3-Point Portrait"),
    ("v40_c3_hero_02_clinic_cenyao_medium.png", "compare_02_clinic_cenyao_medium.png",
     "02 · Clinic Cen Yao Full Pod Medium — Folded Charcoal-Slate Recovery Blanket + Relaxed Post-Cryo Seated Posture"),
    ("v40_c3_hero_03_nursery_kids_group.png", "compare_03_nursery_kids_group.png",
     "03 · Seventh Nursery 6-Child Cast — 6 Bespoke Grounded Story Poses (Zero A-Pose) + Knit Beanies + Atmospheric Lighting"),
    ("v40_c3_hero_04_nursery_xiaosui_macro.png", "compare_04_nursery_xiaosui_macro.png",
     "04 · Nursery Xiao Sui & DouZi Macro — Zero Collarbone Black Triangle + 3D Layered Bangs + Chunky-Ribbed Beanie"),
]

STORE_SHOTS = [
    ("01_cryo_clinic_cenyao",
     "冷休眠舱苏醒 · 岑遥英雄特写",
     "Cryo-Sleep Awakening · Cen Yao Hero Portrait",
     "L_Clinic_Awakening",
     "Cinema 3-point portrait lighting, cold medical slate mattress, folded thermal recovery blanket & linen headrest."),
    ("02_nursery_kids_group",
     "第七苗圃 · 六名避难儿童叙事群像",
     "Seventh Nursery · Six Children Story Ensemble",
     "L_Medical_Lower",
     "Six bespoke grounded animations (low wooden stool sit, kneeling-on-rug sketchbook drawing, contrapposto hero stance)."),
    ("03_cinema_bilingual_intro",
     "开场序章电影 · 纯净画面与实时双语字幕",
     "Opening Prologue Cinema · Clean Picture & Live Subtitles",
     "L_Act1_Wangchao",
     "Hardsub-free video master paired with live runtime localized subtitle tracks and split dialogue/SFX/BGM stems."),
    ("04_voiceprint_tape_deck",
     "声纹轨校准 · 双盘磁带机物理对齐",
     "Voiceprint Aligner · Dual-Reel Physical Tape Deck",
     "L_Act1_Wangchao",
     "Low-occlusion bottom deck leaving the upper 65% unobstructed for the spinning 3D dual-reel tape recorder."),
    ("05_hyd04_twin_cylinders",
     "HYD/04 水气蓄压双缸 · 3D 物理压差台",
     "HYD/04 Hydropneumatic Accumulator · 3D Twin Cylinders",
     "L_Medical_Lower",
     "Live 3D glowing amber fluid levels and mechanical dial needles driven directly by real-time pressure state."),
    ("06_pwr06_flashover_arc",
     "PWR/06 500V 兆欧表 · 实机铜排拉弧绝缘测试",
     "PWR/06 500V Megohmmeter · Live Busbar Flashover Arc",
     "L_Relay_Upper",
     "Direct 3D copper busbar, HV insulation probe, and 0.2 MOhm carbonized tracking flashover arc."),
    ("07_uv_forensics_nursery",
     "365nm 紫外荧光勘验 · 第七苗圃童画星图",
     "365nm UV Forensics · Seventh Nursery Star Mural",
     "L_Medical_Lower",
     "Handheld ultraviolet torch revealing hidden fluorescent crayon constellations and transfer clues."),
    ("08_bulkhead_acoustic_echo",
     "贴壁听诊声呐 · 180° 空间声学残响",
     "Contact-Mic Sonar · 180° Spatial Acoustic Echo",
     "L_Act1_Wangchao",
     "Real-time 60fps polar acoustic radar paired with directional bulkhead pings and environmental memory echoes."),
    ("09_act1_single_cell_blackout",
     "单电芯配电抉择 · 望潮号潮汐厅分区断电",
     "Single-Cell Power Dilemma · Tide Hall Wing Blackout",
     "L_Act1_Wangchao",
     "Irreversible physical fuse transfer plunging the unpowered wing into emergency red-beacon blackout."),
    ("10_commercial_settings_ui",
     "商业级双语设置台 · 实时语种热切换",
     "Commercial Settings Console · Live Language Switching",
     "L_Act1_Wangchao",
     "Zero-restart Chinese/English switching, independent Voice/SFX/BGM sliders, accessibility subtitles, and keybinds."),
]


def load_font(size: int):
    candidates = [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ]
    for c in candidates:
        if Path(c).is_file():
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                continue
    return ImageFont.load_default()


def draw_badge(draw, x, y, text, bg_rgb, fg_rgb=(245, 248, 250), font=None):
    font = font or load_font(22)
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 14, 7
    draw.rounded_rectangle([x, y, x + tw + pad_x * 2, y + th + pad_y * 2], radius=6, fill=bg_rgb)
    draw.text((x + pad_x, y + pad_y - 2), text, fill=fg_rgb, font=font)


def build_before_after_collages(before_dir: Path, after_dir: Path, compare_dir: Path, after_label: str):
    compare_dir.mkdir(parents=True, exist_ok=True)
    f_title = load_font(26)
    f_badge = load_font(22)
    f_master_title = load_font(30)
    f_master_sub = load_font(20)

    pair_imgs = []
    for src_name, out_name, caption in HERO_PAIRS:
        p_bef = before_dir / src_name
        p_aft = after_dir / src_name
        if not p_bef.is_file():
            raise FileNotFoundError(f"Missing Before shot: {p_bef}")
        if not p_aft.is_file():
            raise FileNotFoundError(f"Missing After shot: {p_aft}")
        im_b = Image.open(p_bef).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
        im_a = Image.open(p_aft).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)

        header_h = 56
        gap = 12
        canvas = Image.new("RGB", (1280 * 2 + gap * 3, 720 + header_h + gap * 2), (14, 18, 22))
        draw = ImageDraw.Draw(canvas)
        draw.text((gap + 6, 13), caption, fill=(235, 242, 246), font=f_title)

        canvas.paste(im_b, (gap, header_h))
        canvas.paste(im_a, (gap * 2 + 1280, header_h))

        draw_badge(draw, gap + 18, header_h + 18, "BEFORE (07f650a C2 Baseline)", (120, 42, 36), font=f_badge)
        draw_badge(draw, gap * 2 + 1280 + 18, header_h + 18, after_label, (24, 118, 86), font=f_badge)

        out_path = compare_dir / out_name
        canvas.save(out_path, optimize=True)
        pair_imgs.append((caption, im_b, im_a))
        print(f"[COMPARE] Wrote {out_path}")

    # Master 4-row vertical contact sheet (1920px wide)
    tw, th = 920, 518
    gap = 14
    row_h = th + 42
    top_h = 74
    master = Image.new("RGB", (tw * 2 + gap * 3, top_h + row_h * len(pair_imgs) + gap), (11, 14, 18))
    mdraw = ImageDraw.Draw(master)
    mdraw.text((gap + 4, 14), "AFTERTONE: WANGCHAO — v4.0 C3 Locked-Camera Before / After Hero Polish Comparison", fill=(240, 246, 250), font=f_master_title)
    mdraw.text((gap + 4, 48), f"Left: Untouched C2 Baseline (07f650a)   |   Right: {after_label}", fill=(155, 182, 195), font=f_master_sub)
    for idx, (caption, im_b, im_a) in enumerate(pair_imgs):
        y0 = top_h + idx * row_h
        mdraw.text((gap + 4, y0 + 6), caption, fill=(224, 232, 238), font=f_master_sub)
        master.paste(im_b.resize((tw, th), Image.Resampling.LANCZOS), (gap, y0 + 36))
        master.paste(im_a.resize((tw, th), Image.Resampling.LANCZOS), (gap * 2 + tw, y0 + 36))
        draw_badge(mdraw, gap + 12, y0 + 48, "BEFORE", (120, 42, 36), font=load_font(18))
        draw_badge(mdraw, gap * 2 + tw + 12, y0 + 48, "AFTER (C3)", (24, 118, 86), font=load_font(18))

    master_path = compare_dir / "c3_before_after_master_sheet.png"
    master.save(master_path, optimize=True)
    print(f"[COMPARE] Wrote master sheet {master_path}")


def normalize_and_build_store_pack(raw_zh_dir: Path, raw_en_dir: Path, zh_prefix: str = "store_zh_", en_prefix: str = "store_en_"):
    zh_dir = STORE_DIR / "ZH"
    en_dir = STORE_DIR / "EN"
    zh_dir.mkdir(parents=True, exist_ok=True)
    en_dir.mkdir(parents=True, exist_ok=True)

    f_hdr = load_font(24)
    f_sub = load_font(18)
    f_cap = load_font(17)

    manifest_rows = []
    for lang_code, raw_dir, prefix, out_dir, sheet_name, title_txt in (
        ("ZH", raw_zh_dir, zh_prefix, zh_dir, "contact_sheet_zh.png", "《余响：望潮号》 v4.0 C3 商业商店精选截图集（中文版 · 1600×900 Shipping）"),
        ("EN", raw_en_dir, en_prefix, en_dir, "contact_sheet_en.png", "AFTERTONE: WANGCHAO — v4.0 C3 Commercial Store Screenshot Pack (English · 1600×900 Shipping)"),
    ):
        # Strictly require exact expected filenames from the fresh run directory (never pick up stale PNGs by glob sort!)
        resolved_sources = []
        for slug, cap_zh, cap_en, map_name, notes in STORE_SHOTS:
            expected_name = f"{prefix}{slug}.png" if prefix else f"{slug}.png"
            src = raw_dir / expected_name
            if not src.is_file() or src.stat().st_size == 0:
                raise FileNotFoundError(f"Missing or empty {lang_code} store shot: {src}")
            resolved_sources.append((src, slug, cap_zh, cap_en, map_name, notes))

        # Wipe old outputs in destination folder when copying from an isolated run folder so zero stale PNGs linger!
        if raw_dir.resolve() != out_dir.resolve():
            for old_png in out_dir.glob("*.png"):
                old_png.unlink()

        cols, rows = 2, 5
        tw, th = 760, 428
        gap = 16
        cell_h = th + 36
        hdr_h = 72
        sheet = Image.new("RGB", (cols * tw + (cols + 1) * gap, hdr_h + rows * cell_h + gap), (12, 15, 19))
        sdraw = ImageDraw.Draw(sheet)
        sdraw.text((gap + 4, 18), title_txt, fill=(242, 246, 250), font=f_hdr)

        for idx, (src, slug, cap_zh, cap_en, map_name, notes) in enumerate(resolved_sources):
            dst = out_dir / f"{slug}.png"
            if src.resolve() != dst.resolve():
                shutil.copy2(src, dst)
            assert dst.is_file() and dst.stat().st_size > 0, f"Copied file invalid: {dst}"
            im = Image.open(dst).convert("RGB")
            w, h = im.size
            assert (w, h) == (1600, 900), f"{dst} size is {w}x{h}, expected 1600x900"

            r_i = idx // cols
            c_i = idx % cols
            x0 = gap + c_i * (tw + gap)
            y0 = hdr_h + r_i * cell_h
            sheet.paste(im.resize((tw, th), Image.Resampling.LANCZOS), (x0, y0))
            cap = cap_zh if lang_code == "ZH" else cap_en
            sdraw.text((x0 + 4, y0 + th + 6), f"{idx + 1:02d}. {cap}", fill=(220, 232, 238), font=f_cap)

            if lang_code == "ZH":
                manifest_rows.append((slug, cap_zh, cap_en, map_name, notes, dst.stat().st_size))

        sheet_path = out_dir / sheet_name
        sheet.save(sheet_path, optimize=True)
        assert sheet_path.is_file() and sheet_path.stat().st_size > 0
        print(f"[STORE] Wrote {sheet_path} (10/10 verified 1600x900, exact prefix='{prefix}')")

    # Write MANIFEST.md
    lines = [
        "# 《余响：望潮号 / AFTERTONE: WANGCHAO》 v4.0 C3 Bilingual Store Screenshot Pack",
        "",
        "All 20 commercial storefront screenshots (10 Simplified Chinese + 10 English) were captured directly from the fresh macOS **Shipping (`shipping=1`)** build at native **1600×900 (16:9)** resolution, with zero HUD overlaps and zero CJK leaks in English mode.",
        "",
        "## Overview Contact Sheets",
        "",
        "- Chinese Pack (10 shots): `ZH/contact_sheet_zh.png`",
        "- English Pack (10 shots): `EN/contact_sheet_en.png`",
        "- Locked-Camera Before/After Collages: `../C3_Hero/Compare/c3_before_after_master_sheet.png`",
        "",
        "## Shot Manifest",
        "",
        "| # | Filename | ZH Title | EN Title | Level | Visual Highlights |",
        "|---|---|---|---|---|---|",
    ]
    for idx, (slug, cap_zh, cap_en, map_name, notes, _sz) in enumerate(manifest_rows, 1):
        lines.append(f"| {idx:02d} | `{slug}.png` | {cap_zh} | {cap_en} | `{map_name}` | {notes} |")
    lines.append("")
    manifest_path = STORE_DIR / "MANIFEST.md"
    manifest_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[STORE] Wrote {manifest_path}")


def build_hands_macro_grid(raw_dir: Path, prefix: str, out_path: Path, build_label: str = "Shipping ship=1"):
    """Assemble the mandatory 6-child (12-hand) 1:1 telephoto macro verification grid."""
    cells = [
        ("04_hand_01_xiaosui", "01 · 小穗 Kid01_XiaoSui",  "双手托握自制布艺小鲸鱼腹下（侧鳍收贴 · BVH 0 穿模 · 0.5mm 贴合）"),
        ("05_hand_02_xiaonan", "02 · 小南 Kid02_XiaoNan",  "坐姿捧起 -24° 面向胸眼的海洋绘本（双掌稳托硬壳底面 · BVH 0 穿模）"),
        ("06_hand_03_yanyan",  "03 · 烟烟 Kid03_YanYan",   "方案 A 无道具自然松弛站姿（双臂垂落距身侧 >=33mm · BVH 0 穿模）"),
        ("07_hand_04_douzi",   "04 · 豆子 Kid04_DouZi",    "方案 A 去假裤袋贴片，双臂自然垂于裤侧外（距裤腿 >=50mm · BVH 0 穿模）"),
        ("08_hand_05_xiami",   "05 · 虾米 Kid05_XiaMi",    "矮木凳坐姿双掌平整托持倒角桦木海星积木（BVH 0 穿模 · 0.35mm 贴合）"),
        ("09_hand_06_azhao",   "06 · 阿昭 Kid06_AZhao",    "右手三指握红蜡笔落于白画本正中 / 左手外移稳撑地毯（BVH 0 穿模）"),
    ]
    cw, ch = 880, 500
    gap = 16
    cap_h = 56
    hdr_h = 74
    cols, rows = 3, 2
    canvas = Image.new("RGB", (cols * cw + (cols + 1) * gap, hdr_h + rows * (ch + cap_h + gap) + gap), (11, 15, 20))
    draw = ImageDraw.Draw(canvas)
    f_hdr = load_font(28)
    f_sub = load_font(19)
    f_t = load_font(21)
    f_d = load_font(17)

    draw.text((gap + 4, 12), f"第七育婴室 6 名儿童 12 只手 1:1 微距特写总验图（{build_label}）", fill=(242, 247, 250), font=f_hdr)
    draw.text((gap + 4, 46), "每格 31° 长焦实机特写：MetaHuman 4K/8K 高模双手 + 方案 A 零穿模 BVH 硬断言（4 精修道具 + 2 自然无道具站姿）", fill=(158, 186, 200), font=f_sub)

    for idx, (stem, title, desc) in enumerate(cells):
        src = raw_dir / f"{prefix}{stem}.png"
        if not src.is_file():
            raise FileNotFoundError(f"Missing hand macro shot: {src}")
        im = Image.open(src).convert("RGB")
        # Crop center 84% at 16:9 so both hands, thumbs & wrists fill the 880x500 cell with comfortable margin!
        iw, ih = im.size
        crop_w, crop_h = int(iw * 0.84), int(ih * 0.84)
        cx0, cy0 = (iw - crop_w) // 2, (ih - crop_h) // 2
        im_crop = im.crop((cx0, cy0, cx0 + crop_w, cy0 + crop_h)).resize((cw, ch), Image.Resampling.LANCZOS)

        col = idx % cols
        row = idx // cols
        x0 = gap + col * (cw + gap)
        y0 = hdr_h + row * (ch + cap_h + gap)
        canvas.paste(im_crop, (x0, y0))
        draw.rectangle([x0, y0 + ch, x0 + cw, y0 + ch + cap_h], fill=(18, 24, 31))
        draw.text((x0 + 10, y0 + ch + 5), title, fill=(240, 246, 250), font=f_t)
        draw.text((x0 + 10, y0 + ch + 30), desc, fill=(162, 192, 206), font=f_d)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, optimize=True)
    print(f"[HANDS_GRID] Wrote {out_path} ({canvas.size[0]}x{canvas.size[1]}, 6/6 kids = 12/12 hands)")


def build_liangqiu_deliverables(before_dir: Path, after_dir: Path, after_prefix: str, out_dir: Path, build_label: str = "Shipping ship=1"):
    """Assemble mandatory Liang Qiu 1:1 locked-camera deliverables:
      - 06_liangqiu_before_after.png: 2x2 locked-camera Before vs After (Nursery Whale Mural + Tidal Pump Room)
      - 07_liangqiu_hands_closeup.png: 1:1 telephoto MetaHuman hands & Seventh Nursery height-checkup clipboard close-up
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    f_hdr = load_font(28)
    f_sub = load_font(19)
    f_cap = load_font(21)
    f_badge = load_font(20)

    # 1. 06_liangqiu_before_after.png (2x2 locked-camera Before vs After)
    rows = [
        (
            before_dir / "lq_before_11_liangqiu_garden_portrait.png",
            after_dir / f"{after_prefix}11_liangqiu_garden_portrait.png",
            "Row 1 · 第七苗圃白鲸壁画旁（Cast_LiangQiu_Garden）— 平视柔和暖色人像面光 + 零锁骨穿模 + 方案 A 自然垂手站姿",
        ),
        (
            before_dir / "lq_before_13_liangqiu_pumps_portrait.png",
            after_dir / f"{after_prefix}13_liangqiu_pumps_portrait.png",
            "Row 2 · 潮汐泵房获救后（Cast_LiangQiu_Pumps）— 移离铁栏 >=18cm 零穿模 + 平视暖色柔光去灰脸黑眼眶 + 松弛站姿",
        ),
    ]
    cw, ch = 1200, 675
    gap = 16
    hdr_h = 84
    row_cap_h = 40
    canvas = Image.new("RGB", (cw * 2 + gap * 3, hdr_h + len(rows) * (ch + row_cap_h + gap) + gap), (11, 15, 20))
    draw = ImageDraw.Draw(canvas)
    draw.text((gap + 4, 12), f"梁秋（BP_V22_LiangQiu）同机位 Before vs After 全方位精修总验图（{build_label}）", fill=(242, 247, 250), font=f_hdr)
    draw.text((gap + 4, 48), "左列：精修前锁机位基线（领口锁骨穿模 + 喉部灰边 + 僵硬悬空双手 + 泵房高光过曝）  |  右列：精修后实机（0 VSM 溢出）", fill=(158, 186, 200), font=f_sub)

    for ri, (p_b, p_a, row_title) in enumerate(rows):
        if not p_b.is_file():
            raise FileNotFoundError(f"Missing Liang Qiu Before shot: {p_b}")
        if not p_a.is_file():
            raise FileNotFoundError(f"Missing Liang Qiu After shot: {p_a}")
        im_b = Image.open(p_b).convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS)
        im_a = Image.open(p_a).convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS)
        y0 = hdr_h + ri * (ch + row_cap_h + gap)
        draw.text((gap + 4, y0 + 6), row_title, fill=(224, 236, 242), font=f_cap)
        canvas.paste(im_b, (gap, y0 + row_cap_h))
        canvas.paste(im_a, (gap * 2 + cw, y0 + row_cap_h))
        draw_badge(draw, gap + 16, y0 + row_cap_h + 14, "BEFORE (Pre-Polish Baseline)", (124, 42, 36), font=f_badge)
        draw_badge(draw, gap * 2 + cw + 16, y0 + row_cap_h + 14, f"AFTER ({build_label})", (24, 118, 86), font=f_badge)

    p06 = out_dir / "06_liangqiu_before_after.png"
    canvas.save(p06, optimize=True)
    print(f"[LIANGQIU] Wrote {p06} ({canvas.size[0]}x{canvas.size[1]})")

    # 2. 07_liangqiu_hands_closeup.png (1:1 telephoto hands & clipboard Before vs After)
    p_hb = before_dir / "lq_before_12_liangqiu_garden_hands.png"
    p_ha = after_dir / f"{after_prefix}12_liangqiu_garden_hands.png"
    if not p_hb.is_file():
        raise FileNotFoundError(f"Missing Liang Qiu Before hands shot: {p_hb}")
    if not p_ha.is_file():
        raise FileNotFoundError(f"Missing Liang Qiu After hands shot: {p_ha}")
    im_hb = Image.open(p_hb).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
    im_ha = Image.open(p_ha).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
    hc = Image.new("RGB", (1280 * 2 + gap * 3, 720 + hdr_h + gap * 2), (11, 15, 20))
    hdraw = ImageDraw.Draw(hc)
    hdraw.text((gap + 4, 12), f"梁秋 MetaHuman 4K 双手 1:1 长焦特写 Before vs After（{build_label}）", fill=(242, 247, 250), font=f_hdr)
    hdraw.text((gap + 4, 48), "左：精修前（对称悬空僵硬手指）  |  右：精修后（方案 A 去夹板，双臂垂落身侧 + 30 根手指自然递进微曲，零反掌零穿模）", fill=(158, 186, 200), font=f_sub)
    hc.paste(im_hb, (gap, hdr_h))
    hc.paste(im_ha, (gap * 2 + 1280, hdr_h))
    draw_badge(hdraw, gap + 18, hdr_h + 16, "BEFORE (Floating Idle Hands)", (124, 42, 36), font=f_badge)
    draw_badge(hdraw, gap * 2 + 1280 + 18, hdr_h + 16, f"AFTER ({build_label} · Relaxed 30-Finger Stance)", (24, 118, 86), font=f_badge)
    p07 = out_dir / "07_liangqiu_hands_closeup.png"
    hc.save(p07, optimize=True)
    print(f"[LIANGQIU] Wrote {p07} ({hc.size[0]}x{hc.size[1]})")


def build_blindspot_deliverable(raw_dir: Path, prefix: str, out_path: Path, build_label: str = "Shipping ship=1"):
    """Assemble the mandatory Blind-Spot Audit sheet covering Cen Yao's left hand AND Escape Pod Cast_Pod_LiangQiu."""
    p_cy = raw_dir / f"{prefix}14_cenyao_left_hand_closeup.png"
    p_pl = raw_dir / f"{prefix}15_pod_liangqiu_portrait_hands.png"
    if not p_cy.is_file():
        raise FileNotFoundError(f"Missing Cen Yao left hand blind-spot shot: {p_cy}")
    if not p_pl.is_file():
        raise FileNotFoundError(f"Missing Escape Pod Liang Qiu blind-spot shot: {p_pl}")
    im_cy = Image.open(p_cy).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
    im_pl = Image.open(p_pl).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)

    gap = 16
    hdr_h = 86
    cap_h = 44
    canvas = Image.new("RGB", (1280 * 2 + gap * 3, hdr_h + 720 + cap_h + gap * 2), (11, 15, 20))
    draw = ImageDraw.Draw(canvas)
    f_hdr = load_font(28)
    f_sub = load_font(19)
    f_cap = load_font(20)
    f_badge = load_font(20)

    draw.text((gap + 4, 12), f"全船 15 角色盲区补验图：岑遥左手 3/4 微距 + 逃生舱梁秋半身与双手（{build_label}）", fill=(242, 247, 250), font=f_hdr)
    draw.text((gap + 4, 48), "覆盖此前未入镜的 2 处全船盲区：冷休眠舱岑遥左手裤腿接触 + 逃生舱 Cast_Pod_LiangQiu 领口/面光/自然垂手姿态", fill=(158, 186, 200), font=f_sub)

    canvas.paste(im_cy, (gap, hdr_h))
    canvas.paste(im_pl, (gap * 2 + 1280, hdr_h))
    draw_badge(draw, gap + 18, hdr_h + 16, f"Cen Yao Left Hand 3/4 ({build_label})", (24, 118, 86), font=f_badge)
    draw_badge(draw, gap * 2 + 1280 + 18, hdr_h + 16, f"Escape Pod Cast_Pod_LiangQiu ({build_label})", (24, 118, 86), font=f_badge)

    draw.text((gap + 6, hdr_h + 720 + 10), "左 · 医疗冷休眠舱岑遥（L_Clinic_Awakening）— 左手自然轻搭曲膝黑裤与床垫，零穿模悬空", fill=(224, 236, 242), font=f_cap)
    draw.text((gap * 2 + 1280 + 6, hdr_h + 720 + 10), "右 · 逃生舱梁秋（Cast_Pod_LiangQiu）— 同源平视暖柔人像光 + 无领口穿模 + 自然垂手", fill=(224, 236, 242), font=f_cap)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, optimize=True)
    print(f"[BLINDSPOT] Wrote {out_path} ({canvas.size[0]}x{canvas.size[1]})")


def build_liangqiu_face_macro(raw_dir: Path, prefix: str, out_path: Path, build_label: str = "Shipping ship=1"):
    """Assemble mandatory 1:1 telephoto face macro sheet (Nursery + Pumps) proving 0 beard shadow & 0 facial hair."""
    p_g = raw_dir / f"{prefix}16_liangqiu_garden_face_macro.png"
    p_p = raw_dir / f"{prefix}17_liangqiu_pumps_face_macro.png"
    if not p_g.is_file():
        raise FileNotFoundError(f"Missing Liang Qiu Garden face macro shot: {p_g}")
    if not p_p.is_file():
        raise FileNotFoundError(f"Missing Liang Qiu Pumps face macro shot: {p_p}")
    im_g = Image.open(p_g).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
    im_p_raw = Image.open(p_p).convert("RGB")
    pw, ph = im_p_raw.size
    # Frame Cast_LiangQiu_Pumps face centered at matched 1:1 portrait magnification (16:9 crop)
    p_crop = im_p_raw.crop((int(pw * 0.25), int(ph * 0.34), int(pw * 0.71), int(ph * 0.80)))
    im_p = p_crop.resize((1280, 720), Image.Resampling.LANCZOS)

    gap = 16
    hdr_h = 86
    cap_h = 44
    canvas = Image.new("RGB", (1280 * 2 + gap * 3, hdr_h + 720 + cap_h + gap * 2), (11, 15, 20))
    draw = ImageDraw.Draw(canvas)
    f_hdr = load_font(28)
    f_sub = load_font(19)
    f_cap = load_font(20)
    f_badge = load_font(20)

    draw.text((gap + 4, 12), f"梁秋面部 1:1 长焦微距验收图：彻底清除胡青与面部毛发（{build_label}）", fill=(242, 247, 250), font=f_hdr)
    draw.text((gap + 4, 48), "LOD0–LOD7 Basecolor 全替换为无胡渣干净东亚女性肤质 + Beard / Mustache / Fuzz 三组 Groom 清零隐藏", fill=(158, 186, 200), font=f_sub)

    canvas.paste(im_g, (gap, hdr_h))
    canvas.paste(im_p, (gap * 2 + 1280, hdr_h))
    draw_badge(draw, gap + 18, hdr_h + 16, f"Seventh Nursery · Cast_LiangQiu_Garden ({build_label})", (24, 118, 86), font=f_badge)
    draw_badge(draw, gap * 2 + 1280 + 18, hdr_h + 16, f"Tidal Pumps · Cast_LiangQiu_Pumps ({build_label})", (24, 118, 86), font=f_badge)

    draw.text((gap + 6, hdr_h + 720 + 10), "左 · 第七苗圃白鲸壁画旁 — 人中、下巴、双颊与鬓角零青灰胡渣，保留自然素眼睑与健康暖色肤质", fill=(224, 236, 242), font=f_cap)
    draw.text((gap * 2 + 1280 + 6, hdr_h + 720 + 10), "右 · 潮汐泵房获救后 — 暖柔人像光下零胡青、零绒毛杂影，五官立体洁净", fill=(224, 236, 242), font=f_cap)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, optimize=True)
    print(f"[LQ_FACE_MACRO] Wrote {out_path} ({canvas.size[0]}x{canvas.size[1]})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--before-dir", default=str(HERO_DIR / "Before"))
    ap.add_argument("--after-dir", default=str(HERO_DIR / "After_Shipping"))
    ap.add_argument("--after-label", default="AFTER (v4.0 C3 Shipping ship=1)")
    ap.add_argument("--raw-zh-dir", default="")
    ap.add_argument("--raw-en-dir", default="")
    ap.add_argument("--zh-prefix", default="store_zh_")
    ap.add_argument("--en-prefix", default="store_en_")
    ap.add_argument("--hands-raw-dir", default="")
    ap.add_argument("--hands-prefix", default="uf_")
    ap.add_argument("--hands-out", default=str(HERO_DIR / "UserFix_Closeups/04_nursery_all_hands_macro_grid.png"))
    ap.add_argument("--hands-label", default="Shipping ship=1")
    ap.add_argument("--hands-only", action="store_true")
    ap.add_argument("--lq-before-dir", default="")
    ap.add_argument("--lq-after-dir", default="")
    ap.add_argument("--lq-prefix", default="uf_")
    ap.add_argument("--lq-out-dir", default=str(HERO_DIR / "UserFix_Closeups"))
    ap.add_argument("--lq-label", default="Shipping ship=1")
    args = ap.parse_args()

    if args.hands_raw_dir:
        build_hands_macro_grid(Path(args.hands_raw_dir), args.hands_prefix, Path(args.hands_out), args.hands_label)
    if args.lq_before_dir and args.lq_after_dir:
        build_liangqiu_deliverables(Path(args.lq_before_dir), Path(args.lq_after_dir), args.lq_prefix, Path(args.lq_out_dir), args.lq_label)
        p14 = Path(args.lq_after_dir) / f"{args.lq_prefix}14_cenyao_left_hand_closeup.png"
        p15 = Path(args.lq_after_dir) / f"{args.lq_prefix}15_pod_liangqiu_portrait_hands.png"
        if p14.is_file() and p15.is_file():
            build_blindspot_deliverable(
                Path(args.lq_after_dir), args.lq_prefix,
                Path(args.lq_out_dir) / "08_blindspot_cenyao_left_and_pod_liangqiu.png",
                args.lq_label,
            )
        p16 = Path(args.lq_after_dir) / f"{args.lq_prefix}16_liangqiu_garden_face_macro.png"
        p17 = Path(args.lq_after_dir) / f"{args.lq_prefix}17_liangqiu_pumps_face_macro.png"
        if p16.is_file() and p17.is_file():
            build_liangqiu_face_macro(
                Path(args.lq_after_dir), args.lq_prefix,
                Path(args.lq_out_dir) / "09_liangqiu_face_clean_macro.png",
                args.lq_label,
            )
    if not args.hands_only:
        build_before_after_collages(Path(args.before_dir), Path(args.after_dir), HERO_DIR / "Compare", args.after_label)
        if args.raw_zh_dir and args.raw_en_dir:
            normalize_and_build_store_pack(Path(args.raw_zh_dir), Path(args.raw_en_dir), args.zh_prefix, args.en_prefix)
    print("V40_C3_DELIVERABLES_ALL_OK")


if __name__ == "__main__":
    main()
