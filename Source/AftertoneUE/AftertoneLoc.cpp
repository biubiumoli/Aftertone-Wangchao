#include "AftertoneLoc.h"

#include <cstdarg>
#include "Dom/JsonObject.h"
#include "Misc/CommandLine.h"
#include "Misc/CString.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Misc/VarArgs.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
static EAftertoneLanguage GCurrentLanguage = EAftertoneLanguage::ZhCN;
static bool GbCliLangOverride = false;
static bool GbUserExplicitLangChange = false;
static bool GbEnTableLoaded = false;
static TMap<FString, FString> GEnTable;

// Strict printf format parser: rejects dynamic '*' width/precision, '%n', and any malformed/unrecognized '%' directive.
// Returns true iff EVERY '%' in Str is either '%%' or a valid conversion directive; fills OutArgSpecs with canonical
// "(length_mod + conversion_type)" tokens for strict cross-language ABI parity before calling GET_TYPED_VARARGS_RESULT.
static bool TryParsePrintfFormat(const FString& Str, TArray<FString>& OutArgSpecs)
{
    OutArgSpecs.Reset();
    const int32 Len = Str.Len();
    for (int32 i = 0; i < Len; ++i)
    {
        if (Str[i] != TEXT('%')) continue;
        if (i + 1 >= Len)
        {
            return false; // Dangling trailing '%'
        }
        if (Str[i + 1] == TEXT('%'))
        {
            ++i;
            continue;
        }

        int32 j = i + 1;
        // Flags
        while (j < Len && (Str[j] == TEXT('-') || Str[j] == TEXT('+') || Str[j] == TEXT('0') || Str[j] == TEXT(' ') || Str[j] == TEXT('#')))
        {
            ++j;
        }
        // Width (explicitly reject dynamic '*')
        if (j < Len && Str[j] == TEXT('*')) return false;
        while (j < Len && Str[j] >= TEXT('0') && Str[j] <= TEXT('9'))
        {
            ++j;
        }
        // Precision (explicitly reject dynamic '*')
        if (j < Len && Str[j] == TEXT('.'))
        {
            ++j;
            if (j < Len && Str[j] == TEXT('*')) return false;
            while (j < Len && Str[j] >= TEXT('0') && Str[j] <= TEXT('9'))
            {
                ++j;
            }
        }
        // Length modifiers: hh, h, ll, l, z, t, j
        FString LenMod;
        if (j < Len)
        {
            const TCHAR L0 = Str[j];
            if (L0 == TEXT('l') || L0 == TEXT('h'))
            {
                LenMod.AppendChar(L0);
                ++j;
                if (j < Len && Str[j] == L0)
                {
                    LenMod.AppendChar(L0);
                    ++j;
                }
            }
            else if (L0 == TEXT('z') || L0 == TEXT('t') || L0 == TEXT('j'))
            {
                LenMod.AppendChar(L0);
                ++j;
            }
        }
        if (j >= Len)
        {
            return false; // Truncated directive
        }
        const TCHAR Conv = Str[j];
        // Explicitly reject '%n' and any unknown conversion specifier
        const bool bValidConv =
            Conv == TEXT('d') || Conv == TEXT('i') || Conv == TEXT('u') || Conv == TEXT('o') || Conv == TEXT('x') || Conv == TEXT('X')
            || Conv == TEXT('f') || Conv == TEXT('F') || Conv == TEXT('e') || Conv == TEXT('E') || Conv == TEXT('g') || Conv == TEXT('G')
            || Conv == TEXT('a') || Conv == TEXT('A') || Conv == TEXT('c') || Conv == TEXT('s') || Conv == TEXT('p');
        if (!bValidConv)
        {
            return false;
        }
        FString Token = LenMod;
        Token.AppendChar(Conv);
        OutArgSpecs.Add(MoveTemp(Token));
        i = j;
    }
    return true;
}

