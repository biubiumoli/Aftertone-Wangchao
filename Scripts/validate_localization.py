#!/usr/bin/env python3
"""
AftertoneUE C1 Bilingual Localization Extractor & Validator.

Modes:
  --extract-batches <out_dir>  Extract ALL unique canonical Chinese strings from Source/AftertoneUE/*.cpp
                               into 6 clean thematic JSON slices ready for literary translation.
  --merge-batches <in_dir>     Merge translated batch JSON files into Content/Localization/en.json.
  --validate                   Strict CI gate:
                                 1. 100% coverage of all active CJK literals in Source/AftertoneUE/*.cpp
                                 2. 100% Printf format-specifier parity (%d, %u, %s, %.1f, %+.0f, %%, etc.)
                                 3. Zero stray CJK characters inside English values in Content/Localization/en.json
                                 4. Zero empty English values & reports any unused keys
"""
import argparse
import glob
import json
import os
import re
import sys

REPO = "/Users/luolingrui/codex_project/AftertoneUE"
SRC_DIR = os.path.join(REPO, "Source", "AftertoneUE")
EN_JSON = os.path.join(REPO, "Content", "Localization", "en.json")

CJK_RE = re.compile(r'[\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uffef]')
# Only genuine CJK ideographs trigger extraction (fullwidth punctuation alone without ideographs like "｜" or "·" is checked carefully)
IDEO_RE = re.compile(r'[\u4e00-\u9fff]')
PRINTF_SPEC_RE = re.compile(r'%(?:%|[-+0 #]*(?:\d+|\*)?(?:\.(?:\d+|\*))?(?:ll|hh|l|h|z|t)?[diuoxXfFeEgGaAcspn])')

# Exact strings intentionally excluded from English translation
EXACT_SKIP = {
    "简体中文",
    "● 简体中文",
    "语言 / Language",
    "轨道浮标",
    "通讯浮标",
    "浮标",
    "信标",
    "轨道信标",
    "通讯信标",
    "UV 取证 // %s",
    "UV 取证 // ",
    "声纹收录 · ",
}

# Purely punctuational / bracketed templates we still want translated cleanly in EN
PUNCT_KEYS_KEEP = {
    "「%s」",
    "《%s》",
}

def strip_comments_preserving_lines(src: str) -> str:
    """Replace // and /* */ comments with spaces while keeping line breaks and string literals intact."""
    out = []
    i = 0
    n = len(src)
    in_str = False
    in_chr = False
    while i < n:
        ch = src[i]
        if in_str:
            out.append(ch)
            if ch == '\\' and i + 1 < n:
                out.append(src[i + 1])
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
        elif in_chr:
            out.append(ch)
            if ch == '\\' and i + 1 < n:
                out.append(src[i + 1])
                i += 2
                continue
            if ch == "'":
                in_chr = False
            i += 1
        else:
            if ch == '"':
                in_str = True
                out.append(ch)
                i += 1
            elif ch == "'":
                in_chr = True
                out.append(ch)
                i += 1
            elif ch == '/' and i + 1 < n and src[i + 1] == '/':
                while i < n and src[i] != '\n':
                    out.append(' ')
                    i += 1
            elif ch == '/' and i + 1 < n and src[i + 1] == '*':
                i += 2
                out.append('  ')
                while i + 1 < n and not (src[i] == '*' and src[i + 1] == '/'):
                    out.append('\n' if src[i] == '\n' else ' ')
                    i += 1
                if i + 1 < n:
                    out.append('  ')
                    i += 2
            else:
                out.append(ch)
                i += 1
    return ''.join(out)

def unescape_cpp_string(raw: str) -> str:
    res = []
    i = 0
    n = len(raw)
    while i < n:
        if raw[i] == '\\' and i + 1 < n:
            nxt = raw[i + 1]
            if nxt == 'n': res.append('\n')
            elif nxt == 't': res.append('\t')
            elif nxt == 'r': res.append('\r')
            elif nxt == '"': res.append('"')
            elif nxt == '\\': res.append('\\')
            else: res.append(nxt)
            i += 2
        else:
            res.append(raw[i])
            i += 1
    return ''.join(res)

def extract_all_strings():
    """Return ordered list of (key, meta_dict) for every canonical Chinese string in Source/AftertoneUE/*.cpp."""
    found = {}  # key -> {"files": [...], "lines": [...], "has_printf": bool, "batch": str}
    text_re = re.compile(r'TEXT\("((?:[^"\\]|\\.)*)"\)')

    for fn in sorted(os.listdir(SRC_DIR)):
        if not fn.endswith('.cpp') or fn == 'AftertoneLoc.cpp':
            continue
        path = os.path.join(SRC_DIR, fn)
        with open(path, 'r', encoding='utf-8') as f:
            raw_src = f.read()
        clean = strip_comments_preserving_lines(raw_src)
        lines = clean.splitlines()

        for lineno, line in enumerate(lines, 1):
            if 'UE_LOG' in line:
                continue
            for m in text_re.finditer(line):
                val = unescape_cpp_string(m.group(1))
                if val in EXACT_SKIP:
                    continue
                if not IDEO_RE.search(val) and val not in PUNCT_KEYS_KEEP:
                    continue
                has_pf = bool(PRINTF_SPEC_RE.search(val))
                if val not in found:
                    # Classify into 6 clean thematic batches
                    if fn in ('SAftertoneHUD.cpp', 'AftertoneUserSettings.cpp', 'AftertoneV31Systems.cpp', 'AftertoneQAScenario.cpp'):
                        batch = 'batch1_hud_ui_settings'
                    elif fn in ('AftertoneInteractable.cpp', 'AftertoneClinic.cpp'):
                        batch = 'batch2_world_prompts_inspect'
                    elif fn == 'AftertoneStorySubsystem.cpp':
                        if lineno <= 2150:
                            batch = 'batch3_story_obj_consoles_a'
                        elif lineno <= 3750:
                            batch = 'batch4_story_consoles_b_endings'
                        elif lineno <= 5200:
                            batch = 'batch5_story_act1_m3_dialogue'
                        else:
                            batch = 'batch6_story_m4_choices_save'
                    else:
                        batch = 'batch1_hud_ui_settings'
                    found[val] = {
                        'first_loc': f'{fn}:{lineno}',
                        'has_printf': has_pf,
                        'specs': PRINTF_SPEC_RE.findall(val),
                        'batch': batch,
                    }
    return found

