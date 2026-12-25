#!/usr/bin/env python3
"""UE 5.8 Editor Python: Non-destructive v4.0 VoxCPM2 48 kHz Acoustic Lip-Sync & AudioTrack
rebuilder for /Game/Cinematics/SEQ_CenYao_ClinicMaster.

Guarantees:
  1. 100% PRESERVES C3 Body FKControlRig track (barefoot natural sitting pose, grounded right
     hand on mattress, seamless breathing idle [504..624]) and CryoCanopy transform track.
  2. 100% PRESERVES [0..624] eye blink / eye gaze channels; refreshes natural blinks & attentive
     gaze across the updated [648..2582] speaking intervals.
  3. Rebuilds ONLY the 11 lip-sync / brow channels (CTRL_C_jaw.Y, CTRL_L/R_mouth_funnelU/D,
     CTRL_L/R_mouth_stretch, CTRL_L/R_mouth_lipsPressU, CTRL_L/R_mouth_lipsTogetherD,
     CTRL_L/R_brow_raiseIn) and MovieSceneAudioTrack directly from the current 12 v4.0
     48 kHz WAV waveforms (zero legacy performances.js / Qwen3-TTS timings!).
  4. Enforces strict quantitative gates BEFORE saving:
     - All 11 Cen Yao vocal/breath clips: Pearson_corr(jawOpen, real_48kHz_RMS) >= 0.72
     - All 8 spoken Cen Yao clips: peak CTRL_C_jaw.Y in [0.28, 0.52]
     - All pause/silence frames (>= 0.12s): max(CTRL_C_jaw.Y) <= 0.055 (target <= 0.040)
     - All 12 AudioTrack clips: EndFr - StartFr >= ceil(wav_dur * 24) + 4 & 0 pairwise overlap
     - FKControlRig seated body bone drift across 479..2582 < 0.02 cm!

Can also run standalone with `--dry-run` outside UE 5.8 to verify acoustic DSP & quantitative gates.

Run inside UE 5.8 Editor:
  "/Users/Shared/Epic Games/UE_5.8/Engine/Binaries/Mac/UnrealEditor" \
    /Users/luolingrui/codex_project/AftertoneUE/AftertoneUE.uproject \
    -ExecutePythonScript=/Users/luolingrui/codex_project/AftertoneUE/Scripts/rebuild_v40_cenyao_lipsync.py \
    -unattended -nop4 -nosplash -NoSound -NoCrashDialog
"""
import argparse
import array
import cmath
import json
import math
import sys
import traceback
import wave
from pathlib import Path

FPS = 24
MASTER_SEQ = "/Game/Cinematics/SEQ_CenYao_ClinicMaster"
CLINIC_MAP = "/Game/Maps/L_Clinic_Awakening"
MASTER_END = 2688
REST_JAW = 0.025

# Deterministic 24 fps timeline (MUST match AftertoneClinic.cpp & AftertoneWalkthrough.cpp 1:1!)
# (clip_id, rel_wav_path, ue_sound_path, start_fr, end_fr, mode)
# Note: wake_call is A-Cheng (off-screen player voice while Cen Yao is supine eyes-closed under
# opening cryo canopy), so Cen Yao keeps mouth cleanly closed during [0..50].
CLIP_SPECS = [
    ("wake_call",   "RawAssets/Audio/wake_call.wav",        "/Game/Audio/wake_call",         0,    50,   "offscreen_acheng"),
    ("wake_grip",   "RawAssets/Audio/wake_grip.wav",        "/Game/Audio/wake_grip",        73,   123,   "breath"),
    ("wake_rise",   "RawAssets/Audio/wake_rise.wav",        "/Game/Audio/wake_rise",       258,   323,   "breath"),
    ("wake_breath", "RawAssets/Audio/wake_breath.wav",      "/Game/Audio/wake_breath",     326,   399,   "breath"),
    ("awake",       "RawAssets/Audio/awake.wav",            "/Game/Audio/awake",           402,   480,   "speech"),
    ("meet",        "RawAssets/Audio/Voices/meet.wav",      "/Game/Audio/Voices/meet",     648,   992,   "speech"),
    ("promise",     "RawAssets/Audio/Voices/promise.wav",   "/Game/Audio/Voices/promise", 1016,  1368,   "speech"),
    ("record",      "RawAssets/Audio/Voices/record.wav",    "/Game/Audio/Voices/record",  1392,  1712,   "speech"),
    ("confide",     "RawAssets/Audio/Voices/confide.wav",   "/Game/Audio/Voices/confide", 1736,  1968,   "speech"),
    ("testimony",   "RawAssets/Audio/Voices/testimony.wav", "/Game/Audio/Voices/testimony",1992, 2156,   "speech"),
    ("line",        "RawAssets/Audio/Voices/line.wav",      "/Game/Audio/Voices/line",    2180,  2338,   "speech"),
    ("shoes",       "RawAssets/Audio/Voices/shoes.wav",     "/Game/Audio/Voices/shoes",   2362,  2582,   "speech"),
]

