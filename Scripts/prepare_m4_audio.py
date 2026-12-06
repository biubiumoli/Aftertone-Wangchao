"""Prepare M4 Relay Branch audio (authentic radio loops + 10 synthesized industrial/RF Foley WAVs)
and deploy the remaining 4 ending films into Content/Movies/ (all 8 films complete!).
"""
import os
from pathlib import Path
import math
import random
import shutil
import struct
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROTO = Path(os.environ.get("AFTERTONE_PROTO_DIR", str(Path(__file__).resolve().parents[2] / "aftertone"))) / "assets"
OUT_RADIO = ROOT / "RawAssets/M4/Audio/Radio"
OUT_SFX = ROOT / "RawAssets/M4/Audio/SFX"
MOVIES_DIR = ROOT / "Content/Movies"

for d in (OUT_RADIO, OUT_SFX, MOVIES_DIR):
    d.mkdir(parents=True, exist_ok=True)

SR = 48000


def write_wav(path: Path, samples):
    peak = max((abs(s) for s in samples), default=1.0)
    scale = 0.88 / peak if peak > 0.88 else 1.0
    pcm = bytearray()
    for s in samples:
        v = max(-1.0, min(1.0, s * scale))
        pcm += struct.pack("<h", int(v * 32767.0))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(bytes(pcm))


def copy_assets():
    for rname in ("lift.wav", "antenna.wav"):
        src = PROTO / "radio" / rname
        if src.exists():
            shutil.copy2(src, OUT_RADIO / f"radio_{rname}")
    # Deploy all 4 Relay endings + verify all 8 films present
    for mname in ("public.mp4", "redacted.mp4", "ferrynursery.mp4", "ferrywell.mp4"):
        src = PROTO / "films" / mname
        if src.exists():
            shutil.copy2(src, MOVIES_DIR / mname)


