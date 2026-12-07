#include "AftertoneClinic.h"
#include "AftertoneInteractable.h"
#include "AftertoneStorySubsystem.h"
#include "SAftertoneHUD.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InputComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/RectLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/PointLight.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "LevelSequence.h"
#include "LevelSequenceActor.h"
#include "LevelSequencePlayer.h"
#include "Materials/MaterialInterface.h"
#include "MediaPlayer.h"
#include "MediaSoundComponent.h"
#include "MediaTexture.h"
#include "Misc/Paths.h"
#include "NiagaraComponent.h"
#include "Sound/AmbientSound.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"
#include "Widgets/SViewport.h"
#include "Widgets/SWeakWidget.h"

AAftertoneGameMode::AAftertoneGameMode()
{
    DefaultPawnClass = AAftertoneClinicCharacter::StaticClass();
}

AAftertoneClinicCharacter::AAftertoneClinicCharacter()
{
    PrimaryActorTick.bCanEverTick = true;
    GetCapsuleComponent()->InitCapsuleSize(27.f, 85.f);
    GetCharacterMovement()->GetNavAgentPropertiesRef().bCanCrouch = true;
    GetCharacterMovement()->MaxWalkSpeed = 165.f;
    GetCharacterMovement()->MaxWalkSpeedCrouched = 85.f;

    Eyes = CreateDefaultSubobject<UCameraComponent>(TEXT("PlayerEyes"));
    Eyes->SetupAttachment(GetCapsuleComponent());
    Eyes->SetRelativeLocation(FVector(0.f, 0.f, 72.f));
    Eyes->bUsePawnControlRotation = true;
    Eyes->SetFieldOfView(67.f);
    bUseControllerRotationYaw = true;

    InspectPivot = CreateDefaultSubobject<USceneComponent>(TEXT("InspectPivot"));
    InspectPivot->SetupAttachment(Eyes);
    InspectPivot->SetRelativeLocation(FVector(36.f, 0.f, -2.5f));

    InspectMainMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("InspectMainMesh"));
    InspectMainMesh->SetupAttachment(InspectPivot);
    InspectMainMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    InspectMainMesh->SetCastShadow(false);
    InspectMainMesh->SetVisibility(false);

    InspectSubMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("InspectSubMesh"));
    InspectSubMesh->SetupAttachment(InspectMainMesh);
    InspectSubMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    InspectSubMesh->SetCastShadow(false);
    InspectSubMesh->SetVisibility(false);

    InspectKeyLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("InspectKeyLight"));
    InspectKeyLight->SetupAttachment(Eyes);
    InspectKeyLight->SetRelativeLocation(FVector(24.f, -22.f, 16.f));
    InspectKeyLight->SetIntensity(0.f);
    InspectKeyLight->SetAttenuationRadius(110.f);
    InspectKeyLight->SetCastShadows(false);
    InspectKeyLight->SetLightColor(FLinearColor(0.86f, 0.93f, 1.0f));

    RadioAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("RadioAudio"));
    RadioAudio->SetupAttachment(Eyes);
    RadioAudio->bAutoActivate = false;

    ContactHeartbeatAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("ContactHeartbeatAudio"));
    ContactHeartbeatAudio->SetupAttachment(Eyes);
    ContactHeartbeatAudio->bAutoActivate = false;

    BuoyLoopAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("BuoyLoopAudio"));
    BuoyLoopAudio->SetupAttachment(GetRootComponent());
    BuoyLoopAudio->bAutoActivate = false;
    BuoyLoopAudio->bOverrideAttenuation = true;
    BuoyLoopAudio->AttenuationOverrides.bAttenuate = true;
    BuoyLoopAudio->AttenuationOverrides.FalloffDistance = 1100.f;

    VoiceAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("VoiceAudio"));
    VoiceAudio->SetupAttachment(Eyes);
    VoiceAudio->bAutoActivate = false;
    VoiceAudio->bIsUISound = true;

    BgmAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("BgmAudio"));
    BgmAudio->SetupAttachment(Eyes);
    BgmAudio->bAutoActivate = false;
    BgmAudio->bIsUISound = true;

    HydHissAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("HydHissAudio"));
    HydHissAudio->SetupAttachment(GetRootComponent());
    HydHissAudio->bAutoActivate = false;
    HydHissAudio->bOverrideAttenuation = true;
    HydHissAudio->AttenuationOverrides.bAttenuate = true;
    HydHissAudio->AttenuationOverrides.FalloffDistance = 850.f;

    PipeLeftAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("PipeLeftAudio"));
    PipeLeftAudio->SetupAttachment(Eyes);
    PipeLeftAudio->bAutoActivate = false;

    PipeRightAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("PipeRightAudio"));
    PipeRightAudio->SetupAttachment(Eyes);
    PipeRightAudio->bAutoActivate = false;

    EndingMediaSound = CreateDefaultSubobject<UMediaSoundComponent>(TEXT("EndingMediaSound"));
    EndingMediaSound->SetupAttachment(Eyes);
    EndingMediaSound->bAutoActivate = false;
}

