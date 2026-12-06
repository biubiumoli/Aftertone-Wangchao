#!/usr/bin/env python3
"""Compose & render 5 tasteful, scene-matched cinematic ambient BGM loops for AFTERTONE v2.0.1.

Style reference: Max Richter / Jóhann Jóhannsson / Interstellar / Observation — restrained,
emotional, seamlessly loopable 48 kHz stereo tracks designed to sit warmly beneath dialogue
and contact-mic acoustic gameplay without ever clashing or feeling intrusive.

Tracks (each 48.0 seconds, seamless crossfade-looped):
  1. bgm_orbital_drift.wav  : Airlock, Tidal Commons, Cargo Lift, Voice Archive (D minor vast orbital solitude)
  2. bgm_warm_memory.wav    : Cryo Clinic C-07, Crew Quarters, Seventh Nursery (F major / Dm felt piano + warm cello)
  3. bgm_crisis_pulse.wav   : A2 90s Depressurization + 3D Vent Tunnel / B1 60s NAGRA-LIVE / Pump Steam Leak (96 BPM dark pulse)
  4. bgm_panorama_orbit.wav : 270 deg Outer Antenna Gallery, Kepler Rendezvous, Escape Pod Bay (C maj / Am celestial horizon swell)
  5. bgm_epilogue_shore.wav : Title Screen & East China Sea Recovery Port Arrival Report (G maj / Em dawn shore felt piano)
"""
from __future__ import annotations

from pathlib import Path
import wave
from pathlib import Path
import numpy as np

SR = 48000
LOOP_SEC = 48.0
TAIL_SEC = 6.0  # Extra reverb tail wrapped smoothly onto start for mathematically seamless looping!
TOTAL_SEC = LOOP_SEC + TAIL_SEC

UE_BGM_DIR = (Path(__file__).resolve().parent.parent / "RawAssets/Audio/BGM")
UE_BGM_DIR.mkdir(parents=True, exist_ok=True)
PREVIEW_DIR = (Path(__file__).resolve().parent.parent / "Saved/Audit/bgm_preview")
PREVIEW_DIR.mkdir(parents=True, exist_ok=True)