static bool TryParseSupportedLanguageCode(const FString& InCode, EAftertoneLanguage& OutLang)
{
    FString Lower = InCode;
    Lower.TrimStartAndEndInline();
    Lower.ToLowerInline();
    if (Lower == TEXT("en") || Lower == TEXT("en-us") || Lower == TEXT("en_us")
        || Lower == TEXT("en-gb") || Lower == TEXT("en_gb") || Lower == TEXT("english"))
    {
        OutLang = EAftertoneLanguage::En;
        return true;
    }
    if (Lower == TEXT("zh") || Lower == TEXT("zh-cn") || Lower == TEXT("zh_cn")
        || Lower == TEXT("zh-hans") || Lower == TEXT("chinese"))
    {
        OutLang = EAftertoneLanguage::ZhCN;
        return true;
    }
    return false;
}

static FString NormalizeCanonicalLookup(const FString& In)
{
    // Legacy Save v5 migration compatibility (v1–v3.4 Chinese Journal entries -> v4.0 canonical lookup keys)
    static const TPair<const TCHAR*, const TCHAR*> LegacyV34Map[] = {
        { TEXT("玻意耳双缸均压解锁"), TEXT("气液蓄能均压台解锁") },
        { TEXT("先封堵泵房两处漏汽红轮阀，再回收旁通余压并借助 N2 辅助瓶补齐 320 MPa·L 总气量，使 20L 主缸与 60L 副缸齐平于 4.0 MPa，右侧储气分流阀联锁解除。"),
          TEXT("先封堵泵房两处漏汽红轮阀，再回收旁通氮气余压并借助 N2 辅助瓶补齐 320 MPa·L 总气量，使 20L 主缸与 60L 副缸氮气背压蓄能器齐平于 4.00 MPa，驱动右侧储气分流阀液压联锁解除。") },
        { TEXT("隔离 0.2 MΩ 漏电支路后按直流功率公式 I = P / 48V 减载至 25.0 A（1200 W ≤ 1440 W），主断路器稳定合闸。封存货台携 00:17 铜盘从井下轰鸣升起。"),
          TEXT("用 500 V 直流兆欧表查出 C 支路因潮湿盐雾与碳化爬电击穿、对地绝缘跌至 0.2 MΩ 并拉闸隔离，随后按直流功率公式 I = P / 48V 减载至 25.0 A（1200 W ≤ 1440 W）稳定合闸。封存货台携 00:17 铜盘从井下轰鸣升起。") },
        { TEXT("开普勒轨道交会完成"), TEXT("LVLH 近距交会靠泊锁定") },
        { TEXT("先发逆向脉冲令潮汛号降入低轨追平相位，再发顺向脉冲抬轨锁速，270° 落地窗外潮汛号实景逼近并转亮对接绿灯。"),
          TEXT("在 420 km 轨道近距 LVLH 交会走廊内，先发逆轨脉冲令潮汛号径向降高加速追近 1.2 km 相对距离，再顺轨回升并以 RCS 制动圆化锁入 ±25 m / < 0.2 m/s 靠泊门，窗外船灯转绿。") },
        { TEXT("爬越上层维修通风管绕过封锁主门后，在 ECLSS-07 配出 21% O2 / N2 缓冲 / LiOH 低 CO2 呼吸窗，并手敲三短一长让小穗亲手拉开了苗圃门栓。"),
          TEXT("爬越上层维修通风管绕过封锁主门后，在 ECLSS-07 配出 21% O2 / N2 缓冲并投入密闭舱一次性应急 LiOH 吸附备用罐（主站常年靠再生式分子筛循环），手敲三短一长让小穗亲手拉开了苗圃门栓。") },
        { TEXT("在 MAG/09 实机复录走带中保护了前 8.0 秒核心铁证，并精准按住 1kHz 覆写键脱敏后三段童声真名（只读源母盘仍完好封存）。东侧外环天线观景廊已解锁。"),
          TEXT("在 MAG/09 实机复录走带中保护了前 8.0 秒核心铁证，并精准按住 1 kHz 偏磁抹音覆录键脱敏后三段童声真名（只读源母盘仍完好封存）。东侧外环天线观景廊已解锁。") },
        { TEXT("上周，无人姿控完成了最近一次近地抬轨（420 km），旋转离心环仍在维持站内模拟重力。紧挨着的最后一栏是七天前签发的港务封存回收工单，取件人签着阿澄的名字。"),
          TEXT("隔离区外缘的无人姿控系统上周刚按自动星历完成了最近一次定期近地抬轨（420 km），站内旋转离心环因此三年未曾衰减坠毁、仍在维持模拟重力。紧挨着的最后一栏是七天前签发的港务封存回收工单，取件人签着阿澄的名字。") },
        { TEXT("大厅货运组物资袋背面印着“应急干粮七吨”。梁秋按月划掉三十六格，最后三格旁注着“滤芯清洗再用”。太阳翼与蓄电池一直在撑着空气再生和冷眠维持。"),
          TEXT("大厅货运组物资袋背面印着“应急干粮七吨”。梁秋按月划掉三十六格，最后三格旁注着“再生分子筛滤芯清洗再用”。主站三年靠太阳翼与再生式分子筛维持空气循环和冷眠，一次性应急 LiOH 吸附罐只留在密闭舱救急。") },
        { TEXT("91.4 MHz · 旧港气象"), TEXT("91.4 MHz · 东海近岸溢波") },
        { TEXT("过境窗口"), TEXT("船员老式调频机 · 过境窗口") },
        { TEXT("“……东海回收港，东北风四到五级，近地轨道过境窗口 00:12 至 00:21，请各转运站留意补给舱调度……”"),
          TEXT("船员私带的老式调频机，每逢过境东海上空便能蹭收可穿透电离层的近岸港口民用调频溢波（88–108 MHz）——“……东海回收港，东北风四到五级，近地轨道过境窗口 00:12 至 00:21，请各转运站留意补给舱调度……”") },
        { TEXT("106.6 MHz · 00:17 残缺求救"), TEXT("106.6 MHz · 私改民频中继") },
        { TEXT("请不要报零"), TEXT("00:17 残缺求救 · 请不要报零") },
        { TEXT("“……这里是第七苗圃……六个……请不要报零……”（信号在第 17 分钟断裂）"),
          TEXT("（站内工程师私改民频应急残缺中继）“……这里是第七苗圃……六个……请不要报零……”（信号在第 17 分钟断裂）") },
    };
    for (const auto& Entry : LegacyV34Map)
    {
        if (In == Entry.Key)
        {
            return FString(Entry.Value);
        }
    }
    if (In.Contains(TEXT("浮标")))
    {
        FString Fixed = In;
        Fixed.ReplaceInline(TEXT("轨道浮标"), TEXT("轨道信标"));
        Fixed.ReplaceInline(TEXT("通讯浮标"), TEXT("通讯信标"));
        Fixed.ReplaceInline(TEXT("浮标"), TEXT("信标"));
        return Fixed;
    }
    return In;
}
} // namespace

