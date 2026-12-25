#!/usr/bin/env python3
"""v4.0 Emotional Director Re-Recording of Cen Yao's 8 Clinic Lines ONLY.

Eliminates calm single-pass "AI announcer" delivery by:
  1. Generating 4 emotion-directed Cen Yao acting prompts via local Qwen3-TTS-12Hz-1.7B-VoiceDesign-8bit
     (locked to Cen Yao's 35yo female timbre & 170-248 Hz F0 band: weak_cold, urgent_anxious,
     guilty_soft, firm_alert).
  2. Synthesizing each line as dramatic sub-clauses using VoxCPM2 BF16 48 kHz Mode 4
     (ref_audio = locked Cen Yao master anchor + prompt_audio/prompt_text = emotion anchor,
     inference_timesteps = 22) across multi-take sweeps scored by local Whisper ASR, F0 band,
     pitch expressivity (F0 IQR), natural pace, and anti-watermark checks.
  3. Splicing sub-clauses with non-uniform organic conversational pauses + subtle authentic
     inhalation breaths (extracted from RawAssets/Audio/wake_breath.wav at -23 dB), then
     mastering through c2_master_dsp_and_cinema.py's exact nearfield_cabin DSP + EBU R128
     (-16.0 LUFS / <= -1.2 dBTP, 48 kHz mono PCM16).
  4. Exporting exact sub-clause sample/second boundaries & emotion tags into
     Saved/V40/Fixes/CenYao_Voice_Audit/cenyao_clauses_manifest.json for synchronized
     living micro-acting and Mandarin viseme animation!

Strictly modifies ONLY Cen Yao's 8 Clinic lines (awake, meet, promise, record, confide,
testimony, line, shoes). Never touches any other character's voice, radio, or cinema stem.
"""
from __future__ import annotations

import gc
import json
import math
import shutil
import sys
import tempfile
import time
import warnings
from difflib import SequenceMatcher
from pathlib import Path

warnings.filterwarnings("ignore")

import mlx.core as mx
import numpy as np
import soundfile as sf
import transformers
from mlx_audio.tts.utils import load_model

# Avoid interactive trust_remote_code prompts
_orig_from_pretrained = transformers.AutoTokenizer.from_pretrained


def _patched_from_pretrained(*args, **kwargs):
    kwargs.setdefault("trust_remote_code", True)
    return _orig_from_pretrained(*args, **kwargs)


transformers.AutoTokenizer.from_pretrained = _patched_from_pretrained

UE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(UE_ROOT / "Scripts"))

from c2_generate_all_vo import (
    LocalWhisperQC,
    WATERMARK_BANNED,
    est_f0_and_pause,
    normalize_zh,
    trim_silence,
)
from c2_master_dsp_and_cinema import (
    SR,
    apply_nearfield_cabin,
    decode_audio_mono,
    loudnorm_two_pass_to_file,
    measure_ebur128,
    write_wav_pcm16,
)

C2_DIR = UE_ROOT / "Saved/V40/C2_Audio"
CENYAO_BASE_ANCHOR = C2_DIR / "anchors/cenyao.wav"
VOXCPM2_DIR = C2_DIR / "models/VoxCPM2"
QWEN3_VD_ID = "mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-8bit"

AUDIT_DIR = UE_ROOT / "Saved/V40/Fixes/CenYao_Voice_Audit"
EMO_DIR = AUDIT_DIR / "emo_prompts"
AUDIT_DIR.mkdir(parents=True, exist_ok=True)
EMO_DIR.mkdir(parents=True, exist_ok=True)

CENYAO_F0_LO, CENYAO_F0_HI = 165.0, 255.0

BASE_PERSONA = (
    "35岁中国知性女性轮机工程师，声线清润柔和略带一丝冷眠苏醒后的疲惫微哑，"
    "电影级贴脸真实口语表演，有自然气息起伏，明显女性音色，绝无播音腔，绝不机械念稿。"
)

