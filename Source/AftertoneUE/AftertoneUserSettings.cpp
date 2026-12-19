#include "AftertoneUserSettings.h"

#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "GameFramework/GameUserSettings.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

namespace
{
static void SetCVarIntGameOverride(const TCHAR* Name, int32 Value)
{
    if (IConsoleVariable* CVar = IConsoleManager::Get().FindConsoleVariable(Name))
    {
        // ECVF_SetByGameOverride (0x09000000) intentionally outranks ProjectSetting (0x04) & SystemSettingsIni (0x05)
        // in UE 5.8 IConsoleManager.h while still allowing explicit CLI/Console overrides, and works in UE_BUILD_SHIPPING.
        CVar->Set(Value, ECVF_SetByGameOverride);
    }
}

static void SetCVarFloatGameOverride(const TCHAR* Name, float Value)
{
    if (IConsoleVariable* CVar = IConsoleManager::Get().FindConsoleVariable(Name))
    {
        CVar->Set(Value, ECVF_SetByGameOverride);
    }
}
} // namespace

const TArray<FAftertoneKeybindEntry>& FAftertoneUserSettingsStore::GetAllKeybindDefs()
{
    static const TArray<FAftertoneKeybindEntry> Defs = {
        { TEXT("Interact"),    TEXT("交互 / 检视 / 拧阀"),         EKeys::E },
        { TEXT("Earpiece"),    TEXT("切换听诊耳机（保留右键）"),    EKeys::Q },
        { TEXT("Flashlight"),  TEXT("战术白光工作灯"),              EKeys::F },
        { TEXT("UvLamp"),      TEXT("365nm 紫外勘察灯"),            EKeys::V },
        { TEXT("RecLamp"),     TEXT("声学录音笔开关"),              EKeys::R },
        { TEXT("PassInspect"), TEXT("检视旧工牌"),                  EKeys::G },
        { TEXT("Journal"),     TEXT("调查板 / 线索手记"),           EKeys::Tab },
        { TEXT("MinimalHud"),  TEXT("极简 HUD 切换"),               EKeys::H },
        { TEXT("Crouch"),      TEXT("下蹲 / 钻入风道"),             EKeys::C },
        { TEXT("Zoom"),        TEXT("专注推镜观察"),                EKeys::Z },
    };
    return Defs;
}

FAftertoneUserPrefs::FAftertoneUserPrefs()
{
    ResetDefaults();
}

void FAftertoneUserPrefs::ResetDefaults()
{
    GraphicsPreset = 2;
    MouseSensitivity = 1.0f;
    bInvertY = false;
    WorldFovDeg = 82.0f;
    MasterVolume = 1.0f;
    BgmVolume = 1.0f;
    VoiceVolume = 1.0f;
    SfxVolume = 1.0f;
    WindowMode = 1;
    ResolutionX = 1920;
    ResolutionY = 1080;
    SubtitleSizeMode = 0;
    ResetKeyBindingsOnly();
}

void FAftertoneUserPrefs::ResetKeyBindingsOnly()
{
    KeyBindings.Empty();
    for (const FAftertoneKeybindEntry& Entry : FAftertoneUserSettingsStore::GetAllKeybindDefs())
    {
        KeyBindings.Add(Entry.ActionId, Entry.DefaultKey);
    }
}

void FAftertoneUserPrefs::ClampAll()
{
    GraphicsPreset = FMath::Clamp(GraphicsPreset, 0, 3);
    MouseSensitivity = FMath::Clamp(MouseSensitivity, 0.30f, 2.50f);
    WorldFovDeg = FMath::Clamp(WorldFovDeg, 75.0f, 100.0f);
    MasterVolume = FMath::Clamp(MasterVolume, 0.0f, 1.0f);
    BgmVolume = FMath::Clamp(BgmVolume, 0.0f, 1.0f);
    VoiceVolume = FMath::Clamp(VoiceVolume, 0.0f, 1.0f);
    SfxVolume = FMath::Clamp(SfxVolume, 0.0f, 1.0f);
    WindowMode = FMath::Clamp(WindowMode, 0, 2);
    ResolutionX = FMath::Clamp(ResolutionX, 1280, 3840);
    ResolutionY = FMath::Clamp(ResolutionY, 720, 2160);
    SubtitleSizeMode = FMath::Clamp(SubtitleSizeMode, 0, 1);

    for (const FAftertoneKeybindEntry& Entry : FAftertoneUserSettingsStore::GetAllKeybindDefs())
    {
        FKey* Found = KeyBindings.Find(Entry.ActionId);
        if (!Found || !Found->IsValid() || !FAftertoneUserSettingsStore::IsAllowedRebindKey(*Found))
        {
            KeyBindings.Add(Entry.ActionId, Entry.DefaultKey);
        }
    }
}

