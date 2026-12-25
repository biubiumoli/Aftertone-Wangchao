#pragma once

#include "CoreMinimal.h"
#include "InputCoreTypes.h"

struct FAftertoneKeybindEntry
{
    FName ActionId = NAME_None;
    const TCHAR* DisplayLabel = nullptr;
    FKey DefaultKey;
};

struct FAftertoneUserPrefs
{
    int32 GraphicsPreset = 2;       // 0=Low, 1=Medium, 2=High (Recommended), 3=Cinematic
    float MouseSensitivity = 1.0f;  // 0.30..2.50
    float GamepadSensitivity = 1.0f;// 0.30..2.50
    bool bInvertY = false;
    float WorldFovDeg = 82.0f;      // 75..100 (FirstPersonFieldOfView stays locked at 58.0!)

    float MasterVolume = 1.0f;      // 0..1
    float BgmVolume = 1.0f;         // 0..1
    float VoiceVolume = 1.0f;       // 0..1
    float SfxVolume = 1.0f;         // 0..1

    int32 WindowMode = 1;           // 0=Fullscreen, 1=WindowedFullscreen, 2=Windowed
    int32 ResolutionX = 1920;
    int32 ResolutionY = 1080;

    int32 SubtitleSizeMode = 0;     // 0=Standard (1.0x), 1=Large (1.22x)
    FString Language = TEXT("zh-CN"); // "zh-CN" or "en"

    TMap<FName, FKey> KeyBindings;

    FAftertoneUserPrefs();
    void ResetDefaults();
    void ResetKeyBindingsOnly();
    void ClampAll();

    FKey GetBoundKey(FName ActionId) const;
    bool SetBoundKey(FName ActionId, FKey NewKey);
    FString GetActionKeyShortLabel(FName ActionId) const;

    float GetEffectiveBgmGain() const { return FMath::Clamp(MasterVolume * BgmVolume, 0.f, 1.f); }
    float GetEffectiveVoiceGain() const { return FMath::Clamp(MasterVolume * VoiceVolume, 0.f, 1.f); }
    float GetEffectiveSfxGain() const { return FMath::Clamp(MasterVolume * SfxVolume, 0.f, 1.f); }
    float GetSubtitleFontScale() const { return (SubtitleSizeMode == 1) ? 1.22f : 1.0f; }
};

class FAftertoneUserSettingsStore
{
public:
    static FString GetPrefsFilePath();
    static void SetPrefsPathOverride(const FString& InPath);
    static void ClearPrefsPathOverride();
    static bool HasPrefsPathOverride();

    static bool Load(FAftertoneUserPrefs& OutPrefs);
    static bool Save(const FAftertoneUserPrefs& Prefs);

    // Process-wide cached audio gains so world actors (e.g. AftertoneInteractable doors/unlocks)
    // always honor active Master/BGM/Voice/SFX settings even if PlayerPawn is unavailable!
    static void UpdateActiveAudioGains(const FAftertoneUserPrefs& Prefs);
    static float GetGlobalEffectiveBgmGain();
    static float GetGlobalEffectiveVoiceGain();
    static float GetGlobalEffectiveSfxGain();

    // Strictly uses IConsoleManager::FindConsoleVariable(...)->Set(..., ECVF_SetByGameOverride)
    // so presets genuinely execute in BOTH Development Editor and Shipping binaries (never stripped like GEngine->Exec)!
    static constexpr int32 MinResX = 320;
    static constexpr int32 MaxResX = 7680;
    static constexpr int32 MinResY = 240;
    static constexpr int32 MaxResY = 4320;
    static void ClampResolution(int32& InOutX, int32& InOutY);

    static void ApplyGraphicsPresetCVars(int32 PresetIndex);
    static void QueryActualViewportDisplay(int32& OutWindowModeIdx, int32& OutResX, int32& OutResY);
    static void ApplyDisplayModeAndResolution(int32 WindowModeIdx, int32 ResX, int32 ResY,
        int32* OutConfirmedMode = nullptr, int32* OutConfirmedX = nullptr, int32* OutConfirmedY = nullptr);

    static const TArray<FAftertoneKeybindEntry>& GetAllKeybindDefs();
    static FString GetKeybindDisplayLabel(const FAftertoneKeybindEntry& Entry);
    static bool IsValidActionId(FName ActionId);
    static FString FormatKeyShortName(const FKey& Key);
    static bool IsAllowedRebindKey(const FKey& Key);
};