FString FAftertoneLoc::GetLocalizationFilePath()
{
    return FPaths::ConvertRelativePathToFull(FPaths::ProjectContentDir() / TEXT("Localization/en.json"));
}

bool FAftertoneLoc::EnsureLoaded(bool bForceReload)
{
    if (GbEnTableLoaded && !bForceReload)
    {
        return GEnTable.Num() > 0;
    }

    GbEnTableLoaded = true;
    GEnTable.Empty();

    const FString Path = GetLocalizationFilePath();
    FString Raw;
    if (!FFileHelper::LoadFileToString(Raw, *Path))
    {
        UE_LOG(LogTemp, Warning, TEXT("[AftertoneLoc] Failed to read localization table: %s"), *Path);
        return false;
    }

    TSharedPtr<FJsonObject> Root;
    const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Raw);
    if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
    {
        UE_LOG(LogTemp, Error, TEXT("[AftertoneLoc] Failed to parse JSON localization table: %s"), *Path);
        return false;
    }

    GEnTable.Reserve(Root->Values.Num());
    int32 RejectedBadFmt = 0;
    for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : Root->Values)
    {
        FString Val;
        if (Pair.Value.IsValid() && Pair.Value->TryGetString(Val))
        {
            TArray<FString> KeySpecs, ValSpecs;
            const bool bKeyIsFmt = TryParsePrintfFormat(Pair.Key, KeySpecs) && KeySpecs.Num() > 0;
            if (bKeyIsFmt)
            {
                const bool bValIsFmt = TryParsePrintfFormat(Val, ValSpecs);
                if (!bValIsFmt || KeySpecs != ValSpecs)
                {
                    ++RejectedBadFmt;
                    UE_LOG(LogTemp, Warning, TEXT("[AftertoneLoc] Rejected unsafe/mismatched printf specifiers for key: %s"), *Pair.Key.Left(60));
                    continue;
                }
            }
            GEnTable.Add(Pair.Key, MoveTemp(Val));
        }
    }

    UE_LOG(LogTemp, Display, TEXT("[AftertoneLoc] Loaded %d English entries from %s (rejected_fmt=%d)"), GEnTable.Num(), *Path, RejectedBadFmt);
    return GEnTable.Num() > 0;
}

