#include "AftertoneClinic.h"
#include "AftertoneLoc.h"
#include "AftertoneStorySubsystem.h"
#include "SAftertoneHUD.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/LocalLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Framework/Application/SlateApplication.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"
#include "Sound/SoundBase.h"

namespace
{
struct FRadioStationDef
{
    float FreqMHz = 0.f;
    const TCHAR* NoteId = nullptr;
    const TCHAR* Title = nullptr;
    const TCHAR* AudioPath = nullptr;
};

static const FRadioStationDef GOrbitalStations[4] = {
    { 91.4f,  TEXT("radio_914"),  TEXT("91.4 MHz · 东海近岸溢波：旧港气象过境窗口 00:12–00:21"),   TEXT("/Game/Audio/Radio/radio_dock") },
    { 96.8f,  TEXT("radio_968"),  TEXT("96.8 MHz · 潮汛号靠泊通话：左舷灯常亮，我们不走"),          TEXT("/Game/Audio/Radio/radio_commons") },
    { 101.2f, TEXT("radio_1012"), TEXT("101.2 MHz · 第七苗圃哼唱：跑调的鲸鱼歌（数到五笑场）"),      TEXT("/Game/Audio/M3/Radio/radio_garden") },
    { 106.6f, TEXT("radio_1066"), TEXT("106.6 MHz · 私改民频中继：这里是第七苗圃，请不要报零……"), TEXT("/Game/Audio/M4/Radio/radio_antenna") },
};

static bool ActorHasTagOrName(const AActor* A, const TCHAR* Key)
{
    if (!A || !Key) return false;
    if (A->Tags.Contains(FName(Key))) return true;
    return A->GetName().Contains(Key, ESearchCase::IgnoreCase);
}
} // namespace

void AAftertoneClinicCharacter::GetRadioStationTable(TArray<float>& OutFreqs)
{
    OutFreqs.Reset(4);
    for (int32 i = 0; i < 4; ++i)
    {
        OutFreqs.Add(GOrbitalStations[i].FreqMHz);
    }
}

void AAftertoneClinicCharacter::InitV31WorldSystems()
{
    UWorld* W = GetWorld();
    if (!W) return;

    UvSpots.Empty();
    V31Toys.Empty();
    LiftBlackoutLights.Empty();
    LiftBlackoutWasVisible.Empty();
    bLiftLightsCut = false;
    LiftArcLight.Reset();
    LiftEmergencyLight.Reset();
    MistGlowLight.Reset();
    RadioStaticAudio.Reset();
    RadioStationAudio.Reset();

    // 1. Discover the 6 V31_UV_* decals directly from level actors (zero coordinate drift if map tweaked!)
    struct FUvMapDef { const TCHAR* ActorKey; const TCHAR* ClueId; };
    static const FUvMapDef UvDefs[6] = {
        { TEXT("V31_UV_BoardStamp"),    TEXT("uv_board") },
        { TEXT("V31_UV_CabinetWhale"),  TEXT("uv_whale") },
        { TEXT("V31_UV_ClinicCoolant"), TEXT("uv_clinic") },
        { TEXT("V31_UV_PumpsWindow"),   TEXT("uv_pumps") },
        { TEXT("V31_UV_NurseryStars"),  TEXT("uv_nursery") },
        { TEXT("V31_UV_ArchiveSeal"),   TEXT("uv_archive") },
    };

    // 2. Discover V31_Toy_* world toys & pair lamps to real UE LocalLightComponents + V20_Plaque_* wall plaques (Kind=4)
    struct FToyDef { const TCHAR* ActorKey; int32 Kind; const TCHAR* NoteId; const TCHAR* LightHint; };
    static const FToyDef ToyDefs[18] = {
        { TEXT("V31_Toy_Lamp_Dock"),           0, nullptr,                       TEXT("Dock") },
        { TEXT("V31_Toy_Lamp_Quarters"),       0, nullptr,                       TEXT("Quarters") },
        { TEXT("V31_Toy_Lamp_Clinic"),         0, nullptr,                       TEXT("Clinic") },
        { TEXT("V31_Toy_Lamp_NurseryGrow"),    0, nullptr,                       TEXT("Garden") },
        { TEXT("V31_Toy_Lamp_Archive"),        0, nullptr,                       TEXT("Archive") },
        { TEXT("V31_Toy_Lamp_Lift"),           0, nullptr,                       TEXT("Lift") },
        { TEXT("V31_Toy_Door_DockLocker"),     1, TEXT("note_dock_locker"),      TEXT("") },
        { TEXT("V31_Toy_Door_QuartersDrawer"), 1, TEXT("note_quarters_drawer"),  TEXT("") },
        { TEXT("V31_Toy_Door_ClinicCabinet"),  1, TEXT("note_clinic_cabinet"),   TEXT("") },
        { TEXT("V31_Toy_Door_ArchiveCabinet"), 1, TEXT("note_archive_cabinet"),  TEXT("") },
        { TEXT("V31_Toy_Radio_Quarters"),      2, nullptr,                       TEXT("") },
        { TEXT("V31_Toy_Radio_Commons"),       2, nullptr,                       TEXT("") },
        { TEXT("V31_Toy_Mist_Nursery"),        3, TEXT("mist_nursery"),          TEXT("") },
        { TEXT("V20_Plaque_Boyle"),            4, TEXT("plaque_boyle"),          TEXT("") },
        { TEXT("V20_Plaque_LifeSupport"),      4, TEXT("plaque_eclss"),          TEXT("") },
        { TEXT("V20_Plaque_NurseryRoster"),    4, TEXT("plaque_nursery"),        TEXT("") },
        { TEXT("V20_Plaque_OhmBreaker"),       4, TEXT("plaque_ohm"),            TEXT("") },
        { TEXT("V20_Plaque_MorseOrbital"),     4, TEXT("plaque_orbital"),        TEXT("") },
    };

    TArray<ULocalLightComponent*> AllLevelLights;
    for (TActorIterator<AActor> It(W); It; ++It)
    {
        AActor* A = *It;
        if (!A || A == this || A == Phase2HelperActor.Get()) continue;

        for (const FUvMapDef& D : UvDefs)
        {
            if (ActorHasTagOrName(A, D.ActorKey))
            {
                FV31UvSpot Spot;
                Spot.ClueId = FName(D.ClueId);
                Spot.Loc = A->GetActorLocation();
                UvSpots.Add(Spot);
                break;
            }
        }

        const bool bHasToyClassTag = A->Tags.Contains(TEXT("V31_Toy_Lamp"))
            || A->Tags.Contains(TEXT("V31_Toy_Door"))
            || A->Tags.Contains(TEXT("V31_Toy_Radio"))
            || A->Tags.Contains(TEXT("V31_Toy_Mist"))
            || A->GetName().Contains(TEXT("V20_Plaque_"), ESearchCase::IgnoreCase);
        if (bHasToyClassTag && !A->FindComponentByClass<ULocalLightComponent>())
        {
            for (const FToyDef& TD : ToyDefs)
            {
                if (ActorHasTagOrName(A, TD.ActorKey))
                {
                    FV31Toy Toy;
                    Toy.Tag = FName(TD.ActorKey);
                    Toy.Kind = TD.Kind;
                    Toy.Actor = A;
                    Toy.BaseRot = A->GetActorRotation();
                    Toy.NoteId = TD.NoteId ? FName(TD.NoteId) : NAME_None;
                    V31Toys.Add(Toy);
                    break;
                }
            }
        }

        TArray<ULocalLightComponent*> Lights;
        A->GetComponents<ULocalLightComponent>(Lights);
        for (ULocalLightComponent* LC : Lights)
        {
            if (!LC) continue;
            AllLevelLights.Add(LC);
            if (bIsRelayUpperLevel && A->GetActorLocation().X < -80.f)
            {
                LiftBlackoutLights.Add(LC);
            }
        }
    }

    // Bind each Lamp toy to exact paired UE LocalLightComponents tagged with Toy.Tag by visual-director (fallback to nearest within 540cm)
    for (FV31Toy& Toy : V31Toys)
    {
        if (Toy.Kind != 0 || !Toy.Actor.IsValid()) continue;
        for (ULocalLightComponent* LC : AllLevelLights)
        {
            if (LC && LC->GetOwner() && LC->GetOwner() != Toy.Actor.Get() && LC->GetOwner()->Tags.Contains(Toy.Tag))
            {
                Toy.Lights.Add(LC);
            }
        }
        if (Toy.Lights.Num() > 0) continue;

        const FVector TLoc = Toy.Actor->GetActorLocation();
        TArray<TPair<float, ULocalLightComponent*>> Cands;
        for (ULocalLightComponent* LC : AllLevelLights)
        {
            if (!LC || !LC->GetOwner()) continue;
            const FString LName = LC->GetOwner()->GetName();
            if (LName.Contains(TEXT("Earth"), ESearchCase::IgnoreCase)
                || LName.Contains(TEXT("Space"), ESearchCase::IgnoreCase)
                || LName.Contains(TEXT("ChaoXun"), ESearchCase::IgnoreCase))
            {
                continue;
            }
            const float Dist = FVector::Dist(TLoc, LC->GetComponentLocation());
            if (Dist < 540.f)
            {
                Cands.Add(TPair<float, ULocalLightComponent*>(Dist, LC));
            }
        }
        Cands.Sort([](const TPair<float, ULocalLightComponent*>& A, const TPair<float, ULocalLightComponent*>& B)
        {
            return A.Key < B.Key;
        });
        for (int32 i = 0; i < FMath::Min(2, Cands.Num()); ++i)
        {
            Toy.Lights.Add(Cands[i].Value);
        }
    }

    // Attach non-shadowing v3.1 dynamic effect lights & FM radio audio components onto Phase2HelperActor (zero VSM impact!)
    if (AActor* Host = Phase2HelperActor.Get())
    {
        USceneComponent* Root = Host->GetRootComponent();
        if (bIsRelayUpperLevel && Root)
        {
            UPointLightComponent* Arc = NewObject<UPointLightComponent>(Host, TEXT("V31_LiftArcLight"));
            Arc->SetupAttachment(Root);
            Arc->SetWorldLocation(FVector(-620.f, 285.f, 148.f));
            Arc->SetLightColor(FLinearColor(0.42f, 0.84f, 1.0f, 1.f));
            Arc->SetIntensity(0.f);
            Arc->SetAttenuationRadius(750.f);
            Arc->SetCastShadows(false);
            Arc->SetIndirectLightingIntensity(0.f);
            Arc->RegisterComponent();
            LiftArcLight = Arc;

            UPointLightComponent* Emg = NewObject<UPointLightComponent>(Host, TEXT("V31_LiftEmergencyLight"));
            Emg->SetupAttachment(Root);
            Emg->SetWorldLocation(FVector(-560.f, 140.f, 235.f));
            Emg->SetLightColor(FLinearColor(1.0f, 0.14f, 0.08f, 1.f));
            Emg->SetIntensityUnits(ELightUnits::Lumens);
            Emg->SetIntensity(0.f);
            Emg->SetAttenuationRadius(1100.f);
            Emg->SetSourceRadius(24.f);
            Emg->SetCastShadows(false);
            Emg->SetIndirectLightingIntensity(0.f);
            Emg->RegisterComponent();
            LiftEmergencyLight = Emg;
        }
        if (bIsMedicalLowerLevel && Root)
        {
            UPointLightComponent* MistL = NewObject<UPointLightComponent>(Host, TEXT("V31_NurseryMistGlow"));
            MistL->SetupAttachment(Root);
            MistL->SetWorldLocation(FVector(145.f, 274.f, 118.f));
            MistL->SetLightColor(FLinearColor(0.46f, 0.96f, 0.88f, 1.f));
            MistL->SetIntensity(0.f);
            MistL->SetAttenuationRadius(260.f);
            MistL->SetCastShadows(false);
            MistL->SetIndirectLightingIntensity(0.f);
            MistL->RegisterComponent();
            MistGlowLight = MistL;
        }
        if (Root)
        {
            UAudioComponent* StatAC = NewObject<UAudioComponent>(Host, TEXT("V31_RadioStaticAudio"));
            StatAC->SetupAttachment(Root);
            StatAC->bAutoActivate = false;
            StatAC->bIsUISound = true;
            StatAC->RegisterComponent();
            RadioStaticAudio = StatAC;

            UAudioComponent* StaAC = NewObject<UAudioComponent>(Host, TEXT("V31_RadioStationAudio"));
            StaAC->SetupAttachment(Root);
            StaAC->bAutoActivate = false;
            StaAC->bIsUISound = true;
            StaAC->RegisterComponent();
            RadioStationAudio = StaAC;
        }
    }

    if (GameplayMPC)
    {
        UKismetMaterialLibrary::SetScalarParameterValue(W, GameplayMPC, TEXT("UVLightActive"), 0.f);
    }
}

