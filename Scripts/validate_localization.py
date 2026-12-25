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
import math
import os
from pathlib import Path
import re
import sys

REPO = str(Path(__file__).resolve().parent.parent)
SRC_DIR = os.path.join(REPO, "Source", "AftertoneUE")
EN_JSON = os.path.join(REPO, "Content", "Localization", "en.json")
CINEMA_SUBS_JSON = os.path.join(REPO, "Content", "Localization", "cinema_subtitles.json")
PLATFORM_CPP = os.path.join(REPO, "Source", "AftertoneUE", "AftertonePlatformSubsystem.cpp")
STEAM_VDF = os.path.join(REPO, "Config", "Steam", "steam_achievements_schema.vdf")
STEAM_INI_TEMPLATE = os.path.join(REPO, "Config", "Steam", "SteamEngine.ini.template")
STEAM_CHECKLIST = os.path.join(REPO, "Config", "Steam", "STEAM_RELEASE_CHECKLIST.md")
CLOUD_SAVE_FILES = (
    "aftertone_slot0.json",
    "aftertone_endings.json",
    "aftertone_acoustics.json",
    "aftertone_achievements.json",
)

REQUIRED_CINEMA_FILMS = (
    "intro", "allhands", "lifeline", "nursery",
    "public", "redacted", "ferrynursery", "ferrywell",
)

