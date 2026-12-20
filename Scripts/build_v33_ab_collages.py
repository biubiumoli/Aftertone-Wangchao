#!/usr/bin/env python3
"""
v3.3 Phase 2 Locked-Camera Before/After HD Collage Builder.
Generates 6 clean, high-resolution annotated comparison sheets into the artifact directory:
  /Users/luolingrui/.gemini/antigravity/brain/517a054f-a871-4729-89bf-f30e4af7c3db/v33_phase2_ab/
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path("/Users/luolingrui/codex_project/AftertoneUE")
BEFORE = ROOT / "Saved/V33/Before"
AFTER = ROOT / "Saved/V33/After"
OUT = Path("/Users/luolingrui/.gemini/antigravity/brain/517a054f-a871-4729-89bf-f30e4af7c3db/v33_phase2_ab")
OUT.mkdir(parents=True, exist_ok=True)

FONT_BOLD = ROOT / "Content/Fonts/SourceHanSansSC-Bold.otf"
FONT_REG = ROOT / "Content/Fonts/SourceHanSansSC-Regular.otf"


def font(sz: int, bold: bool = True):
    p = FONT_BOLD if bold else FONT_REG
    return ImageFont.truetype(str(p), sz)


def load_fit(path: Path, w: int, h: int) -> Image.Image:
    im = Image.open(path).convert("RGB")
    return im.resize((w, h), Image.Resampling.LANCZOS)


def make_grid(title: str, subtitle: str, panels: list, cols: int, pw: int, ph: int, out_name: str):
    """panels = list of (Path, badge_text, badge_color_rgb)"""
    rows = (len(panels) + cols - 1) // cols
    pad = 20
    hdr_h = 86
    lbl_h = 38
    W = pad + cols * (pw + pad)
    H = hdr_h + rows * (ph + lbl_h + pad) + pad
    canvas = Image.new("RGB", (W, H), (14, 18, 22))
    d = ImageDraw.Draw(canvas)

    # Top title strip
    d.rectangle([0, 0, W, hdr_h - 6], fill=(20, 28, 34))
    d.rectangle([0, hdr_h - 6, W, hdr_h - 3], fill=(46, 178, 162))
    d.text((pad, 14), title, fill=(240, 246, 244), font=font(28, True))
    d.text((pad, 50), subtitle, fill=(156, 186, 188), font=font(17, False))

    for idx, (img_path, label, col) in enumerate(panels):
        r, c = divmod(idx, cols)
        x = pad + c * (pw + pad)
        y = hdr_h + pad // 2 + r * (ph + lbl_h + pad)
        # Label bar
        d.rectangle([x, y, x + pw, y + lbl_h], fill=(24, 32, 38))
        d.rectangle([x, y, x + 7, y + lbl_h], fill=col)
        d.text((x + 16, y + 7), label, fill=col, font=font(18, True))
        # Image frame
        im = load_fit(img_path, pw, ph)
        canvas.paste(im, (x, y + lbl_h))
        d.rectangle([x, y, x + pw, y + lbl_h + ph], outline=(58, 76, 82), width=2)

    out_path = OUT / out_name
    canvas.save(out_path, optimize=True)
    print(f"  [OK] {out_path.name} ({W}x{H})")


def main():
    print("=== Building v3.3 Phase 2 HD Before/After Collages ===")
    # 1. Act1 Single Maintenance Cell 3D Slot Insertion & Opposite-Wing Blackout
    make_grid(
        "v3.3 #1 · 潮汐大厅单电芯 3D 实体插槽与对侧通道断电演出（同机位锁定对比）",
        "Before (v3.2): 纯平底座 + 双侧常亮灯光   ｜   After (v3.3): 实体双槽钛合金座、电芯推入动画、右翼升降井顶灯/电缆归零熄灭 + 红锁告警灯",
        [
            (BEFORE / "before_01_distributor_wings.png", "BEFORE (v3.2) · 原始空底座与双翼常亮", (180, 192, 198)),
            (AFTER / "01_distributor_sliding.png", "AFTER · 长按 1.5s 推入 3D 维护电芯进入 A 槽", (245, 190, 72)),
            (AFTER / "01_distributor_blackout.png", "AFTER · A 路通电亮青 · B 路升降井 0 lm 断电 + 暗红锁闭灯", (64, 232, 184)),
        ],
        cols=3, pw=720, ph=405, out_name="01_ab_distributor_cell_blackout.png",
    )

    # 2. Acoustic Detective Elevation: Dual-Track Voiceprint Overlay + Ship-Wide Bulkhead Knocking Sonar
    make_grid(
        "v3.3 #2 · 声学侦探升级：双轨声纹叠合比对 + 全船 [Q] 舱壁敲击方位声呐（同机位锁定对比）",
        "宿舍床头从纯黑方盒升级为 3D 双铝卷轴磁带机 + 可拖拽双轨波形叠合台；四张地图均支持敲壁方向声呐脉冲与生还者回敲定位",
        [
            (BEFORE / "before_02_quarters_tape.png", "BEFORE (v3.2) · 宿舍纯黑方块磁带机（无比对交互）", (180, 192, 198)),
            (AFTER / "02_voiceprint_misaligned.png", "AFTER · 3D 双卷轴 + 双轨错位 (-420 ms, 0%) 拒绝锁定", (245, 176, 66)),
            (AFTER / "02_voiceprint_aligned.png", "AFTER · 拖拽对齐 (+0 ms, 100%) 翠绿共振锁定报时轨", (64, 238, 178)),
            (AFTER / "06_clinic_sonar_sonar_reply.png", "AFTER · 诊疗室敲壁 → 下层泵井梁秋扳手回响 + 180° 声呐脉冲", (92, 224, 245)),
        ],
        cols=2, pw=880, ph=495, out_name="02_ab_voiceprint_and_sonar.png",
    )

    # 3. HYD/04 3D Twin-Cylinder Rig + Analog Needles + UV Shortcut
    make_grid(
        "v3.3 #3 · 潮汐泵房 HYD/04 玻意耳 3D 双缸液柱、机械指针与底部低遮挡操作条（同机位锁定对比）",
        "Before: 全屏居中 2D 框遮挡墙面   ｜   After: 台面 3D 铆接双缸视镜液柱 + 红区抖动指针 + 绿灯锁闭 + uv_pumps 工程师旁通稳压速解",
        [
            (BEFORE / "before_03_hyd04_panel.png", "BEFORE (v3.2) · 平面 2D 墙板（无 3D 实体缸体与指针）", (180, 192, 198)),
            (AFTER / "03_hyd04_open_unequalized.png", "AFTER · 初始 8.0 MPa 液柱与底部控制条（含 UV 暗记速解钮）", (92, 224, 245)),
            (AFTER / "03_hyd04_locked_4mpa.png", "AFTER · 4.00 MPa 双缸齐平转绿 · 双表针指绿 · 顶部锁闭灯点亮", (64, 238, 178)),
        ],
        cols=3, pw=720, ph=405, out_name="03_ab_hyd04_3d_twin_cylinders.png",
    )

    # 4. PWR/06 3D 4-Lug Copper Busbar + Megohmmeter Probe + Blue Arc + Knife Switches
    make_grid(
        "v3.3 #4 · 货运升降井 PWR/06 3D 铜排母线、兆欧表探针电弧与联动刀闸（同机位锁定对比）",
        "Before: 静态文字规程板   ｜   After: 4 铜排开放电柜 + C 支路 0.2 MΩ 触测迸出蓝白 3D 电弧 + 物理联动翻开刀闸 + 低遮挡底栏",
        [
            (BEFORE / "before_04_pwr06_panel.png", "BEFORE (v3.2) · 平面静态文字规程板（无铜排与探针）", (180, 192, 198)),
            (AFTER / "04_pwr06_probe_arc.png", "AFTER · 阶段 1 兆欧表触测 C 支路 (0.2 MΩ) 迸出蓝白 3D 电弧", (96, 214, 255)),
            (AFTER / "04_pwr06_knives_thrown.png", "AFTER · 阶段 2 隔离故障并断开 L-03/L-04（3D 刀闸联动翻开）", (64, 238, 178)),
        ],
        cols=3, pw=720, ph=405, out_name="04_ab_pwr06_3d_probe_arc_knives.png",
    )

    # 5. Archive 00:17 CopperSeal Dynamic Graphite Reveal (0% / 50% / 100%)
    make_grid(
        "v3.3 #5 · 00:17 铅铜签章盘动态石墨拓印材质演变（0% → 50% → 100% 对比 + [Esc] 关闭修复）",
        "Before: 50% 进度仍为静止黄铜贴图   ｜   After: 绑定 MPC PaperTiltReveal，氧化青铜(0%) → 斜向碳墨半扫显影(50%) → 全盘石墨浮雕 00:17 齿痕(100%)",
        [
            (BEFORE / "before_05_copper_seal_50.png", "BEFORE (v3.2) · 50% 进度盘面毫无拓印变化（静止黄铜）", (180, 192, 198)),
            (AFTER / "05_copper_rub_0.png", "AFTER · 0% 初始氧化暗铜（00:17 压痕模糊难辨）", (214, 168, 92)),
            (AFTER / "05_copper_rub_50.png", "AFTER · 50% 实时斜向石墨碳墨扫过半盘（左侧显影）", (96, 214, 255)),
            (AFTER / "05_copper_rub_100.png", "AFTER · 100% 全盘石墨浮雕 · 00:17 与 24 齿痕锐利封存", (64, 238, 178)),
        ],
        cols=2, pw=880, ph=495, out_name="05_ab_copper_seal_graphite_triptych.png",
    )

    # 6. Exploration Payoff (106.6 MHz + 4/4 Deductions) & Post-Completion Timeline Branch Select
    make_grid(
        "v3.3 #6 · 探索收益回环（106.6 MHz + 4/4 推理深层质询 & 金章）与通关航程分歧回溯直达",
        "通关任意结局永久解锁主标题与抵达档案三处关键分歧点直达；集齐 106.6 MHz 求救频段与 4/4 矛盾推演解锁终局质询及金色「★ 全证核验」章",
        [
            (AFTER / "07_payoff_title_branches.png", "主标题 · 航程回溯三大分歧点直达（通关任一结局解锁）", (92, 224, 245)),
            (AFTER / "07_payoff_full_evidence_choice.png", "终局对话 · 解锁「★ ［全证深层质询］」隐藏选项", (248, 204, 76)),
            (AFTER / "07_payoff_ending_gold_badge_branches.png", "回收港抵达档案 · 金色「★ 全证核验」章 + 分歧点直达", (64, 238, 178)),
        ],
        cols=3, pw=720, ph=405, out_name="06_v33_exploration_payoff_and_branches.png",
    )
    print("=== ALL 6 HD COLLAGES GENERATED ===")


if __name__ == "__main__":
    main()