FKey FAftertoneUserPrefs::GetBoundKey(FName ActionId) const
{
    if (const FKey* Found = KeyBindings.Find(ActionId))
    {
        if (Found->IsValid()) return *Found;
    }
    for (const FAftertoneKeybindEntry& Entry : FAftertoneUserSettingsStore::GetAllKeybindDefs())
    {
        if (Entry.ActionId == ActionId) return Entry.DefaultKey;
    }
    return EKeys::Invalid;
}

bool FAftertoneUserPrefs::SetBoundKey(FName ActionId, FKey NewKey)
{
    if (!FAftertoneUserSettingsStore::IsAllowedRebindKey(NewKey))
    {
        return false;
    }
    const FKey OldKey = GetBoundKey(ActionId);
    if (OldKey == NewKey) return true;

    // Swap cleanly if another customizable action already owns NewKey so no action is ever left unbound!
    for (auto& Pair : KeyBindings)
    {
        if (Pair.Key != ActionId && Pair.Value == NewKey)
        {
            Pair.Value = OldKey;
            break;
        }
    }
    KeyBindings.Add(ActionId, NewKey);
    return true;
}

FString FAftertoneUserPrefs::GetActionKeyShortLabel(FName ActionId) const
{
    return FAftertoneUserSettingsStore::FormatKeyShortName(GetBoundKey(ActionId));
}

FString FAftertoneUserSettingsStore::FormatKeyShortName(const FKey& Key)
{
    if (!Key.IsValid()) return TEXT("?");
    if (Key == EKeys::Tab) return TEXT("Tab");
    if (Key == EKeys::LeftShift || Key == EKeys::RightShift) return TEXT("Shift");
    if (Key == EKeys::LeftControl || Key == EKeys::RightControl) return TEXT("Ctrl");
    if (Key == EKeys::LeftAlt || Key == EKeys::RightAlt) return TEXT("Alt");
    if (Key == EKeys::MiddleMouseButton) return TEXT("中键");
    if (Key == EKeys::ThumbMouseButton) return TEXT("侧键1");
    if (Key == EKeys::ThumbMouseButton2) return TEXT("侧键2");
    return Key.GetDisplayName(false).ToString();
}

bool FAftertoneUserSettingsStore::IsAllowedRebindKey(const FKey& Key)
{
    if (!Key.IsValid()) return false;
    // Protect core system, movement, numeric choice, save/load and primary click keys from accidental overwrite
    if (Key == EKeys::Escape || Key == EKeys::SpaceBar || Key == EKeys::Enter
        || Key == EKeys::W || Key == EKeys::A || Key == EKeys::S || Key == EKeys::D
        || Key == EKeys::Up || Key == EKeys::Down || Key == EKeys::Left || Key == EKeys::Right
        || Key == EKeys::One || Key == EKeys::Two || Key == EKeys::Three || Key == EKeys::Four || Key == EKeys::Five
        || Key == EKeys::F5 || Key == EKeys::F9
        || Key == EKeys::LeftMouseButton || Key == EKeys::RightMouseButton
        || Key == EKeys::MouseScrollUp || Key == EKeys::MouseScrollDown
        || Key == EKeys::MouseX || Key == EKeys::MouseY || Key == EKeys::Mouse2D)
    {
        return false;
    }
    if (Key.IsAxis1D() || Key.IsAxis2D() || Key.IsAxis3D() || Key.IsTouch() || Key.IsGesture())
    {
        return false;
    }
    return true;
}

FString FAftertoneUserSettingsStore::GetPrefsFilePath()
{
    return FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Config/AftertoneUserPrefs.json"));
}

