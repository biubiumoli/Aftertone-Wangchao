"""Copy Act 1 voice & radio WAVs from prototype and synthesize M2 tactile Foley SFX."""
import math
import random
import shutil
import struct
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_VOICES = ROOT.parent / "aftertone/assets/voices"
SRC_RADIO = ROOT.parent / "aftertone/assets/radio"
DST_VOICES = ROOT / "RawAssets/Audio/Voices"
DST_RADIO = ROOT / "RawAssets/Audio/Radio"
DST_SFX = ROOT / "RawAssets/Audio/SFX"
for d in (DST_VOICES, DST_RADIO, DST_SFX):
    d.mkdir(parents=True, exist_ok=True)

M2_VOICES = [
    ("buoy.wav", "buoy.wav"),
    ("lu-confession.wav", "lu_confession.wav"),
    ("lu-cargo.wav", "lu_cargo.wav"),
    ("port-witness.wav", "port_witness.wav"),
]
for src_name, dst_name in M2_VOICES:
    src = SRC_VOICES / src_name
    if not src.exists():
        raise FileNotFoundError(f"Missing {src}")
    shutil.copy2(src, DST_VOICES / dst_name)

for rname in ("dock.wav", "commons.wav"):
    src = SRC_RADIO / rname
    if not src.exists():
        raise FileNotFoundError(f"Missing {src}")
    shutil.copy2(src, DST_RADIO / f"radio_{rname}")


def write_mono_wav(path: Path, samples, sr: int = 44100):
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        buf = bytearray()
        for s in samples:
            v = max(-1.0, min(1.0, s))
            buf.extend(struct.pack("<h", int(v * 32767.0)))
        wf.writeframes(bytes(buf))


SR = 44100
rng = random.Random(2026)


def knock_burst(dur_s, freq=185.0, decay=26.0, amp=0.85):
    n = int(SR * dur_s)
    out = []
    for i in range(n):
        t = i / SR
        ring = math.sin(2.0 * math.pi * freq * t) + 0.45 * math.sin(2.0 * math.pi * freq * 2.13 * t)
        thump = math.sin(2.0 * math.pi * 68.0 * t) * math.exp(-t * 38.0)
        out.append((ring * math.exp(-t * decay) * 0.65 + thump * 0.45) * amp)
    return out


# 1. Short & Long Morse/Knock tones for COM/02 duplex buoy console
write_mono_wav(DST_SFX / "sfx_knock_short.wav", knock_burst(0.22, 230.0, 28.0, 0.85), SR)
write_mono_wav(DST_SFX / "sfx_knock_long.wav", knock_burst(0.55, 175.0, 8.5, 0.88), SR)

# 2. Iconic hull knock "三短一长" (S-S-S-L) for opening cold-open & airlock contact mic
hull = [0.0] * int(SR * 3.0)
for start_s, is_long in [(0.15, False), (0.50, False), (0.85, False), (1.35, True)]:
    burst = knock_burst(0.65 if is_long else 0.25, 130.0 if is_long else 165.0, 6.5 if is_long else 24.0, 0.85)
    off = int(start_s * SR)
    for k, v in enumerate(burst):
        if off + k < len(hull):
            hull[off + k] += v
write_mono_wav(DST_SFX / "sfx_hull_knock_sssl.wav", hull, SR)

# 3. Heavy irreversible distributor fuse weld + high-voltage relay clunk
fuse = []
lp = 0.0
for i in range(int(SR * 1.15)):
    t = i / SR
    n = rng.uniform(-1.0, 1.0)
    lp = lp * 0.78 + n * 0.22
    clunk = math.exp(-t * 28.0) * math.sin(2.0 * math.pi * 115.0 * t) * 0.78
    arc = (n - lp) * 0.52 * math.exp(-abs(t - 0.14) * 14.0) if t > 0.06 else 0.0
    hum = math.sin(2.0 * math.pi * 100.0 * t) * 0.24 * min(1.0, t / 0.25) * math.exp(-(t - 0.25) * 2.2) if t > 0.05 else 0.0
    fuse.append(clunk + arc + hum)
write_mono_wav(DST_SFX / "sfx_fuse_weld.wav", fuse, SR)

# 4. Battery cell extraction mechanical latch + power-down sweep
cell = []
for i in range(int(SR * 0.55)):
    t = i / SR
    latch = math.exp(-t * 45.0) * math.sin(2.0 * math.pi * 340.0 * t) * 0.65
    sweep = math.sin(2.0 * math.pi * (420.0 - 260.0 * t) * t) * 0.28 * math.exp(-t * 4.5)
    cell.append(latch + sweep)
write_mono_wav(DST_SFX / "sfx_cell_pull.wav", cell, SR)

# 5. Subtle puzzle lock / verify chime
chime = []
for i in range(int(SR * 0.65)):
    t = i / SR
    c1 = math.sin(2.0 * math.pi * 587.3 * t) * math.exp(-t * 6.5) * 0.35
    c2 = math.sin(2.0 * math.pi * 880.0 * (t - 0.14)) * math.exp(-(t - 0.14) * 5.0) * 0.35 if t > 0.14 else 0.0
    chime.append(c1 + c2)
write_mono_wav(DST_SFX / "sfx_duplex_lock.wav", chime, SR)

print("Prepared M2 audio cleanly:", [x[1] for x in M2_VOICES], "+ 2 radio + 6 SFX")
