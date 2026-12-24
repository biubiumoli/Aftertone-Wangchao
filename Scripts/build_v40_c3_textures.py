#!/usr/bin/env python3
"""Generate v4.0 C3 photoreal PBR textures for:
  1. CryoPod desaturated cold medical slate-grey-blue quilted mattress (2K BC/N/R)
  2. Pale warm-grey medical thermal recovery blanket & pillow linen (2K BC/N/R)
  3. All 6 Nursery children upgraded head textures (zero collarbone black bleed, zero blond wisps,
     soft natural East Asian child skin, crisp dark limbal-ring espresso eyes)
  4. Chunky ribbed-knit beanie normal/roughness, directional combed hair strands normal,
     woven garment/rug micro-normal & soft grounded contact AO decal mask.
"""
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

ROOT = Path("/Users/luolingrui/codex_project/AftertoneUE")
OUT = ROOT / "RawAssets/V40/C3/Textures"
OUT.mkdir(parents=True, exist_ok=True)
V22_HEADS = ROOT / "RawAssets/CC0_Overhaul/Textures/V22_KidFaces"
M3_BODIES = ROOT / "RawAssets/M3/Characters_V15/Textures"

KIDS = [
    ("Kid01_XiaoSui", "girl"),
    ("Kid02_XiaoNan", "boy"),
    ("Kid03_YanYan", "girl"),
    ("Kid04_DouZi", "boy"),
    ("Kid05_XiaMi", "girl"),
    ("Kid06_AZhao", "boy"),
]


def save_rgb(arr_f, path: Path):
    u8 = np.clip(arr_f * 255.0 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(u8, mode="RGB").save(path, optimize=True)


def save_rgba(arr_f, path: Path):
    u8 = np.clip(arr_f * 255.0 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(u8, mode="RGBA").save(path, optimize=True)


def save_gray(arr_f, path: Path):
    u8 = np.clip(arr_f * 255.0 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(u8, mode="L").save(path, optimize=True)


def height_to_normal(h: np.ndarray, strength: float = 2.0) -> np.ndarray:
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx = -gx
    ny = -gy
    nz = np.ones_like(h)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)


def fbm_tileable(size: int, seed: int = 42, octaves=(4, 8, 16, 32, 64)) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    amp = 0.5
    tot = 0.0
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)
    for freq in octaves:
        grid = rng.random((freq, freq), dtype=np.float32)
        fx = xx * freq
        fy = yy * freq
        x0 = np.floor(fx).astype(np.int32) % freq
        y0 = np.floor(fy).astype(np.int32) % freq
        x1 = (x0 + 1) % freq
        y1 = (y0 + 1) % freq
        tx = fx - np.floor(fx)
        ty = fy - np.floor(fy)
        sx = tx * tx * (3.0 - 2.0 * tx)
        sy = ty * ty * (3.0 - 2.0 * ty)
        c00 = grid[y0, x0]
        c10 = grid[y0, x1]
        c01 = grid[y1, x0]
        c11 = grid[y1, x1]
        v = (c00 * (1 - sx) + c10 * sx) * (1 - sy) + (c01 * (1 - sx) + c11 * sx) * sy
        acc += v * amp
        tot += amp
        amp *= 0.52
    return acc / max(tot, 1e-6)


def build_cryo_mattress():
    """2K desaturated cold medical slate-grey-blue quilted antimicrobial pad (ZERO neon blue!)."""
    sz = 1024
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32) / float(sz)

    # Subtle diamond medical quilting + horizontal stabilization channels
    u_d = (xx + yy) * 14.0
    v_d = (xx - yy) * 14.0
    du = np.abs(np.sin(math.pi * u_d))
    dv = np.abs(np.sin(math.pi * v_d))
    # Smooth puffed quilt pillow cells with indented stitch grooves
    quilt_h = (du ** 0.42) * (dv ** 0.42)
    stitch_groove = np.exp(-((np.minimum(du, dv) / 0.065) ** 2))

    # Fine antimicrobial ripstop medical textile weave
    weave = (
        0.5 * np.sin(xx * 2.0 * math.pi * 192.0) * np.cos(yy * 2.0 * math.pi * 192.0)
        + 0.3 * np.sin(xx * 2.0 * math.pi * 64.0)
        + 0.2 * np.cos(yy * 2.0 * math.pi * 64.0)
    )
    wear = fbm_tileable(sz, seed=107, octaves=(4, 8, 16, 32))

    # Cold dark surgical titanium-slate base (strictly muted: sRGB ~ (48, 56, 63)!)
    base_r = np.full((sz, sz), 0.188, dtype=np.float32)
    base_g = np.full((sz, sz), 0.218, dtype=np.float32)
    base_b = np.full((sz, sz), 0.246, dtype=np.float32)

    # Subtle organic wear / body-weight creases & stitch groove AO
    shade = (0.88 + 0.14 * wear + 0.04 * weave) * (1.0 - 0.22 * stitch_groove)
    bc = np.stack([
        np.clip(base_r * shade, 0.04, 0.45),
        np.clip(base_g * shade, 0.05, 0.50),
        np.clip(base_b * shade, 0.06, 0.55),
    ], axis=-1)

    height = quilt_h * 0.72 + wear * 0.16 + weave * 0.05 - stitch_groove * 0.28
    norm = height_to_normal(height, strength=4.2)
    rough = np.clip(0.80 + 0.10 * stitch_groove + 0.07 * (1.0 - wear) + 0.02 * weave, 0.72, 0.96)

    save_rgb(bc, OUT / "T_V40_CryoMattress_BC.png")
    save_rgb(norm, OUT / "T_V40_CryoMattress_N.png")
    save_gray(rough, OUT / "T_V40_CryoMattress_R.png")
    print("[TEX] CryoMattress OK")


def build_thermal_blanket():
    """2K pale warm-grey quilted medical thermal recovery blanket with subtle slate border stripes."""
    sz = 1024
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32) / float(sz)

    # Soft medical waffle-grid weave + light diagonal channel quilting
    waffle = 0.5 * (np.sin(xx * 2.0 * math.pi * 128.0) ** 2 + np.sin(yy * 2.0 * math.pi * 128.0) ** 2)
    fine_cotton = np.sin(xx * 2.0 * math.pi * 320.0) * np.sin(yy * 2.0 * math.pi * 320.0) * 0.25
    folds = fbm_tileable(sz, seed=211, octaves=(3, 6, 12, 24))

    # Subtle stitched medical stripe bands near UV borders (y near 0.08 and 0.92)
    stripe = (
        np.exp(-(((yy - 0.085) / 0.012) ** 2))
        + np.exp(-(((yy - 0.118) / 0.005) ** 2))
        + np.exp(-(((yy - 0.915) / 0.012) ** 2))
        + np.exp(-(((yy - 0.882) / 0.005) ** 2))
    )
    stripe = np.clip(stripe, 0.0, 1.0)
    # Muted cool charcoal-slate medical recovery blanket (sRGB ~ 102, 109, 115) with darker steel-teal stripe hem
    shade = 0.86 + 0.17 * folds - 0.06 * waffle
    r = (0.40 * (1.0 - 0.52 * stripe) + 0.14 * stripe * 0.52) * shade
    g = (0.43 * (1.0 - 0.44 * stripe) + 0.20 * stripe * 0.44) * shade
    b = (0.45 * (1.0 - 0.38 * stripe) + 0.24 * stripe * 0.38) * shade
    bc = np.stack([np.clip(r, 0.04, 0.65), np.clip(g, 0.04, 0.66), np.clip(b, 0.05, 0.68)], axis=-1)

    height = waffle * 0.30 + folds * 0.55 + fine_cotton * 0.08 - stripe * 0.06
    norm = height_to_normal(height, strength=3.6)
    rough = np.clip(0.86 + 0.07 * (1.0 - folds) + 0.04 * waffle, 0.80, 0.97)

    save_rgb(bc, OUT / "T_V40_ThermalBlanket_BC.png")
    save_rgb(norm, OUT / "T_V40_ThermalBlanket_N.png")
    save_gray(rough, OUT / "T_V40_ThermalBlanket_R.png")
    print("[TEX] ThermalBlanket OK")