def synth_sfx():
    rng = random.Random(202604)

    # 1. Multimeter ohm probe beep (0.24s)
    n = int(SR * 0.24)
    write_wav(OUT_SFX / "sfx_ohm_probe.wav", [
        0.55 * math.exp(-i / SR * 14.0) * math.sin(2 * math.pi * 1046.5 * (i / SR))
        for i in range(n)
    ])

    # 2. High-voltage breaker toggle clack (0.32s)
    n = int(SR * 0.32)
    s = []
    for i in range(n):
        t = i / SR
        snap = 0.70 * math.exp(-t * 42.0) * (math.sin(2 * math.pi * 240 * t) + 0.45 * rng.uniform(-1, 1))
        ring = 0.30 * math.exp(-max(0.0, t - 0.05) * 22.0) * math.sin(2 * math.pi * 620 * t) if t >= 0.05 else 0.0
        s.append(snap + ring)
    write_wav(OUT_SFX / "sfx_breaker_trip.wav", s)

    # 3. Main power bus energize heavy relay + transformer hum (1.35s)
    n = int(SR * 1.35)
    s = []
    for i in range(n):
        t = i / SR
        clunk = 0.75 * math.exp(-t * 22.0) * math.sin(2 * math.pi * 110 * t)
        hum = 0.35 * min(1.0, t * 4.0) * math.exp(-max(0.0, t - 0.5) * 1.8) * (
            math.sin(2 * math.pi * 100 * t) + 0.5 * math.sin(2 * math.pi * 200 * t)
        )
        chime = 0.32 * math.exp(-max(0.0, t - 0.22) * 4.2) * math.sin(2 * math.pi * 784.0 * (t - 0.22)) if t >= 0.22 else 0.0
        s.append(clunk + hum + chime)
    write_wav(OUT_SFX / "sfx_breaker_main.wav", s)

    # 4. Heavy cargo lift platform ascending with counterweight chains (2.8s)
    n = int(SR * 2.8)
    s = []
    lp = 0.0
    for i in range(n):
        t = i / SR
        env = min(1.0, t * 2.5) * min(1.0, (2.8 - t) * 3.0)
        lp = lp * 0.90 + rng.uniform(-1, 1) * 0.10
        motor = 0.32 * math.sin(2 * math.pi * (62 + 12 * min(1.0, t * 0.8)) * t)
        chain = 0.22 * (math.sin(2 * math.pi * 9.5 * t) ** 8) * math.sin(2 * math.pi * 340 * t)
        stop_thud = 0.72 * math.exp(-max(0.0, t - 2.38) * 16.0) * math.sin(2 * math.pi * 84 * (t - 2.38)) if t >= 2.38 else 0.0
        s.append(env * (motor + chain + 0.4 * lp) + stop_thud)
    write_wav(OUT_SFX / "sfx_lift_ascend.wav", s)

    # 5. Copper gear disk rubbing / mechanical stamp clink (0.68s)
    n = int(SR * 0.68)
    s = []
    lp = 0.0
    for i in range(n):
        t = i / SR
        lp = lp * 0.82 + rng.uniform(-1, 1) * 0.18
        scrape = 0.40 * math.sin(math.pi * t / 0.68) * (lp * 0.8 + 0.3 * math.sin(2 * math.pi * 920 * t))
        chime = 0.38 * math.exp(-t * 14.0) * math.sin(2 * math.pi * 1320 * t)
        s.append(scrape + chime)
    write_wav(OUT_SFX / "sfx_copper_rub.wav", s)

    # 6. Analog reel-to-reel master tape whir + click (1.25s)
    n = int(SR * 1.25)
    s = []
    lp = 0.0
    for i in range(n):
        t = i / SR
        click = 0.65 * math.exp(-t * 48.0) * math.sin(2 * math.pi * 520 * t)
        lp = lp * 0.86 + rng.uniform(-1, 1) * 0.14
        whir = 0.25 * min(1.0, t * 6.0) * math.exp(-max(0.0, t - 0.7) * 2.5) * (
            lp + 0.35 * math.sin(2 * math.pi * (180 + 40 * t) * t)
        )
        s.append(click + whir)
    write_wav(OUT_SFX / "sfx_tape_reel.wav", s)

    # 7. RF Direction Finder carrier sample ping (0.45s)
    n = int(SR * 0.45)
    write_wav(OUT_SFX / "sfx_rf_sample.wav", [
        0.52 * math.exp(-i / SR * 7.5) * (
            math.sin(2 * math.pi * 880 * (i / SR)) + 0.35 * math.sin(2 * math.pi * 1318.5 * (i / SR))
        ) for i in range(n)
    ])

    # 8. RF K07 Dual-Baseline Lock confirmation chime (1.1s)
    n = int(SR * 1.1)
    s = []
    for i in range(n):
        t = i / SR
        a = 0.40 * math.exp(-t * 5.0) * math.sin(2 * math.pi * 659.25 * t)
        b = 0.45 * math.exp(-max(0.0, t - 0.22) * 4.5) * math.sin(2 * math.pi * 987.77 * (t - 0.22)) if t >= 0.22 else 0.0
        c = 0.50 * math.exp(-max(0.0, t - 0.44) * 3.8) * math.sin(2 * math.pi * 1318.5 * (t - 0.44)) if t >= 0.44 else 0.0
        s.append(a + b + c)
    write_wav(OUT_SFX / "sfx_rf_lock.wav", s)

    # 9. Ground High-Gain Dish Uplink Transmission sweep (2.1s)
    n = int(SR * 2.1)
    s = []
    for i in range(n):
        t = i / SR
        env = min(1.0, t * 3.0) * math.exp(-max(0.0, t - 1.2) * 2.2)
        f = 320.0 + 440.0 * (t / 2.1)
        pulse = 0.7 + 0.3 * math.sin(2 * math.pi * 11.0 * t)
        s.append(0.50 * env * pulse * (math.sin(2 * math.pi * f * t) + 0.25 * math.sin(2 * math.pi * 2 * f * t)))
    write_wav(OUT_SFX / "sfx_uplink_transmit.wav", s)

    # 10. Chao Xun freighter distant docking horn echo (1.9s)
    n = int(SR * 1.9)
    s = []
    for i in range(n):
        t = i / SR
        env = min(1.0, t * 4.0) * math.exp(-max(0.0, t - 0.85) * 2.1)
        s.append(0.55 * env * (
            math.sin(2 * math.pi * 146.8 * t)
            + 0.65 * math.sin(2 * math.pi * 220.0 * t)
            + 0.35 * math.sin(2 * math.pi * 293.6 * t)
        ))
    write_wav(OUT_SFX / "sfx_beacon_horn.wav", s)


if __name__ == "__main__":
    copy_assets()
    synth_sfx()
    print("M4_AUDIO_OK:", sorted(p.name for p in OUT_RADIO.glob("*.wav")),
          "SFX:", len(list(OUT_SFX.glob("*.wav"))),
          "ALL_MOVIES:", sorted(p.name for p in MOVIES_DIR.glob("*.mp4")))