def cmd_extract(out_dir: str):
    os.makedirs(out_dir, exist_ok=True)
    found = extract_all_strings()
    batches = {}
    for k, meta in found.items():
        b = meta['batch']
        batches.setdefault(b, {})[k] = ""
    total = 0
    for b in sorted(batches.keys()):
        p = os.path.join(out_dir, f"{b}.json")
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(batches[b], f, ensure_ascii=False, indent=2)
        print(f"  {b}: {len(batches[b]):4d} strings -> {p}")
        total += len(batches[b])
    print(f"TOTAL unique canonical Chinese strings extracted: {total}")

def cmd_merge(in_dir: str):
    merged = {}
    files = sorted(glob.glob(os.path.join(in_dir, "batch*_en.json")))
    if not files:
        print(f"ERROR: no batch*_en.json found in {in_dir}", file=sys.stderr)
        sys.exit(1)
    for fp in files:
        with open(fp, 'r', encoding='utf-8') as f:
            d = json.load(f)
        for k, v in d.items():
            merged[k] = v
        print(f"  merged {len(d):4d} entries from {os.path.basename(fp)}")
    os.makedirs(os.path.dirname(EN_JSON), exist_ok=True)
    with open(EN_JSON, 'w', encoding='utf-8') as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)
    print(f"Wrote {len(merged)} total entries to {EN_JSON}")

def normalize_specs(s: str):
    return PRINTF_SPEC_RE.findall(s)

def cmd_validate():
    found = extract_all_strings()
    if not os.path.exists(EN_JSON):
        print(f"FAIL: {EN_JSON} does not exist", file=sys.stderr)
        sys.exit(1)
    with open(EN_JSON, 'r', encoding='utf-8') as f:
        en = json.load(f)

    missing = []
    empty = []
    cjk_leaks = []
    printf_mismatch = []
    unused = []

    for k, meta in found.items():
        if k not in en:
            missing.append((meta['first_loc'], k))
            continue
        v = en[k]
        if not isinstance(v, str) or not v.strip():
            empty.append((meta['first_loc'], k))
            continue
        if CJK_RE.search(v):
            cjk_leaks.append((meta['first_loc'], k, v))
        src_specs = normalize_specs(k)
        dst_specs = normalize_specs(v)
        if src_specs != dst_specs:
            printf_mismatch.append((meta['first_loc'], k, v, src_specs, dst_specs))

    for k in en.keys():
        if k not in found:
            unused.append(k)

    print(f"=== AftertoneUE Localization Validation ===")
    print(f"Source canonical strings : {len(found)}")
    print(f"en.json total entries    : {len(en)}")
    print(f"Missing translations     : {len(missing)}")
    print(f"Empty translations       : {len(empty)}")
    print(f"CJK leaks in EN values   : {len(cjk_leaks)}")
    print(f"Printf specifier errors  : {len(printf_mismatch)}")
    print(f"Unused keys in en.json   : {len(unused)}")

    if missing:
        print("\n[MISSING] (first 25):")
        for loc, k in missing[:25]:
            print(f"  {loc}: {k}")
    if empty:
        print("\n[EMPTY] (first 25):")
        for loc, k in empty[:25]:
            print(f"  {loc}: {k}")
    if cjk_leaks:
        print("\n[CJK LEAK IN EN] (first 25):")
        for loc, k, v in cjk_leaks[:25]:
            print(f"  {loc}: {k[:40]} => {v[:80]}")
    if printf_mismatch:
        print("\n[PRINTF MISMATCH]:")
        for loc, k, v, ss, ds in printf_mismatch[:40]:
            print(f"  {loc}: {ss} != {ds}\n    ZH: {k}\n    EN: {v}")

    if missing or empty or cjk_leaks or printf_mismatch:
        sys.exit(1)
    print("\nVALIDATION PASSED: 100% coverage, 0 CJK leaks, 100% Printf parity!")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--extract-batches', metavar='DIR')
    ap.add_argument('--merge-batches', metavar='DIR')
    ap.add_argument('--validate', action='store_true')
    args = ap.parse_args()
    if args.extract_batches:
        cmd_extract(args.extract_batches)
    elif args.merge_batches:
        cmd_merge(args.merge_batches)
    elif args.validate:
        cmd_validate()
    else:
        ap.print_help()

if __name__ == '__main__':
    main()
