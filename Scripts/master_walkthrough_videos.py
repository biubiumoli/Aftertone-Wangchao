#!/usr/bin/env python3
"""Assemble complete real-engine UE 5.8 playthrough walkthrough MP4s for AFTERTONE v2.0.0.

Each walkthrough video seamlessly combines:
  1. A crisp 3.0s route title card naming the storyline & branching path
  2. Real 24 fps UE 5.8 Metal Lumen + full Slate HUD gameplay frames with exact frame-locked
     in-game character voices, puzzle SFX, and subtle orbital cabin ambience
  3. The full-audio v1.4 emotional cinema ending film (exports/<ending>.mp4)
  4. The real in-engine Arrival Report / Epilogue Roster screen (抵港终章名册)
"""
from __future__ import annotations

import os
from pathlib import Path
import json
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
EXPORTS_DIR = (Path(os.environ.get("AFTERTONE_CINEMA_DIR", str(UE_ROOT / "Saved/Cinema"))) / "exports")
OUT_DIR = Path(os.environ.get("AFTERTONE_WT_OUT_DIR", str(UE_ROOT / "Saved/Cinema/walkthroughs_v23_1080p")))

# Packaged macOS app writes Saved/Walkthroughs inside its sandbox container OR project Saved
CAPTURE_ROOTS = [
    Path(os.environ["AFTERTONE_WT_CAP_ROOT"]) if os.environ.get("AFTERTONE_WT_CAP_ROOT") else (UE_ROOT / "Saved/Walkthroughs_v23"),
    UE_ROOT / "Saved/Walkthroughs",
    Path.home() / "Library/Containers/io.github.biubiumoli.aftertone/Data/Library/Application Support/Epic/AftertoneUE/Saved/Walkthroughs",
    Path.home() / "Library/Application Support/Epic/AftertoneUE/Saved/Walkthroughs",
]

FONT_PATHS = [
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    str(UE_ROOT / "Content/Fonts/AftertoneCJK.ttf"),
]

ROUTES = [
    (
        "allhands",
        "01_A1线_全员生还真结局_八个签名.mp4",
        "故事线 A1  //  3D 听音封阀 · 玻意耳均压 · 现场辨人配重",
        "《 八 个 签 名 》",
        "气闸舱 → 唤醒岑遥 → 3D 听诊关两只漏汽红轮阀 → 玻意耳双缸均压 → 现场辨人配重救全员",
    ),
    (
        "lifeline",
        "02_A1分歧_无折叠气囊_手掌的温度.mp4",
        "故事线 A1 分歧  //  玻意耳均压 · 绞盘救梁秋 · 外圈三孩撤离",
        "《 手 掌 的 温 度 》",
        "玻意耳双缸均压 → 分流阀保检修井救出梁秋 → 第七苗圃外圈 3 孩登艇 → 内圈留灯待援",
    ),
    (
        "nursery",
        "03_A2线_90秒失压与3D通风管_六把小椅子.mp4",
        "故事线 A2  //  90 秒失压警报 · 3D 上层通风管潜行 · 航天生保混气与手敲暗号",
        "《 六 把 小 椅 子 》",
        "主门防爆锁死 → 钻 3D 上层通风管躲喷汽 → ECLSS-07 配 O2/N2/LiOH 呼吸窗并手敲三短一长",
    ),
    (
        "public",
        "04_B1线_直流功率减载与原盘公开_一段不可撤回的录音.mp4",
        "故事线 B1  //  48V/30A 直流功率减载 · 16 秒 MAG/09 实机走带",
        "《 一 段 不 可 撤 回 的 录 音 》",
        "大厅选 B 路 → 48V 直流功率减载升货台取 00:17 铜盘 → MAG/09 16 秒完整走带公开广播",
    ),
    (
        "redacted",
        "05_B1线_实机走带脱敏护童_不公开的姓名.mp4",
        "故事线 B1  //  48V/30A 直流功率减载 · 60 秒自毁倒计时实机按住消磁",
        "《 不 公 开 的 姓 名 》",
        "48V 直流功率减载取 00:17 铜盘 → MAG/09 实机走带按住 1kHz 消磁护六孩真名 → 脱敏发报",
    ),
    (
        "ferrynursery",
        "06_B2线_270度窗外摩斯灯与开普勒变轨_坐标里的春天.mp4",
        "故事线 B2  //  无遮挡 270° 舷窗黄铜灯手打摩斯 · 开普勒降轨追近与实景贴靠",
        "《 坐 标 里 的 春 天 》",
        "窗边手打摩斯 R 应答 → 开普勒逆轨追近、顺轨锁速看潮汛号绿灯贴近 → 实景滑向左舷接 6 孩",
    ),
    (
        "ferrywell",
        "07_B2线_270度窗外开普勒变轨救井_黑水上方的灯.mp4",
        "故事线 B2  //  无遮挡 270° 舷窗摩斯应答 · 开普勒变轨实景右舷救人",
        "《 黑 水 上 方 的 灯 》",
        "窗边手打摩斯 R 应答 → 开普勒降轨追近看潮汛号实景逼近 → 实景滑向右舷检修井救梁秋与老严",
    ),
]


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    for fp in FONT_PATHS:
        if not Path(fp).exists():
            continue
        for idx in ((2, 1, 0) if bold else (1, 0, 2)):
            try:
                return ImageFont.truetype(fp, size, index=idx)
            except Exception:
                continue
    return ImageFont.load_default()


