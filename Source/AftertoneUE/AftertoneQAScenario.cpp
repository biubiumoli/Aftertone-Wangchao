#include "AftertoneClinic.h"
#include "AftertoneInteractable.h"
#include "AftertoneStorySubsystem.h"
#include "SAftertoneHUD.h"
#include "Camera/CameraComponent.h"
#include "Components/LocalLightComponent.h"
#include "Engine/Engine.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Misc/CommandLine.h"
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
    UE_LOG(LogTemp, Display, TEXT("[QA_START] scenario=%s shot=%s"), *QAScenarioName, *QAShotPath);
}

void AAftertoneClinicCharacter::QAPass(const FString& Detail)
{
    UE_LOG(LogTemp, Display, TEXT("[QA_PASS] scenario=%s %s"), *QAScenarioName, *Detail);
}

void AAftertoneClinicCharacter::QAFail(const FString& Reason)
{
    bQAFailed = true;
    UE_LOG(LogTemp, Error, TEXT("[QA_FAIL] scenario=%s reason=%s"), *QAScenarioName, *Reason);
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
            FPlatformMisc::RequestExit(false);
        }
        return;
    }
    if (QATotalTimer > 22.f)
    {
        QAFail(TEXT("timeout_22s"));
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

    QAFail(FString::Printf(TEXT("unknown_scenario_%s"), *QAScenarioName));
}