# Full Unicode Han (BMP + Ext A + Compat + Ext B..G) + CJK symbols/fullwidth punctuation
CJK_RE = re.compile(
    r'[\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uffef'
    r'\U00020000-\U0002a6df\U0002a700-\U0002ebef\U00030000-\U000323af]'
)
IDEO_RE = re.compile(
    r'[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff'
    r'\U00020000-\U0002a6df\U0002a700-\U0002ebef\U00030000-\U000323af]'
)
PRINTF_SPEC_RE = re.compile(r'%(?:%|[-+0 #]*\d*(?:\.\d*)?(?:hh|h|ll|l|z|t|j)?[diuoxXfFeEgGaAcsp])')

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
        raw_lines = raw_src.splitlines()
        clean = strip_comments_preserving_lines(raw_src)
        lines = clean.splitlines()

        for lineno, line in enumerate(lines, 1):
            if 'UE_LOG' in line or 'i18n-skip' in raw_lines[lineno - 1]:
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

    # v4.0 C2: Strict validation & extraction of cinema_subtitles.json (fail hard if missing, empty, or malformed!)
    if not os.path.exists(CINEMA_SUBS_JSON):
        raise RuntimeError(f"Required cinema_subtitles.json is missing: {CINEMA_SUBS_JSON}")
    with open(CINEMA_SUBS_JSON, 'r', encoding='utf-8') as f:
        cdata = json.load(f)
    if not isinstance(cdata, dict) or not cdata:
        raise RuntimeError(f"cinema_subtitles.json is empty or not a JSON object: {CINEMA_SUBS_JSON}")
    missing_films = [fid for fid in REQUIRED_CINEMA_FILMS if fid not in cdata]
    if missing_films:
        raise RuntimeError(f"cinema_subtitles.json missing required films: {missing_films}")
    # Strictly validate EVERY root key (not only the 8 required films) so no illegal/empty extra keys slip through!
    for fid, fmeta in cdata.items():
        if not isinstance(fid, str) or not fid.strip():
            raise RuntimeError(f"cinema_subtitles.json contains empty or non-string film key: {fid!r}")
        if not isinstance(fmeta, dict):
            raise RuntimeError(f"cinema_subtitles.json:{fid} must be an object")
        dur = fmeta.get('duration_sec')
        if isinstance(dur, bool) or not isinstance(dur, (int, float)) or not math.isfinite(dur) or not (0.0 < dur <= 3600.0):
            raise RuntimeError(f"cinema_subtitles.json:{fid} invalid duration_sec={dur}")
        tc = fmeta.get('title_card')
        if not isinstance(tc, dict):
            raise RuntimeError(f"cinema_subtitles.json:{fid} missing title_card")
        tc_s, tc_e = tc.get('start_sec'), tc.get('end_sec')
        if (isinstance(tc_s, bool) or isinstance(tc_e, bool)
                or not isinstance(tc_s, (int, float)) or not isinstance(tc_e, (int, float))
                or not math.isfinite(tc_s) or not math.isfinite(tc_e)
                or not (0.0 <= tc_s < tc_e <= dur + 0.25)):
            raise RuntimeError(f"cinema_subtitles.json:{fid} invalid title_card window [{tc_s}, {tc_e}] vs dur={dur}")
        for fld in ('kicker', 'main_title', 'subtitle'):
            val = tc.get(fld, '')
            if not isinstance(val, str) or not val.strip():
                raise RuntimeError(f"cinema_subtitles.json:{fid}.title_card.{fld} is empty")
            if val not in EXACT_SKIP and (IDEO_RE.search(val) or val in PUNCT_KEYS_KEEP):
                if val not in found:
                    found[val] = {
                        'first_loc': f'cinema_subtitles.json:{fid}.title_card.{fld}',
                        'has_printf': False,
                        'specs': [],
                        'batch': 'batch7_cinema_subtitles',
                    }
        cues = fmeta.get('cues')
        if not isinstance(cues, list) or len(cues) < 1:
            raise RuntimeError(f"cinema_subtitles.json:{fid} must contain at least 1 subtitle cue")
        prev_end = -1.0
        for idx, cue in enumerate(cues):
            if not isinstance(cue, dict):
                raise RuntimeError(f"cinema_subtitles.json:{fid}.cue[{idx}] is not an object")
            cs, ce = cue.get('start_sec'), cue.get('end_sec')
            if (isinstance(cs, bool) or isinstance(ce, bool)
                    or not isinstance(cs, (int, float)) or not isinstance(ce, (int, float))
                    or not math.isfinite(cs) or not math.isfinite(ce)
                    or not (0.0 <= cs < ce <= dur + 0.25)
                    or (prev_end >= 0.0 and cs < prev_end)):
                raise RuntimeError(f"cinema_subtitles.json:{fid}.cue[{idx}] invalid or overlapping timing [{cs}, {ce}] vs prev_end={prev_end}, dur={dur}")
            prev_end = ce
            style = cue.get('style', '')
            if not isinstance(style, str) or not style.strip():
                raise RuntimeError(f"cinema_subtitles.json:{fid}.cue[{idx}] has missing/empty style")
            val = cue.get('text', '')
            if not isinstance(val, str) or not val.strip():
                raise RuntimeError(f"cinema_subtitles.json:{fid}.cue[{idx}] has empty text")
            if val not in EXACT_SKIP and (IDEO_RE.search(val) or val in PUNCT_KEYS_KEEP):
                if val not in found:
                    found[val] = {
                        'first_loc': f'cinema_subtitles.json:{fid}.cue[{idx}]',
                        'has_printf': False,
                        'specs': [],
                        'batch': 'batch7_cinema_subtitles',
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

def parse_strict_printf(s: str):
    """Return (is_valid_printf, canonical_arg_specs). Rejects '*', '%n', unknown directives, and dangling '%'."""
    specs = []
    i = 0
    n = len(s)
    while i < n:
        if s[i] != '%':
            i += 1
            continue
        if i + 1 >= n:
            return False, []
        if s[i + 1] == '%':
            i += 2
            continue
        m = PRINTF_SPEC_RE.match(s, i)
        if not m:
            return False, []
        tok = m.group(0)
        # Canonicalize length modifier + conversion char (ignoring width/flags/precision)
        lm = re.search(r'(hh|h|ll|l|z|t|j)?([diuoxXfFeEgGaAcsp])$', tok)
        if not lm:
            return False, []
        specs.append((lm.group(1) or '') + lm.group(2))
        i = m.end()
    return True, specs

def parse_cpp_achievements():
    if not os.path.exists(PLATFORM_CPP):
        raise RuntimeError(f"Missing platform subsystem source: {PLATFORM_CPP}")
    src = strip_comments_preserving_lines(open(PLATFORM_CPP, 'r', encoding='utf-8').read())
    m_cat = re.search(r'static const TArray<FAftertoneAchievementDef>\s+Catalog\s*=\s*\{(.*?)\n\s*\};', src, re.S)
    if not m_cat:
        raise RuntimeError(f"Could not locate Achievement Catalog in {PLATFORM_CPP}")
    entry_re = re.compile(
        r'\{\s*TEXT\("((?:[^"\\]|\\.)*)"\)\s*,\s*TEXT\("((?:[^"\\]|\\.)*)"\)\s*,\s*TEXT\("((?:[^"\\]|\\.)*)"\)\s*,\s*(true|false)\s*\}',
        re.S,
    )
    items = []
    for m in entry_re.finditer(m_cat.group(1)):
        items.append({
            'id': unescape_cpp_string(m.group(1)),
            'zh_name': unescape_cpp_string(m.group(2)),
            'zh_desc': unescape_cpp_string(m.group(3)),
            'hidden': m.group(4) == 'true',
        })
    return items


def parse_steam_vdf_achievements():
    if not os.path.exists(STEAM_VDF):
        raise RuntimeError(f"Missing Steam achievements VDF: {STEAM_VDF}")
    raw = open(STEAM_VDF, 'r', encoding='utf-8').read()
    # Lightweight exact Valve KeyValues parser for string tokens & nested { } blocks
    tok_re = re.compile(r'"((?:[^"\\]|\\.)*)"|(\{)|(\})')
    tokens = []
    for m in tok_re.finditer(raw):
        if m.group(1) is not None:
            tokens.append(('STR', unescape_cpp_string(m.group(1))))
        elif m.group(2):
            tokens.append(('LBRACE', '{'))
        else:
            tokens.append(('RBRACE', '}'))

    idx = 0
    def parse_obj():
        nonlocal idx
        obj = {}
        while idx < len(tokens):
            tk, val = tokens[idx]
            if tk == 'RBRACE':
                idx += 1
                return obj
            if tk != 'STR':
                raise RuntimeError(f"Unexpected VDF token {tk}:{val}")
            key = val
            idx += 1
            if idx >= len(tokens):
                raise RuntimeError(f"Unexpected EOF after VDF key {key}")
            ntk, nval = tokens[idx]
            if ntk == 'STR':
                obj[key] = nval
                idx += 1
            elif ntk == 'LBRACE':
                idx += 1
                obj[key] = parse_obj()
            else:
                raise RuntimeError(f"Unexpected VDF value token {ntk}:{nval} for key {key}")
        return obj

    root = parse_obj()
    lang_tbl = root.get('lang')
    if not isinstance(lang_tbl, dict):
        raise RuntimeError(f"VDF missing root 'lang' block: {STEAM_VDF}")
    items = []
    for k in sorted(lang_tbl.keys(), key=lambda x: int(x) if x.isdigit() else 9999):
        entry = lang_tbl[k]
        if not isinstance(entry, dict):
            raise RuntimeError(f"VDF entry {k} is not an object")
        dn = entry.get('displayName', {})
        ds = entry.get('description', {})
        items.append({
            'id': entry.get('name', ''),
            'zh_name': dn.get('schinese', ''),
            'en_name': dn.get('english', ''),
            'zh_desc': ds.get('schinese', ''),
            'en_desc': ds.get('english', ''),
            'hidden': str(entry.get('hidden', '0')) == '1',
        })
    return items


def validate_steam_achievements_parity(en_table: dict):
    cpp_items = parse_cpp_achievements()
    vdf_items = parse_steam_vdf_achievements()
    errors = []
    if len(cpp_items) != 16:
        errors.append(f"C++ achievement count={len(cpp_items)} (expected 16)")
    if len(vdf_items) != 16:
        errors.append(f"Steam VDF achievement count={len(vdf_items)} (expected 16)")
    if [x['id'] for x in cpp_items] != [x['id'] for x in vdf_items]:
        errors.append(f"Achievement ID order/set mismatch between C++ and VDF")
    else:
        for ci, vi in zip(cpp_items, vdf_items):
            aid = ci['id']
            if ci['hidden'] != vi['hidden']:
                errors.append(f"{aid}: hidden mismatch C++={ci['hidden']} vs VDF={vi['hidden']}")
            if ci['zh_name'] != vi['zh_name']:
                errors.append(f"{aid}: schinese displayName mismatch C++={ci['zh_name']!r} vs VDF={vi['zh_name']!r}")
            if ci['zh_desc'] != vi['zh_desc']:
                errors.append(f"{aid}: schinese description mismatch C++={ci['zh_desc']!r} vs VDF={vi['zh_desc']!r}")
            en_name = en_table.get(ci['zh_name'])
            en_desc = en_table.get(ci['zh_desc'])
            if en_name != vi['en_name']:
                errors.append(f"{aid}: english displayName mismatch en.json={en_name!r} vs VDF={vi['en_name']!r}")
            if en_desc != vi['en_desc']:
                errors.append(f"{aid}: english description mismatch en.json={en_desc!r} vs VDF={vi['en_desc']!r}")
            if CJK_RE.search(vi['en_name']) or CJK_RE.search(vi['en_desc']):
                errors.append(f"{aid}: CJK leak inside VDF english field")

    # Validate Config/Steam/SteamEngine.ini.template strictly by [OnlineSubsystemSteam] section:
    #   - Reject legacy NetDriverDefinitions / SteamNetDriver in active config lines
    #   - Reject out-of-section Achievement_N_Id or duplicate indices
    #   - Require exact 16/16 Achievement_0_Id..Achievement_15_Id parity inside [OnlineSubsystemSteam]
    if not os.path.exists(STEAM_INI_TEMPLATE):
        errors.append(f"Missing SteamEngine.ini.template: {STEAM_INI_TEMPLATE}")
    else:
        ini_raw = open(STEAM_INI_TEMPLATE, 'r', encoding='utf-8').read()
        cur_section = None
        has_oss_steam_section = False
        ini_map = {}
        ach_re = re.compile(r'^Achievement_(\d+)_Id\s*=\s*([A-Z0-9_]+)$')
        for lineno, raw_line in enumerate(ini_raw.splitlines(), 1):
            line = raw_line.strip()
            if not line or line.startswith(';') or line.startswith('#'):
                continue
            if 'NetDriverDefinitions' in line:
                errors.append(f"SteamEngine.ini.template:{lineno} contains forbidden legacy NetDriverDefinitions")
            if 'SteamNetDriver' in line:
                errors.append(f"SteamEngine.ini.template:{lineno} contains forbidden SteamNetDriver reference")
            if line.startswith('[') and line.endswith(']'):
                cur_section = line[1:-1].strip()
                if cur_section == 'OnlineSubsystemSteam':
                    has_oss_steam_section = True
                continue
            m = ach_re.match(line)
            if m:
                idx = int(m.group(1))
                aid = m.group(2)
                if cur_section != 'OnlineSubsystemSteam':
                    errors.append(
                        f"SteamEngine.ini.template:{lineno} Achievement_{idx}_Id={aid} placed outside [OnlineSubsystemSteam] (in [{cur_section}])"
                    )
                elif idx in ini_map:
                    errors.append(
                        f"SteamEngine.ini.template:{lineno} duplicate Achievement_{idx}_Id (prev={ini_map[idx]!r}, dup={aid!r})"
                    )
                else:
                    ini_map[idx] = aid
            elif line.startswith('Achievement_'):
                errors.append(f"SteamEngine.ini.template:{lineno} malformed Achievement entry: {line!r}")

        if not has_oss_steam_section:
            errors.append("SteamEngine.ini.template missing [OnlineSubsystemSteam] section")
        if len(ini_map) != len(cpp_items):
            errors.append(f"SteamEngine.ini.template [OnlineSubsystemSteam] has {len(ini_map)} Achievement_N_Id entries (expected {len(cpp_items)})")
        else:
            for idx, ci in enumerate(cpp_items):
                got = ini_map.get(idx)
                if got != ci['id']:
                    errors.append(f"SteamEngine.ini.template [OnlineSubsystemSteam] Achievement_{idx}_Id={got!r} != C++ {ci['id']!r}")

    # Validate Config/Steam/STEAM_RELEASE_CHECKLIST.md exists and documents all 4 Auto-Cloud save files
    if not os.path.exists(STEAM_CHECKLIST):
        errors.append(f"Missing STEAM_RELEASE_CHECKLIST.md: {STEAM_CHECKLIST}")
    else:
        chk_raw = open(STEAM_CHECKLIST, 'r', encoding='utf-8').read()
        for cf in CLOUD_SAVE_FILES:
            if cf not in chk_raw:
                errors.append(f"STEAM_RELEASE_CHECKLIST.md missing required Auto-Cloud file {cf!r}")

    return len(cpp_items), len(vdf_items), errors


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

    # Validate ALL entries present in en.json (including any extra/alias keys) for empty, CJK leaks, and strict printf safety
    for k, v in en.items():
        loc = found[k]['first_loc'] if k in found else 'en.json(extra)'
        if k not in found:
            unused.append(k)
        if not isinstance(v, str) or not v.strip():
            empty.append((loc, k))
            continue
        if CJK_RE.search(v):
            cjk_leaks.append((loc, k, v))
        src_ok, src_specs = parse_strict_printf(k)
        if src_ok and src_specs:
            dst_ok, dst_specs = parse_strict_printf(v)
            if not dst_ok or src_specs != dst_specs:
                printf_mismatch.append((loc, k, v, src_specs, dst_specs if dst_ok else ['INVALID_DIRECTIVE']))
        else:
            # Guard against stray printf placeholders (e.g. %s/%d/%f) accidentally injected into non-format EN strings!
            stray_specs = [m.group(0) for m in PRINTF_SPEC_RE.finditer(v) if m.group(0) != '%%']
            if stray_specs:
                printf_mismatch.append((loc, k, v, [], ['STRAY_IN_NON_FORMAT:' + ','.join(stray_specs)]))

    cpp_ach_n, vdf_ach_n, ach_errors = validate_steam_achievements_parity(en)

    print(f"=== AftertoneUE Localization Validation ===")
    print(f"Source canonical strings : {len(found)}")
    print(f"en.json total entries    : {len(en)}")
    print(f"Missing translations     : {len(missing)}")
    print(f"Empty translations       : {len(empty)}")
    print(f"CJK leaks in EN values   : {len(cjk_leaks)}")
    print(f"Printf specifier errors  : {len(printf_mismatch)}")
    print(f"Unused keys in en.json   : {len(unused)}")
    print(f"Steam VDF achievements   : {vdf_ach_n}/{cpp_ach_n} (errors={len(ach_errors)})")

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

    if ach_errors:
        print("\n[STEAM ACHIEVEMENTS VDF/C++/EN MISMATCH]:")
        for err in ach_errors:
            print(f"  {err}")

    if missing or empty or cjk_leaks or printf_mismatch or ach_errors:
        sys.exit(1)
    print("\nVALIDATION PASSED: 100% coverage, 0 CJK leaks, 100% Printf parity, 16/16 Steam VDF parity!")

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
