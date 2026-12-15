#!/usr/bin/env python3
"""Master the AFTERTONE v3.1 full real-engine 1080p/24fps showcase MP4.

Assembles all 8 real UE 5.8 Metal GPU continuous demo captures from:
  Saved/V31/DemoCapture/<demo_name>/frame_%06d.png + events.jsonl

Outputs:
  Saved/Cinema/v31_preview/Aftertone_v3.1_新机制实机体验演示_1080p.mp4
  Saved/V31/DemoCapture/final_mp4_verify/verify_01_*.png .. verify_08_*.png
"""
from __future__ import annotations

import json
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
W, H = 1920, 1080
FPS = 24

UE_ROOT = Path(__file__).resolve().parent.parent
RAW_ROOT = UE_ROOT / "RawAssets"
CAP_ROOT = UE_ROOT / "Saved/V31/DemoCapture"
OUT_MP4 = UE_ROOT / "Saved/Cinema/v31_preview/Aftertone_v3.1_新机制实机体验演示_1080p.mp4"
VERIFY_DIR = CAP_ROOT / "final_mp4_verify"

FONT_CANDIDATES = [
    str(UE_ROOT / "Content/Fonts/AftertoneCJK.ttf"),
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/PingFang.ttc",
]

CHAPTERS = [
    (
        "demo_uv",
        "01 / 08  //  [V] 365 nm 独立紫外取证灯",
        "暗面荧光戳记 · 实时光锥显影",
        "白光零干扰 → 切换深紫光柱扫过公告板，自动锁定「00:17」隐藏荧光戳记",
        "bgm_orbital_drift",
        0.72,
    ),
    (
        "demo_steam_valve",
        "02 / 08  //  潮汐泵房 · 7.7 s 高压蒸汽爆喷窗",
        "物理击退水雾 · 踩窗三段拧阀",
        "爆喷期强行拧阀触发击退与镜头水雾，等待安全泄压窗后长按 [E] 拧死主阀",
        "bgm_crisis_pulse",
        0.62,
    ),
    (
        "demo_breaker_blackout",
        "03 / 08  //  PWR/06 配电柜 · 48V 过载跳闸断电",
        "电弧爆闪 · 全舱黑灯 · 暗红脉动应急光",
        "未减载强行合闸触发 42.0 A 过载电弧、1.5 s 全舱断电与 2.5 s 暗红应急照明",
        "bgm_crisis_pulse",
        0.54,
    ),
    (
        "demo_copper_rub",
        "04 / 08  //  00:17 铅铜封签 · 3D 触感石墨搓印",
        "单指左右滑移 · 0% 至 100% 拓印取证",
        "3D 检视下顺滑左右摩擦拓出「00:17 / 补签 +6」刻痕，完整封存铁证",
        "bgm_orbital_drift",
        0.68,
    ),
    (
        "demo_mag09_overheat",
        "05 / 08  //  MAG/09 消磁母盘机 · 磁头温控与点射",
        "过热热保护断电 · 控温短促点射节奏",
        "连续死按 [Space] 触发 100% 热保护切停 1.2 s，冷却后演示正确短促点射控温",
        "bgm_crisis_pulse",
        0.58,
    ),
    (
        "demo_tab_deduce",
        "06 / 08  //  [Tab] 调查板 · 矛盾连线推演",
        "双卡比对 · 青金发光贝塞尔证据链",
        "实机点击交叉矛盾证物自动拉出青金发光连线，解锁全新 NPC 对质追问",
        "bgm_orbital_drift",
        0.78,
    ),
    (
        "demo_toys_act1",
        "07 / 08  //  望潮号舱室 · 真实环境交互小机关",
        "Lumen 实光拨灯 · 78° 铰链柜门 · 轨道 FM 调频台",
        "开关真实局部光源、推开 78° 铁皮柜读纸条、平滑滑调 91.4 MHz 锁听旧港广播",
        "bgm_warm_memory",
        0.84,
    ),
    (
        "demo_toys_nursery",
        "08 / 08  //  第七苗圃 · 水培绿植喷雾互动",
        "一键喷雾润叶 · 小穗即时环境语音",
        "按下蓝色喷雾开关点亮水培雾光，触发第七苗圃小穗的温暖实时互动",
        "bgm_warm_memory",
        0.66,
    ),
]


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for p in FONT_CANDIDATES:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def render_card(kicker: str, title: str, subtitle: str, is_cover: bool = False) -> np.ndarray:
    img = Image.new("RGB", (W, H), (7, 11, 16))
    draw = ImageDraw.Draw(img)

    # Subtle radial-like vignette + deep orbital ocean gradient
    y_arr = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    x_arr = np.linspace(-1.0, 1.0, W, dtype=np.float32)[None, :]
    r2 = (x_arr * 0.85) ** 2 + ((y_arr - 0.48) * 1.45) ** 2
    glow = np.exp(-r2 * 2.4)
    base = np.zeros((H, W, 3), dtype=np.float32)
    if is_cover:
        base[:, :, 0] = 8.0 + 18.0 * glow
        base[:, :, 1] = 14.0 + 34.0 * glow
        base[:, :, 2] = 22.0 + 44.0 * glow
    else:
        base[:, :, 0] = 7.0 + 12.0 * glow
        base[:, :, 1] = 12.0 + 26.0 * glow
        base[:, :, 2] = 18.0 + 34.0 * glow
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img)

    # Crisp thin orbital framing lines (minimalist sci-fi editorial aesthetic)
    accent = (94, 214, 224) if not is_cover else (228, 196, 128)
    dim = (46, 82, 96)
    draw.rectangle([96, 84, W - 96, H - 84], outline=(28, 46, 58), width=1)
    draw.line([160, H // 2 - 122, 260, H // 2 - 122], fill=accent, width=3)
    draw.line([160, H // 2 + 126, W - 160, H // 2 + 126], fill=dim, width=1)

    f_kicker = load_font(28 if not is_cover else 30)
    f_title = load_font(62 if not is_cover else 76)
    f_sub = load_font(30 if not is_cover else 32)

    draw.text((160, H // 2 - 96), kicker, font=f_kicker, fill=accent)
    draw.text((160, H // 2 - 34), title, font=f_title, fill=(238, 244, 248))
    draw.text((160, H // 2 + 62), subtitle, font=f_sub, fill=(166, 188, 200))

    if is_cover:
        f_foot = load_font(22)
        draw.text(
            (160, H - 142),
            "UNREAL ENGINE 5.8  ·  APPLE SILICON METAL SM6  ·  1080P / 24 FPS REAL-TIME CAPTURE",
            font=f_foot,
            fill=(110, 140, 156),
        )
    return np.asarray(img, dtype=np.uint8)


def load_wav_stereo(path: Path) -> np.ndarray | None:
    if not path.exists():
        return None
    try:
        with wave.open(str(path), "rb") as wf:
            nch = wf.getnchannels()
            sw = wf.getsampwidth()
            sr = wf.getframerate()
            nframes = wf.getnframes()
            raw = wf.readframes(nframes)
        if sw == 2:
            data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        elif sw == 4:
            data = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
        elif sw == 1:
            data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
        else:
            return None
        if nch == 1:
            stereo = np.stack([data, data], axis=1)
        else:
            stereo = data.reshape(-1, nch)[:, :2]
        if sr != SR and len(stereo) > 1:
            new_len = max(1, int(round(len(stereo) * SR / sr)))
            t_old = np.linspace(0.0, 1.0, len(stereo), dtype=np.float32)
            t_new = np.linspace(0.0, 1.0, new_len, dtype=np.float32)
            out = np.empty((new_len, 2), dtype=np.float32)
            out[:, 0] = np.interp(t_new, t_old, stereo[:, 0])
            out[:, 1] = np.interp(t_new, t_old, stereo[:, 1])
            stereo = out
        return stereo
    except Exception:
        return None


def synth_tone(freq: float, dur: float, amp: float = 0.25, fm: float = 0.0, fade_in: float = 0.015, fade_out: float = 0.06) -> np.ndarray:
    n = max(1, int(dur * SR))
    t = np.arange(n, dtype=np.float32) / SR
    phase = 2.0 * math.pi * freq * t
    if fm > 0.0:
        phase = phase + 2.5 * np.sin(2.0 * math.pi * fm * t)
    sig = np.sin(phase) * amp
    fi = min(n, max(1, int(fade_in * SR)))
    fo = min(n, max(1, int(fade_out * SR)))
    env = np.ones(n, dtype=np.float32)
    env[:fi] = np.linspace(0.0, 1.0, fi, dtype=np.float32)
    env[-fo:] = np.linspace(1.0, 0.0, fo, dtype=np.float32)
    sig *= env
    return np.stack([sig, sig], axis=1)


def synth_noise(dur: float, amp: float = 0.16, seed: int = 42, hp_mix: float = 0.35, fade_in: float = 0.015, fade_out: float = 0.08) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = max(1, int(dur * SR))
    x = rng.standard_normal(n).astype(np.float32)
    # Simple one-pole smoothing / crispness blend
    lp = np.convolve(x, np.ones(11, dtype=np.float32) / 11.0, mode="same")
    sig = ((1.0 - hp_mix) * lp + hp_mix * (x - lp)) * amp
    fi = min(n, max(1, int(fade_in * SR)))
    fo = min(n, max(1, int(fade_out * SR)))
    env = np.ones(n, dtype=np.float32)
    env[:fi] = np.linspace(0.0, 1.0, fi, dtype=np.float32)
    env[-fo:] = np.linspace(1.0, 0.0, fo, dtype=np.float32)
    sig *= env
    return np.stack([sig, sig], axis=1)


def synth_chime(freqs: list[float], dur: float = 0.75, amp: float = 0.18) -> np.ndarray:
    n = max(1, int(dur * SR))
    t = np.arange(n, dtype=np.float32) / SR
    acc = np.zeros(n, dtype=np.float32)
    for i, f in enumerate(freqs):
        delay = int(i * 0.075 * SR)
        if delay >= n:
            break
        sub_t = t[: n - delay]
        decay = np.exp(-sub_t * 5.2)
        acc[delay:] += (np.sin(2.0 * math.pi * f * sub_t) + 0.35 * np.sin(4.0 * math.pi * f * sub_t)) * decay
    acc *= amp / max(1, len(freqs) * 0.65)
    return np.stack([acc, acc], axis=1)


def mix_into(buf: np.ndarray, clip: np.ndarray | None, start_sec: float, gain: float = 1.0, max_dur: float | None = None) -> None:
    if clip is None or len(clip) == 0:
        return
    s = max(0, int(round(start_sec * SR)))
    if s >= len(buf):
        return
    c = clip
    if max_dur is not None:
        ml = max(1, int(round(max_dur * SR)))
        if len(c) > ml:
            c = c[:ml].copy()
            fo = min(len(c), int(0.08 * SR))
            c[-fo:, 0] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
            c[-fo:, 1] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    end = min(len(buf), s + len(c))
    n = end - s
    buf[s:end] += c[:n] * gain


def loop_fill(buf: np.ndarray, clip: np.ndarray | None, start_sec: float, dur_sec: float, gain: float, fade: float = 0.45) -> None:
    if clip is None or len(clip) == 0 or dur_sec <= 0:
        return
    s0 = max(0, int(round(start_sec * SR)))
    n = min(len(buf) - s0, int(round(dur_sec * SR)))
    if n <= 0:
        return
    reps = (n // len(clip)) + 2
    tiled = np.tile(clip, (reps, 1))[:n].copy()
    f = min(n // 2, max(1, int(fade * SR)))
    tiled[:f] *= np.linspace(0.0, 1.0, f, dtype=np.float32)[:, None]
    tiled[-f:] *= np.linspace(1.0, 0.0, f, dtype=np.float32)[:, None]
    buf[s0 : s0 + n] += tiled * gain


def main() -> None:
    OUT_MP4.parent.mkdir(parents=True, exist_ok=True)
    VERIFY_DIR.mkdir(parents=True, exist_ok=True)

    # Load reusable real project audio assets
    sfx = {
        "flash_on": load_wav_stereo(RAW_ROOT / "V23/Audio/sfx_flashlight_on.wav"),
        "flash_off": load_wav_stereo(RAW_ROOT / "V23/Audio/sfx_flashlight_off.wav"),
        "rustle": load_wav_stereo(RAW_ROOT / "V23/Audio/sfx_hand_rustle.wav"),
        "airlock_open": load_wav_stereo(RAW_ROOT / "V23/Audio/sfx_airlock_open.wav"),
        "duplex_lock": load_wav_stereo(RAW_ROOT / "Audio/SFX/sfx_duplex_lock.wav"),
        "paper_flip": load_wav_stereo(RAW_ROOT / "Audio/SFX/sfx_paper_flip.wav"),
        "rec_click": load_wav_stereo(RAW_ROOT / "Audio/SFX/sfx_rec_click.wav"),
        "fuse_weld": load_wav_stereo(RAW_ROOT / "Audio/SFX/sfx_fuse_weld.wav"),
        "door_unlock": load_wav_stereo(RAW_ROOT / "Audio/SFX/sfx_door_unlock.wav"),
        "hyd_hiss": load_wav_stereo(RAW_ROOT / "M3/Audio/SFX/sfx_hyd_hiss.wav"),
        "hyd_valve": load_wav_stereo(RAW_ROOT / "M3/Audio/SFX/sfx_hyd_valve.wav"),
        "hyd_unlock": load_wav_stereo(RAW_ROOT / "M3/Audio/SFX/sfx_hyd_unlock.wav"),
        "hyd_flow": load_wav_stereo(RAW_ROOT / "M3/Audio/SFX/sfx_hyd_flow.wav"),
        "nursery_unlatch": load_wav_stereo(RAW_ROOT / "M3/Audio/SFX/sfx_nursery_unlatch.wav"),
        "breaker_trip": load_wav_stereo(RAW_ROOT / "M4/Audio/SFX/sfx_breaker_trip.wav"),
        "breaker_main": load_wav_stereo(RAW_ROOT / "M4/Audio/SFX/sfx_breaker_main.wav"),
        "ohm_probe": load_wav_stereo(RAW_ROOT / "M4/Audio/SFX/sfx_ohm_probe.wav"),
        "copper_rub": load_wav_stereo(RAW_ROOT / "M4/Audio/SFX/sfx_copper_rub.wav"),
        "tape_reel": load_wav_stereo(RAW_ROOT / "M4/Audio/SFX/sfx_tape_reel.wav"),
        "rf_lock": load_wav_stereo(RAW_ROOT / "M4/Audio/SFX/sfx_rf_lock.wav"),
        "rf_sample": load_wav_stereo(RAW_ROOT / "M4/Audio/SFX/sfx_rf_sample.wav"),
        "radio_commons": load_wav_stereo(RAW_ROOT / "Audio/Radio/radio_commons.wav"),
        "radio_garden": load_wav_stereo(RAW_ROOT / "M3/Audio/Radio/radio_garden.wav"),
        "ambience": load_wav_stereo(RAW_ROOT / "Audio/clinic_ambience.wav"),
        "bgm_orbital_drift": load_wav_stereo(RAW_ROOT / "Audio/BGM/bgm_orbital_drift.wav"),
        "bgm_crisis_pulse": load_wav_stereo(RAW_ROOT / "Audio/BGM/bgm_crisis_pulse.wav"),
        "bgm_warm_memory": load_wav_stereo(RAW_ROOT / "Audio/BGM/bgm_warm_memory.wav"),
        "bgm_epilogue_shore": load_wav_stereo(RAW_ROOT / "Audio/BGM/bgm_epilogue_shore.wav"),
    }

    # Discover and validate all 8 demo captures
    demo_entries = []
    for demo_id, kicker, title, subtitle, bgm_key, verify_frac in CHAPTERS:
        d = CAP_ROOT / demo_id
        frames = sorted(d.glob("frame_*.png"))
        if not frames:
            raise FileNotFoundError(f"Missing captured frames in {d}")
        events = []
        ev_file = d / "events.jsonl"
        if ev_file.exists():
            for line in ev_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line:
                    events.append(json.loads(line))
        demo_entries.append((demo_id, kicker, title, subtitle, bgm_key, verify_frac, frames, events))
        print(f"[COLLECT] {demo_id}: {len(frames)} frames ({len(frames)/FPS:.2f}s), {len(events)} events")

    # Timeline layout in exact frames at 24 fps
    INTRO_F = int(round(2.4 * FPS))      # 58 frames
    CARD_F = int(round(1.5 * FPS))       # 36 frames
    OUTRO_F = int(round(2.0 * FPS))      # 48 frames
    FADE_F = 8                           # 0.33s smooth fade in/out

    total_frames = INTRO_F + OUTRO_F + sum(CARD_F + len(e[6]) for e in demo_entries)
    total_sec = total_frames / FPS
    print(f"[TIMELINE] Total {total_frames} frames ({total_sec:.2f}s @ {FPS}fps)")

    # Prepare stereo 48kHz audio master buffer
    audio = np.zeros((int(math.ceil(total_sec * SR)) + SR, 2), dtype=np.float32)

    # Subtle continuous orbital cabin ambience bed underneath everything
    loop_fill(audio, sfx["ambience"], 0.0, total_sec, gain=0.14, fade=1.2)
    # Intro / outro gentle musical bookends
    loop_fill(audio, sfx["bgm_epilogue_shore"], 0.0, INTRO_F / FPS + 0.5, gain=0.22, fade=0.8)
    mix_into(audio, synth_chime([330.0, 495.0, 660.0], 1.4, 0.14), 0.15, 1.0)

    # Build audio timeline & record exact chapter gameplay timestamps for MP4 verification
    cur_f = INTRO_F
    verify_timestamps: list[tuple[int, str, float]] = []

    for idx, (demo_id, kicker, title, subtitle, bgm_key, verify_frac, frames, events) in enumerate(demo_entries, 1):
        card_start_sec = cur_f / FPS
        mix_into(audio, synth_chime([440.0, 659.25], 0.45, 0.10), card_start_sec + 0.06, 1.0)
        cur_f += CARD_F

        clip_start_sec = cur_f / FPS
        clip_dur_sec = len(frames) / FPS
        verify_timestamps.append((idx, demo_id, clip_start_sec + clip_dur_sec * verify_frac))

        # Scene-matched low-level BGM bed (cleanly ducked so SFX shine)
        loop_fill(audio, sfx.get(bgm_key), clip_start_sec, clip_dur_sec, gain=0.15, fade=0.5)

        # Frame-exact SFX placement from events.jsonl
        for ev in events:
            t_ev = clip_start_sec + float(ev["frame"]) / FPS
            name = ev["event"]
            if name == "white_light_on":
                mix_into(audio, sfx["flash_on"], t_ev, 0.85)
            elif name == "uv_on":
                mix_into(audio, sfx["flash_on"], t_ev, 0.90)
                mix_into(audio, synth_tone(240.0, 2.2, 0.055, fm=4.5, fade_in=0.12, fade_out=0.35), t_ev + 0.05, 1.0)
            elif name == "uv_clue_found":
                mix_into(audio, sfx["duplex_lock"], t_ev, 0.72)
                mix_into(audio, synth_chime([587.33, 880.0, 1174.66], 0.85, 0.16), t_ev, 1.0)
            elif name == "steam_burst_loop":
                mix_into(audio, sfx["hyd_hiss"], t_ev, 0.42, max_dur=1.2)
            elif name == "steam_blast_pushback":
                mix_into(audio, sfx["hyd_hiss"], t_ev, 0.95, max_dur=1.6)
                mix_into(audio, synth_noise(0.95, 0.24, seed=101, hp_mix=0.45), t_ev, 1.0)
                mix_into(audio, synth_tone(68.0, 0.35, 0.28, fade_in=0.005, fade_out=0.25), t_ev, 1.0)
            elif name == "valve_crank_start":
                mix_into(audio, sfx["hyd_valve"], t_ev, 0.78)
            elif name == "valve_crank_tick":
                mix_into(audio, sfx["hyd_valve"], t_ev, 0.72)
            elif name == "valve_sealed":
                mix_into(audio, sfx["hyd_unlock"], t_ev, 0.82)
                mix_into(audio, sfx["duplex_lock"], t_ev + 0.12, 0.55)
            elif name == "breaker_overload_trip":
                mix_into(audio, sfx["breaker_trip"], t_ev, 0.95)
                mix_into(audio, sfx["fuse_weld"], t_ev + 0.04, 0.85)
                mix_into(audio, synth_noise(0.42, 0.26, seed=202, hp_mix=0.72), t_ev, 1.0)
            elif name == "lift_blackout":
                mix_into(audio, synth_tone(54.0, 1.15, 0.26, fade_in=0.01, fade_out=0.85), t_ev, 1.0)
            elif name == "emergency_red_on":
                for p in range(4):
                    mix_into(audio, synth_tone(185.0, 0.28, 0.11, fade_in=0.03, fade_out=0.14), t_ev + p * 0.62, 1.0)
            elif name == "lift_lights_restored":
                mix_into(audio, sfx["breaker_main"], t_ev, 0.75)
            elif name == "copper_inspect_open":
                mix_into(audio, sfx["rustle"], t_ev, 0.65)
            elif name == "copper_rub_stroke":
                mix_into(audio, sfx["copper_rub"], t_ev, 0.58, max_dur=0.45)
                mix_into(audio, synth_noise(0.32, 0.075, seed=int(t_ev * 100), hp_mix=0.68), t_ev, 1.0)
            elif name == "copper_seal_complete":
                mix_into(audio, sfx["duplex_lock"], t_ev, 0.80)
                mix_into(audio, synth_chime([523.25, 659.25, 1046.5], 0.9, 0.16), t_ev, 1.0)
            elif name == "mag09_start":
                mix_into(audio, sfx["tape_reel"], t_ev, 0.45, max_dur=2.5)
            elif name == "degauss_hold_start":
                mix_into(audio, synth_tone(1000.0, 4.95, 0.16, fm=2.2, fade_in=0.04, fade_out=0.08), t_ev, 1.0)
                mix_into(audio, sfx["tape_reel"], t_ev, 0.38, max_dur=4.8)
            elif name == "degauss_overheat_cutout":
                mix_into(audio, sfx["breaker_trip"], t_ev, 0.78)
                mix_into(audio, synth_tone(780.0, 0.16, 0.20), t_ev + 0.02, 1.0)
                mix_into(audio, synth_tone(520.0, 0.24, 0.20), t_ev + 0.22, 1.0)
            elif name in ("degauss_pulse_1_on", "degauss_pulse_2_on"):
                mix_into(audio, synth_tone(1000.0, 0.70, 0.17, fade_in=0.02, fade_out=0.04), t_ev, 1.0)
                mix_into(audio, sfx["ohm_probe"], t_ev, 0.42)
            elif name in ("degauss_pulse_1_off", "degauss_pulse_2_off"):
                mix_into(audio, sfx["rec_click"], t_ev, 0.52)
            elif name == "journal_open":
                mix_into(audio, sfx["paper_flip"], t_ev, 0.72)
            elif name == "card_select":
                mix_into(audio, sfx["rec_click"], t_ev, 0.65)
            elif name == "deduce_link_1":
                mix_into(audio, sfx["duplex_lock"], t_ev, 0.78)
                mix_into(audio, synth_chime([523.25, 783.99], 0.7, 0.15), t_ev, 1.0)
            elif name == "deduce_link_2":
                mix_into(audio, sfx["duplex_lock"], t_ev, 0.85)
                mix_into(audio, synth_chime([587.33, 880.0, 1174.66], 0.9, 0.18), t_ev, 1.0)
            elif name == "lamp_off":
                mix_into(audio, sfx["flash_off"], t_ev, 0.82)
            elif name == "lamp_on":
                mix_into(audio, sfx["flash_on"], t_ev, 0.82)
            elif name == "door_open":
                mix_into(audio, sfx["door_unlock"], t_ev, 0.78)
                mix_into(audio, sfx["airlock_open"], t_ev + 0.08, 0.55, max_dur=1.2)
            elif name == "radio_open":
                mix_into(audio, sfx["rec_click"], t_ev, 0.72)
                mix_into(audio, synth_noise(2.0, 0.085, seed=303, hp_mix=0.55), t_ev, 1.0)
            elif name == "radio_step":
                mix_into(audio, sfx["rf_sample"], t_ev, 0.36, max_dur=0.18)
                mix_into(audio, synth_noise(0.14, 0.09, seed=int(t_ev * 1000) % 9999, hp_mix=0.65), t_ev, 1.0)
            elif name == "radio_lock_914":
                mix_into(audio, sfx["rf_lock"], t_ev, 0.82)
                mix_into(audio, sfx["radio_commons"], t_ev + 0.12, 0.52, max_dur=2.25)
            elif name == "nursery_mist_spray":
                mix_into(audio, sfx["nursery_unlatch"], t_ev, 0.65)
                mix_into(audio, sfx["hyd_flow"], t_ev + 0.05, 0.55, max_dur=1.8)
                mix_into(audio, synth_noise(1.35, 0.11, seed=404, hp_mix=0.78, fade_in=0.08, fade_out=0.45), t_ev + 0.05, 1.0)
                mix_into(audio, sfx["radio_garden"], t_ev + 0.45, 0.36, max_dur=2.6)

        cur_f += len(frames)

    # Outro music & gentle master fade-out
    outro_start = cur_f / FPS
    loop_fill(audio, sfx["bgm_epilogue_shore"], outro_start - 0.5, OUTRO_F / FPS + 0.5, gain=0.26, fade=0.8)
    exact_samples = int(round(total_sec * SR))
    audio = audio[:exact_samples]
    fade_end = min(len(audio), int(0.8 * SR))
    audio[-fade_end:] *= np.linspace(1.0, 0.0, fade_end, dtype=np.float32)[:, None]

    # Soft tanh limiter for smooth broadcast loudness without clipping
    peak = float(np.max(np.abs(audio)))
    if peak > 0.01:
        audio = np.tanh(audio * (0.92 / max(0.75, peak))) * 0.90

    with tempfile.TemporaryDirectory() as tmpdir:
        wav_path = Path(tmpdir) / "master_audio.wav"
        pcm16 = np.clip(audio * 32767.0, -32767, 32767).astype(np.int16)
        with wave.open(str(wav_path), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(pcm16.tobytes())

        # Stream raw 1080p RGB24 frames directly into ffmpeg H.264 + AAC muxer
        cmd = [
            FFMPEG,
            "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-pix_fmt", "rgb24",
            "-s", f"{W}x{H}",
            "-r", str(FPS),
            "-i", "pipe:0",
            "-i", str(wav_path),
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "17",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-ar", str(SR),
            "-movflags", "+faststart",
            "-shortest",
            str(OUT_MP4),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        assert proc.stdin is not None

        def write_fade_card(card_rgb: np.ndarray, num_frames: int) -> None:
            for i in range(num_frames):
                alpha = 1.0
                if i < FADE_F:
                    alpha = (i + 1) / float(FADE_F)
                elif i >= num_frames - FADE_F:
                    alpha = (num_frames - i) / float(FADE_F)
                if alpha < 0.999:
                    frame = (card_rgb.astype(np.float32) * alpha).astype(np.uint8)
                else:
                    frame = card_rgb
                proc.stdin.write(frame.tobytes())

        # 1. Cover Intro (2.4s)
        intro_card = render_card(
            "AFTERTONE: WANGCHAO  //  VERSION 3.1 SHOWCASE",
            "《余响：望潮号》v3.1 新机制实机体验演示",
            "独立紫外取证 · 4 项硬核实操 · 矛盾连线推演 · 真实环境交互机关",
            is_cover=True,
        )
        write_fade_card(intro_card, INTRO_F)

        # 2. All 8 Chapters (1.5s title card + untouched 1080p real UE gameplay frames with gentle edge fade)
        for demo_id, kicker, title, subtitle, _bgm, _vf, frames, _events in demo_entries:
            card = render_card(kicker, title, subtitle, is_cover=False)
            write_fade_card(card, CARD_F)
            nf = len(frames)
            for i, fp in enumerate(frames):
                im = Image.open(fp).convert("RGB")
                if im.size != (W, H):
                    im = im.resize((W, H), Image.Resampling.LANCZOS)
                arr = np.asarray(im, dtype=np.uint8)
                # Subtle 6-frame fade-in/out on clip boundaries; ZERO watermark over gameplay!
                if i < 6:
                    arr = (arr.astype(np.float32) * ((i + 1) / 6.0)).astype(np.uint8)
                elif i >= nf - 6:
                    arr = (arr.astype(np.float32) * ((nf - i) / 6.0)).astype(np.uint8)
                proc.stdin.write(arr.tobytes())

        # 3. Outro Card (2.0s)
        outro_card = render_card(
            "AFTERTONE: WANGCHAO  //  v3.1 READY",
            "全员实机验证通过 · 敬请登舰体验",
            "Unreal Engine 5.8 C++ & Slate  ·  零作弊实机录制  ·  MacBook Pro Metal SM6",
            is_cover=True,
        )
        write_fade_card(outro_card, OUTRO_F)

        proc.stdin.close()
        stderr_out = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"ffmpeg failed ({ret}):\n{stderr_out[-1200:]}")

    print(f"[MASTER_DONE] {OUT_MP4} ({OUT_MP4.stat().st_size / (1024 * 1024):.2f} MB)")

    # Extract 8 key verification frames directly from the final mastered MP4!
    for idx, demo_id, ts in verify_timestamps:
        out_png = VERIFY_DIR / f"verify_{idx:02d}_{demo_id}.png"
        subprocess.run(
            [FFMPEG, "-y", "-ss", f"{ts:.3f}", "-i", str(OUT_MP4), "-frames:v", "1", "-q:v", "2", str(out_png)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        print(f"[VERIFY_FRAME] #{idx:02d} @ {ts:.2f}s -> {out_png.name}")


if __name__ == "__main__":
    main()