bool FAftertoneUserSettingsStore::Load(FAftertoneUserPrefs& OutPrefs)
{
    OutPrefs.ResetDefaults();
    const FString Path = GetPrefsFilePath();
    FString Raw;
    if (!FFileHelper::LoadFileToString(Raw, *Path))
    {
        return false;
    }

    TSharedPtr<FJsonObject> Root;
    TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Raw);
    if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
    {
        return false;
    }

    int32 IntVal = 0;
    double NumVal = 0.0;
    bool BoolVal = false;
    if (Root->TryGetNumberField(TEXT("graphicsPreset"), IntVal)) OutPrefs.GraphicsPreset = IntVal;
    if (Root->TryGetNumberField(TEXT("mouseSensitivity"), NumVal)) OutPrefs.MouseSensitivity = static_cast<float>(NumVal);
    if (Root->TryGetBoolField(TEXT("invertY"), BoolVal)) OutPrefs.bInvertY = BoolVal;
    if (Root->TryGetNumberField(TEXT("worldFovDeg"), NumVal)) OutPrefs.WorldFovDeg = static_cast<float>(NumVal);
    if (Root->TryGetNumberField(TEXT("masterVolume"), NumVal)) OutPrefs.MasterVolume = static_cast<float>(NumVal);
    if (Root->TryGetNumberField(TEXT("bgmVolume"), NumVal)) OutPrefs.BgmVolume = static_cast<float>(NumVal);
    if (Root->TryGetNumberField(TEXT("voiceVolume"), NumVal)) OutPrefs.VoiceVolume = static_cast<float>(NumVal);
    if (Root->TryGetNumberField(TEXT("sfxVolume"), NumVal)) OutPrefs.SfxVolume = static_cast<float>(NumVal);
    if (Root->TryGetNumberField(TEXT("windowMode"), IntVal)) OutPrefs.WindowMode = IntVal;
    if (Root->TryGetNumberField(TEXT("resolutionX"), IntVal)) OutPrefs.ResolutionX = IntVal;
    if (Root->TryGetNumberField(TEXT("resolutionY"), IntVal)) OutPrefs.ResolutionY = IntVal;
    if (Root->TryGetNumberField(TEXT("subtitleSizeMode"), IntVal)) OutPrefs.SubtitleSizeMode = IntVal;

    const TSharedPtr<FJsonObject>* KeysObj = nullptr;
    if (Root->TryGetObjectField(TEXT("keyBindings"), KeysObj) && KeysObj && KeysObj->IsValid())
    {
        for (const FAftertoneKeybindEntry& Def : GetAllKeybindDefs())
        {
            FString KeyName;
            if ((*KeysObj)->TryGetStringField(Def.ActionId.ToString(), KeyName) && !KeyName.IsEmpty())
            {
                const FKey ParsedKey(*KeyName);
                if (IsAllowedRebindKey(ParsedKey))
                {
                    OutPrefs.KeyBindings.Add(Def.ActionId, ParsedKey);
                }
            }
        }
    }

    OutPrefs.ClampAll();
    return true;
}

bool FAftertoneUserSettingsStore::Save(const FAftertoneUserPrefs& Prefs)
{
    FAftertoneUserPrefs Clean = Prefs;
    Clean.ClampAll();

    TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
    Root->SetNumberField(TEXT("schemaVersion"), 1);
    Root->SetNumberField(TEXT("graphicsPreset"), Clean.GraphicsPreset);
    Root->SetNumberField(TEXT("mouseSensitivity"), Clean.MouseSensitivity);
    Root->SetBoolField(TEXT("invertY"), Clean.bInvertY);
    Root->SetNumberField(TEXT("worldFovDeg"), Clean.WorldFovDeg);
    Root->SetNumberField(TEXT("masterVolume"), Clean.MasterVolume);
    Root->SetNumberField(TEXT("bgmVolume"), Clean.BgmVolume);
    Root->SetNumberField(TEXT("voiceVolume"), Clean.VoiceVolume);
    Root->SetNumberField(TEXT("sfxVolume"), Clean.SfxVolume);
    Root->SetNumberField(TEXT("windowMode"), Clean.WindowMode);
    Root->SetNumberField(TEXT("resolutionX"), Clean.ResolutionX);
    Root->SetNumberField(TEXT("resolutionY"), Clean.ResolutionY);
    Root->SetNumberField(TEXT("subtitleSizeMode"), Clean.SubtitleSizeMode);

    TSharedRef<FJsonObject> KeysObj = MakeShared<FJsonObject>();
    for (const FAftertoneKeybindEntry& Def : GetAllKeybindDefs())
    {
        const FKey K = Clean.GetBoundKey(Def.ActionId);
        KeysObj->SetStringField(Def.ActionId.ToString(), K.GetFName().ToString());
    }
    Root->SetObjectField(TEXT("keyBindings"), KeysObj);

    FString OutJson;
    TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutJson);
    if (!FJsonSerializer::Serialize(Root, Writer))
    {
        return false;
    }

    const FString Path = GetPrefsFilePath();
    IFileManager::Get().MakeDirectory(*FPaths::GetPath(Path), true);
    return FFileHelper::SaveStringToFile(OutJson, *Path, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}

