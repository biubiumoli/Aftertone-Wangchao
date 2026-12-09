#!/usr/bin/env python3
"""Generate genuinely emotional, acted Mandarin cinema voiceover for ALL 8 AFTERTONE v1.4 films
locally on Apple Silicon (M5 Pro) using Qwen3-TTS-12Hz-1.7B-VoiceDesign-8bit!

Zero "视频由AI生成" watermark, zero flat broadcast tone, 100% per-sentence WAVs so subtitles
are mathematically locked to 0.00 ms!
"""
from __future__ import annotations

import os
from pathlib import Path
import json
import time
from pathlib import Path

import mlx.core as mx
import numpy as np
import soundfile as sf
from mlx_audio.tts.utils import load_model

MODEL_ID = "mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-8bit"
OUT_DIR = (Path(os.environ.get("AFTERTONE_CINEMA_DIR", str(Path(__file__).resolve().parent.parent / "Saved/Cinema"))) / "audio/qwen3_v14")
OUT_DIR.mkdir(parents=True, exist_ok=True)

BASE_VOICE = (
    "32岁中国女性电影第一人称独白，声线低沉温润略带沙哑与克制，"
    "咬字自然柔和，带真实呼吸停顿和电影叙事张力，绝无播音腔，绝不机械。"
)

# Every film's spoken protagonist narration beats (paired with real in-game character voices in mastering!)
SCRIPTS: dict[str, list[tuple[str, str, str]]] = {
    "intro": [
        # (seg_id, text, emotion_direction)
        ("s01", "七天前，港务局签发望潮号封存令。工单只让我独自靠泊，拆回通讯信标。", "声音压低而冷静，带着近地轨道独行时的孤寂与轻微疲惫，语速自然流畅。"),
        ("s02", "近地轨道四百二十公里。对接环稳稳咬合，锁扣合拢。", "沉稳克制，像在太空舱里低声记录，带着屏息凝神的临场感。"),
        ("s03", "可他们偏偏派了我——三年前曾在这座站里值班的旧报务员。", "语气忽然放软，藏着三年未曾说出口的牵挂与一丝隐隐的愧疚。"),
        ("s04", "气闸加压平衡，封存门缓缓滑开。如果望潮号上真的空无一人……", "压低嗓音，语速稍缓，带着幽暗舱室里的悬疑张力与轻微颤意。"),
        ("s05", "那隔着钢板传来的敲击声，又是谁？", "几乎像气声般的轻问，充满震惊与不敢置信的情绪起伏。"),
    ],
    "allhands": [
        ("s01", "脱轨点火，防热盾切入东海上空的大气层。这一趟，我们带回了所有还能带走的人。", "从紧绷转为深沉的释怀，语气温暖坚定，带着穿越火海后的真挚感情。"),
        ("s02", "晨光破开海雾，三顶降落伞落进东海。回收船汽笛响起的时候，舱里终于有人松开了手。", "声音轻柔舒展，带着黎明重逢的感动与眼眶微热的柔和哽咽。"),
        ("s03", "梁秋最后一个跨过气密线，最矮的孩子接过笔。八个人，八个签名，一个没少。", "极度温柔而笃定，最后一句微微放慢、满怀欣慰与暖意。"),
    ],
    "lifeline": [
        ("s01", "返航点火启动。你把梁秋和外圈三个孩子带上了逃生艇，隔舱里，还有三个孩子在等下一班船。", "声音低沉克制，带着做出艰难抉择后的沉重与温柔牵挂。"),
        ("s02", "舷窗凝满白雾。梁秋把四只手逐一印在玻璃上，又在旁边呵出三团白气。", "语气温柔细腻，带着令人鼻酸的心疼与画面感，轻轻停顿。"),
        ("s03", "东海晨光亮起时，没人舍得擦去窗上的雾。因为轨道上，还有三盏没熄的灯。", "声音轻而悠长，藏着不舍与守望的余韵，满怀真情。"),
    ],
    "nursery": [
        ("s01", "泵房失压之前，你守住了第七苗圃。岑遥带着六个孩子登艇，而梁秋，留在了水井另一头。", "语调低缓沉痛，带着忍住泪意的克制与深深的敬意。"),
        ("s02", "返回舱落进黎明的东海。你把艇尾的示廓灯一直开着，一路亮进回收港。", "柔和而微带叹息，像轻声念着一封写给未归者的信。"),
        ("s03", "清晨的候船厅排开六把小折椅。小穗在门边留了盏灯，她说，梁老师回来要找我们。", "声音温软心酸，提到小穗的话时温柔发亮，充满人情温度。"),
    ],
    "public": [
        ("s01", "外环高增益天线锁定东亚海岸线。未经删节的事故母盘，传遍十二座近岸港口。", "沉着有力，带着破釜沉舟的勇气与逐渐升腾的坚定感。"),
        ("s02", "第二天清晨，码头不再循环那句谎言。磁带倒回十七分钟，所有人终于听清了孩子的声音。", "语气清晰而动情，带着真相大白时的震撼与沉甸甸的释然。"),
        ("s03", "港务署紧急取消封存令，第二艘搜救火箭刺破晨雾点火升空。这一次，再没人能假装听不见。", "情绪昂扬而克制，最后一句斩钉截铁，充满希望与力量。"),
    ],
    "redacted": [
        ("s01", "你抹去六个孩子的真名，把铁证公之于众，把真实坐标悄然送进封闭救援频道。", "声音低稳温柔，带着冷静守护与深思熟虑的担当。"),
        ("s02", "黎明时分，复搜火箭刺破海雾升空。公用收音机播完事故铁证，里面没有一个孩子的名字。", "沉静舒展，带着如释重负的安慰与克制的温柔。"),
        ("s03", "三周后，一封没有寄件地址的平安信寄进电台。信封边按着六种颜色的小指印，里面画着一条白鲸。", "嘴角带笑般轻柔温暖，娓娓道来，尾音柔和明朗。"),
    ],
    "ferrynursery": [
        ("s01", "你把最后一次外环电容押给潮汛号。陆禾亮起左舷绿灯，稳稳贴近第七苗圃。", "声音先紧后松，带着轨道暗夜中看见绿灯亮起时的惊喜与信任。"),
        ("s02", "六个小小的身影顺着软梯跨进货驳。你的耳机里，留下六声清清楚楚的报数。", "语气温暖舒缓，藏着安心落泪般的真切感动。"),
        ("s03", "天亮时，六个孩子平安站在东海的晨光里。小穗按住录着陆禾笑声的磁带说，这段别擦。", "温柔明朗，带着清晨海风般的轻松与会心微暖。"),
    ],
    "ferrywell": [
        ("s01", "你点亮右舷引航灯。潮汛号的探照灯光束切开轨道黑暗，把救生缆绳送进检修井。", "沉稳凝重，带着暗夜救援时的紧迫感与一线光亮的希望。"),
        ("s02", "第一个上船的拧干湿透的工装，梁秋接过话筒，把第七苗圃的坐标慢慢念了两遍。", "语气真诚恳切，带着劫后余生却仍挂念孩子的厚重感情。"),
        ("s03", "天刚蒙蒙亮，下一班搜救船已沿着坐标启程。梁秋按住绳结说，留着，等孩子们回来还要考他们。", "先沉后暖，最后一句温柔坚定，充满未完的约定与希望。"),
    ],
}


