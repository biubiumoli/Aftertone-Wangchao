#!/usr/bin/env python3
"""C2 Audio Benchmark & 6-Character Master Voice Anchor Builder.

Supports benchmarking up to 3 local Apple Silicon (MLX) expressive Chinese TTS routes:
  - Route A: Qwen3-TTS-12Hz-1.7B-VoiceDesign-8bit (multi-take director prompt + clause breath pacing)
  - Route B: Qwen3-TTS-12Hz-1.7B-Base (BF16 ICL voice-cloning locked to 6 master character anchors)
  - Route C: OpenBMB/VoxCPM2 (BF16 48 kHz end-to-end diffusion voice-cloning + instruct)

Evaluates every take with local openai/whisper-small (MPS) CER, F0 pitch band compliance,
duration naturalness, pause/dynamic-range expressivity, and anti-watermark checks.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import time
import warnings
from difflib import SequenceMatcher
from math import gcd
from pathlib import Path

warnings.filterwarnings("ignore")

import mlx.core as mx
import numpy as np
import soundfile as sf
import torch
from mlx_audio.tts.utils import load_model
from mlx_whisper.tokenizer import get_tokenizer
from scipy.signal import resample_poly
from transformers import WhisperFeatureExtractor, WhisperForConditionalGeneration

UE_ROOT = Path(__file__).resolve().parent.parent
C2_DIR = UE_ROOT / "Saved/V40/C2_Audio"
ANCHOR_DIR = C2_DIR / "anchors"
BENCH_DIR = C2_DIR / "benchmark"
MODELS_DIR = C2_DIR / "models"

QWEN3_VD_ID = "mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-8bit"
QWEN3_BASE_DIR = MODELS_DIR / "Qwen3-TTS-12Hz-1.7B-Base"
VOXCPM2_DIR = MODELS_DIR / "VoxCPM2"

WATERMARK_BANNED = ("视频由AI", "由AI生成", "人工智能生成", "由人工智能")

# 6 distinct locked character profiles with strict F0 (Hz) bounds to prevent gender/age drift
CHARACTERS: dict[str, dict] = {
    "acheng": {
        "name": "阿澄",
        "age_role": "32岁微哑冷静女声（主角/旧报务员）",
        "f0_range": (165.0, 245.0),
        "base_instruct": (
            "32岁中国女性，低沉温润略带沙哑与克制的电影感自然女声，"
            "语调内敛沉静，带真实轻微换气与自然停顿，绝无播音腔，绝不机械，清晰女性音色。"
        ),
        "anchor_text": "七天前，港务局签发了望潮号封存令。气闸门缓缓滑开的时候，我听见钢板后面，有人轻轻敲了三短一长。",
        "anchor_emotion": "压低声音冷静叙述，后半句微微放慢带悬疑感与真实换气。",
        "seed": 40101,
    },
    "cenyao": {
        "name": "岑遥",
        "age_role": "35岁沉静知性女声（轮机工程师）",
        "f0_range": (175.0, 255.0),
        "base_instruct": (
            "35岁中国知性女性，声线柔和清润略带一丝冷眠复温后的轻弱气声，"
            "温柔克制却骨子里坚定，语速平稳自然，电影级真实人声表演，绝无播音腔，明显女性音色。"
        ),
        "anchor_text": "阿澄，这么多年了，你还留着那张旧工牌。名单上找不着他们，是我把六个孩子，写成了六箱温控货。",
        "anchor_emotion": "轻柔而真诚，带一丝疲惫后的释然与坚定。",
        "seed": 40203,
    },
    "liangqiu": {
        "name": "梁秋",
        "age_role": "40岁温厚略沙哑女声（苗圃保育员）",
        "f0_range": (155.0, 235.0),
        "base_instruct": (
            "40岁中国成熟女性保育员，声线温厚质朴略带沙哑疲惫，"
            "护短真挚而坚韧，像深夜里轻轻安抚孩子的温柔大姐，明显成熟女声，绝非男声，绝无播音腔。"
        ),
        "anchor_text": "别担心，我还能撑住。第七苗圃里一共是六个孩子，最小的阿照走路会往左偏，他最怕黑，绝不能一个人待着。",
        "anchor_emotion": "略带疲惫沙哑却极其温柔笃定，充满牵挂与真情。",
        "seed": 40307,
    },
    "xiaosui": {
        "name": "小穗",
        "age_role": "7岁真实稚嫩童声（大姐头小女孩）",
        "f0_range": (245.0, 390.0),
        "base_instruct": (
            "7岁中国小女孩真实稚嫩童声，嗓音清脆细嫩带真实儿童共鸣，"
            "略微怯生生但咬字清楚自然，不装嫩不甜腻不播音腔，像悄悄躲在门后小声说话的真实小孩。"
        ),
        "anchor_text": "梁老师说，灯亮着就不用怕黑。一、二、三、四、五，这条白线是我画的小河，你等会儿走路可别踩到啦。",
        "anchor_emotion": "怯生生又带着小大人似的认真与纯真，语速轻快自然。",
        "seed": 40411,
    },
    "luhe": {
        "name": "陆禾",
        "age_role": "34岁爽朗干练女声（潮汛号货驳船长）",
        "f0_range": (180.0, 265.0),
        "base_instruct": (
            "34岁中国爽朗干练女船长，声音清亮利落略带海风粗粝感与果断气场，"
            "说话直率有劲、语速自然偏快，真挚有默契，明显女性音色，绝无播音腔。"
        ),
        "anchor_text": "潮汛号呼叫望潮号，左舷绿灯一直亮着，我们不走。上回我让人走了，这回有人接住这两只蓝瓶，我才松手。",
        "anchor_emotion": "爽朗干练、紧迫中带着义气与克制的情绪张力。",
        "seed": 40517,
    },
    "laoyan": {
        "name": "老严",
        "age_role": "50岁沉稳沧桑男声（港务台值班员）",
        "f0_range": (85.0, 155.0),
        "base_instruct": (
            "50岁中国中年沧桑男性港务值班员，低沉浑厚略带烟嗓与岁月疲惫感，"
            "语气沉稳厚重，既有常年值班的克制麻木，又藏着良心未泯的愧疚与担当，明显成熟男声，绝无播音腔。"
        ),
        "anchor_text": "别挂电话，我这就把复搜船叫醒。你们找一张当晚还在舱内交货的底联，离港时在乘员单上签字，我才能下令出航。",
        "anchor_emotion": "低沉沧桑、听清真相后语气猛地沉重坚定下来。",
        "seed": 40621,
    },
}

# 3 benchmark scenarios (4 clips covering whisper suspense, choked relief, tense radio, and shy child)
BENCHMARK_LINES = [
    {
        "id": "b01_whisper_suspense",
        "char": "acheng",
        "desc": "① 压低嗓音悬疑气声（阿澄）",
        "text": "气闸加压平衡，封存门缓缓滑开。如果望潮号上真的空无一人……那隔着钢板传来的敲击声，又是谁？",
        "emotion": "几乎压成气声般低缓克制，后半句停顿一下，带着幽暗舱室里的震惊与微颤。",
        "seed": 50101,
    },
    {
        "id": "b02_choked_relief",
        "char": "acheng",
        "desc": "② 哽咽克制释怀独白（阿澄）",
        "text": "晨光破开海雾，三顶降落伞落进东海。梁秋最后一个跨过气密线……八个人，八个签名，一个没少。",
        "emotion": "声音轻柔舒展，眼眶微热的克制哽咽，最后一句微微放慢、满怀真挚释怀与暖意。",
        "seed": 50203,
    },
    {
        "id": "b03a_radio_tense",
        "char": "luhe",
        "desc": "③a 无线电紧张对讲（陆禾）",
        "text": "我按的。我放了你的演习带，想拖到自己靠站……我没想到，搜救船听见报零，真就掉头了！",
        "emotion": "急促压抑、满怀懊悔与紧绷的对讲机坦白，语速略急、尾句情绪发抖。",
        "seed": 50307,
    },
    {
        "id": "b03b_child_shy",
        "char": "xiaosui",
        "desc": "③b 童声怯生生回话（小穗）",
        "text": "他们说是我妈按的……你到大厅问她，别说是我让你问的。",
        "emotion": "7岁小女孩怯生生小声嘱咐，清晰稚嫩、带着怕大人挨骂的紧张与小心翼翼。",
        "seed": 50411,
    },
]


class LocalWhisperQC:
    def __init__(self) -> None:
        snaps = glob.glob(os.path.expanduser("~/.cache/huggingface/hub/models--openai--whisper-small/snapshots/*"))
        if not snaps:
            raise FileNotFoundError("Cached openai/whisper-small not found")
        self.fe = WhisperFeatureExtractor.from_pretrained(snaps[0], local_files_only=True)
        self.model = WhisperForConditionalGeneration.from_pretrained(snaps[0], local_files_only=True)
        self.device = "mps" if torch.backends.mps.is_available() else "cpu"
        self.model = self.model.to(self.device).eval()
        self.model.generation_config.forced_decoder_ids = None
        self.model.generation_config.suppress_tokens = []
        self.model.generation_config.begin_suppress_tokens = None
        self.tok = get_tokenizer(multilingual=True, language="zh", task="transcribe")
        self.prefix = torch.tensor(
            [[self.tok.sot, self.tok.language_token, self.tok.transcribe, self.tok.no_timestamps]],
            dtype=torch.long,
            device=self.device,
        )

    def transcribe(self, sig: np.ndarray, sr: int) -> str:
        if sig.ndim > 1:
            sig = sig.mean(axis=1)
        if sr != 16000:
            g = gcd(sr, 16000)
            sig16 = resample_poly(sig, 16000 // g, sr // g).astype(np.float32)
        else:
            sig16 = sig.astype(np.float32)
        inp = self.fe(sig16, sampling_rate=16000, return_tensors="pt").input_features.to(self.device)
        with torch.no_grad():
            ids = self.model.generate(
                inp,
                decoder_input_ids=self.prefix,
                eos_token_id=self.tok.eot,
                max_new_tokens=180,
                no_repeat_ngram_size=4,
            )[0].tolist()
        # Keep only non-special text tokens (< eot)
        text_ids = [t for t in ids if t < self.tok.eot]
        return self.tok.decode(text_ids).strip()


TRAD_TO_SIMP = {
    "氣": "气", "閘": "闸", "壓": "压", "衝": "冲", "門": "门", "緩": "缓", "開": "开", "無": "无",
    "聽": "听", "見": "见", "鋼": "钢", "傳": "传", "來": "来", "擊": "击", "聲": "声", "誰": "谁",
    "霧": "雾", "傘": "伞", "進": "进", "東": "东", "後": "后", "過": "过", "簽": "签", "個": "个",
    "沒": "没", "帶": "带", "廳": "厅", "問": "问", "說": "说", "讓": "让", "媽": "妈", "驚": "惊",
    "動": "动", "還": "还", "場": "场", "遠": "远", "離": "离", "號": "号", "頭": "头", "邊": "边",
    "點": "点", "關": "关", "線": "线", "給": "给", "這": "这", "為": "为", "們": "们", "嗎": "吗",
    "裡": "里", "寫": "写", "貨": "货", "溫": "温", "燈": "灯", "網": "网", "錄": "录", "請": "请",
    "備": "备", "試": "试", "頻": "频", "對": "对", "準": "准", "長": "长", "換": "换", "實": "实",
    "際": "际", "雙": "双", "鎖": "锁", "機": "机", "電": "电", "話": "话", "體": "体", "徵": "征",
    "復": "复", "員": "员", "當": "当", "時": "时", "單": "单", "隻": "只", "藍": "蓝", "從": "从",
    "區": "区", "與": "与", "餘": "余", "響": "响", "護": "护", "兒": "儿", "童": "童", "親": "亲",
    "發": "发", "經": "经", "驗": "验", "證": "证", "詞": "词", "條": "条", "兩": "两", "點": "点",
    "艙": "舱", "軌": "轨", "際": "际", "緊": "紧", "張": "张", "臉": "脸", "眼": "眼", "淚": "泪",
    "輕": "轻", "緩": "缓", "總": "总", "會": "会", "學": "学", "塊": "块", "麵": "面", "歸": "归",
    "運": "运", "轉": "转", "聯": "联", "網": "网", "訊": "讯", "標": "标", "碼": "码", "層": "层",
}


def normalize_zh(s: str) -> str:
    s = "".join(TRAD_TO_SIMP.get(ch, ch) for ch in s)
    return re.sub(r"[^\u4e00-\u9fff0-9a-zA-Z]", "", s)


def compute_asr_similarity(ref_text: str, hyp_text: str) -> float:
    a = normalize_zh(ref_text)
    b = normalize_zh(hyp_text)
    if not a:
        return 1.0
    return SequenceMatcher(None, a, b).ratio()


def trim_silence(sig: np.ndarray, sr: int, thresh: float = 0.008) -> np.ndarray:
    if len(sig) == 0:
        return sig
    hop = max(1, int(0.015 * sr))
    n = len(sig) // hop
    if n == 0:
        return sig
    rms = np.sqrt(np.mean(sig[: n * hop].reshape(n, hop) ** 2, axis=1))
    idx = np.flatnonzero(rms > thresh)
    if len(idx) == 0:
        return sig
    a = max(0, int(idx[0] * hop - 0.045 * sr))
    b = min(len(sig), int((idx[-1] + 1) * hop + 0.12 * sr))
    out = sig[a:b].copy()
    fi = min(int(0.014 * sr), len(out) // 6)
    fo = min(int(0.045 * sr), len(out) // 4)
    if fi > 0:
        out[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if fo > 0:
        out[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return out


def estimate_f0_and_dynamics(sig: np.ndarray, sr: int, f0_min: float = 75.0, f0_max: float = 420.0) -> dict:
    hop, win = int(0.02 * sr), int(0.05 * sr)
    f0s = []
    frame_rms = []
    lo, hi = max(2, int(sr / f0_max)), max(3, int(sr / f0_min))
    for i in range(0, max(0, len(sig) - win), hop):
        seg = sig[i : i + win]
        r = float(np.sqrt(np.mean(seg**2)))
        frame_rms.append(r)
        if r < 0.022:
            continue
        seg0 = seg - float(np.mean(seg))
        ac = np.correlate(seg0, seg0, mode="full")[win - 1 :]
        if ac[0] <= 1e-9 or hi >= len(ac):
            continue
        pk = lo + int(np.argmax(ac[lo:hi]))
        if ac[pk] / ac[0] > 0.42:
            f0s.append(sr / pk)
    arr_r = np.array(frame_rms, dtype=np.float32) if frame_rms else np.zeros(1, dtype=np.float32)
    pause_ratio = float(np.mean(arr_r < 0.015))
    dyn_db = float(20.0 * np.log10((np.percentile(arr_r, 95) + 1e-6) / (np.percentile(arr_r, 25) + 1e-6)))
    return {
        "f0_med": round(float(np.median(f0s)), 1) if f0s else 0.0,
        "f0_iqr": round(float(np.percentile(f0s, 75) - np.percentile(f0s, 25)), 1) if len(f0s) >= 5 else 0.0,
        "pause_ratio": round(pause_ratio, 3),
        "dyn_db": round(min(dyn_db, 40.0), 1),
    }


def score_take(sig: np.ndarray, sr: int, ref_text: str, f0_range: tuple[float, float], whisper: LocalWhisperQC) -> dict:
    dur = len(sig) / float(sr)
    n_chars = max(1, len(normalize_zh(ref_text)))
    cps = n_chars / max(dur, 0.2)
    hyp = whisper.transcribe(sig, sr)
    sim = compute_asr_similarity(ref_text, hyp)
    has_wm = any(w in hyp for w in WATERMARK_BANNED)
    ac = estimate_f0_and_dynamics(sig, sr)
    f0 = ac["f0_med"]
    f0_ok = (f0_range[0] <= f0 <= f0_range[1]) if f0 > 0 else False

    # Natural acting pace in Chinese drama: 2.8 .. 5.8 chars/sec (emotional pauses are slower!)
    pace_pen = 0.0
    if cps < 2.2:
        pace_pen = (2.2 - cps) * 0.25
    elif cps > 6.2:
        pace_pen = (cps - 6.2) * 0.25

    f0_pen = 0.0 if f0_ok else 0.35
    # Reward genuine pause/breath modulation (10%-38% pause ratio) & pitch inflection (IQR 15-75 Hz)
    expressive_bonus = 0.0
    if 0.08 <= ac["pause_ratio"] <= 0.42:
        expressive_bonus += 0.08
    if 14.0 <= ac["f0_iqr"] <= 85.0:
        expressive_bonus += 0.06
    if has_wm or dur < 1.0 or dur > 22.0:
        total = -1.0
    else:
        total = round(sim - pace_pen - f0_pen + expressive_bonus, 4)

    return {
        "dur": round(dur, 2),
        "cps": round(cps, 2),
        "asr_text": hyp,
        "asr_sim": round(sim, 3),
        "f0_med": f0,
        "f0_iqr": ac["f0_iqr"],
        "f0_ok": f0_ok,
        "pause_ratio": ac["pause_ratio"],
        "dyn_db": ac["dyn_db"],
        "watermark": has_wm,
        "score": total,
    }


def synth_qwen3_vd(model, text: str, instruct: str, seed: int, temp: float = 0.65) -> tuple[np.ndarray, int]:
    mx.random.seed(seed)
    chunks, sr = [], 24000
    for res in model.generate_voice_design(
        text=text,
        instruct=instruct,
        language="Chinese",
        temperature=temp,
        top_p=0.88,
        repetition_penalty=1.08,
        max_tokens=1600,
    ):
        sr = int(res.sample_rate)
        chunks.append(np.array(res.audio, dtype=np.float32).reshape(-1))
    sig = np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)
    sig = trim_silence(sig, sr)
    pk = float(np.max(np.abs(sig))) or 1.0
    return (sig * (0.88 / pk)).astype(np.float32), sr


def synth_qwen3_base_clone(model, text: str, ref_wav: Path, ref_text: str, seed: int, temp: float = 0.65) -> tuple[np.ndarray, int]:
    mx.random.seed(seed)
    chunks, sr = [], 24000
    for res in model.generate(
        text=text,
        ref_audio=str(ref_wav),
        ref_text=ref_text,
        lang_code="chinese",
        temperature=temp,
        top_p=0.88,
        repetition_penalty=1.08,
        max_tokens=1600,
    ):
        sr = int(res.sample_rate)
        chunks.append(np.array(res.audio, dtype=np.float32).reshape(-1))
    sig = np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)
    sig = trim_silence(sig, sr)
    pk = float(np.max(np.abs(sig))) or 1.0
    return (sig * (0.88 / pk)).astype(np.float32), sr


def synth_voxcpm2(model, text: str, ref_wav: Path, ref_text: str, instruct: str, seed: int, cfg: float = 2.0) -> tuple[np.ndarray, int]:
    mx.random.seed(seed)
    chunks, sr = [], 48000
    # VoxCPM2 supports ref_audio (voice clone) + ref_text (prompt transcript)
    for res in model.generate(
        text=text,
        ref_audio=str(ref_wav),
        ref_text=ref_text,
        cfg_value=cfg,
        inference_timesteps=12,
        max_tokens=1600,
    ):
        sr = int(res.sample_rate)
        chunks.append(np.array(res.audio, dtype=np.float32).reshape(-1))
    sig = np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)
    sig = trim_silence(sig, sr)
    pk = float(np.max(np.abs(sig))) or 1.0
    return (sig * (0.88 / pk)).astype(np.float32), sr


def build_anchors_and_route_a(whisper: LocalWhisperQC) -> dict:
    ANCHOR_DIR.mkdir(parents=True, exist_ok=True)
    BENCH_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    print(f"\n[Route A] Loading {QWEN3_VD_ID} ...", flush=True)
    model = load_model(QWEN3_VD_ID)
    print(f"[Route A] Loaded in {time.time()-t0:.1f}s", flush=True)

    anchor_report = {}
    for cid, spec in CHARACTERS.items():
        wav_out = ANCHOR_DIR / f"{cid}.wav"
        print(f"\n=== Building Master Voice Anchor: {cid} ({spec['name']} / {spec['age_role']}) ===", flush=True)
        instruct = f"{spec['base_instruct']} {spec['anchor_emotion']}"
        best = None
        for k in range(5):
            sig, sr = synth_qwen3_vd(model, spec["anchor_text"], instruct, seed=spec["seed"] + k * 29, temp=0.58 + 0.05 * k)
            m = score_take(sig, sr, spec["anchor_text"], spec["f0_range"], whisper)
            print(f"  take {k+1}: score={m['score']:.3f} sim={m['asr_sim']:.2f} dur={m['dur']:.2f}s F0={m['f0_med']:.1f}Hz(ok={m['f0_ok']}) iqr={m['f0_iqr']} pause={m['pause_ratio']} | {m['asr_text']}", flush=True)
            if best is None or m["score"] > best[2]["score"]:
                best = (sig, sr, m)
        assert best is not None
        sf.write(str(wav_out), best[0], best[1], subtype="PCM_16")
        anchor_report[cid] = {"wav": str(wav_out), "sr": best[1], "text": spec["anchor_text"], **best[2]}
        print(f"  -> LOCKED ANCHOR {wav_out.name}: score={best[2]['score']:.3f} F0={best[2]['f0_med']}Hz", flush=True)

    (ANCHOR_DIR / "anchors_manifest.json").write_text(json.dumps(anchor_report, indent=2, ensure_ascii=False), encoding="utf-8")

    # Run Route A benchmark (3 takes per line, best selected)
    route_a_results = {}
    print("\n=== Benchmark Route A: Qwen3-TTS-1.7B-VoiceDesign-8bit ===", flush=True)
    for item in BENCHMARK_LINES:
        spec = CHARACTERS[item["char"]]
        instruct = f"{spec['base_instruct']} {item['emotion']}"
        best = None
        for k in range(3):
            sig, sr = synth_qwen3_vd(model, item["text"], instruct, seed=item["seed"] + k * 37, temp=0.62 + 0.04 * k)
            m = score_take(sig, sr, item["text"], spec["f0_range"], whisper)
            print(f"  [A/{item['id']}] take {k+1}: score={m['score']:.3f} sim={m['asr_sim']:.2f} dur={m['dur']:.2f}s F0={m['f0_med']}Hz iqr={m['f0_iqr']} pause={m['pause_ratio']} | {m['asr_text']}", flush=True)
            if best is None or m["score"] > best[2]["score"]:
                best = (sig, sr, m)
        wav_out = BENCH_DIR / f"routeA_qwen3vd_{item['id']}.wav"
        sf.write(str(wav_out), best[0], best[1], subtype="PCM_16")
        route_a_results[item["id"]] = {"wav": str(wav_out), "sr": best[1], **best[2]}

    del model
    mx.clear_cache()
    return {"anchors": anchor_report, "route_a": route_a_results}


def run_route_b_and_c(whisper: LocalWhisperQC, run_b: bool = True, run_c: bool = True) -> dict:
    anchors = json.loads((ANCHOR_DIR / "anchors_manifest.json").read_text(encoding="utf-8"))
    results = {}

    if run_b and (QWEN3_BASE_DIR / "config.json").exists():
        t0 = time.time()
        print(f"\n[Route B] Loading {QWEN3_BASE_DIR} ...", flush=True)
        model_b = load_model(str(QWEN3_BASE_DIR))
        print(f"[Route B] Loaded in {time.time()-t0:.1f}s", flush=True)
        rb = {}
        for item in BENCHMARK_LINES:
            spec = CHARACTERS[item["char"]]
            anc = anchors[item["char"]]
            best = None
            for k in range(3):
                sig, sr = synth_qwen3_base_clone(model_b, item["text"], Path(anc["wav"]), anc["text"], seed=item["seed"] + 100 + k * 37, temp=0.62 + 0.04 * k)
                m = score_take(sig, sr, item["text"], spec["f0_range"], whisper)
                print(f"  [B/{item['id']}] take {k+1}: score={m['score']:.3f} sim={m['asr_sim']:.2f} dur={m['dur']:.2f}s F0={m['f0_med']}Hz iqr={m['f0_iqr']} pause={m['pause_ratio']} | {m['asr_text']}", flush=True)
                if best is None or m["score"] > best[2]["score"]:
                    best = (sig, sr, m)
            wav_out = BENCH_DIR / f"routeB_qwen3clone_{item['id']}.wav"
            sf.write(str(wav_out), best[0], best[1], subtype="PCM_16")
            rb[item["id"]] = {"wav": str(wav_out), "sr": best[1], **best[2]}
        results["route_b"] = rb
        del model_b
        mx.clear_cache()

    if run_c and (VOXCPM2_DIR / "config.json").exists():
        t0 = time.time()
        print(f"\n[Route C] Loading {VOXCPM2_DIR} ...", flush=True)
        model_c = load_model(str(VOXCPM2_DIR))
        print(f"[Route C] Loaded in {time.time()-t0:.1f}s", flush=True)
        rc = {}
        for item in BENCHMARK_LINES:
            spec = CHARACTERS[item["char"]]
            anc = anchors[item["char"]]
            best = None
            for k in range(3):
                sig, sr = synth_voxcpm2(model_c, item["text"], Path(anc["wav"]), anc["text"], item["emotion"], seed=item["seed"] + 200 + k * 37, cfg=1.9 + 0.25 * k)
                m = score_take(sig, sr, item["text"], spec["f0_range"], whisper)
                print(f"  [C/{item['id']}] take {k+1}: score={m['score']:.3f} sim={m['asr_sim']:.2f} dur={m['dur']:.2f}s F0={m['f0_med']}Hz iqr={m['f0_iqr']} pause={m['pause_ratio']} | {m['asr_text']}", flush=True)
                if best is None or m["score"] > best[2]["score"]:
                    best = (sig, sr, m)
            wav_out = BENCH_DIR / f"routeC_voxcpm2_{item['id']}.wav"
            sf.write(str(wav_out), best[0], best[1], subtype="PCM_16")
            rc[item["id"]] = {"wav": str(wav_out), "sr": best[1], **best[2]}
        results["route_c"] = rc
        del model_c
        mx.clear_cache()

    return results


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["anchors_and_a", "b_only", "c_only", "b_and_c", "all"], default="all")
    args = ap.parse_args()

    whisper = LocalWhisperQC()
    rep_path = BENCH_DIR / "benchmark_report.json"
    rep = json.loads(rep_path.read_text(encoding="utf-8")) if rep_path.exists() else {}

    if args.phase in ("anchors_and_a", "all"):
        rep.update(build_anchors_and_route_a(whisper))
        rep_path.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")

    if args.phase in ("c_only", "b_and_c", "all"):
        rep.update(run_route_b_and_c(whisper, run_b=(args.phase != "c_only"), run_c=True))
        rep_path.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")

    if args.phase == "b_only":
        rep.update(run_route_b_and_c(whisper, run_b=True, run_c=False))
        rep_path.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nBenchmark phase '{args.phase}' saved -> {rep_path}")


if __name__ == "__main__":
    main()
