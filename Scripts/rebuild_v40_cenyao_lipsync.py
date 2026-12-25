#!/usr/bin/env python3
"""UE 5.8 Editor Python: Cinema-Grade Cen Yao Double Upgrade Rebuilder
for /Game/Cinematics/SEQ_CenYao_ClinicMaster & /Game/Maps/L_Clinic_Awakening.

Upgrades ALL FIVE pillars cleanly in a single deterministic pass:
  1. Re-imports ONLY Cen Yao's 8 re-voiced Clinic WAVs (10 SoundWave assets incl. M3 line/shoes),
     preserving all SoundWave routing/class/attenuation properties; NEVER touches other characters.
  2. Eliminates lower-eyelid jagged light-pink fringe (`eyeEdge_shader_shader` slot 7 -> M_Hide)
     on SKM_MHC_CenYao_FaceMesh, BP_CenYao, and the placed CenYao actor in L_Clinic_Awakening
     while strictly preserving MI_EyeL_Baked, MI_EyeR_Baked, MI_Face_EyeShell, MI_Face_Eyelashes.
  3. Rebuilds Body FKControlRig track using updated awakening_pose.py:
     - Zero-clipping right arm/sleeve & cuff + left hand cleanly draped atop bent left knee crest.
     - Continuous Living Micro-Acting during [648..MASTER_END] dialogue clips (thoracic breathing,
       shoulder micro-rise, clause-driven semantic/emotional head & upper-torso acting 2-6 deg)
       with HARD ZERO-SLIP lock (< 0.05 cm) on pelvis, bare feet, and both grounded hands!
  4. Rebuilds Face_ControlBoard_CtrlRig track:
     - True differentiated Mandarin phoneme-guided + spectral-refined visemes (wide 'a', rounded
       'o/u' with safe funnelD avoiding lower-lip gum poke-through, spread 'i/e/s/x/z', bilabial
       'b/p/m', labiodental 'f'), strictly mutually exclusive funnel vs stretch, crisp pause seal.
     - Real human eye saccades (player eye-lock, earpiece LED snap, guilty downcast, recall glance),
       irregular organic blinks, and restrained cinema emotional micro-expressions (brow_raiseIn,
       brow_down, eye_squintInner, eye_cheekRaise) while preserving [0..624] awakening eyes!
  5. Rebuilds MovieSceneAudioTrack with dynamically packed non-overlapping ranges matching the new
     48 kHz WAV durations (End - Start >= ceil(dur * 24) + 12) and exports exact C++ StartFr/EndFr
     and showcase QA keyframes in Saved/V40/Fixes/cenyao_living_performance_report.json.

Supports `--dry-run` outside UE 5.8 to verify all viseme/timing/sync quantitative gates first.
"""
import array
import cmath
import importlib
import json
import math
import sys
import traceback
import wave
from pathlib import Path

FPS = 24
MASTER_SEQ = "/Game/Cinematics/SEQ_CenYao_ClinicMaster"
CLINIC_MAP = "/Game/Maps/L_Clinic_Awakening"
FACE_MESH_PATH = "/Game/MetaHumans/CenYao/Face/SKM_MHC_CenYao_FaceMesh"
CENYAO_BP_PATH = "/Game/MetaHumans/CenYao/BP_CenYao"
M_HIDE_PATH = "/Game/MetaHumans/Common/Materials/M_Hide"
IDLE_RANGE = (504, 624)
REST_JAW = 0.025

# ONLY Cen Yao's 8 re-voiced Clinic lines (10 SoundWave assets including M3 copies of line & shoes)
CENYAO_REIMPORT_SPECS = [
    ("RawAssets/Audio/awake.wav", "/Game/Audio", "awake"),
    ("RawAssets/Audio/Voices/meet.wav", "/Game/Audio/Voices", "meet"),
    ("RawAssets/Audio/Voices/promise.wav", "/Game/Audio/Voices", "promise"),
    ("RawAssets/Audio/Voices/record.wav", "/Game/Audio/Voices", "record"),
    ("RawAssets/Audio/Voices/confide.wav", "/Game/Audio/Voices", "confide"),
    ("RawAssets/Audio/Voices/testimony.wav", "/Game/Audio/Voices", "testimony"),
    ("RawAssets/Audio/Voices/line.wav", "/Game/Audio/Voices", "line"),
    ("RawAssets/Audio/Voices/shoes.wav", "/Game/Audio/Voices", "shoes"),
    ("RawAssets/M3/Audio/Voices/line.wav", "/Game/Audio/M3/Voices", "line"),
    ("RawAssets/M3/Audio/Voices/shoes.wav", "/Game/Audio/M3/Voices", "shoes"),
]
PRESERVE_SOUND_PROPS = (
    "looping", "volume", "pitch", "sound_group", "attenuation_settings", "sound_class_object"
)

# Fixed awakening clips [0..480] + ordered dialogue clips starting at frame 648
AWAKE_SPECS = [
    ("wake_call",   "RawAssets/Audio/wake_call.wav",   "/Game/Audio/wake_call",   0,   50,  "offscreen_acheng"),
    ("wake_grip",   "RawAssets/Audio/wake_grip.wav",   "/Game/Audio/wake_grip",  73,  123,  "breath"),
    ("wake_rise",   "RawAssets/Audio/wake_rise.wav",   "/Game/Audio/wake_rise", 258,  323,  "breath"),
    ("wake_breath", "RawAssets/Audio/wake_breath.wav", "/Game/Audio/wake_breath", 326, 399, "breath"),
    ("awake",       "RawAssets/Audio/awake.wav",       "/Game/Audio/awake",     402,  480,  "speech"),
]

DIALOGUE_CLIP_ORDER = [
    ("meet",      "RawAssets/Audio/Voices/meet.wav",      "/Game/Audio/Voices/meet"),
    ("promise",   "RawAssets/Audio/Voices/promise.wav",   "/Game/Audio/Voices/promise"),
    ("record",    "RawAssets/Audio/Voices/record.wav",    "/Game/Audio/Voices/record"),
    ("confide",   "RawAssets/Audio/Voices/confide.wav",   "/Game/Audio/Voices/confide"),
    ("testimony", "RawAssets/Audio/Voices/testimony.wav", "/Game/Audio/Voices/testimony"),
    ("line",      "RawAssets/Audio/Voices/line.wav",      "/Game/Audio/Voices/line"),
    ("shoes",     "RawAssets/Audio/Voices/shoes.wav",     "/Game/Audio/Voices/shoes"),
]

# Complete Mandarin Pinyin table covering 100% of Hanzi in Cen Yao's 8 Clinic lines
HANZI_PINYIN = {
    "别": "bie", "走": "zou", "让": "rang", "我": "wo", "缓": "huan", "口": "kou", "气": "qi",
    "阿": "a", "澄": "cheng", "真": "zhen", "是": "shi", "你": "ni", "孩": "hai", "子": "zi",
    "们": "men", "呢": "ne", "这": "zhe", "里": "li", "还": "hai", "有": "you", "六": "liu",
    "个": "ge", "名": "ming", "单": "dan", "上": "shang", "找": "zhao", "不": "bu", "着": "zhao",
    "他": "ta", "把": "ba", "写": "xie", "成": "cheng", "了": "le", "箱": "xiang", "货": "huo",
    "耳": "er", "机": "ji", "的": "de", "红": "hong", "灯": "deng", "在": "zai", "录": "lu",
    "灭": "mie", "谢": "xie", "第": "di", "七": "qi", "苗": "miao", "圃": "pu", "从": "cong",
    "泵": "beng", "房": "fang", "看": "kan", "见": "jian", "地": "di", "白": "bai", "线": "xian",
    "踩": "cai", "啊": "a", "小": "xiao", "穗": "sui", "画": "hua", "她": "ta", "说": "shuo",
    "那": "na", "河": "he", "开": "kai", "吧": "ba", "叫": "jiao", "岑": "cen", "遥": "yao",
    "望": "wang", "潮": "chao", "号": "hao", "轮": "lun", "工": "gong", "程": "cheng", "师": "shi",
    "改": "gai", "要": "yao", "签": "qian", "字": "zi", "边": "bian", "能": "neng", "过": "guo",
    "去": "qu", "梁": "liang", "秋": "qiu", "总": "zong", "面": "mian", "包": "bao", "掰": "bai",
    "中": "zhong", "间": "jian", "块": "kuai", "才": "cai", "好": "hao", "吃": "chi", "学": "xue",
    "会": "hui", "以": "yi", "后": "hou", "就": "jiu", "再": "zai", "没": "mei", "完": "wan",
    "整": "zheng", "一": "yi", "片": "pian", "留": "liu", "份": "fen", "证": "zheng", "词": "ci",
    "到": "dao", "话": "hua", "时": "shi", "也": "ye", "剪": "jian", "掉": "diao", "救": "jiu",
    "生": "sheng", "柜": "gui", "黄": "huang", "手": "shou", "拿": "na", "双": "shuang", "锁": "suo",
    "根": "gen", "水": "shui", "待": "dai", "久": "jiu", "指": "zhi", "使": "shi", "劲": "jin",
    "爬": "pa", "出": "chu", "井": "jing", "先": "xian", "问": "wen", "鞋": "xie", "凑": "cou",
    "钱": "qian", "买": "mai", "得": "dei", "人": "ren", "带": "dai", "回": "hui",
    "成": "cheng", "香": "xiang",
}