def trim_silence(sig: np.ndarray, sr: int, thresh: float = 0.010) -> np.ndarray:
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
    a = max(0, int(idx[0] * hop - 0.04 * sr))
    b = min(len(sig), int((idx[-1] + 1) * hop + 0.10 * sr))
    out = sig[a:b].copy()
    # Gentle edge fade
    fi = min(int(0.015 * sr), len(out) // 6)
    fo = min(int(0.045 * sr), len(out) // 4)
    if fi > 0:
        out[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if fo > 0:
        out[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return out


def synth_one(model, text: str, emotion: str, seed: int) -> tuple[np.ndarray, int]:
    instruct = f"{BASE_VOICE} {emotion}"
    # Retry up to 3 times if generation is unexpectedly short or empty
    for attempt in range(3):
        mx.random.seed(seed + attempt * 17)
        chunks = []
        sr = 24000
        for res in model.generate_voice_design(
            text=text,
            instruct=instruct,
            language="Chinese",
            temperature=0.65,
            top_p=0.88,
            repetition_penalty=1.08,
            max_tokens=1600,
        ):
            sr = int(res.sample_rate)
            arr = np.array(res.audio, dtype=np.float32).reshape(-1)
            chunks.append(arr)
        sig = np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)
        sig = trim_silence(sig, sr)
        dur = len(sig) / float(sr)
        rms = float(np.sqrt(np.mean(sig**2))) if len(sig) else 0.0
        # Sanity bounds: Chinese speech ~4-6 chars/sec, allow generous 1.4s..13.5s
        if dur >= 1.4 and dur <= 14.0 and rms > 0.018:
            pk = float(np.max(np.abs(sig))) or 1.0
            sig = sig * (0.88 / pk)
            return sig, sr
        print(f"    retry {attempt+1} (dur={dur:.2f}s rms={rms:.4f})")
    raise RuntimeError(f"Failed to synthesize valid audio for: {text}")


def main() -> None:
    t0 = time.time()
    print(f"Loading {MODEL_ID} on Apple Silicon Metal...")
    model = load_model(MODEL_ID)
    print(f"Model loaded in {time.time() - t0:.1f}s!")

    manifest: dict[str, list[dict]] = {}
    base_seed = 202605

    for f_idx, (fid, lines) in enumerate(SCRIPTS.items()):
        fdir = OUT_DIR / fid
        fdir.mkdir(parents=True, exist_ok=True)
        manifest[fid] = []
        print(f"\n=== Synthesizing emotional Qwen3-TTS VO: {fid} ({len(lines)} lines) ===")
        for l_idx, (sid, text, emotion) in enumerate(lines):
            wav_path = fdir / f"{sid}.wav"
            # Use a consistent voice seed offset per line
            sig, sr = synth_one(model, text, emotion, seed=base_seed + f_idx * 100 + l_idx * 7)
            sf.write(str(wav_path), sig, sr, subtype="PCM_16")
            dur = round(len(sig) / float(sr), 3)
            rms = round(float(np.sqrt(np.mean(sig**2))), 4)
            print(f"  [{fid}/{sid}] {dur:5.2f}s (rms={rms:.4f})  {text}")
            manifest[fid].append({"id": sid, "wav": str(wav_path), "dur": dur, "sr": sr, "text": text})

    mpath = OUT_DIR / "manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nALL 8 FILMS EMOTIONAL QWEN3-TTS VO COMPLETE in {time.time() - t0:.1f}s -> {mpath}")


if __name__ == "__main__":
    main()
