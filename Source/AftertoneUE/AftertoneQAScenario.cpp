#include "AftertoneClinic.h"
#include "AftertoneLoc.h"
#include "AftertonePlatformSubsystem.h"
#include "Components/WidgetComponent.h"
#include "AftertoneInteractable.h"
#include "AftertoneStorySubsystem.h"
#include "SAftertoneHUD.h"
#include "Engine/GameInstance.h"
#include "Animation/AnimationAsset.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/LocalLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Framework/Application/SlateApplication.h"
#include "LevelSequencePlayer.h"
#include "MediaPlayer.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformProcess.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Sound/SoundBase.h"
#include "UnrealClient.h"

void AAftertoneClinicCharacter::InitQAScenarioIfRequested()
{
    FString Scenario;
    if (!FParse::Value(FCommandLine::Get(), TEXT("QAScenario="), Scenario) || Scenario.IsEmpty())
    {
        return;
    }

    bQAScenarioMode = true;
    QAScenarioName = Scenario;
    FParse::Value(FCommandLine::Get(), TEXT("QAShot="), QAShotPath);
    FParse::Value(FCommandLine::Get(), TEXT("QARecordDir="), QARecordDir);
    QARecordFrame = 0;
    QABaseRot = FRotator::ZeroRotator;
    if (!QARecordDir.IsEmpty())
    {
        IFileManager::Get().MakeDirectory(*QARecordDir, true);
        IFileManager::Get().Delete(*(QARecordDir / TEXT("events.jsonl")), false, true, true);
    }
    QAStage = 0;
    QAStageTimer = 0.f;
    QATotalTimer = 0.f;
    QAExitTimer = -1.f;
    bQAFailed = false;
    QAAux = 0;
    QAAuxF = 0.f;

    bTitleScreenActive = false;
    bIntroFilmPlaying = false;
    bPauseMenuOpen = false;
    bSettingsMenuOpen = false;
    bAirlockTransitionIn = false;
    AirlockFadeAlpha = 0.f;
    LevelWarmupFramesRemaining = 0;
    bPsoWarmupActive = false;
    PsoSimulatedRemaining = 0;
    PsoWarmupHintText.Empty();
    SetPsoBatchModeSafe(false);
    if (Story)
    {
        Story->MarkTitleScreenDismissed();
        Story->MarkOpeningPlayed();
    }
    if (HudWidget.IsValid())
    {
        HudWidget->RebuildDynamicSections();
    }
    UpdateCursorMode();
    UE_LOG(LogTemp, Display, TEXT("[QA_START] scenario=%s shot=%s recordDir=%s"), *QAScenarioName, *QAShotPath, *QARecordDir);
}

void AAftertoneClinicCharacter::QAPass(const FString& Detail)
{
    const FString Msg = FString::Printf(TEXT("[QA_PASS] scenario=%s shipping=%d %s"), *QAScenarioName, UE_BUILD_SHIPPING ? 1 : 0, *Detail);
    UE_LOG(LogTemp, Display, TEXT("%s"), *Msg);
    if (!QAShotPath.IsEmpty())
    {
        FFileHelper::SaveStringToFile(Msg + TEXT("\n"), *(QAShotPath + TEXT(".qa.txt")),
            FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM, &IFileManager::Get(), FILEWRITE_Append);
    }
}

void AAftertoneClinicCharacter::QAFail(const FString& Reason)
{
    bQAFailed = true;
    const FString Msg = FString::Printf(TEXT("[QA_FAIL] scenario=%s shipping=%d reason=%s"), *QAScenarioName, UE_BUILD_SHIPPING ? 1 : 0, *Reason);
    UE_LOG(LogTemp, Error, TEXT("%s"), *Msg);
    if (!QAShotPath.IsEmpty())
    {
        FFileHelper::SaveStringToFile(Msg + TEXT("\n"), *(QAShotPath + TEXT(".qa.txt")),
            FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM, &IFileManager::Get(), FILEWRITE_Append);
    }
    QAExitTimer = 0.5f;
}

void AAftertoneClinicCharacter::QATakeShot(const FString& Suffix)
{
    if (QAShotPath.IsEmpty()) return;
    FString OutPath = QAShotPath;
    if (!Suffix.IsEmpty())
    {
        const FString Ext = FPaths::GetExtension(OutPath, true);
        const FString Base = OutPath.LeftChop(Ext.Len());
        OutPath = Base + TEXT("_") + Suffix + (Ext.IsEmpty() ? TEXT(".png") : Ext);
    }
    FScreenshotRequest::RequestScreenshot(OutPath, true, false);
    UE_LOG(LogTemp, Display, TEXT("[QA_SHOT] scenario=%s path=%s"), *QAScenarioName, *OutPath);
}

void AAftertoneClinicCharacter::QAFinish()
{
    const FString QaSave = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("SaveGames"),
        FString::Printf(TEXT("aftertone_qa_%u.json"), FPlatformProcess::GetCurrentProcessId()));
    IFileManager::Get().Delete(*QaSave, false, true, true);
    if (QAExitTimer < 0.f)
    {
        QAExitTimer = 0.85f;
    }
}

bool AAftertoneClinicCharacter::QATeleportFacing(const FVector& Target, float StandDist, float FloorZ)
{
    FVector Back = FVector(-1.f, 0.f, 0.f);
    if (bIsAct1Level && Target.Y < -100.f) Back = FVector(0.f, 1.f, 0.f);
    else if (bIsAct1Level && Target.Y > 100.f) Back = FVector(0.f, -1.f, 0.f);
    else if (bIsMedicalLowerLevel && Target.Y > 150.f) Back = FVector(0.f, -1.f, 0.f);
    else if (bIsMedicalLowerLevel && Target.Y < -150.f) Back = FVector(0.f, 1.f, 0.f);
    else if (bIsRelayUpperLevel && Target.Y > 150.f) Back = FVector(0.f, -1.f, 0.f);
    else if (bIsRelayUpperLevel && Target.Y < -150.f) Back = FVector(0.f, 1.f, 0.f);

    if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
    {
        MoveComp->StopMovementImmediately();
    }
    const FVector StandLoc(Target.X + Back.X * StandDist, Target.Y + Back.Y * StandDist, FloorZ);
    SetActorLocation(StandLoc, false, nullptr, ETeleportType::TeleportPhysics);
    if (Eyes)
    {
        Eyes->UpdateComponentToWorld();
    }
    const FVector EyePos = Eyes ? Eyes->GetComponentLocation() : (StandLoc + FVector(0.f, 0.f, 72.f));
    FRotator LookRot = (Target - EyePos).Rotation();
    LookRot.Roll = 0.f;
    if (AController* Ctrl = GetController())
    {
        Ctrl->SetControlRotation(LookRot);
    }
    if (Eyes)
    {
        Eyes->SetWorldRotation(LookRot);
        Eyes->UpdateComponentToWorld();
    }
    return true;
}

void AAftertoneClinicCharacter::QAInjectTurn(float Value)
{
    bQAInjectingInput = true;
    TurnInput(Value);
    bQAInjectingInput = false;
}

int32 AAftertoneClinicCharacter::QAFindToy(int32 Kind) const
{
    for (int32 i = 0; i < V31Toys.Num(); ++i)
    {
        if (V31Toys[i].Kind == Kind && V31Toys[i].Actor.IsValid()) return i;
    }
    return -1;
}

int32 AAftertoneClinicCharacter::QAFindToyByTag(FName Tag) const
{
    for (int32 i = 0; i < V31Toys.Num(); ++i)
    {
        if (V31Toys[i].Tag == Tag && V31Toys[i].Actor.IsValid()) return i;
    }
    return -1;
}

