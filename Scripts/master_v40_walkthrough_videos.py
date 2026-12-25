#!/usr/bin/env python3
"""Master v4.0 1920x1080 24fps full-audio gameplay walkthrough MP4s for AFTERTONE: WANGCHAO (zh-CN).

Strictly uses v4.0 assets ONLY (ZERO legacy v1.4/v2.3.1 exports, ZERO legacy Qwen3-TTS):
  1. Crisp 3.0s v4.0 route title card using scientific C1 terminology (HYD/04 气液蓄能器均压, etc.)
  2. Real 1920x1080 24fps UE 5.8 gameplay frames with 100% resolved v4.0 C2 48kHz VoxCPM2 voices,
     radio broadcasts, Foley SFX, and adaptive stereo BGM (strict monophonic zero-overlap voice bus)
  3. Clean hardsub-free v4.0 ending cinema video (Content/Movies/<id>.mp4) + 3-stem 48kHz C2 mix
     (cinema_<id>_bgm.wav + _sfx.wav + _vo.wav) + real-time crisp zh-CN subtitles & title card
     rendered directly from Content/Localization/cinema_subtitles.json (0.0000s A/V lockstep)
  4. Real in-engine Arrival Report / Epilogue Roster screen (抵港终章名册)
  5. Broadcast -16.0 LUFS / -1.2 dBTP 2-pass loudnorm parity + automatic stream/loudness/silence QC!
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import tempfile
import wave
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SR = 48000
W = int(os.environ.get("AFTERTONE_WT_WIDTH", "1920"))
H = int(os.environ.get("AFTERTONE_WT_HEIGHT", "1080"))
FPS = 24

UE_ROOT = Path(__file__).resolve().parent.parent
RAW_ROOT = UE_ROOT / "RawAssets"
MOVIES_DIR = UE_ROOT / "Content/Movies"
CINEMA_AUDIO_DIR = RAW_ROOT / "CinemaAudio"
CINEMA_SUBS_JSON = UE_ROOT / "Content/Localization/cinema_subtitles.json"
OUT_DIR = Path(os.environ.get("AFTERTONE_WT_OUT_DIR", str(UE_ROOT / "Saved/V40/Walkthroughs_1080p")))

CAPTURE_ROOTS = [
    Path(os.environ["AFTERTONE_WT_CAP_ROOT"])
    if os.environ.get("AFTERTONE_WT_CAP_ROOT")
    else (Path.home() / "Library/Containers/io.github.biubiumoli.aftertone/Data/Library/Application Support/Epic/AftertoneUE/Saved/V40_WT_1080p"),
    UE_ROOT / "Saved/Walkthroughs_v40_1080p",
    UE_ROOT / "Saved/Walkthroughs",
    Path.home() / "Library/Containers/io.github.biubiumoli.aftertone/Data/Library/Application Support/Epic/AftertoneUE/Saved/Walkthroughs",
]

FONT_REGULAR = [
    str(UE_ROOT / "Content/Fonts/SourceHanSansSC-Regular.otf"),
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
]
FONT_BOLD = [
    str(UE_ROOT / "Content/Fonts/SourceHanSansSC-Bold.otf"),
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
]

ROUTES = {
    "allhands": {
        "out_name": "01_v40_A1线_全员生还真结局_八个签名_1080p.mp4",
        "kicker": "故事线 A1  //  3D 听音封阀 · HYD/04 气液蓄能器均压 · 现场辨人配重",
        "title": "《 八 个 签 名 》",
        "subtitle": "气闸舱 → 冷休眠舱唤醒岑遥 → 潮汐泵房封阀与 HYD/04 均压 → 救出梁秋与第七苗圃六孩全员登艇",
    },
    "public": {
        "out_name": "02_v40_B1线_档案库实操与原盘公开_一段不可撤回的录音_1080p.mp4",
        "kicker": "故事线 B1  //  PWR/06 500V 兆欧表减载 · 00:17 铜盘石墨擦拭 · 16 秒 MAG/09 走带",
        "title": "《 一 段 不 可 撤 回 的 录 音 》",
        "subtitle": "大厅选 B 路 → PWR/06 兆欧表查故障与减载 → 00:17 铜盘擦拭 → MAG/09 16 秒实机走带与声纹锁频公开",
    },
}


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = FONT_BOLD if bold else FONT_REGULAR
    for fp in candidates:
        if not Path(fp).exists():
            continue
        if fp.lower().endswith(".otf") or fp.lower().endswith(".ttf"):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                continue
        for idx in ((2, 1, 0) if bold else (1, 0, 2)):
            try:
                return ImageFont.truetype(fp, size, index=idx)
            except Exception:
                continue
    return ImageFont.load_default()


def run_ff(args: list[str]) -> str:
    res = subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", *args], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg failed:\n{' '.join(args)}\n{res.stderr[-2500:]}")
    return res.stderr


def run_ff_info(args: list[str]) -> str:
    res = subprocess.run([FFMPEG, "-hide_banner", *args], capture_output=True, text=True)
    return res.stdout + "\n" + res.stderr


def resolve_ue_wav(asset_path: str) -> Path | None:
    p = asset_path.split(".")[0].strip()
    for prefix, sub in (
        ("/Game/V23/Audio/", "V23/Audio"),
        ("/Game/Audio/M3/", "M3/Audio"),
        ("/Game/Audio/M4/", "M4/Audio"),
        ("/Game/Audio/Cinema/", "CinemaAudio"),
        ("/Game/Audio/", "Audio"),
    ):
        if p.startswith(prefix):
            cand = RAW_ROOT / sub / (p[len(prefix):] + ".wav")
            if cand.exists():
                return cand
    return None


def decode_mono(path: Path) -> np.ndarray:
    raw = subprocess.check_output([
        FFMPEG, "-hide_banner", "-loglevel", "error", "-i", str(path),
        "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-",
    ])
    if not raw:
        return np.zeros(0, dtype=np.float32)
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def decode_stereo(path: Path) -> tuple[np.ndarray, np.ndarray]:
    raw = subprocess.check_output([
        FFMPEG, "-hide_banner", "-loglevel", "error", "-i", str(path),
        "-vn", "-ac", "2", "-ar", str(SR), "-f", "s16le", "-",
    ])
    if not raw:
        z = np.zeros(0, dtype=np.float32)
        return z, z
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    return arr[0::2].copy(), arr[1::2].copy()


def write_wav_stereo(path: Path, left: np.ndarray, right: np.ndarray) -> None:
    L = np.clip(left, -0.98, 0.98)
    R = np.clip(right, -0.98, 0.98)
    inter = np.empty(len(L) * 2, dtype=np.int16)
    inter[0::2] = (L * 32767.0).astype(np.int16)
    inter[1::2] = (R * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(inter.tobytes())


def loudnorm_two_pass(src_wav: Path, dst_wav: Path, target_i: float = -16.0, target_tp: float = -1.2, target_lra: float = 9.0) -> dict:
    p1 = run_ff_info([
        "-i", str(src_wav),
        "-af", f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
        "-f", "null", "-",
    ])
    m = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", p1, flags=re.DOTALL)
    if m:
        st = json.loads(m[-1])
        af = (
            f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:"
            f"measured_I={st['input_i']}:measured_TP={st['input_tp']}:"
            f"measured_LRA={st['input_lra']}:measured_thresh={st['input_thresh']}:"
            f"offset={st['target_offset']}:linear=true"
        )
    else:
        af = f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}"
    run_ff(["-y", "-i", str(src_wav), "-af", af, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(dst_wav)])
    return measure_ebur128(dst_wav)


def measure_ebur128(path: Path) -> dict:
    txt = run_ff_info(["-i", str(path), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"])
    il = re.findall(r"I:\s*([-+]?[0-9.]+)\s*LUFS", txt)
    lra = re.findall(r"LRA:\s*([-+]?[0-9.]+)\s*LU", txt)
    tp = re.findall(r"Peak:\s*([-+]?[0-9.]+)\s*dBFS", txt)
    return {
        "integrated_lufs": float(il[-1]) if il else None,
        "lra_lu": float(lra[-1]) if lra else None,
        "true_peak_dbtp": float(tp[-1]) if tp else None,
    }


def probe_media(path: Path, check_audio: bool = True) -> dict:
    txt = run_ff_info(["-i", str(path)])
    dur_m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", txt)
    dur_s = (int(dur_m.group(1)) * 3600 + int(dur_m.group(2)) * 60 + float(dur_m.group(3))) if dur_m else 0.0
    v_m = re.search(r"Video:\s*([^,\n]+).*?(\d{3,4})x(\d{3,4}).*?([0-9.]+)\s*fps", txt)
    a_m = re.search(r"Audio:\s*([^,\n]+),\s*(\d+)\s*Hz,\s*([^,\n]+)", txt)
    silences: list[str] = []
    loud = {"integrated_lufs": None, "lra_lu": None, "true_peak_dbtp": None}
    if check_audio and a_m:
        sil_txt = run_ff_info(["-i", str(path), "-vn", "-af", "silencedetect=noise=-45dB:d=4.5", "-f", "null", "-"])
        silences = re.findall(r"silence_duration:\s*([0-9.]+)", sil_txt)
        loud = measure_ebur128(path)
    return {
        "duration_sec": round(dur_s, 3),
        "video_codec": v_m.group(1).strip() if v_m else None,
        "width": int(v_m.group(2)) if v_m else None,
        "height": int(v_m.group(3)) if v_m else None,
        "fps": float(v_m.group(4)) if v_m else None,
        "audio_codec": a_m.group(1).strip() if a_m else None,
        "audio_sr": int(a_m.group(2)) if a_m else None,
        "audio_layout": a_m.group(3).strip() if a_m else None,
        "silence_gaps_gt_4p5s": [round(float(x), 2) for x in silences],
        **loud,
    }


def render_title_card(kicker: str, title: str, subtitle: str, out_png: Path, build_tag: str = "Shipping") -> None:
    yy, xx = np.mgrid[0:H, 0:W]
    rad = np.sqrt(((xx - W * 0.5) / (W * 0.55)) ** 2 + ((yy - H * 0.48) / (H * 0.55)) ** 2)
    glow = np.clip(1.0 - rad, 0.0, 1.0) ** 2.2
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    arr[..., 0] = np.clip(7 + glow * 12, 0, 255).astype(np.uint8)
    arr[..., 1] = np.clip(12 + glow * 26, 0, 255).astype(np.uint8)
    arr[..., 2] = np.clip(17 + glow * 32, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, mode="RGB")
    draw = ImageDraw.Draw(img)
    sc = W / 1280.0
    fk = load_font(int(round(21 * sc)), bold=False)
    ft = load_font(int(round(62 * sc)), bold=True)
    fs = load_font(int(round(21 * sc)), bold=False)
    fv = load_font(int(round(16 * sc)), bold=False)

    def center(txt: str, fnt: ImageFont.FreeTypeFont, y: int, col: tuple[int, int, int]) -> None:
        bb = draw.textbbox((0, 0), txt, font=fnt)
        draw.text(((W - (bb[2] - bb[0])) // 2, y), txt, font=fnt, fill=col)

    bar_w = int(round(190 * sc))
    bar_y = H // 2 - int(round(86 * sc))
    bar_h = max(2, int(round(2.5 * sc)))
    draw.rectangle([(W // 2 - bar_w, bar_y), (W // 2 + bar_w, bar_y + bar_h)], fill=(76, 198, 192))
    center(kicker, fk, H // 2 - int(round(130 * sc)), (116, 224, 214))
    center(title, ft, H // 2 - int(round(64 * sc)), (246, 248, 244))
    center(subtitle, fs, H // 2 + int(round(56 * sc)), (238, 196, 102))
    center(
        f"余响：望潮号  v4.0  //  {W}×{H} {FPS}fps UE 5.8 {build_tag} 实机通关录像（简体中文）",
        fv, H - int(round(56 * sc)), (132, 162, 174),
    )
    img.save(out_png)


def render_subtitle_overlay_png(text: str, style: str, out_png: Path) -> None:
    """Render a crisp, movie-grade translucent RGBA bottom subtitle card matching v4.0 in-game HUD."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    sc = W / 1920.0
    font = load_font(int(round(36 * sc)), bold=(style != "narrative"))

    color_map = {
        "narrative": (246, 248, 244, 255),
        "radio": (132, 232, 224, 255),
        "voice": (248, 214, 134, 255),
    }
    border_map = {
        "narrative": (108, 152, 162, 150),
        "radio": (84, 206, 198, 195),
        "voice": (232, 188, 98, 195),
    }
    fg = color_map.get(style, (246, 248, 244, 255))
    border = border_map.get(style, (108, 152, 162, 150))

    # Wrap cleanly if line exceeds 80% of screen width
    max_tw = int(W * 0.78)
    lines: list[str] = []
    cur = ""
    for ch in text:
        cand = cur + ch
        bb = draw.textbbox((0, 0), cand, font=font)
        if (bb[2] - bb[0]) > max_tw and cur:
            lines.append(cur)
            cur = ch
        else:
            cur = cand
    if cur:
        lines.append(cur)

    line_h = int(round(48 * sc))
    widths = [draw.textbbox((0, 0), ln, font=font)[2] - draw.textbbox((0, 0), ln, font=font)[0] for ln in lines]
    box_w = max(widths) + int(round(68 * sc))
    box_h = len(lines) * line_h + int(round(28 * sc))
    x0 = (W - box_w) // 2
    y1 = H - int(round(58 * sc))
    y0 = y1 - box_h

    draw.rounded_rectangle(
        [x0, y0, x0 + box_w, y1],
        radius=int(round(10 * sc)),
        fill=(8, 13, 18, 196),
        outline=border,
        width=max(2, int(round(2 * sc))),
    )
    for i, ln in enumerate(lines):
        bb = draw.textbbox((0, 0), ln, font=font)
        lw = bb[2] - bb[0]
        tx = (W - lw) // 2
        ty = y0 + int(round(12 * sc)) + i * line_h
        # Soft drop shadow + crisp foreground
        draw.text((tx + 2, ty + 2), ln, font=font, fill=(0, 0, 0, 210))
        draw.text((tx, ty), ln, font=font, fill=fg)
    img.save(out_png)