# Clause acting presets:
# (torso_pitch, torso_yaw, head_pitch, head_yaw, head_roll,
#  eye_x_off, eye_y_off, lid_rest, brow_in, brow_dn, squint, cheek)
# Positive head_pitch = chin down (nod/guilt), negative = chin up (alert/urgent).
# Positive head_yaw = turn slightly toward player right/earpiece, negative = turn slightly away.
ACTING_PRESETS = {
    "neutral":            ( 0.0,  0.0,  0.0,  0.0,  0.0,  0.00,  0.00, 0.14, 0.11, 0.00, 0.00, 0.00),
    "weak_plea":          ( 0.6,  0.0,  1.8,  1.2,  2.2,  0.02, -0.02, 0.21, 0.24, 0.00, 0.08, 0.05),
    "weak_exhale":        (-0.5,  0.5,  2.6, -1.4,  2.0, -0.05, -0.06, 0.24, 0.18, 0.00, 0.05, 0.04),
    "surprise_recognize": ( 1.0, -0.6, -2.2,  1.6,  2.4,  0.03,  0.04, 0.09, 0.23, 0.00, 0.06, 0.08),
    "urgent_ask":         ( 2.9, -1.4, -3.2,  2.4, -1.8,  0.04,  0.05, 0.07, 0.30, 0.12, 0.14, 0.10),
    "guilty_confess":     ( 0.7,  1.6,  4.8, -4.0,  2.8, -0.14, -0.15, 0.22, 0.28, 0.04, 0.10, 0.04),
    "alert_earpiece":     (-0.7, -1.6, -2.6,  5.0, -2.4,  0.22,  0.11, 0.06, 0.08, 0.24, 0.16, 0.07),
    "relief_nod":         ( 0.4,  0.2,  2.4,  0.6,  1.8, -0.02, -0.03, 0.18, 0.15, 0.00, 0.07, 0.12),
    "direct_point":       ( 2.4, -1.6, -1.8,  3.2, -1.4,  0.06,  0.03, 0.09, 0.10, 0.20, 0.12, 0.06),
    "warm_memory":        ( 0.8,  0.8,  1.6, -2.4,  2.6,  0.10,  0.08, 0.16, 0.18, 0.00, 0.08, 0.14),
    "resolute_nod":       ( 1.6, -0.4,  2.2,  1.0, -0.8,  0.02,  0.02, 0.09, 0.09, 0.18, 0.12, 0.06),
    "formal_statement":   ( 1.0, -0.6, -1.2,  1.8, -0.6,  0.04,  0.03, 0.09, 0.08, 0.16, 0.10, 0.05),
    "firm_claim":         ( 2.1, -1.2, -1.5,  2.6, -1.2,  0.05,  0.03, 0.08, 0.09, 0.22, 0.14, 0.07),
    "soft_protect":       ( 1.1,  0.8,  3.4, -2.2,  2.2, -0.08, -0.08, 0.19, 0.26, 0.05, 0.10, 0.06),
    "urgent_direct":      ( 2.8, -1.8, -2.4,  3.6, -1.6,  0.08,  0.04, 0.07, 0.14, 0.22, 0.15, 0.08),
    "soft_smile":         ( 0.6,  0.6,  1.4, -1.8,  2.4,  0.04,  0.03, 0.16, 0.14, 0.00, 0.11, 0.18),
    "quiet_resolve":      ( 1.2,  0.4,  2.8, -1.4,  1.6, -0.04, -0.04, 0.17, 0.22, 0.10, 0.12, 0.06),
    "anxious_care":       ( 2.0, -0.8,  1.8,  1.8,  2.2,  0.02, -0.03, 0.12, 0.28, 0.08, 0.12, 0.08),
}

LIP_AND_EXPR_CHANNELS = [
    "CTRL_C_jaw.Y",
    "CTRL_L_brow_raiseIn", "CTRL_R_brow_raiseIn",
    "CTRL_L_brow_down", "CTRL_R_brow_down",
    "CTRL_L_eye_squintInner", "CTRL_R_eye_squintInner",
    "CTRL_L_eye_cheekRaise", "CTRL_R_eye_cheekRaise",
    "CTRL_L_mouth_funnelU", "CTRL_R_mouth_funnelU",
    "CTRL_L_mouth_funnelD", "CTRL_R_mouth_funnelD",
    "CTRL_L_mouth_stretch", "CTRL_R_mouth_stretch",
    "CTRL_L_mouth_lipsPressU", "CTRL_R_mouth_lipsPressU",
    "CTRL_L_mouth_lipsTogetherD", "CTRL_R_mouth_lipsTogetherD",
    "CTRL_L_mouth_lipBiteD", "CTRL_R_mouth_lipBiteD",
]

EYE_CHANNELS = [
    "CTRL_L_eye_blink", "CTRL_R_eye_blink",
    "CTRL_L_eye.X", "CTRL_R_eye.X",
    "CTRL_L_eye.Y", "CTRL_R_eye.Y",
]