int32 FAftertoneLoc::GetLoadedEntryCount()
{
    EnsureLoaded(false);
    return GEnTable.Num();
}

void FAftertoneLoc::ApplyCliLanguageOverrideIfPresent()
{
    if (GbUserExplicitLangChange)
    {
        return;
    }
    FString CliLang;
    if (FParse::Value(FCommandLine::Get(), TEXT("Lang="), CliLang))
    {
        EAftertoneLanguage ParsedLang = EAftertoneLanguage::ZhCN;
        if (TryParseSupportedLanguageCode(CliLang, ParsedLang))
        {
            GbCliLangOverride = true;
            SetLanguage(ParsedLang);
        }
        else
        {
            UE_LOG(LogTemp, Warning, TEXT("[AftertoneLoc] Ignoring unsupported -Lang='%s'; keeping active preference '%s'."),
                *CliLang, *GetLanguageCode());
        }
    }
}

void FAftertoneLoc::MarkUserExplicitLanguageChange()
{
    GbUserExplicitLangChange = true;
    GbCliLangOverride = false;
}

bool FAftertoneLoc::IsCliLanguageOverrideActive()
{
    return GbCliLangOverride;
}

void FAftertoneLoc::SetLanguage(EAftertoneLanguage NewLang)
{
    GCurrentLanguage = NewLang;
    if (NewLang == EAftertoneLanguage::En)
    {
        EnsureLoaded(false);
    }
}

void FAftertoneLoc::SetLanguageFromCode(const FString& LangCode)
{
    FString Lower = LangCode;
    Lower.TrimStartAndEndInline();
    Lower.ToLowerInline();
    if (Lower == TEXT("en") || Lower.StartsWith(TEXT("en-")) || Lower.StartsWith(TEXT("en_")) || Lower == TEXT("english"))
    {
        SetLanguage(EAftertoneLanguage::En);
    }
    else
    {
        SetLanguage(EAftertoneLanguage::ZhCN);
    }
}

EAftertoneLanguage FAftertoneLoc::GetLanguage()
{
    return GCurrentLanguage;
}

FString FAftertoneLoc::GetLanguageCode()
{
    return (GCurrentLanguage == EAftertoneLanguage::En) ? TEXT("en") : TEXT("zh-CN");
}

bool FAftertoneLoc::IsEnglish()
{
    return GCurrentLanguage == EAftertoneLanguage::En;
}

FString FAftertoneLoc::T(const TCHAR* ZhSource)
{
    if (!ZhSource || !*ZhSource) return FString();
    if (GCurrentLanguage != EAftertoneLanguage::En)
    {
        return FString(ZhSource);
    }
    EnsureLoaded(false);
    const FString Key(ZhSource);
    if (const FString* Found = GEnTable.Find(Key))
    {
        return *Found;
    }
    const FString Normalized = NormalizeCanonicalLookup(Key);
    if (Normalized != Key)
    {
        if (const FString* FoundNorm = GEnTable.Find(Normalized))
        {
            return *FoundNorm;
        }
    }
    return Key;
}

FString FAftertoneLoc::T(const FString& ZhSource)
{
    if (ZhSource.IsEmpty() || GCurrentLanguage != EAftertoneLanguage::En)
    {
        return ZhSource;
    }
    EnsureLoaded(false);
    if (const FString* Found = GEnTable.Find(ZhSource))
    {
        return *Found;
    }
    const FString Normalized = NormalizeCanonicalLookup(ZhSource);
    if (Normalized != ZhSource)
    {
        if (const FString* FoundNorm = GEnTable.Find(Normalized))
        {
            return *FoundNorm;
        }
    }
    return ZhSource;
}