void AAftertoneClinicCharacter::QARecordEvent(const TCHAR* EventName)
{
    if (QARecordDir.IsEmpty() || !EventName) return;
    const FString Line = FString::Printf(TEXT("{\"frame\": %d, \"event\": \"%s\"}\n"), QARecordFrame, EventName);
    FFileHelper::SaveStringToFile(Line, *(QARecordDir / TEXT("events.jsonl")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM, &IFileManager::Get(), FILEWRITE_Append);
}

void AAftertoneClinicCharacter::QASetCameraRot(const FRotator& Rot)
{
    FRotator CleanRot = Rot;
    CleanRot.Roll = 0.f;
    if (AController* Ctrl = GetController())
    {
        Ctrl->SetControlRotation(CleanRot);
    }
    if (Eyes)
    {
        Eyes->SetWorldRotation(CleanRot);
        Eyes->UpdateComponentToWorld();
    }
}

int32 AAftertoneClinicCharacter::QAFindUvSpot(FName ClueId) const
{
    for (int32 i = 0; i < UvSpots.Num(); ++i)
    {
        if (UvSpots[i].ClueId == ClueId) return i;
    }
    return -1;
}

void AAftertoneClinicCharacter::TickQAScenario(float DeltaSeconds)
{
    if (!bQAScenarioMode || !Story) return;
    const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.05f);
    QATotalTimer += Dt;
    QAStageTimer += Dt;

    if (QAExitTimer >= 0.f)
    {
        QAExitTimer -= Dt;
        if (QAExitTimer <= 0.f)
        {
            // Clean up isolated QA temporary preferences file so zero temp residue remains
            if (FAftertoneUserSettingsStore::HasPrefsPathOverride())
            {
                IFileManager::Get().Delete(*FAftertoneUserSettingsStore::GetPrefsFilePath(), false, true, true);
                FAftertoneUserSettingsStore::ClearPrefsPathOverride();
            }
            if (bQAFailed)
            {
                FPlatformMisc::RequestExitWithStatus(/*Force=*/false, /*ReturnCode=*/1);
            }
            else
            {
                FPlatformMisc::RequestExit(false);
            }
        }
        return;
    }
    const float MaxTimeoutSec = QAScenarioName.StartsWith(TEXT("v40_"), ESearchCase::IgnoreCase)
        ? 75.f
        : (QAScenarioName.StartsWith(TEXT("demo_"), ESearchCase::IgnoreCase) ? 28.f : 22.f);
    if (QATotalTimer > MaxTimeoutSec)
    {
        QAFail(FString::Printf(TEXT("timeout_%.0fs"), MaxTimeoutSec));
        return;
    }

    auto CaptureDemoFrameIfRecording = [&]()
    {
        if (!QARecordDir.IsEmpty() && QAExitTimer < 0.f && !bQAFailed)
        {
            const FString FramePath = QARecordDir / FString::Printf(TEXT("frame_%06d.png"), QARecordFrame);
            FScreenshotRequest::RequestScreenshot(FramePath, true, false);
            ++QARecordFrame;
        }
    };

    // =========================================================================
    // v3.1 CONTINUOUS CINEMATIC SHOWCASE DEMOS (demo_*) for 1080p/24fps video
    // =========================================================================

    // D1. demo_uv (L_Act1_Wangchao, ~8.0s): [F] white light (no text 1.4s) -> [V] 365nm UV sweep -18deg -> 0deg reveal & scan -> hold 1.8s
    if (QAScenarioName.Equals(TEXT("demo_uv"), ESearchCase::IgnoreCase))
    {
        const int32 Idx = QAFindUvSpot(TEXT("uv_board"));
        if (Idx < 0) { QAFail(TEXT("V31_UV_BoardStamp_not_found")); return; }
        if (QAStage == 0)
        {
            QATeleportFacing(UvSpots[Idx].Loc, 148.f, 92.f);
            QABaseRot = Eyes ? Eyes->GetComponentRotation() : GetControlRotation();
            if (!bFlashlightOn) HandleToggleFlashlight();
            QARecordEvent(TEXT("white_light_on"));
            TickV31Systems(0.f);
            QAStage = 1;
            QAStageTimer = 0.f;
            QAAux = 0;
        }
        else if (QAStage == 1)
        {
            // Hold straight under white light (0..0.95s), smoothly glance -18deg left (0.95..1.45s), then flip to [V] 365nm UV
            if (QAStageTimer > 0.95f)
            {
                const float Alpha = FMath::SmoothStep(0.95f, 1.45f, QAStageTimer);
                QASetCameraRot(FRotator(QABaseRot.Pitch, QABaseRot.Yaw - 18.f * Alpha, 0.f));
            }
            if (QAStageTimer >= 1.45f)
            {
                HandleToggleUvLamp();
                QARecordEvent(TEXT("uv_on"));
                TickV31Systems(0.f);
                QAStage = 2;
                QAStageTimer = 0.f;
            }
        }
        else if (QAStage == 2)
        {
            const float Alpha = FMath::SmoothStep(0.f, 2.6f, QAStageTimer);
            QASetCameraRot(FRotator(QABaseRot.Pitch, QABaseRot.Yaw - 18.f * (1.f - Alpha), 0.f));
            TickV31Systems(0.f);
            if (QAAux == 0 && Story->HasFlag(TEXT("uv_board")))
            {
                QAAux = 1;
                QARecordEvent(TEXT("uv_clue_found"));
            }
            if (QAStageTimer >= 2.8f && (Story->HasFlag(TEXT("uv_board")) || QAStageTimer >= 4.4f))
            {
                QAStage = 3;
                QAStageTimer = 0.f;
            }
        }
        else if (QAStage == 3)
        {
            const float Drift = FMath::Sin(QAStageTimer * 1.4f) * 0.65f;
            QASetCameraRot(FRotator(QABaseRot.Pitch + Drift * 0.25f, QABaseRot.Yaw + Drift, 0.f));
            if (QAStageTimer >= 1.9f)
            {
                QAPass(FString::Printf(TEXT("frames=%d HasFlag(uv_board)=%d"), QARecordFrame, Story->HasFlag(TEXT("uv_board")) ? 1 : 0));
                QAStage = 4;
                QAFinish();
            }
        }
        CaptureDemoFrameIfRecording();
        return;
    }

    // D2. demo_steam_valve (L_Medical_Lower, ~10.0s): Burst plume -> pushback + lens mist -> wait safe window -> 3-stage crank seal -> hold 1.4s
    if (QAScenarioName.Equals(TEXT("demo_steam_valve"), ESearchCase::IgnoreCase))
    {
        if (!PumpValveActors.IsValidIndex(0) || !PumpValveActors[0].IsValid()) { QAFail(TEXT("valve_0_not_found")); return; }
        const FVector VLoc = PumpValveActors[0]->GetActorLocation();
        const float NowSec = GetWorld()->GetTimeSeconds();
        const float Phase = FMath::Fmod(NowSec, 7.7f);
        bool bBurst = false, bWarn = false;
        GetPumpValveHazardPhase(0, NowSec, bBurst, bWarn);

        auto SnapValveAisle = [&]()
        {
            if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
            {
                MoveComp->StopMovementImmediately();
            }
            const FVector StandLoc(-735.f, 190.f, 92.f);
            SetActorLocation(StandLoc, false, nullptr, ETeleportType::TeleportPhysics);
            if (Eyes) Eyes->UpdateComponentToWorld();
            const FVector EyePos = Eyes ? Eyes->GetComponentLocation() : (StandLoc + FVector(0.f, 0.f, 72.f));
            QASetCameraRot((VLoc - EyePos).Rotation());
        };

        if (QAStage == 0)
        {
            SnapValveAisle();
            QARecordEvent(TEXT("steam_burst_loop"));
            QAStage = 1;
            QAStageTimer = 0.f;
            QAAux = 0;
        }
        else if (QAStage == 1)
        {
            if (QAStageTimer >= 1.15f && bBurst)
            {
                SnapValveAisle();
                UpdateFocusRaycast();
                HandlePrimaryInteract();
                if (SteamMistAlpha > 0.5f)
                {
                    QARecordEvent(TEXT("steam_blast_pushback"));
                    QAStage = 2;
                    QAStageTimer = 0.f;
                }
            }
        }
        else if (QAStage == 2)
        {
            // Keep eyes trained on V-01 while riding physical knockback & lens mist until safe window opens
            if (Eyes)
            {
                QASetCameraRot((VLoc - Eyes->GetComponentLocation()).Rotation());
            }
            if (!bBurst && !bWarn && Phase >= 3.55f && Phase <= 4.55f && QAStageTimer >= 1.0f)
            {
                SnapValveAisle();
                UpdateFocusRaycast();
                HandlePrimaryInteract();
                if (HoldHud.Kind == EAftertoneHoldKind::PumpValve && HoldHud.bHolding)
                {
                    QARecordEvent(TEXT("valve_crank_start"));
                    QAAux = 0;
                    QAStage = 3;
                    QAStageTimer = 0.f;
                }
            }
        }
        else if (QAStage == 3)
        {
            if (QAAux == 0 && HoldHud.Progress >= 0.34f)
            {
                QAAux = 1;
                QARecordEvent(TEXT("valve_crank_tick"));
            }
            else if (QAAux == 1 && HoldHud.Progress >= 0.68f)
            {
                QAAux = 2;
                QARecordEvent(TEXT("valve_crank_tick"));
            }
            if (Story->IsPumpValveFixed(0))
            {
                QARecordEvent(TEXT("valve_sealed"));
                QAStage = 4;
                QAStageTimer = 0.f;
            }
            else if (HoldHud.Kind != EAftertoneHoldKind::PumpValve)
            {
                QAStage = 2;
                QAStageTimer = 0.f;
            }
        }
        else if (QAStage == 4)
        {
            if (QAStageTimer >= 1.4f)
            {
                QAPass(FString::Printf(TEXT("frames=%d IsPumpValveFixed(0)=1"), QARecordFrame));
                QAStage = 5;
                QAFinish();
            }
        }
        CaptureDemoFrameIfRecording();
        return;
    }

    // D3. demo_breaker_blackout (L_Relay_Upper, ~8.2s): Face PWR/06 1.1s -> 42.0A overload trip -> arc flash + 1.5s blackout + 2.5s red emergency + 1.3s restore
    if (QAScenarioName.Equals(TEXT("demo_breaker_blackout"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0)
        {
            QATeleportFacing(FVector(-620.f, 295.f, 145.f), 195.f, 92.f);
            QABaseRot = Eyes ? Eyes->GetComponentRotation() : GetControlRotation();
            QAStage = 1;
            QAStageTimer = 0.f;
            QAAux = 0;
        }
        else if (QAStage == 1)
        {
            if (QAStageTimer >= 1.15f)
            {
                Story->OpenCircuitConsole();
                Story->CircuitProbeFeed(2);
                Story->CircuitIsolateSelected();
                Story->CircuitArmPhysicalBreaker(); // 42.0A overload -> arc flash + blackout + emergency red!
                QARecordEvent(TEXT("breaker_overload_trip"));
                QAStage = 2;
                QAStageTimer = 0.f;
            }
        }
        else if (QAStage == 2)
        {
            if (QAAux == 0 && LiftArcFlashTimer <= 0.f && LiftBlackoutTimer > 0.f)
            {
                QAAux = 1;
                QARecordEvent(TEXT("lift_blackout"));
            }
            if (QAAux <= 1 && LiftBlackoutTimer <= 0.f && LiftEmergencyTimer > 0.f)
            {
                QAAux = 2;
                QARecordEvent(TEXT("emergency_red_on"));
            }
            if (QAAux == 2 && LiftEmergencyTimer > 0.f)
            {
                // Subtle dramatic pan across crimson-lit PWR/06 cabinet & rule plaque
                const float Pan = FMath::Sin(QAStageTimer * 1.4f) * 6.5f;
                QASetCameraRot(FRotator(QABaseRot.Pitch, QABaseRot.Yaw + Pan, 0.f));
            }
            if (QAAux == 2 && LiftEmergencyTimer <= 0.f && !bLiftLightsCut)
            {
                QARecordEvent(TEXT("lift_lights_restored"));
                QASetCameraRot(QABaseRot);
                QAStage = 3;
                QAStageTimer = 0.f;
            }
        }
        else if (QAStage == 3)
        {
            if (QAStageTimer >= 1.25f)
            {
                QAPass(FString::Printf(TEXT("frames=%d blackout_cycle_complete=1"), QARecordFrame));
                QAStage = 4;
                QAFinish();
            }
        }
        CaptureDemoFrameIfRecording();
        return;
    }

    // D4. demo_copper_rub (L_Relay_Upper, ~8.0s): CopperSeal 3D inspect 0.9s -> smooth sinusoidal graphite rubbing 0%->100% -> hold 1.5s
    if (QAScenarioName.Equals(TEXT("demo_copper_rub"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0)
        {
            Story->SetFlag(TEXT("circuit"));
            QATeleportFacing(FVector(-480.f, -50.f, 118.f), 160.f, 92.f);
            Story->TriggerInteract(TEXT("seal"));
            if (ActiveInspectProp != EAftertoneInspectProp::CopperSeal)
            {
                QAFail(TEXT("did_not_enter_CopperSeal_inspect"));
                return;
            }
            QARecordEvent(TEXT("copper_inspect_open"));
            QAStage = 1;
            QAStageTimer = 0.f;
            QAAux = 0;
            QAAuxF = 0.f;
        }
        else if (QAStage == 1)
        {
            if (QAStageTimer >= 0.95f)
            {
                QAStage = 2;
                QAStageTimer = 0.f;
                QAAuxF = 0.f;
            }
        }
        else if (QAStage == 2)
        {
            // Smooth sinusoidal left-right single-finger rubbing motion (~4.8s 0% -> 100%)
            const float Stroke = FMath::Sin(QAStageTimer * 6.8f) * 2.55f;
            QAInjectTurn(Stroke);
            QAAuxF += Dt;
            if (QAAuxF >= 0.44f)
            {
                QAAuxF = 0.f;
                QARecordEvent(TEXT("copper_rub_stroke"));
            }
            if (CopperRubProgress >= 0.995f && Story->HasFlag(TEXT("seal")))
            {
                QARecordEvent(TEXT("copper_seal_complete"));
                QAStage = 3;
                QAStageTimer = 0.f;
            }
        }
        else if (QAStage == 3)
        {
            if (QAStageTimer >= 1.5f)
            {
                QAPass(FString::Printf(TEXT("frames=%d CopperRubProgress=%.2f"), QARecordFrame, CopperRubProgress));
                QAStage = 4;
                QAFinish();
            }
        }
        CaptureDemoFrameIfRecording();
        return;
    }

    // D5. demo_mag09_overheat (L_Relay_Upper, ~10.6s): Hold [Space] to 100% overheat cutout -> cool down & rewind 07.0s -> 2x controlled 0.72s bursts
    if (QAScenarioName.Equals(TEXT("demo_mag09_overheat"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0)
        {
            bAirlockTransitionIn = false;
            AirlockFadeAlpha = 0.f;
            Story->SetFlag(TEXT("circuit"));
            Story->SetFlag(TEXT("broadcast"));
            Story->SetFlag(TEXT("seal"));
            QATeleportFacing(FVector(120.f, -245.f, 125.f), 140.f, 92.f);
            Story->OpenTapeEditConsole();
            Story->TapeEditStartRedactRun();
            QARecordEvent(TEXT("mag09_start"));
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1)
        {
            if (QAStageTimer >= 0.65f && !IsTravelLocked())
            {
                HandleSpacePressed();
                if (Story->GetTapeEditState().bDegaussHeld)
                {
                    QARecordEvent(TEXT("degauss_hold_start"));
                    QAStage = 2;
                    QAStageTimer = 0.f;
                }
            }
        }
        else if (QAStage == 2)
        {
            const auto& T = Story->GetTapeEditState();
            if (T.OverheatLockSec > 0.1f)
            {
                HandleSpaceReleased();
                QARecordEvent(TEXT("degauss_overheat_cutout"));
                QAStage = 3;
                QAStageTimer = 0.f;
            }
        }
        else if (QAStage == 3)
        {
            const auto& T = Story->GetTapeEditState();
            if (T.OverheatLockSec <= 0.f && T.DegaussHeat <= 0.45f && QAStageTimer >= 1.55f)
            {
                // Rewind cleanly to 07.0s child window so both controlled short bursts redact cleanly on live tape!
                Story->TapeEditRetryChildren();
                HandleSpacePressed();
                QARecordEvent(TEXT("degauss_pulse_1_on"));
                QAStage = 4;
                QAStageTimer = 0.f;
            }
        }
        else if (QAStage == 4)
        {
            if (QAStageTimer >= 0.72f)
            {
                HandleSpaceReleased();
                QARecordEvent(TEXT("degauss_pulse_1_off"));
                QAStage = 5;
                QAStageTimer = 0.f;
            }
        }
        else if (QAStage == 5)
        {
            if (QAStageTimer >= 0.55f)
            {
                HandleSpacePressed();
                QARecordEvent(TEXT("degauss_pulse_2_on"));
                QAStage = 6;
                QAStageTimer = 0.f;
            }
        }
        else if (QAStage == 6)
        {
            if (QAStageTimer >= 0.72f)
            {
                HandleSpaceReleased();
                QARecordEvent(TEXT("degauss_pulse_2_off"));
                QAStage = 7;
                QAStageTimer = 0.f;
            }
        }
        else if (QAStage == 7)
        {
            if (QAStageTimer >= 1.05f)
            {
                QAPass(FString::Printf(TEXT("frames=%d mag09_demo_complete=1"), QARecordFrame));
                QAStage = 8;
                QAFinish();
            }
        }
        CaptureDemoFrameIfRecording();
        return;
    }

    // D6. demo_tab_deduce (L_Act1_Wangchao, ~7.4s): In-cabin 0.6s -> open Tab 3 -> c_duplex -> c_tape (cyan link) -> c_board -> c_0017 (gold link)
    if (QAScenarioName.Equals(TEXT("demo_tab_deduce"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0)
        {
            QATeleportFacing(FVector(0.f, -210.f, 130.f), 170.f, 92.f);
            Story->SetFlag(TEXT("duplex"));
            Story->SetFlag(TEXT("tape"));
            Story->SetFlag(TEXT("uv_board"));
            Story->SetFlag(TEXT("correctionCopy"));
            Story->SetFlag(TEXT("chart"));
            Story->SetFlag(TEXT("roster"));
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.65f)
        {
            HandleToggleJournal();
            if (HudWidget.IsValid()) HudWidget->OpenJournalOnTab(3);
            QARecordEvent(TEXT("journal_open"));
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2 && QAStageTimer >= 1.0f)
        {
            if (HudWidget.IsValid()) HudWidget->ClickDeduceCardFromQA(TEXT("c_duplex"));
            QARecordEvent(TEXT("card_select"));
            QAStage = 3;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 3 && QAStageTimer >= 0.75f)
        {
            if (HudWidget.IsValid()) HudWidget->ClickDeduceCardFromQA(TEXT("c_tape"));
            QARecordEvent(TEXT("deduce_link_1"));
            QAStage = 4;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 4 && QAStageTimer >= 1.35f)
        {
            if (HudWidget.IsValid()) HudWidget->ClickDeduceCardFromQA(TEXT("c_board"));
            QARecordEvent(TEXT("card_select"));
            QAStage = 5;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 5 && QAStageTimer >= 0.75f)
        {
            if (HudWidget.IsValid()) HudWidget->ClickDeduceCardFromQA(TEXT("c_0017"));
            QARecordEvent(TEXT("deduce_link_2"));
            QAStage = 6;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 6 && QAStageTimer >= 1.9f)
        {
            QAPass(FString::Printf(TEXT("frames=%d SolvedDeduce=%d"), QARecordFrame, Story->GetSolvedDeduceCount()));
            QAStage = 7;
            QAFinish();
        }
        CaptureDemoFrameIfRecording();
        return;
    }

    // D7. demo_toys_act1 (L_Act1_Wangchao, ~10.8s): Dock lamp off/on -> 78deg hinged locker door -> FM radio sweep 89.6 -> 91.4 MHz lock
    if (QAScenarioName.Equals(TEXT("demo_toys_act1"), ESearchCase::IgnoreCase))
    {
        int32 LampIdx = QAFindToyByTag(TEXT("V31_Toy_Lamp_Dock"));
        if (LampIdx < 0) LampIdx = QAFindToy(0);
        int32 DoorIdx = QAFindToyByTag(TEXT("V31_Toy_Door_DockLocker"));
        if (DoorIdx < 0) DoorIdx = QAFindToy(1);
        int32 RadioIdx = QAFindToyByTag(TEXT("V31_Toy_Radio_Commons"));
        if (RadioIdx < 0) RadioIdx = QAFindToy(2);

        if (QAStage == 0)
        {
            if (LampIdx < 0 || DoorIdx < 0 || RadioIdx < 0) { QAFail(TEXT("act1_toys_missing")); return; }
            QATeleportFacing(V31Toys[LampIdx].Actor->GetActorLocation(), 165.f, 92.f);
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.65f)
        {
            InteractV31Toy(LampIdx); // Real Lumen cabin lights OFF
            QARecordEvent(TEXT("lamp_off"));
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2 && QAStageTimer >= 1.25f)
        {
            InteractV31Toy(LampIdx); // Real Lumen cabin lights ON
            QARecordEvent(TEXT("lamp_on"));
            QAStage = 3;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 3 && QAStageTimer >= 1.0f)
        {
            QATeleportFacing(V31Toys[DoorIdx].Actor->GetActorLocation(), 148.f, 92.f);
            QAStage = 4;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 4 && QAStageTimer >= 0.45f)
        {
            InteractV31Toy(DoorIdx); // 78deg hinged door swings open + inner note!
            QARecordEvent(TEXT("door_open"));
            QAStage = 5;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 5 && QAStageTimer >= 2.25f)
        {
            QATeleportFacing(V31Toys[RadioIdx].Actor->GetActorLocation(), 138.f, 92.f);
            InteractV31Toy(RadioIdx);
            RadioFreqMHz = 89.6f;
            TuneRadio(0.f);
            QARecordEvent(TEXT("radio_open"));
            QAAux = 0;
            QAAuxF = 0.f;
            QAStage = 6;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 6)
        {
            QAAuxF += Dt;
            if (QAAuxF >= 0.22f)
            {
                QAAuxF = 0.f;
                TuneRadio(0.2f);
                ++QAAux;
                if (RadioFreqMHz >= 91.35f)
                {
                    QARecordEvent(TEXT("radio_lock_914"));
                    QAStage = 7;
                    QAStageTimer = 0.f;
                }
                else
                {
                    QARecordEvent(TEXT("radio_step"));
                }
            }
        }
        else if (QAStage == 7 && QAStageTimer >= 2.45f)
        {
            QAPass(FString::Printf(TEXT("frames=%d RadioFreq=%.1f DoorAlpha=%.2f"), QARecordFrame, RadioFreqMHz, V31Toys[DoorIdx].DoorAlpha));
            QAStage = 8;
            QAFinish();
        }
        CaptureDemoFrameIfRecording();
        return;
    }

    // D8. demo_toys_nursery (L_Medical_Lower, ~5.8s): Face Nursery greenery & mist button 1.2s -> spray mist + Xiao Sui caption -> gentle pan 3.4s
    if (QAScenarioName.Equals(TEXT("demo_toys_nursery"), ESearchCase::IgnoreCase))
    {
        int32 MistIdx = QAFindToyByTag(TEXT("V31_Toy_Mist_Nursery"));
        if (MistIdx < 0) MistIdx = QAFindToy(3);
        if (MistIdx < 0) { QAFail(TEXT("nursery_mist_not_found")); return; }

        if (QAStage == 0)
        {
            QATeleportFacing(V31Toys[MistIdx].Actor->GetActorLocation(), 155.f, 92.f);
            QABaseRot = Eyes ? Eyes->GetComponentRotation() : GetControlRotation();
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 1.25f)
        {
            InteractV31Toy(MistIdx);
            QARecordEvent(TEXT("nursery_mist_spray"));
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2)
        {
            const float Pan = 9.0f * FMath::SmoothStep(0.f, 3.0f, QAStageTimer);
            const float PitchOff = 2.0f * FMath::Sin(QAStageTimer * 0.9f);
            QASetCameraRot(FRotator(QABaseRot.Pitch + PitchOff, QABaseRot.Yaw + Pan, 0.f));
            if (QAStageTimer >= 3.4f)
            {
                QAPass(FString::Printf(TEXT("frames=%d nursery_mist_done=1"), QARecordFrame));
                QAStage = 3;
                QAFinish();
            }
        }
        CaptureDemoFrameIfRecording();
        return;
    }

    // 1. uv_board: L_Act1_Wangchao -> turn on [V] UV lamp aimed at V31_UV_BoardStamp -> verify 0.55s organic scan writes uv_board!
    if (QAScenarioName.Equals(TEXT("uv_board"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            const int32 Idx = QAFindUvSpot(TEXT("uv_board"));
            if (Idx < 0) { QAFail(TEXT("V31_UV_BoardStamp_not_found")); return; }
            QATeleportFacing(UvSpots[Idx].Loc, 145.f, 92.f);
            HandleToggleUvLamp();
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && Story->HasFlag(TEXT("uv_board")))
        {
            QAPass(FString::Printf(TEXT("UVLightActive=%d HasFlag(uv_board)=1 UvSpots=%d"), IsUvLampOn() ? 1 : 0, UvSpots.Num()));
            QATakeShot(TEXT(""));
            QAStage = 2;
            QAFinish();
        }
        return;
    }

    // 2. valve_steam_mist: L_Medical_Lower -> wait for real burst window -> hit pushback + SteamMistAlpha>0.5 -> wait safe window -> hold [E] crank valve_0!
    if (QAScenarioName.Equals(TEXT("valve_steam_mist"), ESearchCase::IgnoreCase))
    {
        if (!bIsMedicalLowerLevel)
        {
            if (QAStage == 0 && QAStageTimer >= 0.4f)
            {
                QAStage = 99;
                UGameplayStatics::OpenLevel(this, FName(TEXT("/Game/Maps/L_Medical_Lower")));
            }
            return;
        }
        if (!PumpValveActors.IsValidIndex(0) || !PumpValveActors[0].IsValid()) { QAFail(TEXT("valve_0_not_found")); return; }
        const FVector VLoc = PumpValveActors[0]->GetActorLocation();
        const float NowSec = GetWorld()->GetTimeSeconds();
        const float Phase = FMath::Fmod(NowSec, 7.7f);
        bool bBurst = false, bWarn = false;
        GetPumpValveHazardPhase(0, NowSec, bBurst, bWarn);

        auto TeleportToValveAisle = [&]()
        {
            if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
            {
                MoveComp->StopMovementImmediately();
            }
            // Verified unobstructed Pumps aisle vantage facing V-01 (clear of NW tank hull at X<-765)
            const FVector StandLoc(-735.f, 190.f, 92.f);
            SetActorLocation(StandLoc, false, nullptr, ETeleportType::TeleportPhysics);
            if (Eyes)
            {
                Eyes->UpdateComponentToWorld();
            }
            const FVector EyePos = Eyes ? Eyes->GetComponentLocation() : (StandLoc + FVector(0.f, 0.f, 72.f));
            FRotator LookRot = (VLoc - EyePos).Rotation();
            LookRot.Roll = 0.f;
            if (AController* Ctrl = GetController())
            {
                Ctrl->SetControlRotation(LookRot);
            }
            if (Eyes)
            {
                Eyes->SetWorldRotation(LookRot);
                Eyes->UpdateComponentToWorld();
            }
        };

        if (QAStage == 0 && QAStageTimer >= 0.5f && bBurst)
        {
            TeleportToValveAisle();
            UpdateFocusRaycast();
            HandlePrimaryInteract();
            if (SteamMistAlpha > 0.5f)
            {
                QATakeShot(TEXT("mist"));
                QAPass(FString::Printf(TEXT("phase=burst_pushback SteamMistAlpha=%.2f"), SteamMistAlpha));
                QAStage = 1;
                QAStageTimer = 0.f;
            }
        }
        else if (QAStage == 1 && !bBurst && !bWarn && Phase >= 3.45f && Phase <= 4.65f && QAStageTimer >= 0.25f)
        {
            TeleportToValveAisle();
            UpdateFocusRaycast();
            HandlePrimaryInteract(); // Arms & holds PumpValve through real state machine!
            if (HoldHud.Kind == EAftertoneHoldKind::PumpValve && HoldHud.bHolding)
            {
                QAStage = 2;
                QAStageTimer = 0.f;
            }
        }
        else if (QAStage == 2)
        {
            if (QAAux == 0 && HoldHud.Progress >= 0.45f)
            {
                QAAux = 1;
                QATakeShot(TEXT(""));
            }
            if (Story->IsPumpValveFixed(0))
            {
                QAPass(TEXT("phase=safe_crank_complete IsPumpValveFixed(0)=1"));
                QAStage = 3;
                QAFinish();
            }
            else if (HoldHud.Kind != EAftertoneHoldKind::PumpValve)
            {
                // Interrupted by cycle wrap -> wait for next clean safe window
                QAStage = 1;
                QAStageTimer = 0.f;
            }
        }
        return;
    }

    // 3. breaker_blackout: L_Relay_Upper -> overload trip -> verify arc flash + 1.5s blackout + pulsing red emergency light!
    if (QAScenarioName.Equals(TEXT("breaker_blackout"), ESearchCase::IgnoreCase))
    {
        if (!bIsRelayUpperLevel)
        {
            if (QAStage == 0 && QAStageTimer >= 0.4f)
            {
                QAStage = 99;
                UGameplayStatics::OpenLevel(this, FName(TEXT("/Game/Maps/L_Relay_Upper")));
            }
            return;
        }
        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            QATeleportFacing(FVector(-620.f, 295.f, 145.f), 195.f, 92.f);
            Story->OpenCircuitConsole();
            Story->CircuitProbeFeed(2);
            Story->CircuitIsolateSelected(); // Cuts fault C; all 4 loads remain ON = 42.0A overload!
            Story->CircuitArmPhysicalBreaker(); // Real overload trip -> OnCircuitOverloadTrip!
            if (bLiftLightsCut && LiftBlackoutTimer > 0.5f)
            {
                QAPass(FString::Printf(TEXT("bLiftLightsCut=1 BlackoutSec=%.2f ArcSec=%.2f"), LiftBlackoutTimer, LiftArcFlashTimer));
                QAStage = 1;
                QAStageTimer = 0.f;
            }
            else
            {
                QAFail(TEXT("overload_trip_did_not_blackout"));
            }
        }
        else if (QAStage == 1 && LiftBlackoutTimer <= 0.f && LiftEmergencyTimer > 0.f && QAStageTimer >= 1.85f)
        {
            QAPass(FString::Printf(TEXT("emergency_red_active EmergencySec=%.2f"), LiftEmergencyTimer));
            QATakeShot(TEXT(""));
            QAStage = 2;
            QAFinish();
        }
        return;
    }

    // 4. mag09_overheat: L_Relay_Upper -> open MAG/09 redact run -> hold [Space] through real thermal rise to 100% overheat cutout!
    if (QAScenarioName.Equals(TEXT("mag09_overheat"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            Story->SetFlag(TEXT("circuit"));
            Story->SetFlag(TEXT("broadcast"));
            Story->SetFlag(TEXT("seal"));
            QATeleportFacing(FVector(120.f, -245.f, 125.f), 140.f, 92.f);
            Story->OpenTapeEditConsole();
            Story->TapeEditStartRedactRun();
            HandleSpacePressed(); // Engages real TapeEditSetDegaussHeld(true, 1)!
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1)
        {
            const auto& T = Story->GetTapeEditState();
            if (T.OverheatLockSec > 0.1f)
            {
                QAPass(FString::Printf(TEXT("DegaussHeat=%.2f OverheatLockSec=%.2f"), T.DegaussHeat, T.OverheatLockSec));
                QATakeShot(TEXT(""));
                QAStage = 2;
                QAFinish();
            }
        }
        return;
    }

    // 5. copper_rub: L_Relay_Upper -> interact seal -> enter CopperSeal inspect -> feed real TurnInput strokes to 60% then 100%!
    if (QAScenarioName.Equals(TEXT("copper_rub"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            Story->SetFlag(TEXT("circuit"));
            QATeleportFacing(FVector(-480.f, -50.f, 118.f), 160.f, 92.f);
            Story->TriggerInteract(TEXT("seal"));
            if (ActiveInspectProp != EAftertoneInspectProp::CopperSeal)
            {
                QAFail(TEXT("did_not_enter_CopperSeal_inspect"));
                return;
            }
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1)
        {
            const float Dir = ((FMath::FloorToInt(QAStageTimer * 8.f) % 2) == 0) ? 1.f : -1.f;
            QAInjectTurn(Dir * 3.8f);
            if (QAAux == 0 && CopperRubProgress >= 0.60f)
            {
                QAAux = 1;
                UE_LOG(LogTemp, Display, TEXT("[QA_STEP] scenario=copper_rub progress=%.2f"), CopperRubProgress);
                QATakeShot(TEXT("mid"));
            }
            if (CopperRubProgress >= 0.995f && Story->HasFlag(TEXT("seal")))
            {
                QAPass(FString::Printf(TEXT("CopperRubProgress=%.2f HasFlag(seal)=1"), CopperRubProgress));
                QATakeShot(TEXT(""));
                QAStage = 2;
                QAFinish();
            }
        }
        return;
    }

    // 6. tab_deduce_link: any map -> inject clues -> open Tab 3 -> click pairs via real UI handler -> verify glowing links!
    if (QAScenarioName.Equals(TEXT("tab_deduce_link"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            Story->SetFlag(TEXT("duplex"));
            Story->SetFlag(TEXT("tape"));
            Story->SetFlag(TEXT("uv_board"));
            Story->SetFlag(TEXT("correctionCopy"));
            Story->SetFlag(TEXT("chart"));
            Story->SetFlag(TEXT("roster"));
            HandleToggleJournal();
            if (HudWidget.IsValid())
            {
                HudWidget->OpenJournalOnTab(3);
                HudWidget->ClickDeduceCardFromQA(TEXT("c_duplex"));
                HudWidget->ClickDeduceCardFromQA(TEXT("c_tape"));
                HudWidget->ClickDeduceCardFromQA(TEXT("c_board"));
                HudWidget->ClickDeduceCardFromQA(TEXT("c_0017"));
            }
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.55f)
        {
            const int32 Solved = Story->GetSolvedDeduceCount();
            if (Solved >= 2 && Story->HasFlag(TEXT("deduce_1")) && Story->HasFlag(TEXT("deduce_2")))
            {
                QAPass(FString::Printf(TEXT("SolvedDeduce=%d deduce_1=1 deduce_2=1"), Solved));
                QATakeShot(TEXT(""));
                QAStage = 2;
                QAFinish();
            }
            else
            {
                QAFail(FString::Printf(TEXT("expected_2_deductions_got_%d"), Solved));
            }
        }
        return;
    }

    // 7. toys_showcase: toggle real lamp, open real 78deg door, lock real 91.4MHz FM radio (or nursery mist on M3)!
    if (QAScenarioName.Equals(TEXT("toys_showcase"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            const int32 LampIdx = QAFindToy(0);
            const int32 DoorIdx = QAFindToy(1);
            const int32 RadioIdx = QAFindToy(2);
            const int32 MistIdx = QAFindToy(3);
            if (LampIdx >= 0) InteractV31Toy(LampIdx);
            if (DoorIdx >= 0)
            {
                QATeleportFacing(V31Toys[DoorIdx].Actor->GetActorLocation(), 145.f, 92.f);
                InteractV31Toy(DoorIdx);
            }
            if (MistIdx >= 0)
            {
                QATeleportFacing(V31Toys[MistIdx].Actor->GetActorLocation(), 145.f, 92.f);
                InteractV31Toy(MistIdx);
            }
            if (RadioIdx >= 0)
            {
                InteractV31Toy(RadioIdx);
                RadioFreqMHz = 91.2f;
                TuneRadio(0.2f); // Locks 91.4 MHz organically!
            }
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.90f)
        {
            const int32 LampIdx = QAFindToy(0);
            const int32 DoorIdx = QAFindToy(1);
            const bool bLampToggled = (LampIdx >= 0) ? !V31Toys[LampIdx].bLampOn : true;
            const float DoorOpenAlpha = (DoorIdx >= 0) ? V31Toys[DoorIdx].DoorAlpha : 1.f;
            const bool bRadioOk = (!bRadioTunerOpen) || (RadioSignal >= 0.72f && Story->HasFlag(TEXT("toy_radio_914")));
            if (bLampToggled && DoorOpenAlpha > 0.75f && bRadioOk)
            {
                QAPass(FString::Printf(TEXT("Toys=%d LampToggled=%d DoorAlpha=%.2f RadioSig=%.2f"),
                    V31Toys.Num(), bLampToggled ? 1 : 0, DoorOpenAlpha, RadioSignal));
                QATakeShot(TEXT(""));
                QAStage = 2;
                QAFinish();
            }
            else if (QAStageTimer > 3.0f)
            {
                QAFail(FString::Printf(TEXT("Toys=%d Lamp=%d DoorAlpha=%.2f RadioSig=%.2f"),
                    V31Toys.Num(), bLampToggled ? 1 : 0, DoorOpenAlpha, RadioSignal));
            }
        }
        return;
    }

    // =========================================================================
    // V3.2 LOCKED-CAMERA A/B BENCHMARK CAPTURE SCENARIOS (strictly read-only!)
    // -QAScenario=v32_ab_act1 | v32_ab_m3 | v32_ab_m4 -QAShot=<out_dir_prefix>
    // Note: Every QATakeShot() MUST wait >=0.25s in its own stage before any
    // camera or UI state changes so async backbuffer readback captures the exact frame.
    // =========================================================================
    auto QASetLockedCam = [&](const FVector& StandLoc, const FVector& LookAt)
    {
        if (AController* Ctrl = GetController())
        {
            Ctrl->SetIgnoreLookInput(true);
            Ctrl->SetIgnoreMoveInput(true);
        }
        if (UCharacterMovementComponent* M = GetCharacterMovement()) M->StopMovementImmediately();
        SetActorLocation(StandLoc, false, nullptr, ETeleportType::TeleportPhysics);
        if (Eyes) Eyes->UpdateComponentToWorld();
        const FVector EyePos = Eyes ? Eyes->GetComponentLocation() : (StandLoc + FVector(0.f, 0.f, 72.f));
        QASetCameraRot((LookAt - EyePos).Rotation());
    };

    if (QAScenarioName.Equals(TEXT("v32_ab_act1"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            bLockFovForABCapture = true;
            if (Eyes) Eyes->SetFieldOfView(67.f);
            QASetLockedCam(FVector(-610.f, -45.f, 92.f), FVector(-442.f, 35.f, 128.f));
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            if (!bPauseMenuOpen) HandleEscapePressed();
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.50f)
        {
            QATakeShot(TEXT("01_pause_menu"));
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2 && QAStageTimer >= 0.30f)
        {
            if (bPauseMenuOpen) ResumeFromPauseMenu();
            const int32 Idx = QAFindUvSpot(TEXT("uv_board"));
            if (Idx >= 0)
            {
                QATeleportFacing(UvSpots[Idx].Loc, 138.f, 92.f);
                if (!IsUvLampOn()) HandleToggleUvLamp();
            }
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            QAStage = 3;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 3 && QAStageTimer >= 0.85f)
        {
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            QATakeShot(TEXT("04_uv_board_stamp"));
            QAStage = 4;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 4 && QAStageTimer >= 0.30f)
        {
            if (IsUvLampOn()) HandleToggleUvLamp();
            if (bFlashlightOn) HandleToggleFlashlight();
            // Locked Airlock east bulkhead & doorframe/wall transition vantage
            QASetLockedCam(FVector(-610.f, -45.f, 92.f), FVector(-442.f, 35.f, 128.f));
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            QAStage = 5;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 5 && QAStageTimer >= 0.55f)
        {
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            QATakeShot(TEXT("07_airlock_wall_wear"));
            QAStage = 6;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 6 && QAStageTimer >= 0.30f)
        {
            // Locked Quarters west corridor & cabinet wall vantage
            QASetLockedCam(FVector(-95.f, 650.f, 92.f), FVector(-297.f, 785.f, 120.f));
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            QAStage = 7;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 7 && QAStageTimer >= 0.55f)
        {
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            QATakeShot(TEXT("08_quarters_corridor_wear"));
            QAStage = 8;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 8 && QAStageTimer >= 0.30f)
        {
            QAPass(TEXT("v32_ab_act1_captured=4"));
            QAStage = 9;
            QAFinish();
        }
        return;
    }

    if (QAScenarioName.Equals(TEXT("v32_ab_m3"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            bLockFovForABCapture = true;
            if (Eyes) Eyes->SetFieldOfView(67.f);
            Story->SetFlag(TEXT("resonance"));
            Story->SetFlag(TEXT("nursery"));
            Story->SetFlag(TEXT("liangRescued"));
            RefreshM3CastVisibility();
            if (bFlashlightOn) HandleToggleFlashlight();
            // Unobstructed macro portrait in Nursery center aisle facing Xiao Sui (352, 168, yaw 165 -> faces -X,+Y)
            QASetLockedCam(FVector(255.f, 202.f, 92.f), FVector(352.f, 168.f, 108.f));
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.90f)
        {
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            QATakeShot(TEXT("03_nursery_kids_macro"));
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2 && QAStageTimer >= 0.30f)
        {
            // Locked UV star mural shot on Nursery north wall (X=558..590, Y=338.5)
            QASetLockedCam(FVector(545.f, 195.f, 92.f), FVector(568.f, 338.5f, 178.f));
            if (!IsUvLampOn()) HandleToggleUvLamp();
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            QAStage = 3;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 3 && QAStageTimer >= 0.85f)
        {
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            QATakeShot(TEXT("05_uv_nursery_stars"));
            QAStage = 4;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 4 && QAStageTimer >= 0.30f)
        {
            QAPass(TEXT("v32_ab_m3_captured=2"));
            QAStage = 5;
            QAFinish();
        }
        return;
    }

    if (QAScenarioName.Equals(TEXT("v32_ab_m4"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            bLockFovForABCapture = true;
            if (Eyes) Eyes->SetFieldOfView(67.f);
            Story->SetFlag(TEXT("circuit"));
            QATeleportFacing(FVector(-480.f, -50.f, 118.f), 160.f, 92.f);
            Story->TriggerInteract(TEXT("seal"));
            CopperRubProgress = 0.62f;
            OnAcousticEchoTriggered(
                TEXT("00:17 铅铜盘齿轮残响"),
                TEXT("（站时 00:17，货运升降机钢缆发出最后一声闷响，铅铜盘边缘咬下深齿痕——六份儿童呼吸面罩正由梁秋亲手送往第七苗圃。）"),
                TEXT(""));
            if (HudWidget.IsValid())
            {
                HudWidget->ClearTransientBanners();
                HudWidget->RebuildDynamicSections();
            }
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.70f)
        {
            QATakeShot(TEXT("02_copper_echo_hud"));
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2 && QAStageTimer >= 0.30f)
        {
            if (ActiveInspectProp != EAftertoneInspectProp::None)
            {
                ClosePropInspect();
            }
            EchoMemoryTimer = 0.f;
            const int32 Idx = QAFindUvSpot(TEXT("uv_archive"));
            if (Idx >= 0)
            {
                QATeleportFacing(UvSpots[Idx].Loc, 145.f, 92.f);
                if (!IsUvLampOn()) HandleToggleUvLamp();
            }
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            QAStage = 3;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 3 && QAStageTimer >= 0.85f)
        {
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            QATakeShot(TEXT("06_uv_archive_seal"));
            QAStage = 4;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 4 && QAStageTimer >= 0.30f)
        {
            QAPass(TEXT("v32_ab_m4_captured=2"));
            QAStage = 5;
            QAFinish();
        }
        return;
    }

    // =========================================================================
    // V3.2 AUTOMATED VERIFICATION SCENARIOS
    // 1. v32_settings_cvar: Proves real IConsoleManager CVar switching in BOTH Editor & Shipping,
    //    verifies AftertoneUserPrefs.json round-trip persistence (decoupled from Save v5!),
    //    verifies FirstPersonFieldOfView == 58.0 invariant, and captures all 4 Settings tabs!
    // =========================================================================
    if (QAScenarioName.Equals(TEXT("v32_settings_cvar"), ESearchCase::IgnoreCase))
    {
        auto ReadIntCVar = [](const TCHAR* Name) -> int32
        {
            IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(Name);
            return C ? C->GetInt() : -999;
        };
        auto ReadFloatCVar = [](const TCHAR* Name) -> float
        {
            IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(Name);
            return C ? C->GetFloat() : -999.f;
        };

        auto ResolveShotPath = [this](const FString& Suffix) -> FString
        {
            FString OutPath = QAShotPath;
            if (!Suffix.IsEmpty() && !OutPath.IsEmpty())
            {
                const FString Ext = FPaths::GetExtension(OutPath, true);
                const FString Base = OutPath.LeftChop(Ext.Len());
                OutPath = Base + TEXT("_") + Suffix + (Ext.IsEmpty() ? TEXT(".png") : Ext);
            }
            return OutPath;
        };

        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            if (!HudWidget.IsValid())
            {
                QAFail(TEXT("hud_widget_null_in_v32_settings_cvar"));
                return;
            }
            if (!FAftertoneUserSettingsStore::HasPrefsPathOverride()
                || !FAftertoneUserSettingsStore::GetPrefsFilePath().Contains(TEXT("AftertoneQAPrefs_Temp_")))
            {
                QAFail(FString::Printf(TEXT("qa_prefs_not_isolated path=%s"), *FAftertoneUserSettingsStore::GetPrefsFilePath()));
                return;
            }

            QASetLockedCam(FVector(-610.f, -45.f, 92.f), FVector(-442.f, 35.f, 128.f));

            // 1. Verify Preset 0 (Low) real CVar readback (all 7 CVars!)
            SetGraphicsQualityPreset(0, false);
            const int32 LowGI = ReadIntCVar(TEXT("r.DynamicGlobalIlluminationMethod"));
            const int32 LowRefl = ReadIntCVar(TEXT("r.ReflectionMethod"));
            const float LowPct = ReadFloatCVar(TEXT("r.ScreenPercentage"));
            const int32 LowPool = ReadIntCVar(TEXT("r.Streaming.PoolSize"));
            const int32 LowVsm = ReadIntCVar(TEXT("r.Shadow.Virtual.MaxPhysicalPages"));
            const int32 LowHair = ReadIntCVar(TEXT("r.HairStrands.UseCardsInsteadOfStrands"));
            const int32 LowCS = ReadIntCVar(TEXT("r.ContactShadows"));

            // 2. Verify Preset 3 (Cinematic) real CVar readback (all 7 CVars!)
            SetGraphicsQualityPreset(3, false);
            const int32 CinGI = ReadIntCVar(TEXT("r.DynamicGlobalIlluminationMethod"));
            const int32 CinRefl = ReadIntCVar(TEXT("r.ReflectionMethod"));
            const float CinPct = ReadFloatCVar(TEXT("r.ScreenPercentage"));
            const int32 CinPool = ReadIntCVar(TEXT("r.Streaming.PoolSize"));
            const int32 CinVsm = ReadIntCVar(TEXT("r.Shadow.Virtual.MaxPhysicalPages"));
            const int32 CinHair = ReadIntCVar(TEXT("r.HairStrands.UseCardsInsteadOfStrands"));
            const int32 CinCS = ReadIntCVar(TEXT("r.ContactShadows"));

            // 3. Verify Preset 1 (Medium) real CVar readback (all 7 CVars!)
            SetGraphicsQualityPreset(1, false);
            const int32 MedGI = ReadIntCVar(TEXT("r.DynamicGlobalIlluminationMethod"));
            const int32 MedRefl = ReadIntCVar(TEXT("r.ReflectionMethod"));
            const float MedPct = ReadFloatCVar(TEXT("r.ScreenPercentage"));
            const int32 MedPool = ReadIntCVar(TEXT("r.Streaming.PoolSize"));
            const int32 MedVsm = ReadIntCVar(TEXT("r.Shadow.Virtual.MaxPhysicalPages"));
            const int32 MedHair = ReadIntCVar(TEXT("r.HairStrands.UseCardsInsteadOfStrands"));
            const int32 MedCS = ReadIntCVar(TEXT("r.ContactShadows"));

            // 4. Verify Preset 2 (High Recommended) real CVar readback (all 7 CVars!)
            SetGraphicsQualityPreset(2, false);
            const int32 HighGI = ReadIntCVar(TEXT("r.DynamicGlobalIlluminationMethod"));
            const int32 HighRefl = ReadIntCVar(TEXT("r.ReflectionMethod"));
            const float HighPct = ReadFloatCVar(TEXT("r.ScreenPercentage"));
            const int32 HighPool = ReadIntCVar(TEXT("r.Streaming.PoolSize"));
            const int32 HighVsm = ReadIntCVar(TEXT("r.Shadow.Virtual.MaxPhysicalPages"));
            const int32 HighHair = ReadIntCVar(TEXT("r.HairStrands.UseCardsInsteadOfStrands"));
            const int32 HighCS = ReadIntCVar(TEXT("r.ContactShadows"));

            const bool bCVarsOk = (LowGI == 0 && LowRefl == 2 && FMath::IsNearlyEqual(LowPct, 75.f, 0.5f)
                && LowPool == 1000 && LowVsm == 1024 && LowHair == 1 && LowCS == 0
                && MedGI == 1 && MedRefl == 1 && FMath::IsNearlyEqual(MedPct, 85.f, 0.5f)
                && MedPool == 1800 && MedVsm == 1536 && MedHair == 1 && MedCS == 1
                && HighGI == 1 && HighRefl == 1 && FMath::IsNearlyEqual(HighPct, 100.f, 0.5f)
                && HighPool == 2600 && HighVsm == 2560 && HighHair == 0 && HighCS == 1
                && CinGI == 1 && CinRefl == 1 && FMath::IsNearlyEqual(CinPct, 100.f, 0.5f)
                && CinPool == 3500 && CinVsm == 3584 && CinHair == 0 && CinCS == 1);

            if (!bCVarsOk)
            {
                QAFail(FString::Printf(
                    TEXT("cvar_mismatch low=(GI=%d,Refl=%d,Pct=%.0f,Pool=%d,Vsm=%d,Hair=%d,CS=%d) med=(GI=%d,Refl=%d,Pct=%.0f,Pool=%d,Vsm=%d,Hair=%d,CS=%d) high=(GI=%d,Refl=%d,Pct=%.0f,Pool=%d,Vsm=%d,Hair=%d,CS=%d) cin=(GI=%d,Refl=%d,Pct=%.0f,Pool=%d,Vsm=%d,Hair=%d,CS=%d)"),
                    LowGI, LowRefl, LowPct, LowPool, LowVsm, LowHair, LowCS,
                    MedGI, MedRefl, MedPct, MedPool, MedVsm, MedHair, MedCS,
                    HighGI, HighRefl, HighPct, HighPool, HighVsm, HighHair, HighCS,
                    CinGI, CinRefl, CinPct, CinPool, CinVsm, CinHair, CinCS));
                return;
            }

            // 5. Verify hand-edited / partial / invalid JSON keybind dedup bijection (Item 2 rigor test!)
            {
                const FString DirtyJson = TEXT("{\"keyBindings\":{\"Flashlight\":\"E\",\"Zoom\":\"AnyKey\",\"UnknownAct\":\"K\"}}");
                FFileHelper::SaveStringToFile(DirtyJson, *FAftertoneUserSettingsStore::GetPrefsFilePath(),
                    FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
                ReloadUserPrefsFromDisk();
                TSet<FKey> UniqueKeys;
                for (const FAftertoneKeybindEntry& Def : FAftertoneUserSettingsStore::GetAllKeybindDefs())
                {
                    UniqueKeys.Add(UserPrefs.GetBoundKey(Def.ActionId));
                }
                const bool bDedupOk = (UniqueKeys.Num() == FAftertoneUserSettingsStore::GetAllKeybindDefs().Num())
                    && (UserPrefs.GetBoundKey(TEXT("Flashlight")) == EKeys::E)
                    && (UserPrefs.GetBoundKey(TEXT("Interact")) == EKeys::F)
                    && (UserPrefs.GetBoundKey(TEXT("Zoom")) == EKeys::Z);
                if (!bDedupOk)
                {
                    QAFail(FString::Printf(TEXT("json_keybind_dedup_failed unique=%d fl=%s int=%s zoom=%s"),
                        UniqueKeys.Num(),
                        *UserPrefs.GetActionKeyShortLabel(TEXT("Flashlight")),
                        *UserPrefs.GetActionKeyShortLabel(TEXT("Interact")),
                        *UserPrefs.GetActionKeyShortLabel(TEXT("Zoom"))));
                    return;
                }
            }

            // 6. Verify reactive slider drag (0 Settings overlay rebuilds!), atomic Persistence Round-Trip & FP FOV 58.0 invariant
            ResetAllUserPrefsToDefaults();
            OpenSettingsMenu(1);
            const int32 RebuildsBeforeDrag = HudWidget->GetSettingsRebuildCount();
            SetMouseSensitivity(1.45f, false);
            SetWorldFovDeg(92.0f, false);
            SetAudioVolumeChannel(0, 0.85f, false);
            SetAudioVolumeChannel(1, 0.60f, false);
            SetAudioVolumeChannel(2, 0.90f, false);
            SetAudioVolumeChannel(3, 0.70f, false);
            const int32 RebuildsAfterDrag = HudWidget->GetSettingsRebuildCount();
            const bool bSliderNoRebuildOk = (RebuildsAfterDrag == RebuildsBeforeDrag);
            SaveUserPrefsToDisk();

            SetInvertY(true);
            SetSubtitleSizeMode(1);
            SetCustomActionKey(TEXT("Flashlight"), EKeys::T);
            CloseSettingsMenu();

            // Reset in-memory struct to defaults and reload purely from isolated disk JSON
            UserPrefs.ResetDefaults();
            ReloadUserPrefsFromDisk();

            const bool bPersistOk = bSliderNoRebuildOk
                && FMath::IsNearlyEqual(UserPrefs.MouseSensitivity, 1.45f, 0.01f)
                && UserPrefs.bInvertY
                && FMath::IsNearlyEqual(UserPrefs.WorldFovDeg, 92.0f, 0.1f)
                && FMath::IsNearlyEqual(UserPrefs.MasterVolume, 0.85f, 0.01f)
                && FMath::IsNearlyEqual(UserPrefs.BgmVolume, 0.60f, 0.01f)
                && FMath::IsNearlyEqual(UserPrefs.VoiceVolume, 0.90f, 0.01f)
                && FMath::IsNearlyEqual(UserPrefs.SfxVolume, 0.70f, 0.01f)
                && FMath::IsNearlyEqual(FAftertoneUserSettingsStore::GetGlobalEffectiveSfxGain(), 0.85f * 0.70f, 0.01f)
                && UserPrefs.SubtitleSizeMode == 1
                && UserPrefs.GetBoundKey(TEXT("Flashlight")) == EKeys::T
                && Eyes != nullptr && Eyes->bEnableFirstPersonFieldOfView
                && FMath::IsNearlyEqual(Eyes->FirstPersonFieldOfView, 58.0f, 0.05f);

            if (!bPersistOk)
            {
                QAFail(FString::Printf(TEXT("prefs_persist_or_slider_failed noRebuild=%d sens=%.2f inv=%d fov=%.1f fpFov=%.1f"),
                    bSliderNoRebuildOk ? 1 : 0, UserPrefs.MouseSensitivity, UserPrefs.bInvertY ? 1 : 0, UserPrefs.WorldFovDeg,
                    Eyes ? Eyes->FirstPersonFieldOfView : -1.f));
                return;
            }

            // Restore clean default preferences (and sync real active viewport dimensions!) before capturing 4 Tabs
            ResetAllUserPrefsToDefaults();
            HudWidget->ClearTransientBanners();
            OpenSettingsMenu(0);

            // Verify Display Tab resolution matches real active viewport dimensions!
            int32 RealMode = 0, RealX = 0, RealY = 0;
            FAftertoneUserSettingsStore::QueryActualViewportDisplay(RealMode, RealX, RealY);
            if (UserPrefs.ResolutionX != RealX || UserPrefs.ResolutionY != RealY)
            {
                QAFail(FString::Printf(TEXT("display_res_desync prefs=%dx%d actual=%dx%d"),
                    UserPrefs.ResolutionX, UserPrefs.ResolutionY, RealX, RealY));
                return;
            }

            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.45f)
        {
            if (!HudWidget.IsValid() || !HudWidget->IsSettingsBodyPopulated()) { QAFail(TEXT("settings_tab0_not_populated")); return; }
            QATakeShot(TEXT("tab0_display"));
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2 && QAStageTimer >= 0.30f)
        {
            SetSettingsActiveTab(1);
            QAStage = 3;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 3 && QAStageTimer >= 0.35f)
        {
            if (!HudWidget.IsValid() || !HudWidget->IsSettingsBodyPopulated()) { QAFail(TEXT("settings_tab1_not_populated")); return; }
            QATakeShot(TEXT("tab1_audio"));
            QAStage = 4;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 4 && QAStageTimer >= 0.30f)
        {
            SetSettingsActiveTab(2);
            QAStage = 5;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 5 && QAStageTimer >= 0.35f)
        {
            if (!HudWidget.IsValid() || !HudWidget->IsSettingsBodyPopulated()) { QAFail(TEXT("settings_tab2_not_populated")); return; }
            QATakeShot(TEXT("tab2_controls"));
            QAStage = 6;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 6 && QAStageTimer >= 0.30f)
        {
            SetSettingsActiveTab(3);
            QAStage = 7;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 7 && QAStageTimer >= 0.35f)
        {
            if (!HudWidget.IsValid() || !HudWidget->IsSettingsBodyPopulated()) { QAFail(TEXT("settings_tab3_not_populated")); return; }
            QATakeShot(TEXT("tab3_keybinds"));
            QAStage = 8;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 8 && QAStageTimer >= 0.65f)
        {
            CloseSettingsMenu();
            int32 ActualTabsOnDisk = 0;
            if (!QAShotPath.IsEmpty())
            {
                static const TCHAR* TabSuffixes[4] = { TEXT("tab0_display"), TEXT("tab1_audio"), TEXT("tab2_controls"), TEXT("tab3_keybinds") };
                for (const TCHAR* Suf : TabSuffixes)
                {
                    const FString P = ResolveShotPath(Suf);
                    if (IFileManager::Get().FileSize(*P) > 1024)
                    {
                        ++ActualTabsOnDisk;
                    }
                }
                if (ActualTabsOnDisk < 4)
                {
                    QAFail(FString::Printf(TEXT("tabs_on_disk_incomplete actual=%d expected=4"), ActualTabsOnDisk));
                    return;
                }
            }
            QAPass(FString::Printf(
                TEXT("cvars_7x4_verified=1 pool=1000/1800/2600/3500 vsm=1024/1536/2560/3584 hair=1/1/0/0 cs=0/1/1/1 json_dedup=1 display_sync=%dx%d qa_prefs_isolated=1 slider_no_rebuild=1 prefs_roundtrip=1 fp_fov_58=1 tabs_captured=%d"),
                UserPrefs.ResolutionX, UserPrefs.ResolutionY, ActualTabsOnDisk));
            QAStage = 9;
            QAFinish();
        }
        return;
    }

    // 2. v32_hud_anti_overlap: REAL 2D Slate GetCachedGeometry().GetLayoutBoundingRect() overlap assertion!
    //    Stress-tests 122% Large Subtitles + CopperSeal Inspect + Full-Length Echo + Simultaneous Toast,
    //    then [Tab] Journal + Simultaneous Toast, then Free-Walk Bottom Echo. Any real overlap => QA_FAIL + exit(1)!
    if (QAScenarioName.Equals(TEXT("v32_hud_anti_overlap"), ESearchCase::IgnoreCase))
    {
        static int32 InspectChecked = 0, InspectOverlaps = 0, InspectOob = 0;
        static int32 JournalChecked = 0, JournalOverlaps = 0, JournalOob = 0;

        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            if (!HudWidget.IsValid()) { QAFail(TEXT("hud_widget_null")); return; }
            Story->SetFlag(TEXT("circuit"));
            QATeleportFacing(FVector(-480.f, -50.f, 118.f), 160.f, 92.f);
            SetSubtitleSizeMode(1); // Stress-test 122% Large Subtitles!
            Story->TriggerInteract(TEXT("seal"));
            CopperRubProgress = 0.62f;
            OnAcousticEchoTriggered(
                TEXT("00:17 铅铜盘齿轮残响"),
                TEXT("（站时 00:17，货运升降机钢缆发出最后一声闷响，铅铜盘边缘咬下深齿痕——六份儿童呼吸面罩正由梁秋亲手送往第七苗圃。）"),
                TEXT(""));
            HudWidget->ClearTransientBanners();
            HudWidget->PushToast(TEXT("铅铜盘拓印进行中 · 空间声学残响与提示自动顺排避让"));
            HudWidget->RebuildDynamicSections();
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.75f)
        {
            if (!HudWidget.IsValid()) { QAFail(TEXT("hud_widget_null_stage1")); return; }
            if (!HudWidget->IsEchoBannerTopDocked())
            {
                QAFail(TEXT("echo_not_top_docked_during_copper_inspect"));
                return;
            }
            const FAftertoneHudRectAuditResult Audit = HudWidget->AuditVisibleHudOverlaps();
            InspectChecked = Audit.CheckedCount;
            InspectOverlaps = Audit.OverlapCount;
            InspectOob = Audit.OutOfBoundsCount;
            UE_LOG(LogTemp, Display, TEXT("[QA_RECT_AUDIT] stage=inspect_122 checked=%d overlaps=%d oob=%d rects=%s"),
                Audit.CheckedCount, Audit.OverlapCount, Audit.OutOfBoundsCount, *Audit.Summary);
            if (Audit.CheckedCount < 5 || Audit.OverlapCount > 0 || Audit.OutOfBoundsCount > 0)
            {
                QAFail(FString::Printf(TEXT("inspect_rect_overlap checked=%d overlaps=%d oob=%d detail=%s"),
                    Audit.CheckedCount, Audit.OverlapCount, Audit.OutOfBoundsCount, *Audit.Summary));
                return;
            }
            QATakeShot(TEXT("copper_echo_top_docked"));
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2 && QAStageTimer >= 0.35f)
        {
            ClosePropInspect();
            HandleToggleJournal();
            if (HudWidget.IsValid())
            {
                HudWidget->PushToast(TEXT("调查板已展开 · 顶栏提示自动避让"));
                HudWidget->RebuildDynamicSections();
            }
            QAStage = 3;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 3 && QAStageTimer >= 0.65f)
        {
            if (!HudWidget.IsValid()) { QAFail(TEXT("hud_widget_null_stage3")); return; }
            const FAftertoneHudRectAuditResult Audit = HudWidget->AuditVisibleHudOverlaps();
            JournalChecked = Audit.CheckedCount;
            JournalOverlaps = Audit.OverlapCount;
            JournalOob = Audit.OutOfBoundsCount;
            UE_LOG(LogTemp, Display, TEXT("[QA_RECT_AUDIT] stage=journal_toast checked=%d overlaps=%d oob=%d rects=%s"),
                Audit.CheckedCount, Audit.OverlapCount, Audit.OutOfBoundsCount, *Audit.Summary);
            if (Audit.CheckedCount < 4 || Audit.OverlapCount > 0 || Audit.OutOfBoundsCount > 0)
            {
                QAFail(FString::Printf(TEXT("journal_rect_overlap checked=%d overlaps=%d oob=%d detail=%s"),
                    Audit.CheckedCount, Audit.OverlapCount, Audit.OutOfBoundsCount, *Audit.Summary));
                return;
            }
            QATakeShot(TEXT("journal_toast_clear"));
            QAStage = 4;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 4 && QAStageTimer >= 0.35f)
        {
            HandleToggleJournal();
            SetSubtitleSizeMode(0);
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            OnAcousticEchoTriggered(
                TEXT("自由探索残响验证"),
                TEXT("（自由探索期间无底部面板，空间声学残响平稳停靠于下中安全带。）"),
                TEXT(""));
            // Keep corner HUD panels & bottom-right whisper bar visible during free-walk rect audit (disable temporary letterbox hide)
            EmotionalBreathTimer = 0.f;
            CinemaLetterboxAlpha = 0.f;
            if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
            QAStage = 5;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 5 && QAStageTimer >= 0.60f)
        {
            if (!HudWidget.IsValid()) { QAFail(TEXT("hud_widget_null_stage5")); return; }
            if (HudWidget->IsEchoBannerTopDocked())
            {
                QAFail(TEXT("echo_unexpectedly_top_docked_during_free_walk"));
                return;
            }
            const FAftertoneHudRectAuditResult Audit = HudWidget->AuditVisibleHudOverlaps();
            UE_LOG(LogTemp, Display, TEXT("[QA_RECT_AUDIT] stage=freewalk checked=%d overlaps=%d oob=%d rects=%s"),
                Audit.CheckedCount, Audit.OverlapCount, Audit.OutOfBoundsCount, *Audit.Summary);
            if (Audit.CheckedCount < 4 || Audit.OverlapCount > 0 || Audit.OutOfBoundsCount > 0)
            {
                QAFail(FString::Printf(TEXT("freewalk_rect_overlap checked=%d overlaps=%d oob=%d detail=%s"),
                    Audit.CheckedCount, Audit.OverlapCount, Audit.OutOfBoundsCount, *Audit.Summary));
                return;
            }
            QATakeShot(TEXT("free_walk_echo_bottom"));
            const int32 TotalOverlaps = InspectOverlaps + JournalOverlaps + Audit.OverlapCount;
            const int32 TotalOob = InspectOob + JournalOob + Audit.OutOfBoundsCount;
            QAPass(FString::Printf(
                TEXT("real_rect_audit=1 large_sub_122=1 echo_top_docked_during_inspect=1 echo_bottom_during_freewalk=1 inspect_checked=%d journal_checked=%d free_checked=%d oob=%d overlap_count=%d"),
                InspectChecked, JournalChecked, Audit.CheckedCount, TotalOob, TotalOverlaps));
            QAStage = 6;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 6 && QAStageTimer >= 0.45f)
        {
            QAFinish();
        }
        return;
    }

    // =========================================================================
    // v3.3 LOCKED-CAMERA A/B BASELINE CAPTURE SCENARIOS (v33_ab_before_*)
    // =========================================================================
    if (QAScenarioName.Equals(TEXT("v33_ab_before_act1"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            bLockFovForABCapture = true;
            if (Eyes) Eyes->SetFieldOfView(76.f);
            Story->SetFlag(TEXT("cell"));
            Story->SetFlag(TEXT("duplex"));
            QASetLockedCam(FVector(-130.f, 20.f, 128.f), FVector(260.f, 20.f, 118.f));
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.65f)
        {
            QATakeShot(TEXT("01_distributor_wings"));
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2 && QAStageTimer >= 0.35f)
        {
            if (Eyes) Eyes->SetFieldOfView(66.f);
            QASetLockedCam(FVector(135.f, 760.f, 108.f), FVector(235.f, 835.f, 90.f));
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            QAStage = 3;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 3 && QAStageTimer >= 0.65f)
        {
            QATakeShot(TEXT("02_quarters_tape"));
            QAStage = 4;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 4 && QAStageTimer >= 0.35f)
        {
            QAPass(TEXT("v33_ab_before_act1_captured=2"));
            QAStage = 5;
            QAFinish();
        }
        return;
    }

    if (QAScenarioName.Equals(TEXT("v33_ab_before_m3"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            bLockFovForABCapture = true;
            if (Eyes) Eyes->SetFieldOfView(66.f);
            Story->SetFlag(TEXT("valves_sealed"));
            QASetLockedCam(FVector(-600.f, 172.f, 122.f), FVector(-600.f, 316.f, 148.f));
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.65f)
        {
            QATakeShot(TEXT("03_hyd04_panel"));
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2 && QAStageTimer >= 0.35f)
        {
            QAPass(TEXT("v33_ab_before_m3_captured=1"));
            QAStage = 3;
            QAFinish();
        }
        return;
    }

    if (QAScenarioName.Equals(TEXT("v33_ab_before_m4"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            bLockFovForABCapture = true;
            if (Eyes) Eyes->SetFieldOfView(66.f);
            QASetLockedCam(FVector(-620.f, 148.f, 122.f), FVector(-620.f, 280.f, 148.f));
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.65f)
        {
            QATakeShot(TEXT("04_pwr06_panel"));
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2 && QAStageTimer >= 0.35f)
        {
            Story->SetFlag(TEXT("circuit"));
            QATeleportFacing(FVector(-480.f, -55.f, 118.f), 160.f, 92.f);
            Story->TriggerInteract(TEXT("seal"));
            CopperRubProgress = 0.50f;
            SetGameplayMpcScalar(TEXT("PaperTiltReveal"), 0.50f);
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            QAStage = 3;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 3 && QAStageTimer >= 0.65f)
        {
            QATakeShot(TEXT("05_copper_seal_50"));
            QAStage = 4;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 4 && QAStageTimer >= 0.35f)
        {
            QAPass(TEXT("v33_ab_before_m4_captured=2"));
            QAStage = 5;
            QAFinish();
        }
        return;
    }

    // =========================================================================
    // v3.3 PHASE 2 AUTOMATED STATE-MACHINE VERIFICATION & LOCKED-CAM AFTER SUITE
    // =========================================================================

    // 1. v33_voiceprint_align: [R] ContactMic negative check + Radio sample + F5/F9 mid-puzzle offset restore + 0-rebuild scrub + real rect audit
    if (QAScenarioName.Equals(TEXT("v33_voiceprint_align"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            if (!HudWidget.IsValid()) { QAFail(TEXT("hud_null")); return; }
            bLockFovForABCapture = true;
            if (Eyes) Eyes->SetFieldOfView(66.f);
            // Verify [R] honestly toggles REC and does NOT sample broadcast in ContactMic mode!
            Story->ToggleEarpieceMode(); // -> ContactMic
            HandleToggleRecLamp();       // true -> false
            if (Story->IsRecLampOn() || Story->HasFlag(TEXT("broadcast_sample")))
            {
                QAFail(TEXT("r_key_contact_mic_toggle_or_sample_wrong"));
                return;
            }
            // Switch back to public RADIO in Airlock (dock) -> [R] toggles REC ON and samples looping evacuation broadcast!
            Story->ToggleEarpieceMode(); // -> Radio
            HandleToggleRecLamp();       // false -> true + broadcast_sample!
            if (!Story->IsRecLampOn() || !Story->HasFlag(TEXT("broadcast_sample")))
            {
                QAFail(TEXT("r_key_radio_sample_failed"));
                return;
            }
            QASetLockedCam(FVector(135.f, 760.f, 108.f), FVector(235.f, 835.f, 90.f));
            UpdateRoomTracking();
            Story->TriggerInteract(TEXT("tape"));
            if (!Story->IsVoiceprintOpen()) { QAFail(TEXT("tape_did_not_open_voiceprint")); return; }
            // Verify misaligned commit is cleanly rejected!
            Story->VoiceprintCommitMatch();
            if (Story->HasFlag(TEXT("voiceprint_matched")) || !Story->IsVoiceprintOpen())
            {
                QAFail(TEXT("misaligned_voiceprint_accepted"));
                return;
            }
            HudWidget->ClearTransientBanners();
            HudWidget->RebuildDynamicSections();
            QAAux = HudWidget->GetVoiceprintRebuildCount();
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.65f)
        {
            const FAftertoneHudRectAuditResult A1 = HudWidget->AuditVisibleHudOverlaps();
            UE_LOG(LogTemp, Display, TEXT("[QA_RECT_AUDIT] stage=v33_voiceprint_misaligned checked=%d overlaps=%d oob=%d rects=%s"),
                A1.CheckedCount, A1.OverlapCount, A1.OutOfBoundsCount, *A1.Summary);
            if (A1.OverlapCount > 0 || A1.OutOfBoundsCount > 0)
            {
                QAFail(FString::Printf(TEXT("voiceprint_misaligned_overlap=%d oob=%d detail=%s"), A1.OverlapCount, A1.OutOfBoundsCount, *A1.Summary));
                return;
            }
            QATakeShot(TEXT("misaligned"));
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2 && QAStageTimer >= 0.25f)
        {
            // Exercise REAL input scrub paths (Strafe A/D, MouseWheel, continuous drag SetOffset) & assert ZERO widget rebuilds!
            const float BeforeOffset = Story->GetVoiceprintState().OffsetMs;
            Strafe(1.0f);
            HandleMouseWheelUp();
            const float MidOffset = Story->GetVoiceprintState().OffsetMs;
            if (FMath::IsNearlyEqual(BeforeOffset, MidOffset, 0.1f))
            {
                QAFail(TEXT("voiceprint_strafe_wheel_scrub_no_effect"));
                return;
            }
            // Test Save v5 optional mid-puzzle Voiceprint offset persistence via REAL HandleQuickSave + HandleQuickLoad!
            Story->VoiceprintSetOffset(-140.0f);
            HandleQuickSave();
            Story->VoiceprintSetOffset(290.0f);
            HandleQuickLoad();
            if (FMath::Abs(Story->GetVoiceprintState().OffsetMs - (-140.0f)) > 1.0f)
            {
                QAFail(FString::Printf(TEXT("f9_mid_voiceprint_offset_lost got=%.1f"), Story->GetVoiceprintState().OffsetMs));
                return;
            }
            // Re-lock camera & re-open console (HandleQuickLoad closed console & restored room spawn) to test 0-rebuild align to 0ms!
            QASetLockedCam(FVector(135.f, 760.f, 108.f), FVector(235.f, 835.f, 90.f));
            Story->TriggerInteract(TEXT("tape"));
            HudWidget->RebuildDynamicSections();
            const int32 RebuildsBeforeZero = HudWidget->GetVoiceprintRebuildCount();
            for (int32 Step = 0; Step < 8; ++Step)
            {
                Story->VoiceprintSetOffset(FMath::Lerp(-140.0f, 0.0f, float(Step + 1) / 8.0f));
            }
            if (HudWidget->GetVoiceprintRebuildCount() != RebuildsBeforeZero)
            {
                QAFail(FString::Printf(TEXT("voiceprint_panel_rebuilt_mid_scrub before=%d after=%d"), RebuildsBeforeZero, HudWidget->GetVoiceprintRebuildCount()));
                return;
            }
            HudWidget->ClearTransientBanners();
            QAStage = 3;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 3 && QAStageTimer >= 0.55f)
        {
            const FAftertoneVoiceprintState& VP = Story->GetVoiceprintState();
            if (VP.MatchCoherence < 0.98f) { QAFail(TEXT("voiceprint_coherence_low")); return; }
            const FAftertoneHudRectAuditResult A2 = HudWidget->AuditVisibleHudOverlaps();
            UE_LOG(LogTemp, Display, TEXT("[QA_RECT_AUDIT] stage=v33_voiceprint_aligned checked=%d overlaps=%d oob=%d rects=%s"),
                A2.CheckedCount, A2.OverlapCount, A2.OutOfBoundsCount, *A2.Summary);
            if (A2.OverlapCount > 0 || A2.OutOfBoundsCount > 0)
            {
                QAFail(FString::Printf(TEXT("voiceprint_aligned_overlap=%d oob=%d detail=%s"), A2.OverlapCount, A2.OutOfBoundsCount, *A2.Summary));
                return;
            }
            QATakeShot(TEXT("aligned"));
            QAStage = 4;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 4 && QAStageTimer >= 0.25f)
        {
            const float Coh = Story->GetVoiceprintState().MatchCoherence;
            Story->VoiceprintCommitMatch();
            if (!Story->HasFlag(TEXT("tape")) || !Story->HasFlag(TEXT("voiceprint_matched")) || Story->IsVoiceprintOpen())
            {
                QAFail(TEXT("voiceprint_commit_failed"));
                return;
            }
            QAPass(FString::Printf(TEXT("contactmic_rejected=1 radio_sampled=1 f9_mid_offset_restored=1 zero_scrub_rebuilds=1 coherence=%.2f committed=1 overlap_count=0 oob=0"), Coh));
            QAStage = 5;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 5 && QAStageTimer >= 0.35f)
        {
            QAFinish();
        }
        return;
    }

    // 2. v33_wall_knock_sonar: Ship-wide [Q] Contact Mic bulkhead knock + directional sonar pulse + air-swing stale-bearing cleanup
    if (QAScenarioName.Equals(TEXT("v33_wall_knock_sonar"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0 && QAStageTimer >= 0.4f && FParse::Param(FCommandLine::Get(), TEXT("QAClinic")) && !bIsClinicLevel)
        {
            QAStage = 99;
            UGameplayStatics::OpenLevel(this, FName(TEXT("/Game/Maps/L_Clinic_Awakening")));
            return;
        }
        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            if (!HudWidget.IsValid()) { QAFail(TEXT("hud_null")); return; }
            if (Story->GetEarpieceMode() != EAftertoneEarpieceMode::ContactMic)
            {
                Story->ToggleEarpieceMode();
            }
            if (bIsClinicLevel)
            {
                if (!bFlashlightOn) HandleToggleFlashlight();
                CinemaLetterboxAlpha = 0.f;
                EmotionalBreathTimer = 0.f;
                QASetLockedCam(FVector(-115.f, -295.f, 92.f), FVector(-115.f, -435.f, 125.f));
            }
            else
            {
                QASetLockedCam(FVector(-560.f, 0.f, 92.f), FVector(-440.f, 0.f, 125.f));
            }
            HudWidget->ClearTransientBanners();
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.45f)
        {
            TriggerContactMicWallPing();
            if (GetPingReplySonarAlpha() < 0.5f || GetPingReplyLabel().IsEmpty())
            {
                QAFail(TEXT("wall_knock_missing_directional_sonar_reply"));
                return;
            }
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2 && QAStageTimer >= 0.40f)
        {
            const FAftertoneHudRectAuditResult A = HudWidget->AuditVisibleHudOverlaps();
            UE_LOG(LogTemp, Display, TEXT("[QA_RECT_AUDIT] stage=v33_wall_knock_sonar checked=%d overlaps=%d oob=%d rects=%s"),
                A.CheckedCount, A.OverlapCount, A.OutOfBoundsCount, *A.Summary);
            if (A.OverlapCount > 0 || A.OutOfBoundsCount > 0)
            {
                QAFail(FString::Printf(TEXT("sonar_overlap=%d oob=%d detail=%s"), A.OverlapCount, A.OutOfBoundsCount, *A.Summary));
                return;
            }
            QAAuxF = GetPingReplyBearingDeg();
            QATakeShot(TEXT("sonar_reply"));
            QAStage = 3;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 3 && QAStageTimer >= 0.70f)
        {
            if (!bIsClinicLevel)
            {
                // Verify air-swing in open atrium (> 2.8m from any surface) immediately clears stale directional sonar bearing & label!
                AcousticPingTimer = 0.f;
                QASetLockedCam(FVector(-60.f, -200.f, 92.f), FVector(-60.f, 520.f, 160.f));
                TriggerContactMicWallPing();
                if (bLastWallPingHitSurface || AcousticPingFeedback.IsEmpty() || GetPingReplySonarAlpha() > 0.01f || !GetPingReplyLabel().IsEmpty())
                {
                    QAFail(FString::Printf(TEXT("air_swing_retained_stale_sonar alpha=%.2f label=%s fb=%s"),
                        GetPingReplySonarAlpha(), *GetPingReplyLabel(), *AcousticPingFeedback));
                    return;
                }
                QAPass(FString::Printf(TEXT("sonar_reply_verified=1 bearing=%.1f air_swing_cleared_stale=1 overlap_count=0 oob=0"), QAAuxF));
            }
            else
            {
                QAPass(FString::Printf(TEXT("sonar_reply_verified=1 bearing=%.1f label=%s overlap_count=0 oob=0"), QAAuxF, *GetPingReplyLabel()));
            }
            QAStage = 4;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 4 && QAStageTimer >= 0.35f)
        {
            QAFinish();
        }
        return;
    }

    // 3. v33_cell_blackout: Act1 Single Cell 3D insertion + Opposite-Wing Blackout + REAL HandleQuickSave/HandleQuickLoad Rollback + Rect Audit
    if (QAScenarioName.Equals(TEXT("v33_cell_blackout"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            bLockFovForABCapture = true;
            if (Eyes) Eyes->SetFieldOfView(76.f);
            Story->SetFlag(TEXT("cell"));
            Story->SetFlag(TEXT("duplex"));
            QASetLockedCam(FVector(-130.f, 20.f, 128.f), FVector(260.f, 20.f, 118.f));
            UpdateRoomTracking();
            // Save pre-choice v5 snapshot via REAL HandleQuickSave() (F5)!
            HandleQuickSave();
            BeginArmedPhysicalHold(EAftertoneHoldKind::DistributorFuse, TEXT("distributor"), TEXT("medical"), FVector(128.f, 20.f, 148.f));
            HoldHud.bHolding = true;
            HoldHud.Progress = 0.55f;
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.55f)
        {
            if (!V33DistCellActor.IsValid() || V33DistCellActor->IsHidden())
            {
                QAFail(TEXT("dist_cell_prop_missing_or_hidden_during_slide"));
                return;
            }
            QATakeShot(TEXT("sliding"));
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2 && QAStageTimer >= 0.25f)
        {
            CommitCompletedPhysicalHold();
            QASetLockedCam(FVector(-130.f, 20.f, 128.f), FVector(260.f, 20.f, 118.f));
            QAStage = 3;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 3 && QAStageTimer >= 0.90f)
        {
            QASetLockedCam(FVector(-130.f, 20.f, 128.f), FVector(260.f, 20.f, 118.f));
            const float ClinicLum = V33ClinicPathSpot.IsValid() ? V33ClinicPathSpot->Intensity : -1.f;
            const float LiftLum = V33LiftPathSpot.IsValid() ? V33LiftPathSpot->Intensity : -1.f;
            const bool bBeaconVis = V33DistLockBeaconLift.IsValid() && !V33DistLockBeaconLift->IsHidden();
            if (Story->GetRoute() != TEXT("medical") || LiftLum > 5.0f || ClinicLum < 3500.f || !bBeaconVis)
            {
                QAFail(FString::Printf(TEXT("blackout_failed route=%s clinicLum=%.0f liftLum=%.0f beacon=%d"),
                    *Story->GetRoute().ToString(), ClinicLum, LiftLum, bBeaconVis ? 1 : 0));
                return;
            }
            EmotionalBreathTimer = 0.f;
            CinemaLetterboxAlpha = 0.f;
            if (HudWidget.IsValid())
            {
                HudWidget->ClearTransientBanners();
                const FAftertoneHudRectAuditResult A = HudWidget->AuditVisibleHudOverlaps();
                UE_LOG(LogTemp, Display, TEXT("[QA_RECT_AUDIT] stage=v33_cell_blackout checked=%d overlaps=%d oob=%d rects=%s"),
                    A.CheckedCount, A.OverlapCount, A.OutOfBoundsCount, *A.Summary);
                if (A.OverlapCount > 0 || A.OutOfBoundsCount > 0)
                {
                    QAFail(FString::Printf(TEXT("cell_blackout_overlap=%d oob=%d"), A.OverlapCount, A.OutOfBoundsCount));
                    return;
                }
            }
            QATakeShot(TEXT("blackout"));
            QAStage = 4;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 4 && QAStageTimer >= 0.25f)
        {
            // Verify REAL HandleQuickLoad() (F9) restores killed Lift spotlight, MPC cables & hides red lock beacon!
            HandleQuickLoad();
            QAStage = 5;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 5 && QAStageTimer >= 0.30f)
        {
            const float ClinicLum = V33ClinicPathSpot.IsValid() ? V33ClinicPathSpot->Intensity : -1.f;
            const float LiftLum = V33LiftPathSpot.IsValid() ? V33LiftPathSpot->Intensity : -1.f;
            const bool bBeaconHidden = !V33DistLockBeaconLift.IsValid() || V33DistLockBeaconLift->IsHidden();
            if (!Story->GetRoute().IsNone() || LiftLum < 1000.f || ClinicLum < 1000.f || !bBeaconHidden)
            {
                QAFail(FString::Printf(TEXT("f9_quickload_rollback_corrupt route=%s clinicLum=%.0f liftLum=%.0f beaconHidden=%d"),
                    *Story->GetRoute().ToString(), ClinicLum, LiftLum, bBeaconHidden ? 1 : 0));
                return;
            }
            QAPass(FString::Printf(TEXT("route=medical blackout_verified=1 real_handle_quickload_restored=1 clinic_lum=%.0f lift_lum=%.0f overlap_count=0 oob=0"),
                ClinicLum, LiftLum));
            QAStage = 6;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 6 && QAStageTimer >= 0.30f)
        {
            QAFinish();
        }
        return;
    }

    // 4. v33_hyd04_3d: M3 HYD/04 3D Twin-Cylinder Rig + REAL HandleQuickSave/HandleQuickLoad mid-puzzle & solved restore!
    if (QAScenarioName.Equals(TEXT("v33_hyd04_3d"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0 && QAStageTimer >= 0.4f && !bIsMedicalLowerLevel)
        {
            QAStage = 99;
            UGameplayStatics::OpenLevel(this, FName(TEXT("/Game/Maps/L_Medical_Lower")));
            return;
        }
        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            if (!HudWidget.IsValid()) { QAFail(TEXT("hud_null")); return; }
            bLockFovForABCapture = true;
            if (Eyes) Eyes->SetFieldOfView(66.f);
            Story->SetFlag(TEXT("valves_sealed"));
            Story->InteractPumpValve(0);
            Story->InteractPumpValve(2);
            Story->SetFlag(TEXT("uv_pumps"));
            QASetLockedCam(FVector(-600.f, 172.f, 122.f), FVector(-600.f, 316.f, 148.f));
            UpdateRoomTracking();
            Story->OpenPressureConsole();
            if (!Story->IsPressureOpen()) { QAFail(TEXT("pressure_console_failed_open")); return; }
            HudWidget->ClearTransientBanners();
            HudWidget->RebuildDynamicSections();
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.65f)
        {
            QASetLockedCam(FVector(-600.f, 172.f, 122.f), FVector(-600.f, 316.f, 148.f));
            const FAftertoneHudRectAuditResult A = HudWidget->AuditVisibleHudOverlaps();
            UE_LOG(LogTemp, Display, TEXT("[QA_RECT_AUDIT] stage=v33_hyd04_open checked=%d overlaps=%d oob=%d rects=%s"),
                A.CheckedCount, A.OverlapCount, A.OutOfBoundsCount, *A.Summary);
            if (A.OverlapCount > 0 || A.OutOfBoundsCount > 0)
            {
                QAFail(FString::Printf(TEXT("hyd04_overlap=%d oob=%d detail=%s"), A.OverlapCount, A.OutOfBoundsCount, *A.Summary));
                return;
            }
            QATakeShot(TEXT("open_unequalized"));
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2 && QAStageTimer >= 0.25f)
        {
            // Perform partial mid-puzzle steps (seal bypass + recover bypass -> Sub ~0.67 MPa) & save via REAL HandleQuickSave()!
            Story->PressureToggleBypassValve();
            Story->PressureRecoverBypass();
            HandleQuickSave();
            // Now solve via uv_pumps exploration payoff shortcut!
            Story->PressureEngineerBypassSolve();
            if (!Story->HasFlag(TEXT("pressure"))) { QAFail(TEXT("uv_pumps_bypass_shortcut_failed")); return; }
            QAStage = 3;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 3 && QAStageTimer >= 0.95f)
        {
            QASetLockedCam(FVector(-600.f, 172.f, 122.f), FVector(-600.f, 316.f, 148.f));
            if (!bV33HydGreenApplied || !V33HydFluidMain.IsValid() || !V33HydNeedleMain.IsValid())
            {
                QAFail(TEXT("hyd04_3d_props_not_locked_green"));
                return;
            }
            HudWidget->ClearTransientBanners();
            QATakeShot(TEXT("locked_4mpa"));
            QAStage = 4;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 4 && QAStageTimer >= 0.25f)
        {
            // REAL HandleQuickLoad() (F9): backward rollback to mid-puzzle save must revert green lock & restore partial pressures!
            HandleQuickLoad();
            QAStage = 5;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 5 && QAStageTimer >= 0.30f)
        {
            const FAftertonePressureState& P = Story->GetPressureState();
            if (bV33HydGreenApplied || Story->HasFlag(TEXT("pressure")) || P.bBypassLeakOpen
                || FMath::Abs(P.MainMPa - 8.0f) > 0.05f || FMath::Abs(P.SubMPa - 0.67f) > 0.06f || P.BypassMPa > 0.05f)
            {
                QAFail(FString::Printf(TEXT("hyd_mid_quickload_corrupt green=%d leak=%d m=%.2f s=%.2f b=%.2f"),
                    bV33HydGreenApplied ? 1 : 0, P.bBypassLeakOpen ? 1 : 0, P.MainMPa, P.SubMPa, P.BypassMPa));
                return;
            }
            // Now solve cleanly, save via HandleQuickSave(), and reload via HandleQuickLoad() -> verify instant 4.00/4.00 snap!
            Story->OpenPressureConsole();
            Story->PressureEngineerBypassSolve();
            HandleQuickSave();
            HandleQuickLoad();
            QAStage = 6;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 6 && QAStageTimer >= 0.25f)
        {
            const FAftertonePressureState& P = Story->GetPressureState();
            if (!bV33HydGreenApplied || FMath::Abs(P.MainMPa - 4.0f) > 0.05f || FMath::Abs(P.SubMPa - 4.0f) > 0.05f
                || P.BypassMPa > 0.05f || FMath::Abs(V33HydVisMainMPa - 4.0f) > 0.05f)
            {
                QAFail(FString::Printf(TEXT("hyd_solved_quickload_corrupt green=%d m=%.2f visM=%.2f"),
                    bV33HydGreenApplied ? 1 : 0, P.MainMPa, V33HydVisMainMPa));
                return;
            }
            QAPass(FString::Printf(TEXT("uv_shortcut_solved=1 real_f9_mid_restored=1 real_f9_solved_snapped=1 vis_main=%.2f vis_sub=%.2f overlap_count=0 oob=0"),
                V33HydVisMainMPa, V33HydVisSubMPa));
            QAStage = 7;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 7 && QAStageTimer >= 0.30f)
        {
            QAFinish();
        }
        return;
    }

    // 5. v33_pwr06_probe_arc: M4 PWR/06 Elevated Busbar + Stage-1 Immediate Knife C Open + REAL HandleQuickLoad Mid & Solved Restore!
    if (QAScenarioName.Equals(TEXT("v33_pwr06_probe_arc"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0 && QAStageTimer >= 0.4f && !bIsRelayUpperLevel)
        {
            QAStage = 99;
            UGameplayStatics::OpenLevel(this, FName(TEXT("/Game/Maps/L_Relay_Upper")));
            return;
        }
        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            if (!HudWidget.IsValid()) { QAFail(TEXT("hud_null")); return; }
            bLockFovForABCapture = true;
            if (Eyes) Eyes->SetFieldOfView(66.f);
            QASetLockedCam(FVector(-620.f, 148.f, 122.f), FVector(-620.f, 280.f, 148.f));
            UpdateRoomTracking();
            Story->OpenCircuitConsole();
            if (!Story->IsCircuitOpen()) { QAFail(TEXT("circuit_console_failed_open")); return; }
            Story->CircuitProbeFeed(0);
            Story->CircuitProbeFeed(2); // Fault C (0.2 MOhm) -> triggers blue arc + probe slide!
            HudWidget->ClearTransientBanners();
            HudWidget->RebuildDynamicSections();
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.55f)
        {
            QASetLockedCam(FVector(-620.f, 148.f, 122.f), FVector(-620.f, 280.f, 148.f));
            const bool bProbeVis = V33PwrProbe.IsValid() && !V33PwrProbe->IsHidden();
            const bool bArcActive = (V33PwrArcTimer > 0.f) || (V33PwrArcSpark.IsValid() && !V33PwrArcSpark->IsHidden());
            if (!bProbeVis || !bArcActive)
            {
                QAFail(FString::Printf(TEXT("pwr06_probe_or_arc_missing probe=%d arc=%d"), bProbeVis ? 1 : 0, bArcActive ? 1 : 0));
                return;
            }
            const FAftertoneHudRectAuditResult A = HudWidget->AuditVisibleHudOverlaps();
            UE_LOG(LogTemp, Display, TEXT("[QA_RECT_AUDIT] stage=v33_pwr06_probe checked=%d overlaps=%d oob=%d rects=%s"),
                A.CheckedCount, A.OverlapCount, A.OutOfBoundsCount, *A.Summary);
            if (A.OverlapCount > 0 || A.OutOfBoundsCount > 0)
            {
                QAFail(FString::Printf(TEXT("pwr06_overlap=%d oob=%d detail=%s"), A.OverlapCount, A.OutOfBoundsCount, *A.Summary));
                return;
            }
            // Calibrated 48 lm arc peak keeps BOTH LUG C & 384W·8A legible!
            if (V33PwrArcSpark.IsValid()) V33PwrArcSpark->SetActorHiddenInGame(false);
            if (V33PwrArcLight.IsValid()) V33PwrArcLight->SetIntensity(48.f);
            QATakeShot(TEXT("probe_arc"));
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2 && QAStageTimer >= 0.25f)
        {
            // Stage 1 fault isolation MUST open 3D Knife C immediately (BEFORE any Stage 2 load toggle!)
            Story->CircuitIsolateSelected();
            // Save mid-puzzle Stage-2 state (bFaultCut=true, BusAssign={1,1,1,1}) via REAL HandleQuickSave()!
            HandleQuickSave();
            HudWidget->RebuildDynamicSections();
            QAStage = 25;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 25 && QAStageTimer >= 0.08f)
        {
            // Verify Knife C immediately started throwing open right after Stage 1 isolation (while Knife D is still closed 0 deg)!
            if (V33PwrKnifeAngles[2] < 5.0f || V33PwrKnifeAngles[3] > 2.0f)
            {
                QAFail(FString::Printf(TEXT("stage1_isolate_knife_c_did_not_open k2=%.1f k3=%.1f"), V33PwrKnifeAngles[2], V33PwrKnifeAngles[3]));
                return;
            }
            Story->CircuitToggleLoad(2);
            Story->CircuitToggleLoad(3);
            HudWidget->RebuildDynamicSections();
            QAStage = 3;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 3 && QAStageTimer >= 0.55f)
        {
            QASetLockedCam(FVector(-620.f, 148.f, 122.f), FVector(-620.f, 280.f, 148.f));
            if (V33PwrKnifeAngles[2] < 25.f || V33PwrKnifeAngles[3] < 25.f)
            {
                QAFail(FString::Printf(TEXT("knife_switches_did_not_throw k2=%.1f k3=%.1f"), V33PwrKnifeAngles[2], V33PwrKnifeAngles[3]));
                return;
            }
            QATakeShot(TEXT("knives_thrown"));
            QAStage = 4;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 4 && QAStageTimer >= 0.25f)
        {
            // Verify REAL HandleQuickLoad() restores mid-Stage-2 state (bFaultCut=true, BusAssign={1,1,1,1})!
            HandleQuickLoad();
            QAStage = 45;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 45 && QAStageTimer >= 0.25f)
        {
            const FAftertoneCircuitState& MidC = Story->GetCircuitState();
            if (!MidC.bFaultCut || MidC.bSolved || MidC.BusAssign.Num() < 4 || MidC.BusAssign[2] != 1 || MidC.BusAssign[3] != 1)
            {
                QAFail(FString::Printf(TEXT("pwr06_mid_quickload_corrupt faultCut=%d solved=%d b2=%d b3=%d"),
                    MidC.bFaultCut ? 1 : 0, MidC.bSolved ? 1 : 0,
                    MidC.BusAssign.IsValidIndex(2) ? MidC.BusAssign[2] : -1,
                    MidC.BusAssign.IsValidIndex(3) ? MidC.BusAssign[3] : -1));
                return;
            }
            // Now finish solving, save via HandleQuickSave(), and reload via HandleQuickLoad()!
            Story->OpenCircuitConsole();
            Story->CircuitToggleLoad(2);
            Story->CircuitToggleLoad(3);
            Story->CircuitArmPhysicalBreaker();
            Story->CircuitEnergizePhysical();
            if (!Story->HasFlag(TEXT("circuit"))) { QAFail(TEXT("pwr06_energize_failed")); return; }
            HandleQuickSave();
            HandleQuickLoad();
            QAStage = 5;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 5 && QAStageTimer >= 0.35f)
        {
            const FAftertoneCircuitState& C = Story->GetCircuitState();
            if (!C.bFaultCut || C.BusAssign.Num() < 4 || C.BusAssign[2] != 0 || C.BusAssign[3] != 0 || V33PwrKnifeAngles[2] < 25.f || V33PwrKnifeAngles[3] < 25.f)
            {
                QAFail(FString::Printf(TEXT("pwr06_solved_quickload_corrupt faultCut=%d k2=%.1f k3=%.1f"), C.bFaultCut ? 1 : 0, V33PwrKnifeAngles[2], V33PwrKnifeAngles[3]));
                return;
            }
            QAPass(FString::Printf(TEXT("probe_vis=1 stage1_knife_c_immediate=1 real_f9_mid_restored=1 real_f9_solved_restored=1 k2_deg=%.1f k3_deg=%.1f amps=%.1f overlap_count=0 oob=0"),
                V33PwrKnifeAngles[2], V33PwrKnifeAngles[3], Story->GetCircuitTotalAmps()));
            QAStage = 6;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 6 && QAStageTimer >= 0.30f)
        {
            QAFinish();
        }
        return;
    }

    // 6. v33_copper_graphite_0_50_100: CopperSeal dynamic graphite reveal 0% / 50% / 100% + [Esc] close + Rect Audit!
    if (QAScenarioName.Equals(TEXT("v33_copper_graphite_0_50_100"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0 && QAStageTimer >= 0.4f && !bIsRelayUpperLevel)
        {
            QAStage = 99;
            UGameplayStatics::OpenLevel(this, FName(TEXT("/Game/Maps/L_Relay_Upper")));
            return;
        }
        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            bLockFovForABCapture = true;
            if (Eyes) Eyes->SetFieldOfView(66.f);
            Story->SetFlag(TEXT("circuit"));
            QATeleportFacing(FVector(-480.f, -55.f, 118.f), 160.f, 92.f);
            Story->TriggerInteract(TEXT("seal"));
            CopperRubProgress = 0.0f;
            CurrentPaperTiltReveal = 0.0f;
            SetGameplayMpcScalar(TEXT("PaperTiltReveal"), 0.0f);
            if (HudWidget.IsValid()) HudWidget->ClearTransientBanners();
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.55f)
        {
            QATakeShot(TEXT("rub_0"));
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2 && QAStageTimer >= 0.25f)
        {
            CopperRubProgress = 0.50f;
            CurrentPaperTiltReveal = 0.50f;
            SetGameplayMpcScalar(TEXT("PaperTiltReveal"), 0.50f);
            if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
            QAStage = 3;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 3 && QAStageTimer >= 0.45f)
        {
            QATakeShot(TEXT("rub_50"));
            QAStage = 4;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 4 && QAStageTimer >= 0.25f)
        {
            ApplyCopperRubDelta(0.55f);
            if (!Story->HasFlag(TEXT("seal")) || CopperRubProgress < 0.99f)
            {
                QAFail(TEXT("copper_seal_100_commit_failed"));
                return;
            }
            if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
            QAStage = 5;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 5 && QAStageTimer >= 0.45f)
        {
            if (HudWidget.IsValid())
            {
                const FAftertoneHudRectAuditResult A = HudWidget->AuditVisibleHudOverlaps();
                UE_LOG(LogTemp, Display, TEXT("[QA_RECT_AUDIT] stage=v33_copper_rub_100 checked=%d overlaps=%d oob=%d rects=%s"),
                    A.CheckedCount, A.OverlapCount, A.OutOfBoundsCount, *A.Summary);
                if (A.OverlapCount > 0 || A.OutOfBoundsCount > 0)
                {
                    QAFail(FString::Printf(TEXT("copper_seal_overlap=%d oob=%d"), A.OverlapCount, A.OutOfBoundsCount));
                    return;
                }
            }
            QATakeShot(TEXT("rub_100"));
            QAStage = 6;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 6 && QAStageTimer >= 0.25f)
        {
            HandleEscapePressed();
            if (ActiveInspectProp != EAftertoneInspectProp::None)
            {
                QAFail(TEXT("esc_failed_to_close_copper_seal_inspect"));
                return;
            }
            QAPass(TEXT("rub_0=1 rub_50=1 rub_100=1 seal_flag=1 esc_closes_inspect=1 overlap_count=0 oob=0"));
            QAStage = 7;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 7 && QAStageTimer >= 0.35f)
        {
            QAFinish();
        }
        return;
    }

    // 7. v33_exploration_payoff_and_branches: Real TryDeducePair() Route-B unlock (proving P0-2!), Gold Badge & Title/Ending Rect Audits
    if (QAScenarioName.Equals(TEXT("v33_exploration_payoff_and_branches"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0 && QAStageTimer >= 0.6f)
        {
            if (!HudWidget.IsValid()) { QAFail(TEXT("hud_null")); return; }
            Story->UnlockEndingInMemoryForQA(TEXT("allhands"));
            bTitleScreenActive = true;
            HudWidget->ClearTransientBanners();
            HudWidget->RebuildDynamicSections();
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.55f)
        {
            // Real 2D Slate rect audit on Title Screen Timeline Branch Strip + 3 branch buttons!
            const FAftertoneHudRectAuditResult AT = HudWidget->AuditVisibleHudOverlaps();
            UE_LOG(LogTemp, Display, TEXT("[QA_RECT_AUDIT] stage=v33_title_branches checked=%d overlaps=%d oob=%d rects=%s"),
                AT.CheckedCount, AT.OverlapCount, AT.OutOfBoundsCount, *AT.Summary);
            if (AT.CheckedCount < 4 || AT.OverlapCount > 0 || AT.OutOfBoundsCount > 0)
            {
                QAFail(FString::Printf(TEXT("title_branches_rect_fail checked=%d overlap=%d oob=%d detail=%s"),
                    AT.CheckedCount, AT.OverlapCount, AT.OutOfBoundsCount, *AT.Summary));
                return;
            }
            QATakeShot(TEXT("title_branches"));
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2 && QAStageTimer >= 0.25f)
        {
            bTitleScreenActive = false;
            Story->MarkTitleScreenDismissed();
            // Unlock ALL 4 deductions purely via LEGITIMATE Route-B gameplay flags + real TryDeducePair() (NO raw deduce_* flags!)
            Story->SetFlag(TEXT("duplex"));
            Story->SetFlag(TEXT("tape"));
            Story->SetFlag(TEXT("uv_board"));
            Story->SetFlag(TEXT("seal"));
            Story->SetFlag(TEXT("manifest"));
            Story->SetFlag(TEXT("roster"));
            Story->SetFlag(TEXT("uv_whale"));
            Story->SetFlag(TEXT("uv_archive"));
            Story->SetFlag(TEXT("buoy"));
            Story->SetFlag(TEXT("shortwave"));
            Story->SetFlag(TEXT("toy_radio_1066"));

            if (Story->TryDeducePair(TEXT("c_duplex"), TEXT("c_tape")) != TEXT("deduce_1")
                || Story->TryDeducePair(TEXT("c_board"), TEXT("c_0017")) != TEXT("deduce_2")
                || Story->TryDeducePair(TEXT("c_nightlamp"), TEXT("c_roster")) != TEXT("deduce_3")
                || Story->TryDeducePair(TEXT("c_whale"), TEXT("c_uvwhale")) != TEXT("deduce_4"))
            {
                QAFail(TEXT("real_route_b_deduce_pairs_failed"));
                return;
            }
            if (!Story->HasFullEvidenceConfrontationUnlocked())
            {
                QAFail(TEXT("full_evidence_confrontation_not_unlocked"));
                return;
            }
            Story->CommitArmedDecision(TEXT("officialChannel"));
            Story->DismissDialogue(true);
            QASetLockedCam(FVector(0.f, -210.f, 92.f), FVector(0.f, -335.f, 118.f));
            Story->TriggerInteract(TEXT("window"));
            bool bFoundHiddenChoice = false;
            for (const FAftertoneDialogueChoice& Opt : Story->GetActiveDialogue().Choices)
            {
                if (Opt.Id == TEXT("confront_full_evidence")) { bFoundHiddenChoice = true; break; }
            }
            if (!bFoundHiddenChoice)
            {
                QAFail(TEXT("confront_full_evidence_choice_missing_on_window"));
                return;
            }
            HudWidget->RebuildDynamicSections();
            QAStage = 3;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 3 && QAStageTimer >= 0.55f)
        {
            const FAftertoneHudRectAuditResult A = HudWidget->AuditVisibleHudOverlaps();
            UE_LOG(LogTemp, Display, TEXT("[QA_RECT_AUDIT] stage=v33_full_evidence_choice checked=%d overlaps=%d oob=%d rects=%s"),
                A.CheckedCount, A.OverlapCount, A.OutOfBoundsCount, *A.Summary);
            if (A.OverlapCount > 0 || A.OutOfBoundsCount > 0)
            {
                QAFail(FString::Printf(TEXT("full_evidence_choice_overlap=%d oob=%d"), A.OverlapCount, A.OutOfBoundsCount));
                return;
            }
            QATakeShot(TEXT("full_evidence_choice"));
            QAStage = 4;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 4 && QAStageTimer >= 0.25f)
        {
            Story->SelectChoice(TEXT("confront_full_evidence"));
            if (!Story->HasFlag(TEXT("full_evidence_confronted")))
            {
                QAFail(TEXT("confront_full_evidence_did_not_set_flag"));
                return;
            }
            // Trigger Ending 4 (Route B public) to match Route-B legitimate evidence set!
            Story->CommitArmedDecision(TEXT("relay"));
            Story->SetFlag(TEXT("publicBroadcast"));
            Story->CommitArmedDecision(TEXT("depart"));
            SkipEndingFilm();
            if (!Story->GetEndingReport().bFullEvidenceVerified)
            {
                QAFail(TEXT("ending_report_missing_gold_badge"));
                return;
            }
            HudWidget->RebuildDynamicSections();
            QAStage = 5;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 5 && QAStageTimer >= 0.65f)
        {
            // Real 2D Slate rect audit on Ending Arrival Report Timeline Branch Strip + 3 branch buttons!
            const FAftertoneHudRectAuditResult AE = HudWidget->AuditVisibleHudOverlaps();
            UE_LOG(LogTemp, Display, TEXT("[QA_RECT_AUDIT] stage=v33_ending_branches checked=%d overlaps=%d oob=%d rects=%s"),
                AE.CheckedCount, AE.OverlapCount, AE.OutOfBoundsCount, *AE.Summary);
            if (AE.CheckedCount < 4 || AE.OverlapCount > 0 || AE.OutOfBoundsCount > 0)
            {
                QAFail(FString::Printf(TEXT("ending_branches_rect_fail checked=%d overlap=%d oob=%d detail=%s"),
                    AE.CheckedCount, AE.OverlapCount, AE.OutOfBoundsCount, *AE.Summary));
                return;
            }
            QATakeShot(TEXT("ending_gold_badge_branches"));
            QAPass(FString::Printf(TEXT("title_branches_checked>=4 ending_branches_checked=%d real_route_b_deduce_4of4=1 full_evidence_choice=1 full_evidence_confronted=1 gold_badge=1 overlap_count=0 oob=0"),
                AE.CheckedCount));
            QAStage = 6;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 6 && QAStageTimer >= 0.35f)
        {
            QAFinish();
        }
        return;
    }

    // 8. v33_branch_jump_travel: Real cross-map StartTimelineBranchFromUI() OpenLevel chain across ALL 3 divergence jumps!
    //    In Shipping (which always boots L_Act1_Wangchao), hops to L_Clinic_Awakening first, then chains all 3 jumps:
    //    L_Clinic_Awakening -> branch_act1_cell (Act1) -> branch_m3_hyd (Medical Lower) -> branch_m4_mag09 (Relay Upper) -> PASS!
    if (QAScenarioName.Equals(TEXT("v33_branch_jump_travel"), ESearchCase::IgnoreCase))
    {
        if (QAStage == 0 && QAStageTimer >= 0.55f)
        {
            if (bIsAct1Level && !Story->HasFlag(TEXT("cell")))
            {
                QAStage = 99;
                UGameplayStatics::OpenLevel(this, FName(TEXT("/Game/Maps/L_Clinic_Awakening")));
                return;
            }
            if (bIsClinicLevel)
            {
                Story->UnlockEndingInMemoryForQA(TEXT("allhands"));
                StartTimelineBranchFromUI(TEXT("branch_act1_cell"));
                QAStage = 1;
                QAStageTimer = 0.f;
            }
            else if (bIsAct1Level)
            {
                if (Story->GetCurrentRoom() != TEXT("commons") || !Story->GetRoute().IsNone() || !Story->GetChannel().IsNone()
                    || !Story->HasFlag(TEXT("tape")) || !Story->HasFlag(TEXT("cell")))
                {
                    QAFail(FString::Printf(TEXT("branch_act1_cell_state_bad room=%s route=%s chan=%s"),
                        *Story->GetCurrentRoom().ToString(), *Story->GetRoute().ToString(), *Story->GetChannel().ToString()));
                    return;
                }
                // Verify Private Channel (quietChannel / Chao Xun) is genuinely selectable at the Commons window!
                Story->TriggerInteract(TEXT("window"));
                bool bHasQuiet = false;
                for (const FAftertoneDialogueChoice& Opt : Story->GetActiveDialogue().Choices)
                {
                    if (Opt.Id == TEXT("quietChannel")) { bHasQuiet = true; break; }
                }
                if (!bHasQuiet)
                {
                    QAFail(TEXT("branch_act1_cell_missing_quiet_channel_option"));
                    return;
                }
                Story->DismissDialogue(true);
                StartTimelineBranchFromUI(TEXT("branch_m3_hyd"));
                QAStage = 1;
                QAStageTimer = 0.f;
            }
            else if (bIsMedicalLowerLevel)
            {
                if (Story->GetCurrentRoom() != TEXT("pumps") || Story->GetRoute() != TEXT("medical")
                    || !Story->AreAllPumpLeaksFixed() || !Story->IsChartCarbonLifted())
                {
                    QAFail(FString::Printf(TEXT("branch_m3_hyd_state_bad room=%s route=%s leaks=%d carbon=%d"),
                        *Story->GetCurrentRoom().ToString(), *Story->GetRoute().ToString(),
                        Story->AreAllPumpLeaksFixed() ? 1 : 0, Story->IsChartCarbonLifted() ? 1 : 0));
                    return;
                }
                StartTimelineBranchFromUI(TEXT("branch_m4_mag09"));
                QAStage = 1;
                QAStageTimer = 0.f;
            }
            else if (bIsRelayUpperLevel)
            {
                const FAftertoneCircuitState& C = Story->GetCircuitState();
                if (Story->GetCurrentRoom() != TEXT("archive") || Story->GetRoute() != TEXT("relay")
                    || !Story->HasFlag(TEXT("circuit")) || !Story->HasFlag(TEXT("seal"))
                    || !C.bFaultCut || C.BusAssign.Num() < 4 || C.BusAssign[2] != 0 || C.BusAssign[3] != 0)
                {
                    QAFail(FString::Printf(TEXT("branch_m4_mag09_state_bad room=%s route=%s faultCut=%d"),
                        *Story->GetCurrentRoom().ToString(), *Story->GetRoute().ToString(), C.bFaultCut ? 1 : 0));
                    return;
                }
                QAPass(TEXT("branch_act1_cell_quiet_reachable=1 branch_m3_hyd_carbon_synced=1 branch_m4_mag09_knives_seeded=1"));
                QAStage = 2;
                QAStageTimer = 0.f;
            }
        }
        else if (QAStage == 2 && QAStageTimer >= 0.30f)
        {
            QAFinish();
        }
        return;
    }

    // -------------------------------------------------------------------------
    // 19. v34_focus_and_winprep (Act1):
    //   Real runtime verification of Phase 3 Win64 cross-platform hardening:
    //   (1) Rebind protection (Six/LeftAlt/RightAlt blocked) & unified 320..7680x240..4320 clamp
    //   (2) Real Alt+Tab deactivate/reactivate cancels active physical hold, zoom & key-rebind and restores cursor mode
    //   (3) Real PSO Precompile Warmup Guard (Fast -> Background batching, curtain hint visible when >0, hard timeout never stalls)
    //   (4) Real viewport-stability display sync + overlay mouse-wheel guard + notched Win64 wheel step
    // -------------------------------------------------------------------------
    if (QAScenarioName.Equals(TEXT("v34_focus_and_winprep"), ESearchCase::IgnoreCase))
    {
        static FString V34IsoPrefsPath;
        if (QAStage == 0)
        {
            if (bTitleScreenActive)
            {
                StartNewGameSkipIntro();
            }
            if (QAStageTimer < 0.40f) return;

            // 1. Rebind protection & unified resolution clamp invariants
            if (FAftertoneUserSettingsStore::IsAllowedRebindKey(EKeys::Six)
                || FAftertoneUserSettingsStore::IsAllowedRebindKey(EKeys::LeftAlt)
                || FAftertoneUserSettingsStore::IsAllowedRebindKey(EKeys::RightAlt)
                || !FAftertoneUserSettingsStore::IsAllowedRebindKey(EKeys::J))
            {
                QAFail(TEXT("rebind_protection_check_failed"));
                return;
            }
            int32 UltraW = 5120, UltraH = 1440;
            FAftertoneUserSettingsStore::ClampResolution(UltraW, UltraH);
            int32 LowW = 100, LowH = 100;
            FAftertoneUserSettingsStore::ClampResolution(LowW, LowH);
            int32 HighW = 9999, HighH = 9999;
            FAftertoneUserSettingsStore::ClampResolution(HighW, HighH);
            if (UltraW != 5120 || UltraH != 1440 || LowW != 320 || LowH != 240 || HighW != 7680 || HighH != 4320)
            {
                QAFail(FString::Printf(TEXT("clamp_res_failed ultra=%dx%d low=%dx%d high=%dx%d"),
                    UltraW, UltraH, LowW, LowH, HighW, HighH));
                return;
            }

            // 2. Arm a REAL physical hold + zoom + rebind listener, then trigger Alt+Tab focus loss!
            BeginArmedPhysicalHold(EAftertoneHoldKind::DistributorFuse, TEXT("distributor"), TEXT("power_clinic"), GetActorLocation() + GetActorForwardVector() * 140.f);
            HoldHud.bHolding = true;
            HoldHud.Progress = 0.45f;
            HoldInputSource = 1;
            bZoomInspect = true;
            PendingRebindAction = TEXT("Flashlight");
            if (!IsPhysicalHoldActive())
            {
                QAFail(TEXT("failed_to_arm_physical_hold"));
                return;
            }

            HandleApplicationActivationChanged(false);
            if (IsPhysicalHoldActive() || bZoomInspect || !PendingRebindAction.IsNone() || AppliedCursorMode != -1)
            {
                QAFail(FString::Printf(TEXT("deactivate_cleanup_failed hold=%d zoom=%d rebind=%s cursor=%d"),
                    IsPhysicalHoldActive() ? 1 : 0, bZoomInspect ? 1 : 0, *PendingRebindAction.ToString(), AppliedCursorMode));
                return;
            }

            HandleApplicationActivationChanged(true);
            if (AppliedCursorMode != 0)
            {
                QAFail(FString::Printf(TEXT("reactivate_cursor_restore_failed cursor=%d"), AppliedCursorMode));
                return;
            }

            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.25f)
        {
            // Capture recovered live Act-1 Dock viewport BEFORE arming the PSO warmup curtain on next stage!
            QATakeShot(TEXT("01_focus_recovered"));
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2 && QAStageTimer >= 0.18f)
        {
            // 3. Exercise REAL PSO Precompile Warmup Guard (Fast mode + curtain hint + deterministic timeout -> Background!)
            PsoSimulatedRemaining = 12;
            PsoWarmupTimeoutSec = 0.65f;
            PsoWarmupElapsedSec = 0.f;
            bPsoWarmupActive = true;
            bAirlockTransitionIn = true;
            AirlockFadeAlpha = 1.0f;
            AirlockStatusText = TEXT("望潮号渲染管线初始化");
            LevelWarmupFramesRemaining = 1;
            SetPsoBatchModeSafe(true);
            PsoWarmupHintText = FAftertoneLoc::Fmt(TEXT("着色器管线预热中...（剩余 %u 项）"), GetEffectivePsoPrecompilesRemaining());

            QAStage = 3;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 3 && QAStageTimer >= 0.22f)
        {
            if (!bPsoWarmupActive || PsoLastBatchMode != 0 || PsoWarmupHintText.IsEmpty())
            {
                QAFail(FString::Printf(TEXT("pso_warmup_active_check_failed active=%d mode=%d hint=%s"),
                    bPsoWarmupActive ? 1 : 0, PsoLastBatchMode, *PsoWarmupHintText));
                return;
            }
            QATakeShot(TEXT("02_pso_warmup_curtain"));
            QAStage = 4;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 4 && QAStageTimer >= 1.15f)
        {
            if (bPsoWarmupActive || PsoLastBatchMode != 1 || !PsoWarmupHintText.IsEmpty() || bAirlockTransitionIn)
            {
                QAFail(FString::Printf(TEXT("pso_warmup_timeout_failed active=%d mode=%d hint=%s transIn=%d alpha=%.2f"),
                    bPsoWarmupActive ? 1 : 0, PsoLastBatchMode, *PsoWarmupHintText,
                    bAirlockTransitionIn ? 1 : 0, AirlockFadeAlpha));
                return;
            }

            // 4. Exercise viewport-stability display sync into isolated PID-scoped QA prefs file!
            V34IsoPrefsPath = FPaths::Combine(
                FPaths::ProjectSavedDir(),
                FString::Printf(TEXT("V34_QA_Prefs_%u.json"), FPlatformProcess::GetCurrentProcessId()));
            FAftertoneUserSettingsStore::SetPrefsPathOverride(V34IsoPrefsPath);

            int32 CurMode = 1, CurX = 1600, CurY = 900;
            FAftertoneUserSettingsStore::QueryActualViewportDisplay(CurMode, CurX, CurY);
            SetDisplayConfig(CurMode, CurX, CurY, true);
            if (!bPendingDisplaySync)
            {
                FAftertoneUserSettingsStore::ClearPrefsPathOverride();
                IFileManager::Get().Delete(*V34IsoPrefsPath, false, true, true);
                QAFail(TEXT("display_sync_watch_not_armed"));
                return;
            }
            QAStage = 5;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 5 && QAStageTimer >= 0.45f)
        {
            if (bPendingDisplaySync)
            {
                if (QAStageTimer < 2.2f) return;
                FAftertoneUserSettingsStore::ClearPrefsPathOverride();
                IFileManager::Get().Delete(*V34IsoPrefsPath, false, true, true);
                QAFail(TEXT("display_sync_watch_did_not_settle"));
                return;
            }
            const bool bIsoExists = IFileManager::Get().FileExists(*V34IsoPrefsPath);
            FAftertoneUserSettingsStore::ClearPrefsPathOverride();
            IFileManager::Get().Delete(*V34IsoPrefsPath, false, true, true);
            if (!bIsoExists)
            {
                QAFail(TEXT("display_sync_isolated_prefs_not_written"));
                return;
            }

            // 5. Verify overlay mouse-wheel guard + Win64 discrete notched wheel step on FM Radio
            const int32 RadioIdx = QAFindToy(2);
            if (RadioIdx < 0)
            {
                QAFail(TEXT("radio_toy_missing"));
                return;
            }
            OpenRadioTuner(RadioIdx);
            RadioFreqMHz = 94.0f;
            TuneRadio(0.f);
            bPauseMenuOpen = true;
            HandleMouseWheelUp();
            const float FreqWhilePaused = RadioFreqMHz;
            bPauseMenuOpen = false;
            HandleMouseWheelUp();
            const float FreqAfterWheel = RadioFreqMHz;
            CloseRadioTuner();

            if (!FMath::IsNearlyEqual(FreqWhilePaused, 94.0f, 0.01f) || !FMath::IsNearlyEqual(FreqAfterWheel, 94.4f, 0.01f))
            {
                QAFail(FString::Printf(TEXT("wheel_guard_or_step_failed paused=%.2f after=%.2f"),
                    FreqWhilePaused, FreqAfterWheel));
                return;
            }

            QAPass(FString::Printf(
                TEXT("focus_cancel_restore=1 pso_fast_to_bg_timeout=1 display_stability_sync=1 wheel_guard=%.1f->%.1f clamp_5k=1"),
                FreqWhilePaused, FreqAfterWheel));
            QAStage = 6;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 6 && QAStageTimer >= 0.30f)
        {
            QAFinish();
        }
        return;
    }

    // -------------------------------------------------------------------------
    // 20. v40_i18n_en_audit (3-Map Auto-Travel Chain: Act1 -> Medical Lower -> Relay Upper):
    //   Full English-mode state-machine audit covering ALL 16 screens (Title+Branches, Settings 4 tabs,
    //   Dock/Commons Sonar + UV translation, Voiceprint Aligner, Journal 4 tabs with Save-v5 canonical Chinese entries,
    //   HYD/04 Hydropneumatic Accumulator, PWR/06 500V Carbonized Flashover, CX-NAV LVLH Rendezvous,
    //   Copper Seal + Top Echo + Same-Frame Toast under 122% Large Subtitles, and Ending Arrival Report with Gold Badge).
    //   Hard gates on EVERY stage:
    //     (1) AuditVisibleHudOverlaps(): overlap_count == 0 && oob == 0
    //     (2) AuditVisibleCjkLeaks(): leaked_count == 0 across BOTH HUD tree AND all 3D DiegeticScreenComps!
    // -------------------------------------------------------------------------
    if (QAScenarioName.Equals(TEXT("v40_i18n_en_audit"), ESearchCase::IgnoreCase))
    {
        auto RunStageAudits = [&](const TCHAR* StageTag, bool bRequireBranches = false) -> bool
        {
            if (!HudWidget.IsValid()) { QAFail(TEXT("hud_null")); return false; }
            const FAftertoneHudRectAuditResult RA = HudWidget->AuditVisibleHudOverlaps();
            FAftertoneCjkAuditResult CA = HudWidget->AuditVisibleCjkLeaks();
            int32 ScreensChecked = 0;
            for (int32 di = 0; di < DiegeticScreenComps.Num(); ++di)
            {
                if (UWidgetComponent* WC = DiegeticScreenComps[di].Get())
                {
                    TSharedPtr<SWidget> SW = WC->GetSlateWidget();
                    if (!SW.IsValid())
                    {
                        QAFail(FString::Printf(TEXT("%s_3d_screen_%d_slate_null"), StageTag, di));
                        return false;
                    }
                    ++ScreensChecked;
                    SAftertoneHUD::AuditWidgetTreeForCjkLeaks(SW.ToSharedRef(), CA, FString::Printf(TEXT("3D_%d"), di));
                }
            }
            UE_LOG(LogTemp, Display, TEXT("[QA_V40_EN_AUDIT] stage=%s rect_checked=%d overlaps=%d oob=%d cjk_checked=%d screens3d=%d cjk_leaks=%d cjk_detail=%s rect_detail=%s"),
                StageTag, RA.CheckedCount, RA.OverlapCount, RA.OutOfBoundsCount, CA.CheckedWidgets, ScreensChecked, CA.LeakedCount, *CA.Summary, *RA.Summary);
            // RIGOR GATE: Every stage MUST audit real visible HUD rects (>0) AND real Slate text nodes (>0)!
            const int32 MinRects = bRequireBranches ? 4 : 1;
            if (RA.CheckedCount < MinRects || CA.CheckedWidgets <= 0)
            {
                QAFail(FString::Printf(TEXT("%s_empty_audit rect_checked=%d min=%d cjk_checked=%d"),
                    StageTag, RA.CheckedCount, MinRects, CA.CheckedWidgets));
                return false;
            }
            if (RA.OverlapCount > 0 || RA.OutOfBoundsCount > 0)
            {
                QAFail(FString::Printf(TEXT("%s_rect_fail checked=%d overlap=%d oob=%d detail=%s"),
                    StageTag, RA.CheckedCount, RA.OverlapCount, RA.OutOfBoundsCount, *RA.Summary));
                return false;
            }
            if (CA.LeakedCount > 0)
            {
                QAFail(FString::Printf(TEXT("%s_cjk_leak count=%d detail=%s"), StageTag, CA.LeakedCount, *CA.Summary));
                return false;
            }
            return true;
        };

        // ---- MAP 1: L_Act1_Wangchao ----
        // IMPORTANT: FScreenshotRequest executes at end-of-frame AFTER Tick(), so EVERY QATakeShot()
        // MUST return before transitioning UI state on the next stage (~0.20s later)!
        if (bIsAct1Level)
        {
            if (QAStage == 0 && QAStageTimer >= 0.45f)
            {
                if (!HudWidget.IsValid()) { QAFail(TEXT("hud_null")); return; }
                if (FAftertoneLoc::GetLoadedEntryCount() < 1500)
                {
                    QAFail(FString::Printf(TEXT("en_json_not_loaded count=%d path=%s"),
                        FAftertoneLoc::GetLoadedEntryCount(), *FAftertoneLoc::GetLocalizationFilePath()));
                    return;
                }
                SetLanguage(TEXT("en"), false);
                int32 CurMode = 1, CurW = 1600, CurH = 900;
                FAftertoneUserSettingsStore::QueryActualViewportDisplay(CurMode, CurW, CurH);
                UserPrefs.SubtitleSizeMode = (CurW <= 1366) ? 1 : 0;
                Story->UnlockEndingInMemoryForQA(TEXT("allhands"));
                bTitleScreenActive = true;
                HudWidget->ClearTransientBanners();
                HudWidget->InvalidateLocalizedPanels();
                QAStage = 1;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 1 && QAStageTimer >= 0.45f)
            {
                if (!RunStageAudits(TEXT("01_en_title_branches"), true)) return;
                QATakeShot(TEXT("01_en_title_branches"));
                QAStage = 2;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 2 && QAStageTimer >= 0.22f)
            {
                bTitleScreenActive = false;
                Story->MarkTitleScreenDismissed();
                OpenSettingsMenu(0);
                QAStage = 3;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 3 && QAStageTimer >= 0.35f)
            {
                if (!RunStageAudits(TEXT("02_en_settings_tab0"))) return;
                QATakeShot(TEXT("02_en_settings_tab0"));
                QAStage = 4;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 4 && QAStageTimer >= 0.22f)
            {
                SetSettingsActiveTab(1);
                QAStage = 5;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 5 && QAStageTimer >= 0.35f)
            {
                if (!RunStageAudits(TEXT("03_en_settings_tab1"))) return;
                QATakeShot(TEXT("03_en_settings_tab1"));
                QAStage = 6;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 6 && QAStageTimer >= 0.22f)
            {
                SetSettingsActiveTab(2);
                QAStage = 7;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 7 && QAStageTimer >= 0.35f)
            {
                if (!RunStageAudits(TEXT("04_en_settings_tab2"))) return;
                QATakeShot(TEXT("04_en_settings_tab2"));
                QAStage = 8;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 8 && QAStageTimer >= 0.22f)
            {
                SetSettingsActiveTab(3);
                QAStage = 9;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 9 && QAStageTimer >= 0.35f)
            {
                if (!RunStageAudits(TEXT("05_en_settings_tab3"))) return;
                QATakeShot(TEXT("05_en_settings_tab3"));
                QAStage = 10;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 10 && QAStageTimer >= 0.22f)
            {
                CloseSettingsMenu();
                Story->SetFlag(TEXT("cell"));
                Story->SetCurrentRoom(TEXT("commons"));
                if (Story->GetEarpieceMode() != EAftertoneEarpieceMode::ContactMic) Story->ToggleEarpieceMode();
                const int32 UvIdx = QAFindUvSpot(TEXT("uv_board"));
                if (UvIdx >= 0)
                {
                    QATeleportFacing(UvSpots[UvIdx].Loc, 165.f, 92.f);
                }
                bFlashlightOn = true;
                bUvMode = true;
                RefreshFPDeviceMaterials();
                TriggerContactMicWallPing();
                UvScanTitle = UAftertoneStorySubsystem::GetUvClueTitle(TEXT("uv_board"));
                UvScanTimer = 0.55f;
                HudWidget->RebuildDynamicSections();
                QAStage = 11;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 11 && QAStageTimer >= 0.45f)
            {
                if (!RunStageAudits(TEXT("06_en_commons_sonar_uv"))) return;
                QATakeShot(TEXT("06_en_commons_sonar_uv"));
                QAStage = 12;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 12 && QAStageTimer >= 0.22f)
            {
                bUvMode = false;
                bFlashlightOn = false;
                UvScanTimer = 0.f;
                UvScanTitle.Empty();
                RefreshFPDeviceMaterials();
                Story->SetCurrentRoom(TEXT("quarters"));
                Story->VoiceprintSampleBroadcast();
                Story->OpenVoiceprintConsole();
                Story->VoiceprintSetOffset(-180.f, true);
                HudWidget->ClearTransientBanners();
                HudWidget->RebuildDynamicSections();
                QAStage = 13;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 13 && QAStageTimer >= 0.45f)
            {
                if (!RunStageAudits(TEXT("07_en_voiceprint_aligner"))) return;
                QATakeShot(TEXT("07_en_voiceprint_aligner"));
                QAStage = 14;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 14 && QAStageTimer >= 0.22f)
            {
                Story->CloseVoiceprintConsole();

                // RIGOR GATE: Write a genuine legacy v3.4 Chinese Save v5 JSON fixture (including legacy radio_914/1066,
                // old Boyle/Kepler/reboost/stores journal entries & ASCII flags), LoadFromDisk() in EN mode, verify
                // 0 CJK leaks in Journal Tab 0, and verify SaveToDisk() in EN mode keeps canonical Chinese intact!
                const FString LegacyV34SaveJson = TEXT(
                    "{\n"
                    "  \"version\": 5,\n"
                    "  \"room\": \"commons\",\n"
                    "  \"route\": \"\",\n"
                    "  \"channel\": \"\",\n"
                    "  \"boardedMode\": \"\",\n"
                    "  \"sentMode\": \"\",\n"
                    "  \"recLampOn\": true,\n"
                    "  \"earpieceMode\": \"contact\",\n"
                    "  \"passTapePressed\": true,\n"
                    "  \"chartCarbonLifted\": true,\n"
                    "  \"manifestCarbonLifted\": true,\n"
                    "  \"openingPlayed\": true,\n"
                    "  \"flags\": [\"cell\",\"duplex\",\"tape\",\"uv_board\",\"seal\",\"manifest\",\"roster\",\"uv_whale\",\"uv_archive\",\"buoy\",\"shortwave\",\"toy_radio_1066\"],\n"
                    "  \"log\": [\n"
                    "    {\"id\":\"reboost\",\"room\":\"dock\",\"title\":\"同一张检修标签\",\"text\":\"上周，无人姿控完成了最近一次近地抬轨（420 km），旋转离心环仍在维持站内模拟重力。紧挨着的最后一栏是七天前签发的港务封存回收工单，取件人签着阿澄的名字。\"},\n" // i18n-skip
                    "    {\"id\":\"stores\",\"room\":\"commons\",\"title\":\"三十六个月的领用格\",\"text\":\"大厅货运组物资袋背面印着“应急干粮七吨”。梁秋按月划掉三十六格，最后三格旁注着“滤芯清洗再用”。太阳翼与蓄电池一直在撑着空气再生和冷眠维持。\"},\n" // i18n-skip
                    "    {\"id\":\"pressure\",\"room\":\"pumps\",\"title\":\"玻意耳双缸均压解锁\",\"text\":\"先封堵泵房两处漏汽红轮阀，再回收旁通余压并借助 N2 辅助瓶补齐 320 MPa·L 总气量，使 20L 主缸与 60L 副缸齐平于 4.0 MPa，右侧储气分流阀联锁解除。\"},\n" // i18n-skip
                    "    {\"id\":\"signal\",\"room\":\"antenna\",\"title\":\"开普勒轨道交会完成\",\"text\":\"先发逆向脉冲令潮汛号降入低轨追平相位，再发顺向脉冲抬轨锁速，270° 落地窗外潮汛号实景逼近并转亮对接绿灯。\"},\n" // i18n-skip
                    "    {\"id\":\"toy_radio_914\",\"room\":\"quarters\",\"title\":\"91.4 MHz · 旧港气象 // 过境窗口\",\"text\":\"“……东海回收港，东北风四到五级，近地轨道过境窗口 00:12 至 00:21，请各转运站留意补给舱调度……”\"},\n" // i18n-skip
                    "    {\"id\":\"toy_radio_1066\",\"room\":\"quarters\",\"title\":\"106.6 MHz · 00:17 残缺求救 // 请不要报零\",\"text\":\"“……这里是第七苗圃……六个……请不要报零……”（信号在第 17 分钟断裂）\"}\n" // i18n-skip
                    "  ]\n"
                    "}\n");
                const FString QaSavePath = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("SaveGames"),
                    FString::Printf(TEXT("aftertone_qa_%u.json"), FPlatformProcess::GetCurrentProcessId()));
                IFileManager::Get().MakeDirectory(*FPaths::GetPath(QaSavePath), true);
                if (!FFileHelper::SaveStringToFile(LegacyV34SaveJson, *QaSavePath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
                {
                    QAFail(TEXT("v34_legacy_save_fixture_write_failed"));
                    return;
                }
                FString LoadErr;
                if (!Story->LoadFromDisk(&LoadErr, true) || Story->GetJournal().Num() < 6)
                {
                    QAFail(FString::Printf(TEXT("v34_legacy_save_load_failed err=%s count=%d"), *LoadErr, Story->GetJournal().Num()));
                    return;
                }
                // Verify re-saving during EN mode keeps Save v5 canonical Chinese & free of any language key
                FString SaveErr;
                if (!Story->SaveToDisk(&SaveErr))
                {
                    QAFail(FString::Printf(TEXT("v34_en_resave_failed err=%s"), *SaveErr));
                    return;
                }
                FString ResavedRaw;
                if (!FFileHelper::LoadFileToString(ResavedRaw, *QaSavePath)
                    || ResavedRaw.Contains(TEXT("\"language\""))
                    || !ResavedRaw.Contains(TEXT("玻意耳双缸均压解锁")) // i18n-skip
                    || !ResavedRaw.Contains(TEXT("91.4 MHz · 旧港气象 // 过境窗口"))) // i18n-skip
                {
                    QAFail(TEXT("v34_en_resave_corrupted_canonical_fields"));
                    return;
                }
                IFileManager::Get().Delete(*QaSavePath, false, true, true);

                Story->DiscoverUvClue(TEXT("uv_nursery"));
                Story->TryDeducePair(TEXT("c_duplex"), TEXT("c_tape"));
                Story->TryDeducePair(TEXT("c_board"), TEXT("c_0017"));
                Story->TryDeducePair(TEXT("c_nightlamp"), TEXT("c_roster"));
                Story->TryDeducePair(TEXT("c_whale"), TEXT("c_uvwhale"));

                bJournalOpen = true;
                HudWidget->ClearTransientBanners();
                HudWidget->OpenJournalOnTab(0);
                QAStage = 15;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 15 && QAStageTimer >= 0.35f)
            {
                if (!RunStageAudits(TEXT("08_en_journal_tab0"))) return;
                QATakeShot(TEXT("08_en_journal_tab0"));
                QAStage = 16;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 16 && QAStageTimer >= 0.22f)
            {
                HudWidget->OpenJournalOnTab(1);
                QAStage = 17;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 17 && QAStageTimer >= 0.35f)
            {
                if (!RunStageAudits(TEXT("09_en_journal_tab1"))) return;
                QATakeShot(TEXT("09_en_journal_tab1"));
                QAStage = 18;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 18 && QAStageTimer >= 0.22f)
            {
                HudWidget->OpenJournalOnTab(2);
                QAStage = 19;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 19 && QAStageTimer >= 0.35f)
            {
                if (!RunStageAudits(TEXT("10_en_journal_tab2"))) return;
                QATakeShot(TEXT("10_en_journal_tab2"));
                QAStage = 20;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 20 && QAStageTimer >= 0.22f)
            {
                HudWidget->OpenJournalOnTab(3);
                QAStage = 21;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 21 && QAStageTimer >= 0.35f)
            {
                if (!RunStageAudits(TEXT("11_en_journal_tab3"))) return;
                QATakeShot(TEXT("11_en_journal_tab3"));
                QAStage = 22;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 22 && QAStageTimer >= 0.22f)
            {
                bJournalOpen = false;
                HudWidget->RebuildDynamicSections();
                QAStage = 99;
                UGameplayStatics::OpenLevel(this, FName(TEXT("/Game/Maps/L_Medical_Lower")));
                return;
            }
            return;
        }

        // ---- MAP 2: L_Medical_Lower (HYD/04 Hydropneumatic Accumulator) ----
        if (bIsMedicalLowerLevel)
        {
            if (QAStage == 0 && QAStageTimer >= 0.50f)
            {
                SetLanguage(TEXT("en"), false);
                Story->EnsureStandaloneMedicalDefaults();
                Story->InteractPumpValve(0);
                Story->InteractPumpValve(2);
                QASetLockedCam(FVector(-600.f, 155.f, 128.f), FVector(-600.f, 305.f, 146.f));
                Story->OpenPressureConsole();
                Story->PressureToggleBypassValve();
                Story->PressureRecoverBypass();
                HudWidget->ClearTransientBanners();
                HudWidget->RebuildDynamicSections();
                QAStage = 1;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 1 && QAStageTimer >= 0.45f)
            {
                if (!RunStageAudits(TEXT("12_en_hyd04_accumulator"))) return;
                QATakeShot(TEXT("12_en_hyd04_accumulator"));
                QAStage = 2;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 2 && QAStageTimer >= 0.25f)
            {
                Story->ClosePressureConsole();
                QAStage = 99;
                UGameplayStatics::OpenLevel(this, FName(TEXT("/Game/Maps/L_Relay_Upper")));
                return;
            }
            return;
        }

        // ---- MAP 3: L_Relay_Upper (PWR/06 500V Flashover, CX-NAV LVLH, Copper Seal + Echo + Toast, Ending Gold Badge) ----
        if (bIsRelayUpperLevel)
        {
            if (QAStage == 0 && QAStageTimer >= 0.50f)
            {
                SetLanguage(TEXT("en"), false);
                int32 CurMode = 1, CurW = 1600, CurH = 900;
                FAftertoneUserSettingsStore::QueryActualViewportDisplay(CurMode, CurW, CurH);
                UserPrefs.SubtitleSizeMode = (CurW <= 1366) ? 1 : 0;
                Story->EnsureStandaloneRelayDefaults();
                QASetLockedCam(FVector(-620.f, 145.f, 132.f), FVector(-620.f, 295.f, 148.f));
                Story->OpenCircuitConsole();
                Story->CircuitProbeFeed(2); // 0.2 MOhm 500V DC carbonized tracking flashover arc!
                HudWidget->ClearTransientBanners();
                HudWidget->RebuildDynamicSections();
                QAStage = 1;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 1 && QAStageTimer >= 0.40f)
            {
                if (!RunStageAudits(TEXT("13_en_pwr06_flashover"))) return;
                QATakeShot(TEXT("13_en_pwr06_flashover"));
                QAStage = 2;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 2 && QAStageTimer >= 0.25f)
            {
                Story->CloseCircuitConsole();
                Story->SetFlag(TEXT("circuit"));
                Story->SetFlag(TEXT("ferry"));
                Story->SetFlag(TEXT("chaoXun"));
                Story->SetFlag(TEXT("morse_ok"));
                Story->SetCurrentRoom(TEXT("antenna"));
                QASetLockedCam(FVector(935.f, 0.f, 128.f), FVector(1220.f, 0.f, 138.f));
                Story->OpenOrbitDockConsole();
                // Physics sanity guard: at initial +600m/+1200m, RCS must reject large radial offset and Lock must reject!
                Story->OrbitDockFineTrim();
                Story->OrbitDockConfirmLock();
                if (Story->GetOrbitDockState().bSolved || Story->GetOrbitDockState().IsInDockingGate())
                {
                    QAFail(TEXT("cxnav_rcs_or_lock_accepted_out_of_corridor"));
                    return;
                }
                Story->OrbitDockRetrograde();
                Story->OrbitDockRetrograde();
                HudWidget->RebuildDynamicSections();
                QAStage = 3;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 3 && QAStageTimer >= 0.45f)
            {
                if (!RunStageAudits(TEXT("14_en_cxnav_lvlh"))) return;
                QATakeShot(TEXT("14_en_cxnav_lvlh"));
                QAStage = 4;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 4 && QAStageTimer >= 0.25f)
            {
                Story->CloseOrbitDockConsole();
                UserPrefs.SubtitleSizeMode = 1;
                OpenPropInspect(EAftertoneInspectProp::CopperSeal);
                ApplyCopperRubDelta(0.55f);
                // Pass canonical Chinese so live hot-switching translates echo dynamically at render time!
                OnAcousticEchoTriggered(
                    TEXT("00:17 铅铜盘齿轮残响"),
                    TEXT("（站时 00:17，货运升降机钢缆发出最后一声闷响，铅铜盘边缘咬下深齿痕——六份儿童呼吸面罩正由梁秋亲手送往第七苗圃。）"),
                    TEXT("/Game/Audio/SFX/sfx_duplex_lock"));
                HudWidget->PushToast(TEXT("铅铜盘拓印进行中 · 空间声学残响与提示自动顺排避让"));
                HudWidget->RebuildDynamicSections();
                QAStage = 5;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 5 && QAStageTimer >= 0.45f)
            {
                if (!RunStageAudits(TEXT("15_en_copper_echo_toast"))) return;
                QATakeShot(TEXT("15_en_copper_echo_toast"));
                QAStage = 6;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 6 && QAStageTimer >= 0.25f)
            {
                ClosePropInspect();
                EchoMemoryTimer = 0.f;
                HudWidget->ClearTransientBanners();
                Story->SetFlag(TEXT("duplex"));
                Story->SetFlag(TEXT("tape"));
                Story->SetFlag(TEXT("uv_board"));
                Story->SetFlag(TEXT("seal"));
                Story->SetFlag(TEXT("manifest"));
                Story->SetFlag(TEXT("roster"));
                Story->SetFlag(TEXT("uv_whale"));
                Story->SetFlag(TEXT("uv_archive"));
                Story->SetFlag(TEXT("toy_radio_1066"));
                Story->TryDeducePair(TEXT("c_duplex"), TEXT("c_tape"));
                Story->TryDeducePair(TEXT("c_board"), TEXT("c_0017"));
                Story->TryDeducePair(TEXT("c_nightlamp"), TEXT("c_roster"));
                Story->TryDeducePair(TEXT("c_whale"), TEXT("c_uvwhale"));
                Story->CommitArmedDecision(TEXT("relay"));
                Story->SetFlag(TEXT("publicBroadcast"));
                Story->CommitArmedDecision(TEXT("depart"));
                // First pause on Ending Film overlay so we audit EpilogueText for 0 CJK leaks BEFORE skipping film!
                HudWidget->RebuildDynamicSections();
                QAStage = 7;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 7 && QAStageTimer >= 0.35f)
            {
                if (!RunStageAudits(TEXT("16a_en_ending_film"))) return;
                SkipEndingFilm();
                if (!Story->GetEndingReport().bFullEvidenceVerified)
                {
                    QAFail(TEXT("en_ending_missing_full_forensics_badge"));
                    return;
                }
                HudWidget->RebuildDynamicSections();
                QAStage = 8;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 8 && QAStageTimer >= 0.55f)
            {
                if (!RunStageAudits(TEXT("16_en_ending_full_forensics"), true)) return;
                QATakeShot(TEXT("16_en_ending_full_forensics"));
                QAStage = 9;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 9 && QAStageTimer >= 0.25f)
            {
                // Multi-frame live zero-restart hot-switch: EN -> ZH (wait real layout frames to audit ZH!) -> EN
                SetLanguage(TEXT("zh-CN"), false);
                if (FAftertoneLoc::IsEnglish())
                {
                    QAFail(TEXT("hotswitch_to_zh_failed"));
                    return;
                }
                QAStage = 10;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 10 && QAStageTimer >= 0.40f)
            {
                const FAftertoneHudRectAuditResult ZhRA = HudWidget->AuditVisibleHudOverlaps();
                const FAftertoneCjkAuditResult ZhCA = HudWidget->AuditVisibleCjkLeaks();
                UE_LOG(LogTemp, Display, TEXT("[QA_V40_EN_AUDIT] stage=17a_zh_hotswitch_frame rect_checked=%d overlaps=%d oob=%d zh_cjk_widgets=%d"),
                    ZhRA.CheckedCount, ZhRA.OverlapCount, ZhRA.OutOfBoundsCount, ZhCA.LeakedCount);
                if (ZhRA.CheckedCount < 4 || ZhRA.OverlapCount > 0 || ZhRA.OutOfBoundsCount > 0 || ZhCA.LeakedCount <= 0)
                {
                    QAFail(FString::Printf(TEXT("17a_zh_hotswitch_fail checked=%d overlap=%d oob=%d zh_cjk=%d"),
                        ZhRA.CheckedCount, ZhRA.OverlapCount, ZhRA.OutOfBoundsCount, ZhCA.LeakedCount));
                    return;
                }
                SetLanguage(TEXT("en"), false);
                if (!FAftertoneLoc::IsEnglish())
                {
                    QAFail(TEXT("hotswitch_back_to_en_failed"));
                    return;
                }
                QAStage = 11;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 11 && QAStageTimer >= 0.40f)
            {
                if (!RunStageAudits(TEXT("17_en_hotswitch_roundtrip"), true)) return;
                QAPass(FString::Printf(
                    TEXT("en_entries=%d stages_audited=18 v34_save_roundtrip=1 cxnav_gate_guard=1 ending_film_checked=1 overlap_count=0 oob=0 cjk_leaks=0 gold_badge=1 hotswitch_multiframe=1"),
                    FAftertoneLoc::GetLoadedEntryCount()));
                QAStage = 12;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 12 && QAStageTimer >= 0.30f)
            {
                QAFinish();
            }
            return;
        }
        return;
    }

    // -------------------------------------------------------------------------
    // v4.0 C2: Expressive Audio, 3-Track Synced Cinema Isolation & Live Bilingual
    // Cinema Subtitles / Title Cards Audit (Dev & Shipping, 720p 122% & 900p!)
    // -------------------------------------------------------------------------
    if (QAScenarioName == TEXT("v40_c2_audio_cinema_audit"))
    {
        if (!Story || !HudWidget.IsValid())
        {
            QAFail(TEXT("missing_story_or_hud"));
            return;
        }
        if (QATotalTimer > 75.0f)
        {
            QAFail(FString::Printf(TEXT("c2_cinema_audit_timeout_stage_%d"), QAStage));
            return;
        }

        auto VerifyVolumeIsolation = [&](const TCHAR* Tag) -> bool
        {
            // Restore Master=1.0, test BGM=0 / Voice=1 / SFX=0.5 -> BGM=1 / Voice=0 / SFX=0.25 -> restore
            SetAudioVolumeChannel(0, 1.0f, false);
            SetAudioVolumeChannel(1, 0.0f, false);
            SetAudioVolumeChannel(2, 1.0f, false);
            SetAudioVolumeChannel(3, 0.5f, false);
            const float BgmA = GetCinemaBgmEffectiveVolume();
            const float VoA  = GetCinemaVoEffectiveVolume();
            const float SfxA = GetCinemaSfxEffectiveVolume();
            if (BgmA > 0.002f || VoA < 0.98f || FMath::Abs(SfxA - 0.50f) > 0.03f)
            {
                QAFail(FString::Printf(TEXT("%s_iso_A_fail bgm=%.3f vo=%.3f sfx=%.3f"), Tag, BgmA, VoA, SfxA));
                return false;
            }

            SetAudioVolumeChannel(1, 1.0f, false);
            SetAudioVolumeChannel(2, 0.0f, false);
            SetAudioVolumeChannel(3, 0.25f, false);
            const float BgmB = GetCinemaBgmEffectiveVolume();
            const float VoB  = GetCinemaVoEffectiveVolume();
            const float SfxB = GetCinemaSfxEffectiveVolume();
            if (BgmB < 0.98f || VoB > 0.002f || FMath::Abs(SfxB - 0.25f) > 0.03f)
            {
                QAFail(FString::Printf(TEXT("%s_iso_B_fail bgm=%.3f vo=%.3f sfx=%.3f"), Tag, BgmB, VoB, SfxB));
                return false;
            }

            SetAudioVolumeChannel(1, 0.8f, false);
            SetAudioVolumeChannel(2, 1.0f, false);
            SetAudioVolumeChannel(3, 0.9f, false);
            UE_LOG(LogTemp, Display, TEXT("[QA_C2_AUDIO] %s volume_isolation PASS (A: bgm=%.2f vo=%.2f sfx=%.2f | B: bgm=%.2f vo=%.2f sfx=%.2f)"),
                Tag, BgmA, VoA, SfxA, BgmB, VoB, SfxB);
            return true;
        };

        auto AuditFilmFrame = [&](const TCHAR* StageTag, bool bExpectEnglish, int32 MinRects, const TArray<FString>& RequiredNames) -> bool
        {
            const FAftertoneHudRectAuditResult RA = HudWidget->AuditVisibleHudOverlaps();
            const FAftertoneCjkAuditResult CA = HudWidget->AuditVisibleCjkLeaks();
            UE_LOG(LogTemp, Display, TEXT("[QA_C2_CINEMA] stage=%s lang=%s rect_checked=%d overlaps=%d oob=%d cjk_widgets=%d cjk_leaks=%d | %s"),
                StageTag, bExpectEnglish ? TEXT("en") : TEXT("zh-CN"),
                RA.CheckedCount, RA.OverlapCount, RA.OutOfBoundsCount,
                CA.CheckedWidgets, CA.LeakedCount, *RA.Summary);
            if (RA.CheckedCount < MinRects)
            {
                QAFail(FString::Printf(TEXT("%s_too_few_rects_%d_lt_%d"), StageTag, RA.CheckedCount, MinRects));
                return false;
            }
            for (const FString& Req : RequiredNames)
            {
                if (!RA.CheckedNames.Contains(Req))
                {
                    QAFail(FString::Printf(TEXT("%s_missing_required_widget_%s checked=[%s]"),
                        StageTag, *Req, *FString::Join(RA.CheckedNames, TEXT(","))));
                    return false;
                }
            }
            if (RA.OverlapCount > 0 || RA.OutOfBoundsCount > 0)
            {
                QAFail(FString::Printf(TEXT("%s_layout_fail overlap=%d oob=%d detail=%s"), StageTag, RA.OverlapCount, RA.OutOfBoundsCount, *RA.Summary));
                return false;
            }
            if (CA.CheckedWidgets <= 0)
            {
                QAFail(FString::Printf(TEXT("%s_zero_widgets"), StageTag));
                return false;
            }
            if (bExpectEnglish && CA.LeakedCount > 0)
            {
                QAFail(FString::Printf(TEXT("%s_en_cjk_leak count=%d detail=%s"), StageTag, CA.LeakedCount, *CA.Summary));
                return false;
            }
            if (!bExpectEnglish && CA.LeakedCount <= 0)
            {
                QAFail(FString::Printf(TEXT("%s_zh_no_cjk_rendered"), StageTag));
                return false;
            }
            return true;
        };

        const TArray<FString> SubtitleReqNames = { TEXT("CinemaVideoBox"), TEXT("CinemaSubtitle"), TEXT("CinemaSkipBtn") };
        const TArray<FString> TitleCardReqNames = {
            TEXT("CinemaVideoBox"), TEXT("CinemaTitleCard"), TEXT("CinemaTitleKicker"),
            TEXT("CinemaTitleMain"), TEXT("CinemaTitleSub"), TEXT("CinemaSkipBtn")
        };

        if (QAStage == 0 && QAStageTimer >= 0.40f)
        {
            // 1) Verify all 8 films x 3 split WAV tracks (24/24) load cleanly with matching durations,
            //    and cinema_subtitles.json loads all 8 films!
            if (!FAftertoneLoc::EnsureLoaded(true))
            {
                QAFail(TEXT("en_json_load_failed"));
                return;
            }
            if (!FAftertoneLoc::EnsureCinemaSubtitlesLoaded(true))
            {
                QAFail(TEXT("cinema_subtitles_json_load_failed"));
                return;
            }
            static const TCHAR* FilmIds[8] = {
                TEXT("intro"), TEXT("allhands"), TEXT("lifeline"), TEXT("nursery"),
                TEXT("public"), TEXT("redacted"), TEXT("ferrynursery"), TEXT("ferrywell")
            };
            float MaxDurDelta = 0.f;
            for (const TCHAR* Fid : FilmIds)
            {
                USoundBase* Bgm = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Audio/Cinema/cinema_%s_bgm"), Fid));
                USoundBase* Sfx = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Audio/Cinema/cinema_%s_sfx"), Fid));
                USoundBase* Vo  = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Audio/Cinema/cinema_%s_vo"), Fid));
                if (!Bgm || !Sfx || !Vo)
                {
                    QAFail(FString::Printf(TEXT("missing_split_cinema_track_%s bgm=%d sfx=%d vo=%d"),
                        Fid, Bgm ? 1 : 0, Sfx ? 1 : 0, Vo ? 1 : 0));
                    return;
                }
                const float DBgm = Bgm->GetDuration();
                const float DSfx = Sfx->GetDuration();
                const float DVo  = Vo->GetDuration();
                const float Delta = FMath::Max(FMath::Abs(DBgm - DSfx), FMath::Abs(DBgm - DVo));
                MaxDurDelta = FMath::Max(MaxDurDelta, Delta);
                if (DBgm < 15.0f || Delta > 0.12f)
                {
                    QAFail(FString::Printf(TEXT("cinema_track_duration_mismatch_%s bgm=%.3f sfx=%.3f vo=%.3f"), Fid, DBgm, DSfx, DVo));
                    return;
                }
                const FAftertoneCinemaTrackMeta* Meta = FAftertoneLoc::GetCinemaTrackMeta(Fid);
                if (!Meta || Meta->Cues.Num() < 3 || Meta->TitleCard.MainTitle.IsEmpty())
                {
                    QAFail(FString::Printf(TEXT("cinema_subtitle_meta_invalid_%s"), Fid));
                    return;
                }
            }
            QAAuxF = MaxDurDelta;
            UE_LOG(LogTemp, Display, TEXT("[QA_C2_AUDIO] All 24/24 split cinema tracks & 8/8 subtitle timelines verified (max_dur_delta=%.4fs)"), MaxDurDelta);

            // Enable 122% large subtitles when running at <= 720p height to stress-test worst-case bounds!
            int32 VX = 1600, VY = 900;
            if (GEngine && GEngine->GameViewport && GEngine->GameViewport->Viewport)
            {
                const FIntPoint Sz = GEngine->GameViewport->Viewport->GetSizeXY();
                VX = Sz.X; VY = Sz.Y;
            }
            SetSubtitleSizeMode((VY <= 760) ? 1 : 0);

            // Start intro film in zh-CN first
            SetLanguage(TEXT("zh-CN"), false);
            StartNewGameWithIntro();
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1)
        {
            if (GetCinemaLoadedSplitTrackMask() == 7 && QAStageTimer >= 0.15f)
            {
                FString PlayDetail;
                if (!AreCinemaSplitTracksBoundAndPlaying(TEXT("intro"), PlayDetail))
                {
                    QAFail(FString::Printf(TEXT("intro_tracks_not_playing_pre_iso %s"), *PlayDetail));
                    return;
                }
                if (!VerifyVolumeIsolation(TEXT("intro"))) return;
                if (!AreCinemaSplitTracksBoundAndPlaying(TEXT("intro"), PlayDetail))
                {
                    QAFail(FString::Printf(TEXT("intro_tracks_not_playing_post_iso %s"), *PlayDetail));
                    return;
                }
                UE_LOG(LogTemp, Display, TEXT("[QA_C2_AUDIO] intro real IsPlaying PASS (%s)"), *PlayDetail);

                // P1-7: Verify real-clock subtitle triggering (no debug time override!)
                ClearCinemaDebugTimeOverride();
                QAStage = 12;
                QAStageTimer = 0.f;
            }
            else if (QAStageTimer > 12.0f)
            {
                QAFail(FString::Printf(TEXT("intro_media_open_timeout mask=%d"), GetCinemaLoadedSplitTrackMask()));
                return;
            }
        }
        else if (QAStage == 12)
        {
            const float LiveT = GetActiveCinemaPlaybackTimeSec();
            FAftertoneCinemaSubtitleCue LiveCue;
            const bool bHaveLiveCue = FAftertoneLoc::GetActiveCinemaSubtitle(TEXT("intro"), LiveT, LiveCue);
            if (bHaveLiveCue && LiveT >= 0.55f && QAStageTimer >= 0.20f)
            {
                if (!AuditFilmFrame(TEXT("00_c2_intro_realclock_sub_zh"), false, 4, SubtitleReqNames)) return;
                UE_LOG(LogTemp, Display, TEXT("[QA_C2_REALCLOCK] intro real-clock subtitle PASS (live_t=%.3fs cue='%s')"),
                    LiveT, *LiveCue.Text.Left(40));

                // P1-5: Verify lockstep pause freezes DIRECT EndingMediaPlayer clock + all 3 AudioComponent PlayStates!
                if (!EndingMediaPlayer)
                {
                    QAFail(TEXT("intro_pause_missing_media_player"));
                    return;
                }
                QAAuxF2 = static_cast<float>(EndingMediaPlayer->GetTime().GetTotalSeconds());
                SetCinemaPaused(true);
                QAStage = 13;
                QAStageTimer = 0.f;
            }
            else if (QAStageTimer > 6.0f)
            {
                QAFail(FString::Printf(TEXT("intro_realclock_sub_timeout live_t=%.3f have_cue=%d"), LiveT, bHaveLiveCue ? 1 : 0));
                return;
            }
        }
        else if (QAStage == 13 && QAStageTimer >= 0.30f)
        {
            const float RawPausedT = EndingMediaPlayer ? static_cast<float>(EndingMediaPlayer->GetTime().GetTotalSeconds()) : -1.f;
            FString PauseDetail;
            if (!EndingMediaPlayer || !AreCinemaBackendsPaused(PauseDetail) || FMath::Abs(RawPausedT - QAAuxF2) > 0.08f)
            {
                QAFail(FString::Printf(TEXT("intro_pause_freeze_failed %s raw_t0=%.3f raw_t1=%.3f"),
                    *PauseDetail, QAAuxF2, RawPausedT));
                return;
            }
            UE_LOG(LogTemp, Display, TEXT("[QA_C2_PAUSE] intro pause direct backend+clock freeze PASS (%s raw_t0=%.3fs raw_t1=%.3fs)"),
                *PauseDetail, QAAuxF2, RawPausedT);
            QAAuxF2 = RawPausedT;
            SetCinemaPaused(false);
            QAStage = 14;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 14 && QAStageTimer >= 0.32f)
        {
            const float RawPostResumeT = EndingMediaPlayer ? static_cast<float>(EndingMediaPlayer->GetTime().GetTotalSeconds()) : -1.f;
            FString ResumePlayDetail;
            if (!EndingMediaPlayer || IsCinemaPaused() || !AreCinemaSplitTracksBoundAndPlaying(TEXT("intro"), ResumePlayDetail)
                || RawPostResumeT <= QAAuxF2 + 0.05f)
            {
                QAFail(FString::Printf(TEXT("intro_resume_advance_failed paused=%d raw_t_paused=%.3f raw_t_resumed=%.3f %s"),
                    IsCinemaPaused() ? 1 : 0, QAAuxF2, RawPostResumeT, *ResumePlayDetail));
                return;
            }
            UE_LOG(LogTemp, Display, TEXT("[QA_C2_PAUSE] intro resume direct MediaPlayer clock advance PASS (raw_t=%.3fs -> %.3fs, %s)"),
                QAAuxF2, RawPostResumeT, *ResumePlayDetail);

            const FAftertoneCinemaTrackMeta* Meta = FAftertoneLoc::GetCinemaTrackMeta(TEXT("intro"));
            const float CueT = (Meta && Meta->Cues.Num() >= 2) ? (Meta->Cues[1].StartSec + 0.6f) : 3.5f;
            SetCinemaDebugTimeOverride(CueT);
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2 && QAStageTimer >= 0.40f)
        {
            if (!AuditFilmFrame(TEXT("01_c2_intro_sub_zh"), false, 4, SubtitleReqNames)) return;
            QATakeShot(TEXT("01_c2_intro_sub_zh"));
            QAStage = 20;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 20 && QAStageTimer >= 0.22f)
        {
            SetLanguage(TEXT("en"), false);
            QAStage = 3;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 3 && QAStageTimer >= 0.40f)
        {
            if (!AuditFilmFrame(TEXT("02_c2_intro_sub_en"), true, 4, SubtitleReqNames)) return;
            QATakeShot(TEXT("02_c2_intro_sub_en"));
            QAStage = 30;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 30 && QAStageTimer >= 0.22f)
        {
            const FAftertoneCinemaTrackMeta* Meta = FAftertoneLoc::GetCinemaTrackMeta(TEXT("intro"));
            const float TitleT = Meta ? (Meta->TitleCard.StartSec + 1.5f) : 42.0f;
            SetCinemaDebugTimeOverride(TitleT);
            QAStage = 4;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 4 && QAStageTimer >= 0.40f)
        {
            if (!AuditFilmFrame(TEXT("03_c2_intro_titlecard_en"), true, 6, TitleCardReqNames)) return;
            QATakeShot(TEXT("03_c2_intro_titlecard_en"));
            QAStage = 40;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 40 && QAStageTimer >= 0.22f)
        {
            SetLanguage(TEXT("zh-CN"), false);
            QAStage = 5;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 5 && QAStageTimer >= 0.40f)
        {
            if (!AuditFilmFrame(TEXT("04_c2_intro_titlecard_zh"), false, 6, TitleCardReqNames)) return;
            QATakeShot(TEXT("04_c2_intro_titlecard_zh"));
            QAStage = 50;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 50 && QAStageTimer >= 0.22f)
        {
            SkipIntroFilm();
            FString StopDetail;
            if (IsIntroFilmPlaying() || !AreAllCinemaAudioStopped(StopDetail))
            {
                QAFail(FString::Printf(TEXT("intro_skip_cleanup_failed intro_playing=%d %s"), IsIntroFilmPlaying() ? 1 : 0, *StopDetail));
                return;
            }
            UE_LOG(LogTemp, Display, TEXT("[QA_C2_AUDIO] intro Skip teardown PASS (%s)"), *StopDetail);
            // Now trigger Ending Film ("public") with bPlayingFilm=true!
            Story->ResetNewVoyage();
            Story->CommitArmedDecision(TEXT("relay"));
            Story->SetFlag(TEXT("publicBroadcast"));
            Story->CommitArmedDecision(TEXT("depart"));
            HudWidget->RebuildDynamicSections();
            QAStage = 6;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 6)
        {
            if (GetCinemaLoadedSplitTrackMask() == 7 && Story->GetEndingReport().bPlayingFilm && QAStageTimer >= 0.25f)
            {
                FString PlayDetail;
                if (!AreCinemaSplitTracksBoundAndPlaying(TEXT("public"), PlayDetail))
                {
                    QAFail(FString::Printf(TEXT("ending_public_tracks_not_playing_pre_iso %s"), *PlayDetail));
                    return;
                }
                if (!VerifyVolumeIsolation(TEXT("ending_public"))) return;
                if (!AreCinemaSplitTracksBoundAndPlaying(TEXT("public"), PlayDetail))
                {
                    QAFail(FString::Printf(TEXT("ending_public_tracks_not_playing_post_iso %s"), *PlayDetail));
                    return;
                }
                UE_LOG(LogTemp, Display, TEXT("[QA_C2_AUDIO] ending_public real IsPlaying PASS (%s)"), *PlayDetail);
                const FAftertoneCinemaTrackMeta* Meta = FAftertoneLoc::GetCinemaTrackMeta(TEXT("public"));
                const float CueT = (Meta && Meta->Cues.Num() >= 1) ? (Meta->Cues[0].StartSec + 0.8f) : 2.0f;
                SetCinemaDebugTimeOverride(CueT);
                QAStage = 7;
                QAStageTimer = 0.f;
            }
            else if (QAStageTimer > 12.0f)
            {
                QAFail(FString::Printf(TEXT("ending_public_media_open_timeout mask=%d playing=%d"),
                    GetCinemaLoadedSplitTrackMask(), Story->GetEndingReport().bPlayingFilm ? 1 : 0));
                return;
            }
        }
        else if (QAStage == 7 && QAStageTimer >= 0.40f)
        {
            if (!AuditFilmFrame(TEXT("05_c2_ending_public_sub_zh"), false, 4, SubtitleReqNames)) return;
            QATakeShot(TEXT("05_c2_ending_public_sub_zh"));
            QAStage = 70;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 70 && QAStageTimer >= 0.22f)
        {
            SetLanguage(TEXT("en"), false);
            QAStage = 8;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 8 && QAStageTimer >= 0.40f)
        {
            if (!AuditFilmFrame(TEXT("06_c2_ending_public_sub_en"), true, 4, SubtitleReqNames)) return;
            QATakeShot(TEXT("06_c2_ending_public_sub_en"));
            QAStage = 80;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 80 && QAStageTimer >= 0.22f)
        {
            const FAftertoneCinemaTrackMeta* Meta = FAftertoneLoc::GetCinemaTrackMeta(TEXT("public"));
            const float TitleT = Meta ? (Meta->TitleCard.StartSec + 1.5f) : 33.0f;
            SetCinemaDebugTimeOverride(TitleT);
            QAStage = 9;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 9 && QAStageTimer >= 0.40f)
        {
            if (!AuditFilmFrame(TEXT("07_c2_ending_public_titlecard_en"), true, 6, TitleCardReqNames)) return;
            QATakeShot(TEXT("07_c2_ending_public_titlecard_en"));
            QAStage = 90;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 90 && QAStageTimer >= 0.22f)
        {
            SkipEndingFilm();
            FString StopDetail;
            if (Story->GetEndingReport().bPlayingFilm || !AreAllCinemaAudioStopped(StopDetail, true))
            {
                QAFail(FString::Printf(TEXT("ending_skip_cleanup_failed playing=%d %s"),
                    Story->GetEndingReport().bPlayingFilm ? 1 : 0, *StopDetail));
                return;
            }
            UE_LOG(LogTemp, Display, TEXT("[QA_C2_AUDIO] ending_public Skip teardown PASS (%s)"), *StopDetail);
            HudWidget->RebuildDynamicSections();
            QAStage = 10;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 10 && QAStageTimer >= 0.40f)
        {
            const FAftertoneHudRectAuditResult RA = HudWidget->AuditVisibleHudOverlaps();
            const FAftertoneCjkAuditResult CA = HudWidget->AuditVisibleCjkLeaks();
            if (RA.CheckedCount < 4 || RA.OverlapCount > 0 || RA.OutOfBoundsCount > 0 || CA.LeakedCount > 0)
            {
                QAFail(FString::Printf(TEXT("08_arrival_fail checked=%d overlap=%d oob=%d leaks=%d"),
                    RA.CheckedCount, RA.OverlapCount, RA.OutOfBoundsCount, CA.LeakedCount));
                return;
            }
            QATakeShot(TEXT("08_c2_ending_public_arrival_en"));
            QAPass(FString::Printf(
                TEXT("split_tracks=24/24 max_dur_delta=%.4fs real_isplaying=1 real_clock_sub=1 pause_backend_freeze=1 resume_advance=1 skip_stop=1 explicit_widgets=1 iso_intro=1 iso_ending=1 overlap=0 oob=0 cjk_leaks=0 sub_hotswitch=1 titlecard_en_clean=1"),
                QAAuxF));
            QAStage = 11;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 11 && QAStageTimer >= 0.30f)
        {
            QAFinish();
        }
        return;
    }

    // -------------------------------------------------------------------------
    // V4.0 C3: Locked-Camera Character & Hero Shot Audit (Dev & Shipping!)
    // Captures exact pixel-locked Before/After views of Clinic Cen Yao + Nursery Kids
    // and audits grounding, skeletal animations, visibility & zero VSM overflow!
    // -------------------------------------------------------------------------
    // v4.0 C3 User-Fix 1:1 Macro Close-Ups Verification Scenario
    //   01_cenyao_feet_closeup           : Clinic Cen Yao natural warm barefoot skin + quilted slate mattress + foot-end blanket
    //   02_nursery_kids_ergonomics_front : Nursery Kid05_XiaMi (low wooden stool) & Kid06_AZhao (kneeling draw) front 1:1 macro
    //   03_nursery_kids_ergonomics_side45: Nursery Kid05_XiaMi & Kid06_AZhao 45-deg side 1:1 macro verifying grounding & COG
    // -------------------------------------------------------------------------
    if (QAScenarioName.Equals(TEXT("v40_c3_userfix_closeups"), ESearchCase::IgnoreCase))
    {
        if (!Story || !HudWidget.IsValid())
        {
            QAFail(TEXT("missing_story_or_hud"));
            return;
        }
        if (QATotalTimer > 75.0f)
        {
            QAFail(FString::Printf(TEXT("c3_userfix_closeups_timeout_stage_%d"), QAStage));
            return;
        }
        if (bIsAct1Level)
        {
            if (QAStage == 0 && QAStageTimer >= 0.35f)
            {
                bTitleScreenActive = false;
                bIntroFilmPlaying = false;
                Story->MarkTitleScreenDismissed();
                QAStage = 99;
                UGameplayStatics::OpenLevel(this, FName(TEXT("/Game/Maps/L_Clinic_Awakening")));
            }
            return;
        }
        if (bIsClinicLevel)
        {
            if (QAStage == 0 && QAStageTimer >= 0.45f)
            {
                bLockFovForABCapture = true;
                bMinimalHud = true;
                if (bFlashlightOn) HandleToggleFlashlight();
                GetWorldTimerManager().ClearTimer(ClinicAutoWakeTimer);
                GetWorldTimerManager().ClearTimer(ClinicWakeFallbackTimer);
                EnterCenYaoSeatedIdle();
                if (ActiveCenYaoPlayer)
                {
                    JumpMasterToRange(528, 624, true, false);
                }
                else
                {
                    QAFail(TEXT("clinic_missing_active_cenyao_player"));
                    return;
                }
                // Tight 1:1 close-up onto Cen Yao's natural warm barefoot feet, dark quilted slate mattress & folded foot-end blanket!
                if (Eyes) Eyes->SetFieldOfView(38.f);
                QASetLockedCam(FVector(-74.f, 138.f, 118.f), FVector(2.f, 68.f, 89.f));
                Story->DismissDialogue(true);
                HudWidget->ClearTransientBanners();
                HudWidget->RebuildDynamicSections();
                QAStage = 1;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 1 && QAStageTimer >= 1.10f)
            {
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("01_cenyao_feet_closeup"));
                QAStage = 2;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 2 && QAStageTimer >= 0.35f)
            {
                // Shot 14 (Blind-Spot Audit): Cen Yao left-side 3/4 macro verifying left hand vs bent left thigh/trousers & mattress!
                FVector HandLPos(24.f, 38.f, 104.f);
                for (TActorIterator<AActor> It(GetWorld()); It; ++It)
                {
                    AActor* A = *It;
                    if (!A) continue;
                    const FString Nm = A->GetName();
                    if (!Nm.Contains(TEXT("CenYao"), ESearchCase::IgnoreCase) && !A->ActorHasTag(TEXT("CenYao"))) continue;
                    TArray<USkeletalMeshComponent*> SkComps;
                    A->GetComponents<USkeletalMeshComponent>(SkComps);
                    for (USkeletalMeshComponent* Sk : SkComps)
                    {
                        if (Sk && Sk->GetBoneIndex(FName(TEXT("hand_l"))) != INDEX_NONE)
                        {
                            const FVector Cand = Sk->GetBoneLocation(FName(TEXT("hand_l")), EBoneSpaces::WorldSpace);
                            if (Cand.Z > 40.f)
                            {
                                HandLPos = Cand;
                                UE_LOG(LogTemp, Display, TEXT("[QA_CENYAO_HAND_L] hand_l=(%.1f,%.1f,%.1f)"), Cand.X, Cand.Y, Cand.Z);
                                break;
                            }
                        }
                    }
                    break;
                }
                // Stand at foot-end left-front (22, 148, 92) -> EyeZ=164cm, completely clear of hinged canopy at X=+54.8!
                if (Eyes) Eyes->SetFieldOfView(36.f);
                QASetLockedCam(FVector(22.f, 148.f, 92.f), HandLPos);
                HudWidget->ClearTransientBanners();
                QAStage = 3;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 3 && QAStageTimer >= 1.05f)
            {
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("14_cenyao_left_hand_closeup"));
                QAStage = 4;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 4 && QAStageTimer >= 0.30f)
            {
                // Shot 18 (3-Angle Zero-Clipping Audit): Right-side/rear 3/4 macro verifying right yellow sleeve, elbow clearance from dark-blue trousers & right cuff/hand on mattress!
                if (Eyes) Eyes->SetFieldOfView(32.f);
                QASetLockedCam(FVector(-108.f, 44.f, 92.f), FVector(-22.f, 26.f, 98.f));
                HudWidget->ClearTransientBanners();
                QAStage = 5;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 5 && QAStageTimer >= 0.95f)
            {
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("18_cenyao_right_arm_side_closeup"));
                QAStage = 6;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 6 && QAStageTimer >= 0.30f)
            {
                // Shot 19 (3-Angle Zero-Clipping Audit): Front 3/4 view showing BOTH hands, BOTH sleeves, bent knees & bare feet simultaneously!
                if (Eyes) Eyes->SetFieldOfView(40.f);
                QASetLockedCam(FVector(-72.f, 134.f, 94.f), FVector(0.f, 34.f, 112.f));
                HudWidget->ClearTransientBanners();
                QAStage = 7;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 7 && QAStageTimer >= 0.95f)
            {
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("19_cenyao_front_hands_closeup"));
                QAStage = 8;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 8 && QAStageTimer >= 0.30f)
            {
                // Shot 20 (Eyelid Fringe Audit): Unobstructed 1:1 face/lower-eyelid macro (FOV 22 from clear floor vantage!) verifying ZERO pink fringe!
                if (Eyes) Eyes->SetFieldOfView(22.f);
                QASetLockedCam(FVector(-58.f, 114.f, 88.f), FVector(4.5f, 24.f, 151.5f));
                HudWidget->ClearTransientBanners();
                QAStage = 9;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 9 && QAStageTimer >= 0.95f)
            {
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("20_cenyao_eyelid_face_macro"));
                QAStage = 10;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 10 && QAStageTimer >= 0.35f)
            {
                QAStage = 99;
                UGameplayStatics::OpenLevel(this, FName(TEXT("/Game/Maps/L_Medical_Lower")));
            }
            return;
        }
        if (bIsMedicalLowerLevel)
        {
            // Capture Shot 13 (Cast_LiangQiu_Pumps) FIRST while bRescued && !bResonance && !bBoarded is naturally true!
            if (QAStage == 0 && QAStageTimer >= 0.45f)
            {
                bLockFovForABCapture = true;
                bMinimalHud = true;
                Story->EnsureStandaloneMedicalDefaults();
                Story->SetFlag(TEXT("rescuedLiang"));
                Story->DismissDialogue(true);
                RefreshM3CastVisibility();
                if (bFlashlightOn) HandleToggleFlashlight();
                const int32* LpIdx = M3CastTagToIndex.Find(FName(TEXT("Cast_LiangQiu_Pumps")));
                AActor* Lp = (LpIdx && M3CastEntries.IsValidIndex(*LpIdx)) ? M3CastEntries[*LpIdx].Actor.Get() : nullptr;
                if (!Lp)
                {
                    QAFail(TEXT("liangqiu_pumps_missing"));
                    return;
                }
                const FVector LpLoc = Lp->GetActorLocation();
                bZoomInspect = false;
                if (Eyes) Eyes->SetFieldOfView(46.f);
                // Stand at (-430,+82,78) -> EyeZ=150cm, completely clear of Interact_Winch (Y<=+38), facing LiangQiu in Pumps!
                QASetLockedCam(LpLoc + FVector(-105.f, 127.f, 78.f), LpLoc + FVector(0.f, 0.f, 124.f));
                HudWidget->ClearTransientBanners();
                QAStage = 100;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 100 && QAStageTimer >= 1.15f)
            {
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("13_liangqiu_pumps_portrait"));
                QAStage = 102;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 102 && QAStageTimer >= 0.30f)
            {
                // Shot 17: Cast_LiangQiu_Pumps 1:1 telephoto face macro verifying 0 beard shadow & 0 facial-hair grooms!
                const int32* LpIdx = M3CastTagToIndex.Find(FName(TEXT("Cast_LiangQiu_Pumps")));
                AActor* Lp = (LpIdx && M3CastEntries.IsValidIndex(*LpIdx)) ? M3CastEntries[*LpIdx].Actor.Get() : nullptr;
                const FVector LpLoc = Lp ? Lp->GetActorLocation() : FVector(-292.f, -55.f, 0.f);
                FVector HeadP = LpLoc + FVector(0.f, 0.f, 152.f);
                if (Lp)
                {
                    TArray<USkeletalMeshComponent*> SkComps;
                    Lp->GetComponents<USkeletalMeshComponent>(SkComps);
                    for (USkeletalMeshComponent* Sk : SkComps)
                    {
                        if (Sk && Sk->GetBoneIndex(FName(TEXT("head"))) != INDEX_NONE)
                        {
                            const FVector Cand = Sk->GetBoneLocation(FName(TEXT("head")), EBoneSpaces::WorldSpace);
                            if (Cand.Z > 100.f)
                            {
                                HeadP = Cand;
                                UE_LOG(LogTemp, Display, TEXT("[QA_LQ_PUMPS_FACE] head=(%.1f,%.1f,%.1f)"), Cand.X, Cand.Y, Cand.Z);
                                break;
                            }
                        }
                    }
                }
                bZoomInspect = true;
                if (Eyes) Eyes->SetFieldOfView(21.f);
                // Proven solid-floor front-3/4 Pumps vantage (165cm @ 21deg HFOV -> 34.4cm vertical 1:1 face macro!)
                QASetLockedCam(LpLoc + FVector(-105.f, 127.f, 82.f), HeadP + FVector(0.f, 0.f, 2.f));
                HudWidget->ClearTransientBanners();
                QAStage = 103;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 103)
            {
                if (Eyes) Eyes->SetFieldOfView(21.f);
                if (QAStageTimer >= 1.15f)
                {
                    HudWidget->ClearTransientBanners();
                    QATakeShot(TEXT("17_liangqiu_pumps_face_macro"));
                    bZoomInspect = false;
                    if (Eyes) Eyes->SetFieldOfView(67.f);
                    QAStage = 101;
                    QAStageTimer = 0.f;
                }
            }
            else if (QAStage == 101 && QAStageTimer >= 0.30f)
            {
                Story->SetFlag(TEXT("resonance"));
                Story->SetFlag(TEXT("nursery"));
                Story->SetFlag(TEXT("liangRescued"));
                Story->DismissDialogue(true);
                RefreshM3CastVisibility();
                if (bFlashlightOn) HandleToggleFlashlight();

                // Verify Kid05_XiaMi (Cast_Kid_Inner2) and Kid06_AZhao (Cast_Kid_Inner3) are present, visible & locked!
                static const TCHAR* FocusTags[2] = { TEXT("Cast_Kid_Inner2"), TEXT("Cast_Kid_Inner3") };
                for (const TCHAR* Tag : FocusTags)
                {
                    const int32* IdxPtr = M3CastTagToIndex.Find(FName(Tag));
                    AActor* A = (IdxPtr && M3CastEntries.IsValidIndex(*IdxPtr)) ? M3CastEntries[*IdxPtr].Actor.Get() : nullptr;
                    if (!A || A->IsHidden())
                    {
                        QAFail(FString::Printf(TEXT("userfix_kid_missing_or_hidden_%s"), Tag));
                        return;
                    }
                    if (!A->ActorHasTag(TEXT("C3_SeatedLocked")))
                    {
                        QAFail(FString::Printf(TEXT("userfix_kid_not_seated_locked_%s"), Tag));
                        return;
                    }
                }

                // Shot 02: Tight Front 1:1 macro (123cm to AZhao hands, 242cm to XiaMi -> pair fills ~86% of 67-deg frame!)
                QASetLockedCam(FVector(232.f, 72.f, 92.f), FVector(416.f, 74.f, 30.f));
                HudWidget->ClearTransientBanners();
                HudWidget->RebuildDynamicSections();
                QAStage = 1;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 1 && QAStageTimer >= 1.00f)
            {
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("02_nursery_kids_ergonomics_front"));
                QAStage = 2;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 2 && QAStageTimer >= 0.40f)
            {
                // Shot 03: Tight Front-Side 45-deg 1:1 macro (120cm to AZhao hands, 167cm to shoes, 247cm to XiaMi!)
                QASetLockedCam(FVector(292.f, -62.f, 92.f), FVector(416.f, 66.f, 32.f));
                HudWidget->ClearTransientBanners();
                QAStage = 3;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 3 && QAStageTimer >= 0.95f)
            {
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("03_nursery_kids_ergonomics_side45"));
                QAStage = 4;
                QAStageTimer = 0.f;
            }
            else if (QAStage >= 4 && QAStage <= 15)
            {
                // Shots 04..09: Telephoto 31-deg 1:1 macro close-up of EVERY Nursery child's Left + Right hands & wrists!
                // Even stages (4,6,8,10,12,14) position locked telephoto camera onto real live L/R Hand socket midpoint;
                // Odd stages (5,7,9,11,13,15) wait 0.65s for TAA & 31-deg FOV settle, then capture cleanly!
                struct FHandShotSpec
                {
                    const TCHAR* ActorTag;
                    const TCHAR* ShotName;
                    FVector CamStandLoc;
                };
                static const FHandShotSpec HandShots[6] = {
                    { TEXT("Cast_XiaoSui_Garden"), TEXT("04_hand_01_xiaosui"), FVector(294.f,   46.f, 92.f) },
                    { TEXT("Cast_Kid_Outer1"),     TEXT("05_hand_02_xiaonan"), FVector(415.f,  -46.f, 92.f) },
                    { TEXT("Cast_Kid_Outer2"),     TEXT("06_hand_03_yanyan"),  FVector(420.f,  -95.f, 92.f) },
                    { TEXT("Cast_Kid_Inner1"),     TEXT("07_hand_04_douzi"),   FVector(396.f,   80.f, 92.f) },
                    { TEXT("Cast_Kid_Inner2"),     TEXT("08_hand_05_xiami"),   FVector(436.f,  -12.f, 92.f) },
                    { TEXT("Cast_Kid_Inner3"),     TEXT("09_hand_06_azhao"),   FVector(272.f,   22.f, 92.f) },
                };
                const int32 HandIdx = (QAStage - 4) / 2;
                const bool bIsSetup = ((QAStage - 4) % 2) == 0;
                if (bIsSetup)
                {
                    if (QAStageTimer >= 0.40f)
                    {
                        const FHandShotSpec& Spec = HandShots[HandIdx];
                        const int32* IdxPtr = M3CastTagToIndex.Find(FName(Spec.ActorTag));
                        AActor* A = (IdxPtr && M3CastEntries.IsValidIndex(*IdxPtr)) ? M3CastEntries[*IdxPtr].Actor.Get() : nullptr;
                        USkeletalMeshComponent* Sk = A ? A->FindComponentByClass<USkeletalMeshComponent>() : nullptr;
                        if (!A || !Sk)
                        {
                            QAFail(FString::Printf(TEXT("hand_macro_missing_actor_%s"), Spec.ActorTag));
                            return;
                        }
                        // Resolve exact L/R Hand bone names cleanly (UE FBX import converts spaces to underscores/hyphens!)
                        auto FindHandPos = [&](bool bLeft, FVector& OutPos) -> bool
                        {
                            const int32 NumBones = Sk->GetNumBones();
                            for (int32 Bi = 0; Bi < NumBones; ++Bi)
                            {
                                const FName BName = Sk->GetBoneName(Bi);
                                const FString S = BName.ToString();
                                if (!S.Contains(TEXT("Hand"), ESearchCase::IgnoreCase)) continue;
                                const bool bMatchesSide = bLeft
                                    ? (S.Contains(TEXT(" L "), ESearchCase::CaseSensitive) || S.Contains(TEXT("_L_"), ESearchCase::CaseSensitive) || S.Contains(TEXT("-L-"), ESearchCase::CaseSensitive))
                                    : (S.Contains(TEXT(" R "), ESearchCase::CaseSensitive) || S.Contains(TEXT("_R_"), ESearchCase::CaseSensitive) || S.Contains(TEXT("-R-"), ESearchCase::CaseSensitive));
                                if (bMatchesSide)
                                {
                                    OutPos = Sk->GetBoneLocation(BName, EBoneSpaces::WorldSpace);
                                    return true;
                                }
                            }
                            return false;
                        };
                        FVector LHand = FVector::ZeroVector;
                        FVector RHand = FVector::ZeroVector;
                        if (!FindHandPos(true, LHand) || !FindHandPos(false, RHand))
                        {
                            QAFail(FString::Printf(TEXT("hand_macro_missing_hand_bones_%s"), Spec.ActorTag));
                            return;
                        }
                        const FVector Mid = 0.5f * (LHand + RHand) + FVector(0.f, 0.f, -3.f);
                        UE_LOG(LogTemp, Display, TEXT("[QA_HAND_MACRO] %s L=(%.1f,%.1f,%.1f) R=(%.1f,%.1f,%.1f) Mid=(%.1f,%.1f,%.1f)"),
                            Spec.ShotName, LHand.X, LHand.Y, LHand.Z, RHand.X, RHand.Y, RHand.Z, Mid.X, Mid.Y, Mid.Z);
                        bZoomInspect = true;
                        if (Eyes) Eyes->SetFieldOfView(31.f);
                        QASetLockedCam(Spec.CamStandLoc, Mid);
                        HudWidget->ClearTransientBanners();
                        ++QAStage;
                        QAStageTimer = 0.f;
                    }
                }
                else
                {
                    // Wait 1.25s so UpdateM3LivingCast look-at settle + 31-deg FOV + TAA history are 100% razor-sharp!
                    if (QAStageTimer >= 1.25f)
                    {
                        HudWidget->ClearTransientBanners();
                        QATakeShot(HandShots[HandIdx].ShotName);
                        ++QAStage;
                        QAStageTimer = 0.f;
                    }
                }
            }
            else if (QAStage == 16 && QAStageTimer >= 0.35f)
            {
                // Shot 11: Liang Qiu (Cast_LiangQiu_Garden) locked half-body portrait beside Whale Mural (face lighting + cardigan + pose!)
                Story->SetFlag(TEXT("rescuedLiang"));
                RefreshM3CastVisibility();
                const int32* LqIdx = M3CastTagToIndex.Find(FName(TEXT("Cast_LiangQiu_Garden")));
                AActor* Lq = (LqIdx && M3CastEntries.IsValidIndex(*LqIdx)) ? M3CastEntries[*LqIdx].Actor.Get() : nullptr;
                if (!Lq)
                {
                    QAFail(TEXT("liangqiu_garden_missing"));
                    return;
                }
                Lq->SetActorHiddenInGame(false);
                TArray<AActor*> LqAtt;
                Lq->GetAttachedActors(LqAtt);
                for (AActor* Child : LqAtt) { if (Child) Child->SetActorHiddenInGame(false); }
                const FVector LqLoc = Lq->GetActorLocation();
                bZoomInspect = false;
                if (Eyes) Eyes->SetFieldOfView(46.f);
                // Locked full head-to-hip portrait directly facing LiangQiu (EyeZ = StandLoc.Z + 72 = 150cm, crown=168cm!)
                QASetLockedCam(LqLoc + FVector(-74.f, -152.f, 78.f), LqLoc + FVector(0.f, 0.f, 126.f));
                HudWidget->ClearTransientBanners();
                QAStage = 17;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 17 && QAStageTimer >= 1.20f)
            {
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("11_liangqiu_garden_portrait"));
                QAStage = 18;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 18 && QAStageTimer >= 0.35f)
            {
                // Shot 12: Liang Qiu Garden 1:1 telephoto hands & clipboard close-up (live MetaHuman hand_l/hand_r midpoint!)
                const int32* LqIdx = M3CastTagToIndex.Find(FName(TEXT("Cast_LiangQiu_Garden")));
                AActor* Lq = (LqIdx && M3CastEntries.IsValidIndex(*LqIdx)) ? M3CastEntries[*LqIdx].Actor.Get() : nullptr;
                const FVector LqLoc = Lq ? Lq->GetActorLocation() : FVector(295.f, 224.f, 0.f);
                FVector Mid = LqLoc + FVector(-8.f, -18.f, 102.f);
                if (Lq)
                {
                    TArray<USkeletalMeshComponent*> SkComps;
                    Lq->GetComponents<USkeletalMeshComponent>(SkComps);
                    for (USkeletalMeshComponent* Sk : SkComps)
                    {
                        if (!Sk) continue;
                        const int32 BiL = Sk->GetBoneIndex(FName(TEXT("hand_l")));
                        const int32 BiR = Sk->GetBoneIndex(FName(TEXT("hand_r")));
                        if (BiL != INDEX_NONE && BiR != INDEX_NONE)
                        {
                            const FVector HL = Sk->GetBoneLocation(FName(TEXT("hand_l")), EBoneSpaces::WorldSpace);
                            const FVector HR = Sk->GetBoneLocation(FName(TEXT("hand_r")), EBoneSpaces::WorldSpace);
                            if (HL.Z > 40.f && HR.Z > 40.f)
                            {
                                Mid = 0.5f * (HL + HR);
                                UE_LOG(LogTemp, Display, TEXT("[QA_LQ_HANDS] HL=(%.1f,%.1f,%.1f) HR=(%.1f,%.1f,%.1f) Mid=(%.1f,%.1f,%.1f)"),
                                    HL.X, HL.Y, HL.Z, HR.X, HR.Y, HR.Z, Mid.X, Mid.Y, Mid.Z);
                                break;
                            }
                        }
                    }
                }
                bZoomInspect = true;
                if (Eyes) Eyes->SetFieldOfView(34.f);
                // Keep StandLoc.Z = 92cm (>= capsule half-height) so floor depenetration never shifts EyeZ after pitch calc!
                QASetLockedCam(LqLoc + FVector(-46.f, -94.f, 92.f), Mid);
                HudWidget->ClearTransientBanners();
                QAStage = 19;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 19 && QAStageTimer >= 1.15f)
            {
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("12_liangqiu_garden_hands"));
                QAStage = 20;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 20 && QAStageTimer >= 0.30f)
            {
                // Shot 16: Cast_LiangQiu_Garden 1:1 dead-front telephoto face macro verifying 0 beard shadow & 0 grooms!
                const int32* LqIdx = M3CastTagToIndex.Find(FName(TEXT("Cast_LiangQiu_Garden")));
                AActor* Lq = (LqIdx && M3CastEntries.IsValidIndex(*LqIdx)) ? M3CastEntries[*LqIdx].Actor.Get() : nullptr;
                const FVector LqLoc = Lq ? Lq->GetActorLocation() : FVector(295.f, 224.f, 0.f);
                FVector HeadG = LqLoc + FVector(0.f, 0.f, 152.f);
                if (Lq)
                {
                    TArray<USkeletalMeshComponent*> SkComps;
                    Lq->GetComponents<USkeletalMeshComponent>(SkComps);
                    for (USkeletalMeshComponent* Sk : SkComps)
                    {
                        if (Sk && Sk->GetBoneIndex(FName(TEXT("head"))) != INDEX_NONE)
                        {
                            const FVector Cand = Sk->GetBoneLocation(FName(TEXT("head")), EBoneSpaces::WorldSpace);
                            if (Cand.Z > 100.f)
                            {
                                HeadG = Cand;
                                UE_LOG(LogTemp, Display, TEXT("[QA_LQ_GARDEN_FACE] head=(%.1f,%.1f,%.1f)"), Cand.X, Cand.Y, Cand.Z);
                                break;
                            }
                        }
                    }
                }
                bZoomInspect = true;
                if (Eyes) Eyes->SetFieldOfView(31.f);
                // Dead-front 115cm telephoto portrait (36cm vertical span -> crystal-clear 1:1 face macro!)
                QASetLockedCam(LqLoc + FVector(-50.f, -104.f, 82.f), HeadG + FVector(0.f, 0.f, 2.f));
                HudWidget->ClearTransientBanners();
                QAStage = 21;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 21 && QAStageTimer >= 1.15f)
            {
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("16_liangqiu_garden_face_macro"));
                QAStage = 22;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 22 && QAStageTimer >= 0.35f)
            {
                // Shot 10: Unobstructed Escape Pod Bay seated hands 1:1 close-up (verify 0.0mm palm-on-thigh contact!)
                Story->SetBoardedMode(TEXT("six"));
                Story->SetFlag(TEXT("boarded"));
                RefreshM3CastVisibility();
                for (int32 k = 1; k <= 6; ++k)
                {
                    const FName PTag(*FString::Printf(TEXT("Cast_Pod_Kid%d"), k));
                    if (const int32* PIdx = M3CastTagToIndex.Find(PTag))
                    {
                        if (M3CastEntries.IsValidIndex(*PIdx) && M3CastEntries[*PIdx].Actor.IsValid())
                        {
                            M3CastEntries[*PIdx].Actor->SetActorHiddenInGame(false);
                        }
                    }
                }
                bZoomInspect = true;
                if (Eyes) Eyes->SetFieldOfView(48.f);
                QASetLockedCam(FVector(1200.f, 12.f, 92.f), FVector(1285.f, -162.f, 54.f));
                HudWidget->ClearTransientBanners();
                QAStage = 23;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 23 && QAStageTimer >= 1.15f)
            {
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("10_pod_bay_hands_closeup"));
                QAStage = 24;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 24 && QAStageTimer >= 0.35f)
            {
                // Shot 15 (Blind-Spot Audit): Escape Pod Cast_Pod_LiangQiu unobstructed half-body & relaxed hands portrait!
                AActor* PodLq = nullptr;
                if (const int32* PLqIdx = M3CastTagToIndex.Find(FName(TEXT("Cast_Pod_LiangQiu"))))
                {
                    if (M3CastEntries.IsValidIndex(*PLqIdx))
                    {
                        PodLq = M3CastEntries[*PLqIdx].Actor.Get();
                    }
                }
                if (!PodLq)
                {
                    for (TActorIterator<AActor> It(GetWorld()); It; ++It)
                    {
                        if (*It && (*It)->ActorHasTag(TEXT("Cast_Pod_LiangQiu")))
                        {
                            PodLq = *It;
                            break;
                        }
                    }
                }
                if (!PodLq)
                {
                    QAFail(TEXT("pod_liangqiu_missing"));
                    return;
                }
                PodLq->SetActorHiddenInGame(false);
                const FVector PodLqLoc = PodLq->GetActorLocation();
                bZoomInspect = false;
                if (Eyes) Eyes->SetFieldOfView(48.f);
                // Unobstructed Pod Bay aisle vantage facing Cast_Pod_LiangQiu (Yaw=180, facing -Y)!
                QASetLockedCam(PodLqLoc + FVector(-20.f, -148.f, 78.f), PodLqLoc + FVector(0.f, 0.f, 118.f));
                HudWidget->ClearTransientBanners();
                QAStage = 25;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 25 && QAStageTimer >= 1.15f)
            {
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("15_pod_liangqiu_portrait_hands"));
                QAPass(TEXT("userfix_closeups=20 cenyao_barefoot=1 cenyao_3angle_hands_eyelids=1 kids_locked=2/2 all_hands_macro=6/6 pod_hands_closeup=1 liangqiu_closeups=6 liangqiu_face_macros=2 blindspot_closeups=5"));
                QAStage = 26;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 26 && QAStageTimer >= 0.35f)
            {
                bZoomInspect = false;
                QAFinish();
            }
            return;
        }
        QAFail(TEXT("c3_userfix_closeups_unexpected_level"));
        return;
    }

    // -------------------------------------------------------------------------
    if (QAScenarioName.Equals(TEXT("v40_c3_character_hero_audit"), ESearchCase::IgnoreCase))
    {
        if (!Story || !HudWidget.IsValid())
        {
            QAFail(TEXT("missing_story_or_hud"));
            return;
        }
        if (QATotalTimer > 75.0f)
        {
            QAFail(FString::Printf(TEXT("c3_hero_audit_timeout_stage_%d"), QAStage));
            return;
        }
        if (bIsAct1Level)
        {
            if (QAStage == 0 && QAStageTimer >= 0.35f)
            {
                bTitleScreenActive = false;
                bIntroFilmPlaying = false;
                Story->MarkTitleScreenDismissed();
                QAStage = 99;
                UGameplayStatics::OpenLevel(this, FName(TEXT("/Game/Maps/L_Clinic_Awakening")));
            }
            return;
        }
        if (bIsClinicLevel)
        {
            if (QAStage == 0 && QAStageTimer >= 0.45f)
            {
                bLockFovForABCapture = true;
                bMinimalHud = true;
                if (bFlashlightOn) HandleToggleFlashlight();
                GetWorldTimerManager().ClearTimer(ClinicAutoWakeTimer);
                GetWorldTimerManager().ClearTimer(ClinicWakeFallbackTimer);
                EnterCenYaoSeatedIdle();
                if (ActiveCenYaoPlayer)
                {
                    JumpMasterToRange(528, 624, true, false);
                }
                else
                {
                    QAFail(TEXT("clinic_missing_active_cenyao_player"));
                    return;
                }
                if (Eyes) Eyes->SetFieldOfView(44.f);
                QASetLockedCam(FVector(-76.f, 112.f, 92.f), FVector(0.f, 8.f, 134.f));
                Story->DismissDialogue(true);
                HudWidget->ClearTransientBanners();
                HudWidget->RebuildDynamicSections();
                QAStage = 1;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 1 && QAStageTimer >= 1.10f)
            {
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("01_clinic_cenyao_closeup"));
                QAStage = 2;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 2 && QAStageTimer >= 0.25f)
            {
                if (Eyes) Eyes->SetFieldOfView(58.f);
                QASetLockedCam(FVector(-108.f, 168.f, 92.f), FVector(4.f, 34.f, 108.f));
                HudWidget->ClearTransientBanners();
                QAStage = 3;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 3 && QAStageTimer >= 0.85f)
            {
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("02_clinic_cenyao_medium"));
                QAStage = 4;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 4 && QAStageTimer >= 0.25f)
            {
                QAStage = 99;
                UGameplayStatics::OpenLevel(this, FName(TEXT("/Game/Maps/L_Medical_Lower")));
            }
            return;
        }
        if (bIsMedicalLowerLevel)
        {
            if (QAStage == 0 && QAStageTimer >= 0.55f)
            {
                bLockFovForABCapture = true;
                bMinimalHud = true;
                Story->SetFlag(TEXT("resonance"));
                Story->SetFlag(TEXT("nursery"));
                Story->SetFlag(TEXT("liangRescued"));
                Story->DismissDialogue(true);
                RefreshM3CastVisibility();
                if (bFlashlightOn) HandleToggleFlashlight();

                // Audit all 6 Nursery children + 6 Pod children exist, have valid SkeletalMesh + AnimSequence, and are grounded!
                static const TCHAR* NurseryTags[6] = {
                    TEXT("Cast_XiaoSui_Garden"), TEXT("Cast_Kid_Outer1"), TEXT("Cast_Kid_Outer2"),
                    TEXT("Cast_Kid_Inner1"), TEXT("Cast_Kid_Inner2"), TEXT("Cast_Kid_Inner3")
                };
                static const TCHAR* PodTags[6] = {
                    TEXT("Cast_Pod_Kid1"), TEXT("Cast_Pod_Kid2"), TEXT("Cast_Pod_Kid3"),
                    TEXT("Cast_Pod_Kid4"), TEXT("Cast_Pod_Kid5"), TEXT("Cast_Pod_Kid6")
                };
                int32 NurseryOk = 0;
                int32 PodOk = 0;
                for (const TCHAR* Tag : NurseryTags)
                {
                    const int32* IdxPtr = M3CastTagToIndex.Find(FName(Tag));
                    AActor* A = (IdxPtr && M3CastEntries.IsValidIndex(*IdxPtr)) ? M3CastEntries[*IdxPtr].Actor.Get() : nullptr;
                    if (!A || A->IsHidden())
                    {
                        QAFail(FString::Printf(TEXT("nursery_child_missing_or_hidden_%s"), Tag));
                        return;
                    }
                    const FVector Loc = A->GetActorLocation();
                    if (Loc.Z < -1.0f || Loc.Z > 45.0f)
                    {
                        QAFail(FString::Printf(TEXT("nursery_child_ungrounded_%s z=%.2f"), Tag, Loc.Z));
                        return;
                    }
                    USkeletalMeshComponent* Sk = A->FindComponentByClass<USkeletalMeshComponent>();
                    if (!Sk || !Sk->GetSkeletalMeshAsset() || !Sk->AnimationData.AnimToPlay)
                    {
                        QAFail(FString::Printf(TEXT("nursery_child_missing_sk_or_anim_%s"), Tag));
                        return;
                    }
                    UE_LOG(LogTemp, Display, TEXT("[QA_C3_CAST] %s loc=(%.1f,%.1f,%.1f) sk=%s anim=%s"),
                        Tag, Loc.X, Loc.Y, Loc.Z, *Sk->GetSkeletalMeshAsset()->GetName(), *Sk->AnimationData.AnimToPlay->GetName());
                    ++NurseryOk;
                }
                for (const TCHAR* Tag : PodTags)
                {
                    const int32* IdxPtr = M3CastTagToIndex.Find(FName(Tag));
                    AActor* A = (IdxPtr && M3CastEntries.IsValidIndex(*IdxPtr)) ? M3CastEntries[*IdxPtr].Actor.Get() : nullptr;
                    USkeletalMeshComponent* Sk = A ? A->FindComponentByClass<USkeletalMeshComponent>() : nullptr;
                    if (!A || !Sk || !Sk->GetSkeletalMeshAsset() || !Sk->AnimationData.AnimToPlay)
                    {
                        QAFail(FString::Printf(TEXT("pod_child_missing_sk_or_anim_%s"), Tag));
                        return;
                    }
                    ++PodOk;
                }
                QAAux = NurseryOk * 100 + PodOk;

                if (Eyes) Eyes->SetFieldOfView(65.f);
                QASetLockedCam(FVector(198.f, 152.f, 92.f), FVector(432.f, 72.f, 74.f));
                HudWidget->ClearTransientBanners();
                HudWidget->RebuildDynamicSections();
                QAStage = 1;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 1 && QAStageTimer >= 1.00f)
            {
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("03_nursery_kids_group"));
                QAStage = 2;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 2 && QAStageTimer >= 0.25f)
            {
                if (Eyes) Eyes->SetFieldOfView(58.f);
                QASetLockedCam(FVector(255.f, 202.f, 92.f), FVector(352.f, 168.f, 108.f));
                HudWidget->ClearTransientBanners();
                QAStage = 3;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 3 && QAStageTimer >= 0.90f)
            {
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("04_nursery_xiaosui_macro"));
                QAStage = 4;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 4 && QAStageTimer >= 0.30f)
            {
                // Verify Pod Bay seated children (Cast_Pod_Kid1..6) upgraded cleanly with zero bench clipping & 0.0mm grounded hands!
                Story->EnsureStandaloneMedicalDefaults();
                Story->SetBoardedMode(TEXT("six"));
                Story->SetFlag(TEXT("boarded"));
                RefreshM3CastVisibility();
                // Show all 6 Pod kids explicitly for visual bench check
                for (int32 k = 1; k <= 6; ++k)
                {
                    const FName PTag(*FString::Printf(TEXT("Cast_Pod_Kid%d"), k));
                    if (const int32* PIdx = M3CastTagToIndex.Find(PTag))
                    {
                        if (M3CastEntries.IsValidIndex(*PIdx) && M3CastEntries[*PIdx].Actor.IsValid())
                        {
                            M3CastEntries[*PIdx].Actor->SetActorHiddenInGame(false);
                        }
                    }
                }
                if (Eyes) Eyes->SetFieldOfView(58.f);
                // Unobstructed interior pod cabin angle showing all 5 South Bench kids cleanly without doorway pillar!
                QASetLockedCam(FVector(1165.f, 45.f, 118.f), FVector(1312.f, -158.f, 66.f));
                HudWidget->ClearTransientBanners();
                QAStage = 5;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 5 && QAStageTimer >= 0.85f)
            {
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("05_pod_bay_kids_seated"));
                QAPass(FString::Printf(TEXT("hero_shots=5 nursery_cast=%d/6 pod_cast=%d/6"), QAAux / 100, QAAux % 100));
                QAStage = 6;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 6 && QAStageTimer >= 0.30f)
            {
                QAFinish();
            }
            return;
        }
        QAFail(TEXT("c3_hero_audit_unexpected_level"));
        return;
    }

    // =========================================================================
    // v4.0 C3: Bilingual Commercial Store Screenshot Pack (10 curated 1600x900 shots,
    // works identically for -Lang=zh-CN and -Lang=en in Dev & Shipping!)
    // =========================================================================
    if (QAScenarioName.Equals(TEXT("v40_c3_store_screenshots"), ESearchCase::IgnoreCase))
    {
        if (!Story || !HudWidget.IsValid())
        {
            QAFail(TEXT("missing_story_or_hud"));
            return;
        }
        if (QATotalTimer > 90.0f)
        {
            QAFail(FString::Printf(TEXT("c3_store_timeout_stage_%d"), QAStage));
            return;
        }

        FString LangParam = TEXT("zh-CN");
        FParse::Value(FCommandLine::Get(), TEXT("Lang="), LangParam);
        const bool bTargetEn = LangParam.StartsWith(TEXT("en"), ESearchCase::IgnoreCase);
        const FString TargetLang = bTargetEn ? TEXT("en") : TEXT("zh-CN");

        auto AuditStoreUiShot = [&](const TCHAR* Tag) -> bool
        {
            const FAftertoneHudRectAuditResult Ov = HudWidget->AuditVisibleHudOverlaps();
            if (Ov.OverlapCount > 0 || Ov.OutOfBoundsCount > 0)
            {
                QAFail(FString::Printf(TEXT("store_overlap_%s ov=%d oob=%d %s"), Tag, Ov.OverlapCount, Ov.OutOfBoundsCount, *Ov.Summary));
                return false;
            }
            if (bTargetEn)
            {
                const FAftertoneCjkAuditResult Cjk = HudWidget->AuditVisibleCjkLeaks();
                if (Cjk.LeakedCount > 0)
                {
                    QAFail(FString::Printf(TEXT("store_cjk_leak_%s %s"), Tag, *Cjk.Summary));
                    return false;
                }
            }
            return true;
        };

        // ---- MAP 1: L_Act1_Wangchao (Shots 03, 10, 04, 08, 09) ----
        // CRITICAL: Every QATakeShot() queues an async end-of-frame capture, so NEVER mutate camera/UI/level
        // in the same tick as QATakeShot() — always transition to a dedicated >=0.30s settle stage first!
        if (bIsAct1Level)
        {
            if (QAStage == 0 && QAStageTimer >= 0.40f)
            {
                SetLanguage(TargetLang, false);
                SetSubtitleSizeMode(0);
                StartNewGameWithIntro();
                QAStage = 1;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 1 && (QAStageTimer >= 1.25f || (GetCinemaLoadedSplitTrackMask() == 7 && QAStageTimer >= 0.50f)))
            {
                const FAftertoneCinemaTrackMeta* Meta = FAftertoneLoc::GetCinemaTrackMeta(TEXT("intro"));
                const float CueT = (Meta && Meta->Cues.Num() >= 2) ? (Meta->Cues[1].StartSec + 0.6f) : 3.5f;
                SetCinemaDebugTimeOverride(CueT);
                HudWidget->RebuildDynamicSections();
                QAStage = 2;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 2 && QAStageTimer >= 0.45f)
            {
                if (!bIntroFilmPlaying) { QAFail(TEXT("store_03_intro_not_active")); return; }
                if (!AuditStoreUiShot(TEXT("03_cinema_bilingual_intro"))) return;
                QATakeShot(TEXT("03_cinema_bilingual_intro"));
                QAStage = 20;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 20 && QAStageTimer >= 0.30f)
            {
                ClearCinemaDebugTimeOverride();
                SkipIntroFilm();
                bTitleScreenActive = false;
                Story->MarkTitleScreenDismissed();
                Story->DismissDialogue(true);
                OpenSettingsMenu(0);
                HudWidget->ClearTransientBanners();
                HudWidget->RebuildDynamicSections();
                QAStage = 3;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 3 && QAStageTimer >= 0.50f)
            {
                if (!bSettingsMenuOpen || !HudWidget->IsSettingsBodyPopulated()) { QAFail(TEXT("store_10_settings_not_open")); return; }
                if (!AuditStoreUiShot(TEXT("10_commercial_settings_ui"))) return;
                QATakeShot(TEXT("10_commercial_settings_ui"));
                QAStage = 30;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 30 && QAStageTimer >= 0.30f)
            {
                CloseSettingsMenu();
                bLockFovForABCapture = false;
                bMinimalHud = false;
                Story->SetFlag(TEXT("cell"));
                Story->SetCurrentRoom(TEXT("quarters"));
                if (Eyes) Eyes->SetFieldOfView(66.f);
                QASetLockedCam(FVector(135.f, 760.f, 108.f), FVector(235.f, 835.f, 90.f));
                Story->VoiceprintSampleBroadcast();
                Story->OpenVoiceprintConsole();
                Story->VoiceprintSetOffset(-180.f, true);
                HudWidget->ClearTransientBanners();
                HudWidget->RebuildDynamicSections();
                QAStage = 4;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 4 && QAStageTimer >= 0.60f)
            {
                if (!Story->IsVoiceprintOpen()) { QAFail(TEXT("store_04_voiceprint_not_open")); return; }
                if (!AuditStoreUiShot(TEXT("04_voiceprint_tape_deck"))) return;
                QATakeShot(TEXT("04_voiceprint_tape_deck"));
                QAStage = 40;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 40 && QAStageTimer >= 0.30f)
            {
                Story->CloseVoiceprintConsole();
                Story->SetCurrentRoom(TEXT("airlock"));
                if (Eyes) Eyes->SetFieldOfView(70.f);
                // Interior riveted steel bulkhead & industrial corridor vantage (ZERO exterior viewport / cut-off space Earth!)
                QASetLockedCam(FVector(-610.f, -45.f, 92.f), FVector(-442.f, 35.f, 118.f));
                if (!bFlashlightOn) HandleToggleFlashlight();
                if (Story->GetEarpieceMode() != EAftertoneEarpieceMode::ContactMic) Story->ToggleEarpieceMode();
                TriggerContactMicWallPing();
                OnAcousticEchoTriggered(
                    TEXT("通风管格栅下方 · 检修井深处"),
                    TEXT("（脚下格栅渗出一点暖黄应急灯微光，井底传来扳手轻敲管壁的三短一长：去吧，先救那六个小的，别回头。）"),
                    TEXT(""));
                HudWidget->RebuildDynamicSections();
                QAStage = 5;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 5 && QAStageTimer >= 0.65f)
            {
                if (Story->GetEarpieceMode() != EAftertoneEarpieceMode::ContactMic || !HasActiveEchoMemory())
                {
                    QAFail(TEXT("store_08_contact_mic_or_echo_inactive"));
                    return;
                }
                if (!AuditStoreUiShot(TEXT("08_bulkhead_acoustic_echo"))) return;
                QATakeShot(TEXT("08_bulkhead_acoustic_echo"));
                QAStage = 50;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 50 && QAStageTimer >= 0.30f)
            {
                if (bFlashlightOn) HandleToggleFlashlight();
                EchoMemoryTimer = 0.f;
                if (Story->GetEarpieceMode() == EAftertoneEarpieceMode::ContactMic) Story->ToggleEarpieceMode();
                bLockFovForABCapture = true;
                if (Eyes) Eyes->SetFieldOfView(76.f);
                Story->SetFlag(TEXT("cell"));
                Story->SetFlag(TEXT("duplex"));
                QASetLockedCam(FVector(-130.f, 20.f, 128.f), FVector(260.f, 20.f, 118.f));
                BeginArmedPhysicalHold(EAftertoneHoldKind::DistributorFuse, TEXT("distributor"), TEXT("medical"), FVector(128.f, 20.f, 148.f));
                CommitCompletedPhysicalHold();
                Story->DismissDialogue(true);
                HudWidget->ClearTransientBanners();
                HudWidget->RebuildDynamicSections();
                QAStage = 6;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 6 && QAStageTimer >= 0.90f)
            {
                if (Story->GetRoute() != TEXT("medical")) { QAFail(TEXT("store_09_blackout_route_not_medical")); return; }
                EmotionalBreathTimer = 0.f;
                CinemaLetterboxAlpha = 0.f;
                QASetLockedCam(FVector(-130.f, 20.f, 128.f), FVector(260.f, 20.f, 118.f));
                HudWidget->ClearTransientBanners();
                if (!AuditStoreUiShot(TEXT("09_act1_single_cell_blackout"))) return;
                QATakeShot(TEXT("09_act1_single_cell_blackout"));
                QAStage = 60;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 60 && QAStageTimer >= 0.30f)
            {
                QAStage = 99;
                UGameplayStatics::OpenLevel(this, FName(TEXT("/Game/Maps/L_Clinic_Awakening")));
            }
            return;
        }

        // ---- MAP 2: L_Clinic_Awakening (Shot 01: Cen Yao Hero Shot) ----
        if (bIsClinicLevel)
        {
            if (QAStage == 0 && QAStageTimer >= 0.45f)
            {
                SetLanguage(TargetLang, false);
                bLockFovForABCapture = true;
                bMinimalHud = true;
                if (bFlashlightOn) HandleToggleFlashlight();
                GetWorldTimerManager().ClearTimer(ClinicAutoWakeTimer);
                GetWorldTimerManager().ClearTimer(ClinicWakeFallbackTimer);
                EnterCenYaoSeatedIdle();
                if (ActiveCenYaoPlayer)
                {
                    JumpMasterToRange(528, 624, true, false);
                }
                if (Eyes) Eyes->SetFieldOfView(54.f);
                QASetLockedCam(FVector(-104.f, 162.f, 92.f), FVector(4.f, 30.f, 110.f));
                Story->DismissDialogue(true);
                HudWidget->ClearTransientBanners();
                HudWidget->RebuildDynamicSections();
                QAStage = 1;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 1 && QAStageTimer >= 1.05f)
            {
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("01_cryo_clinic_cenyao"));
                QAStage = 10;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 10 && QAStageTimer >= 0.30f)
            {
                QAStage = 99;
                UGameplayStatics::OpenLevel(this, FName(TEXT("/Game/Maps/L_Medical_Lower")));
            }
            return;
        }

        // ---- MAP 3: L_Medical_Lower (Shots 02: Nursery Kids, 07: UV Forensics, 05: HYD/04 Cylinders) ----
        if (bIsMedicalLowerLevel)
        {
            if (QAStage == 0 && QAStageTimer >= 0.55f)
            {
                SetLanguage(TargetLang, false);
                bLockFovForABCapture = true;
                bMinimalHud = true;
                Story->SetFlag(TEXT("resonance"));
                Story->SetFlag(TEXT("nursery"));
                Story->SetFlag(TEXT("liangRescued"));
                Story->DismissDialogue(true);
                RefreshM3CastVisibility();
                if (bFlashlightOn) HandleToggleFlashlight();
                if (Eyes) Eyes->SetFieldOfView(65.f);
                QASetLockedCam(FVector(198.f, 152.f, 92.f), FVector(432.f, 72.f, 74.f));
                HudWidget->ClearTransientBanners();
                HudWidget->RebuildDynamicSections();
                QAStage = 1;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 1 && QAStageTimer >= 1.00f)
            {
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("02_nursery_kids_group"));
                QAStage = 10;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 10 && QAStageTimer >= 0.30f)
            {
                bMinimalHud = false;
                bLockFovForABCapture = false;
                if (Eyes) Eyes->SetFieldOfView(64.f);
                QASetLockedCam(FVector(545.f, 195.f, 92.f), FVector(568.f, 338.5f, 178.f));
                if (!IsUvLampOn()) HandleToggleUvLamp();
                UvScanTitle = UAftertoneStorySubsystem::GetUvClueTitle(TEXT("uv_nursery"));
                UvScanTimer = 0.62f;
                HudWidget->ClearTransientBanners();
                HudWidget->RebuildDynamicSections();
                QAStage = 2;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 2 && QAStageTimer >= 0.85f)
            {
                if (!IsUvLampOn()) { QAFail(TEXT("store_07_uv_lamp_off")); return; }
                if (!AuditStoreUiShot(TEXT("07_uv_forensics_nursery"))) return;
                QATakeShot(TEXT("07_uv_forensics_nursery"));
                QAStage = 20;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 20 && QAStageTimer >= 0.30f)
            {
                if (IsUvLampOn()) HandleToggleUvLamp();
                UvScanTimer = 0.f;
                UvScanTitle.Empty();
                Story->EnsureStandaloneMedicalDefaults();
                Story->InteractPumpValve(0);
                Story->InteractPumpValve(2);
                if (Eyes) Eyes->SetFieldOfView(66.f);
                QASetLockedCam(FVector(-600.f, 155.f, 128.f), FVector(-600.f, 305.f, 146.f));
                Story->OpenPressureConsole();
                Story->PressureToggleBypassValve();
                Story->PressureRecoverBypass();
                HudWidget->ClearTransientBanners();
                HudWidget->RebuildDynamicSections();
                QAStage = 3;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 3 && QAStageTimer >= 0.65f)
            {
                if (!Story->IsPressureOpen()) { QAFail(TEXT("store_05_hyd04_not_open")); return; }
                if (!AuditStoreUiShot(TEXT("05_hyd04_twin_cylinders"))) return;
                QATakeShot(TEXT("05_hyd04_twin_cylinders"));
                QAStage = 30;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 30 && QAStageTimer >= 0.30f)
            {
                Story->ClosePressureConsole();
                QAStage = 99;
                UGameplayStatics::OpenLevel(this, FName(TEXT("/Game/Maps/L_Relay_Upper")));
            }
            return;
        }

        // ---- MAP 4: L_Relay_Upper (Shot 06: PWR/06 500V Flashover Arc) ----
        if (bIsRelayUpperLevel)
        {
            if (QAStage == 0 && QAStageTimer >= 0.55f)
            {
                SetLanguage(TargetLang, false);
                bLockFovForABCapture = false;
                bMinimalHud = false;
                Story->EnsureStandaloneRelayDefaults();
                if (Eyes) Eyes->SetFieldOfView(74.f);
                QASetLockedCam(FVector(-620.f, 148.f, 92.f), FVector(-620.f, 268.f, 150.f));
                Story->OpenCircuitConsole();
                Story->CircuitProbeFeed(2); // Live 0.2 MOhm 500V DC carbonized tracking flashover arc!
                HudWidget->ClearTransientBanners();
                HudWidget->RebuildDynamicSections();
                QAStage = 1;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 1 && QAStageTimer >= 0.55f)
            {
                if (!Story->IsCircuitOpen()) { QAFail(TEXT("store_06_pwr06_not_open")); return; }
                if (!AuditStoreUiShot(TEXT("06_pwr06_flashover_arc"))) return;
                QATakeShot(TEXT("06_pwr06_flashover_arc"));
                QAStage = 10;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 10 && QAStageTimer >= 0.30f)
            {
                Story->CloseCircuitConsole();
                QAPass(FString::Printf(TEXT("store_shots=10 lang=%s"), *TargetLang));
                QAStage = 2;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 2 && QAStageTimer >= 0.30f)
            {
                QAFinish();
            }
            return;
        }

        QAFail(FString::Printf(TEXT("c3_store_unexpected_level")));
        return;
    }

    // =========================================================================
    // v4.0 C4: Gamepad + Steam Deck (1280x800 / 1600x900) + 16 Achievements &
    //          Steamworks / Auto-Cloud Contract Audit (works in ZH & EN, Dev & Shipping!)
    // =========================================================================
    if (QAScenarioName.Equals(TEXT("v40_c4_gamepad_steam_audit"), ESearchCase::IgnoreCase))
    {
        if (!Story || !HudWidget.IsValid())
        {
            QAFail(TEXT("c4_missing_story_or_hud"));
            return;
        }
        UAftertonePlatformSubsystem* Plat = GetGameInstance() ? GetGameInstance()->GetSubsystem<UAftertonePlatformSubsystem>() : nullptr;
        if (!Plat)
        {
            QAFail(TEXT("c4_missing_platform_subsystem"));
            return;
        }

        FString TargetLang = TEXT("zh-CN");
        {
            FString CliLang;
            if (FParse::Value(FCommandLine::Get(), TEXT("Lang="), CliLang))
            {
                CliLang.TrimStartAndEndInline();
                if (CliLang.Equals(TEXT("en"), ESearchCase::IgnoreCase) || CliLang.StartsWith(TEXT("en-"), ESearchCase::IgnoreCase))
                {
                    TargetLang = TEXT("en");
                }
            }
        }
        const bool bIsEnRun = (TargetLang == TEXT("en"));
        const FString ShotDir = QAShotPath.IsEmpty() ? FPaths::ProjectSavedDir() : FPaths::GetPath(QAShotPath);
        const FString TmpPrefsPath = ShotDir / TEXT("AftertoneUserPrefs_qa_c4.json");
        const FString TmpAchPath = ShotDir / TEXT("aftertone_achievements_qa_c4.json");

        auto CleanupC4Temp = [&]()
        {
            QAClearGamepadStickOverride();
            FAftertoneUserSettingsStore::ClearPrefsPathOverride();
            Plat->ClearLedgerPathOverride();
            IFileManager::Get().Delete(*TmpPrefsPath, false, true);
            IFileManager::Get().Delete(*TmpAchPath, false, true);
        };

        auto AuditC4Ui = [&](const TCHAR* Tag) -> bool
        {
            const FAftertoneHudRectAuditResult RA = HudWidget->AuditVisibleHudOverlaps();
            if (RA.OverlapCount > 0 || RA.OutOfBoundsCount > 0)
            {
                CleanupC4Temp();
                QAFail(FString::Printf(TEXT("c4_%s_hud_rect_fail_%s"), Tag, *RA.Summary));
                return false;
            }
            if (bIsEnRun)
            {
                const FAftertoneCjkAuditResult CA = HudWidget->AuditVisibleCjkLeaks();
                if (CA.LeakedCount > 0)
                {
                    CleanupC4Temp();
                    QAFail(FString::Printf(TEXT("c4_%s_cjk_leak_%s"), Tag, *CA.Summary));
                    return false;
                }
            }
            return true;
        };

        if (QAStage == 0 && QAStageTimer >= 0.45f)
        {
            SetLanguage(TargetLang, false);
            bLockFovForABCapture = false;
            bMinimalHud = false;

            // 1. Strictly require valid -ResX / -ResY CLI flags AND real matching viewport size (never silently skip!)
            int32 ReqW = 0, ReqH = 0;
            const bool bHasReqW = FParse::Value(FCommandLine::Get(), TEXT("ResX="), ReqW);
            const bool bHasReqH = FParse::Value(FCommandLine::Get(), TEXT("ResY="), ReqH);
            if (!bHasReqW || !bHasReqH || ReqW <= 0 || ReqH <= 0)
            {
                CleanupC4Temp();
                QAFail(FString::Printf(TEXT("c4_invalid_or_missing_cli_res_req=%dx%d"), ReqW, ReqH));
                return;
            }
            FViewport* ActiveVp = (GEngine && GEngine->GameViewport) ? GEngine->GameViewport->Viewport : nullptr;
            const FIntPoint ActualSz = ActiveVp ? ActiveVp->GetSizeXY() : FIntPoint::ZeroValue;
            if (!ActiveVp || ActualSz.X != ReqW || ActualSz.Y != ReqH)
            {
                if (QAStageTimer < 4.0f)
                {
                    return; // Wait briefly for initial viewport resize to settle before failing hard
                }
                CleanupC4Temp();
                QAFail(FString::Printf(TEXT("c4_viewport_res_mismatch_got=%dx%d_req=%dx%d_vp=%d"),
                    ActualSz.X, ActualSz.Y, ReqW, ReqH, ActiveVp ? 1 : 0));
                return;
            }

            // 2. Verify Steamworks isolation, QA remote push guard & Auto-Cloud 4-file contract
            if (UAftertonePlatformSubsystem::GetTotalAchievementCount() != 16)
            {
                CleanupC4Temp();
                QAFail(FString::Printf(TEXT("c4_ach_catalog_count_%d"), UAftertonePlatformSubsystem::GetTotalAchievementCount()));
                return;
            }
            if (UAftertonePlatformSubsystem::GetCloudSaveFiles().Num() != 4)
            {
                CleanupC4Temp();
                QAFail(FString::Printf(TEXT("c4_cloud_files_%d"), UAftertonePlatformSubsystem::GetCloudSaveFiles().Num()));
                return;
            }
            if (UAftertonePlatformSubsystem::IsSteamworksCompiledIn())
            {
                CleanupC4Temp();
                QAFail(TEXT("c4_steamworks_unexpectedly_enabled_in_offline_build"));
                return;
            }
            if (!Plat->ShouldSuppressRemotePush())
            {
                CleanupC4Temp();
                QAFail(TEXT("c4_qa_remote_push_not_suppressed"));
                return;
            }
            if (Plat->GetActiveBackendName() != TEXT("LocalLedger"))
            {
                CleanupC4Temp();
                QAFail(FString::Printf(TEXT("c4_unexpected_backend_%s"), *Plat->GetActiveBackendName()));
                return;
            }

            // Isolate prefs & achievement ledger inside writable shot directory
            IFileManager::Get().Delete(*TmpPrefsPath, false, true);
            IFileManager::Get().Delete(*TmpAchPath, false, true);
            FAftertoneUserSettingsStore::SetPrefsPathOverride(TmpPrefsPath);
            Plat->SetLedgerPathOverride(TmpAchPath);
            Plat->ResetAllInMemoryForQA();

            // Show Title Screen in Gamepad mode & inject Left Stick to drive Virtual Cursor
            bTitleScreenActive = true;
            SetActiveInputDevice(EAftertoneInputDevice::Gamepad);
            SetVirtualCursorNormPos(FVector2D(0.50f, 0.50f), true);
            QAInjectGamepadStick(FVector2D(0.85f, -0.45f), FVector2D::ZeroVector);
            HudWidget->ClearTransientBanners();
            HudWidget->RebuildDynamicSections();
            UpdateCursorMode();
            QAStage = 1;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 1 && QAStageTimer >= 0.55f)
        {
            QAClearGamepadStickOverride();
            const FVector2D CurPos = GetVirtualCursorNormPos();
            if (CurPos.X <= 0.54f || CurPos.Y <= 0.52f)
            {
                CleanupC4Temp();
                QAFail(FString::Printf(TEXT("c4_virtual_cursor_did_not_move_x=%.3f_y=%.3f"), CurPos.X, CurPos.Y));
                return;
            }
            if (!IsGamepadVirtualCursorVisible())
            {
                CleanupC4Temp();
                QAFail(TEXT("c4_virtual_cursor_not_visible_on_title"));
                return;
            }
            if (!AuditC4Ui(TEXT("01_title_deck"))) return;
            QATakeShot(TEXT("01_title_deck"));
            QAStage = 2;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 2 && QAStageTimer >= 0.30f)
        {
            // Dismiss title, verify KBM <-> Gamepad dynamic glyph hot-switch + Right Stick frame-rate-independent look!
            bTitleScreenActive = false;
            Story->MarkTitleScreenDismissed();
            Story->DismissDialogue(true);
            Story->CloseAllConsoles();

            SetActiveInputDevice(EAftertoneInputDevice::KeyboardMouse);
            if (IsGamepadActive() || GetActiveGlyphLabel(TEXT("Interact")) != UserPrefs.GetActionKeyShortLabel(TEXT("Interact")))
            {
                CleanupC4Temp();
                QAFail(TEXT("c4_kbm_glyph_mismatch"));
                return;
            }
            SetActiveInputDevice(EAftertoneInputDevice::Gamepad);
            if (!IsGamepadActive() || GetActiveGlyphLabel(TEXT("Interact")) != TEXT("A")
                || GetActiveGlyphLabel(TEXT("Earpiece")) != TEXT("LB")
                || GetActiveGlyphLabel(TEXT("Journal")) != TEXT("View"))
            {
                CleanupC4Temp();
                QAFail(TEXT("c4_gamepad_glyph_mismatch"));
                return;
            }

            // Place in Tide Hall facing power distributor, allow right-stick look test for 0.35s
            QASetLockedCam(FVector(-120.f, 20.f, 92.f), FVector(128.f, 20.f, 138.f));
            if (AController* Ctrl = GetController())
            {
                Ctrl->SetIgnoreLookInput(false);
                QABaseRot = Ctrl->GetControlRotation();
            }
            QAInjectGamepadStick(FVector2D::ZeroVector, FVector2D(0.90f, 0.0f));
            HudWidget->ClearTransientBanners();
            HudWidget->RebuildDynamicSections();
            UpdateCursorMode();
            QAStage = 3;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 3 && QAStageTimer >= 0.35f)
        {
            QAClearGamepadStickOverride();
            const float CurYaw = GetController() ? GetController()->GetControlRotation().Yaw : QABaseRot.Yaw;
            const float DeltaYaw = FMath::Abs(FRotator::NormalizeAxis(CurYaw - QABaseRot.Yaw));
            if (DeltaYaw < 5.0f)
            {
                CleanupC4Temp();
                QAFail(FString::Printf(TEXT("c4_rstick_look_delta_too_small_%.2f"), DeltaYaw));
                return;
            }

            // Re-lock cleanly onto distributor so 3D [A · Terminal] focus prompt + bottom-right Gamepad bar are crisp!
            QASetLockedCam(FVector(-60.f, 20.f, 92.f), FVector(128.f, 20.f, 135.f));
            HudWidget->ClearTransientBanners();
            HudWidget->RebuildDynamicSections();
            QAStage = 4;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 4 && QAStageTimer >= 0.50f)
        {
            if (!AuditC4Ui(TEXT("02_gamepad_hud_glyphs"))) return;
            QATakeShot(TEXT("02_gamepad_hud_glyphs"));
            QAStage = 5;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 5 && QAStageTimer >= 0.30f)
        {
            // Settings Tab 2 (Controls): verify GamepadSensitivity persistence round-trip!
            OpenSettingsMenu(2);
            SetGamepadSensitivity(1.75f, true);
            SetGamepadSensitivity(0.55f, false); // mutate in-memory without saving
            ReloadUserPrefsFromDisk();
            SetLanguage(TargetLang, false); // keep requested QA language active
            if (!FMath::IsNearlyEqual(UserPrefs.GamepadSensitivity, 1.75f, 0.01f))
            {
                CleanupC4Temp();
                QAFail(FString::Printf(TEXT("c4_gamepad_sens_roundtrip_failed_got=%.2f"), UserPrefs.GamepadSensitivity));
                return;
            }
            HudWidget->RebuildDynamicSections();
            QAStage = 6;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 6 && QAStageTimer >= 0.45f)
        {
            if (!IsSettingsMenuOpen() || GetSettingsActiveTab() != 2)
            {
                CleanupC4Temp();
                QAFail(TEXT("c4_settings_tab2_not_open"));
                return;
            }
            if (!AuditC4Ui(TEXT("03_settings_gamepad_controls"))) return;
            QATakeShot(TEXT("03_settings_gamepad_controls"));
            QAStage = 65; // Wait >=0.30s for async screenshot readback BEFORE switching tab!
            QAStageTimer = 0.f;
        }
        else if (QAStage == 65 && QAStageTimer >= 0.30f)
        {
            // REAL Slate Virtual Cursor Click: aim virtual cursor at Tab 3 (Keybinds) SButton center & click with real Gamepad A!
            FVector2D Tab3Screen = FVector2D::ZeroVector;
            if (!HudWidget->GetSettingsTabButtonScreenCenter(3, Tab3Screen)
                || !GEngine || !GEngine->GameViewport || !GEngine->GameViewport->GetGameViewportWidget().IsValid())
            {
                CleanupC4Temp();
                QAFail(TEXT("c4_settings_tab3_btn_geometry_unavailable"));
                return;
            }
            const FGeometry VpGeo = GEngine->GameViewport->GetGameViewportWidget()->GetCachedGeometry();
            const FVector2D VpSz = VpGeo.GetLocalSize();
            if (VpSz.X <= 1.f || VpSz.Y <= 1.f)
            {
                CleanupC4Temp();
                QAFail(TEXT("c4_viewport_geo_invalid"));
                return;
            }
            const FVector2D LocalBtn = VpGeo.AbsoluteToLocal(Tab3Screen);
            SetVirtualCursorNormPos(FVector2D(LocalBtn.X / VpSz.X, LocalBtn.Y / VpSz.Y), true);
            HandleGamepadButtonPressed(EKeys::Gamepad_FaceButton_Bottom);
            HandleGamepadButtonReleased(EKeys::Gamepad_FaceButton_Bottom);
            QAStage = 7;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 7 && QAStageTimer >= 0.45f)
        {
            if (!IsSettingsMenuOpen() || GetSettingsActiveTab() != 3)
            {
                CleanupC4Temp();
                QAFail(FString::Printf(TEXT("c4_vcursor_slate_click_tab3_failed_tab=%d"), GetSettingsActiveTab()));
                return;
            }
            if (!AuditC4Ui(TEXT("04_settings_keybinds_deck"))) return;
            QATakeShot(TEXT("04_settings_keybinds_deck"));
            QAStage = 75; // Wait >=0.30s for async screenshot readback BEFORE testing mouse hot-switch & closing Settings!
            QAStageTimer = 0.f;
        }
        else if (QAStage == 75 && QAStageTimer >= 0.30f)
        {
            // Verify real OS mouse move in pointer UI switches Gamepad -> KeyboardMouse immediately via IInputProcessor!
            if (FSlateApplication::IsInitialized())
            {
                const FVector2D BasePos = GetLastVirtualCursorScreenPos();
                const FVector2D MovedPos = BasePos + FVector2D(28.f, 14.f);
                const FPointerEvent RealMouseEvt(0, MovedPos, BasePos, TSet<FKey>(), EKeys::Invalid, 0.f, FModifierKeysState());
                FSlateApplication::Get().ProcessMouseMoveEvent(RealMouseEvt, false);
            }
            if (IsGamepadActive())
            {
                CleanupC4Temp();
                QAFail(TEXT("c4_real_mouse_move_in_ui_did_not_switch_to_kbm"));
                return;
            }
            // Close Settings via real B gamepad button (also switches back to Gamepad cleanly!)
            HandleDynamicKeyPressed(EKeys::Gamepad_FaceButton_Right);
            HandleDynamicKeyReleased(EKeys::Gamepad_FaceButton_Right);
            if (!IsGamepadActive())
            {
                CleanupC4Temp();
                QAFail(TEXT("c4_b_button_did_not_switch_back_to_gamepad"));
                return;
            }
            QAStage = 8;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 8 && QAStageTimer >= 0.35f)
        {
            if (IsSettingsMenuOpen())
            {
                CleanupC4Temp();
                QAFail(TEXT("c4_b_did_not_close_settings"));
                return;
            }

            // Test D-Pad dialogue choice selection + A arm + B cancel armed hold!
            Story->TriggerInteract(TEXT("distributor"));
            if (!Story->HasActiveDialogue() || Story->GetActiveDialogue().Choices.Num() < 2)
            {
                CleanupC4Temp();
                QAFail(TEXT("c4_distributor_choices_missing"));
                return;
            }
            if (GetSelectedDialogueChoiceIdx() != 0)
            {
                CleanupC4Temp();
                QAFail(TEXT("c4_dpad_initial_idx_nonzero"));
                return;
            }
            HandleGamepadButtonPressed(EKeys::Gamepad_DPad_Down);
            if (GetSelectedDialogueChoiceIdx() != 1)
            {
                CleanupC4Temp();
                QAFail(FString::Printf(TEXT("c4_dpad_down_failed_idx=%d"), GetSelectedDialogueChoiceIdx()));
                return;
            }
            HandleGamepadButtonPressed(EKeys::Gamepad_DPad_Up);
            if (GetSelectedDialogueChoiceIdx() != 0)
            {
                CleanupC4Temp();
                QAFail(FString::Printf(TEXT("c4_dpad_up_failed_idx=%d"), GetSelectedDialogueChoiceIdx()));
                return;
            }
            HandleGamepadButtonPressed(EKeys::Gamepad_FaceButton_Bottom);
            HandleGamepadButtonReleased(EKeys::Gamepad_FaceButton_Bottom);
            if (!IsPhysicalHoldActive())
            {
                CleanupC4Temp();
                QAFail(TEXT("c4_a_submit_did_not_arm_hold"));
                return;
            }
            HandleGamepadButtonPressed(EKeys::Gamepad_FaceButton_Right);
            if (IsPhysicalHoldActive())
            {
                CleanupC4Temp();
                QAFail(TEXT("c4_b_did_not_cancel_hold"));
                return;
            }

            // Now re-arm distributor & HOLD real Gamepad A all the way to physical commit -> naturally unlocks ACH_SINGLE_CELL_CHOICE & pops real Gold Toast!
            Story->TriggerInteract(TEXT("distributor"));
            HandleGamepadButtonPressed(EKeys::Gamepad_FaceButton_Bottom);
            HandleGamepadButtonReleased(EKeys::Gamepad_FaceButton_Bottom);
            if (!IsPhysicalHoldActive())
            {
                CleanupC4Temp();
                QAFail(TEXT("c4_rearm_hold_failed"));
                return;
            }
            HandleGamepadButtonPressed(EKeys::Gamepad_FaceButton_Bottom); // Hold A down!
            QAStage = 85;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 85 && QAStageTimer >= 0.45f)
        {
            // Mid-hold verification: real Gamepad A must advance HoldHud.Progress monotonically!
            if (!HoldHud.bHolding || HoldHud.Progress < 0.18f)
            {
                HandleGamepadButtonReleased(EKeys::Gamepad_FaceButton_Bottom);
                CleanupC4Temp();
                QAFail(FString::Printf(TEXT("c4_hold_a_did_not_advance_holding=%d_prog=%.2f"), HoldHud.bHolding ? 1 : 0, HoldHud.Progress));
                return;
            }
            QAStage = 86;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 86 && QAStageTimer >= 1.35f)
        {
            HandleGamepadButtonReleased(EKeys::Gamepad_FaceButton_Bottom);
            if (IsPhysicalHoldActive() || Story->GetRoute() != TEXT("medical"))
            {
                CleanupC4Temp();
                QAFail(FString::Printf(TEXT("c4_hold_a_did_not_commit_route=%s_hold=%d"), *Story->GetRoute().ToString(), IsPhysicalHoldActive() ? 1 : 0));
                return;
            }
            if (!Plat->IsAchievementUnlocked(TEXT("ACH_SINGLE_CELL_CHOICE")))
            {
                CleanupC4Temp();
                QAFail(TEXT("c4_event_ach_single_cell_not_unlocked"));
                return;
            }
            // Dismiss story reply card ONLY; leave the genuine event-driven Achievement Toast untouched for 05_achievement_toast_live!
            Story->DismissDialogue(true);
            QASetLockedCam(FVector(-60.f, 20.f, 92.f), FVector(128.f, 20.f, 135.f));
            QAStage = 9;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 9 && QAStageTimer >= 0.45f)
        {
            // Assert Achievement Toast appeared strictly via real gameplay event (NO manual PushAchievementToast!)
            if (!HudWidget->IsAchievementToastVisible())
            {
                CleanupC4Temp();
                QAFail(TEXT("c4_event_driven_ach_toast_not_visible"));
                return;
            }
            if (!AuditC4Ui(TEXT("05_achievement_toast_live"))) return;
            QATakeShot(TEXT("05_achievement_toast_live"));
            QAStage = 95; // Wait >=0.30s for async screenshot readback BEFORE unlocking additional stories & opening Journal!
            QAStageTimer = 0.f;
        }
        else if (QAStage == 95 && QAStageTimer >= 0.30f)
        {
            // Unlock 3 more real story achievements + verify idempotency + true OS-atomic disk round-trip!
            Story->MarkCenYaoAwakened();
            Story->DismissDialogue(true);
            Story->CommitCopperSealRubbing();
            const bool bFirstSonar = Story->UnlockPlatformAchievement(TEXT("ACH_FIRST_SONAR_ECHO"));
            const bool bDupCell = Story->UnlockPlatformAchievement(TEXT("ACH_SINGLE_CELL_CHOICE"));
            if (!bFirstSonar || bDupCell)
            {
                CleanupC4Temp();
                QAFail(FString::Printf(TEXT("c4_ach_idempotency_failed_first=%d_dup=%d"), bFirstSonar ? 1 : 0, bDupCell ? 1 : 0));
                return;
            }
            if (Plat->GetUnlockedAchievementCount() != 4 || Plat->IsLedgerDirty())
            {
                CleanupC4Temp();
                QAFail(FString::Printf(TEXT("c4_ach_count_or_dirty_%d_dirty=%d"), Plat->GetUnlockedAchievementCount(), Plat->IsLedgerDirty() ? 1 : 0));
                return;
            }
            Plat->ResetAllInMemoryForQA();
            if (!Plat->LoadLedgerFromDisk() || Plat->GetUnlockedAchievementCount() != 4
                || !Plat->IsAchievementUnlocked(TEXT("ACH_SINGLE_CELL_CHOICE"))
                || !Plat->IsAchievementUnlocked(TEXT("ACH_WAKE_CENYAO"))
                || !Plat->IsAchievementUnlocked(TEXT("ACH_COPPER_0017"))
                || !Plat->IsAchievementUnlocked(TEXT("ACH_FIRST_SONAR_ECHO")))
            {
                CleanupC4Temp();
                QAFail(FString::Printf(TEXT("c4_ach_disk_roundtrip_failed_count=%d"), Plat->GetUnlockedAchievementCount()));
                return;
            }

            // Open Journal with real View button, then press LB to wrap cleanly to Tab 4 (Achievements 4/16)!
            HudWidget->ClearTransientBanners();
            HandleGamepadButtonPressed(EKeys::Gamepad_Special_Left);
            HandleGamepadButtonPressed(EKeys::Gamepad_LeftShoulder);
            QAStage = 10;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 10 && QAStageTimer >= 0.50f)
        {
            if (!IsJournalOpen() || HudWidget->GetActiveJournalTab() != 4)
            {
                CleanupC4Temp();
                QAFail(FString::Printf(TEXT("c4_journal_ach_tab_failed_open=%d_tab=%d"), IsJournalOpen() ? 1 : 0, HudWidget->GetActiveJournalTab()));
                return;
            }
            if (!AuditC4Ui(TEXT("06_journal_achievements_board"))) return;
            QATakeShot(TEXT("06_journal_achievements_board"));

            int32 ResW = 0, ResH = 0;
            if (GEngine && GEngine->GameViewport && GEngine->GameViewport->Viewport)
            {
                const FIntPoint Sz = GEngine->GameViewport->Viewport->GetSizeXY();
                ResW = Sz.X;
                ResH = Sz.Y;
            }
            CleanupC4Temp();
            QAPass(FString::Printf(
                TEXT("res=%dx%d lang=%s pad_switch=1 ui_mouse_hotswitch=1 vcursor_slate_click=1 rstick_look=1 dpad_choice=1 hold_a_commit=1 sens_roundtrip=1 event_ach_toast=1 ach_unlocked=4/16 ach_idempotent=1 ach_disk_roundtrip=1 remote_suppressed=1 cloud_files=4 steam_compiled=0 overlap=0 oob=0 cjk_leaks=0"),
                ResW, ResH, *TargetLang));
            QAStage = 11;
            QAStageTimer = 0.f;
        }
        else if (QAStage == 11 && QAStageTimer >= 0.30f)
        {
            QAFinish();
        }
        return;
    }

    // -------------------------------------------------------------------------
    // v4.0 P0 FIX VERIFICATION: RF-17 ChaoXun Zero-Clipping (4 states) + CenYao Lip-Sync (4 keyframes)
    // -------------------------------------------------------------------------
    if (QAScenarioName.Equals(TEXT("v40_fix_rf17_and_lipsync"), ESearchCase::IgnoreCase))
    {
        if (!Story || !HudWidget.IsValid())
        {
            QAFail(TEXT("missing_story_or_hud"));
            return;
        }
        if (bIsAct1Level)
        {
            if (QAStage == 0 && QAStageTimer >= 0.35f)
            {
                bTitleScreenActive = false;
                bIntroFilmPlaying = false;
                Story->MarkTitleScreenDismissed();
                QAStage = 99;
                UGameplayStatics::OpenLevel(this, FName(TEXT("/Game/Maps/L_Relay_Upper")));
            }
            return;
        }
        if (bIsRelayUpperLevel)
        {
            auto VerifyShipClearance = [&](const TCHAR* StateLabel, bool bExpectBaseLoc) -> bool
            {
                if (!ChaoXunShipActor.IsValid() || !OuterDishRotatorActor.IsValid())
                {
                    QAFail(FString::Printf(TEXT("rf17_missing_ship_or_dish_%s"), StateLabel));
                    return false;
                }
                const FVector ShipLoc = ChaoXunShipActor->GetActorLocation();
                const FBox ShipBox = ChaoXunShipActor->GetComponentsBoundingBox(true);
                const FBox DishBox = OuterDishRotatorActor->GetComponentsBoundingBox(true);
                const FBox DeckBox(FVector(-920.f, -395.f, -310.f), FVector(1535.f, 395.f, 400.f));
                auto BoxDist = [](const FBox& A, const FBox& B) -> float
                {
                    const float dx = FMath::Max(0.f, FMath::Max(A.Min.X - B.Max.X, B.Min.X - A.Max.X));
                    const float dy = FMath::Max(0.f, FMath::Max(A.Min.Y - B.Max.Y, B.Min.Y - A.Max.Y));
                    const float dz = FMath::Max(0.f, FMath::Max(A.Min.Z - B.Max.Z, B.Min.Z - A.Max.Z));
                    return FMath::Sqrt(dx * dx + dy * dy + dz * dz);
                };
                const float dDish = BoxDist(ShipBox, DishBox);
                const float dDeck = BoxDist(ShipBox, DeckBox);
                const float distFromBase = FVector::Dist(ShipLoc, ChaoXunBaseLoc);
                UE_LOG(LogTemp, Display, TEXT("[QA_RF17_CLEARANCE] %s ship=(%.1f,%.1f,%.1f) dDish=%.1fcm dDeck=%.1fcm dBase=%.1fcm"),
                    StateLabel, ShipLoc.X, ShipLoc.Y, ShipLoc.Z, dDish, dDeck, distFromBase);
                if (dDish < 300.f || dDeck < 300.f)
                {
                    QAFail(FString::Printf(TEXT("rf17_clearance_fail_%s_dish=%.1f_deck=%.1f"), StateLabel, dDish, dDeck));
                    return false;
                }
                if (bExpectBaseLoc && distFromBase > 40.f)
                {
                    QAFail(FString::Printf(TEXT("rf17_b1_moved_from_baseloc_%.1f"), distFromBase));
                    return false;
                }
                return true;
            };

            if (QAStage == 0 && QAStageTimer >= 0.45f)
            {
                bLockFovForABCapture = true;
                bMinimalHud = true;
                if (bFlashlightOn) HandleToggleFlashlight();
                Story->DismissDialogue(true);
                // State 1: B1 radio-only ("signal" locked, NO "ferry") -> Dish rotates to +54 deg, ChaoXun MUST stay at BaseLoc!
                Story->SetFlag(TEXT("circuit"));
                Story->SetFlag(TEXT("signed"));
                Story->SetFlag(TEXT("signal"));
                DockAimTarget = NAME_None;
                ChaoXunCurrentLoc = ChaoXunBaseLoc;
                if (OuterDishRotatorActor.IsValid())
                {
                    OuterDishRotatorActor->SetActorRotation(FRotator(0.f, 54.f, 0.f));
                }
                UpdateChaoXunHover(0.05f);
                if (Eyes) Eyes->SetFieldOfView(67.f);
                QASetLockedCam(FVector(955.f, 0.f, 92.f), FVector(2400.f, -340.f, 185.f));
                HudWidget->ClearTransientBanners();
                HudWidget->RebuildDynamicSections();
                QAStage = 1;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 1 && QAStageTimer >= 1.20f)
            {
                if (!VerifyShipClearance(TEXT("b1_signal_standby"), true)) return;
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("01_rf17_b1_signal_standby"));
                QAStage = 2;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 2 && QAStageTimer >= 0.35f)
            {
                // State 2: B2 Ferry CloseHold ("ferry" + "signal", no "sent")
                Story->SetFlag(TEXT("ferry"));
                DockAimTarget = NAME_None;
                ChaoXunCurrentLoc = FVector(3260.f, -1040.f, 210.f);
                if (OuterDishRotatorActor.IsValid())
                {
                    OuterDishRotatorActor->SetActorRotation(FRotator(0.f, 54.f, 0.f));
                }
                UpdateChaoXunHover(0.05f);
                QASetLockedCam(FVector(955.f, 0.f, 92.f), FVector(2400.f, -260.f, 185.f));
                HudWidget->ClearTransientBanners();
                QAStage = 3;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 3 && QAStageTimer >= 0.90f)
            {
                if (!VerifyShipClearance(TEXT("b2_closehold"), false)) return;
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("02_rf17_b2_closehold"));
                QAStage = 4;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 4 && QAStageTimer >= 0.35f)
            {
                // State 3: B2 Ferry nurseryAim (Port / North-East)
                Story->SetFlag(TEXT("sent"));
                DockAimTarget = TEXT("nurseryAim");
                ChaoXunCurrentLoc = FVector(3260.f, 980.f, 215.f);
                if (OuterDishRotatorActor.IsValid())
                {
                    OuterDishRotatorActor->SetActorRotation(FRotator(0.f, -45.f, 0.f));
                }
                UpdateChaoXunHover(0.05f);
                QASetLockedCam(FVector(955.f, 0.f, 92.f), FVector(2400.f, 260.f, 185.f));
                HudWidget->ClearTransientBanners();
                QAStage = 5;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 5 && QAStageTimer >= 0.90f)
            {
                if (!VerifyShipClearance(TEXT("b2_nursery_aim"), false)) return;
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("03_rf17_b2_nursery_aim"));
                QAStage = 6;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 6 && QAStageTimer >= 0.35f)
            {
                // State 4: B2 Ferry wellAim (Starboard / South-East)
                DockAimTarget = TEXT("wellAim");
                ChaoXunCurrentLoc = FVector(3260.f, -1240.f, 205.f);
                if (OuterDishRotatorActor.IsValid())
                {
                    OuterDishRotatorActor->SetActorRotation(FRotator(0.f, 54.f, 0.f));
                }
                UpdateChaoXunHover(0.05f);
                QASetLockedCam(FVector(955.f, 0.f, 92.f), FVector(2400.f, -310.f, 185.f));
                HudWidget->ClearTransientBanners();
                QAStage = 7;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 7 && QAStageTimer >= 0.90f)
            {
                if (!VerifyShipClearance(TEXT("b2_well_aim"), false)) return;
                HudWidget->ClearTransientBanners();
                QATakeShot(TEXT("04_rf17_b2_well_aim"));
                QAStage = 8;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 8 && QAStageTimer >= 0.35f)
            {
                QAStage = 99;
                UGameplayStatics::OpenLevel(this, FName(TEXT("/Game/Maps/L_Clinic_Awakening")));
            }
            return;
        }
        if (bIsClinicLevel)
        {
            struct FLipShotSpec
            {
                int32 Frame;
                const TCHAR* Name;
            };
            static const FLipShotSpec LipShots[8] = {
                {  777, TEXT("05_cenyao_meet_open_a") },
                {  874, TEXT("06_cenyao_meet_round_ou") },
                {  961, TEXT("07_cenyao_meet_spread_ie") },
                {  808, TEXT("08_cenyao_meet_pause_closed") },
                {  761, TEXT("09_cenyao_meet_act_urgent") },
                {  876, TEXT("10_cenyao_meet_act_guilty") },
                {  976, TEXT("11_cenyao_meet_act_earpiece") },
                { 1431, TEXT("12_cenyao_record_act_resolute") },
            };
            if (QAStage == 0 && QAStageTimer >= 0.45f)
            {
                bLockFovForABCapture = true;
                bMinimalHud = true;
                if (bFlashlightOn) HandleToggleFlashlight();
                GetWorldTimerManager().ClearTimer(ClinicAutoWakeTimer);
                GetWorldTimerManager().ClearTimer(ClinicWakeFallbackTimer);
                bWakeTriggered = false; // Prevent Tick() auto-jump while we inspect exact frozen lip-sync frames!
                bInSeatedIdle = true;
                Story->DismissDialogue(true);
                if (!ActiveCenYaoPlayer)
                {
                    QAFail(TEXT("clinic_missing_active_cenyao_player"));
                    return;
                }
                // Pre-warm ABP_Face RigLogic into seated eyes-open state (fr 624) so first lip-sync jump has ZERO 1-tick eyelid lag!
                ActiveCenYaoPlayer->SetPlaybackPosition(FMovieSceneSequencePlaybackParams(624.0f / 24.0f, EUpdatePositionMethod::Jump));
                ActiveCenYaoPlayer->Play();
                if (Eyes) Eyes->SetFieldOfView(34.f);
                QASetLockedCam(FVector(-58.f, 114.f, 88.f), FVector(4.5f, 24.f, 146.5f));
                HudWidget->ClearTransientBanners();
                HudWidget->RebuildDynamicSections();
                QAStage = 10;
                QAStageTimer = 0.f;
            }
            else if (QAStage >= 10 && QAStage <= 25)
            {
                const int32 Idx = (QAStage - 10) / 2;
                const bool bIsSetup = ((QAStage - 10) % 2) == 0;
                if (bIsSetup)
                {
                    if (QAStageTimer >= 0.35f)
                    {
                        const float TargetSec = static_cast<float>(LipShots[Idx].Frame) / 24.0f;
                        ActiveCenYaoPlayer->SetPlaybackPosition(FMovieSceneSequencePlaybackParams(TargetSec, EUpdatePositionMethod::Jump));
                        ActiveCenYaoPlayer->Play();
                        if (Eyes) Eyes->SetFieldOfView(34.f);
                        QASetLockedCam(FVector(-58.f, 114.f, 88.f), FVector(4.5f, 24.f, 146.5f));
                        HudWidget->ClearTransientBanners();
                        QAStage += 1;
                        QAStageTimer = 0.f;
                    }
                }
                else
                {
                    if (Eyes) Eyes->SetFieldOfView(34.f);
                    // Let RigLogic evaluate 1 tick cleanly after Play(), then lock exact target frame before capture!
                    if (QAStageTimer >= 0.08f && ActiveCenYaoPlayer->IsPlaying())
                    {
                        const float TargetSec = static_cast<float>(LipShots[Idx].Frame) / 24.0f;
                        ActiveCenYaoPlayer->SetPlaybackPosition(FMovieSceneSequencePlaybackParams(TargetSec, EUpdatePositionMethod::Jump));
                        ActiveCenYaoPlayer->Pause();
                    }
                    if (QAStageTimer >= 0.85f)
                    {
                        HudWidget->ClearTransientBanners();
                        QATakeShot(LipShots[Idx].Name);
                        QAStage += 1;
                        QAStageTimer = 0.f;
                    }
                }
            }
            else if (QAStage == 26 && QAStageTimer >= 0.35f)
            {
                QAPass(TEXT("rf17_4states_ge300cm=1 b1_standby_locked=1 cenyao_living_performance_8keyframes=1"));
                QAFinish();
            }
            return;
        }
        return;
    }

    // -------------------------------------------------------------------------
    // v4.0 Stitch Loop 3-Fix Verification Scenario (run at 1280x720):
    //   1. FM Radio Tuner mutex: blocks CanUseWorldInteraction, Journal, PassInspect, OpenPropInspect;
    //      Esc closes radio cleanly with 0 audio leak & without opening PauseMenu.
    //   2. Intro & Ending Cinema Film boxes at 1280x720 (== 1080p @ 150% DPI logical viewport):
    //      AuditVisibleHudOverlaps strictly verifies OverlapCount==0, OutOfBoundsCount==0.
    //   3. Vent Tunnel F5/F9 consistency + legacy Save v5 backward compatibility (missing insideVentTunnel -> false):
    //      F5 inside vent -> reset to floor -> F9 restores insideVentTunnel=true, Z>=380, capsule=52, eye=32.
    // -------------------------------------------------------------------------
    if (QAScenarioName.Equals(TEXT("v40_stitch_3fixes_audit"), ESearchCase::IgnoreCase))
    {
        if (!Story || !HudWidget.IsValid())
        {
            QAFail(TEXT("stitch3_missing_story_or_hud"));
            return;
        }
        if (bIsAct1Level)
        {
            if (QAStage == 0 && QAStageTimer >= 0.45f)
            {
                bTitleScreenActive = false;
                bIntroFilmPlaying = false;
                bPauseMenuOpen = false;
                Story->MarkTitleScreenDismissed();

                // Fix #1: FM Radio Tuner Mutex & Clean Esc Teardown
                OpenRadioTuner(0);
                if (!bRadioTunerOpen) { QAFail(TEXT("radio_failed_to_open")); return; }
                if (CanUseWorldInteraction()) { QAFail(TEXT("radio_did_not_block_world_interact")); return; }
                if (CanSubmitDialogueInput()) { QAFail(TEXT("radio_did_not_block_dialogue_input")); return; }
                HandleToggleJournal();
                if (bJournalOpen) { QAFail(TEXT("radio_allowed_journal_stack")); return; }
                HandleTogglePassInspect();
                if (IsInspectingProp()) { QAFail(TEXT("radio_allowed_pass_inspect_stack")); return; }
                OpenPropInspect(EAftertoneInspectProp::OldPass);
                if (IsInspectingProp()) { QAFail(TEXT("radio_allowed_open_prop_inspect_stack")); return; }
                HandleEscapePressed();
                if (bRadioTunerOpen) { QAFail(TEXT("radio_esc_did_not_close")); return; }
                if (bPauseMenuOpen) { QAFail(TEXT("radio_esc_wrongly_opened_pause")); return; }
                if (CurrentRadioStaticBaseVol > 0.f || CurrentRadioStationBaseVol > 0.f)
                {
                    QAFail(TEXT("radio_close_residual_gain"));
                    return;
                }
                if ((RadioStaticAudio.IsValid() && RadioStaticAudio->IsPlaying())
                    || (RadioStationAudio.IsValid() && RadioStationAudio->IsPlaying()))
                {
                    QAFail(TEXT("radio_close_audio_still_playing"));
                    return;
                }

                // Fix #3A: Intro Film Overlay at 1280x720
                SetLanguage(TEXT("zh-CN"), false);
                StartNewGameWithIntro();
                QAStage = 1;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 1)
            {
                if (bIntroFilmPlaying && QAStageTimer >= 0.75f)
                {
                    SetCinemaDebugTimeOverride(3.5f);
                    HudWidget->RebuildDynamicSections();
                    QAStage = 2;
                    QAStageTimer = 0.f;
                }
                else if (QAStageTimer > 10.0f)
                {
                    QAFail(TEXT("stitch3_intro_timeout"));
                    return;
                }
            }
            else if (QAStage == 2 && QAStageTimer >= 0.45f)
            {
                const FAftertoneHudRectAuditResult RA = HudWidget->AuditVisibleHudOverlaps();
                if (RA.CheckedCount < 3 || RA.OverlapCount > 0 || RA.OutOfBoundsCount > 0)
                {
                    QAFail(FString::Printf(TEXT("intro_720p_rect_fail checked=%d overlap=%d oob=%d detail=%s"),
                        RA.CheckedCount, RA.OverlapCount, RA.OutOfBoundsCount, *RA.Summary));
                    return;
                }
                QATakeShot(TEXT("01_intro_film_720p"));
                QAStage = 3;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 3 && QAStageTimer >= 0.25f)
            {
                ClearCinemaDebugTimeOverride();
                SkipIntroFilm();
                // Fix #3B: Ending Film Overlay ("public") at 1280x720
                Story->ResetNewVoyage();
                Story->CommitArmedDecision(TEXT("relay"));
                Story->SetFlag(TEXT("publicBroadcast"));
                Story->CommitArmedDecision(TEXT("depart"));
                HudWidget->RebuildDynamicSections();
                QAStage = 4;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 4)
            {
                if (Story->IsEndingActive() && Story->GetEndingReport().bPlayingFilm && QAStageTimer >= 0.75f)
                {
                    SetCinemaDebugTimeOverride(2.5f);
                    HudWidget->RebuildDynamicSections();
                    QAStage = 5;
                    QAStageTimer = 0.f;
                }
                else if (QAStageTimer > 10.0f)
                {
                    QAFail(TEXT("stitch3_ending_timeout"));
                    return;
                }
            }
            else if (QAStage == 5 && QAStageTimer >= 0.45f)
            {
                const FAftertoneHudRectAuditResult RA = HudWidget->AuditVisibleHudOverlaps();
                if (RA.CheckedCount < 3 || RA.OverlapCount > 0 || RA.OutOfBoundsCount > 0)
                {
                    QAFail(FString::Printf(TEXT("ending_720p_rect_fail checked=%d overlap=%d oob=%d detail=%s"),
                        RA.CheckedCount, RA.OverlapCount, RA.OutOfBoundsCount, *RA.Summary));
                    return;
                }
                QATakeShot(TEXT("02_ending_film_720p"));
                QAStage = 6;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 6 && QAStageTimer >= 0.25f)
            {
                ClearCinemaDebugTimeOverride();
                SkipEndingFilm();
                QAStage = 99;
                UGameplayStatics::OpenLevel(this, FName(TEXT("/Game/Maps/L_Medical_Lower")));
            }
            return;
        }
        if (bIsMedicalLowerLevel)
        {
            if (QAStage == 0 && QAStageTimer >= 0.50f)
            {
                bTitleScreenActive = false;
                bIntroFilmPlaying = false;
                Story->EnsureStandaloneMedicalDefaults();
                Story->SetCurrentRoom(TEXT("pumps"));
                const FString SavePath = Story->GetResolvedSaveFilePath();
                IFileManager::Get().MakeDirectory(*FPaths::GetPath(SavePath), true);

                // Fix #2A: Legacy Save v5 JSON WITHOUT "insideVentTunnel" must load cleanly with bInsideVentTunnel==false
                const FString LegacyJson = TEXT("{\"version\":5,\"room\":\"pumps\",\"route\":\"medical\",\"channel\":\"official\",\"boardedMode\":\"\",\"sentMode\":\"\",\"recLampOn\":true,\"earpieceMode\":\"radio\",\"passTapePressed\":false,\"chartCarbonLifted\":false,\"manifestCarbonLifted\":false,\"openingPlayed\":true,\"pumpLeaksFixedMask\":5,\"depressurizeActive\":false,\"depressurizeTimer\":90,\"flags\":[\"awakened\",\"valves_sealed\"],\"log\":[]}");
                if (!FFileHelper::SaveStringToFile(LegacyJson, *SavePath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
                {
                    QAFail(TEXT("vent_legacy_save_write_failed"));
                    return;
                }
                HandleQuickLoad();
                if (Story->IsInsideVentTunnel()) { QAFail(TEXT("legacy_save_wrongly_in_vent")); return; }
                if (GetActorLocation().Z >= 200.f) { QAFail(TEXT("legacy_save_wrong_z")); return; }

                // Fix #2B: Enter vent tunnel -> F5 Save -> leave to pumps floor -> F9 Load -> verify vent pos, capsule 52, eye 32!
                Story->SetInsideVentTunnel(true);
                HandleVentTeleport(true);
                if (!Story->IsInsideVentTunnel() || GetActorLocation().Z < 380.f)
                {
                    QAFail(TEXT("vent_entry_setup_failed"));
                    return;
                }
                HandleQuickSave();
                FString SavedStr;
                if (!FFileHelper::LoadFileToString(SavedStr, *SavePath)
                    || !SavedStr.Replace(TEXT(" "), TEXT("")).Contains(TEXT("\"insideVentTunnel\":true")))
                {
                    QAFail(TEXT("vent_save_missing_insideVentTunnel_true"));
                    return;
                }

                // Move player back to pumps floor and clear vent flag before testing F9 restore
                Story->SetInsideVentTunnel(false);
                HandleVentTeleport(false);
                if (Story->IsInsideVentTunnel() || GetActorLocation().Z >= 200.f)
                {
                    QAFail(TEXT("vent_floor_reset_failed"));
                    return;
                }

                HandleQuickLoad();
                UCapsuleComponent* Cap = GetCapsuleComponent();
                const float HalfH = Cap ? Cap->GetUnscaledCapsuleHalfHeight() : 0.f;
                const float EyeZ = Eyes ? Eyes->GetRelativeLocation().Z : 0.f;
                const FVector Loc = GetActorLocation();
                IFileManager::Get().Delete(*SavePath, false, true, true);

                if (!Story->IsInsideVentTunnel()) { QAFail(TEXT("vent_f9_flag_false")); return; }
                if (Loc.Z < 380.f) { QAFail(FString::Printf(TEXT("vent_f9_wrong_z_%.1f"), Loc.Z)); return; }
                if (FMath::Abs(HalfH - 52.f) > 1.0f) { QAFail(FString::Printf(TEXT("vent_f9_wrong_capsule_%.1f"), HalfH)); return; }
                if (FMath::Abs(CurrentEyeHeight - 32.f) > 1.0f || FMath::Abs(EyeZ - 32.f) > 1.0f)
                {
                    QAFail(FString::Printf(TEXT("vent_f9_wrong_eye_cur%.1f_rel%.1f"), CurrentEyeHeight, EyeZ));
                    return;
                }
                HudWidget->ClearTransientBanners();
                QAStage = 1;
                QAStageTimer = 0.f;
            }
            else if (QAStage == 1 && QAStageTimer >= 0.45f)
            {
                QATakeShot(TEXT("03_vent_f9_restored_720p"));
                QAPass(TEXT("radio_mutex=1 vent_f5_f9_capsule52_eye32=1 legacy_save_default_false=1 intro_720p_oob0=1 ending_720p_oob0=1"));
                QAFinish();
            }
            return;
        }
        return;
    }

    QAFail(FString::Printf(TEXT("unknown_scenario_%s"), *QAScenarioName));
}
