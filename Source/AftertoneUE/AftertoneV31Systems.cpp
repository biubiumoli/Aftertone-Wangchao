#include "AftertoneClinic.h"
#include "AftertoneStorySubsystem.h"
#include "SAftertoneHUD.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/LocalLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "EngineUtils.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialParameterCollection.h"

namespace
{
struct FRadioStationDef
{
    float FreqMHz;
    const TCHAR* NoteId;
    const TCHAR* Title;
    const TCHAR* AudioPath;
};

static const FRadioStationDef GOrbitalStations[4] = {
    { 91.4f,  TEXT("radio_914"),  TEXT("91.4 MHz · 旧港气象：近地轨道过境窗口 00:12–00:21"),       TEXT("/Game/Audio/Radio/radio_dock") },
    { 96.8f,  TEXT("radio_968"),  TEXT("96.8 MHz · 潮汛号靠泊通话：左舷灯常亮，我们不走"),          TEXT("/Game/Audio/Radio/radio_commons") },
    { 101.2f, TEXT("radio_1012"), TEXT("101.2 MHz · 第七苗圃哼唱：跑调的鲸鱼歌（数到五笑场）"),      TEXT("/Game/Audio/M3/Radio/radio_garden") },
    { 106.6f, TEXT("radio_1066"), TEXT("106.6 MHz · 00:17 残缺求救：这里是第七苗圃，请不要报零……"), TEXT("/Game/Audio/M4/Radio/radio_antenna") },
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

    // 2. Discover V31_Toy_* world toys & pair lamps to real UE LocalLightComponents
    struct FToyDef { const TCHAR* ActorKey; int32 Kind; const TCHAR* NoteId; const TCHAR* LightHint; };
    static const FToyDef ToyDefs[13] = {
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
            || A->Tags.Contains(TEXT("V31_Toy_Mist"));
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
            HudWidget->PushToast(FString::Printf(
                TEXT("365nm UV 紫外勘察灯已开启（[%s] 关灯 · [%s] 切回白光）"),
                *GetActionKeyLabel(TEXT("UvLamp")), *GetActionKeyLabel(TEXT("Flashlight"))));
        }
    }
    RefreshFPDeviceMaterials();
}

void AAftertoneClinicCharacter::HandleMouseWheelUp()
{
    if (bRadioTunerOpen) TuneRadio(0.2f);
}

void AAftertoneClinicCharacter::HandleMouseWheelDown()
{
    if (bRadioTunerOpen) TuneRadio(-0.2f);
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
    int32 BestIdx = -1;
    float BestDot = 0.90f;
    for (int32 i = 0; i < UvSpots.Num(); ++i)
    {
        if (Story->HasFlag(UvSpots[i].ClueId)) continue;
        const FVector To = UvSpots[i].Loc - Start;
        const float Dist = To.Size();
        if (Dist < 15.f || Dist > 380.f) continue;
        const float Dot = FVector::DotProduct(Fwd, To / Dist);
        if (Dot > BestDot)
        {
            BestDot = Dot;
            BestIdx = i;
        }
    }

    if (BestIdx >= 0)
    {
        if (UvScanSpotIdx != BestIdx)
        {
            UvScanSpotIdx = BestIdx;
            UvScanTimer = 0.f;
        }
        UvScanTitle = UAftertoneStorySubsystem::GetUvClueTitle(UvSpots[BestIdx].ClueId);
        UvScanTimer += FMath::Clamp(DeltaSeconds, 0.f, 0.05f);
        if (UvScanTimer >= 0.55f)
        {
            const FName FoundId = UvSpots[BestIdx].ClueId;
            UvScanTimer = 0.f;
            UvScanSpotIdx = -1;
            UvScanTitle.Empty();
            Story->DiscoverUvClue(FoundId);
        }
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
        if (Dist < 20.f || Dist > 235.f) continue;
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
        FocusedPrompt = TEXT("旋拧老式轨道调频收音机（88.0–108.0 MHz）");
        FocusedCategory = EAftertoneFocusCategory::Terminal;
    }
    else if (Toy.Kind == 3)
    {
        FocusedPrompt = TEXT("按下苗圃水培喷雾按钮 · 给绿植润叶");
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
}

void AAftertoneClinicCharacter::OpenRadioTuner(int32 ToyIdx)
{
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
}

void AAftertoneClinicCharacter::CloseRadioTuner()
{
    if (!bRadioTunerOpen && !RadioStaticAudio.IsValid() && !RadioStationAudio.IsValid()) return;
    bRadioTunerOpen = false;
    RadioToyIdx = -1;
    RadioSignal = 0.f;
    RadioLockedStation = -1;
    RadioCaption.Empty();
    RadioStationAudioIdx = -1;
    if (UAudioComponent* StatAC = RadioStaticAudio.Get())
    {
        if (StatAC->IsPlaying()) StatAC->Stop();
    }
    if (UAudioComponent* StaAC = RadioStationAudio.Get())
    {
        if (StaAC->IsPlaying()) StaAC->Stop();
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
        RadioCaption = GOrbitalStations[BestIdx].Title;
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
            ? TEXT("……捕捉到微弱载波，继续微调 [A/D 或 滚轮] 逼近频点……")
            : TEXT("沙沙电流噪声……（尝试在 91.4 / 96.8 / 101.2 / 106.6 MHz 附近搜台）");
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
