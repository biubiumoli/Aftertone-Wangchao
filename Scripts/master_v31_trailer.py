#!/usr/bin/env python3
"""Master the official v3.1.0 promotional trailer (1080p/24fps ~86s) and
the lightweight personal-website preview (720p/24fps ~35s) for AFTERTONE: WANGCHAO.

v2 Mastering fixes:
- Sources Act I audio directly from RawAssets/CinemaAudio/cinema_intro.wav
  (Content/Movies/intro.mp4 is video-only in UE; audio is separate!) so the
  official trailer opens with full voiceover, ambience, and steel knocks at 00:00.0.
- Broadcast loudness normalization (loudnorm I=-15 LUFS / TP=-1.2 dBTP) across all acts.
- Strict 1.0x native 24 fps encoding on every gameplay PNG sequence (zero frame-dropping judder).
- Excludes every camera-bounce/teleport-spike frame (including the demo_toys_act1 f140..190
  collision wobble and demo_toys_nursery f27..32 spike) for buttery-smooth tripod stability.
"""
from __future__ import annotations

import math
import subprocess
import tempfile
import wave
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SR = 48000
FPS = 24
W, H = 1920, 1080

UE_ROOT = Path("/Users/luolingrui/codex_project/AftertoneUE")
MOVIES_DIR = UE_ROOT / "Content/Movies"
CINEMA_AUDIO_DIR = UE_ROOT / "RawAssets/CinemaAudio"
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
    cmd = [
        FFMPEG, "-hide_banner", "-loglevel", "error",
        "-i", str(path), "-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "pipe:1",
    ]
    res = subprocess.run(cmd, capture_output=True)
    if res.returncode != 0 or not res.stdout:
        raise RuntimeError(f"Failed to decode audio: {path}")
    arr = np.frombuffer(res.stdout, dtype=np.float32)
    n = (len(arr) // 2) * 2
    return arr[:n].reshape(-1, 2).copy()


def read_audio_slice(path: Path, start_s: float, dur_s: float) -> np.ndarray:
    cmd = [
        FFMPEG, "-hide_banner", "-loglevel", "error",
        "-ss", f"{start_s:.3f}", "-t", f"{dur_s:.3f}",
        "-i", str(path), "-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "pipe:1",
    ]
    res = subprocess.run(cmd, capture_output=True)
    if res.returncode != 0 or not res.stdout:
        raise RuntimeError(f"Failed to decode audio slice: {path} @ {start_s}s")
    arr = np.frombuffer(res.stdout, dtype=np.float32)
    n = (len(arr) // 2) * 2
    return arr[:n].reshape(-1, 2).copy()


def mix_at(
    dst: np.ndarray,
    src: np.ndarray,
    start_s: float,
    gain: float = 1.0,
    fade_in: float = 0.02,
    fade_out: float = 0.04,
) -> None:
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
    return np.tile(src, (reps, 1))[:target_samples].copy()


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
    y_idx, x_idx = np.ogrid[:H, :W]
    dx = (x_idx - W * 0.5) / (W * 0.55)
    dy = (y_idx - H * 0.48) / (H * 0.55)
    glow = np.exp(-(dx * dx + dy * dy) * 2.2)
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[..., 0] = 6 + glow * (14 if is_finale else 10)
    arr[..., 1] = 10 + glow * (26 if is_finale else 20)
    arr[..., 2] = 15 + glow * (34 if is_finale else 26)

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
) -> float:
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
    return dur_s


def encode_still_ken_burns(
    png_path: Path,
    out_mp4: Path,
    dur_s: float,
    zoom_end: float = 1.03,
    fade_in: float = 0.22,
    fade_out: float = 0.25,
) -> float:
    """Silky-smooth sub-pixel tripod zoom on a pristine 1080p still frame (zero bounce!)."""
    frames = max(2, int(round(dur_s * FPS)))
    dz = (zoom_end - 1.0) / frames
    vf = (
        f"scale=3840:2160:flags=lanczos,"
        f"zoompan=z='1.0+{dz:.6f}*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS},"
        f"format=yuv420p,"
        f"fade=t=in:st=0:d={fade_in:.2f},"
        f"fade=t=out:st={max(0.05, dur_s - fade_out):.2f}:d={fade_out:.2f}"
    )
    run_ff([
        "-y", "-i", str(png_path),
        "-vf", vf,
        "-frames:v", str(frames),
        "-r", str(FPS),
        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
        "-an", str(out_mp4),
    ])
    return frames / FPS


def encode_png_seq_native(
    seq_dir: Path,
    out_mp4: Path,
    start_frame: int,
    num_frames: int,
    fade_in: float = 0.22,
    fade_out: float = 0.22,
) -> float:
    """Strict 1.0x native 24 fps encoding — ZERO frame drops, ZERO judder!"""
    dur_s = num_frames / FPS
    vf = (
        f"scale={W}:{H}:flags=lanczos,format=yuv420p,"
        f"fade=t=in:st=0:d={fade_in:.2f},"
        f"fade=t=out:st={max(0.05, dur_s - fade_out):.2f}:d={fade_out:.2f}"
    )
    run_ff([
        "-y",
        "-framerate", str(FPS),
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
    fade_in: float = 0.22,
    fade_out: float = 0.22,
) -> float:
    filters = [f"scale={W}:{H}:flags=lanczos"]
    if hide_bottom_subs:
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
    peak = float(np.max(np.abs(audio_stereo))) if len(audio_stereo) else 0.0
    if peak > 0.92:
        audio_stereo = audio_stereo * (0.92 / peak)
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
        "-af", "loudnorm=I=-15:TP=-1.2:LRA=11",
        "-c:v", "libx264", "-preset", "slow", "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", audio_bitrate, "-ar", str(SR), "-ac", "2",
        "-movflags", "+faststart", "-shortest",
        str(out_mp4),
    ])
    return len(audio_stereo) / SR


