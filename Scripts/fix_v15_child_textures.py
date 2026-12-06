"""Polish the 6 v1.5 child Head & Body textures cleanly directly from Rescue crew.blend packed images."""
from pathlib import Path
import math
from pathlib import Path
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
TEX_DIR = ROOT / "RawAssets/M3/Characters_V15/Textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)

SPECS = [
    {"id": "Kid01_XiaoSui", "model": "Female_Child_01", "layout": "girl",
     "top_rgb": (0.86, 0.64, 0.24), "sleeve_rgb": (0.90, 0.86, 0.78), "pants_tint": (0.90, 0.96, 1.05),
     "shoe_accent": (0.72, 0.28, 0.24), "scrunchie_rgb": (0.82, 0.28, 0.24), "stripes": False, "keep_graphic": False},
    {"id": "Kid02_XiaoNan", "model": "Male_Child_01", "layout": "boy",
     "top_rgb": (0.28, 0.56, 0.78), "sleeve_rgb": (0.26, 0.53, 0.75), "pants_tint": (0.68, 0.76, 0.88),
     "shoe_accent": (0.22, 0.44, 0.66), "scrunchie_rgb": None, "stripes": False, "keep_graphic": True},
    {"id": "Kid03_YanYan", "model": "Female_Child_01", "layout": "girl",
     "top_rgb": (0.82, 0.40, 0.38), "sleeve_rgb": (0.93, 0.89, 0.85), "pants_tint": (0.50, 0.54, 0.62),
     "shoe_accent": (0.78, 0.44, 0.42), "scrunchie_rgb": (0.90, 0.76, 0.34), "stripes": False, "keep_graphic": False},
    {"id": "Kid04_DouZi", "model": "Male_Child_01", "layout": "boy",
     "top_rgb": (0.34, 0.56, 0.42), "sleeve_rgb": (0.32, 0.53, 0.40), "pants_tint": (0.96, 0.86, 0.68),
     "shoe_accent": (0.30, 0.48, 0.36), "scrunchie_rgb": None, "stripes": False, "keep_graphic": False},
    {"id": "Kid05_XiaMi", "model": "Female_Child_01", "layout": "girl",
     "top_rgb": (0.82, 0.48, 0.28), "sleeve_rgb": (0.88, 0.84, 0.80), "pants_tint": (0.76, 0.84, 0.94),
     "shoe_accent": (0.28, 0.58, 0.56), "scrunchie_rgb": (0.28, 0.64, 0.60), "stripes": False, "keep_graphic": False},
    {"id": "Kid06_AZhao", "model": "Male_Child_01", "layout": "boy",
     "top_rgb": (0.88, 0.84, 0.74), "sleeve_rgb": (0.88, 0.84, 0.74), "pants_tint": (0.78, 0.64, 0.48),
     "shoe_accent": (0.22, 0.30, 0.46), "scrunchie_rgb": None, "stripes": True, "keep_graphic": False},
]


def load_img(name):
    im = bpy.data.images[name]
    w, h = im.size[0], im.size[1]
    arr = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(arr)
    return arr.reshape((h, w, 4))[::-1].copy()


def save_img(rgba, out_path):
    h, w, _ = rgba.shape
    flipped = np.clip(rgba[::-1], 0.0, 1.0).astype(np.float32)
    tmp = bpy.data.images.new(out_path.stem + "_t", width=w, height=h, alpha=True, float_buffer=False)
    tmp.colorspace_settings.name = "sRGB"
    tmp.pixels.foreach_set(flipped.ravel())
    tmp.filepath_raw = str(out_path)
    tmp.file_format = "PNG"
    tmp.save()
    bpy.data.images.remove(tmp)


def box_blur(mask, radius=8, passes=2):
    out = mask.astype(np.float32)
    k = 2 * radius + 1
    for _ in range(passes):
        p = np.pad(out, ((0, 0), (radius, radius)), mode="edge")
        cs = np.cumsum(np.pad(p, ((0, 0), (1, 0))), axis=1)
        out = (cs[:, k:] - cs[:, :-k]) / float(k)
        p = np.pad(out, ((radius, radius), (0, 0)), mode="edge")
        cs = np.cumsum(np.pad(p, ((1, 0), (0, 0))), axis=0)
        out = (cs[k:, :] - cs[:-k, :]) / float(k)
    return np.clip(out, 0.0, 1.0)