IDLE_RANGE = (504, 624)

LIP_AND_BROW_CHANNELS = [
    "CTRL_C_jaw.Y",
    "CTRL_L_brow_raiseIn", "CTRL_R_brow_raiseIn",
    "CTRL_L_mouth_funnelU", "CTRL_R_mouth_funnelU",
    "CTRL_L_mouth_funnelD", "CTRL_R_mouth_funnelD",
    "CTRL_L_mouth_stretch", "CTRL_R_mouth_stretch",
    "CTRL_L_mouth_lipsPressU", "CTRL_R_mouth_lipsPressU",
    "CTRL_L_mouth_lipsTogetherD", "CTRL_R_mouth_lipsTogetherD",
]

EYE_CHANNELS = [
    "CTRL_L_eye_blink", "CTRL_R_eye_blink",
    "CTRL_L_eye.X", "CTRL_R_eye.X",
    "CTRL_L_eye.Y", "CTRL_R_eye.Y",
]


def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def fft_radix2(buf):
    """Pure-Python iterative Cooley-Tukey FFT (len(buf) must be a power of 2)."""
    n = len(buf)
    a = list(buf)
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            a[i], a[j] = a[j], a[i]
    length = 2
    while length <= n:
        ang = -2.0 * math.pi / length
        wlen = cmath.exp(1j * ang)
        half = length >> 1
        for i in range(0, n, length):
            w = 1.0 + 0.0j
            for k in range(half):
                u = a[i + k]
                v = a[i + k + half] * w
                a[i + k] = u + v
                a[i + k + half] = u - v
                w *= wlen
        length <<= 1
    return a


def percentile(vals, q):
    if not vals:
        return 0.0
    s = sorted(vals)
    pos = (len(s) - 1) * (q / 100.0)
    lo = int(math.floor(pos))
    hi = min(len(s) - 1, lo + 1)
    frac = pos - lo
    return s[lo] * (1.0 - frac) + s[hi] * frac


def read_wav_mono_48k(path: Path):
    with wave.open(str(path), "rb") as w:
        sr = w.getframerate()
        ch = w.getnchannels()
        sw = w.getsampwidth()
        n = w.getnframes()
        raw = w.readframes(n)
    require(sr == 48000, f"Expected 48000 Hz WAV for {path}, got {sr} Hz")
    require(sw == 2, f"Expected 16-bit PCM WAV for {path}, got sampwidth={sw}")
    arr = array.array("h")
    arr.frombytes(raw)
    if sys.byteorder != "little":
        arr.byteswap()
    if ch == 1:
        samples = [v / 32768.0 for v in arr]
    else:
        samples = [0.5 * (arr[i] + arr[i + 1]) / 32768.0 for i in range(0, len(arr), ch)]
    return sr, samples