def build_official_trailer() -> None:
    print("=== Building Official v3.1.0 1080p Theatrical Trailer (v2: Full Audio + Zero Jitter) ===")
    with tempfile.TemporaryDirectory(prefix="aftertone_trailer_v2_") as td:
        tmp = Path(td)
        clips: list[Path] = []
        timeline: list[tuple[str, float, float]] = []
        cur_t = 0.0

        def add_clip(tag: str, path: Path, dur_s: float) -> None:
            nonlocal cur_t
            clips.append(path)
            timeline.append((tag, cur_t, dur_s))
            cur_t += dur_s

        intro_vid = MOVIES_DIR / "intro.mp4"
        intro_aud = CINEMA_AUDIO_DIR / "cinema_intro.wav"

        # --- ACT I: Orbital Mystery Hook (synced video + cinema_intro.wav voice & knocks!) ---
        c01 = tmp / "01_intro_orbit.mp4"
        add_clip("intro_1", c01, encode_video_slice(intro_vid, c01, 0.4, 9.2, False, 0.5, 0.2))

        c02 = tmp / "02_intro_docking.mp4"
        add_clip("intro_2", c02, encode_video_slice(intro_vid, c02, 11.8, 3.6, False, 0.2, 0.2))

        c03 = tmp / "03_intro_corridor.mp4"
        add_clip("intro_3", c03, encode_video_slice(intro_vid, c03, 27.0, 4.2, False, 0.2, 0.2))

        c04 = tmp / "04_intro_vu_knock.mp4"
        add_clip("intro_4", c04, encode_video_slice(intro_vid, c04, 36.2, 5.4, False, 0.2, 0.35))

        card1_png = tmp / "card1.png"
        make_card_png(
            card1_png,
            "ORBITAL STATION WANGCHAO // 420 KM LEO",
            "一座报称全员撤离的孤站，却有回声",
            "第一人称近地轨道声学调查 · 真实物理实操 · 7 重归港结局",
        )
        c05 = tmp / "05_card1.mp4"
        add_clip("card1", c05, encode_card_clip(card1_png, c05, 2.2))

        # --- ACT II: Acoustic Listening, 365nm UV Forensics & Deduction Board (strict 1.0x 24fps!) ---
        c06 = tmp / "06_com02_live.mp4"
        add_clip("com02", c06, encode_video_slice(V300_A1, c06, 16.5, 2.8, False, 0.25, 0.2))

        c07 = tmp / "07_demo_uv.mp4"
        add_clip("demo_uv", c07, encode_png_seq_native(DEMO_ROOT / "demo_uv", c07, 14, 128, 0.2, 0.22))

        c08 = tmp / "08_demo_deduce.mp4"
        add_clip("demo_tab_deduce", c08, encode_png_seq_native(DEMO_ROOT / "demo_tab_deduce", c08, 18, 128, 0.2, 0.25))

        card2_png = tmp / "card2.png"
        make_card_png(
            card2_png,
            "V3.1 TACTILE MECHANICS // REAL CONSEQUENCES",
            "拒绝纯点击 · 每一台机械都有真实物理代价",
            "高压间歇喷汽窗 · 过载电弧黑灯 · 石墨摩擦拓印 · 消磁温控断电",
            accent=(232, 168, 92),
        )
        c09 = tmp / "09_card2.mp4"
        add_clip("card2", c09, encode_card_clip(card2_png, c09, 2.0, 0.3, 0.3))

        # --- ACT III: 4 Hardcore Skill Mechanics (strict 1.0x 24fps, zero teleport jolts!) ---
        # Split steam into two rock-steady cuts (blast mist -> handwheel cranking)
        c10a = tmp / "10a_steam_blast.mp4"
        add_clip("steam_blast", c10a, encode_png_seq_native(DEMO_ROOT / "demo_steam_valve", c10a, 14, 40, 0.18, 0.16))

        c10b = tmp / "10b_steam_crank.mp4"
        add_clip("steam_crank", c10b, encode_png_seq_native(DEMO_ROOT / "demo_steam_valve", c10b, 86, 68, 0.16, 0.22))

        c11 = tmp / "11_demo_breaker.mp4"
        add_clip("demo_breaker", c11, encode_png_seq_native(DEMO_ROOT / "demo_breaker_blackout", c11, 14, 126, 0.16, 0.22))

        c12 = tmp / "12_demo_copper.mp4"
        add_clip("demo_copper", c12, encode_png_seq_native(DEMO_ROOT / "demo_copper_rub", c12, 4, 88, 0.2, 0.2))

        # MAG/09: clean slice showing thermal climb -> 100% red overheat cutout -> rhythmic cool/burst
        c13 = tmp / "13_demo_mag09.mp4"
        add_clip("demo_mag09", c13, encode_png_seq_native(DEMO_ROOT / "demo_mag09_overheat", c13, 38, 148, 0.2, 0.28))

        card3_png = tmp / "card3.png"
        make_card_png(
            card3_png,
            "10 INTERCONNECTED DECKS // 13 WORLD INTERACTIONS",
            "推开每一扇柜门 · 调准每一个轨道频点",
            "可切换舱灯 · 78° 铰链柜门 · 轨道 FM 收音机 · 第七苗圃水培喷雾",
            accent=(106, 214, 188),
        )
        c14 = tmp / "14_card3.mp4"
        add_clip("card3", c14, encode_card_clip(card3_png, c14, 2.0, 0.3, 0.3))

        # --- ACT IV: Rock-Steady World Toys + Zero-Spoiler 7-Ending Theatrical Montage ---
        # 1) Rock-steady 78° hinged locker opening (f74..108, zero bounce!)
        c15a = tmp / "15a_locker_door.mp4"
        add_clip("locker_door", c15a, encode_png_seq_native(DEMO_ROOT / "demo_toys_act1", c15a, 74, 34, 0.18, 0.18))

        # 2) Rock-steady 270° orbital Earth FM radio 91.4 MHz hero frame (silky 1.03x tripod push, zero floor bounce!)
        c15b = tmp / "15b_fm_radio_earth.mp4"
        add_clip("fm_radio", c15b, encode_still_ken_burns(DEMO_ROOT / "demo_toys_act1/frame_000216.png", c15b, 3.0, 1.035, 0.2, 0.22))

        # 3) Rock-steady Nursery mist & backlit greens (f34..110, skipping f27..32 spike, native 1.0x!)
        c16 = tmp / "16_nursery_mist.mp4"
        add_clip("nursery_mist", c16, encode_png_seq_native(DEMO_ROOT / "demo_toys_nursery", c16, 34, 76, 0.2, 0.28))

        # Zero-spoiler 2.35:1 masked theatrical flashes across the 7 endings
        end_shots = [
            ("end_ferry", MOVIES_DIR / "ferrynursery.mp4", 1.8, 1.85),
            ("end_dish", MOVIES_DIR / "public.mp4", 2.8, 1.85),
            ("end_hands", MOVIES_DIR / "lifeline.mp4", 16.5, 1.85),
            ("end_rocket", MOVIES_DIR / "redacted.mp4", 10.6, 1.85),
            ("end_reentry", MOVIES_DIR / "allhands.mp4", 2.0, 2.15),
        ]
        for idx, (etag, ep, est, edur) in enumerate(end_shots, start=17):
            cp = tmp / f"{idx:02d}_{etag}.mp4"
            add_clip(etag, cp, encode_video_slice(ep, cp, est, edur, hide_bottom_subs=True, fade_in=0.18, fade_out=0.18))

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
        add_clip("finale", c22, encode_card_clip(finale_png, c22, 4.2, 0.45, 0.75))

        # --- MASTER AUDIO MIX (Full CinemaAudio Act I + 3-Act Score + Foley + Loudnorm!) ---
        total_s = cur_t
        mix = np.zeros((int(math.ceil(total_s * SR)), 2), dtype=np.float32)
        tmap = {tag: (st, du) for tag, st, du in timeline}

        # Act I: ACTUAL 48 kHz cinema_intro.wav (original Qwen3-TTS narration + orbital ambience + steel knocks!)
        mix_at(mix, read_audio_slice(intro_aud, 0.4, 9.2), tmap["intro_1"][0], gain=1.05, fade_in=0.25, fade_out=0.22)
        mix_at(mix, read_audio_slice(intro_aud, 11.8, 3.6), tmap["intro_2"][0], gain=1.00, fade_in=0.16, fade_out=0.20)
        mix_at(mix, read_audio_slice(intro_aud, 27.0, 4.2), tmap["intro_3"][0], gain=1.05, fade_in=0.16, fade_out=0.20)
        mix_at(mix, read_audio_slice(intro_aud, 36.2, 5.4), tmap["intro_4"][0], gain=1.08, fade_in=0.16, fade_out=0.35)

        boom = synth_sub_boom(1.15, 76.0, 32.0)
        for ctag in ("card1", "card2", "card3", "finale"):
            mix_at(mix, boom, tmap[ctag][0], gain=0.52, fade_in=0.01, fade_out=0.22)

        bgm_drift = read_wav_stereo(RAW_AUDIO / "BGM/bgm_orbital_drift.wav")
        bgm_pulse = read_wav_stereo(RAW_AUDIO / "BGM/bgm_crisis_pulse.wav")
        bgm_epilogue = read_wav_stereo(RAW_AUDIO / "BGM/bgm_epilogue_shore.wav")

        act2_start = tmap["card1"][0]
        act2_end = tmap["card2"][0] + 0.5
        mix_at(mix, loop_fill(bgm_drift, int((act2_end - act2_start) * SR)), act2_start, gain=0.72, fade_in=0.7, fade_out=1.0)

        act3_start = tmap["card2"][0]
        act3_end = tmap["card3"][0] + 0.6
        mix_at(mix, loop_fill(bgm_pulse, int((act3_end - act3_start) * SR)), act3_start, gain=0.76, fade_in=0.5, fade_out=1.1)

        act4_start = tmap["card3"][0]
        act4_end = total_s
        mix_at(mix, loop_fill(bgm_epilogue, int((act4_end - act4_start) * SR)), act4_start, gain=0.84, fade_in=0.8, fade_out=1.8)

        # Frame-accurate real game Foley hits
        mix_at(mix, read_wav_stereo(V23_AUDIO / "sfx_flashlight_on.wav"), tmap["demo_uv"][0] + 0.92, gain=0.68)
        mix_at(mix, read_wav_stereo(RAW_AUDIO / "SFX/sfx_duplex_lock.wav"), tmap["demo_uv"][0] + 3.25, gain=0.62)

        mix_at(mix, read_wav_stereo(RAW_AUDIO / "SFX/sfx_rec_click.wav"), tmap["demo_tab_deduce"][0] + 0.9, gain=0.55)
        mix_at(mix, read_wav_stereo(RAW_AUDIO / "SFX/sfx_duplex_lock.wav"), tmap["demo_tab_deduce"][0] + 1.9, gain=0.62)
        mix_at(mix, read_wav_stereo(RAW_AUDIO / "SFX/sfx_duplex_lock.wav"), tmap["demo_tab_deduce"][0] + 3.8, gain=0.66)

        mix_at(mix, read_wav_stereo(M3_SFX / "sfx_hyd_hiss.wav"), tmap["steam_blast"][0] + 0.45, gain=0.82)
        mix_at(mix, read_wav_stereo(M3_SFX / "sfx_hyd_flow.wav"), tmap["steam_crank"][0] + 0.35, gain=0.64)

        mix_at(mix, read_wav_stereo(M4_SFX / "sfx_breaker_trip.wav"), tmap["demo_breaker"][0] + 0.58, gain=0.90)
        mix_at(mix, read_wav_stereo(RAW_AUDIO / "SFX/sfx_fuse_weld.wav"), tmap["demo_breaker"][0] + 0.68, gain=0.68)

        for dt_rub in (0.7, 1.4, 2.1, 2.8):
            mix_at(mix, read_wav_stereo(M4_SFX / "sfx_copper_rub.wav"), tmap["demo_copper"][0] + dt_rub, gain=0.58)
        mix_at(mix, read_wav_stereo(RAW_AUDIO / "SFX/sfx_duplex_lock.wav"), tmap["demo_copper"][0] + 3.3, gain=0.58)

        mix_at(mix, read_wav_stereo(M4_SFX / "sfx_ohm_probe.wav"), tmap["demo_mag09"][0] + 2.8, gain=0.72)
        mix_at(mix, read_wav_stereo(RAW_AUDIO / "SFX/sfx_rec_click.wav"), tmap["demo_mag09"][0] + 4.3, gain=0.60)

        mix_at(mix, read_wav_stereo(V23_AUDIO / "sfx_airlock_open.wav"), tmap["locker_door"][0] + 0.25, gain=0.55)
        mix_at(mix, read_wav_stereo(RAW_AUDIO / "SFX/sfx_duplex_lock.wav"), tmap["fm_radio"][0] + 0.35, gain=0.60)
        mix_at(mix, read_wav_stereo(RAW_AUDIO / "Radio/radio_dock.wav"), tmap["fm_radio"][0] + 0.4, gain=0.45, fade_in=0.25, fade_out=0.4)
        mix_at(mix, read_wav_stereo(M3_SFX / "sfx_hyd_hiss.wav"), tmap["nursery_mist"][0] + 0.25, gain=0.38, fade_out=0.35)

        dur = concat_and_mux(clips, mix, OFFICIAL_MP4, tmp, out_w=1920, out_h=1080, crf=17, audio_bitrate="192k")
        print(f"OFFICIAL TRAILER DONE: {OFFICIAL_MP4} ({dur:.2f}s, {OFFICIAL_MP4.stat().st_size / 1048576:.2f} MB)")


