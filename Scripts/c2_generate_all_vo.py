#!/usr/bin/env python3
"""C2 Full Expressive Voice Production Pipeline (OpenBMB/VoxCPM2 BF16 48 kHz + Locked 6-Cast Anchors).

Generates >= 3 takes per line across:
  - All 26 cinema protagonist narration lines (intro + 7 endings, preserving C1 hard-sci-fi terms)
  - 3 dedicated clean cinema character cameos (Cen Yao, Liang Qiu, Lao Yan)
  - All 17 spoken in-game character voice cues (matching C++ dialogue & Clinic Master Sequence windows)
  - All 8 spoken in-game radio / tape broadcast parts (91.4 / 96.8 / 101.2 / 106.6 MHz + station PAs)

Every take is QC-scored with local openai/whisper-small (MPS) ASR similarity, F0 pitch band compliance,
duration bounds, pause/breath expressivity, and anti-watermark guard. Supports clean checkpoint resume.
"""
from __future__ import annotations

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
import transformers
from mlx_audio.tts.utils import load_model
from mlx_whisper.tokenizer import get_tokenizer
from scipy.signal import resample_poly
from transformers import WhisperFeatureExtractor, WhisperForConditionalGeneration

# Avoid interactive trust_remote_code prompt when mlx_audio calls AutoTokenizer.from_pretrained
_orig_from_pretrained = transformers.AutoTokenizer.from_pretrained


def _patched_from_pretrained(*args, **kwargs):
    kwargs.setdefault("trust_remote_code", True)
    return _orig_from_pretrained(*args, **kwargs)


transformers.AutoTokenizer.from_pretrained = _patched_from_pretrained

UE_ROOT = Path(__file__).resolve().parent.parent
C2_DIR = UE_ROOT / "Saved/V40/C2_Audio"
ANCHOR_DIR = C2_DIR / "anchors"
RAW_VO_DIR = C2_DIR / "raw_vo"
VOXCPM2_DIR = C2_DIR / "models/VoxCPM2"

WATERMARK_BANNED = ("视频由AI", "由AI生成", "人工智能生成", "由人工智能")

F0_BOUNDS = {
    "acheng": (155.0, 248.0),
    "cenyao": (160.0, 255.0),
    "liangqiu": (145.0, 238.0),
    "xiaosui": (245.0, 410.0),
    "luhe": (175.0, 268.0),
    "laoyan": (82.0, 158.0),
}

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
    "區": "区", "與": "与", "餘": "余", "響": "响", "護": "护", "兒": "儿", "發": "发", "經": "经",
    "驗": "验", "證": "证", "詞": "词", "條": "条", "兩": "两", "艙": "舱", "軌": "轨", "緊": "紧",
    "張": "张", "臉": "脸", "眼": "眼", "淚": "泪", "輕": "轻", "總": "总", "會": "会", "學": "学",
    "塊": "块", "麵": "面", "歸": "归", "運": "运", "轉": "转", "聯": "联", "訊": "讯", "標": "标",
    "碼": "码", "層": "层", "劃": "划", "買": "买", "熱": "热", "滅": "灭", "謝": "谢", "畫": "画",
    "繩": "绳", "凍": "冻", "啟": "启", "風": "风", "級": "级", "調": "调", "歡": "欢", "鯨": "鲸",
}


def normalize_zh(s: str) -> str:
    s = "".join(TRAD_TO_SIMP.get(ch, ch) for ch in s)
    return re.sub(r"[^\u4e00-\u9fff0-9a-zA-Z]", "", s)