def build_knit_and_hair_normals():
    """Generate chunky ribbed-knit beanie N/R, directional combed hair strands N, cloth weave N/R, & Contact AO."""
    sz = 1024
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32) / float(sz)

    # 1. Chunky vertical ribbed wool knit (authentic V-stitch knit loops!)
    ribs = np.sin(xx * 2.0 * math.pi * 24.0)  # 24 vertical ribs around hat circumference
    stitch_v = np.cos((yy * 72.0 + 0.35 * np.abs(np.sin(xx * math.pi * 48.0))) * 2.0 * math.pi)
    wool_fuzz = fbm_tileable(sz, seed=307, octaves=(8, 16, 32, 64))
    knit_h = ribs * 0.48 + stitch_v * 0.28 + wool_fuzz * 0.24
    save_rgb(height_to_normal(knit_h, strength=5.0), OUT / "T_V40_KnitBeanie_N.png")
    save_gray(np.clip(0.86 + 0.08 * wool_fuzz - 0.04 * ribs, 0.78, 0.97), OUT / "T_V40_KnitBeanie_R.png")

    # 2. Directional combed fine hair strands normal (vertical along V -> root-to-tip!)
    rng = np.random.default_rng(409)
    # Build smooth multi-frequency vertical strand strips
    x_idx = (xx * sz).astype(np.float32)
    strand_h = np.zeros((sz, sz), dtype=np.float32)
    for freq, amp in ((64, 0.42), (140, 0.32), (280, 0.18), (420, 0.08)):
        phases = rng.uniform(0, 2 * math.pi, size=1)[0]
        # Subtle vertical wave modulation along V so strands look organic
        wave = 0.012 * np.sin(yy * 2.0 * math.pi * 3.0 + phases)
        strand_h += np.sin((xx + wave) * 2.0 * math.pi * freq + phases) * amp
    strand_h += fbm_tileable(sz, seed=419, octaves=(4, 16, 64)) * 0.25
    save_rgb(height_to_normal(strand_h, strength=3.4), OUT / "T_V40_HairStrands_N.png")

    # 3. Fine woven cotton / jersey / rug weave N & R
    cw_h = (
        0.40 * np.sin(xx * 2.0 * math.pi * 160.0) * np.cos(yy * 2.0 * math.pi * 160.0)
        + 0.25 * np.sin((xx + yy) * 2.0 * math.pi * 80.0)
        + 0.35 * fbm_tileable(sz, seed=521, octaves=(6, 16, 48))
    )
    save_rgb(height_to_normal(cw_h, strength=3.2), OUT / "T_V40_ClothWeave_N.png")
    save_gray(np.clip(0.84 + 0.10 * fbm_tileable(sz, seed=523, octaves=(4, 12, 32)), 0.76, 0.96), OUT / "T_V40_ClothWeave_R.png")

    # 4. Soft radial Contact AO decal mask (512x512, RGB=dark brown-black, A=smooth Gaussian falloff)
    s2 = 512
    ay, ax = np.mgrid[0:s2, 0:s2].astype(np.float32) / float(s2)
    r2 = ((ax - 0.5) * 2.0) ** 2 + ((ay - 0.5) * 2.0) ** 2
    alpha = np.clip(np.exp(-r2 * 2.8) * (1.0 - np.clip((r2 - 0.72) / 0.28, 0.0, 1.0)), 0.0, 1.0)
    ao_rgba = np.zeros((s2, s2, 4), dtype=np.float32)
    ao_rgba[:, :, 0] = 0.025
    ao_rgba[:, :, 1] = 0.022
    ao_rgba[:, :, 2] = 0.020
    ao_rgba[:, :, 3] = alpha
    save_rgba(ao_rgba, OUT / "T_V40_ContactAO.png")
    print("[TEX] KnitBeanie, HairStrands, ClothWeave & ContactAO OK")