def run_ff(args: list[str]) -> None:
    res = subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", *args], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg failed:\n{' '.join(args)}\n{res.stderr[-2000:]}")


def resolve_ue_wav(asset_path: str) -> Path | None:
    p = asset_path.split(".")[0].strip()
    if p.startswith("/Game/V23/Audio/"):
        cand = RAW_ROOT / "V23/Audio" / (p[len("/Game/V23/Audio/"):] + ".wav")
        if cand.exists():
            return cand
    elif p.startswith("/Game/Audio/M3/"):
        cand = RAW_ROOT / "M3/Audio" / (p[len("/Game/Audio/M3/"):] + ".wav")
        if cand.exists():
            return cand
    elif p.startswith("/Game/Audio/M4/"):
        cand = RAW_ROOT / "M4/Audio" / (p[len("/Game/Audio/M4/"):] + ".wav")
        if cand.exists():
            return cand
    elif p.startswith("/Game/Audio/"):
        cand = RAW_ROOT / "Audio" / (p[len("/Game/Audio/"):] + ".wav")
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


def write_wav_stereo(path: Path, left: np.ndarray, right: np.ndarray) -> None:
    L = np.clip(left, -0.97, 0.97)
    R = np.clip(right, -0.97, 0.97)
    inter = np.empty(len(L) * 2, dtype=np.int16)
    inter[0::2] = (L * 32767.0).astype(np.int16)
    inter[1::2] = (R * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(inter.tobytes())


def render_title_card(kicker: str, title: str, subtitle: str, out_png: Path) -> None:
    img = Image.new("RGB", (W, H), (7, 11, 15))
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
    fk = load_font(int(round(22 * sc)), bold=False)
    ft = load_font(int(round(62 * sc)), bold=True)
    fs = load_font(int(round(22 * sc)), bold=False)
    fv = load_font(int(round(16 * sc)), bold=False)

    def center(txt: str, fnt: ImageFont.FreeTypeFont, y: int, col: tuple[int, int, int]) -> None:
        bb = draw.textbbox((0, 0), txt, font=fnt)
        draw.text(((W - (bb[2] - bb[0])) // 2, y), txt, font=fnt, fill=col)

    bar_w = int(round(170 * sc))
    bar_y = H // 2 - int(round(86 * sc))
    bar_h = max(2, int(round(2.5 * sc)))
    draw.rectangle([(W // 2 - bar_w, bar_y), (W // 2 + bar_w, bar_y + bar_h)], fill=(76, 198, 192))
    center(kicker, fk, H // 2 - int(round(128 * sc)), (116, 224, 214))
    center(title, ft, H // 2 - int(round(62 * sc)), (246, 248, 244))
    center(subtitle, fs, H // 2 + int(round(52 * sc)), (238, 196, 102))
    center(f"余响：望潮号  v2.3.1  //  {W}×{H} {FPS}fps UE 5.8 实机通关录像", fv, H - int(round(56 * sc)), (132, 162, 174))
    img.save(out_png)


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


def build_gameplay_audio(dur_s: float, events: list[dict], out_wav: Path, is_epilogue: bool = False) -> None:
    n = max(1, int(round(dur_s * SR)))
    bed = np.zeros(n, dtype=np.float32)
    amb_path = RAW_ROOT / "Audio/clinic_ambience.wav"
    if amb_path.exists():
        amb = decode_mono(amb_path)
        if len(amb) > 0:
            reps = (n // len(amb)) + 2
            tiled = np.tile(amb, reps)[:n]
            bed += tiled * (0.12 if is_epilogue else 0.16)

    bgm_l = np.zeros(n, dtype=np.float32)
    bgm_r = np.zeros(n, dtype=np.float32)
    vo = np.zeros(n, dtype=np.float32)
    sfx = np.zeros(n, dtype=np.float32)
    vo_env = np.zeros(n, dtype=np.float32)

    # Separate into strict MONOPHONIC voice bus (MATHEMATICALLY ZERO VOICE OVERLAP!), adaptive stereo BGM bus, and polyphonic SFX bus!
    voice_items: list[tuple[int, int, Path, float]] = []
    sfx_items: list[tuple[int, Path, float]] = []
    bgm_switches: list[tuple[int, Path, float]] = []
    for idx, ev in enumerate(events):
        wp = resolve_ue_wav(ev["asset"])
        if not wp:
            continue
        gain = float(ev.get("gain", 0.9))
        i0 = max(0, int(round((float(ev["frame"]) / FPS) * SR)))
        if "/BGM/" in ev["asset"] or wp.stem.startswith("bgm_"):
            bgm_switches.append((i0, wp, gain))
            continue
        is_voice = ("Voices" in str(wp) or wp.stem in ("wake_start", "wake_call", "wake_grip", "wake_rise", "wake_breath", "awake"))
        if is_voice:
            voice_items.append((i0, idx, wp, gain))
        else:
            sfx_items.append((i0, wp, gain))

    # Render seamless crossfaded stereo adaptive BGM bed!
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
    # Deduplicate identical rapid voice triggers within 0.6s
    dedup_voices: list[tuple[int, Path, float]] = []
    for i0, _idx, wp, gain in voice_items:
        if dedup_voices and dedup_voices[-1][1] == wp and (i0 - dedup_voices[-1][0]) < int(0.60 * SR):
            continue
        dedup_voices.append((i0, wp, gain))

    fade_n = int(0.045 * SR)  # Smooth 45 ms cross-truncate so zero clicks and 0.00% overlapping speech!
    min_voice_n = int(0.22 * SR)  # Drop tiny <220 ms clipped half-syllables immediately superseded by next voice
    for k, (i0, wp, gain) in enumerate(dedup_voices):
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
        # Apply smooth 45 ms fade-out whenever truncated before the next voice line starts!
        if i1 == next_i0 and i1 < (i0 + len(sig)):
            fn = min(fade_n, len(clip))
            if fn > 1:
                clip[-fn:] *= np.linspace(1.0, 0.0, fn, dtype=np.float32)
        vo[i0:i1] = clip  # Strict assignment (NEVER +=) -> mathematically 100% monophonic zero-overlap!
        vo_env[i0:i1] = 1.0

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
    # Smooth fade in/out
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
    write_wav_stereo(out_wav, mix_l, mix_r)


def find_capture_dir(route_id: str) -> Path:
    for root in CAPTURE_ROOTS:
        cand = root / route_id
        if (cand / "walkthrough_meta.json").exists():
            return cand
    raise FileNotFoundError(f"Missing walkthrough capture for {route_id} in {CAPTURE_ROOTS}")


def assemble_route(route_id: str, out_name: str, kicker: str, title: str, subtitle: str) -> dict:
    cap_dir = find_capture_dir(route_id)
    meta_path = cap_dir / "walkthrough_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))

    # Strict capture integrity validation (macOS UnrealEditor may exit 0 even on FailWalkthrough, so meta is authoritative!)
    status = meta.get("status")
    if status != "completed":
        raise RuntimeError(
            f"Refusing to master incomplete/failed capture for '{route_id}': "
            f"status={status!r}, failure_reason={meta.get('failure_reason')!r}"
        )
    if meta.get("id") != route_id:
        raise RuntimeError(f"Capture id mismatch in {meta_path}: expected '{route_id}', got {meta.get('id')!r}")

    expected_movie = f"{route_id}.mp4"
    movie_name = meta.get("ending_movie")
    if movie_name != expected_movie:
        raise RuntimeError(f"Ending movie mismatch in {meta_path}: expected '{expected_movie}', got {movie_name!r}")

    frames = sorted(cap_dir.glob("frame_*.png"))
    total_frames = int(meta.get("total_frames", 0))
    if total_frames <= 0 or len(frames) != total_frames:
        raise RuntimeError(f"Frame count mismatch in {cap_dir}: meta total_frames={total_frames}, actual pngs={len(frames)}")

    # Verify strict contiguous frame_000000.png .. frame_{N-1:06d}.png numbering
    for expected_idx, fp in enumerate(frames):
        expected_name = f"frame_{expected_idx:06d}.png"
        if fp.name != expected_name:
            raise RuntimeError(f"Non-contiguous frame sequence in {cap_dir}: expected {expected_name}, got {fp.name}")

    cut_orig = int(meta.get("ending_cut_frame", -1))
    if cut_orig <= 0 or cut_orig > total_frames:
        raise RuntimeError(f"Invalid ending_cut_frame in {meta_path}: {cut_orig} (total_frames={total_frames})")

    pre_frames: list[Path] = []
    post_frames: list[Path] = []
    frame_remap: dict[int, int] = {}
    for p in frames:
        idx = int(p.stem.split("_")[1])
        if idx >= cut_orig:
            post_frames.append(p)
        else:
            frame_remap[idx] = len(pre_frames)
            pre_frames.append(p)

    # Remap audio events onto sequential pre-cut frame indices
    pre_events = []
    for ev in meta.get("audio_events", []):
        orig_f = int(ev["frame"])
        if orig_f >= cut_orig:
            continue
        # Find nearest existing frame <= orig_f
        mapped = frame_remap.get(orig_f)
        if mapped is None and frame_remap:
            mapped = max((v for k, v in frame_remap.items() if k <= orig_f), default=0)
        if mapped is not None:
            pre_events.append({"frame": mapped, "asset": ev["asset"], "gain": ev.get("gain", 0.9)})

    ending_video_only = MOVIES_DIR / movie_name
    ending_audio_wav = CINEMA_AUDIO_DIR / f"cinema_{Path(movie_name).stem}.wav"
    ending_muxed = EXPORTS_DIR / movie_name
    if not ((ending_video_only.exists() and ending_audio_wav.exists()) or ending_muxed.exists()):
        raise FileNotFoundError(
            f"Missing ending cinema film/audio: {ending_video_only} + {ending_audio_wav} or {ending_muxed}"
        )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_mp4 = OUT_DIR / out_name

    with tempfile.TemporaryDirectory(prefix=f"aftertone_wt_{route_id}_") as td:
        tdir = Path(td)
        # 1. Title card segment (3.0s)
        title_png = tdir / "title.png"
        render_title_card(kicker, title, subtitle, title_png)
        title_wav = tdir / "title.wav"
        build_gameplay_audio(3.0, [], title_wav, is_epilogue=True)
        seg_title = tdir / "seg_title.mp4"
        run_ff([
            "-y", "-loop", "1", "-framerate", str(FPS), "-t", "3.0", "-i", str(title_png),
            "-i", str(title_wav),
            "-vf", f"scale={W}:{H},fps={FPS},format=yuv420p,fade=t=in:st=0:d=0.45,fade=t=out:st=2.55:d=0.45",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-video_track_timescale", "12288",
            "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2", "-shortest", str(seg_title),
        ])

        # 2. Gameplay pre-ending segment
        pre_dir = tdir / "pre"
        pre_dir.mkdir()
        for i, fp in enumerate(pre_frames):
            (pre_dir / f"f_{i:06d}.png").symlink_to(fp)
        pre_dur = len(pre_frames) / float(FPS)
        pre_wav = tdir / "pre.wav"
        build_gameplay_audio(pre_dur, pre_events, pre_wav)
        seg_pre = tdir / "seg_pre.mp4"
        run_ff([
            "-y", "-framerate", str(FPS), "-i", str(pre_dir / "f_%06d.png"),
            "-i", str(pre_wav),
            "-vf", f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,fps={FPS},format=yuv420p,fade=t=in:st=0:d=0.35,fade=t=out:st={max(0.1, pre_dur-0.45):.2f}:d=0.45",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-video_track_timescale", "12288",
            "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2", "-shortest", str(seg_pre),
        ])

        # 3. Ending cinema film (native 1080p 24fps + lossless 48kHz CinemaAudio WAV master!)
        seg_end = tdir / "seg_end.mp4"
        if ending_video_only.exists() and ending_audio_wav.exists():
            run_ff([
                "-y", "-i", str(ending_video_only), "-i", str(ending_audio_wav),
                "-map", "0:v:0", "-map", "1:a:0",
                "-vf", f"scale={W}:{H},fps={FPS},format=yuv420p",
                "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-video_track_timescale", "12288",
                "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2", "-shortest", str(seg_end),
            ])
        else:
            run_ff([
                "-y", "-i", str(ending_muxed),
                "-vf", f"scale={W}:{H},fps={FPS},format=yuv420p",
                "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-video_track_timescale", "12288",
                "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2", str(seg_end),
            ])

        parts = [seg_title, seg_pre, seg_end]

        # 4. Arrival Report / Epilogue Roster screen (if captured)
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
                "-vf", f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,fps={FPS},format=yuv420p,fade=t=in:st=0:d=0.40,fade=t=out:st={max(0.1, post_dur-0.60):.2f}:d=0.60",
                "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-video_track_timescale", "12288",
                "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2", "-shortest", str(seg_post),
            ])
            parts.append(seg_post)

        # Concatenate seamlessly!
        concat_txt = tdir / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p}'" for p in parts) + "\n", encoding="utf-8")
        run_ff([
            "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2",
            "-movflags", "+faststart", str(out_mp4),
        ])

    mb = out_mp4.stat().st_size / (1024 * 1024)
    print(f"  MASTERED {out_name} ({mb:.1f} MB, pre={len(pre_frames)}f, post={len(post_frames)}f, audio_events={len(pre_events)})")
    return {
        "id": route_id,
        "file": str(out_mp4),
        "mb": round(mb, 2),
        "pre_frames": len(pre_frames),
        "post_frames": len(post_frames),
        "audio_events": len(pre_events),
    }


def main() -> None:
    import sys
    only = set(sys.argv[1:])
    rep = []
    for r in ROUTES:
        if only and r[0] not in only:
            continue
        rep.append(assemble_route(*r))
    out_json = OUT_DIR / "walkthroughs_report.json"
    out_json.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print("WALKTHROUGHS COMPLETE:", out_json)


if __name__ == "__main__":
    main()