FString VARARGS FAftertoneLoc::Fmt(const TCHAR* ZhFmt, ...)
{
    if (!ZhFmt || !*ZhFmt) return FString();
    FString ResolvedFmt = T(ZhFmt);
    if (ResolvedFmt != ZhFmt)
    {
        TArray<FString> SrcSpecs, DstSpecs;
        const bool bSrcOk = TryParsePrintfFormat(FString(ZhFmt), SrcSpecs);
        const bool bDstOk = TryParsePrintfFormat(ResolvedFmt, DstSpecs);
        if (!bSrcOk || !bDstOk || SrcSpecs != DstSpecs)
        {
            UE_LOG(LogTemp, Warning, TEXT("[AftertoneLoc] Runtime Fmt fallback to canonical source due to unsafe format string: %s"), *ResolvedFmt.Left(60));
            ResolvedFmt = ZhFmt;
        }
    }

    constexpr int32 StackBufSize = 1024;
    TCHAR StackBuf[StackBufSize];
    int32 Result = -1;
    const TCHAR* FmtPtr = *ResolvedFmt;
    GET_TYPED_VARARGS_RESULT(TCHAR, StackBuf, StackBufSize, StackBufSize - 1, ZhFmt, FmtPtr, Result);
    if (Result >= 0 && Result < StackBufSize)
    {
        return FString(StackBuf);
    }

    int32 BufSize = 2048;
    while (BufSize <= 16384)
    {
        TArray<TCHAR> HeapBuf;
        HeapBuf.SetNumUninitialized(BufSize);
        Result = -1;
        FmtPtr = *ResolvedFmt;
        GET_TYPED_VARARGS_RESULT(TCHAR, HeapBuf.GetData(), BufSize, BufSize - 1, ZhFmt, FmtPtr, Result);
        if (Result >= 0 && Result < BufSize)
        {
            return FString(HeapBuf.GetData());
        }
        BufSize *= 2;
    }
    return ResolvedFmt;
}

FString FAftertoneLoc::TCtx(const TCHAR* ContextKey, const TCHAR* ZhSource)
{
    if (!ZhSource || !*ZhSource) return FString();
    if (GCurrentLanguage != EAftertoneLanguage::En)
    {
        return FString(ZhSource);
    }
    EnsureLoaded(false);
    if (ContextKey && *ContextKey)
    {
        const FString Qualified = FString::Printf(TEXT("[%s]%s"), ContextKey, ZhSource);
        if (const FString* FoundCtx = GEnTable.Find(Qualified))
        {
            return *FoundCtx;
        }
    }
    return T(ZhSource);
}

FString FAftertoneLoc::TranslateComposite(const FString& ZhSource)
{
    if (ZhSource.IsEmpty() || GCurrentLanguage != EAftertoneLanguage::En)
    {
        return ZhSource;
    }
    EnsureLoaded(false);

    if (const FString* Exact = GEnTable.Find(ZhSource))
    {
        return *Exact;
    }
    const FString Normalized = NormalizeCanonicalLookup(ZhSource);
    if (Normalized != ZhSource)
    {
        if (const FString* ExactNorm = GEnTable.Find(Normalized))
        {
            return *ExactNorm;
        }
    }

    // Pattern 1: "UV 取证 // <Title>"
    const FString UvPrefix = TEXT("UV 取证 // ");
    if (Normalized.StartsWith(UvPrefix))
    {
        const FString Rest = Normalized.Mid(UvPrefix.Len());
        return FString::Printf(TEXT("UV Forensics // %s"), *TranslateComposite(Rest));
    }

    // Pattern 2: "声纹收录 · <Title>"
    const FString AcousticPrefix = TEXT("声纹收录 · ");
    if (Normalized.StartsWith(AcousticPrefix))
    {
        const FString Rest = Normalized.Mid(AcousticPrefix.Len());
        return FString::Printf(TEXT("Acoustic Log · %s"), *TranslateComposite(Rest));
    }

    // Pattern 3: "<Speaker> // <Title>"
    FString LeftPart, RightPart;
    if (Normalized.Split(TEXT(" // "), &LeftPart, &RightPart))
    {
        return FString::Printf(TEXT("%s // %s"), *TranslateComposite(LeftPart), *TranslateComposite(RightPart));
    }

    // Pattern 4: "<PartA> · <PartB>" (only if at least one side resolves)
    if (Normalized.Split(TEXT(" · "), &LeftPart, &RightPart))
    {
        const FString TL = T(LeftPart);
        const FString TR = T(RightPart);
        if (TL != LeftPart || TR != RightPart)
        {
            return FString::Printf(TEXT("%s · %s"), *TL, *TR);
        }
    }

    return Normalized;
}