def upgrade_kid_head_texture(kid_id: str, layout: str):
    """Eliminate collarbone black UV-margin bleed, remove remaining blond hair wisps,
    refine East Asian child skin tone, and paint crisp dark limbal-ring espresso eyes."""
    src = V22_HEADS / f"T_V22_{kid_id}_Head.png"
    if not src.is_file():
        raise FileNotFoundError(f"Missing {src}")
    img = Image.open(src).convert("RGB")
    arr = np.asarray(img, dtype=np.float32) / 255.0
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / float(w)
    v = yy / float(h)

    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * b

    # 1. COLLARBONE BLACK SEAM FIX:
    # Iterative morphological UV padding dilation across the neck & lower-skin UV border!
    # Note: Hair material (M_V40_KidHair) uses dedicated pure espresso-black shading without
    # sampling Head texture, so ONLY protect mouth/teeth (u < 0.185, v > 0.58) & eyeballs (u in 0.165..0.375, v >= 0.81).
    # Crucially, collarbone neck faces sit at u in 0.48..0.85, v_img in 0.58..0.80 -> MUST be dilated cleanly!
    mouth_zone = (u < 0.185) & (v > 0.58)
    eye_zone = (u >= 0.165) & (u <= 0.375) & (v >= 0.81)
    protected = mouth_zone | eye_zone

    # Identify valid bright upper-neck/face skin pixels STRICTLY above v <= 0.65
    # (strictly excludes the bottom-right unused blonde-hair/ribbon UV islands at v > 0.65 so ZERO hair streaks bleed onto collarbone!).
    is_skin_seed = (
        (~protected)
        & (v >= 0.38) & (v <= 0.65)
        & (luma > 0.34)
        & (r > b + 0.04)
    )
    # Replace ALL lower-neck/collarbone/margin pixels (v in 0.54..0.96, excluding mouth & eyeball) via smooth dilation from pure v<=0.65 neck skin!
    dilate_region = (~protected) & (v >= 0.54) & (v <= 0.96)
    valid = is_skin_seed.copy()
    out = arr.copy()
    for _ in range(160):
        # 4-neighbor average of valid skin pixels into adjacent lower-neck/collarbone pixels
        up_v = np.roll(valid, 1, axis=0)
        dn_v = np.roll(valid, -1, axis=0)
        lf_v = np.roll(valid, 1, axis=1)
        rt_v = np.roll(valid, -1, axis=1)
        cnt = up_v.astype(np.float32) + dn_v.astype(np.float32) + lf_v.astype(np.float32) + rt_v.astype(np.float32)
        target = dilate_region & (~valid) & (cnt > 0)
        if not np.any(target):
            break
        sum_rgb = (
            np.roll(out, 1, axis=0) * up_v[:, :, None]
            + np.roll(out, -1, axis=0) * dn_v[:, :, None]
            + np.roll(out, 1, axis=1) * lf_v[:, :, None]
            + np.roll(out, -1, axis=1) * rt_v[:, :, None]
        )
        out[target] = sum_rgb[target] / cnt[target, None]
        valid[target] = True

    # Smooth lower-collarbone apron gently toward median pure neck skin so zero seam lines or stray dark spots ever appear!
    neck_seed = is_skin_seed & (u >= 0.30) & (u <= 0.70) & (v >= 0.52) & (v <= 0.64)
    if np.any(neck_seed):
        med_neck = np.median(out[neck_seed], axis=0)
        rem_dark = dilate_region & ((~valid) | ((0.299 * out[:, :, 0] + 0.587 * out[:, :, 1] + 0.114 * out[:, :, 2]) < 0.36))
        out[rem_dark] = med_neck
        # Feather v >= 0.65 smoothly into pure median neck tone so lower collarbone is 100% uniform velvety skin
        apron = (~protected) & (v >= 0.65) & (v <= 0.96)
        blend = np.clip((v - 0.65) / 0.08, 0.0, 0.85)[:, :, None]
        out = np.where(apron[:, :, None], out * (1.0 - blend) + med_neck[None, None, :] * blend, out)

    # 2. Keep forehead & neck skin 100% clean & smooth!
    # NOTE: M_V40_KidHair uses pure dark espresso-black base color + HairStrands normal (never samples Head texture),
    # so DO NOT darken u > 0.54, v in 0.61..0.85 (which overlaps the girls' right collarbone neck skin UV island!).
    r, g, b = out[:, :, 0], out[:, :, 1], out[:, :, 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * b

    # 3. NATURAL SOFT EAST ASIAN CHILD SKIN GRADING (warm matte porcelain, zero specular/white blowout)
    skin_mask = (~protected) & (v >= 0.16) & (v <= 0.88) & (r > b + 0.04) & (luma > 0.18)
    out[skin_mask, 0] = np.clip(out[skin_mask, 0] * 0.875, 0.0, 0.86)
    out[skin_mask, 1] = np.clip(out[skin_mask, 1] * 0.895, 0.0, 0.86)
    out[skin_mask, 2] = np.clip(out[skin_mask, 2] * 0.945, 0.0, 0.86)

    # 4. PHOTOREALISTIC EYES: Crisp dark limbal ring + warm espresso iris radial fibers + clean sclera
    # Eyeball UV island center verified on T_V22_Kid01_XiaoSui_Head.png: u0=0.265, v0=0.925, eyeball radius ~0.075
    eu0, ev0 = 0.265, 0.925
    dx = (u - eu0)
    dy = (v - ev0)
    er = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)
    in_eye = er < 0.076

    # Clean off-white sclera with soft upper ambient shadow
    sclera_grad = 0.86 - 0.08 * np.clip((er / 0.076) ** 2, 0.0, 1.0)
    sclera = np.stack([sclera_grad * 0.98, sclera_grad * 0.96, sclera_grad * 0.95], axis=-1)

    # Iris geometry (radius ~0.029, dark limbal ring 0.024..0.029, pupil < 0.011)
    iris_r = 0.0295
    pupil_r = 0.0112
    fiber = 0.5 + 0.5 * (
        0.55 * np.sin(ang * 28.0 + er * 260.0)
        + 0.30 * np.cos(ang * 54.0 - er * 180.0)
        + 0.15 * np.sin(ang * 13.0)
    )
    # Warm rich chestnut-espresso iris (slightly lighter lower-inner crescent, dark limbal rim!)
    inner_glow = np.clip(1.0 - np.abs(er - 0.018) / 0.010, 0.0, 1.0)
    limbal = np.clip((er - 0.022) / 0.007, 0.0, 1.0)
    iris_col = np.stack([
        0.13 + 0.09 * fiber * inner_glow - 0.10 * limbal,
        0.075 + 0.055 * fiber * inner_glow - 0.06 * limbal,
        0.045 + 0.032 * fiber * inner_glow - 0.035 * limbal,
    ], axis=-1)
    iris_col = np.clip(iris_col, 0.015, 0.26)

    pupil_col = np.array([0.014, 0.012, 0.012], dtype=np.float32)

    # Smooth anti-aliased blending: sclera -> iris (with crisp dark limbal ring) -> pupil
    w_iris = np.clip((iris_r - er) / 0.0022, 0.0, 1.0)
    w_pupil = np.clip((pupil_r - er) / 0.0018, 0.0, 1.0)
    eye_rgb = sclera * (1.0 - w_iris[:, :, None]) + iris_col * w_iris[:, :, None]
    eye_rgb = eye_rgb * (1.0 - w_pupil[:, :, None]) + pupil_col[None, None, :] * w_pupil[:, :, None]

    eye_blend = np.clip((0.076 - er) / 0.004, 0.0, 1.0)
    out = out * (1.0 - eye_blend[:, :, None]) + eye_rgb * eye_blend[:, :, None]

    dst = OUT / f"T_V40_{kid_id}_Head.png"
    save_rgb(out, dst)
    print(f"[TEX] {dst.name} OK")