void AAftertoneClinicCharacter::ResetV31Transient()
{
    bUvMode = false;
    bAppliedUvColor = false;
    UvScanTimer = 0.f;
    UvScanSpotIdx = -1;
    UvScanTitle.Empty();
    FocusedToyIdx = -1;
    ValveSteamPushCooldown = 0.f;
    ValveWarnSfxPlayed[0] = false;
    ValveWarnSfxPlayed[1] = false;
    CopperRubProgress = 0.f;
    CopperRubSfxCooldown = 0.f;
    MistGlowTimer = 0.f;
    if (MistGlowLight.IsValid()) MistGlowLight->SetIntensity(0.f);

    if (TacticalFlashlight)
    {
        TacticalFlashlight->SetLightColor(FLinearColor(1.0f, 0.93f, 0.82f));
    }
    if (GameplayMPC && GetWorld())
    {
        UKismetMaterialLibrary::SetScalarParameterValue(GetWorld(), GameplayMPC, TEXT("UVLightActive"), 0.f);
    }

    // Restore lift blackout lights cleanly on F9 / EndPlay!
    LiftArcFlashTimer = 0.f;
    LiftBlackoutTimer = 0.f;
    LiftEmergencyTimer = 0.f;
    if (LiftArcLight.IsValid()) LiftArcLight->SetIntensity(0.f);
    if (LiftEmergencyLight.IsValid()) LiftEmergencyLight->SetIntensity(0.f);
    if (bLiftLightsCut)
    {
        for (int32 i = 0; i < LiftBlackoutLights.Num(); ++i)
        {
            if (ULocalLightComponent* LC = LiftBlackoutLights[i].Get())
            {
                const bool bWasVis = LiftBlackoutWasVisible.IsValidIndex(i) ? LiftBlackoutWasVisible[i] : true;
                LC->SetVisibility(bWasVis);
            }
        }
        bLiftLightsCut = false;
    }

    CloseRadioTuner();
}

void AAftertoneClinicCharacter::HandleToggleUvLamp()
{
    if (!CanUseWorldInteraction()) return;
    if (bFlashlightOn && bUvMode)
    {
        bFlashlightOn = false;
        bUvMode = false;
        FlashlightWarmupAlpha = 0.f;
        FPSwayOffset.Y += 0.45f;
        PlayOneShotSfx(TEXT("/Game/V23/Audio/sfx_flashlight_off"), 0.72f);
    }
    else
    {
        bFlashlightOn = true;
        bUvMode = true;
        FlashlightWarmupAlpha = 0.05f;
        FPSwayOffset.Y -= 0.75f;
        PlayOneShotSfx(TEXT("/Game/V23/Audio/sfx_flashlight_on"), 0.72f);
        if (HudWidget.IsValid())
        {
            HudWidget->PushToast(FAftertoneLoc::Fmt(TEXT("365nm UV 紫外勘察灯已开启（[%s] 关灯 · [%s] 切回白光）"),
                *GetActionKeyLabel(TEXT("UvLamp")), *GetActionKeyLabel(TEXT("Flashlight"))));
        }
    }
    RefreshFPDeviceMaterials();
}