# Complete production table: (id, category, char, text, (min_dur, max_dur), seed)
PRODUCTION_LINES: list[tuple[str, str, str, str, tuple[float, float], int]] = [
    # --- A. 26 Cinema Protagonist Narration Lines (all A-Cheng) ---
    ("cinema_intro_s01", "cinema", "acheng", "七天前，港务局签发望潮号封存令。工单只让我独自靠泊，拆回通讯信标。", (5.5, 11.5), 60101),
    ("cinema_intro_s02", "cinema", "acheng", "近地轨道四百二十公里。对接环稳稳咬合，锁扣合拢。", (4.0, 8.8), 60102),
    ("cinema_intro_s03", "cinema", "acheng", "可他们偏偏派了我——三年前曾在这座站里值班的旧报务员。", (4.5, 9.2), 60103),
    ("cinema_intro_s04", "cinema", "acheng", "气闸加压平衡，封存门缓缓滑开。如果望潮号上真的空无一人……", (5.2, 10.5), 60104),
    ("cinema_intro_s05", "cinema", "acheng", "那隔着钢板传来的敲击声，又是谁？", (2.4, 5.8), 60105),

    ("cinema_allhands_s01", "cinema", "acheng", "脱轨点火，防热盾切入东海上空的大气层。这一趟，我们带回了所有还能带走的人。", (6.0, 12.2), 60201),
    ("cinema_allhands_s02", "cinema", "acheng", "晨光破开海雾，三顶降落伞落进东海。回收船汽笛响起的时候，舱里终于有人松开了手。", (6.2, 12.8), 60202),
    ("cinema_allhands_s03", "cinema", "acheng", "梁秋最后一个跨过气密线，最矮的孩子接过笔。八个人，八个签名，一个没少。", (5.8, 11.8), 60203),

    ("cinema_lifeline_s01", "cinema", "acheng", "返航点火启动。你把梁秋和外圈三个孩子带上了逃生艇，隔舱里，还有三个孩子在等下一班船。", (6.5, 13.0), 60301),
    ("cinema_lifeline_s02", "cinema", "acheng", "舷窗凝满白雾。梁秋把四只手逐一印在玻璃上，又在旁边呵出三团白气。", (5.5, 11.5), 60302),
    ("cinema_lifeline_s03", "cinema", "acheng", "东海晨光亮起时，没人舍得擦去窗上的雾。因为轨道上，还有三盏没熄的灯。", (5.8, 11.8), 60303),

    ("cinema_nursery_s01", "cinema", "acheng", "泵房失压之前，你守住了第七苗圃。岑遥带着六个孩子登艇，而梁秋，留在了水井另一头。", (6.2, 12.8), 60401),
    ("cinema_nursery_s02", "cinema", "acheng", "返回舱落进黎明的东海。你把艇尾的示廓灯一直开着，一路亮进回收港。", (5.2, 11.0), 60402),
    ("cinema_nursery_s03", "cinema", "acheng", "清晨的候船厅排开六把小折椅。小穗在门边留了盏灯，她说，梁老师回来要找我们。", (6.0, 12.2), 60403),

    ("cinema_public_s01", "cinema", "acheng", "外环高增益天线锁定东亚海岸线。未经删节的事故母盘，传遍十二座近岸港口。", (5.8, 11.8), 60501),
    ("cinema_public_s02", "cinema", "acheng", "第二天清晨，码头不再循环那句谎言。磁带倒回十七分钟，所有人终于听清了孩子的声音。", (6.2, 12.8), 60502),
    ("cinema_public_s03", "cinema", "acheng", "港务署紧急取消封存令，第二艘搜救火箭刺破晨雾点火升空。这一次，再没人能假装听不见。", (6.5, 13.0), 60503),

    ("cinema_redacted_s01", "cinema", "acheng", "你抹去六个孩子的真名，把铁证公之于众，把真实坐标悄然送进封闭救援频道。", (5.8, 12.0), 60601),
    ("cinema_redacted_s02", "cinema", "acheng", "黎明时分，复搜火箭刺破海雾升空。公用收音机播完事故铁证，里面没有一个孩子的名字。", (6.2, 12.6), 60602),
    ("cinema_redacted_s03", "cinema", "acheng", "三周后，一封没有寄件地址的平安信寄进电台。信封边按着六种颜色的小指印，里面画着一条白鲸。", (6.8, 13.8), 60603),

    ("cinema_ferrynursery_s01", "cinema", "acheng", "你把最后一次外环电容押给潮汛号。陆禾亮起左舷绿灯，稳稳贴近第七苗圃。", (5.5, 11.5), 60701),
    ("cinema_ferrynursery_s02", "cinema", "acheng", "六个小小的身影顺着软梯跨进货驳。你的耳机里，留下六声清清楚楚的报数。", (5.5, 11.5), 60702),
    ("cinema_ferrynursery_s03", "cinema", "acheng", "天亮时，六个孩子平安站在东海的晨光里。小穗按住录着陆禾笑声的磁带说，这段别擦。", (6.2, 12.8), 60703),

    ("cinema_ferrywell_s01", "cinema", "acheng", "你点亮右舷引航灯。潮汛号的探照灯光束切开轨道黑暗，把救生缆绳送进检修井。", (5.8, 11.8), 60801),
    ("cinema_ferrywell_s02", "cinema", "acheng", "第一个上船的拧干湿透的工装，梁秋接过话筒，把第七苗圃的坐标慢慢念了两遍。", (5.8, 12.2), 60802),
    ("cinema_ferrywell_s03", "cinema", "acheng", "天刚蒙蒙亮，下一班搜救船已沿着坐标启程。梁秋按住绳结说，留着，等孩子们回来还要考他们。", (6.8, 13.8), 60803),

    # --- B. 3 Dedicated Clean Cinema Character Cameos ---
    ("cameo_meet", "cameo", "cenyao", "阿澄？真是你。", (1.4, 3.6), 61001),
    ("cameo_nursery", "cameo", "liangqiu", "一共是六个。最小的那个，走路会往左偏。", (3.2, 6.2), 61002),
    ("cameo_port_witness", "cameo", "laoyan", "别挂。我把船叫醒。", (1.6, 3.8), 61003),

    # --- C. 17 Spoken In-Game Character Voice Cues ---
    ("wake_call", "voice", "acheng", "听得见吗？我是阿澄。", (1.5, 2.9), 62001),
    ("awake", "voice", "cenyao", "别走……让我缓口气。", (1.8, 3.4), 62002),
    ("buoy", "voice", "acheng", "望潮号，全员撤离。", (1.6, 3.2), 62003),
    ("meet", "voice", "cenyao", "阿澄？真是你。孩子们呢？这里还有六个孩子。名单上找不着他们……是我把他们写成了六箱货。你耳机上的红灯，你在录？", (9.5, 14.2), 62004),
    ("promise", "voice", "cenyao", "灭了……谢谢。他们在第七苗圃。从泵房走。看见地上的白线，别踩啊。小穗画的，她说那是河。", (8.5, 14.2), 62005),
    ("record", "voice", "cenyao", "开着吧。我叫岑遥，望潮号的轮机工程师。名单是我改的。要签字，找我。孩子的名字，别录。走，泵房那边能过去。", (10.0, 15.6), 62006),
    ("confide", "voice", "cenyao", "梁秋总把面包掰开，说中间这块才好吃。孩子们学会以后，我就再没吃过完整一片。", (6.0, 10.2), 62007),
    ("testimony", "voice", "cenyao", "你留着那份证词。轮到我说话时，别让他们把我也剪掉。", (3.8, 6.4), 62008),
    ("line", "voice", "cenyao", "救生柜，黄把手，拿双锁那根。她在水里待久了，手指使不上劲。", (5.2, 9.6), 62009),
    ("shoes", "voice", "cenyao", "她爬出井口时先问我鞋在不在。那双鞋是孩子们凑钱买的。我们得把买鞋的人也带回去。", (5.8, 9.4), 62010),
    ("lu_confession", "voice", "luhe", "我按的。港里要带走没床位的孩子，我女儿也在里头。我放了你的演习带，想拖到自己靠站。我没想到，搜救船听见报零，真就掉头了。阿澄，这些话，你要我当着谁的面再说一遍？", (13.0, 23.5), 62011),
    ("lu_cargo", "voice", "luhe", "行。我的备用气够装两瓶。上回我让人走了。这回有人接住这两瓶，我才走。你替我讨个收货灯号，艇坞那头看得见我。", (8.0, 14.5), 62012),
    ("port_witness", "voice", "laoyan", "别挂。我把船叫醒。你们找一张当晚还在舱内交货的底联，医疗、货运两边各存了一份。离港时在乘员单上签字，我才能下令出航。", (9.0, 16.0), 62013),
    ("m3_lock", "voice", "cenyao", "慢点。两边的压力还没平。你现在开，最后这点气也跑了。", (4.0, 8.2), 62014),
    ("m3_last", "voice", "cenyao", "左管通井底，右管通孩子们睡觉的地方。保压灯亮一次，只够打开一边。", (5.5, 11.2), 62015),
    ("m3_well", "voice", "liangqiu", "我还能撑住。别顺缆绳滑下来。", (2.2, 5.4), 62016),
    ("m3_nursery", "voice", "liangqiu", "一共是六个。最小的那个，走路会往左偏。", (3.0, 6.4), 62017),

    # --- D. 8 Spoken In-Game Radio & Tape Broadcast Parts ---
    ("clinic_radio", "radio", "laoyan", "复温解冻程序已启动，生命体征正在恢复。", (3.0, 6.8), 63001),
    ("radio_dock", "radio", "laoyan", "东海回收港，东北风四到五级，近地轨道过境窗口零点十二分至零点二十一分，请各转运站留意补给舱调度。", (7.5, 14.5), 63002),
    ("radio_commons", "radio", "luhe", "潮汛号呼叫望潮号，左舷灯常亮，重复，左舷灯常亮——我们不走。", (4.5, 9.5), 63003),
    ("radio_garden_child", "radio", "xiaosui", "一、二、三、四、五……哎呀，又唱跑调啦！", (3.2, 7.5), 63004),
    ("radio_garden_liang", "radio", "liangqiu", "没关系，咱们再来一遍。", (1.6, 4.2), 63005),
    ("radio_cradle", "radio", "cenyao", "逃生艇本地回路已接入，返航乘员记录等待提交。", (3.5, 7.5), 63006),
    ("radio_antenna", "radio", "liangqiu", "这里是第七苗圃……六个孩子还在……请不要报零……", (4.0, 8.8), 63007),
    ("radio_lift", "radio", "laoyan", "货梯主电源已恢复，执勤档案转入人工接管。", (3.2, 7.0), 63008),
]