def upgrade_kid_body_texture(kid_id: str, layout: str):
    """Calibrate child garment & sneaker albedos to Wangchao's muted filmic industrial palette while
    STRICTLY protecting hand/wrist/finger skin UV islands from greying, desaturation, or red-channel clamping:
    - Eliminates blown-out pure-white sleeves & white shoes across Nursery AND Pod Bay (matte oatmeal / worn canvas)
    - Tames XiaoSui's overly bright neon yellow T-shirt into warm desaturated antique ochre/mustard
    - Preserves warm natural East Asian child hand/wrist skin matching T_V40_{kid_id}_Head.png (zero grey smudges!)"""
    src = M3_BODIES / f"T_{kid_id}_Body.png"
    if not src.is_file():
        raise FileNotFoundError(f"Missing {src}")
    arr = np.asarray(Image.open(src).convert("RGB"), dtype=np.float32) / 255.0
    H, W, _ = arr.shape
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)
    luma = 0.299 * r + 0.587 * g + 0.114 * b

    # Build strict anatomical hand/wrist skin mask in UV space (never overlaps white sleeves or sneakers!):
    # - Girl layout (Kid01/03/05): hands sit in top-left & top-right corners (v < 0.272, u < 0.212 or u > 0.788)
    # - Boy layout  (Kid02/04/06): hands sit in bottom-left & bottom-right corners (v > 0.832, u < 0.258 or u > 0.742)
    yy = np.arange(H, dtype=np.float32)[:, None] / float(H)
    xx = np.arange(W, dtype=np.float32)[None, :] / float(W)
    if layout == "girl":
        hand_roi = (yy < 0.272) & ((xx < 0.212) | (xx > 0.788))
    else:
        hand_roi = (yy > 0.832) & ((xx < 0.258) | (xx > 0.742))
    # Inside hand_roi, isolate actual skin pixels (exclude adjacent white/teal/grey sneaker soles & black void)
    warm_chroma = np.clip((r - b - 0.035) / 0.055, 0.0, 1.0) * np.clip((r - g - 0.015) / 0.045, 0.0, 1.0)
    non_black = np.clip((cmax - 0.14) / 0.08, 0.0, 1.0)
    hand_mask = hand_roi.astype(np.float32) * warm_chroma * non_black

    # Compute cloth/garment branch (only applied outside hand_mask!)
    cloth = arr.copy()

    # 1. XiaoSui bright yellow T-shirt -> restrained warm antique ochre/mustard (desaturated & deeper!)
    if kid_id == "Kid01_XiaoSui":
        w_yellow = np.clip((r - b - 0.18) / 0.22, 0.0, 1.0) * np.clip((g - b - 0.12) / 0.20, 0.0, 1.0)
        ochre_r = np.clip(luma * 0.72 + r * 0.14, 0.05, 0.64)
        ochre_g = np.clip(luma * 0.56 + g * 0.10, 0.04, 0.50)
        ochre_b = np.clip(luma * 0.30 + b * 0.14, 0.03, 0.28)
        ochre = np.stack([ochre_r, ochre_g, ochre_b], axis=-1)
        cloth = cloth * (1.0 - w_yellow[:, :, None]) + ochre * w_yellow[:, :, None]

    # 2. Pure white inner sleeves, stripes & white sneakers -> matte worn warm-oatmeal cotton (zero blowout!)
    r2, g2, b2 = cloth[:, :, 0], cloth[:, :, 1], cloth[:, :, 2]
    l2 = 0.299 * r2 + 0.587 * g2 + 0.114 * b2
    cmax2 = np.maximum(np.maximum(r2, g2), b2)
    cmin2 = np.minimum(np.minimum(r2, g2), b2)
    sat2 = (cmax2 - cmin2) / np.maximum(cmax2, 1e-4)
    w_white = np.clip((l2 - 0.56) / 0.18, 0.0, 1.0) * np.clip((0.26 - sat2) / 0.14, 0.0, 1.0)
    # Keep sleeves natural warm off-white cotton (NOT dark dirty grey!) while eliminating white clipping
    oat_luma = 0.48 + (np.clip(l2, 0.56, 1.0) - 0.56) * 0.32
    oatmeal = np.stack([oat_luma * 1.00, oat_luma * 0.97, oat_luma * 0.92], axis=-1)
    cloth = cloth * (1.0 - w_white[:, :, None]) + oatmeal * w_white[:, :, None]

    # 3. Gentle filmic saturation & highlight roll-off for CLOTH ONLY (never touches hand skin!)
    l3 = (0.299 * cloth[:, :, 0] + 0.587 * cloth[:, :, 1] + 0.114 * cloth[:, :, 2])[:, :, None]
    cloth = l3 + (cloth - l3) * 0.88
    cloth = np.clip(cloth * 0.90, 0.015, 0.64)

    # 4. Dedicated smooth 7-year-old East Asian child hand/wrist skin reconstruction!
    # The legacy M3 body textures pasted a veiny, blotchy, dark-creased adult hand photo onto the hand UV corners.
    # Reconstruct silky smooth, blemish-free child skin harmonized 1:1 with T_V40_{kid_id}_Head.png:
    #   - Normalized multi-scale Gaussian smoothing strictly inside hand island (zero black-background bleed!)
    #   - Eliminates veins, red blotches, dry adult knuckle wrinkles & harsh dark-brown inter-finger lines
    #   - Adds subtle soft rosy fingertip/knuckle warmth and gentle micro-variation so hands look alive & youthful!
    hand = arr.copy()
    if layout == "girl":
        # Remove teal/red sneaker dilation bleed touching wrist UV margin (u in [0.130..0.175] / [0.825..0.870])
        wrist_bleed_zone = (
            (yy > 0.115) & (yy < 0.225)
            & (((xx > 0.130) & (xx < 0.175)) | ((xx > 0.825) & (xx < 0.870)))
            & (cmax > 0.14)
        )
        is_shoe_bleed = wrist_bleed_zone & ((b > r - 0.05) | (g > r - 0.02) | ((r - g) > 0.34))
        if np.any(is_shoe_bleed):
            clean_wrist = np.array([0.83, 0.64, 0.54], dtype=np.float32)[None, None, :]
            hand = np.where(is_shoe_bleed[:, :, None], clean_wrist, hand)
            hand_mask = np.maximum(hand_mask, is_shoe_bleed.astype(np.float32))
    if layout == "boy":
        # Lift Male_Child_01 dark muddy wrist-shadow band at v in [0.832..0.874]
        wrist_band = (
            (yy > 0.832) & (yy < 0.874)
            & ((xx < 0.252) | (xx > 0.748))
            & (r > b + 0.025) & (luma < 0.60)
        )
        if np.any(wrist_band):
            w_lift = wrist_band.astype(np.float32) * np.clip((0.60 - luma) / 0.25, 0.0, 1.0)
            target_wrist = np.array([0.78, 0.58, 0.48], dtype=np.float32)[None, None, :]
            hand = hand * (1.0 - 0.85 * w_lift[:, :, None]) + target_wrist * (0.85 * w_lift[:, :, None])
            hand_mask = np.maximum(hand_mask, wrist_band.astype(np.float32))

    # Normalized Gaussian blur inside hand_mask (prevents dark background pixels from bleeding across UV borders!)
    def masked_blur(rgb_f, mask_f, radius: float):
        w_img = Image.fromarray(np.clip(mask_f * 255.0 + 0.5, 0, 255).astype(np.uint8), mode="L")
        w_blur = np.asarray(w_img.filter(ImageFilter.GaussianBlur(radius=radius)), dtype=np.float32) / 255.0
        w_safe = np.maximum(w_blur, 1e-4)[:, :, None]
        out_b = np.empty_like(rgb_f)
        for ch in range(3):
            num_u8 = np.clip(rgb_f[:, :, ch] * mask_f * 255.0 + 0.5, 0, 255).astype(np.uint8)
            num_b = np.asarray(Image.fromarray(num_u8, mode="L").filter(ImageFilter.GaussianBlur(radius=radius)), dtype=np.float32) / 255.0
            out_b[:, :, ch] = num_b / w_safe[:, :, 0]
        return np.clip(out_b, 0.0, 1.0)

    # Smooth away all harsh veins, dry wrinkles & dark-brown inter-finger cracks!
    hand_m_bin = (hand_mask > 0.25).astype(np.float32)
    # Pre-lift dark adult crease cracks (luma < 0.64) inside hand island before blurring so cracks don't pull average dark!
    h_luma0 = 0.299 * hand[:, :, 0] + 0.587 * hand[:, :, 1] + 0.114 * hand[:, :, 2]
    crack_w = np.clip((0.64 - h_luma0) / 0.24, 0.0, 1.0) * hand_m_bin
    warm_base = np.array([0.82, 0.62, 0.52], dtype=np.float32)[None, None, :]
    hand_lifted = hand * (1.0 - 0.72 * crack_w[:, :, None]) + warm_base * (0.72 * crack_w[:, :, None])

    blur_wide = masked_blur(hand_lifted, hand_m_bin, radius=14.0)
    blur_soft = masked_blur(hand_lifted, hand_m_bin, radius=4.0)
    # 78% ultra-smooth child base + 22% gentle soft shading -> ZERO veins, ZERO mottled blotches, ZERO dry wrinkles!
    hand_clean = blur_wide * 0.78 + blur_soft * 0.22

    # Calibrate smoothly to warm healthy 7-year-old East Asian child skin matching T_V40_{kid_id}_Head.png!
    # Anchor chromaticity gently toward uniform warm child peach (0.77, 0.565, 0.455) while preserving soft 3D gradient
    target_skin = np.array([0.775, 0.568, 0.456], dtype=np.float32)[None, None, :]
    hc_luma = (0.299 * hand_clean[:, :, 0] + 0.587 * hand_clean[:, :, 1] + 0.114 * hand_clean[:, :, 2])
    # Keep gentle +/- 8% natural soft lightness shading around target_skin so fingers look softly sculpted, never flat plastic
    rel_shade = np.clip(hc_luma / max(float(np.median(hc_luma[hand_m_bin > 0.5])), 0.25), 0.88, 1.07)[:, :, None]
    hand_youth = target_skin * rel_shade
    # Blend 68% clean youthful target + 32% smoothed original warm tone (retains subtle soft warmth, zero adult blemishes!)
    hand_scaled = np.stack([
        np.clip(hand_clean[:, :, 0] * 0.93, 0.35, 0.85),
        np.clip(hand_clean[:, :, 1] * 0.89, 0.26, 0.66),
        np.clip(hand_clean[:, :, 2] * 0.84, 0.20, 0.55),
    ], axis=-1)
    hand = hand_youth * 0.68 + hand_scaled * 0.32
    hand = np.clip(hand, 0.0, 0.85)

    out = cloth * (1.0 - hand_mask[:, :, None]) + hand * hand_mask[:, :, None]

    dst = OUT / f"T_V40_{kid_id}_Body.png"
    save_rgb(out, dst)
    h_med = np.median(out[hand_mask > 0.5], axis=0) if np.any(hand_mask > 0.5) else np.zeros(3)
    print(f"[TEX] {dst.name} OK (hand_med_rgb=({h_med[0]:.3f},{h_med[1]:.3f},{h_med[2]:.3f}) max_luma={float(out.max()):.3f})")


