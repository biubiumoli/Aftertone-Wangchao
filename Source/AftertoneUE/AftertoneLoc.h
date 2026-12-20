#pragma once

#include "CoreMinimal.h"

enum class EAftertoneLanguage : uint8
{
    ZhCN = 0,
    En = 1
};

struct FAftertoneCinemaSubtitleCue
{
    float StartSec = 0.f;
    float EndSec = 0.f;
    FString Style; // "narrative", "voice", "radio"
    FString Text;  // Canonical Chinese source key (localized live via ALOC())
};

struct FAftertoneCinemaTitleCard
{
    float StartSec = 0.f;
    float EndSec = 0.f;
    FString Kicker;
    FString MainTitle;
    FString Subtitle;
};

struct FAftertoneCinemaTrackMeta
{
    FString FilmId;
    float DurationSec = 0.f;
    FAftertoneCinemaTitleCard TitleCard;
    TArray<FAftertoneCinemaSubtitleCue> Cues;
};

/**
 * Data-driven runtime Chinese/English localization engine for AFTERTONE: WANGCHAO.
 *
 * Design invariants:
 * - Canonical Chinese source strings serve as lookup keys into Content/Localization/en.json
 *   (staged as NonUFS so both macOS and Win64 Shipping binaries load it with zero cooking friction).
 * - Save v5 (aftertone_slot0.json) stores ASCII internal IDs + canonical Chinese Journal fields;
 *   rendering passes through TranslateComposite() so old Chinese saves display 100% English in EN
 *   mode and new EN-session saves display 100% Chinese in ZH mode.
 * - Switching language live requires zero restart and never alters gameplay state or flags.
 */
class FAftertoneLoc
{
public:
    static void SetLanguage(EAftertoneLanguage NewLang);
    static void SetLanguageFromCode(const FString& LangCode);
    static EAftertoneLanguage GetLanguage();
    static FString GetLanguageCode();
    static bool IsEnglish();
    static bool IsCliLanguageOverrideActive();
    static void ApplyCliLanguageOverrideIfPresent();
    static void MarkUserExplicitLanguageChange();

    static bool EnsureLoaded(bool bForceReload = false);
    static int32 GetLoadedEntryCount();
    static FString GetLocalizationFilePath();

    // Exact source-key lookup (returns ZhSource directly in ZhCN mode or if fallback needed)
    static FString T(const TCHAR* ZhSource);
    static FString T(const FString& ZhSource);

    // Runtime-localized printf formatter (UE 5.8 TCheckedFormatString requires compile-time literals;
    // Fmt resolves ZhFmt via en.json first, then formats with FCString::GetVarArgs on Mac & Win64)
    static FString VARARGS Fmt(const TCHAR* ZhFmt, ...);

    // Context-qualified lookup: tries "[ContextKey]ZhSource" first, then "ZhSource"
    static FString TCtx(const TCHAR* ContextKey, const TCHAR* ZhSource);

    // Composite lookup for persisted Journal titles/bodies (handles "UV 取证 // X", "声纹收录 · X", "A // B")
    static FString TranslateComposite(const FString& ZhSource);

    // Shared Unicode CJK detector used by the runtime QA Untranslated CJK Leak Guard
    static bool ContainsCjk(const FString& Text);
    static bool IsAllowedCjkInEnglishMode(const FString& Text);

    // v4.0 C2: Real-time bilingual cinema subtitle & title-card timeline (Content/Localization/cinema_subtitles.json)
    static bool EnsureCinemaSubtitlesLoaded(bool bForceReload = false);
    static FString GetCinemaSubtitlesFilePath();
    static const FAftertoneCinemaTrackMeta* GetCinemaTrackMeta(const FString& FilmId);
    static bool GetActiveCinemaSubtitle(const FString& FilmId, float TimeSec, FAftertoneCinemaSubtitleCue& OutCue);
    static bool GetActiveCinemaTitleCard(const FString& FilmId, float TimeSec, FAftertoneCinemaTitleCard& OutCard, float& OutAlpha);
};

// Concise call-site helpers (safe inside FString::Printf(*ALOC(TEXT("...")), ...) full-expressions;
// never store *ALOC(...) into a raw const TCHAR* variable!)
#define ALOC(Expr) FAftertoneLoc::T(Expr)
#define ALOC_COMP(Expr) FAftertoneLoc::TranslateComposite(Expr)
#define ALOC_CTX(Ctx, Expr) FAftertoneLoc::TCtx(Ctx, Expr)
