#!/usr/bin/env python3
"""
v3.3 Phase 2 Procedural Texture Generator for AFTERTONE: WANGCHAO
Generates crisp 1024px aerospace PBR & dial textures into RawAssets/V33/Textures/:
  1. T_V33_CopperUnrubbed.png       (tarnished dim oxidized bronze disc, faint stamp)
  2. T_V33_CopperGraphiteReveal.png (full charcoal-graphite rubbing with crisp 00:17 & gear-tooth relief)
  3. T_V33_CopperRubMask.png        (diagonal pencil-stroke progressive reveal mask 0..1)
  4. T_V33_CopperGraphite_N.png     (tangent-space normal map from engraved 00:17 & stroke grooves)
  5. T_V33_HydGaugeFace.png         (0..10 MPa aerospace Bourdon pressure gauge dial, 4.0 MPa lock zone)
  6. T_V33_MegohmDialFace.png       (48V DC analog insulation megohmmeter scale, 0.2 MOhm red fault zone)
  7. T_V33_PwrBusbarPlate.png       (4-lug A/B/C/D copper busbar etched industrial nameplate)
  8. T_V33_DistSlotPlate.png        (Act1 single maintenance cell A/B titanium interlock faceplate)
"""
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path("/Users/luolingrui/codex_project/AftertoneUE")
OUT_DIR = ROOT / "RawAssets/V33/Textures"
OUT_DIR.mkdir(parents=True, exist_ok=True)
SEAL_SRC = ROOT / "RawAssets/CinemaPBR/PropDisplays/T_Prop_SealFace.png"

FONT_BOLD_CANDIDATES = [
    ROOT / "Content/Fonts/SourceHanSansSC-Bold.otf",
    ROOT / "Content/Fonts/AftertoneCJK.ttf",
    Path("/System/Library/Fonts/STHeiti Medium.ttc"),
    Path("/System/Library/Fonts/PingFang.ttc"),
]
FONT_REG_CANDIDATES = [
    ROOT / "Content/Fonts/SourceHanSansSC-Regular.otf",
    ROOT / "Content/Fonts/SourceHanSansSC-Bold.otf",
    ROOT / "Content/Fonts/AftertoneCJK.ttf",
    Path("/System/Library/Fonts/STHeiti Medium.ttc"),
]


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    cands = FONT_BOLD_CANDIDATES if bold else FONT_REG_CANDIDATES
    for p in cands:
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                pass
    return ImageFont.load_default()


