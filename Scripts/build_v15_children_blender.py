"""Build 6 high-subdivision, cohesive East Asian, richly clothed nursery children for AFTERTONE v1.5.

Run via:
  /Applications/Blender.app/Contents/MacOS/Blender -b \
    "<PROTO_REPO>/art/Rescue crew.blend" \
    --python ./Scripts/build_v15_children_blender.py
"""
import os
from pathlib import Path
import json
import math
from pathlib import Path
import addon_utils
import bmesh
import bpy
from mathutils import Euler, Vector
import numpy as np

addon_utils.enable("io_scene_fbx", default_set=True)

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "RawAssets/M3/Characters_V15"
TEX_DIR = OUT_DIR / "Textures"
OUT_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)

HERO_MORPHS = [
    "AA_VI_00_Sil", "AA_VI_01_PP", "AA_VI_02_FF", "AA_VI_07_SS",
    "AA_VI_10_aa", "AA_VI_11_E", "AA_VI_12_ih", "AA_VI_13_oh", "AA_VI_14_ou",
    "AK_01_BrowInnerUp", "AK_02_BrowDownLeft", "AK_03_BrowDownRight",
    "AK_09_EyeBlinkLeft", "AK_10_EyeBlinkRight",
    "AK_17_CheekSquintLeft", "AK_18_CheekSquintRight",
    "AK_25_JawOpen", "AK_32_MouthFunnel", "AK_38_MouthPucker",
    "AK_44_MouthSmileLeft", "AK_45_MouthSmileRight",
    "AK_46_MouthFrownLeft", "AK_47_MouthFrownRight",
]

# 6 distinct, warm, cohesive clothed orbital-nursery children (NO shrunk adult MetaHumans, NO underwear!)
KID_SPECS = [
    {
        "id": "Kid01_XiaoSui",
        "label": "小穗",
        "scene": "小穗 / 虾米",
        "layout": "girl",
        "height_cm": 128.0,
        "hero": True,
        "top_rgb": (0.86, 0.64, 0.24),      # Warm mustard-honey knit raglan
        "sleeve_rgb": (0.90, 0.86, 0.78),   # Soft warm cream sleeves
        "pants_tint": (0.90, 0.96, 1.05),   # Classic light blue denim
        "shoe_accent": (0.72, 0.28, 0.24),  # Warm coral sneaker trim
        "scrunchie_rgb": (0.82, 0.28, 0.24),
        "beanie_rgb": None,
        "scarf_rgb": None,
        "stripes": False,
        "keep_graphic": False,
        "head_yaw_deg": 4.0,
        "arm_relax_deg": 2.0,
    },
    {
        "id": "Kid02_XiaoNan",
        "label": "小南",
        "scene": "小南 / 阿照",
        "layout": "boy",
        "height_cm": 124.0,
        "hero": False,
        "top_rgb": (0.28, 0.56, 0.78),      # Sky-cerulean crewneck sweatshirt
        "sleeve_rgb": (0.26, 0.53, 0.75),
        "pants_tint": (0.68, 0.76, 0.88),   # Deep indigo denim
        "shoe_accent": (0.22, 0.44, 0.66),
        "scrunchie_rgb": None,
        "beanie_rgb": None,
        "scarf_rgb": None,
        "stripes": False,
        "keep_graphic": True,               # Keep cute cassette-jellyfish chest graphic!
        "head_yaw_deg": -7.0,
        "arm_relax_deg": -3.0,
    },
    {
        "id": "Kid03_YanYan",
        "label": "晏晏",
        "scene": "小穗 / 虾米",
        "layout": "girl",
        "height_cm": 118.0,
        "hero": False,
        "top_rgb": (0.82, 0.40, 0.38),      # Warm coral-rose knit sweater
        "sleeve_rgb": (0.93, 0.89, 0.85),   # Soft ivory sleeves
        "pants_tint": (0.50, 0.54, 0.62),   # Dark charcoal-navy jeans
        "shoe_accent": (0.78, 0.44, 0.42),
        "scrunchie_rgb": (0.90, 0.76, 0.34),
        "beanie_rgb": None,
        "scarf_rgb": None,
        "stripes": False,
        "keep_graphic": False,
        "head_yaw_deg": 9.0,
        "arm_relax_deg": 4.0,
    },
    {
        "id": "Kid04_DouZi",
        "label": "豆子",
        "scene": "小南 / 阿照",
        "layout": "boy",
        "height_cm": 115.0,
        "hero": False,
        "top_rgb": (0.34, 0.56, 0.42),      # Forest-sage cozy sweatshirt
        "sleeve_rgb": (0.32, 0.53, 0.40),
        "pants_tint": (0.96, 0.86, 0.68),   # Warm khaki-sand work pants
        "shoe_accent": (0.30, 0.48, 0.36),
        "scrunchie_rgb": None,
        "beanie_rgb": (0.76, 0.36, 0.24),   # Warm brick-terracotta knit beanie!
        "scarf_rgb": None,
        "stripes": False,
        "keep_graphic": False,
        "head_yaw_deg": -5.0,
        "arm_relax_deg": 3.5,
    },
    {
        "id": "Kid05_XiaMi",
        "label": "虾米",
        "scene": "小穗 / 虾米",
        "layout": "girl",
        "height_cm": 110.0,
        "hero": False,
        "top_rgb": (0.82, 0.48, 0.28),      # Warm apricot-terracotta knit top
        "sleeve_rgb": (0.88, 0.84, 0.80),   # Warm oatmeal sleeves
        "pants_tint": (0.76, 0.84, 0.94),   # Medium-wash denim
        "shoe_accent": (0.28, 0.58, 0.56),
        "scrunchie_rgb": (0.28, 0.64, 0.60),  # Teal-mint scrunchies!
        "beanie_rgb": None,
        "scarf_rgb": None,
        "stripes": False,
        "keep_graphic": False,
        "head_yaw_deg": 6.0,
        "arm_relax_deg": -2.5,
    },
    {
        "id": "Kid06_AZhao",
        "label": "阿照",
        "scene": "小南 / 阿照",
        "layout": "boy",
        "height_cm": 104.0,                 # Youngest & shortest child ("走路会往左偏")
        "hero": False,
        "top_rgb": (0.88, 0.84, 0.74),      # Cream-and-navy striped cozy knit!
        "sleeve_rgb": (0.88, 0.84, 0.74),
        "pants_tint": (0.78, 0.64, 0.48),   # Warm camel-ochre trousers
        "shoe_accent": (0.22, 0.30, 0.46),
        "scrunchie_rgb": None,
        "beanie_rgb": (0.16, 0.28, 0.44),   # Cozy snug navy knit beanie!
        "scarf_rgb": None,
        "stripes": True,
        "keep_graphic": False,
        "head_yaw_deg": -9.0,
        "arm_relax_deg": 5.0,
    },
]


