#!/usr/bin/env python3
"""C2 Physical Acoustics DSP Mastering, Clean No-Hardsub 8xMP4 Cinema Assembly,
3-Track Sample-Locked Cinema Stems (BGM/SFX/VO), Real-Time Bilingual Subtitle Export,
and FFmpeg EBU R128 / True-Peak Automated QC Gate.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image
from scipy.signal import butter, filtfilt, resample_poly

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SR = 48000
W, H = 1920, 1080
FPS = 24

UE_ROOT = Path(__file__).resolve().parent.parent
C2_DIR = UE_ROOT / "Saved/V40/C2_Audio"
RAW_VO_DIR = C2_DIR / "raw_vo"
BENCH_DIR = C2_DIR / "benchmark"
AUDIT_DIR = C2_DIR / "audit_samples"

CLIPS_DIR = Path(
    os.environ.get(
        "AFTERTONE_CINEMA_DIR",
        "/Users/luolingrui/agent_workspace/video-studio/google-flow/aftertone-cinema",
    )
) / "clips"

UE_MOVIES = UE_ROOT / "Content/Movies"
UE_CINEMA_WAV = UE_ROOT / "RawAssets/CinemaAudio"
RAW_AUDIO = UE_ROOT / "RawAssets/Audio"
RAW_M3_AUDIO = UE_ROOT / "RawAssets/M3/Audio"
RAW_M4_AUDIO = UE_ROOT / "RawAssets/M4/Audio"
HULL_KNOCK_WAV = RAW_AUDIO / "SFX/sfx_hull_knock_sssl.wav"

CINEMA_SUBS_JSON = UE_ROOT / "Content/Localization/cinema_subtitles.json"
EN_JSON = UE_ROOT / "Content/Localization/en.json"


# =============================================================================
# Core I/O & FFmpeg Helpers
# =============================================================================

def run_ff(args: list[str], capture: bool = False) -> subprocess.CompletedProcess:
    res = subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "info" if capture else "error", *args],
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg failed:\n{' '.join(args)}\n{res.stderr[-2000:]}")
    return res


def probe_video_exact(path: Path) -> tuple[float, int]:
    """Decode video stream to null with FFmpeg to get exact frame count and container/stream duration."""
    p = subprocess.run(
        [FFMPEG, "-hide_banner", "-i", str(path), "-map", "0:v:0", "-c", "copy", "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    n_frames = 0
    dur_s = 0.0
    for ln in p.stderr.splitlines():
        if "Duration:" in ln and dur_s <= 0.0:
            ts = ln.split("Duration:")[1].split(",")[0].strip()
            hh, mm, ss = ts.split(":")
            dur_s = int(hh) * 3600.0 + int(mm) * 60.0 + float(ss)
        m = re.search(r"frame=\s*(\d+)", ln)
        if m:
            n_frames = int(m.group(1))
    if n_frames > 0:
        return round(n_frames / float(FPS), 6), n_frames
    return dur_s, int(round(dur_s * FPS))


def detect_speech_bounds(sig: np.ndarray, sr: int = SR, thresh_db: float = -32.0) -> tuple[float, float]:
    """Return exact (start_sec, end_sec) of active vocal energy via 20ms RMS envelope (excludes leading silence & reverb tail)."""
    n = len(sig)
    if n < int(0.04 * sr):
        return 0.0, n / float(sr)
    win = max(1, int(0.020 * sr))
    hop = max(1, int(0.010 * sr))
    n_win = max(1, (n - win) // hop + 1)
    rms = np.empty(n_win, dtype=np.float32)
    for k in range(n_win):
        seg = sig[k * hop : k * hop + win]
        rms[k] = float(np.sqrt(np.mean(seg * seg))) if len(seg) else 0.0
    pk = float(np.max(rms))
    if pk <= 1e-6:
        return 0.0, n / float(sr)
    thr = pk * (10.0 ** (thresh_db / 20.0))
    active = np.where(rms >= thr)[0]
    if len(active) == 0:
        return 0.0, n / float(sr)
    t0 = max(0.0, (int(active[0]) * hop) / float(sr))
    t1 = min(n / float(sr), (int(active[-1]) * hop + win) / float(sr))
    return t0, max(t0 + 0.25, t1)


def probe_duration(path: Path) -> float:
    p = subprocess.run([FFMPEG, "-i", str(path)], capture_output=True, text=True)
    for ln in p.stderr.splitlines():
        if "Duration:" in ln:
            ts = ln.split("Duration:")[1].split(",")[0].strip()
            hh, mm, ss = ts.split(":")
            return int(hh) * 3600.0 + int(mm) * 60.0 + float(ss)
    return 7.0


def decode_audio_mono(path: Path, sr: int = SR) -> np.ndarray:
    cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    raw = subprocess.check_output(cmd)
    if not raw:
        return np.zeros(0, dtype=np.float32)
    return np.frombuffer(raw, dtype=np.float32).copy()


def write_wav_pcm16(path: Path, samples: np.ndarray, sr: int = SR) -> None:
    """Write mono (1D) or stereo (2, N) float32 array as 16-bit PCM WAV with hard NaN-free & <= -1.0 dBTP guard."""
    assert np.all(np.isfinite(samples)), f"Non-finite audio sample detected before writing {path}!"
    path.parent.mkdir(parents=True, exist_ok=True)
    ceil = 10.0 ** (-1.05 / 20.0)  # ~0.886 (-1.05 dBFS hard ceiling -> guaranteed <= -1.0 dBTP)
    if samples.ndim == 1:
        pk = float(np.max(np.abs(samples))) if len(samples) else 0.0
        sig = samples * (ceil / pk) if pk > ceil else samples
        pcm = np.clip(sig, -1.0, 1.0)
        data = (pcm * 32767.0).astype("<i2").tobytes()
        nch = 1
    else:
        assert samples.shape[0] == 2
        pk = float(np.max(np.abs(samples))) if samples.size else 0.0
        sig = samples * (ceil / pk) if pk > ceil else samples
        L = np.clip(sig[0], -1.0, 1.0)
        R = np.clip(sig[1], -1.0, 1.0)
        inter = np.empty(len(L) * 2, dtype="<i2")
        inter[0::2] = (L * 32767.0).astype("<i2")
        inter[1::2] = (R * 32767.0).astype("<i2")
        data = inter.tobytes()
        nch = 2
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(nch)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(data)


def measure_ebur128(path: Path) -> dict:
    """Measure true Integrated Loudness (LUFS), LRA, and True Peak (dBTP) via FFmpeg ebur128."""
    res = subprocess.run(
        [FFMPEG, "-hide_banner", "-nostats", "-i", str(path), "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    txt = res.stderr
    # Parse final Summary block
    m_i = re.findall(r"^\s*I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", txt, flags=re.M)
    m_lra = re.findall(r"^\s*LRA:\s*(-?\d+(?:\.\d+)?)\s*LU", txt, flags=re.M)
    m_tp = re.findall(r"^\s*Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", txt, flags=re.M)
    with wave.open(str(path), "rb") as wf:
        dur = wf.getnframes() / float(wf.getframerate())
        nch = wf.getnchannels()
        sr = wf.getframerate()
        nframes = wf.getnframes()
    return {
        "duration_s": round(dur, 4),
        "frames": nframes,
        "channels": nch,
        "sr": sr,
        "integrated_lufs": float(m_i[-1]) if m_i else -70.0,
        "lra_lu": float(m_lra[-1]) if m_lra else 0.0,
        "true_peak_dbtp": float(m_tp[-1]) if m_tp else -99.0,
    }


def loudnorm_two_pass_to_file(src_wav: Path, dst_wav: Path, target_i: float = -16.0, target_tp: float = -1.2, target_lra: float = 9.0) -> dict:
    """Apply clean FFmpeg EBU R128 loudness normalization + strict true-peak limiter."""
    # First measure raw stats
    m0 = measure_ebur128(src_wav)
    # Use linear gain + alimiter for short clips (< 4.5s) where loudnorm dynamic pump can distort tails,
    # and true 2-pass loudnorm for longer clips!
    if m0["duration_s"] < 4.5 or m0["integrated_lufs"] <= -55.0:
        gain_db = max(-18.0, min(18.0, target_i - m0["integrated_lufs"])) if m0["integrated_lufs"] > -55.0 else 0.0
        lim_lin = 10.0 ** (target_tp / 20.0)
        af = f"volume={gain_db:.2f}dB,alimiter=limit={lim_lin:.4f}:attack=3:release=40:level=disabled"
        run_ff(["-y", "-i", str(src_wav), "-af", af, "-ar", str(SR), "-c:a", "pcm_s16le", str(dst_wav)])
    else:
        p1 = subprocess.run(
            [
                FFMPEG, "-hide_banner", "-i", str(src_wav),
                "-af", f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
                "-f", "null", "-",
            ],
            capture_output=True,
            text=True,
        )
        m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, re.S)
        if m:
            st = json.loads(m.group(0))
            af = (
                f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:"
                f"measured_I={st['input_i']}:measured_TP={st['input_tp']}:"
                f"measured_LRA={st['input_lra']}:measured_thresh={st['input_thresh']}:"
                f"offset={st['target_offset']}:linear=true"
            )
        else:
            af = f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}"
        run_ff(["-y", "-i", str(src_wav), "-af", af, "-ar", str(SR), "-c:a", "pcm_s16le", str(dst_wav)])
    # Hard safety check: if true peak still > -1.05 dBTP, trim gently
    m1 = measure_ebur128(dst_wav)
    if m1["true_peak_dbtp"] > -1.05:
        trim_db = -1.20 - m1["true_peak_dbtp"]
        tmp = dst_wav.with_suffix(".trim.wav")
        run_ff(["-y", "-i", str(dst_wav), "-af", f"volume={trim_db:.2f}dB", "-ar", str(SR), "-c:a", "pcm_s16le", str(tmp)])
        tmp.replace(dst_wav)
        m1 = measure_ebur128(dst_wav)
    return m1


# =============================================================================
# Physical Acoustics DSP Building Blocks (48 kHz float32)
# =============================================================================

def butter_filter(sig: np.ndarray, btype: str, cutoff, order: int = 4) -> np.ndarray:
    nyq = 0.5 * SR
    if isinstance(cutoff, (tuple, list)):
        wn = [max(0.0005, min(0.999, c / nyq)) for c in cutoff]
    else:
        wn = max(0.0005, min(0.999, cutoff / nyq))
    b, a = butter(order, wn, btype=btype)
    if len(sig) < 32:
        return sig.copy()
    return filtfilt(b, a, sig).astype(np.float32)


def peaking_eq_fft(sig: np.ndarray, freq_hz: float, gain_db: float, width_hz: float) -> np.ndarray:
    n = len(sig)
    if n < 16:
        return sig.copy()
    spec = np.fft.rfft(sig)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    lin_gain = 10.0 ** (gain_db / 20.0)
    curve = 1.0 + (lin_gain - 1.0) * np.exp(-0.5 * ((freqs - freq_hz) / width_hz) ** 2)
    return np.fft.irfft(spec * curve.astype(np.float32), n=n).astype(np.float32)


def steel_cabin_reverb_mono(sig: np.ndarray, wet: float = 0.10, rt60: float = 0.35) -> np.ndarray:
    """Short steel orbital cabin impulse response (RT60 ~0.35s, 8-12% wet, metallic early reflections)."""
    pad = int(0.45 * SR)
    x = np.concatenate([sig, np.zeros(pad, dtype=np.float32)])
    n = len(x)
    # Deterministic metallic bulkhead early reflections + damped tail
    taps = [
        (0.011, 0.55), (0.023, 0.44), (0.039, 0.36), (0.061, 0.28),
        (0.094, 0.22), (0.137, 0.16), (0.191, 0.11), (0.263, 0.06), (0.340, 0.03),
    ]
    rev = np.zeros(n, dtype=np.float32)
    for d_s, g in taps:
        d = int(d_s * SR)
        decay = math.exp(-6.9078 * d_s / max(rt60, 0.1))
        if d < n:
            rev[d:] += x[:-d] * float(g * decay)
    rev = butter_filter(rev, "bandpass", (160.0, 4200.0), order=2)
    out = x * (1.0 - wet * 0.35) + rev * wet
    # Trim silent tail smoothly back to speech + 0.18s natural decay
    end_n = min(len(out), len(sig) + int(0.20 * SR))
    out = out[:end_n]
    fo = min(int(0.060 * SR), len(out) // 4)
    if fo > 0:
        out[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return out.astype(np.float32)


def make_ptt_click(rng: np.random.Generator, is_release: bool = False) -> np.ndarray:
    """Realistic handheld transceiver PTT mechanical micro-switch click + brief squelch burst."""
    dur = 0.065 if is_release else 0.085
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    noise = rng.standard_normal(n).astype(np.float32)
    sq = butter_filter(noise, "bandpass", (600.0, 3200.0), order=3)
    if not is_release:
        # Sharp switch click at t=0.008s + 45ms squelch open
        click = 0.72 * np.exp(-np.maximum(0.0, t - 0.008) * 320.0) * (t >= 0.008) * (
            np.sin(2 * np.pi * 1850.0 * t) + 0.6 * np.sin(2 * np.pi * 3100.0 * t)
        )
        sq_env = np.clip((t - 0.012) / 0.006, 0.0, 1.0) * np.exp(-np.maximum(0.0, t - 0.018) * 38.0)
        return (click + 0.24 * sq * sq_env).astype(np.float32)
    else:
        # Squelch tail + mechanical release clack
        sq_env = np.exp(-t * 48.0)
        clack = 0.58 * np.exp(-np.maximum(0.0, t - 0.022) * 280.0) * (t >= 0.022) * (
            np.sin(2 * np.pi * 1420.0 * t) + 0.5 * np.sin(2 * np.pi * 2450.0 * t)
        )
        return (0.20 * sq * sq_env + clack).astype(np.float32)


def apply_nearfield_cabin(sig: np.ndarray, wet: float = 0.10) -> np.ndarray:
    x = butter_filter(sig, "highpass", 80.0, order=4)
    x = peaking_eq_fft(x, 240.0, +1.0, 140.0)
    x = peaking_eq_fft(x, 2850.0, +1.8, 750.0)
    x = steel_cabin_reverb_mono(x, wet=wet, rt60=0.35)
    return x


def apply_shortwave_radio(
    sig: np.ndarray,
    seed: int = 101,
    ionosphere_fade: bool = False,
    emergency_dropout: bool = False,
    add_ptt: bool = True,
) -> np.ndarray:
    rng = np.random.default_rng(seed)
    # 1. Authentic 300 Hz - 3.4 kHz radio bandpass + intelligibility presence
    x = butter_filter(sig, "bandpass", (300.0, 3400.0), order=4)
    x = peaking_eq_fft(x, 1650.0, +2.6, 550.0)
    # 2. Gentle transistor soft clipping
    pk = float(np.max(np.abs(x))) or 1.0
    x = x / pk
    drive = 2.65 if emergency_dropout else 2.05
    x = np.tanh(x * drive) / math.tanh(drive)
    x = butter_filter(x, "bandpass", (300.0, 3400.0), order=2)

    # 3. Optional 91.4 MHz ionospheric slow fading (multipath wave interference over 420 km LEO)
    n = len(x)
    t = np.arange(n, dtype=np.float32) / SR
    if ionosphere_fade:
        fade = 0.74 + 0.17 * np.sin(2 * np.pi * 0.29 * t + 0.4) + 0.09 * np.sin(2 * np.pi * 0.51 * t + 1.9)
        x = x * fade.astype(np.float32)

    # 4. Orbital carrier floor (~ -40 dB relative to voice RMS)
    v_rms = float(np.sqrt(np.mean(x**2))) or 0.1
    carrier_db = -35.0 if emergency_dropout else -40.0
    noise_amp = v_rms * (10.0 ** (carrier_db / 20.0))
    raw_n = rng.standard_normal(n).astype(np.float32)
    band_n = butter_filter(raw_n, "bandpass", (320.0, 3500.0), order=2)
    band_n = band_n / (float(np.sqrt(np.mean(band_n**2))) or 1.0)
    carrier_tone = 0.14 * np.sin(2 * np.pi * 1045.0 * t).astype(np.float32)
    x = x + noise_amp * (band_n + carrier_tone)

    # 5. Optional 106.6 MHz emergency static crackles + abrupt signal dropout at end
    if emergency_dropout:
        for burst_frac in (0.28, 0.62, 0.88):
            c0 = int(burst_frac * n)
            blen = int(0.09 * SR)
            c1 = min(n, c0 + blen)
            if c1 > c0:
                bt = np.linspace(0.0, 1.0, c1 - c0, dtype=np.float32)
                b_env = np.maximum(0.0, np.sin(np.pi * bt)) ** 1.5
                x[c0:c1] = x[c0:c1] * (1.0 - 0.55 * b_env) + band_n[c0:c1] * (v_rms * 0.55 * b_env)
        # Abrupt 0.32s static dropout cutoff tail
        tail_n = int(0.32 * SR)
        tail_n_raw = butter_filter(rng.standard_normal(tail_n).astype(np.float32), "bandpass", (400.0, 3300.0), order=2)
        tail_n_raw /= (float(np.sqrt(np.mean(tail_n_raw**2))) or 1.0)
        tail_env = np.exp(-np.linspace(0.0, 4.5, tail_n, dtype=np.float32))
        x = np.concatenate([x, (tail_n_raw * v_rms * 0.42 * tail_env).astype(np.float32)])

    # 6. Pre/Post PTT mechanical micro-switch clicks
    if add_ptt:
        ptt_in = make_ptt_click(rng, is_release=False) * (v_rms * 1.45)
        ptt_out = make_ptt_click(rng, is_release=True) * (v_rms * 1.35)
        gap_in = np.zeros(int(0.055 * SR), dtype=np.float32) + noise_amp * band_n[: int(0.055 * SR)]
        gap_out = np.zeros(int(0.065 * SR), dtype=np.float32) + noise_amp * band_n[-int(0.065 * SR) :]
        x = np.concatenate([ptt_in, gap_in, x, gap_out, ptt_out])

    return x.astype(np.float32)


def append_loop_bed(sig: np.ndarray, pad_sec: float, floor_db: float, seed: int) -> np.ndarray:
    """Append subtle band-limited carrier/hiss breathing gap so looping station broadcasts never feel relentless."""
    rng = np.random.default_rng(seed)
    n_pad = int(round(pad_sec * SR))
    if n_pad <= 0:
        return sig
    v_rms = float(np.sqrt(np.mean(sig**2))) or 0.1
    bed = butter_filter(rng.standard_normal(n_pad).astype(np.float32), "bandpass", (320.0, 3500.0), order=2)
    bed /= (float(np.sqrt(np.mean(bed**2))) or 1.0)
    bed *= v_rms * (10.0 ** (floor_db / 20.0))
    fi = min(int(0.05 * SR), n_pad // 4)
    bed[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    bed[-fi:] *= np.linspace(1.0, 0.0, fi, dtype=np.float32)
    return np.concatenate([sig, bed]).astype(np.float32)


def apply_analog_tape(sig: np.ndarray, seed: int = 202, wow_depth: float = 0.008) -> np.ndarray:
    """Authentic reel-to-reel / cassette analog tape: 0.8% wow & flutter, 5.5 kHz rolloff, warm sat, -42 dB hiss."""
    rng = np.random.default_rng(seed)
    n = len(sig)
    # 1. Continuous wow (0.65 Hz) + flutter (6.4 Hz) via time-warped interpolation
    t = np.arange(n, dtype=np.float64) / SR
    # Instantaneous speed deviation ~ +/-0.8% -> integrate to get sample delay modulation
    dt_mod = (
        (wow_depth * 0.65) * np.sin(2 * np.pi * 0.65 * t + 0.3) / (2 * np.pi * 0.65)
        + (wow_depth * 0.35) * np.sin(2 * np.pi * 6.40 * t + 1.7) / (2 * np.pi * 6.40)
    )
    sample_idx = np.clip(np.arange(n, dtype=np.float64) + dt_mod * SR, 0.0, float(n - 1))
    warped = np.interp(sample_idx, np.arange(n, dtype=np.float64), sig.astype(np.float64)).astype(np.float32)

    # 2. 5.5 kHz tape head high-frequency rolloff + 95 Hz head-bump warmth
    x = butter_filter(warped, "bandpass", (95.0, 5500.0), order=3)
    x = peaking_eq_fft(x, 145.0, +2.0, 75.0)
    x = peaking_eq_fft(x, 2200.0, +1.0, 800.0)

    # 3. Warm magnetic tape saturation
    pk = float(np.max(np.abs(x))) or 1.0
    x = np.tanh((x / pk) * 1.60) / math.tanh(1.60)

    # 4. -42 dB continuous analog tape hiss
    v_rms = float(np.sqrt(np.mean(x**2))) or 0.1
    hiss_amp = v_rms * (10.0 ** (-42.0 / 20.0))
    hiss = butter_filter(rng.standard_normal(n).astype(np.float32), "bandpass", (250.0, 6200.0), order=2)
    hiss /= (float(np.sqrt(np.mean(hiss**2))) or 1.0)
    x = x + hiss_amp * hiss
    return x.astype(np.float32)


def apply_steel_bulkhead_pipe(sig: np.ndarray, seed: int = 303) -> np.ndarray:
    """Through-steel-plate & pipe-cavity acoustics (~950 Hz steel LPF + resonant tube decay)."""
    rng = np.random.default_rng(seed)
    x = butter_filter(sig, "bandpass", (135.0, 960.0), order=4)
    # Add gentle pipe cavity resonances (340 Hz & 680 Hz) so voice remains intelligible yet genuinely muffled behind steel!
    x = peaking_eq_fft(x, 340.0, +3.0, 120.0)
    x = peaking_eq_fft(x, 680.0, +2.5, 160.0)
    # Metallic tube slapback & cavity decay
    pad = int(0.32 * SR)
    xp = np.concatenate([x, np.zeros(pad, dtype=np.float32)])
    out = xp.copy()
    for d_s, g in [(0.029, 0.28), (0.064, 0.19), (0.118, 0.11), (0.195, 0.05)]:
        d = int(d_s * SR)
        if d < len(out):
            out[d:] += xp[:-d] * g
    # Faint -46 dB pipe structural rumble
    v_rms = float(np.sqrt(np.mean(out**2))) or 0.1
    rumble = butter_filter(rng.standard_normal(len(out)).astype(np.float32), "bandpass", (60.0, 320.0), order=2)
    rumble /= (float(np.sqrt(np.mean(rumble**2))) or 1.0)
    out += v_rms * (10.0 ** (-46.0 / 20.0)) * rumble
    fo = min(int(0.06 * SR), len(out) // 4)
    if fo > 0:
        out[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return out.astype(np.float32)


# =============================================================================
# Cinema Score & SFX Generators (clean separation into BGM vs SFX stems!)
# =============================================================================

def stereo_reverb(sig_l: np.ndarray, sig_r: np.ndarray, wet: float = 0.26, decay: float = 0.60) -> tuple[np.ndarray, np.ndarray]:
    n = len(sig_l)
    rev_l = np.zeros(n, dtype=np.float32)
    rev_r = np.zeros(n, dtype=np.float32)
    for d_s, g in [(0.037, 0.48), (0.089, 0.36), (0.163, 0.26), (0.271, 0.18), (0.419, 0.12), (0.613, 0.08)]:
        d = int(d_s * SR)
        if d < n:
            rev_l[d:] += sig_l[:-d] * (g * decay)
    for d_s, g in [(0.043, 0.48), (0.097, 0.36), (0.179, 0.26), (0.293, 0.18), (0.443, 0.12), (0.641, 0.08)]:
        d = int(d_s * SR)
        if d < n:
            rev_r[d:] += sig_r[:-d] * (g * decay)
    spec_l = np.fft.rfft(rev_l)
    spec_r = np.fft.rfft(rev_r)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    lp = np.clip((3800.0 - freqs) / 2600.0, 0.12, 1.0).astype(np.float32)
    rev_l = np.fft.irfft(spec_l * lp, n=n).astype(np.float32)
    rev_r = np.fft.irfft(spec_r * lp, n=n).astype(np.float32)
    return sig_l + wet * rev_l, sig_r + wet * rev_r


def add_piano_note(buf_l: np.ndarray, buf_r: np.ndarray, t0: float, freq: float, vel: float = 0.20, dur: float = 4.0, pan: float = 0.0) -> None:
    i0 = int(round(t0 * SR))
    n = min(int(round(dur * SR)), len(buf_l) - i0)
    if i0 < 0 or n <= 0:
        return
    t = np.arange(n, dtype=np.float32) / SR
    atk = 1.0 - np.exp(-t / 0.011)
    sig = (
        1.00 * np.sin(2 * np.pi * freq * t) * np.exp(-t * 0.92)
        + 0.42 * np.sin(2 * np.pi * freq * 2.001 * t + 0.2) * np.exp(-t * 1.55)
        + 0.18 * np.sin(2 * np.pi * freq * 3.004 * t + 0.6) * np.exp(-t * 2.40)
        + 0.07 * np.sin(2 * np.pi * freq * 4.009 * t + 1.1) * np.exp(-t * 3.60)
    ) * atk * vel
    buf_l[i0 : i0 + n] += sig * float(np.sqrt(0.5 * (1.0 - pan)))
    buf_r[i0 : i0 + n] += sig * float(np.sqrt(0.5 * (1.0 + pan)))


def make_cinema_score(total_samples: int, mood: str, silence_window: tuple[float, float] | None = None) -> tuple[np.ndarray, np.ndarray]:
    total_sec = total_samples / float(SR)
    t = np.linspace(0.0, total_sec, total_samples, endpoint=False, dtype=np.float32)
    sl = np.zeros(total_samples, dtype=np.float32)
    sr = np.zeros(total_samples, dtype=np.float32)

    if mood == "tension":
        progression = [
            [73.42, 110.00, 146.83, 174.61, 220.00],
            [58.27, 116.54, 146.83, 174.61, 233.08],
            [65.41, 130.81, 174.61, 220.00, 261.63],
            [55.00, 110.00, 146.83, 164.81, 220.00],
            [73.42, 110.00, 146.83, 220.00, 293.66],
        ]
        melody = [293.66, 349.23, 440.00, 349.23, 523.25, 440.00, 329.63, 293.66, 220.00, 293.66, 440.00]
        sub_hz = 36.71
    elif mood == "warm":
        progression = [
            [87.31, 130.81, 174.61, 220.00, 261.63],
            [65.41, 130.81, 164.81, 196.00, 261.63],
            [73.42, 110.00, 174.61, 220.00, 329.63],
            [87.31, 130.81, 174.61, 220.00, 349.23],
        ]
        melody = [349.23, 440.00, 523.25, 392.00, 523.25, 587.33, 440.00, 523.25, 659.25, 523.25, 698.46]
        sub_hz = 43.65
    else:
        progression = [
            [65.41, 130.81, 155.56, 196.00, 261.63],
            [51.91, 103.83, 155.56, 207.65, 246.94],
            [77.78, 116.54, 155.56, 196.00, 311.13],
            [65.41, 130.81, 196.00, 233.08, 311.13],
        ]
        melody = [392.00, 311.13, 261.63, 415.30, 392.00, 311.13, 466.16, 523.25, 392.00, 311.13, 523.25]
        sub_hz = 49.00

    step = total_sec / len(progression)
    for idx, freqs in enumerate(progression):
        t0, t1 = idx * step, (idx + 1) * step
        i0 = max(0, int(round((t0 - 0.6) * SR)))
        i1 = min(total_samples, int(round((t1 + 0.8) * SR)))
        seg_t = t[i0:i1]
        env = np.clip((seg_t - (t0 - 0.6)) / 1.4, 0.0, 1.0) * np.clip(((t1 + 0.8) - seg_t) / 1.6, 0.0, 1.0)
        env = env * env * (3.0 - 2.0 * env)
        vib = 0.0022 * np.sin(2 * np.pi * 4.6 * seg_t)
        cl = np.zeros_like(seg_t)
        cr = np.zeros_like(seg_t)
        for k, f in enumerate(freqs):
            w = 0.064 if k == 0 else (0.044 if k < 3 else 0.030)
            fl = f * (1.0 - 0.0018 + vib)
            fr = f * (1.0 + 0.0018 - vib)
            cl += w * (np.sin(2 * np.pi * fl * seg_t) + 0.32 * np.sin(2 * np.pi * fl * 2.0 * seg_t + 0.4) + 0.10 * np.sin(2 * np.pi * fl * 3.0 * seg_t))
            cr += w * (np.sin(2 * np.pi * fr * seg_t + 0.5) + 0.32 * np.sin(2 * np.pi * fr * 2.0 * seg_t + 1.1) + 0.10 * np.sin(2 * np.pi * fr * 3.0 * seg_t))
        sl[i0:i1] += cl * env
        sr[i0:i1] += cr * env

    swell = 0.52 + 0.48 * np.clip(t / max(total_sec * 0.70, 1.0), 0.0, 1.0)
    sub = 0.15 * np.sin(2 * np.pi * sub_hz * t) * (0.82 + 0.18 * np.sin(2 * np.pi * 0.17 * t)) * swell
    sl += sub
    sr += sub

    p_step = (total_sec - 2.0) / max(1, len(melody))
    for i, pf in enumerate(melody):
        add_piano_note(sl, sr, 0.5 + i * p_step, pf, vel=0.18, dur=4.0, pan=(-0.22 if i % 2 == 0 else 0.22))

    sl, sr = stereo_reverb(sl, sr, wet=0.34, decay=0.68)

    if silence_window is not None:
        s0, s1 = silence_window
        drop = np.ones(total_samples, dtype=np.float32)
        a = max(0, int(round(s0 * SR)))
        b = min(total_samples, int(round(s1 * SR)))
        fade = int(round(0.32 * SR))
        if a < b:
            drop[a : min(a + fade, b)] = np.linspace(1.0, 0.05, min(fade, b - a), dtype=np.float32)
            drop[min(a + fade, b) : max(b - fade, min(a + fade, b))] = 0.05
            if b - fade > a:
                drop[b - fade : b] = np.linspace(0.05, 1.0, fade, dtype=np.float32)
            sl *= drop
            sr *= drop

    env = np.ones(total_samples, dtype=np.float32)
    fi = min(int(1.2 * SR), total_samples // 4)
    fo = min(int(2.2 * SR), total_samples // 3)
    env[:fi] = np.linspace(0.0, 1.0, fi, dtype=np.float32)
    env[-fo:] = np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return sl * env, sr * env


def make_boom_hit(dur_sec: float = 3.2, seed: int = 9901) -> np.ndarray:
    """100% non-musical physical hull pressure-drop thud + damped broadband metallic transient (ZERO pitched chords)."""
    rng = np.random.default_rng(seed)
    n = int(round(dur_sec * SR))
    t = np.linspace(0.0, dur_sec, n, endpoint=False, dtype=np.float32)
    # Deep downward sub-pressure drop (54 Hz -> 22 Hz) with fast physical damping
    freq = 32.0 * np.exp(-t * 2.4) + 22.0
    phase = 2.0 * np.pi * np.cumsum(freq) / SR
    sub = np.sin(phase) * np.exp(-t * 1.45)
    # Broadband metallic bulkhead impact transient (pure filtered noise, zero musical intervals!)
    raw_n = rng.standard_normal(n).astype(np.float32)
    thud_n = butter_filter(raw_n, "bandpass", (75.0, 420.0), order=3) * np.exp(-t * 3.8)
    metal_n = butter_filter(raw_n, "bandpass", (550.0, 2100.0), order=3) * np.exp(-t * 11.5)
    atk = np.minimum(t / 0.012, 1.0)
    out = (0.68 * sub + 0.42 * thud_n + 0.16 * metal_n) * atk
    fo = min(int(0.35 * SR), n // 4)
    if fo > 0:
        out[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return out.astype(np.float32)


# =============================================================================
# 100% Pure Non-Musical Physical Cinema SFX Generator (ZERO Google Flow MP4 audio!)
# =============================================================================

_FOLEY_CACHE: dict[str, np.ndarray] = {}


def load_foley_mono(rel_path: str) -> np.ndarray:
    if rel_path in _FOLEY_CACHE:
        return _FOLEY_CACHE[rel_path]
    p = UE_ROOT / rel_path
    if not p.exists():
        _FOLEY_CACHE[rel_path] = np.zeros(0, dtype=np.float32)
        return _FOLEY_CACHE[rel_path]
    arr = decode_audio_mono(p, SR)
    pk = float(np.max(np.abs(arr))) if len(arr) else 0.0
    if pk > 1e-6:
        arr = (arr / pk).astype(np.float32)
    _FOLEY_CACHE[rel_path] = arr
    return arr


def overlay_foley(buf_l: np.ndarray, buf_r: np.ndarray, rel_path: str, t_sec: float, gain: float, pan: float = 0.0, lpf_hz: float = 0.0) -> None:
    sig = load_foley_mono(rel_path)
    if len(sig) == 0:
        return
    if lpf_hz > 100.0:
        sig = butter_filter(sig, "lowpass", lpf_hz, order=3)
    i0 = int(round(t_sec * SR))
    if i0 >= len(buf_l):
        return
    if i0 < 0:
        sig = sig[-i0:]
        i0 = 0
    n = min(len(sig), len(buf_l) - i0)
    if n <= 0:
        return
    gl = gain * float(math.sqrt(0.5 * (1.0 - pan)))
    gr = gain * float(math.sqrt(0.5 * (1.0 + pan)))
    buf_l[i0 : i0 + n] += sig[:n] * gl
    buf_r[i0 : i0 + n] += sig[:n] * gr


def _band_noise_stereo(n: int, rng: np.random.Generator, lo: float, hi: float, order: int = 3) -> tuple[np.ndarray, np.ndarray]:
    nl = butter_filter(rng.standard_normal(n).astype(np.float32), "bandpass", (lo, hi), order=order)
    nr = butter_filter(rng.standard_normal(n).astype(np.float32), "bandpass", (lo, hi), order=order)
    rl = float(np.sqrt(np.mean(nl * nl))) or 1.0
    rr = float(np.sqrt(np.mean(nr * nr))) or 1.0
    return (nl / rl).astype(np.float32), (nr / rr).astype(np.float32)


def _add_thermal_hull_ticks(bl: np.ndarray, br: np.ndarray, rng: np.random.Generator, count: int, amp: float = 0.08) -> None:
    n = len(bl)
    if n < SR:
        return
    for _ in range(count):
        pos = int(rng.uniform(0.4, max(0.5, (n / float(SR)) - 0.4)) * SR)
        tk_n = int(0.055 * SR)
        if pos + tk_n >= n:
            continue
        tt = np.arange(tk_n, dtype=np.float32) / SR
        crk = butter_filter(rng.standard_normal(tk_n).astype(np.float32), "bandpass", (600.0, 2900.0), order=3)
        crk *= np.exp(-tt * 72.0) * (amp / (float(np.max(np.abs(crk))) or 1.0))
        pan = float(rng.uniform(-0.55, 0.55))
        bl[pos : pos + tk_n] += crk * float(math.sqrt(0.5 * (1.0 - pan)))
        br[pos : pos + tk_n] += crk * float(math.sqrt(0.5 * (1.0 + pan)))


def synthesize_pure_cinema_sfx_shot(clip_name: str, n_samples: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Synthesize 100% pure non-musical environmental Foley & mechanical SFX per shot (ZERO music/chords/MP4 audio!)."""
    rng = np.random.default_rng(seed)
    t = np.arange(n_samples, dtype=np.float32) / SR
    dur = n_samples / float(SR)
    bl = np.zeros(n_samples, dtype=np.float32)
    br = np.zeros(n_samples, dtype=np.float32)

    def add_orbital_hull(level: float = 0.14):
        rl, rr = _band_noise_stereo(n_samples, rng, 36.0, 125.0, order=3)
        dl, dr = _band_noise_stereo(n_samples, rng, 190.0, 720.0, order=2)
        mod = (0.86 + 0.14 * np.sin(2.0 * np.pi * 0.19 * t + rng.uniform(0, 6.28))).astype(np.float32)
        bl[:] += (0.78 * rl + 0.22 * dl) * level * mod
        br[:] += (0.78 * rr + 0.22 * dr) * level * mod

    def add_corridor_vent(level: float = 0.12):
        vl, vr = _band_noise_stereo(n_samples, rng, 85.0, 620.0, order=2)
        al, ar = _band_noise_stereo(n_samples, rng, 650.0, 1900.0, order=2)
        sw = (0.88 + 0.12 * np.sin(2.0 * np.pi * 0.27 * t + rng.uniform(0, 6.28))).astype(np.float32)
        bl[:] += (0.75 * vl + 0.18 * al) * level * sw
        br[:] += (0.75 * vr + 0.18 * ar) * level * sw

    def add_thruster_roar(level: float = 0.20):
        tl, tr = _band_noise_stereo(n_samples, rng, 34.0, 380.0, order=3)
        hl, hr = _band_noise_stereo(n_samples, rng, 380.0, 1450.0, order=2)
        turb = (0.72 + 0.28 * np.sin(2.0 * np.pi * 0.65 * t + 0.3) * np.cos(2.0 * np.pi * 0.21 * t)).astype(np.float32)
        bl[:] += (0.82 * tl + 0.24 * hl) * level * turb
        br[:] += (0.82 * tr + 0.24 * hr) * level * turb

    def add_harbor_ocean(level: float = 0.16, wind_level: float = 0.08):
        # Stereo decorrelated surf swells + gentle dawn sea breeze (pure broadband noise, zero tonal notes!)
        sl, sr = _band_noise_stereo(n_samples, rng, 110.0, 1750.0, order=2)
        wl, wr = _band_noise_stereo(n_samples, rng, 260.0, 1050.0, order=2)
        dl, dr = _band_noise_stereo(n_samples, rng, 45.0, 150.0, order=2)
        wave_l = (0.48 + 0.52 * np.maximum(0.0, np.sin(2.0 * np.pi * 0.19 * t + 0.2)) ** 1.6).astype(np.float32)
        wave_r = (0.48 + 0.52 * np.maximum(0.0, np.sin(2.0 * np.pi * 0.17 * t + 1.5)) ** 1.6).astype(np.float32)
        gust = (0.65 + 0.35 * np.sin(2.0 * np.pi * 0.13 * t + 0.8)).astype(np.float32)
        bl[:] += (sl * wave_l * level) + (wl * gust * wind_level) + (dl * level * 0.35)
        br[:] += (sr * wave_r * level) + (wr * gust * wind_level) + (dr * level * 0.35)

    def add_radio_static_burst(t_sec: float, burst_dur: float = 0.28, gain: float = 0.12):
        i0 = int(round(t_sec * SR))
        bn = min(int(round(burst_dur * SR)), n_samples - i0)
        if i0 < 0 or bn <= 16:
            return
        st = butter_filter(rng.standard_normal(bn).astype(np.float32), "bandpass", (420.0, 3100.0), order=3)
        st /= (float(np.sqrt(np.mean(st * st))) or 1.0)
        env = np.maximum(0.0, np.sin(np.linspace(0.0, np.pi, bn, dtype=np.float32))) ** 1.2
        bl[i0 : i0 + bn] += st * env * gain
        br[i0 : i0 + bn] += st * env * gain

    # Shot-specific authentic physical acoustics & mechanical Foley staging
    if clip_name == "intro_s01.mp4":
        add_orbital_hull(0.15)
        _add_thermal_hull_ticks(bl, br, rng, 3, amp=0.07)
        overlay_foley(bl, br, "RawAssets/M3/Audio/SFX/sfx_hyd_hiss.wav", 0.9, 0.16, pan=-0.25, lpf_hz=1800.0)
        add_radio_static_burst(2.4, 0.24, 0.08)
    elif clip_name == "intro_s02_dock_sealed.mp4":
        add_orbital_hull(0.13)
        overlay_foley(bl, br, "RawAssets/V23/Audio/sfx_airlock_seal.wav", 0.55, 0.36, pan=0.0)
        overlay_foley(bl, br, "RawAssets/M3/Audio/SFX/sfx_hyd_hiss.wav", 2.35, 0.22, pan=0.22, lpf_hz=2200.0)
        _add_thermal_hull_ticks(bl, br, rng, 2, amp=0.09)
    elif clip_name == "intro_s03.mp4":
        add_corridor_vent(0.13)
        overlay_foley(bl, br, "RawAssets/V23/Audio/sfx_flashlight_on.wav", 0.35, 0.24, pan=0.18)
        overlay_foley(bl, br, "RawAssets/V23/Audio/sfx_step_grate_01.wav", 1.20, 0.20, pan=-0.10)
        overlay_foley(bl, br, "RawAssets/V23/Audio/sfx_step_grate_02.wav", 2.15, 0.18, pan=0.10)
        overlay_foley(bl, br, "RawAssets/V23/Audio/sfx_step_grate_03.wav", 3.25, 0.19, pan=-0.08)
        _add_thermal_hull_ticks(bl, br, rng, 3, amp=0.08)
    elif clip_name == "intro_s04.mp4":
        add_corridor_vent(0.12)
        overlay_foley(bl, br, "RawAssets/V23/Audio/sfx_airlock_open.wav", 0.45, 0.34, pan=0.0)
        overlay_foley(bl, br, "RawAssets/M4/Audio/SFX/sfx_tape_reel.wav", 2.80, 0.16, pan=-0.18)
        overlay_foley(bl, br, "RawAssets/Audio/SFX/sfx_rec_click.wav", 4.65, 0.22, pan=0.15)
    elif clip_name == "intro_s05_dry_knock.mp4":
        # Quiet dry bulkhead room tone so the three-short-one-long steel knock dominates dramatically!
        add_corridor_vent(0.05)
        _add_thermal_hull_ticks(bl, br, rng, 1, amp=0.05)
    elif clip_name == "allhands_s01.mp4":
        add_thruster_roar(0.19)
        overlay_foley(bl, br, "RawAssets/M3/Audio/SFX/sfx_pod_launch.wav", 0.30, 0.34, pan=0.0, lpf_hz=1200.0)
        overlay_foley(bl, br, "RawAssets/M3/Audio/SFX/sfx_diverter_vent.wav", max(1.8, dur * 0.55), 0.18, pan=0.15, lpf_hz=2000.0)
    elif clip_name == "allhands_s02.mp4":
        add_harbor_ocean(0.17, wind_level=0.08)
        overlay_foley(bl, br, "RawAssets/M3/Audio/SFX/sfx_hyd_hiss.wav", 2.90, 0.15, pan=-0.20, lpf_hz=1600.0)
    elif clip_name == "allhands_s03.mp4":
        add_harbor_ocean(0.14, wind_level=0.07)
        overlay_foley(bl, br, "RawAssets/V23/Audio/sfx_step_grate_01.wav", 1.35, 0.14, pan=-0.15)
        overlay_foley(bl, br, "RawAssets/V23/Audio/sfx_step_grate_02.wav", 2.25, 0.13, pan=0.12)
        overlay_foley(bl, br, "RawAssets/Audio/SFX/sfx_paper_flip.wav", max(2.8, dur * 0.52), 0.22, pan=0.08)
    elif clip_name == "lifeline_handprints.mp4":
        add_orbital_hull(0.10)
        add_corridor_vent(0.08)
        overlay_foley(bl, br, "RawAssets/M3/Audio/SFX/sfx_hyd_hiss.wav", 2.10, 0.14, pan=0.18, lpf_hz=1500.0)
        _add_thermal_hull_ticks(bl, br, rng, 2, amp=0.06)
    elif clip_name == "nursery_chairs.mp4":
        add_harbor_ocean(0.11, wind_level=0.06)
        overlay_foley(bl, br, "RawAssets/M3/Audio/SFX/sfx_nursery_unlatch.wav", 0.85, 0.20, pan=-0.12)
        overlay_foley(bl, br, "RawAssets/V23/Audio/sfx_step_grate_03.wav", 3.10, 0.12, pan=0.15)
    elif clip_name == "public_s01.mp4":
        add_orbital_hull(0.14)
        overlay_foley(bl, br, "RawAssets/M3/Audio/SFX/sfx_winch_hoist.wav", 0.35, 0.22, pan=-0.15, lpf_hz=950.0)
        overlay_foley(bl, br, "RawAssets/M4/Audio/SFX/sfx_breaker_main.wav", 2.10, 0.28, pan=0.05)
        overlay_foley(bl, br, "RawAssets/M4/Audio/SFX/sfx_rf_lock.wav", 3.40, 0.22, pan=0.18, lpf_hz=2600.0)
        overlay_foley(bl, br, "RawAssets/M4/Audio/SFX/sfx_uplink_transmit.wav", 4.45, 0.20, pan=-0.12, lpf_hz=2800.0)
        add_radio_static_burst(1.6, 0.22, 0.09)
    elif clip_name == "public_s02.mp4":
        add_harbor_ocean(0.15, wind_level=0.08)
        overlay_foley(bl, br, "RawAssets/M4/Audio/SFX/sfx_tape_reel.wav", 0.85, 0.22, pan=-0.15)
        overlay_foley(bl, br, "RawAssets/Audio/SFX/sfx_rec_click.wav", 2.85, 0.26, pan=0.12)
        add_radio_static_burst(4.2, 0.30, 0.10)
    elif clip_name == "public_s03.mp4":
        add_harbor_ocean(0.15, wind_level=0.09)
        add_thruster_roar(0.14)
        overlay_foley(bl, br, "RawAssets/M3/Audio/SFX/sfx_pod_launch.wav", 1.15, 0.30, pan=0.0, lpf_hz=720.0)
    elif clip_name == "redacted_whale.mp4":
        add_harbor_ocean(0.13, wind_level=0.07)
        overlay_foley(bl, br, "RawAssets/Audio/SFX/sfx_paper_flip.wav", 1.95, 0.24, pan=0.08)
        overlay_foley(bl, br, "RawAssets/Audio/SFX/sfx_rec_click.wav", max(3.5, dur * 0.65), 0.18, pan=-0.15)
    elif clip_name == "ferry_tender.mp4":
        add_orbital_hull(0.15)
        overlay_foley(bl, br, "RawAssets/M3/Audio/SFX/sfx_pod_launch.wav", 0.30, 0.20, pan=-0.20, lpf_hz=680.0)
        overlay_foley(bl, br, "RawAssets/V23/Audio/sfx_airlock_seal.wav", 2.45, 0.30, pan=0.0)
        overlay_foley(bl, br, "RawAssets/Audio/SFX/sfx_door_unlock.wav", 4.10, 0.24, pan=0.15)
        overlay_foley(bl, br, "RawAssets/M3/Audio/SFX/sfx_diverter_vent.wav", 5.05, 0.18, pan=-0.10, lpf_hz=1800.0)
    else:
        add_orbital_hull(0.14)

    # Smooth shot boundary crossfade envelope (0.30s fade-in/out)
    xf = min(int(0.30 * SR), n_samples // 4)
    if xf > 8:
        fi = np.linspace(0.0, 1.0, xf, dtype=np.float32)
        fo = np.linspace(1.0, 0.0, xf, dtype=np.float32)
        bl[:xf] *= fi
        br[:xf] *= fi
        bl[-xf:] *= fo
        br[-xf:] *= fo
    return bl.astype(np.float32), br.astype(np.float32)


def render_clean_dark_title_plate(out_png: Path) -> None:
    """100% TEXT-FREE dark atmospheric orbital backdrop for the final 3.8s of every cinema MP4.
    UE's live Slate CinemaTitleCardWidget renders localized ZH/EN titles dynamically over this plate!
    """
    yy, xx = np.mgrid[0:H, 0:W]
    dx = (xx - W / 2.0) / (W * 0.44)
    dy = (yy - H / 2.0) / (H * 0.44)
    glow = np.exp(-(dx * dx + dy * dy) * 2.1)
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    arr[:, :, 0] = np.clip(4 + glow * 12, 0, 255).astype(np.uint8)
    arr[:, :, 1] = np.clip(8 + glow * 28, 0, 255).astype(np.uint8)
    arr[:, :, 2] = np.clip(12 + glow * 36, 0, 255).astype(np.uint8)
    Image.fromarray(arr, mode="RGB").save(out_png)


# =============================================================================
# Literary English Translations for ALL Cinema Subtitles & Title Cards
# (merged into Content/Localization/en.json so validate_localization.py is 100%!)
# =============================================================================

CINEMA_EN_TRANSLATIONS: dict[str, str] = {
    # Title Cards (8 films x 3 fields)
    "望潮号轨道封存站 // 420 KM LEO": "ORBITAL STATION WANGCHAO // 420 KM LEO",
    "余响：望潮号": "AFTERTONE: WANGCHAO",
    "近地轨道封存站 · 三短一长，里面有人": "Decommissioned LEO Station · Three Short, One Long — Someone Is Inside",

    "东海回收港 // 归港结局 01": "EAST CHINA SEA RECOVERY PORT // ENDING 01",
    "《八个签名》": "Eight Signatures",
    "岑遥、梁秋与六名儿童全部平安抵港": "Cen Yao, Liang Qiu, and all six children arrived safely in port",

    "东海回收港 // 归港结局 02": "EAST CHINA SEA RECOVERY PORT // ENDING 02",
    "《手掌的温度》": "Warmth of a Palm",
    "岑遥、梁秋与三名儿童抵港 · 尚有三盏未熄的灯": "Cen Yao, Liang Qiu, and three children arrived · Three lamps still burn in orbit",

    "东海回收港 // 归港结局 03": "EAST CHINA SEA RECOVERY PORT // ENDING 03",
    "《六把小椅子》": "Six Small Chairs",
    "岑遥与六名儿童抵港 · 门边留着一盏回家的灯": "Cen Yao and six children arrived · A lamp stays lit by the door for home",

    "东海回收港 // 归港结局 04": "EAST CHINA SEA RECOVERY PORT // ENDING 04",
    "《一段不可撤回的录音》": "An Irrevocable Recording",
    "事故母盘公开送达十二港 · 第二艘搜救艇启航": "Unredacted master tape reached twelve ports · A second rescue craft launched",

    "东海回收港 // 归港结局 05": "EAST CHINA SEA RECOVERY PORT // ENDING 05",
    "《不公开的姓名》": "Names Unspoken",
    "铁证传遍十二港 · 六名儿童身份受到完整保护": "Proof reached twelve ports · All six children's identities remain protected",

    "东海回收港 // 归港结局 06": "EAST CHINA SEA RECOVERY PORT // ENDING 06",
    "《坐标里的春天》": "Spring in the Coordinates",
    "潮汛号接回全部六名儿童 · 耳机里留下六声报数": "Chao Xun brought home all six children · Six clear roll-calls linger in the headset",

    "东海回收港 // 归港结局 07": "EAST CHINA SEA RECOVERY PORT // ENDING 07",
    "《黑水上方的灯》": "A Light Above Dark Water",
    "梁秋与两名轮机员登船获救 · 苗圃坐标交予下一班船": "Liang Qiu and two engineers rescued · Nursery coordinates passed to the next vessel",

    # Cinema Subtitle Cues (26 narration + 4 cameos/knock)
    "［望潮号自动封存广播］“望潮号，全员撤离。”": "[Wangchao Auto-Decommission Broadcast] \"Wangchao, all hands evacuated.\"",
    "七天前，港务局签发望潮号封存令。工单只让我独自靠泊，拆回通讯信标。": "Seven days ago, the Port Authority issued Wangchao's decommissioning order. My work order was simple: dock alone and pull the communications beacon.",
    "近地轨道四百二十公里。对接环稳稳咬合，锁扣合拢。": "Four hundred twenty kilometers above Earth. The docking ring seats cleanly, and the latches lock home.",
    "可他们偏偏派了我——三年前曾在这座站里值班的旧报务员。": "Yet out of everyone, they sent me—the former radio operator who stood watch here three years ago.",
    "［记忆回响 · 岑遥］“阿澄？真是你。”": "[Memory Echo · Cen Yao] \"A-Cheng? It really is you.\"",
    "气闸加压平衡，封存门缓缓滑开。如果望潮号上真的空无一人……": "Airlock pressure equalizes. The seal bulkhead slides open. If Wangchao is truly empty...",
    "那隔着钢板传来的敲击声，又是谁？": "...then who is knocking from the other side of the steel?",
    "［舱壁拾音 · 三短一长］里面有人。": "[Bulkhead Mic · Three Short, One Long] Someone is inside.",

    "脱轨点火，防热盾切入东海上空的大气层。这一趟，我们带回了所有还能带走的人。": "Deorbit burn complete; the heat shield slices into the atmosphere over the East China Sea. This run, we brought back everyone we could carry.",
    "晨光破开海雾，三顶降落伞落进东海。回收船汽笛响起的时候，舱里终于有人松开了手。": "Dawn breaks through the sea fog as three chutes settle onto the East China Sea. When the recovery ship blows its horn, someone inside finally unclenches their fist.",
    "梁秋最后一个跨过气密线，最矮的孩子接过笔。八个人，八个签名，一个没少。": "Liang Qiu steps across the pressure line last, and the smallest child takes the pen. Eight people. Eight signatures. Not one missing.",

    "返航点火启动。你把梁秋和外圈三个孩子带上了逃生艇，隔舱里，还有三个孩子在等下一班船。": "Return burn engaged. You brought Liang Qiu and the three outer-bay children aboard the escape pod—while behind the bulkhead, three more still wait for the next ship.",
    "舷窗凝满白雾。梁秋把四只手逐一印在玻璃上，又在旁边呵出三团白气。": "Condensation clouds the porthole. Liang Qiu presses four palms onto the glass one by one, then breathes three small plumes of mist beside them.",
    "东海晨光亮起时，没人舍得擦去窗上的雾。因为轨道上，还有三盏没熄的灯。": "When dawn rises over the East China Sea, nobody bears to wipe the window clean. Up in orbit, three lamps are still burning.",

    "泵房失压之前，你守住了第七苗圃。岑遥带着六个孩子登艇，而梁秋，留在了水井另一头。": "Before the pump room lost pressure, you held the Seventh Nursery. Cen Yao boarded the pod with all six children—while Liang Qiu stayed on the far side of the shaft.",
    "［梁秋］“一共是六个。最小的那个，走路会往左偏。”": "[Liang Qiu] \"Six in all. The smallest one drifts left when he walks.\"",
    "返回舱落进黎明的东海。你把艇尾的示廓灯一直开着，一路亮进回收港。": "The capsule splashes down into the dawn sea. You leave the stern marker light burning all the way into the recovery harbor.",
    "清晨的候船厅排开六把小折椅。小穗在门边留了盏灯，她说，梁老师回来要找我们。": "Six small folding chairs line the morning waiting hall. Xiao Sui leaves a lamp by the door—she says Teacher Liang will look for us when she gets back.",

    "外环高增益天线锁定东亚海岸线。未经删节的事故母盘，传遍十二座近岸港口。": "The outer-ring high-gain dish locks onto the East Asian coast. The unredacted incident master reaches twelve coastal ports.",
    "第二天清晨，码头不再循环那句谎言。磁带倒回十七分钟，所有人终于听清了孩子的声音。": "By the next morning, the docks stop looping that lie. Rewound seventeen minutes, the tape finally lets everyone hear the child's voice.",
    "［港务台值班员］“别挂。我把船叫醒。”": "[Harbor Control Duty Officer] \"Stay on the line. I'm waking the ship.\"",
    "港务署紧急取消封存令，第二艘搜救火箭刺破晨雾点火升空。这一次，再没人能假装听不见。": "Harbor Command revokes the seal order on the spot as a second rescue rocket tears through the morning mist. This time, no one can pretend not to hear.",

    "你抹去六个孩子的真名，把铁证公之于众，把真实坐标悄然送进封闭救援频道。": "You scrubbed the six children's real names, broadcast the hard evidence to the public, and slipped the true coordinates onto the closed rescue band.",
    "黎明时分，复搜火箭刺破海雾升空。公用收音机播完事故铁证，里面没有一个孩子的名字。": "At daybreak, the second rescue rocket climbs through the fog. Public radios play the incident proof from start to finish—without a single child's name.",
    "三周后，一封没有寄件地址的平安信寄进电台。信封边按着六种颜色的小指印，里面画着一条白鲸。": "Three weeks later, a letter with no return address arrives at the station. Six tiny colored thumbprints line the envelope, and inside is a drawing of a beluga whale.",

    "你把最后一次外环电容押给潮汛号。陆禾亮起左舷绿灯，稳稳贴近第七苗圃。": "You staked the last outer-ring capacitor charge on Chao Xun. Lu He lit her port green lamp and eased right up beside the Seventh Nursery.",
    "六个小小的身影顺着软梯跨进货驳。你的耳机里，留下六声清清楚楚的报数。": "Six small silhouettes climb the rope ladder into the freighter. In your headset, six clear little voices call out their numbers.",
    "天亮时，六个孩子平安站在东海的晨光里。小穗按住录着陆禾笑声的磁带说，这段别擦。": "At sunrise, all six children stand safely in the East China Sea dawn. Xiao Sui presses her hand over the tape with Lu He's laugh and says, don't erase this part.",

    "你点亮右舷引航灯。潮汛号的探照灯光束切开轨道黑暗，把救生缆绳送进检修井。": "You ignited the starboard guide lamp. Chao Xun's searchlight cut through orbital darkness and fed the rescue line down into the service well.",
    "第一个上船的拧干湿透的工装，梁秋接过话筒，把第七苗圃的坐标慢慢念了两遍。": "The first aboard wrung out soaked coveralls, and Liang Qiu took the mic to read the Seventh Nursery's coordinates slowly—twice.",
    "天刚蒙蒙亮，下一班搜救船已沿着坐标启程。梁秋按住绳结说，留着，等孩子们回来还要考他们。": "At first light, the next rescue vessel is already underway on those coordinates. Liang Qiu holds the knotted line and says, keep it—I'll quiz the kids when they get back.",
}


# =============================================================================
# Step 1: Master ALL 31 In-Game Voices, Radios, and Awakening Foley WAVs
# =============================================================================

def master_ingame_audio(vo_manifest: dict) -> dict:
    qc_entries = {}
    with tempfile.TemporaryDirectory(prefix="aftertone_c2_dsp_") as td:
        tdir = Path(td)

        def process_clip(key: str, raw_wav: Path, dst_paths: list[Path], medium: str, seed: int, target_i: float = -16.0) -> dict:
            sig = decode_audio_mono(raw_wav, SR)
            if medium == "nearfield_cabin":
                proc = apply_nearfield_cabin(sig, wet=0.10)
            elif medium == "shortwave_radio":
                proc = apply_shortwave_radio(sig, seed=seed, ionosphere_fade=False, emergency_dropout=False, add_ptt=True)
            elif medium == "fm_ionosphere_914":
                proc = apply_shortwave_radio(sig, seed=seed, ionosphere_fade=True, emergency_dropout=False, add_ptt=True)
                proc = append_loop_bed(proc, 1.6, -40.0, seed + 50)
            elif medium == "emergency_radio_1066":
                proc = apply_shortwave_radio(sig, seed=seed, ionosphere_fade=False, emergency_dropout=True, add_ptt=True)
                proc = append_loop_bed(proc, 1.8, -36.0, seed + 51)
            elif medium == "shortwave_radio_loop":
                proc = apply_shortwave_radio(sig, seed=seed, ionosphere_fade=False, emergency_dropout=False, add_ptt=True)
                proc = append_loop_bed(proc, 1.6, -40.0, seed + 52)
            elif medium == "analog_tape":
                proc = apply_analog_tape(sig, seed=seed, wow_depth=0.008)
            elif medium == "analog_tape_loop":
                gap = np.zeros(int(0.38 * SR), dtype=np.float32)
                proc = apply_analog_tape(np.concatenate([gap, sig, gap]), seed=seed, wow_depth=0.009)
                proc = append_loop_bed(proc, 1.4, -42.0, seed + 53)
            elif medium == "steel_bulkhead_pipe":
                proc = apply_steel_bulkhead_pipe(sig, seed=seed)
            elif medium == "foley_clean":
                proc = butter_filter(sig, "highpass", 65.0, order=3)
            else:
                proc = sig

            tmp_in = tdir / f"{key}_pre.wav"
            tmp_out = tdir / f"{key}_post.wav"
            write_wav_pcm16(tmp_in, proc, SR)
            if medium == "foley_clean":
                # Keep organic quiet breathing level while capping peaks <= -1.2 dBTP
                shutil.copy2(tmp_in, tmp_out)
                stats = measure_ebur128(tmp_out)
            else:
                stats = loudnorm_two_pass_to_file(tmp_in, tmp_out, target_i=target_i, target_tp=-1.2, target_lra=9.0)

            for dp in dst_paths:
                dp.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(tmp_out, dp)
            stats["medium"] = medium
            stats["outputs"] = [str(p.relative_to(UE_ROOT)) for p in dst_paths]
            qc_entries[key] = stats
            print(f"  [IN-GAME] {key:20s} ({medium:20s}) dur={stats['duration_s']:5.2f}s I={stats['integrated_lufs']:6.1f} LUFS TP={stats['true_peak_dbtp']:6.2f} dBTP", flush=True)
            return stats

        print("\n=== Mastering In-Game Voices & Radios (Physical Acoustics DSP + EBU R128) ===", flush=True)
        # 1. Nearfield cabin dialogue (Cen Yao + A-Cheng wake_call)
        for lid, dsts in [
            ("wake_call", [RAW_AUDIO / "wake_call.wav"]),
            ("awake", [RAW_AUDIO / "awake.wav"]),
            ("meet", [RAW_AUDIO / "Voices/meet.wav"]),
            ("promise", [RAW_AUDIO / "Voices/promise.wav"]),
            ("record", [RAW_AUDIO / "Voices/record.wav"]),
            ("confide", [RAW_AUDIO / "Voices/confide.wav"]),
            ("testimony", [RAW_AUDIO / "Voices/testimony.wav"]),
            ("line", [RAW_AUDIO / "Voices/line.wav", RAW_M3_AUDIO / "Voices/line.wav"]),
            ("shoes", [RAW_AUDIO / "Voices/shoes.wav", RAW_M3_AUDIO / "Voices/shoes.wav"]),
        ]:
            process_clip(lid, Path(vo_manifest[lid]["wav"]), dsts, "nearfield_cabin", seed=7000 + len(qc_entries), target_i=-16.0)

        # 2. Analog tape (buoy drill tape & buoy_loop)
        process_clip("buoy", Path(vo_manifest["buoy"]["wav"]), [RAW_AUDIO / "Voices/buoy.wav"], "analog_tape", seed=7101, target_i=-16.5)
        process_clip("buoy_loop", Path(vo_manifest["buoy"]["wav"]), [RAW_AUDIO / "Radio/buoy_loop.wav"], "analog_tape_loop", seed=7102, target_i=-17.5)

        # 3. Shortwave / intercom / harbor radio (Lu He, Lao Yan, Cen Yao M3 comms, station PAs)
        for lid, dsts in [
            ("lu_confession", [RAW_AUDIO / "Voices/lu_confession.wav"]),
            ("lu_cargo", [RAW_AUDIO / "Voices/lu_cargo.wav"]),
            ("port_witness", [RAW_AUDIO / "Voices/port_witness.wav"]),
            ("m3_lock", [RAW_M3_AUDIO / "Voices/lock.wav"]),
            ("m3_last", [RAW_M3_AUDIO / "Voices/last.wav"]),
            ("clinic_radio", [RAW_AUDIO / "clinic_radio.wav"]),
            ("radio_commons", [RAW_AUDIO / "Radio/radio_commons.wav"]),
            ("radio_cradle", [RAW_M3_AUDIO / "Radio/radio_cradle.wav"]),
            ("radio_lift", [RAW_M4_AUDIO / "Radio/radio_lift.wav"]),
        ]:
            med = "shortwave_radio_loop" if lid.startswith(("radio_", "clinic_")) else "shortwave_radio"
            process_clip(lid, Path(vo_manifest[lid]["wav"]), dsts, med, seed=7200 + len(qc_entries), target_i=-16.8)

        # 4. 91.4 MHz East China Sea ionospheric FM spillover
        process_clip("radio_dock", Path(vo_manifest["radio_dock"]["wav"]), [RAW_AUDIO / "Radio/radio_dock.wav"], "fm_ionosphere_914", seed=7301, target_i=-17.0)

        # 5. 106.6 MHz emergency civilian relay (Liang Qiu) with abrupt static cutoff
        process_clip("radio_antenna", Path(vo_manifest["radio_antenna"]["wav"]), [RAW_M4_AUDIO / "Radio/radio_antenna.wav"], "emergency_radio_1066", seed=7302, target_i=-16.5)

        # 6. 101.2 MHz Seventh Nursery cassette (XiaoSui counting + Liang Qiu gentle reply -> analog tape!)
        s_child = decode_audio_mono(Path(vo_manifest["radio_garden_child"]["wav"]), SR)
        s_liang = decode_audio_mono(Path(vo_manifest["radio_garden_liang"]["wav"]), SR)
        # Gentle toy-chime whale melody behind XiaoSui's counting (soft, charming, vintage!)
        gap = np.zeros(int(0.32 * SR), dtype=np.float32)
        combo = np.concatenate([s_child, gap, s_liang])
        mel_l = np.zeros(len(combo), dtype=np.float32)
        mel_r = np.zeros(len(combo), dtype=np.float32)
        for idx_n, (tn, fn) in enumerate([(0.05, 523.25), (0.55, 587.33), (1.05, 659.25), (1.55, 783.99), (2.15, 740.00)]):
            add_piano_note(mel_l, mel_r, tn, fn, vel=0.055, dur=1.2, pan=0.0)
        combo = combo + 0.5 * (mel_l + mel_r)
        tmp_garden = tdir / "radio_garden_combo.wav"
        write_wav_pcm16(tmp_garden, combo, SR)
        process_clip("radio_garden", tmp_garden, [RAW_M3_AUDIO / "Radio/radio_garden.wav"], "analog_tape_loop", seed=7303, target_i=-17.0)

        # 7. Through-steel-bulkhead / pipe acoustics (Liang Qiu well & nursery)
        process_clip("m3_well", Path(vo_manifest["m3_well"]["wav"]), [RAW_M3_AUDIO / "Voices/well.wav"], "steel_bulkhead_pipe", seed=7401, target_i=-16.5)
        process_clip("m3_nursery", Path(vo_manifest["m3_nursery"]["wav"]), [RAW_M3_AUDIO / "Voices/nursery.wav"], "steel_bulkhead_pipe", seed=7402, target_i=-16.5)

        # 8. Preserve authentic CC0 female awakening breathing Foley (clean HPF + safe peak ceiling)
        for fname in ("wake_start", "wake_grip", "wake_rise", "wake_breath"):
            p = RAW_AUDIO / f"{fname}.wav"
            if p.exists():
                process_clip(fname, p, [p], "foley_clean", seed=7500)

    return qc_entries


# =============================================================================
# Step 2: Assemble Clean No-Hardsub 8xMP4 + 24 Sample-Locked Stems (BGM/SFX/VO)
#         + Exact Millisecond cinema_subtitles.json
# =============================================================================

FILMS = [
    {
        "id": "intro",
        "mood": "tension",
        "title_card": ("望潮号轨道封存站 // 420 KM LEO", "余响：望潮号", "近地轨道封存站 · 三短一长，里面有人"),
        "title_dur": 3.8,
        "shots": [
            {
                "clip": "intro_s01.mp4", "sfx_gain": 1.05, "min_dur": 6.8,
                "cues": [
                    ("char", "buoy", "analog_tape", "radio", "［望潮号自动封存广播］“望潮号，全员撤离。”"),
                    ("vo", "cinema_intro_s01"),
                ],
            },
            {"clip": "intro_s02_dock_sealed.mp4", "sfx_gain": 0.65, "min_dur": 5.85, "cues": [("vo", "cinema_intro_s02")]},
            {
                "clip": "intro_s03.mp4", "sfx_gain": 0.95, "min_dur": 6.8,
                "cues": [
                    ("vo", "cinema_intro_s03"),
                    ("char", "cameo_meet", "memory", "voice", "［记忆回响 · 岑遥］“阿澄？真是你。”"),
                ],
            },
            {"clip": "intro_s04.mp4", "sfx_gain": 1.05, "min_dur": 6.8, "cues": [("vo", "cinema_intro_s04")]},
            {
                "clip": "intro_s05_dry_knock.mp4", "sfx_gain": 0.55, "min_dur": 5.85, "drop_music_for_knock": True,
                "cues": [
                    ("vo", "cinema_intro_s05"),
                    ("knock", "［舱壁拾音 · 三短一长］里面有人。"),
                ],
            },
        ],
    },
    {
        "id": "allhands",
        "mood": "warm",
        "title_card": ("东海回收港 // 归港结局 01", "《八个签名》", "岑遥、梁秋与六名儿童全部平安抵港"),
        "title_dur": 3.8,
        "shots": [
            {"clip": "allhands_s01.mp4", "sfx_gain": 0.72, "min_dur": 6.8, "cues": [("vo", "cinema_allhands_s01")]},
            {"clip": "allhands_s02.mp4", "sfx_gain": 0.95, "min_dur": 6.8, "cues": [("vo", "cinema_allhands_s02")]},
            {"clip": "allhands_s03.mp4", "sfx_gain": 1.05, "min_dur": 6.8, "cues": [("vo", "cinema_allhands_s03")]},
        ],
    },
    {
        "id": "lifeline",
        "mood": "warm",
        "title_card": ("东海回收港 // 归港结局 02", "《手掌的温度》", "岑遥、梁秋与三名儿童抵港 · 尚有三盏未熄的灯"),
        "title_dur": 3.8,
        "shots": [
            {"clip": "allhands_s01.mp4", "sfx_gain": 0.72, "min_dur": 6.8, "cues": [("vo", "cinema_lifeline_s01")]},
            {"clip": "lifeline_handprints.mp4", "sfx_gain": 1.05, "min_dur": 6.8, "cues": [("vo", "cinema_lifeline_s02")]},
            {"clip": "allhands_s02.mp4", "sfx_gain": 0.98, "min_dur": 6.8, "cues": [("vo", "cinema_lifeline_s03")]},
        ],
    },
    {
        "id": "nursery",
        "mood": "warm",
        "title_card": ("东海回收港 // 归港结局 03", "《六把小椅子》", "岑遥与六名儿童抵港 · 门边留着一盏回家的灯"),
        "title_dur": 3.8,
        "shots": [
            {"clip": "allhands_s01.mp4", "sfx_gain": 0.72, "min_dur": 6.8, "cues": [("vo", "cinema_nursery_s01")]},
            {
                "clip": "allhands_s02.mp4", "sfx_gain": 0.95, "min_dur": 6.8,
                "cues": [
                    ("char", "cameo_nursery", "memory", "voice", "［梁秋］“一共是六个。最小的那个，走路会往左偏。”"),
                    ("vo", "cinema_nursery_s02"),
                ],
            },
            {"clip": "nursery_chairs.mp4", "sfx_gain": 1.05, "min_dur": 6.8, "cues": [("vo", "cinema_nursery_s03")]},
        ],
    },
    {
        "id": "public",
        "mood": "solemn",
        "title_card": ("东海回收港 // 归港结局 04", "《一段不可撤回的录音》", "事故母盘公开送达十二港 · 第二艘搜救艇启航"),
        "title_dur": 3.8,
        "shots": [
            {"clip": "public_s01.mp4", "sfx_gain": 0.84, "min_dur": 6.8, "cues": [("vo", "cinema_public_s01")]},
            {
                "clip": "public_s02.mp4", "sfx_gain": 0.98, "min_dur": 6.8,
                "cues": [
                    ("vo", "cinema_public_s02"),
                    ("char", "cameo_port_witness", "shortwave_radio", "radio", "［港务台值班员］“别挂。我把船叫醒。”"),
                ],
            },
            {"clip": "public_s03.mp4", "sfx_gain": 0.75, "min_dur": 6.8, "cues": [("vo", "cinema_public_s03")]},
        ],
    },
    {
        "id": "redacted",
        "mood": "solemn",
        "title_card": ("东海回收港 // 归港结局 05", "《不公开的姓名》", "铁证传遍十二港 · 六名儿童身份受到完整保护"),
        "title_dur": 3.8,
        "shots": [
            {"clip": "public_s01.mp4", "sfx_gain": 0.84, "min_dur": 6.8, "cues": [("vo", "cinema_redacted_s01")]},
            {"clip": "public_s03.mp4", "sfx_gain": 0.75, "min_dur": 6.8, "cues": [("vo", "cinema_redacted_s02")]},
            {"clip": "redacted_whale.mp4", "sfx_gain": 1.05, "min_dur": 6.8, "cues": [("vo", "cinema_redacted_s03")]},
        ],
    },
    {
        "id": "ferrynursery",
        "mood": "warm",
        "title_card": ("东海回收港 // 归港结局 06", "《坐标里的春天》", "潮汛号接回全部六名儿童 · 耳机里留下六声报数"),
        "title_dur": 3.8,
        "shots": [
            {"clip": "ferry_tender.mp4", "sfx_gain": 0.95, "min_dur": 6.8, "cues": [("vo", "cinema_ferrynursery_s01")]},
            {"clip": "allhands_s02.mp4", "sfx_gain": 0.98, "min_dur": 6.8, "cues": [("vo", "cinema_ferrynursery_s02")]},
            {"clip": "allhands_s03.mp4", "sfx_gain": 1.05, "min_dur": 6.8, "cues": [("vo", "cinema_ferrynursery_s03")]},
        ],
    },
    {
        "id": "ferrywell",
        "mood": "solemn",
        "title_card": ("东海回收港 // 归港结局 07", "《黑水上方的灯》", "梁秋与两名轮机员登船获救 · 苗圃坐标交予下一班船"),
        "title_dur": 3.8,
        "shots": [
            {"clip": "ferry_tender.mp4", "sfx_gain": 0.95, "min_dur": 6.8, "cues": [("vo", "cinema_ferrywell_s01")]},
            {"clip": "public_s02.mp4", "sfx_gain": 1.00, "min_dur": 6.8, "cues": [("vo", "cinema_ferrywell_s02")]},
            {"clip": "public_s03.mp4", "sfx_gain": 0.75, "min_dur": 6.8, "cues": [("vo", "cinema_ferrywell_s03")]},
        ],
    },
]


def shape_cinema_voice(raw_wav: Path, style: str, seed: int) -> tuple[np.ndarray, np.ndarray, float, float, float]:
    """Return (vl, vr, total_dur_s, speech_start_s, speech_end_s) where speech_start/end track actual vocal onset/offset
    excluding PTT clicks, leading silence, and trailing RT60 reverb decay!
    """
    raw = decode_audio_mono(raw_wav, SR)
    raw_t0, raw_t1 = detect_speech_bounds(raw, SR, thresh_db=-32.0)
    if style == "shortwave_radio":
        proc = apply_shortwave_radio(raw, seed=seed, add_ptt=True)
        # PTT click-in (0.085s) + squelch pre-gap (0.055s) = 0.140s before actual speech begins
        ptt_prefix_s = 0.085 + 0.055
        speech_t0 = ptt_prefix_s + raw_t0
        speech_t1 = ptt_prefix_s + raw_t1
        rms = float(np.sqrt(np.mean(proc**2))) or 1.0
        proc = proc * (0.155 / rms)
        vl, vr = stereo_reverb(proc, proc, wet=0.08, decay=0.30)
        total_dur = len(proc) / float(SR)
    elif style == "analog_tape":
        proc = apply_analog_tape(raw, seed=seed, wow_depth=0.008)
        speech_t0, speech_t1 = raw_t0, raw_t1
        rms = float(np.sqrt(np.mean(proc**2))) or 1.0
        proc = proc * (0.155 / rms)
        vl, vr = stereo_reverb(proc, proc, wet=0.08, decay=0.30)
        total_dur = len(proc) / float(SR)
    elif style == "memory":
        proc = apply_nearfield_cabin(raw, wet=0.14)
        speech_t0, speech_t1 = raw_t0, raw_t1
        rms = float(np.sqrt(np.mean(proc**2))) or 1.0
        proc = proc * (0.165 / rms)
        vl, vr = stereo_reverb(proc, proc, wet=0.18, decay=0.45)
        total_dur = len(raw) / float(SR)
    else:  # narrator (nearfield steel cabin studio VO!)
        proc = apply_nearfield_cabin(raw, wet=0.10)
        speech_t0, speech_t1 = raw_t0, raw_t1
        rms = float(np.sqrt(np.mean(proc**2))) or 1.0
        proc = proc * (0.185 / rms)
        vl, vr = proc.copy(), proc.copy()
        total_dur = len(raw) / float(SR)
    return vl.astype(np.float32), vr.astype(np.float32), total_dur, speech_t0, speech_t1


def assemble_cinema_film(film: dict, vo_manifest: dict, blank_title_png: Path) -> tuple[dict, dict]:
    fid = film["id"]
    # Quantize title plate and every shot to EXACT integer 24 fps frames BEFORE building audio OR video!
    # At 48 kHz / 24 fps, 1 video frame == EXACTLY 2000 audio samples (0.000s A/V drift!).
    samples_per_frame = SR // FPS
    assert SR % FPS == 0
    title_frames = max(1, int(round(float(film["title_dur"]) * FPS)))
    title_dur = title_frames / float(FPS)

    resolved_shots = []
    cur_frame = 0
    silence_win = None

    for s_idx, s in enumerate(film["shots"]):
        clip_path = CLIPS_DIR / s["clip"]
        if not clip_path.exists():
            raise FileNotFoundError(f"Missing raw Google Flow clip: {clip_path}")
        native_dur = probe_duration(clip_path)

        cue_objs = []
        cues_total = 0.0
        for c_idx, c in enumerate(s["cues"]):
            if c[0] == "vo":
                lid = c[1]
                meta = vo_manifest[lid]
                vl, vr, d, sp0, sp1 = shape_cinema_voice(Path(meta["wav"]), style="narrator", seed=8000 + s_idx * 10 + c_idx)
                cue_objs.append(("voice", vl, vr, d, sp0, sp1, "narrative", meta["text"]))
                cues_total += d + 0.30
            elif c[0] == "char":
                _, lid, vstyle, sub_style, txt = c
                meta = vo_manifest[lid]
                vl, vr, d, sp0, sp1 = shape_cinema_voice(Path(meta["wav"]), style=vstyle, seed=8100 + s_idx * 10 + c_idx)
                cue_objs.append(("voice", vl, vr, d, sp0, sp1, sub_style, txt))
                cues_total += d + 0.36
            elif c[0] == "knock":
                knock = decode_audio_mono(HULL_KNOCK_WAV, SR)
                pk = float(np.max(np.abs(knock))) or 1.0
                knock = knock * (0.72 / pk)
                d = len(knock) / float(SR)
                sp0, sp1 = detect_speech_bounds(knock, SR, thresh_db=-36.0)
                cue_objs.append(("knock", knock, knock, d, sp0, min(d, sp1 + 0.25), "radio", c[1]))
                cues_total += d + 0.32

        raw_shot_dur = max(float(s["min_dur"]), cues_total + 0.70)
        n_frames = max(1, int(round(raw_shot_dur * FPS)))
        shot_dur = n_frames / float(FPS)
        resolved_shots.append({
            "clip_name": s["clip"],
            "clip_path": clip_path,
            "native_dur": native_dur,
            "n_frames": n_frames,
            "shot_dur": shot_dur,
            "start_frame": cur_frame,
            "t_start": cur_frame / float(FPS),
            "sfx_gain": float(s["sfx_gain"]),
            "cues": cue_objs,
            "drop_music_for_knock": bool(s.get("drop_music_for_knock", False)),
        })
        cur_frame += n_frames

    shots_frames = cur_frame
    shots_total = shots_frames / float(FPS)
    total_frames = shots_frames + title_frames
    total_sec = total_frames / float(FPS)
    total_samples = total_frames * samples_per_frame

    sfx_l = np.zeros(total_samples, dtype=np.float32)
    sfx_r = np.zeros(total_samples, dtype=np.float32)
    vo_l = np.zeros(total_samples, dtype=np.float32)
    vo_r = np.zeros(total_samples, dtype=np.float32)
    vo_env = np.zeros(total_samples, dtype=np.float32)
    subtitle_cues = []

    for s_idx, rs in enumerate(resolved_shots):
        # 1) 100% Pure Non-Musical Physical Foley & Environment Bed -> SFX stem (ZERO Google Flow MP4 audio!)
        n_shot = rs["n_frames"] * samples_per_frame
        sl_shot, sr_shot = synthesize_pure_cinema_sfx_shot(
            rs["clip_name"], n_shot, seed=9100 + abs(hash(fid)) % 1000 + s_idx * 37
        )
        i0 = rs["start_frame"] * samples_per_frame
        i1 = min(i0 + n_shot, total_samples)
        gain_s = float(rs["sfx_gain"])
        sfx_l[i0:i1] += sl_shot[: i1 - i0] * gain_s
        sfx_r[i0:i1] += sr_shot[: i1 - i0] * gain_s

        # 2) Voice & Knock placement + real speech-envelope aligned subtitle timeline
        c_cursor = rs["t_start"] + 0.35
        shot_end_t = rs["t_start"] + rs["shot_dur"]
        for c_idx, (kind, al, ar, dur, sp0, sp1, sub_style, txt) in enumerate(rs["cues"]):
            a0 = int(round(c_cursor * SR))
            a1 = min(a0 + len(al), total_samples)
            if kind == "knock":
                if rs["drop_music_for_knock"]:
                    silence_win = (max(0.0, c_cursor - 0.35), min(total_sec, c_cursor + dur + 0.35))
                if a1 > a0:
                    sfx_l[a0:a1] += al[: a1 - a0]
                    sfx_r[a0:a1] += ar[: a1 - a0]
            else:
                if a1 > a0:
                    vo_l[a0:a1] += al[: a1 - a0]
                    vo_r[a0:a1] += ar[: a1 - a0]
                    act_s = min(a0 + int(round(sp0 * SR)), total_samples)
                    act_e = min(a0 + int(round(sp1 * SR)), total_samples)
                    if act_e > act_s:
                        vo_env[act_s:act_e] = 1.0
            # Align subtitle tightly to actual spoken vocal envelope (excluding PTT click prefix & RT60 tail!)
            next_cue_start = c_cursor + dur + 0.32
            sub_start = max(rs["t_start"] + 0.05, c_cursor + sp0 - 0.04)
            max_end = min(shot_end_t - 0.08, next_cue_start - 0.06) if (c_idx + 1 < len(rs["cues"])) else (shot_end_t - 0.08)
            sub_end = min(max_end, c_cursor + sp1 + 0.14)
            if subtitle_cues and sub_start < subtitle_cues[-1]["end_sec"] + 0.02:
                sub_start = subtitle_cues[-1]["end_sec"] + 0.02
            sub_end = max(sub_start + 0.45, sub_end)
            sub_end = min(sub_end, shots_total - 0.05)
            subtitle_cues.append({
                "start_sec": round(sub_start, 3),
                "end_sec": round(sub_end, 3),
                "style": sub_style,
                "text": txt,
            })
            c_cursor = next_cue_start

    # 3) Cinema orchestral score -> BGM stem (with smooth sidechain ducking around VO!)
    score_l, score_r = make_cinema_score(total_samples, film["mood"], silence_window=silence_win)
    win = int(0.24 * SR)
    kernel = np.ones(win, dtype=np.float32) / float(win)
    smooth_vo = np.convolve(vo_env, kernel, mode="same")

    # Sidechain duck BGM by ~ -5.5 dB and environmental SFX by ~ -5 dB during active VO
    bgm_l = score_l * 0.48 * (1.0 - 0.48 * smooth_vo)
    bgm_r = score_r * 0.48 * (1.0 - 0.48 * smooth_vo)
    sfx_l = sfx_l * 0.65 * (1.0 - 0.44 * smooth_vo)
    sfx_r = sfx_r * 0.65 * (1.0 - 0.44 * smooth_vo)

    # Pure non-musical theatrical pressure-drop thud on title card -> SFX stem
    boom = make_boom_hit(min(title_dur, 3.2), seed=9900 + abs(hash(fid)) % 100)
    bm0 = shots_frames * samples_per_frame
    bm1 = min(bm0 + len(boom), total_samples)
    if bm1 > bm0:
        sfx_l[bm0:bm1] += boom[: bm1 - bm0] * 0.46
        sfx_r[bm0:bm1] += boom[: bm1 - bm0] * 0.46

    # Normalize each cinema stem to ideal theatrical stem targets BEFORE combining so BGM/SFX/VO are
    # independently rich when soloed AND sum cleanly to ~ -16.0 LUFS with TP <= -1.2 dBTP!
    with tempfile.TemporaryDirectory(prefix=f"aftertone_c2_cal_{fid}_") as cal_td:
        ct = Path(cal_td)

        def calibrate_stem(st_l: np.ndarray, st_r: np.ndarray, name: str, target_lufs: float) -> np.ndarray:
            arr = np.stack([st_l, st_r], axis=0)
            p = ct / f"{name}_pre.wav"
            write_wav_pcm16(p, arr, SR)
            m = measure_ebur128(p)
            if m["integrated_lufs"] > -55.0:
                g = 10.0 ** (max(-14.0, min(20.0, target_lufs - m["integrated_lufs"])) / 20.0)
                arr = arr * g
            arr = np.tanh(arr * 1.15) / math.tanh(1.15) * 0.82 if float(np.max(np.abs(arr))) > 0.82 else arr
            return arr.astype(np.float32)

        bgm_st = calibrate_stem(bgm_l, bgm_r, "bgm", target_lufs=-21.5)
        sfx_st = calibrate_stem(sfx_l, sfx_r, "sfx", target_lufs=-24.5)
        vo_st  = calibrate_stem(vo_l,  vo_r,  "vo",  target_lufs=-16.8)

        raw_sum = bgm_st + sfx_st + vo_st
        tmp_sum = ct / "sum_pre.wav"
        write_wav_pcm16(tmp_sum, raw_sum, SR)
        m_pre = measure_ebur128(tmp_sum)
        gain_db = max(-6.0, min(6.0, -16.0 - m_pre["integrated_lufs"]))
        g_lin = 10.0 ** (gain_db / 20.0)
        max_pk = max(
            float(np.max(np.abs(raw_sum))) * g_lin,
            float(np.max(np.abs(bgm_st))) * g_lin,
            float(np.max(np.abs(sfx_st))) * g_lin,
            float(np.max(np.abs(vo_st))) * g_lin,
        )
        ceil = 10.0 ** (-1.20 / 20.0)
        if max_pk > ceil:
            g_lin *= ceil / max_pk

        bgm_st = (bgm_st * g_lin).astype(np.float32)
        sfx_st = (sfx_st * g_lin).astype(np.float32)
        vo_st  = (vo_st  * g_lin).astype(np.float32)
        sum_st = (bgm_st + sfx_st + vo_st).astype(np.float32)

        UE_CINEMA_WAV.mkdir(parents=True, exist_ok=True)
        p_bgm = UE_CINEMA_WAV / f"cinema_{fid}_bgm.wav"
        p_sfx = UE_CINEMA_WAV / f"cinema_{fid}_sfx.wav"
        p_vo  = UE_CINEMA_WAV / f"cinema_{fid}_vo.wav"
        p_mix = UE_CINEMA_WAV / f"cinema_{fid}.wav"

        write_wav_pcm16(p_bgm, bgm_st, SR)
        write_wav_pcm16(p_sfx, sfx_st, SR)
        write_wav_pcm16(p_vo,  vo_st,  SR)
        write_wav_pcm16(p_mix, sum_st, SR)

        qc_bgm = measure_ebur128(p_bgm)
        qc_sfx = measure_ebur128(p_sfx)
        qc_vo  = measure_ebur128(p_vo)
        qc_mix = measure_ebur128(p_mix)

    assert qc_bgm["frames"] == qc_sfx["frames"] == qc_vo["frames"] == total_samples, "Stem sample length mismatch!"

    # 4) Re-encode 100% CLEAN NO-HARDSUB 1080p 24fps MP4 with EXACT integer frame-count trim (0.000s A/V drift!)
    ff_in: list[str] = []
    for rs in resolved_shots:
        ff_in += ["-i", str(rs["clip_path"])]
    ff_in += ["-loop", "1", "-framerate", str(FPS), "-t", f"{title_dur + 1.0:.3f}", "-i", str(blank_title_png)]

    n_clips = len(resolved_shots)
    title_idx = n_clips
    fc_parts: list[str] = []
    concat_inputs = ""
    for i, rs in enumerate(resolved_shots):
        nf = rs["n_frames"]
        d = rs["shot_dur"]
        nat = rs["native_dur"]
        fade_in_f = 13 if i == 0 else 5
        fade_out_f = 11 if i == n_clips - 1 else 5
        fade_in = f",fade=t=in:s=0:n={fade_in_f}"
        fade_out = f",fade=t=out:s={max(0, nf - fade_out_f)}:n={fade_out_f}"
        pts_scale = (d / max(nat - 0.12, 1.0)) if d > nat - 0.12 else 1.0
        pts_expr = f"setpts=(PTS-STARTPTS)*{pts_scale:.5f}" if pts_scale > 1.005 else "setpts=PTS-STARTPTS"
        # Convert to exact 24 fps FIRST, clone-pad safety margin, then exact integer end_frame cut!
        fc_parts.append(
            f"[{i}:v]{pts_expr},"
            f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
            f"fps={FPS},tpad=stop_mode=clone:stop_duration=2.0,"
            f"trim=start_frame=0:end_frame={nf},setpts=PTS-STARTPTS,"
            f"format=yuv420p,setsar=1{fade_in}{fade_out}[v{i}]"
        )
        concat_inputs += f"[v{i}]"

    t_in_f = 13
    t_out_f = 17
    fc_parts.append(
        f"[{title_idx}:v]fps={FPS},trim=start_frame=0:end_frame={title_frames},setpts=PTS-STARTPTS,"
        f"format=yuv420p,setsar=1,"
        f"fade=t=in:s=0:n={t_in_f},fade=t=out:s={max(0, title_frames - t_out_f)}:n={t_out_f}[vtitle]"
    )
    concat_inputs += "[vtitle]"
    fc_parts.append(f"{concat_inputs}concat=n={n_clips + 1}:v=1:a=0[vout]")

    UE_MOVIES.mkdir(parents=True, exist_ok=True)
    ue_mp4 = UE_MOVIES / f"{fid}.mp4"
    run_ff([
        "-y", *ff_in,
        "-filter_complex", ";".join(fc_parts),
        "-map", "[vout]",
        "-r", str(FPS),
        "-c:v", "libx264", "-preset", "medium", "-crf", "19",
        "-profile:v", "main", "-bf", "0", "-g", "24", "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-an", "-movflags", "+faststart",
        str(ue_mp4),
    ])

    mp4_dur_s, mp4_frames = probe_video_exact(ue_mp4)
    mp4_vs_wav_delta = round(abs(mp4_dur_s - total_sec), 4)
    sz_mb = round(ue_mp4.stat().st_size / (1024 * 1024), 2)
    kicker, main_t, sub_t = film["title_card"]
    sub_track = {
        "duration_sec": round(total_sec, 3),
        "title_card": {
            "start_sec": round(shots_total, 3),
            "end_sec": round(total_sec, 3),
            "kicker": kicker,
            "main_title": main_t,
            "subtitle": sub_t,
        },
        "cues": subtitle_cues,
    }
    film_qc = {
        "id": fid,
        "mp4_mb": sz_mb,
        "duration_s": round(total_sec, 3),
        "expected_frames": total_frames,
        "mp4_frames": mp4_frames,
        "mp4_duration_s": round(mp4_dur_s, 3),
        "mp4_vs_wav_delta_s": mp4_vs_wav_delta,
        "samples": total_samples,
        "hardsub_free": True,
        "pure_non_musical_sfx": True,
        "bgm": qc_bgm,
        "sfx": qc_sfx,
        "vo": qc_vo,
        "sum_mix": qc_mix,
        "cues_count": len(subtitle_cues),
    }
    print(
        f"  [CINEMA] {fid:13s} {total_sec:5.3f}s (mp4={mp4_dur_s:5.3f}s, {mp4_frames}/{total_frames}f, delta={mp4_vs_wav_delta:.4f}s, {sz_mb:5.2f}MB) | "
        f"MIX I={qc_mix['integrated_lufs']:5.1f} LUFS TP={qc_mix['true_peak_dbtp']:5.2f} | "
        f"BGM={qc_bgm['integrated_lufs']:5.1f} SFX={qc_sfx['integrated_lufs']:5.1f} VO={qc_vo['integrated_lufs']:5.1f}",
        flush=True,
    )
    return sub_track, film_qc


def export_audit_samples() -> list[str]:
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    copies = [
        (BENCH_DIR / "routeA_qwen3vd_b01_whisper_suspense.wav", "01_bench_routeA_qwen3vd_whisper.wav"),
        (BENCH_DIR / "routeB_qwen3clone_b01_whisper_suspense.wav", "02_bench_routeB_qwen3clone_whisper.wav"),
        (BENCH_DIR / "routeC_voxcpm2_b01_whisper_suspense.wav", "03_bench_routeC_voxcpm2_whisper.wav"),
        (BENCH_DIR / "routeC_voxcpm2_b03a_radio_tense.wav", "04_bench_routeC_voxcpm2_luhe_tense.wav"),
        (BENCH_DIR / "routeC_voxcpm2_b03b_child_shy.wav", "05_bench_routeC_voxcpm2_xiaosui_shy.wav"),
        (RAW_AUDIO / "Voices/meet.wav", "06_ingame_cenyao_meet_nearfield.wav"),
        (RAW_M3_AUDIO / "Voices/nursery.wav", "07_ingame_liangqiu_nursery_bulkhead.wav"),
        (RAW_M3_AUDIO / "Radio/radio_garden.wav", "08_ingame_xiaosui_liangqiu_1012_tape.wav"),
        (RAW_AUDIO / "Voices/lu_confession.wav", "09_ingame_luhe_confession_shortwave.wav"),
        (RAW_AUDIO / "Radio/radio_dock.wav", "10_ingame_laoyan_914_ionosphere_fm.wav"),
        (RAW_M4_AUDIO / "Radio/radio_antenna.wav", "11_ingame_liangqiu_1066_emergency.wav"),
        (UE_CINEMA_WAV / "cinema_intro_bgm.wav", "12_cinema_intro_bgm_stem.wav"),
        (UE_CINEMA_WAV / "cinema_intro_sfx.wav", "13_cinema_intro_sfx_stem.wav"),
        (UE_CINEMA_WAV / "cinema_intro_vo.wav", "14_cinema_intro_vo_stem.wav"),
        (UE_CINEMA_WAV / "cinema_public_sfx.wav", "15_cinema_public_sfx_stem.wav"),
    ]
    saved = []
    for src, dst_name in copies:
        if src.exists():
            dst = AUDIT_DIR / dst_name
            shutil.copy2(src, dst)
            saved.append(str(dst))
    return saved


def main() -> None:
    vo_manifest = json.loads((RAW_VO_DIR / "production_manifest.json").read_text(encoding="utf-8"))

    # 1. Master all in-game voices, radios & foley
    ingame_qc = master_ingame_audio(vo_manifest)

    # 2. Remaster all 8 clean no-hardsub MP4s + 24 split cinema stems + cinema_subtitles.json
    print("\n=== Assembling 8 Clean No-Hardsub MP4s + 24 Sample-Locked Stems (BGM/SFX/VO) ===", flush=True)
    cinema_subs = {}
    cinema_qc = {}
    with tempfile.TemporaryDirectory(prefix="aftertone_c2_plate_") as td:
        blank_plate = Path(td) / "blank_orbital_plate.png"
        render_clean_dark_title_plate(blank_plate)
        for film in FILMS:
            sub_track, fqc = assemble_cinema_film(film, vo_manifest, blank_plate)
            cinema_subs[film["id"]] = sub_track
            cinema_qc[film["id"]] = fqc

    CINEMA_SUBS_JSON.parent.mkdir(parents=True, exist_ok=True)
    CINEMA_SUBS_JSON.write_text(json.dumps(cinema_subs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nWrote exact millisecond subtitle timelines -> {CINEMA_SUBS_JSON}")

    # 3. Merge all cinema subtitle & title-card English translations into Content/Localization/en.json
    en_data = json.loads(EN_JSON.read_text(encoding="utf-8"))
    added = 0
    for zh_k, en_v in CINEMA_EN_TRANSLATIONS.items():
        if zh_k not in en_data or en_data[zh_k] != en_v:
            en_data[zh_k] = en_v
            added += 1
    EN_JSON.write_text(json.dumps(en_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Updated {EN_JSON} (+{added} cinema EN entries -> total {len(en_data)})")

    # 4. Export blind-audit listening pack
    samples = export_audit_samples()

    # 5. Automated QC Gate Assertions across ALL mastered WAVs
    failures = []
    for k, st in ingame_qc.items():
        if st["true_peak_dbtp"] > -1.0:
            failures.append(f"ingame:{k} TP={st['true_peak_dbtp']} > -1.0")
        if st["medium"] != "foley_clean" and not (-19.5 <= st["integrated_lufs"] <= -13.5):
            failures.append(f"ingame:{k} I={st['integrated_lufs']} out of range")
        if st["duration_s"] < 0.8:
            failures.append(f"ingame:{k} too short ({st['duration_s']}s)")

    av_sync_table = {}
    for fid, fqc in cinema_qc.items():
        wav_dur = fqc["duration_s"]
        mp4_dur = fqc["mp4_duration_s"]
        delta_s = fqc["mp4_vs_wav_delta_s"]
        sub_dur = cinema_subs[fid]["duration_sec"]
        av_sync_table[fid] = {
            "expected_frames": fqc["expected_frames"],
            "mp4_frames": fqc["mp4_frames"],
            "mp4_duration_s": mp4_dur,
            "wav_duration_s": wav_dur,
            "subtitles_duration_s": sub_dur,
            "mp4_vs_wav_delta_s": delta_s,
            "max_stem_delta_s": round(max(
                abs(fqc["bgm"]["duration_s"] - fqc["sfx"]["duration_s"]),
                abs(fqc["bgm"]["duration_s"] - fqc["vo"]["duration_s"]),
            ), 4),
        }
        if delta_s > 0.050 or fqc["mp4_frames"] != fqc["expected_frames"]:
            failures.append(f"cinema:{fid}:av_sync mp4={mp4_dur}s ({fqc['mp4_frames']}f) vs wav={wav_dur}s ({fqc['expected_frames']}f) delta={delta_s}s > 0.050s")
        for track in ("bgm", "sfx", "vo", "sum_mix"):
            st = fqc[track]
            if st["true_peak_dbtp"] > -1.0:
                failures.append(f"cinema:{fid}:{track} TP={st['true_peak_dbtp']} > -1.0")
            if st["integrated_lufs"] <= -48.0:
                failures.append(f"cinema:{fid}:{track} silent ({st['integrated_lufs']} LUFS)")
        if not (-18.0 <= fqc["sum_mix"]["integrated_lufs"] <= -14.0):
            failures.append(f"cinema:{fid}:sum_mix I={fqc['sum_mix']['integrated_lufs']} out of [-18,-14]")

    report = {
        "status": "PASS" if not failures else "FAIL",
        "failures": failures,
        "ingame_count": len(ingame_qc),
        "cinema_films_count": len(cinema_qc),
        "cinema_split_stems_count": len(cinema_qc) * 3,
        "max_mp4_vs_wav_delta_s": round(max(v["mp4_vs_wav_delta_s"] for v in av_sync_table.values()), 4),
        "cinema_av_sync_table": av_sync_table,
        "audit_samples": samples,
        "ingame_qc": ingame_qc,
        "cinema_qc": cinema_qc,
    }
    rep_json = C2_DIR / "audio_qc_report.json"
    rep_json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n=== AUDIO QC GATE: {report['status']} (failures={len(failures)}) -> {rep_json} ===")
    if failures:
        for f in failures:
            print("  FAIL:", f)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