# 4 emotional acting style prompts for VoxCPM2 Mode 4 continuation
EMO_PROMPTS = {
    "weak_cold": {
        "text": "好冷……等一下，我手指还在发抖，先别松开。",
        "instruct": BASE_PERSONA + "刚从零下冷眠舱冻醒，声音虚弱发颤、气声明显、句间带轻浅喘息，尾音微弱放轻。",
        "seed": 71101,
    },
    "urgent_anxious": {
        "text": "快告诉我，他们都没事吧？舱门一关就来不及了！",
        "instruct": BASE_PERSONA + "突然急切焦灼起来，语速明显加快、气息短促微喘，带着真切焦急与克制不住的担忧。",
        "seed": 71203,
    },
    "guilty_soft": {
        "text": "是我自作主张瞒下来的……可我实在没办法看着他们被带走。",
        "instruct": BASE_PERSONA + "压低嗓音，满怀自责愧疚又极尽温柔护短，声音略微沙哑发涩，语调柔和放慢。",
        "seed": 71307,
    },
    "firm_alert": {
        "text": "别关掉，全记在我名下。出了事我一个人担着，现在按我说的办。",
        "instruct": BASE_PERSONA + "瞬间稳住呼吸、眼神锐利警觉又果决笃定，咬字干脆利落有力量，不急不躁却不容置疑。",
        "seed": 71411,
    },
}

# 8 Cen Yao Clinic lines decomposed into dramatic sub-clauses:
# Each clause: (clause_id, text, emo_key, pause_after_s, breath_before, acting_tag, cps_range)
# acting_tag drives head/gaze/brow living micro-acting in rebuild_v40_cenyao_lipsync.py!
LINE_SCRIPTS = {
    "awake": {
        "dsts": [UE_ROOT / "RawAssets/Audio/awake.wav"],
        "clauses": [
            ("c1", "别走……", "weak_cold", 0.42, False, "weak_plea", (1.2, 4.5)),
            ("c2", "让我缓口气。", "weak_cold", 0.0, True, "weak_exhale", (1.8, 5.2)),
        ],
    },
    "meet": {
        "dsts": [UE_ROOT / "RawAssets/Audio/Voices/meet.wav"],
        "clauses": [
            ("c1", "阿澄？……真是你。", "weak_cold", 0.36, False, "surprise_recognize", (1.6, 5.0)),
            ("c2", "孩子们呢？这里还有六个孩子！", "urgent_anxious", 0.52, True, "urgent_ask", (2.8, 6.4)),
            ("c3", "名单上找不着他们……是我把他们，写成了六箱货。", "guilty_soft", 0.62, True, "guilty_confess", (2.2, 5.6)),
            ("c4", "你耳机上的红灯……你在录？", "firm_alert", 0.0, True, "alert_earpiece", (2.0, 5.4)),
        ],
    },
    "promise": {
        "dsts": [UE_ROOT / "RawAssets/Audio/Voices/promise.wav"],
        "clauses": [
            ("c1", "灭了……谢谢。", "guilty_soft", 0.44, False, "relief_nod", (1.6, 5.0)),
            ("c2", "他们在第七苗圃。从泵房走。", "firm_alert", 0.38, True, "direct_point", (2.4, 5.8)),
            ("c3", "看见地上的白线，别踩啊。小穗画的，她说那是河。", "guilty_soft", 0.0, True, "warm_memory", (2.3, 5.6)),
        ],
    },
    "record": {
        "dsts": [UE_ROOT / "RawAssets/Audio/Voices/record.wav"],
        "clauses": [
            ("c1", "开着吧。", "firm_alert", 0.34, False, "resolute_nod", (1.8, 5.6)),
            ("c2", "我叫岑遥，望潮号的轮机工程师。", "firm_alert", 0.28, True, "formal_statement", (2.5, 6.0)),
            ("c3", "名单是我改的。要签字，找我。", "firm_alert", 0.48, False, "firm_claim", (2.4, 6.0)),
            ("c4", "孩子的名字，别录。", "guilty_soft", 0.44, True, "soft_protect", (1.8, 5.2)),
            ("c5", "走，泵房那边能过去。", "urgent_anxious", 0.0, True, "urgent_direct", (2.6, 6.2)),
        ],
    },
    "confide": {
        "dsts": [UE_ROOT / "RawAssets/Audio/Voices/confide.wav"],
        "clauses": [
            ("c1", "梁秋总把面包掰开，说中间这块才好吃。", "guilty_soft", 0.42, False, "warm_memory", (2.3, 5.6)),
            ("c2", "孩子们学会以后，我就再没吃过完整一片。", "guilty_soft", 0.0, True, "soft_smile", (2.2, 5.5)),
        ],
    },
    "testimony": {
        "dsts": [UE_ROOT / "RawAssets/Audio/Voices/testimony.wav"],
        "clauses": [
            ("c1", "你留着那份证词。", "firm_alert", 0.34, False, "firm_claim", (2.2, 5.6)),
            ("c2", "轮到我说话时，别让他们把我也剪掉。", "guilty_soft", 0.0, True, "quiet_resolve", (2.3, 5.6)),
        ],
    },
    "line": {
        "dsts": [
            UE_ROOT / "RawAssets/Audio/Voices/line.wav",
            UE_ROOT / "RawAssets/M3/Audio/Voices/line.wav",
        ],
        "clauses": [
            ("c1", "救生柜，黄把手，拿双锁那根。", "urgent_anxious", 0.36, False, "urgent_direct", (2.6, 6.2)),
            ("c2", "她在水里待久了，手指使不上劲。", "guilty_soft", 0.0, True, "anxious_care", (2.3, 5.6)),
        ],
    },
    "shoes": {
        "dsts": [
            UE_ROOT / "RawAssets/Audio/Voices/shoes.wav",
            UE_ROOT / "RawAssets/M3/Audio/Voices/shoes.wav",
        ],
        "clauses": [
            ("c1", "她爬出井口时先问我鞋在不在。那双鞋是孩子们凑钱买的。", "guilty_soft", 0.44, False, "warm_memory", (2.3, 5.8)),
            ("c2", "我们得把买鞋的人也带回去。", "firm_alert", 0.0, True, "resolute_nod", (2.3, 5.8)),
        ],
    },
}


