#!/usr/bin/env python3
"""Generate crisp 2K illuminated instrument display & engraved dial textures for AFTERTONE v1.4 hero props!"""
from __future__ import annotations

from pathlib import Path
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = (Path(__file__).resolve().parent.parent / "RawAssets/CinemaPBR/PropDisplays")
OUT.mkdir(parents=True, exist_ok=True)

FONT_PATHS = [
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    str(Path(__file__).resolve().parent.parent / "Content/Fonts/AftertoneCJK.ttf"),
]


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    for fp in FONT_PATHS:
        if not Path(fp).exists():
            continue
        for idx in ((2, 1, 0) if bold else (1, 0, 2)):
            try:
                return ImageFont.truetype(fp, size, index=idx)
            except Exception:
                continue
    return ImageFont.load_default()


def make_buoy_crt() -> None:
    """Glowing retro-aerospace phosphor-teal CRT oscilloscope screen for COM/02 Buoy Console."""
    W, H = 1024, 512
    img = Image.new("RGB", (W, H), (4, 18, 17))
    draw = ImageDraw.Draw(img)

    # Subtle radial CRT glass phosphor vignette
    yy, xx = np.mgrid[0:H, 0:W]
    r2 = ((xx - W / 2) / (W * 0.52)) ** 2 + ((yy - H / 2) / (H * 0.55)) ** 2
    vig = np.clip(1.0 - 0.55 * r2, 0.25, 1.0)
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:, :, 0] = 6 * vig
    arr[:, :, 1] = 34 * vig
    arr[:, :, 2] = 32 * vig
    # Horizontal scanlines
    arr[::3, :, :] *= 0.78
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img)

    # Oscilloscope reticle grid
    for x in range(48, W - 48, 64):
        draw.line([(x, 76), (x, H - 72)], fill=(14, 62, 58), width=1)
    for y in range(76, H - 64, 52):
        draw.line([(48, y), (W - 48, y)], fill=(14, 62, 58), width=1)
    draw.rectangle([(48, 76), (W - 48, H - 72)], outline=(38, 152, 140), width=3)

    # Glowing phosphor waveform (Channel A: looping broadcast; Channel B: S-S-S-L knocking pulse!)
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    pts_a, pts_b = [], []
    for x in range(56, W - 56, 3):
        u = (x - 56) / float(W - 112)
        # Upper trace: rhythmic carrier wave
        ya = 175 + int(28 * math.sin(u * 26.0) * (0.4 + 0.6 * math.sin(u * 5.0) ** 2))
        pts_a.append((x, ya))
        # Lower trace: iconic 3-short-1-long acoustic spikes!
        spike = 0.0
        for c, w in ((0.18, 0.018), (0.30, 0.018), (0.42, 0.018), (0.64, 0.065)):
            spike += math.exp(-((u - c) / w) ** 2) * math.sin(u * 140.0)
        yb = 335 + int(56 * spike + 6 * math.sin(u * 40.0))
        pts_b.append((x, yb))
    gdraw.line(pts_a, fill=(52, 232, 206), width=5)
    gdraw.line(pts_b, fill=(255, 184, 72), width=6)
    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=6))
    img = Image.fromarray(np.clip(np.asarray(img, np.int16) + np.asarray(glow_blur, np.int16) + np.asarray(glow, np.int16), 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(img)

    f_hdr = load_font(28, bold=True)
    f_sm = load_font(22, bold=False)
    draw.text((52, 24), "COM / 02  ·  望潮号通讯浮标双工监听", font=f_hdr, fill=(116, 246, 232))
    draw.text((740, 28), "420.17 MHz", font=f_sm, fill=(255, 198, 92))
    draw.text((64, 90), "CH-A  循环封存带 #07 [回放中]", font=f_sm, fill=(92, 232, 214))
    draw.text((64, 258), "CH-B  舱体拾音回线   [三短一长 · 实况]", font=f_sm, fill=(255, 192, 86))
    draw.text((52, H - 54), "状态：双工缓存锁存  //  按红色静音键切断自动回放", font=f_sm, fill=(138, 224, 214))
    img.save(OUT / "T_Prop_BuoyCRT.png")
    print("  wrote T_Prop_BuoyCRT.png")


def make_buoy_label() -> None:
    """Weathered engineering inspection tag & handwritten reminder on COM/02 front fascia."""
    W, H = 1024, 512
    img = Image.new("RGB", (W, H), (222, 214, 194))
    draw = ImageDraw.Draw(img)
    # Subtle paper grain
    rng = np.random.default_rng(77)
    arr = np.asarray(img, np.float32) + rng.normal(0, 6.0, (H, W, 3))
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(img)

    draw.rectangle([(18, 18), (W - 18, H - 18)], outline=(44, 52, 56), width=8)
    draw.rectangle([(18, 18), (W - 18, 118)], fill=(34, 48, 52))
    f_hdr = load_font(44, bold=True)
    f_mid = load_font(34, bold=False)
    f_note = load_font(40, bold=True)
    draw.text((48, 40), "东海港务局  //  COM-02 浮标检定签", font=f_hdr, fill=(238, 234, 220))
    draw.text((48, 148), "站号：WANGCHAO-420   频段：VHF / 17", font=f_mid, fill=(46, 54, 58))
    draw.text((48, 206), "封存演习带：第 7 次录制（循环锁存）", font=f_mid, fill=(46, 54, 58))
    draw.line([(48, 278), (W - 48, 278)], fill=(120, 114, 102), width=3)
    draw.text((48, 312), "手写备注：先关掉红键，再按节拍回敲！", font=f_note, fill=(176, 48, 34))
    draw.text((48, 384), "— 切勿直接拆走浮标，里面有人", font=f_mid, fill=(150, 44, 34))
    img.save(OUT / "T_Prop_BuoyLabel.png")
    print("  wrote T_Prop_BuoyLabel.png")


def make_cell_meter() -> None:
    """5-bar glowing charge status meter plate for Maintenance Power Cell."""
    W, H = 512, 512
    img = Image.new("RGB", (W, H), (14, 22, 24))
    draw = ImageDraw.Draw(img)
    draw.rectangle([(14, 14), (W - 14, H - 14)], outline=(64, 112, 108), width=6)
    f_hdr = load_font(34, bold=True)
    f_sm = load_font(26, bold=False)
    draw.text((38, 36), "PWR-CELL // 48V 16A", font=f_hdr, fill=(170, 236, 226))
    draw.text((38, 86), "望潮号维护应急电池单元", font=f_sm, fill=(116, 186, 178))
    # 5 bright glowing charge bars
    for i in range(5):
        x0 = 42 + i * 88
        draw.rectangle([(x0, 154), (x0 + 70, 326)], fill=(28, 244, 176), outline=(180, 255, 230), width=3)
    draw.text((42, 356), "CHARGE: 98%  ·  READY", font=f_hdr, fill=(76, 248, 194))
    # Hazard footer stripe
    for x in range(-H, W + H, 48):
        draw.polygon([(x, 424), (x + 24, 424), (x - 16, 496), (x - 40, 496)], fill=(236, 174, 32))
    img.save(OUT / "T_Prop_CellMeter.png")
    print("  wrote T_Prop_CellMeter.png")


def make_tape_vu() -> None:
    """Dual backlit warm-amber analog VU meter plate for M4 Reel-to-Reel Tape Deck."""
    W, H = 1024, 512
    img = Image.new("RGB", (W, H), (22, 20, 18))
    draw = ImageDraw.Draw(img)
    f_hdr = load_font(30, bold=True)
    f_sm = load_font(24, bold=True)

    for idx, (cx, label, needle_deg) in enumerate([(262, "CH-L  主轨", -16), (762, "CH-R  报时轨 00:17", 18)]):
        # Warm glowing backlit VU window
        x0, y0, x1, y1 = cx - 220, 56, cx + 220, 336
        draw.rectangle([(x0, y0), (x1, y1)], fill=(248, 206, 118), outline=(58, 52, 46), width=10)
        # Curved decibel scale arc
        piv = (cx, y1 + 36)
        r = 250
        for deg in range(-44, 45, 4):
            rad = math.radians(deg - 90)
            p1 = (piv[0] + math.cos(rad) * (r - 22), piv[1] + math.sin(rad) * (r - 22))
            p2 = (piv[0] + math.cos(rad) * r, piv[1] + math.sin(rad) * r)
            col = (196, 36, 28) if deg > 12 else (36, 32, 28)
            draw.line([p1, p2], fill=col, width=4 if deg % 12 == 0 else 2)
        draw.text((cx - 32, y0 + 132), "VU", font=load_font(44, bold=True), fill=(52, 44, 34))
        draw.text((x0 + 24, y0 + 20), label, font=f_sm, fill=(46, 40, 32))
        # Sharp black meter needle
        nr = math.radians(needle_deg - 90)
        tip = (piv[0] + math.cos(nr) * (r + 8), piv[1] + math.sin(nr) * (r + 8))
        draw.line([piv, tip], fill=(24, 18, 16), width=6)
        draw.ellipse([(cx - 28, y1 - 22), (cx + 28, y1 + 34)], fill=(38, 36, 34))

    draw.text((54, 386), "MAG/09-WC // 事故母盘双轨开盘机   19.05 cm/s   站时 00:17", font=f_hdr, fill=(224, 198, 144))
    draw.text((54, 438), "[ 倒带 REW ]   [ 播放 PLAY ]   [ 锁定 SYNC ]   [ 停止 STOP ]", font=f_sm, fill=(142, 224, 214))
    img.save(OUT / "T_Prop_TapeVU.png")
    print("  wrote T_Prop_TapeVU.png")


def make_seal_face() -> None:
    """Precision horological engraved 00:17 mechanical brass timestamp seal dial."""
    S = 1024
    img = Image.new("RGB", (S, S), (186, 128, 62))
    yy, xx = np.mgrid[0:S, 0:S]
    r = np.sqrt((xx - S / 2) ** 2 + (yy - S / 2) ** 2)
    rings = 0.5 + 0.5 * np.sin(r * 0.45)
    arr = np.zeros((S, S, 3), dtype=np.float32)
    arr[:, :, 0] = 188 + 26 * rings
    arr[:, :, 1] = 128 + 20 * rings
    arr[:, :, 2] = 62 + 12 * rings
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(img)

    cx = cy = S // 2
    for rad in (470, 415, 340, 210):
        draw.ellipse([(cx - rad, cy - rad), (cx + rad, cy + rad)], outline=(68, 42, 18), width=8)
    for i in range(60):
        ang = math.radians(i * 6.0 - 90.0)
        r0 = 365 if i % 5 == 0 else 390
        r1 = 455
        draw.line([(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0),
                   (cx + math.cos(ang) * r1, cy + math.sin(ang) * r1)],
                  fill=(52, 30, 12), width=9 if i % 5 == 0 else 4)

    f_big = load_font(124, bold=True)
    f_sub = load_font(44, bold=True)
    bb = draw.textbbox((0, 0), "00:17", font=f_big)
    draw.text((cx - (bb[2] - bb[0]) // 2, cy - 82), "00:17", font=f_big, fill=(44, 24, 10))
    bb2 = draw.textbbox((0, 0), "望潮号 · 机械签章", font=f_sub)
    draw.text((cx - (bb2[2] - bb2[0]) // 2, cy + 72), "望潮号 · 机械签章", font=f_sub, fill=(64, 36, 16))
    img.save(OUT / "T_Prop_SealFace.png")
    print("  wrote T_Prop_SealFace.png")


if __name__ == "__main__":
    print("=== Generating 2K Illuminated Hero Prop Displays ===")
    make_buoy_crt()
    make_buoy_label()
    make_cell_meter()
    make_tape_vu()
    make_seal_face()
    print("ALL 5 HERO PROP DISPLAY TEXTURES READY!")
