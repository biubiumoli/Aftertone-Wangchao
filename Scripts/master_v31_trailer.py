#!/usr/bin/env python3
"""Master the official v3.1.0 promotional trailer (1080p/24fps ~84s) and
the lightweight personal-website preview (720p/24fps ~35s) for AFTERTONE: WANGCHAO.

Combines:
- Studio cinema intro opening (original Qwen3-TTS voice & station reveal)
- Uncompressed 1080p/24fps UE 5.8 Metal GPU real-engine gameplay captures (v3.1 DemoCapture + v3.0 COM/02)
- Zero-spoiler 2.35:1-masked montage across the 7 ending cinema films
- Multi-act original 48 kHz soundtrack (bgm_orbital_drift -> bgm_crisis_pulse -> bgm_epilogue_shore)
  with frame-locked industrial Foley SFX and loudness-safe stereo mastering
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SR = 48000
FPS = 24
W, H = 1920, 1080

UE_ROOT = Path("/Users/luolingrui/codex_project/AftertoneUE")
MOVIES_DIR = UE_ROOT / "Content/Movies"
RAW_AUDIO = UE_ROOT / "RawAssets/Audio"
V23_AUDIO = UE_ROOT / "RawAssets/V23/Audio"
M3_SFX = UE_ROOT / "RawAssets/M3/Audio/SFX"
M4_SFX = UE_ROOT / "RawAssets/M4/Audio/SFX"
DEMO_ROOT = UE_ROOT / "Saved/V31/DemoCapture"
V300_A1 = UE_ROOT / "Saved/Cinema/v300_preview/01_A1线_全员生还真结局_八个签名.mp4"
OUT_DIR = UE_ROOT / "Saved/Cinema/v31_preview"
OUT_DIR.mkdir(parents=True, exist_ok=True)

OFFICIAL_MP4 = OUT_DIR / "Aftertone_v3.1.0_官方宣传短片_1080p.mp4"
WEB_PREVIEW_MP4 = OUT_DIR / "aftertone-preview.mp4"
QC_DIR = Path("/Users/luolingrui/.gemini/antigravity/brain/517a054f-a871-4729-89bf-f30e4af7c3db/scratch/trailer_qc")
QC_DIR.mkdir(parents=True, exist_ok=True)

FONT_PATHS = [
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    str(UE_ROOT / "Content/Fonts/AftertoneCJK.ttf"),
]


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    for fp in FONT_PATHS:
        if not Path(fp).exists():
            continue
        for idx in ((2, 1, 0) if bold else (0, 1, 2)):
            try:
                return ImageFont.truetype(fp, size, index=idx)
            except Exception:
                continue
    return ImageFont.load_default()


def run_ff(args: list[str]) -> None:
    res = subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", *args], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg failed:\n{' '.join(args)}\n{res.stderr[-2000:]}")


def read_wav_stereo(path: Path) -> np.ndarray:
    """Decode any WAV/MP4 audio track via ffmpeg to float32 stereo [-1, 1] at 48kHz."""
    cmd = [
        FFMPEG, "-hide_banner", "-loglevel", "error",
        "-i", str(path), "-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "pipe:1",
    ]
    res = subprocess.run(cmd, capture_output=True)
    if res.returncode != 0 or not res.stdout:
        return np.zeros((0, 2), dtype=np.float32)
    arr = np.frombuffer(res.stdout, dtype=np.float32)
    n = (len(arr) // 2) * 2
    return arr[:n].reshape(-1, 2).copy()


def read_media_audio_slice(path: Path, start_s: float, dur_s: float) -> np.ndarray:
    cmd = [
        FFMPEG, "-hide_banner", "-loglevel", "error",
        "-ss", f"{start_s:.3f}", "-t", f"{dur_s:.3f}",
        "-i", str(path), "-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "pipe:1",
    ]
    res = subprocess.run(cmd, capture_output=True)
    if res.returncode != 0 or not res.stdout:
        return np.zeros((int(dur_s * SR), 2), dtype=np.float32)
    arr = np.frombuffer(res.stdout, dtype=np.float32)
    n = (len(arr) // 2) * 2
    return arr[:n].reshape(-1, 2).copy()


def mix_at(dst: np.ndarray, src: np.ndarray, start_s: float, gain: float = 1.0, fade_in: float = 0.02, fade_out: float = 0.04) -> None:
    if len(src) == 0:
        return
    s0 = max(0, int(round(start_s * SR)))
    if s0 >= len(dst):
        return
    chunk = src[: len(dst) - s0].copy()
    if fade_in > 0:
        fi = min(len(chunk), int(fade_in * SR))
        if fi > 1:
            chunk[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)[:, None]
    if fade_out > 0:
        fo = min(len(chunk), int(fade_out * SR))
        if fo > 1:
            chunk[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)[:, None]
    dst[s0 : s0 + len(chunk)] += chunk * gain


def loop_fill(src: np.ndarray, target_samples: int) -> np.ndarray:
    if len(src) == 0:
        return np.zeros((target_samples, 2), dtype=np.float32)
    reps = (target_samples // len(src)) + 2
    out = np.tile(src, (reps, 1))[:target_samples].copy()
    return out


def synth_sub_boom(dur_s: float = 1.1, f0: float = 82.0, f1: float = 34.0) -> np.ndarray:
    n = int(dur_s * SR)
    t = np.linspace(0.0, dur_s, n, dtype=np.float32)
    freq = f0 * ((f1 / f0) ** (t / dur_s))
    phase = 2.0 * np.pi * np.cumsum(freq) / SR
    env = np.exp(-3.2 * t) * np.minimum(1.0, t / 0.015)
    sig = (np.sin(phase) * 0.85 + np.sin(phase * 2.0) * 0.15) * env
    return np.stack([sig, sig], axis=1).astype(np.float32)


def make_card_png(
    out_path: Path,
    eyebrow: str,
    title: str,
    subtitle: str = "",
    footer: str = "",
    accent: tuple[int, int, int] = (102, 206, 214),
    is_finale: bool = False,
) -> None:
    """Render an ultra-clean theatrical dark-space title card matching intro.mp4."""
    img = Image.new("RGB", (W, H), (6, 10, 14))
    # Subtle radial nebula vignette
    y_idx, x_idx = np.ogrid[:H, :W]
    dx = (x_idx - W * 0.5) / (W * 0.55)
    dy = (y_idx - H * 0.48) / (H * 0.55)
    dist2 = dx * dx + dy * dy
    glow = np.exp(-dist2 * 2.2)
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[..., 0] = 6 + glow * (14 if is_finale else 10)
    arr[..., 1] = 10 + glow * (26 if is_finale else 20)
    arr[..., 2] = 15 + glow * (34 if is_finale else 26)

    # Sparse crisp background stars
    rng = np.random.default_rng(42 if is_finale else abs(hash(title)) % 10000)
    for _ in range(95 if is_finale else 45):
        sx = int(rng.integers(24, W - 24))
        sy = int(rng.integers(24, H - 24))
        b = float(rng.uniform(45, 165))
        arr[sy, sx] = [b * 0.9, b * 0.96, b]
        if b > 125:
            arr[max(0, sy - 1) : min(H, sy + 2), sx] = [b * 0.5, b * 0.55, b * 0.6]
            arr[sy, max(0, sx - 1) : min(W, sx + 2)] = [b * 0.5, b * 0.55, b * 0.6]

    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    draw = ImageDraw.Draw(img)

    # Fine horizontal hairline accents
    cy = H // 2 - (38 if is_finale else 10)
    f_eye = load_font(22 if is_finale else 20, bold=False)
    f_title = load_font(78 if is_finale else 54, bold=True)
    f_sub = load_font(28 if is_finale else 24, bold=False)
    f_foot = load_font(22, bold=False)

    def draw_centered(text: str, y: int, font: ImageFont.FreeTypeFont, color: tuple[int, int, int]) -> None:
        if not text:
            return
        bb = draw.textbbox((0, 0), text, font=font)
        tw = bb[2] - bb[0]
        draw.text(((W - tw) // 2, y), text, font=font, fill=color)

    draw_centered(eyebrow, cy - (96 if is_finale else 70), f_eye, accent)
    draw_centered(title, cy - (26 if is_finale else 14), f_title, (238, 244, 248))

    # Subtle accent rule under title
    rw = 220 if is_finale else 140
    ry = cy + (78 if is_finale else 62)
    draw.rectangle([(W - rw) // 2, ry, (W + rw) // 2, ry + 2], fill=(accent[0] // 2, accent[1] // 2, accent[2] // 2))

    if subtitle:
        draw_centered(subtitle, ry + 26, f_sub, (182, 202, 214))
    if footer:
        draw_centered(footer, H - 118, f_foot, (148, 174, 190))

    img.save(out_path, "PNG")


def encode_card_clip(
    png_path: Path,
    out_mp4: Path,
    dur_s: float,
    fade_in: float = 0.35,
    fade_out: float = 0.35,
) -> None:
    vf = (
        f"scale={W}:{H},format=yuv420p,"
        f"fade=t=in:st=0:d={fade_in:.2f},"
        f"fade=t=out:st={max(0.05, dur_s - fade_out):.2f}:d={fade_out:.2f}"
    )
    run_ff([
        "-y", "-loop", "1", "-framerate", str(FPS), "-t", f"{dur_s:.3f}",
        "-i", str(png_path),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-an", str(out_mp4),
    ])


def encode_png_seq_clip(
    seq_dir: Path,
    out_mp4: Path,
    start_frame: int,
    num_frames: int,
    speed: float = 1.0,
    fade_in: float = 0.25,
    fade_out: float = 0.25,
) -> float:
    """Encode a slice of uncompressed 1080p PNGs from DemoCapture with optional speedup."""
    dur_s = (num_frames / FPS) / speed
    in_fps = FPS * speed
    vf = (
        f"scale={W}:{H}:flags=lanczos,format=yuv420p,"
        f"fade=t=in:st=0:d={fade_in:.2f},"
        f"fade=t=out:st={max(0.05, dur_s - fade_out):.2f}:d={fade_out:.2f}"
    )
    run_ff([
        "-y",
        "-framerate", f"{in_fps:.4f}",
        "-start_number", str(start_frame),
        "-i", str(seq_dir / "frame_%06d.png"),
        "-frames:v", str(num_frames),
        "-vf", vf,
        "-r", str(FPS),
        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
        "-an", str(out_mp4),
    ])
    return dur_s


def encode_video_slice(
    src_mp4: Path,
    out_mp4: Path,
    start_s: float,
    dur_s: float,
    hide_bottom_subs: bool = False,
    fade_in: float = 0.25,
    fade_out: float = 0.25,
) -> float:
    """Extract a clean 1080p/24fps video slice. When hide_bottom_subs=True, apply
    a sleek 2.35:1 theatrical widescreen mask shifted upward so burned-in ending
    spoiler subtitles at the bottom edge are 100% concealed."""
    filters = [f"scale={W}:{H}:flags=lanczos"]
    if hide_bottom_subs:
        # Crop top 824px (leaving out the bottom 256px subtitle zone cleanly!) and pad centered into 1080p widescreen
        filters.append("crop=1920:820:0:96,pad=1920:1080:0:130:black")
    filters.append("format=yuv420p")
    if fade_in > 0:
        filters.append(f"fade=t=in:st=0:d={fade_in:.2f}")
    if fade_out > 0:
        filters.append(f"fade=t=out:st={max(0.05, dur_s - fade_out):.2f}:d={fade_out:.2f}")
    run_ff([
        "-y", "-ss", f"{start_s:.3f}", "-t", f"{dur_s:.3f}", "-i", str(src_mp4),
        "-vf", ",".join(filters),
        "-r", str(FPS),
        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
        "-an", str(out_mp4),
    ])
    return dur_s


def concat_and_mux(
    clips: list[Path],
    audio_stereo: np.ndarray,
    out_mp4: Path,
    work_dir: Path,
    out_w: int = 1920,
    out_h: int = 1080,
    crf: int = 17,
    audio_bitrate: str = "192k",
) -> float:
    # Normalize audio gently so peak never clips (-1.0 dBFS ceiling)
    peak = float(np.max(np.abs(audio_stereo))) if len(audio_stereo) else 0.0
    if peak > 0.89:
        audio_stereo = audio_stereo * (0.89 / peak)
    wav_path = work_dir / "master_audio.wav"
    pcm = np.clip(audio_stereo * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    concat_txt = work_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{c.as_posix()}'" for c in clips), encoding="utf-8")

    vf_args = []
    if (out_w, out_h) != (W, H):
        vf_args = ["-vf", f"scale={out_w}:{out_h}:flags=lanczos"]

    run_ff([
        "-y",
        "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-i", str(wav_path),
        "-map", "0:v:0", "-map", "1:a:0",
        *vf_args,
        "-c:v", "libx264", "-preset", "slow", "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", audio_bitrate, "-ar", str(SR), "-ac", "2",
        "-movflags", "+faststart", "-shortest",
        str(out_mp4),
    ])
    return len(audio_stereo) / SR


def load_demo_events(name: str) -> list[tuple[int, str]]:
    p = DEMO_ROOT / name / "events.jsonl"
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            out.append((int(obj["frame"]), str(obj["event"])))
        except Exception:
            pass
    return out


def build_official_trailer() -> None:
    print("=== Building Official v3.1.0 1080p Theatrical Trailer ===")
    with tempfile.TemporaryDirectory(prefix="aftertone_trailer_") as td:
        tmp = Path(td)
        clips: list[Path] = []
        timeline: list[tuple[str, float, float]] = []  # (tag, start_s, dur_s)
        cur_t = 0.0

        def add_clip(tag: str, path: Path, dur_s: float) -> None:
            nonlocal cur_t
            clips.append(path)
            timeline.append((tag, cur_t, dur_s))
            cur_t += dur_s

        intro = MOVIES_DIR / "intro.mp4"

        # --- ACT I: Orbital Mystery Hook (original intro cinema + voice) ---
        c01 = tmp / "01_intro_orbit.mp4"
        d = encode_video_slice(intro, c01, 0.4, 9.2, hide_bottom_subs=False, fade_in=0.6, fade_out=0.25)
        add_clip("intro_1", c01, d)

        c02 = tmp / "02_intro_docking.mp4"
        d = encode_video_slice(intro, c02, 11.8, 3.6, hide_bottom_subs=False, fade_in=0.2, fade_out=0.2)
        add_clip("intro_2", c02, d)

        c03 = tmp / "03_intro_corridor.mp4"
        d = encode_video_slice(intro, c03, 27.0, 4.2, hide_bottom_subs=False, fade_in=0.2, fade_out=0.2)
        add_clip("intro_3", c03, d)

        c04 = tmp / "04_intro_vu_knock.mp4"
        d = encode_video_slice(intro, c04, 36.2, 5.4, hide_bottom_subs=False, fade_in=0.2, fade_out=0.35)
        add_clip("intro_4", c04, d)

        # Card 1: Premise
        card1_png = tmp / "card1.png"
        make_card_png(
            card1_png,
            "ORBITAL STATION WANGCHAO // 420 KM LEO",
            "一座报称全员撤离的孤站，却有回声",
            "第一人称近地轨道声学调查 · 真实物理实操 · 7 重归港结局",
        )
        c05 = tmp / "05_card1.mp4"
        encode_card_clip(card1_png, c05, 2.3, fade_in=0.35, fade_out=0.35)
        add_clip("card1", c05, 2.3)

        # --- ACT II: Acoustic Listening, 365nm UV Forensics & Deduction Board ---
        c06 = tmp / "06_com02_live.mp4"
        d = encode_video_slice(V300_A1, c06, 16.5, 3.0, hide_bottom_subs=False, fade_in=0.25, fade_out=0.2)
        add_clip("com02", c06, d)

        c07 = tmp / "07_demo_uv.mp4"
        d = encode_png_seq_clip(DEMO_ROOT / "demo_uv", c07, 0, 148, speed=1.15, fade_in=0.2, fade_out=0.25)
        add_clip("demo_uv", c07, d)

        c08 = tmp / "08_demo_deduce.mp4"
        d = encode_png_seq_clip(DEMO_ROOT / "demo_tab_deduce", c08, 12, 142, speed=1.15, fade_in=0.2, fade_out=0.3)
        add_clip("demo_tab_deduce", c08, d)

        # Card 2: Tactile Mechanics
        card2_png = tmp / "card2.png"
        make_card_png(
            card2_png,
            "V3.1 TACTILE MECHANICS // REAL CONSEQUENCES",
            "拒绝纯点击 · 每一台机械都有真实物理代价",
            "高压间歇喷汽窗 · 过载电弧黑灯 · 石墨摩擦拓印 · 消磁温控断电",
            accent=(232, 168, 92),
        )
        c09 = tmp / "09_card2.mp4"
        encode_card_clip(card2_png, c09, 2.1, fade_in=0.3, fade_out=0.3)
        add_clip("card2", c09, 2.1)

        # --- ACT III: 4 Hardcore Skill Mechanics Montage ---
        c10 = tmp / "10_demo_steam.mp4"
        d = encode_png_seq_clip(DEMO_ROOT / "demo_steam_valve", c10, 0, 173, speed=1.15, fade_in=0.2, fade_out=0.2)
        add_clip("demo_steam_valve", c10, d)

        c11 = tmp / "11_demo_breaker.mp4"
        d = encode_png_seq_clip(DEMO_ROOT / "demo_breaker_blackout", c11, 8, 147, speed=1.1, fade_in=0.15, fade_out=0.25)
        add_clip("demo_breaker_blackout", c11, d)

        c12 = tmp / "12_demo_copper.mp4"
        d = encode_png_seq_clip(DEMO_ROOT / "demo_copper_rub", c12, 0, 94, speed=1.05, fade_in=0.2, fade_out=0.2)
        add_clip("demo_copper_rub", c12, d)

        c13 = tmp / "13_demo_mag09.mp4"
        d = encode_png_seq_clip(DEMO_ROOT / "demo_mag09_overheat", c13, 0, 248, speed=1.35, fade_in=0.2, fade_out=0.3)
        add_clip("demo_mag09_overheat", c13, d)

        # Card 3: World Toys & Choices
        card3_png = tmp / "card3.png"
        make_card_png(
            card3_png,
            "10 INTERCONNECTED DECKS // 13 WORLD INTERACTIONS",
            "推开每一扇柜门 · 调准每一个轨道频点",
            "可切换舱灯 · 78° 铰链柜门 · 轨道 FM 收音机 · 第七苗圃水培喷雾",
            accent=(106, 214, 188),
        )
        c14 = tmp / "14_card3.mp4"
        encode_card_clip(card3_png, c14, 2.0, fade_in=0.3, fade_out=0.3)
        add_clip("card3", c14, 2.0)

        # --- ACT IV: Living World Toys + Zero-Spoiler 7-Ending Theatrical Montage ---
        # Show locker door + FM radio gliding onto 91.4 MHz against the 270 deg Earth
        c15 = tmp / "15_demo_toys_act1.mp4"
        d = encode_png_seq_clip(DEMO_ROOT / "demo_toys_act1", c15, 68, 180, speed=1.25, fade_in=0.2, fade_out=0.2)
        add_clip("demo_toys_act1", c15, d)

        c16 = tmp / "16_demo_toys_nursery.mp4"
        d = encode_png_seq_clip(DEMO_ROOT / "demo_toys_nursery", c16, 0, 112, speed=1.15, fade_in=0.2, fade_out=0.3)
        add_clip("demo_toys_nursery", c16, d)

        # Zero-spoiler 2.35:1 masked flashes from the 7 endings (no ending spoiler text visible!)
        end_shots = [
            ("end_ferry", MOVIES_DIR / "ferrynursery.mp4", 1.8, 1.85),
            ("end_dish", MOVIES_DIR / "public.mp4", 2.8, 1.85),
            ("end_hands", MOVIES_DIR / "lifeline.mp4", 16.5, 1.85),
            ("end_rocket", MOVIES_DIR / "redacted.mp4", 10.6, 1.85),
            ("end_reentry", MOVIES_DIR / "allhands.mp4", 2.0, 2.15),
        ]
        for idx, (etag, ep, est, edur) in enumerate(end_shots, start=17):
            cp = tmp / f"{idx:02d}_{etag}.mp4"
            d = encode_video_slice(ep, cp, est, edur, hide_bottom_subs=True, fade_in=0.18, fade_out=0.18)
            add_clip(etag, cp, d)

        # Finale Card
        finale_png = tmp / "card_finale.png"
        make_card_png(
            finale_png,
            "ORBITAL STATION WANGCHAO // 420 KM LEO",
            "余 响 ： 望 潮 号",
            "AFTERTONE : WANGCHAO  ·  v3.1.0 现已免费发布",
            footer="macOS Apple Silicon  |  Unreal Engine 5.8  |  itch.io · GitHub · 百度网盘",
            accent=(110, 214, 224),
            is_finale=True,
        )
        c22 = tmp / "22_finale.mp4"
        encode_card_clip(finale_png, c22, 4.4, fade_in=0.45, fade_out=0.75)
        add_clip("finale", c22, 4.4)

        # --- MASTER AUDIO MIX ---
        total_s = cur_t
        mix = np.zeros((int(math.ceil(total_s * SR)), 2), dtype=np.float32)
        tmap = {tag: (st, du) for tag, st, du in timeline}

        # 1) Intro original voice + cinematic mix for Act I (keeps Qwen3-TTS voice crystal clear!)
        mix_at(mix, read_media_audio_slice(intro, 0.4, 9.2), tmap["intro_1"][0], gain=0.92, fade_in=0.3, fade_out=0.2)
        mix_at(mix, read_media_audio_slice(intro, 11.8, 3.6), tmap["intro_2"][0], gain=0.88, fade_in=0.15, fade_out=0.2)
        mix_at(mix, read_media_audio_slice(intro, 27.0, 4.2), tmap["intro_3"][0], gain=0.92, fade_in=0.15, fade_out=0.2)
        mix_at(mix, read_media_audio_slice(intro, 36.2, 5.4), tmap["intro_4"][0], gain=0.96, fade_in=0.15, fade_out=0.3)

        # Sub-bass theatrical hits on title cards
        boom = synth_sub_boom(1.15, 76.0, 32.0)
        for ctag in ("card1", "card2", "card3", "finale"):
            mix_at(mix, boom, tmap[ctag][0], gain=0.42, fade_in=0.01, fade_out=0.2)

        # 2) Multi-act original BGM score
        bgm_pulse = read_wav_stereo(RAW_AUDIO / "BGM/bgm_crisis_pulse.wav")
        bgm_epilogue = read_wav_stereo(RAW_AUDIO / "BGM/bgm_epilogue_shore.wav")
        bgm_drift = read_wav_stereo(RAW_AUDIO / "BGM/bgm_orbital_drift.wav")

        # Subtle orbital drift bridge under Card 1 + COM/02 + UV + Deduce
        act2_start = tmap["card1"][0]
        act2_end = tmap["card2"][0] + 0.4
        mix_at(mix, loop_fill(bgm_drift, int((act2_end - act2_start) * SR)), act2_start, gain=0.42, fade_in=0.8, fade_out=1.0)

        # Tense crisis pulse driving the 4 hardcore skill mechanics
        act3_start = tmap["card2"][0]
        act3_end = tmap["card3"][0] + 0.6
        mix_at(mix, loop_fill(bgm_pulse, int((act3_end - act3_start) * SR)), act3_start, gain=0.48, fade_in=0.5, fade_out=1.2)

        # Emotional soaring epilogue theme across World Toys + 7-Ending Montage + Finale
        act4_start = tmap["card3"][0]
        act4_end = total_s
        mix_at(mix, loop_fill(bgm_epilogue, int((act4_end - act4_start) * SR)), act4_start, gain=0.56, fade_in=0.9, fade_out=1.8)

        # 3) Frame-locked real game Foley SFX hits for gameplay clips
        sfx_cache: dict[str, np.ndarray] = {}

        def get_sfx(p: Path) -> np.ndarray:
            k = str(p)
            if k not in sfx_cache:
                sfx_cache[k] = read_wav_stereo(p) if p.exists() else np.zeros((0, 2), dtype=np.float32)
            return sfx_cache[k]

        # UV clicks & lock
        mix_at(mix, get_sfx(V23_AUDIO / "sfx_flashlight_on.wav"), tmap["demo_uv"][0] + 1.15, gain=0.55)
        mix_at(mix, get_sfx(RAW_AUDIO / "SFX/sfx_duplex_lock.wav"), tmap["demo_uv"][0] + 3.4, gain=0.50)

        # Tab deduce clicks
        mix_at(mix, get_sfx(RAW_AUDIO / "SFX/sfx_rec_click.wav"), tmap["demo_tab_deduce"][0] + 1.1, gain=0.45)
        mix_at(mix, get_sfx(RAW_AUDIO / "SFX/sfx_duplex_lock.wav"), tmap["demo_tab_deduce"][0] + 2.0, gain=0.52)
        mix_at(mix, get_sfx(RAW_AUDIO / "SFX/sfx_duplex_lock.wav"), tmap["demo_tab_deduce"][0] + 3.7, gain=0.56)

        # Steam pushback + valve wrenching
        mix_at(mix, get_sfx(M3_SFX / "sfx_hyd_hiss.wav"), tmap["demo_steam_valve"][0] + 0.55, gain=0.72)
        mix_at(mix, get_sfx(M3_SFX / "sfx_hyd_flow.wav"), tmap["demo_steam_valve"][0] + 3.3, gain=0.55)

        # Breaker overload arc flash + trip
        mix_at(mix, get_sfx(M4_SFX / "sfx_breaker_trip.wav"), tmap["demo_breaker_blackout"][0] + 0.75, gain=0.82)
        mix_at(mix, get_sfx(RAW_AUDIO / "SFX/sfx_fuse_weld.wav"), tmap["demo_breaker_blackout"][0] + 0.85, gain=0.62)

        # Copper graphite rubbing
        for dt_rub in (0.8, 1.5, 2.2, 2.9):
            mix_at(mix, get_sfx(M4_SFX / "sfx_copper_rub.wav"), tmap["demo_copper_rub"][0] + dt_rub, gain=0.48)
        mix_at(mix, get_sfx(RAW_AUDIO / "SFX/sfx_duplex_lock.wav"), tmap["demo_copper_rub"][0] + 3.35, gain=0.48)

        # MAG/09 thermal warning + tape transport
        mix_at(mix, get_sfx(M4_SFX / "sfx_ohm_probe.wav"), tmap["demo_mag09_overheat"][0] + 3.85, gain=0.62)
        mix_at(mix, get_sfx(RAW_AUDIO / "SFX/sfx_rec_click.wav"), tmap["demo_mag09_overheat"][0] + 5.2, gain=0.50)

        # Toys: hinged door + FM radio lock + nursery mist
        mix_at(mix, get_sfx(V23_AUDIO / "sfx_airlock_open.wav"), tmap["demo_toys_act1"][0] + 0.3, gain=0.42)
        mix_at(mix, get_sfx(RAW_AUDIO / "SFX/sfx_duplex_lock.wav"), tmap["demo_toys_act1"][0] + 3.6, gain=0.48)
        mix_at(mix, get_sfx(M3_SFX / "sfx_hyd_hiss.wav"), tmap["demo_toys_nursery"][0] + 0.9, gain=0.35, fade_out=0.3)

        dur = concat_and_mux(clips, mix, OFFICIAL_MP4, tmp, out_w=1920, out_h=1080, crf=17, audio_bitrate="192k")
        print(f"OFFICIAL TRAILER DONE: {OFFICIAL_MP4} ({dur:.2f}s, {OFFICIAL_MP4.stat().st_size / 1048576:.2f} MB)")


def build_web_preview() -> None:
    print("=== Building ~35s Lightweight Personal Website Preview (720p) ===")
    with tempfile.TemporaryDirectory(prefix="aftertone_webprev_") as td:
        tmp = Path(td)
        clips: list[Path] = []
        timeline: list[tuple[str, float, float]] = []
        cur_t = 0.0

        def add_clip(tag: str, path: Path, dur_s: float) -> None:
            nonlocal cur_t
            clips.append(path)
            timeline.append((tag, cur_t, dur_s))
            cur_t += dur_s

        intro = MOVIES_DIR / "intro.mp4"

        # 0:00 - 0:04.2: Sunlit Wangchao orbital station (clean widescreen, zero burned-in subs!)
        p1 = tmp / "w01_orbit.mp4"
        add_clip("orbit", p1, encode_video_slice(intro, p1, 0.5, 4.2, hide_bottom_subs=True, fade_in=0.35, fade_out=0.2))

        # 0:04.2 - 0:09.2: [V] 365nm UV sweep reveal
        p2 = tmp / "w02_uv.mp4"
        add_clip("uv", p2, encode_png_seq_clip(DEMO_ROOT / "demo_uv", p2, 10, 136, speed=1.15, fade_in=0.2, fade_out=0.2))

        # 0:09.2 - 0:14.2: Steam pushback + handwheel crank
        p3 = tmp / "w03_steam.mp4"
        add_clip("steam", p3, encode_png_seq_clip(DEMO_ROOT / "demo_steam_valve", p3, 4, 168, speed=1.40, fade_in=0.18, fade_out=0.18))

        # 0:14.2 - 0:18.5: PWR/06 overload arc flash -> blackout -> pulsing crimson emergency light
        p4 = tmp / "w04_breaker.mp4"
        add_clip("breaker", p4, encode_png_seq_clip(DEMO_ROOT / "demo_breaker_blackout", p4, 12, 138, speed=1.35, fade_in=0.15, fade_out=0.2))

        # 0:18.5 - 0:23.0: MAG/09 spinning tape reels & thermal overheat
        p5 = tmp / "w05_mag09.mp4"
        add_clip("mag09", p5, encode_png_seq_clip(DEMO_ROOT / "demo_mag09_overheat", p5, 16, 170, speed=1.55, fade_in=0.18, fade_out=0.18))

        # 0:23.0 - 0:27.2: [Tab] Bézier contradiction linking
        p6 = tmp / "w06_deduce.mp4"
        add_clip("deduce", p6, encode_png_seq_clip(DEMO_ROOT / "demo_tab_deduce", p6, 20, 132, speed=1.30, fade_in=0.18, fade_out=0.2))

        # 0:27.2 - 0:32.0: 270° orbital Earth FM radio 91.4 MHz + Nursery mist greens
        p7 = tmp / "w07_radio.mp4"
        add_clip("radio", p7, encode_png_seq_clip(DEMO_ROOT / "demo_toys_act1", p7, 145, 100, speed=1.40, fade_in=0.18, fade_out=0.18))

        p8 = tmp / "w08_nursery.mp4"
        add_clip("nursery", p8, encode_png_seq_clip(DEMO_ROOT / "demo_toys_nursery", p8, 12, 92, speed=1.35, fade_in=0.18, fade_out=0.25))

        # 0:32.0 - 0:35.2: Clean title resolve
        end_png = tmp / "w_end.png"
        make_card_png(
            end_png,
            "AFTERTONE : WANGCHAO  //  v3.1.0",
            "余 响 ： 望 潮 号",
            "听觉破局 · 硬核实操 · 7 重归港结局",
            footer="macOS Apple Silicon 免费试玩",
            accent=(110, 214, 224),
            is_finale=True,
        )
        p9 = tmp / "w09_end.mp4"
        encode_card_clip(end_png, p9, 3.2, fade_in=0.35, fade_out=0.55)
        add_clip("end", p9, 3.2)

        total_s = cur_t
        mix = np.zeros((int(math.ceil(total_s * SR)), 2), dtype=np.float32)
        tmap = {tag: (st, du) for tag, st, du in timeline}

        bgm_pulse = read_wav_stereo(RAW_AUDIO / "BGM/bgm_crisis_pulse.wav")
        bgm_epilogue = read_wav_stereo(RAW_AUDIO / "BGM/bgm_epilogue_shore.wav")
        split_t = tmap["radio"][0]
        mix_at(mix, loop_fill(bgm_pulse, int((split_t + 0.8) * SR)), 0.0, gain=0.52, fade_in=0.4, fade_out=1.0)
        mix_at(mix, loop_fill(bgm_epilogue, int((total_s - split_t) * SR)), split_t, gain=0.58, fade_in=0.8, fade_out=1.2)
        mix_at(mix, synth_sub_boom(1.0, 74.0, 32.0), tmap["end"][0], gain=0.38)

        # Crisp key foley hits
        mix_at(mix, read_wav_stereo(V23_AUDIO / "sfx_flashlight_on.wav"), tmap["uv"][0] + 0.8, gain=0.5)
        mix_at(mix, read_wav_stereo(M3_SFX / "sfx_hyd_hiss.wav"), tmap["steam"][0] + 0.4, gain=0.6)
        mix_at(mix, read_wav_stereo(M4_SFX / "sfx_breaker_trip.wav"), tmap["breaker"][0] + 0.45, gain=0.72)
        mix_at(mix, read_wav_stereo(M4_SFX / "sfx_ohm_probe.wav"), tmap["mag09"][0] + 2.5, gain=0.55)
        mix_at(mix, read_wav_stereo(RAW_AUDIO / "SFX/sfx_duplex_lock.wav"), tmap["deduce"][0] + 1.5, gain=0.52)

        dur = concat_and_mux(clips, mix, WEB_PREVIEW_MP4, tmp, out_w=1280, out_h=720, crf=23, audio_bitrate="128k")
        print(f"WEB PREVIEW DONE: {WEB_PREVIEW_MP4} ({dur:.2f}s, {WEB_PREVIEW_MP4.stat().st_size / 1048576:.2f} MB)")


def build_qc_sheets() -> None:
    def sheet(mp4: Path, out_jpg: Path, count: int = 12) -> None:
        info = subprocess.run([FFMPEG, "-i", str(mp4)], capture_output=True, text=True).stderr
        dur_s = 35.0
        for line in info.splitlines():
            if "Duration:" in line:
                hms = line.split("Duration:")[1].split(",")[0].strip()
                h, m, s = hms.split(":")
                dur_s = int(h) * 3600 + int(m) * 60 + float(s)
                break
        ts_list = np.linspace(1.2, max(2.0, dur_s - 0.9), count)
        tw, th = 420, 236
        cols = 4
        rows = (count + cols - 1) // cols
        canvas = Image.new("RGB", (cols * tw, rows * (th + 24)), (14, 18, 22))
        draw = ImageDraw.Draw(canvas)
        for i, ts in enumerate(ts_list):
            tmp_jpg = QC_DIR / f"_q_{i}.jpg"
            run_ff(["-y", "-ss", f"{ts:.2f}", "-i", str(mp4), "-vframes", "1", "-q:v", "3", str(tmp_jpg)])
            im = Image.open(tmp_jpg).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            r, c = divmod(i, cols)
            canvas.paste(im, (c * tw, r * (th + 24)))
            draw.text((c * tw + 8, r * (th + 24) + th + 4), f"{ts:05.1f}s / {dur_s:05.1f}s", fill=(230, 240, 248))
            tmp_jpg.unlink()
        canvas.save(out_jpg, quality=86)
        print("Saved QC sheet:", out_jpg)

    sheet(OFFICIAL_MP4, QC_DIR / "qc_official_trailer.jpg", 16)
    sheet(WEB_PREVIEW_MP4, QC_DIR / "qc_web_preview.jpg", 8)


if __name__ == "__main__":
    build_official_trailer()
    build_web_preview()
    build_qc_sheets()