def load_image_rgba(img):
    w, h = img.size[0], img.size[1]
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    return arr.reshape((h, w, 4))[::-1].copy()


def save_rgba_png(rgba_top_down, out_path, colorspace="sRGB"):
    h, w, _ = rgba_top_down.shape
    flipped = np.clip(rgba_top_down[::-1], 0.0, 1.0).astype(np.float32)
    tmp = bpy.data.images.new(out_path.stem + "_tmp", width=w, height=h, alpha=True, float_buffer=False)
    tmp.colorspace_settings.name = colorspace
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


def grade_head_clean(rgba, spec):
    """Clean East Asian child face + jet-black hair with ZERO blond fringe leak or cheek artifacts."""
    out = rgba.copy()
    h, w, _ = out.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / w
    v = yy / h

    r, g, b = out[:, :, 0], out[:, :, 1], out[:, :, 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * b

    # 1. Deep espresso-brown iris (keep crisp sclera white & black pupil)
    iris_d = np.hypot((u - 0.262) * w, (v - 0.932) * h)
    iris_ring = np.clip(1.0 - (iris_d - 0.022 * w) / (0.008 * w), 0.0, 1.0)
    iris_non_sclera = np.clip((0.72 - luma) / 0.16, 0.0, 1.0)
    iris_w = iris_ring * iris_non_sclera * (iris_d > 0.005 * w)
    target_iris = np.stack([
        np.clip(luma * 0.36 + 0.025, 0.015, 0.24),
        np.clip(luma * 0.22 + 0.016, 0.010, 0.15),
        np.clip(luma * 0.14 + 0.012, 0.008, 0.10),
    ], axis=-1)
    out[:, :, :3] = out[:, :, :3] * (1.0 - iris_w[:, :, None]) + target_iris * iris_w[:, :, None]

    if spec["layout"] == "girl":
        # Fix 1: Remove the two small shadow/artifact dots below left & right cheeks
        for cu, cv in ((0.300, 0.424), (0.700, 0.424)):
            d = np.hypot(u - cu, v - cv)
            ring = (d > 0.024) & (d < 0.044)
            if np.any(ring):
                fill_col = np.median(out[ring, :3], axis=0)
                w_dot = np.clip(1.0 - (d - 0.010) / 0.022, 0.0, 1.0)
                out[:, :, :3] = out[:, :, :3] * (1.0 - w_dot[:, :, None]) + fill_col[None, None, :] * w_dot[:, :, None]

        # Recompute after dot cleanup
        r, g, b = out[:, :, 0], out[:, :, 1], out[:, :, 2]
        luma = 0.299 * r + 0.587 * g + 0.114 * b

        # Fix 2: Tighter forehead mask so ALL blond hairline wisps get cleanly darkened to soft jet black!
        # Face center (0.50, 0.355), forehead top sits around v=0.22..0.24
        dy_face = np.where(v < 0.355, (v - 0.355) / 0.145, (v - 0.355) / 0.175)
        face_r = np.hypot((u - 0.50) / 0.185, dy_face)
        ear_l = np.hypot((u - 0.24) / 0.052, (v - 0.388) / 0.075)
        ear_r = np.hypot((u - 0.76) / 0.052, (v - 0.388) / 0.075)
        neck = (v > 0.42) & (v < 0.70) & (u > 0.05) & (u < 0.95)
        skin_guard = (face_r < 0.98) | (ear_l < 1.05) | (ear_r < 1.05) | neck

        # Also catch any stray golden-yellow hair pixels along the upper-left hairline
        blond_wisp = (v < 0.33) & (u > 0.26) & (u < 0.56) & (face_r > 0.80) & ((r - b) > 0.20) & ((g - b) > 0.12)
        top_hair_raw = (((v < 0.44) & (~skin_guard)) | blond_wisp) & (luma > 0.015)

        # Pigtails bottom-right: keep crisp colorful scrunchies at very bottom (v > 0.865) and turn ALL hair jet black!
        pigtails_area = (u > 0.53) & (v > 0.64) & (luma > 0.015)
        scrunchie_raw = pigtails_area & ((v > 0.870) | ((v > 0.835) & (u > 0.72) & (r - g > 0.08)))
        pigtails_hair_raw = pigtails_area & (~scrunchie_raw)

        hair_w = box_blur((top_hair_raw | pigtails_hair_raw).astype(np.float32), radius=7, passes=2) * (luma > 0.015)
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

        # Gentle warm rosy glow on cheeks & brighten overall child skin slightly
        skin_w = box_blur(skin_guard.astype(np.float32), radius=8, passes=2) * (1.0 - hair_w) * (luma > 0.05)
        out[:, :, 0] = np.clip(out[:, :, 0] * (1.0 + 0.05 * skin_w), 0.0, 1.0)
        out[:, :, 1] = np.clip(out[:, :, 1] * (1.0 + 0.04 * skin_w), 0.0, 1.0)
        out[:, :, 2] = np.clip(out[:, :, 2] * (1.0 + 0.02 * skin_w), 0.0, 1.0)

    else:
        # Boy head (Male_Child_01): already crisp East Asian child face + black bangs; deepen hair slightly & warm skin
        face_r = np.hypot((u - 0.50) / 0.21, (v - 0.355) / 0.185)
        neck = (v > 0.43) & (v < 0.72)
        skin_guard = (face_r < 1.02) | neck
        top_hair_raw = (v < 0.45) & (~skin_guard) & (luma > 0.015) & (~((r - b > 0.17) & (luma > 0.42)))
        hair_w = box_blur(top_hair_raw.astype(np.float32), radius=8, passes=2) * (luma > 0.015)
        dark_hair = np.stack([
            np.clip((luma ** 1.35) * 0.18 + 0.014, 0.010, 0.18),
            np.clip((luma ** 1.38) * 0.16 + 0.013, 0.010, 0.16),
            np.clip((luma ** 1.42) * 0.16 + 0.014, 0.010, 0.16),
        ], axis=-1)
        out[:, :, :3] = out[:, :, :3] * (1.0 - hair_w[:, :, None]) + dark_hair * hair_w[:, :, None]

    return out


def grade_body_distinct(rgba, spec):
    """Recolor clothing islands with luminance-preserving real cloth folds + optional knit stripes."""
    out = rgba.copy()
    h, w, _ = out.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / w
    v = yy / h

    r, g, b = out[:, :, 0], out[:, :, 1], out[:, :, 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    non_black = (r + g + b) > 0.04

    tr, tg, tb = spec["top_rgb"]
    sr, sg, sb = spec["sleeve_rgb"]
    pr, pg, pb = spec["pants_tint"]

    if spec["layout"] == "girl":
        # Remove small text decal near bottom-right of shirt hem (u in [0.56, 0.62], v in [0.70, 0.74])
        decal = (u > 0.56) & (u < 0.62) & (v > 0.70) & (v < 0.74) & (luma > 0.52)
        if np.any(decal):
            ref_area = (u > 0.44) & (u < 0.55) & (v > 0.66) & (v < 0.73)
            med_col = np.median(out[ref_area, :3], axis=0)
            out[decal, :3] = med_col
            r, g, b = out[:, :, 0], out[:, :, 1], out[:, :, 2]
            luma = 0.299 * r + 0.587 * g + 0.114 * b

        # Regions on Female_Child_01 body UV:
        torso = (u > 0.328) & (u < 0.672) & (v > 0.04) & (v < 0.84) & non_black
        # Keep crisp white neck/hem trim strips bright
        white_trim = torso & (luma > 0.76)
        torso_cloth = torso & (~white_trim)

        sleeves = (((u < 0.328) | (u > 0.672)) & (v > 0.26) & (v < 0.525)) & non_black
        jeans = (((u < 0.335) | (u > 0.665)) & (v > 0.545)) & non_black
        # Sneaker purple tongue accent
        shoe_accent = (((u > 0.14) & (u < 0.32)) | ((u > 0.68) & (u < 0.86))) & (v > 0.14) & (v < 0.29) & ((r + b) > 1.35 * g + 0.12) & (luma < 0.68)

        # Normalize torso luminance around mid-cloth value (source green shirt luma ~0.38)
        t_val = np.clip(luma / 0.40, 0.18, 1.35)
        out[torso_cloth, 0] = np.clip(t_val[torso_cloth] * tr, 0.02, 0.96)
        out[torso_cloth, 1] = np.clip(t_val[torso_cloth] * tg, 0.02, 0.96)
        out[torso_cloth, 2] = np.clip(t_val[torso_cloth] * tb, 0.02, 0.96)

        # Sleeves (source light-grey luma ~0.72)
        s_val = np.clip(luma / 0.74, 0.25, 1.25)
        out[sleeves, 0] = np.clip(s_val[sleeves] * sr, 0.02, 0.96)
        out[sleeves, 1] = np.clip(s_val[sleeves] * sg, 0.02, 0.96)
        out[sleeves, 2] = np.clip(s_val[sleeves] * sb, 0.02, 0.96)

        # Jeans tint
        out[jeans, 0] = np.clip(out[jeans, 0] * pr, 0.02, 0.95)
        out[jeans, 1] = np.clip(out[jeans, 1] * pg, 0.02, 0.95)
        out[jeans, 2] = np.clip(out[jeans, 2] * pb, 0.02, 0.95)

        if np.any(shoe_accent) and spec["shoe_accent"]:
            ar, ag, ab = spec["shoe_accent"]
            av = np.clip(luma / 0.38, 0.25, 1.25)
            out[shoe_accent, 0] = np.clip(av[shoe_accent] * ar, 0.02, 0.92)
            out[shoe_accent, 1] = np.clip(av[shoe_accent] * ag, 0.02, 0.92)
            out[shoe_accent, 2] = np.clip(av[shoe_accent] * ab, 0.02, 0.92)

    else:
        # Male_Child_01 body UV:
        # Jeans: top-left & top-right (v < 0.435)
        jeans = (((u < 0.312) | (u > 0.688)) & (v < 0.435)) & non_black
        # Sleeves: mid-left & mid-right (v in [0.435, 0.845], excluding sneakers near center-bottom)
        sneaker_l = (u > 0.205) & (u < 0.415) & (v > 0.695)
        sneaker_r = (u > 0.585) & (u < 0.795) & (v > 0.695)
        hands = (((u < 0.23) | (u > 0.77)) & (v > 0.825))
        sleeves = (((u < 0.312) | (u > 0.688)) & (v >= 0.435) & (v < 0.855)) & (~sneaker_l) & (~sneaker_r) & (~hands) & non_black
        torso = (u >= 0.312) & (u <= 0.688) & (v > 0.015) & (v < 0.865) & (~sneaker_l) & (~sneaker_r) & non_black

        # Optionally remove chest graphic smoothly for DouZi & AZhao so all 3 boys look completely different!
        graphic_box = (u > 0.435) & (u < 0.565) & (v > 0.535) & (v < 0.705)
        if not spec.get("keep_graphic", True):
            # Replace graphic brightness spike with local surrounding fabric luminance
            bg_ref = (u > 0.35) & (u < 0.43) & (v > 0.54) & (v < 0.70)
            med_luma = float(np.median(luma[bg_ref])) if np.any(bg_ref) else 0.36
            graphic_px = graphic_box & ((np.abs(luma - med_luma) > 0.08) | ((g - r) > 0.06) | ((r - g) > 0.06))
            luma_clean = luma.copy()
            luma_clean[graphic_px] = med_luma * 0.96 + 0.04 * luma[graphic_px]
        else:
            luma_clean = luma
            graphic_px = graphic_box & (((g - r) > 0.06) | ((r - g) > 0.05) | (luma > 0.54))

        cloth_mask = torso | sleeves
        if spec.get("keep_graphic", True):
            cloth_mask = cloth_mask & (~graphic_px)

        # Source Male_Child_01 sweatshirt luma ~0.35
        c_val = np.clip(luma_clean / 0.36, 0.20, 1.32)

        if spec.get("stripes"):
            # Cozy cream & deep-navy horizontal sailor/nursery knit stripes!
            stripe_on = ((np.sin(v * 2.0 * math.pi * 16.0)) > 0.25)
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

        # Jeans / khaki / camel pants regrade
        if pr > 0.85 and pb < 0.72:
            # Convert blue denim cleanly into warm khaki / camel cotton pants
            j_val = np.clip(luma / 0.45, 0.20, 1.35)
            out[jeans, 0] = np.clip(j_val[jeans] * (pr * 0.74), 0.02, 0.94)
            out[jeans, 1] = np.clip(j_val[jeans] * (pg * 0.68), 0.02, 0.92)
            out[jeans, 2] = np.clip(j_val[jeans] * (pb * 0.56), 0.02, 0.88)
        else:
            out[jeans, 0] = np.clip(out[jeans, 0] * pr, 0.02, 0.95)
            out[jeans, 1] = np.clip(out[jeans, 1] * pg, 0.02, 0.95)
            out[jeans, 2] = np.clip(out[jeans, 2] * pb, 0.02, 0.95)

    return out


def enhance_fabric_normal(rgba):
    """Blend crisp high-frequency woven cotton micro-relief onto the body normal map."""
    out = rgba.copy()
    h, w, _ = out.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    weave_x = np.sin(xx * (2.0 * math.pi / 4.0)) * np.cos(yy * (2.0 * math.pi / 8.0)) * 0.011
    weave_y = np.cos(xx * (2.0 * math.pi / 8.0)) * np.sin(yy * (2.0 * math.pi / 4.0)) * 0.011
    out[:, :, 0] = np.clip(out[:, :, 0] + weave_x, 0.02, 0.98)
    out[:, :, 1] = np.clip(out[:, :, 1] + weave_y, 0.02, 0.98)
    return out


def duplicate_mesh_object(scene, src_obj, name):
    new_data = src_obj.data.copy()
    new_obj = src_obj.copy()
    new_obj.data = new_data
    new_obj.name = name
    scene.collection.objects.link(new_obj)
    return new_obj


def make_subdivided_mesh(scene, orig_mesh, rig, name, keep_all_hero_morphs=True):
    """Catmull-Clark Level 1 subdivision preserving Armature skin weights, UVs, and ARKit morphs."""
    bpy.ops.object.select_all(action="DESELECT")
    base = duplicate_mesh_object(scene, orig_mesh, name + "_Subd")
    bpy.context.view_layer.objects.active = base
    base.select_set(True)
    for m in list(base.modifiers):
        if m.type == "ARMATURE":
            base.modifiers.remove(m)
    if base.data.shape_keys:
        base.shape_key_clear()

    sub = base.modifiers.new("Subsurf", "SUBSURF")
    sub.levels = 1
    sub.render_levels = 1
    sub.uv_smooth = "PRESERVE_BOUNDARIES"
    bpy.ops.object.modifier_apply(modifier=sub.name)
    base.data.polygons.foreach_set("use_smooth", [True] * len(base.data.polygons))
    base.data.update()

    base.shape_key_add(name="Basis", from_mix=False)
    n_verts = len(base.data.vertices)
    src_keys = {k.name: k for k in orig_mesh.data.shape_keys.key_blocks} if orig_mesh.data.shape_keys else {}

    morph_list = HERO_MORPHS if keep_all_hero_morphs else [
        "AK_09_EyeBlinkLeft", "AK_10_EyeBlinkRight",
        "AK_44_MouthSmileLeft", "AK_45_MouthSmileRight",
        "AK_25_JawOpen", "AA_VI_10_aa",
    ]
    baked = []
    for kname in morph_list:
        if kname not in src_keys:
            continue
        tmp = duplicate_mesh_object(scene, orig_mesh, "__tmp_morph")
        for m in list(tmp.modifiers):
            tmp.modifiers.remove(m)
        for kb in tmp.data.shape_keys.key_blocks:
            kb.value = 1.0 if kb.name == kname else 0.0
        bpy.context.view_layer.objects.active = tmp
        bpy.ops.object.select_all(action="DESELECT")
        tmp.select_set(True)
        tmp.shape_key_add(name="__mix", from_mix=True)
        for kb in list(tmp.data.shape_keys.key_blocks):
            if kb.name != "__mix":
                tmp.shape_key_remove(kb)
        tmp.shape_key_remove(tmp.data.shape_keys.key_blocks[0])
        sub_t = tmp.modifiers.new("Subsurf", "SUBSURF")
        sub_t.levels = 1
        sub_t.render_levels = 1
        sub_t.uv_smooth = "PRESERVE_BOUNDARIES"
        bpy.ops.object.modifier_apply(modifier=sub_t.name)
        if len(tmp.data.vertices) == n_verts:
            sk = base.shape_key_add(name=kname, from_mix=False)
            coords = np.empty(n_verts * 3, dtype=np.float32)
            tmp.data.vertices.foreach_get("co", coords)
            sk.data.foreach_set("co", coords)
            baked.append(kname)
        bpy.data.objects.remove(tmp, do_unlink=True)

    base.parent = rig
    base.matrix_parent_inverse = orig_mesh.matrix_parent_inverse.copy()
    am = base.modifiers.new("Armature", "ARMATURE")
    am.object = rig
    return base, baked


def add_knit_accessories(mesh_obj, rig, spec, mat_beanie=None, mat_scarf=None):
    """Attach sculpted cozy knit beanie and/or knit neck scarf directly into the child mesh with clean head/neck bone weights."""
    if not mat_beanie and not mat_scarf:
        return
    # Measure head & neck geometry in mesh local space (note: Rescue crew vertices are in cm: Z ~ 0..143)
    mesh = mesh_obj.data
    head_mat_idx = next((i for i, m in enumerate(mesh.materials) if "head" in m.name.lower()), 1)
    head_verts = [v.co for p in mesh.polygons if p.material_index == head_mat_idx for v in [mesh.vertices[vi] for vi in p.vertices]]
    if not head_verts:
        return
    top_z = max(c.z for c in head_verts)
    # Find crown center using top 15% of head vertices
    crown_pts = [c for c in head_verts if c.z > top_z - 12.0]
    cx = sum(c.x for c in crown_pts) / len(crown_pts)
    cy = sum(c.y for c in crown_pts) / len(crown_pts)
    # Head radius around temple band (top_z - 9 .. top_z - 4)
    temple_pts = [c for c in head_verts if (top_z - 10.5) < c.z < (top_z - 4.5) and abs(c.x - cx) < 11.5]
    rx = max(7.6, max(abs(c.x - cx) for c in temple_pts) + 0.85) if temple_pts else 8.4
    ry = max(8.8, max(abs(c.y - cy) for c in temple_pts) + 0.85) if temple_pts else 9.6

    # Locate head and neck bone names in vertex groups
    vg_names = [vg.name for vg in mesh_obj.vertex_groups]
    head_bone = next((n for n in vg_names if "head" in n.lower()), None)
    neck_bone = next((n for n in vg_names if "neck" in n.lower()), head_bone)
    if not head_bone:
        return
    head_vg_idx = mesh_obj.vertex_groups[head_bone].index
    neck_vg_idx = mesh_obj.vertex_groups[neck_bone].index

    bm = bmesh.new()
    bm.from_mesh(mesh)
    deform_layer = bm.verts.layers.deform.verify()
    uv_layer = bm.loops.layers.uv.verify()

    if mat_beanie is not None:
        b_slot = len(mesh.materials)
        mesh.materials.append(mat_beanie)
        # Build snug low-profile ribbed knit cap hugging the crown naturally (NOT a bulky helmet!)
        rings = 14
        segs = 32
        ring_verts = []
        base_z = top_z - 7.8
        dome_h = 8.4
        for ri in range(rings + 1):
            t = ri / float(rings)
            if t < 0.26:
                rad_mul = 1.03 + 0.015 * math.sin((t / 0.26) * math.pi)
                z = base_z + t * dome_h * 0.85
                y_shift = 0.25 + 0.3 * (1.0 - t / 0.26)
            else:
                u_ang = ((t - 0.26) / 0.74) * (math.pi * 0.5)
                rad_mul = max(0.05, math.cos(u_ang) * 1.02)
                z = base_z + 0.26 * dome_h * 0.85 + math.sin(u_ang) * (dome_h * 0.84)
                y_shift = 0.25 + 0.65 * math.sin(u_ang)
            row = []
            for si in range(segs):
                ang = (si / float(segs)) * 2.0 * math.pi
                rib = 1.0 + (0.014 * math.sin(ang * 18.0) if t < 0.28 else 0.006 * math.sin(ang * 18.0))
                tilt_z = 1.1 * max(0.0, -math.sin(ang)) * (1.0 - t)
                vx = cx + math.cos(ang) * (rx - 0.35) * rad_mul * rib
                vy = cy + math.sin(ang) * (ry - 0.35) * rad_mul * rib + y_shift
                vz = z + tilt_z
                v = bm.verts.new((vx, vy, vz))
                v[deform_layer][head_vg_idx] = 1.0
                row.append((v, si / float(segs), t))
            ring_verts.append(row)
        for ri in range(rings):
            for si in range(segs):
                nsi = (si + 1) % segs
                v00, u00, tv00 = ring_verts[ri][si]
                v01, u01, tv01 = ring_verts[ri][nsi]
                v11, u11, tv11 = ring_verts[ri + 1][nsi]
                v10, u10, tv10 = ring_verts[ri + 1][si]
                try:
                    f = bm.faces.new((v00, v01, v11, v10))
                    f.material_index = b_slot
                    f.smooth = True
                    uvs = [(u00 * 3.0, tv00 * 2.0), (u01 * 3.0, tv01 * 2.0), (u11 * 3.0, tv11 * 2.0), (u10 * 3.0, tv10 * 2.0)]
                    for loop, uv in zip(f.loops, uvs):
                        loop[uv_layer].uv = uv
                except ValueError:
                    pass
        # Cap top softly
        top_center = bm.verts.new((cx, cy + 1.6, base_z + dome_h * 1.10))
        top_center[deform_layer][head_vg_idx] = 1.0
        for si in range(segs):
            nsi = (si + 1) % segs
            try:
                f = bm.faces.new((ring_verts[rings][si][0], ring_verts[rings][nsi][0], top_center))
                f.material_index = b_slot
                f.smooth = True
            except ValueError:
                pass

    if mat_scarf is not None:
        s_slot = len(mesh.materials)
        mesh.materials.append(mat_scarf)
        # Build cozy torus knit neck warmer sitting around collar (z ~ top_z - 25.5 .. top_z - 20.0)
        neck_z = top_z - 23.8
        neck_pts = [c for c in head_verts if (neck_z - 2.0) < c.z < (neck_z + 2.5)]
        ncx = sum(c.x for c in neck_pts) / len(neck_pts) if neck_pts else cx
        ncy = sum(c.y for c in neck_pts) / len(neck_pts) if neck_pts else cy
        major_rx, major_ry = 7.2, 7.6
        tube_r = 2.6
        u_segs, v_segs = 28, 12
        grid = []
        for ui in range(u_segs):
            ua = (ui / float(u_segs)) * 2.0 * math.pi
            row = []
            for vi in range(v_segs):
                va = (vi / float(v_segs)) * 2.0 * math.pi
                rib = 1.0 + 0.05 * math.sin(ua * 14.0)
                rr = (tube_r * rib) * math.cos(va)
                vx = ncx + math.cos(ua) * (major_rx + rr)
                vy = ncy + math.sin(ua) * (major_ry + rr)
                vz = neck_z + tube_r * 1.18 * math.sin(va) - 0.8 * max(0.0, -math.sin(ua))
                v = bm.verts.new((vx, vy, vz))
                v[deform_layer][neck_vg_idx] = 1.0
                row.append((v, ui / float(u_segs), vi / float(v_segs)))
            grid.append(row)
        for ui in range(u_segs):
            nui = (ui + 1) % u_segs
            for vi in range(v_segs):
                nvi = (vi + 1) % v_segs
                try:
                    f = bm.faces.new((grid[ui][vi][0], grid[nui][vi][0], grid[nui][nvi][0], grid[ui][nvi][0]))
                    f.material_index = s_slot
                    f.smooth = True
                    uvs = [(grid[ui][vi][1] * 4.0, grid[ui][vi][2] * 2.0),
                           (grid[nui][vi][1] * 4.0, grid[nui][vi][2] * 2.0),
                           (grid[nui][nvi][1] * 4.0, grid[nui][nvi][2] * 2.0),
                           (grid[ui][nvi][1] * 4.0, grid[ui][nvi][2] * 2.0)]
                    for loop, uv in zip(f.loops, uvs):
                        loop[uv_layer].uv = uv
                except ValueError:
                    pass

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def build_one_kid(spec):
    sc = bpy.data.scenes[spec["scene"]]
    bpy.context.window.scene = sc
    model = sc.get("crew_model")
    rig = next(o for o in sc.objects if o.type == "ARMATURE" and o.get("crew_model") == model)
    orig_mesh = next(o for o in sc.objects if o.type == "MESH" and o.get("crew_model") == model)
    rig.hide_set(False)
    orig_mesh.hide_set(False)

    # 1. Extract & generate clean distinct textures
    exported_tex = {}
    for slot in ("head", "body", "normal"):
        im = bpy.data.images.get(f"{model} / {slot}")
        if not im or not im.packed_file:
            continue
        rgba = load_image_rgba(im)
        if slot == "head":
            rgba = grade_head_clean(rgba, spec)
        elif slot == "body":
            rgba = grade_body_distinct(rgba, spec)
        elif slot == "normal":
            rgba = enhance_fabric_normal(rgba)
        out_png = TEX_DIR / f"T_{spec['id']}_{slot.capitalize()}.png"
        save_rgba_png(rgba, out_png, colorspace="Non-Color" if slot == "normal" else "sRGB")
        exported_tex[slot] = out_png.name

    # 2. Subdivide smoothly (Level 1 -> ~20k verts) preserving ARKit/viseme morph targets!
    export_mesh, baked_morphs = make_subdivided_mesh(sc, orig_mesh, rig, spec["id"], keep_all_hero_morphs=spec["hero"])

    # Deterministic material slot naming
    for i, mat in enumerate(export_mesh.data.materials):
        surf = mat.get("crew_surface", f"slot{i}")
        new_mat = bpy.data.materials.new(f"M_{spec['id']}_{surf.capitalize()}")
        export_mesh.data.materials[i] = new_mat

    mat_beanie = bpy.data.materials.new(f"M_{spec['id']}_Beanie") if spec["beanie_rgb"] else None
    mat_scarf = bpy.data.materials.new(f"M_{spec['id']}_Scarf") if spec["scarf_rgb"] else None
    add_knit_accessories(export_mesh, rig, spec, mat_beanie=mat_beanie, mat_scarf=mat_scarf)

    stand_act = bpy.data.actions.get(rig.get("crew_stand", ""))
    seat_act = bpy.data.actions.get(rig.get("crew_seat", ""))

    def do_fbx(dst_fbx, action, include_mesh=True):
        if rig.animation_data is None:
            rig.animation_data_create()
        rig.animation_data.action = action
        if action:
            sc.frame_start = int(action.frame_range[0])
            sc.frame_end = int(action.frame_range[1])
            sc.frame_set(sc.frame_start)
        bpy.context.view_layer.update()
        bpy.ops.object.select_all(action="DESELECT")
        rig.select_set(True)
        if include_mesh:
            export_mesh.select_set(True)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.export_scene.fbx(
            filepath=str(dst_fbx),
            use_selection=True,
            object_types={"ARMATURE", "MESH"} if include_mesh else {"ARMATURE"},
            use_mesh_modifiers=False,
            mesh_smooth_type="FACE",
            add_leaf_bones=False,
            primary_bone_axis="Y",
            secondary_bone_axis="X",
            bake_anim=action is not None,
            bake_anim_use_all_bones=True,
            bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False,
            bake_anim_force_startend_keying=True,
            bake_anim_step=1.0,
            bake_anim_simplify_factor=0.0,
            path_mode="AUTO",
        )

    sk_path = OUT_DIR / f"SK_{spec['id']}.fbx"
    do_fbx(sk_path, stand_act, include_mesh=True)

    seat_path = OUT_DIR / f"Anim_{spec['id']}_Seat.fbx"
    if seat_act:
        do_fbx(seat_path, seat_act, include_mesh=False)

    verts_out = len(export_mesh.data.vertices)
    bpy.data.objects.remove(export_mesh, do_unlink=True)
    return {
        "id": spec["id"],
        "label": spec["label"],
        "height_cm": spec["height_cm"],
        "scale_from_143": round(spec["height_cm"] / 143.3, 4),
        "verts": verts_out,
        "morphs": len(baked_morphs),
        "beanie_rgb": spec["beanie_rgb"],
        "scarf_rgb": spec["scarf_rgb"],
        "textures": exported_tex,
        "sk_fbx": sk_path.name,
        "seat_fbx": seat_path.name if seat_act else None,
    }


results = [build_one_kid(s) for s in KID_SPECS]
(OUT_DIR / "kids_v15_manifest.json").write_text(json.dumps(results, indent=2, ensure_ascii=False))
print("V15_KIDS_EXPORT_OK:", json.dumps(results, ensure_ascii=False))
