"""Generate an authentic hand-drawn dusty chalk-on-slate mural for Seventh Nursery
(RawAssets/V234/Textures/T_V234_WhaleMural.png, 2048x1152) replacing flat vector clipart.

Run via: /Users/luolingrui/.local/bin/uv run --with pillow --with numpy python3 Scripts/generate_v234_chalk_whale_mural.py
"""
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "RawAssets/V234/Textures"
OUT.mkdir(parents=True, exist_ok=True)

W, H = 2048, 1152
rng = np.random.default_rng(202607)


def find_cjk_font(size):
    candidates = [
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/Library/Fonts/Songti.ttc",
    ]
    for p in candidates:
        if Path(p).is_file():
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def make_fbm_noise(w, h, scales=(64, 16, 4)):
    acc = np.zeros((h, w), dtype=np.float32)
    weight = 0.0
    for idx, s in enumerate(scales):
        gw, gh = max(2, w // s), max(2, h // s)
        n = rng.random((gh, gw), dtype=np.float32)
        im = Image.fromarray((n * 255).astype(np.uint8), mode="L").resize((w, h), Image.Resampling.BILINEAR)
        wgt = 0.55 ** idx
        acc += (np.asarray(im, dtype=np.float32) / 255.0) * wgt
        weight += wgt
    return acc / max(weight, 1e-6)


def cubic_bezier(p0, p1, p2, p3, steps=48):
    pts = []
    for i in range(steps + 1):
        t = i / float(steps)
        mt = 1.0 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def draw_chalk_polyline(draw, pts, color, width=8, passes=3, jitter=3.2):
    for p in range(passes):
        jpts = []
        for x, y in pts:
            jx = x + float(rng.normal(0.0, jitter))
            jy = y + float(rng.normal(0.0, jitter))
            jpts.append((jx, jy))
        alpha = int(color[3] * (0.72 if p == 0 else 0.48))
        w_cur = max(2, int(width * (1.0 if p == 0 else 0.65)))
        draw.line(jpts, fill=(color[0], color[1], color[2], alpha), width=w_cur, joint="curve")


def draw_chalk_circle(draw, cx, cy, r, color, width=7, segs=36):
    pts = []
    for i in range(segs + 1):
        a = (i / float(segs)) * 2.0 * math.pi
        rr = r + float(rng.normal(0.0, 1.8))
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    draw_chalk_polyline(draw, pts, color, width=width, passes=3, jitter=1.8)


def main():
    # 1. Realistic dusty dark green-slate chalkboard base with cloth-wipe smudges & border vignette
    macro = make_fbm_noise(W, H, scales=(256, 96, 28))
    tooth = make_fbm_noise(W, H, scales=(8, 3, 1))
    # Horizontal damp-cloth wipe streaks across slate
    wipe_row = make_fbm_noise(W, H // 6, scales=(128, 32))
    wipe = np.asarray(
        Image.fromarray((wipe_row * 255).astype(np.uint8), mode="L").resize((W, H), Image.Resampling.BILINEAR),
        dtype=np.float32,
    ) / 255.0

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx / W - 0.5) * 2.0
    ny = (yy / H - 0.5) * 2.0
    vig = np.clip(1.0 - 0.38 * (nx**2 * 0.7 + ny**2 * 0.9), 0.45, 1.0)

    # Dusty chalk haze concentrated near center where children drew & erased
    haze = np.clip((macro * 0.55 + wipe * 0.45 - 0.32) * 1.4, 0.0, 1.0) * vig
    base_r = (20.0 + 24.0 * haze + 10.0 * tooth) * vig
    base_g = (27.0 + 28.0 * haze + 11.0 * tooth) * vig
    base_b = (28.0 + 27.0 * haze + 11.0 * tooth) * vig
    board = np.stack([base_r, base_g, base_b], axis=-1).clip(0, 255).astype(np.uint8)
    canvas = Image.fromarray(board, mode="RGB").convert("RGBA")

    # 2. Paint all chalk elements onto an RGBA overlay, then erode by chalkboard tooth texture!
    chalk = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(chalk)

    # Subtle hand-sketched starry sky doodles & tiny waves
    stars = [
        (165, 155, 12), (315, 108, 10), (525, 172, 14), (755, 118, 11), (985, 148, 14),
        (1195, 105, 10), (1385, 170, 12), (255, 295, 9), (1410, 295, 11), (435, 248, 8),
        (865, 205, 9), (1095, 228, 10), (635, 128, 8), (1285, 218, 10),
    ]
    for sx, sy, sr in stars:
        col = (232, 214, 156, 175)
        draw_chalk_polyline(d, [(sx - sr, sy), (sx + sr, sy)], col, width=4, passes=2, jitter=1.4)
        draw_chalk_polyline(d, [(sx, sy - sr), (sx, sy + sr)], col, width=4, passes=2, jitter=1.4)
        draw_chalk_polyline(d, [(sx - sr * 0.6, sy - sr * 0.6), (sx + sr * 0.6, sy + sr * 0.6)], col, width=3, passes=1, jitter=1.2)

    # Gentle chalk water wave arcs below the whale
    for wy, wx0, wx1 in [(855, 170, 620), (875, 580, 1120), (850, 1020, 1420)]:
        wpts = [(wx0 + (wx1 - wx0) * (i / 28.0), wy + math.sin(i * 0.85) * 14.0) for i in range(29)]
        draw_chalk_polyline(d, wpts, (148, 196, 208, 140), width=5, passes=2, jitter=2.2)

    # 3. Hand-drawn White Whale silhouette (sketchy multi-pass chalk fill + hatched shading + outline!)
    whale_outline = (
        cubic_bezier((215, 655), (185, 405), (425, 305), (685, 315), 40)
        + cubic_bezier((685, 315), (960, 325), (1120, 455), (1210, 580), 36)
        + cubic_bezier((1210, 580), (1290, 560), (1355, 465), (1415, 435), 24)
        + cubic_bezier((1415, 435), (1408, 530), (1370, 585), (1345, 615), 20)
        + cubic_bezier((1345, 615), (1390, 660), (1440, 700), (1440, 738), 20)
        + cubic_bezier((1440, 738), (1348, 742), (1265, 705), (1190, 680), 24)
        + cubic_bezier((1190, 680), (1050, 785), (840, 838), (650, 828), 36)
        + cubic_bezier((650, 828), (415, 818), (240, 758), (215, 655), 32)
    )

    # Create mask of whale interior to apply sketchy diagonal chalk cross-hatching (NOT solid paint!)
    whale_mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(whale_mask).polygon(whale_outline, fill=255)
    whale_mask_arr = np.asarray(whale_mask, dtype=np.float32) / 255.0

    # Organic hand-rubbed chalk interior (blotchy chalk smudges + gentle irregular tooth, zero regular stripes!)
    rub_cloud = make_fbm_noise(W, H, scales=(96, 36, 12))
    diag_subtle = np.sin((xx * 0.09 + yy * 0.13) + macro * 11.0 + rub_cloud * 5.0) * 0.5 + 0.5
    chalk_fill_alpha = whale_mask_arr * (0.24 + 0.36 * rub_cloud * (0.55 + 0.45 * tooth) + 0.10 * diag_subtle)
    # Brighter near edges (children trace edges heavier!)
    whale_edge = np.asarray(whale_mask.filter(ImageFilter.GaussianBlur(radius=24)), dtype=np.float32) / 255.0
    rim_boost = np.clip((whale_mask_arr - whale_edge) * 2.4, 0.0, 0.42)
    chalk_fill_alpha = np.clip(chalk_fill_alpha + rim_boost, 0.0, 0.76)

    fill_rgba = np.zeros((H, W, 4), dtype=np.uint8)
    fill_rgba[..., 0] = 228
    fill_rgba[..., 1] = 226
    fill_rgba[..., 2] = 216
    fill_rgba[..., 3] = (chalk_fill_alpha * 255).astype(np.uint8)
    chalk = Image.alpha_composite(chalk, Image.fromarray(fill_rgba, mode="RGBA"))
    d = ImageDraw.Draw(chalk)

    # Sketchy multi-stroke white chalk outline around whale
    draw_chalk_polyline(d, whale_outline, (238, 236, 226, 225), width=11, passes=3, jitter=3.4)

    # Whale gentle eye & smiling mouth (chalk sketched)
    draw_chalk_circle(d, 332, 558, 16, (44, 58, 66, 220), width=6, segs=20)
    d.ellipse([322, 548, 342, 568], fill=(38, 50, 58, 210))
    smile = cubic_bezier((216, 666), (275, 702), (335, 708), (392, 676), 24)
    draw_chalk_polyline(d, smile, (62, 86, 98, 215), width=6, passes=2, jitter=1.8)

    # Soft chalk room box inside whale's belly + 6 dusty pastel crayon portholes with kids!
    room_pts = [(426, 474), (1062, 474), (1062, 712), (426, 712), (426, 474)]
    draw_chalk_polyline(d, room_pts, (186, 198, 202, 115), width=4, passes=2, jitter=2.4)

    porthole_colors = [
        (218, 114, 102, 220),
        (228, 178, 92, 220),
        (114, 188, 146, 220),
        (108, 174, 214, 220),
        (168, 142, 206, 220),
        (222, 138, 172, 220),
    ]
    for idx, col in enumerate(porthole_colors):
        px = 474 + idx * 96
        py = 566
        # Warm dusty pastel fill inside porthole
        d.ellipse([px - 29, py - 29, px + 29, py + 29], fill=(236, 222, 182, 165))
        draw_chalk_circle(d, px, py, 32, col, width=8, segs=28)
        # Cute hand-drawn child face & shoulders inside porthole
        draw_chalk_circle(d, px, py - 5, 10, (54, 62, 68, 210), width=4, segs=16)
        draw_chalk_polyline(d, [(px, py + 6), (px, py + 22)], (54, 62, 68, 205), width=4, passes=2, jitter=1.0)
        draw_chalk_polyline(d, [(px - 10, py + 14), (px + 10, py + 12)], (54, 62, 68, 195), width=3, passes=1, jitter=1.0)

    # 4. Chalk caption & Right Height-Tally Board ("门边身高刻度 · 满三年")
    f_cap = find_cjk_font(36)
    f_hdr = find_cjk_font(36)
    f_kid = find_cjk_font(34)
    f_note = find_cjk_font(26)

    d.text((162, 916), "“鲸的肚子里是带窗的房间 · 宿舍工具柜底下，会呼吸的白鲸”",
           font=f_cap, fill=(226, 220, 194, 215))

    # Hand-sketched chalk divider & border on right panel
    draw_chalk_polyline(d, [(1516, 86), (1992, 86), (1992, 1066), (1516, 1066), (1516, 86)],
                        (164, 178, 182, 130), width=4, passes=2, jitter=2.2)
    d.text((1556, 118), "门边身高刻度 · 满三年", font=f_hdr, fill=(232, 202, 132, 220))

    kids = [
        ("小穗", 230, porthole_colors[0]),
        ("小南", 345, porthole_colors[1]),
        ("晏晏", 460, porthole_colors[2]),
        ("豆子", 575, porthole_colors[3]),
        ("虾米", 690, porthole_colors[4]),
        ("阿照", 805, porthole_colors[5]),
    ]
    for kname, ky, kcol in kids:
        draw_chalk_polyline(d, [(1560, ky + 38), (1940, ky + 38)], kcol, width=5, passes=2, jitter=2.0)
        for yr in range(3):
            tx = 1720 + yr * 72
            draw_chalk_polyline(d, [(tx, ky + 16), (tx, ky + 58)], kcol, width=5, passes=2, jitter=1.6)
        d.text((1560, ky - 8), kname, font=f_kid, fill=kcol)

    d.text((1554, 960), "梁秋记：六把小椅子都长高了一截", font=f_note, fill=(208, 208, 198, 205))

    # 5. Apply authentic chalkboard tooth grain erosion across the entire chalk layer + subtle chalk dust halo!
    chalk_halo = chalk.filter(ImageFilter.GaussianBlur(radius=4.0))
    halo_arr = np.asarray(chalk_halo, dtype=np.float32)
    halo_arr[..., 3] *= 0.24
    chalk_arr = np.asarray(chalk, dtype=np.float32)
    # Tooth modulates alpha so chalk sits organically on slate grain peaks!
    tooth_mask = np.clip(0.42 + 0.78 * tooth * (0.75 + 0.25 * macro), 0.22, 1.0)
    chalk_arr[..., 3] *= tooth_mask

    out_im = Image.alpha_composite(canvas, Image.fromarray(halo_arr.clip(0, 255).astype(np.uint8), mode="RGBA"))
    out_im = Image.alpha_composite(out_im, Image.fromarray(chalk_arr.clip(0, 255).astype(np.uint8), mode="RGBA"))

    out_path = OUT / "T_V234_WhaleMural.png"
    out_im.convert("RGB").save(out_path, optimize=True)
    print(f"Generated {out_path} ({out_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