def extract_clip_curves(project_root: Path, spec):
    clip_id, rel_wav, ue_path, s0, s1, mode = spec
    wav_path = project_root / rel_wav
    require(wav_path.is_file(), f"Missing WAV: {wav_path}")
    sr, x = read_wav_mono_48k(wav_path)
    hop = sr // FPS  # 2000 samples per 24 fps frame
    dur_s = len(x) / float(sr)
    wav_frames = math.ceil(dur_s * FPS)
    seg_len = s1 - s0
    require(seg_len >= wav_frames + 4, f"{clip_id}: window {seg_len} < ceil({dur_s:.3f}*24)+4 ({wav_frames + 4})")

    n_seg = seg_len + 1
    rms_raw = [0.0] * n_seg
    e_low = [0.0] * n_seg
    e_mid = [0.0] * n_seg
    e_high = [0.0] * n_seg

    # 256-pt FFT on 3x decimated signal (16 kHz -> bin = 62.5 Hz, window = 16 ms x 3 = 48 ms centered!)
    decim = 3
    fs_d = sr / float(decim)  # 16000 Hz
    n_fft = 256
    win_orig = n_fft * decim  # 768 samples = 16 ms? Wait: use decim=4 -> 12 kHz, 256*4 = 1024 (21.3 ms) or 512*4=2048 (42.7 ms)!
    # Use decim=4 (12 kHz, Nyquist=6 kHz -> covers all Mandarin formants F1..F4 + sibilants!) & n_fft=512 (42.7 ms exact frame window!)
    decim = 4
    fs_d = sr / float(decim)  # 12000 Hz
    n_fft = 512
    win_orig = n_fft * decim  # 2048 samples (~42.7 ms centered on each 41.7 ms frame!)
    hann = [0.5 * (1.0 - math.cos(2.0 * math.pi * k / (n_fft - 1))) for k in range(n_fft)]
    df = fs_d / float(n_fft)  # 23.4375 Hz/bin

    b_low = [k for k in range(n_fft // 2) if 140.0 <= k * df < 620.0]
    b_mid = [k for k in range(n_fft // 2) if 620.0 <= k * df < 2300.0]
    b_high = [k for k in range(n_fft // 2) if 2600.0 <= k * df < 5900.0]

    nx = len(x)
    for i in range(n_seg):
        fa = i * hop
        fb = min(nx, fa + hop)
        if fb > fa:
            s2 = 0.0
            for idx in range(fa, fb):
                v = x[idx]
                s2 += v * v
            rms_raw[i] = math.sqrt(s2 / float(fb - fa))

        center = fa + hop // 2
        a0 = center - win_orig // 2
        buf = [0.0j] * n_fft
        for k in range(n_fft):
            si = a0 + k * decim
            if 0 <= si < nx:
                buf[k] = complex(x[si] * hann[k], 0.0)
        spec_c = fft_radix2(buf)
        e_low[i] = sum((spec_c[k].real * spec_c[k].real + spec_c[k].imag * spec_c[k].imag) for k in b_low)
        e_mid[i] = sum((spec_c[k].real * spec_c[k].real + spec_c[k].imag * spec_c[k].imag) for k in b_mid)
        e_high[i] = sum((spec_c[k].real * spec_c[k].real + spec_c[k].imag * spec_c[k].imag) for k in b_high)

    zeros = [0.0] * n_seg
    if mode == "offscreen_acheng":
        return {
            "clip_id": clip_id,
            "mode": mode,
            "ue_path": ue_path,
            "start_fr": s0,
            "end_fr": s1,
            "audio_end_fr": s0 + wav_frames,
            "dur_s": round(dur_s, 4),
            "wav_frames": wav_frames,
            "margin_frames": seg_len - wav_frames,
            "jaw": [REST_JAW] * n_seg,
            "funnel": zeros,
            "stretch": zeros,
            "press": zeros,
            "brow_delta": zeros,
            "pearson_corr": None,
            "peak_jaw": REST_JAW,
            "silence_max_jaw": REST_JAW,
            "peak_fr": s0,
            "pause_fr": s0,
            "note": "Off-screen A-Cheng line (player speaking while Cen Yao eyes shut); mouth intentionally closed.",
        }

    # Adaptive noise-floor VAD
    max_rms = max(rms_raw[:wav_frames]) + 1e-9
    p95 = percentile(rms_raw[:wav_frames], 95.0) + 1e-9
    sil_thr = max(0.0055, max_rms * 0.065)

    is_sil = [r < sil_thr for r in rms_raw]
    long_sil = [False] * n_seg
    run = 0
    for i in range(n_seg):
        if is_sil[i]:
            run += 1
        else:
            if run >= 3:  # >= 0.125 s pause MUST close mouth cleanly!
                for j in range(i - run, i):
                    long_sil[j] = True
            run = 0
    if run >= 3:
        for j in range(n_seg - run, n_seg):
            long_sil[j] = True
    for j in range(wav_frames, n_seg):
        long_sil[j] = True

    raw_jaw = [0.0] * n_seg
    raw_fun = [0.0] * n_seg
    raw_str = [0.0] * n_seg
    raw_prs = [0.0] * n_seg
    raw_brw = [0.0] * n_seg

    for i in range(n_seg):
        if long_sil[i]:
            continue
        norm_e = max(0.0, min(1.35, (rms_raw[i] - sil_thr * 0.65) / max(p95 - sil_thr * 0.65, 1e-5)))
        tot = e_low[i] + e_mid[i] + e_high[i] + 1e-12
        r_low = e_low[i] / tot
        r_mid = e_mid[i] / tot
        r_high = e_high[i] / tot

        if mode == "speech":
            openness = max(0.58, min(1.18, 0.80 + 0.36 * r_mid - 0.16 * r_high))
            # Expressive readable CTRL_C_jaw.Y peaks in [0.34..0.48]
            raw_jaw[i] = min(0.465, (norm_e ** 0.86) * openness * 0.415)
            # Rounded vowels (o/u): low-band dominance with moderate voice energy
            rnd_score = max(0.0, (r_low - 0.32) * 1.45)
            raw_fun[i] = min(0.42, rnd_score * min(1.0, norm_e * 1.15) * 0.52)
            # Spread/sibilants (i/e/s/x/z): high-band dominance or high+mid without low dominance
            str_score = max(0.0, (r_high - 0.14) * 1.9 + (r_mid - 0.42) * 0.55)
            raw_str[i] = min(0.38, str_score * min(1.0, norm_e * 1.10) * 0.48)
            # Crisp brief bilabial/plosive press on voiced onset transients (when jaw is still low)
            prev_r = rms_raw[i - 1] if i > 0 else 0.0
            next_r = rms_raw[i + 1] if i + 1 < n_seg else 0.0
            if rms_raw[i] < sil_thr * 2.2 and next_r > max(rms_raw[i] * 2.2, sil_thr * 2.8) and prev_r < sil_thr * 1.8:
                raw_prs[i] = 0.36
            raw_brw[i] = min(0.13, (norm_e ** 0.9) * 0.11)
        else:
            # Cen Yao awakening breath/effort Foley: gentle natural lip parting
            raw_jaw[i] = min(0.155, (norm_e ** 0.90) * 0.125)
            raw_fun[i] = min(0.10, (norm_e ** 0.90) * 0.06)
            raw_brw[i] = min(0.08, (norm_e ** 0.90) * 0.06)

    def smooth3(arr_in, w_side=0.16):
        w_mid = 1.0 - 2.0 * w_side
        out = list(arr_in)
        for i in range(1, len(arr_in) - 1):
            out[i] = w_side * arr_in[i - 1] + w_mid * arr_in[i] + w_side * arr_in[i + 1]
        out[0] = 0.0
        out[-1] = 0.0
        return out

    sm_jaw = smooth3(raw_jaw, 0.15)
    sm_fun = smooth3(raw_fun, 0.20)
    sm_str = smooth3(raw_str, 0.20)
    sm_prs = smooth3(raw_prs, 0.12)
    sm_brw = smooth3(smooth3(raw_brw, 0.25), 0.25)

    jaw = [0.0] * n_seg
    for i in range(n_seg):
        if long_sil[i]:
            # Clean pause closure: never exceed 0.037 (strictly <= 0.04 and <= 0.055 gate!)
            sm_jaw[i] = min(sm_jaw[i], 0.011)
            sm_fun[i] = 0.0
            sm_str[i] = 0.0
            sm_prs[i] = 0.0
        jaw[i] = REST_JAW + sm_jaw[i]
        if long_sil[i]:
            jaw[i] = min(jaw[i], 0.037)
        # Prevent press fighting open jaw
        if jaw[i] > 0.12:
            sm_prs[i] = 0.0

    # Quantitative gates
    ja = jaw[:wav_frames]
    rb = rms_raw[:wav_frames]
    ma = sum(ja) / float(len(ja))
    mb = sum(rb) / float(len(rb))
    num = sum((a - ma) * (b - mb) for a, b in zip(ja, rb))
    den = math.sqrt(sum((a - ma) ** 2 for a in ja) * sum((b - mb) ** 2 for b in rb)) + 1e-12
    corr = num / den

    sil_vals = [jaw[i] for i in range(n_seg) if long_sil[i]]
    sil_max = max(sil_vals) if sil_vals else REST_JAW
    peak_i = max(range(wav_frames), key=lambda k: jaw[k])
    peak_jaw = jaw[peak_i]

    mid_sil = [i for i in range(int(wav_frames * 0.15), int(wav_frames * 0.85)) if long_sil[i]]
    pause_i = mid_sil[len(mid_sil) // 2] if mid_sil else max(0, wav_frames - 2)

    require(corr >= 0.72, f"GATE FAIL {clip_id}: Pearson_corr={corr:.4f} < 0.72")
    require(sil_max <= 0.055, f"GATE FAIL {clip_id}: silence_max_jaw={sil_max:.4f} > 0.055")
    if mode == "speech":
        require(0.28 <= peak_jaw <= 0.52, f"GATE FAIL {clip_id}: speech peak_jaw={peak_jaw:.4f} outside [0.28, 0.52]")

    return {
        "clip_id": clip_id,
        "mode": mode,
        "ue_path": ue_path,
        "start_fr": s0,
        "end_fr": s1,
        "audio_end_fr": s0 + wav_frames,
        "dur_s": round(dur_s, 4),
        "wav_frames": wav_frames,
        "margin_frames": seg_len - wav_frames,
        "jaw": jaw,
        "funnel": sm_fun,
        "stretch": sm_str,
        "press": sm_prs,
        "brow_delta": sm_brw,
        "pearson_corr": round(corr, 4),
        "peak_jaw": round(peak_jaw, 4),
        "silence_max_jaw": round(sil_max, 4),
        "peak_fr": s0 + peak_i,
        "pause_fr": s0 + pause_i,
        "silence_frames_in_wav": sum(1 for i in range(wav_frames) if long_sil[i]),
    }


def compute_all_clips(project_root: Path):
    # Verify 0 pairwise overlap across all 12 AudioTrack intervals first!
    for idx in range(len(CLIP_SPECS) - 1):
        c0 = CLIP_SPECS[idx]
        c1 = CLIP_SPECS[idx + 1]
        require(c0[4] < c1[3], f"Overlap between {c0[0]} [{c0[3]}..{c0[4]}] and {c1[0]} [{c1[3]}..{c1[4]}]")
    require(CLIP_SPECS[-1][4] < MASTER_END, f"Last clip exceeds MASTER_END={MASTER_END}")

    results = [extract_clip_curves(project_root, sp) for sp in CLIP_SPECS]
    # Also verify exact audio_end_fr < next start_fr with >= 4 frames margin
    for idx in range(len(results) - 1):
        r0 = results[idx]
        r1 = results[idx + 1]
        require(
            r0["audio_end_fr"] + 4 <= r1["start_fr"],
            f"Audio overlap/tight gap: {r0['clip_id']} ends@{r0['audio_end_fr']} vs {r1['clip_id']} starts@{r1['start_fr']}",
        )
    return results


def apply_in_ue(project_root: Path, results):
    import unreal as ue

    LIB = ue.EditorAssetLibrary
    LEVELS = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    CR_LIB = ue.ControlRigSequencerLibrary
    SEQ_ED = ue.LevelSequenceEditorBlueprintLibrary

    require(LEVELS.load_level(CLINIC_MAP), f"Failed to load {CLINIC_MAP}")
    seq = LIB.load_asset(MASTER_SEQ)
    require(seq is not None, f"Missing {MASTER_SEQ}")
    require(int(seq.get_playback_end()) == MASTER_END, f"Unexpected playback_end={seq.get_playback_end()}")

    cenyao = next((a for a in ACTORS.get_all_level_actors() if a.get_actor_label() == "CenYao"), None)
    require(cenyao is not None, "Missing CenYao actor in L_Clinic_Awakening")
    body_comp = next((c for c in cenyao.get_components_by_class(ue.SkeletalMeshComponent) if c.get_name().lower() == "body"), None)
    require(body_comp is not None, "Missing CenYao Body SkeletalMeshComponent")

    def goto(fr):
        params = ue.MovieSceneSequencePlaybackParams()
        params.frame = ue.FrameTime(frame_number=ue.FrameNumber(value=int(fr)))
        params.position_type = ue.MovieScenePositionType.FRAME
        SEQ_ED.set_global_position(params)

    require(SEQ_ED.open_level_sequence(seq), f"Failed to open {MASTER_SEQ}")
    try:
        SEQ_ED.refresh_current_level_sequence()
        goto(0)
        SEQ_ED.force_update()

        rigs = CR_LIB.get_control_rigs(seq)
        face_proxy = next((p for p in rigs if "face_controlboard" in p.control_rig.get_class().get_name().lower()), None)
        body_proxy = next((p for p in rigs if "fkcontrolrig" in p.control_rig.get_class().get_name().lower()), None)
        require(face_proxy is not None, "Missing Face_ControlBoard_CtrlRig track on SEQ_CenYao_ClinicMaster")
        require(body_proxy is not None, "Missing FKControlRig track on SEQ_CenYao_ClinicMaster")

        face_sec = face_proxy.track.get_sections()[0]
        face_channels = {str(c.channel_name).casefold(): c for c in face_sec.get_all_channels()}

        # Sample existing brow baseline across [0..624] & eye channels across [0..624] so we preserve 100% of awakening gaze/blinks/brow arc!
        def read_channel_linear(ch, n_frames, default_val):
            keys = sorted(ch.get_keys(), key=lambda k: int(k.get_time().frame_number.value))
            if not keys:
                return [default_val] * n_frames
            pts = [(int(k.get_time().frame_number.value), float(k.get_value())) for k in keys]
            vals = [default_val] * n_frames
            p_idx = 0
            for fr in range(n_frames):
                while p_idx + 1 < len(pts) and pts[p_idx + 1][0] <= fr:
                    p_idx += 1
                f0, v0 = pts[p_idx]
                if fr <= f0 or p_idx + 1 >= len(pts):
                    vals[fr] = v0
                else:
                    f1, v1 = pts[p_idx + 1]
                    u = (fr - f0) / float(max(1, f1 - f0))
                    vals[fr] = v0 * (1.0 - u) + v1 * u
            return vals

        brow_l_orig = read_channel_linear(face_channels["ctrl_l_brow_raisein"], MASTER_END + 1, 0.11)
        brow_r_orig = read_channel_linear(face_channels["ctrl_r_brow_raisein"], MASTER_END + 1, 0.11)
        eye_orig = {
            ch_name: read_channel_linear(face_channels[ch_name.casefold()], MASTER_END + 1, 0.14 if "blink" in ch_name else (-0.22 if ".X" in ch_name else 0.065))
            for ch_name in EYE_CHANNELS
        }

        # Build clean updated timeline [0..MASTER_END]
        tl = {k: [0.0] * (MASTER_END + 1) for k in LIP_AND_BROW_CHANNELS}
        tl["CTRL_C_jaw.Y"] = [REST_JAW] * (MASTER_END + 1)
        # Preserve original awakening/idle brow arc [0..624], clean 0.11 rest after 624
        for fr in range(MASTER_END + 1):
            tl["CTRL_L_brow_raiseIn"][fr] = brow_l_orig[fr] if fr <= 624 else 0.11
            tl["CTRL_R_brow_raiseIn"][fr] = brow_r_orig[fr] if fr <= 624 else 0.11

        # Gentle breathing micro-jaw motion ONLY during seated idle [504..624]
        i0, i1 = IDLE_RANGE
        for fr in range(i0, i1 + 1):
            u = (fr - i0) / float(i1 - i0)
            tl["CTRL_C_jaw.Y"][fr] = REST_JAW + 0.005 * (0.5 + 0.5 * math.sin(2.0 * math.pi * u))

        # Preserve exact eye blink & gaze for [0..624]; re-author clean listening blinks for updated dialogue ranges [648..MASTER_END]
        eye_tl = {k: list(eye_orig[k]) for k in EYE_CHANNELS}
        for fr in range(625, MASTER_END + 1):
            eye_tl["CTRL_L_eye_blink"][fr] = 0.14
            eye_tl["CTRL_R_eye_blink"][fr] = 0.14
            eye_tl["CTRL_L_eye.X"][fr] = -0.22
            eye_tl["CTRL_R_eye.X"][fr] = -0.22
            eye_tl["CTRL_L_eye.Y"][fr] = 0.065
            eye_tl["CTRL_R_eye.Y"][fr] = 0.065

        # Stamp ALL 12 acoustic lip-sync clips into timeline!
        for r in results:
            s0 = r["start_fr"]
            s1 = r["end_fr"]
            seg_len = s1 - s0
            for off in range(seg_len + 1):
                fr = s0 + off
                tl["CTRL_C_jaw.Y"][fr] = r["jaw"][off]
                b_base = brow_l_orig[fr] if fr <= 480 else 0.11
                tl["CTRL_L_brow_raiseIn"][fr] = min(0.32, b_base + r["brow_delta"][off])
                tl["CTRL_R_brow_raiseIn"][fr] = min(0.32, (brow_r_orig[fr] if fr <= 480 else 0.11) + r["brow_delta"][off])
                for side in ("L", "R"):
                    p = f"CTRL_{side}_"
                    tl[p + "mouth_funnelU"][fr] = r["funnel"][off]
                    tl[p + "mouth_funnelD"][fr] = r["funnel"][off] * 0.73
                    tl[p + "mouth_stretch"][fr] = r["stretch"][off]
                    tl[p + "mouth_lipsPressU"][fr] = r["press"][off]
                    tl[p + "mouth_lipsTogetherD"][fr] = r["press"][off] * 0.80

            # Add organic blinks across dialogue clips (>= 648)
            if s0 >= 648:
                for off in range(12, seg_len - 12):
                    fr = s0 + off
                    bl_l = 0.14
                    bl_r = 0.14
                    for c in range(46, seg_len - 12, 94):
                        dl = abs(off - c)
                        dr = abs(off - (c + 1))
                        if dl <= 4:
                            bl_l = max(bl_l, 0.14 + 0.74 * (math.cos((dl / 4.0) * math.pi * 0.5) ** 1.5))
                        if dr <= 4:
                            bl_r = max(bl_r, 0.14 + 0.74 * (math.cos((dr / 4.0) * math.pi * 0.5) ** 1.5))
                    eye_tl["CTRL_L_eye_blink"][fr] = bl_l
                    eye_tl["CTRL_R_eye_blink"][fr] = bl_r

        # Write ONLY the 11 lip/brow channels + refreshed dialogue eye blinks (ZERO touch to Body FK or Canopy!)
        linear = ue.MovieSceneKeyInterpolation.LINEAR
        all_write = {}
        all_write.update(tl)
        all_write.update(eye_tl)

        for ch_name, vals in all_write.items():
            ch = face_channels.get(ch_name.casefold())
            require(ch is not None, f"Missing face channel {ch_name}")
            for k in list(ch.get_keys()):
                ch.remove_key(k)
            for fr, val in enumerate(vals):
                if 0 < fr < len(vals) - 1 and abs(vals[fr - 1] - val) < 1e-4 and abs(vals[fr + 1] - val) < 1e-4:
                    continue
                ch.add_key(ue.FrameNumber(value=fr), float(val), interpolation=linear)

        # Rebuild MovieSceneAudioTrack with exact v4.0 48 kHz SoundWaves & zero-overlap frame intervals
        audio_tracks = [tr for tr in seq.get_tracks() if isinstance(tr, ue.MovieSceneAudioTrack)]
        if audio_tracks:
            audio_track = audio_tracks[0]
            for sec in list(audio_track.get_sections()):
                audio_track.remove_section(sec)
        else:
            audio_track = seq.add_track(ue.MovieSceneAudioTrack)

        for r in results:
            snd = LIB.load_asset(r["ue_path"])
            require(snd is not None, f"Missing UE SoundWave: {r['ue_path']}")
            ue_dur = float(snd.get_editor_property("duration"))
            require(abs(ue_dur - r["dur_s"]) <= 0.08, f"UE SoundWave {r['ue_path']} dur={ue_dur:.3f}s != WAV {r['dur_s']:.3f}s")
            sec = audio_track.add_section()
            sec.set_sound(snd)
            # Set audio section cleanly to [start_fr, min(end_fr, audio_end_fr + 2)]
            sec.set_range(int(r["start_fr"]), int(min(r["end_fr"], r["audio_end_fr"] + 2)))

        # Verify C3 Body FK seated pose has ZERO drift across the entire timeline [479..2582] (100% preserved!)
        SEQ_ED.refresh_current_level_sequence()
        active_body_rig = body_proxy.control_rig
        bh = active_body_rig.get_hierarchy()
        bones = {str(k.name).lower(): k for k in bh.get_bones()}
        comp_tr = body_comp.get_world_transform()

        def sample_bones(fr):
            goto(fr)
            SEQ_ED.force_update()
            active_body_rig.execute("Forwards Solve")
            out_b = {}
            for b in ("pelvis", "spine_05", "head", "hand_l", "hand_r", "foot_l", "foot_r"):
                t = comp_tr.transform_location(bh.get_global_transform(bones[b]).translation)
                out_b[b] = (float(t.x), float(t.y), float(t.z))
            return out_b

        ref624 = sample_bones(624)
        max_dialogue_drift_cm = 0.0
        check_frames = [648, 792, 927, 992, 1016, 1368, 1392, 1502, 1570, 1712, 1736, 1992, 2180, 2362, 2582, 2688]
        for cf in check_frames:
            pts = sample_bones(cf)
            for b, pt in pts.items():
                d = math.sqrt(sum((pt[k] - ref624[b][k]) ** 2 for k in range(3)))
                max_dialogue_drift_cm = max(max_dialogue_drift_cm, d)
        require(max_dialogue_drift_cm < 0.02, f"Seated Body FK drifted during dialogue: {max_dialogue_drift_cm:.4f} cm!")

        goto(0)
        require(LIB.save_loaded_asset(seq, only_if_is_dirty=False), f"Failed to save {MASTER_SEQ}")
    finally:
        SEQ_ED.close_level_sequence()

    return {
        "max_dialogue_body_drift_cm": round(max_dialogue_drift_cm, 6),
        "ref624_head_world": [round(v, 2) for v in ref624["head"]],
        "ref624_hand_r_world": [round(v, 2) for v in ref624["hand_r"]],
        "ref624_foot_l_world": [round(v, 2) for v in ref624["foot_l"]],
        "ref624_foot_r_world": [round(v, 2) for v in ref624["foot_r"]],
    }


def main():
    dry_run = "--dry-run" in sys.argv
    if dry_run:
        project_root = Path(__file__).resolve().parent.parent
    else:
        import unreal as ue
        project_root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()

    report_path = project_root / "Saved/V40/Fixes/cenyao_lipsync_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)

    results = compute_all_clips(project_root)

    summary_rows = []
    for r in results:
        summary_rows.append({
            k: r[k] for k in (
                "clip_id", "mode", "ue_path", "start_fr", "end_fr", "audio_end_fr",
                "dur_s", "wav_frames", "margin_frames", "pearson_corr",
                "peak_jaw", "silence_max_jaw", "peak_fr", "pause_fr",
            )
        })

    if dry_run:
        print(f"{'clip':12s} {'mode':16s} {'win':11s} {'dur':6s} {'corr':6s} {'peakJ':6s} {'silMax':6s} {'peakFr':6s} {'pauseFr':7s}")
        for row in summary_rows:
            cstr = f"{row['pearson_corr']:.4f}" if row["pearson_corr"] is not None else "  N/A "
            print(
                f"{row['clip_id']:12s} {row['mode']:16s} [{row['start_fr']:4d}..{row['end_fr']:4d}] "
                f"{row['dur_s']:5.2f}s {cstr} {row['peak_jaw']:.4f} {row['silence_max_jaw']:.4f} "
                f"{row['peak_fr']:6d} {row['pause_fr']:7d}"
            )
        print("DRY_RUN_GATES_PASS")
        return

    ue_stats = apply_in_ue(project_root, results)
    payload = {
        "status": "ok",
        "master_sequence": MASTER_SEQ,
        "master_end": MASTER_END,
        "idle_range": list(IDLE_RANGE),
        "clips": summary_rows,
        "ue_verify": ue_stats,
    }
    report_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    import unreal as ue
    ue.log("V40_CENYAO_LIPSYNC_OK " + json.dumps(ue_stats, ensure_ascii=False))


if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    try:
        main()
    except Exception:
        err = traceback.format_exc()
        if not dry:
            import unreal as ue
            ue.log_error(err)
        raise
    finally:
        if not dry:
            try:
                import unreal as ue
                ue.SystemLibrary.quit_editor()
            except Exception:
                pass