bool FAftertoneLoc::ContainsCjk(const FString& Text)
{
    for (int32 i = 0; i < Text.Len(); ++i)
    {
        const uint32 Ch = static_cast<uint32>(Text[i]);
        if ((Ch >= 0x3000 && Ch <= 0x303F)     // CJK Symbols & Punctuation
            || (Ch >= 0x3400 && Ch <= 0x4DBF)  // CJK Unified Ideographs Extension A
            || (Ch >= 0x4E00 && Ch <= 0x9FFF)  // CJK Unified Ideographs
            || (Ch >= 0xF900 && Ch <= 0xFAFF)  // CJK Compatibility Ideographs
            || (Ch >= 0xFF00 && Ch <= 0xFFEF)) // Fullwidth Forms
        {
            return true;
        }
    }
    return false;
}

bool FAftertoneLoc::IsAllowedCjkInEnglishMode(const FString& Text)
{
    FString Trimmed = Text;
    Trimmed.TrimStartAndEndInline();
    // Only the explicit language-selector button label ("简体中文") is permitted to display CJK in English mode.
    return Trimmed == TEXT("简体中文") || Trimmed == TEXT("● 简体中文") || Trimmed == TEXT("语言 / Language");
}

namespace
{
    TMap<FString, FAftertoneCinemaTrackMeta> GCinemaSubtitleTracks;
    bool bGCinemaSubtitlesLoaded = false;
}