def extract_subtle_breath_snippet() -> np.ndarray:
    """Extract a clean 0.24s soft female intake breath from RawAssets/Audio/wake_breath.wav."""
    wb = UE_ROOT / "RawAssets/Audio/wake_breath.wav"
    if not wb.is_file():
        return np.zeros(0, dtype=np.float32)
    sig = decode_audio_mono(wb, SR)
    # Find peak breath region in first 1.2s (soft natural inhale)
    win = int(0.24 * SR)
    if len(sig) < win + int(0.1 * SR):
        return np.zeros(0, dtype=np.float32)
    search_end = min(len(sig) - win, int(1.4 * SR))
    best_i, best_r = 0, 0.0
    step = int(0.02 * SR)
    for i in range(0, max(1, search_end), step):
        r = float(np.sqrt(np.mean(sig[i : i + win] ** 2)))
        if r > best_r:
            best_r = r
            best_i = i
    clip = sig[best_i : best_i + win].copy()
    # Smooth cosine fade in/out so breath blends invisibly into pause!
    t = np.linspace(0.0, math.pi, len(clip), dtype=np.float32)
    clip *= (np.maximum(0.0, np.sin(t)) ** 1.3)
    rms = float(np.sqrt(np.mean(clip ** 2))) or 1.0
    # Normalize to unit RMS (scaled to -23 dB relative to voice at splice time!)
    return np.nan_to_num(clip / rms, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)


