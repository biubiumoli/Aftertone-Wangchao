"""Synthesize studio-crisp 48 kHz 16-bit mono Foley SFX WAVs for v2.3.0:
  - Surface-aware footsteps (4 takes each): steel grate, wet steel plate, nursery wood planks, vent sheet-metal crawl
  - Tactile worklight click ON / OFF
  - Physical airlock cycle: heavy hydraulic seal + depressurize hiss, equalize + slide open
  - Canvas work-jacket sleeve rustle for physical hand reach & earpiece tap
Zero third-party audio samples — 100% physically modeled procedural synthesis (Apache-2.0 clean).
"""
import math
import wave
from pathlib import Path
import numpy as np

SR = 48000
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "RawAssets/V23/Audio"
OUT.mkdir(parents=True, exist_ok=True)


def save_wav(name: str, samples: np.ndarray, peak: float = 0.88):
    x = np.asarray(samples, dtype=np.float64)
    # Gentle soft-clip + normalize
    x = np.tanh(x * 1.15)
    m = float(np.max(np.abs(x))) + 1e-9
    x = (x / m) * peak
    pcm = np.clip(np.round(x * 32767.0), -32768, 32767).astype(np.int16)
    p = OUT / f"{name}.wav"
    with wave.open(str(p), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"Wrote {p.name} ({len(pcm)/SR:.2f}s)")


def biquad_bp(x: np.ndarray, f0: float, q: float) -> np.ndarray:
    """Simple zero-dependency FFT bandpass filter (clean linear phase, super fast for short SFX)."""
    n = len(x)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    bw = max(15.0, f0 / max(0.3, q))
    resp = np.exp(-0.5 * ((freqs - f0) / (bw * 0.55)) ** 2)
    return np.fft.irfft(np.fft.rfft(x) * resp, n=n)


def biquad_lp(x: np.ndarray, fc: float, order: float = 2.0) -> np.ndarray:
    n = len(x)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    resp = 1.0 / np.sqrt(1.0 + (freqs / max(20.0, fc)) ** (2.0 * order))
    return np.fft.irfft(np.fft.rfft(x) * resp, n=n)


def biquad_hp(x: np.ndarray, fc: float, order: float = 2.0) -> np.ndarray:
    n = len(x)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    resp = 1.0 / np.sqrt(1.0 + (max(20.0, fc) / np.maximum(freqs, 1.0)) ** (2.0 * order))
    resp[0] = 0.0
    return np.fft.irfft(np.fft.rfft(x) * resp, n=n)


def modal_hit(t: np.ndarray, t0: float, freqs_amps_decays):
    dt = np.maximum(0.0, t - t0)
    gate = (t >= t0).astype(np.float64)
    y = np.zeros_like(t)
    for f, a, d in freqs_amps_decays:
        y += a * np.sin(2.0 * np.pi * f * dt) * np.exp(-dt * d)
    return y * gate