def build_web_preview() -> None:
    print("=== Building ~35s Butter-Smooth Personal Website Preview (720p, Native 1.0x 24fps) ===")
    with tempfile.TemporaryDirectory(prefix="aftertone_webprev_v2_") as td:
        tmp = Path(td)
        clips: list[Path] = []
        timeline: list[tuple[str, float, float]] = []
        cur_t = 0.0

        def add_clip(tag: str, path: Path, dur_s: float) -> None:
            nonlocal cur_t
            clips.append(path)
            timeline.append((tag, cur_t, dur_s))
            cur_t += dur_s

        intro_vid = MOVIES_DIR / "intro.mp4"

        # 1) 0:00 - 0:04.2: Sunlit Wangchao orbital station (clean widescreen, zero burned-in subs!)
        p1 = tmp / "w01_orbit.mp4"
        add_clip("orbit", p1, encode_video_slice(intro_vid, p1, 0.5, 4.2, hide_bottom_subs=True, fade_in=0.35, fade_out=0.2))

        # 2) 0:04.2 - 0:09.2: [V] 365nm UV sweep reveal (strict 1.0x 24fps, 120 frames = 5.0s)
        p2 = tmp / "w02_uv.mp4"
        add_clip("uv", p2, encode_png_seq_native(DEMO_ROOT / "demo_uv", p2, 18, 120, 0.2, 0.2))

        # 3) 0:09.2 - 0:13.8: Steam burst mist (1.5s) -> rock-steady handwheel cranking (2.6s), strict 1.0x!
        p3a = tmp / "w03a_steam_blast.mp4"
        add_clip("steam_blast", p3a, encode_png_seq_native(DEMO_ROOT / "demo_steam_valve", p3a, 14, 36, 0.16, 0.14))

        p3b = tmp / "w03b_steam_crank.mp4"
        add_clip("steam_crank", p3b, encode_png_seq_native(DEMO_ROOT / "demo_steam_valve", p3b, 86, 62, 0.14, 0.18))

        # 4) 0:13.8 - 0:18.4: PWR/06 overload arc -> blackout -> pulsing crimson emergency light (1.0x, 110f = 4.58s)
        p4 = tmp / "w04_breaker.mp4"
        add_clip("breaker", p4, encode_png_seq_native(DEMO_ROOT / "demo_breaker_blackout", p4, 18, 110, 0.16, 0.2))

        # 5) 0:18.4 - 0:23.0: MAG/09 dual spinning tape reels & red thermal cutout (1.0x, 110f = 4.58s)
        p5 = tmp / "w05_mag09.mp4"
        add_clip("mag09", p5, encode_png_seq_native(DEMO_ROOT / "demo_mag09_overheat", p5, 56, 110, 0.18, 0.18))

        # 6) 0:23.0 - 0:27.0: [Tab] glowing cyan & gold Bézier contradiction links (1.0x, 96f = 4.0s)
        p6 = tmp / "w06_deduce.mp4"
        add_clip("deduce", p6, encode_png_seq_native(DEMO_ROOT / "demo_tab_deduce", p6, 42, 96, 0.18, 0.2))

        # 7) 0:27.0 - 0:29.8: Rock-steady 270° orbital Earth FM radio 91.4 MHz (silky tripod push — zero wobble!)
        p7 = tmp / "w07_radio_earth.mp4"
        add_clip("radio", p7, encode_still_ken_burns(DEMO_ROOT / "demo_toys_act1/frame_000216.png", p7, 2.8, 1.03, 0.18, 0.18))

        # 8) 0:29.8 - 0:32.8: Rock-steady Seventh Nursery backlit greens + Xiao Sui caption (f34..106, native 1.0x!)
        p8 = tmp / "w08_nursery.mp4"
        add_clip("nursery", p8, encode_png_seq_native(DEMO_ROOT / "demo_toys_nursery", p8, 34, 72, 0.18, 0.25))

        # 9) 0:32.8 - 0:36.0: Clean title resolve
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
        add_clip("end", p9, encode_card_clip(end_png, p9, 3.2, 0.35, 0.55))

        total_s = cur_t
        mix = np.zeros((int(math.ceil(total_s * SR)), 2), dtype=np.float32)
        tmap = {tag: (st, du) for tag, st, du in timeline}

        bgm_pulse = read_wav_stereo(RAW_AUDIO / "BGM/bgm_crisis_pulse.wav")
        bgm_epilogue = read_wav_stereo(RAW_AUDIO / "BGM/bgm_epilogue_shore.wav")
        split_t = tmap["radio"][0]
        mix_at(mix, loop_fill(bgm_pulse, int((split_t + 0.8) * SR)), 0.0, gain=0.78, fade_in=0.35, fade_out=1.0)
        mix_at(mix, loop_fill(bgm_epilogue, int((total_s - split_t) * SR)), split_t, gain=0.86, fade_in=0.75, fade_out=1.3)
        mix_at(mix, synth_sub_boom(1.0, 74.0, 32.0), tmap["end"][0], gain=0.48)

        mix_at(mix, read_wav_stereo(V23_AUDIO / "sfx_flashlight_on.wav"), tmap["uv"][0] + 0.75, gain=0.65)
        mix_at(mix, read_wav_stereo(M3_SFX / "sfx_hyd_hiss.wav"), tmap["steam_blast"][0] + 0.3, gain=0.74)
        mix_at(mix, read_wav_stereo(M4_SFX / "sfx_breaker_trip.wav"), tmap["breaker"][0] + 0.4, gain=0.82)
        mix_at(mix, read_wav_stereo(M4_SFX / "sfx_ohm_probe.wav"), tmap["mag09"][0] + 2.0, gain=0.68)
        mix_at(mix, read_wav_stereo(RAW_AUDIO / "SFX/sfx_duplex_lock.wav"), tmap["deduce"][0] + 1.4, gain=0.62)

        dur = concat_and_mux(clips, mix, WEB_PREVIEW_MP4, tmp, out_w=1280, out_h=720, crf=22, audio_bitrate="128k")
        print(f"WEB PREVIEW DONE: {WEB_PREVIEW_MP4} ({dur:.2f}s, {WEB_PREVIEW_MP4.stat().st_size / 1048576:.2f} MB)")


def verify_audio_segments() -> None:
    print("=== Verifying Audio Loudness Across Every Segment ===")
    for label, mp4, segs in [
        ("OFFICIAL_TRAILER", OFFICIAL_MP4, [(0, 22), (22, 42), (42, 65), (65, 86)]),
        ("WEB_PREVIEW", WEB_PREVIEW_MP4, [(0, 12), (12, 24), (24, 35)]),
    ]:
        for s0, s1 in segs:
            res = subprocess.run(
                [FFMPEG, "-hide_banner", "-ss", str(s0), "-t", str(s1 - s0), "-i", str(mp4), "-af", "volumedetect", "-f", "null", "-"],
                capture_output=True, text=True,
            ).stderr
            mv = [l.strip() for l in res.splitlines() if "mean_volume" in l or "max_volume" in l]
            print(f"{label} [{s0:02d}s-{s1:02d}s]: " + " | ".join(mv))


if __name__ == "__main__":
    build_official_trailer()
    build_web_preview()
    verify_audio_segments()
