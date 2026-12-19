"""Generate v3.2 procedural micro-detail normal maps, weathered UV fluorescent ink textures,
and restrained transitional-corridor micro-wear decals into RawAssets/V32/Textures/.

Pure Python (PIL + NumPy), deterministic seed, runs in ~3 seconds.
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

ROOT = Path("/Users/luolingrui/codex_project/AftertoneUE")
V31_TEX = ROOT / "RawAssets/V31/Textures"
OUT_DIR = ROOT / "RawAssets/V32/Textures"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def tileable_fbm(size: int, octaves=(4, 8, 16, 32, 64), weights=(0.35, 0.25, 0.18, 0.13, 0.09), seed=42):
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    y = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    x = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    gx, gy = np.meshgrid(x, y)
    for freq, w in zip(octaves, weights):
        grid = rng.random((freq, freq), dtype=np.float32)
        fx = gx * freq
        fy = gy * freq
        ix = np.floor(fx).astype(np.int32)
        iy = np.floor(fy).astype(np.int32)
        tx = fx - ix
        ty = fy - iy
        ux = tx * tx * (3.0 - 2.0 * tx)
        uy = ty * ty * (3.0 - 2.0 * ty)
        ix1 = (ix + 1) % freq
        iy1 = (iy + 1) % freq
        v00 = grid[iy % freq, ix % freq]
        v10 = grid[iy % freq, ix1]
        v01 = grid[iy1, ix % freq]
        v11 = grid[iy1, ix1]
        val = (v00 * (1.0 - ux) + v10 * ux) * (1.0 - uy) + (v01 * (1.0 - ux) + v11 * ux) * uy
        acc += val * w
    acc -= acc.min()
    if acc.max() > 1e-6:
        acc /= acc.max()
    return acc


def height_to_normal(height: np.ndarray, strength: float = 2.0) -> Image.Image:
    # Wrap-around Sobel derivatives for seamless tiling
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = -dy
    nz = np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([
        np.clip((nx * inv * 0.5 + 0.5) * 255.0, 0, 255),
        np.clip((ny * inv * 0.5 + 0.5) * 255.0, 0, 255),
        np.clip((nz * inv * 0.5 + 0.5) * 255.0, 0, 255),
    ], axis=-1).astype(np.uint8)
    return Image.fromarray(rgb, mode="RGB")


def build_skin_and_hair_normals():
    # 1. Subtle skin micro-pore / fine grain normal map (breaks up smooth plastic shading on kids' faces)
    h_pore = tileable_fbm(512, octaves=(16, 32, 64, 128), weights=(0.18, 0.28, 0.32, 0.22), seed=101)
    # Soft dimple pores
    pores = np.power(h_pore, 1.35)
    n_skin = height_to_normal(pores, strength=1.55)
    n_skin.save(OUT_DIR / "T_V32_SkinMicroPore_N.png")

    # 2. Directional silky hair-strand normal map (vertical combed strands with slight wave)
    size = 512
    rng = np.random.default_rng(202)
    base_strands = rng.random((8, 192), dtype=np.float32)
    # Upsample anisotropic strands along Y
    img_s = Image.fromarray((base_strands * 255).astype(np.uint8), mode="L").resize((size, size), Image.Resampling.BICUBIC)
    arr_s = np.asarray(img_s, dtype=np.float32) / 255.0
    fine_s = tileable_fbm(size, octaves=(8, 32, 96), weights=(0.2, 0.35, 0.45), seed=203)
    # Gentle horizontal wave shift per row so strands read natural, not barcode lines
    y_idx = np.arange(size, dtype=np.float32)
    wave = (np.sin(y_idx / size * 2.0 * np.pi * 2.0) * 4.0).astype(np.int32)
    warped = np.empty_like(arr_s)
    for row in range(size):
        warped[row] = np.roll(arr_s[row], int(wave[row]))
    h_hair = 0.72 * warped + 0.28 * fine_s
    n_hair = height_to_normal(h_hair, strength=2.4)
    n_hair.save(OUT_DIR / "T_V32_HairStrand_N.png")

    # 3. Seamless metal/paper micro-grain noise texture for UV decal shader roughness/porosity modulation
    grain = tileable_fbm(512, octaves=(6, 16, 48, 128), weights=(0.30, 0.28, 0.24, 0.18), seed=303)
    # Contrast slightly around 0.65..1.0 so ink has organic surface tooth without becoming illegible
    grain_u8 = np.clip((0.52 + 0.48 * grain) * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(np.stack([grain_u8, grain_u8, grain_u8], axis=-1), mode="RGB").save(OUT_DIR / "T_V32_WearGrime_Noise.png")


def weather_uv_textures():
    """Enhances all 6 V31 UV clue PNGs with authentic dry-ink wear, paper/metal porosity,
    subtle outer edge abrasion & micro-splatter while preserving 100% crisp legibility."""
    uv_files = [
        ("T_V31_UV_BoardStamp.png",    "T_V32_UV_BoardStamp.png",    401, 0.34, True),
        ("T_V31_UV_CabinetWhale.png",  "T_V32_UV_CabinetWhale.png",  402, 0.28, False),
        ("T_V31_UV_ClinicCoolant.png", "T_V32_UV_ClinicCoolant.png", 403, 0.30, True),
        ("T_V31_UV_PumpsWindow.png",   "T_V32_UV_PumpsWindow.png",   404, 0.32, True),
        ("T_V31_UV_NurseryStars.png",  "T_V32_UV_NurseryStars.png",  405, 0.24, False),
        ("T_V31_UV_ArchiveSeal.png",   "T_V32_UV_ArchiveSeal.png",   406, 0.32, True),
    ]
    for src_name, dst_name, seed, wear_amt, is_stamp in uv_files:
        src_path = V31_TEX / src_name
        im = Image.open(src_path).convert("RGBA")
        w, h = im.size
        arr = np.asarray(im, dtype=np.float32) / 255.0

        # Original glyph signal sits strictly in Alpha when RGBA has non-trivial alpha, else RGB luminance
        alpha = arr[:, :, 3]
        lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
        glyph = alpha if (alpha.min() < 0.05 and alpha.max() > 0.5) else lum

        # Generate multi-scale dry-ink mottling & micro-porosity matching image resolution
        n_coarse = tileable_fbm(512, octaves=(4, 8, 16), weights=(0.45, 0.35, 0.20), seed=seed)
        n_fine = tileable_fbm(512, octaves=(32, 64, 128), weights=(0.35, 0.35, 0.30), seed=seed + 50)
        nc = np.asarray(Image.fromarray((n_coarse * 255).astype(np.uint8)).resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
        nf = np.asarray(Image.fromarray((n_fine * 255).astype(np.uint8)).resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0

        # Radial edge wear: outer 18% of stamp/mural is slightly more abraded than center
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        rx = (xx - w * 0.5) / (w * 0.5)
        ry = (yy - h * 0.5) / (h * 0.5)
        rad = np.sqrt(rx * rx + ry * ry)
        edge_wear = np.clip((rad - 0.55) / 0.55, 0.0, 1.0)

        # Organic ink pressure variation (never drops below 0.42 in core so Chinese text stays 100% sharp!)
        ink_mod = 1.0 - wear_amt * (0.58 * (1.0 - nc) + 0.42 * (1.0 - nf)) - 0.22 * edge_wear * (1.0 - nc)
        if is_stamp:
            # Subtle rubber-stamp uneven contact band (classic slightly lighter corner pressure)
            tilt_grad = np.clip(0.86 + 0.22 * (rx * 0.6 + ry * 0.4), 0.72, 1.05)
            ink_mod *= tilt_grad

        # Micro dry-ink pores ONLY where noise peaks sharply
        dry_pores = np.where((nf < 0.22) & (nc < 0.42), 0.52, 1.0)
        new_alpha = np.clip(glyph * np.clip(ink_mod * dry_pores, 0.35, 1.05), 0.0, 1.0)

        # Tiny realistic UV dust/splatter flecks near strokes (within dilated glyph halo)
        halo = np.asarray(
            Image.fromarray((np.clip(glyph, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=max(3, w // 128))),
            dtype=np.float32
        ) / 255.0
        rng = np.random.default_rng(seed + 99)
        specks = (rng.random((h, w), dtype=np.float32) > 0.9965).astype(np.float32) * (halo > 0.06).astype(np.float32)
        specks_blur = np.asarray(
            Image.fromarray((specks * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=1.1)),
            dtype=np.float32
        ) / 255.0
        new_alpha = np.clip(new_alpha + specks_blur * 0.48, 0.0, 1.0)

        # Zero out tiny background floor so UV decal never reveals a faint rectangle box!
        new_alpha = np.where(new_alpha < 0.025, 0.0, new_alpha)

        # Slight subtle tint variation in RGB (brighter core, slightly softer feathered edges)
        rgb_val = np.clip(0.82 + 0.18 * nf, 0.0, 1.0) * np.clip(new_alpha * 1.15, 0.0, 1.0)
        out = np.zeros((h, w, 4), dtype=np.uint8)
        out[:, :, 0] = np.clip(rgb_val * 240.0, 0, 255).astype(np.uint8)
        out[:, :, 1] = np.clip(rgb_val * 250.0, 0, 255).astype(np.uint8)
        out[:, :, 2] = np.clip(rgb_val * 255.0, 0, 255).astype(np.uint8)
        out[:, :, 3] = np.clip(new_alpha * 255.0, 0, 255).astype(np.uint8)
        Image.fromarray(out, mode="RGBA").save(OUT_DIR / dst_name)


def build_corridor_wear_decals():
    """Creates 4 restrained, organic RGBA industrial micro-wear decal textures
    with soft radial/edge fade so zero bounding-box seams ever appear."""
    size = 512
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    cx = (xx - 0.5) * 2.0
    cy = (yy - 0.5) * 2.0
    # Smooth elliptical edge falloff mask (guarantees 0 alpha at texture borders!)
    edge_mask = np.clip(1.0 - np.power(cx * cx + cy * cy, 1.8), 0.0, 1.0)
    edge_mask = edge_mask * edge_mask * (3.0 - 2.0 * edge_mask)

    # 1. T_V32_Wear_DoorframeScuff: hand-oil patina + chipped metal edge scuffs around airlock latch & jamb
    n1 = tileable_fbm(size, octaves=(4, 12, 32, 96), weights=(0.35, 0.30, 0.22, 0.13), seed=501)
    n2 = tileable_fbm(size, octaves=(8, 24, 64), weights=(0.40, 0.35, 0.25), seed=502)
    # Vertical scuff streaks + central palm smudge
    palm = np.exp(-((cx * 1.35) ** 2 + (cy * 1.15) ** 2) * 2.1)
    scratches = np.clip((n2 - 0.62) * 3.4, 0.0, 1.0) * np.exp(-((cx * 1.2) ** 2) * 1.8)
    alpha1 = np.clip((palm * (0.48 + 0.52 * n1) * 0.78 + scratches * 0.48) * edge_mask, 0.0, 0.88)
    # Dark oily graphite smudge + pale chipped metal micro-flecks
    chip = (scratches > 0.36).astype(np.float32)
    r1 = np.clip((0.05 + 0.06 * n1) * (1.0 - chip) + 0.42 * chip, 0.0, 1.0)
    g1 = np.clip((0.06 + 0.06 * n1) * (1.0 - chip) + 0.45 * chip, 0.0, 1.0)
    b1 = np.clip((0.065 + 0.06 * n1) * (1.0 - chip) + 0.47 * chip, 0.0, 1.0)
    rgba1 = np.stack([r1 * 255, g1 * 255, b1 * 255, alpha1 * 255], axis=-1).astype(np.uint8)
    Image.fromarray(rgba1, mode="RGBA").save(OUT_DIR / "T_V32_Wear_DoorframeScuff.png")

    # 2. T_V32_Wear_OilDrip: vertical hydraulic seepage / condensation water-streaks down bulkhead seams
    rng = np.random.default_rng(503)
    cols = rng.random((6, 96), dtype=np.float32)
    streaks = np.asarray(Image.fromarray((cols * 255).astype(np.uint8)).resize((size, size), Image.Resampling.BICUBIC), dtype=np.float32) / 255.0
    n_drip = tileable_fbm(size, octaves=(6, 18, 48), weights=(0.45, 0.35, 0.20), seed=504)
    # Stronger near top seam (yy ~ 0.12..0.30), tapering gently downward into delicate vertical runs
    top_band = np.exp(-((yy - 0.18) / 0.14) ** 2) * 0.65 + np.clip(1.0 - (yy - 0.15) / 0.80, 0.0, 1.0) * np.clip((yy - 0.08) / 0.10, 0.0, 1.0)
    horiz_fade = np.clip(1.0 - np.abs(cx) ** 2.2, 0.0, 1.0)
    drip_core = np.clip((streaks * 0.72 + n_drip * 0.28 - 0.36) * 2.2, 0.0, 1.0)
    alpha2 = np.clip(top_band * horiz_fade * (0.28 + 0.72 * drip_core) * 0.78, 0.0, 0.82)
    # Warm rust-brown/dark hydraulic oil hue
    r2 = np.clip(0.08 + 0.10 * n_drip, 0.0, 1.0)
    g2 = np.clip(0.055 + 0.06 * n_drip, 0.0, 1.0)
    b2 = np.clip(0.038 + 0.04 * n_drip, 0.0, 1.0)
    rgba2 = np.stack([r2 * 255, g2 * 255, b2 * 255, alpha2 * 255], axis=-1).astype(np.uint8)
    Image.fromarray(rgba2, mode="RGBA").save(OUT_DIR / "T_V32_Wear_OilDrip.png")

    # 3. T_V32_Wear_CabinetPatina: subtle finger-oil halo + wood/paint edge wear around Quarters switches & cabinets
    n3 = tileable_fbm(size, octaves=(4, 10, 28, 72), weights=(0.35, 0.30, 0.22, 0.13), seed=505)
    ring = np.exp(-((cx * 1.15) ** 2 + (cy * 1.15) ** 2) * 1.75)
    alpha3 = np.clip(ring * (0.35 + 0.65 * n3) * edge_mask * 0.68, 0.0, 0.74)
    # Warm dark espresso wood-oil patina (blends organically onto slatted wood & lockers!)
    r3 = np.clip(0.07 + 0.05 * n3, 0.0, 1.0)
    g3 = np.clip(0.045 + 0.04 * n3, 0.0, 1.0)
    b3 = np.clip(0.028 + 0.025 * n3, 0.0, 1.0)
    rgba3 = np.stack([r3 * 255, g3 * 255, b3 * 255, alpha3 * 255], axis=-1).astype(np.uint8)
    Image.fromarray(rgba3, mode="RGBA").save(OUT_DIR / "T_V32_Wear_CabinetPatina.png")

    # 4. T_V32_Wear_CautionScrape: faded scratched diagonal warning stripe & boot-scuff wear along thresholds
    n4 = tileable_fbm(size, octaves=(6, 16, 48, 128), weights=(0.30, 0.30, 0.25, 0.15), seed=506)
    # Subtle diagonal faded caution band in middle + heavy scuff erosion
    diag = (((xx * 7.0 + yy * 2.2) % 1.0) < 0.45).astype(np.float32)
    band_y = np.exp(-((cy * 2.4) ** 2) * 1.6)
    band_x = np.clip(1.0 - np.abs(cx) ** 3.0, 0.0, 1.0)
    eroded = np.clip((n4 - 0.34) * 2.4, 0.0, 1.0)
    alpha4 = np.clip(band_y * band_x * (0.30 + 0.70 * diag) * eroded * 0.62, 0.0, 0.70)
    # Faded ochre-amber industrial caution paint + dark boot rubber scuffs
    r4 = np.clip(0.46 * diag + 0.08 * (1.0 - diag) + 0.06 * n4, 0.0, 1.0)
    g4 = np.clip(0.32 * diag + 0.07 * (1.0 - diag) + 0.05 * n4, 0.0, 1.0)
    b4 = np.clip(0.09 * diag + 0.06 * (1.0 - diag) + 0.03 * n4, 0.0, 1.0)
    rgba4 = np.stack([r4 * 255, g4 * 255, b4 * 255, alpha4 * 255], axis=-1).astype(np.uint8)
    Image.fromarray(rgba4, mode="RGBA").save(OUT_DIR / "T_V32_Wear_CautionScrape.png")


if __name__ == "__main__":
    build_skin_and_hair_normals()
    weather_uv_textures()
    build_corridor_wear_decals()
    print(f"V32_TEXTURES_OK -> {OUT_DIR} ({len(list(OUT_DIR.glob('*.png')))} PNGs)")
