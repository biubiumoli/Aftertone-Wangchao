"""Prepare all M3 audio assets (copied authentic studio voices + synthesized industrial Foley)
and copy ending films into Content/Movies/ for UE 5.8 MediaPlayer playback.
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
OUT_VOICES = ROOT / "RawAssets/M3/Audio/Voices"
OUT_RADIO = ROOT / "RawAssets/M3/Audio/Radio"
OUT_SFX = ROOT / "RawAssets/M3/Audio/SFX"
MOVIES_DIR = ROOT / "Content/Movies"

for d in (OUT_VOICES, OUT_RADIO, OUT_SFX, MOVIES_DIR):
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
    # Authentic studio voice recordings (Qwen3-TTS)
    voice_map = {
        "lock.wav": "lock.wav",
        "last.wav": "last.wav",
        "well.wav": "well.wav",
        "nursery.wav": "nursery.wav",
        "line.wav": "line.wav",
        "shoes.wav": "shoes.wav",
    }
    for src_name, dst_name in voice_map.items():
        src = PROTO / "voices" / src_name
        if src.exists():
            shutil.copy2(src, OUT_VOICES / dst_name)

    # Radio ambiance clips for garden & cradle
    for rname in ("garden.wav", "cradle.wav"):
        src = PROTO / "radio" / rname
        if src.exists():
            shutil.copy2(src, OUT_RADIO / f"radio_{rname}")

    # Copy all medical ending films + intro into UE standard Content/Movies/
    for mname in ("allhands.mp4", "lifeline.mp4", "nursery.mp4", "intro.mp4"):
        src = PROTO / "films" / mname
        if src.exists():
            shutil.copy2(src, MOVIES_DIR / mname)


def synth_sfx():
    rng = random.Random(202603)

    # 1. Left pipe acoustic signature: deep resonant steel pipe + distant cough + metallic wrench clinks (4.0s loop)
    n = int(SR * 4.0)
    s = [0.0] * n
    # Deep steel hum
    for i in range(n):
        t = i / SR
        s[i] = 0.08 * math.sin(2 * math.pi * 64 * t) + 0.05 * math.sin(2 * math.pi * 128 * t)
    # Two distant metallic wrench taps on steel pipe at t=0.45s and t=2.30s
    for onset, f0 in [(0.45, 520.0), (2.30, 560.0), (2.56, 520.0)]:
        i0 = int(onset * SR)
        for k in range(int(0.32 * SR)):
            if i0 + k >= n:
                break
            dt = k / SR
            env = math.exp(-dt * 18.0) * (1.0 - math.exp(-dt * 420.0))
            s[i0 + k] += 0.55 * env * (
                math.sin(2 * math.pi * f0 * dt)
                + 0.45 * math.sin(2 * math.pi * f0 * 1.54 * dt)
                + 0.25 * math.sin(2 * math.pi * f0 * 2.31 * dt)
            )
    # Muffled breathy cough pulse at t=1.25s and t=1.52s
    lp = 0.0
    for onset in (1.25, 1.52):
        i0 = int(onset * SR)
        for k in range(int(0.20 * SR)):
            if i0 + k >= n:
                break
            dt = k / SR
            env = math.sin(math.pi * dt / 0.20) ** 1.4
            noise = rng.uniform(-1.0, 1.0)
            lp = lp * 0.88 + noise * 0.12
            s[i0 + k] += 0.55 * env * (lp + 0.3 * math.sin(2 * math.pi * 185 * dt))
    write_wav(OUT_SFX / "sfx_pipe_cough_wrench.wav", s)

    # 2. Right pipe acoustic signature: 6 light little fingers tapping on steel plate like rain (3.2s loop)
    n = int(SR * 3.2)
    s = [0.0] * n
    tap_times = [0.22, 0.42, 0.65, 0.92, 1.10, 1.38, 1.95, 2.18, 2.38, 2.66, 2.86]
    for idx, onset in enumerate(tap_times):
        i0 = int(onset * SR)
        f0 = 780.0 + (idx % 6) * 65.0
        for k in range(int(0.14 * SR)):
            if i0 + k >= n:
                break
            dt = k / SR
            env = math.exp(-dt * 36.0) * (1.0 - math.exp(-dt * 650.0))
            s[i0 + k] += 0.48 * env * (
                math.sin(2 * math.pi * f0 * dt) + 0.4 * math.sin(2 * math.pi * f0 * 1.72 * dt)
            )
    write_wav(OUT_SFX / "sfx_pipe_child_taps.wav", s)

    # 3. Hydraulic bypass leak hiss (2.0s loopable filtered steam hiss)
    n = int(SR * 2.0)
    s = [0.0] * n
    hp_prev = 0.0
    lp = 0.0
    for i in range(n):
        t = i / SR
        w = rng.uniform(-1.0, 1.0)
        lp = lp * 0.62 + w * 0.38
        hp = lp - hp_prev * 0.85
        hp_prev = lp
        mod = 0.82 + 0.18 * math.sin(2 * math.pi * 2.5 * t)
        s[i] = 0.45 * mod * hp
    write_wav(OUT_SFX / "sfx_hyd_hiss.wav", s)

    # 4. Brass valve wheel clunk & seal (0.45s)
    n = int(SR * 0.45)
    s = [0.0] * n
    for i in range(n):
        t = i / SR
        env1 = math.exp(-t * 14.0) * (1.0 - math.exp(-t * 240.0))
        env2 = math.exp(-max(0.0, t - 0.18) * 28.0) if t >= 0.18 else 0.0
        s[i] = 0.45 * env1 * math.sin(2 * math.pi * 210 * t) + 0.60 * env2 * (
            math.sin(2 * math.pi * 440 * (t - 0.18)) + 0.5 * math.sin(2 * math.pi * 880 * (t - 0.18))
        )
    write_wav(OUT_SFX / "sfx_hyd_valve.wav", s)

    # 5. Hydraulic oil transfer whoosh (0.85s)
    n = int(SR * 0.85)
    s = [0.0] * n
    lp = 0.0
    for i in range(n):
        t = i / SR
        env = math.sin(math.pi * t / 0.85) ** 1.1
        lp = lp * 0.92 + rng.uniform(-1.0, 1.0) * 0.08
        freq = 110.0 + 70.0 * math.sin(math.pi * t / 0.85)
        s[i] = env * (0.45 * lp + 0.35 * math.sin(2 * math.pi * freq * t))
    write_wav(OUT_SFX / "sfx_hyd_flow.wav", s)

    # 6. Pneumatic interlock unlock clunk + warm green chime (0.95s)
    n = int(SR * 0.95)
    s = [0.0] * n
    for i in range(n):
        t = i / SR
        clunk = 0.55 * math.exp(-t * 24.0) * math.sin(2 * math.pi * 135 * t)
        chime1 = 0.35 * math.exp(-max(0.0, t - 0.16) * 5.0) * math.sin(2 * math.pi * 587.3 * (t - 0.16)) if t >= 0.16 else 0.0
        chime2 = 0.40 * math.exp(-max(0.0, t - 0.32) * 4.5) * math.sin(2 * math.pi * 880.0 * (t - 0.32)) if t >= 0.32 else 0.0
        s[i] = clunk + chime1 + chime2
    write_wav(OUT_SFX / "sfx_hyd_unlock.wav", s)

    # 7. Diverter compressed air transfer rush (1.65s)
    n = int(SR * 1.65)
    s = [0.0] * n
    lp = 0.0
    for i in range(n):
        t = i / SR
        env = (1.0 - math.exp(-t * 18.0)) * math.exp(-max(0.0, t - 0.35) * 2.2)
        lp = lp * 0.78 + rng.uniform(-1.0, 1.0) * 0.22
        boom = 0.42 * math.exp(-t * 8.0) * math.sin(2 * math.pi * 92 * t)
        s[i] = 0.62 * env * lp + boom
    write_wav(OUT_SFX / "sfx_diverter_vent.wav", s)

    # 8. Winch hoist motor + cable creak + water drops (2.2s)
    n = int(SR * 2.2)
    s = [0.0] * n
    for i in range(n):
        t = i / SR
        env = min(1.0, t * 4.0) * min(1.0, (2.2 - t) * 4.0)
        motor = 0.25 * math.sin(2 * math.pi * (88 + 14 * t) * t) + 0.16 * math.sin(2 * math.pi * 176 * t)
        ratchet = 0.22 * (math.sin(2 * math.pi * 12 * t) ** 6) * math.sin(2 * math.pi * 410 * t)
        s[i] = env * (motor + ratchet)
    for drop_t in (0.7, 1.15, 1.55, 1.85):
        i0 = int(drop_t * SR)
        for k in range(int(0.09 * SR)):
            if i0 + k >= n:
                break
            dt = k / SR
            f = 720 + 900 * dt
            s[i0 + k] += 0.26 * math.exp(-dt * 32.0) * math.sin(2 * math.pi * f * dt)
    write_wav(OUT_SFX / "sfx_winch_hoist.wav", s)

    # 9. CRT Oscilloscope acoustic tone reference & live (0.55s)
    for fname, freq in [("sfx_osc_tone_ref.wav", 392.0), ("sfx_osc_tone_own.wav", 440.0)]:
        n = int(SR * 0.55)
        s = []
        for i in range(n):
            t = i / SR
            env = min(1.0, t * 28.0) * math.exp(-t * 3.8)
            s.append(0.50 * env * (math.sin(2 * math.pi * freq * t) + 0.28 * math.sin(2 * math.pi * freq * 2.0 * t)))
        write_wav(OUT_SFX / fname, s)

    # 10. Nursery inner bulkhead bolt unlatch + gentle chime (1.35s)
    n = int(SR * 1.35)
    s = [0.0] * n
    for i in range(n):
        t = i / SR
        bolt = 0.62 * math.exp(-t * 16.0) * math.sin(2 * math.pi * 160 * t)
        slide = 0.22 * math.exp(-max(0.0, t - 0.18) * 3.5) * rng.uniform(-1.0, 1.0) if 0.18 <= t <= 0.95 else 0.0
        warm = 0.30 * math.exp(-max(0.0, t - 0.65) * 4.0) * math.sin(2 * math.pi * 523.25 * (t - 0.65)) if t >= 0.65 else 0.0
        s[i] = bolt + slide * 0.35 + warm
    write_wav(OUT_SFX / "sfx_nursery_unlatch.wav", s)

    # 11. Brass signal lamp shutter clack (0.26s)
    n = int(SR * 0.26)
    s = [0.0] * n
    for i in range(n):
        t = i / SR
        e1 = math.exp(-t * 48.0)
        e2 = math.exp(-max(0.0, t - 0.09) * 44.0) if t >= 0.09 else 0.0
        s[i] = 0.58 * e1 * (math.sin(2 * math.pi * 920 * t) + 0.4 * rng.uniform(-1.0, 1.0)) + \
               0.42 * e2 * math.sin(2 * math.pi * 760 * (t - 0.09))
    write_wav(OUT_SFX / "sfx_lamp_shutter.wav", s)

    # 12. Chao Xun double-flash light reply chime (1.15s)
    n = int(SR * 1.15)
    s = [0.0] * n
    for onset in (0.12, 0.48):
        i0 = int(onset * SR)
        for k in range(int(0.38 * SR)):
            if i0 + k >= n:
                break
            dt = k / SR
            env = math.exp(-dt * 8.5) * (1.0 - math.exp(-dt * 320.0))
            s[i0 + k] += 0.48 * env * (math.sin(2 * math.pi * 784.0 * dt) + 0.32 * math.sin(2 * math.pi * 1174.7 * dt))
    write_wav(OUT_SFX / "sfx_lamp_reply.wav", s)

    # 13. Escape pod departure seal + clamps + thruster rumble (2.4s)
    n = int(SR * 2.4)
    s = [0.0] * n
    lp = 0.0
    for i in range(n):
        t = i / SR
        clamp = 0.65 * math.exp(-t * 14.0) * math.sin(2 * math.pi * 118 * t)
        lp = lp * 0.95 + rng.uniform(-1.0, 1.0) * 0.05
        thr = (min(1.0, max(0.0, (t - 0.45) * 1.5)) * math.exp(-max(0.0, t - 1.5) * 1.6)) * (
            0.55 * lp + 0.30 * math.sin(2 * math.pi * 54 * t)
        )
        s[i] = clamp + thr
    write_wav(OUT_SFX / "sfx_pod_launch.wav", s)


if __name__ == "__main__":
    copy_assets()
    synth_sfx()
    print("M3_AUDIO_OK:", sorted(p.name for p in OUT_VOICES.glob("*.wav")),
          "SFX:", len(list(OUT_SFX.glob("*.wav"))),
          "MOVIES:", sorted(p.name for p in MOVIES_DIR.glob("*.mp4")))
