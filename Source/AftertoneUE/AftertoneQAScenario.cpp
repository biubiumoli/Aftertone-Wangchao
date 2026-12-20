#include "AftertoneClinic.h"
#include "AftertoneInteractable.h"
#include "AftertoneStorySubsystem.h"
#include "SAftertoneHUD.h"
#include "Camera/CameraComponent.h"
#include "Components/LocalLightComponent.h"
#include "Engine/Engine.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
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
    const float MaxTimeoutSec = QAScenarioName.StartsWith(TEXT("demo_"), ESearchCase::IgnoreCase) ? 28.f : 22.f;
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
                || !FAftertoneUserSettingsStore::GetPrefsFilePath().EndsWith(TEXT("AftertoneQAPrefs_Temp.json")))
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

    QAFail(FString::Printf(TEXT("unknown_scenario_%s"), *QAScenarioName));
}