def trim_clause_clean(sig: np.ndarray, sr: int, thresh: float = 0.010) -> np.ndarray:
    if len(sig) == 0:
        return sig
    hop = max(1, int(0.010 * sr))
    n = len(sig) // hop
    if n == 0:
        return sig
    rms = np.sqrt(np.mean(sig[: n * hop].reshape(n, hop) ** 2, axis=1))
    idx = np.flatnonzero(rms > thresh)
    if len(idx) == 0:
        return sig
    a = max(0, int(idx[0] * hop - 0.028 * sr))
    b = min(len(sig), int((idx[-1] + 1) * hop + 0.065 * sr))
    out = sig[a:b].copy()
    fi = min(int(0.010 * sr), len(out) // 6)
    fo = min(int(0.025 * sr), len(out) // 4)
    if fi > 0:
        out[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if fo > 0:
        out[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return out


def build_emotion_prompts(whisper: LocalWhisperQC) -> dict[str, dict]:
    print("\n=== Stage 1: Building 4 Emotion-Directed Cen Yao Style Prompts (Qwen3-TTS VoiceDesign) ===", flush=True)
    meta_path = EMO_DIR / "emo_prompts_manifest.json"
    existing = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}

    qwen_vd = None
    out = {}
    for emo_key, cfg in EMO_PROMPTS.items():
        dst = EMO_DIR / f"emo_{emo_key}.wav"
        if emo_key in existing and dst.is_file() and existing[emo_key].get("asr_sim", 0) >= 0.80:
            print(f"  [EMO] cached {emo_key:16s} dur={existing[emo_key]['dur']}s F0={existing[emo_key]['f0_med']}Hz sim={existing[emo_key]['asr_sim']}", flush=True)
            out[emo_key] = existing[emo_key]
            continue

        if qwen_vd is None:
            print(f"  Loading {QWEN3_VD_ID} on Metal...", flush=True)
            qwen_vd = load_model(QWEN3_VD_ID)

        best = None
        for take in range(4):
            mx.random.seed(cfg["seed"] + take * 37)
            chunks, sr = [], 24000
            for res in qwen_vd.generate_voice_design(
                text=cfg["text"],
                instruct=cfg["instruct"],
                language="Chinese",
                temperature=0.62 + 0.06 * take,
                top_p=0.88,
                repetition_penalty=1.08,
                max_tokens=1200,
            ):
                sr = int(res.sample_rate)
                chunks.append(np.array(res.audio, dtype=np.float32).reshape(-1))
            sig = np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)
            sig = trim_silence(sig, sr)
            pk = float(np.max(np.abs(sig))) or 1.0
            sig = (sig * (0.88 / pk)).astype(np.float32)
            dur = round(len(sig) / float(sr), 3)
            hyp = whisper.transcribe(sig, sr)
            sim = round(SequenceMatcher(None, normalize_zh(cfg["text"]), normalize_zh(hyp)).ratio(), 3)
            has_wm = any(w in hyp for w in WATERMARK_BANNED)
            f0_med, f0_iqr, pause_r = est_f0_and_pause(sig, sr)
            f0_ok = CENYAO_F0_LO <= f0_med <= CENYAO_F0_HI
            score = -1.0 if (has_wm or dur < 1.5 or dur > 10.0) else round(
                sim - (0.0 if f0_ok else 0.35) + (0.06 if 14.0 <= f0_iqr <= 95.0 else 0.0), 4
            )
            info = {
                "wav": str(dst), "text": cfg["text"], "sr": sr, "dur": dur,
                "asr_text": hyp, "asr_sim": sim, "f0_med": f0_med, "f0_iqr": f0_iqr,
                "f0_ok": f0_ok, "score": score,
            }
            if best is None or score > best[2]["score"]:
                best = (sig, sr, info)
            if sim >= 0.88 and f0_ok and take >= 1:
                break

        sf.write(str(dst), best[0], best[1], subtype="PCM_16")
        out[emo_key] = best[2]
        existing[emo_key] = best[2]
        meta_path.write_text(json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"  [EMO] {emo_key:16s} dur={best[2]['dur']}s F0={best[2]['f0_med']}Hz(iqr={best[2]['f0_iqr']}) sim={best[2]['asr_sim']} | {best[2]['asr_text']}", flush=True)

    if qwen_vd is not None:
        del qwen_vd
        gc.collect()
        mx.clear_cache()
    return out


def norm_zh_full(s: str) -> str:
    extra = {
        "別": "别", "辦": "办", "擔": "担", "訴": "诉", "艙": "舱", "關": "关", "張": "张", "實": "实",
        "講": "讲", "讓": "让", "寫": "写", "說": "说", "為": "为", "裡": "里", "們": "们", "這": "这",
        "麼": "么", "還": "还", "沒": "没", "對": "对", "會": "会", "過": "过", "來": "来", "點": "点",
        "邊": "边", "線": "线", "雙": "双", "鎖": "锁", "買": "买", "錢": "钱", "滅": "灭", "謝": "谢",
        "畫": "画", "紅": "红", "燈": "灯", "錄": "录", "機": "机", "號": "号", "輪": "轮", "師": "师",
        "簽": "签", "證": "证", "詞": "词", "剪": "剪", "櫃": "柜", "勁": "劲", "湊": "凑", "帶": "带",
        "學": "学", "塊": "块", "麵": "面", "總": "总", "掰": "掰", "開": "开", "緩": "缓", "氣": "气",
        "個": "个", "找": "找", "著": "着", "箱": "箱", "貨": "货", "耳": "耳", "名": "名", "單": "单",
        "苗": "苗", "圃": "圃", "泵": "泵", "房": "房", "踩": "踩", "穗": "穗", "河": "河", "改": "改",
    }
    return normalize_zh("".join(extra.get(ch, ch) for ch in s))


def synth_voxcpm2_clause(model, text: str, emo_info: dict, seed: int, cfg: float, steps: int = 22) -> tuple[np.ndarray, int]:
    """VoxCPM2 Mode 4: lock Cen Yao timbre via ref_audio=cenyao.wav while inheriting emotional cadence from emo_info."""
    mx.random.seed(seed)
    chunks, sr = [], 48000
    for res in model.generate(
        text=text,
        ref_audio=str(CENYAO_BASE_ANCHOR),
        prompt_audio=str(emo_info["wav"]),
        prompt_text=emo_info["text"],
        cfg_value=cfg,
        inference_timesteps=steps,
        max_tokens=1600,
    ):
        sr = int(res.sample_rate)
        chunks.append(np.array(res.audio, dtype=np.float32).reshape(-1))
    sig = np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)
    sig = np.nan_to_num(sig, nan=0.0, posinf=0.0, neginf=0.0)
    sig = trim_clause_clean(sig, sr)
    pk = float(np.max(np.abs(sig))) or 1.0
    return (sig * (0.88 / pk)).astype(np.float32), sr


def main() -> None:
    t0 = time.time()
    assert CENYAO_BASE_ANCHOR.is_file(), f"Missing locked Cen Yao anchor: {CENYAO_BASE_ANCHOR}"
    assert VOXCPM2_DIR.is_dir(), f"Missing VoxCPM2 model dir: {VOXCPM2_DIR}"

    print("[V40 CenYao Voice] Loading local Whisper small QC...", flush=True)
    whisper = LocalWhisperQC()
    emo_prompts = build_emotion_prompts(whisper)
    breath_unit = extract_subtle_breath_snippet()
    print(f"[V40 CenYao Voice] Breath snippet ready ({len(breath_unit)/SR:.2f}s). Loading VoxCPM2 BF16 48kHz...", flush=True)
    vox = load_model(str(VOXCPM2_DIR))

    clauses_manifest = {}
    cfgs = [1.95, 2.15, 2.35, 1.85, 2.50]

    print("\n=== Stage 2: Clause-by-Clause Emotion-Directed Synthesis (inference_timesteps=22) ===", flush=True)
    with tempfile.TemporaryDirectory(prefix="cenyao_revoice_") as tmp_s:
        tdir = Path(tmp_s)
        for line_idx, (lid, lcfg) in enumerate(LINE_SCRIPTS.items(), 1):
            print(f"\n--- [{line_idx}/8] {lid} ({len(lcfg['clauses'])} clauses) ---", flush=True)
            chosen_clauses = []
            for c_idx, (cid, ctext, emo_key, pause_after, breath_before, act_tag, (cps_lo, cps_hi)) in enumerate(lcfg["clauses"]):
                emo_info = emo_prompts[emo_key]
                n_ch = max(1, len(normalize_zh(ctext)))
                base_seed = 82000 + line_idx * 1000 + c_idx * 100
                best = None

                for take in range(5):
                    if take >= 3 and best is not None and best[2]["asr_sim"] >= 0.88 and best[2]["f0_ok"] and best[2]["cps_ok"]:
                        break
                    sig, sr = synth_voxcpm2_clause(vox, ctext, emo_info, seed=base_seed + take * 31, cfg=cfgs[take], steps=22)
                    assert sr == SR, f"Unexpected sr={sr}"
                    dur = round(len(sig) / float(SR), 4)
                    cps = round(n_ch / max(dur, 0.15), 2)
                    hyp = whisper.transcribe(sig, SR)
                    sim = round(SequenceMatcher(None, norm_zh_full(ctext), norm_zh_full(hyp)).ratio(), 3)
                    has_wm = any(w in hyp for w in WATERMARK_BANNED)
                    f0_med, f0_iqr, pause_r = est_f0_and_pause(sig, SR)
                    f0_ok = (CENYAO_F0_LO <= f0_med <= CENYAO_F0_HI) if f0_med > 0 else False
                    # Slight leniency on very short 2-3 char clauses ("开着吧。", "别走……")
                    eff_cps_lo = cps_lo * (0.72 if n_ch <= 3 else 1.0)
                    eff_cps_hi = cps_hi * (1.20 if n_ch <= 3 else 1.0)
                    cps_ok = (eff_cps_lo <= cps <= eff_cps_hi)
                    # Reject runaway hallucination (clause audio way too long vs expected)
                    max_allowed_dur = max(2.2, n_ch / max(eff_cps_lo * 0.75, 0.8))
                    pace_pen = 0.0
                    if cps < eff_cps_lo:
                        pace_pen = min(0.45, (eff_cps_lo - cps) * 0.18)
                    elif cps > eff_cps_hi:
                        pace_pen = min(0.45, (cps - eff_cps_hi) * 0.16)
                    f0_pen = 0.0 if f0_ok else 0.32
                    exp_bonus = (0.05 if 12.0 <= f0_iqr <= 98.0 else 0.0)
                    score = -1.0 if (has_wm or dur < 0.35 or dur > max_allowed_dur) else round(sim - pace_pen - f0_pen + exp_bonus, 4)
                    cmeta = {
                        "clause_id": cid, "text": ctext, "emo": emo_key, "acting_tag": act_tag,
                        "dur": dur, "cps": cps, "cps_ok": cps_ok,
                        "asr_text": hyp, "asr_sim": sim, "f0_med": f0_med, "f0_iqr": f0_iqr, "f0_ok": f0_ok,
                        "take": take + 1, "score": score,
                    }
                    if best is None or score > best[2]["score"]:
                        best = (sig, SR, cmeta)

                assert best is not None and best[2]["score"] > 0.25, f"All takes failed for {lid}.{cid}: {best[2] if best else None}"
                m = best[2]
                print(
                    f"  {lid}.{cid} [{emo_key:14s}/{act_tag:18s}] take={m['take']} dur={m['dur']:4.2f}s "
                    f"cps={m['cps']:4.2f} F0={m['f0_med']:5.1f}Hz(iqr={m['f0_iqr']:4.1f}) sim={m['asr_sim']:.2f} | {m['asr_text']}",
                    flush=True,
                )
                chosen_clauses.append((best[0], m, pause_after, breath_before))

            # Assemble sub-clauses with subtle relative RMS consistency, organic non-uniform pauses & real intake breath!
            parts = []
            clause_spans = []
            cursor_samples = 0

            # Compute median vocal RMS across clauses so gentle emotional shifts keep natural intelligibility
            clause_rms_list = [float(np.sqrt(np.mean(sig ** 2))) for sig, _, _, _ in chosen_clauses]
            ref_rms = float(np.median(clause_rms_list)) or 0.15

            for idx_c, (sig, cmeta, pause_after, breath_before) in enumerate(chosen_clauses):
                # Subtle emotional dynamic scaling: weak/guilty slightly softer (-1.8 dB), urgent/firm slightly firmer (+1.0 dB)
                emo = cmeta["emo"]
                emo_gain_db = {"weak_cold": -1.6, "guilty_soft": -1.2, "firm_alert": +0.6, "urgent_anxious": +1.0}.get(emo, 0.0)
                cur_rms = float(np.sqrt(np.mean(sig ** 2))) or ref_rms
                # Blend 65% toward ref_rms so dynamic nuance is preserved without whisper becoming inaudible
                target_rms = (cur_rms * 0.35 + ref_rms * 0.65) * (10.0 ** (emo_gain_db / 20.0))
                scaled = (sig * (target_rms / cur_rms)).astype(np.float32)

                # If breath_before and idx_c > 0, blend subtle real intake breath into the tail of the preceding pause!
                if breath_before and idx_c > 0 and len(breath_unit) > 0 and len(parts) > 0:
                    prev_gap = parts[-1]
                    b_amp = ref_rms * (10.0 ** (-23.0 / 20.0))  # -23 dB whisper-quiet natural inhale
                    blen = min(len(breath_unit), max(0, len(prev_gap) - int(0.05 * SR)))
                    if blen > int(0.08 * SR):
                        # Place breath ending 35 ms before next clause starts!
                        b_end = len(prev_gap) - int(0.035 * SR)
                        b_start = max(0, b_end - blen)
                        seg_b = breath_unit[: b_end - b_start] * b_amp
                        prev_gap[b_start:b_end] += seg_b

                start_s = cursor_samples / float(SR)
                parts.append(scaled)
                cursor_samples += len(scaled)
                end_s = cursor_samples / float(SR)

                clause_spans.append({
                    **cmeta,
                    "start_sec": round(start_s, 4),
                    "end_sec": round(end_s, 4),
                    "pause_after_sec": pause_after,
                    "breath_before": breath_before,
                })

                if pause_after > 0.0:
                    gap_n = int(round(pause_after * SR))
                    parts.append(np.zeros(gap_n, dtype=np.float32))
                    cursor_samples += gap_n

            combined = np.concatenate(parts)
            # Apply C2 physical nearfield steel-cabin acoustics + 2-pass EBU R128 (-16.0 LUFS / <= -1.2 dBTP)!
            cab = apply_nearfield_cabin(combined, wet=0.10)
            raw_tmp = tdir / f"{lid}_raw.wav"
            norm_tmp = tdir / f"{lid}_norm.wav"
            write_wav_pcm16(raw_tmp, cab, SR)
            stats = loudnorm_two_pass_to_file(raw_tmp, norm_tmp, target_i=-16.0, target_tp=-1.2, target_lra=9.0)

            # Verify final assembled line ASR & F0!
            final_sig = decode_audio_mono(norm_tmp, SR)
            full_text = "".join(c["text"] for c in clause_spans)
            final_hyp = whisper.transcribe(final_sig, SR)
            final_sim = round(SequenceMatcher(None, norm_zh_full(full_text), norm_zh_full(final_hyp)).ratio(), 3)
            final_f0, final_iqr, final_pr = est_f0_and_pause(final_sig, SR)

            # Copy to ALL production RawAssets destinations + Audit folder!
            for dst in lcfg["dsts"]:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(norm_tmp, dst)
            audit_wav = AUDIT_DIR / f"{lid}.wav"
            shutil.copy2(norm_tmp, audit_wav)

            clauses_manifest[lid] = {
                "wav": str(lcfg["dsts"][0]),
                "audit_wav": str(audit_wav),
                "full_text": full_text,
                "duration_s": stats["duration_s"],
                "integrated_lufs": stats["integrated_lufs"],
                "true_peak_dbtp": stats["true_peak_dbtp"],
                "lra_lu": stats["lra_lu"],
                "f0_med": final_f0,
                "f0_iqr": final_iqr,
                "pause_ratio": final_pr,
                "full_asr_sim": final_sim,
                "full_asr_text": final_hyp,
                "clauses": clause_spans,
            }
            print(
                f"  >>> MASTERED {lid:10s}: dur={stats['duration_s']:5.2f}s I={stats['integrated_lufs']:5.1f}LUFS "
                f"TP={stats['true_peak_dbtp']:5.2f}dBTP F0={final_f0:5.1f}Hz(iqr={final_iqr:4.1f}) sim={final_sim:.2f}",
                flush=True,
            )

    manifest_out = AUDIT_DIR / "cenyao_clauses_manifest.json"
    manifest_out.write_text(json.dumps(clauses_manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nV40_CENYAO_REVOICE_ALL_OK in {time.time() - t0:.1f}s -> {manifest_out}", flush=True)


if __name__ == "__main__":
    main()