def write_wav_stereo(path: Path, left: np.ndarray, right: np.ndarray) -> None:
    L = np.clip(left, -0.95, 0.95)
    R = np.clip(right, -0.95, 0.95)
    inter = np.empty(len(L) * 2, dtype=np.int16)
    inter[0::2] = (L * 32767.0).astype(np.int16)
    inter[1::2] = (R * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(inter.tobytes())


def lowpass_fft(sig: np.ndarray, cutoff_hz: float, slope: float = 0.35) -> np.ndarray:
    spec = np.fft.rfft(sig)
    freqs = np.fft.rfftfreq(len(sig), 1.0 / SR)
    w = 1.0 / (1.0 + (freqs / max(20.0, cutoff_hz)) ** (2.0 / max(0.08, slope)))
    return np.fft.irfft(spec * w, n=len(sig)).astype(np.float32)


def lush_hall_reverb(sig_l: np.ndarray, sig_r: np.ndarray, wet: float = 0.42, decay: float = 0.72) -> tuple[np.ndarray, np.ndarray]:
    """Multi-tap diffuse orchestral hall reverb with high-frequency damping."""
    n = len(sig_l)
    wl = np.zeros(n, dtype=np.float32)
    wr = np.zeros(n, dtype=np.float32)
    taps = [
        (0.037, 0.46, 0.20), (0.061, 0.22, 0.44), (0.097, 0.38, 0.24),
        (0.149, 0.24, 0.36), (0.223, 0.31, 0.21), (0.317, 0.20, 0.29),
        (0.443, 0.24, 0.18), (0.619, 0.16, 0.22), (0.857, 0.18, 0.14),
        (1.187, 0.13, 0.16), (1.621, 0.11, 0.10), (2.143, 0.08, 0.09),
    ]
    for d_s, gl, gr in taps:
        d = int(round(d_s * SR))
        if d >= n:
            continue
        atten = decay ** (d_s * 0.95)
        wl[d:] += sig_l[:-d] * (gl * atten) + sig_r[:-d] * (gr * 0.35 * atten)
        wr[d:] += sig_r[:-d] * (gr * atten) + sig_l[:-d] * (gl * 0.35 * atten)
    wl = lowpass_fft(wl, 2600.0, 0.45)
    wr = lowpass_fft(wr, 2600.0, 0.45)
    return sig_l * (1.0 - wet * 0.35) + wl * wet, sig_r * (1.0 - wet * 0.35) + wr * wet


def wrap_seamless_loop(l_ext: np.ndarray, r_ext: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Fold reverb tail from [LOOP_SEC .. TOTAL_SEC] cleanly onto [0 .. TAIL_SEC] for click-free infinite looping!"""
    n_loop = int(round(LOOP_SEC * SR))
    n_tail = len(l_ext) - n_loop
    out_l = l_ext[:n_loop].copy()
    out_r = r_ext[:n_loop].copy()
    if n_tail > 0:
        fade = np.linspace(1.0, 0.0, n_tail, dtype=np.float32) ** 1.5
        out_l[:n_tail] += l_ext[n_loop : n_loop + n_tail] * fade
        out_r[:n_tail] += r_ext[n_loop : n_loop + n_tail] * fade
    # Gentle mastering peak normalization & warm tape saturation
    pk = max(float(np.max(np.abs(out_l))), float(np.max(np.abs(out_r))), 1e-4)
    scale = 0.72 / pk
    return np.tanh(out_l * scale * 1.15) * 0.80, np.tanh(out_r * scale * 1.15) * 0.80


def add_felt_piano(bl: np.ndarray, br: np.ndarray, t0: float, freq: float, vel: float = 0.22, dur: float = 5.2, pan: float = 0.0) -> None:
    """Intimate muted felt-piano note with soft wool hammer thump & warm overtone decay."""
    i0 = int(round(t0 * SR))
    n = min(int(round(dur * SR)), len(bl) - i0)
    if i0 < 0 or n <= 0:
        return
    t = np.arange(n, dtype=np.float32) / SR
    atk = 1.0 - np.exp(-t / 0.018)
    # Soft felt hammer transient (filtered warmth around 1.5*freq)
    thump = 0.08 * np.sin(2 * np.pi * min(freq * 0.5, 190.0) * t) * np.exp(-t * 42.0)
    sig = (
        1.00 * np.sin(2 * np.pi * freq * t) * np.exp(-t * 0.72)
        + 0.34 * np.sin(2 * np.pi * freq * 2.0008 * t + 0.15) * np.exp(-t * 1.45)
        + 0.11 * np.sin(2 * np.pi * freq * 3.0025 * t + 0.45) * np.exp(-t * 2.50)
        + 0.035 * np.sin(2 * np.pi * freq * 4.006 * t + 0.8) * np.exp(-t * 4.00)
        + thump
    ) * atk * vel
    bl[i0 : i0 + n] += sig * float(np.sqrt(0.5 * (1.0 - pan)))
    br[i0 : i0 + n] += sig * float(np.sqrt(0.5 * (1.0 + pan)))


def add_bowed_pad_chord(bl: np.ndarray, br: np.ndarray, t0: float, dur: float, freqs: list[float], amp: float = 0.075, shimmer: float = 0.0) -> None:
    """Warm detuned orchestral string/cello pad with organic vibrato & slow bow envelope."""
    i0 = max(0, int(round((t0 - 1.2) * SR)))
    i1 = min(len(bl), int(round((t0 + dur + 1.4) * SR)))
    if i1 <= i0:
        return
    t = np.arange(i0, i1, dtype=np.float32) / SR
    fade_in = np.clip((t - (t0 - 1.2)) / 2.2, 0.0, 1.0)
    fade_out = np.clip(((t0 + dur + 1.4) - t) / 2.6, 0.0, 1.0)
    env = fade_in * fade_out
    env = env * env * (3.0 - 2.0 * env)

    vib = 0.0020 * np.sin(2 * np.pi * 4.3 * t + 0.3)
    cl = np.zeros_like(t)
    cr = np.zeros_like(t)
    for k, f in enumerate(freqs):
        w = amp * (1.15 if k == 0 else (0.78 if k < 3 else 0.52))
        det = 0.0022 + 0.0005 * (k % 3)
        fl = f * (1.0 - det + vib)
        fr = f * (1.0 + det - vib)
        # Bowed string spectrum (fundamental + warm 2nd + gentle 3rd)
        cl += w * (
            np.sin(2 * np.pi * fl * t)
            + 0.38 * np.sin(2 * np.pi * fl * 2.0 * t + 0.3 * k)
            + 0.14 * np.sin(2 * np.pi * fl * 3.0 * t + 0.9)
            + 0.05 * np.sin(2 * np.pi * fl * 4.0 * t)
        )
        cr += w * (
            np.sin(2 * np.pi * fr * t + 0.6)
            + 0.38 * np.sin(2 * np.pi * fr * 2.0 * t + 1.1)
            + 0.14 * np.sin(2 * np.pi * fr * 3.0 * t + 1.7)
            + 0.05 * np.sin(2 * np.pi * fr * 4.0 * t + 0.4)
        )
        if shimmer > 0.0 and k >= 2:
            sh_env = 0.5 + 0.5 * np.sin(2 * np.pi * 0.14 * t + k)
            cl += w * shimmer * sh_env * np.sin(2 * np.pi * (f * 2.0) * t)
            cr += w * shimmer * sh_env * np.sin(2 * np.pi * (f * 2.002) * t + 0.8)
    bl[i0:i1] += cl * env
    br[i0:i1] += cr * env


def add_glass_bell(bl: np.ndarray, br: np.ndarray, t0: float, freq: float, vel: float = 0.09, dur: float = 4.5, pan: float = 0.0) -> None:
    """Delicate orbital crystalline glass-harmonica tone."""
    i0 = int(round(t0 * SR))
    n = min(int(round(dur * SR)), len(bl) - i0)
    if i0 < 0 or n <= 0:
        return
    t = np.arange(n, dtype=np.float32) / SR
    env = (1.0 - np.exp(-t / 0.18)) * np.exp(-t * 0.65)
    sig = (np.sin(2 * np.pi * freq * t) + 0.20 * np.sin(2 * np.pi * freq * 2.756 * t) * np.exp(-t * 1.4)) * env * vel
    bl[i0 : i0 + n] += sig * float(np.sqrt(0.5 * (1.0 - pan)))
    br[i0 : i0 + n] += sig * float(np.sqrt(0.5 * (1.0 + pan)))


def build_orbital_drift() -> tuple[np.ndarray, np.ndarray]:
    """1. Vast lonely orbital space station dark-ambient (D minor)."""
    n = int(round(TOTAL_SEC * SR))
    bl, br = np.zeros(n, dtype=np.float32), np.zeros(n, dtype=np.float32)
    chords = [
        (0.0, 12.0, [73.42, 110.00, 146.83, 220.00, 261.63]),   # Dm7
        (12.0, 12.0, [58.27, 116.54, 146.83, 220.00, 261.63]),  # Bbmaj9
        (24.0, 12.0, [65.41, 130.81, 164.81, 196.00, 293.66]),  # Csus2
        (36.0, 12.0, [73.42, 110.00, 146.83, 174.61, 220.00]),  # Dm
    ]
    for t0, dur, freqs in chords:
        add_bowed_pad_chord(bl, br, t0, dur, freqs, amp=0.052, shimmer=0.14)
    # Slow breathing orbital sub drone (D1 = 36.71 Hz)
    t = np.arange(int(LOOP_SEC * SR), dtype=np.float32) / SR
    sub = 0.08 * np.sin(2 * np.pi * 36.71 * t) * (0.72 + 0.28 * np.sin(2 * np.pi * (2.0 / LOOP_SEC) * t))
    bl[: len(t)] += sub
    br[: len(t)] += sub
    # Sparse lonely felt piano & orbital glass reflections
    notes = [
        (2.0, 440.00, -0.25), (5.5, 349.23, 0.20), (9.0, 329.63, -0.15),
        (14.5, 523.25, 0.28), (18.0, 440.00, -0.22), (21.5, 293.66, 0.12),
        (26.5, 392.00, -0.28), (30.5, 440.00, 0.25), (34.0, 329.63, -0.10),
        (38.5, 349.23, 0.22), (42.0, 293.66, -0.20), (45.2, 220.00, 0.08),
    ]
    for nt, nf, npan in notes:
        add_felt_piano(bl, br, nt, nf, vel=0.14, dur=5.0, pan=npan)
    for bt, bf, bpan in [(4.0, 880.0, 0.45), (16.5, 1046.5, -0.45), (29.0, 783.99, 0.40), (41.0, 659.25, -0.35)]:
        add_glass_bell(bl, br, bt, bf, vel=0.055, dur=5.5, pan=bpan)
    bl, br = lush_hall_reverb(bl, br, wet=0.46, decay=0.74)
    return wrap_seamless_loop(bl, br)


def build_warm_memory() -> tuple[np.ndarray, np.ndarray]:
    """2. Tender nostalgic felt piano + warm cello for Cryo Clinic, Quarters, Seventh Nursery (F major / Dm)."""
    n = int(round(TOTAL_SEC * SR))
    bl, br = np.zeros(n, dtype=np.float32), np.zeros(n, dtype=np.float32)
    chords = [
        (0.0, 8.0, [87.31, 130.81, 174.61, 220.00, 261.63]),   # Fmaj7
        (8.0, 8.0, [82.41, 130.81, 164.81, 196.00, 261.63]),   # C/E
        (16.0, 8.0, [73.42, 110.00, 174.61, 220.00, 329.63]),  # Dm9
        (24.0, 8.0, [58.27, 116.54, 174.61, 220.00, 293.66]),  # Bbmaj7
        (32.0, 8.0, [65.41, 130.81, 196.00, 246.94, 293.66]),  # C9sus4 -> warm resolve
        (40.0, 8.0, [87.31, 130.81, 174.61, 220.00, 261.63]),  # Fmaj7
    ]
    for t0, dur, freqs in chords:
        add_bowed_pad_chord(bl, br, t0, dur, freqs, amp=0.048, shimmer=0.06)
    # Expressive intimate felt piano motif (gentle 4/4 breathing tempo)
    motif = [
        (0.8, 349.23, 0.18), (2.4, 440.00, 0.16), (4.0, 523.25, 0.19), (6.0, 440.00, 0.15),
        (8.8, 392.00, 0.18), (10.4, 523.25, 0.17), (12.2, 440.00, 0.15), (14.2, 392.00, 0.14),
        (16.8, 349.23, 0.18), (18.4, 523.25, 0.17), (20.0, 587.33, 0.20), (22.0, 523.25, 0.16),
        (24.8, 440.00, 0.17), (26.6, 349.23, 0.16), (28.6, 392.00, 0.18), (30.6, 440.00, 0.15),
        (32.8, 523.25, 0.19), (34.8, 587.33, 0.17), (36.8, 523.25, 0.16), (38.6, 392.00, 0.15),
        (40.8, 440.00, 0.18), (42.8, 349.23, 0.17), (45.2, 261.63, 0.14),
    ]
    for idx, (mt, mf, mv) in enumerate(motif):
        pan = -0.18 if idx % 2 == 0 else 0.18
        add_felt_piano(bl, br, mt, mf, vel=mv, dur=5.2, pan=pan)
        if idx % 4 == 0:
            add_felt_piano(bl, br, mt, mf * 0.5, vel=mv * 0.65, dur=6.0, pan=-pan * 0.5)
    bl, br = lush_hall_reverb(bl, br, wet=0.40, decay=0.68)
    return wrap_seamless_loop(bl, br)


def build_crisis_pulse() -> tuple[np.ndarray, np.ndarray]:
    """3. Taut industrial thriller pulse for A2 90s Depressurization Vent Tunnel & B1 60s NAGRA-LIVE (96 BPM)."""
    n = int(round(TOTAL_SEC * SR))
    bl, br = np.zeros(n, dtype=np.float32), np.zeros(n, dtype=np.float32)
    beat = 60.0 / 96.0  # 0.625s -> 76.8 beats -> use exact 96 beats at 0.50s (120 BPM half-time = 60 BPM) for exact loop wrap!
    step = 0.50  # 48.0 / 0.50 = 96 exact eighth/pulse steps!

    # Dark minor-second cello drone tension (D2 + Eb2 subtle dissonance!)
    chords = [
        (0.0, 12.0, [73.42, 110.00, 146.83, 155.56]),
        (12.0, 12.0, [65.41, 110.00, 138.59, 174.61]),
        (24.0, 12.0, [73.42, 116.54, 146.83, 164.81]),
        (36.0, 12.0, [69.30, 110.00, 146.83, 155.56]),
    ]
    for t0, dur, freqs in chords:
        add_bowed_pad_chord(bl, br, t0, dur, freqs, amp=0.044, shimmer=0.0)

    # Low-pass heartbeat / muffled industrial analog bass pulse (96 steps over 48.0s)
    bass_seq = [73.42, 73.42, 73.42, 77.78, 73.42, 73.42, 65.41, 69.30]
    for k in range(int(round(LOOP_SEC / step))):
        t0 = k * step
        i0 = int(round(t0 * SR))
        ln = min(int(0.38 * SR), n - i0)
        tt = np.arange(ln, dtype=np.float32) / SR
        bf = bass_seq[(k // 4) % len(bass_seq)]
        accent = 1.0 if (k % 4 == 0) else (0.62 if (k % 2 == 0) else 0.36)
        env = (1.0 - np.exp(-tt / 0.008)) * np.exp(-tt * 7.8)
        pulse = (np.sin(2 * np.pi * bf * tt) + 0.45 * np.sin(2 * np.pi * bf * 2.0 * tt) * np.exp(-tt * 14.0)) * env * 0.19 * accent
        bl[i0 : i0 + ln] += pulse
        br[i0 : i0 + ln] += pulse
        # Subtle clockwork metallic tick on offbeats (keeps countdown urgency razor sharp!)
        if k % 2 == 1:
            tn = min(int(0.055 * SR), n - i0)
            ttt = np.arange(tn, dtype=np.float32) / SR
            tick = np.sin(2 * np.pi * (1480.0 if (k % 4 == 1) else 1180.0) * ttt) * np.exp(-ttt * 85.0) * 0.042
            pan = -0.30 if (k % 4 == 1) else 0.30
            bl[i0 : i0 + tn] += tick * float(np.sqrt(0.5 * (1.0 - pan)))
            br[i0 : i0 + tn] += tick * float(np.sqrt(0.5 * (1.0 + pan)))

    # Sparse urgent high piano ostinato notes
    for bar in range(0, 48, 4):
        add_felt_piano(bl, br, bar + 0.0, 587.33, vel=0.11, dur=2.2, pan=-0.28)
        add_felt_piano(bl, br, bar + 1.5, 622.25, vel=0.09, dur=2.2, pan=0.28)
        add_felt_piano(bl, br, bar + 3.0, 523.25, vel=0.10, dur=2.2, pan=-0.18)

    bl, br = lush_hall_reverb(bl, br, wet=0.30, decay=0.56)
    return wrap_seamless_loop(bl, br)


def build_panorama_orbit() -> tuple[np.ndarray, np.ndarray]:
    """4. Expansive Interstellar-inspired celestial orbital awe for 270 deg Outer Antenna & Chao Xun Docking (C maj / Am)."""
    n = int(round(TOTAL_SEC * SR))
    bl, br = np.zeros(n, dtype=np.float32), np.zeros(n, dtype=np.float32)
    chords = [
        (0.0, 12.0, [87.31, 130.81, 174.61, 220.00, 329.63]),   # Fmaj7
        (12.0, 12.0, [65.41, 130.81, 196.00, 261.63, 329.63]),  # Cmaj
        (24.0, 12.0, [55.00, 110.00, 164.81, 220.00, 329.63]),  # Am9
        (36.0, 12.0, [73.42, 146.83, 196.00, 246.94, 329.63]),  # G6/D -> luminous lift!
    ]
    for t0, dur, freqs in chords:
        add_bowed_pad_chord(bl, br, t0, dur, freqs, amp=0.056, shimmer=0.22)
    # Slow glowing orbital arpeggio (clean 1.0s breathing rhythm -> 48 exact notes!)
    arp_groups = [
        [261.63, 329.63, 349.23, 440.00, 523.25, 440.00, 349.23, 329.63, 261.63, 329.63, 440.00, 523.25],
        [261.63, 329.63, 392.00, 523.25, 659.25, 523.25, 392.00, 329.63, 261.63, 392.00, 523.25, 659.25],
        [220.00, 261.63, 329.63, 440.00, 523.25, 440.00, 329.63, 261.63, 220.00, 329.63, 440.00, 659.25],
        [246.94, 293.66, 392.00, 493.88, 587.33, 493.88, 392.00, 293.66, 246.94, 392.00, 493.88, 659.25],
    ]
    for g_idx, grp in enumerate(arp_groups):
        for k, f in enumerate(grp):
            t0 = g_idx * 12.0 + k * 1.0
            pan = -0.32 + 0.64 * (k / 11.0)
            add_felt_piano(bl, br, t0, f, vel=0.135, dur=4.4, pan=pan)
            if k in (4, 11):
                add_glass_bell(bl, br, t0 + 0.25, f * 2.0, vel=0.06, dur=5.2, pan=-pan * 0.7)
    bl, br = lush_hall_reverb(bl, br, wet=0.48, decay=0.76)
    return wrap_seamless_loop(bl, br)


def build_epilogue_shore() -> tuple[np.ndarray, np.ndarray]:
    """5. Quiet dawn shoreline piano & gentle sea breath for Title Screen & Arrival Epilogue (G major / Em)."""
    n = int(round(TOTAL_SEC * SR))
    bl, br = np.zeros(n, dtype=np.float32), np.zeros(n, dtype=np.float32)
    chords = [
        (0.0, 12.0, [98.00, 146.83, 196.00, 246.94, 293.66]),   # Gmaj7
        (12.0, 12.0, [82.41, 123.47, 196.00, 246.94, 329.63]),  # Em9
        (24.0, 12.0, [65.41, 130.81, 196.00, 246.94, 329.63]),  # Cmaj7
        (36.0, 12.0, [73.42, 146.83, 220.00, 293.66, 369.99]),  # Dmaj
    ]
    for t0, dur, freqs in chords:
        add_bowed_pad_chord(bl, br, t0, dur, freqs, amp=0.044, shimmer=0.08)
    # Soft distant dawn ocean swell (heavily low-passed pink-ish noise modulated at 0.125 Hz -> 6 exact swells in 48s!)
    rng = np.random.default_rng(202606)
    noise = lowpass_fft(rng.standard_normal(n).astype(np.float32), 420.0, 0.50)
    t = np.arange(n, dtype=np.float32) / SR
    swell_l = 0.045 * (0.45 + 0.55 * np.sin(2 * np.pi * (6.0 / LOOP_SEC) * t) ** 2)
    swell_r = 0.045 * (0.45 + 0.55 * np.sin(2 * np.pi * (6.0 / LOOP_SEC) * t + 0.5) ** 2)
    bl += noise * swell_l
    br += np.roll(noise, 1800) * swell_r

    mel = [
        (1.0, 392.00), (4.0, 493.88), (7.5, 587.33), (10.0, 493.88),
        (13.0, 440.00), (16.5, 392.00), (20.0, 329.63),
        (25.0, 392.00), (28.5, 493.88), (32.0, 523.25), (34.5, 493.88),
        (37.5, 440.00), (41.0, 369.99), (44.5, 392.00),
    ]
    for idx, (mt, mf) in enumerate(mel):
        add_felt_piano(bl, br, mt, mf, vel=0.16, dur=5.8, pan=(-0.16 if idx % 2 == 0 else 0.16))
    bl, br = lush_hall_reverb(bl, br, wet=0.44, decay=0.72)
    return wrap_seamless_loop(bl, br)


def main() -> None:
    tracks = [
        ("bgm_orbital_drift", build_orbital_drift),
        ("bgm_warm_memory", build_warm_memory),
        ("bgm_crisis_pulse", build_crisis_pulse),
        ("bgm_panorama_orbit", build_panorama_orbit),
        ("bgm_epilogue_shore", build_epilogue_shore),
    ]
    for name, fn in tracks:
        L, R = fn()
        write_wav_stereo(UE_BGM_DIR / f"{name}.wav", L, R)
        # Also write 12s preview mono 24kHz snippet for instant audio QC!
        mono12 = (0.5 * (L[: 12 * SR] + R[: 12 * SR]))[::2]
        inter = (np.clip(mono12, -0.95, 0.95) * 32767.0).astype(np.int16)
        with wave.open(str(PREVIEW_DIR / f"{name}_12s.wav"), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(24000)
            wf.writeframes(inter.tobytes())
        print(f"RENDERED {name}.wav ({LOOP_SEC:.0f}s 48kHz stereo seamless loop)")


if __name__ == "__main__":
    main()