def fix_head(rgba, spec):
    out = rgba.copy()
    h, w, _ = out.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = xx / w, yy / h
    r, g, b = out[:, :, 0], out[:, :, 1], out[:, :, 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * b

    # Deep dark-brown iris
    iris_d = np.hypot((u - 0.262) * w, (v - 0.932) * h)
    iris_ring = np.clip(1.0 - (iris_d - 0.022 * w) / (0.008 * w), 0.0, 1.0)
    iris_w = iris_ring * np.clip((0.72 - luma) / 0.16, 0.0, 1.0) * (iris_d > 0.005 * w)
    t_iris = np.stack([np.clip(luma * 0.36 + 0.025, 0.015, 0.24),
                       np.clip(luma * 0.22 + 0.016, 0.010, 0.15),
                       np.clip(luma * 0.14 + 0.012, 0.008, 0.10)], axis=-1)
    out[:, :, :3] = out[:, :, :3] * (1.0 - iris_w[:, :, None]) + t_iris * iris_w[:, :, None]

    if spec["layout"] == "girl":
        # Remove the 2 small grey shadow dots below cheeks cleanly
        for cu, cv in ((0.300, 0.424), (0.700, 0.424)):
            d = np.hypot(u - cu, v - cv)
            ring = (d > 0.024) & (d < 0.045)
            if np.any(ring):
                fill_col = np.median(out[ring, :3], axis=0)
                w_dot = np.clip(1.0 - (d - 0.010) / 0.022, 0.0, 1.0)
                out[:, :, :3] = out[:, :, :3] * (1.0 - w_dot[:, :, None]) + fill_col[None, None, :] * w_dot[:, :, None]

        r, g, b = out[:, :, 0], out[:, :, 1], out[:, :, 2]
        luma = 0.299 * r + 0.587 * g + 0.114 * b

        # Generous face/ear/neck protection matching original clean hairline + subtle asymmetric left-bangs mask!
        face_r = np.hypot((u - 0.505) / 0.205, (v - 0.355) / 0.180)
        ear_l = np.hypot((u - 0.240) / 0.058, (v - 0.390) / 0.085)
        ear_r = np.hypot((u - 0.760) / 0.058, (v - 0.390) / 0.085)
        neck = (v > 0.425) & (v < 0.70) & (u > 0.04) & (u < 0.96)
        skin_guard = (face_r < 1.04) | (ear_l < 1.12) | (ear_r < 1.12) | neck

        # ONLY catch the tiny top-left golden hair strand outside forehead skin (strictly v < 0.29, u < 0.46, yellowish hue r-g < 0.125!)
        left_bang_edge = (u > 0.27) & (u < 0.46) & (v > 0.13) & (v < 0.30) & (face_r > 0.87) & ((r - g) < 0.135) & (luma < 0.78)
        top_hair_raw = (((v < 0.435) & (~skin_guard)) | left_bang_edge) & (luma > 0.015)

        # Pigtails bottom-right: strictly v > 0.725 & NEVER blur onto neck skin (v < 0.71)!
        pigtails_area = (u > 0.540) & (v > 0.725) & (luma > 0.015)
        scrunchie_raw = pigtails_area & ((v > 0.908) | ((v > 0.865) & (u > 0.72) & (u < 0.86) & ((r - g) > 0.08)))
        pigtails_hair_raw = pigtails_area & (~scrunchie_raw)

        hair_w = box_blur((top_hair_raw | pigtails_hair_raw).astype(np.float32), radius=9, passes=2) * (luma > 0.015)
        # Hard guard: neck skin band (v in [0.44, 0.71]) must NEVER receive darkened hair blur!
        hair_w *= (~((v > 0.445) & (v < 0.715))).astype(np.float32)
        scrunchie_w = box_blur(scrunchie_raw.astype(np.float32), radius=5, passes=2) * (luma > 0.015)

        dark_hair = np.stack([
            np.clip((luma ** 1.45) * 0.17 + 0.016, 0.012, 0.17),
            np.clip((luma ** 1.48) * 0.15 + 0.014, 0.010, 0.15),
            np.clip((luma ** 1.52) * 0.15 + 0.015, 0.010, 0.15),
        ], axis=-1)
        out[:, :, :3] = out[:, :, :3] * (1.0 - hair_w[:, :, None]) + dark_hair * hair_w[:, :, None]

        if spec["scrunchie_rgb"]:
            sr, sg, sb = spec["scrunchie_rgb"]
            tie_col = np.stack([
                np.clip(luma * sr * 1.15, 0.04, 0.90),
                np.clip(luma * sg * 1.15, 0.04, 0.90),
                np.clip(luma * sb * 1.15, 0.04, 0.90),
            ], axis=-1)
            out[:, :, :3] = out[:, :, :3] * (1.0 - scrunchie_w[:, :, None]) + tie_col * scrunchie_w[:, :, None]
    else:
        face_r = np.hypot((u - 0.50) / 0.21, (v - 0.355) / 0.185)
        neck = (v > 0.43) & (v < 0.72)
        skin_guard = (face_r < 1.03) | neck
        top_hair_raw = (v < 0.45) & (~skin_guard) & (luma > 0.015) & (~((r - b > 0.17) & (luma > 0.42)))
        hair_w = box_blur(top_hair_raw.astype(np.float32), radius=8, passes=2) * (luma > 0.015)
        dark_hair = np.stack([
            np.clip((luma ** 1.35) * 0.18 + 0.014, 0.010, 0.18),
            np.clip((luma ** 1.38) * 0.16 + 0.013, 0.010, 0.16),
            np.clip((luma ** 1.42) * 0.16 + 0.014, 0.010, 0.16),
        ], axis=-1)
        out[:, :, :3] = out[:, :, :3] * (1.0 - hair_w[:, :, None]) + dark_hair * hair_w[:, :, None]
    return out


def fix_body(rgba, spec):
    if spec["layout"] == "girl":
        return None  # Girl body textures are already 100% spotless!
    out = rgba.copy()
    h, w, _ = out.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = xx / w, yy / h
    r, g, b = out[:, :, 0], out[:, :, 1], out[:, :, 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    non_black = (r + g + b) > 0.04

    tr, tg, tb = spec["top_rgb"]
    pr, pg, pb = spec["pants_tint"]

    # Exact pixel-aware masks on Male_Child_01 UV (ZERO grey rectangular artifacts!)
    jeans = (((u < 0.312) | (u > 0.688)) & (v < 0.435)) & non_black
    hands = (((u < 0.24) | (u > 0.76)) & (v > 0.825))

    # Sneakers sit strictly in the white/grey shoe polygons — white sole (luma > 0.68) or neutral shoe grey (|b - r| < 0.025) below v > 0.70!
    # The source sweatshirt has distinctive blue-teal hue (b - r > 0.035)!
    is_sweatshirt_hue = (b - r) > 0.028
    sneaker_zone = (((u > 0.19) & (u < 0.42)) | ((u > 0.58) & (u < 0.81))) & (v > 0.695)
    sneaker_px = sneaker_zone & ((~is_sweatshirt_hue) | (v > 0.855))

    sleeves = (((u < 0.312) | (u > 0.688)) & (v >= 0.435) & (v < 0.855)) & (~sneaker_px) & (~hands) & non_black
    torso = (u >= 0.312) & (u <= 0.688) & (v > 0.015) & (v < 0.865) & (~sneaker_px) & non_black

    graphic_box = (u > 0.435) & (u < 0.565) & (v > 0.535) & (v < 0.705)
    # Detect ONLY the bright graphic ink strokes (green jellyfish, pink tape window, light grey tape body), NOT the dark slate background!
    graphic_ink = graphic_box & (((g - r) > 0.075) | ((r - g) > 0.065) | (luma > 0.46))

    if not spec.get("keep_graphic", True):
        bg_ref = (u > 0.36) & (u < 0.43) & (v > 0.54) & (v < 0.70)
        med_luma = float(np.median(luma[bg_ref])) if np.any(bg_ref) else 0.36
        luma_clean = luma.copy()
        # Smoothly blend out ONLY ink strokes using a slightly dilated ink mask
        ink_soft = box_blur(graphic_ink.astype(np.float32), radius=3, passes=1)
        luma_clean = luma_clean * (1.0 - ink_soft) + med_luma * ink_soft
        cloth_mask = torso | sleeves
    else:
        luma_clean = luma
        cloth_mask = (torso | sleeves) & (~graphic_ink)

    c_val = np.clip(luma_clean / 0.36, 0.20, 1.32)
    if spec.get("stripes"):
        stripe_on = (np.sin(v * 2.0 * math.pi * 16.0)) > 0.25
        n_rgb = (0.14, 0.22, 0.36)
        col_r = np.where(stripe_on, n_rgb[0], tr)
        col_g = np.where(stripe_on, n_rgb[1], tg)
        col_b = np.where(stripe_on, n_rgb[2], tb)
        out[cloth_mask, 0] = np.clip(c_val[cloth_mask] * col_r[cloth_mask], 0.02, 0.96)
        out[cloth_mask, 1] = np.clip(c_val[cloth_mask] * col_g[cloth_mask], 0.02, 0.96)
        out[cloth_mask, 2] = np.clip(c_val[cloth_mask] * col_b[cloth_mask], 0.02, 0.96)
    else:
        out[cloth_mask, 0] = np.clip(c_val[cloth_mask] * tr, 0.02, 0.96)
        out[cloth_mask, 1] = np.clip(c_val[cloth_mask] * tg, 0.02, 0.96)
        out[cloth_mask, 2] = np.clip(c_val[cloth_mask] * tb, 0.02, 0.96)

    if pr > 0.85 and pb < 0.72:
        j_val = np.clip(luma / 0.45, 0.20, 1.35)
        out[jeans, 0] = np.clip(j_val[jeans] * (pr * 0.74), 0.02, 0.94)
        out[jeans, 1] = np.clip(j_val[jeans] * (pg * 0.68), 0.02, 0.92)
        out[jeans, 2] = np.clip(j_val[jeans] * (pb * 0.56), 0.02, 0.88)
    else:
        out[jeans, 0] = np.clip(out[jeans, 0] * pr, 0.02, 0.95)
        out[jeans, 1] = np.clip(out[jeans, 1] * pg, 0.02, 0.95)
        out[jeans, 2] = np.clip(out[jeans, 2] * pb, 0.02, 0.95)
    return out


for s in SPECS:
    h_img = fix_head(load_img(f"{s['model']} / head"), s)
    save_img(h_img, TEX_DIR / f"T_{s['id']}_Head.png")
    b_img = fix_body(load_img(f"{s['model']} / body"), s)
    if b_img is not None:
        save_img(b_img, TEX_DIR / f"T_{s['id']}_Body.png")
print("V15_CHILD_TEX_FIXED_OK")