def build_copper_seal_textures():
    """Build pixel-aligned unrubbed bronze, full charcoal-graphite reveal, sweep mask & normal map."""
    rng = np.random.default_rng(33017)
    N = 1024
    # Load original seal face and extract engraved groove mask (dark pixels = deep engraved strokes)
    src = Image.open(SEAL_SRC).convert("RGB").resize((N, N), Image.Resampling.LANCZOS)
    src_np = np.asarray(src, dtype=np.float32) / 255.0
    lum = 0.299 * src_np[:, :, 0] + 0.587 * src_np[:, :, 1] + 0.114 * src_np[:, :, 2]

    # Normalized coordinates [-1, 1]
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    nx = (xx / (N - 1)) * 2.0 - 1.0
    ny = (yy / (N - 1)) * 2.0 - 1.0
    rr = np.sqrt(nx * nx + ny * ny)
    ang = np.arctan2(ny, nx)

    # Groove strength from original seal artwork (0 = flat land, 1 = deep engraved stroke)
    # In T_Prop_SealFace.png, flat brass is ~0.58..0.68 lum, engraved ink/grooves are < 0.35
    groove = np.clip((0.46 - lum) / 0.28, 0.0, 1.0)
    # Enhance with extra mechanical gear-tooth bite notches around the rim at 3 o'clock (00:17 bite scar!)
    bite_img = Image.new("L", (N, N), 0)
    bd = ImageDraw.Draw(bite_img)
    cx, cy = N // 2, N // 2
    # Crisp stamped bite teeth cluster at 00:17 azimuth (right-top & 3 o'clock sector)
    for k in range(-4, 5):
        a = math.radians(k * 7.5 - 6.0)
        r0, r1 = 365, 445
        p0 = (cx + math.cos(a) * r0, cy + math.sin(a) * r0)
        p1 = (cx + math.cos(a) * r1, cy + math.sin(a) * r1)
        bd.line([p0, p1], fill=255, width=9 if abs(k) <= 2 else 6)
    # Sharp double concentric witness ring around 00:17
    bd.ellipse([cx - 210, cy - 210, cx + 210, cy + 210], outline=190, width=4)
    bite_np = np.asarray(bite_img.filter(ImageFilter.GaussianBlur(0.8)), dtype=np.float32) / 255.0
    groove = np.clip(np.maximum(groove, bite_np * 0.92), 0.0, 1.0)

    # Fine concentric lathe micro-grooves + oxidized blotches
    lathe = 0.5 + 0.5 * np.sin(rr * 240.0)
    # Multi-scale smooth noise via small random arrays upscaled
    def smooth_noise(grid_sz: int, seed_offset: int) -> np.ndarray:
        r2 = np.random.default_rng(33017 + seed_offset)
        small = (r2.random((grid_sz, grid_sz)) * 255.0).astype(np.uint8)
        im = Image.fromarray(small, mode="L").resize((N, N), Image.Resampling.BICUBIC)
        return np.asarray(im, dtype=np.float32) / 255.0

    patina = 0.55 * smooth_noise(16, 1) + 0.30 * smooth_noise(48, 2) + 0.15 * smooth_noise(128, 3)

    # Diagonal pencil-lead hatching noise (45 deg strokes like real hand-rubbed graphite stick)
    u_diag = (xx * 0.78 + yy * 0.62)
    v_diag = (-xx * 0.62 + yy * 0.78)
    stroke_hi = 0.5 + 0.5 * np.sin(v_diag * 1.45 + patina * 7.5)
    stroke_med = 0.5 + 0.5 * np.sin(v_diag * 0.38 + smooth_noise(32, 4) * 5.0)
    fine_grain = rng.normal(0.0, 0.045, (N, N)).astype(np.float32)
    graphite_hatch = np.clip(0.58 * stroke_hi + 0.42 * stroke_med + fine_grain, 0.0, 1.0)

    # --- 1. T_V33_CopperUnrubbed.png (0% state: dim oxidized lead-copper bronze, very faint barely readable grooves) ---
    base_r = 0.44 + 0.07 * lathe - 0.10 * patina + 0.03 * fine_grain
    base_g = 0.31 + 0.05 * lathe - 0.06 * patina + 0.02 * fine_grain
    base_b = 0.19 + 0.03 * lathe + 0.04 * (patina ** 2) + 0.015 * fine_grain
    # Tarnished verdigris spots near outer bezel
    rim_tarnish = np.clip((rr - 0.68) * 2.2, 0.0, 1.0) * patina
    base_r = base_r * (1.0 - 0.38 * rim_tarnish) + 0.16 * rim_tarnish
    base_g = base_g * (1.0 - 0.25 * rim_tarnish) + 0.24 * rim_tarnish
    base_b = base_b * (1.0 - 0.20 * rim_tarnish) + 0.20 * rim_tarnish
    # Only very subtle (18%) shadow in unrubbed grooves — hard to decipher until rubbed!
    unrub = np.stack([
        base_r * (1.0 - 0.20 * groove),
        base_g * (1.0 - 0.22 * groove),
        base_b * (1.0 - 0.20 * groove),
    ], axis=-1)
    unrub_img = Image.fromarray(np.clip(unrub * 255.0, 0, 255).astype(np.uint8), mode="RGB")
    unrub_img.save(OUT_DIR / "T_V33_CopperUnrubbed.png")

    # --- 2. T_V33_CopperGraphiteReveal.png (100% state: rich dark charcoal-graphite rubbing + bright silver-ivory relief!) ---
    # Flat raised areas take heavy matte charcoal graphite (#1c1d20 .. #34373c) with diagonal strokes
    char_base = 0.10 + 0.11 * graphite_hatch + 0.03 * lathe
    char_r = char_base * 0.96
    char_g = char_base * 0.99
    char_b = char_base * 1.06

    # Dilated dark rim halo around grooves gives authentic embossed frottage contrast
    groove_dil = np.asarray(
        Image.fromarray((groove * 255).astype(np.uint8), mode="L").filter(ImageFilter.MaxFilter(5)),
        dtype=np.float32,
    ) / 255.0
    halo = np.clip(groove_dil - groove, 0.0, 1.0)

    # Recessed engraved grooves stay un-blackened paper-silver / warm pewter highlight (#d8d2be .. #f0e8d2)
    relief_r = 0.88 + 0.07 * lathe - 0.06 * patina
    relief_g = 0.85 + 0.06 * lathe - 0.05 * patina
    relief_b = 0.76 + 0.05 * lathe - 0.04 * patina

    # Combine: charcoal land -> extra-dark halo edge -> crisp bright relief inside 00:17 & gear notches!
    g_sharp = np.clip((groove - 0.12) / 0.62, 0.0, 1.0)
    rev_r = (char_r * (1.0 - 0.55 * halo)) * (1.0 - g_sharp) + relief_r * g_sharp
    rev_g = (char_g * (1.0 - 0.55 * halo)) * (1.0 - g_sharp) + relief_g * g_sharp
    rev_b = (char_b * (1.0 - 0.55 * halo)) * (1.0 - g_sharp) + relief_b * g_sharp

    rev_img = Image.fromarray(
        np.clip(np.stack([rev_r, rev_g, rev_b], axis=-1) * 255.0, 0, 255).astype(np.uint8),
        mode="RGB",
    )
    rev_img.save(OUT_DIR / "T_V33_CopperGraphiteReveal.png")

    # --- 3. T_V33_CopperRubMask.png (smooth diagonal back-and-forth rub progression 0.03 .. 0.97) ---
    # Sweeps from upper-left to lower-right with bold organic pencil-stroke feathers!
    sweep = (nx * 0.72 + ny * 0.42) * 0.5 + 0.5  # 0..1 across disc
    stroke_var = 0.16 * (graphite_hatch - 0.5) + 0.12 * (smooth_noise(12, 7) - 0.5)
    mask_val = np.clip(sweep * 0.86 + 0.07 + stroke_var, 0.02, 0.97)
    mask_img = Image.fromarray((mask_val * 255.0).astype(np.uint8), mode="L")
    mask_img.save(OUT_DIR / "T_V33_CopperRubMask.png")

    # --- 4. T_V33_CopperGraphite_N.png (tangent-space normal map) ---
    height = 0.65 - 0.55 * groove + 0.08 * lathe + 0.06 * graphite_hatch
    gx = np.zeros_like(height)
    gy = np.zeros_like(height)
    gx[:, 1:-1] = (height[:, 2:] - height[:, :-2]) * 3.8
    gy[1:-1, :] = (height[2:, :] - height[:-2, :]) * 3.8
    nz = np.ones_like(height)
    inv_len = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
    n_rgb = np.stack([
        (-gx * inv_len) * 0.5 + 0.5,
        (-gy * inv_len) * 0.5 + 0.5,
        (nz * inv_len) * 0.5 + 0.5,
    ], axis=-1)
    Image.fromarray(np.clip(n_rgb * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(
        OUT_DIR / "T_V33_CopperGraphite_N.png"
    )
    print("  [OK] Copper seal textures (Unrubbed, GraphiteReveal, RubMask, Normal)")


def build_hyd_gauge_face():
    """Crisp 1024x1024 dark-matte aerospace analog pressure dial (0..10 MPa, emerald 4.0 MPa lock arc, crimson >7.5 MPa)."""
    N = 1024
    cx, cy = N // 2, N // 2
    img = Image.new("RGB", (N, N), (14, 17, 21))
    d = ImageDraw.Draw(img)

    # Outer brushed titanium ring + deep matte charcoal instrument dial plate (zero glare/whiteout under lock beacon!)
    d.ellipse([22, 22, N - 22, N - 22], fill=(24, 28, 33), outline=(154, 134, 92), width=12)
    d.ellipse([60, 60, N - 60, N - 60], fill=(18, 22, 27), outline=(66, 74, 82), width=8)
    d.ellipse([96, 96, N - 96, N - 96], outline=(48, 56, 64), width=4)

    # Sweep: 0 MPa at 135 deg (bottom-left), 10 MPa at 405 deg (bottom-right) -> 270 deg span!
    def val_to_deg(mpa: float) -> float:
        return 135.0 + (mpa / 10.0) * 270.0

    # Color-coded operational arcs (high contrast on charcoal face):
    # Target 4.0 MPa Emerald Lock Zone (3.6 .. 4.4 MPa)
    d.arc([118, 118, N - 118, N - 118], start=val_to_deg(3.6), end=val_to_deg(4.4), fill=(30, 216, 148), width=38)
    # Caution Zone (6.2 .. 7.5 MPa)
    d.arc([118, 118, N - 118, N - 118], start=val_to_deg(6.2), end=val_to_deg(7.5), fill=(238, 166, 38), width=28)
    # Redline Danger Zone (7.5 .. 10.0 MPa)
    d.arc([118, 118, N - 118, N - 118], start=val_to_deg(7.5), end=val_to_deg(10.0), fill=(232, 54, 44), width=38)

    f_num = load_font(60, bold=True)
    f_lbl = load_font(42, bold=True)
    f_sub = load_font(32, bold=True)

    # Ticks 0.0 .. 10.0 every 0.2 MPa
    for i in range(51):
        mpa = i * 0.2
        deg = val_to_deg(mpa)
        rad = math.radians(deg)
        is_major = (i % 5 == 0)
        r_out = 414
        r_in = 344 if is_major else (374 if (i % 5 == 2 or i % 5 == 3) else 388)
        if mpa >= 7.5:
            col = (242, 74, 62)
        elif abs(mpa - 4.0) < 0.05:
            col = (56, 236, 172)
        else:
            col = (232, 228, 214) if is_major else (164, 170, 176)
        w = 11 if is_major else 4
        d.line(
            [(cx + math.cos(rad) * r_in, cy + math.sin(rad) * r_in),
             (cx + math.cos(rad) * r_out, cy + math.sin(rad) * r_out)],
            fill=col, width=w,
        )
        if is_major:
            txt = str(int(round(mpa)))
            r_txt = 286
            tx = cx + math.cos(rad) * r_txt
            ty = cy + math.sin(rad) * r_txt
            bb = d.textbbox((0, 0), txt, font=f_num)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            d.text((tx - tw / 2, ty - th / 2 - 4), txt, fill=col, font=f_num)

    # Labels
    for text, y_off, font, col in [
        ("HYD/04", -118, f_lbl, (176, 194, 206)),
        ("MPa", 118, load_font(54, bold=True), (236, 232, 220)),
        ("LOCK 4.00", 192, f_sub, (56, 232, 168)),
        ("BOYLE MANIFOLD", 248, load_font(24, bold=True), (134, 146, 156)),
    ]:
        bb = d.textbbox((0, 0), text, font=font)
        d.text((cx - (bb[2] - bb[0]) / 2, cy + y_off), text, fill=col, font=font)

    # Center pivot cap ring
    d.ellipse([cx - 38, cy - 38, cx + 38, cy + 38], fill=(32, 36, 42), outline=(164, 144, 102), width=6)

    # Subtle glass vignette aging
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    rr = np.sqrt(((xx - cx) / 512.0) ** 2 + ((yy - cy) / 512.0) ** 2)
    vig = np.clip(1.0 - 0.16 * (rr ** 3), 0.80, 1.0)[:, :, None]
    arr = np.asarray(img, dtype=np.float32) * vig
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB").save(OUT_DIR / "T_V33_HydGaugeFace.png")
    print("  [OK] T_V33_HydGaugeFace.png")


def build_megohm_dial_face():
    """Crisp 1024x512 industrial analog insulation megohmmeter scale (0.2 MOhm RED FAULT left -> INF MOhm GREEN right)."""
    W, H = 1024, 640
    cx, cy = W // 2, 575
    img = Image.new("RGB", (W, H), (156, 152, 140))
    d = ImageDraw.Draw(img)

    # Industrial bezel border
    d.rectangle([14, 14, W - 14, H - 14], outline=(34, 38, 42), width=14)
    d.rectangle([32, 32, W - 32, H - 32], outline=(160, 156, 144), width=4)

    # Meter arc spans from 215 deg (left = 0.0 MOhm FAULT) to 325 deg (right = INF MOhm SAFE)
    # PIL angles: 215 deg is upper-left, 270 deg is straight up, 325 deg is upper-right!
    R_arc = 435
    bbox = [cx - R_arc, cy - R_arc, cx + R_arc, cy + R_arc]
    # Red fault zone (215..248 deg)
    d.arc(bbox, start=215, end=248, fill=(218, 40, 32), width=42)
    # Amber caution (248..268 deg)
    d.arc(bbox, start=248, end=268, fill=(228, 152, 24), width=32)
    # Green healthy insulation (268..325 deg)
    d.arc(bbox, start=268, end=325, fill=(22, 156, 108), width=34)

    # Parallax mirror band
    R_mir = 355
    d.arc([cx - R_mir, cy - R_mir, cx + R_mir, cy + R_mir], start=215, end=325, fill=(184, 192, 198), width=18)

    f_tick = load_font(38, bold=True)
    f_hdr = load_font(44, bold=True)
    f_sub = load_font(30, bold=True)

    marks = [
        (218, "0", (200, 28, 22)),
        (230, "0.2", (200, 28, 22)),
        (244, "1", (200, 28, 22)),
        (258, "5", (184, 112, 14)),
        (272, "20", (24, 34, 42)),
        (288, "100", (18, 122, 84)),
        (306, "500", (18, 122, 84)),
        (322, "∞", (18, 122, 84)),
    ]
    for deg, label, col in marks:
        rad = math.radians(deg)
        r0, r1 = 380, 456
        d.line(
            [(cx + math.cos(rad) * r0, cy + math.sin(rad) * r0),
             (cx + math.cos(rad) * r1, cy + math.sin(rad) * r1)],
            fill=col, width=9,
        )
        r_t = 492
        tx = cx + math.cos(rad) * r_t
        ty = cy + math.sin(rad) * r_t
        bb = d.textbbox((0, 0), label, font=f_tick)
        d.text((tx - (bb[2] - bb[0]) / 2, ty - (bb[3] - bb[1]) / 2), label, fill=col, font=f_tick)

    # Header & fault legend (cleanly nested below the parallax mirror band!)
    for txt, xy, fnt, col in [
        ("INSULATION TESTER  ·  MΩ", (W // 2, 338), f_hdr, (28, 34, 40)),
        ("48V DC BUS  |  SAFE > 10 MΩ", (W // 2, 398), f_sub, (24, 118, 86)),
        ("◄ GROUND FAULT < 1 MΩ", (245, 472), f_sub, (206, 36, 30)),
        ("HEALTHY ∞ ►", (785, 472), f_sub, (20, 124, 88)),
    ]:
        bb = d.textbbox((0, 0), txt, font=fnt)
        d.text((xy[0] - (bb[2] - bb[0]) / 2, xy[1]), txt, fill=col, font=fnt)

    img.save(OUT_DIR / "T_V33_MegohmDialFace.png")
    print("  [OK] T_V33_MegohmDialFace.png")


def build_busbar_and_dist_plates():
    """Build crisp industrial etched nameplates for PWR/06 4-lug copper busbar & Act1 A/B cell interlock."""
    # 1. PWR/06 Busbar Plate
    W, H = 1024, 256
    img = Image.new("RGB", (W, H), (22, 26, 30))
    d = ImageDraw.Draw(img)
    d.rectangle([8, 8, W - 8, H - 8], outline=(206, 152, 48), width=6)
    # Top hazard bar
    d.rectangle([14, 14, W - 14, 68], fill=(38, 44, 50))
    f_top = load_font(34, bold=True)
    f_lug = load_font(42, bold=True)
    f_sub = load_font(24, bold=True)
    hdr = "PWR/06  ·  48V DC COPPER BUSBAR  (MAX 30.0A / 1440W)"
    bb = d.textbbox((0, 0), hdr, font=f_top)
    d.text(((W - (bb[2] - bb[0])) / 2, 20), hdr, fill=(240, 198, 92), font=f_top)

    lugs = [
        ("A", "制动 / L-01 升降主电机", "960W · 20A", (112, 224, 240)),
        ("B", "伺服 / L-02 导轨锁紧", "240W · 5A", (112, 224, 240)),
        ("C", "灯带 / L-03 井道排风", "384W · 8A", (245, 168, 72)),
        ("D", "冷却 / L-04 除霜加热", "432W · 9A", (245, 168, 72)),
    ]
    f_sub_sm = load_font(21, bold=True)
    for i, (code, name, spec, col) in enumerate(lugs):
        x0 = 24 + i * 246
        x1 = x0 + 234
        d.rectangle([x0, 82, x1, H - 20], fill=(24, 28, 33), outline=col, width=3)
        xc = (x0 + x1) // 2
        b1 = d.textbbox((0, 0), f"LUG {code}", font=f_lug)
        d.text((xc - (b1[2] - b1[0]) / 2, 92), f"LUG {code}", fill=col, font=f_lug)
        b2 = d.textbbox((0, 0), name, font=f_sub_sm)
        d.text((xc - (b2[2] - b2[0]) / 2, 152), name, fill=(228, 232, 236), font=f_sub_sm)
        b3 = d.textbbox((0, 0), spec, font=f_sub)
        d.text((xc - (b3[2] - b3[0]) / 2, 190), spec, fill=(168, 178, 188), font=f_sub)
    img.save(OUT_DIR / "T_V33_PwrBusbarPlate.png")
    print("  [OK] T_V33_PwrBusbarPlate.png")

    # 2. Act1 Distributor Slot Interlock Plate
    W2, H2 = 1024, 256
    im2 = Image.new("RGB", (W2, H2), (18, 22, 26))
    d2 = ImageDraw.Draw(im2)
    d2.rectangle([8, 8, W2 - 8, H2 - 8], outline=(112, 126, 136), width=6)
    d2.rectangle([20, 20, 492, H2 - 20], fill=(16, 36, 40), outline=(56, 212, 196), width=5)
    d2.rectangle([532, 20, W2 - 20, H2 - 20], fill=(42, 28, 14), outline=(242, 158, 52), width=5)

    for (x_mid, title, sub, col) in [
        (256, "SLOT A · 医疗诊室", "LOW-TEMP CLINIC C-07", (88, 238, 220)),
        (768, "SLOT B · 货运升降井", "CARGO LIFT & ARCHIVE", (250, 176, 74)),
    ]:
        b1 = d2.textbbox((0, 0), title, font=load_font(44, bold=True))
        d2.text((x_mid - (b1[2] - b1[0]) / 2, 62), title, fill=col, font=load_font(44, bold=True))
        b2 = d2.textbbox((0, 0), sub, font=load_font(28, bold=True))
        d2.text((x_mid - (b2[2] - b2[0]) / 2, 146), sub, fill=(214, 222, 228), font=load_font(28, bold=True))
    im2.save(OUT_DIR / "T_V33_DistSlotPlate.png")
    print("  [OK] T_V33_DistSlotPlate.png")


if __name__ == "__main__":
    print("=== Generating v3.3 Phase 2 Procedural Textures ===")
    build_copper_seal_textures()
    build_hyd_gauge_face()
    build_megohm_dial_face()
    build_busbar_and_dist_plates()
    print("=== Done ===")