class LocalWhisperQC:
    def __init__(self) -> None:
        snaps = glob.glob(os.path.expanduser("~/.cache/huggingface/hub/models--openai--whisper-small/snapshots/*"))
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
        g = gcd(sr, 16000)
        sig16 = resample_poly(sig, 16000 // g, sr // g).astype(np.float32) if sr != 16000 else sig.astype(np.float32)
        inp = self.fe(sig16, sampling_rate=16000, return_tensors="pt").input_features.to(self.device)
        with torch.no_grad():
            ids = self.model.generate(
                inp, decoder_input_ids=self.prefix, eos_token_id=self.tok.eot, max_new_tokens=200, no_repeat_ngram_size=4
            )[0].tolist()
        return self.tok.decode([t for t in ids if t < self.tok.eot]).strip()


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
    a = max(0, int(idx[0] * hop - 0.040 * sr))
    b = min(len(sig), int((idx[-1] + 1) * hop + 0.120 * sr))
    out = sig[a:b].copy()
    fi = min(int(0.012 * sr), len(out) // 6)
    fo = min(int(0.040 * sr), len(out) // 4)
    if fi > 0:
        out[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if fo > 0:
        out[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return out


def est_f0_and_pause(sig: np.ndarray, sr: int) -> tuple[float, float, float]:
    hop, win = int(0.02 * sr), int(0.05 * sr)
    f0s, rlist = [], []
    lo, hi = max(2, int(sr / 430.0)), max(3, int(sr / 75.0))
    for i in range(0, max(0, len(sig) - win), hop):
        seg = sig[i : i + win]
        r = float(np.sqrt(np.mean(seg**2)))
        rlist.append(r)
        if r < 0.020:
            continue
        s0 = seg - float(np.mean(seg))
        ac = np.correlate(s0, s0, mode="full")[win - 1 :]
        if ac[0] <= 1e-9 or hi >= len(ac):
            continue
        pk = lo + int(np.argmax(ac[lo:hi]))
        if ac[pk] / ac[0] > 0.42:
            f0s.append(sr / pk)
    f0_med = float(np.median(f0s)) if f0s else 0.0
    f0_iqr = float(np.percentile(f0s, 75) - np.percentile(f0s, 25)) if len(f0s) >= 5 else 0.0
    pause_r = float(np.mean(np.array(rlist) < 0.015)) if rlist else 0.0
    return round(f0_med, 1), round(f0_iqr, 1), round(pause_r, 3)


def synth_voxcpm2(model, text: str, ref_wav: Path, ref_text: str, seed: int, cfg: float) -> tuple[np.ndarray, int]:
    mx.random.seed(seed)
    chunks, sr = [], 48000
    for res in model.generate(
        text=text,
        ref_audio=str(ref_wav),
        ref_text=ref_text,
        cfg_value=cfg,
        inference_timesteps=12,
        max_tokens=2200,
    ):
        sr = int(res.sample_rate)
        chunks.append(np.array(res.audio, dtype=np.float32).reshape(-1))
    sig = np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)
    sig = trim_silence(sig, sr)
    pk = float(np.max(np.abs(sig))) or 1.0
    return (sig * (0.88 / pk)).astype(np.float32), sr


def main() -> None:
    RAW_VO_DIR.mkdir(parents=True, exist_ok=True)
    anchors = json.loads((ANCHOR_DIR / "anchors_manifest.json").read_text(encoding="utf-8"))
    manifest_path = RAW_VO_DIR / "production_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}

    t_start = time.time()
    print("[C2 VO] Loading local Whisper small QC...", flush=True)
    whisper = LocalWhisperQC()
    print(f"[C2 VO] Loading OpenBMB/VoxCPM2 48 kHz BF16 on Metal...", flush=True)
    model = load_model(str(VOXCPM2_DIR))
    print(f"[C2 VO] Models ready in {time.time() - t_start:.1f}s! Synthesizing {len(PRODUCTION_LINES)} lines (3 takes each)...", flush=True)

    for idx, (lid, cat, char, text, (dmin, dmax), seed) in enumerate(PRODUCTION_LINES, 1):
        wav_path = RAW_VO_DIR / f"{lid}.wav"
        if lid in manifest and wav_path.exists() and manifest[lid].get("asr_sim", 0) >= 0.72 and not manifest[lid].get("watermark", False):
            print(f"  [{idx:02d}/{len(PRODUCTION_LINES)}] SKIP cached {lid} (dur={manifest[lid]['dur']}s sim={manifest[lid]['asr_sim']})", flush=True)
            continue

        anc = anchors[char]
        f0_lo, f0_hi = F0_BOUNDS[char]
        best = None
        cfgs = [1.95, 2.15, 2.35, 1.85, 2.50]

        for take in range(5):
            # Generate 3 takes minimum; take 4 & 5 only if none of first 3 achieved high quality
            if take >= 3 and best is not None and best[2]["asr_sim"] >= 0.80 and best[2]["dur_ok"] and best[2]["f0_ok"]:
                break
            sig, sr = synth_voxcpm2(model, text, Path(anc["wav"]), anc["text"], seed=seed + take * 43, cfg=cfgs[take])
            dur = round(len(sig) / float(sr), 3)
            hyp = whisper.transcribe(sig, sr)
            sim = round(SequenceMatcher(None, normalize_zh(text), normalize_zh(hyp)).ratio(), 3)
            has_wm = any(w in hyp for w in WATERMARK_BANNED)
            f0_med, f0_iqr, pause_r = est_f0_and_pause(sig, sr)
            f0_ok = (f0_lo <= f0_med <= f0_hi) if f0_med > 0 else False
            dur_ok = (dmin <= dur <= dmax)

            dur_pen = 0.0
            if dur < dmin:
                dur_pen = min(0.5, (dmin - dur) * 0.25)
            elif dur > dmax:
                dur_pen = min(0.5, (dur - dmax) * 0.18)
            f0_pen = 0.0 if f0_ok else 0.30
            exp_bonus = (0.06 if 0.08 <= pause_r <= 0.45 else 0.0) + (0.05 if 12.0 <= f0_iqr <= 95.0 else 0.0)
            score = -1.0 if (has_wm or dur < 0.9) else round(sim - dur_pen - f0_pen + exp_bonus, 4)
            meta = {
                "id": lid, "category": cat, "char": char, "text": text, "wav": str(wav_path),
                "sr": sr, "dur": dur, "dur_ok": dur_ok, "asr_text": hyp, "asr_sim": sim,
                "f0_med": f0_med, "f0_iqr": f0_iqr, "f0_ok": f0_ok, "pause_ratio": pause_r,
                "watermark": has_wm, "take": take + 1, "score": score,
            }
            if best is None or score > best[2]["score"]:
                best = (sig, sr, meta)

        assert best is not None
        sf.write(str(wav_path), best[0], best[1], subtype="PCM_16")
        m = best[2]
        manifest[lid] = m
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        print(
            f"  [{idx:02d}/{len(PRODUCTION_LINES)}] {lid:24s} ({char:8s}) take={m['take']} "
            f"dur={m['dur']:5.2f}s(ok={m['dur_ok']}) F0={m['f0_med']:5.1f}Hz(ok={m['f0_ok']}) "
            f"sim={m['asr_sim']:.2f} score={m['score']:.3f} | {m['asr_text']}",
            flush=True,
        )

    elapsed = time.time() - t_start
    print(f"\n[C2 VO] ALL {len(PRODUCTION_LINES)} LINES COMPLETE in {elapsed:.1f}s -> {manifest_path}", flush=True)


if __name__ == "__main__":
    main()