void FAftertoneUserSettingsStore::ApplyGraphicsPresetCVars(int32 PresetIndex)
{
    const int32 Idx = FMath::Clamp(PresetIndex, 0, 3);

    struct FPresetTable
    {
        int32 GiMethod;
        int32 ReflMethod;
        float ScreenPct;
        int32 ContactShadows;
        int32 PoolSizeMB;
        int32 VsmMaxPages;
        int32 HairUseCards;
    };

    static const FPresetTable Presets[4] = {
        // 0: Low — Disable Lumen GI/reflections, HairStrands -> Cards, lean 1000 MB pool / 1024 VSM pages
        { 0, 2,  75.0f, 0, 1000, 1024, 1 },
        // 1: Medium — Balanced Lumen GI/reflections, 85% TSR, HairStrands -> Cards, 1800 MB pool / 1536 VSM pages
        { 1, 1,  85.0f, 1, 1800, 1536, 1 },
        // 2: High (Recommended) — Full Lumen GI + VSM + Real HairStrands, 2600 MB pool / 2560 VSM pages (zero Clinic overflow!)
        { 1, 1, 100.0f, 1, 2600, 2560, 0 },
        // 3: Cinematic — Maximum Lumen + ContactShadows + Real HairStrands, 3500 MB pool / 3584 VSM pages
        { 1, 1, 100.0f, 1, 3500, 3584, 0 },
    };

    const FPresetTable& P = Presets[Idx];
    SetCVarIntGameOverride(TEXT("r.DynamicGlobalIlluminationMethod"), P.GiMethod);
    SetCVarIntGameOverride(TEXT("r.ReflectionMethod"), P.ReflMethod);
    SetCVarFloatGameOverride(TEXT("r.ScreenPercentage"), P.ScreenPct);
    SetCVarIntGameOverride(TEXT("r.ContactShadows"), P.ContactShadows);
    SetCVarIntGameOverride(TEXT("r.Streaming.PoolSize"), P.PoolSizeMB);
    SetCVarIntGameOverride(TEXT("r.Shadow.Virtual.MaxPhysicalPages"), P.VsmMaxPages);
    SetCVarIntGameOverride(TEXT("r.HairStrands.UseCardsInsteadOfStrands"), P.HairUseCards);

    UE_LOG(LogTemp, Display,
        TEXT("[AftertoneSettings] Applied Preset=%d GI=%d Refl=%d ScreenPct=%.0f ContactShadows=%d PoolMB=%d VsmPages=%d HairCards=%d"),
        Idx, P.GiMethod, P.ReflMethod, P.ScreenPct, P.ContactShadows, P.PoolSizeMB, P.VsmMaxPages, P.HairUseCards);
}

void FAftertoneUserSettingsStore::ApplyDisplayModeAndResolution(int32 WindowModeIdx, int32 ResX, int32 ResY)
{
    UGameUserSettings* Settings = GEngine ? GEngine->GetGameUserSettings() : nullptr;
    if (!Settings) return;

    EWindowMode::Type Mode = EWindowMode::WindowedFullscreen;
    if (WindowModeIdx == 0) Mode = EWindowMode::Fullscreen;
    else if (WindowModeIdx == 2) Mode = EWindowMode::Windowed;

    const FIntPoint TargetRes(FMath::Clamp(ResX, 1280, 3840), FMath::Clamp(ResY, 720, 2160));
    Settings->SetFullscreenMode(Mode);
    Settings->SetScreenResolution(TargetRes);
    Settings->ApplyResolutionSettings(false);
    Settings->SaveSettings();

    UE_LOG(LogTemp, Display, TEXT("[AftertoneSettings] Display applied Mode=%d Res=%dx%d"),
        WindowModeIdx, TargetRes.X, TargetRes.Y);
}