FString FAftertoneLoc::GetCinemaSubtitlesFilePath()
{
    return FPaths::ConvertRelativePathToFull(
        FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Localization"), TEXT("cinema_subtitles.json")));
}

bool FAftertoneLoc::EnsureCinemaSubtitlesLoaded(bool bForceReload)
{
    if (bGCinemaSubtitlesLoaded && !bForceReload)
    {
        return GCinemaSubtitleTracks.Num() > 0;
    }
    bGCinemaSubtitlesLoaded = true;
    GCinemaSubtitleTracks.Empty();

    const FString Path = GetCinemaSubtitlesFilePath();
    FString RawJson;
    if (!FFileHelper::LoadFileToString(RawJson, *Path))
    {
        UE_LOG(LogTemp, Warning, TEXT("[AftertoneLoc] cinema_subtitles.json not found at %s"), *Path);
        return false;
    }

    TSharedPtr<FJsonObject> RootObj;
    const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(RawJson);
    if (!FJsonSerializer::Deserialize(Reader, RootObj) || !RootObj.IsValid())
    {
        UE_LOG(LogTemp, Error, TEXT("[AftertoneLoc] Failed to parse cinema_subtitles.json at %s"), *Path);
        return false;
    }

    if (RootObj->Values.Num() == 0)
    {
        UE_LOG(LogTemp, Error, TEXT("[AftertoneLoc] cinema_subtitles.json contains zero film entries at %s"), *Path);
        return false;
    }

    auto FailCinemaJson = [&](const FString& Reason) -> bool
    {
        UE_LOG(LogTemp, Error, TEXT("[AftertoneLoc] Invalid cinema_subtitles.json (%s): %s"), *Path, *Reason);
        GCinemaSubtitleTracks.Empty();
        return false;
    };

    // Strict native JSON type helpers (no implicit string<->number<->bool coercion!)
    auto TryGetStrictNumber = [](const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, double& OutVal) -> bool
    {
        if (!Obj.IsValid()) return false;
        const TSharedPtr<FJsonValue>* Val = Obj->Values.Find(Field);
        if (!Val || !Val->IsValid() || (*Val)->Type != EJson::Number) return false;
        OutVal = (*Val)->AsNumber();
        return FMath::IsFinite(OutVal);
    };
    auto TryGetStrictNonEmptyString = [](const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, FString& OutVal) -> bool
    {
        if (!Obj.IsValid()) return false;
        const TSharedPtr<FJsonValue>* Val = Obj->Values.Find(Field);
        if (!Val || !Val->IsValid() || (*Val)->Type != EJson::String) return false;
        OutVal = (*Val)->AsString();
        return !OutVal.TrimStartAndEnd().IsEmpty();
    };

    for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : RootObj->Values)
    {
        if (Pair.Key.TrimStartAndEnd().IsEmpty() || !Pair.Value.IsValid() || Pair.Value->Type != EJson::Object)
        {
            return FailCinemaJson(FString::Printf(TEXT("film '%s' is not a JSON object"), *Pair.Key));
        }
        const TSharedPtr<FJsonObject> FilmObj = Pair.Value->AsObject();
        if (!FilmObj.IsValid())
        {
            return FailCinemaJson(FString::Printf(TEXT("film '%s' object pointer invalid"), *Pair.Key));
        }

        double DurationVal = 0.0;
        if (!TryGetStrictNumber(FilmObj, TEXT("duration_sec"), DurationVal)
            || DurationVal <= 0.0 || DurationVal > 3600.0)
        {
            return FailCinemaJson(FString::Printf(TEXT("film '%s' missing or invalid strict numeric duration_sec"), *Pair.Key));
        }

        FAftertoneCinemaTrackMeta Meta;
        Meta.FilmId = Pair.Key;
        Meta.DurationSec = static_cast<float>(DurationVal);

        const TSharedPtr<FJsonObject>* TcObjPtr = nullptr;
        if (!FilmObj->TryGetObjectField(TEXT("title_card"), TcObjPtr) || !TcObjPtr || !TcObjPtr->IsValid())
        {
            return FailCinemaJson(FString::Printf(TEXT("film '%s' missing valid title_card object"), *Pair.Key));
        }
        {
            const TSharedPtr<FJsonObject>& TcObj = *TcObjPtr;
            double TcStart = 0.0;
            double TcEnd = 0.0;
            if (!TryGetStrictNumber(TcObj, TEXT("start_sec"), TcStart)
                || !TryGetStrictNumber(TcObj, TEXT("end_sec"), TcEnd)
                || TcStart < 0.0 || TcEnd <= TcStart || TcEnd > DurationVal + 0.25)
            {
                return FailCinemaJson(FString::Printf(TEXT("film '%s' title_card has invalid start_sec/end_sec"), *Pair.Key));
            }
            Meta.TitleCard.StartSec = static_cast<float>(TcStart);
            Meta.TitleCard.EndSec = static_cast<float>(TcEnd);
            if (!TryGetStrictNonEmptyString(TcObj, TEXT("kicker"), Meta.TitleCard.Kicker)
                || !TryGetStrictNonEmptyString(TcObj, TEXT("main_title"), Meta.TitleCard.MainTitle)
                || !TryGetStrictNonEmptyString(TcObj, TEXT("subtitle"), Meta.TitleCard.Subtitle))
            {
                return FailCinemaJson(FString::Printf(TEXT("film '%s' title_card missing non-empty string fields"), *Pair.Key));
            }
        }

        const TArray<TSharedPtr<FJsonValue>>* CuesArr = nullptr;
        if (!FilmObj->TryGetArrayField(TEXT("cues"), CuesArr) || !CuesArr || CuesArr->Num() == 0)
        {
            return FailCinemaJson(FString::Printf(TEXT("film '%s' missing non-empty cues array"), *Pair.Key));
        }
        double PrevCueEnd = -1.0;
        for (int32 CueIdx = 0; CueIdx < CuesArr->Num(); ++CueIdx)
        {
            const TSharedPtr<FJsonValue>& CueVal = (*CuesArr)[CueIdx];
            if (!CueVal.IsValid() || CueVal->Type != EJson::Object)
            {
                return FailCinemaJson(FString::Printf(TEXT("film '%s' cue[%d] is not a JSON object"), *Pair.Key, CueIdx));
            }
            const TSharedPtr<FJsonObject> CueObj = CueVal->AsObject();
            if (!CueObj.IsValid())
            {
                return FailCinemaJson(FString::Printf(TEXT("film '%s' cue[%d] object invalid"), *Pair.Key, CueIdx));
            }
            double CueStart = 0.0;
            double CueEnd = 0.0;
            if (!TryGetStrictNumber(CueObj, TEXT("start_sec"), CueStart)
                || !TryGetStrictNumber(CueObj, TEXT("end_sec"), CueEnd)
                || CueStart < 0.0 || CueEnd <= CueStart || CueEnd > DurationVal + 0.25
                || (PrevCueEnd >= 0.0 && CueStart < PrevCueEnd - 0.01))
            {
                return FailCinemaJson(FString::Printf(TEXT("film '%s' cue[%d] has invalid or overlapping start_sec/end_sec"), *Pair.Key, CueIdx));
            }
            PrevCueEnd = CueEnd;
            FAftertoneCinemaSubtitleCue Cue;
            Cue.StartSec = static_cast<float>(CueStart);
            Cue.EndSec = static_cast<float>(CueEnd);
            if (!TryGetStrictNonEmptyString(CueObj, TEXT("style"), Cue.Style)
                || !TryGetStrictNonEmptyString(CueObj, TEXT("text"), Cue.Text))
            {
                return FailCinemaJson(FString::Printf(TEXT("film '%s' cue[%d] missing non-empty string style/text"), *Pair.Key, CueIdx));
            }
            Meta.Cues.Add(MoveTemp(Cue));
        }

        GCinemaSubtitleTracks.Add(Pair.Key, MoveTemp(Meta));
    }

    // Require all 8 canonical cinema films (exact parity with Scripts/validate_localization.py!)
    static const TCHAR* RequiredFilms[8] = {
        TEXT("intro"), TEXT("allhands"), TEXT("lifeline"), TEXT("nursery"),
        TEXT("public"), TEXT("redacted"), TEXT("ferrynursery"), TEXT("ferrywell")
    };
    for (const TCHAR* ReqFilm : RequiredFilms)
    {
        if (!GCinemaSubtitleTracks.Contains(ReqFilm))
        {
            return FailCinemaJson(FString::Printf(TEXT("missing required film '%s'"), ReqFilm));
        }
    }

    UE_LOG(LogTemp, Log, TEXT("[AftertoneLoc] Loaded %d cinema subtitle tracks from %s"), GCinemaSubtitleTracks.Num(), *Path);
    return GCinemaSubtitleTracks.Num() >= 8;
}