void AAftertoneClinicCharacter::BeginPlay()
{
    Super::BeginPlay();
    DoorThresholdCooldown = 2.5f;

    // Restore persisted 4-tier graphics quality preset on session startup
    if (UGameUserSettings* Settings = GEngine ? GEngine->GetGameUserSettings() : nullptr)
    {
        const int32 SavedLevel = Settings->GetOverallScalabilityLevel();
        if (SavedLevel >= 0 && SavedLevel <= 3)
        {
            SetGraphicsQualityPreset(SavedLevel, false);
        }
    }

    const FString MapName = GetWorld() ? GetWorld()->GetMapName() : FString();
    bIsClinicLevel = MapName.Contains(TEXT("Clinic"), ESearchCase::IgnoreCase);
    bIsAct1Level = MapName.Contains(TEXT("Act1"), ESearchCase::IgnoreCase);
    bIsMedicalLowerLevel = MapName.Contains(TEXT("Medical"), ESearchCase::IgnoreCase);
    bIsRelayUpperLevel = MapName.Contains(TEXT("Relay"), ESearchCase::IgnoreCase);

    if (UGameInstance* GI = GetGameInstance())
    {
        Story = GI->GetSubsystem<UAftertoneStorySubsystem>();
        if (Story)
        {
            Story->OnStateChanged.AddUObject(this, &AAftertoneClinicCharacter::OnStoryStateChanged);
            Story->OnToast.AddUObject(this, &AAftertoneClinicCharacter::OnStoryToast);
            Story->OnVoiceCue.AddUObject(this, &AAftertoneClinicCharacter::PlayCenYaoVoiceAndLipSync);
            Story->OnRequestInspect.AddUObject(this, &AAftertoneClinicCharacter::OpenPropInspect);
            Story->OnRequestTravel.AddUObject(this, &AAftertoneClinicCharacter::OnRequestTravel);
            Story->OnPlayCadence.AddUObject(this, &AAftertoneClinicCharacter::OnPlayCadence);
            Story->OnPlaySfx.AddUObject(this, &AAftertoneClinicCharacter::OnPlayStorySfx);
            Story->OnLampFlash.AddUObject(this, &AAftertoneClinicCharacter::OnLampFlash);
            Story->OnEndingStarted.AddUObject(this, &AAftertoneClinicCharacter::OnEndingStarted);
            Story->OnTapeSpin.AddUObject(this, &AAftertoneClinicCharacter::OnTapeSpin);
            Story->OnStopVoice.AddUObject(this, &AAftertoneClinicCharacter::HandleStopVoice);
            Story->OnValveTurned.AddUObject(this, &AAftertoneClinicCharacter::HandleValveTurned);
            Story->OnVentTeleport.AddUObject(this, &AAftertoneClinicCharacter::HandleVentTeleport);
            Story->OnDockAimed.AddUObject(this, &AAftertoneClinicCharacter::HandleDockAimed);
            bLastRouteWasEmpty = Story->GetRoute().IsNone();
            bLastDuplexWasFalse = !Story->HasFlag(TEXT("duplex"));
        }
    }

    // Create runtime Ending Media Player + Texture for native VideoToolbox MP4 playback
    EndingMediaPlayer = NewObject<UMediaPlayer>(this);
    if (EndingMediaPlayer)
    {
        EndingMediaPlayer->PlayOnOpen = true;
        EndingMediaPlayer->SetLooping(false);
        EndingMediaPlayer->OnMediaOpened.AddDynamic(this, &AAftertoneClinicCharacter::HandleCinemaMediaOpened);
        EndingMediaPlayer->OnEndReached.AddDynamic(this, &AAftertoneClinicCharacter::HandleEndingMediaEnded);
        EndingMediaTexture = NewObject<UMediaTexture>(this);
        EndingMediaTexture->AutoClear = true;
        EndingMediaTexture->SetMediaPlayer(EndingMediaPlayer);
        EndingMediaTexture->UpdateResource();
        if (EndingMediaSound)
        {
            EndingMediaSound->SetMediaPlayer(EndingMediaPlayer);
        }
    }

    // Locate ambient vent, hovering Chao Xun freighter, M3 signal lights, M3 living cast, and V2.0 props
    M3CastActors.Empty();
    M3MorphMeshes.Empty();
    PumpValveActors.SetNum(4);
    PumpValveSpinRemaining.Init(0.f, 4);
    SteamValveActors[0].Reset(); SteamValveActors[1].Reset();
    ValveAlertLights[0].Reset(); ValveAlertLights[1].Reset();
    VentJetActors[0].Reset(); VentJetActors[1].Reset();
    VentLightComps.Empty();
    ChaoXunDockNavLight.Reset();
    DockAimTarget = NAME_None;

    for (TActorIterator<AActor> It(GetWorld()); It; ++It)
    {
        AActor* A = *It;
        if (!A) continue;
        if (AAmbientSound* Amb = Cast<AAmbientSound>(A))
        {
            if (Amb->GetAudioComponent() && !AmbientVentAudio.IsValid())
            {
                AmbientVentAudio = Amb->GetAudioComponent();
            }
        }
        if (A->Tags.Contains(FName(TEXT("ChaoXunHover")))
            || (A->GetName().Contains(TEXT("ChaoXun"), ESearchCase::IgnoreCase)
                && A->FindComponentByClass<UStaticMeshComponent>() != nullptr
                && !A->Tags.Contains(FName(TEXT("ChaoXunDockNavLight")))
                && !A->Tags.Contains(FName(TEXT("ChaoXunReplyLight")))))
        {
            ChaoXunShipActor = A;
            ChaoXunBaseLoc = A->GetActorLocation();
            ChaoXunCurrentLoc = ChaoXunBaseLoc;
        }
        if (A->Tags.Contains(FName(TEXT("ChaoXunDockNavLight"))))
        {
            ChaoXunDockNavLight = A->FindComponentByClass<UPointLightComponent>();
        }
        if (A->Tags.Contains(FName(TEXT("SignalLampBeam"))))
        {
            SignalLampBeamLight = A->FindComponentByClass<UPointLightComponent>();
        }
        if (A->Tags.Contains(FName(TEXT("ChaoXunReplyLight"))))
        {
            ChaoXunReplyLight = A->FindComponentByClass<UPointLightComponent>();
        }
        for (int32 vi = 0; vi < 4; ++vi)
        {
            if (A->Tags.Contains(FName(*FString::Printf(TEXT("PumpValve_%d"), vi))))
            {
                PumpValveActors[vi] = A;
            }
            if (A->Tags.Contains(FName(*FString::Printf(TEXT("VentLight_%d"), vi))))
            {
                if (UPointLightComponent* VL = A->FindComponentByClass<UPointLightComponent>())
                {
                    VentLightComps.Add(VL);
                }
            }
        }
        if (A->Tags.Contains(FName(TEXT("SteamValve_0")))) SteamValveActors[0] = A;
        if (A->Tags.Contains(FName(TEXT("SteamValve_2")))) SteamValveActors[1] = A;
        if (A->Tags.Contains(FName(TEXT("ValveAlertLight_0")))) ValveAlertLights[0] = A->FindComponentByClass<UPointLightComponent>();
        if (A->Tags.Contains(FName(TEXT("ValveAlertLight_2")))) ValveAlertLights[1] = A->FindComponentByClass<UPointLightComponent>();
        if (A->Tags.Contains(FName(TEXT("VentJet_0")))) VentJetActors[0] = A;
        if (A->Tags.Contains(FName(TEXT("VentJet_1")))) VentJetActors[1] = A;
        if (bIsMedicalLowerLevel && A->GetName().Contains(TEXT("PumpsOverhead"), ESearchCase::IgnoreCase))
        {
            PumpsOverheadLight = A->FindComponentByClass<URectLightComponent>();
        }
        if (bIsMedicalLowerLevel && A->FindComponentByClass<UExponentialHeightFogComponent>() && !MedicalFogComp.IsValid())
        {
            MedicalFogComp = A->FindComponentByClass<UExponentialHeightFogComponent>();
        }
        if (A->Tags.Contains(FName(TEXT("RelayLiftPlatform"))))
        {
            RelayLiftPlatformActor = A;
            LiftPlatformRaisedLoc = A->GetActorLocation();
        }
        if (A->Tags.Contains(FName(TEXT("RelayCopperSeal"))))
        {
            RelayCopperSealActor = A;
            CopperSealRaisedLoc = A->GetActorLocation();
        }
        if (A->Tags.Contains(FName(TEXT("OuterDishRotator"))))
        {
            OuterDishRotatorActor = A;
        }
        if (A->Tags.Contains(FName(TEXT("TapeReelL"))))
        {
            TapeReelLeftActor = A;
        }
        if (A->Tags.Contains(FName(TEXT("TapeReelR"))))
        {
            TapeReelRightActor = A;
        }
        for (const FName& Tag : A->Tags)
        {
            if (Tag.ToString().StartsWith(TEXT("Cast_")))
            {
                M3CastActors.Add(Tag, A);
                if (USkeletalMeshComponent* Sk = A->FindComponentByClass<USkeletalMeshComponent>())
                {
                    M3MorphMeshes.Add(Sk);
                }
            }
        }
    }

    // Dual-channel earpiece audio loops
    const TCHAR* RadioPath = bIsAct1Level ? TEXT("/Game/Audio/Radio/radio_dock")
        : (bIsMedicalLowerLevel ? TEXT("/Game/Audio/M3/Radio/radio_garden")
        : (bIsRelayUpperLevel ? TEXT("/Game/Audio/M4/Radio/radio_lift") : TEXT("/Game/Audio/clinic_radio")));
    if (USoundBase* RadioSnd = LoadObject<USoundBase>(nullptr, RadioPath))
    {
        RadioAudio->SetSound(RadioSnd);
        RadioAudio->SetVolumeMultiplier(0.14f);
        RadioAudio->Play();
    }
    if (USoundBase* HbSnd = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/SFX/sfx_contact_heartbeat")))
    {
        ContactHeartbeatAudio->SetSound(HbSnd);
        ContactHeartbeatAudio->SetVolumeMultiplier(0.f);
        ContactHeartbeatAudio->Play();
    }

    // Mount industrial C++ Slate HUD onto viewport
    if (GEngine && GEngine->GameViewport)
    {
        HudWidget = SNew(SAftertoneHUD)
            .OwnerCharacter(this)
            .StorySubsystem(Story);
        HudViewportContainer = SNew(SWeakWidget).PossiblyNullContent(HudWidget.ToSharedRef());
        GEngine->GameViewport->AddViewportWidgetContent(HudViewportContainer.ToSharedRef(), 20);
    }

    // Level-specific setup
    if (bIsClinicLevel)
    {
        const FName SpawnTag = Story ? Story->ConsumePendingSpawnTag() : NAME_None;
        if (Story)
        {
            Story->MarkTitleScreenDismissed();
            Story->EnsureStandaloneClinicDefaults();
        }
        if (SpawnTag == TEXT("from_pumps"))
        {
            SetActorLocation(FVector(-115.f, -325.f, 92.f));
            if (AController* Ctrl = GetController())
            {
                Ctrl->SetControlRotation(FRotator(0.f, 90.f, 0.f));
            }
        }

        ULevelSequence* MasterSeq = LoadObject<ULevelSequence>(nullptr, TEXT("/Game/Cinematics/SEQ_CenYao_ClinicMaster.SEQ_CenYao_ClinicMaster"));
        if (!MasterSeq)
        {
            MasterSeq = LoadObject<ULevelSequence>(nullptr, TEXT("/Game/Cinematics/SEQ_CenYao_Awakening.SEQ_CenYao_Awakening"));
        }
        if (MasterSeq)
        {
            FMovieSceneSequencePlaybackSettings Settings;
            Settings.bDisableCameraCuts = true;
            Settings.bPauseAtEnd = true;
            ActiveCenYaoPlayer = ULevelSequencePlayer::CreateLevelSequencePlayer(this, MasterSeq, Settings, ActiveCenYaoActor);
            if (ActiveCenYaoPlayer)
            {
                if (Story && Story->HasFlag(TEXT("awakened")))
                {
                    bWakeTriggered = true;
                    bInSeatedIdle = true;
                    JumpMasterToRange(504, 624, true, false);
                }
                else
                {
                    ActiveRangeStartFrame = 0;
                    ActiveRangeEndFrame = 480;
                    ActiveCenYaoPlayer->SetPlaybackPosition(FMovieSceneSequencePlaybackParams(0.f, EUpdatePositionMethod::Jump));
                    ActiveCenYaoPlayer->Play();
                    ActiveCenYaoPlayer->Pause();
                }
            }
        }
        UE_LOG(LogTemp, Display, TEXT("[Clinic] BeginPlay MasterSeq=%d Player=%d Awakened=%d"),
            MasterSeq != nullptr ? 1 : 0,
            ActiveCenYaoPlayer != nullptr ? 1 : 0,
            (Story && Story->HasFlag(TEXT("awakened"))) ? 1 : 0);
        if (!(Story && Story->HasFlag(TEXT("awakened"))) && !(Story && Story->IsWalkthroughActive()))
        {
            GetWorldTimerManager().SetTimer(ClinicAutoWakeTimer, this, &AAftertoneClinicCharacter::StartCenYaoAwakening, 1.2f, false);
        }
    }
    else if (bIsAct1Level)
    {
        const FName SpawnTag = Story ? Story->ConsumePendingSpawnTag() : NAME_None;
        if (SpawnTag == TEXT("from_clinic"))
        {
            SetActorLocation(FVector(335.f, -155.f, 92.f));
            if (AController* Ctrl = GetController())
            {
                Ctrl->SetControlRotation(FRotator(0.f, 180.f, 0.f));
            }
            if (Story) Story->SetCurrentRoom(TEXT("commons"));
        }
        else if (SpawnTag == TEXT("from_lift"))
        {
            SetActorLocation(FVector(335.f, 195.f, 92.f));
            if (AController* Ctrl = GetController())
            {
                Ctrl->SetControlRotation(FRotator(0.f, 180.f, 0.f));
            }
            if (Story) Story->SetCurrentRoom(TEXT("commons"));
        }
        else
        {
            if (Story) Story->SetCurrentRoom(TEXT("dock"));
            if (Story && !Story->HasDismissedTitleScreen())
            {
                bTitleScreenActive = true;
                bIntroFilmPlaying = false;
                bPauseMenuOpen = false;
                if (RadioAudio) RadioAudio->SetVolumeMultiplier(0.f);
                if (AmbientVentAudio.IsValid()) AmbientVentAudio->SetVolumeMultiplier(0.35f);
            }
            else
            {
                BeginDockGameplayAfterTitle();
            }
        }

        if (USoundBase* BuoySnd = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/Radio/buoy_loop")))
        {
            BuoyLoopAudio->SetWorldLocation(FVector(-640.f, -215.f, 118.f));
            BuoyLoopAudio->SetSound(BuoySnd);
            const bool bMuted = bTitleScreenActive || bIntroFilmPlaying
                || (Story && (Story->GetDuplexState().bMuted || Story->HasFlag(TEXT("duplex"))));
            BuoyLoopAudio->SetVolumeMultiplier(bMuted ? 0.f : 0.35f);
            BuoyLoopAudio->Play();
        }
    }
    else if (bIsMedicalLowerLevel)
    {
        if (Story) Story->MarkTitleScreenDismissed();
        const FName SpawnTag = Story ? Story->ConsumePendingSpawnTag() : NAME_None;
        if (SpawnTag == TEXT("from_antenna"))
        {
            // Arriving from Relay Outer-Ring Antenna straight into Escape Pod Bay (cradle)!
            SetActorLocation(FVector(860.f, 0.f, 92.f));
            if (AController* Ctrl = GetController())
            {
                Ctrl->SetControlRotation(FRotator(0.f, 0.f, 0.f));
            }
            if (Story) Story->SetCurrentRoom(TEXT("cradle"));
        }
        else
        {
            if (Story)
            {
                Story->EnsureStandaloneMedicalDefaults();
            }
            if (SpawnTag == TEXT("to_garden"))
            {
                SetActorLocation(FVector(-15.f, 0.f, 92.f));
            }
            else if (SpawnTag == TEXT("to_cradle"))
            {
                SetActorLocation(FVector(820.f, 0.f, 92.f));
            }
            else
            {
                SetActorLocation(FVector(-780.f, 0.f, 92.f));
                if (AController* Ctrl = GetController())
                {
                    Ctrl->SetControlRotation(FRotator(0.f, 0.f, 0.f));
                }
                if (Story) Story->SetCurrentRoom(TEXT("pumps"));
            }
        }

        // Spatial bypass leak hiss at Hydraulics bench (silences once closed!)
        if (USoundBase* HissSnd = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss")))
        {
            HydHissAudio->SetWorldLocation(FVector(-600.f, 295.f, 145.f));
            HydHissAudio->SetSound(HissSnd);
            HydHissAudio->SetVolumeMultiplier(0.28f);
            HydHissAudio->Play();
        }
        if (USoundBase* LeftPipeSnd = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/M3/SFX/sfx_pipe_cough_wrench")))
        {
            PipeLeftAudio->SetSound(LeftPipeSnd);
            PipeLeftAudio->SetVolumeMultiplier(0.f);
            PipeLeftAudio->Play();
        }
        if (USoundBase* RightPipeSnd = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/M3/SFX/sfx_pipe_child_taps")))
        {
            PipeRightAudio->SetSound(RightPipeSnd);
            PipeRightAudio->SetVolumeMultiplier(0.f);
            PipeRightAudio->Play();
        }

        RefreshM3CastVisibility();
    }
    else if (bIsRelayUpperLevel)
    {
        const FName SpawnTag = Story ? Story->ConsumePendingSpawnTag() : NAME_None;
        if (Story)
        {
            Story->MarkTitleScreenDismissed();
            Story->EnsureStandaloneRelayDefaults();
        }
        if (SpawnTag == TEXT("from_cradle"))
        {
            SetActorLocation(FVector(820.f, 250.f, 92.f));
            if (AController* Ctrl = GetController())
            {
                Ctrl->SetControlRotation(FRotator(0.f, -90.f, 0.f));
            }
            if (Story) Story->SetCurrentRoom(TEXT("antenna"));
        }
        else if (SpawnTag == TEXT("to_archive"))
        {
            SetActorLocation(FVector(50.f, 0.f, 92.f));
        }
        else if (SpawnTag == TEXT("to_antenna"))
        {
            SetActorLocation(FVector(860.f, 0.f, 92.f));
        }
        else
        {
            SetActorLocation(FVector(-780.f, 0.f, 92.f));
            if (AController* Ctrl = GetController())
            {
                Ctrl->SetControlRotation(FRotator(0.f, 0.f, 0.f));
            }
            if (Story) Story->SetCurrentRoom(TEXT("lift"));
        }

        // Start Cargo Lift Platform lowered 220 cm down in shaft if circuit is not yet solved!
        const bool bRaised = Story && Story->HasFlag(TEXT("circuit"));
        if (RelayLiftPlatformActor.IsValid() && !bRaised)
        {
            RelayLiftPlatformActor->SetActorLocation(LiftPlatformRaisedLoc - FVector(0.f, 0.f, 220.f));
        }
        if (RelayCopperSealActor.IsValid() && !bRaised)
        {
            RelayCopperSealActor->SetActorLocation(CopperSealRaisedLoc - FVector(0.f, 0.f, 220.f));
        }
    }

    RefreshAllInteractables(false);
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
    UpdateCursorMode();
    if (IConsoleVariable* MacMouseCVar = IConsoleManager::Get().FindConsoleVariable(TEXT("Slate.MacUseNewMouseControllerMovement")))
    {
        UE_LOG(LogTemp, Display, TEXT("[Input] Slate.MacUseNewMouseControllerMovement=%d"), MacMouseCVar->GetBool() ? 1 : 0);
    }
    InitWalkthroughIfRequested();
}

void AAftertoneClinicCharacter::BeginDockGameplayAfterTitle()
{
    if (!bIsAct1Level || !Story) return;
    if (AmbientVentAudio.IsValid()) AmbientVentAudio->SetVolumeMultiplier(1.0f);
    if (RadioAudio && !RadioAudio->IsPlaying()) RadioAudio->Play();
    if (BuoyLoopAudio && !BuoyLoopAudio->IsPlaying()) BuoyLoopAudio->Play();

    if (!Story->HasPlayedOpening())
    {
        Story->MarkOpeningPlayed();
        if (HudWidget.IsValid())
        {
            HudWidget->ShowOpeningTitleCard(
                TEXT("余响：望潮号 // AFTERTONE: WANGCHAO   ·   近地轨道 420 KM"),
                TEXT("星下点 29.4°N  125.2°E   ｜   “望潮号，全员撤离。” —— 随后舱壁响起三短一长"),
                7.5f);
        }
        PlayOneShotSfx(TEXT("/Game/Audio/Voices/buoy"), 0.80f);
        GetWorldTimerManager().SetTimer(OpeningKnockTimer, this, &AAftertoneClinicCharacter::TriggerOpeningHullKnock, 2.2f, false);
    }
}

void AAftertoneClinicCharacter::StartNewGameWithIntro()
{
    if (!Story) return;
    Story->ResetNewVoyage();
    Story->MarkTitleScreenDismissed();
    bTitleScreenActive = false;
    bPauseMenuOpen = false;
    bIntroFilmPlaying = true;
    bLastRouteWasEmpty = true;
    bLastDuplexWasFalse = true;

    if (VoiceAudio && VoiceAudio->IsPlaying()) VoiceAudio->Stop();
    if (RadioAudio) RadioAudio->SetVolumeMultiplier(0.f);
    if (BuoyLoopAudio) BuoyLoopAudio->SetVolumeMultiplier(0.f);
    if (AmbientVentAudio.IsValid()) AmbientVentAudio->SetVolumeMultiplier(0.04f);

    const FString IntroPath = FPaths::ConvertRelativePathToFull(
        FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Movies"), TEXT("intro.mp4")));
    if (EndingMediaPlayer && FPaths::FileExists(IntroPath))
    {
        if (EndingMediaSound) EndingMediaSound->Deactivate();
        PendingCinemaAudioPath = TEXT("/Game/Audio/Cinema/cinema_intro");
        EndingMediaPlayer->OpenFile(IntroPath);
        GetWorldTimerManager().SetTimer(IntroFilmFallbackTimer, this, &AAftertoneClinicCharacter::FinishIntroFilm, 56.0f, false);
    }
    else
    {
        FinishIntroFilm();
        return;
    }

    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::StartNewGameSkipIntro()
{
    if (!Story) return;
    Story->ResetNewVoyage();
    Story->MarkTitleScreenDismissed();
    bTitleScreenActive = false;
    bIntroFilmPlaying = false;
    bPauseMenuOpen = false;
    bLastRouteWasEmpty = true;
    bLastDuplexWasFalse = true;
    RefreshAllInteractables(false);
    BeginDockGameplayAfterTitle();
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::ContinueSavedGameFromTitle()
{
    if (!Story || !Story->HasSaveFileOnDisk()) return;
    Story->MarkTitleScreenDismissed();
    bTitleScreenActive = false;
    bIntroFilmPlaying = false;
    bPauseMenuOpen = false;
    if (AmbientVentAudio.IsValid()) AmbientVentAudio->SetVolumeMultiplier(1.0f);
    HandleQuickLoad();
}

void AAftertoneClinicCharacter::FinishIntroFilm()
{
    if (!bIntroFilmPlaying) return;
    GetWorldTimerManager().ClearTimer(IntroFilmFallbackTimer);
    if (VoiceAudio && VoiceAudio->IsPlaying())
    {
        VoiceAudio->Stop();
    }
    if (EndingMediaPlayer)
    {
        EndingMediaPlayer->Close();
    }
    bIntroFilmPlaying = false;
    RefreshAllInteractables(false);
    BeginDockGameplayAfterTitle();
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::SkipIntroFilm()
{
    FinishIntroFilm();
}

void AAftertoneClinicCharacter::ResumeFromPauseMenu()
{
    if (!bPauseMenuOpen) return;
    bPauseMenuOpen = false;
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::ReturnToTitleFromUI()
{
    bPauseMenuOpen = false;
    bJournalOpen = false;
    if (IsInspectingProp()) ClosePropInspect();
    if (EndingMediaPlayer) EndingMediaPlayer->Close();
    if (Story)
    {
        Story->RequestReturnToTitleScreen();
    }
}

void AAftertoneClinicCharacter::QuitGameFromUI()
{
    if (EndingMediaPlayer) EndingMediaPlayer->Close();
    UKismetSystemLibrary::QuitGame(this, Cast<APlayerController>(GetController()), EQuitPreference::Quit, false);
}

int32 AAftertoneClinicCharacter::GetGraphicsQualityPreset() const
{
    if (UGameUserSettings* Settings = GEngine ? GEngine->GetGameUserSettings() : nullptr)
    {
        const int32 Level = Settings->GetOverallScalabilityLevel();
        if (Level >= 0 && Level <= 3)
        {
            return Level;
        }
    }
    return 2; // Default: High (Recommended)
}

void AAftertoneClinicCharacter::SetGraphicsQualityPreset(int32 PresetIndex, bool bShowToast)
{
    const int32 Idx = FMath::Clamp(PresetIndex, 0, 3);
    if (UGameUserSettings* Settings = GEngine ? GEngine->GetGameUserSettings() : nullptr)
    {
        Settings->SetOverallScalabilityLevel(Idx);
        Settings->ApplySettings(false);
        if (bShowToast)
        {
            Settings->SaveSettings();
        }
    }

    if (GEngine && GetWorld())
    {
        if (Idx == 0)
        {
            // Low: disable Lumen GI/reflections & lower internal resolution for maximum FPS on fanless / base M1 Macs
            GEngine->Exec(GetWorld(), TEXT("r.DynamicGlobalIlluminationMethod 0"));
            GEngine->Exec(GetWorld(), TEXT("r.ReflectionMethod 2"));
            GEngine->Exec(GetWorld(), TEXT("r.ScreenPercentage 75"));
        }
        else if (Idx == 1)
        {
            // Medium: balanced Lumen GI with 85% TSR scaling
            GEngine->Exec(GetWorld(), TEXT("r.DynamicGlobalIlluminationMethod 1"));
            GEngine->Exec(GetWorld(), TEXT("r.ReflectionMethod 1"));
            GEngine->Exec(GetWorld(), TEXT("r.ScreenPercentage 85"));
        }
        else if (Idx == 2)
        {
            // High (Recommended): full dynamic Lumen GI & reflections at 100% scale
            GEngine->Exec(GetWorld(), TEXT("r.DynamicGlobalIlluminationMethod 1"));
            GEngine->Exec(GetWorld(), TEXT("r.ReflectionMethod 1"));
            GEngine->Exec(GetWorld(), TEXT("r.ScreenPercentage 100"));
        }
        else
        {
            // Cinematic: full Lumen GI + reflections + maximum contact shadow fidelity
            GEngine->Exec(GetWorld(), TEXT("r.DynamicGlobalIlluminationMethod 1"));
            GEngine->Exec(GetWorld(), TEXT("r.ReflectionMethod 1"));
            GEngine->Exec(GetWorld(), TEXT("r.ScreenPercentage 100"));
            GEngine->Exec(GetWorld(), TEXT("r.ContactShadows 1"));
        }
    }

    if (bShowToast && HudWidget.IsValid())
    {
        static const TCHAR* Labels[4] = {
            TEXT("低 · 流畅模式（关闭 Lumen 以优先高帧率）"),
            TEXT("中 · 均衡模式（Lumen 光照 + 85% 渲染缩放）"),
            TEXT("高 · 推荐模式（全动态 Lumen 光照与虚拟阴影）"),
            TEXT("影视 · 极致模式（最高级 Lumen 与精细接触阴影）")
        };
        HudWidget->PushToast(FString::Printf(TEXT("画质预设已切换：%s"), Labels[Idx]));
        HudWidget->RebuildDynamicSections();
    }
}

void AAftertoneClinicCharacter::TriggerOpeningHullKnock()
{
    PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_hull_knock_sssl"), 0.92f);
    if (HudWidget.IsValid())
    {
        HudWidget->PushToast(TEXT("［舱壁传来三次短敲、一次长敲］ —— 里面有人吗？"));
    }
}

void AAftertoneClinicCharacter::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    GetWorldTimerManager().ClearTimer(OpeningKnockTimer);
    GetWorldTimerManager().ClearTimer(IntroFilmFallbackTimer);
    GetWorldTimerManager().ClearTimer(EndingFilmFallbackTimer);
    GetWorldTimerManager().ClearTimer(ClinicAutoWakeTimer);
    GetWorldTimerManager().ClearTimer(ClinicWakeFallbackTimer);
    for (FTimerHandle& H : CadenceTimers)
    {
        GetWorldTimerManager().ClearTimer(H);
    }
    CadenceTimers.Empty();

    if (EndingMediaPlayer)
    {
        EndingMediaPlayer->Close();
    }
    if (Story)
    {
        Story->OnStateChanged.RemoveAll(this);
        Story->OnToast.RemoveAll(this);
        Story->OnVoiceCue.RemoveAll(this);
        Story->OnRequestInspect.RemoveAll(this);
        Story->OnRequestTravel.RemoveAll(this);
        Story->OnPlayCadence.RemoveAll(this);
        Story->OnPlaySfx.RemoveAll(this);
        Story->OnLampFlash.RemoveAll(this);
        Story->OnEndingStarted.RemoveAll(this);
        Story->OnTapeSpin.RemoveAll(this);
        Story->OnStopVoice.RemoveAll(this);
        Story->OnValveTurned.RemoveAll(this);
        Story->OnVentTeleport.RemoveAll(this);
        Story->OnDockAimed.RemoveAll(this);
    }
    if (GEngine && GEngine->GameViewport && HudViewportContainer.IsValid())
    {
        GEngine->GameViewport->RemoveViewportWidgetContent(HudViewportContainer.ToSharedRef());
    }
    Super::EndPlay(EndPlayReason);
}

void AAftertoneClinicCharacter::SetupPlayerInputComponent(UInputComponent* Input)
{
    Super::SetupPlayerInputComponent(Input);
    Input->BindAxis("WalkForward", this, &AAftertoneClinicCharacter::Forward);
    Input->BindAxis("WalkRight", this, &AAftertoneClinicCharacter::Strafe);
    Input->BindAxis("Turn", this, &AAftertoneClinicCharacter::TurnInput);
    Input->BindAxis("Look", this, &AAftertoneClinicCharacter::LookInput);
    Input->BindAction("LeanLow", IE_Pressed, this, &AAftertoneClinicCharacter::Lower);
    Input->BindAction("LeanLow", IE_Released, this, &AAftertoneClinicCharacter::Rise);
    Input->BindAction("Inspect", IE_Pressed, this, &AAftertoneClinicCharacter::InspectOn);
    Input->BindAction("Inspect", IE_Released, this, &AAftertoneClinicCharacter::InspectOff);
    Input->BindAction("CallCenYao", IE_Pressed, this, &AAftertoneClinicCharacter::HandlePrimaryInteract);

    Input->BindKey(EKeys::Q, IE_Pressed, this, &AAftertoneClinicCharacter::HandleToggleEarpiece);
    Input->BindKey(EKeys::RightMouseButton, IE_Pressed, this, &AAftertoneClinicCharacter::HandleToggleEarpiece);
    Input->BindKey(EKeys::R, IE_Pressed, this, &AAftertoneClinicCharacter::HandleToggleRecLamp);
    Input->BindKey(EKeys::G, IE_Pressed, this, &AAftertoneClinicCharacter::HandleTogglePassInspect);
    Input->BindKey(EKeys::Tab, IE_Pressed, this, &AAftertoneClinicCharacter::HandleToggleJournal);
    Input->BindKey(EKeys::Escape, IE_Pressed, this, &AAftertoneClinicCharacter::HandleEscapePressed);
    Input->BindKey(EKeys::SpaceBar, IE_Pressed, this, &AAftertoneClinicCharacter::HandleSpacePressed);
    Input->BindKey(EKeys::SpaceBar, IE_Released, this, &AAftertoneClinicCharacter::HandleSpaceReleased);
    Input->BindKey(EKeys::One, IE_Pressed, this, &AAftertoneClinicCharacter::HandleChoice1);
    Input->BindKey(EKeys::Two, IE_Pressed, this, &AAftertoneClinicCharacter::HandleChoice2);
    Input->BindKey(EKeys::Three, IE_Pressed, this, &AAftertoneClinicCharacter::HandleChoice3);
    Input->BindKey(EKeys::LeftMouseButton, IE_Pressed, this, &AAftertoneClinicCharacter::HandleInspectAction);
    Input->BindKey(EKeys::F5, IE_Pressed, this, &AAftertoneClinicCharacter::HandleQuickSave);
    Input->BindKey(EKeys::F9, IE_Pressed, this, &AAftertoneClinicCharacter::HandleQuickLoad);
}

void AAftertoneClinicCharacter::Forward(float Value)
{
    if (Story && Story->IsWalkthroughActive()) return;
    const bool bModal = IsSystemOverlayActive() || IsInspectingProp() || bJournalOpen || (Story && (Story->IsAnyConsoleOpen() || Story->IsEndingActive()));
    if (!bModal && FMath::Abs(Value) > KINDA_SMALL_NUMBER)
    {
        AddMovementInput(GetActorForwardVector(), Value);
    }
}

void AAftertoneClinicCharacter::Strafe(float Value)
{
    if (Story && Story->IsWalkthroughActive()) return;
    const bool bModal = IsSystemOverlayActive() || IsInspectingProp() || bJournalOpen || (Story && (Story->IsAnyConsoleOpen() || Story->IsEndingActive()));
    if (!bModal && FMath::Abs(Value) > KINDA_SMALL_NUMBER)
    {
        AddMovementInput(GetActorRightVector(), Value);
    }
}

void AAftertoneClinicCharacter::TurnInput(float Value)
{
    if (Story && Story->IsWalkthroughActive()) return;
    if (IsSystemOverlayActive()) return;
    if (IsInspectingProp())
    {
        InspectTargetRot.Yaw += Value * 4.5f;
        return;
    }
    const bool bModal = bJournalOpen || (Story && (Story->IsAnyConsoleOpen() || Story->IsEndingActive()));
    if (!bModal)
    {
        AddControllerYawInput(Value);
    }
}

void AAftertoneClinicCharacter::LookInput(float Value)
{
    if (Story && Story->IsWalkthroughActive()) return;
    if (IsSystemOverlayActive()) return;
    if (IsInspectingProp())
    {
        InspectTargetRot.Pitch = FMath::Clamp(InspectTargetRot.Pitch + Value * 3.8f, -68.f, 68.f);
        return;
    }
    const bool bModal = bJournalOpen || (Story && (Story->IsAnyConsoleOpen() || Story->IsEndingActive()));
    if (!bModal)
    {
        AddControllerPitchInput(Value);
    }
}

void AAftertoneClinicCharacter::HandlePrimaryInteract()
{
    if (IsSystemOverlayActive() || bJournalOpen || (Story && (Story->IsAnyConsoleOpen() || Story->IsEndingActive())))
    {
        return;
    }
    if (IsInspectingProp())
    {
        ClosePropInspect();
        return;
    }
    if (Story && Story->HasActiveDialogue())
    {
        if (Story->GetActiveDialogue().Choices.Num() == 0)
        {
            Story->DismissDialogue();
            // If aimed directly at a doorway, let a single [E] press both dismiss the toast card and enter the door!
            if (FocusedActor.IsValid() && FocusedActor->bIsDoor)
            {
                Story->TriggerInteract(FocusedActor->InteractId);
            }
        }
        return;
    }

    if (FocusedActor.IsValid())
    {
        const FName Id = FocusedActor->InteractId;
        if (Id == TEXT("cen"))
        {
            if (!bWakeTriggered) StartCenYaoAwakening();
            else if (bInSeatedIdle && Story) Story->TriggerInteract(TEXT("cen"));
            return;
        }
        if (Id == TEXT("chart"))
        {
            OpenPropInspect(EAftertoneInspectProp::MedicalChart);
            return;
        }
        if (Id == TEXT("cabinet"))
        {
            OpenPropInspect(EAftertoneInspectProp::Towline);
            return;
        }
        if (Id == TEXT("cell") && Story && !Story->HasFlag(TEXT("cell")))
        {
            PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_cell_pull"), 0.85f);
        }
        if (Id == TEXT("liang_pumps") || Id == TEXT("liang_garden"))
        {
            ActiveHeroSpeakerTag = (Id == TEXT("liang_pumps")) ? TEXT("Cast_LiangQiu_Pumps") : TEXT("Cast_LiangQiu_Garden");
            HeroSpeechTimer = 5.5f;
        }
        else if (Id == TEXT("xiaosui_garden") || Id == TEXT("bunks"))
        {
            ActiveHeroSpeakerTag = (Story && Story->HasFlag(TEXT("nursery"))) ? TEXT("Cast_XiaoSui_Garden") : TEXT("Cast_LiangQiu_Garden");
            HeroSpeechTimer = 6.5f;
        }
        if (Story)
        {
            Story->TriggerInteract(Id);
        }
        return;
    }

    if (bIsClinicLevel && GetActorLocation().SizeSquared2D() < FMath::Square(295.f))
    {
        if (!bWakeTriggered) StartCenYaoAwakening();
        else if (bInSeatedIdle && Story) Story->TriggerInteract(TEXT("cen"));
    }
}

void AAftertoneClinicCharacter::StartCenYaoAwakening()
{
    GetWorldTimerManager().ClearTimer(ClinicAutoWakeTimer);
    if (bWakeTriggered) return;
    bWakeTriggered = true;
    UE_LOG(LogTemp, Display, TEXT("[Clinic] StartCenYaoAwakening ActiveCenYaoPlayer=%d"), ActiveCenYaoPlayer != nullptr ? 1 : 0);
    if (!ActiveCenYaoPlayer)
    {
        if (HudWidget.IsValid()) HudWidget->PushToast(TEXT("冷眠舱复温完成，岑遥缓缓苏醒……"));
        EnterCenYaoSeatedIdle();
        return;
    }
    JumpMasterToRange(0, 480, false, false);
    if (HudWidget.IsValid()) HudWidget->PushToast(TEXT("冷眠舱盖解锁复温中……"));
    GetWorldTimerManager().SetTimer(ClinicWakeFallbackTimer, this, &AAftertoneClinicCharacter::EnterCenYaoSeatedIdle, 22.5f, false);
}

void AAftertoneClinicCharacter::JumpMasterToRange(int32 StartFrame, int32 EndFrame, bool bLoopRange, bool bIsSpeech)
{
    if (!ActiveCenYaoPlayer) return;
    ActiveRangeStartFrame = StartFrame;
    ActiveRangeEndFrame = EndFrame;
    bMasterLoopingIdle = bLoopRange;
    bPlayingSpeechFace = bIsSpeech;

    const float StartSec = static_cast<float>(StartFrame) / 24.0f;
    FMovieSceneSequencePlaybackParams Params(StartSec, EUpdatePositionMethod::Jump);
    ActiveCenYaoPlayer->SetPlaybackPosition(Params);
    if (!ActiveCenYaoPlayer->IsPlaying())
    {
        ActiveCenYaoPlayer->Play();
    }
}

void AAftertoneClinicCharacter::EnterCenYaoSeatedIdle()
{
    GetWorldTimerManager().ClearTimer(ClinicWakeFallbackTimer);
    if (bInSeatedIdle) return;
    bInSeatedIdle = true;
    if (Story) Story->MarkCenYaoAwakened();
    if (!bPlayingSpeechFace)
    {
        JumpMasterToRange(504, 624, true, false);
    }
}

void AAftertoneClinicCharacter::PlayCenYaoVoiceAndLipSync(const FString& VoiceAssetPath, const FString& FaceClipName)
{
    if (VoiceAssetPath.IsEmpty()) return;
    if (Story && Story->IsWalkthroughActive())
    {
        Story->LogWalkthroughAudio(VoiceAssetPath, 1.0f);
    }

    if (bIsClinicLevel && bInSeatedIdle && ActiveCenYaoPlayer && !FaceClipName.IsEmpty())
    {
        int32 StartFr = -1, EndFr = -1;
        if (FaceClipName == TEXT("meet")) { StartFr = 648; EndFr = 972; }
        else if (FaceClipName == TEXT("promise")) { StartFr = 996; EndFr = 1344; }
        else if (FaceClipName == TEXT("record")) { StartFr = 1368; EndFr = 1740; }
        else if (FaceClipName == TEXT("confide")) { StartFr = 1764; EndFr = 2004; }
        else if (FaceClipName == TEXT("testimony")) { StartFr = 2028; EndFr = 2172; }
        else if (FaceClipName == TEXT("line")) { StartFr = 2196; EndFr = 2424; }
        else if (FaceClipName == TEXT("shoes")) { StartFr = 2448; EndFr = 2664; }
        if (StartFr >= 0)
        {
            if (VoiceAudio && VoiceAudio->IsPlaying()) VoiceAudio->Stop();
            JumpMasterToRange(StartFr, EndFr, false, true);
            return;
        }
    }

    if (USoundBase* Voice = LoadObject<USoundBase>(nullptr, *VoiceAssetPath))
    {
        if (VoiceAudio)
        {
            if (VoiceAudio->IsPlaying()) VoiceAudio->Stop();
            VoiceAudio->SetSound(Voice);
            VoiceAudio->SetVolumeMultiplier(1.0f);
            VoiceAudio->Play();
        }
    }
}

void AAftertoneClinicCharacter::HandleStopVoice()
{
    if (VoiceAudio && VoiceAudio->IsPlaying())
    {
        VoiceAudio->Stop();
    }
    HeroSpeechTimer = 0.f;
}

void AAftertoneClinicCharacter::HandleValveTurned(int32 ValveIdx)
{
    if (PumpValveSpinRemaining.IsValidIndex(ValveIdx))
    {
        PumpValveSpinRemaining[ValveIdx] += 360.f;
    }
}

void AAftertoneClinicCharacter::HandleVentTeleport(bool bEnteringVent)
{
    if (bEnteringVent)
    {
        if (UCapsuleComponent* Cap = GetCapsuleComponent())
        {
            Cap->SetCapsuleHalfHeight(52.f, false);
        }
        if (Eyes)
        {
            CurrentEyeHeight = 32.f;
            Eyes->SetRelativeLocation(FVector(0.f, 0.f, 32.f));
        }
        SetActorLocation(FVector(-455.f, 0.f, 438.f), false, nullptr, ETeleportType::TeleportPhysics);
        if (AController* Ctrl = GetController())
        {
            Ctrl->SetControlRotation(FRotator(-3.f, 0.f, 0.f));
        }
    }
    else
    {
        if (UCapsuleComponent* Cap = GetCapsuleComponent())
        {
            Cap->SetCapsuleHalfHeight(85.f, false);
        }
        if (Eyes)
        {
            CurrentEyeHeight = 72.f;
            Eyes->SetRelativeLocation(FVector(0.f, 0.f, 72.f));
        }
        SetActorLocation(FVector(-20.f, -45.f, 92.f), false, nullptr, ETeleportType::TeleportPhysics);
        if (AController* Ctrl = GetController())
        {
            Ctrl->SetControlRotation(FRotator(-4.f, -52.f, 0.f));
        }
    }
}

void AAftertoneClinicCharacter::HandleDockAimed(FName TargetMode)
{
    DockAimTarget = TargetMode;
}

void AAftertoneClinicCharacter::OnRequestTravel(FName TargetMapName)
{
    if (VoiceAudio && VoiceAudio->IsPlaying()) VoiceAudio->Stop();
    if (EndingMediaPlayer) EndingMediaPlayer->Close();
    UGameplayStatics::OpenLevel(this, TargetMapName);
}

void AAftertoneClinicCharacter::OnPlayCadence(const FString& CadenceCode)
{
    for (FTimerHandle& H : CadenceTimers)
    {
        GetWorldTimerManager().ClearTimer(H);
    }
    CadenceTimers.Empty();

    float Offset = 0.01f;
    for (int32 i = 0; i < CadenceCode.Len(); ++i)
    {
        const bool bLong = (CadenceCode[i] == TCHAR('L'));
        FTimerHandle Handle;
        FTimerDelegate Del = FTimerDelegate::CreateLambda([WeakThis = TWeakObjectPtr<AAftertoneClinicCharacter>(this), bLong]()
        {
            if (WeakThis.IsValid())
            {
                WeakThis->PlayOneShotSfx(bLong ? TEXT("/Game/Audio/SFX/sfx_knock_long") : TEXT("/Game/Audio/SFX/sfx_knock_short"), 0.85f);
            }
        });
        GetWorldTimerManager().SetTimer(Handle, Del, Offset, false);
        CadenceTimers.Add(Handle);
        Offset += bLong ? 0.52f : 0.28f;
    }
}

void AAftertoneClinicCharacter::OnPlayStorySfx(const FString& SfxAssetPath)
{
    PlayOneShotSfx(*SfxAssetPath, 0.88f);
}

void AAftertoneClinicCharacter::OnLampFlash(bool bLongFlash, bool bReplyDoubleFlash)
{
    LampBeamTimer = bLongFlash ? 0.65f : 0.28f;
    if (bReplyDoubleFlash)
    {
        ChaoReplyTimer = 2.6f;
    }
}

void AAftertoneClinicCharacter::OnEndingStarted(const FAftertoneEndingReport& Report)
{
    if (VoiceAudio && VoiceAudio->IsPlaying()) VoiceAudio->Stop();
    if (RadioAudio && RadioAudio->IsPlaying()) RadioAudio->Stop();
    if (HydHissAudio && HydHissAudio->IsPlaying()) HydHissAudio->Stop();
    if (PipeLeftAudio && PipeLeftAudio->IsPlaying()) PipeLeftAudio->Stop();
    if (PipeRightAudio && PipeRightAudio->IsPlaying()) PipeRightAudio->Stop();
    if (AmbientVentAudio.IsValid()) AmbientVentAudio->SetVolumeMultiplier(0.15f);

    if (Story && Story->IsWalkthroughActive())
    {
        Story->MarkWalkthroughEndingCut(Report.MovieFileName);
        Story->FinishEndingFilm();
        WtEndingArrivalMode = true;
        WtArrivalFramesLeft = 108;
        UpdateCursorMode();
        return;
    }

    const FString MoviePath = FPaths::ConvertRelativePathToFull(
        FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Movies"), Report.MovieFileName));
    if (EndingMediaPlayer && FPaths::FileExists(MoviePath))
    {
        if (EndingMediaSound) EndingMediaSound->Deactivate();
        PendingCinemaAudioPath = FString::Printf(TEXT("/Game/Audio/Cinema/cinema_%s"), *Report.EndingId.ToString());
        EndingMediaPlayer->OpenFile(MoviePath);
        GetWorldTimerManager().SetTimer(EndingFilmFallbackTimer, this, &AAftertoneClinicCharacter::HandleEndingMediaEnded, 48.0f, false);
    }
    else
    {
        // Graceful fallback if video file unavailable -> show arrival report after brief launch beat
        GetWorldTimerManager().SetTimer(EndingFilmFallbackTimer, this, &AAftertoneClinicCharacter::HandleEndingMediaEnded, 3.0f, false);
    }
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::OnTapeSpin()
{
    TapeSpinTimer = 9.0f;
}

void AAftertoneClinicCharacter::HandleCinemaMediaOpened(FString OpenedUrl)
{
    if (EndingMediaPlayer)
    {
        // Always silence native MP4 player audio (UE Movies/*.mp4 are also video-only) so double-audio is impossible
        EndingMediaPlayer->SetNativeVolume(0.f);
    }
    if (!PendingCinemaAudioPath.IsEmpty() && VoiceAudio)
    {
        if (USoundBase* CinemaWav = LoadObject<USoundBase>(nullptr, *PendingCinemaAudioPath))
        {
            if (VoiceAudio->IsPlaying()) VoiceAudio->Stop();
            VoiceAudio->SetSound(CinemaWav);
            VoiceAudio->SetVolumeMultiplier(1.0f);
            VoiceAudio->Play();
        }
        PendingCinemaAudioPath.Empty();
    }
}

void AAftertoneClinicCharacter::HandleEndingMediaEnded()
{
    if (bIntroFilmPlaying)
    {
        FinishIntroFilm();
        return;
    }
    GetWorldTimerManager().ClearTimer(EndingFilmFallbackTimer);
    if (VoiceAudio && VoiceAudio->IsPlaying())
    {
        VoiceAudio->Stop();
    }
    if (EndingMediaPlayer)
    {
        EndingMediaPlayer->Close();
    }
    if (Story)
    {
        Story->FinishEndingFilm();
    }
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::SkipEndingFilm()
{
    HandleEndingMediaEnded();
}

void AAftertoneClinicCharacter::HandleToggleEarpiece()
{
    if (!IsSystemOverlayActive() && Story && !Story->IsAnyConsoleOpen() && !Story->IsEndingActive())
    {
        Story->ToggleEarpieceMode();
        PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_earpiece_mode"), 0.72f);
    }
}

void AAftertoneClinicCharacter::HandleToggleRecLamp()
{
    if (!IsSystemOverlayActive() && Story && !Story->IsAnyConsoleOpen() && !Story->IsEndingActive())
    {
        PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_rec_click"), 0.85f);
        Story->ToggleRecLamp();
    }
}

void AAftertoneClinicCharacter::HandleTogglePassInspect()
{
    if (IsSystemOverlayActive() || bJournalOpen || (Story && (Story->IsAnyConsoleOpen() || Story->IsEndingActive()))) return;
    if (ActiveInspectProp == EAftertoneInspectProp::OldPass) ClosePropInspect();
    else OpenPropInspect(EAftertoneInspectProp::OldPass);
}

void AAftertoneClinicCharacter::HandleToggleJournal()
{
    if (IsSystemOverlayActive() || (Story && Story->IsEndingActive())) return;
    if (Story && Story->IsAnyConsoleOpen()) Story->CloseAllConsoles();
    if (IsInspectingProp()) ClosePropInspect();
    bJournalOpen = !bJournalOpen;
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::HandleSpacePressed()
{
    if (bTitleScreenActive || bPauseMenuOpen) return;
    if (bIntroFilmPlaying)
    {
        SkipIntroFilm();
        return;
    }
    if (Story && Story->IsEndingActive())
    {
        if (Story->GetEndingReport().bPlayingFilm)
        {
            SkipEndingFilm();
        }
        return;
    }
    if (Story && Story->IsPipeOpen() && Story->GetPipeState().bGasSafeLocked)
    {
        Story->PipeKnockPress();
        return;
    }
    if (Story && Story->IsMorseLampOpen())
    {
        Story->MorseLampPress();
        return;
    }
    if (Story && Story->IsTapeEditOpen() && Story->GetTapeEditState().bTransportPlaying)
    {
        Story->TapeEditSetDegaussHeld(true);
        return;
    }
    if (Story && Story->HasActiveDialogue() && Story->GetActiveDialogue().Choices.Num() == 0)
    {
        Story->DismissDialogue();
    }
}

void AAftertoneClinicCharacter::HandleSpaceReleased()
{
    if (!Story) return;
    if (Story->IsPipeOpen() && Story->GetPipeState().bKnockHolding)
    {
        Story->PipeKnockRelease();
    }
    if (Story->IsMorseLampOpen() && Story->GetMorseLampState().bHoldingShutter)
    {
        Story->MorseLampRelease();
    }
    if (Story->IsTapeEditOpen() && Story->GetTapeEditState().bDegaussHeld)
    {
        Story->TapeEditSetDegaussHeld(false);
    }
}

void AAftertoneClinicCharacter::HandleEscapePressed()
{
    if (bTitleScreenActive) return;
    if (bIntroFilmPlaying)
    {
        SkipIntroFilm();
        return;
    }
    if (bPauseMenuOpen)
    {
        ResumeFromPauseMenu();
        return;
    }
    if ((Story && (Story->IsEndingActive() || Story->IsAnyConsoleOpen()))
        || IsInspectingProp()
        || bJournalOpen
        || (Story && Story->HasActiveDialogue() && Story->GetActiveDialogue().Choices.Num() == 0))
    {
        HandleCancelOrBack();
        return;
    }
    bPauseMenuOpen = true;
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::HandleCancelOrBack()
{
    if (Story && Story->IsEndingActive())
    {
        if (Story->GetEndingReport().bPlayingFilm)
        {
            SkipEndingFilm();
        }
        return;
    }
    if (Story && Story->IsAnyConsoleOpen())
    {
        Story->CloseAllConsoles();
        return;
    }
    if (IsInspectingProp())
    {
        ClosePropInspect();
        return;
    }
    if (bJournalOpen)
    {
        bJournalOpen = false;
        UpdateCursorMode();
        return;
    }
    if (Story && Story->HasActiveDialogue() && Story->GetActiveDialogue().Choices.Num() == 0)
    {
        Story->DismissDialogue();
    }
}

void AAftertoneClinicCharacter::HandleChoiceIndex(int32 Index)
{
    if (IsSystemOverlayActive() || !Story || !Story->HasActiveDialogue() || Story->IsAnyConsoleOpen() || Story->IsEndingActive()) return;
    const auto& Choices = Story->GetActiveDialogue().Choices;
    if (Choices.IsValidIndex(Index))
    {
        const FName Cid = Choices[Index].Id;
        if (Cid == TEXT("promise")) PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_rec_click"), 0.85f);
        Story->SelectChoice(Cid);
    }
}

void AAftertoneClinicCharacter::OpenPropInspect(EAftertoneInspectProp Prop)
{
    ActiveInspectProp = Prop;
    InspectTargetRot = FRotator::ZeroRotator;
    ChartSheetLiftAlpha = (Story && Story->IsChartCarbonLifted()) ? 1.f : 0.f;

    const FRotator CardFacing = FRotationMatrix::MakeFromXY(FVector(0.f, 1.f, 0.f), FVector(0.f, 0.f, -1.f)).Rotator();

    if (Prop == EAftertoneInspectProp::OldPass)
    {
        InspectPivot->SetRelativeLocation(FVector(24.f, 0.f, -1.2f));
        InspectMainMesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Props/M15/SM_Prop_Pass")));
        InspectMainMesh->SetRelativeLocation(FVector::ZeroVector);
        InspectMainMesh->SetRelativeRotation(CardFacing);
        InspectMainMesh->SetRelativeScale3D(FVector(1.0f));
        InspectSubMesh->SetVisibility(false);
    }
    else if (Prop == EAftertoneInspectProp::MedicalChart)
    {
        InspectPivot->SetRelativeLocation(FVector(42.f, 0.f, -2.5f));
        InspectMainMesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Props/M15/SM_Prop_Chart_Base")));
        InspectMainMesh->SetRelativeLocation(FVector::ZeroVector);
        InspectMainMesh->SetRelativeRotation(CardFacing);
        InspectMainMesh->SetRelativeScale3D(FVector(1.0f));
        InspectSubMesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Props/M15/SM_Prop_Chart_Sheet")));
        InspectSubMesh->SetRelativeLocation(FVector(0.f, -14.8f, 0.2f));
        InspectSubMesh->SetRelativeRotation(FRotator::ZeroRotator);
        InspectSubMesh->SetVisibility(true);
    }
    else if (Prop == EAftertoneInspectProp::Towline)
    {
        InspectPivot->SetRelativeLocation(FVector(36.f, 0.f, -2.f));
        InspectMainMesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Props/M15/SM_Prop_Towline")));
        InspectMainMesh->SetRelativeLocation(FVector::ZeroVector);
        InspectMainMesh->SetRelativeRotation(CardFacing);
        InspectMainMesh->SetRelativeScale3D(FVector(1.0f));
        InspectSubMesh->SetVisibility(false);
        if (Story) Story->OnTowlineInspected();
    }
    else if (Prop == EAftertoneInspectProp::HeightRoster)
    {
        InspectPivot->SetRelativeLocation(FVector(40.f, 0.f, -2.0f));
        InspectMainMesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Act1/Meshes/SM_Act1_Roster")));
        InspectMainMesh->SetRelativeLocation(FVector::ZeroVector);
        InspectMainMesh->SetRelativeRotation(CardFacing);
        InspectMainMesh->SetRelativeScale3D(FVector(1.0f));
        InspectSubMesh->SetVisibility(false);
        if (Story) Story->OnRosterInspected();
    }
    else if (Prop == EAftertoneInspectProp::CargoManifest)
    {
        ChartSheetLiftAlpha = (Story && Story->IsManifestCarbonLifted()) ? 1.f : 0.f;
        InspectPivot->SetRelativeLocation(FVector(42.f, 0.f, -2.5f));
        InspectMainMesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/M4/Meshes/SM_M4_Manifest_Base")));
        InspectMainMesh->SetRelativeLocation(FVector::ZeroVector);
        InspectMainMesh->SetRelativeRotation(CardFacing);
        InspectMainMesh->SetRelativeScale3D(FVector(1.0f));
        InspectSubMesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/M4/Meshes/SM_M4_Manifest_Sheet")));
        InspectSubMesh->SetRelativeLocation(FVector(0.f, -15.5f, 0.65f));
        InspectSubMesh->SetRelativeRotation(FRotator::ZeroRotator);
        InspectSubMesh->SetVisibility(true);
    }

    InspectMainMesh->SetVisibility(true);
    InspectKeyLight->SetIntensity(520.f);
    RefreshPropInspectVisuals();
    PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_paper_flip"), 0.65f);
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::ClosePropInspect()
{
    ActiveInspectProp = EAftertoneInspectProp::None;
    InspectMainMesh->SetVisibility(false);
    InspectSubMesh->SetVisibility(false);
    InspectKeyLight->SetIntensity(0.f);
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::RefreshPropInspectVisuals()
{
    if (!Story || !InspectMainMesh) return;
    if (ActiveInspectProp == EAftertoneInspectProp::OldPass)
    {
        const TCHAR* BackMatPath = Story->IsPassTapePressed()
            ? TEXT("/Game/Props/M15/Materials/M_PassBack_Pressed")
            : TEXT("/Game/Props/M15/Materials/M_PassBack_Curled");
        if (UMaterialInterface* BackMat = LoadObject<UMaterialInterface>(nullptr, BackMatPath))
        {
            const TArray<FName> SlotNames = InspectMainMesh->GetMaterialSlotNames();
            for (int32 i = 0; i < SlotNames.Num(); ++i)
            {
                if (SlotNames[i].ToString().Contains(TEXT("Back"), ESearchCase::IgnoreCase))
                {
                    InspectMainMesh->SetMaterial(i, BackMat);
                    break;
                }
            }
        }
    }
}

void AAftertoneClinicCharacter::HandleInspectAction()
{
    if (!IsInspectingProp())
    {
        const bool bNeedPointer = IsSystemOverlayActive()
            || bJournalOpen
            || (Story && Story->IsAnyConsoleOpen())
            || (Story && Story->IsEndingActive())
            || (Story && Story->HasActiveDialogue() && Story->GetActiveDialogue().Choices.Num() > 0);
        if (!bNeedPointer && !(Story && Story->IsWalkthroughActive()))
        {
            ReassertGameViewportCapture();
        }
        return;
    }
    if (!Story) return;

    if (ActiveInspectProp == EAftertoneInspectProp::OldPass)
    {
        const float NormYaw = FMath::Abs(FMath::UnwindDegrees(InspectTargetRot.Yaw));
        if (NormYaw < 95.f)
        {
            InspectTargetRot.Yaw = 180.f;
            PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_paper_flip"), 0.70f);
        }
        else if (!Story->IsPassTapePressed())
        {
            Story->OnPassTapePressed();
            RefreshPropInspectVisuals();
            PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_paper_flip"), 0.85f);
        }
        return;
    }
    if (ActiveInspectProp == EAftertoneInspectProp::MedicalChart)
    {
        if (!Story->IsChartCarbonLifted())
        {
            Story->OnChartCarbonLifted();
            ChartSheetLiftAlpha = 1.f;
            PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_paper_flip"), 0.85f);
        }
        else
        {
            ChartSheetLiftAlpha = (ChartSheetLiftAlpha > 0.5f) ? 0.f : 1.f;
            PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_paper_flip"), 0.65f);
        }
        return;
    }
    if (ActiveInspectProp == EAftertoneInspectProp::CargoManifest)
    {
        if (!Story->IsManifestCarbonLifted())
        {
            Story->OnManifestCarbonLifted();
            ChartSheetLiftAlpha = 1.f;
            PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_paper_flip"), 0.85f);
        }
        else
        {
            ChartSheetLiftAlpha = (ChartSheetLiftAlpha > 0.5f) ? 0.f : 1.f;
            PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_paper_flip"), 0.65f);
        }
        return;
    }
    if (ActiveInspectProp == EAftertoneInspectProp::Towline || ActiveInspectProp == EAftertoneInspectProp::HeightRoster)
    {
        InspectTargetRot.Yaw += 90.f;
        PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_paper_flip"), 0.50f);
    }
}

FString AAftertoneClinicCharacter::GetInspectTitle() const
{
    switch (ActiveInspectProp)
    {
    case EAftertoneInspectProp::OldPass: return TEXT("旧挂绳工牌 // WC-COM-0419");
    case EAftertoneInspectProp::MedicalChart:
        return (Story && Story->IsChartCarbonLifted())
            ? TEXT("低温病历夹 · 蓝色复写底联（站时 00:17）")
            : TEXT("低温病历夹 · C-07 维持与供氧记录");
    case EAftertoneInspectProp::Towline: return TEXT("救生柜 #02 // 双锁牵引绳（梁秋标记）");
    case EAftertoneInspectProp::HeightRoster: return TEXT("轮班宿舍 // 第七苗圃六个孩子身高与声纹册");
    case EAftertoneInspectProp::CargoManifest:
        return (Story && Story->IsManifestCarbonLifted())
            ? TEXT("货运载重票 · 蓝色复写底联（站时 00:17）")
            : TEXT("货运载重票 · FRT-006-O2 临时转乘改填单");
    default: return FString();
    }
}

FString AAftertoneClinicCharacter::GetInspectReadout() const
{
    if (!Story) return FString();
    switch (ActiveInspectProp)
    {
    case EAftertoneInspectProp::OldPass:
        if (Story->IsPassTapePressed())
        {
            return TEXT("背面胶带已压平，盖住“临时”二字，露出末尾那个“你”字：“末班到港，叫我接你”。—— 是岑遥留给你的字。");
        }
        return (FMath::Abs(FMath::UnwindDegrees(InspectTargetRot.Yaw)) >= 95.f)
            ? TEXT("背面印着东海回收港至望潮号的换班路线。泛黄胶带盖住了“临时”，右端卷起遮住了最后一个字。")
            : TEXT("望潮号民用转运及检修站，借调报务员阿澄的旧工牌。翻到背面看看挂绳胶带下写了什么。");
    case EAftertoneInspectProp::MedicalChart:
        if (Story->IsChartCarbonLifted())
        {
            return TEXT("蓝纸压痕底联：站时 00:17，梁秋左手签收六份儿童应急呼吸面罩，加盖“六人转乘”而港务签收栏空白。拖拽倾斜角度可细察压痕。");
        }
        return TEXT("“温控货六箱”下写着岑遥的批注：家属床位撤销后只能从货运续领生活氧，另拨夜灯一盏（理由：怕黑）。下页粘着一张蓝色复写底联。");
    case EAftertoneInspectProp::Towline:
        return Story->HasFlag(TEXT("line"))
            ? TEXT("已取下双锁牵引绳！每隔一米打有一处单结，第二枚黄铜锁爪缠着黑色防滑带——立即返回潮汐泵房操作井口绞盘接出梁秋！")
            : TEXT("每隔一米打有一处单结，姓名条写着“梁秋，教幼儿打结用”。第二枚黄铜锁爪缠着黑色防滑带，方便左手旧伤单手扣合。");
    case EAftertoneInspectProp::HeightRoster:
        return TEXT("印着“家属床位暂时撤销”的合同背面，梁秋写着六行：小穗（母：陆禾）、小南、晏晏、豆子、虾米、阿照，附有身高增长刻度与报数声纹。");
    case EAftertoneInspectProp::CargoManifest:
        if (Story->IsManifestCarbonLifted())
        {
            return TEXT("蓝色复写底联：站时 00:17，过磅联上六份儿童呼吸面罩还在向苗圃转运，梁秋左手签收的最后一笔极轻，斜过冷光清晰可见！");
        }
        return TEXT("旧票“温控货六箱”在撤离当晚被货运组紧急改填为“临时转乘六人”，等床位组合册的骑缝章栏却是白的。左键揭开查看下页蓝色复写底联！");
    default: return FString();
    }
}

FString AAftertoneClinicCharacter::GetInspectHintBar() const
{
    switch (ActiveInspectProp)
    {
    case EAftertoneInspectProp::OldPass:
        if (Story && Story->IsPassTapePressed()) return TEXT("[鼠标移动] 旋转翻看   ｜   [E / G / Esc] 收回胸前");
        return (FMath::Abs(FMath::UnwindDegrees(InspectTargetRot.Yaw)) >= 95.f)
            ? TEXT("[鼠标左键] 用指腹压平卷起的胶带   ｜   [鼠标移动] 旋转   ｜   [E / G / Esc] 收起")
            : TEXT("[鼠标左键] 翻至背面   ｜   [鼠标移动] 旋转检视   ｜   [E / G / Esc] 收起");
    case EAftertoneInspectProp::MedicalChart:
        return (Story && Story->IsChartCarbonLifted())
            ? TEXT("[鼠标移动] 倾斜角度借冷光看压痕   ｜   [鼠标左键] 翻合首页   ｜   [E / Esc] 放回工作台")
            : TEXT("[鼠标左键] 揭开首页查看蓝色复写底联   ｜   [鼠标移动] 旋转   ｜   [E / Esc] 放回工作台");
    case EAftertoneInspectProp::Towline:
        return TEXT("[鼠标移动] 旋转检查黄铜双锁与防滑缠带   ｜   [鼠标左键] 翻转 90°   ｜   [E / Esc] 收起");
    case EAftertoneInspectProp::HeightRoster:
        return TEXT("[鼠标移动] 旋转细看六名儿童身高刻度与声纹记录   ｜   [E / Esc] 放回书桌");
    case EAftertoneInspectProp::CargoManifest:
        return (Story && Story->IsManifestCarbonLifted())
            ? TEXT("[鼠标移动] 倾斜角度借冷光细察梁秋 00:17 签收压痕   ｜   [鼠标左键] 翻合首页   ｜   [E / Esc] 放回桌面")
            : TEXT("[鼠标左键] 揭开货运票查看 00:17 蓝色复写底联   ｜   [鼠标移动] 旋转   ｜   [E / Esc] 放回桌面");
    default: return FString();
    }
}

void AAftertoneClinicCharacter::HandleQuickSave()
{
    if (bTitleScreenActive || bIntroFilmPlaying || !Story || Story->IsEndingActive()) return;
    FString Err;
    if (Story->SaveToDisk(&Err))
    {
        if (HudWidget.IsValid())
        {
            HudWidget->RebuildDynamicSections();
            HudWidget->PushToast(TEXT("航行日志已保存（F5）"));
        }
    }
    else if (HudWidget.IsValid()) HudWidget->PushToast(TEXT("保存失败：") + Err);
}

void AAftertoneClinicCharacter::HandleQuickLoad()
{
    if (bIntroFilmPlaying || !Story) return;
    FString Err;
    if (Story->LoadFromDisk(&Err))
    {
        bTitleScreenActive = false;
        bPauseMenuOpen = false;
        bJournalOpen = false;
        Story->MarkTitleScreenDismissed();
        if (EndingMediaPlayer) EndingMediaPlayer->Close();
        const FName SavedRoom = Story->GetCurrentRoom();
        const bool bSavedInAct1 = (SavedRoom == TEXT("dock") || SavedRoom == TEXT("commons") || SavedRoom == TEXT("quarters"));
        const bool bSavedInClinic = (SavedRoom == TEXT("clinic"));
        const bool bSavedInMedical = (SavedRoom == TEXT("pumps") || SavedRoom == TEXT("garden") || SavedRoom == TEXT("cradle"));
        const bool bSavedInRelay = (SavedRoom == TEXT("lift") || SavedRoom == TEXT("archive") || SavedRoom == TEXT("antenna"));

        if (bSavedInAct1 && !bIsAct1Level)
        {
            OnRequestTravel(TEXT("/Game/Maps/L_Act1_Wangchao"));
            return;
        }
        if (bSavedInClinic && !bIsClinicLevel)
        {
            OnRequestTravel(TEXT("/Game/Maps/L_Clinic_Awakening"));
            return;
        }
        if (bSavedInMedical && !bIsMedicalLowerLevel)
        {
            const FName Tag = (SavedRoom == TEXT("garden")) ? FName(TEXT("to_garden"))
                : ((SavedRoom == TEXT("cradle")) ? FName(TEXT("to_cradle")) : FName(NAME_None));
            Story->SetPendingSpawnTag(Tag);
            OnRequestTravel(TEXT("/Game/Maps/L_Medical_Lower"));
            return;
        }
        if (bSavedInRelay && !bIsRelayUpperLevel)
        {
            const FName Tag = (SavedRoom == TEXT("archive")) ? FName(TEXT("to_archive"))
                : ((SavedRoom == TEXT("antenna")) ? FName(TEXT("to_antenna")) : FName(NAME_None));
            Story->SetPendingSpawnTag(Tag);
            OnRequestTravel(TEXT("/Game/Maps/L_Relay_Upper"));
            return;
        }

        // Always restore standing posture when quick-loading (prevents staying crouched if loaded from inside the 3D Vent Tunnel)
        if (UCapsuleComponent* Cap = GetCapsuleComponent())
        {
            Cap->SetCapsuleHalfHeight(85.f, false);
        }
        if (Eyes)
        {
            CurrentEyeHeight = 72.f;
            Eyes->SetRelativeLocation(FVector(0.f, 0.f, 72.f));
        }

        if (bIsAct1Level)
        {
            if (SavedRoom == TEXT("dock")) SetActorLocation(FVector(-620.f, 0.f, 92.f), false, nullptr, ETeleportType::TeleportPhysics);
            else if (SavedRoom == TEXT("commons")) SetActorLocation(FVector(0.f, 0.f, 92.f), false, nullptr, ETeleportType::TeleportPhysics);
            else if (SavedRoom == TEXT("quarters")) SetActorLocation(FVector(0.f, 620.f, 92.f), false, nullptr, ETeleportType::TeleportPhysics);
            if (AmbientVentAudio.IsValid()) AmbientVentAudio->SetVolumeMultiplier(1.0f);
            if (RadioAudio && !RadioAudio->IsPlaying()) RadioAudio->Play();
            if (BuoyLoopAudio && !BuoyLoopAudio->IsPlaying()) BuoyLoopAudio->Play();
        }
        else if (bIsMedicalLowerLevel)
        {
            if (SavedRoom == TEXT("pumps")) SetActorLocation(FVector(-780.f, 0.f, 92.f), false, nullptr, ETeleportType::TeleportPhysics);
            else if (SavedRoom == TEXT("garden")) SetActorLocation(FVector(-15.f, 0.f, 92.f), false, nullptr, ETeleportType::TeleportPhysics);
            else if (SavedRoom == TEXT("cradle")) SetActorLocation(FVector(820.f, 0.f, 92.f), false, nullptr, ETeleportType::TeleportPhysics);
        }
        else if (bIsRelayUpperLevel)
        {
            if (SavedRoom == TEXT("lift")) SetActorLocation(FVector(-780.f, 0.f, 92.f), false, nullptr, ETeleportType::TeleportPhysics);
            else if (SavedRoom == TEXT("archive")) SetActorLocation(FVector(50.f, 0.f, 92.f), false, nullptr, ETeleportType::TeleportPhysics);
            else if (SavedRoom == TEXT("antenna")) SetActorLocation(FVector(860.f, 0.f, 92.f), false, nullptr, ETeleportType::TeleportPhysics);
        }
        if (bIsClinicLevel && Story->HasFlag(TEXT("awakened")) && !bInSeatedIdle)
        {
            bWakeTriggered = true;
            EnterCenYaoSeatedIdle();
        }
        RefreshM3CastVisibility();
        RefreshAllInteractables(false);
        UpdateCursorMode();
        if (HudWidget.IsValid())
        {
            HudWidget->RebuildDynamicSections();
            HudWidget->PushToast(TEXT("已读取上次保存的航行日志（F9）"));
        }
    }
    else if (HudWidget.IsValid()) HudWidget->PushToast(TEXT("读取失败：") + Err);
}

void AAftertoneClinicCharacter::UpdateRoomTracking()
{
    if (!Story) return;
    const FVector P = GetActorLocation();

    if (bIsAct1Level)
    {
        const FName NewRoom = (P.X < -440.f) ? TEXT("dock") : ((P.Y > 460.f) ? TEXT("quarters") : TEXT("commons"));
        if (Story->GetCurrentRoom() != NewRoom)
        {
            Story->SetCurrentRoom(NewRoom);
            if (RadioAudio)
            {
                const TCHAR* RadioPath = (NewRoom == TEXT("dock")) ? TEXT("/Game/Audio/Radio/radio_dock") : TEXT("/Game/Audio/Radio/radio_commons");
                if (USoundBase* Snd = LoadObject<USoundBase>(nullptr, RadioPath))
                {
                    if (RadioAudio->GetSound() != Snd)
                    {
                        RadioAudio->SetSound(Snd);
                        RadioAudio->Play();
                    }
                }
            }
        }
    }
    else if (bIsMedicalLowerLevel)
    {
        const FName NewRoom = (P.X < -100.f) ? TEXT("pumps") : ((P.X < 700.f) ? TEXT("garden") : TEXT("cradle"));
        if (Story->GetCurrentRoom() != NewRoom)
        {
            Story->SetCurrentRoom(NewRoom);
            if (RadioAudio)
            {
                const TCHAR* RadioPath = (NewRoom == TEXT("cradle"))
                    ? TEXT("/Game/Audio/M3/Radio/radio_cradle")
                    : TEXT("/Game/Audio/M3/Radio/radio_garden");
                if (USoundBase* Snd = LoadObject<USoundBase>(nullptr, RadioPath))
                {
                    if (RadioAudio->GetSound() != Snd)
                    {
                        RadioAudio->SetSound(Snd);
                        RadioAudio->Play();
                    }
                }
            }
        }
    }
    else if (bIsRelayUpperLevel)
    {
        const FName NewRoom = (P.X < -100.f) ? TEXT("lift") : ((P.X < 700.f) ? TEXT("archive") : TEXT("antenna"));
        if (Story->GetCurrentRoom() != NewRoom)
        {
            Story->SetCurrentRoom(NewRoom);
            if (RadioAudio)
            {
                const TCHAR* RadioPath = (NewRoom == TEXT("antenna"))
                    ? TEXT("/Game/Audio/M4/Radio/radio_antenna")
                    : TEXT("/Game/Audio/M4/Radio/radio_lift");
                if (USoundBase* Snd = LoadObject<USoundBase>(nullptr, RadioPath))
                {
                    if (RadioAudio->GetSound() != Snd)
                    {
                        RadioAudio->SetSound(Snd);
                        RadioAudio->Play();
                    }
                }
            }
        }
    }
}

void AAftertoneClinicCharacter::UpdateM4RelayMachinery(float DeltaSeconds)
{
    if (!bIsRelayUpperLevel || !Story) return;

    // 1. Cargo Lift Platform & Copper Seal smoothly rise 220 cm from dark shaft pit upon circuit energize!
    const bool bRaised = Story->HasFlag(TEXT("circuit"));
    if (RelayLiftPlatformActor.IsValid())
    {
        const FVector TargetLoc = bRaised ? LiftPlatformRaisedLoc : (LiftPlatformRaisedLoc - FVector(0.f, 0.f, 220.f));
        const FVector Cur = RelayLiftPlatformActor->GetActorLocation();
        if (!Cur.Equals(TargetLoc, 0.3f))
        {
            RelayLiftPlatformActor->SetActorLocation(FMath::VInterpConstantTo(Cur, TargetLoc, DeltaSeconds, 95.f));
        }
    }
    if (RelayCopperSealActor.IsValid())
    {
        const FVector TargetLoc = bRaised ? CopperSealRaisedLoc : (CopperSealRaisedLoc - FVector(0.f, 0.f, 220.f));
        const FVector Cur = RelayCopperSealActor->GetActorLocation();
        if (!Cur.Equals(TargetLoc, 0.3f))
        {
            RelayCopperSealActor->SetActorLocation(FMath::VInterpConstantTo(Cur, TargetLoc, DeltaSeconds, 95.f));
        }
    }

    // 2. Giant Outer-Ring Parabolic Dish outside 270-degree glass bow smoothly rotates with RF/17 or CX-NAV Kepler phase!
    if (OuterDishRotatorActor.IsValid())
    {
        float TargetYaw = Story->HasFlag(TEXT("signal")) ? 54.f : Story->GetActiveDishYawDeg();
        if (Story->HasFlag(TEXT("ferry")) && !Story->HasFlag(TEXT("signal")))
        {
            TargetYaw = FMath::Clamp(Story->GetOrbitDockState().PhaseDeg * 1.4f, -65.f, 65.f);
        }
        const FRotator Cur = OuterDishRotatorActor->GetActorRotation();
        const FRotator Next = FMath::RInterpTo(Cur, FRotator(0.f, TargetYaw, 0.f), DeltaSeconds, 3.5f);
        OuterDishRotatorActor->SetActorRotation(Next);
    }

    // 3. Open-Reel Master Tape Spools spin smoothly around their horizontal Y spindle axle!
    if (Story->GetTapeEditState().bTransportPlaying)
    {
        TapeSpinTimer = FMath::Max(TapeSpinTimer, 0.35f);
    }
    if (TapeSpinTimer > 0.f)
    {
        TapeSpinTimer = FMath::Max(0.f, TapeSpinTimer - DeltaSeconds);
        const FQuat ReelSpin(FVector::RightVector, FMath::DegreesToRadians(DeltaSeconds * 165.f));
        if (TapeReelLeftActor.IsValid()) TapeReelLeftActor->AddActorLocalRotation(ReelSpin);
        if (TapeReelRightActor.IsValid()) TapeReelRightActor->AddActorLocalRotation(ReelSpin);
    }
}

void AAftertoneClinicCharacter::UpdateChaoXunHover(float DeltaSeconds)
{
    const float T = GetWorld()->GetTimeSeconds();
    if (ChaoXunShipActor.IsValid())
    {
        FVector TargetBase = ChaoXunBaseLoc;
        float Prog = 0.f;
        if (bIsRelayUpperLevel && Story)
        {
            Prog = Story->HasFlag(TEXT("signal")) ? 1.0f : Story->GetOrbitDockState().ApproachProgress;
            const FVector CloseHoldLoc(1760.f, -260.f, 180.f);
            TargetBase = FMath::Lerp(ChaoXunBaseLoc, CloseHoldLoc, FMath::Clamp(Prog, 0.f, 1.f));
            if (Story->HasFlag(TEXT("sent")))
            {
                const FName Aim = !DockAimTarget.IsNone() ? DockAimTarget : Story->GetSentMode();
                if (Aim == TEXT("nurseryAim"))
                {
                    TargetBase = FVector(1680.f, 240.f, 175.f);
                }
                else if (Aim == TEXT("wellAim"))
                {
                    TargetBase = FVector(1680.f, -360.f, 175.f);
                }
            }
            ChaoXunCurrentLoc = FMath::VInterpTo(ChaoXunCurrentLoc, TargetBase, DeltaSeconds, 1.35f);
        }
        else
        {
            ChaoXunCurrentLoc = ChaoXunBaseLoc;
        }

        const FVector Drift(FMath::Sin(T * 0.25f) * 20.f, FMath::Cos(T * 0.18f) * 12.f, FMath::Sin(T * 0.34f) * 14.f);
        ChaoXunShipActor->SetActorLocation(ChaoXunCurrentLoc + Drift);

        // Move & shift Chao Xun exterior nav light from Amber -> Emerald Green as Kepler rendezvous approaches!
        if (bIsRelayUpperLevel && ChaoXunDockNavLight.IsValid())
        {
            if (AActor* NavOwner = ChaoXunDockNavLight->GetOwner())
            {
                NavOwner->SetActorLocation(ChaoXunCurrentLoc + Drift + FVector(-110.f, 70.f, 6.f));
            }
            const FLinearColor AmberCol(1.0f, 0.62f, 0.14f, 1.0f);
            const FLinearColor EmeraldCol(0.16f, 1.0f, 0.58f, 1.0f);
            ChaoXunDockNavLight->SetLightColor(FMath::Lerp(AmberCol, EmeraldCol, FMath::Clamp(Prog, 0.f, 1.f)));
            ChaoXunDockNavLight->SetIntensity(FMath::Lerp(1400.f, 4800.f, FMath::Clamp(Prog, 0.f, 1.f)));
        }
        if (bIsRelayUpperLevel && ChaoXunReplyLight.IsValid())
        {
            if (AActor* RepOwner = ChaoXunReplyLight->GetOwner())
            {
                RepOwner->SetActorLocation(ChaoXunCurrentLoc + Drift + FVector(-155.f, 55.f, 12.f));
            }
        }
    }

    const bool bManualShutterHeld = (Story && Story->IsMorseLampOpen() && Story->GetMorseLampState().bHoldingShutter);
    if (LampBeamTimer > 0.f)
    {
        LampBeamTimer = FMath::Max(0.f, LampBeamTimer - DeltaSeconds);
    }
    if (SignalLampBeamLight.IsValid())
    {
        SignalLampBeamLight->SetIntensity((LampBeamTimer > 0.f || bManualShutterHeld) ? 32000.f : 0.f);
    }

    if (ChaoReplyTimer > 0.f)
    {
        ChaoReplyTimer = FMath::Max(0.f, ChaoReplyTimer - DeltaSeconds);
        if (ChaoXunReplyLight.IsValid())
        {
            const bool bFlashOn = (ChaoReplyTimer > 1.25f && ChaoReplyTimer < 1.60f) || (ChaoReplyTimer > 0.45f && ChaoReplyTimer < 0.80f);
            ChaoXunReplyLight->SetIntensity(bFlashOn ? 52000.f : 0.f);
        }
    }
    else if (ChaoXunReplyLight.IsValid())
    {
        // On B2 Ferry route before Morse handshake completes, Chao Xun periodically flashes Morse R (· — ·) outside 270 deg glass!
        if (bIsRelayUpperLevel && Story && Story->HasFlag(TEXT("ferry")) && !Story->HasFlag(TEXT("morse_ok")))
        {
            const float Cyc = FMath::Fmod(T, 3.6f);
            const bool bBeacon = (Cyc >= 0.20f && Cyc <= 0.42f)
                || (Cyc >= 0.72f && Cyc <= 1.32f)
                || (Cyc >= 1.62f && Cyc <= 1.84f);
            ChaoXunReplyLight->SetIntensity(bBeacon ? 42000.f : 0.f);
        }
        else
        {
            ChaoXunReplyLight->SetIntensity(0.f);
        }
    }
}

void AAftertoneClinicCharacter::UpdateV20WorldEffects(float DeltaSeconds)
{
    if (Story)
    {
        Story->TickV20RealtimeSystems(DeltaSeconds);
    }
    if (!bIsMedicalLowerLevel || !Story) return;

    const float T = GetWorld()->GetTimeSeconds();

    // 1. Spin 3D Red Handwheel Valves cleanly around their local Y spindle when turned!
    for (int32 i = 0; i < PumpValveActors.Num(); ++i)
    {
        if (PumpValveSpinRemaining.IsValidIndex(i) && PumpValveSpinRemaining[i] > 0.f && PumpValveActors[i].IsValid())
        {
            const float Step = FMath::Min(PumpValveSpinRemaining[i], DeltaSeconds * 360.f);
            PumpValveSpinRemaining[i] -= Step;
            if (AAftertoneInteractableActor* IA = Cast<AAftertoneInteractableActor>(PumpValveActors[i].Get()))
            {
                if (IA->PrimaryMesh)
                {
                    IA->PrimaryMesh->AddLocalRotation(FQuat(FVector::RightVector, FMath::DegreesToRadians(Step)));
                }
            }
        }
    }

    // 2. Toggle & pulse high-pressure steam plumes (Niagara VFX preferred, legacy mesh fallback) & crimson alert lights on faulty valves 0 (NW) & 2 (SE)!
    static const int32 LeakValveIdx[2] = { 0, 2 };
    for (int32 k = 0; k < 2; ++k)
    {
        const bool bLeaking = !Story->IsPumpValveFixed(LeakValveIdx[k]);
        if (SteamValveActors[k].IsValid())
        {
            if (UNiagaraComponent* NC = SteamValveActors[k]->FindComponentByClass<UNiagaraComponent>())
            {
                SteamValveActors[k]->SetActorHiddenInGame(false);
                if (bLeaking && !NC->IsActive()) NC->Activate(true);
                else if (!bLeaking && NC->IsActive()) NC->Deactivate();
            }
            else
            {
                SteamValveActors[k]->SetActorHiddenInGame(!bLeaking);
                if (bLeaking)
                {
                    const float Billow = 1.0f + 0.14f * FMath::Sin(T * 11.5f + k * 1.9f);
                    SteamValveActors[k]->SetActorScale3D(FVector(Billow, 1.15f * Billow, Billow));
                }
            }
        }
        if (ValveAlertLights[k].IsValid())
        {
            const float Pulse = 0.55f + 0.45f * FMath::Sin(T * 6.4f + k * 2.1f);
            ValveAlertLights[k]->SetIntensity(bLeaking ? (320.f * Pulse) : 0.f);
        }
    }

    // 3. Animate periodic 4.0s Steam Jet Hazards (Niagara VFX preferred) & flickering crimson lights inside 3D Upper Maintenance Vent Tunnel!
    for (int32 j = 0; j < 2; ++j)
    {
        if (VentJetActors[j].IsValid())
        {
            const float Phase = FMath::Fmod(T + j * 2.0f, 4.0f);
            const bool bJetOn = (Phase >= 2.15f);
            if (UNiagaraComponent* NC = VentJetActors[j]->FindComponentByClass<UNiagaraComponent>())
            {
                VentJetActors[j]->SetActorHiddenInGame(false);
                if (bJetOn && !NC->IsActive()) NC->Activate(true);
                else if (!bJetOn && NC->IsActive()) NC->Deactivate();
            }
            else
            {
                VentJetActors[j]->SetActorHiddenInGame(!bJetOn);
                if (bJetOn)
                {
                    const float Ramp = FMath::Clamp((Phase - 2.15f) / 0.25f, 0.2f, 1.0f);
                    const float Billow = 1.0f + 0.12f * FMath::Sin(T * 15.f + j);
                    VentJetActors[j]->SetActorScale3D(FVector(0.85f * Ramp * Billow, 1.12f * Ramp, 0.85f * Ramp * Billow));
                }
            }
        }
    }
    for (int32 k = 0; k < VentLightComps.Num(); ++k)
    {
        if (VentLightComps[k].IsValid())
        {
            const float Flick = 0.68f + 0.32f * FMath::Sin(T * (3.2f + k * 0.7f) + k * 1.3f);
            VentLightComps[k]->SetIntensity(220.f * Flick);
        }
    }
}

void AAftertoneClinicCharacter::RefreshM3CastVisibility()
{
    if (!bIsMedicalLowerLevel || !Story) return;

    const bool bIsMed = (Story->GetRoute() == TEXT("medical"));
    const bool bRescued = bIsMed && Story->HasFlag(TEXT("rescuedLiang"));
    const bool bNursery = bIsMed && Story->HasFlag(TEXT("nursery"));
    const bool bResonance = bIsMed && Story->HasFlag(TEXT("resonance"));
    const bool bSling = bIsMed && Story->HasFlag(TEXT("slingBag"));
    const bool bBoarded = bIsMed && Story->HasFlag(TEXT("boarded"));
    const bool bSix = bIsMed && (Story->GetBoardedMode() == TEXT("six"));

    auto SetVis = [&](FName Tag, bool bVisible)
    {
        if (TWeakObjectPtr<AActor>* Found = M3CastActors.Find(Tag))
        {
            if (Found->IsValid())
            {
                Found->Get()->SetActorHiddenInGame(!bVisible);
            }
        }
    };

    // Pumps & Garden cast
    SetVis(TEXT("Cast_LiangQiu_Pumps"), bRescued && !bResonance && !bBoarded);
    SetVis(TEXT("Cast_LiangQiu_Garden"), bRescued && bResonance && !bBoarded);
    SetVis(TEXT("Cast_XiaoSui_Garden"), bResonance && !bBoarded);
    SetVis(TEXT("Cast_Kid_Outer1"), bResonance && !bBoarded);
    SetVis(TEXT("Cast_Kid_Outer2"), bResonance && !bBoarded);
    SetVis(TEXT("Cast_Kid_Inner1"), bResonance && !bBoarded && (bNursery || bSling));
    SetVis(TEXT("Cast_Kid_Inner2"), bResonance && !bBoarded && (bNursery || bSling));
    SetVis(TEXT("Cast_Kid_Inner3"), bResonance && !bBoarded && (bNursery || bSling));

    // Escape Pod Bay cast (exact survivor count visible inside pod cabin!)
    SetVis(TEXT("Cast_Pod_LiangQiu"), bBoarded && bRescued);
    SetVis(TEXT("Cast_Pod_Kid1"), bBoarded);
    SetVis(TEXT("Cast_Pod_Kid2"), bBoarded);
    SetVis(TEXT("Cast_Pod_Kid3"), bBoarded);
    SetVis(TEXT("Cast_Pod_Kid4"), bBoarded && bSix);
    SetVis(TEXT("Cast_Pod_Kid5"), bBoarded && bSix);
    SetVis(TEXT("Cast_Pod_Kid6"), bBoarded && bSix);
}

void AAftertoneClinicCharacter::UpdateM3LivingCast(float DeltaSeconds)
{
    if (!bIsMedicalLowerLevel) return;
    const float T = GetWorld()->GetTimeSeconds();
    if (HeroSpeechTimer > 0.f)
    {
        HeroSpeechTimer = FMath::Max(0.f, HeroSpeechTimer - DeltaSeconds);
    }

    int32 Idx = 0;
    for (const TPair<FName, TWeakObjectPtr<AActor>>& Pair : M3CastActors)
    {
        ++Idx;
        AActor* A = Pair.Value.Get();
        if (!A || A->IsHidden()) continue;
        USkeletalMeshComponent* Sk = nullptr;
        TArray<USkeletalMeshComponent*> SkComps;
        A->GetComponents<USkeletalMeshComponent>(SkComps);
        for (USkeletalMeshComponent* C : SkComps)
        {
            if (C && C->GetName().Contains(TEXT("Face"), ESearchCase::IgnoreCase))
            {
                Sk = C;
                break;
            }
        }
        if (!Sk && SkComps.Num() > 0) Sk = SkComps[0];
        if (!Sk) continue;

        // Natural asynchronous blinking every ~3.8-4.7 seconds per character
        const float Period = 3.7f + (Idx % 5) * 0.35f;
        const float Phase = FMath::Fmod(T + Idx * 1.13f, Period);
        float Blink = 0.f;
        if (Phase < 0.16f)
        {
            Blink = FMath::Sin((Phase / 0.16f) * PI);
        }
        Sk->SetMorphTarget(TEXT("AK_09_EyeBlinkLeft"), Blink);
        Sk->SetMorphTarget(TEXT("AK_10_EyeBlinkRight"), Blink);

        // Warm gentle micro-expression
        const bool bIsXiaoSui = Pair.Key.ToString().Contains(TEXT("XiaoSui"));
        const bool bIsLiang = Pair.Key.ToString().Contains(TEXT("LiangQiu"));
        if (bIsLiang || bIsXiaoSui)
        {
            Sk->SetMorphTarget(TEXT("AK_44_MouthSmileLeft"), 0.14f);
            Sk->SetMorphTarget(TEXT("AK_45_MouthSmileRight"), 0.14f);
        }

        // Smooth Mandarin speech articulation using verified imported ARKit + Viseme morph targets
        const bool bSpeaking = (HeroSpeechTimer > 0.f && Pair.Key == ActiveHeroSpeakerTag)
            || (VoiceAudio && VoiceAudio->IsPlaying() && bIsLiang);
        if (bSpeaking)
        {
            const float Syllable = 0.5f + 0.5f * FMath::Sin(T * 14.5f) * FMath::Cos(T * 6.3f);
            const float PhraseGate = FMath::Clamp(0.35f + 0.65f * FMath::Sin(T * 2.7f + 0.4f), 0.f, 1.f);
            const float Open = Syllable * PhraseGate * 0.52f;
            const float Funnel = FMath::Max(0.f, FMath::Sin(T * 8.1f)) * PhraseGate * 0.42f;
            const float Spread = FMath::Max(0.f, FMath::Cos(T * 9.4f)) * PhraseGate * 0.36f;
            Sk->SetMorphTarget(TEXT("AK_25_JawOpen"), Open);
            Sk->SetMorphTarget(TEXT("AA_VI_10_aa"), Open * 0.78f);
            Sk->SetMorphTarget(TEXT("AK_32_MouthFunnel"), Funnel);
            Sk->SetMorphTarget(TEXT("AA_VI_11_E"), Spread);
        }
        else if (bIsLiang || bIsXiaoSui)
        {
            Sk->SetMorphTarget(TEXT("AK_25_JawOpen"), 0.f);
            Sk->SetMorphTarget(TEXT("AA_VI_10_aa"), 0.f);
            Sk->SetMorphTarget(TEXT("AK_32_MouthFunnel"), 0.f);
            Sk->SetMorphTarget(TEXT("AA_VI_11_E"), 0.f);
        }
    }
}

void AAftertoneClinicCharacter::UpdateFocusRaycast()
{
    FocusedActor.Reset();
    FocusedPrompt.Empty();
    if (IsSystemOverlayActive() || IsInspectingProp() || bJournalOpen || (Story && (Story->IsAnyConsoleOpen() || Story->IsEndingActive()))) return;

    const FVector Start = Eyes->GetComponentLocation();
    const FVector Dir = Eyes->GetForwardVector();
    const FVector End = Start + Dir * 340.f;

    FCollisionQueryParams Params(SCENE_QUERY_STAT(AftertoneFocus), false, this);
    TArray<FHitResult> Hits;
    if (GetWorld()->LineTraceMultiByChannel(Hits, Start, End, ECC_Visibility, Params))
    {
        for (const FHitResult& Hit : Hits)
        {
            if (AAftertoneInteractableActor* Target = Cast<AAftertoneInteractableActor>(Hit.GetActor()))
            {
                const FString Prompt = Target->GetDynamicPrompt(Story);
                if (Prompt.IsEmpty())
                {
                    // Skip inactive / hidden interactable FocusVolumes so they never invisibly block objects behind them!
                    continue;
                }
                if (Hit.Distance <= Target->InteractDistanceCm)
                {
                    FocusedActor = Target;
                    FocusedPrompt = Prompt;
                    return;
                }
                break;
            }
            // Hit solid non-interactable geometry (wall/tank/bulkhead) -> stop tracing behind solid walls
            if (Hit.bBlockingHit)
            {
                break;
            }
        }
    }

    if (bIsClinicLevel && (!Story || !Story->HasFlag(TEXT("boarded"))))
    {
        const FVector PodCenter(0.f, 0.f, 128.f);
        const FVector ToPod = PodCenter - Start;
        const float Dist = ToPod.Size();
        if (Dist < 310.f && FVector::DotProduct(Dir, ToPod / FMath::Max(1.f, Dist)) > 0.72f)
        {
            if (!bWakeTriggered) FocusedPrompt = TEXT("靠近呼唤，唤醒冷眠舱中的岑遥");
            else if (bInSeatedIdle && Story) FocusedPrompt = Story->HasFlag(TEXT("cen")) ? TEXT("与岑遥继续交谈") : TEXT("与苏醒的岑遥交谈");
        }
    }
}

void AAftertoneClinicCharacter::UpdateAcousticEarpiece(float DeltaSeconds)
{
    const bool bContact = Story && Story->GetEarpieceMode() == EAftertoneEarpieceMode::ContactMic;
    const float T = GetWorld()->GetTimeSeconds();
    float TargetSignal = 0.08f;
    float LeftPipeSig = 0.f;
    float RightPipeSig = 0.f;
    FString BestLabel;

    if (bContact)
    {
        const FVector EyePos = Eyes->GetComponentLocation();
        const FVector EyeFwd = Eyes->GetForwardVector();

        auto SampleSource = [&](const FVector& Pos, float Radius, float PulseVal, const TCHAR* Label) -> float
        {
            const float Dist = FVector::Dist(EyePos, Pos);
            const float Prox = FMath::Clamp(1.f - (Dist - 70.f) / Radius, 0.f, 1.f);
            const float Align = FMath::Clamp(FVector::DotProduct(EyeFwd, (Pos - EyePos).GetSafeNormal()), 0.f, 1.f);
            const float Sig = Prox * (0.45f + 0.55f * Align) * PulseVal;
            if (Sig > TargetSignal)
            {
                TargetSignal = Sig;
                BestLabel = Label;
            }
            return Sig;
        };

        if (bIsClinicLevel)
        {
            const float Heart = 0.55f + 0.45f * FMath::Pow(FMath::Max(0.f, FMath::Sin(T * 4.6f)), 6.f);
            SampleSource(FVector(0.f, 0.f, 108.f), 280.f, Heart, bInSeatedIdle ? TEXT("舱体脉冲 · 复温稳定") : TEXT("低温心跳 · 44 BPM"));
            SampleSource(FVector(-115.f, -435.f, 125.f), 290.f, 0.50f + 0.50f * FMath::Abs(FMath::Sin(T * 2.1f)), TEXT("门后管壁 · 泵房回压震动"));
            SampleSource(FVector(225.f, -205.f, 155.f), 230.f, 0.58f, TEXT("循环泵 · 太阳翼维持母线"));
        }
        else if (bIsAct1Level)
        {
            const float Knock = 0.40f + 0.60f * FMath::Pow(FMath::Max(0.f, FMath::Sin(T * 3.4f)), 8.f);
            SampleSource(FVector(-440.f, 0.f, 125.f), 320.f, Knock, TEXT("气闸舱壁 · 三短一长敲击回响"));
            const float Heart = 0.50f + 0.50f * FMath::Pow(FMath::Max(0.f, FMath::Sin(T * 4.6f)), 6.f);
            SampleSource(FVector(434.f, -155.f, 125.f), 340.f, Heart, TEXT("A 路绿线 · 诊疗室低温微弱心跳"));
            const float Hum = 0.55f + 0.35f * FMath::Abs(FMath::Sin(T * 6.2f));
            SampleSource(FVector(434.f, 195.f, 125.f), 340.f, Hum, TEXT("B 路琥珀线 · 升降井配重与漏电嗡鸣"));
            SampleSource(FVector(0.f, -345.f, 125.f), 280.f, 0.62f, TEXT("舷窗短波 · 潮汛号守听载波"));
        }
        else if (bIsMedicalLowerLevel)
        {
            const bool bNurseryDone = Story && Story->HasFlag(TEXT("nursery"));
            const bool bLiangOut = Story && Story->HasFlag(TEXT("rescuedLiang"));
            const bool bResonanceDone = Story && Story->HasFlag(TEXT("resonance"));

            if (!bNurseryDone && !bLiangOut)
            {
                const float Wrench = 0.50f + 0.50f * FMath::Pow(FMath::Max(0.f, FMath::Sin(T * 3.1f)), 6.f);
                LeftPipeSig = SampleSource(FVector(-295.f, -305.f, 135.f), 340.f, Wrench, TEXT("左管 · 井底咳嗽与扳手轻敲"));
            }
            const float Taps = 0.45f + 0.55f * FMath::Abs(FMath::Sin(T * 5.2f));
            RightPipeSig = SampleSource(FVector(-225.f, -305.f, 135.f), 340.f, Taps, TEXT("右管 · 六根手指雨点般轻敲"));

            if (Story && !Story->IsPumpValveFixed(0))
            {
                const FVector V0Loc = (PumpValveActors.IsValidIndex(0) && PumpValveActors[0].IsValid())
                    ? PumpValveActors[0]->GetActorLocation()
                    : FVector(-775.f, 312.f, 134.f);
                SampleSource(V0Loc, 420.f, 0.84f + 0.14f * FMath::Sin(T * 12.f), TEXT("北西手轮阀 V-01 · 高压蒸汽强烈泄漏！快拧紧！"));
            }
            if (Story && !Story->IsPumpValveFixed(2))
            {
                const FVector V2Loc = (PumpValveActors.IsValidIndex(2) && PumpValveActors[2].IsValid())
                    ? PumpValveActors[2]->GetActorLocation()
                    : FVector(-150.f, -312.f, 134.f);
                SampleSource(V2Loc, 420.f, 0.84f + 0.14f * FMath::Cos(T * 11.f), TEXT("南东手轮阀 V-03 · 高压蒸汽强烈泄漏！快拧紧！"));
            }
            if (Story && Story->IsInsideVentTunnel())
            {
                const float BelowTap = 0.55f + 0.45f * FMath::Pow(FMath::Max(0.f, FMath::Sin(T * 3.4f)), 6.f);
                SampleSource(FVector(-160.f, 0.f, 380.f), 360.f, BelowTap, TEXT("通风管格栅下方 · 梁秋在检修井轻敲管壁"));
            }
            if (Story && Story->GetPressureState().bBypassLeakOpen && !Story->HasFlag(TEXT("pressure")))
            {
                SampleSource(FVector(-600.f, 295.f, 145.f), 320.f, 0.78f, TEXT("均压台旁通 · 高压油路嘶嘶泄压"));
            }
            if (!bResonanceDone)
            {
                const float GateTap = 0.40f + 0.60f * FMath::Pow(FMath::Max(0.f, FMath::Sin(T * 3.8f)), 6.f);
                SampleSource(FVector(65.f, 0.f, 130.f), 320.f, GateTap, TEXT("苗圃隔门 · 门后三短一长轻敲回音"));
            }
        }
        else if (bIsRelayUpperLevel)
        {
            const bool bCircuitDone = Story && Story->HasFlag(TEXT("circuit"));
            if (!bCircuitDone)
            {
                const float Arc = 0.55f + 0.45f * FMath::Abs(FMath::Sin(T * 7.8f));
                SampleSource(FVector(-620.f, 305.f, 145.f), 340.f, Arc, TEXT("PWR/06 配电柜 · 0.2 MΩ 漏电跳闸嗡鸣"));
            }
            SampleSource(FVector(-480.f, -90.f, 110.f), 360.f, 0.48f + 0.32f * FMath::Sin(T * 2.2f), TEXT("深井配重链 · 封存货台牵引钢索"));
            SampleSource(FVector(120.f, -245.f, 120.f), 300.f, 0.56f, TEXT("事故母盘机 · 模拟磁头与底噪震动"));
            SampleSource(FVector(1040.f, 0.f, 125.f), 380.f, 0.66f + 0.24f * FMath::Sin(T * 4.4f), TEXT("外环阵列 · K07 远距载波锁相脉冲"));
        }
    }
    else
    {
        TargetSignal = 0.16f + 0.08f * FMath::Sin(T * 3.1f);
        BestLabel = TEXT("公开频段 · 静默守听");
    }

    AcousticMeterLevel = FMath::FInterpTo(AcousticMeterLevel, FMath::Clamp(TargetSignal, 0.04f, 1.f), DeltaSeconds, 8.f);
    ContactSignalLabel = BestLabel;

    if (bTitleScreenActive || bIntroFilmPlaying)
    {
        if (RadioAudio) RadioAudio->SetVolumeMultiplier(FMath::FInterpTo(RadioAudio->VolumeMultiplier, 0.f, DeltaSeconds, 8.f));
        if (BuoyLoopAudio) BuoyLoopAudio->SetVolumeMultiplier(FMath::FInterpTo(BuoyLoopAudio->VolumeMultiplier, 0.f, DeltaSeconds, 8.f));
        if (ContactHeartbeatAudio) ContactHeartbeatAudio->SetVolumeMultiplier(FMath::FInterpTo(ContactHeartbeatAudio->VolumeMultiplier, 0.f, DeltaSeconds, 8.f));
        if (AmbientVentAudio.IsValid())
        {
            AmbientVentAudio->SetVolumeMultiplier(FMath::FInterpTo(AmbientVentAudio->VolumeMultiplier, bIntroFilmPlaying ? 0.04f : 0.35f, DeltaSeconds, 5.f));
        }
        return;
    }

    if (RadioAudio && (!Story || !Story->IsEndingActive()))
    {
        RadioAudio->SetVolumeMultiplier(FMath::FInterpTo(RadioAudio->VolumeMultiplier, bContact ? 0.015f : 0.14f, DeltaSeconds, 6.f));
    }
    if (ContactHeartbeatAudio)
    {
        const float TargetHbVol = (bContact && !bIsMedicalLowerLevel) ? FMath::Clamp(TargetSignal * 0.92f, 0.08f, 0.92f) : 0.f;
        ContactHeartbeatAudio->SetVolumeMultiplier(FMath::FInterpTo(ContactHeartbeatAudio->VolumeMultiplier, TargetHbVol, DeltaSeconds, 6.f));
    }
    if (AmbientVentAudio.IsValid() && (!Story || !Story->IsEndingActive()))
    {
        AmbientVentAudio->SetVolumeMultiplier(FMath::FInterpTo(AmbientVentAudio->VolumeMultiplier, bContact ? 0.25f : 1.0f, DeltaSeconds, 5.f));
    }
    if (BuoyLoopAudio && bIsAct1Level)
    {
        const bool bMuted = Story && (Story->GetDuplexState().bMuted || Story->HasFlag(TEXT("duplex")));
        BuoyLoopAudio->SetVolumeMultiplier(FMath::FInterpTo(BuoyLoopAudio->VolumeMultiplier, bMuted ? 0.f : 0.32f, DeltaSeconds, 8.f));
    }
    if (HydHissAudio && bIsMedicalLowerLevel)
    {
        const bool bLeaking = Story && (!Story->AreAllPumpLeaksFixed() || (Story->GetPressureState().bBypassLeakOpen && !Story->HasFlag(TEXT("pressure")))) && !Story->IsEndingActive();
        HydHissAudio->SetVolumeMultiplier(FMath::FInterpTo(HydHissAudio->VolumeMultiplier, bLeaking ? 0.34f : 0.f, DeltaSeconds, 8.f));
    }
    if (PipeLeftAudio && bIsMedicalLowerLevel)
    {
        PipeLeftAudio->SetVolumeMultiplier(FMath::FInterpTo(PipeLeftAudio->VolumeMultiplier, bContact ? FMath::Clamp(LeftPipeSig * 1.15f, 0.f, 0.95f) : 0.f, DeltaSeconds, 7.f));
    }
    if (PipeRightAudio && bIsMedicalLowerLevel)
    {
        PipeRightAudio->SetVolumeMultiplier(FMath::FInterpTo(PipeRightAudio->VolumeMultiplier, bContact ? FMath::Clamp(RightPipeSig * 1.15f, 0.f, 0.95f) : 0.f, DeltaSeconds, 7.f));
    }
}

void AAftertoneClinicCharacter::UpdateAdaptiveBgm(float DeltaSeconds)
{
    if (!BgmAudio) return;

    // Select bespoke scene-matched BGM track & target level by room and narrative tension
    FString DesiredPath;
    float BaseVol = 0.24f;

    const bool bPlayingCinema = bIntroFilmPlaying || (Story && Story->IsEndingActive() && Story->GetEndingReport().bPlayingFilm);
    if (bPlayingCinema)
    {
        // Cinema films carry their own full orchestral score -> mute gameplay BGM completely
        BaseVol = 0.f;
        DesiredPath = ActiveBgmPath;
    }
    else if (bTitleScreenActive || (Story && Story->IsEndingActive() && !Story->GetEndingReport().bPlayingFilm))
    {
        DesiredPath = TEXT("/Game/Audio/BGM/bgm_epilogue_shore");
        BaseVol = 0.30f;
    }
    else if (Story)
    {
        const FName Room = Story->GetCurrentRoom();
        const bool bCrisis = Story->IsDepressurizeActive()
            || Story->IsInsideVentTunnel()
            || (Story->IsTapeEditOpen() && !Story->HasFlag(TEXT("signed")))
            || (bIsMedicalLowerLevel && Room == TEXT("pumps") && !Story->AreAllPumpLeaksFixed());
        if (bCrisis)
        {
            DesiredPath = TEXT("/Game/Audio/BGM/bgm_crisis_pulse");
            BaseVol = 0.24f;
        }
        else if (Room == TEXT("antenna") || Room == TEXT("cradle"))
        {
            DesiredPath = TEXT("/Game/Audio/BGM/bgm_panorama_orbit");
            BaseVol = 0.28f;
        }
        else if (bIsClinicLevel || Room == TEXT("quarters") || (Room == TEXT("garden") && Story->HasFlag(TEXT("resonance"))))
        {
            DesiredPath = TEXT("/Game/Audio/BGM/bgm_warm_memory");
            BaseVol = 0.27f;
        }
        else
        {
            DesiredPath = TEXT("/Game/Audio/BGM/bgm_orbital_drift");
            BaseVol = 0.22f;
        }
    }

    // Log adaptive BGM switches for Walkthrough MP4 mastering so videos share identical dynamic scoring!
    if (Story && Story->IsWalkthroughActive() && !DesiredPath.IsEmpty() && DesiredPath != LastLoggedWalkthroughBgm)
    {
        LastLoggedWalkthroughBgm = DesiredPath;
        Story->LogWalkthroughAudio(DesiredPath, BaseVol);
    }

    // Automatic respectful ducking under Contact Mic [Q] and character speech
    float TargetVol = BaseVol;
    if (Story && Story->GetEarpieceMode() == EAftertoneEarpieceMode::ContactMic)
    {
        TargetVol *= 0.22f;
    }
    const bool bVoiceSpeaking = (VoiceAudio && VoiceAudio->IsPlaying()) || HeroSpeechTimer > 0.f || bPlayingSpeechFace;
    if (bVoiceSpeaking)
    {
        TargetVol *= 0.36f;
    }

    // Smooth crossfade when switching BGM theme
    if (!DesiredPath.IsEmpty() && DesiredPath != ActiveBgmPath)
    {
        if (BgmAudio->IsPlaying() && CurrentBgmVol > 0.015f)
        {
            CurrentBgmVol = FMath::FInterpTo(CurrentBgmVol, 0.f, DeltaSeconds, 3.6f);
            BgmAudio->SetVolumeMultiplier(CurrentBgmVol);
            return;
        }
        if (USoundBase* NewBgm = LoadObject<USoundBase>(nullptr, *DesiredPath))
        {
            BgmAudio->Stop();
            BgmAudio->SetSound(NewBgm);
            BgmAudio->SetVolumeMultiplier(0.001f);
            BgmAudio->Play();
            ActiveBgmPath = DesiredPath;
            CurrentBgmVol = 0.001f;
        }
        return;
    }

    CurrentBgmVol = FMath::FInterpTo(CurrentBgmVol, TargetVol, DeltaSeconds, 2.2f);
    BgmAudio->SetVolumeMultiplier(CurrentBgmVol);
    if (CurrentBgmVol < 0.004f && TargetVol <= 0.f && BgmAudio->IsPlaying())
    {
        BgmAudio->Stop();
    }
}

void AAftertoneClinicCharacter::RefreshAllInteractables(bool bPlayUnlockSfx)
{
    for (TActorIterator<AAftertoneInteractableActor> It(GetWorld()); It; ++It)
    {
        It->RefreshVisualState(Story, bPlayUnlockSfx);
    }
}

void AAftertoneClinicCharacter::UpdateCursorMode()
{
    APlayerController* PC = Cast<APlayerController>(GetController());
    if (!PC) return;

    // Never lock or hide the user's macOS cursor during automated walkthrough recording!
    if (Story && Story->IsWalkthroughActive())
    {
        PC->bShowMouseCursor = true;
        FInputModeUIOnly Mode;
        Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
        PC->SetInputMode(Mode);
        return;
    }

    const bool bNeedPointer = IsSystemOverlayActive()
        || bJournalOpen
        || (Story && Story->IsAnyConsoleOpen())
        || (Story && Story->IsEndingActive())
        || (Story && Story->HasActiveDialogue() && Story->GetActiveDialogue().Choices.Num() > 0);
    if (bNeedPointer && !IsInspectingProp())
    {
        PC->bShowMouseCursor = true;
        FInputModeGameAndUI Mode;
        Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
        Mode.SetHideCursorDuringCapture(false);
        PC->SetInputMode(Mode);
    }
    else
    {
        PC->bShowMouseCursor = false;
        FInputModeGameOnly Mode;
        Mode.SetConsumeCaptureMouseDown(false);
        PC->SetInputMode(Mode);
        // Re-assert capture on the next tick so SButton::OnMouseButtonUp's ReleaseMouseCapture()
        // cannot immediately drop high-precision mouse look after clicking a Title/Pause/Choice button.
        if (UWorld* W = GetWorld())
        {
            W->GetTimerManager().SetTimerForNextTick(this, &AAftertoneClinicCharacter::ReassertGameViewportCapture);
        }
    }
}

void AAftertoneClinicCharacter::ReassertGameViewportCapture()
{
    if (Story && Story->IsWalkthroughActive()) return;
    APlayerController* PC = Cast<APlayerController>(GetController());
    if (!PC) return;

    const bool bNeedPointer = IsSystemOverlayActive()
        || bJournalOpen
        || (Story && Story->IsAnyConsoleOpen())
        || (Story && Story->IsEndingActive())
        || (Story && Story->HasActiveDialogue() && Story->GetActiveDialogue().Choices.Num() > 0);
    if (bNeedPointer && !IsInspectingProp()) return;

    PC->bShowMouseCursor = false;
    FInputModeGameOnly Mode;
    Mode.SetConsumeCaptureMouseDown(false);
    PC->SetInputMode(Mode);

    if (FSlateApplication::IsInitialized() && FSlateApplication::Get().IsActive())
    {
        FSlateApplication::Get().SetAllUserFocusToGameViewport(EFocusCause::SetDirectly);
    }
}

void AAftertoneClinicCharacter::OnStoryStateChanged()
{
    if (IsInspectingProp() && Story && Story->IsAnyConsoleOpen())
    {
        ClosePropInspect();
    }
    if (Story)
    {
        if (bLastRouteWasEmpty && !Story->GetRoute().IsNone())
        {
            bLastRouteWasEmpty = false;
            PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_fuse_weld"), 0.92f);
        }
        if (bLastDuplexWasFalse && Story->HasFlag(TEXT("duplex")))
        {
            bLastDuplexWasFalse = false;
            PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_duplex_lock"), 0.85f);
        }
    }
    RefreshM3CastVisibility();
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
    RefreshAllInteractables(true);
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::OnStoryToast(const FString& Msg)
{
    if (HudWidget.IsValid()) HudWidget->PushToast(Msg);
}

void AAftertoneClinicCharacter::PlayOneShotSfx(const TCHAR* AssetPath, float Volume)
{
    if (Story && Story->IsWalkthroughActive() && AssetPath)
    {
        Story->LogWalkthroughAudio(AssetPath, Volume);
    }
    if (USoundBase* Sfx = LoadObject<USoundBase>(nullptr, AssetPath))
    {
        // Route any /Voices/ cue through the single monophonic VoiceAudio channel so voices NEVER overlap!
        if (AssetPath && FCString::Stristr(AssetPath, TEXT("/Voices/")) != nullptr && VoiceAudio)
        {
            if (VoiceAudio->IsPlaying()) VoiceAudio->Stop();
            VoiceAudio->SetSound(Sfx);
            VoiceAudio->SetVolumeMultiplier(Volume);
            VoiceAudio->Play();
            return;
        }
        UGameplayStatics::PlaySound2D(this, Sfx, Volume);
    }
}

void AAftertoneClinicCharacter::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    // Smooth Arrow-Key camera/prop look fallback (great convenience for MacBook trackpad users alongside full mouse/trackpad look)
    if (!(Story && Story->IsWalkthroughActive()) && !IsSystemOverlayActive())
    {
        if (APlayerController* PC = Cast<APlayerController>(GetController()))
        {
            const float KeyYaw = (PC->IsInputKeyDown(EKeys::Right) ? 1.f : 0.f) - (PC->IsInputKeyDown(EKeys::Left) ? 1.f : 0.f);
            const float KeyPitch = (PC->IsInputKeyDown(EKeys::Down) ? 1.f : 0.f) - (PC->IsInputKeyDown(EKeys::Up) ? 1.f : 0.f);
            if (FMath::Abs(KeyYaw) > KINDA_SMALL_NUMBER || FMath::Abs(KeyPitch) > KINDA_SMALL_NUMBER)
            {
                if (IsInspectingProp())
                {
                    InspectTargetRot.Yaw += KeyYaw * 120.f * DeltaSeconds;
                    InspectTargetRot.Pitch = FMath::Clamp(InspectTargetRot.Pitch - KeyPitch * 90.f * DeltaSeconds, -68.f, 68.f);
                }
                else
                {
                    const bool bModal = bJournalOpen || (Story && (Story->IsAnyConsoleOpen() || Story->IsEndingActive()));
                    if (!bModal)
                    {
                        AddControllerYawInput(KeyYaw * 38.f * DeltaSeconds);
                        AddControllerPitchInput(KeyPitch * 26.f * DeltaSeconds);
                    }
                }
            }
        }
    }

    // P0 Organic first-person camera feel: smooth crouch eye height, subtle breathing & footstep headbob,
    // gentle console lean-in FOV, and photographic shallow-DOF bokeh during 3D prop inspection!
    const bool bInVent = (Story && Story->IsInsideVentTunnel());
    const float TargetBaseEyeZ = bInVent ? 32.f : (bIsCrouched ? 46.f : 72.f);
    CurrentEyeHeight = FMath::FInterpTo(CurrentEyeHeight, TargetBaseEyeZ, DeltaSeconds, 9.5f);

    const bool bConsoleOpen = Story && Story->IsAnyConsoleOpen();
    const bool bWindowConsole = Story && (Story->IsOrbitDockOpen() || Story->IsMorseLampOpen());
    const bool bFreeWalk = !IsSystemOverlayActive() && !IsInspectingProp() && !bJournalOpen
        && !bConsoleOpen && !(Story && (Story->IsEndingActive() || Story->IsWalkthroughActive() || Story->HasActiveDialogue()));

    BreathPhase += DeltaSeconds;
    const float Speed2D = GetVelocity().Size2D();
    if (bFreeWalk && Speed2D > 10.f)
    {
        CameraBobPhase += DeltaSeconds * FMath::Clamp(Speed2D / 24.f, 4.2f, 8.2f);
    }
    const float WalkBlend = bFreeWalk ? FMath::Clamp(Speed2D / 145.f, 0.f, 1.f) : 0.f;
    const float BreathZ = bFreeWalk ? (0.30f * FMath::Sin(BreathPhase * 1.65f)) : 0.f;
    const float BobZ = WalkBlend * 1.35f * FMath::Sin(CameraBobPhase * 2.0f);
    const float BobY = WalkBlend * 0.60f * FMath::Cos(CameraBobPhase);
    if (Eyes)
    {
        Eyes->SetRelativeLocation(FVector(0.f, BobY, CurrentEyeHeight + BreathZ + BobZ));

        const float TargetFov = IsInspectingProp() ? 50.f
            : (bZoomInspect ? 31.f : ((bConsoleOpen && !bWindowConsole) ? 61.f : 67.f));
        Eyes->SetFieldOfView(FMath::FInterpTo(Eyes->FieldOfView, TargetFov, DeltaSeconds, 8.5f));

        const float TargetDof = IsInspectingProp() ? 1.0f : 0.0f;
        InspectDofAlpha = FMath::FInterpTo(InspectDofAlpha, TargetDof, DeltaSeconds, 8.0f);
        Eyes->PostProcessBlendWeight = InspectDofAlpha;
        const float PropFocusCm = InspectPivot ? FMath::Max(16.f, InspectPivot->GetRelativeLocation().X) : 32.f;
        Eyes->PostProcessSettings.bOverride_DepthOfFieldFocalDistance = true;
        Eyes->PostProcessSettings.DepthOfFieldFocalDistance = PropFocusCm;
        Eyes->PostProcessSettings.bOverride_DepthOfFieldFstop = true;
        Eyes->PostProcessSettings.DepthOfFieldFstop = FMath::Lerp(16.f, 3.2f, InspectDofAlpha);
        Eyes->PostProcessSettings.bOverride_DepthOfFieldSensorWidth = true;
        Eyes->PostProcessSettings.DepthOfFieldSensorWidth = 36.f;
        Eyes->PostProcessSettings.bOverride_VignetteIntensity = true;
        Eyes->PostProcessSettings.VignetteIntensity = FMath::Lerp(0.30f, 0.50f, InspectDofAlpha);
    }

    if (bIsClinicLevel && bWakeTriggered && ActiveCenYaoPlayer)
    {
        const double CurSec = ActiveCenYaoPlayer->GetCurrentTime().AsSeconds();
        const double EndSec = static_cast<double>(ActiveRangeEndFrame) / 24.0;
        if (CurSec >= EndSec - 0.02)
        {
            if (!bInSeatedIdle)
            {
                EnterCenYaoSeatedIdle();
            }
            else if (bPlayingSpeechFace || bMasterLoopingIdle)
            {
                JumpMasterToRange(504, 624, true, false);
            }
        }
    }

    if (IsInspectingProp() && InspectPivot)
    {
        const FRotator CurRot = InspectPivot->GetRelativeRotation();
        InspectPivot->SetRelativeRotation(FMath::RInterpTo(CurRot, InspectTargetRot, DeltaSeconds, 11.f));

        if ((ActiveInspectProp == EAftertoneInspectProp::MedicalChart || ActiveInspectProp == EAftertoneInspectProp::CargoManifest) && InspectSubMesh)
        {
            const float TargetRollDeg = (ChartSheetLiftAlpha > 0.5f) ? -112.f : 0.f;
            FRotator SheetRot = InspectSubMesh->GetRelativeRotation();
            SheetRot.Roll = FMath::FInterpTo(SheetRot.Roll, TargetRollDeg, DeltaSeconds, 8.f);
            InspectSubMesh->SetRelativeRotation(SheetRot);
        }
    }

    UpdateRoomTracking();
    if (DoorThresholdCooldown > 0.f)
    {
        DoorThresholdCooldown = FMath::Max(0.f, DoorThresholdCooldown - DeltaSeconds);
    }
    if (DoorThresholdCooldown <= 0.f && Story && !Story->IsWalkthroughActive()
        && !IsSystemOverlayActive() && !Story->IsAnyConsoleOpen() && !Story->IsEndingActive())
    {
        const FVector P = GetActorLocation();
        if (bIsAct1Level)
        {
            if (Story->GetRoute() == TEXT("medical") && P.X > 380.f && FMath::Abs(P.Y - (-155.f)) < 55.f)
            {
                DoorThresholdCooldown = 5.f;
                Story->DismissDialogue();
                Story->TriggerInteract(TEXT("door_clinic"));
                return;
            }
            if (Story->GetRoute() == TEXT("relay") && P.X > 380.f && FMath::Abs(P.Y - 195.f) < 55.f)
            {
                DoorThresholdCooldown = 5.f;
                Story->DismissDialogue();
                Story->TriggerInteract(TEXT("door_lift"));
                return;
            }
        }
        else if (bIsClinicLevel && Story->HasFlag(TEXT("cen")))
        {
            if (P.Y < -380.f && FMath::Abs(P.X - (-115.f)) < 55.f)
            {
                DoorThresholdCooldown = 5.f;
                Story->DismissDialogue();
                Story->TriggerInteract(TEXT("door_pumps"));
                return;
            }
        }
    }
    UpdateChaoXunHover(DeltaSeconds);
    UpdateM3LivingCast(DeltaSeconds);
    UpdateM4RelayMachinery(DeltaSeconds);
    UpdateV20WorldEffects(DeltaSeconds);

    // Dynamic A2 Depressurization Atmosphere (red-amber pulsing emergency light & dense fog in Pumps!)
    if (bIsMedicalLowerLevel && Story && Story->HasFlag(TEXT("nursery")))
    {
        const float T = GetWorld()->GetTimeSeconds();
        const float Pulse = 0.62f + 0.38f * FMath::Sin(T * 3.8f);
        if (PumpsOverheadLight.IsValid())
        {
            PumpsOverheadLight->SetUseTemperature(false);
            PumpsOverheadLight->SetLightColor(FLinearColor(1.0f, 0.22f, 0.12f, 1.0f));
            PumpsOverheadLight->SetIntensity(1750.f * Pulse);
        }
        if (MedicalFogComp.IsValid())
        {
            MedicalFogComp->SetFogDensity(0.0092f);
            MedicalFogComp->SetFogInscatteringColor(FLinearColor(0.24f, 0.08f, 0.06f, 1.0f));
        }
    }

    // Tick B2 CX-NAV orbital drift live at 60fps when open
    if (Story && Story->IsOrbitDockOpen())
    {
        Story->TickOrbitDock(DeltaSeconds);
    }

    UpdateFocusRaycast();
    UpdateAcousticEarpiece(DeltaSeconds);
    UpdateAdaptiveBgm(DeltaSeconds);
    if (Story && Story->IsWalkthroughActive())
    {
        TickWalkthrough(DeltaSeconds);
    }
}