void AAftertoneClinicCharacter::HandleMouseWheelUp()
{
    if (IsSystemOverlayActive() || IsTravelLocked() || bJournalOpen)
    {
        return;
    }
    if (bRadioTunerOpen)
    {
        const bool bFineStep = FSlateApplication::IsInitialized()
            && FSlateApplication::Get().GetModifierKeys().IsShiftDown();
        // 0.4 MHz per notched Windows wheel detent (0.2 MHz fine-tune with Shift) lands cleanly inside every +/-0.40 MHz station lock window
        TuneRadio(bFineStep ? 0.2f : 0.4f);
        return;
    }
    if (Story && Story->IsVoiceprintOpen())
    {
        Story->VoiceprintShiftOffset(18.0f);
        NotifyVoiceprintWheelScrub();
    }
}

void AAftertoneClinicCharacter::HandleMouseWheelDown()
{
    if (IsSystemOverlayActive() || IsTravelLocked() || bJournalOpen)
    {
        return;
    }
    if (bRadioTunerOpen)
    {
        const bool bFineStep = FSlateApplication::IsInitialized()
            && FSlateApplication::Get().GetModifierKeys().IsShiftDown();
        TuneRadio(bFineStep ? -0.2f : -0.4f);
        return;
    }
    if (Story && Story->IsVoiceprintOpen())
    {
        Story->VoiceprintShiftOffset(-18.0f);
        NotifyVoiceprintWheelScrub();
    }
}

void AAftertoneClinicCharacter::NotifyVoiceprintWheelScrub()
{
    if (VoiceprintScrubSfxCooldown <= 0.f)
    {
        VoiceprintScrubSfxCooldown = 0.16f;
        PlayOneShotSfx(TEXT("/Game/Audio/M4/SFX/sfx_tape_reel"), 0.25f);
    }
}

bool AAftertoneClinicCharacter::GetPumpValveHazardPhase(int32 SteamIdx, float TimeSec, bool& bOutBurst, bool& bOutWarn) const
{
    // 7.7s cycle staggered by 3.85s between V-01 (idx 0) and V-03 (idx 1):
    // [0.0..3.4s) High-pressure burst -> [3.4..6.8s) Safe 3.4s crank window -> [6.8..7.7s) 0.9s hiss & rapid amber warning!
    const float Phase = FMath::Fmod(TimeSec + SteamIdx * 3.85f, 7.7f);
    bOutBurst = (Phase < 3.4f);
    bOutWarn = (Phase >= 6.8f);
    return true;
}

