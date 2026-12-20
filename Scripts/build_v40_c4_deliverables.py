#!/usr/bin/env python3
"""Build crisp 2x3 visual inspection contact sheets for v4.0 C4 Gamepad, Steam Deck 1280x800,
and 16-Achievement QA captures (verified exact resolution & exact source prefix).
"""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

SHOTS = [
    ("01_title_deck",               "01. Title Screen · Gamepad Virtual Cursor Reticle"),
    ("02_gamepad_hud_glyphs",       "02. Free Explore · Dynamic [A]/[LB]/[X]/[Y]/[View] Glyphs"),
    ("03_settings_gamepad_controls","03. Settings Controls · Gamepad Sensitivity Slider"),
    ("04_settings_keybinds_deck",   "04. Settings Keybinds · Gamepad / Steam Deck Layout"),
    ("05_achievement_toast_live",   "05. Live Unlock · Gold Achievement Toast (0 Overlap)"),
    ("06_journal_achievements_board","06. Journal Tab 4 · 16 Achievements & Spoiler Mask"),
]


def load_font(sz: int):
    for p in (
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Helvetica.ttc",
    ):
        if Path(p).is_file():
            try:
                return ImageFont.truetype(p, sz)
            except Exception:
                pass
    return ImageFont.load_default()


def build_sheet(raw_dir: Path, prefix: str, out_path: Path, title: str, exp_w: int, exp_h: int):
    imgs = []
    for slug, cap in SHOTS:
        src = raw_dir / f"{prefix}{slug}.png"
        if not src.is_file() or src.stat().st_size == 0:
            raise FileNotFoundError(f"Missing or empty C4 QA shot: {src}")
        im = Image.open(src).convert("RGB")
        if im.size != (exp_w, exp_h):
            raise RuntimeError(f"Expected {exp_w}x{exp_h} for {src.name}, got {im.size}")
        imgs.append((im, cap))

    tw = 640
    th = int(round(tw * (exp_h / float(exp_w))))
    pad = 16
    cap_h = 30
    hdr_h = 56
    cols, rows = 2, 3
    cw = pad + cols * (tw + pad)
    ch = hdr_h + pad + rows * (th + cap_h + pad)

    canvas = Image.new("RGB", (cw, ch), (11, 15, 19))
    draw = ImageDraw.Draw(canvas)
    f_hdr = load_font(22)
    f_cap = load_font(15)
    draw.text((pad, 15), title, fill=(228, 240, 242), font=f_hdr)

    for idx, (im, cap) in enumerate(imgs):
        r = idx // cols
        c = idx % cols
        x = pad + c * (tw + pad)
        y = hdr_h + pad + r * (th + cap_h + pad)
        canvas.paste(im.resize((tw, th), Image.Resampling.LANCZOS), (x, y))
        draw.rectangle([x, y, x + tw - 1, y + th - 1], outline=(52, 84, 92), width=1)
        draw.text((x + 2, y + th + 6), cap, fill=(195, 222, 225), font=f_cap)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    print(f"[C4_SHEET] Wrote {out_path} (6/6 verified {exp_w}x{exp_h}, prefix={prefix!r})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", required=True)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--width", type=int, required=True)
    ap.add_argument("--height", type=int, required=True)
    args = ap.parse_args()
    build_sheet(Path(args.raw_dir), args.prefix, Path(args.out), args.title, args.width, args.height)


if __name__ == "__main__":
    main()
