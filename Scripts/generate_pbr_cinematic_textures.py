#!/usr/bin/env python3
"""Generate AAA-grade tileable 2K Industrial PBR Texture Suite (BC, Normal, Roughness, Metallic)
and a 4K Equirectangular Orbital Dawn Earth Horizon Skybox for AFTERTONE UE 5.8 v1.2.

Outputs to: ./RawAssets/CinemaPBR/
"""
from __future__ import annotations

from pathlib import Path
from pathlib import Path
import numpy as np
from PIL import Image

OUT = (Path(__file__).resolve().parent.parent / "RawAssets/CinemaPBR")
OUT.mkdir(parents=True, exist_ok=True)


def tileable_fbm(h: int, w: int, octaves: list[tuple[int, float]], seed: int = 0) -> np.ndarray:
    """Fast exact-periodic 2D tileable fBm noise via bilinear upsampling of periodic grids."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    total_w = 0.0
    yy = np.linspace(0, 1, h, endpoint=False, dtype=np.float32)
    xx = np.linspace(0, 1, w, endpoint=False, dtype=np.float32)
    for freq, amp in octaves:
        grid = rng.uniform(0.0, 1.0, (freq, freq)).astype(np.float32)
        gy = yy * freq
        gx = xx * freq
        y0 = np.floor(gy).astype(np.int32) % freq
        x0 = np.floor(gx).astype(np.int32) % freq
        y1 = (y0 + 1) % freq
        x1 = (x0 + 1) % freq
        fy = gy - np.floor(gy)
        fx = gx - np.floor(gx)
        # Smoothstep
        fy = fy * fy * (3.0 - 2.0 * fy)
        fx = fx * fx * (3.0 - 2.0 * fx)
        v00 = grid[np.ix_(y0, x0)]
        v01 = grid[np.ix_(y0, x1)]
        v10 = grid[np.ix_(y1, x0)]
        v11 = grid[np.ix_(y1, x1)]
        top = v00 * (1.0 - fx[None, :]) + v01 * fx[None, :]
        bot = v10 * (1.0 - fx[None, :]) + v11 * fx[None, :]
        layer = top * (1.0 - fy[:, None]) + bot * fy[:, None]
        acc += layer * amp
        total_w += amp
    return acc / max(total_w, 1e-6)


def height_to_normal(height: np.ndarray, strength: float = 3.0) -> np.ndarray:
    """Convert periodic heightmap [0..1] to OpenGL/UE tangent-space Normal RGB [0..255]."""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = -dy
    nz = np.ones_like(height)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([
        (nx * inv_len * 0.5 + 0.5),
        (ny * inv_len * 0.5 + 0.5),
        (nz * inv_len * 0.5 + 0.5),
    ], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def save_rgb(name: str, arr01: np.ndarray) -> None:
    u8 = np.clip(arr01 * 255.0, 0, 255).astype(np.uint8) if arr01.dtype != np.uint8 else arr01
    Image.fromarray(u8, mode="RGB").save(OUT / f"{name}.png", optimize=False)
    print(f"  wrote {name}.png ({u8.shape[1]}x{u8.shape[0]})")


def save_gray(name: str, arr01: np.ndarray) -> None:
    u8 = np.clip(arr01 * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(u8, mode="L").save(OUT / f"{name}.png", optimize=False)
    print(f"  wrote {name}.png ({u8.shape[1]}x{u8.shape[0]})")


def make_deck_grating(sz: int = 1024) -> None:
    """Wet industrial orbital floor grating with bolted steel plates, tread ribs, grime & condensation puddles."""
    y, x = np.mgrid[0:sz, 0:sz].astype(np.float32) / sz
    n_macro = tileable_fbm(sz, sz, [(4, 0.5), (8, 0.3), (16, 0.2)], seed=101)
    n_micro = tileable_fbm(sz, sz, [(32, 0.5), (64, 0.35), (128, 0.15)], seed=102)
    n_puddle = tileable_fbm(sz, sz, [(3, 0.55), (6, 0.30), (14, 0.15)], seed=103)

    # 4x4 bolted deck tiles with deep drainage grooves
    tx = (x * 4.0) % 1.0
    ty = (y * 4.0) % 1.0
    edge_d = np.minimum(np.minimum(tx, 1.0 - tx), np.minimum(ty, 1.0 - ty))
    seam = np.clip((edge_d - 0.014) / 0.018, 0.0, 1.0)

    # Recessed industrial slotted grating pattern inside each tile
    gx = (tx * 12.0) % 1.0
    gy = (ty * 6.0) % 1.0
    in_grate = (edge_d > 0.075).astype(np.float32)
    slot_x = np.clip((np.minimum(gx, 1.0 - gx) - 0.12) / 0.06, 0.0, 1.0)
    slot_y = np.clip((np.minimum(gy, 1.0 - gy) - 0.10) / 0.06, 0.0, 1.0)
    slots = slot_x * slot_y * in_grate

    # Raised tread diamond ribs on solid border frame
    diag1 = np.abs(np.sin((x + y) * 2.0 * np.pi * 24.0))
    diag2 = np.abs(np.sin((x - y) * 2.0 * np.pi * 24.0))
    tread = (1.0 - in_grate) * np.maximum(diag1 > 0.88, diag2 > 0.88).astype(np.float32) * 0.18

    # Corner bolts on each deck plate
    bolts = np.zeros((sz, sz), dtype=np.float32)
    for bx in (0.045, 0.955):
        for by in (0.045, 0.955):
            r = np.sqrt((tx - bx) ** 2 + (ty - by) ** 2)
            bolts = np.maximum(bolts, np.clip((0.016 - r) / 0.005, 0.0, 1.0))

    height = 0.55 * seam - 0.36 * slots + tread + 0.22 * bolts + 0.07 * n_micro
    # Damp condensation puddles in low spots -> mirror-like wet reflections in Lumen!
    wet = np.clip((n_puddle - 0.50) / 0.14, 0.0, 1.0) * (1.0 - 0.5 * bolts)

    # Dark steel blue-slate albedo with scuffed wear and rust-oil grime in crevices
    base_col = np.zeros((sz, sz, 3), dtype=np.float32)
    wear = np.clip((n_macro - 0.35) * 1.4, 0.0, 1.0)
    grime = (1.0 - seam) * 0.6 + slots * 0.55
    base_col[:, :, 0] = 0.070 + 0.055 * wear + 0.025 * n_micro - 0.035 * grime
    base_col[:, :, 1] = 0.088 + 0.060 * wear + 0.028 * n_micro - 0.042 * grime
    base_col[:, :, 2] = 0.098 + 0.062 * wear + 0.030 * n_micro - 0.045 * grime
    # Subtle warm rust tint around seams/bolts
    rust = np.clip((1.0 - seam) + (n_macro < 0.32).astype(np.float32) * 0.35, 0.0, 1.0) * n_micro
    base_col[:, :, 0] += rust * 0.055
    base_col[:, :, 1] += rust * 0.022
    # Wet areas darken albedo slightly (physically accurate!)
    base_col *= (1.0 - 0.28 * wet[:, :, None])
    base_col = np.clip(base_col, 0.018, 0.38)

    rough = 0.62 - 0.18 * wear + 0.16 * (1.0 - seam) - 0.44 * wet + 0.08 * (n_micro - 0.5)
    rough = np.clip(rough, 0.11, 0.88)
    metal = np.clip(0.78 - 0.25 * grime - 0.15 * rust + 0.12 * wear, 0.25, 0.92)

    save_rgb("T_PBR_DeckGrating_BC", base_col)
    save_rgb("T_PBR_DeckGrating_N", height_to_normal(height, strength=4.2))
    save_gray("T_PBR_DeckGrating_R", rough)
    save_gray("T_PBR_DeckGrating_M", metal)


def make_bulkhead_armor(sz: int = 1024) -> None:
    """Weathered riveted orbital hull plating with condensation drip streaks, seam bevels & metallic wear."""
    y, x = np.mgrid[0:sz, 0:sz].astype(np.float32) / sz
    n_macro = tileable_fbm(sz, sz, [(4, 0.45), (8, 0.35), (16, 0.20)], seed=201)
    n_micro = tileable_fbm(sz, sz, [(32, 0.5), (64, 0.3), (128, 0.2)], seed=202)
    # Vertical condensation & oil drip streaks (high-freq X, low-freq Y)
    streaks = tileable_fbm(sz, sz, [(4, 0.25), (12, 0.35), (48, 0.40)], seed=203)
    # Stretch streaks vertically by averaging horizontally narrow / vertically smooth
    drip_col = tileable_fbm(sz // 4, sz, [(8, 0.4), (24, 0.4), (64, 0.2)], seed=204)
    drip = np.repeat(drip_col, 4, axis=0)

    # 2x3 staggered heavy hull panels
    px = (x * 2.0) % 1.0
    py = (y * 3.0) % 1.0
    ed_x = np.minimum(px, 1.0 - px)
    ed_y = np.minimum(py, 1.0 - py)
    ed = np.minimum(ed_x, ed_y)
    panel_bevel = np.clip((ed - 0.008) / 0.016, 0.0, 1.0)

    # Recessed horizontal structural stiffener rib across middle of each panel
    rib = np.clip((0.045 - np.abs(py - 0.50)) / 0.015, 0.0, 1.0) * (ed_x > 0.05)

    # Rivet rows along panel borders
    rivets = np.zeros((sz, sz), dtype=np.float32)
    for ry in (0.045, 0.955):
        rx_rep = ((px * 8.0) % 1.0) - 0.5
        r = np.sqrt((rx_rep / 8.0) ** 2 + (py - ry) ** 2)
        rivets = np.maximum(rivets, np.clip((0.010 - r) / 0.003, 0.0, 1.0))

    # Brushed metal fine directional grain
    brushed = tileable_fbm(sz // 8, sz, [(16, 0.5), (64, 0.5)], seed=205)
    brushed = np.repeat(brushed, 8, axis=0)

    height = 0.60 * panel_bevel + 0.14 * rib + 0.22 * rivets + 0.05 * n_micro + 0.03 * brushed

    # Sleek industrial matte-satin brushed steel-teal hull plating (NO cloudy specular blotches!)
    seam_dark = (1.0 - panel_bevel) * 0.72
    subtle_var = (n_macro - 0.5) * 0.024 + (brushed - 0.5) * 0.014
    bc = np.zeros((sz, sz, 3), dtype=np.float32)
    bc[:, :, 0] = 0.120 + subtle_var - 0.052 * seam_dark
    bc[:, :, 1] = 0.150 + subtle_var - 0.064 * seam_dark
    bc[:, :, 2] = 0.164 + subtle_var - 0.068 * seam_dark
    # Very subtle warm rust trace strictly tucked inside panel seam grooves
    rust = np.clip(seam_dark * 0.85, 0.0, 1.0) * (n_micro > 0.52)
    bc[:, :, 0] += rust * 0.045
    bc[:, :, 1] += rust * 0.018
    bc = np.clip(bc, 0.025, 0.36)

    # Smooth matte-satin metallic roughness (0.44 - 0.72) — eliminates noisy white blotch highlights!
    rough = 0.58 - 0.08 * (n_macro - 0.5) - 0.06 * (brushed - 0.5) + 0.14 * seam_dark - 0.08 * rivets + 0.04 * (n_micro - 0.5)
    rough = np.clip(rough, 0.42, 0.78)
    metal = np.clip(0.56 + 0.22 * rivets + 0.08 * brushed - 0.18 * rust, 0.28, 0.86)

    save_rgb("T_PBR_BulkheadArmor_BC", bc)
    save_rgb("T_PBR_BulkheadArmor_N", height_to_normal(height, strength=3.8))
    save_gray("T_PBR_BulkheadArmor_R", rough)
    save_gray("T_PBR_BulkheadArmor_M", metal)


def make_console_alloy(sz: int = 1024) -> None:
    """Dark bead-blasted aerospace instrument console metal with edge wear & micro-pebble grain."""
    y, x = np.mgrid[0:sz, 0:sz].astype(np.float32) / sz
    n_macro = tileable_fbm(sz, sz, [(4, 0.5), (12, 0.3), (24, 0.2)], seed=301)
    n_pebble = tileable_fbm(sz, sz, [(64, 0.5), (128, 0.5)], seed=302)
    px = (x * 4.0) % 1.0
    py = (y * 4.0) % 1.0
    ed = np.minimum(np.minimum(px, 1.0 - px), np.minimum(py, 1.0 - py))
    seam = np.clip((ed - 0.008) / 0.012, 0.0, 1.0)
    edge_wear = np.clip((0.035 - np.abs(ed - 0.022)) / 0.018, 0.0, 1.0) * (n_macro > 0.42)

    height = 0.50 * seam + 0.08 * n_pebble
    bc = np.zeros((sz, sz, 3), dtype=np.float32)
    bc[:, :, 0] = 0.12 + 0.04 * n_macro + 0.12 * edge_wear - 0.06 * (1.0 - seam)
    bc[:, :, 1] = 0.15 + 0.045 * n_macro + 0.13 * edge_wear - 0.07 * (1.0 - seam)
    bc[:, :, 2] = 0.165 + 0.048 * n_macro + 0.13 * edge_wear - 0.07 * (1.0 - seam)
    rough = np.clip(0.46 - 0.22 * edge_wear + 0.14 * (n_macro - 0.5) + 0.06 * (n_pebble - 0.5), 0.18, 0.78)
    metal = np.clip(0.72 + 0.22 * edge_wear - 0.15 * (1.0 - seam), 0.40, 0.95)

    save_rgb("T_PBR_ConsoleAlloy_BC", np.clip(bc, 0.02, 0.52))
    save_rgb("T_PBR_ConsoleAlloy_N", height_to_normal(height, strength=3.0))
    save_gray("T_PBR_ConsoleAlloy_R", rough)
    save_gray("T_PBR_ConsoleAlloy_M", metal)


def make_pipe_thermal(sz: int = 512) -> None:
    """Corrugated orbital thermal-wrapped coolant conduit with clamp bands."""
    y, x = np.mgrid[0:sz, 0:sz].astype(np.float32) / sz
    n_micro = tileable_fbm(sz, sz, [(16, 0.5), (48, 0.5)], seed=401)
    ribs = 0.5 + 0.5 * np.sin(y * 2.0 * np.pi * 24.0)
    clamp = np.clip((0.035 - np.abs(((y * 2.0) % 1.0) - 0.5)) / 0.01, 0.0, 1.0)
    height = 0.25 * ribs + 0.35 * clamp + 0.08 * n_micro

    bc = np.zeros((sz, sz, 3), dtype=np.float32)
    bc[:, :, 0] = 0.18 + 0.10 * clamp + 0.04 * ribs - 0.04 * (1.0 - n_micro)
    bc[:, :, 1] = 0.21 + 0.11 * clamp + 0.04 * ribs - 0.04 * (1.0 - n_micro)
    bc[:, :, 2] = 0.22 + 0.12 * clamp + 0.04 * ribs - 0.04 * (1.0 - n_micro)
    rough = np.clip(0.42 - 0.18 * clamp + 0.16 * (1.0 - ribs) + 0.08 * (n_micro - 0.5), 0.18, 0.75)
    metal = np.clip(0.74 + 0.18 * clamp, 0.5, 0.94)

    save_rgb("T_PBR_PipeThermal_BC", np.clip(bc, 0.04, 0.55))
    save_rgb("T_PBR_PipeThermal_N", height_to_normal(height, strength=3.5))
    save_gray("T_PBR_PipeThermal_R", rough)
    save_gray("T_PBR_PipeThermal_M", metal)


def make_nursery_warm(sz: int = 1024) -> None:
    """Warm timber planks + woven acoustic wall panels for Seventh Nursery (emotional sanctuary contrast)."""
    y, x = np.mgrid[0:sz, 0:sz].astype(np.float32) / sz
    # Timber planks
    plank_id = np.floor(y * 8.0)
    px = (x * 2.0 + plank_id * 0.37) % 1.0
    py = (y * 8.0) % 1.0
    seam = np.clip((np.minimum(np.minimum(py, 1.0 - py) * 3.0, np.minimum(px, 1.0 - px)) - 0.015) / 0.015, 0.0, 1.0)
    grain_base = tileable_fbm(sz, sz // 4, [(8, 0.4), (24, 0.4), (64, 0.2)], seed=501)
    grain = np.repeat(grain_base, 4, axis=1)
    rings = 0.5 + 0.5 * np.sin((y * 40.0 + grain * 6.0) * np.pi)
    shade = 0.85 + 0.15 * np.sin(plank_id * 2.7)
    w_bc = np.zeros((sz, sz, 3), dtype=np.float32)
    w_bc[:, :, 0] = (0.28 + 0.10 * rings) * shade * (0.45 + 0.55 * seam)
    w_bc[:, :, 1] = (0.21 + 0.08 * rings) * shade * (0.45 + 0.55 * seam)
    w_bc[:, :, 2] = (0.14 + 0.05 * rings) * shade * (0.45 + 0.55 * seam)
    w_h = 0.5 * seam + 0.07 * rings
    w_r = np.clip(0.64 - 0.14 * rings + 0.16 * (1.0 - seam), 0.36, 0.86)
    save_rgb("T_PBR_NurseryWood_BC", np.clip(w_bc, 0.04, 0.58))
    save_rgb("T_PBR_NurseryWood_N", height_to_normal(w_h, strength=2.6))
    save_gray("T_PBR_NurseryWood_R", w_r)

    # Soft acoustic linen wall panels
    n_f = tileable_fbm(sz, sz, [(6, 0.4), (16, 0.35), (64, 0.25)], seed=502)
    weave = 0.5 + 0.25 * np.sin(x * 2 * np.pi * 160) + 0.25 * np.sin(y * 2 * np.pi * 160)
    fx = (x * 4.0) % 1.0
    fy = (y * 2.0) % 1.0
    fseam = np.clip((np.minimum(np.minimum(fx, 1 - fx), np.minimum(fy, 1 - fy)) - 0.008) / 0.016, 0.0, 1.0)
    f_bc = np.zeros((sz, sz, 3), dtype=np.float32)
    f_bc[:, :, 0] = (0.27 + 0.05 * n_f + 0.015 * weave) * (0.68 + 0.32 * fseam)
    f_bc[:, :, 1] = (0.255 + 0.045 * n_f + 0.015 * weave) * (0.68 + 0.32 * fseam)
    f_bc[:, :, 2] = (0.225 + 0.04 * n_f + 0.015 * weave) * (0.68 + 0.32 * fseam)
    save_rgb("T_PBR_NurseryFabric_BC", np.clip(f_bc, 0.05, 0.45))
    save_rgb("T_PBR_NurseryFabric_N", height_to_normal(0.45 * fseam + 0.06 * weave, strength=2.0))
    save_gray("T_PBR_NurseryFabric_R", np.clip(0.84 + 0.08 * (n_f - 0.5), 0.72, 0.95))


def make_hazard_stripe(sz: int = 512) -> None:
    """Chipped, weathered industrial amber-and-charcoal safety striping."""
    y, x = np.mgrid[0:sz, 0:sz].astype(np.float32) / sz
    n = tileable_fbm(sz, sz, [(8, 0.4), (24, 0.35), (64, 0.25)], seed=601)
    stripe = (((x + y) * 6.0) % 1.0 < 0.48).astype(np.float32)
    chip = (n < 0.26).astype(np.float32)
    bc = np.zeros((sz, sz, 3), dtype=np.float32)
    # Amber yellow vs charcoal vs chipped steel
    bc[:, :, 0] = np.where(chip > 0.5, 0.24, np.where(stripe > 0.5, 0.76, 0.065)) * (0.82 + 0.22 * n)
    bc[:, :, 1] = np.where(chip > 0.5, 0.26, np.where(stripe > 0.5, 0.48, 0.075)) * (0.82 + 0.22 * n)
    bc[:, :, 2] = np.where(chip > 0.5, 0.28, np.where(stripe > 0.5, 0.08, 0.082)) * (0.82 + 0.22 * n)
    h = 0.4 * (1.0 - chip) + 0.1 * n
    rough = np.clip(0.55 - 0.25 * chip + 0.14 * (n - 0.5), 0.24, 0.82)
    save_rgb("T_PBR_HazardStripe_BC", np.clip(bc, 0.02, 0.90))
    save_rgb("T_PBR_HazardStripe_N", height_to_normal(h, strength=2.8))
    save_gray("T_PBR_HazardStripe_R", rough)


def make_orbital_earth_sky_4k() -> None:
    """4096x2048 Equirectangular IMAX Orbital Dawn Earth Horizon matching intro_s01.jpg!
    Matches SM_OrbitalSky UV: u=[0..1] -> lon=[-pi..+pi], v=[0..1] (y=H->0) -> lat=[-pi/2..+pi/2].
    """
    W, H = 4096, 2048
    # Note: image row y=0 is top (lat = +90 deg zenith), y=H-1 is bottom (lat = -90 deg nadir)
    lat = np.linspace(np.pi / 2.0, -np.pi / 2.0, H, dtype=np.float32)[:, None]
    lon = np.linspace(-np.pi, np.pi, W, endpoint=False, dtype=np.float32)[None, :]

    # Slightly tilted Earth horizon curving gracefully around the lower hemisphere (-4 deg to +8 deg across sky!)
    horizon_lat = np.deg2rad(-2.0) + np.deg2rad(11.0) * np.sin(lon + 0.55)
    d_lat = lat - horizon_lat  # < 0 is Earth surface, > 0 is Space

    # 1. Deep space vacuum + crisp realistic starfield + subtle Milky Way
    img = np.zeros((H, W, 3), dtype=np.float32)
    img[:, :, 0] = 0.004
    img[:, :, 1] = 0.007
    img[:, :, 2] = 0.013

    # Subtle Milky Way diagonal nebula band in upper hemisphere
    mw_n = tileable_fbm(H // 4, W // 4, [(4, 0.45), (8, 0.35), (20, 0.20)], seed=701)
    mw_n = np.array(Image.fromarray((mw_n * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), dtype=np.float32) / 255.0
    mw_band = np.exp(-((lat - (0.35 + 0.45 * np.sin(lon - 0.4))) / 0.22) ** 2) * mw_n
    img[:, :, 0] += mw_band * 0.025
    img[:, :, 1] += mw_band * 0.036
    img[:, :, 2] += mw_band * 0.058

    # Crisp multi-magnitude stars
    rng = np.random.default_rng(707)
    n_stars = 6500
    sy = rng.integers(0, int(H * 0.62), size=n_stars)
    sx = rng.integers(0, W, size=n_stars)
    sb = (rng.random(n_stars) ** 4.2) * 1.15 + 0.12
    stint = rng.uniform(0.0, 1.0, size=n_stars)
    for idx in range(n_stars):
        y0, x0, b = int(sy[idx]), int(sx[idx]), float(sb[idx])
        cr = b * (1.0 if stint[idx] > 0.3 else 0.78)
        cg = b * 0.94
        cb = b * (0.82 if stint[idx] > 0.7 else 1.0)
        img[y0, x0, 0] = min(1.0, img[y0, x0, 0] + cr)
        img[y0, x0, 1] = min(1.0, img[y0, x0, 1] + cg)
        img[y0, x0, 2] = min(1.0, img[y0, x0, 2] + cb)
        if b > 0.65 and 1 <= y0 < H - 1 and 1 <= x0 < W - 1:
            for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                img[y0 + dy, x0 + dx, 0] = min(1.0, img[y0 + dy, x0 + dx, 0] + cr * 0.38)
                img[y0 + dy, x0 + dx, 1] = min(1.0, img[y0 + dy, x0 + dx, 1] + cg * 0.38)
                img[y0 + dy, x0 + dx, 2] = min(1.0, img[y0 + dy, x0 + dx, 2] + cb * 0.38)

    # 2. Earth Ocean + Swirling East China Sea Typhoon Clouds + Orbital Dawn Sunlight
    c_low = tileable_fbm(H // 2, W // 2, [(6, 0.40), (14, 0.28), (32, 0.18), (64, 0.10), (128, 0.04)], seed=702)
    c_swirl = tileable_fbm(H // 2, W // 2, [(12, 0.45), (28, 0.35), (72, 0.20)], seed=703)
    clouds_small = np.clip((c_low * 0.65 + c_swirl * 0.35 - 0.43) * 2.5, 0.0, 1.0) ** 1.35
    clouds = np.array(Image.fromarray((clouds_small * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), dtype=np.float32) / 255.0

    # Day/Night orbital terminator illumination (sun glowing along East-South horizon lon ~ -1.1)
    sun_lon = -1.15
    sun_dot = np.cos(lon - sun_lon)
    day_light = np.clip((sun_dot + 0.34) / 0.86, 0.05, 1.0)
    dawn_warmth = np.exp(-((sun_dot + 0.10) / 0.30) ** 2)

    # Deep sapphire ocean -> brighter turquoise near limb
    limb_prox = np.exp(-np.maximum(0.0, -d_lat) / 0.22)
    earth_r = (0.022 + 0.075 * limb_prox + 0.82 * clouds) * day_light + 0.24 * dawn_warmth * (0.3 + 0.7 * clouds)
    earth_g = (0.110 + 0.25 * limb_prox + 0.84 * clouds) * day_light + 0.15 * dawn_warmth * (0.3 + 0.7 * clouds)
    earth_b = (0.280 + 0.48 * limb_prox + 0.88 * clouds) * day_light + 0.07 * dawn_warmth

    # Delicate glittering pinprick coastal city clusters on the night hemisphere (NO chunky blobs!)
    city_layer = np.zeros((H, W), dtype=np.float32)
    night_rng = np.random.default_rng(808)
    for _ in range(18):
        # 18 coastal harbor metropolitan clusters on night side (lon around +1.2..+2.8 and -3.0..-2.2)
        c_lon = night_rng.uniform(0.65, 3.05)
        if night_rng.random() < 0.25:
            c_lon = -c_lon
        c_u = int(((c_lon / (2.0 * np.pi)) + 0.5) * W) % W
        h_lat = float(np.deg2rad(-2.0) + np.deg2rad(11.0) * np.sin(c_lon + 0.55))
        c_lat = h_lat - night_rng.uniform(0.08, 0.65)
        c_v = int((0.5 - c_lat / np.pi) * H)
        n_pts = int(night_rng.integers(35, 110))
        dx = night_rng.normal(0, 26, size=n_pts).astype(np.int32)
        dy = night_rng.normal(0, 14, size=n_pts).astype(np.int32)
        br = (night_rng.random(n_pts) ** 2.4) * 0.95 + 0.15
        for px, py, b in zip(dx, dy, br):
            xx = (c_u + int(px)) % W
            yy = int(np.clip(c_v + int(py), int(H * 0.50), H - 2))
            city_layer[yy, xx] = min(1.0, city_layer[yy, xx] + float(b))
            if b > 0.45 and xx > 0 and xx < W - 1:
                city_layer[yy, xx - 1] = min(1.0, city_layer[yy, xx - 1] + float(b) * 0.35)
                city_layer[yy, xx + 1] = min(1.0, city_layer[yy, xx + 1] + float(b) * 0.35)
                city_layer[yy - 1, xx] = min(1.0, city_layer[yy - 1, xx] + float(b) * 0.35)
                city_layer[yy + 1, xx] = min(1.0, city_layer[yy + 1, xx] + float(b) * 0.35)
    night_mask = np.clip((-sun_dot - 0.08) / 0.32, 0.0, 1.0) * (1.0 - clouds * 0.65)
    city_glow = night_mask * city_layer
    earth_r += city_glow * 1.15
    earth_g += city_glow * 0.78
    earth_b += city_glow * 0.28

    # Smooth Earth surface mask (d_lat < 0)
    earth_mask = np.clip(-d_lat / 0.018, 0.0, 1.0)
    img[:, :, 0] = img[:, :, 0] * (1.0 - earth_mask) + earth_r * earth_mask
    img[:, :, 1] = img[:, :, 1] * (1.0 - earth_mask) + earth_g * earth_mask
    img[:, :, 2] = img[:, :, 2] * (1.0 - earth_mask) + earth_b * earth_mask

    # 3. Blazing Electric-Blue Rayleigh Atmosphere Arc along the horizon!
    atmo_outer = np.exp(-((d_lat - 0.008) / 0.048) ** 2) * (0.35 + 0.65 * day_light)
    atmo_core = np.exp(-((d_lat - 0.002) / 0.014) ** 2) * (0.45 + 0.55 * day_light)
    img[:, :, 0] += 0.14 * atmo_outer + 0.42 * atmo_core + 0.28 * dawn_warmth * atmo_core
    img[:, :, 1] += 0.48 * atmo_outer + 0.78 * atmo_core + 0.14 * dawn_warmth * atmo_core
    img[:, :, 2] += 0.96 * atmo_outer + 1.05 * atmo_core

    # 4. Dramatic Orbital Sunrise Solar Flare Corona peeking right at the horizon limb!
    sun_lat = np.deg2rad(-2.0) + np.deg2rad(11.0) * np.sin(sun_lon + 0.55) + 0.025
    ang_lon = np.arctan2(np.sin(lon - sun_lon), np.cos(lon - sun_lon))
    sun_dist = np.sqrt(ang_lon ** 2 + (lat - sun_lat) ** 2)
    sun_core = np.exp(-(sun_dist / 0.042) ** 2)
    sun_halo = np.exp(-(sun_dist / 0.24) ** 2) * 0.45
    # Horizontal anamorphic lens streak
    anamorphic = np.exp(-(ang_lon / 0.55) ** 2) * np.exp(-((lat - sun_lat) / 0.016) ** 2) * 0.55
    img[:, :, 0] += sun_core * 1.2 + sun_halo * 0.85 + anamorphic * 0.65
    img[:, :, 1] += sun_core * 1.1 + sun_halo * 0.72 + anamorphic * 0.78
    img[:, :, 2] += sun_core * 0.95 + sun_halo * 0.58 + anamorphic * 0.95

    save_rgb("T_Sky_OrbitalEarth4K", np.clip(img, 0.0, 1.0))


def main() -> None:
    print("=== Generating 2K/1K Industrial PBR Suite + 4K Orbital Earth Skybox ===")
    make_deck_grating(1024)
    make_bulkhead_armor(1024)
    make_console_alloy(1024)
    make_pipe_thermal(512)
    make_nursery_warm(1024)
    make_hazard_stripe(512)
    make_orbital_earth_sky_4k()
    print("ALL CINEMA PBR TEXTURES GENERATED:", OUT)


if __name__ == "__main__":
    main()