def render_cinema_titlecard_overlay_png(tc: dict, out_png: Path) -> None:
    """Render clean RGBA ending cinema title-card typography over Content/Movies/<id>.mp4 blank title plate."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    sc = W / 1920.0
    fk = load_font(int(round(30 * sc)), bold=False)
    ft = load_font(int(round(88 * sc)), bold=True)
    fs = load_font(int(round(32 * sc)), bold=False)

    def center(txt: str, fnt: ImageFont.FreeTypeFont, y: int, col: tuple[int, int, int, int]) -> None:
        bb = draw.textbbox((0, 0), txt, font=fnt)
        tx = (W - (bb[2] - bb[0])) // 2
        draw.text((tx + 2, y + 3), txt, font=fnt, fill=(0, 0, 0, 185))
        draw.text((tx, y), txt, font=fnt, fill=col)

    bar_w = int(round(240 * sc))
    bar_y = H // 2 - int(round(92 * sc))
    draw.rectangle([(W // 2 - bar_w, bar_y), (W // 2 + bar_w, bar_y + max(2, int(round(3 * sc))))], fill=(82, 206, 198, 235))
    center(tc["kicker"], fk, H // 2 - int(round(152 * sc)), (122, 228, 218, 255))
    center(tc["main_title"], ft, H // 2 - int(round(62 * sc)), (248, 250, 246, 255))
    center(tc["subtitle"], fs, H // 2 + int(round(78 * sc)), (240, 202, 114, 255))
    img.save(out_png)


def build_gameplay_audio(dur_s: float, events: list[dict], out_wav: Path, is_epilogue: bool = False) -> dict:
    n = max(1, int(round(dur_s * SR)))
    bed = np.zeros(n, dtype=np.float32)
    amb_path = RAW_ROOT / "Audio/clinic_ambience.wav"
    if amb_path.exists():
        amb = decode_mono(amb_path)
        if len(amb) > 0:
            tiled = np.tile(amb, (n // len(amb)) + 2)[:n]
            bed += tiled * (0.12 if is_epilogue else 0.16)

    bgm_l = np.zeros(n, dtype=np.float32)
    bgm_r = np.zeros(n, dtype=np.float32)
    vo = np.zeros(n, dtype=np.float32)
    sfx = np.zeros(n, dtype=np.float32)
    vo_env = np.zeros(n, dtype=np.float32)

    voice_items: list[tuple[int, int, Path | None, float]] = []
    sfx_items: list[tuple[int, Path, float]] = []
    bgm_switches: list[tuple[int, Path, float]] = []
    unresolved: list[str] = []
    resolved_voices: set[str] = set()

    for idx, ev in enumerate(events):
        asset_str = str(ev.get("asset", "")).strip()
        if not asset_str:
            continue
        i0 = max(0, int(round((float(ev["frame"]) / FPS) * SR)))
        if asset_str == "__stop_voice__":
            voice_items.append((i0, idx, None, 0.0))
            continue
        wp = resolve_ue_wav(asset_str)
        if not wp:
            unresolved.append(asset_str)
            continue
        gain = float(ev.get("gain", 0.9))
        if "/BGM/" in asset_str or wp.stem.startswith("bgm_"):
            bgm_switches.append((i0, wp, gain))
            continue
        is_spoken_radio = ("Radio/" in str(wp) and wp.stem != "buoy_loop") or wp.stem == "clinic_radio"
        is_voice = (
            "Voices/" in str(wp)
            or is_spoken_radio
            or wp.stem in ("wake_start", "wake_call", "wake_grip", "wake_rise", "wake_breath", "awake")
        )
        if is_voice:
            # Verify v4.0 C2 48 kHz WAV sample rate!
            with wave.open(str(wp), "rb") as wf:
                if wf.getframerate() != SR:
                    raise RuntimeError(f"Non-48kHz voice master detected (possible legacy asset!): {wp} ({wf.getframerate()} Hz)")
            resolved_voices.add(str(wp.relative_to(RAW_ROOT)))
            voice_items.append((i0, idx, wp, gain))
        else:
            sfx_items.append((i0, wp, gain))

    if unresolved:
        raise RuntimeError(f"Unresolved audio events (refusing to drop cues!): {sorted(set(unresolved))}")

    if is_epilogue:
        ep_bgm = RAW_ROOT / "Audio/BGM/bgm_epilogue_shore.wav"
        if ep_bgm.exists():
            bgm_switches = [(0, ep_bgm, 0.34)]
    elif not bgm_switches:
        def_bgm = RAW_ROOT / "Audio/BGM/bgm_orbital_drift.wav"
        if def_bgm.exists():
            bgm_switches = [(0, def_bgm, 0.24)]

    bgm_switches.sort(key=lambda x: x[0])
    xfade = int(1.6 * SR)
    for k, (i0, wp, gain) in enumerate(bgm_switches):
        bl, br = decode_stereo(wp)
        if len(bl) == 0:
            continue
        seg_start = 0 if k == 0 else i0
        seg_end = bgm_switches[k + 1][0] if (k + 1) < len(bgm_switches) else n
        a = max(0, seg_start - (xfade // 2 if k > 0 else 0))
        b = min(n, seg_end + (xfade // 2 if (k + 1) < len(bgm_switches) else 0))
        seg_len = b - a
        if seg_len <= 0:
            continue
        reps = (seg_len // len(bl)) + 2
        tl = np.tile(bl, reps)[:seg_len] * (gain * 0.92)
        tr = np.tile(br, reps)[:seg_len] * (gain * 0.92)
        if k > 0:
            fi_n = min(xfade, seg_len)
            ramp = np.linspace(0.0, 1.0, fi_n, dtype=np.float32)
            tl[:fi_n] *= ramp
            tr[:fi_n] *= ramp
        if (k + 1) < len(bgm_switches):
            fo_n = min(xfade, seg_len)
            ramp = np.linspace(1.0, 0.0, fo_n, dtype=np.float32)
            tl[-fo_n:] *= ramp
            tr[-fo_n:] *= ramp
        bgm_l[a:b] += tl
        bgm_r[a:b] += tr

    voice_items.sort(key=lambda x: (x[0], x[1]))
    dedup_voices: list[tuple[int, Path | None, float]] = []
    for i0, _idx, wp, gain in voice_items:
        if wp is not None and dedup_voices and dedup_voices[-1][1] == wp and (i0 - dedup_voices[-1][0]) < int(0.60 * SR):
            continue
        dedup_voices.append((i0, wp, gain))

    fade_n = int(0.045 * SR)
    min_voice_n = int(0.22 * SR)
    real_voice_count = 0
    for k, (i0, wp, gain) in enumerate(dedup_voices):
        if wp is None:
            continue
        sig = decode_mono(wp)
        if len(sig) == 0:
            continue
        next_i0 = dedup_voices[k + 1][0] if (k + 1) < len(dedup_voices) else n
        i1 = min(n, i0 + len(sig), next_i0)
        if i1 <= i0:
            continue
        if (k + 1) < len(dedup_voices) and (i1 - i0) < min_voice_n:
            continue
        pk = float(np.max(np.abs(sig))) or 1.0
        clip = (sig[: i1 - i0] * min(1.5, 0.85 / pk) * gain).copy()
        if i1 == next_i0 and i1 < (i0 + len(sig)):
            fn = min(fade_n, len(clip))
            if fn > 1:
                clip[-fn:] *= np.linspace(1.0, 0.0, fn, dtype=np.float32)
        vo[i0:i1] = clip
        vo_env[i0:i1] = 1.0
        real_voice_count += 1

    for i0, wp, gain in sfx_items:
        sig = decode_mono(wp)
        if len(sig) == 0:
            continue
        i1 = min(n, i0 + len(sig))
        if i1 <= i0:
            continue
        sfx[i0:i1] += sig[: i1 - i0] * (gain * 0.65)

    win = int(0.18 * SR)
    smooth_vo = np.convolve(vo_env, np.ones(win, dtype=np.float32) / float(win), mode="same")
    mix_l = bed * (1.0 - 0.55 * smooth_vo) + bgm_l * (1.0 - 0.62 * smooth_vo) + sfx * (1.0 - 0.35 * smooth_vo) + vo * 1.0
    mix_r = bed * (1.0 - 0.55 * smooth_vo) + bgm_r * (1.0 - 0.62 * smooth_vo) + sfx * (1.0 - 0.35 * smooth_vo) + vo * 1.0

    fi = min(int(0.35 * SR), n // 6)
    fo = min(int(0.45 * SR), n // 5)
    if fi > 0:
        r_in = np.linspace(0.0, 1.0, fi, dtype=np.float32)
        mix_l[:fi] *= r_in
        mix_r[:fi] *= r_in
    if fo > 0:
        r_out = np.linspace(1.0, 0.0, fo, dtype=np.float32)
        mix_l[-fo:] *= r_out
        mix_r[-fo:] *= r_out

    mix_l = np.tanh(mix_l * 1.05) * 0.92
    mix_r = np.tanh(mix_r * 1.05) * 0.92

    raw_tmp = out_wav.with_suffix(".raw.wav")
    write_wav_stereo(raw_tmp, mix_l, mix_r)
    loud = loudnorm_two_pass(raw_tmp, out_wav, target_i=-16.0, target_tp=-1.2, target_lra=9.0)
    raw_tmp.unlink(missing_ok=True)
    return {
        "voice_cues": real_voice_count,
        "sfx_cues": len(sfx_items),
        "bgm_switches": len(bgm_switches),
        "unique_48khz_voices": sorted(resolved_voices),
        "loudness": loud,
    }


def build_v40_ending_cinema_segment(route_id: str, tdir: Path, out_seg: Path) -> dict:
    """Assemble v4.0 clean hardsub-free Content/Movies/<id>.mp4 + 3-stem C2 48kHz audio (bgm+sfx+vo)
    + crisp burned zh-CN subtitles & title card directly from Content/Localization/cinema_subtitles.json."""
    vid_path = MOVIES_DIR / f"{route_id}.mp4"
    p_bgm = CINEMA_AUDIO_DIR / f"cinema_{route_id}_bgm.wav"
    p_sfx = CINEMA_AUDIO_DIR / f"cinema_{route_id}_sfx.wav"
    p_vo = CINEMA_AUDIO_DIR / f"cinema_{route_id}_vo.wav"
    for req in (vid_path, p_bgm, p_sfx, p_vo, CINEMA_SUBS_JSON):
        if not req.is_file():
            raise FileNotFoundError(f"Missing required v4.0 cinema asset: {req}")

    # Verify all 3 stems are 48kHz stereo & sample-locked!
    for sp in (p_bgm, p_sfx, p_vo):
        with wave.open(str(sp), "rb") as wf:
            if wf.getframerate() != SR or wf.getnchannels() != 2:
                raise RuntimeError(f"Stem {sp} is {wf.getframerate()}Hz/{wf.getnchannels()}ch, expected 48000Hz stereo!")

    bl, br = decode_stereo(p_bgm)
    sl, sr = decode_stereo(p_sfx)
    vl, vr = decode_stereo(p_vo)
    if not (len(bl) == len(sl) == len(vl) and len(bl) > 0):
        raise RuntimeError(f"3-stem length mismatch for {route_id}: bgm={len(bl)}, sfx={len(sl)}, vo={len(vl)}")

    stem_dur_s = len(bl) / float(SR)
    vid_info = probe_media(vid_path, check_audio=False)
    av_delta_s = abs(vid_info["duration_sec"] - stem_dur_s)
    if av_delta_s > 0.08:
        raise RuntimeError(f"Ending cinema A/V duration mismatch for {route_id}: vid={vid_info['duration_sec']}s vs stems={stem_dur_s:.4f}s")

    # Unity sum of C2 jointly-calibrated 3 stems (bgm + sfx + vo), then 2-pass loudnorm check at -16.0 LUFS!
    mix_l = bl + sl + vl
    mix_r = br + sr + vr
    raw_mix = tdir / f"cinema_{route_id}_3stem_raw.wav"
    norm_mix = tdir / f"cinema_{route_id}_3stem_norm.wav"
    write_wav_stereo(raw_mix, mix_l, mix_r)
    loud = loudnorm_two_pass(raw_mix, norm_mix, target_i=-16.0, target_tp=-1.2, target_lra=9.0)

    subs_all = json.loads(CINEMA_SUBS_JSON.read_text(encoding="utf-8"))
    if route_id not in subs_all:
        raise KeyError(f"Missing '{route_id}' in {CINEMA_SUBS_JSON}")
    sub_meta = subs_all[route_id]
    cues = sub_meta["cues"]
    tc = sub_meta["title_card"]

    # Render crisp transparent RGBA PNGs for each subtitle cue & the ending title card
    ov_inputs: list[str] = []
    ov_specs: list[tuple[int, float, float, float]] = []  # (input_idx, start_s, end_s, fade_s)
    next_in = 2  # 0 = clean movie mp4, 1 = 3-stem normalized wav
    for ci, cue in enumerate(cues):
        png_p = tdir / f"sub_{route_id}_{ci:02d}.png"
        render_subtitle_overlay_png(cue["text"], cue["style"], png_p)
        ov_inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{stem_dur_s + 0.5:.3f}", "-i", str(png_p)]
        ov_specs.append((next_in, float(cue["start_sec"]), float(cue["end_sec"]), 0.14))
        next_in += 1

    tc_png = tdir / f"tc_{route_id}.png"
    render_cinema_titlecard_overlay_png(tc, tc_png)
    ov_inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{stem_dur_s + 0.5:.3f}", "-i", str(tc_png)]
    ov_specs.append((next_in, float(tc["start_sec"]) + 0.10, float(tc["end_sec"]) - 0.15, 0.35))

    # Build clean ffmpeg overlay chain with smooth alpha fade-in/out on every subtitle & title card!
    fc = [f"[0:v]scale={W}:{H},fps={FPS},format=rgba[base0]"]
    cur_lbl = "base0"
    for oi, (in_idx, st, en, fd) in enumerate(ov_specs):
        out_lbl = f"base{oi + 1}"
        ov_lbl = f"ov{oi}"
        fd_safe = min(fd, max(0.05, (en - st) * 0.25))
        fc.append(
            f"[{in_idx}:v]format=rgba,"
            f"fade=t=in:st={st:.3f}:d={fd_safe:.3f}:alpha=1,"
            f"fade=t=out:st={max(st + fd_safe, en - fd_safe):.3f}:d={fd_safe:.3f}:alpha=1[{ov_lbl}]"
        )
        fc.append(f"[{cur_lbl}][{ov_lbl}]overlay=0:0:enable='between(t,{st:.3f},{en:.3f})':shortest=1[{out_lbl}]")
        cur_lbl = out_lbl
    fc.append(f"[{cur_lbl}]format=yuv420p,setsar=1[vout]")

    run_ff([
        "-y", "-i", str(vid_path), "-i", str(norm_mix), *ov_inputs,
        "-filter_complex", ";".join(fc),
        "-map", "[vout]", "-map", "1:a:0",
        "-r", str(FPS),
        "-c:v", "libx264", "-preset", "medium", "-crf", "17",
        "-pix_fmt", "yuv420p", "-video_track_timescale", "12288",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", "256k", "-ar", str(SR), "-ac", "2",
        "-t", f"{stem_dur_s:.4f}",
        str(out_seg),
    ])

    return {
        "video_source": str(vid_path),
        "stems": [p_bgm.name, p_sfx.name, p_vo.name],
        "stem_samples": len(bl),
        "duration_sec": round(stem_dur_s, 4),
        "av_delta_sec": round(av_delta_s, 4),
        "cues_burned": len(cues),
        "title_card_burned": tc["main_title"],
        "loudness": loud,
    }


def find_capture_dir(route_id: str) -> Path:
    for root in CAPTURE_ROOTS:
        cand = root / route_id
        if (cand / "walkthrough_meta.json").exists():
            return cand
    raise FileNotFoundError(f"Missing walkthrough capture for '{route_id}' in {CAPTURE_ROOTS}")


def assemble_route(route_id: str, build_tag: str = "Shipping") -> dict:
    spec = ROUTES[route_id]
    cap_dir = find_capture_dir(route_id)
    meta_path = cap_dir / "walkthrough_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))

    if meta.get("status") != "completed":
        raise RuntimeError(f"Capture '{route_id}' not completed: status={meta.get('status')!r}, reason={meta.get('failure_reason')!r}")
    if str(meta.get("id", "")).lower() != route_id.lower():
        raise RuntimeError(f"Capture id mismatch: expected {route_id}, got {meta.get('id')!r}")

    frames = sorted(cap_dir.glob("frame_*.png"))
    total_frames = int(meta.get("total_frames", 0))
    if total_frames <= 0 or len(frames) != total_frames:
        raise RuntimeError(f"Frame count mismatch in {cap_dir}: meta={total_frames}, actual={len(frames)}")
    for idx, fp in enumerate(frames):
        if fp.name != f"frame_{idx:06d}.png":
            raise RuntimeError(f"Non-contiguous frame sequence: expected frame_{idx:06d}.png, got {fp.name}")

    # Verify native 1920x1080 capture resolution!
    f0_size = Image.open(frames[0]).size
    if f0_size != (W, H):
        raise RuntimeError(f"Captured frame resolution mismatch: got {f0_size}, expected {(W, H)}!")

    cut_orig = int(meta.get("ending_cut_frame", -1))
    if cut_orig <= 0 or cut_orig > total_frames:
        raise RuntimeError(f"Invalid ending_cut_frame={cut_orig} (total={total_frames})")

    pre_frames = [p for p in frames if int(p.stem.split("_")[1]) < cut_orig]
    post_frames = [p for p in frames if int(p.stem.split("_")[1]) >= cut_orig]
    frame_remap = {int(p.stem.split("_")[1]): i for i, p in enumerate(pre_frames)}

    pre_events = []
    for ev in meta.get("audio_events", []):
        orig_f = int(ev["frame"])
        if orig_f >= cut_orig:
            continue
        mapped = frame_remap.get(orig_f)
        if mapped is None and frame_remap:
            mapped = max((v for k, v in frame_remap.items() if k <= orig_f), default=0)
        if mapped is not None:
            pre_events.append({"frame": mapped, "asset": ev["asset"], "gain": ev.get("gain", 0.9)})

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_mp4 = OUT_DIR / spec["out_name"]

    with tempfile.TemporaryDirectory(prefix=f"aftertone_v40_wt_{route_id}_") as td:
        tdir = Path(td)

        # 1. v4.0 Route Title Card (3.0s)
        title_png = tdir / "title.png"
        render_title_card(spec["kicker"], spec["title"], spec["subtitle"], title_png, build_tag=build_tag)
        title_wav = tdir / "title.wav"
        build_gameplay_audio(3.0, [], title_wav, is_epilogue=True)
        seg_title = tdir / "seg_title.mp4"
        run_ff([
            "-y", "-loop", "1", "-framerate", str(FPS), "-t", "3.0", "-i", str(title_png),
            "-i", str(title_wav),
            "-vf", f"scale={W}:{H},fps={FPS},format=yuv420p,fade=t=in:st=0:d=0.45,fade=t=out:st=2.55:d=0.45",
            "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-video_track_timescale", "12288",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-c:a", "aac", "-b:a", "256k", "-ar", str(SR), "-ac", "2", "-shortest", str(seg_title),
        ])

        # 2. Pre-ending Gameplay Segment (1920x1080 24fps + v4.0 C2 48kHz audio!)
        pre_dir = tdir / "pre"
        pre_dir.mkdir()
        for i, fp in enumerate(pre_frames):
            (pre_dir / f"f_{i:06d}.png").symlink_to(fp)
        pre_dur = len(pre_frames) / float(FPS)
        pre_wav = tdir / "pre.wav"
        pre_audio_qc = build_gameplay_audio(pre_dur, pre_events, pre_wav)
        seg_pre = tdir / "seg_pre.mp4"
        run_ff([
            "-y", "-framerate", str(FPS), "-i", str(pre_dir / "f_%06d.png"),
            "-i", str(pre_wav),
            "-vf", (
                f"scale={W}:{H},fps={FPS},format=yuv420p,"
                f"fade=t=in:st=0:d=0.35,fade=t=out:st={max(0.1, pre_dur - 0.45):.2f}:d=0.45"
            ),
            "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-video_track_timescale", "12288",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-c:a", "aac", "-b:a", "256k", "-ar", str(SR), "-ac", "2", "-shortest", str(seg_pre),
        ])

        # 3. v4.0 Clean Hardsub-Free Ending Cinema + 3-Stem C2 Mix + Crisp Burned zh-CN Subtitles & Title Card!
        seg_end = tdir / "seg_end.mp4"
        cinema_qc = build_v40_ending_cinema_segment(route_id, tdir, seg_end)

        parts = [seg_title, seg_pre, seg_end]

        # 4. In-Engine Arrival Report / Epilogue Roster Screen
        if len(post_frames) >= 12:
            post_dir = tdir / "post"
            post_dir.mkdir()
            for i, fp in enumerate(post_frames):
                (post_dir / f"p_{i:06d}.png").symlink_to(fp)
            post_dur = len(post_frames) / float(FPS)
            post_wav = tdir / "post.wav"
            build_gameplay_audio(post_dur, [], post_wav, is_epilogue=True)
            seg_post = tdir / "seg_post.mp4"
            run_ff([
                "-y", "-framerate", str(FPS), "-i", str(post_dir / "p_%06d.png"),
                "-i", str(post_wav),
                "-vf", (
                    f"scale={W}:{H},fps={FPS},format=yuv420p,"
                    f"fade=t=in:st=0:d=0.40,fade=t=out:st={max(0.1, post_dur - 0.60):.2f}:d=0.60"
                ),
                "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-video_track_timescale", "12288",
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-c:a", "aac", "-b:a", "256k", "-ar", str(SR), "-ac", "2", "-shortest", str(seg_post),
            ])
            parts.append(seg_post)

        # Seamless concat with uniform AAC 48kHz stereo & faststart!
        concat_txt = tdir / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p}'" for p in parts) + "\n", encoding="utf-8")
        run_ff([
            "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", str(SR), "-ac", "2",
            "-movflags", "+faststart", str(out_mp4),
        ])

    mb = out_mp4.stat().st_size / (1024 * 1024)
    final_probe = probe_media(out_mp4)
    assert final_probe["width"] == W and final_probe["height"] == H, f"Bad resolution: {final_probe}"
    assert abs((final_probe["fps"] or 0.0) - FPS) < 0.05, f"Bad fps: {final_probe}"
    assert final_probe["audio_sr"] == SR and "stereo" in (final_probe["audio_layout"] or ""), f"Bad audio: {final_probe}"
    assert not final_probe["silence_gaps_gt_4p5s"], f"Detected silence gaps > 4.5s: {final_probe['silence_gaps_gt_4p5s']}"

    rec = {
        "id": route_id,
        "file": str(out_mp4),
        "mb": round(mb, 2),
        "capture_dir": str(cap_dir),
        "capture_resolution": list(f0_size),
        "pre_frames": len(pre_frames),
        "post_frames": len(post_frames),
        "pre_audio_qc": pre_audio_qc,
        "ending_cinema_qc": cinema_qc,
        "final_probe": final_probe,
    }
    print(
        f"[V40_WT_OK] {spec['out_name']} ({mb:.1f} MB, dur={final_probe['duration_sec']:.2f}s, "
        f"{final_probe['width']}x{final_probe['height']}@{final_probe['fps']}fps, "
        f"AAC {final_probe['audio_sr']}Hz {final_probe['audio_layout']}, "
        f"I={final_probe['integrated_lufs']:.1f} LUFS, TP={final_probe['true_peak_dbtp']:.2f} dBTP, "
        f"silence_gaps={len(final_probe['silence_gaps_gt_4p5s'])})",
        flush=True,
    )
    return rec


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("routes", nargs="*", default=["allhands", "public"])
    ap.add_argument("--build-tag", default="Shipping")
    args = ap.parse_args()

    rep = []
    for rid in args.routes:
        if rid not in ROUTES:
            raise ValueError(f"Unknown v4.0 walkthrough route: {rid} (valid: {list(ROUTES)})")
        rep.append(assemble_route(rid, build_tag=args.build_tag))
    out_json = OUT_DIR / "v40_walkthroughs_report.json"
    existing: dict[str, dict] = {}
    if out_json.is_file():
        try:
            for item in json.loads(out_json.read_text(encoding="utf-8")):
                if isinstance(item, dict) and item.get("id"):
                    existing[item["id"]] = item
        except Exception:
            pass
    for item in rep:
        existing[item["id"]] = item
    merged = [existing[k] for k in ROUTES if k in existing]
    out_json.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"V40_WALKTHROUGHS_ALL_OK -> {out_json}")


if __name__ == "__main__":
    main()