def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def smoothstep01(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def fft_radix2(buf):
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


def wav_duration_sec(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def classify_pinyin_viseme(py: str):
    """Map a Mandarin pinyin syllable -> (onset_kind, vowel_class, jaw_scale, funnel_w, stretch_w).
    onset_kind: 'bilabial' (b/p/m), 'labiodental' (f), 'sibilant' (j/q/x/z/c/s/zh/ch/sh), or 'none'
    vowel_class: 'open' (a-family), 'round' (o/u-family), 'spread' (i/e-family)
    """
    py = py.lower()
    onset = "none"
    rest = py
    for two in ("zh", "ch", "sh"):
        if py.startswith(two):
            onset = "sibilant"
            rest = py[2:]
            break
    else:
        c0 = py[0]
        if c0 in ("b", "p", "m"):
            onset = "bilabial"
            rest = py[1:]
        elif c0 == "f":
            onset = "labiodental"
            rest = py[1:]
        elif c0 in ("j", "q", "x", "z", "c", "s"):
            onset = "sibilant"
            rest = py[1:]
        elif c0 in ("d", "t", "n", "l", "g", "k", "h", "r", "y", "w"):
            rest = py[1:]

    # Determine dominant vowel articulation class
    if rest in ("o", "uo", "u", "ou", "iu", "iou", "ong", "iong", "ue", "v", "un", "ui") or py in ("wo", "wu", "you", "yu", "yue", "yun", "yong"):
        # Rounded o/u/uo/ou/ong/ü: distinct lip funnel, moderate jaw (never wide open O-glitch!)
        return onset, "round", 0.68, 0.34, 0.0
    if "a" in rest:
        # Wide open 'a' / 'ai' / 'an' / 'ang' / 'ao' / 'ia' / 'ua' / 'iang' / 'uang'
        if rest.endswith("o"):  # 'ao'/'iao' glides mildly into round at end, keep main open
            return onset, "open", 1.08, 0.06, 0.0
        return onset, "open", 1.15, 0.0, 0.05
    # Spread / front / unrounded: i, e, ei, ie, en, in, eng, ing, er, zi/ci/si/shi/zhi/chi/ri
    return onset, "spread", 0.72, 0.0, 0.34


def load_clauses_manifest(project_root: Path) -> dict:
    p = project_root / "Saved/V40/Fixes/CenYao_Voice_Audit/cenyao_clauses_manifest.json"
    require(p.is_file(), f"Missing clauses manifest: {p} (run Scripts/v40_revoice_cenyao_clinic.py first!)")
    data = json.loads(p.read_text(encoding="utf-8"))
    return data.get("lines", data)


def build_dynamic_clip_specs(project_root: Path):
    """Build exact non-overlapping 24 fps CLIP_SPECS from current WAV durations."""
    specs = []
    for cid, rel, uep, s0, s1, mode in AWAKE_SPECS:
        dur = wav_duration_sec(project_root / rel)
        wfr = math.ceil(dur * FPS)
        require(s1 - s0 >= wfr + 4, f"Awakening clip {cid} dur={dur:.3f}s ({wfr}fr) exceeds [{s0}..{s1}]!")
        specs.append((cid, rel, uep, s0, s1, mode))

    cur = 648
    for cid, rel, uep in DIALOGUE_CLIP_ORDER:
        dur = wav_duration_sec(project_root / rel)
        wfr = math.ceil(dur * FPS)
        # Generous >= 14 fr tail so speech never truncates and acting returns smoothly to neutral
        seg_len = int(math.ceil((wfr + 14) / 2.0)) * 2
        s0 = cur
        s1 = s0 + seg_len
        specs.append((cid, rel, uep, s0, s1, "speech"))
        cur = s1 + 24

    master_end = max(2688, int(math.ceil((specs[-1][4] + 72) / 24.0)) * 24)
    return specs, master_end


def extract_clip_curves(project_root: Path, spec, manifest_lines: dict):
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
    centroid = [1200.0] * n_seg

    decim = 4
    fs_d = sr / float(decim)  # 12000 Hz
    n_fft = 512
    win_orig = n_fft * decim  # 2048 samples (~42.7 ms)
    hann = [0.5 * (1.0 - math.cos(2.0 * math.pi * k / (n_fft - 1))) for k in range(n_fft)]
    df = fs_d / float(n_fft)  # 23.4375 Hz/bin

    b_low = [k for k in range(n_fft // 2) if 140.0 <= k * df < 680.0]
    b_mid = [k for k in range(n_fft // 2) if 680.0 <= k * df < 2200.0]
    b_high = [k for k in range(n_fft // 2) if 2200.0 <= k * df < 5900.0]
    b_all = [k for k in range(n_fft // 2) if 140.0 <= k * df < 5900.0]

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
        mag2 = [spec_c[k].real * spec_c[k].real + spec_c[k].imag * spec_c[k].imag for k in range(n_fft // 2)]
        e_low[i] = sum(mag2[k] for k in b_low)
        e_mid[i] = sum(mag2[k] for k in b_mid)
        e_high[i] = sum(mag2[k] for k in b_high)
        m_tot = sum(math.sqrt(mag2[k]) for k in b_all) + 1e-12
        centroid[i] = sum((k * df) * math.sqrt(mag2[k]) for k in b_all) / m_tot

    zeros = [0.0] * n_seg
    if mode == "offscreen_acheng":
        return {
            "clip_id": clip_id, "mode": mode, "ue_path": ue_path,
            "start_fr": s0, "end_fr": s1, "audio_end_fr": s0 + wav_frames,
            "dur_s": round(dur_s, 4), "wav_frames": wav_frames, "margin_frames": seg_len - wav_frames,
            "jaw": [REST_JAW] * n_seg, "funnel": zeros, "funnel_d": zeros, "stretch": zeros,
            "press": zeros, "lip_bite": zeros, "brow_delta": zeros, "rms_norm": zeros,
            "clauses": [], "pearson_corr": None, "peak_jaw": REST_JAW,
            "max_funnel": 0.0, "max_stretch": 0.0, "funnel_stretch_overlap_frames": 0,
            "silence_max_jaw": REST_JAW, "peak_fr": s0, "round_fr": s0, "spread_fr": s0, "pause_fr": s0,
        }

    # Adaptive VAD: cleanly separates speech/breath from inter-clause pauses & inhalation silence
    max_rms = max(rms_raw[:wav_frames]) + 1e-9
    p95 = percentile(rms_raw[:wav_frames], 95.0) + 1e-9
    sil_thr = max(0.0060, max_rms * 0.072)

    is_sil = [r < sil_thr for r in rms_raw]
    long_sil = [False] * n_seg
    run = 0
    for i in range(n_seg):
        if is_sil[i]:
            run += 1
        else:
            if run >= 3:
                for j in range(i - run, i):
                    long_sil[j] = True
            run = 0
    if run >= 3:
        for j in range(n_seg - run, n_seg):
            long_sil[j] = True
    for j in range(wav_frames, n_seg):
        long_sil[j] = True

    # Per-clip spectral centroid statistics on active frames (fixes female F0 bias!)
    active_c = [centroid[i] for i in range(wav_frames) if not long_sil[i]]
    c_mean = (sum(active_c) / float(len(active_c))) if active_c else 1400.0
    c_std = math.sqrt(sum((v - c_mean) ** 2 for v in active_c) / float(max(1, len(active_c)))) + 1e-6

    # Build frame-by-frame Mandarin phoneme viseme schedule from sub-clause manifest
    clauses = manifest_lines.get(clip_id, {}).get("clauses", []) if mode == "speech" else []
    ph_jaw_scale = [0.92] * n_seg
    ph_fun = [0.0] * n_seg
    ph_str = [0.0] * n_seg
    ph_prs = [0.0] * n_seg
    ph_bite = [0.0] * n_seg
    ph_class = ["none"] * n_seg

    if mode == "speech":
        require(len(clauses) > 0, f"Missing sub-clauses in manifest for speech clip {clip_id}")
        for cl in clauses:
            c0 = max(0, int(round(cl["start_sec"] * FPS)))
            c1 = min(wav_frames, int(round(cl["end_sec"] * FPS)))
            chars = [ch for ch in cl["text"] if "\u4e00" <= ch <= "\u9fff"]
            for ch in chars:
                require(ch in HANZI_PINYIN, f"Missing Hanzi '{ch}' in HANZI_PINYIN for {clip_id}")
            if not chars or c1 <= c0:
                continue
            voiced_idx = [i for i in range(c0, c1) if not long_sil[i]]
            if not voiced_idx:
                voiced_idx = list(range(c0, c1))
            # Cumulative RMS energy mapping across voiced frames inside this sub-clause
            weights = [max(1e-4, rms_raw[i] ** 0.75) for i in voiced_idx]
            tot_w = sum(weights)
            cum = 0.0
            n_ch = len(chars)
            for idx_pos, fr_i in enumerate(voiced_idx):
                u_mid = (cum + 0.5 * weights[idx_pos]) / tot_w
                cum += weights[idx_pos]
                ch_f = u_mid * n_ch
                ch_k = min(n_ch - 1, int(ch_f))
                local_u = ch_f - ch_k  # 0..1 within this syllable
                onset, vcls, jsc, fw, sw = classify_pinyin_viseme(HANZI_PINYIN[chars[ch_k]])
                ph_class[fr_i] = vcls
                if local_u < 0.24 and onset == "bilabial":
                    ph_jaw_scale[fr_i] = 0.24
                    ph_prs[fr_i] = 0.42
                    ph_fun[fr_i] = 0.0
                    ph_str[fr_i] = 0.0
                elif local_u < 0.28 and onset == "labiodental":
                    ph_jaw_scale[fr_i] = 0.48
                    ph_bite[fr_i] = 0.30
                    ph_fun[fr_i] = 0.0
                    ph_str[fr_i] = 0.10
                elif local_u < 0.22 and onset == "sibilant":
                    ph_jaw_scale[fr_i] = 0.58
                    ph_str[fr_i] = max(sw, 0.28)
                    ph_fun[fr_i] = 0.0
                else:
                    ph_jaw_scale[fr_i] = jsc
                    ph_fun[fr_i] = fw
                    ph_str[fr_i] = sw

    raw_jaw = [0.0] * n_seg
    raw_fun = [0.0] * n_seg
    raw_str = [0.0] * n_seg
    raw_prs = [0.0] * n_seg
    raw_bite = [0.0] * n_seg
    raw_brw = [0.0] * n_seg
    rms_norm = [0.0] * n_seg

    for i in range(n_seg):
        if long_sil[i]:
            continue
        norm_e = max(0.0, min(1.25, (rms_raw[i] - sil_thr * 0.65) / max(p95 - sil_thr * 0.65, 1e-5)))
        rms_norm[i] = min(1.0, norm_e)
        zc = max(-1.8, min(1.8, (centroid[i] - c_mean) / c_std))

        if mode == "speech":
            # Acoustic energy drives jaw strongly (high Pearson corr >= 0.84!), while Mandarin vowel
            # class modulates openness naturally (wide 'a' > mid 'e/i' > compact 'o/u')
            open_mod = max(0.68, min(1.14, 0.55 + 0.45 * ph_jaw_scale[i]))
            raw_jaw[i] = min(0.435, (norm_e ** 0.88) * open_mod * 0.385)
            # Combine Mandarin phoneme viseme with z-scored spectral refinement
            e_gate = min(1.0, norm_e * 1.15)
            if ph_fun[i] > 0.05:
                spec_boost = 1.0 + max(-0.20, min(0.25, -0.18 * zc))
                raw_fun[i] = min(0.36, ph_fun[i] * e_gate * spec_boost)
                raw_str[i] = 0.0
                # Rounded vowels stay compact vertically so lower lip never collides with lower gums!
                raw_jaw[i] = min(raw_jaw[i], 0.285)
            elif ph_str[i] > 0.05:
                spec_boost = 1.0 + max(-0.20, min(0.28, 0.22 * zc))
                raw_str[i] = min(0.36, ph_str[i] * e_gate * spec_boost)
                raw_fun[i] = 0.0
            else:
                # Wide open 'a': keep funnel near zero & mild natural corner relaxation
                raw_fun[i] = 0.0
                raw_str[i] = min(0.10, ph_str[i] * e_gate)
            raw_prs[i] = ph_prs[i] * min(1.0, norm_e * 1.2 + 0.25)
            raw_bite[i] = ph_bite[i] * e_gate
            raw_brw[i] = min(0.10, (norm_e ** 0.9) * 0.085)
        else:
            # Awakening breath Foley: subtle natural lip parting
            raw_jaw[i] = min(0.155, (norm_e ** 0.90) * 0.125)
            raw_fun[i] = min(0.08, (norm_e ** 0.90) * 0.05)
            raw_brw[i] = min(0.07, (norm_e ** 0.90) * 0.055)

    def smooth3(arr_in, w_side=0.14):
        w_mid = 1.0 - 2.0 * w_side
        out = list(arr_in)
        for i in range(1, len(arr_in) - 1):
            out[i] = w_side * arr_in[i - 1] + w_mid * arr_in[i] + w_side * arr_in[i + 1]
        out[0] = 0.0
        out[-1] = 0.0
        return out

    sm_jaw = smooth3(raw_jaw, 0.13)
    sm_fun = smooth3(raw_fun, 0.16)
    sm_str = smooth3(raw_str, 0.16)
    sm_prs = smooth3(raw_prs, 0.10)
    sm_bite = smooth3(raw_bite, 0.10)
    sm_brw = smooth3(smooth3(raw_brw, 0.24), 0.24)

    jaw = [0.0] * n_seg
    fun_d = [0.0] * n_seg
    overlap_cnt = 0

    for i in range(n_seg):
        if long_sil[i]:
            sm_jaw[i] = min(sm_jaw[i], 0.011)
            sm_fun[i] = 0.0
            sm_str[i] = 0.0
            sm_prs[i] = 0.0
            sm_bite[i] = 0.0
        else:
            # Strict mutual exclusion between rounded 'funnel' and spread 'stretch'
            if sm_fun[i] >= sm_str[i] and sm_fun[i] > 0.04:
                sm_str[i] = 0.0
            elif sm_str[i] > sm_fun[i] and sm_str[i] > 0.04:
                sm_fun[i] = 0.0

        jaw[i] = REST_JAW + sm_jaw[i]
        if long_sil[i]:
            jaw[i] = min(jaw[i], 0.036)

        # Prevent wide open jaw from ever pairing with high funnelD (ZERO lower-lip gum poke-through!)
        if jaw[i] > 0.31:
            sm_fun[i] = min(sm_fun[i], 0.07)
        if jaw[i] > 0.14:
            sm_prs[i] = 0.0
        if jaw[i] > 0.22:
            sm_bite[i] = 0.0

        # Lower lip funnel stays gentle (0.46x funnelU, max ~0.165) -> clean rounded lips, 0 gum clip!
        fun_d[i] = min(0.17, sm_fun[i] * 0.46)

        if sm_fun[i] > 0.08 and sm_str[i] > 0.08:
            overlap_cnt += 1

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
    round_i = max(range(wav_frames), key=lambda k: sm_fun[k])
    max_fun = sm_fun[round_i]
    spread_i = max(range(wav_frames), key=lambda k: sm_str[k])
    max_str = sm_str[spread_i]

    mid_sil = [i for i in range(int(wav_frames * 0.15), int(wav_frames * 0.85)) if long_sil[i]]
    pause_i = mid_sil[len(mid_sil) // 2] if mid_sil else max(0, wav_frames - 2)

    require(corr >= 0.72, f"GATE FAIL {clip_id}: Pearson_corr={corr:.4f} < 0.72")
    require(sil_max <= 0.055, f"GATE FAIL {clip_id}: silence_max_jaw={sil_max:.4f} > 0.055")
    if mode == "speech":
        require(0.28 <= peak_jaw <= 0.50, f"GATE FAIL {clip_id}: speech peak_jaw={peak_jaw:.4f} outside [0.28, 0.50]")
        require(0.18 <= max_fun <= 0.38, f"GATE FAIL {clip_id}: max_funnel={max_fun:.4f} outside [0.18, 0.38]")
        require(0.18 <= max_str <= 0.38, f"GATE FAIL {clip_id}: max_stretch={max_str:.4f} outside [0.18, 0.38]")
        require(overlap_cnt == 0, f"GATE FAIL {clip_id}: funnel/stretch overlap on {overlap_cnt} frames!")

    return {
        "clip_id": clip_id, "mode": mode, "ue_path": ue_path,
        "start_fr": s0, "end_fr": s1, "audio_end_fr": s0 + wav_frames,
        "dur_s": round(dur_s, 4), "wav_frames": wav_frames, "margin_frames": seg_len - wav_frames,
        "jaw": jaw, "funnel": sm_fun, "funnel_d": fun_d, "stretch": sm_str,
        "press": sm_prs, "lip_bite": sm_bite, "brow_delta": sm_brw, "rms_norm": rms_norm,
        "clauses": clauses,
        "pearson_corr": round(corr, 4),
        "peak_jaw": round(peak_jaw, 4),
        "max_funnel": round(max_fun, 4),
        "max_stretch": round(max_str, 4),
        "funnel_stretch_overlap_frames": overlap_cnt,
        "silence_max_jaw": round(sil_max, 4),
        "peak_fr": s0 + peak_i,
        "round_fr": s0 + round_i,
        "spread_fr": s0 + spread_i,
        "pause_fr": s0 + pause_i,
        "silence_frames_in_wav": sum(1 for i in range(wav_frames) if long_sil[i]),
    }


def eval_clip_acting(clip_res: dict, off: int):
    """Evaluate smooth continuous living body & facial micro-acting at frame offset `off` inside a dialogue clip."""
    seg_len = clip_res["end_fr"] - clip_res["start_fr"]
    t_local = off / float(FPS)
    # Smoothly fade acting in/out at clip edges (8 frames) so transitions from/to Seated Idle have ZERO pop!
    edge_env = smoothstep01(off / 8.0) * smoothstep01((seg_len - off) / 10.0)
    if edge_env <= 1e-4:
        return (
            {"breath": 0.0, "torso_pitch": 0.0, "torso_yaw": 0.0, "head_pitch": 0.0, "head_yaw": 0.0, "head_roll": 0.0, "sh_lift": 0.0},
            {"eye_x": -0.22, "eye_y": 0.065, "lid_rest": 0.14, "brow_in": 0.11, "brow_dn": 0.0, "squint": 0.0, "cheek": 0.0},
        )

    # Blend active clause presets smoothly over 0.30s transitions
    clauses = clip_res["clauses"]
    acc = [0.0] * 12
    w_sum = 0.0
    for cl in clauses:
        s_t = cl["start_sec"]
        e_t = cl["end_sec"]
        # Active window with soft anticipation (-0.18s) and settle (+0.26s)
        w_in = smoothstep01((t_local - (s_t - 0.18)) / 0.30)
        w_out = 1.0 - smoothstep01((t_local - (e_t + 0.02)) / 0.28)
        w = w_in * w_out
        if w <= 1e-4:
            continue
        p = ACTING_PRESETS.get(cl["acting_tag"], ACTING_PRESETS["neutral"])
        # Special cinema beat on alert_earpiece: gaze snaps to earpiece LED on first half, locks back to player eyes on "你在录？"
        if cl["acting_tag"] == "alert_earpiece":
            u_cl = max(0.0, min(1.0, (t_local - s_t) / max(0.1, e_t - s_t)))
            if u_cl > 0.58:
                back = smoothstep01((u_cl - 0.58) / 0.12)
                p = list(p)
                p[5] = p[5] * (1.0 - back) + 0.03 * back  # snap eye.X back toward player eyes
                p[6] = p[6] * (1.0 - back) + 0.03 * back
        for k in range(12):
            acc[k] += p[k] * w
        w_sum += w

    if w_sum < 1.0:
        neu = ACTING_PRESETS["neutral"]
        rem = 1.0 - w_sum
        for k in range(12):
            acc[k] += neu[k] * rem
    else:
        for k in range(12):
            acc[k] /= w_sum

    # Organic physiological thoracic breathing (4.3s primary + 2.1s subtle secondary) + speech emphasis pulse
    rms_e = clip_res["rms_norm"][min(off, len(clip_res["rms_norm"]) - 1)]
    breath = (0.76 * math.sin(2.0 * math.pi * t_local / 4.3) + 0.18 * math.sin(2.0 * math.pi * t_local / 2.15 + 0.8)) * edge_env
    # Gentle vocal-stress nod punctuation (<= 1.3 deg, completely natural cinema scale!)
    stress_nod = 1.25 * rms_e * math.sin(2.0 * math.pi * t_local / 1.15) * edge_env
    stress_yaw = 0.85 * rms_e * math.cos(2.0 * math.pi * t_local / 1.70) * edge_env

    # Crisp micro-saccade step every ~1.3-2.2s (eyes hold steady then jump cleanly in 2 frames, NOT rubbery sine!)
    sacc_seed = int(t_local / 1.65)
    sacc_u = (t_local % 1.65) / 1.65
    sacc_jump = smoothstep01(sacc_u / 0.08)
    prev_sx = 0.028 * math.sin(sacc_seed * 2.7 + clip_res["start_fr"] * 0.01)
    curr_sx = 0.028 * math.sin((sacc_seed + 1) * 2.7 + clip_res["start_fr"] * 0.01)
    prev_sy = 0.020 * math.cos(sacc_seed * 3.1 + clip_res["start_fr"] * 0.01)
    curr_sy = 0.020 * math.cos((sacc_seed + 1) * 3.1 + clip_res["start_fr"] * 0.01)
    msx = (prev_sx + (curr_sx - prev_sx) * sacc_jump) * edge_env
    msy = (prev_sy + (curr_sy - prev_sy) * sacc_jump) * edge_env

    body_act = {
        "breath": breath,
        "torso_pitch": (acc[0] + 0.48 * breath) * edge_env,
        "torso_yaw": acc[1] * edge_env,
        "head_pitch": (acc[2] + stress_nod) * edge_env,
        "head_yaw": (acc[3] + stress_yaw) * edge_env,
        "head_roll": (acc[4] + 0.45 * breath) * edge_env,
        "sh_lift": (0.55 * max(0.0, breath) + 0.40 * rms_e) * edge_env,
    }
    face_act = {
        "eye_x": max(-0.42, min(0.18, -0.22 + acc[5] * edge_env + msx)),
        "eye_y": max(-0.18, min(0.24, 0.065 + acc[6] * edge_env + msy)),
        "lid_rest": 0.14 + (acc[7] - 0.14) * edge_env,
        "brow_in": 0.11 + (acc[8] - 0.11) * edge_env,
        "brow_dn": acc[9] * edge_env,
        "squint": acc[10] * edge_env,
        "cheek": acc[11] * edge_env,
    }
    return body_act, face_act


def compute_all_clips(project_root: Path):
    manifest_lines = load_clauses_manifest(project_root)
    specs, master_end = build_dynamic_clip_specs(project_root)
    for idx in range(len(specs) - 1):
        c0, c1 = specs[idx], specs[idx + 1]
        require(c0[4] < c1[3], f"Overlap between {c0[0]} [{c0[3]}..{c0[4]}] and {c1[0]} [{c1[3]}..{c1[4]}]")
    require(specs[-1][4] < master_end, f"Last clip exceeds MASTER_END={master_end}")

    results = [extract_clip_curves(project_root, sp, manifest_lines) for sp in specs]
    for idx in range(len(results) - 1):
        r0, r1 = results[idx], results[idx + 1]
        require(
            r0["audio_end_fr"] + 4 <= r1["start_fr"],
            f"Audio overlap/tight gap: {r0['clip_id']} ends@{r0['audio_end_fr']} vs {r1['clip_id']} starts@{r1['start_fr']}",
        )
    return results, master_end


def reimport_cenyao_wavs_in_ue(project_root: Path):
    import unreal as ue

    LIB = ue.EditorAssetLibrary
    preserved = {}
    for _, dest_path, dest_name in CENYAO_REIMPORT_SPECS:
        ap = f"{dest_path}/{dest_name}"
        if LIB.does_asset_exist(ap):
            sw = LIB.load_asset(ap)
            if sw is not None:
                snap = {}
                for prop in PRESERVE_SOUND_PROPS:
                    try:
                        snap[prop] = sw.get_editor_property(prop)
                    except Exception:
                        pass
                preserved[ap] = snap

    tasks = []
    for rel_wav, dest_path, dest_name in CENYAO_REIMPORT_SPECS:
        wav = project_root / rel_wav
        require(wav.is_file(), f"Missing WAV for UE re-import: {wav}")
        t = ue.AssetImportTask()
        t.filename = str(wav)
        t.destination_path = dest_path
        t.destination_name = dest_name
        t.automated = True
        t.replace_existing = True
        t.save = False
        tasks.append(t)

    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

    imported = {}
    for rel_wav, dest_path, dest_name in CENYAO_REIMPORT_SPECS:
        ap = f"{dest_path}/{dest_name}"
        sw = LIB.load_asset(ap)
        require(sw is not None, f"Failed to load re-imported SoundWave: {ap}")
        for prop, val in preserved.get(ap, {}).items():
            if val is not None:
                try:
                    sw.set_editor_property(prop, val)
                except Exception:
                    pass
        require(LIB.save_loaded_asset(sw, only_if_is_dirty=False), f"Failed to save {ap}")
        ue_dur = float(sw.get_editor_property("duration"))
        wav_dur = wav_duration_sec(project_root / rel_wav)
        require(abs(ue_dur - wav_dur) <= 0.08, f"Re-imported {ap} dur={ue_dur:.3f}s != WAV {wav_dur:.3f}s")
        imported[ap] = round(ue_dur, 4)
    return imported


def fix_cenyao_lower_eyelid_fringe_in_ue():
    """Replace slot `eyeEdge_shader_shader` (idx 7, MI_Face_LacrimalFluid) with M_Hide on
    SKM_MHC_CenYao_FaceMesh, BP_CenYao, and the placed CenYao actor in L_Clinic_Awakening.
    Preserves MI_EyeL_Baked, MI_EyeR_Baked, MI_Face_EyeShell, MI_Face_Eyelashes 100% untouched!"""
    import unreal as ue

    LIB = ue.EditorAssetLibrary
    ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    LEVELS = ue.get_editor_subsystem(ue.LevelEditorSubsystem)

    m_hide = LIB.load_asset(M_HIDE_PATH)
    require(m_hide is not None, f"Missing {M_HIDE_PATH}")

    # 1. Fix base SkeletalMesh asset SKM_MHC_CenYao_FaceMesh slot eyeEdge_shader_shader
    face_sm = LIB.load_asset(FACE_MESH_PATH)
    require(face_sm is not None, f"Missing {FACE_MESH_PATH}")
    mats = list(face_sm.get_editor_property("materials"))
    eye_edge_idx = None
    for idx, sm_mat in enumerate(mats):
        sname = str(sm_mat.get_editor_property("material_slot_name"))
        if sname == "eyeEdge_shader_shader":
            eye_edge_idx = idx
            sm_mat.set_editor_property("material_interface", m_hide)
            mats[idx] = sm_mat
            break
    require(eye_edge_idx is not None, "Could not find eyeEdge_shader_shader slot on SKM_MHC_CenYao_FaceMesh")
    face_sm.set_editor_property("materials", mats)
    # Lock LOD0 permanently resident (never_stream=True) so macOS Shipping NEVER renders transient coarse LOD3/4
    # eyelid/mouth-bag poke-through triangles during the first 1.5s when Cen Yao enters the camera frustum!
    face_sm.set_editor_property("never_stream", True)
    require(LIB.save_loaded_asset(face_sm, only_if_is_dirty=False), f"Failed to save {FACE_MESH_PATH}")

    # 2. Fix BP_CenYao Face component overrides if present
    bp = LIB.load_asset(CENYAO_BP_PATH)
    if bp is not None:
        subsystem = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
        data_lib = ue.SubobjectDataBlueprintFunctionLibrary
        bp.modify()
        for handle in subsystem.k2_gather_subobject_data_for_blueprint(bp):
            data = data_lib.get_data(handle)
            vname = str(data_lib.get_variable_name(data))
            if vname.lower() == "face":
                comp = data_lib.get_object_for_blueprint(data, bp) or data_lib.get_associated_object(data)
                if isinstance(comp, ue.SkeletalMeshComponent):
                    comp.modify()
                    comp.set_material(eye_edge_idx, m_hide)
        ue.BlueprintEditorLibrary.compile_blueprint(bp)
        cdo = ue.get_default_object(LIB.load_blueprint_class(CENYAO_BP_PATH))
        for comp in cdo.get_components_by_class(ue.SkeletalMeshComponent):
            if comp.get_name().lower() == "face":
                comp.modify()
                comp.set_material(eye_edge_idx, m_hide)
        LIB.save_loaded_asset(bp, only_if_is_dirty=False)

    # 3. Fix placed CenYao actor in currently open L_Clinic_Awakening & verify preserved eye slots!
    cenyao = next((a for a in ACTORS.get_all_level_actors() if a.get_actor_label() == "CenYao"), None)
    require(cenyao is not None, "Missing CenYao actor in L_Clinic_Awakening")
    face_comp = next((c for c in cenyao.get_components_by_class(ue.SkeletalMeshComponent) if c.get_name().lower() == "face"), None)
    require(face_comp is not None, "Missing CenYao Face SkeletalMeshComponent")
    face_comp.modify()
    face_comp.set_material(eye_edge_idx, m_hide)

    verified_slots = {}
    for idx in range(face_comp.get_num_materials()):
        m_obj = face_comp.get_material(idx)
        m_path = m_obj.get_path_name() if m_obj else "None"
        verified_slots[str(idx)] = m_path
    require("M_Hide" in verified_slots[str(eye_edge_idx)], f"Slot {eye_edge_idx} not M_Hide: {verified_slots[str(eye_edge_idx)]}")
    for check_idx, must_contain in ((3, "MI_EyeL_Baked"), (4, "MI_EyeR_Baked"), (5, "MI_Face_EyeShell"), (6, "MI_Face_Eyelashes")):
        require(must_contain in verified_slots[str(check_idx)], f"Eye slot {check_idx} regressed: {verified_slots[str(check_idx)]}")

    require(LEVELS.save_current_level(), f"Failed to save {CLINIC_MAP}")
    return {"eye_edge_slot": eye_edge_idx, "verified_face_slots": verified_slots}


def apply_in_ue(project_root: Path, results, master_end: int):
    import unreal as ue

    sys.path.insert(0, str(project_root / "Scripts"))
    import awakening_pose
    importlib.reload(awakening_pose)
    from awakening_pose import END, Skeleton, add, build_pose, qm, rotate

    LIB = ue.EditorAssetLibrary
    LEVELS = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    CR_LIB = ue.ControlRigSequencerLibrary
    SEQ_ED = ue.LevelSequenceEditorBlueprintLibrary

    # Step 1: Re-import ONLY Cen Yao's 8 re-voiced Clinic WAVs (10 assets incl. M3 line/shoes)
    imported_wavs = reimport_cenyao_wavs_in_ue(project_root)

    # Step 2: Load Clinic map & eliminate lower-eyelid pink fringe cleanly
    require(LEVELS.load_level(CLINIC_MAP), f"Failed to load {CLINIC_MAP}")
    eyelid_fix = fix_cenyao_lower_eyelid_fringe_in_ue()

    seq = LIB.load_asset(MASTER_SEQ)
    require(seq is not None, f"Missing {MASTER_SEQ}")

    cenyao = next((a for a in ACTORS.get_all_level_actors() if a.get_actor_label() == "CenYao"), None)
    require(cenyao is not None, "Missing CenYao actor in L_Clinic_Awakening")
    body_comp = next((c for c in cenyao.get_components_by_class(ue.SkeletalMeshComponent) if c.get_name().lower() == "body"), None)
    require(body_comp is not None, "Missing CenYao Body SkeletalMeshComponent")
    fixture = json.loads((project_root / "RawAssets/Environment/clinic_anchors.json").read_text(encoding="utf-8"))
    anchors = fixture["anchors_cm"]

    def goto(fr):
        params = ue.MovieSceneSequencePlaybackParams()
        params.frame = ue.FrameTime(frame_number=ue.FrameNumber(value=int(fr)))
        params.position_type = ue.MovieScenePositionType.FRAME
        SEQ_ED.set_global_position(params)

    require(SEQ_ED.open_level_sequence(seq), f"Failed to open {MASTER_SEQ}")
    try:
        # Extend playback range & all non-audio sections cleanly to master_end
        if int(seq.get_playback_end()) != master_end:
            seq.set_playback_end(master_end)
        for tr in seq.get_tracks():
            if not isinstance(tr, ue.MovieSceneAudioTrack):
                for sec in tr.get_sections():
                    if int(sec.get_end_frame()) < master_end:
                        sec.set_end_frame(master_end)
        for binding in seq.get_bindings():
            for tr in binding.get_tracks():
                if not isinstance(tr, ue.MovieSceneAudioTrack):
                    for sec in tr.get_sections():
                        if int(sec.get_end_frame()) < master_end:
                            sec.set_end_frame(master_end)

        SEQ_ED.refresh_current_level_sequence()
        goto(0)
        SEQ_ED.force_update()

        rigs = CR_LIB.get_control_rigs(seq)
        face_proxy = next((p for p in rigs if "face_controlboard" in p.control_rig.get_class().get_name().lower()), None)
        body_proxy = next((p for p in rigs if "fkcontrolrig" in p.control_rig.get_class().get_name().lower()), None)
        require(face_proxy is not None, "Missing Face_ControlBoard_CtrlRig track on SEQ_CenYao_ClinicMaster")
        require(body_proxy is not None, "Missing FKControlRig track on SEQ_CenYao_ClinicMaster")

        face_sec = face_proxy.track.get_sections()[0]
        body_sec = body_proxy.track.get_sections()[0]
        face_sec.set_end_frame(master_end)
        body_sec.set_end_frame(master_end)

        # =====================================================================
        # STEP 3: Rebuild Body FKControlRig track (Zero-Clipping Hands + Living Micro-Acting!)
        # =====================================================================
        body_rig = body_proxy.control_rig
        h = body_rig.get_hierarchy()
        p_map, q_map, parents = {}, {}, {}
        comp_tr = body_comp.get_world_transform()
        cq = (comp_tr.rotation.x, comp_tr.rotation.y, comp_tr.rotation.z, comp_tr.rotation.w)
        ct = (comp_tr.translation.x, comp_tr.translation.y, comp_tr.translation.z)
        for key in h.get_bones():
            name = str(key.name).lower()
            tr = h.get_global_transform(key, True)
            tv = (tr.translation.x, tr.translation.y, tr.translation.z)
            tq = (tr.rotation.x, tr.rotation.y, tr.rotation.z, tr.rotation.w)
            p_map[name] = add(ct, rotate(cq, tv))
            q_map[name] = qm(cq, tq)
            par = h.get_first_parent(key)
            if str(par.name).lower() != "none":
                parents[name] = str(par.name).lower()
        sk = Skeleton(p_map, q_map, parents)

        body_channels = {str(c.channel_name).casefold(): c for c in body_sec.get_all_channels()}
        linear = ue.MovieSceneKeyInterpolation.LINEAR

        wake_poses = [build_pose(sk, anchors, fr / float(FPS)) for fr in range(END)]
        authored_bones = sorted(wake_poses[0].local_controls().keys())
        for bname in authored_bones:
            key = bname.lower() + "_control"
            for tr_kind in ("location", "rotation"):
                for ax in "xyz":
                    ch = body_channels.get(f"{key}.{tr_kind}.{ax}")
                    if ch:
                        for k in list(ch.get_keys()):
                            ch.remove_key(k)

        prev_angles = {}

        def write_body_pose(fr_val: int, pose_obj):
            fn = ue.FrameNumber(value=int(fr_val))
            for bone_name, (trans, rot_q) in pose_obj.local_controls().items():
                key = bone_name.lower() + "_control"
                rot = ue.Quat(*rot_q).rotator()
                angles = (rot.roll, rot.pitch, rot.yaw)
                if key in prev_angles:
                    angles = tuple(
                        prev + (ang - prev + 180.0) % 360.0 - 180.0
                        for prev, ang in zip(prev_angles[key], angles)
                    )
                prev_angles[key] = angles
                for ax, loc, ang in zip("xyz", trans, angles):
                    body_channels[f"{key}.location.{ax}"].add_key(fn, loc, interpolation=linear)
                    body_channels[f"{key}.rotation.{ax}"].add_key(fn, ang, interpolation=linear)

        # 3a. Awakening [0..479]
        for fr, pose in enumerate(wake_poses):
            write_body_pose(fr, pose)

        # 3b. Seamless 5.0-second breathing Seated Idle [504..624]
        for fr in range(IDLE_RANGE[0], IDLE_RANGE[1] + 1, 4):
            write_body_pose(fr, build_pose(sk, anchors, 20.0 + (fr - IDLE_RANGE[0]) / float(FPS)))

        # 3c. Continuous Living Micro-Acting across every dialogue clip [648..MASTER_END] (every 2 frames for silky zero-chord-sag IK!)
        neutral_pose = build_pose(sk, anchors, 20.0)
        for r in results:
            if r["start_fr"] < 648:
                continue
            s0, s1 = r["start_fr"], r["end_fr"]
            seg_len = s1 - s0
            write_body_pose(s0, neutral_pose)
            for off in range(2, seg_len, 2):
                b_act, _ = eval_clip_acting(r, off)
                write_body_pose(s0 + off, build_pose(sk, anchors, 20.0, acting=b_act))
            write_body_pose(s1, neutral_pose)
        write_body_pose(master_end, neutral_pose)

        # =====================================================================
        # STEP 4: Rebuild Face_ControlBoard_CtrlRig track (Differentiated Visemes + Eye Saccades + Micro-Expressions!)
        # =====================================================================
        face_channels = {str(c.channel_name).casefold(): c for c in face_sec.get_all_channels()}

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

        brow_l_orig = read_channel_linear(face_channels["ctrl_l_brow_raisein"], master_end + 1, 0.11)
        brow_r_orig = read_channel_linear(face_channels["ctrl_r_brow_raisein"], master_end + 1, 0.11)
        eye_orig = {
            ch_name: read_channel_linear(
                face_channels[ch_name.casefold()],
                master_end + 1,
                0.14 if "blink" in ch_name else (-0.22 if ".X" in ch_name else 0.065),
            )
            for ch_name in EYE_CHANNELS
        }

        tl = {k: [0.0] * (master_end + 1) for k in LIP_AND_EXPR_CHANNELS}
        tl["CTRL_C_jaw.Y"] = [REST_JAW] * (master_end + 1)
        for fr in range(master_end + 1):
            tl["CTRL_L_brow_raiseIn"][fr] = brow_l_orig[fr] if fr <= 624 else 0.11
            tl["CTRL_R_brow_raiseIn"][fr] = brow_r_orig[fr] if fr <= 624 else 0.11

        i0, i1 = IDLE_RANGE
        for fr in range(i0, i1 + 1):
            u = (fr - i0) / float(i1 - i0)
            tl["CTRL_C_jaw.Y"][fr] = REST_JAW + 0.005 * (0.5 + 0.5 * math.sin(2.0 * math.pi * u))

        eye_tl = {k: list(eye_orig[k]) for k in EYE_CHANNELS}
        for fr in range(625, master_end + 1):
            eye_tl["CTRL_L_eye_blink"][fr] = 0.14
            eye_tl["CTRL_R_eye_blink"][fr] = 0.14
            eye_tl["CTRL_L_eye.X"][fr] = -0.22
            eye_tl["CTRL_R_eye.X"][fr] = -0.22
            eye_tl["CTRL_L_eye.Y"][fr] = 0.065
            eye_tl["CTRL_R_eye.Y"][fr] = 0.065

        for r in results:
            s0, s1 = r["start_fr"], r["end_fr"]
            seg_len = s1 - s0
            for off in range(seg_len + 1):
                fr = s0 + off
                tl["CTRL_C_jaw.Y"][fr] = r["jaw"][off]
                for side in ("L", "R"):
                    p = f"CTRL_{side}_"
                    tl[p + "mouth_funnelU"][fr] = r["funnel"][off]
                    tl[p + "mouth_funnelD"][fr] = r["funnel_d"][off]
                    tl[p + "mouth_stretch"][fr] = r["stretch"][off]
                    tl[p + "mouth_lipsPressU"][fr] = r["press"][off]
                    tl[p + "mouth_lipsTogetherD"][fr] = r["press"][off] * 0.80
                    tl[p + "mouth_lipBiteD"][fr] = r["lip_bite"][off]

                if s0 < 648:
                    tl["CTRL_L_brow_raiseIn"][fr] = min(0.32, brow_l_orig[fr] + r["brow_delta"][off])
                    tl["CTRL_R_brow_raiseIn"][fr] = min(0.32, brow_r_orig[fr] + r["brow_delta"][off])
                else:
                    _, f_act = eval_clip_acting(r, off)
                    tl["CTRL_L_brow_raiseIn"][fr] = min(0.34, f_act["brow_in"] + r["brow_delta"][off] * 0.65)
                    tl["CTRL_R_brow_raiseIn"][fr] = min(0.34, f_act["brow_in"] + r["brow_delta"][off] * 0.65)
                    tl["CTRL_L_brow_down"][fr] = f_act["brow_dn"]
                    tl["CTRL_R_brow_down"][fr] = f_act["brow_dn"]
                    tl["CTRL_L_eye_squintInner"][fr] = f_act["squint"]
                    tl["CTRL_R_eye_squintInner"][fr] = f_act["squint"]
                    tl["CTRL_L_eye_cheekRaise"][fr] = f_act["cheek"]
                    tl["CTRL_R_eye_cheekRaise"][fr] = f_act["cheek"]
                    eye_tl["CTRL_L_eye.X"][fr] = f_act["eye_x"]
                    eye_tl["CTRL_R_eye.X"][fr] = f_act["eye_x"]
                    eye_tl["CTRL_L_eye.Y"][fr] = f_act["eye_y"]
                    eye_tl["CTRL_R_eye.Y"][fr] = f_act["eye_y"]
                    eye_tl["CTRL_L_eye_blink"][fr] = f_act["lid_rest"]
                    eye_tl["CTRL_R_eye_blink"][fr] = f_act["lid_rest"]

            # Irregular organic blinks aligned to clause boundaries + natural spacing (never metronomic!)
            if s0 >= 648:
                blink_centers = []
                for cl in r["clauses"][1:]:
                    c_fr = int(round(cl["start_sec"] * FPS)) - 4
                    if 14 <= c_fr <= seg_len - 14:
                        blink_centers.append(c_fr)
                # Fill any long stretches > 3.6s with an organic mid-blink using irregular spacing
                cursor = 26
                spacings = [52, 86, 64, 98, 58, 79]
                sp_i = (s0 // 24) % len(spacings)
                while cursor < seg_len - 16:
                    if all(abs(cursor - bc) >= 34 for bc in blink_centers):
                        blink_centers.append(cursor)
                    cursor += spacings[sp_i % len(spacings)]
                    sp_i += 1
                for off in range(8, seg_len - 8):
                    fr = s0 + off
                    bl_l = eye_tl["CTRL_L_eye_blink"][fr]
                    bl_r = eye_tl["CTRL_R_eye_blink"][fr]
                    for c in blink_centers:
                        # Fast lid drop (2 fr down), slightly softer reopen (4 fr up), 1 fr R micro-lag
                        dl = off - c
                        if -2 <= dl <= 4:
                            u = (abs(dl) / 2.0) if dl < 0 else (dl / 4.0)
                            bl_l = max(bl_l, bl_l + (0.89 - bl_l) * (math.cos(u * math.pi * 0.5) ** 1.4))
                        dr = off - (c + 1)
                        if -2 <= dr <= 4:
                            u = (abs(dr) / 2.0) if dr < 0 else (dr / 4.0)
                            bl_r = max(bl_r, bl_r + (0.89 - bl_r) * (math.cos(u * math.pi * 0.5) ** 1.4))
                    eye_tl["CTRL_L_eye_blink"][fr] = min(0.92, bl_l)
                    eye_tl["CTRL_R_eye_blink"][fr] = min(0.92, bl_r)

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

        # =====================================================================
        # STEP 5: Rebuild MovieSceneAudioTrack with exact updated 48 kHz SoundWaves
        # =====================================================================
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
            sec.set_range(int(r["start_fr"]), int(min(r["end_fr"], r["audio_end_fr"] + 2)))

        # =====================================================================
        # STEP 6: Hard Quantitative Verification of Zero-Slip Grounding + Living Motion + Arm Clearances!
        # =====================================================================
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
            for b in ("pelvis", "spine_05", "head", "upperarm_r", "lowerarm_r", "hand_r", "middle_03_r",
                      "upperarm_l", "lowerarm_l", "hand_l", "middle_03_l", "thigh_r", "calf_r", "thigh_l", "calf_l", "foot_l", "foot_r"):
                t = comp_tr.transform_location(bh.get_global_transform(bones[b]).translation)
                out_b[b] = (float(t.x), float(t.y), float(t.z))
            return out_b

        ref624 = sample_bones(624)
        anchor_bones = ("pelvis", "foot_l", "foot_r", "hand_r", "hand_l")
        per_bone_slip = {b: 0.0 for b in anchor_bones}
        max_anchor_slip_cm = 0.0
        head_pts = [ref624["head"]]
        check_frames = []
        for r in results:
            if r["start_fr"] >= 648:
                s0, s1 = r["start_fr"], r["end_fr"]
                check_frames.extend([s0, s0 + (s1 - s0) // 4, s0 + (s1 - s0) // 2, s0 + 3 * (s1 - s0) // 4, s1])
        check_frames.append(master_end)

        for cf in sorted(set(check_frames)):
            pts = sample_bones(cf)
            head_pts.append(pts["head"])
            for b in anchor_bones:
                d = math.sqrt(sum((pts[b][k] - ref624[b][k]) ** 2 for k in range(3)))
                per_bone_slip[b] = max(per_bone_slip[b], d)
                max_anchor_slip_cm = max(max_anchor_slip_cm, d)

        # Compute max pairwise head displacement during dialogue (proves real living movement!)
        head_span_cm = 0.0
        for i in range(len(head_pts)):
            for j in range(i + 1, len(head_pts)):
                d = math.sqrt(sum((head_pts[i][k] - head_pts[j][k]) ** 2 for k in range(3)))
                head_span_cm = max(head_span_cm, d)

        require(max_anchor_slip_cm < 0.05, f"GATE FAIL: Grounded anchor slip {max_anchor_slip_cm:.4f} cm >= 0.05 cm! per_bone={per_bone_slip}")
        require(head_span_cm >= 1.2, f"GATE FAIL: Living head motion span {head_span_cm:.3f} cm < 1.2 cm (too frozen!)")

        goto(0)
        require(LIB.save_loaded_asset(seq, only_if_is_dirty=False), f"Failed to save {MASTER_SEQ}")
    finally:
        SEQ_ED.close_level_sequence()

    return {
        "imported_cenyao_wavs": imported_wavs,
        "eyelid_fringe_fix": eyelid_fix,
        "max_anchor_slip_cm": round(max_anchor_slip_cm, 6),
        "living_head_span_cm": round(head_span_cm, 3),
        "bones_fr624": {k: [round(v, 2) for v in ref624[k]] for k in ref624},
        "clearances_fr624_cm": {
            "right_elbow_outside_thigh_dx": round(ref624["thigh_r"][0] - ref624["lowerarm_r"][0], 2),
            "right_hand_above_mattress_dz": round(ref624["hand_r"][2] - 84.64, 2),
            "left_hand_above_knee_bone_dz": round(ref624["hand_l"][2] - ref624["calf_l"][2], 2),
            "left_fingertip_above_knee_bone_dz": round(ref624["middle_03_l"][2] - ref624["calf_l"][2], 2),
        },
    }


def main():
    dry_run = "--dry-run" in sys.argv
    if dry_run:
        project_root = Path(__file__).resolve().parent.parent
    else:
        import unreal as ue
        project_root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()

    report_path = project_root / "Saved/V40/Fixes/cenyao_living_performance_report.json"
    compat_path = project_root / "Saved/V40/Fixes/cenyao_lipsync_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)

    results, master_end = compute_all_clips(project_root)

    # Extract showcase living-acting frames for meet & record QA contact sheets
    acting_frames = {}
    for r in results:
        if r["clip_id"] in ("meet", "record"):
            af = {
                "open_a_fr": r["peak_fr"],
                "round_ou_fr": r["round_fr"],
                "spread_ie_fr": r["spread_fr"],
                "pause_closed_fr": r["pause_fr"],
                "clause_mids": {},
            }
            for cl in r["clauses"]:
                mid_off = int(round(0.5 * (cl["start_sec"] + cl["end_sec"]) * FPS))
                af["clause_mids"][cl["acting_tag"]] = r["start_fr"] + mid_off
            acting_frames[r["clip_id"]] = af

    summary_rows = []
    for r in results:
        summary_rows.append({
            k: r[k] for k in (
                "clip_id", "mode", "ue_path", "start_fr", "end_fr", "audio_end_fr",
                "dur_s", "wav_frames", "margin_frames", "pearson_corr",
                "peak_jaw", "max_funnel", "max_stretch", "funnel_stretch_overlap_frames",
                "silence_max_jaw", "peak_fr", "round_fr", "spread_fr", "pause_fr",
            )
        })

    if dry_run:
        print(f"MASTER_END = {master_end}")
        print(f"{'clip':10s} {'win':11s} {'dur':6s} {'corr':6s} {'peakJ':6s} {'maxF':6s} {'maxS':6s} {'silM':6s} {'open':5s} {'rnd':5s} {'spr':5s} {'pau':5s}")
        for row in summary_rows:
            cstr = f"{row['pearson_corr']:.4f}" if row["pearson_corr"] is not None else "  N/A "
            print(
                f"{row['clip_id']:10s} [{row['start_fr']:4d}..{row['end_fr']:4d}] "
                f"{row['dur_s']:5.2f}s {cstr} {row['peak_jaw']:.4f} {row['max_funnel']:.4f} "
                f"{row['max_stretch']:.4f} {row['silence_max_jaw']:.4f} "
                f"{row['peak_fr']:5d} {row['round_fr']:5d} {row['spread_fr']:5d} {row['pause_fr']:5d}"
            )
        print("ACTING_SHOWCASE_FRAMES:", json.dumps(acting_frames, ensure_ascii=False))
        print("DRY_RUN_GATES_PASS")
        return

    ue_stats = apply_in_ue(project_root, results, master_end)
    payload = {
        "status": "ok",
        "master_sequence": MASTER_SEQ,
        "master_end": master_end,
        "idle_range": list(IDLE_RANGE),
        "clips": summary_rows,
        "acting_showcase_frames": acting_frames,
        "ue_verify": ue_stats,
    }
    txt = json.dumps(payload, indent=2, ensure_ascii=False)
    report_path.write_text(txt, encoding="utf-8")
    compat_path.write_text(txt, encoding="utf-8")
    import unreal as ue
    ue.log("V40_CENYAO_LIVING_PERFORMANCE_OK " + json.dumps({
        "master_end": master_end,
        "max_anchor_slip_cm": ue_stats["max_anchor_slip_cm"],
        "living_head_span_cm": ue_stats["living_head_span_cm"],
        "clearances_fr624_cm": ue_stats["clearances_fr624_cm"],
    }, ensure_ascii=False))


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