const FAftertoneCinemaTrackMeta* FAftertoneLoc::GetCinemaTrackMeta(const FString& FilmId)
{
    if (FilmId.IsEmpty()) return nullptr;
    EnsureCinemaSubtitlesLoaded(false);
    return GCinemaSubtitleTracks.Find(FilmId);
}

bool FAftertoneLoc::GetActiveCinemaSubtitle(const FString& FilmId, float TimeSec, FAftertoneCinemaSubtitleCue& OutCue)
{
    const FAftertoneCinemaTrackMeta* Meta = GetCinemaTrackMeta(FilmId);
    if (!Meta) return false;
    for (const FAftertoneCinemaSubtitleCue& Cue : Meta->Cues)
    {
        if (TimeSec >= Cue.StartSec && TimeSec <= Cue.EndSec)
        {
            OutCue = Cue;
            return true;
        }
    }
    return false;
}

bool FAftertoneLoc::GetActiveCinemaTitleCard(const FString& FilmId, float TimeSec, FAftertoneCinemaTitleCard& OutCard, float& OutAlpha)
{
    const FAftertoneCinemaTrackMeta* Meta = GetCinemaTrackMeta(FilmId);
    if (!Meta) return false;
    const FAftertoneCinemaTitleCard& TC = Meta->TitleCard;
    if (TC.EndSec <= TC.StartSec || TC.MainTitle.IsEmpty()) return false;
    if (TimeSec < TC.StartSec || TimeSec > TC.EndSec) return false;

    const float FadeIn = FMath::Clamp((TimeSec - TC.StartSec) / 0.55f, 0.f, 1.f);
    const float FadeOut = FMath::Clamp((TC.EndSec - TimeSec) / 0.70f, 0.f, 1.f);
    OutCard = TC;
    OutAlpha = FMath::Clamp(FMath::Min(FadeIn, FadeOut), 0.f, 1.f);
    return true;
}