def build_handheld_prop_textures():
    """Generate handcrafted 1024x1024 PBR texture sets (BC, N, R) for the 5 Seventh Nursery
    narrative handheld props (ClothWhale, PictureBook, OrigamiStar, WoodBlock, Crayon)."""
    sz = 1024
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32) / float(sz)

    # 1. SM_V40_Prop_ClothWhale: deep indigo woven linen upper + warm oatmeal ribbed belly + whip-stitch seam
    weave = 0.5 * (np.sin(xx * 2.0 * math.pi * 150.0) * np.cos(yy * 2.0 * math.pi * 150.0)) + 0.5
    slub = fbm_tileable(sz, seed=601, octaves=(6, 18, 48))
    belly_rib = 0.5 + 0.5 * np.sin(xx * 2.0 * math.pi * 42.0)
    # UV v < 0.52 = indigo linen back/sides, v >= 0.52 = warm oatmeal belly; v around 0.52 = hand whip-stitch!
    w_belly = np.clip((yy - 0.505) / 0.030, 0.0, 1.0)
    seam_band = np.exp(-(((yy - 0.520) / 0.014) ** 2))
    stitch_dash = np.clip(np.sin(xx * 2.0 * math.pi * 38.0), 0.0, 1.0) ** 3 * seam_band
    # Tiny stitched golden-cream stars scattered on the whale's indigo back (echoing the Nursery star mural!)
    star_mask = np.zeros((sz, sz), dtype=np.float32)
    for sx, sy, sr in ((0.22, 0.24, 0.015), (0.38, 0.18, 0.012), (0.58, 0.28, 0.016), (0.74, 0.20, 0.013), (0.85, 0.34, 0.011)):
        dx = np.abs(xx - sx)
        dy = np.abs(yy - sy)
        cross = np.exp(-((dx / (sr * 0.22)) ** 2 + (dy / sr) ** 2)) + np.exp(-((dy / (sr * 0.22)) ** 2 + (dx / sr) ** 2))
        star_mask = np.maximum(star_mask, np.clip(cross, 0.0, 1.0))

    indigo = np.stack([
        0.105 + 0.040 * slub + 0.014 * weave,
        0.165 + 0.048 * slub + 0.016 * weave,
        0.255 + 0.055 * slub + 0.020 * weave,
    ], axis=-1)
    oat = np.stack([
        0.600 + 0.065 * slub - 0.035 * belly_rib,
        0.562 + 0.060 * slub - 0.032 * belly_rib,
        0.488 + 0.052 * slub - 0.028 * belly_rib,
    ], axis=-1)
    bc_w = indigo * (1.0 - w_belly[:, :, None]) + oat * w_belly[:, :, None]
    thread_col = np.array([0.74, 0.67, 0.52], dtype=np.float32)[None, None, :]
    bc_w = bc_w * (1.0 - 0.80 * stitch_dash[:, :, None]) + thread_col * (0.80 * stitch_dash[:, :, None])
    bc_w = bc_w * (1.0 - 0.72 * star_mask[:, :, None]) + np.array([0.78, 0.70, 0.44], dtype=np.float32)[None, None, :] * (0.72 * star_mask[:, :, None])
    # Darken seam groove slightly
    bc_w *= (1.0 - 0.22 * seam_band * (1.0 - stitch_dash))[:, :, None]
    h_w = weave * 0.28 + slub * 0.36 + w_belly * belly_rib * 0.18 - seam_band * 0.30 + stitch_dash * 0.42 + star_mask * 0.25
    save_rgb(np.clip(bc_w, 0.02, 0.78), OUT / "T_V40_Prop_ClothWhale_BC.png")
    save_rgb(height_to_normal(h_w, strength=3.6), OUT / "T_V40_Prop_ClothWhale_N.png")
    save_gray(np.clip(0.86 + 0.07 * (1.0 - slub) - 0.04 * stitch_dash, 0.78, 0.96), OUT / "T_V40_Prop_ClothWhale_R.png")

    # 2. SM_V40_Prop_PictureBook: open children's illustrated marine storybook spread + linen hardcover band (v > 0.82)
    paper_grain = fbm_tileable(sz, seed=613, octaves=(6, 20, 64))
    spine_shadow = np.exp(-(((xx - 0.50) / 0.032) ** 2))
    # Page margin frame on left page (x in 0.06..0.46, y in 0.08..0.72) & right page (x in 0.54..0.94, y in 0.08..0.72)
    in_illus_l = (xx > 0.07) & (xx < 0.45) & (yy > 0.09) & (yy < 0.56)
    in_illus_r = (xx > 0.55) & (xx < 0.93) & (yy > 0.09) & (yy < 0.56)
    in_illus = (in_illus_l | in_illus_r).astype(np.float32)
    # Night-ocean watercolor gradient + painted glowing white whale silhouette + wave ribbons + golden stars!
    sky_grad = np.clip((yy - 0.09) / 0.47, 0.0, 1.0)
    sea_wave = (yy > (0.39 + 0.018 * np.sin(xx * 2.0 * math.pi * 6.5))).astype(np.float32)
    # Graceful hand-painted beluga whale silhouette on left page (melon forehead, arched back, slender tail, twin flukes, fin & eye!)
    u_wh = np.clip((xx - 0.12) / 0.23, 0.0, 1.0)
    in_wh_x = (xx >= 0.12) & (xx <= 0.355)
    # Centerline y arches gently upward toward snout and curves gracefully up to tail peduncle
    y_ctr_wh = 0.315 - 0.026 * np.sin(u_wh * math.pi * 0.85) - 0.032 * (u_wh ** 2.6)
    # Plump melon head (u~0.20) tapering gracefully to slender tail peduncle (u~1.0)
    r_top_wh = np.where(u_wh < 0.25, 0.056 * np.power(np.sin(np.clip(u_wh / 0.25, 0.0, 1.0) * math.pi * 0.5), 0.65),
                        0.056 * np.power(np.clip(1.0 - (u_wh - 0.25) / 0.80, 0.0, 1.0), 1.35))
    r_bot_wh = r_top_wh * 0.72
    dy_wh = yy - y_ctr_wh
    r_lim = np.where(dy_wh < 0.0, r_top_wh, r_bot_wh)
    whale_mask = np.clip((r_lim - np.abs(dy_wh)) / 0.008, 0.0, 1.0) * in_wh_x.astype(np.float32) * in_illus_l
    # Twin forked tail flukes (upper + lower crescent lobes at x~0.36..0.41)
    for fx, fy, rx_f, ry_f, ang_f in ((0.378, 0.256, 0.034, 0.014, -0.55), (0.376, 0.292, 0.030, 0.013, 0.50)):
        dx_f = (xx - fx) * math.cos(ang_f) - (yy - fy) * math.sin(ang_f)
        dy_f = (xx - fx) * math.sin(ang_f) + (yy - fy) * math.cos(ang_f)
        fluke = np.clip((1.0 - ((dx_f / rx_f) ** 2 + (dy_f / ry_f) ** 2)) * 5.0, 0.0, 1.0) * in_illus_l
        whale_mask = np.maximum(whale_mask, fluke)
    # Cute pectoral fin tucking under belly
    dx_p = (xx - 0.215) * math.cos(0.45) - (yy - 0.348) * math.sin(0.45)
    dy_p = (xx - 0.215) * math.sin(0.45) + (yy - 0.348) * math.cos(0.45)
    whale_mask = np.maximum(whale_mask, np.clip((1.0 - ((dx_p / 0.028) ** 2 + (dy_p / 0.011) ** 2)) * 5.0, 0.0, 1.0) * in_illus_l)
    # Tiny gentle dark eye dot on whale head
    whale_eye = np.clip((0.0075 - np.sqrt((xx - 0.162) ** 2 + (yy - 0.298) ** 2)) / 0.0025, 0.0, 1.0)
    whale_mask = np.clip(whale_mask - 0.85 * whale_eye, 0.0, 1.0)
    # Golden stars across both pages + subtle constellation lines on right page!
    b_stars = np.zeros((sz, sz), dtype=np.float32)
    r_pts = [(0.64, 0.19), (0.74, 0.26), (0.84, 0.18), (0.81, 0.31), (0.70, 0.34)]
    for sx, sy, sr in ((0.14, 0.16, 0.012), (0.34, 0.15, 0.010), (0.25, 0.14, 0.009),
                       (0.64, 0.19, 0.014), (0.74, 0.26, 0.013), (0.84, 0.18, 0.012), (0.70, 0.34, 0.011), (0.81, 0.31, 0.012)):
        r2 = ((xx - sx) ** 2 + (yy - sy) ** 2) / (sr * sr)
        b_stars = np.maximum(b_stars, np.exp(-r2 * 1.8))
    # Delicate gold constellation connecting lines on right page
    for (ax, ay), (bx, by) in zip(r_pts[:-1], r_pts[1:]):
        abx, aby = bx - ax, by - ay
        l2 = abx * abx + aby * aby
        t_seg = np.clip(((xx - ax) * abx + (yy - ay) * aby) / max(l2, 1e-6), 0.0, 1.0)
        dist = np.sqrt((xx - (ax + t_seg * abx)) ** 2 + (yy - (ay + t_seg * aby)) ** 2)
        b_stars = np.maximum(b_stars, np.clip((0.0038 - dist) / 0.0018, 0.0, 1.0) * 0.42)
    b_stars *= in_illus
    # Printed storybook text lines below illustrations (y in 0.61..0.74)
    text_rows = ((yy > 0.61) & (yy < 0.74) & (((xx > 0.09) & (xx < 0.42)) | ((xx > 0.57) & (xx < 0.88)))).astype(np.float32)
    text_ink = text_rows * np.clip(np.sin(yy * 2.0 * math.pi * 42.0) - 0.45, 0.0, 1.0) * 1.8 * (0.45 + 0.55 * (paper_grain > 0.35))

    page_base = np.stack([
        0.69 + 0.05 * paper_grain,
        0.65 + 0.05 * paper_grain,
        0.57 + 0.04 * paper_grain,
    ], axis=-1)
    illus_sky = np.stack([
        0.13 + 0.06 * sky_grad + 0.04 * paper_grain,
        0.21 + 0.08 * sky_grad + 0.04 * paper_grain,
        0.34 + 0.08 * sky_grad + 0.05 * paper_grain,
    ], axis=-1)
    illus_sea = np.stack([
        0.10 + 0.04 * paper_grain,
        0.27 + 0.05 * paper_grain,
        0.36 + 0.05 * paper_grain,
    ], axis=-1)
    illus_rgb = illus_sky * (1.0 - sea_wave[:, :, None]) + illus_sea * sea_wave[:, :, None]
    illus_rgb = illus_rgb * (1.0 - 0.85 * whale_mask[:, :, None]) + np.array([0.74, 0.76, 0.75], dtype=np.float32)[None, None, :] * (0.85 * whale_mask[:, :, None])
    illus_rgb = illus_rgb * (1.0 - 0.85 * b_stars[:, :, None]) + np.array([0.84, 0.73, 0.40], dtype=np.float32)[None, None, :] * (0.85 * b_stars[:, :, None])

    bc_b = page_base * (1.0 - in_illus[:, :, None]) + illus_rgb * in_illus[:, :, None]
    bc_b = bc_b * (1.0 - 0.52 * np.clip(text_ink, 0.0, 1.0)[:, :, None])
    bc_b *= (1.0 - 0.34 * spine_shadow)[:, :, None]
    # Hardcover cloth binding region (v > 0.82): muted warm teal-slate linen book cover
    w_cov = np.clip((yy - 0.815) / 0.015, 0.0, 1.0)
    cov_col = np.stack([0.16 + 0.04 * weave, 0.24 + 0.04 * weave, 0.29 + 0.04 * weave], axis=-1)
    bc_b = bc_b * (1.0 - w_cov[:, :, None]) + cov_col * w_cov[:, :, None]
    h_b = paper_grain * 0.28 - spine_shadow * 0.45 + w_cov * weave * 0.30
    save_rgb(np.clip(bc_b, 0.02, 0.80), OUT / "T_V40_Prop_PictureBook_BC.png")
    save_rgb(height_to_normal(h_b, strength=2.6), OUT / "T_V40_Prop_PictureBook_N.png")
    save_gray(np.clip(0.80 + 0.08 * paper_grain + 0.06 * w_cov, 0.72, 0.94), OUT / "T_V40_Prop_PictureBook_R.png")

    # 3. SM_V40_Prop_OrigamiStar: warm pale butter-gold handmade origami paper with delicate fold fiber grain
    washi = fbm_tileable(sz, seed=631, octaves=(8, 24, 64))
    crease = np.abs(np.sin((xx + yy) * 2.0 * math.pi * 4.0))
    bc_s = np.stack([
        0.74 + 0.06 * washi - 0.04 * (1.0 - crease),
        0.64 + 0.05 * washi - 0.04 * (1.0 - crease),
        0.34 + 0.04 * washi - 0.03 * (1.0 - crease),
    ], axis=-1)
    h_s = washi * 0.35 + crease * 0.25
    save_rgb(np.clip(bc_s, 0.05, 0.82), OUT / "T_V40_Prop_OrigamiStar_BC.png")
    save_rgb(height_to_normal(h_s, strength=2.4), OUT / "T_V40_Prop_OrigamiStar_N.png")
    save_gray(np.clip(0.76 + 0.09 * washi, 0.68, 0.90), OUT / "T_V40_Prop_OrigamiStar_R.png")

    # 4. SM_V40_Prop_WoodBlock: smooth honey-birch nursery toy block with faded painted marine star emblem
    wood_rings = 0.5 + 0.5 * np.sin((yy * 14.0 + 0.35 * fbm_tileable(sz, seed=641, octaves=(4, 12))) * 2.0 * math.pi)
    wood_f = fbm_tileable(sz, seed=643, octaves=(6, 20, 64))
    dx_c, dy_c = np.abs(xx - 0.5), np.abs(yy - 0.5)
    # Framed painted border + subtle indigo star painted on block faces
    frame_b = ((np.maximum(dx_c, dy_c) > 0.36) & (np.maximum(dx_c, dy_c) < 0.41)).astype(np.float32)
    r_c = np.sqrt((xx - 0.5) ** 2 + (yy - 0.5) ** 2)
    ang_c = np.arctan2(yy - 0.5, xx - 0.5)
    star_r = 0.16 + 0.075 * np.cos(ang_c * 5.0)
    emblem = np.clip((star_r - r_c) / 0.015, 0.0, 1.0)
    paint_m = np.clip(frame_b * 0.65 + emblem * 0.85, 0.0, 1.0) * (0.72 + 0.28 * wood_f)
    birch = np.stack([
        0.54 + 0.07 * wood_rings + 0.05 * wood_f,
        0.39 + 0.06 * wood_rings + 0.04 * wood_f,
        0.23 + 0.04 * wood_rings + 0.03 * wood_f,
    ], axis=-1)
    indigo_p = np.array([0.16, 0.28, 0.38], dtype=np.float32)[None, None, :]
    bc_wb = birch * (1.0 - paint_m[:, :, None]) + indigo_p * paint_m[:, :, None]
    h_wb = wood_rings * 0.32 + wood_f * 0.30 - emblem * 0.15
    save_rgb(np.clip(bc_wb, 0.04, 0.74), OUT / "T_V40_Prop_WoodBlock_BC.png")
    save_rgb(height_to_normal(h_wb, strength=2.8), OUT / "T_V40_Prop_WoodBlock_N.png")
    save_gray(np.clip(0.68 + 0.10 * wood_f + 0.08 * paint_m, 0.58, 0.88), OUT / "T_V40_Prop_WoodBlock_R.png")

    # 5. SM_V40_Prop_Crayon: crimson-vermilion wax body + paper wrapper band (v in 0.18..0.76) with classic twin stripes!
    wax_f = fbm_tileable(sz, seed=653, octaves=(6, 18, 48))
    in_wrap = np.clip((yy - 0.18) / 0.012, 0.0, 1.0) * np.clip((0.76 - yy) / 0.012, 0.0, 1.0)
    stripe = (
        np.exp(-(((yy - 0.245) / 0.014) ** 2))
        + np.exp(-(((yy - 0.290) / 0.008) ** 2))
        + np.exp(-(((yy - 0.695) / 0.014) ** 2))
        + np.exp(-(((yy - 0.650) / 0.008) ** 2))
    )
    stripe = np.clip(stripe, 0.0, 1.0) * in_wrap
    wax_col = np.stack([0.62 + 0.04 * wax_f, 0.13 + 0.03 * wax_f, 0.11 + 0.02 * wax_f], axis=-1)
    wrap_col = np.stack([0.74 + 0.04 * wax_f, 0.44 + 0.03 * wax_f, 0.36 + 0.03 * wax_f], axis=-1)
    bc_c = wax_col * (1.0 - in_wrap[:, :, None]) + wrap_col * in_wrap[:, :, None]
    bc_c = bc_c * (1.0 - 0.82 * stripe[:, :, None]) + np.array([0.07, 0.08, 0.10], dtype=np.float32)[None, None, :] * (0.82 * stripe[:, :, None])
    h_c = wax_f * 0.22 + in_wrap * 0.35
    save_rgb(np.clip(bc_c, 0.02, 0.80), OUT / "T_V40_Prop_Crayon_BC.png")
    save_rgb(height_to_normal(h_c, strength=2.2), OUT / "T_V40_Prop_Crayon_N.png")
    save_gray(np.clip(0.42 * (1.0 - in_wrap) + 0.82 * in_wrap + 0.05 * wax_f, 0.36, 0.90), OUT / "T_V40_Prop_Crayon_R.png")

    # 6. SM_V40_Prop_LiangQiuClipboard (1024x1024):
    #    Left half (u in 0.0..0.5): Seventh Nursery children's height & medical checkup sheet (warm cream chart paper,
    #      deep-teal header bar, crisp Chinese clinical checkup records for all 6 children + cm ruler ticks + blue ink checkmarks)
    #    Right half (u in 0.5..1.0): dark marine-walnut/anodized clipboard backing (v < 0.72) & brushed steel spring clip (v >= 0.72)
    from PIL import ImageDraw, ImageFont
    paper_g = fbm_tileable(sz, seed=661, octaves=(6, 20, 64))
    wood_g = 0.5 + 0.5 * np.sin((yy * 20.0 + 0.4 * fbm_tileable(sz, seed=667, octaves=(4, 14))) * 2.0 * math.pi)
    brush_g = fbm_tileable(sz, seed=673, octaves=(8, 32, 96))

    in_paper = (xx < 0.5).astype(np.float32)

    # Warm archival cream medical chart paper base (matte 0.58-0.63 -> zero highlight blowout under Nursery key!)
    sheet_rgb = np.stack([
        0.61 + 0.035 * paper_g,
        0.58 + 0.035 * paper_g,
        0.51 + 0.025 * paper_g,
    ], axis=-1)
    paper_img = Image.fromarray((np.clip(sheet_rgb[:, : sz // 2, :], 0.0, 1.0) * 255.0).astype(np.uint8), mode="RGB")
    pdraw = ImageDraw.Draw(paper_img)
    pw, ph = sz // 2, sz  # 512 x 1024 (maps cleanly to 21.5cm x 29.5cm portrait sheet; aspect slightly stretched on X, compensate font)

    def _load_cjk(pt):
        for fp in ("/System/Library/Fonts/PingFang.ttc", "/System/Library/Fonts/Hiragino Sans GB.ttc", "/System/Library/Fonts/STHeiti Medium.ttc"):
            if Path(fp).is_file():
                try:
                    return ImageFont.truetype(fp, pt)
                except Exception:
                    pass
        return ImageFont.load_default()

    # Draw crisp portrait chart on aspect-true 720x1024 canvas then resize to 512x1024 so glyphs have 1:1 aspect on 21.5x29.5cm paper!
    aw, ah = 740, 1024
    chart_canvas = paper_img.resize((aw, ah), Image.Resampling.BILINEAR)
    cdraw = ImageDraw.Draw(chart_canvas)
    f_hdr = _load_cjk(34)
    f_sub = _load_cjk(22)
    f_row = _load_cjk(28)
    f_num = _load_cjk(25)
    f_sig = _load_cjk(24)

    # Top maritime-teal header band (below spring clip clearance at top 0..108px)
    cdraw.rectangle([48, 120, aw - 48, 198], fill=(26, 62, 72))
    cdraw.text((88, 134), "望潮号 · 第七苗圃 身高复核表", fill=(224, 232, 226), font=f_hdr)
    for hx, hlbl in ((74, "编号"), (208, "姓名"), (410, "身高记录"), (606, "核对")):
        cdraw.text((hx, 212), hlbl, fill=(44, 62, 68), font=f_sub)

    # Table borders + 6 child checkup rows echoing the chalkboard behind Liang Qiu!
    tbl_top, tbl_bot = 248, 846
    row_h = (tbl_bot - tbl_top) // 6
    cdraw.rectangle([48, tbl_top, aw - 48, tbl_bot], outline=(58, 76, 82), width=3)
    for cx in (150, 355, 575):
        cdraw.line([(cx, tbl_top), (cx, tbl_bot)], fill=(78, 96, 102), width=2)
    rows_data = [
        ("01", "小穗 (9岁)", "128 cm"),
        ("02", "小南 (8岁)", "123 cm"),
        ("03", "晏晏 (7岁)", "118 cm"),
        ("04", "豆子 (6岁)", "113 cm"),
        ("05", "虾米 (5岁)", "110 cm"),
        ("06", "阿昭 (4岁)", "104 cm"),
    ]
    for ri, (code, cname, htxt) in enumerate(rows_data):
        ry0 = tbl_top + ri * row_h
        if ri > 0:
            cdraw.line([(48, ry0), (aw - 48, ry0)], fill=(86, 102, 108), width=2)
        # Subtle alternating tint + left ruler tick marks
        for ti in range(4):
            ty = ry0 + 18 + ti * 20
            cdraw.line([(56, ty), (72 if ti % 2 == 0 else 66, ty)], fill=(90, 105, 110), width=2)
        cdraw.text((84, ry0 + 32), code, fill=(44, 58, 66), font=f_num)
        cdraw.text((168, ry0 + 30), cname, fill=(24, 44, 78), font=f_row)
        cdraw.text((378, ry0 + 32), htxt, fill=(28, 52, 92), font=f_num)
        # Crisp fountain-pen blue checkmark
        ckx, cky = 626, ry0 + 52
        cdraw.line([(ckx - 16, cky - 4), (ckx - 2, cky + 14), (ckx + 26, cky - 22)], fill=(24, 58, 128), width=5)

    # Bottom footer note echoing the Whale Mural chalkboard inscription!
    cdraw.line([(48, 882), (aw - 48, 882)], fill=(68, 84, 90), width=2)
    cdraw.text((54, 898), "梁秋记：六把小椅子都长高了一截", fill=(26, 52, 94), font=f_sig)
    cdraw.text((54, 942), "巡检复核：已完成   [安全区 · 第七苗圃]", fill=(58, 76, 82), font=f_sub)

    chart_half = np.asarray(chart_canvas.resize((pw, ph), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    sheet_rgb[:, :pw, :] = chart_half
    ink_dark = np.clip(0.72 - (0.299 * sheet_rgb[:, :, 0] + 0.587 * sheet_rgb[:, :, 1] + 0.114 * sheet_rgb[:, :, 2]), 0.0, 1.0)

    # Right half: dark warm walnut-slate composite board (v < 0.72) + brushed aluminum spring clip (v >= 0.72)
    is_clip = (yy >= 0.72).astype(np.float32)
    board_rgb = np.stack([
        0.16 + 0.04 * wood_g + 0.02 * paper_g,
        0.12 + 0.03 * wood_g + 0.02 * paper_g,
        0.095 + 0.02 * wood_g + 0.015 * paper_g,
    ], axis=-1)
    clip_rgb = np.stack([
        0.52 + 0.08 * brush_g,
        0.55 + 0.08 * brush_g,
        0.58 + 0.08 * brush_g,
    ], axis=-1)
    right_rgb = board_rgb * (1.0 - is_clip[:, :, None]) + clip_rgb * is_clip[:, :, None]

    bc_cb = sheet_rgb * in_paper[:, :, None] + right_rgb * (1.0 - in_paper[:, :, None])
    h_cb = (paper_g * 0.22 - ink_dark * 0.10) * in_paper + ((wood_g * 0.32) * (1.0 - is_clip) + brush_g * 0.20 * is_clip) * (1.0 - in_paper)
    r_cb = (0.84 + 0.07 * paper_g) * in_paper + ((0.56 + 0.12 * wood_g) * (1.0 - is_clip) + (0.30 + 0.10 * brush_g) * is_clip) * (1.0 - in_paper)
    save_rgb(np.clip(bc_cb, 0.03, 0.80), OUT / "T_V40_Prop_LiangQiuClipboard_BC.png")
    save_rgb(height_to_normal(h_cb, strength=2.4), OUT / "T_V40_Prop_LiangQiuClipboard_N.png")
    save_gray(np.clip(r_cb, 0.24, 0.94), OUT / "T_V40_Prop_LiangQiuClipboard_R.png")
    print("[TEX] 6 Handheld Nursery Props (+ LiangQiuClipboard) OK")


def main():
    build_cryo_mattress()
    build_thermal_blanket()
    build_knit_and_hair_normals()
    build_handheld_prop_textures()
    for kid_id, layout in KIDS:
        upgrade_kid_head_texture(kid_id, layout)
        upgrade_kid_body_texture(kid_id, layout)
    print("V40_C3_TEXTURES_ALL_OK")


if __name__ == "__main__":
    main()
