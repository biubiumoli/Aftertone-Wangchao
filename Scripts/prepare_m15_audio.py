"""Copy clinic voice WAVs from prototype and synthesize tactile M1.5 Foley WAVs."""
import math
import random
import shutil
import struct
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_VOICES = ROOT.parent / "aftertone/assets/voices"
DST_VOICES = ROOT / "RawAssets/Audio/Voices"
DST_SFX = ROOT / "RawAssets/Audio/SFX"
DST_VOICES.mkdir(parents=True, exist_ok=True)
DST_SFX.mkdir(parents=True, exist_ok=True)

CLINIC_VOICES = [
    "meet.wav",
    "promise.wav",
    "record.wav",
    "line.wav",
    "shoes.wav",
    "confide.wav",
    "testimony.wav",
]

copied = []
for name in CLINIC_VOICES:
    src = SRC_VOICES / name
    if not src.exists():
        raise FileNotFoundError(f"Missing source voice clip: {src}")
    dst = DST_VOICES / name
    shutil.copy2(src, dst)
    copied.append(name)


def write_mono_wav(path: Path, samples, sr: int = 44100):
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for s in samples:
            v = max(-1.0, min(1.0, s))
            frames.extend(struct.pack("<h", int(v * 32767.0)))
        wf.writeframes(bytes(frames))


SR = 44100
rng = random.Random(42)

# 1. Crisp mechanical micro-switch click (REC lamp toggle)
rec_samples = []
for i in range(int(SR * 0.14)):
    t = i / SR
    click1 = math.exp(-t * 140.0) * math.sin(2.0 * math.pi * 1650.0 * t) * 0.65
    click2 = (
        math.exp(-(t - 0.022) * 190.0) * math.sin(2.0 * math.pi * 2450.0 * (t - 0.022)) * 0.45
        if t > 0.022
        else 0.0
    )
    thud = math.exp(-t * 55.0) * math.sin(2.0 * math.pi * 220.0 * t) * 0.35
    rec_samples.append(click1 + click2 + thud)
write_mono_wav(DST_SFX / "sfx_rec_click.wav", rec_samples, SR)

# 2. Earpiece RADIO <-> CONTACT analog relay switch
mode_samples = []
lp = 0.0
for i in range(int(SR * 0.24)):
    t = i / SR
    noise = rng.uniform(-1.0, 1.0)
    lp = lp * 0.72 + noise * 0.28
    env = math.sin(math.pi * min(1.0, t / 0.24)) * math.exp(-t * 8.0)
    tone = math.sin(2.0 * math.pi * (520.0 + 380.0 * t) * t) * 0.18 * math.exp(-t * 14.0)
    relay = math.exp(-t * 110.0) * math.sin(2.0 * math.pi * 920.0 * t) * 0.50
    mode_samples.append(lp * env * 0.35 + tone + relay)
write_mono_wav(DST_SFX / "sfx_earpiece_mode.wav", mode_samples, SR)

# 3. Seamless loopable muffled cryogenic heartbeat + hull resonance (4.09s = 3 slow beats at ~44 BPM)
hb_dur = 4.09
hb_n = int(SR * hb_dur)
hb_samples = []
beat_times = [0.45, 1.81, 3.17]
for i in range(hb_n):
    t = i / SR
    # Deep steel hull hum (exact harmonic multiple of hb_dur for seamless looping)
    f0 = 180.0 / hb_dur  # ~44 Hz
    hum = 0.10 * math.sin(2.0 * math.pi * f0 * t) + 0.05 * math.sin(2.0 * math.pi * f0 * 2.0 * t)
    pulse = 0.0
    for bt in beat_times:
        dt1 = t - bt
        if 0.0 <= dt1 < 0.25:
            pulse += 0.62 * math.exp(-dt1 * 18.0) * math.sin(2.0 * math.pi * (56.0 - 40.0 * dt1) * dt1)
        dt2 = t - (bt + 0.23)
        if 0.0 <= dt2 < 0.22:
            pulse += 0.38 * math.exp(-dt2 * 22.0) * math.sin(2.0 * math.pi * (48.0 - 30.0 * dt2) * dt2)
    hb_samples.append(hum + pulse)
write_mono_wav(DST_SFX / "sfx_contact_heartbeat.wav", hb_samples, SR)

# 4. Dry paper / carbon-copy sheet rustle
paper_samples = []
lp1 = lp2 = 0.0
for i in range(int(SR * 0.32)):
    t = i / SR
    n = rng.uniform(-1.0, 1.0)
    lp1 = lp1 * 0.60 + n * 0.40
    lp2 = lp2 * 0.90 + n * 0.10
    band = lp1 - lp2
    env = math.sin(math.pi * (t / 0.32)) ** 1.4
    paper_samples.append(band * env * 0.65)
write_mono_wav(DST_SFX / "sfx_paper_flip.wav", paper_samples, SR)

# 5. Pneumatic bulkhead latch unlock
door_samples = []
lp = 0.0
for i in range(int(SR * 0.72)):
    t = i / SR
    n = rng.uniform(-1.0, 1.0)
    lp = lp * 0.80 + n * 0.20
    clunk = math.exp(-t * 32.0) * math.sin(2.0 * math.pi * 135.0 * t) * 0.72
    latch2 = (
        math.exp(-(t - 0.16) * 45.0) * math.sin(2.0 * math.pi * 310.0 * (t - 0.16)) * 0.48
        if t > 0.16
        else 0.0
    )
    hiss = (n - lp) * 0.28 * math.exp(-(t - 0.12) * 5.0) if t > 0.12 else 0.0
    chime = (
        math.exp(-(t - 0.30) * 9.0) * math.sin(2.0 * math.pi * 660.0 * (t - 0.30)) * 0.22
        if t > 0.30
        else 0.0
    )
    door_samples.append(clunk + latch2 + hiss + chime)
write_mono_wav(DST_SFX / "sfx_door_unlock.wav", door_samples, SR)

print("Prepared M1.5 audio:", {"voices": copied, "sfx_count": 5})