void AAftertoneClinicCharacter::ApplyPumpValveSteamBlast(int32 SteamIdx, const FVector& SteamLoc)
{
    ValveSteamPushCooldown = 1.25f;
    FVector Away = GetActorLocation() - SteamLoc;
    Away.Z = 0.f;
    if (!Away.Normalize()) Away = -GetActorForwardVector();
    LaunchCharacter(Away * 360.f + FVector(0.f, 0.f, 35.f), true, false);
    AddActorWorldOffset(Away * 24.f, true);
    AddCameraShake(0.46f);
    PlayOneShotSfx(TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss"), 0.95f);
    SteamMistAlpha = 1.0f;
    SteamMistHoldSec = 0.45f;
    SetGameplayMpcScalar(TEXT("SteamMistAlpha"), 1.0f);
    if (HudWidget.IsValid())
    {
        HudWidget->PushToast(TEXT("高压爆喷期！蒸汽柱把你顶回——等嘶鸣停歇、绿灯亮起进入 3.4s 安全泄压窗再拧阀！"));
    }
}

void AAftertoneClinicCharacter::OnCircuitOverloadTrip()
{
    if (!bIsRelayUpperLevel) return;
    LiftArcFlashTimer = 0.48f;
    LiftBlackoutTimer = 1.50f;
    LiftEmergencyTimer = 2.50f;
    AddCameraShake(0.65f);
    PlayOneShotSfx(TEXT("/Game/Audio/M4/SFX/sfx_breaker_trip"), 1.0f);
    PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_fuse_weld"), 0.85f);

    if (!bLiftLightsCut)
    {
        LiftBlackoutWasVisible.SetNum(LiftBlackoutLights.Num());
        for (int32 i = 0; i < LiftBlackoutLights.Num(); ++i)
        {
            if (ULocalLightComponent* LC = LiftBlackoutLights[i].Get())
            {
                LiftBlackoutWasVisible[i] = LC->IsVisible();
                LC->SetVisibility(false);
            }
        }
        bLiftLightsCut = true;
    }
}

void AAftertoneClinicCharacter::UpdateLiftBlackout(float DeltaSeconds)
{
    if (!bIsRelayUpperLevel) return;
    const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.05f);
    const float T = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;

    if (LiftArcFlashTimer > 0.f)
    {
        LiftArcFlashTimer = FMath::Max(0.f, LiftArcFlashTimer - Dt);
        if (LiftArcLight.IsValid())
        {
            const float Spark = (FMath::Sin(T * 58.f) > -0.2f) ? (12000.f * (LiftArcFlashTimer / 0.48f)) : 800.f;
            LiftArcLight->SetIntensity(Spark);
        }
    }
    else if (LiftArcLight.IsValid())
    {
        LiftArcLight->SetIntensity(0.f);
    }

    if (LiftBlackoutTimer > 0.f)
    {
        LiftBlackoutTimer = FMath::Max(0.f, LiftBlackoutTimer - Dt);
        if (LiftEmergencyLight.IsValid()) LiftEmergencyLight->SetIntensity(0.f);
        if (LiftBlackoutTimer <= 0.f && HudWidget.IsValid())
        {
            HudWidget->PushToast(TEXT("应急蓄电池切入暗红照明——过载保护复位中……"));
        }
        return;
    }

    if (LiftEmergencyTimer > 0.f)
    {
        LiftEmergencyTimer = FMath::Max(0.f, LiftEmergencyTimer - Dt);
        if (LiftEmergencyLight.IsValid())
        {
            const float Pulse = 0.50f + 0.50f * FMath::Abs(FMath::Sin(T * 4.5f));
            LiftEmergencyLight->SetIntensity(8500.f * Pulse);
        }
        if (LiftEmergencyTimer <= 0.f)
        {
            if (LiftEmergencyLight.IsValid()) LiftEmergencyLight->SetIntensity(0.f);
            if (bLiftLightsCut)
            {
                for (int32 i = 0; i < LiftBlackoutLights.Num(); ++i)
                {
                    if (ULocalLightComponent* LC = LiftBlackoutLights[i].Get())
                    {
                        const bool bWasVis = LiftBlackoutWasVisible.IsValidIndex(i) ? LiftBlackoutWasVisible[i] : true;
                        LC->SetVisibility(bWasVis);
                    }
                }
                bLiftLightsCut = false;
                PlayOneShotSfx(TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"), 0.72f);
                if (HudWidget.IsValid())
                {
                    HudWidget->PushToast(TEXT("升降井主照明已自动复位，可重新检查 PWR/06 减载"));
                }
            }
        }
    }
}

void AAftertoneClinicCharacter::UpdateUvForensics(float DeltaSeconds)
{
    if (!IsUvLampOn() || !Eyes || !Story || (Story->IsWalkthroughActive() && !bQAScenarioMode))
    {
        UvScanTimer = 0.f;
        UvScanSpotIdx = -1;
        UvScanTitle.Empty();
        return;
    }

    const FVector Start = Eyes->GetComponentLocation();
    const FVector Fwd = Eyes->GetForwardVector();
    int32 BestUndiscIdx = -1;
    float BestUndiscDot = 0.90f;
    int32 BestDiscIdx = -1;
    float BestDiscDot = 0.90f;
    for (int32 i = 0; i < UvSpots.Num(); ++i)
    {
        const FVector To = UvSpots[i].Loc - Start;
        const float Dist = To.Size();
        if (Dist < 15.f || Dist > 380.f) continue;
        const float Dot = FVector::DotProduct(Fwd, To / Dist);
        if (!Story->HasFlag(UvSpots[i].ClueId))
        {
            if (Dot > BestUndiscDot)
            {
                BestUndiscDot = Dot;
                BestUndiscIdx = i;
            }
        }
        else if (Dot > BestDiscDot)
        {
            BestDiscDot = Dot;
            BestDiscIdx = i;
        }
    }

    if (BestUndiscIdx >= 0)
    {
        if (UvScanSpotIdx != BestUndiscIdx)
        {
            UvScanSpotIdx = BestUndiscIdx;
            UvScanTimer = 0.f;
        }
        UvScanTitle = UAftertoneStorySubsystem::GetUvClueTitle(UvSpots[BestUndiscIdx].ClueId);
        UvScanTimer += FMath::Clamp(DeltaSeconds, 0.f, 0.05f);
        if (UvScanTimer >= 0.55f)
        {
            const FName FoundId = UvSpots[BestUndiscIdx].ClueId;
            UvScanTimer = 0.55f;
            Story->DiscoverUvClue(FoundId);
        }
    }
    else if (BestDiscIdx >= 0)
    {
        // Keep localized translation caption visible whenever shining the 365nm UV beam onto an already-discovered Chinese UV mark!
        UvScanSpotIdx = BestDiscIdx;
        UvScanTimer = 0.55f;
        UvScanTitle = UAftertoneStorySubsystem::GetUvClueTitle(UvSpots[BestDiscIdx].ClueId);
    }
    else
    {
        UvScanTimer = FMath::Max(0.f, UvScanTimer - DeltaSeconds * 1.4f);
        if (UvScanTimer <= 0.01f)
        {
            UvScanSpotIdx = -1;
            UvScanTitle.Empty();
        }
    }
}

void AAftertoneClinicCharacter::ApplyCopperRubDelta(float Amount)
{
    if (ActiveInspectProp != EAftertoneInspectProp::CopperSeal || !Story || Amount <= 0.f) return;
    if (CopperRubProgress >= 1.0f) return;
    CopperRubProgress = FMath::Clamp(CopperRubProgress + Amount, 0.f, 1.f);
    CurrentPaperTiltReveal = FMath::Max(CurrentPaperTiltReveal, CopperRubProgress);
    SetGameplayMpcScalar(TEXT("PaperTiltReveal"), CurrentPaperTiltReveal);
    if (CopperRubSfxCooldown <= 0.f)
    {
        CopperRubSfxCooldown = 0.24f;
        PlayOneShotSfx(TEXT("/Game/Audio/M4/SFX/sfx_copper_rub"), 0.52f);
    }
    if (CopperRubProgress >= 1.0f)
    {
        Story->CommitCopperSealRubbing();
    }
}

bool AAftertoneClinicCharacter::TryFocusV31Toy(const FVector& EyeStart, const FVector& EyeDir)
{
    int32 BestIdx = -1;
    float BestDot = 0.88f;
    for (int32 i = 0; i < V31Toys.Num(); ++i)
    {
        const FV31Toy& Toy = V31Toys[i];
        if (!Toy.Actor.IsValid() || Toy.Actor->IsHidden()) continue;
        const FVector TLoc = Toy.Actor->GetActorLocation();
        const FVector To = TLoc - EyeStart;
        const float Dist = To.Size();
        const float MaxDist = (Toy.Kind == 4) ? 280.f : 235.f;
        if (Dist < 20.f || Dist > MaxDist) continue;
        const float Dot = FVector::DotProduct(EyeDir, To / Dist);
        if (Dot > BestDot)
        {
            BestDot = Dot;
            BestIdx = i;
        }
    }
    if (BestIdx < 0) return false;

    FocusedToyIdx = BestIdx;
    const FV31Toy& Toy = V31Toys[BestIdx];
    FocusedCategory = EAftertoneFocusCategory::Inspect;
    if (Toy.Kind == 0)
    {
        FocusedPrompt = Toy.bLampOn ? TEXT("拨动舱室照明开关（关灯）") : TEXT("拨动舱室照明开关（开灯）");
    }
    else if (Toy.Kind == 1)
    {
        FocusedPrompt = (Toy.DoorTarget > 0.5f) ? TEXT("合上储物柜门 / 抽屉") : TEXT("拉开储物柜门 / 抽屉（查看内侧）");
    }
    else if (Toy.Kind == 2)
    {
        FocusedPrompt = TEXT("旋拧船员私带的老式调频收音机（88–108 MHz 东海过境溢波）");
        FocusedCategory = EAftertoneFocusCategory::Terminal;
    }
    else if (Toy.Kind == 3)
    {
        FocusedPrompt = TEXT("按下苗圃水培喷雾按钮 · 给绿植润叶");
    }
    else if (Toy.Kind == 4)
    {
        FocusedPrompt = TEXT("细读壁板技术铭牌（含参数与译注）");
    }
    return true;
}

void AAftertoneClinicCharacter::InteractV31Toy(int32 ToyIdx)
{
    if (!V31Toys.IsValidIndex(ToyIdx)) return;
    FV31Toy& Toy = V31Toys[ToyIdx];

    if (Toy.Kind == 0)
    {
        Toy.bLampOn = !Toy.bLampOn;
        PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_rec_click"), 0.85f);
        for (const TWeakObjectPtr<ULocalLightComponent>& WLC : Toy.Lights)
        {
            if (ULocalLightComponent* LC = WLC.Get())
            {
                LC->SetVisibility(Toy.bLampOn);
            }
        }
        if (HudWidget.IsValid())
        {
            HudWidget->PushToast(Toy.bLampOn ? TEXT("舱室照明开关：已合闸开灯") : TEXT("舱室照明开关：已断开熄灯"));
        }
    }
    else if (Toy.Kind == 1)
    {
        const bool bOpening = (Toy.DoorTarget < 0.5f);
        Toy.DoorTarget = bOpening ? 1.f : 0.f;
        PlayOneShotSfx(bOpening ? TEXT("/Game/V23/Audio/sfx_airlock_open") : TEXT("/Game/V23/Audio/sfx_airlock_seal"), 0.45f);
        if (bOpening && !Toy.NoteId.IsNone() && Story)
        {
            Story->TriggerWorldToyNote(Toy.NoteId);
        }
    }
    else if (Toy.Kind == 2)
    {
        OpenRadioTuner(ToyIdx);
    }
    else if (Toy.Kind == 3)
    {
        PlayOneShotSfx(TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss"), 0.55f);
        MistGlowTimer = 2.4f;
        KidSmileTimers[0] = 4.2f;
        ActiveHeroSpeakerTag = TEXT("Cast_XiaoSui_Garden");
        HeroSpeechTimer = 3.0f;
        if (Story)
        {
            Story->TriggerWorldToyNote(TEXT("mist_nursery"));
        }
    }
    else if (Toy.Kind == 4)
    {
        PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_rec_click"), 0.55f);
        if (!Toy.NoteId.IsNone() && Story)
        {
            Story->TriggerWorldToyNote(Toy.NoteId);
        }
    }
}

void AAftertoneClinicCharacter::OpenRadioTuner(int32 ToyIdx)
{
    if (!CanUseWorldInteraction()) return;
    bRadioTunerOpen = true;
    RadioToyIdx = ToyIdx;
    RadioLockedStation = -1;
    PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_rec_click"), 0.75f);
    if (UAudioComponent* StatAC = RadioStaticAudio.Get())
    {
        if (USoundBase* S = GetCachedSound(TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss")))
        {
            StatAC->SetSound(S);
            CurrentRadioStaticBaseVol = 0.18f;
            StatAC->SetVolumeMultiplier(CurrentRadioStaticBaseVol * GetEffectiveSfxGain());
            StatAC->Play();
        }
    }
    TuneRadio(0.f);
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::CloseRadioTuner()
{
    const bool bWasOpen = bRadioTunerOpen;
    if (!bWasOpen && !RadioStaticAudio.IsValid() && !RadioStationAudio.IsValid()) return;
    bRadioTunerOpen = false;
    RadioToyIdx = -1;
    RadioSignal = 0.f;
    RadioLockedStation = -1;
    RadioCaption.Empty();
    RadioStationAudioIdx = -1;
    CurrentRadioStaticBaseVol = 0.f;
    CurrentRadioStationBaseVol = 0.f;
    if (UAudioComponent* StatAC = RadioStaticAudio.Get())
    {
        StatAC->SetVolumeMultiplier(0.f);
        if (StatAC->IsPlaying()) StatAC->Stop();
    }
    if (UAudioComponent* StaAC = RadioStationAudio.Get())
    {
        StaAC->SetVolumeMultiplier(0.f);
        if (StaAC->IsPlaying()) StaAC->Stop();
    }
    if (bWasOpen)
    {
        if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
        UpdateCursorMode();
    }
}

void AAftertoneClinicCharacter::TuneRadio(float DeltaMHz)
{
    if (!bRadioTunerOpen) return;
    RadioFreqMHz = FMath::Clamp(RadioFreqMHz + DeltaMHz, 88.0f, 108.0f);

    float BestSig = 0.f;
    int32 BestIdx = -1;
    for (int32 i = 0; i < 4; ++i)
    {
        const float Diff = FMath::Abs(RadioFreqMHz - GOrbitalStations[i].FreqMHz);
        if (Diff < 1.2f)
        {
            const float Sig = FMath::Clamp(1.f - (Diff / 1.2f), 0.f, 1.f);
            if (Sig > BestSig)
            {
                BestSig = Sig;
                BestIdx = i;
            }
        }
    }
    RadioSignal = BestSig;

    if (UAudioComponent* StatAC = RadioStaticAudio.Get())
    {
        CurrentRadioStaticBaseVol = FMath::Lerp(0.22f, 0.02f, BestSig);
        StatAC->SetVolumeMultiplier(CurrentRadioStaticBaseVol * GetEffectiveSfxGain());
    }

    if (BestIdx >= 0 && FMath::Abs(RadioFreqMHz - GOrbitalStations[BestIdx].FreqMHz) <= 0.40f)
    {
        RadioCaption = ALOC(GOrbitalStations[BestIdx].Title);
        if (RadioStationAudioIdx != BestIdx)
        {
            RadioStationAudioIdx = BestIdx;
            if (UAudioComponent* StaAC = RadioStationAudio.Get())
            {
                if (USoundBase* S = GetCachedSound(GOrbitalStations[BestIdx].AudioPath))
                {
                    StaAC->Stop();
                    StaAC->SetSound(S);
                    CurrentRadioStationBaseVol = 0.55f;
                    StaAC->SetVolumeMultiplier(CurrentRadioStationBaseVol * GetEffectiveVoiceGain());
                    StaAC->Play();
                }
            }
        }
        if (RadioLockedStation != BestIdx)
        {
            RadioLockedStation = BestIdx;
            PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_duplex_lock"), 0.50f);
            if (Story)
            {
                Story->TriggerWorldToyNote(FName(GOrbitalStations[BestIdx].NoteId));
            }
        }
    }
    else
    {
        RadioLockedStation = -1;
        RadioCaption = (BestSig > 0.25f)
            ? ALOC(TEXT("……捕捉到微弱载波，继续微调 [A/D 或 滚轮] 逼近频点……"))
            : ALOC(TEXT("沙沙电流噪声……（尝试在 91.4 / 96.8 / 101.2 / 106.6 MHz 附近搜台）"));
        if (UAudioComponent* StaAC = RadioStationAudio.Get())
        {
            CurrentRadioStationBaseVol = BestSig * 0.25f;
            StaAC->SetVolumeMultiplier(CurrentRadioStationBaseVol * GetEffectiveVoiceGain());
        }
    }
}

void AAftertoneClinicCharacter::UpdateV31Toys(float DeltaSeconds)
{
    const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.05f);
    for (FV31Toy& Toy : V31Toys)
    {
        if (Toy.Kind == 1 && Toy.Actor.IsValid())
        {
            if (!FMath::IsNearlyEqual(Toy.DoorAlpha, Toy.DoorTarget, 0.002f))
            {
                Toy.DoorAlpha = FMath::FInterpTo(Toy.DoorAlpha, Toy.DoorTarget, Dt, 7.5f);
                FRotator NewRot = Toy.BaseRot;
                NewRot.Yaw += 78.f * Toy.DoorAlpha;
                Toy.Actor->SetActorRotation(NewRot);
            }
        }
    }
    if (MistGlowTimer > 0.f)
    {
        MistGlowTimer = FMath::Max(0.f, MistGlowTimer - Dt);
        if (MistGlowLight.IsValid())
        {
            const float Alpha = FMath::Sin(FMath::Clamp(MistGlowTimer / 2.4f, 0.f, 1.f) * PI);
            MistGlowLight->SetIntensity(320.f * Alpha);
        }
    }
    else if (MistGlowLight.IsValid())
    {
        MistGlowLight->SetIntensity(0.f);
    }
}

void AAftertoneClinicCharacter::TickV31Systems(float DeltaSeconds)
{
    const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.05f);
    if (CopperRubSfxCooldown > 0.f) CopperRubSfxCooldown = FMath::Max(0.f, CopperRubSfxCooldown - Dt);
    UpdateUvForensics(Dt);
    UpdateLiftBlackout(Dt);
    UpdateV31Toys(Dt);
}

// ============================================================================
// v3.3 PHASE 2: 3D TACTILE PROPS, ACT1 WING BLACKOUT & DIRECTIONAL SONAR PULSE
// ============================================================================
void AAftertoneClinicCharacter::EmitDirectionalPingReply(const FVector& SourceWorldLoc, const FString& Label, bool bLivingVoice)
{
    ActivePingReplyWorldLoc = SourceWorldLoc;
    PingReplySonarTimer = 3.2f;
    bPingReplyIsLiving = bLivingVoice;
    PingReplyLabel = Label;
}

float AAftertoneClinicCharacter::GetPingReplyBearingDeg() const
{
    if (!Eyes || PingReplySonarTimer <= 0.f) return 0.f;
    FVector To = ActivePingReplyWorldLoc - Eyes->GetComponentLocation();
    To.Z = 0.f;
    if (!To.Normalize()) return 0.f;
    FVector Fwd = Eyes->GetForwardVector();
    Fwd.Z = 0.f;
    if (!Fwd.Normalize()) Fwd = FVector::ForwardVector;
    FVector Right = Eyes->GetRightVector();
    Right.Z = 0.f;
    if (!Right.Normalize()) Right = FVector::RightVector;
    const float FDot = FVector::DotProduct(Fwd, To);
    const float RDot = FVector::DotProduct(Right, To);
    return FMath::RadiansToDegrees(FMath::Atan2(RDot, FDot));
}

void AAftertoneClinicCharacter::InitV33WorldProps()
{
    UWorld* W = GetWorld();
    if (!W) return;

    V33DistCellActor.Reset();
    V33DistLockBeaconClinic.Reset();
    V33DistLockBeaconLift.Reset();
    V33DistLockLightClinic.Reset();
    V33DistLockLightLift.Reset();
    V33ClinicPathSpot.Reset();
    V33LiftPathSpot.Reset();
    V33TapeReelL.Reset();
    V33TapeReelR.Reset();
    V33HydFluidMain.Reset();
    V33HydFluidSub.Reset();
    V33HydFluidBypass.Reset();
    V33HydNeedleMain.Reset();
    V33HydNeedleSub.Reset();
    V33HydLockBeacon.Reset();
    V33HydLockLight.Reset();
    bV33HydGreenApplied = false;
    for (int32 i = 0; i < 4; ++i)
    {
        V33PwrKnives[i].Reset();
        V33PwrKnifeAngles[i] = 0.f;
    }
    V33PwrProbe.Reset();
    V33PwrProbeNeedle.Reset();
    V33PwrArcSpark.Reset();
    V33PwrArcLight.Reset();
    V33PwrArcTimer = 0.f;
    V33BlackoutAnimTimer = -1.f;
    V33BlackoutChosenRoute = NAME_None;

    auto MatchKey = [](const AActor* A, const TCHAR* Key) -> bool
    {
        if (!A || !Key) return false;
        if (A->Tags.Contains(FName(Key))) return true;
#if WITH_EDITOR
        if (A->GetActorLabel().Equals(Key, ESearchCase::IgnoreCase)) return true;
#endif
        return A->GetName().Contains(Key, ESearchCase::IgnoreCase);
    };

    for (TActorIterator<AActor> It(W); It; ++It)
    {
        AActor* A = *It;
        if (!A || A == this) continue;

        if (bIsAct1Level)
        {
            if (MatchKey(A, TEXT("V33_Dist_CellProp"))) V33DistCellActor = A;
            else if (MatchKey(A, TEXT("V33_Dist_LockBeacon_Clinic"))) V33DistLockBeaconClinic = A;
            else if (MatchKey(A, TEXT("V33_Dist_LockBeacon_Lift"))) V33DistLockBeaconLift = A;
            else if (MatchKey(A, TEXT("V33_Dist_LockLight_Clinic"))) V33DistLockLightClinic = A->FindComponentByClass<ULocalLightComponent>();
            else if (MatchKey(A, TEXT("V33_Dist_LockLight_Lift"))) V33DistLockLightLift = A->FindComponentByClass<ULocalLightComponent>();
            else if (MatchKey(A, TEXT("V33_Tape_ReelL"))) V33TapeReelL = A;
            else if (MatchKey(A, TEXT("V33_Tape_ReelR"))) V33TapeReelR = A;
            else if (MatchKey(A, TEXT("CinemaSpot_ClinicPathTeal")))
            {
                if (USpotLightComponent* SL = A->FindComponentByClass<USpotLightComponent>())
                {
                    V33ClinicPathSpot = SL;
                    V33ClinicSpotBaseLum = FMath::Max(1200.f, SL->Intensity);
                }
            }
            else if (MatchKey(A, TEXT("CinemaSpot_LiftPathAmber")))
            {
                if (USpotLightComponent* SL = A->FindComponentByClass<USpotLightComponent>())
                {
                    V33LiftPathSpot = SL;
                    V33LiftSpotBaseLum = FMath::Max(1200.f, SL->Intensity);
                }
            }
        }
        else if (bIsMedicalLowerLevel)
        {
            if (MatchKey(A, TEXT("V33_Hyd_FluidMain"))) V33HydFluidMain = A;
            else if (MatchKey(A, TEXT("V33_Hyd_FluidSub"))) V33HydFluidSub = A;
            else if (MatchKey(A, TEXT("V33_Hyd_FluidBypass"))) V33HydFluidBypass = A;
            else if (MatchKey(A, TEXT("V33_Hyd_NeedleMain"))) V33HydNeedleMain = A;
            else if (MatchKey(A, TEXT("V33_Hyd_NeedleSub"))) V33HydNeedleSub = A;
            else if (MatchKey(A, TEXT("V33_Hyd_LockBeacon"))) V33HydLockBeacon = A;
            else if (MatchKey(A, TEXT("V33_Hyd_LockLight"))) V33HydLockLight = A->FindComponentByClass<ULocalLightComponent>();
        }
        else if (bIsRelayUpperLevel)
        {
            if (MatchKey(A, TEXT("V33_Pwr_Knife_0"))) V33PwrKnives[0] = A;
            else if (MatchKey(A, TEXT("V33_Pwr_Knife_1"))) V33PwrKnives[1] = A;
            else if (MatchKey(A, TEXT("V33_Pwr_Knife_2"))) V33PwrKnives[2] = A;
            else if (MatchKey(A, TEXT("V33_Pwr_Knife_3"))) V33PwrKnives[3] = A;
            else if (MatchKey(A, TEXT("V33_Pwr_MegohmProbe"))) V33PwrProbe = A;
            else if (MatchKey(A, TEXT("V33_Pwr_ProbeNeedle"))) V33PwrProbeNeedle = A;
            else if (MatchKey(A, TEXT("V33_Pwr_ArcSpark"))) V33PwrArcSpark = A;
            else if (MatchKey(A, TEXT("V33_Pwr_ProbeArcLight"))) V33PwrArcLight = A->FindComponentByClass<ULocalLightComponent>();
        }
    }

    if (bIsMedicalLowerLevel)
    {
        V33MatBeaconGreen = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/V33/Materials/M_V33_BeaconGreen"));
        V33MatBeaconOff = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/V33/Materials/M_V33_BeaconOff"));
        V33MatFluidGreen = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/V33/Materials/M_V33_FluidGreen"));
        V33MatFluidCyan = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/V33/Materials/M_V33_FluidCyan"));
        V33MatPropCyanGlow = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/CinemaPBR/PropMaterials/M_PropCyanGlow"));
        if (Story)
        {
            const FAftertonePressureState& P = Story->GetPressureState();
            V33HydVisMainMPa = P.MainMPa;
            V33HydVisSubMPa = P.SubMPa;
            V33HydVisBypassMPa = P.BypassMPa;
        }
    }

    if (bIsAct1Level)
    {
        // Reset wing power MPC to neutral 1.0 unless Route is already committed on load!
        const FName R = Story ? Story->GetRoute() : NAME_None;
        if (R == TEXT("medical") || R == TEXT("relay"))
        {
            V33BlackoutChosenRoute = R;
            V33BlackoutAnimTimer = 2.0f; // Already settled
            SetGameplayMpcScalar(TEXT("ClinicWingPower"), (R == TEXT("medical")) ? 1.35f : 0.0f);
            SetGameplayMpcScalar(TEXT("LiftWingPower"), (R == TEXT("relay")) ? 1.35f : 0.0f);
        }
        else
        {
            SetGameplayMpcScalar(TEXT("ClinicWingPower"), 1.0f);
            SetGameplayMpcScalar(TEXT("LiftWingPower"), 1.0f);
        }
    }
}

void AAftertoneClinicCharacter::TriggerDistributorWingBlackout(FName ChosenRoute)
{
    if (!bIsAct1Level || (ChosenRoute != TEXT("medical") && ChosenRoute != TEXT("relay"))) return;
    V33BlackoutChosenRoute = ChosenRoute;
    V33BlackoutAnimTimer = 0.0f;
    PlayOneShotSfx(TEXT("/Game/Audio/M4/SFX/sfx_breaker_trip"), 0.88f);
    if (AmbientVentAudio.IsValid())
    {
        // Brief dramatic electrical fan spindown pitch drop on opposite wing disconnect!
        AmbientVentAudio->SetPitchMultiplier(0.76f);
    }
}

void AAftertoneClinicCharacter::OnCircuitProbeLug(int32 LugIdx, bool bFaultArc)
{
    if (!bIsRelayUpperLevel || LugIdx < 0 || LugIdx > 3) return;
    if (bFaultArc)
    {
        V33PwrArcTimer = 0.82f;
        AddCameraShake(0.20f);
        PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_fuse_weld"), 0.82f);
    }
}

void AAftertoneClinicCharacter::TickV33WorldProps(float DeltaSeconds)
{
    const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.05f);
    const float T = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;

    if (PingReplySonarTimer > 0.f) PingReplySonarTimer = FMath::Max(0.f, PingReplySonarTimer - Dt);
    if (VoiceprintScrubSfxCooldown > 0.f) VoiceprintScrubSfxCooldown = FMath::Max(0.f, VoiceprintScrubSfxCooldown - Dt);

    if (!Story) return;

    // ------------------------------------------------------------------------
    // 1. L_Act1_Wangchao: Animated Single Cell Slot + Opposite-Wing Blackout + Quarters Tape Reels
    // ------------------------------------------------------------------------
    if (bIsAct1Level)
    {
        if (AActor* CellA = V33DistCellActor.Get())
        {
            const FName R = Story->GetRoute();
            const bool bHoldingFuse = (HoldHud.Kind == EAftertoneHoldKind::DistributorFuse && (HoldHud.bArmed || HoldHud.bHolding));
            const bool bShouldShow = bHoldingFuse || !R.IsNone();
            CellA->SetActorHiddenInGame(!bShouldShow);
            if (bShouldShow)
            {
                const bool bIsMed = bHoldingFuse ? (HoldPendingDecisionId == TEXT("medical")) : (R == TEXT("medical"));
                const float TargetY = bIsMed ? 0.0f : 40.0f;
                const float InsertAlpha = !R.IsNone() ? 1.0f : FMath::Clamp(HoldHud.Progress, 0.f, 1.f);
                const float TargetX = FMath::Lerp(94.0f, 118.5f, InsertAlpha);
                const FVector Cur = CellA->GetActorLocation();
                CellA->SetActorLocation(FMath::VInterpTo(Cur, FVector(TargetX, TargetY, 68.0f), Dt, 14.f));
            }
        }

        // Opposite-wing spotlight flicker & blackout spectacle + crimson lock beacon
        const FName R = Story->GetRoute();
        if (R == TEXT("medical") || R == TEXT("relay"))
        {
            if (V33BlackoutChosenRoute != R)
            {
                V33BlackoutChosenRoute = R;
                V33BlackoutAnimTimer = 0.0f;
            }
            if (V33BlackoutAnimTimer >= 0.f && V33BlackoutAnimTimer < 2.0f)
            {
                V33BlackoutAnimTimer += Dt;
            }

            // 2-flicker curve: [0..0.14] dip 0.12 -> [0.14..0.28] surge 0.78 -> [0.28..0.44] dip 0.08 -> [0.44..0.55] spike 0.45 -> >=0.55 DEAD 0.0!
            float DeadMult = 0.0f;
            if (V33BlackoutAnimTimer < 0.14f) DeadMult = 0.12f;
            else if (V33BlackoutAnimTimer < 0.28f) DeadMult = 0.78f;
            else if (V33BlackoutAnimTimer < 0.44f) DeadMult = 0.08f;
            else if (V33BlackoutAnimTimer < 0.55f) DeadMult = 0.45f;
            else DeadMult = 0.0f;

            const bool bMedChosen = (R == TEXT("medical"));
            const float ClinicPower = bMedChosen ? 1.38f : DeadMult;
            const float LiftPower = bMedChosen ? DeadMult : 1.38f;

            SetGameplayMpcScalar(TEXT("ClinicWingPower"), ClinicPower);
            SetGameplayMpcScalar(TEXT("LiftWingPower"), LiftPower);

            if (USpotLightComponent* ClinicSL = V33ClinicPathSpot.Get())
            {
                ClinicSL->SetIntensity(V33ClinicSpotBaseLum * ClinicPower);
            }
            if (USpotLightComponent* LiftSL = V33LiftPathSpot.Get())
            {
                LiftSL->SetIntensity(V33LiftSpotBaseLum * LiftPower);
            }

            const bool bShowDeadBeacon = (V33BlackoutAnimTimer >= 0.35f);
            const float Pulse = 0.65f + 0.35f * FMath::Sin(T * 4.2f);
            if (AActor* B = V33DistLockBeaconClinic.Get()) B->SetActorHiddenInGame(bMedChosen || !bShowDeadBeacon);
            if (AActor* B = V33DistLockBeaconLift.Get()) B->SetActorHiddenInGame(!bMedChosen || !bShowDeadBeacon);
            if (ULocalLightComponent* L = V33DistLockLightClinic.Get())
            {
                L->SetIntensity((!bMedChosen && bShowDeadBeacon) ? (2800.f * Pulse) : 0.f);
            }
            if (ULocalLightComponent* L = V33DistLockLightLift.Get())
            {
                L->SetIntensity((bMedChosen && bShowDeadBeacon) ? (2800.f * Pulse) : 0.f);
            }
        }
        else
        {
            // P0-3 fix: Restore both wing MPC cables and CinemaSpots cleanly on F9 rollback to pre-choice save!
            if (!V33BlackoutChosenRoute.IsNone() || V33BlackoutAnimTimer >= 0.f)
            {
                V33BlackoutChosenRoute = NAME_None;
                V33BlackoutAnimTimer = -1.f;
                SetGameplayMpcScalar(TEXT("ClinicWingPower"), 1.0f);
                SetGameplayMpcScalar(TEXT("LiftWingPower"), 1.0f);
                if (USpotLightComponent* ClinicSL = V33ClinicPathSpot.Get())
                {
                    ClinicSL->SetIntensity(V33ClinicSpotBaseLum);
                }
                if (USpotLightComponent* LiftSL = V33LiftPathSpot.Get())
                {
                    LiftSL->SetIntensity(V33LiftSpotBaseLum);
                }
            }
            if (AActor* B = V33DistLockBeaconClinic.Get()) B->SetActorHiddenInGame(true);
            if (AActor* B = V33DistLockBeaconLift.Get()) B->SetActorHiddenInGame(true);
            if (ULocalLightComponent* L = V33DistLockLightClinic.Get()) L->SetIntensity(0.f);
            if (ULocalLightComponent* L = V33DistLockLightLift.Get()) L->SetIntensity(0.f);
        }

        // Quarters bedside tape deck spinning aluminum reels when aligning or matched!
        if (Story->IsVoiceprintOpen() || Story->HasFlag(TEXT("tape")))
        {
            const float SpinRate = Story->IsVoiceprintOpen() ? 145.f : 42.f;
            if (AActor* RL = V33TapeReelL.Get()) RL->AddActorLocalRotation(FRotator(0.f, SpinRate * Dt, 0.f));
            if (AActor* RR = V33TapeReelR.Get()) RR->AddActorLocalRotation(FRotator(0.f, SpinRate * 1.08f * Dt, 0.f));
        }
        return;
    }

    // ------------------------------------------------------------------------
    // 2. L_Medical_Lower: HYD/04 Live 3D Fluid Columns, Analog Gauge Needles & Green Lock Beacon
    // ------------------------------------------------------------------------
    if (bIsMedicalLowerLevel)
    {
        const FAftertonePressureState& P = Story->GetPressureState();
        V33HydVisMainMPa = FMath::FInterpTo(V33HydVisMainMPa, P.MainMPa, Dt, 5.5f);
        V33HydVisSubMPa = FMath::FInterpTo(V33HydVisSubMPa, P.SubMPa, Dt, 5.5f);
        V33HydVisBypassMPa = FMath::FInterpTo(V33HydVisBypassMPa, P.BypassMPa, Dt, 6.0f);

        const float MaxColH = 0.44f;
        if (AActor* FM = V33HydFluidMain.Get())
        {
            const float Zs = FMath::Clamp(V33HydVisMainMPa / 10.0f, 0.03f, 1.0f) * MaxColH;
            FM->SetActorScale3D(FVector(1.05f, 1.05f, Zs));
        }
        if (AActor* FS = V33HydFluidSub.Get())
        {
            const float Zs = FMath::Clamp(V33HydVisSubMPa / 10.0f, 0.03f, 1.0f) * MaxColH;
            FS->SetActorScale3D(FVector(1.48f, 1.48f, Zs));
        }
        if (AActor* FB = V33HydFluidBypass.Get())
        {
            const float Zs = FMath::Clamp(V33HydVisBypassMPa / 10.0f, 0.015f, 1.0f) * 0.38f;
            FB->SetActorScale3D(FVector(0.94f, 0.94f, Zs));
            FB->SetActorHiddenInGame(V33HydVisBypassMPa < 0.04f);
        }

        // Physical rotating 3D crimson analog needles (-135 deg = 0 MPa, -27 deg = 4 MPa, +135 deg = 10 MPa) + redline jitter!
        auto UpdateGaugeNeedle = [&](AActor* NeedleA, float MPa)
        {
            if (!NeedleA) return;
            float Deg = -135.0f + (FMath::Clamp(MPa, 0.f, 10.f) / 10.0f) * 270.0f;
            if (MPa > 7.5f)
            {
                Deg += FMath::Sin(T * 48.f) * 3.8f + FMath::Cos(T * 73.f) * 1.9f;
            }
            // Facing -Y (camera looks +Y): positive Y-axis quat tilts +Z toward +X (screen-left/CCW),
            // so negate Deg so 0 MPa (-135) points bottom-left, 4 MPa (-27) points emerald 4, and 8 MPa (+81) points crimson 8!
            NeedleA->SetActorRotation(FQuat(FVector::YAxisVector, FMath::DegreesToRadians(-Deg)));
        };
        UpdateGaugeNeedle(V33HydNeedleMain.Get(), V33HydVisMainMPa);
        UpdateGaugeNeedle(V33HydNeedleSub.Get(), V33HydVisSubMPa);

        const bool bSolved = P.bSolved || Story->HasFlag(TEXT("pressure"));
        if (bSolved && !bV33HydGreenApplied)
        {
            bV33HydGreenApplied = true;
            if (V33MatBeaconGreen && V33HydLockBeacon.IsValid())
            {
                if (UStaticMeshComponent* SMC = V33HydLockBeacon->FindComponentByClass<UStaticMeshComponent>())
                {
                    if (SMC->GetNumMaterials() > 1) SMC->SetMaterial(1, V33MatBeaconGreen);
                }
            }
            if (V33MatFluidGreen)
            {
                for (AActor* FA : { V33HydFluidMain.Get(), V33HydFluidSub.Get() })
                {
                    if (FA)
                    {
                        if (UStaticMeshComponent* SMC = FA->FindComponentByClass<UStaticMeshComponent>())
                        {
                            SMC->SetMaterial(0, V33MatFluidGreen);
                            if (SMC->GetNumMaterials() > 1) SMC->SetMaterial(1, V33MatFluidGreen);
                        }
                    }
                }
            }
        }
        else if (!bSolved && bV33HydGreenApplied)
        {
            // P0-3 fix: Cleanly revert green lock beacon + both fluid & meniscus slots on F9 rollback!
            bV33HydGreenApplied = false;
            if (V33MatBeaconOff && V33HydLockBeacon.IsValid())
            {
                if (UStaticMeshComponent* SMC = V33HydLockBeacon->FindComponentByClass<UStaticMeshComponent>())
                {
                    if (SMC->GetNumMaterials() > 1) SMC->SetMaterial(1, V33MatBeaconOff);
                }
            }
            for (AActor* FA : { V33HydFluidMain.Get(), V33HydFluidSub.Get() })
            {
                if (FA)
                {
                    if (UStaticMeshComponent* SMC = FA->FindComponentByClass<UStaticMeshComponent>())
                    {
                        if (V33MatFluidCyan) SMC->SetMaterial(0, V33MatFluidCyan);
                        if (V33MatPropCyanGlow && SMC->GetNumMaterials() > 1) SMC->SetMaterial(1, V33MatPropCyanGlow);
                    }
                }
            }
        }
        if (ULocalLightComponent* LL = V33HydLockLight.Get())
        {
            // P1-3 fix: Calibrated 42 lm emerald lock glow preserves crisp dark-matte dial contrast (0 whiteout!)
            LL->SetIntensity(bSolved ? (42.f * (0.90f + 0.10f * FMath::Sin(T * 3.0f))) : 0.f);
        }
        return;
    }

    // ------------------------------------------------------------------------
    // 3. L_Relay_Upper: PWR/06 4 Pivoting Copper Knife Switches + Megohmmeter Probe + Blue Arc Spark
    // ------------------------------------------------------------------------
    if (bIsRelayUpperLevel)
    {
        const FAftertoneCircuitState& C = Story->GetCircuitState();
        static const float LugXs[4] = { -586.0f, -608.5f, -631.5f, -654.0f };

        // 4 Pivoting Copper Knife Switches (0 deg = CLOSED/ON, +54 deg around X = OPEN/PULLED OUT!)
        // Fault lug C (index 2) throws open immediately upon Stage 1 fault isolation (C.bFaultCut)!
        for (int32 i = 0; i < 4; ++i)
        {
            if (AActor* KA = V33PwrKnives[i].Get())
            {
                bool bClosed = true;
                if (!C.bFaultCut)
                {
                    bClosed = true;
                }
                else if (i == 2)
                {
                    bClosed = false; // Fault C isolated -> Knife C immediately opens 54 deg!
                }
                else
                {
                    bClosed = C.BusAssign.IsValidIndex(i) ? (C.BusAssign[i] != 0) : true;
                }
                const float TargetDeg = bClosed ? 0.0f : 54.0f;
                V33PwrKnifeAngles[i] = FMath::FInterpTo(V33PwrKnifeAngles[i], TargetDeg, Dt, 18.f);
                KA->SetActorRotation(FQuat(FVector::XAxisVector, FMath::DegreesToRadians(V33PwrKnifeAngles[i])));
            }
        }

        // Foreground Held 3D Insulation Megohmmeter Probe & Needle (visible while PWR/06 Stage 1 or active arc!)
        const bool bShowProbe = C.bOpen && !C.bFaultCut;
        if (AActor* ProbeA = V33PwrProbe.Get())
        {
            ProbeA->SetActorHiddenInGame(!bShowProbe);
            if (bShowProbe)
            {
                const int32 ActiveIdx = (C.SelectedFeed >= 0 && C.SelectedFeed <= 3) ? C.SelectedFeed : 0;
                V33PwrProbeX = FMath::FInterpTo(V33PwrProbeX, LugXs[ActiveIdx], Dt, 12.f);
                const float HoverBob = FMath::Sin(T * 2.8f) * 0.25f;
                // Positioned cleanly in unobstructed mid-frame above bottom HUD bar while brass tip touches copper lug at Z=155.5!
                ProbeA->SetActorLocation(FVector(V33PwrProbeX, 240.0f, 143.0f + HoverBob));
            }
        }
        if (AActor* NeedleA = V33PwrProbeNeedle.Get())
        {
            NeedleA->SetActorHiddenInGame(!bShowProbe);
            if (bShowProbe)
            {
                float TargetNeedle = 44.0f; // Healthy INF/14+ MOhm right side green zone
                if (C.SelectedFeed == 2)
                {
                    TargetNeedle = -44.0f + FMath::Sin(T * 62.f) * 4.5f; // Slam hard LEFT into crimson 0.2 MOhm fault zone!
                }
                else if (C.SelectedFeed == 0) TargetNeedle = 32.0f;
                else if (C.SelectedFeed == 1) TargetNeedle = 28.0f;
                else if (C.SelectedFeed == 3) TargetNeedle = 38.0f;
                V33PwrNeedleDeg = FMath::FInterpTo(V33PwrNeedleDeg, TargetNeedle, Dt, 18.f);
                const float HoverBob = FMath::Sin(T * 2.8f) * 0.25f;
                NeedleA->SetActorLocation(FVector(V33PwrProbeX, 238.1f, 144.1f + HoverBob));
                // Negate angle so negative (-44 deg) tilts +Z toward +X (screen-left 0.2 MOhm RED FAULT zone)!
                NeedleA->SetActorRotation(FQuat(FVector::YAxisVector, FMath::DegreesToRadians(-V33PwrNeedleDeg)));
            }
        }

        // 3D Blue-White Electric Micro-Arc Spark Cluster & Strobe Light on Fault Lug C (0.2 MOhm)!
        const bool bSustainedFaultBuzz = bShowProbe && (C.SelectedFeed == 2);
        if (V33PwrArcTimer > 0.f) V33PwrArcTimer = FMath::Max(0.f, V33PwrArcTimer - Dt);
        const bool bArcOn = (V33PwrArcTimer > 0.f) || (bSustainedFaultBuzz && FMath::Sin(T * 22.f) > -0.35f);
        if (AActor* ArcA = V33PwrArcSpark.Get())
        {
            ArcA->SetActorHiddenInGame(!bArcOn);
            if (bArcOn)
            {
                const float S = 0.85f + 0.35f * FMath::Abs(FMath::Sin(T * 53.f));
                ArcA->SetActorScale3D(FVector(S, S, S));
                ArcA->SetActorRotation(FQuat(FVector::YAxisVector, FMath::Sin(T * 37.f) * 0.65f));
            }
        }
        if (ULocalLightComponent* ArcL = V33PwrArcLight.Get())
        {
            // Calibrated 48 lm blue strobe keeps BOTH LUG C title and 384W·8A sub-line crisp at peak arc!
            const float Flick = bArcOn ? ((V33PwrArcTimer > 0.f ? 48.f : 36.f) * (0.72f + 0.28f * FMath::Abs(FMath::Sin(T * 64.f)))) : 0.f;
            ArcL->SetIntensity(Flick);
        }
    }
}
