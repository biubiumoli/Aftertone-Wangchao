#!/usr/bin/env python3
"""Re-synthesize the 3 legacy male-voiced lines that belong to female characters
(A-Cheng: wake_call.wav; Liang Qiu: well.wav & nursery.wav) locally using Qwen3-TTS-12Hz-1.7B-VoiceDesign-8bit.
"""
from __future__ import annotations

from pathlib import Path
import time
from pathlib import Path

import mlx.core as mx
import numpy as np
import soundfile as sf
from mlx_audio.tts.utils import load_model

MODEL_ID = "mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-8bit"
UE_ROOT = Path(__file__).resolve().parent.parent
OUT_PREVIEW = (Path(__file__).resolve().parent.parent / "Saved/Audit/fixed_voices")
OUT_PREVIEW.mkdir(parents=True, exist_ok=True)

ITEMS = [
    (
        "wake_call",
        UE_ROOT / "RawAssets/Audio/wake_call.wav",
        "听得见吗？我是阿澄。",
        (
            "32岁中国女性，清晰温柔、沉稳克制的自然女声，明显女性音色，"
            "靠近低温休眠舱玻璃轻声呼唤旧同事，带着关切与轻微气息声，绝非男声，绝无播音腔。"
        ),
        (1.6, 3.2),
        False,
        202611,
    ),
    (
        "well",
        UE_ROOT / "RawAssets/M3/Audio/Voices/well.wav",
        "我还能撑住。别顺缆绳滑下来。",
        (
            "35岁中国女性幼儿园保育员，温暖坚定、明显清晰的成熟女声，"
            "被困在深井里略带虚弱喘息却依然沉着嘱咐对方注意安全，绝非男声，富有真情。"
        ),
        (2.4, 5.2),
        True,
        202623,
    ),
    (
        "nursery",
        UE_ROOT / "RawAssets/M3/Audio/Voices/nursery.wav",
        "一共是六个。最小的那个，走路会往左偏。",
        (
            "35岁中国女性幼儿园保育员，温柔沙哑、强忍泪意却异常平静的成熟女声，"
            "临别托付六个孩子时的牵挂与深情，清晰女性音色，绝非男声，电影级表演。"
        ),
        (2.8, 5.8),
        True,
        202637,
    ),
]


def trim_and_shape(sig: np.ndarray, sr: int, intercom: bool) -> np.ndarray:
    hop = max(1, int(0.015 * sr))
    n = len(sig) // hop
    if n > 0:
        rms = np.sqrt(np.mean(sig[: n * hop].reshape(n, hop) ** 2, axis=1))
        idx = np.flatnonzero(rms > 0.010)
        if len(idx) > 0:
            a = max(0, int(idx[0] * hop - 0.04 * sr))
            b = min(len(sig), int((idx[-1] + 1) * hop + 0.14 * sr))
            sig = sig[a:b].copy()
    if intercom:
        # Subtle pipe/intercom bandpass (240 Hz - 4200 Hz) + slight metallic well resonance so it feels diegetic
        spec = np.fft.rfft(sig)
        freqs = np.fft.rfftfreq(len(sig), 1.0 / sr)
        bp = np.clip((freqs - 160.0) / 140.0, 0.0, 1.0) * np.clip((5200.0 - freqs) / 1400.0, 0.18, 1.0)
        # Gentle warmth in 300-900 Hz pipe resonance
        bp *= 1.0 + 0.18 * np.exp(-((freqs - 620.0) / 260.0) ** 2)
        sig = np.fft.irfft(spec * bp, n=len(sig)).astype(np.float32)
        # Add subtle short steel echo (38 ms, -16 dB)
        dly = int(0.038 * sr)
        if len(sig) > dly:
            echo = np.zeros_like(sig)
            echo[dly:] = sig[:-dly] * 0.16
            sig = sig + echo
    fi = min(int(0.015 * sr), len(sig) // 6)
    fo = min(int(0.050 * sr), len(sig) // 4)
    if fi > 0:
        sig[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if fo > 0:
        sig[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    pk = float(np.max(np.abs(sig))) or 1.0
    return (sig * (0.86 / pk)).astype(np.float32)


def est_f0(sig: np.ndarray, sr: int) -> float:
    hop, win = int(0.02 * sr), int(0.05 * sr)
    f0s = []
    lo, hi = int(sr / 380), int(sr / 85)
    for i in range(0, len(sig) - win, hop):
        seg = sig[i : i + win]
        if float(np.sqrt(np.mean(seg**2))) < 0.03:
            continue
        seg = seg - float(np.mean(seg))
        ac = np.correlate(seg, seg, mode="full")[win - 1 :]
        if ac[0] <= 0:
            continue
        pk = lo + int(np.argmax(ac[lo:hi]))
        if ac[pk] / ac[0] > 0.45:
            f0s.append(sr / pk)
    return float(np.median(f0s)) if f0s else 0.0


def main() -> None:
    t0 = time.time()
    print(f"Loading {MODEL_ID}...")
    model = load_model(MODEL_ID)
    print(f"Loaded in {time.time() - t0:.1f}s")

    for name, dst_path, text, instruct, (dmin, dmax), intercom, seed in ITEMS:
        best = None
        for attempt in range(5):
            mx.random.seed(seed + attempt * 31)
            chunks = []
            sr = 24000
            for res in model.generate_voice_design(
                text=text,
                instruct=instruct,
                language="Chinese",
                temperature=0.62,
                top_p=0.88,
                repetition_penalty=1.08,
                max_tokens=900,
            ):
                sr = int(res.sample_rate)
                chunks.append(np.array(res.audio, dtype=np.float32).reshape(-1))
            raw = np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)
            shaped = trim_and_shape(raw, sr, intercom=intercom)
            dur = len(shaped) / float(sr)
            f0 = est_f0(shaped, sr)
            print(f"  [{name}] try {attempt+1}: dur={dur:.2f}s, med_F0={f0:.1f} Hz")
            # Ensure genuine female vocal range (F0 >= 185 Hz) and clean target duration!
            if dmin <= dur <= dmax and f0 >= 185.0:
                best = (shaped, sr, dur, f0)
                break
            if best is None or (f0 > best[3] and dur >= 1.2):
                best = (shaped, sr, dur, f0)
        assert best is not None
        sig, sr, dur, f0 = best
        sf.write(str(OUT_PREVIEW / f"{name}.wav"), sig, sr, subtype="PCM_16")
        sf.write(str(dst_path), sig, sr, subtype="PCM_16")
        print(f"SAVED {dst_path} (dur={dur:.2f}s, med_F0={f0:.1f} Hz)")


if __name__ == "__main__":
    main()