def synth_footstep(surface: str, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    dur = 0.42
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    pvar = float(rng.uniform(0.93, 1.07))
    toe_dt = float(rng.uniform(0.052, 0.074))
    noise = rng.standard_normal(n)

    if surface == "grate":
        # Heel impact + hollow metallic deck cavity + crisp steel grate ring + softer toe settle
        heel_env = np.exp(-t * 48.0) * (1.0 - np.exp(-t * 950.0))
        toe_t = np.maximum(0.0, t - toe_dt)
        toe_env = (t >= toe_dt) * np.exp(-toe_t * 62.0) * (1.0 - np.exp(-toe_t * 800.0))
        y = (
            modal_hit(t, 0.002, [
                (92 * pvar, 0.72, 22.0), (168 * pvar, 0.44, 28.0),
                (342 * pvar, 0.28, 36.0), (618 * pvar, 0.20, 44.0),
                (1180 * pvar, 0.14, 58.0), (2140 * pvar, 0.09, 72.0),
            ])
            + 0.48 * modal_hit(t, toe_dt, [
                (118 * pvar, 0.45, 32.0), (410 * pvar, 0.22, 46.0), (1460 * pvar, 0.10, 80.0),
            ])
            + 0.34 * biquad_bp(noise * heel_env, 1650 * pvar, 1.8)
            + 0.22 * biquad_bp(noise * toe_env, 2400 * pvar, 2.2)
        )
    elif surface == "wet":
        # Heavy damp steel deck plate + crisp wet micro-splash transient
        heel_env = np.exp(-t * 42.0) * (1.0 - np.exp(-t * 900.0))
        splash_env = np.exp(-np.maximum(0.0, t - 0.012) * 26.0) * (t >= 0.012)
        toe_env = (t >= toe_dt) * np.exp(-np.maximum(0.0, t - toe_dt) * 34.0)
        y = (
            modal_hit(t, 0.002, [
                (74 * pvar, 0.85, 24.0), (138 * pvar, 0.46, 30.0), (288 * pvar, 0.24, 42.0),
            ])
            + 0.36 * biquad_bp(noise * heel_env, 950 * pvar, 1.6)
            + 0.44 * biquad_bp(noise * splash_env, 3800 * pvar, 1.2)
            + 0.26 * biquad_bp(noise * toe_env, 2900 * pvar, 1.4)
        )
    elif surface == "wood":
        # Warm timber nursery plank thud + subtle dry sole tap
        heel_env = np.exp(-t * 58.0) * (1.0 - np.exp(-t * 850.0))
        toe_env = (t >= toe_dt) * np.exp(-np.maximum(0.0, t - toe_dt) * 70.0)
        y = (
            modal_hit(t, 0.002, [
                (108 * pvar, 0.82, 26.0), (218 * pvar, 0.42, 34.0), (395 * pvar, 0.16, 48.0),
            ])
            + 0.42 * modal_hit(t, toe_dt, [(135 * pvar, 0.48, 36.0), (275 * pvar, 0.20, 48.0)])
            + 0.22 * biquad_bp(noise * heel_env, 680 * pvar, 1.3)
            + 0.14 * biquad_bp(noise * toe_env, 1250 * pvar, 1.6)
        )
    else:  # vent crawl
        # Sheet-metal flex thump + muffled canvas knee scrape
        scrape_env = np.exp(-((t - 0.11) / 0.075) ** 2)
        y = (
            modal_hit(t, 0.015, [
                (142 * pvar, 0.56, 20.0), (262 * pvar, 0.38, 24.0), (520 * pvar, 0.18, 34.0),
            ])
            + 0.38 * biquad_bp(noise * scrape_env, 1400 * pvar, 1.1)
            + 0.18 * biquad_bp(noise * scrape_env, 3200 * pvar, 1.8)
        )

    # Smooth fade-out tail to eliminate click
    fade = np.minimum(1.0, (dur - t) / 0.04)
    return biquad_hp(y * fade, 35.0)


def synth_flashlight_click(turn_on: bool) -> np.ndarray:
    rng = np.random.default_rng(701 if turn_on else 702)
    dur = 0.16
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    noise = rng.standard_normal(n)
    f1, f2 = (2650.0, 4200.0) if turn_on else (2150.0, 3400.0)
    e1 = np.exp(-t * 210.0) * (1.0 - np.exp(-t * 3200.0))
    t2 = np.maximum(0.0, t - 0.028)
    e2 = (t >= 0.028) * np.exp(-t2 * 185.0) * (1.0 - np.exp(-t2 * 2800.0))
    y = (
        modal_hit(t, 0.001, [(f1, 0.65, 190.0), (920.0, 0.32, 120.0)])
        + modal_hit(t, 0.028, [(f2, 0.85, 220.0), (1450.0, 0.35, 150.0)])
        + 0.45 * biquad_bp(noise * e1, f1, 2.4)
        + 0.65 * biquad_bp(noise * e2, f2, 2.0)
    )
    return y * np.minimum(1.0, (dur - t) / 0.025)


def synth_airlock(opening: bool) -> np.ndarray:
    rng = np.random.default_rng(811 if opening else 812)
    dur = 1.35 if opening else 1.45
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    noise = rng.standard_normal(n)

    if not opening:
        # Heavy hydraulic lock slam + servo hum + high-pressure depressurization hiss
        hiss_env = np.clip((t - 0.18) / 0.12, 0.0, 1.0) * np.exp(-np.maximum(0.0, t - 0.25) * 1.95)
        hiss = 0.52 * biquad_bp(noise * hiss_env, 2600.0, 0.75) + 0.30 * biquad_bp(noise * hiss_env, 5400.0, 1.0)
        clunk = modal_hit(t, 0.03, [
            (58.0, 0.95, 9.5), (112.0, 0.65, 14.0), (245.0, 0.35, 22.0), (540.0, 0.18, 35.0),
        ])
        latch = modal_hit(t, 0.17, [(86.0, 0.72, 16.0), (310.0, 0.34, 28.0), (880.0, 0.18, 45.0)])
        rumble_env = np.exp(-((t - 0.55) / 0.42) ** 2)
        rumble = 0.28 * biquad_lp(noise * rumble_env, 140.0)
        y = clunk + latch + hiss + rumble
    else:
        # Pressure equalize hiss -> latch unbolt -> heavy steel door hydraulic slide
        hiss_env = np.clip(t / 0.10, 0.0, 1.0) * np.exp(-t * 2.4)
        hiss = 0.48 * biquad_bp(noise * hiss_env, 3100.0, 0.85) + 0.24 * biquad_bp(noise * hiss_env, 6200.0, 1.1)
        unbolt = modal_hit(t, 0.24, [(95.0, 0.75, 16.0), (360.0, 0.38, 32.0), (960.0, 0.20, 48.0)])
        slide_env = np.clip((t - 0.28) / 0.12, 0.0, 1.0) * np.clip((1.22 - t) / 0.18, 0.0, 1.0)
        slide_tone = (0.24 * np.sin(2.0 * np.pi * (92.0 + 18.0 * t) * t) + 0.12 * np.sin(2.0 * np.pi * 184.0 * t)) * slide_env
        slide_grind = 0.30 * biquad_bp(noise * slide_env, 420.0, 1.3) + 0.16 * biquad_bp(noise * slide_env, 1150.0, 1.6)
        stop_thud = modal_hit(t, 1.14, [(64.0, 0.62, 14.0), (145.0, 0.28, 24.0)])
        y = hiss + unbolt + slide_tone + slide_grind + stop_thud

    fade = np.minimum(1.0, (dur - t) / 0.08)
    return biquad_hp(y * fade, 28.0)


def synth_hand_rustle() -> np.ndarray:
    rng = np.random.default_rng(905)
    dur = 0.36
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    noise = rng.standard_normal(n)
    env = np.exp(-((t - 0.12) / 0.085) ** 2) * np.clip(t / 0.02, 0.0, 1.0)
    y = 0.45 * biquad_bp(noise * env, 980.0, 0.85) + 0.32 * biquad_bp(noise * env, 2650.0, 1.2)
    return y * np.minimum(1.0, (dur - t) / 0.05)


if __name__ == "__main__":
    for idx in range(1, 5):
        save_wav(f"sfx_step_grate_0{idx}", synth_footstep("grate", 100 + idx), peak=0.82)
        save_wav(f"sfx_step_wet_0{idx}", synth_footstep("wet", 200 + idx), peak=0.84)
        save_wav(f"sfx_step_wood_0{idx}", synth_footstep("wood", 300 + idx), peak=0.80)
        save_wav(f"sfx_step_vent_0{idx}", synth_footstep("vent", 400 + idx), peak=0.82)
    save_wav("sfx_flashlight_on", synth_flashlight_click(True), peak=0.85)
    save_wav("sfx_flashlight_off", synth_flashlight_click(False), peak=0.82)
    save_wav("sfx_airlock_seal", synth_airlock(False), peak=0.90)
    save_wav("sfx_airlock_open", synth_airlock(True), peak=0.88)
    save_wav("sfx_hand_rustle", synth_hand_rustle(), peak=0.55)
    print("V23_FOLEY_SFX_OK")
