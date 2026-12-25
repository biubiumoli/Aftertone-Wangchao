#include "AftertoneClinic.h"
#include "AftertoneLoc.h"
#include "AftertoneInteractable.h"
#include "AftertonePlatformSubsystem.h"
#include "AftertoneStorySubsystem.h"
#include "SAftertoneHUD.h"
#include "Widgets/SWindow.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "CollisionQueryParams.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InputComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/RectLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/WidgetComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/HitResult.h"
#include "Engine/PointLight.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "UnrealClient.h"
#include "Framework/Application/IInputProcessor.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformProcess.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Kismet/KismetSystemLibrary.h"
#include "LevelSequence.h"
#include "LevelSequenceActor.h"
#include "LevelSequencePlayer.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"
#include "MediaPlayer.h"
#include "MediaSoundComponent.h"
#include "MediaTexture.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "MovieSceneSequencePlaybackSettings.h"
#include "MovieSceneSequencePlayer.h"
#include "NiagaraComponent.h"
#include "ShaderPipelineCache.h"
#include "Sound/AmbientSound.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundWave.h"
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
    Eyes->bUsePawnControlRotation = false;
    Eyes->SetFieldOfView(67.f);
    // UE 5.8 Native First-Person Rendering: 58-deg portrait viewmodel lens (zero 67-deg wide-angle hand distortion!)
    // + 0.42 depth-range scale (keeps true 1.0x world-scale arms 100% inside 27cm capsule with zero wall clipping!).
    Eyes->bEnableFirstPersonFieldOfView = true;
    Eyes->FirstPersonFieldOfView = 58.0f;
    Eyes->bEnableFirstPersonScale = true;
    Eyes->FirstPersonScale = 0.42f;
    bUseControllerRotationYaw = true;

    // v2.3.0 Native UE 5.8 First-Person Bare MetaHuman Hands (with live ABP_Body_PostProcess RBF deformer),
    // Tailored Woven Work-Jacket Sleeves (LeaderPose sync) & Tactical Worklight
    FPArmsRoot = CreateDefaultSubobject<USceneComponent>(TEXT("FPArmsRoot"));
    FPArmsRoot->SetupAttachment(Eyes);
    FPArmsRoot->SetRelativeLocation(FVector::ZeroVector);

    FPArmsHands = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("FPArmsHands"));
    FPArmsHands->SetupAttachment(FPArmsRoot);
    FPArmsHands->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    FPArmsHands->SetCastShadow(false);
    FPArmsHands->bAffectDistanceFieldLighting = false;
    FPArmsHands->bAffectDynamicIndirectLighting = false;
    FPArmsHands->LightingChannels.bChannel0 = false;
    FPArmsHands->LightingChannels.bChannel1 = true;
    FPArmsHands->FirstPersonPrimitiveType = EFirstPersonPrimitiveType::FirstPerson;
    FPArmsHands->SetOnlyOwnerSee(true);
    FPArmsHands->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    FPArmsHands->bReceivesDecals = false;

    FPArmsSleeves = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("FPArmsSleeves"));
    FPArmsSleeves->SetupAttachment(FPArmsHands);
    FPArmsSleeves->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    FPArmsSleeves->SetCastShadow(false);
    FPArmsSleeves->bAffectDistanceFieldLighting = false;
    FPArmsSleeves->bAffectDynamicIndirectLighting = false;
    FPArmsSleeves->LightingChannels.bChannel0 = false;
    FPArmsSleeves->LightingChannels.bChannel1 = true;
    FPArmsSleeves->FirstPersonPrimitiveType = EFirstPersonPrimitiveType::FirstPerson;
    FPArmsSleeves->SetOnlyOwnerSee(true);
    FPArmsSleeves->bReceivesDecals = false;

    FPFlashlightMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FPFlashlightMesh"));
    FPFlashlightMesh->SetupAttachment(FPArmsHands);
    FPFlashlightMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    FPFlashlightMesh->SetCastShadow(false);
    FPFlashlightMesh->bAffectDistanceFieldLighting = false;
    FPFlashlightMesh->bAffectDynamicIndirectLighting = false;
    FPFlashlightMesh->LightingChannels.bChannel0 = false;
    FPFlashlightMesh->LightingChannels.bChannel1 = true;
    FPFlashlightMesh->FirstPersonPrimitiveType = EFirstPersonPrimitiveType::FirstPerson;
    FPFlashlightMesh->SetOnlyOwnerSee(true);
    FPFlashlightMesh->SetVisibility(false);
    FPFlashlightMesh->bReceivesDecals = false;

    // Channel-1-only gentle non-inverse-square sculpted key fill: pairs with real-time Lumen room GI
    // (which illuminates Channel 1 automatically with authentic room color/alarm tint) while preventing
    // nearby high-intensity industrial lamps or the Channel-0 TacticalFlashlight from blowing out fair skin!
    FPRimFillLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FPRimFillLight"));
    FPRimFillLight->SetupAttachment(Eyes);
    FPRimFillLight->SetRelativeLocation(FVector(12.f, 22.f, 28.f));
    FPRimFillLight->SetLightColor(FLinearColor(1.0f, 0.95f, 0.90f));
    FPRimFillLight->bUseInverseSquaredFalloff = false;
    FPRimFillLight->LightFalloffExponent = 1.0f;
    FPRimFillLight->SetIntensityUnits(ELightUnits::Unitless);
    FPRimFillLight->SetIntensity(0.24f);
    FPRimFillLight->SetSourceRadius(42.f);
    FPRimFillLight->SetAttenuationRadius(150.f);
    FPRimFillLight->SetCastShadows(false);
    FPRimFillLight->LightingChannels.bChannel0 = false;
    FPRimFillLight->LightingChannels.bChannel1 = true;

    TacticalFlashlight = CreateDefaultSubobject<USpotLightComponent>(TEXT("TacticalFlashlight"));
    TacticalFlashlight->SetupAttachment(Eyes);
    // Keep spotlight safely inside the 34cm collision capsule (never clips walls) and strictly on Channel 0
    // while FP hands/sleeves live on Channel 1 (lit by real-time Lumen GI + FPRimFillLight) -> ZERO self-blowout!
    TacticalFlashlight->SetRelativeLocation(FVector(16.f, -8.5f, -5.0f));
    TacticalFlashlight->SetLightColor(FLinearColor(1.0f, 0.93f, 0.82f));
    TacticalFlashlight->SetIntensityUnits(ELightUnits::Lumens);
    TacticalFlashlight->SetIntensity(0.f);
    TacticalFlashlight->SetInnerConeAngle(14.0f);
    TacticalFlashlight->SetOuterConeAngle(36.0f);
    TacticalFlashlight->SetAttenuationRadius(1500.f);
    TacticalFlashlight->SetVolumetricScatteringIntensity(1.85f);
    TacticalFlashlight->SetSpecularScale(0.45f);
    TacticalFlashlight->LightingChannels.bChannel0 = true;
    TacticalFlashlight->LightingChannels.bChannel1 = false;
    TacticalFlashlight->SetCastShadows(true);
    TacticalFlashlight->ContactShadowLength = 0.06f;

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

    CinemaBgmAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("CinemaBgmAudio"));
    CinemaBgmAudio->SetupAttachment(Eyes);
    CinemaBgmAudio->bAutoActivate = false;
    CinemaBgmAudio->bIsUISound = true;

    CinemaSfxAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("CinemaSfxAudio"));
    CinemaSfxAudio->SetupAttachment(Eyes);
    CinemaSfxAudio->bAutoActivate = false;
    CinemaSfxAudio->bIsUISound = true;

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

    // Isolate QA scenario runs onto a dedicated PID-scoped temp prefs file so automated QA NEVER dirties player preferences!
    {
        FString QaScenCheck;
        if (FParse::Value(FCommandLine::Get(), TEXT("QAScenario="), QaScenCheck) && !QaScenCheck.IsEmpty()
            && !FAftertoneUserSettingsStore::HasPrefsPathOverride())
        {
            const FString QaTempPrefs = FPaths::ConvertRelativePathToFull(
                FPaths::ProjectSavedDir() / FString::Printf(TEXT("Config/AftertoneQAPrefs_Temp_%u.json"), FPlatformProcess::GetCurrentProcessId()));
            IFileManager::Get().Delete(*QaTempPrefs, false, true, true);
            FAftertoneUserSettingsStore::SetPrefsPathOverride(QaTempPrefs);
        }
    }

    // Load persisted v3.2 user preferences (strictly decoupled from Save v5 aftertone_save.json!)
    FAftertoneUserSettingsStore::Load(UserPrefs);
    SyncDisplayPrefsFromActiveViewport();
    if (Eyes)
    {
        Eyes->SetFieldOfView(UserPrefs.WorldFovDeg);
        // Preserve native FP viewmodel FOV invariant (58.0 deg) so hands/sleeves never distort with world FOV slider!
        Eyes->bEnableFirstPersonFieldOfView = true;
        Eyes->FirstPersonFieldOfView = 58.0f;
    }

    // Restore persisted 4-tier graphics quality preset once per process startup via the unified preset path!
    static bool bAppliedStartupGraphicsPreset = false;
    if (!bAppliedStartupGraphicsPreset)
    {
        bAppliedStartupGraphicsPreset = true;
        ApplyGraphicsQualityPresetInternal(UserPrefs.GraphicsPreset, false);
    }
    ApplyAudioVolumesNow();

    const FString MapName = GetWorld() ? GetWorld()->GetMapName() : FString();
    bIsClinicLevel = MapName.Contains(TEXT("Clinic"), ESearchCase::IgnoreCase);
    bIsAct1Level = MapName.Contains(TEXT("Act1"), ESearchCase::IgnoreCase);
    bIsMedicalLowerLevel = MapName.Contains(TEXT("Medical"), ESearchCase::IgnoreCase);
    bIsRelayUpperLevel = MapName.Contains(TEXT("Relay"), ESearchCase::IgnoreCase);

    if (FSlateApplication::IsInitialized())
    {
        class FAftertoneInputDevicePreProcessor : public IInputProcessor
        {
        public:
            explicit FAftertoneInputDevicePreProcessor(AAftertoneClinicCharacter* InOwner) : OwnerPtr(InOwner) {}
            virtual void Tick(const float, FSlateApplication&, TSharedRef<ICursor>) override {}
            virtual bool HandleKeyDownEvent(FSlateApplication&, const FKeyEvent& InKeyEvent) override
            {
                if (AAftertoneClinicCharacter* C = OwnerPtr.Get())
                {
                    if (InKeyEvent.GetKey().IsValid())
                    {
                        if (InKeyEvent.GetKey().IsGamepadKey())
                        {
                            C->SetActiveInputDevice(EAftertoneInputDevice::Gamepad);
                        }
                        else if (!C->IsSuppressingMouseDeviceSwitch())
                        {
                            C->SetActiveInputDevice(EAftertoneInputDevice::KeyboardMouse);
                        }
                    }
                }
                return false;
            }
            virtual bool HandleMouseMoveEvent(FSlateApplication&, const FPointerEvent& MouseEvent) override
            {
                if (AAftertoneClinicCharacter* C = OwnerPtr.Get())
                {
                    if (!C->IsSuppressingMouseDeviceSwitch() && C->IsGamepadActive())
                    {
                        const FVector2D CurPos = MouseEvent.GetScreenSpacePosition();
                        const FVector2D Delta = MouseEvent.GetCursorDelta();
                        // Distinguish genuine physical mouse move from OS SetCursorPos warp echo
                        if (Delta.SizeSquared() >= 9.0f && FVector2D::Distance(CurPos, C->GetLastVirtualCursorScreenPos()) > 4.0f)
                        {
                            C->SetActiveInputDevice(EAftertoneInputDevice::KeyboardMouse);
                        }
                    }
                }
                return false;
            }
            virtual bool HandleMouseButtonDownEvent(FSlateApplication&, const FPointerEvent&) override
            {
                if (AAftertoneClinicCharacter* C = OwnerPtr.Get())
                {
                    if (!C->IsSuppressingMouseDeviceSwitch())
                    {
                        C->SetActiveInputDevice(EAftertoneInputDevice::KeyboardMouse);
                    }
                }
                return false;
            }
        private:
            TWeakObjectPtr<AAftertoneClinicCharacter> OwnerPtr;
        };
        SlateInputDeviceMonitor = MakeShared<FAftertoneInputDevicePreProcessor>(this);
        FSlateApplication::Get().RegisterInputPreProcessor(SlateInputDeviceMonitor);
    }

    if (UGameInstance* GI = GetGameInstance())
    {
        PlatformSub = GI->GetSubsystem<UAftertonePlatformSubsystem>();
        if (PlatformSub)
        {
            PlatformSub->OnAchievementUnlocked.AddUObject(this, &AAftertoneClinicCharacter::OnPlatformAchievementUnlocked);
        }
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
            Story->OnMajorDecision.AddUObject(this, &AAftertoneClinicCharacter::HandleMajorDecision);
            Story->OnAcousticEcho.AddUObject(this, &AAftertoneClinicCharacter::OnAcousticEchoTriggered);
            Story->OnNurseryKnockBeat.AddUObject(this, &AAftertoneClinicCharacter::OnNurseryKnockBeat);
            Story->OnChildRollCallMatched.AddUObject(this, &AAftertoneClinicCharacter::OnChildRollCallMatched);
            Story->OnCircuitOverloadTrip.AddUObject(this, &AAftertoneClinicCharacter::OnCircuitOverloadTrip);
            Story->OnCircuitProbeLug.AddUObject(this, &AAftertoneClinicCharacter::OnCircuitProbeLug);
            bLastRouteWasEmpty = Story->GetRoute().IsNone();
            bLastDuplexWasFalse = !Story->HasFlag(TEXT("duplex"));
        }
    }

    // Create runtime Cinema Media Player + Texture (Win64 WmfMedia -> ElectraPlayer fallback; Mac AvfMedia)
    // Intentionally do NOT bind EndingMediaSound as an audio sink: all cinema audio plays via VoiceAudio WAVs,
    // and leaving native audio unbound + deselected prevents double-audio & decoder stall across WMF/Electra/AVF.
    EndingMediaPlayer = NewObject<UMediaPlayer>(this);
    if (EndingMediaPlayer)
    {
        // Task 0: Control playback start explicitly in HandleCinemaMediaOpened() so pause-during-open never starts video!
        EndingMediaPlayer->PlayOnOpen = false;
        EndingMediaPlayer->SetLooping(false);
        EndingMediaPlayer->OnMediaOpened.AddDynamic(this, &AAftertoneClinicCharacter::HandleCinemaMediaOpened);
        EndingMediaPlayer->OnMediaOpenFailed.AddDynamic(this, &AAftertoneClinicCharacter::HandleCinemaMediaOpenFailed);
        EndingMediaPlayer->OnEndReached.AddDynamic(this, &AAftertoneClinicCharacter::HandleCinemaMediaEndReached);
        EndingMediaTexture = NewObject<UMediaTexture>(this);
        EndingMediaTexture->AutoClear = true;
        EndingMediaTexture->SetMediaPlayer(EndingMediaPlayer);
        EndingMediaTexture->UpdateResource();
        if (EndingMediaSound)
        {
            EndingMediaSound->Deactivate();
            EndingMediaSound->SetMediaPlayer(nullptr);
            EndingMediaSound->SetVolumeMultiplier(0.f);
        }
    }

    // Bind Windows/macOS Alt+Tab focus change listener (unbound cleanly in EndPlay!)
    if (FSlateApplication::IsInitialized())
    {
        bAppWindowActive = FSlateApplication::Get().IsActive();
        AppActivationDelegateHandle = FSlateApplication::Get().OnApplicationActivationStateChanged().AddUObject(
            this, &AAftertoneClinicCharacter::HandleApplicationActivationChanged);
    }

    // Locate ambient vent, hovering Chao Xun freighter, M3 signal lights, M3 living cast, interactables, and V2.0 props
    M3CastEntries.Empty();
    M3CastTagToIndex.Empty();
    LevelInteractables.Empty();
    PumpValveActors.SetNum(4);
    PumpValveSpinRemaining.Init(0.f, 4);
    SteamValveActors[0].Reset(); SteamValveActors[1].Reset();
    SteamValveNiagara[0].Reset(); SteamValveNiagara[1].Reset();
    SteamValveCompCount[0] = -1; SteamValveCompCount[1] = -1;
    ValveAlertLights[0].Reset(); ValveAlertLights[1].Reset();
    VentJetActors[0].Reset(); VentJetActors[1].Reset();
    VentJetNiagara[0].Reset(); VentJetNiagara[1].Reset();
    VentJetCompCount[0] = -1; VentJetCompCount[1] = -1;
    NextNiagaraRecheckTime = 0.f;
    AppliedCursorMode = -1;
    VentLightComps.Empty();
    ChaoXunDockNavLight.Reset();
    ChaoXunGalleryRimActor.Reset();
    ChaoXunOrbitalKeyActor.Reset();
    ChaoXunEarthFillActor.Reset();
    DockAimTarget = NAME_None;

    auto ResolveCastFaceMesh = [](AActor* CastActor) -> USkeletalMeshComponent*
    {
        if (!CastActor) return nullptr;
        TArray<USkeletalMeshComponent*> SkComps;
        CastActor->GetComponents<USkeletalMeshComponent>(SkComps);
        for (USkeletalMeshComponent* C : SkComps)
        {
            if (C && C->GetName().Contains(TEXT("Face"), ESearchCase::IgnoreCase))
            {
                return C;
            }
        }
        return SkComps.Num() > 0 ? SkComps[0] : nullptr;
    };

    for (TActorIterator<AActor> It(GetWorld()); It; ++It)
    {
        AActor* A = *It;
        if (!A) continue;
        if (AAftertoneInteractableActor* IA = Cast<AAftertoneInteractableActor>(A))
        {
            LevelInteractables.Add(IA);
        }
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
        if (A->Tags.Contains(FName(TEXT("ChaoXunGalleryRim")))
            || A->GetName().Contains(TEXT("ChaoXunGalleryRim"), ESearchCase::IgnoreCase))
        {
            ChaoXunGalleryRimActor = A;
        }
        if (A->Tags.Contains(FName(TEXT("ChaoXunOrbitalKey")))
            || A->GetName().Contains(TEXT("ChaoXunOrbitalKey"), ESearchCase::IgnoreCase))
        {
            ChaoXunOrbitalKeyActor = A;
        }
        if (A->Tags.Contains(FName(TEXT("ChaoXunEarthFill")))
            || A->GetName().Contains(TEXT("ChaoXunEarthFill"), ESearchCase::IgnoreCase))
        {
            ChaoXunEarthFillActor = A;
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
        if (A->Tags.Contains(FName(TEXT("SteamValve_0"))))
        {
            SteamValveActors[0] = A;
            SteamValveNiagara[0] = A->FindComponentByClass<UNiagaraComponent>();
            SteamValveCompCount[0] = A->GetComponents().Num();
        }
        if (A->Tags.Contains(FName(TEXT("SteamValve_2"))))
        {
            SteamValveActors[1] = A;
            SteamValveNiagara[1] = A->FindComponentByClass<UNiagaraComponent>();
            SteamValveCompCount[1] = A->GetComponents().Num();
        }
        if (A->Tags.Contains(FName(TEXT("ValveAlertLight_0")))) ValveAlertLights[0] = A->FindComponentByClass<UPointLightComponent>();
        if (A->Tags.Contains(FName(TEXT("ValveAlertLight_2")))) ValveAlertLights[1] = A->FindComponentByClass<UPointLightComponent>();
        if (A->Tags.Contains(FName(TEXT("VentJet_0"))))
        {
            VentJetActors[0] = A;
            VentJetNiagara[0] = A->FindComponentByClass<UNiagaraComponent>();
            VentJetCompCount[0] = A->GetComponents().Num();
        }
        if (A->Tags.Contains(FName(TEXT("VentJet_1"))))
        {
            VentJetActors[1] = A;
            VentJetNiagara[1] = A->FindComponentByClass<UNiagaraComponent>();
            VentJetCompCount[1] = A->GetComponents().Num();
        }
        if (bIsMedicalLowerLevel && (A->Tags.Contains(FName(TEXT("PumpsOverhead"))) || A->GetName().Contains(TEXT("PumpsOverhead"), ESearchCase::IgnoreCase)))
        {
            PumpsOverheadLight = A->FindComponentByClass<URectLightComponent>();
        }
        else if (bIsMedicalLowerLevel && !PumpsOverheadLight.IsValid())
        {
            if (URectLightComponent* FallbackRect = A->FindComponentByClass<URectLightComponent>())
            {
                const FVector RL = A->GetActorLocation();
                if (RL.X < -100.f && RL.Z > 200.f)
                {
                    PumpsOverheadLight = FallbackRect;
                }
            }
        }
        if (PumpsOverheadLight.IsValid() && !bSavedPumpsLightInit)
        {
            bSavedPumpsLightInit = true;
            PumpsLightInitColor = PumpsOverheadLight->GetLightColor();
            bPumpsLightInitUseTemp = PumpsOverheadLight->bUseTemperature;
            PumpsLightInitTemp = PumpsOverheadLight->Temperature;
            PumpsLightInitIntensity = PumpsOverheadLight->Intensity;
        }
        if (bIsMedicalLowerLevel && A->FindComponentByClass<UExponentialHeightFogComponent>() && !MedicalFogComp.IsValid())
        {
            MedicalFogComp = A->FindComponentByClass<UExponentialHeightFogComponent>();
            if (MedicalFogComp.IsValid() && !bSavedMedFogInit)
            {
                bSavedMedFogInit = true;
                MedFogInitDensity = MedicalFogComp->FogDensity;
                MedFogInitColor = MedicalFogComp->FogInscatteringLuminance;
            }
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
        if (bIsRelayUpperLevel && (A->Tags.Contains(FName(TEXT("LiftOverhead"))) || A->GetName().Contains(TEXT("LiftOverhead"), ESearchCase::IgnoreCase)))
        {
            LiftOverheadLight = A->FindComponentByClass<URectLightComponent>();
        }
        else if (bIsRelayUpperLevel && !LiftOverheadLight.IsValid())
        {
            if (URectLightComponent* FallbackLiftRect = A->FindComponentByClass<URectLightComponent>())
            {
                const FVector RL = A->GetActorLocation();
                if (RL.X < -100.f && RL.Z > 220.f)
                {
                    LiftOverheadLight = FallbackLiftRect;
                }
            }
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
            const FString TagStr = Tag.ToString();
            if (TagStr.StartsWith(TEXT("Cast_")))
            {
                FM3CastEntry Entry;
                Entry.Tag = Tag;
                Entry.Actor = A;
                Entry.FaceMesh = ResolveCastFaceMesh(A);
                Entry.BaseYaw = A->GetActorRotation().Yaw;
                Entry.bIsLiang = TagStr.Contains(TEXT("LiangQiu"));
                Entry.bIsXiaoSui = TagStr.Contains(TEXT("XiaoSui"));
                Entry.bIsPodCast = TagStr.Contains(TEXT("Pod"));
                if (int32* ExistingIdx = M3CastTagToIndex.Find(Tag))
                {
                    M3CastEntries[*ExistingIdx] = Entry;
                }
                else
                {
                    const int32 NewIdx = M3CastEntries.Add(Entry);
                    M3CastTagToIndex.Add(Tag, NewIdx);
                }
            }
        }
    }

    if (ChaoXunShipActor.IsValid())
    {
        if (ChaoXunGalleryRimActor.IsValid())
        {
            ChaoXunGalleryRimOffset = ChaoXunGalleryRimActor->GetActorLocation() - ChaoXunBaseLoc;
        }
        if (ChaoXunOrbitalKeyActor.IsValid())
        {
            ChaoXunOrbitalKeyOffset = ChaoXunOrbitalKeyActor->GetActorLocation() - ChaoXunBaseLoc;
        }
        if (ChaoXunEarthFillActor.IsValid())
        {
            ChaoXunEarthFillOffset = ChaoXunEarthFillActor->GetActorLocation() - ChaoXunBaseLoc;
        }
    }

    PrewarmCommonAudioCache();

    // Dual-channel earpiece audio loops
    const TCHAR* RadioPath = bIsAct1Level ? TEXT("/Game/Audio/Radio/radio_dock")
        : (bIsMedicalLowerLevel ? TEXT("/Game/Audio/M3/Radio/radio_garden")
        : (bIsRelayUpperLevel ? TEXT("/Game/Audio/M4/Radio/radio_lift") : TEXT("/Game/Audio/clinic_radio")));
    if (USoundBase* RadioSnd = GetCachedSound(RadioPath))
    {
        RadioAudio->SetSound(RadioSnd);
        RadioAudio->SetVolumeMultiplier(0.14f * GetEffectiveSfxGain());
        RadioAudio->Play();
    }
    if (USoundBase* HbSnd = GetCachedSound(TEXT("/Game/Audio/SFX/sfx_contact_heartbeat")))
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

    // Level-specific setup: commit any staged in-memory cross-map F9 snapshot atomically FIRST (zero second disk read / zero TOCTOU!)
    const FName CurrentMapPath = bIsAct1Level ? FName(TEXT("/Game/Maps/L_Act1_Wangchao"))
        : (bIsClinicLevel ? FName(TEXT("/Game/Maps/L_Clinic_Awakening"))
        : (bIsMedicalLowerLevel ? FName(TEXT("/Game/Maps/L_Medical_Lower"))
        : (bIsRelayUpperLevel ? FName(TEXT("/Game/Maps/L_Relay_Upper")) : NAME_None)));
    const FName RollbackRoom = Story ? Story->ConsumePendingOriginRollbackRoom() : NAME_None;
    bool bRestoringCrossMapSave = false;
    bool bRestoredOriginRollback = false;
    if (Story && Story->HasStagedCrossMapSave())
    {
        const FName RestoreRoom = Story->GetStagedCrossMapRoom();
        const FName OriginMap = Story->GetStagedOriginMap();
        const FName OriginRoom = Story->GetStagedOriginRoom();
        FName ExpectedMap = NAME_None;
        FVector SpawnLoc = GetActorLocation();
        FRotator SpawnRot = FRotator::ZeroRotator;
        const bool bResolved = !RestoreRoom.IsNone() && ResolveRoomSpawn(RestoreRoom, ExpectedMap, SpawnLoc, SpawnRot);
        const bool bMapMatches = bResolved && (ExpectedMap == CurrentMapPath);
        FString LoadErr;
        if (bMapMatches && Story->CommitStagedCrossMapLoad(RestoreRoom, &LoadErr, false))
        {
            bRestoringCrossMapSave = true;
            Story->MarkTitleScreenDismissed();
            bTitleScreenActive = false;
            bIntroFilmPlaying = false;
            bPauseMenuOpen = false;
            SetActorLocation(SpawnLoc, false, nullptr, ETeleportType::TeleportPhysics);
            if (AController* Ctrl = GetController())
            {
                Ctrl->SetControlRotation(SpawnRot);
            }
            Story->SetCurrentRoom(RestoreRoom);
            if (bIsMedicalLowerLevel && Story->IsInsideVentTunnel())
            {
                SyncVentTunnelBodyState(true);
            }
            bLastRouteWasEmpty = Story->GetRoute().IsNone();
            bLastDuplexWasFalse = !Story->HasFlag(TEXT("duplex"));
        }
        else
        {
            // Never fall through into EnsureStandalone*Defaults() on cross-map load failure: safely rollback to intact origin map & room!
            Story->ClearStagedCrossMapLoad();
            const FString ErrMsg = bMapMatches
                ? (ALOC(TEXT("跨图读档失败：")) + ALOC(LoadErr))
                : ALOC(TEXT("跨图读档中止：目标舱室与当前关卡不匹配，已安全返回原舱室"));
            if (!OriginMap.IsNone() && OriginMap != CurrentMapPath)
            {
                Story->SetPendingOriginRollbackRoom(OriginRoom);
                Story->SetPendingStartupToast(ErrMsg);
                bTravelCommitted = true;
                UGameplayStatics::OpenLevel(this, OriginMap);
                return;
            }
            if (HudWidget.IsValid()) HudWidget->PushToast(ErrMsg);
        }
    }
    else if (!RollbackRoom.IsNone() && Story)
    {
        FName ExpectedMap = NAME_None;
        FVector SpawnLoc = GetActorLocation();
        FRotator SpawnRot = FRotator::ZeroRotator;
        if (ResolveRoomSpawn(RollbackRoom, ExpectedMap, SpawnLoc, SpawnRot) && ExpectedMap == CurrentMapPath)
        {
            bRestoredOriginRollback = true;
            bRestoringCrossMapSave = true;
            Story->MarkTitleScreenDismissed();
            bTitleScreenActive = false;
            bIntroFilmPlaying = false;
            bPauseMenuOpen = false;
            SetActorLocation(SpawnLoc, false, nullptr, ETeleportType::TeleportPhysics);
            if (AController* Ctrl = GetController())
            {
                Ctrl->SetControlRotation(SpawnRot);
            }
            Story->SetCurrentRoom(RollbackRoom);
            bLastRouteWasEmpty = Story->GetRoute().IsNone();
            bLastDuplexWasFalse = !Story->HasFlag(TEXT("duplex"));
        }
    }

    if (bIsClinicLevel)
    {
        const FName SpawnTag = Story ? Story->ConsumePendingSpawnTag() : NAME_None;
        if (!bRestoringCrossMapSave)
        {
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
        if (!bRestoringCrossMapSave)
        {
            const FName BranchJump = Story ? Story->ConsumePendingBranchJump() : NAME_None;
            if (BranchJump == TEXT("branch_act1_cell"))
            {
                SetActorLocation(FVector(-120.f, 20.f, 92.f));
                if (AController* Ctrl = GetController())
                {
                    Ctrl->SetControlRotation(FRotator(-2.f, 0.f, 0.f));
                }
                bTitleScreenActive = false;
                bIntroFilmPlaying = false;
                if (Story) Story->SetCurrentRoom(TEXT("commons"));
                if (AmbientVentAudio.IsValid()) AmbientVentAudio->SetVolumeMultiplier(1.0f * GetEffectiveSfxGain());
            }
            else if (SpawnTag == TEXT("from_clinic"))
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
                    if (AmbientVentAudio.IsValid()) AmbientVentAudio->SetVolumeMultiplier(0.35f * GetEffectiveSfxGain());
                }
                else
                {
                    BeginDockGameplayAfterTitle();
                }
            }
        }
        else
        {
            if (AmbientVentAudio.IsValid()) AmbientVentAudio->SetVolumeMultiplier(1.0f * GetEffectiveSfxGain());
        }

        if (USoundBase* BuoySnd = GetCachedSound(TEXT("/Game/Audio/Radio/buoy_loop")))
        {
            BuoyLoopAudio->SetWorldLocation(FVector(-640.f, -215.f, 118.f));
            BuoyLoopAudio->SetSound(BuoySnd);
            const bool bMuted = bTitleScreenActive || bIntroFilmPlaying
                || (Story && (Story->GetDuplexState().bMuted || Story->HasFlag(TEXT("duplex"))));
            BuoyLoopAudio->SetVolumeMultiplier(bMuted ? 0.f : (0.35f * GetEffectiveSfxGain()));
            BuoyLoopAudio->Play();
        }
    }
    else if (bIsMedicalLowerLevel)
    {
        if (Story) Story->MarkTitleScreenDismissed();
        const FName SpawnTag = Story ? Story->ConsumePendingSpawnTag() : NAME_None;
        if (!bRestoringCrossMapSave)
        {
            const FName BranchJump = Story ? Story->ConsumePendingBranchJump() : NAME_None;
            if (BranchJump == TEXT("branch_m3_hyd"))
            {
                SetActorLocation(FVector(-600.f, 155.f, 92.f));
                if (AController* Ctrl = GetController())
                {
                    Ctrl->SetControlRotation(FRotator(2.f, 90.f, 0.f));
                }
                if (Story) Story->SetCurrentRoom(TEXT("pumps"));
            }
            else if (SpawnTag == TEXT("from_antenna"))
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
        }

        // Spatial bypass leak hiss at Hydraulics bench (silences once closed!)
        if (USoundBase* HissSnd = GetCachedSound(TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss")))
        {
            HydHissAudio->SetWorldLocation(FVector(-600.f, 295.f, 145.f));
            HydHissAudio->SetSound(HissSnd);
            HydHissAudio->SetVolumeMultiplier(0.28f * GetEffectiveSfxGain());
            HydHissAudio->Play();
        }
        if (USoundBase* LeftPipeSnd = GetCachedSound(TEXT("/Game/Audio/M3/SFX/sfx_pipe_cough_wrench")))
        {
            PipeLeftAudio->SetSound(LeftPipeSnd);
            PipeLeftAudio->SetVolumeMultiplier(0.f);
            PipeLeftAudio->Play();
        }
        if (USoundBase* RightPipeSnd = GetCachedSound(TEXT("/Game/Audio/M3/SFX/sfx_pipe_child_taps")))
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
        if (!bRestoringCrossMapSave)
        {
            const FName BranchJump = Story ? Story->ConsumePendingBranchJump() : NAME_None;
            if (Story)
            {
                Story->MarkTitleScreenDismissed();
                Story->EnsureStandaloneRelayDefaults();
            }
            if (BranchJump == TEXT("branch_m4_mag09"))
            {
                SetActorLocation(FVector(300.f, 130.f, 92.f));
                if (AController* Ctrl = GetController())
                {
                    Ctrl->SetControlRotation(FRotator(2.f, 90.f, 0.f));
                }
                if (Story) Story->SetCurrentRoom(TEXT("archive"));
            }
            else if (SpawnTag == TEXT("from_cradle"))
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
        }

        // Snapshot LiftOverheadLight baseline strictly AFTER selecting the final light actor in the loop!
        if (LiftOverheadLight.IsValid() && !bSavedLiftLightInit)
        {
            bSavedLiftLightInit = true;
            LiftLightInitColor = LiftOverheadLight->GetLightColor();
            bLiftLightInitUseTemp = LiftOverheadLight->bUseTemperature;
            LiftLightInitTemp = LiftOverheadLight->Temperature;
            LiftLightInitIntensity = LiftOverheadLight->Intensity;
        }
        // Start Cargo Lift Platform lowered 220 cm down in shaft if circuit is not yet solved!
        const bool bRaised = Story && Story->HasFlag(TEXT("circuit"));
        bLastLiftPowered = bRaised;
        LiftPowerSurgeTimer = 0.f;
        if (LiftOverheadLight.IsValid() && bSavedLiftLightInit && LiftLightInitIntensity > 1.f)
        {
            if (bRaised)
            {
                LiftOverheadLight->SetUseTemperature(bLiftLightInitUseTemp);
                LiftOverheadLight->SetTemperature(LiftLightInitTemp);
                LiftOverheadLight->SetLightColor(LiftLightInitColor);
                LiftOverheadLight->SetIntensity(LiftLightInitIntensity * 1.12f);
            }
            else
            {
                LiftOverheadLight->SetUseTemperature(false);
                LiftOverheadLight->SetLightColor(FLinearColor(1.0f, 0.56f, 0.22f, 1.0f));
                LiftOverheadLight->SetIntensity(LiftLightInitIntensity * 0.38f);
            }
        }
        if (RelayLiftPlatformActor.IsValid() && !bRaised)
        {
            RelayLiftPlatformActor->SetActorLocation(LiftPlatformRaisedLoc - FVector(0.f, 0.f, 220.f));
        }
        if (RelayCopperSealActor.IsValid() && !bRaised)
        {
            RelayCopperSealActor->SetActorLocation(CopperSealRaisedLoc - FVector(0.f, 0.f, 220.f));
        }
    }

    if (bIsMedicalLowerLevel && Story)
    {
        // Snap HYD/04 visual liquid columns & analog needles cleanly on same-map F9 load (0 stale sweep!)
        const FAftertonePressureState& P = Story->GetPressureState();
        V33HydVisMainMPa = P.MainMPa;
        V33HydVisSubMPa = P.SubMPa;
        V33HydVisBypassMPa = P.BypassMPa;
    }

    SyncVentTunnelBodyState(true);
    RefreshRoomRadio(true);
    RefreshAllInteractables(false, true);
    const FString StartupToast = Story ? Story->ConsumePendingStartupToast() : FString();
    if (!StartupToast.IsEmpty() && HudWidget.IsValid())
    {
        HudWidget->PushToast(StartupToast);
    }
    else if (bRestoringCrossMapSave && !bRestoredOriginRollback && HudWidget.IsValid())
    {
        HudWidget->PushToast(TEXT("已读取上次保存的航行日志（F9）"));
    }
    InitFirstPersonRig();
    InitPhase2VisualAndScreenSystems();
    InitV31WorldSystems();
    InitV33WorldProps();
    if (VoiceAudio)
    {
        VoiceAudio->OnAudioSingleEnvelopeValue.AddDynamic(this, &AAftertoneClinicCharacter::HandleVoiceEnvelope);
    }

    // Check optional CLI preview capture mode (inactive during normal play)
    FString PreviewMode;
    if (FParse::Value(FCommandLine::Get(), TEXT("V23Preview="), PreviewMode))
    {
        bV23PreviewMode = true;
        bTitleScreenActive = false;
        FParse::Value(FCommandLine::Get(), TEXT("V23Shot="), V23PreviewShotPath);
        if (Story)
        {
            Story->MarkTitleScreenDismissed();
            Story->MarkOpeningPlayed();
            if (bIsMedicalLowerLevel)
            {
                if (!PreviewMode.Contains(TEXT("pumps_door")))
                {
                    Story->SetFlag(TEXT("rescuedLiang"));
                    Story->SetFlag(TEXT("resonance"));
                    if (PreviewMode.Contains(TEXT("cradle_bay")))
                    {
                        Story->SetFlag(TEXT("boarded"));
                    }
                    else
                    {
                        Story->SetFlag(TEXT("nursery"));
                    }
                }
                RefreshM3CastVisibility();
                RefreshAllInteractables(false, true);
            }
            if (PreviewMode.Contains(TEXT("rec")))
            {
                Story->SetRecLampOn(true);
            }
        }
        // Position camera deterministically for each v2.3/v2.3.4 live Metal GPU preview angle (mouse drift locked!)
        if (PreviewMode.Contains(TEXT("dock_locker")))
        {
            SetActorLocation(FVector(-770.f, 55.f, 92.f));
            V23PreviewRot = FRotator(-4.f, 108.f, 0.f);
        }
        else if (PreviewMode.Contains(TEXT("dock")))
        {
            SetActorLocation(FVector(-660.f, 40.f, 92.f));
            V23PreviewRot = FRotator(-6.f, -38.f, 0.f);
        }
        else if (PreviewMode.Contains(TEXT("pumps_door_close")))
        {
            // Hero close-up on the rebuilt 5,146-poly aerospace bulkhead door!
            SetActorLocation(FVector(-255.f, -12.f, 96.f));
            V23PreviewRot = FRotator(-3.f, 4.f, 0.f);
        }
        else if (PreviewMode.Contains(TEXT("pumps_door")))
        {
            // Exact angle matching user screenshot: standing west of the maintenance well looking across tubular handrails at bulkhead door & wall!
            SetActorLocation(FVector(-665.f, -80.f, 94.f));
            V23PreviewRot = FRotator(-5.f, 8.f, 0.f);
        }
        else if (PreviewMode.Contains(TEXT("cradle_bay")))
        {
            SetActorLocation(FVector(910.f, 0.f, 92.f));
            V23PreviewRot = FRotator(-5.f, 0.f, 0.f);
        }
        else if (PreviewMode.Contains(TEXT("clinic_cenyao")))
        {
            if (Story) Story->SetFlag(TEXT("awakened"));
            bWakeTriggered = true;
            bInSeatedIdle = true;
            if (ActiveCenYaoPlayer) JumpMasterToRange(504, 624, true, false);
            SetActorLocation(FVector(-120.f, 95.f, 92.f));
            V23PreviewRot = FRotator(-9.f, -38.f, 0.f);
        }
        else if (PreviewMode.Contains(TEXT("lift_pwr06")))
        {
            SetActorLocation(FVector(-580.f, 130.f, 92.f));
            V23PreviewRot = FRotator(-4.f, 98.f, 0.f);
        }
        else if (PreviewMode.Contains(TEXT("winch")))
        {
            SetActorLocation(FVector(-480.f, 65.f, 92.f));
            V23PreviewRot = FRotator(-14.f, -90.f, 0.f);
        }
        else if (PreviewMode.Contains(TEXT("pumps")))
        {
            SetActorLocation(FVector(-660.f, -15.f, 92.f));
            V23PreviewRot = FRotator(-5.f, 42.f, 0.f);
        }
        else if (PreviewMode.Contains(TEXT("archive")))
        {
            SetActorLocation(FVector(290.f, 85.f, 92.f));
            V23PreviewRot = FRotator(-7.f, -90.f, 0.f);
        }
        else if (PreviewMode.Contains(TEXT("nursery_close")))
        {
            SetActorLocation(FVector(385.f, 70.f, 92.f));
            V23PreviewRot = FRotator(-3.f, 122.f, 0.f);
            ActiveHeroSpeakerTag = TEXT("Cast_LiangQiu_Garden");
            HeroSpeechTimer = 10.f;
            CurrentVoiceEnvelope = 0.25f;
        }
        else if (PreviewMode.Contains(TEXT("nursery")))
        {
            SetActorLocation(FVector(430.f, -35.f, 92.f));
            V23PreviewRot = FRotator(-2.f, 114.f, 0.f);
            ActiveHeroSpeakerTag = TEXT("Cast_LiangQiu_Garden");
            HeroSpeechTimer = 10.f;
            CurrentVoiceEnvelope = 0.25f;
        }
        if (AController* Ctrl = GetController()) Ctrl->SetControlRotation(V23PreviewRot);
        if (PreviewMode.Contains(TEXT("flash")))
        {
            bFlashlightOn = true;
            if (TacticalFlashlight) TacticalFlashlight->SetIntensity(1950.f);
            if (FPFlashlightMesh) FPFlashlightMesh->SetVisibility(true);
            if (FPArmsHands && FPAnimFlashlight)
            {
                FPArmsHands->PlayAnimation(FPAnimFlashlight, true);
                CurrentPlayingFPAnim = TEXT("flashlight");
            }
            RefreshFPDeviceMaterials();
        }
        else if (PreviewMode.Contains(TEXT("press")))
        {
            PlayFPAction(TEXT("press"), 10.f);
            if (FPArmsHands && FPAnimInteractPress)
            {
                FPArmsHands->PlayAnimation(FPAnimInteractPress, false);
                FPArmsHands->SetPosition(0.36f, false);
                FPArmsHands->SetPlayRate(0.f);
            }
        }
        else if (PreviewMode.Contains(TEXT("valve")))
        {
            PlayFPAction(TEXT("valve"), 10.f);
            if (FPArmsHands && FPAnimValveTurn)
            {
                FPArmsHands->PlayAnimation(FPAnimValveTurn, false);
                FPArmsHands->SetPosition(0.65f, false);
                FPArmsHands->SetPlayRate(0.f);
            }
        }
    }
    else if (Story && Story->HasDismissedTitleScreen() && !Story->IsWalkthroughActive() && !bTitleScreenActive)
    {
        // Smooth physical airlock arrival reveal & 3-frame VSM/Lumen warmup behind black curtain (~0.35s fade-in)
        bAirlockTransitionIn = true;
        AirlockFadeAlpha = 1.0f;
        LevelWarmupFramesRemaining = 3;
        AirlockStatusText = FAftertoneLoc::Fmt(TEXT("舱压平衡完成 · 抵达 %s"), *Story->GetCurrentRoomDisplayName());
        PlayOneShotSfx(TEXT("/Game/V23/Audio/sfx_airlock_open"), 0.72f);
        AddCameraShake(0.20f);
    }

    // v3.4 PSO Precompile Warmup Guard: accelerate batching during startup/level load if PSOs are pending,
    // display concise hint ONLY when remaining > 0, and return to Background batching once clear or timed out.
    const uint32 InitialPsoRemaining = GetEffectivePsoPrecompilesRemaining();
    if (InitialPsoRemaining > 0 && !(Story && Story->IsWalkthroughActive()) && !bV23PreviewMode)
    {
        bPsoWarmupActive = true;
        PsoWarmupElapsedSec = 0.f;
        PsoWarmupHintText = FAftertoneLoc::Fmt(TEXT("着色器管线预热中...（剩余 %u 项）"), InitialPsoRemaining);
        SetPsoBatchModeSafe(true);
        if (!bAirlockTransitionIn)
        {
            bAirlockTransitionIn = true;
            AirlockFadeAlpha = 1.0f;
            LevelWarmupFramesRemaining = FMath::Max(LevelWarmupFramesRemaining, 2);
            if (AirlockStatusText.IsEmpty())
            {
                AirlockStatusText = TEXT("望潮号渲染管线初始化");
            }
        }
    }
    else if (bAirlockTransitionIn)
    {
        SetPsoBatchModeSafe(true);
    }
    else
    {
        SetPsoBatchModeSafe(false);
    }

    if (Eyes)
    {
        Eyes->SetWorldRotation(GetControlRotation());
        FlashlightLagRot = GetControlRotation();
    }

    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
    UpdateCursorMode();
    if (IConsoleVariable* MacMouseCVar = IConsoleManager::Get().FindConsoleVariable(TEXT("Slate.MacUseNewMouseControllerMovement")))
    {
        UE_LOG(LogTemp, Display, TEXT("[Input] Slate.MacUseNewMouseControllerMovement=%d"), MacMouseCVar->GetBool() ? 1 : 0);
    }
    InitWalkthroughIfRequested();
    InitQAScenarioIfRequested();
}

void AAftertoneClinicCharacter::BeginDockGameplayAfterTitle()
{
    if (!bIsAct1Level || !Story) return;
    if (AmbientVentAudio.IsValid()) AmbientVentAudio->SetVolumeMultiplier(1.0f * GetEffectiveSfxGain());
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
    if (AmbientVentAudio.IsValid()) AmbientVentAudio->SetVolumeMultiplier(0.04f * GetEffectiveSfxGain());

    const FString IntroPath = FPaths::ConvertRelativePathToFull(
        FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Movies"), TEXT("intro.mp4")));
    if (EndingMediaPlayer && FPaths::FileExists(IntroPath))
    {
        OpenCinemaMovieWithFallback(IntroPath, TEXT("intro"), 56.0f, true);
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
    StopAndResetCinemaPlayback();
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
    if (!Story || !Story->HasSaveFileOnDisk() || IsTravelLocked()) return;
    // Keep title screen intact if HandleQuickLoad() fails on a corrupted/invalid save!
    HandleQuickLoad();
}

void AAftertoneClinicCharacter::FinishIntroFilm()
{
    if (!bIntroFilmPlaying) return;
    StopAndResetCinemaPlayback();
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
    ResetTransientGamepadStates();
    bPauseMenuOpen = false;
    SyncCinemaPauseState(bCinemaPausedRequested || ShouldPauseCinemaPlayback());
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::ReturnToTitleFromUI()
{
    if (IsTravelLocked()) return;
    ResetTransientPresentation();
    bPauseMenuOpen = false;
    bJournalOpen = false;
    if (Story)
    {
        Story->RequestReturnToTitleScreen();
    }
}

void AAftertoneClinicCharacter::StartTimelineBranchFromUI(FName BranchId)
{
    if (IsTravelLocked() || !Story) return;
    ResetTransientPresentation();
    bTitleScreenActive = false;
    bIntroFilmPlaying = false;
    bPauseMenuOpen = false;
    bSettingsMenuOpen = false;
    bJournalOpen = false;
    Story->JumpToTimelineBranch(BranchId);
}

void AAftertoneClinicCharacter::QuitGameFromUI()
{
    StopAndResetCinemaPlayback();
    UKismetSystemLibrary::QuitGame(this, Cast<APlayerController>(GetController()), EQuitPreference::Quit, false);
}

int32 AAftertoneClinicCharacter::GetGraphicsQualityPreset() const
{
    return FMath::Clamp(UserPrefs.GraphicsPreset, 0, 3);
}

void AAftertoneClinicCharacter::ApplyGraphicsQualityPresetInternal(int32 PresetIndex, bool bPersist)
{
    const int32 Idx = FMath::Clamp(PresetIndex, 0, 3);
    UserPrefs.GraphicsPreset = Idx;

    if (UGameUserSettings* Settings = GEngine ? GEngine->GetGameUserSettings() : nullptr)
    {
        Settings->SetOverallScalabilityLevel(Idx);
        // Strictly apply scalability/non-resolution settings so changing quality presets NEVER hijacks
        // window mode or CLI -windowed -ResX/-ResY viewport dimensions!
        Settings->ApplyNonResolutionSettings();
        if (bPersist)
        {
            Settings->SaveSettings();
        }
    }

    // Strictly drive CVars through IConsoleManager (ECVF_SetByGameOverride) so changes execute identically in Shipping!
    FAftertoneUserSettingsStore::ApplyGraphicsPresetCVars(Idx);
    if (bPersist)
    {
        FAftertoneUserSettingsStore::Save(UserPrefs);
    }
}

void AAftertoneClinicCharacter::SetGraphicsQualityPreset(int32 PresetIndex, bool bShowToast)
{
    const int32 Idx = FMath::Clamp(PresetIndex, 0, 3);
    ApplyGraphicsQualityPresetInternal(Idx, bShowToast);

    if (bShowToast && HudWidget.IsValid())
    {
        static const TCHAR* Labels[4] = {
            TEXT("低 · 流畅模式（关闭 Lumen · 1000MB 显存池 · 发片回退）"),
            TEXT("中 · 均衡模式（Lumen · 85% 缩放 · 1800MB 显存池）"),
            TEXT("高 · 推荐模式（全动态 Lumen · 2600MB 显存池 · 真发丝）"),
            TEXT("影视 · 极致模式（最高级 Lumen · 3500MB 显存池 · 3584 VSM 页）")
        };
        HudWidget->PushToast(FAftertoneLoc::Fmt(TEXT("画质预设已切换：%s"), *ALOC(Labels[Idx])));
        HudWidget->RebuildDynamicSections();
    }
}

void AAftertoneClinicCharacter::SyncDisplayPrefsFromActiveViewport()
{
    int32 LiveMode = UserPrefs.WindowMode;
    int32 LiveX = UserPrefs.ResolutionX;
    int32 LiveY = UserPrefs.ResolutionY;
    FAftertoneUserSettingsStore::QueryActualViewportDisplay(LiveMode, LiveX, LiveY);
    UserPrefs.WindowMode = FMath::Clamp(LiveMode, 0, 2);
    if (LiveX >= FAftertoneUserSettingsStore::MinResX && LiveY >= FAftertoneUserSettingsStore::MinResY)
    {
        FAftertoneUserSettingsStore::ClampResolution(LiveX, LiveY);
        UserPrefs.ResolutionX = LiveX;
        UserPrefs.ResolutionY = LiveY;
    }
}

void AAftertoneClinicCharacter::OpenSettingsMenu(int32 TabIdx)
{
    // Cancel any active physical or console hold (both keyboard and mouse sources) cleanly before entering modal Settings!
    if (IsPhysicalHoldActive())
    {
        CancelPhysicalHold(false);
    }
    if (Story)
    {
        Story->CancelActiveHoldInputs();
    }
    bZoomInspect = false;

    SyncDisplayPrefsFromActiveViewport();
    bSettingsMenuOpen = true;
    SettingsActiveTab = FMath::Clamp(TabIdx, 0, 3);
    PendingRebindAction = NAME_None;
    SyncCinemaPauseState(bCinemaPausedRequested || ShouldPauseCinemaPlayback());
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::CloseSettingsMenu()
{
    if (!bSettingsMenuOpen) return;
    ResetTransientGamepadStates();
    bSettingsMenuOpen = false;
    PendingRebindAction = NAME_None;
    FAftertoneUserSettingsStore::Save(UserPrefs);
    SyncCinemaPauseState(bCinemaPausedRequested || ShouldPauseCinemaPlayback());
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::SetSettingsActiveTab(int32 TabIdx)
{
    SettingsActiveTab = FMath::Clamp(TabIdx, 0, 3);
    PendingRebindAction = NAME_None;
    if (SettingsActiveTab == 0)
    {
        SyncDisplayPrefsFromActiveViewport();
    }
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
}

void AAftertoneClinicCharacter::SaveUserPrefsToDisk()
{
    FAftertoneUserSettingsStore::Save(UserPrefs);
}

void AAftertoneClinicCharacter::SetMouseSensitivity(float Val, bool bSaveNow)
{
    UserPrefs.MouseSensitivity = FMath::Clamp(Val, 0.30f, 2.50f);
    if (bSaveNow)
    {
        FAftertoneUserSettingsStore::Save(UserPrefs);
    }
}

void AAftertoneClinicCharacter::SetGamepadSensitivity(float Val, bool bSaveNow)
{
    UserPrefs.GamepadSensitivity = FMath::Clamp(Val, 0.30f, 2.50f);
    if (bSaveNow)
    {
        FAftertoneUserSettingsStore::Save(UserPrefs);
    }
}

FString AAftertoneClinicCharacter::GetActiveGlyphLabel(FName ActionId) const
{
    if (ActiveInputDevice == EAftertoneInputDevice::Gamepad)
    {
        if (ActionId == TEXT("Interact"))    return TEXT("A");
        if (ActionId == TEXT("Earpiece"))    return TEXT("LB");
        if (ActionId == TEXT("Flashlight"))  return TEXT("X");
        if (ActionId == TEXT("UvLamp"))      return TEXT("Y");
        if (ActionId == TEXT("RecLamp"))     return TEXT("RB");
        if (ActionId == TEXT("PassInspect")) return TEXT("L3");
        if (ActionId == TEXT("Journal"))     return TEXT("View");
        if (ActionId == TEXT("MinimalHud"))  return TEXT("R3");
        if (ActionId == TEXT("Crouch"))      return TEXT("B");
        if (ActionId == TEXT("Zoom"))        return TEXT("LT");
    }
    return UserPrefs.GetActionKeyShortLabel(ActionId);
}

void AAftertoneClinicCharacter::SetActiveInputDevice(EAftertoneInputDevice NewDevice)
{
    if (ActiveInputDevice == NewDevice) return;
    ActiveInputDevice = NewDevice;
    if (ActiveInputDevice == EAftertoneInputDevice::Gamepad && IsPointerUiOpenForGamepad())
    {
        SetVirtualCursorNormPos(VirtualCursorNormPos, true);
    }
    if (HudWidget.IsValid())
    {
        HudWidget->RebuildDynamicSections();
    }
}

void AAftertoneClinicCharacter::StepSelectedDialogueChoice(int32 Delta)
{
    if (!CanSubmitDialogueInput() || !Story) return;
    const int32 Count = Story->GetActiveDialogue().Choices.Num();
    if (Count <= 0) return;
    SelectedDialogueChoiceIdx = ((SelectedDialogueChoiceIdx + Delta) % Count + Count) % Count;
    PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_rec_click"), 0.45f);
    if (HudWidget.IsValid())
    {
        HudWidget->RebuildDynamicSections();
    }
}

bool AAftertoneClinicCharacter::SubmitSelectedDialogueChoice()
{
    if (!CanSubmitDialogueInput() || !Story) return false;
    const TArray<FAftertoneDialogueChoice>& Choices = Story->GetActiveDialogue().Choices;
    if (Choices.Num() <= 0) return false;
    const int32 SafeIdx = FMath::Clamp(SelectedDialogueChoiceIdx, 0, Choices.Num() - 1);
    SubmitChoiceFromUI(Choices[SafeIdx].Id);
    return true;
}

bool AAftertoneClinicCharacter::IsPointerUiOpenForGamepad() const
{
    const bool bNeedPointer = IsSystemOverlayActive()
        || bJournalOpen
        || (Story && Story->IsPointerConsoleOpen())
        || (Story && Story->IsEndingActive())
        || (Story && Story->HasActiveDialogue() && Story->GetActiveDialogue().Choices.Num() > 0);
    return bNeedPointer && !IsInspectingProp() && !IsAnyCinemaFilmPlaying();
}

bool AAftertoneClinicCharacter::IsGamepadVirtualCursorVisible() const
{
    return (ActiveInputDevice == EAftertoneInputDevice::Gamepad) && IsPointerUiOpenForGamepad();
}

bool AAftertoneClinicCharacter::ResolveVirtualCursorScreenPos(FVector2D& OutScreenPos) const
{
    if (!GEngine || !GEngine->GameViewport) return false;
    TSharedPtr<SViewport> ViewportWidget = GEngine->GameViewport->GetGameViewportWidget();
    if (!ViewportWidget.IsValid()) return false;
    const FGeometry Geo = ViewportWidget->GetCachedGeometry();
    const FVector2D LocalSize = Geo.GetLocalSize();
    if (LocalSize.X <= 1.f || LocalSize.Y <= 1.f) return false;
    const FVector2D LocalPos(
        FMath::Clamp(VirtualCursorNormPos.X, 0.01f, 0.99f) * LocalSize.X,
        FMath::Clamp(VirtualCursorNormPos.Y, 0.01f, 0.99f) * LocalSize.Y);
    OutScreenPos = Geo.LocalToAbsolute(LocalPos);
    return true;
}

void AAftertoneClinicCharacter::ResetTransientGamepadStates()
{
    if (bVirtualCursorLeftDown)
    {
        if (!DispatchVirtualCursorClick(false) && FSlateApplication::IsInitialized())
        {
            FSlateApplication::Get().ReleaseAllPointerCapture();
        }
        bVirtualCursorLeftDown = false;
    }

    APlayerController* PC = Cast<APlayerController>(GetController());
    const float RawLT = PC ? PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftTriggerAxis) : 0.f;
    const float RawRT = PC ? PC->GetInputAnalogKeyState(EKeys::Gamepad_RightTriggerAxis) : 0.f;
    const bool bLTStillHeld = bGamepadLTDown || RawLT > 0.20f || (PC && PC->IsInputKeyDown(EKeys::Gamepad_LeftTrigger));
    const bool bRTStillHeld = bGamepadRTDown || RawRT > 0.20f || (PC && PC->IsInputKeyDown(EKeys::Gamepad_RightTrigger));

    if (bLTStillHeld)
    {
        bRequireLTNeutral = true;
    }
    if (bRTStillHeld)
    {
        bRequireRTNeutral = true;
    }
    if (bGamepadLTDown)
    {
        bGamepadLTDown = false;
        bZoomInspect = false;
    }
    if (bGamepadRTDown)
    {
        bGamepadRTDown = false;
    }
}

void AAftertoneClinicCharacter::SetVirtualCursorNormPos(const FVector2D& NormPos, bool bSyncSlate)
{
    VirtualCursorNormPos.X = FMath::Clamp(NormPos.X, 0.01f, 0.99f);
    VirtualCursorNormPos.Y = FMath::Clamp(NormPos.Y, 0.01f, 0.99f);
    if (!bSyncSlate || !FSlateApplication::IsInitialized()) return;

    FVector2D ScreenPos = FVector2D::ZeroVector;
    if (!ResolveVirtualCursorScreenPos(ScreenPos)) return;

    bSuppressMouseDeviceSwitch = true;
    const FVector2D PrevPos = LastVirtualCursorScreenPos.IsNearlyZero() ? ScreenPos : LastVirtualCursorScreenPos;
    FSlateApplication::Get().SetCursorPos(ScreenPos);
    TSet<FKey> PressedButtons;
    if (bVirtualCursorLeftDown) PressedButtons.Add(EKeys::LeftMouseButton);
    const FPointerEvent MoveEvt(
        0,
        ScreenPos,
        PrevPos,
        PressedButtons,
        EKeys::Invalid,
        0.f,
        FModifierKeysState());
    FSlateApplication::Get().ProcessMouseMoveEvent(MoveEvt, true);
    LastVirtualCursorScreenPos = ScreenPos;
    bSuppressMouseDeviceSwitch = false;
}

bool AAftertoneClinicCharacter::DispatchVirtualCursorClick(bool bPressed)
{
    if (!FSlateApplication::IsInitialized())
    {
        if (!bPressed) bVirtualCursorLeftDown = false;
        return false;
    }
    FVector2D ScreenPos = FVector2D::ZeroVector;
    const bool bHasViewportPos = ResolveVirtualCursorScreenPos(ScreenPos);
    if (!bHasViewportPos)
    {
        if (bPressed) return false;
        bVirtualCursorLeftDown = false;
        if (!LastVirtualCursorScreenPos.IsNearlyZero())
        {
            ScreenPos = LastVirtualCursorScreenPos;
            bSuppressMouseDeviceSwitch = true;
            const FPointerEvent ReleaseEvt(
                0,
                ScreenPos,
                ScreenPos,
                TSet<FKey>(),
                EKeys::LeftMouseButton,
                0.f,
                FModifierKeysState());
            FSlateApplication::Get().ProcessMouseButtonUpEvent(ReleaseEvt);
            bSuppressMouseDeviceSwitch = false;
        }
        FSlateApplication::Get().ReleaseAllPointerCapture();
        return true;
    }

    bVirtualCursorLeftDown = bPressed;
    bSuppressMouseDeviceSwitch = true;
    TSet<FKey> PressedButtons;
    if (bPressed) PressedButtons.Add(EKeys::LeftMouseButton);
    const FPointerEvent ClickEvt(
        0,
        ScreenPos,
        ScreenPos,
        PressedButtons,
        EKeys::LeftMouseButton,
        0.f,
        FModifierKeysState());

    TSharedPtr<FGenericWindow> NativeWin;
    if (GEngine && GEngine->GameViewport && GEngine->GameViewport->GetWindow().IsValid())
    {
        NativeWin = GEngine->GameViewport->GetWindow()->GetNativeWindow();
    }

    const bool bHandled = bPressed
        ? FSlateApplication::Get().ProcessMouseButtonDownEvent(NativeWin, ClickEvt)
        : FSlateApplication::Get().ProcessMouseButtonUpEvent(ClickEvt);
    LastVirtualCursorScreenPos = ScreenPos;
    bSuppressMouseDeviceSwitch = false;
    return bHandled;
}

void AAftertoneClinicCharacter::QAInjectGamepadStick(const FVector2D& LeftStick, const FVector2D& RightStick)
{
    bQAOverrideGamepadSticks = true;
    QAGamepadLeftStick = LeftStick;
    QAGamepadRightStick = RightStick;
}

void AAftertoneClinicCharacter::QAClearGamepadStickOverride()
{
    bQAOverrideGamepadSticks = false;
    QAGamepadLeftStick = FVector2D::ZeroVector;
    QAGamepadRightStick = FVector2D::ZeroVector;
}

void AAftertoneClinicCharacter::OnPlatformAchievementUnlocked(const FAftertoneAchievementDef& Def)
{
    PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_duplex_lock"), 0.85f);
    if (HudWidget.IsValid())
    {
        HudWidget->PushAchievementToast(Def.CanonicalTitle ? Def.CanonicalTitle : TEXT(""),
            Def.CanonicalDescription ? Def.CanonicalDescription : TEXT(""));
        if (bJournalOpen)
        {
            HudWidget->RebuildDynamicSections();
        }
    }
}

void AAftertoneClinicCharacter::SetInvertY(bool bInvert)
{
    UserPrefs.bInvertY = bInvert;
    FAftertoneUserSettingsStore::Save(UserPrefs);
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
}

void AAftertoneClinicCharacter::SetWorldFovDeg(float Deg, bool bSaveNow)
{
    UserPrefs.WorldFovDeg = FMath::Clamp(Deg, 75.0f, 100.0f);
    if (Eyes)
    {
        if (!bLockFovForABCapture && !IsInspectingProp() && !bZoomInspect)
        {
            Eyes->SetFieldOfView(UserPrefs.WorldFovDeg);
        }
        // Hard invariant: keep first-person arms/hands FOV locked at 58.0 deg!
        Eyes->bEnableFirstPersonFieldOfView = true;
        Eyes->FirstPersonFieldOfView = 58.0f;
    }
    if (bSaveNow)
    {
        FAftertoneUserSettingsStore::Save(UserPrefs);
    }
}

void AAftertoneClinicCharacter::SetAudioVolumeChannel(int32 ChannelIdx, float Val, bool bSaveNow)
{
    const float Clamped = FMath::Clamp(Val, 0.0f, 1.0f);
    if (ChannelIdx == 0) UserPrefs.MasterVolume = Clamped;
    else if (ChannelIdx == 1) UserPrefs.BgmVolume = Clamped;
    else if (ChannelIdx == 2) UserPrefs.VoiceVolume = Clamped;
    else if (ChannelIdx == 3) UserPrefs.SfxVolume = Clamped;
    ApplyAudioVolumesNow();
    if (bSaveNow)
    {
        FAftertoneUserSettingsStore::Save(UserPrefs);
    }
}

void AAftertoneClinicCharacter::SpawnTrackedSound2D(USoundBase* Sound, float BaseVol, float Pitch, bool bIsVoiceChannel)
{
    if (!Sound) return;
    const float Gain = bIsVoiceChannel ? GetEffectiveVoiceGain() : GetEffectiveSfxGain();
    const float EffectiveVol = BaseVol * Gain;
    if (EffectiveVol <= 0.001f) return;

    // Prune completed transient components lazily so array stays tiny
    ActiveTrackedSfx.RemoveAll([](const FTrackedSoundEntry& E)
    {
        return !E.Comp.IsValid() || !E.Comp->IsPlaying();
    });

    if (UAudioComponent* AC = UGameplayStatics::SpawnSound2D(this, Sound, EffectiveVol, Pitch, 0.f, nullptr, false, true))
    {
        ActiveTrackedSfx.Add({ AC, BaseVol, bIsVoiceChannel });
    }
}

void AAftertoneClinicCharacter::ApplyAudioVolumesNow()
{
    FAftertoneUserSettingsStore::UpdateActiveAudioGains(UserPrefs);
    const float BgmGain = GetEffectiveBgmGain();
    const float VoiceGain = GetEffectiveVoiceGain();
    const float SfxGain = GetEffectiveSfxGain();
    if (BgmAudio) BgmAudio->SetVolumeMultiplier(CurrentBgmVol * BgmGain);
    if (VoiceAudio) VoiceAudio->SetVolumeMultiplier(CurrentVoiceBaseVol * VoiceGain);
    if (CinemaBgmAudio) CinemaBgmAudio->SetVolumeMultiplier(CurrentCinemaBgmBaseVol * BgmGain);
    if (CinemaSfxAudio) CinemaSfxAudio->SetVolumeMultiplier(CurrentCinemaSfxBaseVol * SfxGain);
    if (EndingMediaSound)
    {
        // Keep native MP4 audio sink muted/unbound; cinema audio plays exclusively via VoiceAudio WAVs.
        EndingMediaSound->SetVolumeMultiplier(0.f);
    }
    if (UAudioComponent* StatAC = RadioStaticAudio.Get())
    {
        StatAC->SetVolumeMultiplier(CurrentRadioStaticBaseVol * SfxGain);
    }
    if (UAudioComponent* StaAC = RadioStationAudio.Get())
    {
        StaAC->SetVolumeMultiplier(CurrentRadioStationBaseVol * VoiceGain);
    }
    // Live-scale all currently playing tracked 2D one-shots (e.g. hull knocks, echoes, footsteps, winch SFX)
    ActiveTrackedSfx.RemoveAll([](const FTrackedSoundEntry& E) { return !E.Comp.IsValid() || !E.Comp->IsPlaying(); });
    for (const FTrackedSoundEntry& Entry : ActiveTrackedSfx)
    {
        if (UAudioComponent* AC = Entry.Comp.Get())
        {
            const float Vol = Entry.BaseVol * (Entry.bVoice ? VoiceGain : SfxGain);
            AC->SetVolumeMultiplier(Vol);
        }
    }
    if (SfxGain <= 0.001f)
    {
        if (UAudioComponent* AC = AmbientVentAudio.Get()) AC->SetVolumeMultiplier(0.f);
        if (RadioAudio) RadioAudio->SetVolumeMultiplier(0.f);
        if (ContactHeartbeatAudio) ContactHeartbeatAudio->SetVolumeMultiplier(0.f);
        if (BuoyLoopAudio) BuoyLoopAudio->SetVolumeMultiplier(0.f);
        if (HydHissAudio) HydHissAudio->SetVolumeMultiplier(0.f);
        if (PipeLeftAudio) PipeLeftAudio->SetVolumeMultiplier(0.f);
        if (PipeRightAudio) PipeRightAudio->SetVolumeMultiplier(0.f);
    }
}

void AAftertoneClinicCharacter::SetDisplayConfig(int32 WindowModeIdx, int32 ResX, int32 ResY, bool bApplyNow)
{
    const int32 ReqMode = FMath::Clamp(WindowModeIdx, 0, 2);
    int32 ReqX = ResX;
    int32 ReqY = ResY;
    FAftertoneUserSettingsStore::ClampResolution(ReqX, ReqY);
    UserPrefs.WindowMode = ReqMode;
    UserPrefs.ResolutionX = ReqX;
    UserPrefs.ResolutionY = ReqY;
    if (bApplyNow)
    {
        int32 PreMode = ReqMode;
        int32 PreX = ReqX;
        int32 PreY = ReqY;
        FAftertoneUserSettingsStore::QueryActualViewportDisplay(PreMode, PreX, PreY);

        int32 ConfirmedMode = ReqMode;
        int32 ConfirmedX = ReqX;
        int32 ConfirmedY = ReqY;
        FAftertoneUserSettingsStore::ApplyDisplayModeAndResolution(ReqMode, ReqX, ReqY, &ConfirmedMode, &ConfirmedX, &ConfirmedY);

        const bool bChangedImmediately = (ConfirmedMode != PreMode || ConfirmedX != PreX || ConfirmedY != PreY);
        const bool bRequestedChange = (ReqMode != PreMode || ReqX != PreX || ReqY != PreY);
        if (!bRequestedChange || bChangedImmediately)
        {
            UserPrefs.WindowMode = FMath::Clamp(ConfirmedMode, 0, 2);
            if (ConfirmedX >= FAftertoneUserSettingsStore::MinResX && ConfirmedY >= FAftertoneUserSettingsStore::MinResY)
            {
                FAftertoneUserSettingsStore::ClampResolution(ConfirmedX, ConfirmedY);
                UserPrefs.ResolutionX = ConfirmedX;
                UserPrefs.ResolutionY = ConfirmedY;
            }
        }
        // Poll viewport until two consecutive frames stabilize (or safe 1.5s timeout) so async DX12/Win32 DWM resizes never save stale dimensions!
        BeginDisplaySyncWatch(PreMode, PreX, PreY, ReqMode, ReqX, ReqY, true);
    }
    FAftertoneUserSettingsStore::Save(UserPrefs);
    if (HudWidget.IsValid())
    {
        if (!bApplyNow)
        {
            HudWidget->PushToast(FAftertoneLoc::Fmt(TEXT("显示设置已应用：%dx%d"), UserPrefs.ResolutionX, UserPrefs.ResolutionY));
        }
        HudWidget->RebuildDynamicSections();
    }
}

void AAftertoneClinicCharacter::SetSubtitleSizeMode(int32 ModeIdx)
{
    UserPrefs.SubtitleSizeMode = FMath::Clamp(ModeIdx, 0, 1);
    FAftertoneUserSettingsStore::Save(UserPrefs);
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
}

void AAftertoneClinicCharacter::SetLanguage(const FString& InLangCode, bool bPersist)
{
    FAftertoneLoc::SetLanguageFromCode(InLangCode);
    if (bPersist)
    {
        FAftertoneLoc::MarkUserExplicitLanguageChange();
        UserPrefs.Language = FAftertoneLoc::GetLanguageCode();
        FAftertoneUserSettingsStore::Save(UserPrefs);
    }
    if (Story)
    {
        Story->RefreshLocalizedState();
    }
    if (bRadioTunerOpen)
    {
        TuneRadio(0.f);
    }
    FocusedPrompt.Empty();
    AcousticPingFeedback.Empty();
    PingReplyLabel.Empty();
    UvScanTitle.Empty();
    for (const TWeakObjectPtr<UWidgetComponent>& WPtr : DiegeticScreenComps)
    {
        if (UWidgetComponent* WC = WPtr.Get())
        {
            WC->RequestRedraw();
        }
    }
    if (HudWidget.IsValid())
    {
        HudWidget->InvalidateLocalizedPanels();
    }
}

bool AAftertoneClinicCharacter::SetCustomActionKey(FName ActionId, FKey NewKey)
{
    if (!UserPrefs.SetBoundKey(ActionId, NewKey))
    {
        if (HudWidget.IsValid())
        {
            HudWidget->PushToast(TEXT("该按键为系统保留键（WASD/Esc/空格/1-6/Alt/F5/F9/鼠标左右键），请选择其他按键"));
        }
        return false;
    }
    PendingRebindAction = NAME_None;
    FAftertoneUserSettingsStore::Save(UserPrefs);
    if (HudWidget.IsValid())
    {
        HudWidget->PushToast(FAftertoneLoc::Fmt(TEXT("键位已更新：[%s]"), *UserPrefs.GetActionKeyShortLabel(ActionId)));
        HudWidget->RebuildDynamicSections();
    }
    return true;
}

void AAftertoneClinicCharacter::BeginListeningForKeyRebind(FName ActionId)
{
    PendingRebindAction = ActionId;
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
}

void AAftertoneClinicCharacter::CancelListeningForKeyRebind()
{
    PendingRebindAction = NAME_None;
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
}

bool AAftertoneClinicCharacter::HandleSettingsRebindKeyPress(const FKey& PressedKey)
{
    if (!bSettingsMenuOpen || PendingRebindAction.IsNone()) return false;
    if (PressedKey == EKeys::Escape)
    {
        CancelListeningForKeyRebind();
        return true;
    }
    SetCustomActionKey(PendingRebindAction, PressedKey);
    return true;
}

void AAftertoneClinicCharacter::ResetAllUserPrefsToDefaults()
{
    PendingRebindAction = NAME_None;
    const FString SavedLang = UserPrefs.Language;
    UserPrefs.ResetDefaults();
    UserPrefs.Language = SavedLang;
    ApplyGraphicsQualityPresetInternal(UserPrefs.GraphicsPreset, false);
    SetWorldFovDeg(UserPrefs.WorldFovDeg, false);
    ApplyAudioVolumesNow();
    if (!bQAScenarioMode)
    {
        int32 PreMode = UserPrefs.WindowMode;
        int32 PreX = UserPrefs.ResolutionX;
        int32 PreY = UserPrefs.ResolutionY;
        FAftertoneUserSettingsStore::QueryActualViewportDisplay(PreMode, PreX, PreY);

        int32 ConfirmedMode = UserPrefs.WindowMode;
        int32 ConfirmedX = UserPrefs.ResolutionX;
        int32 ConfirmedY = UserPrefs.ResolutionY;
        FAftertoneUserSettingsStore::ApplyDisplayModeAndResolution(
            UserPrefs.WindowMode, UserPrefs.ResolutionX, UserPrefs.ResolutionY,
            &ConfirmedMode, &ConfirmedX, &ConfirmedY);
        BeginDisplaySyncWatch(PreMode, PreX, PreY, UserPrefs.WindowMode, UserPrefs.ResolutionX, UserPrefs.ResolutionY, false);
    }
    else
    {
        SyncDisplayPrefsFromActiveViewport();
    }
    FAftertoneUserSettingsStore::Save(UserPrefs);
    if (HudWidget.IsValid())
    {
        HudWidget->PushToast(TEXT("全部设置已恢复默认推荐值"));
        HudWidget->RebuildDynamicSections();
    }
}

void AAftertoneClinicCharacter::ResetKeyBindingsToDefaults()
{
    UserPrefs.ResetKeyBindingsOnly();
    PendingRebindAction = NAME_None;
    FAftertoneUserSettingsStore::Save(UserPrefs);
    if (HudWidget.IsValid())
    {
        HudWidget->PushToast(TEXT("所有自定义键位已恢复默认"));
        HudWidget->RebuildDynamicSections();
    }
}

void AAftertoneClinicCharacter::ReloadUserPrefsFromDisk()
{
    FAftertoneUserSettingsStore::Load(UserPrefs);
    ApplyGraphicsQualityPresetInternal(UserPrefs.GraphicsPreset, false);
    if (Eyes && !bLockFovForABCapture)
    {
        Eyes->SetFieldOfView(UserPrefs.WorldFovDeg);
        Eyes->bEnableFirstPersonFieldOfView = true;
        Eyes->FirstPersonFieldOfView = 58.0f;
    }
    ApplyAudioVolumesNow();
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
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
    bPendingDisplaySync = false;
    bPsoWarmupActive = false;
    PsoWarmupHintText.Empty();
    SetPsoBatchModeSafe(false);
    if (AppActivationDelegateHandle.IsValid() && FSlateApplication::IsInitialized())
    {
        FSlateApplication::Get().OnApplicationActivationStateChanged().Remove(AppActivationDelegateHandle);
        AppActivationDelegateHandle.Reset();
    }
    if (SlateInputDeviceMonitor.IsValid() && FSlateApplication::IsInitialized())
    {
        FSlateApplication::Get().UnregisterInputPreProcessor(SlateInputDeviceMonitor);
        SlateInputDeviceMonitor.Reset();
    }
    ResetTransientGamepadStates();

    GetWorldTimerManager().ClearTimer(OpeningKnockTimer);
    GetWorldTimerManager().ClearTimer(IntroFilmFallbackTimer);
    GetWorldTimerManager().ClearTimer(EndingFilmFallbackTimer);
    GetWorldTimerManager().ClearTimer(CinemaOpenWatchdogTimer);
    GetWorldTimerManager().ClearTimer(ClinicAutoWakeTimer);
    GetWorldTimerManager().ClearTimer(ClinicWakeFallbackTimer);
    GetWorldTimerManager().ClearTimer(NurseryKnockResponseTimer);
    GetWorldTimerManager().ClearTimer(AcousticPingReplyTimer);
    for (FTimerHandle& H : CadenceTimers)
    {
        GetWorldTimerManager().ClearTimer(H);
    }
    CadenceTimers.Empty();

    StopAndResetCinemaPlayback();
    if (VoiceAudio)
    {
        VoiceAudio->OnAudioSingleEnvelopeValue.RemoveAll(this);
        if (VoiceAudio->IsPlaying()) VoiceAudio->Stop();
    }
    if (EndingMediaPlayer)
    {
        EndingMediaPlayer->OnMediaOpened.RemoveAll(this);
        EndingMediaPlayer->OnMediaOpenFailed.RemoveAll(this);
        EndingMediaPlayer->OnEndReached.RemoveAll(this);
        EndingMediaPlayer->Close();
    }
    if (PlatformSub)
    {
        PlatformSub->OnAchievementUnlocked.RemoveAll(this);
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
        Story->OnMajorDecision.RemoveAll(this);
        Story->OnAcousticEcho.RemoveAll(this);
        Story->OnNurseryKnockBeat.RemoveAll(this);
        Story->OnChildRollCallMatched.RemoveAll(this);
        Story->OnCircuitOverloadTrip.RemoveAll(this);
        Story->OnCircuitProbeLug.RemoveAll(this);
    }
    ResetV31Transient();
    SetGameplayMpcScalar(TEXT("SteamMistAlpha"), 0.f);
    SetGameplayMpcScalar(TEXT("PaperTiltReveal"), 0.f);
    DiegeticScreenComps.Empty();
    VentGrateGlowLight.Reset();
    if (AActor* Helper = Phase2HelperActor.Get())
    {
        Helper->Destroy();
    }
    Phase2HelperActor.Reset();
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

    // Permanent ergonomic mouse / trackpad / system bindings
    Input->BindKey(EKeys::RightMouseButton, IE_Pressed, this, &AAftertoneClinicCharacter::HandleToggleEarpiece);
    Input->BindKey(EKeys::MouseScrollUp, IE_Pressed, this, &AAftertoneClinicCharacter::HandleMouseWheelUp);
    Input->BindKey(EKeys::MouseScrollDown, IE_Pressed, this, &AAftertoneClinicCharacter::HandleMouseWheelDown);
    Input->BindKey(EKeys::Escape, IE_Pressed, this, &AAftertoneClinicCharacter::HandleEscapePressed);
    Input->BindKey(EKeys::SpaceBar, IE_Pressed, this, &AAftertoneClinicCharacter::HandleSpacePressed);
    Input->BindKey(EKeys::SpaceBar, IE_Released, this, &AAftertoneClinicCharacter::HandleSpaceReleased);
    Input->BindKey(EKeys::One, IE_Pressed, this, &AAftertoneClinicCharacter::HandleChoice1);
    Input->BindKey(EKeys::Two, IE_Pressed, this, &AAftertoneClinicCharacter::HandleChoice2);
    Input->BindKey(EKeys::Three, IE_Pressed, this, &AAftertoneClinicCharacter::HandleChoice3);
    Input->BindKey(EKeys::Four, IE_Pressed, this, &AAftertoneClinicCharacter::HandleChoice4);
    Input->BindKey(EKeys::Five, IE_Pressed, this, &AAftertoneClinicCharacter::HandleChoice5);
    Input->BindKey(EKeys::Six, IE_Pressed, this, &AAftertoneClinicCharacter::HandleChoice6);
    Input->BindKey(EKeys::LeftMouseButton, IE_Pressed, this, &AAftertoneClinicCharacter::HandleInspectAction);
    Input->BindKey(EKeys::LeftMouseButton, IE_Released, this, &AAftertoneClinicCharacter::HandleLeftMouseReleased);
    Input->BindKey(EKeys::F5, IE_Pressed, this, &AAftertoneClinicCharacter::HandleQuickSave);
    Input->BindKey(EKeys::F9, IE_Pressed, this, &AAftertoneClinicCharacter::HandleQuickLoad);

    // Dynamic persisted keybind dispatch (Interact, Earpiece, Flashlight, UvLamp, RecLamp, PassInspect, Journal, MinimalHud, Crouch, Zoom)
    FInputKeyBinding& AnyPress = Input->BindKey(EKeys::AnyKey, IE_Pressed, this, &AAftertoneClinicCharacter::HandleDynamicKeyPressed);
    AnyPress.bConsumeInput = false;
    FInputKeyBinding& AnyRelease = Input->BindKey(EKeys::AnyKey, IE_Released, this, &AAftertoneClinicCharacter::HandleDynamicKeyReleased);
    AnyRelease.bConsumeInput = false;
}

void AAftertoneClinicCharacter::HandleDynamicKeyPressed(FKey Key)
{
    if (!Key.IsValid()) return;
    if (Key.IsGamepadKey())
    {
        SetActiveInputDevice(EAftertoneInputDevice::Gamepad);
        HandleGamepadButtonPressed(Key);
        return;
    }
    if (!bSuppressMouseDeviceSwitch)
    {
        SetActiveInputDevice(EAftertoneInputDevice::KeyboardMouse);
    }
    if (bSettingsMenuOpen && !PendingRebindAction.IsNone())
    {
        HandleSettingsRebindKeyPress(Key);
        return;
    }
    if (CanSubmitDialogueInput() && Story && Story->GetActiveDialogue().Choices.Num() > 0)
    {
        if (Key == EKeys::Up) { StepSelectedDialogueChoice(-1); return; }
        if (Key == EKeys::Down) { StepSelectedDialogueChoice(+1); return; }
        if (Key == EKeys::Enter) { SubmitSelectedDialogueChoice(); return; }
    }
    if (Key == UserPrefs.GetBoundKey(TEXT("Interact"))) HandlePrimaryInteract();
    else if (Key == UserPrefs.GetBoundKey(TEXT("Earpiece"))) HandleToggleEarpiece();
    else if (Key == UserPrefs.GetBoundKey(TEXT("Flashlight"))) HandleToggleFlashlight();
    else if (Key == UserPrefs.GetBoundKey(TEXT("UvLamp"))) HandleToggleUvLamp();
    else if (Key == UserPrefs.GetBoundKey(TEXT("RecLamp"))) HandleToggleRecLamp();
    else if (Key == UserPrefs.GetBoundKey(TEXT("PassInspect"))) HandleTogglePassInspect();
    else if (Key == UserPrefs.GetBoundKey(TEXT("Journal"))) HandleToggleJournal();
    else if (Key == UserPrefs.GetBoundKey(TEXT("MinimalHud"))) HandleToggleMinimalHud();
    else if (Key == UserPrefs.GetBoundKey(TEXT("Crouch"))) Lower();
    else if (Key == UserPrefs.GetBoundKey(TEXT("Zoom"))) InspectOn();
}

void AAftertoneClinicCharacter::HandleDynamicKeyReleased(FKey Key)
{
    if (!Key.IsValid()) return;
    if (Key.IsGamepadKey())
    {
        HandleGamepadButtonReleased(Key);
        return;
    }
    if (Key == UserPrefs.GetBoundKey(TEXT("Interact"))) HandlePrimaryInteractReleased();
    else if (Key == UserPrefs.GetBoundKey(TEXT("Crouch"))) Rise();
    else if (Key == UserPrefs.GetBoundKey(TEXT("Zoom"))) InspectOff();
}

void AAftertoneClinicCharacter::HandleGamepadButtonPressed(const FKey& Key)
{
    if (IsTravelLocked()) return;
    if (bSettingsMenuOpen && !PendingRebindAction.IsNone())
    {
        CancelListeningForKeyRebind();
        return;
    }

    if (Key == EKeys::Gamepad_FaceButton_Bottom) // A
    {
        if (IsAnyCinemaFilmPlaying())
        {
            if (bIntroFilmPlaying) SkipIntroFilm();
            else SkipEndingFilm();
            return;
        }
        if (CanSubmitDialogueInput() && Story && Story->GetActiveDialogue().Choices.Num() > 0)
        {
            SubmitSelectedDialogueChoice();
            return;
        }
        if (IsPointerUiOpenForGamepad())
        {
            DispatchVirtualCursorClick(true);
            return;
        }
        if (IsInspectingProp())
        {
            HandleInspectAction();
            return;
        }
        if (Story && Story->IsDirect3DInteractiveConsoleOpen())
        {
            HandleSpacePressed();
            return;
        }
        HandlePrimaryInteract();
        return;
    }
    if (Key == EKeys::Gamepad_FaceButton_Right) // B
    {
        if (bSettingsMenuOpen || bPauseMenuOpen || bIntroFilmPlaying || bRadioTunerOpen || IsPhysicalHoldActive())
        {
            HandleEscapePressed();
            return;
        }
        if (bJournalOpen || IsInspectingProp() || (Story && (Story->IsAnyConsoleOpen() || Story->IsEndingActive() || (CanSubmitDialogueInput() && Story->GetActiveDialogue().Choices.Num() == 0))))
        {
            HandleCancelOrBack();
            return;
        }
        Lower();
        return;
    }
    if (Key == EKeys::Gamepad_FaceButton_Left) // X
    {
        HandleToggleFlashlight();
        return;
    }
    if (Key == EKeys::Gamepad_FaceButton_Top) // Y
    {
        HandleToggleUvLamp();
        return;
    }
    if (Key == EKeys::Gamepad_LeftShoulder) // LB
    {
        if (bSettingsMenuOpen)
        {
            SetSettingsActiveTab((SettingsActiveTab + 3) % 4);
            return;
        }
        if (bJournalOpen && HudWidget.IsValid())
        {
            HudWidget->StepJournalTab(-1);
            return;
        }
        HandleToggleEarpiece();
        return;
    }
    if (Key == EKeys::Gamepad_RightShoulder) // RB
    {
        if (bSettingsMenuOpen)
        {
            SetSettingsActiveTab((SettingsActiveTab + 1) % 4);
            return;
        }
        if (bJournalOpen && HudWidget.IsValid())
        {
            HudWidget->StepJournalTab(+1);
            return;
        }
        HandleToggleRecLamp();
        return;
    }
    if (Key == EKeys::Gamepad_LeftTrigger) // LT
    {
        if (bRequireLTNeutral) return;
        bGamepadLTDown = true;
        if (Story && Story->IsVoiceprintOpen())
        {
            Story->VoiceprintShiftOffset(-12.f, true);
            NotifyVoiceprintWheelScrub();
            return;
        }
        InspectOn();
        return;
    }
    if (Key == EKeys::Gamepad_RightTrigger) // RT
    {
        if (bRequireRTNeutral) return;
        bGamepadRTDown = true;
        if (Story && Story->IsVoiceprintOpen())
        {
            Story->VoiceprintShiftOffset(+12.f, true);
            NotifyVoiceprintWheelScrub();
            return;
        }
        if (ActiveInspectProp == EAftertoneInspectProp::CopperSeal)
        {
            ApplyCopperRubDelta(0.10f);
            return;
        }
        HandleInspectAction();
        return;
    }
    if (Key == EKeys::Gamepad_DPad_Up)
    {
        if (CanSubmitDialogueInput() && Story && Story->GetActiveDialogue().Choices.Num() > 0)
        {
            StepSelectedDialogueChoice(-1);
            return;
        }
        if (bRadioTunerOpen)
        {
            TuneRadio(+0.2f);
            return;
        }
        if (IsPointerUiOpenForGamepad())
        {
            SetVirtualCursorNormPos(FVector2D(VirtualCursorNormPos.X, VirtualCursorNormPos.Y - 0.07f), true);
            return;
        }
    }
    if (Key == EKeys::Gamepad_DPad_Down)
    {
        if (CanSubmitDialogueInput() && Story && Story->GetActiveDialogue().Choices.Num() > 0)
        {
            StepSelectedDialogueChoice(+1);
            return;
        }
        if (bRadioTunerOpen)
        {
            TuneRadio(-0.2f);
            return;
        }
        if (IsPointerUiOpenForGamepad())
        {
            SetVirtualCursorNormPos(FVector2D(VirtualCursorNormPos.X, VirtualCursorNormPos.Y + 0.07f), true);
            return;
        }
    }
    if (Key == EKeys::Gamepad_DPad_Left)
    {
        if (Story && Story->IsVoiceprintOpen())
        {
            Story->VoiceprintShiftOffset(-45.f, true);
            NotifyVoiceprintWheelScrub();
            return;
        }
        if (IsInspectingProp())
        {
            InspectTargetRot.Yaw -= 28.f;
            return;
        }
        if (bRadioTunerOpen)
        {
            TuneRadio(-0.2f);
            return;
        }
        if (bSettingsMenuOpen)
        {
            if (SettingsActiveTab == 0) SetGraphicsQualityPreset(FMath::Max(0, GetGraphicsQualityPreset() - 1), false);
            else if (SettingsActiveTab == 1) SetAudioVolumeChannel(0, UserPrefs.MasterVolume - 0.05f, true);
            else if (SettingsActiveTab == 2) SetGamepadSensitivity(UserPrefs.GamepadSensitivity - 0.10f, true);
            if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
            return;
        }
        if (IsPointerUiOpenForGamepad())
        {
            SetVirtualCursorNormPos(FVector2D(VirtualCursorNormPos.X - 0.07f, VirtualCursorNormPos.Y), true);
            return;
        }
    }
    if (Key == EKeys::Gamepad_DPad_Right)
    {
        if (Story && Story->IsVoiceprintOpen())
        {
            Story->VoiceprintShiftOffset(+45.f, true);
            NotifyVoiceprintWheelScrub();
            return;
        }
        if (IsInspectingProp())
        {
            InspectTargetRot.Yaw += 28.f;
            return;
        }
        if (bRadioTunerOpen)
        {
            TuneRadio(+0.2f);
            return;
        }
        if (bSettingsMenuOpen)
        {
            if (SettingsActiveTab == 0) SetGraphicsQualityPreset(FMath::Min(3, GetGraphicsQualityPreset() + 1), false);
            else if (SettingsActiveTab == 1) SetAudioVolumeChannel(0, UserPrefs.MasterVolume + 0.05f, true);
            else if (SettingsActiveTab == 2) SetGamepadSensitivity(UserPrefs.GamepadSensitivity + 0.10f, true);
            if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
            return;
        }
        if (IsPointerUiOpenForGamepad())
        {
            SetVirtualCursorNormPos(FVector2D(VirtualCursorNormPos.X + 0.07f, VirtualCursorNormPos.Y), true);
            return;
        }
    }
    if (Key == EKeys::Gamepad_Special_Left) // View / Back
    {
        HandleToggleJournal();
        return;
    }
    if (Key == EKeys::Gamepad_Special_Right) // Menu / Start
    {
        HandleEscapePressed();
        return;
    }
    if (Key == EKeys::Gamepad_LeftThumbstick) // L3
    {
        HandleTogglePassInspect();
        return;
    }
    if (Key == EKeys::Gamepad_RightThumbstick) // R3
    {
        HandleToggleMinimalHud();
        return;
    }
}

void AAftertoneClinicCharacter::HandleGamepadButtonReleased(const FKey& Key)
{
    if (Key == EKeys::Gamepad_FaceButton_Bottom) // A
    {
        if (bVirtualCursorLeftDown)
        {
            DispatchVirtualCursorClick(false);
        }
        if (Story && Story->IsDirect3DInteractiveConsoleOpen())
        {
            HandleSpaceReleased();
        }
        HandlePrimaryInteractReleased();
        return;
    }
    if (Key == EKeys::Gamepad_FaceButton_Right) // B
    {
        Rise();
        return;
    }
    if (Key == EKeys::Gamepad_LeftTrigger) // LT
    {
        bGamepadLTDown = false;
        bRequireLTNeutral = false;
        InspectOff();
        return;
    }
    if (Key == EKeys::Gamepad_RightTrigger) // RT
    {
        bGamepadRTDown = false;
        bRequireRTNeutral = false;
        HandleLeftMouseReleased();
        return;
    }
}

void AAftertoneClinicCharacter::UpdateGamepadSystems(float DeltaSeconds)
{
    if (bV23PreviewMode || (Story && Story->IsWalkthroughActive()) || IsTravelLocked()) return;
    APlayerController* PC = Cast<APlayerController>(GetController());
    if (!PC && !bQAOverrideGamepadSticks) return;

    const float RawLX = bQAOverrideGamepadSticks ? QAGamepadLeftStick.X : PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftX);
    const float RawLY = bQAOverrideGamepadSticks ? QAGamepadLeftStick.Y : PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftY);
    const float RawRX = bQAOverrideGamepadSticks ? QAGamepadRightStick.X : PC->GetInputAnalogKeyState(EKeys::Gamepad_RightX);
    const float RawRY = bQAOverrideGamepadSticks ? QAGamepadRightStick.Y : PC->GetInputAnalogKeyState(EKeys::Gamepad_RightY);
    const float RawLT = PC ? PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftTriggerAxis) : 0.f;
    const float RawRT = PC ? PC->GetInputAnalogKeyState(EKeys::Gamepad_RightTriggerAxis) : 0.f;
    if (bRequireLTNeutral && RawLT <= 0.15f && (!PC || !PC->IsInputKeyDown(EKeys::Gamepad_LeftTrigger)))
    {
        bRequireLTNeutral = false;
    }
    if (bRequireRTNeutral && RawRT <= 0.15f && (!PC || !PC->IsInputKeyDown(EKeys::Gamepad_RightTrigger)))
    {
        bRequireRTNeutral = false;
    }

    auto ApplyRadialDeadzone = [](float X, float Y, float Deadzone) -> FVector2D
    {
        const FVector2D Vec(X, Y);
        const float Mag = Vec.Size();
        if (Mag <= Deadzone) return FVector2D::ZeroVector;
        const float Rescaled = FMath::Clamp((Mag - Deadzone) / FMath::Max(0.01f, 1.0f - Deadzone), 0.f, 1.f);
        return (Vec / Mag) * Rescaled;
    };

    const FVector2D LeftStick = ApplyRadialDeadzone(RawLX, RawLY, 0.15f);
    const FVector2D RightStick = ApplyRadialDeadzone(RawRX, RawRY, 0.16f);

    if (!LeftStick.IsNearlyZero() || !RightStick.IsNearlyZero()
        || (!bRequireLTNeutral && RawLT > 0.25f)
        || (!bRequireRTNeutral && RawRT > 0.25f))
    {
        SetActiveInputDevice(EAftertoneInputDevice::Gamepad);
    }

    const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.10f);
    const float Sens = FMath::Clamp(UserPrefs.GamepadSensitivity, 0.30f, 2.50f);

    const bool bPointerNow = IsPointerUiOpenForGamepad();
    if (bWasPointerUiForGamepad && !bPointerNow)
    {
        ResetTransientGamepadStates();
    }
    bWasPointerUiForGamepad = bPointerNow;

    if (bPointerNow)
    {
        if (!LeftStick.IsNearlyZero())
        {
            const float CursorSpeedNorm = FMath::Lerp(0.42f, 0.92f, (Sens - 0.30f) / 2.20f);
            FVector2D NextNorm = VirtualCursorNormPos;
            NextNorm.X += LeftStick.X * CursorSpeedNorm * Dt;
            NextNorm.Y -= LeftStick.Y * CursorSpeedNorm * Dt;
            SetVirtualCursorNormPos(NextNorm, true);
        }
        if (Story && Story->IsVoiceprintOpen())
        {
            if (FMath::Abs(RightStick.X) > 0.05f)
            {
                Story->VoiceprintShiftOffset(RightStick.X * 190.f * Dt, true);
                NotifyVoiceprintWheelScrub();
            }
            else if (!bRequireLTNeutral && (bGamepadLTDown || RawLT > 0.35f))
            {
                Story->VoiceprintShiftOffset(-75.f * Dt, true);
                NotifyVoiceprintWheelScrub();
            }
            else if (!bRequireRTNeutral && (bGamepadRTDown || RawRT > 0.35f))
            {
                Story->VoiceprintShiftOffset(+75.f * Dt, true);
                NotifyVoiceprintWheelScrub();
            }
        }
        return;
    }

    if (IsInspectingProp())
    {
        const FVector2D RotStick = !RightStick.IsNearlyZero() ? RightStick : LeftStick;
        if (!RotStick.IsNearlyZero())
        {
            InspectTargetRot.Yaw += RotStick.X * 135.f * Dt;
            InspectTargetRot.Pitch = FMath::Clamp(InspectTargetRot.Pitch + RotStick.Y * 95.f * Dt, -68.f, 68.f);
        }
        if (ActiveInspectProp == EAftertoneInspectProp::CopperSeal)
        {
            if (!bRequireRTNeutral && (bGamepadRTDown || RawRT > 0.35f))
            {
                ApplyCopperRubDelta(Dt * 0.52f);
            }
            else if (RightStick.Size() > 0.10f)
            {
                ApplyCopperRubDelta(RightStick.Size() * Dt * 0.45f);
            }
        }
        return;
    }

    if (bRadioTunerOpen)
    {
        if (FMath::Abs(LeftStick.X) > 0.05f)
        {
            TuneRadio(LeftStick.X * 2.4f * Dt);
        }
        else if (FMath::Abs(RightStick.X) > 0.05f)
        {
            TuneRadio(RightStick.X * 1.4f * Dt);
        }
        return;
    }

    if (!LeftStick.IsNearlyZero())
    {
        Forward(LeftStick.Y);
        Strafe(LeftStick.X);
    }
    if (!RightStick.IsNearlyZero())
    {
        bSoftCameraAimActive = false;
        const float Mag = RightStick.Size();
        const float CurvedMag = FMath::Pow(Mag, 1.35f);
        const FVector2D Curved = (RightStick / Mag) * CurvedMag;
        const float InvSign = UserPrefs.bInvertY ? -1.f : 1.f;
        AddControllerYawInput(Curved.X * 62.f * Sens * Dt);
        AddControllerPitchInput(-Curved.Y * 44.f * Sens * InvSign * Dt);
        FPSwayOffset.X = FMath::Clamp(FPSwayOffset.X - Curved.X * 1.1f * Dt * 60.f, -3.2f, 3.2f);
        FPSwayOffset.Y = FMath::Clamp(FPSwayOffset.Y - Curved.Y * 0.8f * Dt * 60.f, -2.4f, 2.4f);
    }
}

bool AAftertoneClinicCharacter::CanSubmitDialogueInput() const
{
    return !IsTravelLocked()
        && !IsSystemOverlayActive()
        && !IsInspectingProp()
        && !bJournalOpen
        && !bRadioTunerOpen
        && Story != nullptr
        && Story->HasActiveDialogue()
        && !Story->IsAnyConsoleOpen()
        && !Story->IsEndingActive();
}

bool AAftertoneClinicCharacter::CanUseWorldInteraction() const
{
    return !IsTravelLocked()
        && !IsSystemOverlayActive()
        && !IsInspectingProp()
        && !bJournalOpen
        && !bRadioTunerOpen
        && (!Story || (!Story->IsPointerConsoleOpen() && !Story->IsEndingActive()));
}

void AAftertoneClinicCharacter::SubmitChoiceFromUI(FName ChoiceId)
{
    if (!CanSubmitDialogueInput() || !Story) return;
    if (ChoiceId == TEXT("promise")) PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_rec_click"), 0.85f);

    // Phase 1B S2: Route irreversible major ship decisions into physical 3D Hold-to-Commit (walkthrough calls Story->SelectChoice directly!)
    if (!Story->IsWalkthroughActive())
    {
        if (ChoiceId == TEXT("medical") || ChoiceId == TEXT("relay"))
        {
            Story->DismissDialogue(true);
            BeginArmedPhysicalHold(EAftertoneHoldKind::DistributorFuse, TEXT("distributor"), ChoiceId, FVector(128.f, 20.f, 148.f));
            return;
        }
        if (ChoiceId == TEXT("well") || ChoiceId == TEXT("nursery"))
        {
            Story->DismissDialogue(true);
            BeginArmedPhysicalHold(EAftertoneHoldKind::DiverterLever, TEXT("diverter"), ChoiceId, FVector(-300.f, 316.f, 152.f));
            return;
        }
        if (ChoiceId == TEXT("nurseryAim") || ChoiceId == TEXT("wellAim"))
        {
            Story->DismissDialogue(true);
            const FVector ShipAim(3260.f, (ChoiceId == TEXT("nurseryAim")) ? 980.f : -1240.f, 215.f);
            BeginArmedPhysicalHold(EAftertoneHoldKind::BeaconLever, TEXT("beacon"), ChoiceId, ShipAim);
            return;
        }
        if (ChoiceId == TEXT("public") || ChoiceId == TEXT("redact"))
        {
            Story->DismissDialogue(true);
            BeginArmedPhysicalHold(EAftertoneHoldKind::DishBroadcast, TEXT("dish"), ChoiceId, FVector(1850.f, 60.f, 175.f));
            return;
        }
    }

    Story->SelectChoice(ChoiceId);
}

void AAftertoneClinicCharacter::Lower()
{
    if (!CanUseWorldInteraction()) return;
    if (Story && Story->IsBlockingDialogueActive()) return;
    if (IsPhysicalHoldActive() || (Story && Story->IsDirect3DInteractiveConsoleOpen())) return;
    Crouch();
}

void AAftertoneClinicCharacter::InspectOn()
{
    if (!CanUseWorldInteraction()) return;
    if (Story && Story->IsBlockingDialogueActive()) return;
    bZoomInspect = true;
}

void AAftertoneClinicCharacter::Forward(float Value)
{
    if (Story && Story->IsWalkthroughActive()) return;
    if (bRadioTunerOpen) return;
    const bool bChoiceLock = (Story && Story->HasActiveDialogue() && Story->GetActiveDialogue().Choices.Num() > 0);
    const bool bHoldOrDirectLock = HoldHud.bHolding || (Story && Story->IsDirect3DInteractiveConsoleOpen());
    if (CanUseWorldInteraction() && !bChoiceLock && !bHoldOrDirectLock && FMath::Abs(Value) > KINDA_SMALL_NUMBER)
    {
        if (HoldHud.bArmed && !HoldHud.bHolding)
        {
            CancelPhysicalHold(false);
        }
        AddMovementInput(GetActorForwardVector(), Value);
    }
}

void AAftertoneClinicCharacter::Strafe(float Value)
{
    StrafeInputAxis = 0.f;
    if (Story && Story->IsWalkthroughActive()) return;
    if (bRadioTunerOpen)
    {
        if (!IsSystemOverlayActive() && !IsTravelLocked() && FMath::Abs(Value) > KINDA_SMALL_NUMBER)
        {
            const float Dt = GetWorld() ? FMath::Clamp(GetWorld()->GetDeltaSeconds(), 0.001f, 0.05f) : 0.016f;
            TuneRadio(Value * 8.4f * Dt);
        }
        return;
    }
    if (Story && Story->IsVoiceprintOpen())
    {
        if (!IsSystemOverlayActive() && !IsTravelLocked() && FMath::Abs(Value) > KINDA_SMALL_NUMBER)
        {
            const float Dt = GetWorld() ? FMath::Clamp(GetWorld()->GetDeltaSeconds(), 0.001f, 0.05f) : 0.016f;
            Story->VoiceprintShiftOffset(Value * 320.0f * Dt);
            if (VoiceprintScrubSfxCooldown <= 0.f)
            {
                VoiceprintScrubSfxCooldown = 0.22f;
                PlayOneShotSfx(TEXT("/Game/Audio/M4/SFX/sfx_tape_reel"), 0.25f);
            }
        }
        return;
    }
    if (ActiveInspectProp == EAftertoneInspectProp::CopperSeal)
    {
        if (!IsSystemOverlayActive() && !IsTravelLocked() && FMath::Abs(Value) > KINDA_SMALL_NUMBER)
        {
            const float Dt = GetWorld() ? FMath::Clamp(GetWorld()->GetDeltaSeconds(), 0.001f, 0.05f) : 0.016f;
            InspectTargetRot.Yaw += Value * 132.0f * Dt;
            ApplyCopperRubDelta(FMath::Abs(Value) * 1.08f * Dt);
        }
        return;
    }
    const bool bChoiceLock = (Story && Story->HasActiveDialogue() && Story->GetActiveDialogue().Choices.Num() > 0);
    const bool bHoldOrDirectLock = HoldHud.bHolding || (Story && Story->IsDirect3DInteractiveConsoleOpen());
    if (CanUseWorldInteraction() && !bChoiceLock && !bHoldOrDirectLock && FMath::Abs(Value) > KINDA_SMALL_NUMBER)
    {
        if (HoldHud.bArmed && !HoldHud.bHolding)
        {
            CancelPhysicalHold(false);
        }
        StrafeInputAxis = FMath::Clamp(Value, -1.f, 1.f);
        AddMovementInput(GetActorRightVector(), Value);
    }
}

void AAftertoneClinicCharacter::TurnInput(float Value)
{
    if (!bQAInjectingInput && (bV23PreviewMode || (Story && Story->IsWalkthroughActive()))) return;
    if (IsSystemOverlayActive() || IsTravelLocked()) return;
    if (!bQAInjectingInput && !bSuppressMouseDeviceSwitch && FMath::Abs(Value) > 0.08f)
    {
        SetActiveInputDevice(EAftertoneInputDevice::KeyboardMouse);
    }
    const float ScaledVal = bQAInjectingInput ? Value : (Value * UserPrefs.MouseSensitivity);
    if (FMath::Abs(ScaledVal) > 0.12f)
    {
        bSoftCameraAimActive = false;
    }
    if (IsInspectingProp())
    {
        InspectTargetRot.Yaw += ScaledVal * 4.5f;
        if (ActiveInspectProp == EAftertoneInspectProp::CopperSeal && FMath::Abs(ScaledVal) > 0.04f)
        {
            ApplyCopperRubDelta(FMath::Abs(ScaledVal) * 0.018f);
        }
        return;
    }
    const bool bModal = bJournalOpen || (Story && (Story->IsPointerConsoleOpen() || Story->IsEndingActive()));
    if (!bModal)
    {
        AddControllerYawInput(ScaledVal);
        FPSwayOffset.X = FMath::Clamp(FPSwayOffset.X - ScaledVal * 0.55f, -3.2f, 3.2f);
    }
}

void AAftertoneClinicCharacter::LookInput(float Value)
{
    if (bV23PreviewMode || (Story && Story->IsWalkthroughActive())) return;
    if (IsSystemOverlayActive() || IsTravelLocked()) return;
    if (!bSuppressMouseDeviceSwitch && FMath::Abs(Value) > 0.08f)
    {
        SetActiveInputDevice(EAftertoneInputDevice::KeyboardMouse);
    }
    const float InvSign = UserPrefs.bInvertY ? -1.f : 1.f;
    const float ScaledVal = Value * UserPrefs.MouseSensitivity * InvSign;
    if (FMath::Abs(ScaledVal) > 0.12f)
    {
        bSoftCameraAimActive = false;
    }
    if (IsInspectingProp())
    {
        InspectTargetRot.Pitch = FMath::Clamp(InspectTargetRot.Pitch + ScaledVal * 3.8f, -68.f, 68.f);
        return;
    }
    const bool bModal = bJournalOpen || (Story && (Story->IsPointerConsoleOpen() || Story->IsEndingActive()));
    if (!bModal)
    {
        AddControllerPitchInput(ScaledVal);
        FPSwayOffset.Y = FMath::Clamp(FPSwayOffset.Y + ScaledVal * 0.45f, -2.4f, 2.4f);
    }
}

void AAftertoneClinicCharacter::HandlePrimaryInteract()
{
    if (IsTravelLocked() || IsSystemOverlayActive() || bJournalOpen || bRadioTunerOpen || (Story && (Story->IsPointerConsoleOpen() || Story->IsEndingActive())))
    {
        return;
    }
    if (Story && Story->IsDirect3DInteractiveConsoleOpen())
    {
        return;
    }
    if (IsInspectingProp())
    {
        ClosePropInspect();
        return;
    }
    // Phase 1B S2: If an irreversible hold or armed breaker/winch is active, holding [E] engages it immediately!
    if (HoldHud.bArmed && HoldHud.Kind != EAftertoneHoldKind::None)
    {
        HoldHud.bHolding = true;
        HoldInputSource = 1;
        if (HoldHud.Kind == EAftertoneHoldKind::DistributorFuse || HoldHud.Kind == EAftertoneHoldKind::LiftBreaker)
        {
            PlayFPAction(TEXT("press"), 1.6f);
            PlayOneShotSfx(TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"), 0.70f);
        }
        else if (HoldHud.Kind == EAftertoneHoldKind::WinchHoist)
        {
            PlayFPAction(TEXT("valve"), 1.2f);
            PlayOneShotSfx(TEXT("/Game/Audio/M3/SFX/sfx_winch_hoist"), 0.55f);
        }
        else if (HoldHud.Kind == EAftertoneHoldKind::PumpValve)
        {
            PlayOneShotSfx(TEXT("/Game/Audio/M3/SFX/sfx_hyd_valve"), 0.72f);
        }
        else if (HoldHud.Kind == EAftertoneHoldKind::DishBroadcast)
        {
            PlayOneShotSfx(TEXT("/Game/Audio/M4/SFX/sfx_rf_sample"), 0.65f);
        }
        else
        {
            PlayFPAction(TEXT("press"), 1.6f);
            PlayOneShotSfx(TEXT("/Game/V23/Audio/sfx_hand_rustle"), 0.55f);
        }
        return;
    }

    if (Story && Story->HasActiveDialogue())
    {
        if (Story->GetActiveDialogue().Choices.Num() == 0)
        {
            const bool bWasNonBlocking = Story->IsNonBlockingDialogueActive();
            Story->DismissDialogue();
            // Firewatch fluidity: if aimed at an interactable during non-blocking commentary (or at a doorway), fire immediately!
            if (FocusedActor.IsValid() && (bWasNonBlocking || FocusedActor->bIsDoor))
            {
                // Fall through into normal interactable dispatch below
            }
            else
            {
                return;
            }
        }
        else
        {
            return;
        }
    }

    // Phase 2 A2: In-world 3D nursery child roll-call (works smoothly alongside [Z] zoom!)
    if (FocusedNurseryChildIdx >= 0 && Story && !Story->IsWalkthroughActive())
    {
        PlayFPAction(TEXT("press"), 0.55f);
        if (FocusedNurseryChildIdx == 0 && Story->GetDeductionFieldCallName(0) == 0)
        {
            ActiveHeroSpeakerTag = TEXT("Cast_XiaoSui_Garden");
            HeroSpeechTimer = 3.5f;
            Story->OpenDeductionConsole();
        }
        else
        {
            Story->DeductionCallChildIn3D(FocusedNurseryChildIdx);
        }
        return;
    }

    // v3.1: In-world interactive toys (lights, hinged doors, FM radio, nursery plant mist)
    if (FocusedToyIdx >= 0 && !(Story && Story->IsWalkthroughActive()))
    {
        PlayFPAction(TEXT("press"), 0.55f);
        InteractV31Toy(FocusedToyIdx);
        return;
    }

    if (FocusedActor.IsValid())
    {
        const FName Id = FocusedActor->InteractId;
        const bool bIsValve = Id.ToString().StartsWith(TEXT("valve_"));

        // Phase 1B S2 + v3.1: Physical 3D Hold-to-Crank Pump Valves with 7.7s intermittent high-pressure burst window!
        if (bIsValve && Story && !Story->IsWalkthroughActive())
        {
            const int32 VIdx = FCString::Atoi(*Id.ToString().Right(1));
            if (!Story->IsPumpValveFixed(VIdx) && (VIdx == 0 || VIdx == 2))
            {
                const int32 SteamIdx = (VIdx == 0) ? 0 : 1;
                bool bBurst = false, bWarn = false;
                if (GetWorld() && GetPumpValveHazardPhase(SteamIdx, GetWorld()->GetTimeSeconds(), bBurst, bWarn) && bBurst)
                {
                    const FVector SLoc = SteamValveActors[SteamIdx].IsValid() ? SteamValveActors[SteamIdx]->GetActorLocation() : FocusedActor->GetActorLocation();
                    ApplyPumpValveSteamBlast(SteamIdx, SLoc);
                    return;
                }
                BeginArmedPhysicalHold(EAftertoneHoldKind::PumpValve, Id, NAME_None, FocusedActor->GetActorLocation());
                HoldValveIdx = VIdx;
                ValveLastVisualDeg = 0.f;
                HoldHud.bHolding = true;
                HoldInputSource = 1;
                PlayOneShotSfx(TEXT("/Game/Audio/M3/SFX/sfx_hyd_valve"), 0.72f);
                return;
            }
        }

        // Phase 1B S2: Physical 3D Tension-Controlled Winch Hoist for Liang Qiu (8.5s!)
        if (Id == TEXT("winch") && Story && !Story->IsWalkthroughActive()
            && Story->HasFlag(TEXT("well")) && Story->HasFlag(TEXT("line")) && !Story->HasFlag(TEXT("rescuedLiang")))
        {
            BeginArmedPhysicalHold(EAftertoneHoldKind::WinchHoist, Id, NAME_None, FVector(-480.f, -90.f, 118.f));
            HoldHud.bHolding = true;
            HoldInputSource = 1;
            PlayFPAction(TEXT("valve"), 1.2f);
            PlayOneShotSfx(TEXT("/Game/Audio/M3/SFX/sfx_winch_hoist"), 0.55f);
            return;
        }

        // Phase 1B S2: Physical 3D 48V Main Breaker Throw once PWR/06 load shedding is armed!
        if (Id == TEXT("bus") && Story && !Story->IsWalkthroughActive() && Story->IsCircuitBreakerArmed())
        {
            BeginArmedPhysicalHold(EAftertoneHoldKind::LiftBreaker, Id, NAME_None, FVector(-490.f, -35.f, 125.f));
            HoldHud.bHolding = true;
            HoldInputSource = 1;
            PlayFPAction(TEXT("press"), 1.6f);
            PlayOneShotSfx(TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"), 0.72f);
            return;
        }

        if (!bIsValve)
        {
            PlayFPAction(TEXT("press"), 0.78f);
            PlayOneShotSfx(TEXT("/Game/V23/Audio/sfx_hand_rustle"), 0.40f);
        }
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

void AAftertoneClinicCharacter::HandlePrimaryInteractReleased()
{
    if (HoldHud.bHolding && HoldInputSource == 1)
    {
        HoldHud.bHolding = false;
        HoldInputSource = 0;
        if (HoldHud.Kind == EAftertoneHoldKind::PumpValve && HoldHud.Progress < 0.98f && HoldHud.Progress > 0.06f)
        {
            // Back-pressure kicks wheel back half a turn with steam hiss!
            HoldHud.Progress = FMath::Max(0.f, HoldHud.Progress - 0.30f);
            PlayOneShotSfx(TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss"), 0.72f);
            AddCameraShake(0.18f);
            HoldHud.StatusHint = TEXT("高压蒸汽将手轮顶回半圈！请稳住长按 [E] 一次拧死");
            if (HoldHud.Progress <= 0.02f)
            {
                CancelPhysicalHold(false);
            }
        }
        else if (HoldHud.Kind == EAftertoneHoldKind::DistributorFuse
            || HoldHud.Kind == EAftertoneHoldKind::DiverterLever
            || HoldHud.Kind == EAftertoneHoldKind::BeaconLever
            || HoldHud.Kind == EAftertoneHoldKind::DishBroadcast
            || HoldHud.Kind == EAftertoneHoldKind::LiftBreaker)
        {
            if (HoldHud.Progress < 0.98f)
            {
                HoldHud.StatusHint = TEXT("已松手泄压——可继续按住 [E / 空格] 提交，或按 [Esc] 取消");
            }
        }
    }
}

void AAftertoneClinicCharacter::HandleLeftMouseReleased()
{
    if (!Story) return;
    if (Story->IsResonanceOpen() && Story->GetResonanceState().bManualKnockStage && Story->GetResonanceState().bKnockHolding)
    {
        PlayFPAction(TEXT("press"), 0.48f);
        AddCameraShake(Story->GetResonanceState().KnockHoldSec >= 0.32f ? 0.14f : 0.08f);
        Story->ResonanceKnockRelease(2);
    }
    if (Story->IsPipeOpen() && Story->GetPipeState().bGasSafeLocked && Story->GetPipeState().bKnockHolding)
    {
        PlayFPAction(TEXT("press"), 0.48f);
        AddCameraShake(Story->GetPipeState().KnockHoldSec >= 0.32f ? 0.14f : 0.08f);
        Story->PipeKnockRelease(2);
    }
    if (Story->IsMorseLampOpen() && Story->GetMorseLampState().bHoldingShutter)
    {
        Story->MorseLampRelease(2);
    }
    if (Story->IsLampOpen() && Story->GetLampState().bHoldingShutter)
    {
        Story->LampShutterRelease(2);
    }
}

void AAftertoneClinicCharacter::StartCenYaoAwakening()
{
    GetWorldTimerManager().ClearTimer(ClinicAutoWakeTimer);
    if (bWakeTriggered) return;
    bWakeTriggered = true;
    WtWakeAudioLoggedMask = 0;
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
        // Exact v4.0 re-voiced Cen Yao 48kHz living-acting & lip-sync ranges (matches Scripts/rebuild_v40_cenyao_lipsync.py 1:1!)
        if (FaceClipName == TEXT("meet")) { StartFr = 648; EndFr = 1044; }
        else if (FaceClipName == TEXT("promise")) { StartFr = 1068; EndFr = 1400; }
        else if (FaceClipName == TEXT("record")) { StartFr = 1424; EndFr = 1752; }
        else if (FaceClipName == TEXT("confide")) { StartFr = 1776; EndFr = 2016; }
        else if (FaceClipName == TEXT("testimony")) { StartFr = 2040; EndFr = 2230; }
        else if (FaceClipName == TEXT("line")) { StartFr = 2254; EndFr = 2444; }
        else if (FaceClipName == TEXT("shoes")) { StartFr = 2468; EndFr = 2710; }
        if (StartFr >= 0)
        {
            if (VoiceAudio && VoiceAudio->IsPlaying()) VoiceAudio->Stop();
            JumpMasterToRange(StartFr, EndFr, false, true);
            return;
        }
    }

    if (USoundBase* Voice = LoadObject<USoundBase>(nullptr, *VoiceAssetPath))
    {
        if (bIsMedicalLowerLevel)
        {
            const FString Lower = VoiceAssetPath.ToLower();
            if (Lower.Contains(TEXT("liang")))
            {
                const bool bInGarden = Story && Story->HasFlag(TEXT("resonance"));
                ActiveHeroSpeakerTag = bInGarden ? TEXT("Cast_LiangQiu_Garden") : TEXT("Cast_LiangQiu_Pumps");
                HeroSpeechTimer = FMath::Max(Voice->GetDuration(), 3.5f);
            }
            else if (Lower.Contains(TEXT("xiaosui")) || Lower.Contains(TEXT("kid")))
            {
                ActiveHeroSpeakerTag = TEXT("Cast_XiaoSui_Garden");
                HeroSpeechTimer = FMath::Max(Voice->GetDuration(), 3.5f);
            }
            else
            {
                ActiveHeroSpeakerTag = NAME_None;
                HeroSpeechTimer = 0.f;
            }
        }
        if (VoiceAudio)
        {
            bCinemaVoiceActive = false;
            VoiceAudio->SetPaused(false);
            if (VoiceAudio->IsPlaying()) VoiceAudio->Stop();
            VoiceAudio->SetSound(Voice);
            CurrentVoiceBaseVol = 1.0f;
            VoiceAudio->SetVolumeMultiplier(CurrentVoiceBaseVol * GetEffectiveVoiceGain());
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
    if (bIsClinicLevel && bInSeatedIdle && bPlayingSpeechFace && ActiveCenYaoPlayer)
    {
        JumpMasterToRange(504, 624, true, false);
    }
    if (Story && Story->IsWalkthroughActive())
    {
        Story->LogWalkthroughAudio(TEXT("__stop_voice__"), 0.f);
    }
}

void AAftertoneClinicCharacter::HandleValveTurned(int32 ValveIdx)
{
    if (PumpValveSpinRemaining.IsValidIndex(ValveIdx))
    {
        PumpValveSpinRemaining[ValveIdx] += 360.f;
    }
    PlayFPAction(TEXT("valve"), 1.18f);
    PlayOneShotSfx(TEXT("/Game/V23/Audio/sfx_hand_rustle"), 0.55f);
    AddCameraShake(0.24f);
}

void AAftertoneClinicCharacter::HandleVentTeleport(bool bEnteringVent)
{
    PlayOneShotSfx(bEnteringVent ? TEXT("/Game/Audio/SFX/sfx_door_unlock") : TEXT("/Game/V23/Audio/sfx_airlock_seal"), 0.72f);
    PlayOneShotSfx(TEXT("/Game/V23/Audio/sfx_hand_rustle"), 0.60f);
    AddCameraShake(0.26f);
    if (!(Story && Story->IsWalkthroughActive()))
    {
        CrouchSettlePitchDeg = bEnteringVent ? -4.2f : 3.2f;
    }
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

void AAftertoneClinicCharacter::HandleMajorDecision(FName DecisionId)
{
    EmotionalBreathTimer = 2.6f;
    if (DecisionId == TEXT("medical") || DecisionId == TEXT("relay") || DecisionId == TEXT("well") || DecisionId == TEXT("nursery"))
    {
        AddCameraShake(0.14f);
    }
}

void AAftertoneClinicCharacter::OnRequestTravel(FName TargetMapName)
{
    if (IsTravelLocked()) return;
    ResetTransientGamepadStates();

    GetWorldTimerManager().ClearTimer(ClinicAutoWakeTimer);
    GetWorldTimerManager().ClearTimer(ClinicWakeFallbackTimer);
    if (ActiveCenYaoPlayer) ActiveCenYaoPlayer->Pause();
    StopAndResetCinemaPlayback();
    bIntroFilmPlaying = false;
    InteractiveTravelWatchdogSec = 0.f;

    // CLI walkthrough remains instant; interactive play uses physical airlock seal & pressure-equalization sequence!
    if ((Story && Story->IsWalkthroughActive()) || bV23PreviewMode)
    {
        bTravelCommitted = true;
        UGameplayStatics::OpenLevel(this, TargetMapName);
        return;
    }

    bAirlockTransitionOut = true;
    bAirlockTransitionIn = false;
    PendingTravelMap = TargetMapName;

    const FString M = TargetMapName.ToString();
    if (M.Contains(TEXT("Clinic"))) AirlockStatusText = TEXT("正在泄压闭锁气闸 · 前往 低温诊疗室");
    else if (M.Contains(TEXT("Medical"))) AirlockStatusText = TEXT("正在泄压闭锁气闸 · 前往 下层医疗区与潮汐泵房");
    else if (M.Contains(TEXT("Relay"))) AirlockStatusText = TEXT("正在泄压闭锁气闸 · 前往 上层中继区与货运升降井");
    else AirlockStatusText = TEXT("正在泄压闭锁气闸 · 返回 望潮号公共通道");

    PlayOneShotSfx(TEXT("/Game/V23/Audio/sfx_airlock_seal"), 0.85f);
    AddCameraShake(0.36f);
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
    if (AmbientVentAudio.IsValid()) AmbientVentAudio->SetVolumeMultiplier(0.15f * GetEffectiveSfxGain());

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
        OpenCinemaMovieWithFallback(MoviePath, Report.EndingId.ToString(), 52.0f, false);
    }
    else
    {
        // Graceful fallback if video file unavailable -> show arrival report after brief launch beat
        GetWorldTimerManager().SetTimer(EndingFilmFallbackTimer, this, &AAftertoneClinicCharacter::HandleEndingMediaEnded, 3.0f, false);
    }
    UpdateCursorMode();
}

bool AAftertoneClinicCharacter::IsAnyCinemaFilmPlaying() const
{
    return bIntroFilmPlaying || (Story && Story->IsEndingActive() && Story->GetEndingReport().bPlayingFilm);
}

float AAftertoneClinicCharacter::GetActiveCinemaPlaybackTimeSec() const
{
    if (CinemaDebugTimeOverrideSec >= 0.f)
    {
        return CinemaDebugTimeOverrideSec;
    }
    if (!bCinemaTracksStarted)
    {
        return 0.f;
    }
    if (!bCinemaPaused && EndingMediaPlayer && EndingMediaPlayer->IsPlaying())
    {
        const float MediaSec = static_cast<float>(EndingMediaPlayer->GetTime().GetTotalSeconds());
        if (MediaSec > 0.01f)
        {
            return MediaSec;
        }
    }
    return CinemaMonotonicSec;
}

float AAftertoneClinicCharacter::GetCinemaBgmEffectiveVolume() const
{
    return CinemaBgmAudio ? CinemaBgmAudio->VolumeMultiplier : 0.f;
}

float AAftertoneClinicCharacter::GetCinemaSfxEffectiveVolume() const
{
    return CinemaSfxAudio ? CinemaSfxAudio->VolumeMultiplier : 0.f;
}

float AAftertoneClinicCharacter::GetCinemaVoEffectiveVolume() const
{
    return VoiceAudio ? VoiceAudio->VolumeMultiplier : 0.f;
}

bool AAftertoneClinicCharacter::ShouldPauseCinemaPlayback() const
{
    const bool bFocusLossPause = (!bAppWindowActive && !bQAScenarioMode && !FApp::IsUnattended()
        && !(Story && Story->IsWalkthroughActive()));
    return bPauseMenuOpen || bSettingsMenuOpen || UGameplayStatics::IsGamePaused(this) || bFocusLossPause;
}

void AAftertoneClinicCharacter::SetCinemaPaused(bool bPaused)
{
    bCinemaPausedRequested = bPaused;
    SyncCinemaPauseState(bCinemaPausedRequested || ShouldPauseCinemaPlayback());
}

void AAftertoneClinicCharacter::SyncCinemaPauseState(bool bShouldPause, bool bForceApply)
{
    if (!IsAnyCinemaFilmPlaying())
    {
        bCinemaPaused = false;
        return;
    }
    if (!bForceApply && bCinemaPaused == bShouldPause)
    {
        return;
    }
    bCinemaPaused = bShouldPause;

    if (EndingMediaPlayer)
    {
        if (bShouldPause)
        {
            if (EndingMediaPlayer->IsPlaying())
            {
                EndingMediaPlayer->Pause();
            }
        }
        else if (bCinemaTracksPendingStart)
        {
            // First unpause after paused-open: start video and all bound audio stems cleanly on the same frame (zero first-frame leak!).
            EndingMediaPlayer->Play();
            if (bCinemaUseSplitTracks && CinemaSplitTrackMask == 7 && CinemaBgmAudio && CinemaSfxAudio && VoiceAudio)
            {
                CinemaBgmAudio->SetPaused(false);
                CinemaSfxAudio->SetPaused(false);
                VoiceAudio->SetPaused(false);
                CinemaBgmAudio->Play();
                CinemaSfxAudio->Play();
                VoiceAudio->Play();
            }
            else if (bCinemaVoiceActive && VoiceAudio)
            {
                VoiceAudio->SetPaused(false);
                VoiceAudio->Play();
            }
            bCinemaTracksPendingStart = false;
            bCinemaTracksStarted = true;
            CinemaMonotonicSec = 0.f;
        }
        else if (bCinemaTracksStarted && !EndingMediaPlayer->IsPlaying() && (EndingMediaPlayer->IsPaused() || EndingMediaPlayer->IsReady()))
        {
            EndingMediaPlayer->Play();
        }
    }
    if (bCinemaTracksStarted)
    {
        if (CinemaBgmAudio && (CinemaSplitTrackMask & 1))
        {
            CinemaBgmAudio->SetPaused(bShouldPause);
        }
        if (CinemaSfxAudio && (CinemaSplitTrackMask & 2))
        {
            CinemaSfxAudio->SetPaused(bShouldPause);
        }
        if (VoiceAudio && bCinemaVoiceActive)
        {
            VoiceAudio->SetPaused(bShouldPause);
        }
    }
    if (UWorld* W = GetWorld())
    {
        FTimerManager& TM = W->GetTimerManager();
        if (bShouldPause)
        {
            if (TM.IsTimerActive(IntroFilmFallbackTimer)) TM.PauseTimer(IntroFilmFallbackTimer);
            if (TM.IsTimerActive(EndingFilmFallbackTimer)) TM.PauseTimer(EndingFilmFallbackTimer);
        }
        else
        {
            if (TM.IsTimerPaused(IntroFilmFallbackTimer)) TM.UnPauseTimer(IntroFilmFallbackTimer);
            if (TM.IsTimerPaused(EndingFilmFallbackTimer)) TM.UnPauseTimer(EndingFilmFallbackTimer);
        }
    }
}

bool AAftertoneClinicCharacter::AreCinemaBackendsPaused(FString& OutDetail) const
{
    const bool bHavePlayer = (EndingMediaPlayer != nullptr);
    const bool bVidPaused = bHavePlayer && (EndingMediaPlayer->IsPaused() || !EndingMediaPlayer->IsPlaying());
    const EAudioComponentPlayState BgmState = CinemaBgmAudio ? CinemaBgmAudio->GetPlayState() : EAudioComponentPlayState::Stopped;
    const EAudioComponentPlayState SfxState = CinemaSfxAudio ? CinemaSfxAudio->GetPlayState() : EAudioComponentPlayState::Stopped;
    const EAudioComponentPlayState VoState  = VoiceAudio ? VoiceAudio->GetPlayState() : EAudioComponentPlayState::Stopped;
    const EAudioComponentPlayState ExpectedAudioState = bCinemaTracksPendingStart
        ? EAudioComponentPlayState::Stopped
        : EAudioComponentPlayState::Paused;
    const bool bBgmPaused = CinemaBgmAudio && (BgmState == ExpectedAudioState);
    const bool bSfxPaused = CinemaSfxAudio && (SfxState == ExpectedAudioState);
    const bool bVoPaused  = VoiceAudio && (VoState == ExpectedAudioState);
    const bool bAllPaused = bCinemaPaused && bVidPaused && bBgmPaused && bSfxPaused && bVoPaused;
    OutDetail = FString::Printf(
        TEXT("flag=%d pending=%d player=%d vid_paused=%d bgm_st=%d sfx_st=%d vo_st=%d exp_st=%d"),
        bCinemaPaused ? 1 : 0, bCinemaTracksPendingStart ? 1 : 0, bHavePlayer ? 1 : 0, bVidPaused ? 1 : 0,
        static_cast<int32>(BgmState), static_cast<int32>(SfxState), static_cast<int32>(VoState),
        static_cast<int32>(ExpectedAudioState));
    return bAllPaused;
}

bool AAftertoneClinicCharacter::AreCinemaSplitTracksBoundAndPlaying(const FString& ExpectedFilmId, FString& OutDetail) const
{
    const FString BgmTag = FString::Printf(TEXT("cinema_%s_bgm"), *ExpectedFilmId);
    const FString SfxTag = FString::Printf(TEXT("cinema_%s_sfx"), *ExpectedFilmId);
    const FString VoTag  = FString::Printf(TEXT("cinema_%s_vo"), *ExpectedFilmId);

    const FString BgmName = (CinemaBgmAudio && CinemaBgmAudio->GetSound()) ? CinemaBgmAudio->GetSound()->GetPathName() : TEXT("null");
    const FString SfxName = (CinemaSfxAudio && CinemaSfxAudio->GetSound()) ? CinemaSfxAudio->GetSound()->GetPathName() : TEXT("null");
    const FString VoName  = (VoiceAudio && VoiceAudio->GetSound()) ? VoiceAudio->GetSound()->GetPathName() : TEXT("null");

    const bool bBgmBound = BgmName.Contains(BgmTag);
    const bool bSfxBound = SfxName.Contains(SfxTag);
    const bool bVoBound  = VoName.Contains(VoTag);
    const bool bVidPlay  = EndingMediaPlayer && EndingMediaPlayer->IsPlaying();
    const bool bBgmPlay  = CinemaBgmAudio && CinemaBgmAudio->GetPlayState() == EAudioComponentPlayState::Playing;
    const bool bSfxPlay  = CinemaSfxAudio && CinemaSfxAudio->GetPlayState() == EAudioComponentPlayState::Playing;
    const bool bVoPlay   = VoiceAudio && VoiceAudio->GetPlayState() == EAudioComponentPlayState::Playing;

    const bool bAllOk = (ActiveCinemaFilmId == ExpectedFilmId)
        && bCinemaTracksStarted && !bCinemaTracksPendingStart && bCinemaUseSplitTracks && (CinemaSplitTrackMask == 7)
        && bVidPlay && bBgmBound && bSfxBound && bVoBound
        && bBgmPlay && bSfxPlay && bVoPlay;

    OutDetail = FString::Printf(
        TEXT("film=%s(exp=%s) started=%d split=%d mask=%d vid=%d bgm[bound=%d play=%d] sfx[bound=%d play=%d] vo[bound=%d play=%d]"),
        *ActiveCinemaFilmId, *ExpectedFilmId, bCinemaTracksStarted ? 1 : 0, bCinemaUseSplitTracks ? 1 : 0, CinemaSplitTrackMask,
        bVidPlay ? 1 : 0, bBgmBound ? 1 : 0, bBgmPlay ? 1 : 0, bSfxBound ? 1 : 0, bSfxPlay ? 1 : 0, bVoBound ? 1 : 0, bVoPlay ? 1 : 0);
    return bAllOk;
}

bool AAftertoneClinicCharacter::AreAllCinemaAudioStopped(FString& OutDetail, bool bRequireVoiceIdle) const
{
    const bool bBgmPlay = CinemaBgmAudio && CinemaBgmAudio->IsPlaying();
    const bool bSfxPlay = CinemaSfxAudio && CinemaSfxAudio->IsPlaying();
    const bool bVoPlay  = VoiceAudio && VoiceAudio->IsPlaying();
    const FString VoSoundPath = (VoiceAudio && VoiceAudio->GetSound()) ? VoiceAudio->GetSound()->GetPathName() : TEXT("null");
    const bool bCinemaVoPlay = bVoPlay && (bCinemaVoiceActive || VoSoundPath.Contains(TEXT("/Audio/Cinema/")));
    const bool bVidPlay = EndingMediaPlayer && EndingMediaPlayer->IsPlaying();
    const bool bRefsCleared = !PreloadedCinemaBgmWav && !PreloadedCinemaSfxWav && !PreloadedCinemaVoWav && !PreloadedCinemaCombinedWav;
    const bool bVoiceOk = bRequireVoiceIdle ? !bVoPlay : !bCinemaVoPlay;
    const bool bOk = !bCinemaTracksStarted && !bCinemaVoiceActive && (CinemaSplitTrackMask == 0) && ActiveCinemaFilmId.IsEmpty()
        && !bBgmPlay && !bSfxPlay && bVoiceOk && !bVidPlay && bRefsCleared;
    OutDetail = FString::Printf(
        TEXT("started=%d mask=%d film='%s' bgm=%d sfx=%d vo_play=%d cinema_vo=%d vo_sound='%s' vid=%d refs_cleared=%d"),
        bCinemaTracksStarted ? 1 : 0, CinemaSplitTrackMask, *ActiveCinemaFilmId,
        bBgmPlay ? 1 : 0, bSfxPlay ? 1 : 0, bVoPlay ? 1 : 0, bCinemaVoPlay ? 1 : 0, *VoSoundPath,
        bVidPlay ? 1 : 0, bRefsCleared ? 1 : 0);
    return bOk;
}

void AAftertoneClinicCharacter::StopAndResetCinemaPlayback()
{
    ++CinemaSessionSeq;
    ActiveCinemaOpenSeq = 0;
    bCinemaPaused = false;
    bCinemaPausedRequested = false;
    bCinemaTracksStarted = false;
    bCinemaTracksPendingStart = false;
    bCinemaUseSplitTracks = false;
    CinemaSplitTrackMask = 0;
    CinemaMonotonicSec = 0.f;
    CinemaDebugTimeOverrideSec = -1.f;
    PendingCinemaAudioPath.Empty();
    PendingCinemaFilmId.Empty();
    ActiveCinemaFilmId.Empty();
    ActiveCinemaMoviePath.Empty();
    bTriedCinemaElectraFallback = false;

    if (UWorld* W = GetWorld())
    {
        FTimerManager& TM = W->GetTimerManager();
        TM.ClearTimer(IntroFilmFallbackTimer);
        TM.ClearTimer(EndingFilmFallbackTimer);
        TM.ClearTimer(CinemaOpenWatchdogTimer);
    }

    if (CinemaBgmAudio)
    {
        CinemaBgmAudio->SetPaused(false);
        if (CinemaBgmAudio->IsPlaying()) CinemaBgmAudio->Stop();
        CinemaBgmAudio->SetSound(nullptr);
    }
    if (CinemaSfxAudio)
    {
        CinemaSfxAudio->SetPaused(false);
        if (CinemaSfxAudio->IsPlaying()) CinemaSfxAudio->Stop();
        CinemaSfxAudio->SetSound(nullptr);
    }
    if (VoiceAudio)
    {
        VoiceAudio->SetPaused(false);
        if (VoiceAudio->IsPlaying()) VoiceAudio->Stop();
        if (bCinemaVoiceActive)
        {
            VoiceAudio->SetSound(nullptr);
        }
    }
    bCinemaVoiceActive = false;

    PreloadedCinemaBgmWav = nullptr;
    PreloadedCinemaSfxWav = nullptr;
    PreloadedCinemaVoWav = nullptr;
    PreloadedCinemaCombinedWav = nullptr;

    if (EndingMediaSound)
    {
        EndingMediaSound->Deactivate();
        EndingMediaSound->SetMediaPlayer(nullptr);
        EndingMediaSound->SetVolumeMultiplier(0.f);
    }
    if (EndingMediaPlayer)
    {
        EndingMediaPlayer->Close();
    }
}

void AAftertoneClinicCharacter::OpenCinemaMovieWithFallback(
    const FString& MoviePath, const FString& FilmId, float PlaybackFallbackSec, bool bIsIntro)
{
    if (!EndingMediaPlayer) return;

    StopAndResetCinemaPlayback();
    const uint32 SessionSeq = CinemaSessionSeq;
    ActiveCinemaOpenSeq = SessionSeq;
    ActiveCinemaMoviePath = MoviePath;
    ActiveCinemaFilmId = FilmId;
    PendingCinemaFilmId = FilmId;
    PendingCinemaAudioPath = FString::Printf(TEXT("/Game/Audio/Cinema/cinema_%s"), *FilmId);
    bTriedCinemaElectraFallback = false;
    FAftertoneLoc::EnsureCinemaSubtitlesLoaded(false);

    // P1-4: Preload all 3 split cinema tracks into UPROPERTY(Transient) strong refs BEFORE OpenFile().
    // Enforce atomic 3-track contract: if any stem fails to load, reject partial split playback and fall back atomically to cinema_<id>.
    const FString BgmPath = FString::Printf(TEXT("/Game/Audio/Cinema/cinema_%s_bgm"), *FilmId);
    const FString SfxPath = FString::Printf(TEXT("/Game/Audio/Cinema/cinema_%s_sfx"), *FilmId);
    const FString VoPath  = FString::Printf(TEXT("/Game/Audio/Cinema/cinema_%s_vo"), *FilmId);
    PreloadedCinemaBgmWav = LoadObject<USoundBase>(nullptr, *BgmPath);
    PreloadedCinemaSfxWav = LoadObject<USoundBase>(nullptr, *SfxPath);
    PreloadedCinemaVoWav  = LoadObject<USoundBase>(nullptr, *VoPath);

    if (PreloadedCinemaBgmWav && PreloadedCinemaSfxWav && PreloadedCinemaVoWav)
    {
        bCinemaUseSplitTracks = true;
        PreloadedCinemaCombinedWav = nullptr;
    }
    else
    {
        UE_LOG(LogTemp, Error,
            TEXT("[Cinema] Incomplete split audio set for '%s' (bgm=%d sfx=%d vo=%d) — rejecting partial split playback and falling back atomically to '%s'."),
            *FilmId, PreloadedCinemaBgmWav ? 1 : 0, PreloadedCinemaSfxWav ? 1 : 0, PreloadedCinemaVoWav ? 1 : 0, *PendingCinemaAudioPath);
        PreloadedCinemaBgmWav = nullptr;
        PreloadedCinemaSfxWav = nullptr;
        PreloadedCinemaVoWav = nullptr;
        bCinemaUseSplitTracks = false;
        PreloadedCinemaCombinedWav = LoadObject<USoundBase>(nullptr, *PendingCinemaAudioPath);
    }

#if PLATFORM_WINDOWS
    // Prefer native Windows Media Foundation (WmfMedia) for H.264 Main L4.0; automatically fall back to ElectraPlayer on failure.
    EndingMediaPlayer->SetDesiredPlayerName(FName(TEXT("WmfMedia")));
#elif PLATFORM_MAC
    EndingMediaPlayer->SetDesiredPlayerName(FName(TEXT("AvfMedia")));
#endif
    EndingMediaPlayer->SetNativeVolume(0.f);

    TWeakObjectPtr<AAftertoneClinicCharacter> WeakSelf(this);
    if (bIsIntro)
    {
        GetWorldTimerManager().SetTimer(IntroFilmFallbackTimer, FTimerDelegate::CreateLambda([WeakSelf, SessionSeq]()
        {
            if (WeakSelf.IsValid() && WeakSelf->CinemaSessionSeq == SessionSeq)
            {
                WeakSelf->FinishIntroFilm();
            }
        }), PlaybackFallbackSec, false);
    }
    else
    {
        GetWorldTimerManager().SetTimer(EndingFilmFallbackTimer, FTimerDelegate::CreateLambda([WeakSelf, SessionSeq]()
        {
            if (WeakSelf.IsValid() && WeakSelf->CinemaSessionSeq == SessionSeq)
            {
                WeakSelf->HandleEndingMediaEnded();
            }
        }), PlaybackFallbackSec, false);
    }
    GetWorldTimerManager().SetTimer(CinemaOpenWatchdogTimer, FTimerDelegate::CreateLambda([WeakSelf, SessionSeq]()
    {
        if (WeakSelf.IsValid())
        {
            WeakSelf->HandleCinemaOpenWatchdogTimeout(SessionSeq);
        }
    }), 7.0f, false);

    if (!EndingMediaPlayer->OpenFile(MoviePath))
    {
        UE_LOG(LogTemp, Warning, TEXT("[Cinema] OpenFile returned false synchronously for %s"), *MoviePath);
        HandleCinemaMediaOpenFailed(MoviePath);
    }
}

void AAftertoneClinicCharacter::HandleCinemaOpenWatchdogTimeout(uint32 ExpectedSeq)
{
    if (ExpectedSeq == 0 || ExpectedSeq != CinemaSessionSeq || ActiveCinemaOpenSeq != CinemaSessionSeq)
    {
        return;
    }
    if (!IsAnyCinemaFilmPlaying()) return;
    UE_LOG(LogTemp, Warning, TEXT("[Cinema] Open watchdog timed out (7.0s) for %s (triedElectra=%d, seq=%u)"),
        *ActiveCinemaMoviePath, bTriedCinemaElectraFallback ? 1 : 0, ExpectedSeq);
    HandleCinemaMediaOpenFailed(ActiveCinemaMoviePath);
}

void AAftertoneClinicCharacter::HandleCinemaMediaOpenFailed(FString FailedUrl)
{
    const FString FailedFile = FPaths::GetCleanFilename(FailedUrl);
    const FString ExpectedFile = FPaths::GetCleanFilename(ActiveCinemaMoviePath);
    const bool bWatchdogPending = GetWorld() && GetWorldTimerManager().IsTimerActive(CinemaOpenWatchdogTimer);
    const bool bEmptyUrlAllowed = FailedFile.IsEmpty() && bWatchdogPending && !bCinemaTracksStarted && !bCinemaTracksPendingStart;
    const bool bUrlMatches = !FailedFile.IsEmpty() && FailedFile.Equals(ExpectedFile, ESearchCase::IgnoreCase);
    if (ActiveCinemaOpenSeq == 0 || ActiveCinemaOpenSeq != CinemaSessionSeq || !IsAnyCinemaFilmPlaying()
        || ExpectedFile.IsEmpty() || (!bUrlMatches && !bEmptyUrlAllowed))
    {
        UE_LOG(LogTemp, Warning, TEXT("[Cinema] Ignoring stale/mismatched OnMediaOpenFailed url='%s' expected='%s' seq=%u/%u watchdog=%d"),
            *FailedUrl, *ActiveCinemaMoviePath, ActiveCinemaOpenSeq, CinemaSessionSeq, bWatchdogPending ? 1 : 0);
        return;
    }
    GetWorldTimerManager().ClearTimer(CinemaOpenWatchdogTimer);

    if (!bTriedCinemaElectraFallback && EndingMediaPlayer && !ActiveCinemaMoviePath.IsEmpty())
    {
        bTriedCinemaElectraFallback = true;
        const uint32 SessionSeq = CinemaSessionSeq;
        UE_LOG(LogTemp, Warning, TEXT("[Cinema] Primary player failed for %s -> falling back to ElectraPlayer (seq=%u)"), *FailedUrl, SessionSeq);
        EndingMediaPlayer->Close();
        EndingMediaPlayer->SetDesiredPlayerName(FName(TEXT("ElectraPlayer")));
        EndingMediaPlayer->SetNativeVolume(0.f);
        TWeakObjectPtr<AAftertoneClinicCharacter> WeakSelf(this);
        GetWorldTimerManager().SetTimer(CinemaOpenWatchdogTimer, FTimerDelegate::CreateLambda([WeakSelf, SessionSeq]()
        {
            if (WeakSelf.IsValid())
            {
                WeakSelf->HandleCinemaOpenWatchdogTimeout(SessionSeq);
            }
        }), 7.0f, false);
        if (EndingMediaPlayer->OpenFile(ActiveCinemaMoviePath))
        {
            return;
        }
        GetWorldTimerManager().ClearTimer(CinemaOpenWatchdogTimer);
    }

    UE_LOG(LogTemp, Warning, TEXT("[Cinema] All video backends failed for %s; advancing gracefully without stall."), *FailedUrl);
    if (bIntroFilmPlaying)
    {
        FinishIntroFilm();
    }
    else
    {
        HandleEndingMediaEnded();
    }
}

void AAftertoneClinicCharacter::OnTapeSpin()
{
    TapeSpinTimer = 9.0f;
}

void AAftertoneClinicCharacter::HandleCinemaMediaOpened(FString OpenedUrl)
{
    const FString OpenedFile = FPaths::GetCleanFilename(OpenedUrl);
    const FString ExpectedFile = FPaths::GetCleanFilename(ActiveCinemaMoviePath);
    if (ActiveCinemaOpenSeq == 0 || ActiveCinemaOpenSeq != CinemaSessionSeq
        || !IsAnyCinemaFilmPlaying() || bCinemaTracksStarted || bCinemaTracksPendingStart
        || ExpectedFile.IsEmpty()
        || !OpenedFile.Equals(ExpectedFile, ESearchCase::IgnoreCase))
    {
        // Guard against stale/mismatched async open callback arriving after Skip/Travel/Reset or from a prior movie!
        UE_LOG(LogTemp, Warning, TEXT("[Cinema] Ignoring stale/mismatched OnMediaOpened url='%s' expected='%s' seq=%u/%u"),
            *OpenedUrl, *ActiveCinemaMoviePath, ActiveCinemaOpenSeq, CinemaSessionSeq);
        if (EndingMediaPlayer && (!IsAnyCinemaFilmPlaying() || ActiveCinemaOpenSeq == 0))
        {
            EndingMediaPlayer->Close();
        }
        return;
    }
    GetWorldTimerManager().ClearTimer(CinemaOpenWatchdogTimer);

    if (EndingMediaPlayer)
    {
        // Deselect any audio track (effective on WmfMedia + ElectraPlayer + AvfMedia) AND mute native volume (AvfMedia)
        // so double-audio with split cinema WAVs is structurally impossible on every OS.
        EndingMediaPlayer->SelectTrack(EMediaPlayerTrack::Audio, INDEX_NONE);
        EndingMediaPlayer->SetNativeVolume(0.f);
    }

    const FString Fid = PendingCinemaFilmId;
    PendingCinemaFilmId.Empty();
    PendingCinemaAudioPath.Empty();

    const bool bStartPaused = bCinemaPausedRequested || ShouldPauseCinemaPlayback();

    // P1-4: Zero LoadObject calls here — bind only preloaded UPROPERTY(Transient) strong references synchronously!
    if (bCinemaUseSplitTracks && PreloadedCinemaBgmWav && PreloadedCinemaSfxWav && PreloadedCinemaVoWav
        && CinemaBgmAudio && CinemaSfxAudio && VoiceAudio)
    {
        const float BgmGain   = GetEffectiveBgmGain();
        const float SfxGain   = GetEffectiveSfxGain();
        const float VoiceGain = GetEffectiveVoiceGain();

        CinemaBgmAudio->SetPaused(false);
        if (CinemaBgmAudio->IsPlaying()) CinemaBgmAudio->Stop();
        CinemaBgmAudio->SetSound(PreloadedCinemaBgmWav);
        CurrentCinemaBgmBaseVol = 1.0f;
        CinemaBgmAudio->SetVolumeMultiplier(CurrentCinemaBgmBaseVol * BgmGain);

        CinemaSfxAudio->SetPaused(false);
        if (CinemaSfxAudio->IsPlaying()) CinemaSfxAudio->Stop();
        CinemaSfxAudio->SetSound(PreloadedCinemaSfxWav);
        CurrentCinemaSfxBaseVol = 1.0f;
        CinemaSfxAudio->SetVolumeMultiplier(CurrentCinemaSfxBaseVol * SfxGain);

        VoiceAudio->SetPaused(false);
        if (VoiceAudio->IsPlaying()) VoiceAudio->Stop();
        VoiceAudio->SetSound(PreloadedCinemaVoWav);
        CurrentVoiceBaseVol = 1.0f;
        VoiceAudio->SetVolumeMultiplier(CurrentVoiceBaseVol * VoiceGain);

        CinemaSplitTrackMask = 7;
        bCinemaVoiceActive = true;
        CinemaMonotonicSec = 0.f;

        if (bStartPaused)
        {
            // Zero first-frame audio leak: bind sounds & volumes only; defer Play() until first unpause!
            bCinemaTracksPendingStart = true;
            bCinemaTracksStarted = false;
            UE_LOG(LogTemp, Log, TEXT("[Cinema] Bound preloaded 3-track audio pending unpause for '%s' (seq=%u mask=%d)"),
                *Fid, ActiveCinemaOpenSeq, CinemaSplitTrackMask);
        }
        else
        {
            if (EndingMediaPlayer) EndingMediaPlayer->Play();
            CinemaBgmAudio->Play();
            CinemaSfxAudio->Play();
            VoiceAudio->Play();
            bCinemaTracksPendingStart = false;
            bCinemaTracksStarted = true;
            UE_LOG(LogTemp, Log, TEXT("[Cinema] Started synced preloaded 3-track audio for '%s' (seq=%u mask=%d bgm=%.2f sfx=%.2f vo=%.2f)"),
                *Fid, ActiveCinemaOpenSeq, CinemaSplitTrackMask,
                GetCinemaBgmEffectiveVolume(), GetCinemaSfxEffectiveVolume(), GetCinemaVoEffectiveVolume());
        }
    }
    else if (PreloadedCinemaCombinedWav && VoiceAudio)
    {
        VoiceAudio->SetPaused(false);
        if (VoiceAudio->IsPlaying()) VoiceAudio->Stop();
        VoiceAudio->SetSound(PreloadedCinemaCombinedWav);
        CurrentVoiceBaseVol = 1.0f;
        VoiceAudio->SetVolumeMultiplier(CurrentVoiceBaseVol * GetEffectiveVoiceGain());
        bCinemaVoiceActive = true;
        CinemaMonotonicSec = 0.f;
        if (bStartPaused)
        {
            bCinemaTracksPendingStart = true;
            bCinemaTracksStarted = false;
            UE_LOG(LogTemp, Warning, TEXT("[Cinema] Bound combined fallback audio pending unpause for '%s' (seq=%u)"),
                *Fid, ActiveCinemaOpenSeq);
        }
        else
        {
            if (EndingMediaPlayer) EndingMediaPlayer->Play();
            VoiceAudio->Play();
            bCinemaTracksPendingStart = false;
            bCinemaTracksStarted = true;
            UE_LOG(LogTemp, Warning, TEXT("[Cinema] Started atomic combined fallback audio for '%s' (seq=%u)"),
                *Fid, ActiveCinemaOpenSeq);
        }
    }
    else
    {
        CinemaMonotonicSec = 0.f;
        if (bStartPaused)
        {
            bCinemaTracksPendingStart = true;
            bCinemaTracksStarted = false;
        }
        else
        {
            if (EndingMediaPlayer) EndingMediaPlayer->Play();
            bCinemaTracksPendingStart = false;
            bCinemaTracksStarted = true;
        }
        UE_LOG(LogTemp, Error, TEXT("[Cinema] Opened '%s' with no valid preloaded audio tracks (seq=%u paused=%d)"), *Fid, ActiveCinemaOpenSeq, bStartPaused ? 1 : 0);
    }

    if (bStartPaused)
    {
        SyncCinemaPauseState(true, true);
    }
}

void AAftertoneClinicCharacter::HandleCinemaMediaEndReached()
{
    if (ActiveCinemaOpenSeq == 0 || ActiveCinemaOpenSeq != CinemaSessionSeq || !bCinemaTracksStarted || !IsAnyCinemaFilmPlaying())
    {
        return;
    }
    HandleEndingMediaEnded();
}

void AAftertoneClinicCharacter::HandleEndingMediaEnded()
{
    if (bIntroFilmPlaying)
    {
        FinishIntroFilm();
        return;
    }
    if (!(Story && Story->IsEndingActive() && Story->GetEndingReport().bPlayingFilm))
    {
        StopAndResetCinemaPlayback();
        return;
    }
    StopAndResetCinemaPlayback();
    Story->FinishEndingFilm();
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::SkipEndingFilm()
{
    HandleEndingMediaEnded();
}

void AAftertoneClinicCharacter::HandleToggleEarpiece()
{
    if (CanUseWorldInteraction() && Story)
    {
        Story->ToggleEarpieceMode();
        PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_earpiece_mode"), 0.72f);
        PlayFPAction(TEXT("earpiece"), 0.76f);
        PlayOneShotSfx(TEXT("/Game/V23/Audio/sfx_hand_rustle"), 0.42f);
        RefreshFPDeviceMaterials();
    }
}

void AAftertoneClinicCharacter::HandleToggleFlashlight()
{
    if (!CanUseWorldInteraction())
    {
        return;
    }
    if (bFlashlightOn && bUvMode)
    {
        // v3.1: Pressing [F] while in 365nm UV mode switches cleanly back to white tactical worklight
        bUvMode = false;
        FlashlightWarmupAlpha = 0.35f;
        FPSwayOffset.Y -= 0.45f;
        PlayOneShotSfx(TEXT("/Game/V23/Audio/sfx_flashlight_on"), 0.72f);
        RefreshFPDeviceMaterials();
        return;
    }
    bUvMode = false;
    bFlashlightOn = !bFlashlightOn;
    if (bFlashlightOn)
    {
        FlashlightWarmupAlpha = 0.01f;
        FPSwayOffset.Y -= 0.90f;
    }
    else
    {
        FlashlightWarmupAlpha = 0.f;
        FPSwayOffset.Y += 0.45f;
    }
    PlayOneShotSfx(bFlashlightOn ? TEXT("/Game/V23/Audio/sfx_flashlight_on") : TEXT("/Game/V23/Audio/sfx_flashlight_off"), 0.75f);
    RefreshFPDeviceMaterials();
}

void AAftertoneClinicCharacter::HandleToggleRecLamp()
{
    if (!Story || IsTravelLocked() || IsSystemOverlayActive() || Story->IsAnyConsoleOpen() || Story->IsEndingActive())
    {
        return;
    }
    // Prevent blind [R] submission of Cen Yao's irreversible recording choice while G/Tab obscures the choice card!
    if (Story->HasActiveDialogue() && Story->GetActiveDialogue().bWaitingForRecLampToggle)
    {
        if (!CanSubmitDialogueInput()) return;
    }
    else if (!CanUseWorldInteraction())
    {
        return;
    }
    PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_rec_click"), 0.85f);
    // If Cen Yao's Clinic choice is waiting for [1 / R] to shut off recording and REC was already OFF, honor it in one press!
    if (Story->HasActiveDialogue() && Story->GetActiveDialogue().bWaitingForRecLampToggle && !Story->IsRecLampOn())
    {
        Story->SelectChoice(TEXT("promise"));
        return;
    }
    // Always preserve honest [R] REC toggle semantics (never swallow the switch!)
    Story->ToggleRecLamp();
    // Broadcast breath sampling requires Act 1 public RADIO channel in Airlock/Commons where the looping broadcast plays (unmuted)!
    const FName Room = Story->GetCurrentRoom();
    const bool bBroadcastAudible = bIsAct1Level
        && (Story->GetEarpieceMode() == EAftertoneEarpieceMode::Radio)
        && (Room == TEXT("dock") || Room == TEXT("commons"))
        && !Story->GetDuplexState().bMuted;
    if (bBroadcastAudible && !Story->IsWalkthroughActive() && !Story->HasFlag(TEXT("broadcast_sample")))
    {
        Story->VoiceprintSampleBroadcast();
    }
}

void AAftertoneClinicCharacter::HandleTogglePassInspect()
{
    if (IsTravelLocked() || IsSystemOverlayActive() || bJournalOpen || bRadioTunerOpen || (Story && (Story->IsAnyConsoleOpen() || Story->IsEndingActive()))) return;
    if (Story) Story->CancelActiveHoldInputs();
    if (ActiveInspectProp == EAftertoneInspectProp::OldPass) ClosePropInspect();
    else OpenPropInspect(EAftertoneInspectProp::OldPass);
}

void AAftertoneClinicCharacter::HandleToggleJournal()
{
    if (IsTravelLocked() || IsSystemOverlayActive() || bRadioTunerOpen || (Story && Story->IsEndingActive())) return;
    if (Story) Story->CancelActiveHoldInputs();
    if (IsPhysicalHoldActive()) CancelPhysicalHold(false);
    if (Story && Story->IsAnyConsoleOpen()) Story->CloseAllConsoles();
    if (IsInspectingProp()) ClosePropInspect();
    bJournalOpen = !bJournalOpen;
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::HandleToggleMinimalHud()
{
    if (IsTravelLocked() || IsSystemOverlayActive() || (Story && Story->IsEndingActive())) return;
    bMinimalHud = !bMinimalHud;
    if (HudWidget.IsValid())
    {
        HudWidget->PushToast(bMinimalHud
            ? FAftertoneLoc::Fmt(TEXT("极简电影界面：已开启（按 [%s] 恢复完整战术界面）"), *GetActionKeyLabel(TEXT("MinimalHud")))
            : TEXT("完整战术界面：已恢复"));
    }
}

void AAftertoneClinicCharacter::HandleSpacePressed()
{
    if (bTitleScreenActive || bPauseMenuOpen || bSettingsMenuOpen || IsTravelLocked()) return;
    if (bIntroFilmPlaying)
    {
        SkipIntroFilm();
        return;
    }
    if (ActiveInspectProp == EAftertoneInspectProp::CopperSeal)
    {
        ApplyCopperRubDelta(0.14f);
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
    // Phase 1B S2: Space mirrors [E] for armed physical holds (Winch, 48V Breaker, Irreversible Switches)!
    if (HoldHud.bArmed && HoldHud.Kind != EAftertoneHoldKind::None && HoldHud.Kind != EAftertoneHoldKind::PumpValve)
    {
        HoldHud.bHolding = true;
        HoldInputSource = 2;
        if (HoldHud.Kind == EAftertoneHoldKind::DishBroadcast)
        {
            PlayOneShotSfx(TEXT("/Game/Audio/M4/SFX/sfx_rf_sample"), 0.65f);
        }
        else if (HoldHud.Kind == EAftertoneHoldKind::WinchHoist)
        {
            PlayFPAction(TEXT("valve"), 1.2f);
            PlayOneShotSfx(TEXT("/Game/Audio/M3/SFX/sfx_winch_hoist"), 0.55f);
        }
        else
        {
            PlayFPAction(TEXT("press"), 1.6f);
            PlayOneShotSfx(TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"), 0.65f);
        }
        return;
    }
    if (Story && Story->IsResonanceOpen() && Story->GetResonanceState().bManualKnockStage)
    {
        Story->ResonanceKnockPress(1);
        return;
    }
    if (Story && Story->IsPipeOpen() && Story->GetPipeState().bGasSafeLocked)
    {
        Story->PipeKnockPress(1);
        return;
    }
    if (Story && Story->IsMorseLampOpen())
    {
        Story->MorseLampPress(1);
        return;
    }
    if (Story && Story->IsLampOpen())
    {
        Story->LampShutterPress(1);
        return;
    }
    if (Story && Story->IsTapeEditOpen() && Story->GetTapeEditState().bTransportPlaying)
    {
        Story->TapeEditSetDegaussHeld(true, 1);
        return;
    }
    if (CanSubmitDialogueInput() && Story->GetActiveDialogue().Choices.Num() == 0)
    {
        Story->DismissDialogue();
    }
}

void AAftertoneClinicCharacter::HandleSpaceReleased()
{
    if (bSettingsMenuOpen) return;
    if (HoldHud.bHolding && HoldInputSource == 2)
    {
        HoldHud.bHolding = false;
        HoldInputSource = 0;
        if (HoldHud.Kind != EAftertoneHoldKind::WinchHoist && HoldHud.Progress < 0.98f)
        {
            HoldHud.StatusHint = FAftertoneLoc::Fmt(TEXT("已松手泄压——可继续按住 [%s / 空格] 提交，或按 [Esc] 取消"),
                *GetActionKeyLabel(TEXT("Interact")));
        }
    }
    if (!Story) return;
    if (Story->IsResonanceOpen() && Story->GetResonanceState().bManualKnockStage && Story->GetResonanceState().bKnockHolding)
    {
        PlayFPAction(TEXT("press"), 0.48f);
        AddCameraShake(Story->GetResonanceState().KnockHoldSec >= 0.32f ? 0.14f : 0.08f);
        Story->ResonanceKnockRelease(1);
    }
    if (Story->IsPipeOpen() && Story->GetPipeState().bGasSafeLocked && Story->GetPipeState().bKnockHolding)
    {
        PlayFPAction(TEXT("press"), 0.48f);
        AddCameraShake(Story->GetPipeState().KnockHoldSec >= 0.32f ? 0.14f : 0.08f);
        Story->PipeKnockRelease(1);
    }
    if (Story->IsMorseLampOpen() && Story->GetMorseLampState().bHoldingShutter)
    {
        Story->MorseLampRelease(1);
    }
    if (Story->IsLampOpen() && Story->GetLampState().bHoldingShutter)
    {
        Story->LampShutterRelease(1);
    }
    if (Story->IsTapeEditOpen() && Story->GetTapeEditState().bDegaussHeld)
    {
        Story->TapeEditSetDegaussHeld(false, 1);
    }
}

void AAftertoneClinicCharacter::HandleEscapePressed()
{
    if (IsTravelLocked()) return;
    if (bSettingsMenuOpen)
    {
        if (!PendingRebindAction.IsNone())
        {
            CancelListeningForKeyRebind();
        }
        else
        {
            CloseSettingsMenu();
        }
        return;
    }
    if (bTitleScreenActive) return;
    if (bIntroFilmPlaying)
    {
        SkipIntroFilm();
        return;
    }
    if (Story) Story->CancelActiveHoldInputs();
    if (IsPhysicalHoldActive())
    {
        CancelPhysicalHold(true);
        return;
    }
    if (bRadioTunerOpen)
    {
        CloseRadioTuner();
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
        || (CanSubmitDialogueInput() && Story->GetActiveDialogue().Choices.Num() == 0))
    {
        HandleCancelOrBack();
        return;
    }
    bPauseMenuOpen = true;
    SyncCinemaPauseState(bCinemaPausedRequested || ShouldPauseCinemaPlayback());
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::HandleCancelOrBack()
{
    ResetTransientGamepadStates();
    if (Story && Story->IsEndingActive())
    {
        if (Story->GetEndingReport().bPlayingFilm)
        {
            SkipEndingFilm();
        }
        return;
    }
    if (bRadioTunerOpen)
    {
        CloseRadioTuner();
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
        if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
        UpdateCursorMode();
        return;
    }
    if (CanSubmitDialogueInput() && Story->GetActiveDialogue().Choices.Num() == 0)
    {
        Story->DismissDialogue();
    }
}

void AAftertoneClinicCharacter::HandleChoiceIndex(int32 Index)
{
    if (!CanSubmitDialogueInput() || !Story) return;
    const auto& Choices = Story->GetActiveDialogue().Choices;
    if (Choices.IsValidIndex(Index))
    {
        SubmitChoiceFromUI(Choices[Index].Id);
    }
}

void AAftertoneClinicCharacter::OpenPropInspect(EAftertoneInspectProp Prop)
{
    if (bRadioTunerOpen) return;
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
    else if (Prop == EAftertoneInspectProp::CopperSeal)
    {
        // Phase 2 A4: 00:17 Mechanical Copper Seal 3D close inspection (exact visual-director calibrated offset & scale!) + 3.8s spatial acoustic echo
        InspectPivot->SetRelativeLocation(FVector(38.f, 0.f, -2.0f));
        UStaticMesh* SealMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/M4/Meshes/SM_M4_CopperSeal"));
        if (!SealMesh)
        {
            SealMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder"));
        }
        InspectMainMesh->SetStaticMesh(SealMesh);
        InspectMainMesh->SetRelativeLocation(FVector(3.19f, 0.f, 0.f));
        InspectMainMesh->SetRelativeRotation(CardFacing);
        InspectMainMesh->SetRelativeScale3D(FVector(0.42f));
        InspectSubMesh->SetVisibility(false);
        CopperRubProgress = (Story && Story->HasFlag(TEXT("seal"))) ? 1.0f : 0.f;
        OnAcousticEchoTriggered(
            TEXT("00:17 铅铜盘齿轮残响"),
            TEXT("（站时 00:17，货运升降机钢缆发出最后一声闷响，铅铜盘边缘咬下深齿痕——六份儿童呼吸面罩正由梁秋亲手送往第七苗圃。）"),
            TEXT("/Game/Audio/M4/SFX/sfx_copper_rub"));
    }

    CurrentPaperTiltReveal = 0.f;
    SetGameplayMpcScalar(TEXT("PaperTiltReveal"), 0.f);
    InspectMainMesh->SetVisibility(true);
    InspectKeyLight->SetIntensity(520.f);
    InspectKeyLight->SetLightColor(FLinearColor(0.86f, 0.93f, 1.0f));
    InspectKeyLight->SetRelativeLocation(FVector(24.f, -22.f, 16.f));
    RefreshPropInspectVisuals();
    PlayOneShotSfx(Prop == EAftertoneInspectProp::CopperSeal ? TEXT("/Game/Audio/M4/SFX/sfx_copper_rub") : TEXT("/Game/Audio/SFX/sfx_paper_flip"), 0.65f);
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::ClosePropInspect()
{
    ResetTransientGamepadStates();
    ActiveInspectProp = EAftertoneInspectProp::None;
    CurrentPaperTiltReveal = 0.f;
    SetGameplayMpcScalar(TEXT("PaperTiltReveal"), 0.f);
    InspectMainMesh->SetVisibility(false);
    InspectSubMesh->SetVisibility(false);
    InspectKeyLight->SetIntensity(0.f);
    InspectKeyLight->SetLightColor(FLinearColor(0.86f, 0.93f, 1.0f));
    InspectKeyLight->SetRelativeLocation(FVector(24.f, -22.f, 16.f));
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
        // Phase 1A S3: Pure 3D Direct Door-Knock & Direct Brass Morse Lamp via stationary LMB!
        if (Story && !Story->IsWalkthroughActive() && !IsSystemOverlayActive() && !IsTravelLocked())
        {
            if (Story->IsResonanceOpen() && Story->GetResonanceState().bManualKnockStage)
            {
                Story->ResonanceKnockPress(2);
                return;
            }
            if (Story->IsPipeOpen() && Story->GetPipeState().bGasSafeLocked)
            {
                Story->PipeKnockPress(2);
                return;
            }
            if (Story->IsMorseLampOpen())
            {
                Story->MorseLampPress(2);
                return;
            }
            if (Story->IsLampOpen())
            {
                Story->LampShutterPress(2);
                return;
            }
        }

        const bool bNeedPointer = IsSystemOverlayActive()
            || bJournalOpen
            || (Story && Story->IsPointerConsoleOpen())
            || (Story && Story->IsEndingActive())
            || (Story && Story->HasActiveDialogue() && Story->GetActiveDialogue().Choices.Num() > 0);
        if (!bNeedPointer && !(Story && Story->IsWalkthroughActive()))
        {
            ReassertGameViewportCapture();
            // Phase 1C S1: Active [Q] Contact Mic Wall Ping (tap LMB while in ContactMic free exploration!)
            if (Story && Story->GetEarpieceMode() == EAftertoneEarpieceMode::ContactMic
                && !IsPhysicalHoldActive() && CanUseWorldInteraction())
            {
                TriggerContactMicWallPing();
            }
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
    if (ActiveInspectProp == EAftertoneInspectProp::Towline || ActiveInspectProp == EAftertoneInspectProp::HeightRoster || ActiveInspectProp == EAftertoneInspectProp::CopperSeal)
    {
        InspectTargetRot.Yaw += 90.f;
        PlayOneShotSfx(ActiveInspectProp == EAftertoneInspectProp::CopperSeal
            ? TEXT("/Game/Audio/M4/SFX/sfx_copper_rub") : TEXT("/Game/Audio/SFX/sfx_paper_flip"), 0.50f);
    }
}

FString AAftertoneClinicCharacter::GetInspectTitle() const
{
    auto ResolveRaw = [&]() -> FString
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
    case EAftertoneInspectProp::CopperSeal:
        return TEXT("独立机械签章 // 铅铜盘 00:17 齿轮压痕");
    default: return FString();
    }
    };
    return ALOC(ResolveRaw());
}

FString AAftertoneClinicCharacter::GetInspectReadout() const
{
    if (!Story) return FString();
    auto ResolveRaw = [&]() -> FString
    {
    switch (ActiveInspectProp)
    {
    case EAftertoneInspectProp::OldPass:
        if (Story->IsPassTapePressed())
        {
            return (CurrentPaperTiltReveal >= 0.55f)
                ? TEXT("★ 斜光掠过压平的泛黄胶带，“临时”二字淡出，岑遥手写笔锋清晰浮现：“末班到港，叫我接你”。")
                : TEXT("背面胶带已压平，盖住“临时”二字，露出末尾那个“你”字：“末班到港，叫我接你”。—— 是岑遥留给你的字。");
        }
        return (FMath::Abs(FMath::UnwindDegrees(InspectTargetRot.Yaw)) >= 95.f)
            ? TEXT("背面印着东海回收港至望潮号的换班路线。泛黄胶带盖住了“临时”，右端卷起遮住了最后一个字。")
            : TEXT("望潮号民用转运及检修站，借调报务员阿澄的旧工牌。翻到背面看看挂绳胶带下写了什么。");
    case EAftertoneInspectProp::MedicalChart:
        if (Story->IsChartCarbonLifted())
        {
            return (CurrentPaperTiltReveal >= 0.58f)
                ? TEXT("★ 冷光斜射显影中 —— 00:17 蓝纸复写压痕清晰浮现：梁秋左手签收六份儿童应急呼吸面罩，加盖“六人转乘”而港务签收栏空白！")
                : TEXT("蓝纸压痕底联：站时 00:17，梁秋左手签收六份儿童应急呼吸面罩。轻移视角倾斜纸面，借侧方冷光细察凹陷笔锋。");
        }
        return TEXT("“温控货六箱”下写着岑遥的批注：家属床位撤销后只能从货运续领生活氧，另拨夜灯一盏（理由：怕黑）。页边还附着剂量监测注记：近三年太阳活动正值极小平静期，加上苗圃外侧双层饮用水箱夹层的含氢辐射屏蔽，六个孩子的累计剂量徽章始终稳在安全线内。下页粘着一张蓝色复写底联。");
    case EAftertoneInspectProp::Towline:
        return Story->HasFlag(TEXT("line"))
            ? TEXT("已取下双锁牵引绳！每隔一米打有一处单结，第二枚黄铜锁爪缠着黑色防滑带——立即返回潮汐泵房操作井口绞盘接出梁秋！")
            : TEXT("每隔一米打有一处单结，姓名条写着“梁秋，教幼儿打结用”。第二枚黄铜锁爪缠着黑色防滑带，方便左手旧伤单手扣合。");
    case EAftertoneInspectProp::HeightRoster:
        return TEXT("印着“家属床位暂时撤销”的合同背面，梁秋写着六行：小穗（母：陆禾）、小南、晏晏、豆子、虾米、阿照，附有身高增长刻度与报数声纹。");
    case EAftertoneInspectProp::CargoManifest:
        if (Story->IsManifestCarbonLifted())
        {
            return (CurrentPaperTiltReveal >= 0.58f)
                ? TEXT("★ 冷光斜射显影中 —— 过磅底联 00:17 压痕纤毫毕现：六份儿童呼吸面罩正送往苗圃，梁秋左手最后一笔极轻！")
                : TEXT("蓝色复写底联：站时 00:17，过磅联上六份儿童呼吸面罩还在向苗圃转运。轻移视角倾斜纸面，借冷光捕捉压痕反光。");
        }
        return TEXT("旧票“温控货六箱”在撤离当晚被货运组紧急改填为“临时转乘六人”，等床位组合册的骑缝章栏却是白的。左键揭开查看下页蓝色复写底联！");
    case EAftertoneInspectProp::CopperSeal:
        if (CopperRubProgress >= 0.995f || Story->HasFlag(TEXT("seal")))
        {
            return TEXT("★ 石墨拓印完成（100%）——边缘齿痕清晰咬在站时 00:17！独立机械签章已封存，回声纹档案库即可与事故母盘闭合证据链。");
        }
        return FAftertoneLoc::Fmt(TEXT("铅铜盘边缘压着一道独立机械齿痕（当前拓印进度 %.0f%%）。左右反复滑动视角（或按 [A/D] / [空格]）用石墨搓拓满 100%% 封存 00:17 铁证！"),
            CopperRubProgress * 100.f);
    default: return FString();
    }
    };
    return ALOC(ResolveRaw());
}

FString AAftertoneClinicCharacter::GetInspectHintBar() const
{
    const FString KInt = GetActionKeyLabel(TEXT("Interact"));
    const FString KPass = GetActionKeyLabel(TEXT("PassInspect"));
    switch (ActiveInspectProp)
    {
    case EAftertoneInspectProp::OldPass:
        if (Story && Story->IsPassTapePressed())
            return FAftertoneLoc::Fmt(TEXT("[移动视角] 倾斜借冷光细看笔锋   ｜   [%s / %s / Esc] 收回胸前"), *KInt, *KPass);
        return (FMath::Abs(FMath::UnwindDegrees(InspectTargetRot.Yaw)) >= 95.f)
            ? FAftertoneLoc::Fmt(TEXT("[鼠标左键] 用指腹压平卷起的胶带   ｜   [移动视角] 旋转   ｜   [%s / %s / Esc] 收起"), *KInt, *KPass)
            : FAftertoneLoc::Fmt(TEXT("[鼠标左键] 翻至背面   ｜   [移动视角] 旋转检视   ｜   [%s / %s / Esc] 收起"), *KInt, *KPass);
    case EAftertoneInspectProp::MedicalChart:
        return (Story && Story->IsChartCarbonLifted())
            ? FAftertoneLoc::Fmt(TEXT("[移动视角] 倾斜纸面借冷光显影 00:17 压痕   ｜   [左键] 翻合首页   ｜   [%s / Esc] 放回"), *KInt)
            : FAftertoneLoc::Fmt(TEXT("[鼠标左键] 揭开首页查看蓝色复写底联   ｜   [移动视角] 旋转   ｜   [%s / Esc] 放回"), *KInt);
    case EAftertoneInspectProp::Towline:
        return FAftertoneLoc::Fmt(TEXT("[移动视角] 旋转检查黄铜双锁与防滑缠带   ｜   [左键] 翻转 90°   ｜   [%s / Esc] 收起"), *KInt);
    case EAftertoneInspectProp::HeightRoster:
        return FAftertoneLoc::Fmt(TEXT("[移动视角] 旋转细看六名儿童身高刻度与声纹记录   ｜   [%s / Esc] 放回书桌"), *KInt);
    case EAftertoneInspectProp::CargoManifest:
        return (Story && Story->IsManifestCarbonLifted())
            ? FAftertoneLoc::Fmt(TEXT("[移动视角] 倾斜纸面借冷光显影 00:17 压痕   ｜   [左键] 翻合首页   ｜   [%s / Esc] 放回"), *KInt)
            : FAftertoneLoc::Fmt(TEXT("[鼠标左键] 揭开货运票查看 00:17 蓝色复写底联   ｜   [移动视角] 旋转   ｜   [%s / Esc] 放回"), *KInt);
    case EAftertoneInspectProp::CopperSeal:
        return (CopperRubProgress >= 0.995f)
            ? FAftertoneLoc::Fmt(TEXT("[移动视角] 细察 00:17 铅铜齿痕   ｜   [左键] 旋转 90°   ｜   [%s / Esc] 收好拓片"), *KInt)
            : FAftertoneLoc::Fmt(TEXT("[左右往复滑移 / A·D / 空格] 石墨拓印搓满 100%%   ｜   [左键] 旋转 90°   ｜   [%s / Esc] 放回"), *KInt);
    default: return FString();
    }
}

bool AAftertoneClinicCharacter::ResolveRoomSpawn(FName RoomId, FName& OutMapPath, FVector& OutLoc, FRotator& OutRot)
{
    if (RoomId == TEXT("dock"))
    {
        OutMapPath = TEXT("/Game/Maps/L_Act1_Wangchao");
        OutLoc = FVector(-620.f, 0.f, 92.f);
        OutRot = FRotator(0.f, 0.f, 0.f);
        return true;
    }
    if (RoomId == TEXT("commons"))
    {
        OutMapPath = TEXT("/Game/Maps/L_Act1_Wangchao");
        OutLoc = FVector(0.f, 0.f, 92.f);
        OutRot = FRotator(0.f, 0.f, 0.f);
        return true;
    }
    if (RoomId == TEXT("quarters"))
    {
        OutMapPath = TEXT("/Game/Maps/L_Act1_Wangchao");
        OutLoc = FVector(0.f, 620.f, 92.f);
        OutRot = FRotator(0.f, 90.f, 0.f);
        return true;
    }
    if (RoomId == TEXT("clinic"))
    {
        OutMapPath = TEXT("/Game/Maps/L_Clinic_Awakening");
        OutLoc = FVector(-85.f, 165.f, 88.f);
        OutRot = FRotator(-6.f, -65.f, 0.f);
        return true;
    }
    if (RoomId == TEXT("pumps"))
    {
        OutMapPath = TEXT("/Game/Maps/L_Medical_Lower");
        OutLoc = FVector(-780.f, 0.f, 92.f);
        OutRot = FRotator(0.f, 0.f, 0.f);
        return true;
    }
    if (RoomId == TEXT("garden"))
    {
        OutMapPath = TEXT("/Game/Maps/L_Medical_Lower");
        OutLoc = FVector(-15.f, 0.f, 92.f);
        OutRot = FRotator(0.f, 0.f, 0.f);
        return true;
    }
    if (RoomId == TEXT("cradle"))
    {
        OutMapPath = TEXT("/Game/Maps/L_Medical_Lower");
        OutLoc = FVector(820.f, 0.f, 92.f);
        OutRot = FRotator(0.f, 0.f, 0.f);
        return true;
    }
    if (RoomId == TEXT("lift"))
    {
        OutMapPath = TEXT("/Game/Maps/L_Relay_Upper");
        OutLoc = FVector(-780.f, 0.f, 92.f);
        OutRot = FRotator(0.f, 0.f, 0.f);
        return true;
    }
    if (RoomId == TEXT("archive"))
    {
        OutMapPath = TEXT("/Game/Maps/L_Relay_Upper");
        OutLoc = FVector(50.f, 0.f, 92.f);
        OutRot = FRotator(0.f, 0.f, 0.f);
        return true;
    }
    if (RoomId == TEXT("antenna"))
    {
        OutMapPath = TEXT("/Game/Maps/L_Relay_Upper");
        OutLoc = FVector(860.f, 0.f, 92.f);
        OutRot = FRotator(0.f, 0.f, 0.f);
        return true;
    }
    return false;
}

void AAftertoneClinicCharacter::BeginSoftCameraAim(const FVector& WorldTarget, float DurationSec)
{
    if (!Eyes || bV23PreviewMode || (Story && Story->IsWalkthroughActive())) return;
    const FVector EyePos = Eyes->GetComponentLocation();
    const FVector Dir = WorldTarget - EyePos;
    if (Dir.SizeSquared() < 100.f) return;
    FRotator Goal = Dir.Rotation();
    Goal.Pitch = FMath::Clamp(Goal.Pitch, -48.f, 48.f);
    Goal.Roll = 0.f;
    SoftCameraGoalRot = Goal;
    SoftCameraAimTimer = FMath::Max(0.15f, DurationSec);
    bSoftCameraAimActive = true;
}

void AAftertoneClinicCharacter::BeginArmedPhysicalHold(EAftertoneHoldKind Kind, FName TargetId, FName DecisionId, const FVector& AimTarget)
{
    HoldHud = FAftertoneHoldHudState();
    HoldHud.Kind = Kind;
    HoldHud.bArmed = true;
    HoldHud.bHolding = false;
    HoldTargetInteractId = TargetId;
    HoldPendingDecisionId = DecisionId;
    HoldValveIdx = -1;
    HoldInputSource = 0;
    HoldOverTensionSec = 0.f;
    HoldSfxPulseTimer = 0.f;
    WinchSnagStage = 0;
    bWinchInSnag = false;
    WinchCooldownSec = 0.f;

    const FString KInt = GetActionKeyLabel(TEXT("Interact"));
    if (Kind == EAftertoneHoldKind::PumpValve)
    {
        HoldHud.StageTotal = 3;
        HoldHud.ActionTitle = TEXT("拧紧高压漏汽手轮阀");
        HoldHud.StatusHint = FAftertoneLoc::Fmt(TEXT("持续按住 [%s] 分三段拧死手轮（提前松手会被高压顶回）"), *KInt);
    }
    else if (Kind == EAftertoneHoldKind::WinchHoist)
    {
        HoldHud.StageTotal = 3;
        HoldHud.ActionTitle = TEXT("井口绞盘 · 拉起保育员梁秋");
        HoldHud.StatusHint = FAftertoneLoc::Fmt(TEXT("按住 [%s / 空格] 控载提拉（张力冲红时短暂松手 0.4s 泄力）"), *KInt);
    }
    else if (Kind == EAftertoneHoldKind::LiftBreaker)
    {
        HoldHud.StageTotal = 1;
        HoldHud.ActionTitle = TEXT("PWR/06 · 拉合 48V 实体主闸");
        HoldHud.StatusHint = FAftertoneLoc::Fmt(TEXT("按住 [%s / 空格] 1.5s 合闸起升深井封存货台（松手取消）"), *KInt);
    }
    else if (Kind == EAftertoneHoldKind::DistributorFuse)
    {
        HoldHud.StageTotal = 1;
        HoldHud.ActionTitle = (DecisionId == TEXT("medical"))
            ? TEXT("主配电台 · 接入 A 路复温岑遥（不可逆）")
            : TEXT("主配电台 · 接入 B 路启动升降井（不可逆）");
        HoldHud.StatusHint = FAftertoneLoc::Fmt(TEXT("长按 [%s / 空格] 1.5s 推入电芯烧结保险片（松手中止，[Esc] 撤回）"), *KInt);
    }
    else if (Kind == EAftertoneHoldKind::DiverterLever)
    {
        HoldHud.StageTotal = 1;
        HoldHud.ActionTitle = (DecisionId == TEXT("well"))
            ? TEXT("储气分流阀 · 扳向左路保住检修井（不可逆）")
            : TEXT("储气分流阀 · 扳向右路保住第七苗圃（不可逆）");
        HoldHud.StatusHint = FAftertoneLoc::Fmt(TEXT("长按 [%s / 空格] 1.5s 扳落重型铅封拉杆（松手中止，[Esc] 撤回）"), *KInt);
    }
    else if (Kind == EAftertoneHoldKind::BeaconLever)
    {
        HoldHud.StageTotal = 1;
        HoldHud.ActionTitle = (DecisionId == TEXT("nurseryAim"))
            ? TEXT("外环引航信标 · 点亮左舷接应苗圃六童（不可逆）")
            : TEXT("外环引航信标 · 点亮右舷接应梁秋与老严（不可逆）");
        HoldHud.StatusHint = FAftertoneLoc::Fmt(TEXT("长按 [%s / 空格] 1.5s 锁定潮汛号最终靠泊舷口（松手中止，[Esc] 撤回）"), *KInt);
    }
    else if (Kind == EAftertoneHoldKind::DishBroadcast)
    {
        HoldHud.StageTotal = 12;
        HoldHud.ActionTitle = (DecisionId == TEXT("redact"))
            ? TEXT("高增益发报碟 · 推发脱敏护童复录带（死人开关）")
            : TEXT("高增益发报碟 · 推发完整事故母盘（不可撤回）");
        HoldHud.StatusHint = FAftertoneLoc::Fmt(TEXT("长按 [%s / 空格] 2.5s 死人开关向十二座港口发射（松手即中止）"), *KInt);
    }

    BeginSoftCameraAim(AimTarget, 0.42f);
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::CancelPhysicalHold(bool bShowCancelToast)
{
    const EAftertoneHoldKind PrevKind = HoldHud.Kind;
    if (PrevKind == EAftertoneHoldKind::None) return;

    if (PrevKind == EAftertoneHoldKind::WinchHoist && bLiangPumpsLocCached)
    {
        if (const int32* IdxPtr = M3CastTagToIndex.Find(TEXT("Cast_LiangQiu_Pumps")))
        {
            if (M3CastEntries.IsValidIndex(*IdxPtr) && M3CastEntries[*IdxPtr].Actor.IsValid())
            {
                M3CastEntries[*IdxPtr].Actor->SetActorLocation(LiangPumpsSavedLoc);
                if (Story && !Story->HasFlag(TEXT("rescuedLiang")))
                {
                    M3CastEntries[*IdxPtr].Actor->SetActorHiddenInGame(true);
                }
            }
        }
    }
    if (PrevKind == EAftertoneHoldKind::PumpValve && HoldValveIdx >= 0)
    {
        for (int32 k = 0; k < 2; ++k)
        {
            if (AActor* SA = SteamValveActors[k].Get())
            {
                SA->SetActorScale3D(FVector(1.f, 1.15f, 1.f));
            }
        }
    }

    HoldHud = FAftertoneHoldHudState();
    HoldTargetInteractId = NAME_None;
    HoldPendingDecisionId = NAME_None;
    HoldValveIdx = -1;
    HoldInputSource = 0;
    HoldOverTensionSec = 0.f;
    WinchSnagStage = 0;
    bWinchInSnag = false;
    WinchCooldownSec = 0.f;
    if (FPArmsHands)
    {
        FPArmsHands->SetPlayRate(1.f);
    }

    if (bShowCancelToast && HudWidget.IsValid())
    {
        if (PrevKind == EAftertoneHoldKind::DishBroadcast)
        {
            HudWidget->PushToast(TEXT("已松手撤回发射——母盘尚未离站"));
        }
        else if (PrevKind == EAftertoneHoldKind::DistributorFuse || PrevKind == EAftertoneHoldKind::DiverterLever || PrevKind == EAftertoneHoldKind::BeaconLever)
        {
            HudWidget->PushToast(TEXT("已撤回操作——尚未落锁，你仍可再查一查"));
        }
        else if (PrevKind == EAftertoneHoldKind::LiftBreaker)
        {
            HudWidget->PushToast(TEXT("48V 主闸保持待命——走近配电柜可随时长按 [E] 合闸"));
        }
    }
}

void AAftertoneClinicCharacter::CommitCompletedPhysicalHold()
{
    const EAftertoneHoldKind Kind = HoldHud.Kind;
    const FName Decision = HoldPendingDecisionId;
    const int32 VIdx = HoldValveIdx;

    // Clear hold state FIRST so re-entrant OnStoryStateChanged / HUD rebuild sees clean state!
    HoldHud = FAftertoneHoldHudState();
    HoldTargetInteractId = NAME_None;
    HoldPendingDecisionId = NAME_None;
    HoldValveIdx = -1;
    HoldInputSource = 0;
    HoldOverTensionSec = 0.f;
    WinchSnagStage = 0;
    bWinchInSnag = false;
    if (FPArmsHands)
    {
        FPArmsHands->SetPlayRate(1.f);
    }

    if (!Story) return;

    if (Kind == EAftertoneHoldKind::PumpValve && VIdx >= 0)
    {
        Story->InteractPumpValve(VIdx);
    }
    else if (Kind == EAftertoneHoldKind::WinchHoist)
    {
        if (bLiangPumpsLocCached)
        {
            if (const int32* IdxPtr = M3CastTagToIndex.Find(TEXT("Cast_LiangQiu_Pumps")))
            {
                if (M3CastEntries.IsValidIndex(*IdxPtr) && M3CastEntries[*IdxPtr].Actor.IsValid())
                {
                    M3CastEntries[*IdxPtr].Actor->SetActorLocation(LiangPumpsSavedLoc);
                }
            }
        }
        AddCameraShake(0.28f);
        Story->TriggerInteract(TEXT("winch"));
    }
    else if (Kind == EAftertoneHoldKind::LiftBreaker)
    {
        AddCameraShake(0.32f);
        Story->CircuitEnergizePhysical();
    }
    else if (Kind == EAftertoneHoldKind::DistributorFuse
        || Kind == EAftertoneHoldKind::DiverterLever
        || Kind == EAftertoneHoldKind::BeaconLever
        || Kind == EAftertoneHoldKind::DishBroadcast)
    {
        AddCameraShake(Kind == EAftertoneHoldKind::DishBroadcast ? 0.36f : 0.28f);
        Story->CommitArmedDecision(Decision);
    }
}

void AAftertoneClinicCharacter::UpdatePhysicalHoldSystem(float DeltaSeconds)
{
    if (HoldHud.Kind == EAftertoneHoldKind::None || !HoldHud.bArmed) return;
    const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.05f);

    if (HoldHud.Kind == EAftertoneHoldKind::PumpValve)
    {
        if (HoldHud.bHolding)
        {
            // v3.1: If the 7.7s valve pressure cycle flips back to burst mid-crank, steam interrupts & pushes back!
            if (Story && !Story->IsWalkthroughActive() && (HoldValveIdx == 0 || HoldValveIdx == 2) && GetWorld())
            {
                const int32 SteamIdx = (HoldValveIdx == 0) ? 0 : 1;
                bool bBurst = false, bWarn = false;
                if (GetPumpValveHazardPhase(SteamIdx, GetWorld()->GetTimeSeconds(), bBurst, bWarn) && bBurst)
                {
                    const FVector SLoc = SteamValveActors[SteamIdx].IsValid() ? SteamValveActors[SteamIdx]->GetActorLocation() : GetActorLocation();
                    CancelPhysicalHold(false);
                    ApplyPumpValveSteamBlast(SteamIdx, SLoc);
                    return;
                }
            }
            // 3-stage increasing torque resistance across 2.2s (120 / 240 / 360 deg!)
            const int32 Stage = (HoldHud.Progress < 0.33f) ? 1 : ((HoldHud.Progress < 0.66f) ? 2 : 3);
            const float StageRate = (Stage == 1) ? 0.56f : ((Stage == 2) ? 0.44f : 0.34f);
            HoldHud.Progress = FMath::Min(1.f, HoldHud.Progress + StageRate * Dt);
            HoldHud.Tension = FMath::Clamp(0.28f + HoldHud.Progress * 0.62f, 0.f, 1.f);
            HoldHud.StageIndex = Stage;
            HoldHud.StatusHint = FAftertoneLoc::Fmt(TEXT("阶段 %d / 3 · 高压蒸汽收窄中（%.0f° / 360°）"), Stage, HoldHud.Progress * 360.f);

            const float TargetDeg = HoldHud.Progress * 360.f;
            const float DeltaDeg = TargetDeg - ValveLastVisualDeg;
            if (FMath::Abs(DeltaDeg) > 0.05f && PumpValveActors.IsValidIndex(HoldValveIdx) && PumpValveActors[HoldValveIdx].IsValid())
            {
                if (AAftertoneInteractableActor* IA = Cast<AAftertoneInteractableActor>(PumpValveActors[HoldValveIdx].Get()))
                {
                    if (IA->PrimaryMesh)
                    {
                        IA->PrimaryMesh->AddLocalRotation(FQuat(FVector::RightVector, FMath::DegreesToRadians(DeltaDeg)));
                    }
                }
                ValveLastVisualDeg = TargetDeg;
            }
            AddCameraShake(0.05f * Stage * Dt * 12.f);
            HoldSfxPulseTimer -= Dt;
            if (HoldSfxPulseTimer <= 0.f)
            {
                HoldSfxPulseTimer = 0.55f;
                PlayOneShotSfx(TEXT("/Game/Audio/M3/SFX/sfx_hyd_valve"), 0.50f + 0.12f * Stage);
            }
            if (HoldHud.Progress >= 1.f)
            {
                CommitCompletedPhysicalHold();
            }
        }
        else
        {
            // Smooth visual rebound if released partway
            const float TargetDeg = HoldHud.Progress * 360.f;
            const float DeltaDeg = TargetDeg - ValveLastVisualDeg;
            if (FMath::Abs(DeltaDeg) > 0.1f && PumpValveActors.IsValidIndex(HoldValveIdx) && PumpValveActors[HoldValveIdx].IsValid())
            {
                if (AAftertoneInteractableActor* IA = Cast<AAftertoneInteractableActor>(PumpValveActors[HoldValveIdx].Get()))
                {
                    if (IA->PrimaryMesh)
                    {
                        IA->PrimaryMesh->AddLocalRotation(FQuat(FVector::RightVector, FMath::DegreesToRadians(DeltaDeg)));
                    }
                }
                ValveLastVisualDeg = TargetDeg;
            }
        }
        return;
    }

    if (HoldHud.Kind == EAftertoneHoldKind::WinchHoist)
    {
        // Cache Liang Qiu's Pumps deck position once so we can physically hoist her up out of the well!
        if (!bLiangPumpsLocCached)
        {
            if (const int32* IdxPtr = M3CastTagToIndex.Find(TEXT("Cast_LiangQiu_Pumps")))
            {
                if (M3CastEntries.IsValidIndex(*IdxPtr) && M3CastEntries[*IdxPtr].Actor.IsValid())
                {
                    LiangPumpsSavedLoc = M3CastEntries[*IdxPtr].Actor->GetActorLocation();
                    bLiangPumpsLocCached = true;
                }
            }
        }

        // Scripted snag zones around 34% and 70% progress -> narrative breathing pauses!
        if (!bWinchInSnag && WinchSnagStage == 0 && HoldHud.Progress >= 0.33f)
        {
            bWinchInSnag = true;
            WinchSnagStage = 1;
            WinchCooldownSec = 0.f;
            PlayOneShotSfx(TEXT("/Game/Audio/M3/SFX/sfx_hyd_valve"), 0.78f);
            AddCameraShake(0.22f);
        }
        else if (!bWinchInSnag && WinchSnagStage == 1 && HoldHud.Progress >= 0.69f)
        {
            bWinchInSnag = true;
            WinchSnagStage = 2;
            WinchCooldownSec = 0.f;
            PlayOneShotSfx(TEXT("/Game/Audio/M3/SFX/sfx_hyd_valve"), 0.82f);
            AddCameraShake(0.24f);
        }

        if (HoldHud.bHolding)
        {
            if (bWinchInSnag)
            {
                HoldHud.Tension = FMath::Min(1.0f, HoldHud.Tension + 1.35f * Dt);
                HoldHud.Progress = FMath::Min(1.f, HoldHud.Progress + 0.025f * Dt);
                HoldHud.bOverTension = (HoldHud.Tension >= 0.78f);
                HoldHud.StatusHint = TEXT("⚠ 钢缆挂蹭管口张力冲红！短暂松手 0.4 秒泄力！");
                AddCameraShake(0.18f * Dt * 10.f);
                if (HoldHud.Tension >= 0.99f)
                {
                    HoldOverTensionSec += Dt;
                    if (HoldOverTensionSec >= 0.80f)
                    {
                        // Clutch overload slip: NEVER snaps rope, ONLY slips back 12% and teaches the beat!
                        HoldOverTensionSec = 0.f;
                        HoldHud.Progress = FMath::Max(0.f, HoldHud.Progress - 0.12f);
                        HoldHud.Tension = 0.36f;
                        HoldHud.bOverTension = false;
                        bWinchInSnag = false;
                        PlayOneShotSfx(TEXT("/Game/Audio/M4/SFX/sfx_breaker_trip"), 0.85f);
                        AddCameraShake(0.42f);
                        if (HudWidget.IsValid())
                        {
                            HudWidget->PushToast(TEXT("梁秋：“绳子卡管口了，松一松再拉！”（离合过载打滑，拉升进度略微回退）"));
                        }
                    }
                }
            }
            else
            {
                HoldOverTensionSec = 0.f;
                HoldHud.Progress = FMath::Min(1.f, HoldHud.Progress + 0.125f * Dt); // ~8.0s active pulling + 2x 0.4s pauses!
                HoldHud.Tension = FMath::FInterpTo(HoldHud.Tension, 0.42f + 0.16f * FMath::Sin(HoldHud.Progress * 18.f), Dt, 5.f);
                HoldHud.bOverTension = false;
                HoldHud.StageIndex = FMath::Clamp(1 + FMath::FloorToInt(HoldHud.Progress * 3.f), 1, 3);
                HoldHud.StatusHint = (HoldHud.Progress < 0.50f)
                    ? TEXT("双锁牵引绳绷紧起升……井底传来水滴与梁秋沉重的喘息声")
                    : TEXT("快拉到井口了！井下微光映出梁秋的身影，稳住拉上来！");
                AddCameraShake(0.06f * Dt * 10.f);
                HoldSfxPulseTimer -= Dt;
                if (HoldSfxPulseTimer <= 0.f)
                {
                    HoldSfxPulseTimer = 1.15f;
                    PlayOneShotSfx(TEXT("/Game/Audio/M3/SFX/sfx_winch_hoist"), 0.48f);
                }
            }
        }
        else
        {
            HoldOverTensionSec = 0.f;
            HoldHud.Tension = FMath::Max(0.10f, HoldHud.Tension - 1.45f * Dt);
            HoldHud.bOverTension = false;
            if (bWinchInSnag)
            {
                WinchCooldownSec += Dt;
                HoldHud.StatusHint = TEXT("正在泄力松扣……听见井下梁秋呼喊");
                if (WinchCooldownSec >= 0.40f)
                {
                    bWinchInSnag = false;
                    WinchCooldownSec = 0.f;
                    PlayOneShotSfx(TEXT("/Game/Audio/M3/SFX/sfx_pipe_cough_wrench"), 0.72f);
                    if (HudWidget.IsValid())
                    {
                        HudWidget->PushToast(WinchSnagStage == 1
                            ? TEXT("井下传来梁秋喘息：“绳扣咬住了，左手借到力了——继续拉！”")
                            : TEXT("井口水声越来越近：“看见你的灯了，最后一段，稳住拉上来！”"));
                    }
                    HoldHud.StatusHint = TEXT("挂蹭已解开！按住 [E / 空格] 继续把梁秋拉出井口");
                }
            }
            else
            {
                HoldHud.StatusHint = TEXT("制动锁已咬住当前高度——按住 [E / 空格] 继续拉升梁秋");
            }
        }

        // Visually raise Liang Qiu out of the maintenance well as progress climbs above 55%!
        if (bLiangPumpsLocCached && HoldHud.Progress >= 0.55f)
        {
            if (const int32* IdxPtr = M3CastTagToIndex.Find(TEXT("Cast_LiangQiu_Pumps")))
            {
                if (M3CastEntries.IsValidIndex(*IdxPtr) && M3CastEntries[*IdxPtr].Actor.IsValid())
                {
                    AActor* LiangAct = M3CastEntries[*IdxPtr].Actor.Get();
                    LiangAct->SetActorHiddenInGame(false);
                    const float RiseT = FMath::Clamp((HoldHud.Progress - 0.55f) / 0.45f, 0.f, 1.f);
                    LiangAct->SetActorLocation(LiangPumpsSavedLoc - FVector(0.f, 0.f, FMath::Lerp(145.f, 0.f, RiseT)));
                }
            }
        }

        if (HoldHud.Progress >= 1.f)
        {
            CommitCompletedPhysicalHold();
        }
        return;
    }

    // Heavy 3D Switch / Irreversible Decision Holds (LiftBreaker 1.5s, Fuse/Diverter/Beacon 1.5s, DishBroadcast 2.5s!)
    const float RequiredSec = (HoldHud.Kind == EAftertoneHoldKind::DishBroadcast) ? 2.50f : 1.50f;
    if (HoldHud.bHolding)
    {
        HoldHud.Progress = FMath::Min(1.f, HoldHud.Progress + Dt / RequiredSec);
        HoldHud.Tension = HoldHud.Progress;
        AddCameraShake((0.05f + 0.16f * HoldHud.Progress) * Dt * 12.f);

        if (HoldHud.Kind == EAftertoneHoldKind::DishBroadcast)
        {
            const int32 Ports = FMath::Clamp(FMath::FloorToInt(HoldHud.Progress * 12.f), 0, 12);
            if (Ports != HoldHud.StageIndex)
            {
                HoldHud.StageIndex = Ports;
                PlayOneShotSfx(TEXT("/Game/Audio/M4/SFX/sfx_rf_sample"), 0.45f + 0.03f * Ports);
            }
            HoldHud.StatusHint = FAftertoneLoc::Fmt(TEXT("不可撤回死人开关蓄能推发中……已连通东海近岸回收港 %d / 12（松手中止）"), Ports);
        }
        else if (HoldHud.Kind == EAftertoneHoldKind::LiftBreaker)
        {
            HoldHud.StatusHint = FAftertoneLoc::Fmt(TEXT("48V 直流主闸蓄力咬合中 %.0f%%……准备起升深井货台"), HoldHud.Progress * 100.f);
        }
        else
        {
            HoldHud.StatusHint = FAftertoneLoc::Fmt(TEXT("重型联锁蓄力提交中 %.0f%%（不可逆，松手立即中止）"), HoldHud.Progress * 100.f);
        }

        if (HoldHud.Progress >= 1.f)
        {
            CommitCompletedPhysicalHold();
        }
    }
    else if (HoldHud.Progress > 0.f)
    {
        HoldHud.Progress = FMath::Max(0.f, HoldHud.Progress - Dt * 1.8f);
        HoldHud.Tension = HoldHud.Progress;
    }
}

void AAftertoneClinicCharacter::TriggerContactMicWallPing()
{
    if (!Eyes || !GetWorld() || !Story) return;
    if (AcousticPingTimer > 0.45f) return; // gentle anti-spam cooldown

    const FVector Start = Eyes->GetComponentLocation();
    const FVector End = Start + Eyes->GetForwardVector() * 280.f;
    FCollisionQueryParams Params(SCENE_QUERY_STAT(AftertoneWallPing), false, this);
    FHitResult Hit;
    const bool bHit = GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params);

    PlayFPAction(TEXT("press"), 0.46f);
    PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_knock_short"), 0.72f);
    AddCameraShake(0.06f);
    AcousticPingTimer = 1.05f;

    GetWorldTimerManager().ClearTimer(AcousticPingReplyTimer);
    // Clear previous directional sonar reply immediately so air-swings & valve knocks never retain stale bearings!
    PingReplySonarTimer = 0.f;
    bPingReplyIsLiving = false;
    PingReplyLabel.Empty();
    ActivePingReplyWorldLoc = FVector::ZeroVector;

    bLastWallPingHitSurface = bHit;
    if (!bHit)
    {
        AcousticPingFeedback = TEXT("空挥——靠近舱壁、管道或阀门 2.5 米内敲击可监听回声");
        return;
    }

    const FVector P = Hit.ImpactPoint;
    if (bIsMedicalLowerLevel)
    {
        // Check leaking vs benign pump valves
        for (int32 vi = 0; vi < 4; ++vi)
        {
            if (PumpValveActors.IsValidIndex(vi) && PumpValveActors[vi].IsValid()
                && FVector::Dist(P, PumpValveActors[vi]->GetActorLocation()) < 140.f)
            {
                const bool bFaulty = (vi == 0 || vi == 2) && !Story->IsPumpValveFixed(vi);
                if (bFaulty)
                {
                    AcousticPingFeedback = FAftertoneLoc::Fmt(TEXT("V-0%d 管壁回声尖锐啸叫——高压蒸汽正在剧烈泄漏！长按 [E] 拧死！"), vi + 1);
                    PlayOneShotSfx(TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss"), 0.72f);
                }
                else
                {
                    AcousticPingFeedback = FAftertoneLoc::Fmt(TEXT("V-0%d 管壁回声沉闷平稳——主密封完好，无需关断"), vi + 1);
                }
                return;
            }
        }
        // Nursery door response knock!
        if (!Story->HasFlag(TEXT("resonance")) && FVector::Dist(P, FVector(65.f, 0.f, 130.f)) < 240.f)
        {
            AcousticPingFeedback = TEXT("敲击苗圃钢门……门后传来三短一长极轻回敲，孩子们听见你了！");
            EmitDirectionalPingReply(FVector(352.f, 138.f, 108.f), TEXT("第七苗圃 · 三短一长回敲"), true);
            FTimerDelegate Del = FTimerDelegate::CreateLambda([WeakThis = TWeakObjectPtr<AAftertoneClinicCharacter>(this)]()
            {
                if (WeakThis.IsValid())
                {
                    WeakThis->PlayOneShotSfx(TEXT("/Game/Audio/M3/SFX/sfx_pipe_child_taps"), 0.78f);
                }
            });
            GetWorldTimerManager().SetTimer(AcousticPingReplyTimer, Del, 0.48f, false);
            return;
        }
        // Liang Qiu shaft / pipes / vent grate response!
        if (!Story->HasFlag(TEXT("rescuedLiang")) && !Story->HasFlag(TEXT("nursery"))
            && (FVector::Dist(P, FVector(-295.f, -305.f, 135.f)) < 280.f || Story->IsInsideVentTunnel()))
        {
            AcousticPingFeedback = TEXT("管壁传回两下扳手轻响——井底的梁秋回应了你！");
            EmitDirectionalPingReply(FVector(-480.f, -90.f, 65.f), TEXT("检修井底 · 梁秋扳手回敲"), true);
            FTimerDelegate Del = FTimerDelegate::CreateLambda([WeakThis = TWeakObjectPtr<AAftertoneClinicCharacter>(this)]()
            {
                if (WeakThis.IsValid())
                {
                    WeakThis->PlayOneShotSfx(TEXT("/Game/Audio/M3/SFX/sfx_pipe_cough_wrench"), 0.80f);
                }
            });
            GetWorldTimerManager().SetTimer(AcousticPingReplyTimer, Del, 0.54f, false);
            return;
        }
        // Ship-wide fallback in Medical Lower: distant spatial reply from nearest living sector!
        const bool bLiangInShaft = !Story->HasFlag(TEXT("rescuedLiang")) && !Story->HasFlag(TEXT("nursery"));
        const FVector LivingLoc = bLiangInShaft ? FVector(-480.f, -90.f, 65.f) : FVector(352.f, 138.f, 108.f);
        const float DistM = FVector::Dist(P, LivingLoc) * 0.01f;
        const float Atten = FMath::Clamp(1.0f - (DistM / 18.0f), 0.25f, 0.80f);
        AcousticPingFeedback = FAftertoneLoc::Fmt(TEXT("钢壁远端（约 %.1f m）传来微弱金属回敲——雷达已锁定生还者方位！"), DistM);
        EmitDirectionalPingReply(LivingLoc, bLiangInShaft ? TEXT("远端管网 · 梁秋回音") : TEXT("远端舱壁 · 苗圃轻敲"), true);
        FTimerDelegate Del = FTimerDelegate::CreateLambda([WeakThis = TWeakObjectPtr<AAftertoneClinicCharacter>(this), Atten, bLiangInShaft]()
        {
            if (WeakThis.IsValid())
            {
                WeakThis->PlayOneShotSfx(bLiangInShaft ? TEXT("/Game/Audio/M3/SFX/sfx_pipe_cough_wrench") : TEXT("/Game/Audio/M3/SFX/sfx_pipe_child_taps"), Atten);
            }
        });
        GetWorldTimerManager().SetTimer(AcousticPingReplyTimer, Del, 0.52f, false);
        return;
    }
    else if (bIsClinicLevel)
    {
        // v3.3: L_Clinic_Awakening bulkhead knocking -> Cen Yao cryo-pod glass resonance & Liang Qiu below pumps bulkhead!
        if (FVector::Dist(P, FVector(-115.f, -435.f, 125.f)) < 260.f)
        {
            AcousticPingFeedback = TEXT("南侧泵房隔墙下传来两声沉闷扳手回敲——下层泵井里有人在回应你！");
            EmitDirectionalPingReply(FVector(-115.f, -435.f, 125.f), TEXT("下层泵井 · 梁秋扳手回应"), true);
            FTimerDelegate Del = FTimerDelegate::CreateLambda([WeakThis = TWeakObjectPtr<AAftertoneClinicCharacter>(this)]()
            {
                if (WeakThis.IsValid())
                {
                    WeakThis->PlayOneShotSfx(TEXT("/Game/Audio/M3/SFX/sfx_pipe_cough_wrench"), 0.72f);
                }
            });
            GetWorldTimerManager().SetTimer(AcousticPingReplyTimer, Del, 0.52f, false);
            return;
        }
        const float DistCenM = FVector::Dist(P, FVector(0.f, 12.f, 122.f)) * 0.01f;
        const float Atten = FMath::Clamp(1.0f - (DistCenM / 12.0f), 0.35f, 0.85f);
        AcousticPingFeedback = Story->HasFlag(TEXT("awakened"))
            ? TEXT("诊疗室冷眠舱体共鸣清亮——岑遥轻轻敲回两下：“阿澄，我在听。”")
            : TEXT("冷眠舱玻璃与舱壁传出极缓慢的低频心跳共振——岑遥的生命维持仍在运转！");
        EmitDirectionalPingReply(FVector(0.f, 12.f, 122.f), TEXT("低温冷眠舱 · 岑遥脉搏回声"), true);
        FTimerDelegate Del = FTimerDelegate::CreateLambda([WeakThis = TWeakObjectPtr<AAftertoneClinicCharacter>(this), Atten]()
        {
            if (WeakThis.IsValid())
            {
                WeakThis->PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_knock_short"), Atten);
            }
        });
        GetWorldTimerManager().SetTimer(AcousticPingReplyTimer, Del, 0.44f, false);
        return;
    }
    else if (bIsRelayUpperLevel)
    {
        if (!Story->HasFlag(TEXT("circuit")) && FVector::Dist(P, FVector(-520.f, 295.f, 145.f)) < 320.f)
        {
            AcousticPingFeedback = TEXT("墙内线槽回响刺耳的直流逆变纹波与碳化爬电嗡鸣——声呐已标定 C 支路 0.2 MΩ 绝缘击穿方位！");
            EmitDirectionalPingReply(FVector(-631.5f, 268.f, 145.f), TEXT("C 支路 · 0.2 MΩ 碳化爬电嗡鸣"), false);
            PlayOneShotSfx(TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"), 0.78f);
            return;
        }
        // Distant lower-deck hull reply from trapped survivors below Cargo Lift!
        const FVector WellLoc(-600.f, -200.f, 60.f);
        const float DistM = FVector::Dist(P, WellLoc) * 0.01f;
        const float Atten = FMath::Clamp(1.0f - (DistM / 24.0f), 0.28f, 0.72f);
        AcousticPingFeedback = TEXT("升降井下层船体深处回荡着极远的三短一长轻敲……下方隔舱有人活着");
        EmitDirectionalPingReply(WellLoc, TEXT("下层船体 · 三短一长求生回响"), true);
        FTimerDelegate Del = FTimerDelegate::CreateLambda([WeakThis = TWeakObjectPtr<AAftertoneClinicCharacter>(this), Atten]()
        {
            if (WeakThis.IsValid())
            {
                WeakThis->PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_hull_knock_sssl"), Atten);
            }
        });
        GetWorldTimerManager().SetTimer(AcousticPingReplyTimer, Del, 0.56f, false);
        return;
    }
    else if (bIsAct1Level)
    {
        // Act1 ship-wide bulkhead knock -> directional distance-attenuated SSSL reply from Clinic/Nursery bulkhead!
        const FVector ReplyTarget = (P.X < -100.f) ? FVector(-440.f, 0.f, 125.f) : FVector(434.f, -155.f, 130.f);
        const float DistM = FVector::Dist(P, ReplyTarget) * 0.01f;
        const float Atten = FMath::Clamp(1.0f - (DistM / 18.0f), 0.30f, 0.78f);
        AcousticPingFeedback = (P.X < -100.f)
            ? TEXT("气闸钢壁深处回荡着三短一长余响……雷达已标定生还回敲方位！")
            : TEXT("东南侧低温诊疗室方向穿过舱壁传回微弱三短一长轻敲……站内有人活着！");
        EmitDirectionalPingReply(ReplyTarget, TEXT("站内深处 · 三短一长回敲"), true);
        FTimerDelegate Del = FTimerDelegate::CreateLambda([WeakThis = TWeakObjectPtr<AAftertoneClinicCharacter>(this), Atten]()
        {
            if (WeakThis.IsValid())
            {
                WeakThis->PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_hull_knock_sssl"), Atten);
            }
        });
        GetWorldTimerManager().SetTimer(AcousticPingReplyTimer, Del, 0.50f, false);
        return;
    }

    AcousticPingFeedback = TEXT("舱壁金属回声空旷平稳（420 km 近地轨道外壳，无异常空腔）");
}

void AAftertoneClinicCharacter::OnAcousticEchoTriggered(const FString& Title, const FString& Quote, const FString& SfxPath)
{
    if (Story && Story->IsWalkthroughActive()) return;
    if (Story) Story->UnlockPlatformAchievement(TEXT("ACH_FIRST_SONAR_ECHO"));
    EchoMemoryTitle = Title;
    EchoMemoryQuote = Quote;
    EchoMemoryTimer = 5.8f;
    EmotionalBreathTimer = FMath::Max(EmotionalBreathTimer, 2.8f);
    if (!SfxPath.IsEmpty())
    {
        if (USoundBase* Sfx = GetCachedSound(SfxPath, !SfxPath.Contains(TEXT("/Voices/"))))
        {
            const bool bVoiceEcho = SfxPath.Contains(TEXT("/Voices/"));
            // Play at haunted slightly lowered pitch for authentic spatial memory resonance, live-tracked for slider scaling!
            SpawnTrackedSound2D(Sfx, 0.72f, 0.90f, bVoiceEcho);
        }
    }
}

void AAftertoneClinicCharacter::OnNurseryKnockBeat(int32 BeatCount)
{
    if (Story && Story->IsWalkthroughActive()) return;
    GetWorldTimerManager().ClearTimer(NurseryKnockResponseTimer);
    if (BeatCount == 3)
    {
        // 3-beat emotional progression: soft hurried children footsteps & bated breath behind steel bulkhead!
        FTimerDelegate Del = FTimerDelegate::CreateLambda([WeakThis = TWeakObjectPtr<AAftertoneClinicCharacter>(this)]()
        {
            if (WeakThis.IsValid())
            {
                WeakThis->PlayOneShotSfx(TEXT("/Game/V23/Audio/sfx_step_wood_01"), 0.36f);
                WeakThis->PlayOneShotSfx(TEXT("/Game/V23/Audio/sfx_hand_rustle"), 0.42f);
            }
        });
        GetWorldTimerManager().SetTimer(NurseryKnockResponseTimer, Del, 0.18f, false);
    }
    else if (BeatCount == 4)
    {
        // Beat 4: Xiao Sui replies with one gentle knock from inside before latch slides!
        FTimerDelegate Del = FTimerDelegate::CreateLambda([WeakThis = TWeakObjectPtr<AAftertoneClinicCharacter>(this)]()
        {
            if (WeakThis.IsValid())
            {
                WeakThis->PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_knock_short"), 0.65f);
            }
        });
        GetWorldTimerManager().SetTimer(NurseryKnockResponseTimer, Del, 0.22f, false);
    }
}

void AAftertoneClinicCharacter::SetGameplayMpcScalar(FName ParamName, float Value)
{
    if (GameplayMPC && GetWorld())
    {
        UKismetMaterialLibrary::SetScalarParameterValue(GetWorld(), GameplayMPC, ParamName, Value);
    }
}

void AAftertoneClinicCharacter::OnChildRollCallMatched(int32 ChildIdx)
{
    if (ChildIdx >= 0 && ChildIdx < 6)
    {
        KidSmileTimers[ChildIdx] = 4.6f;
        if (ChildIdx == 0)
        {
            ActiveHeroSpeakerTag = TEXT("Cast_XiaoSui_Garden");
            HeroSpeechTimer = 2.6f;
        }
    }
}

void AAftertoneClinicCharacter::InitPhase2VisualAndScreenSystems()
{
    UWorld* W = GetWorld();
    if (!W) return;

    // 1. Phase 2 A1/A4: Load shared Gameplay MPC & M_PP_SteamLensMist (strictly 0.0 passthrough when inactive, zero Exposure/Lumen override!)
    GameplayMPC = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/V30/MPC_V30_Gameplay"));
    SteamMistPPMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/V30/Materials/M_PP_SteamLensMist"));
    SteamMistBlendableIdx = INDEX_NONE;
    if (Eyes && SteamMistPPMaterial)
    {
        Eyes->PostProcessSettings.AddBlendable(SteamMistPPMaterial, 0.f);
        SteamMistBlendableIdx = Eyes->PostProcessSettings.WeightedBlendables.Array.Num() - 1;
    }
    SetGameplayMpcScalar(TEXT("SteamMistAlpha"), 0.f);
    SetGameplayMpcScalar(TEXT("PaperTiltReveal"), 0.f);

    // 2. Spawn single transient host actor for this level's read-only 3D diegetic telemetry screens & non-shadowing vent grate glow
    DiegeticScreenComps.Empty();
    VentGrateGlowLight.Reset();
    bDiegeticInitialRedrawDone = false;
    DiegeticRedrawAccum = 0.f;

    FActorSpawnParameters SP;
    SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    SP.ObjectFlags |= RF_Transient;
    AActor* Host = W->SpawnActor<AActor>(AActor::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SP);
    if (!Host) return;
    USceneComponent* Root = NewObject<USceneComponent>(Host, TEXT("Phase2Root"));
    Host->SetRootComponent(Root);
    Root->RegisterComponent();
    Phase2HelperActor = Host;

    // Below-grate warm lantern glow inside L_Medical_Lower vent (non-shadowing -> 0 VSM impact!)
    if (bIsMedicalLowerLevel)
    {
        UPointLightComponent* GrateLight = NewObject<UPointLightComponent>(Host, TEXT("VentGrateGlowLight"));
        GrateLight->SetupAttachment(Root);
        GrateLight->SetWorldLocation(FVector(-160.f, 0.f, 392.f));
        GrateLight->SetLightColor(FLinearColor(1.0f, 0.62f, 0.24f, 1.f));
        GrateLight->SetIntensity(0.f);
        GrateLight->SetAttenuationRadius(260.f);
        GrateLight->SetCastShadows(false);
        GrateLight->SetIndirectLightingIntensity(0.f);
        GrateLight->RegisterComponent();
        VentGrateGlowLight = GrateLight;
    }

    // 3. Phase 2 A3: 5 Read-Only 3D Machine Telemetry Screens (exact anchors calibrated by visual-director!)
    // Strict M5 Pro discipline: 512x256, bManuallyRedraw=true (10Hz strictly when < 600cm), NoShadow, NoDF, NoLumenGI, NoCollision, Opaque!
    struct FDiegeticScreenSpec
    {
        FName ScreenId;
        FVector Loc;
        FRotator Rot;
        FVector Scale;
    };
    TArray<FDiegeticScreenSpec> Specs;
    if (bIsAct1Level)
    {
        Specs.Add({ TEXT("COM02"), FVector(-627.0f, -191.9f, 119.7f), FRotator(0.f, 90.f, 0.f), FVector(1.0f, 0.075f, 0.075f) });
    }
    else if (bIsMedicalLowerLevel)
    {
        Specs.Add({ TEXT("HYD04"), FVector(-600.0f, 307.8f, 152.0f), FRotator(0.f, -90.f, 0.f), FVector(1.0f, 0.252f, 0.324f) });
        Specs.Add({ TEXT("ACU12"), FVector(41.3f, -145.0f, 148.0f), FRotator(0.f, 180.f, 0.f), FVector(1.0f, 0.186f, 0.254f) });
    }
    else if (bIsRelayUpperLevel)
    {
        Specs.Add({ TEXT("MAG09"), FVector(120.0f, -217.8f, 117.5f), FRotator(0.f, 90.f, 0.f), FVector(1.0f, 0.08594f, 0.05625f) });
        Specs.Add({ TEXT("RF17_CXNAV"), FVector(1086.0f, 0.0f, 109.5f), FRotator(48.0f, 180.0f, 0.0f), FVector(1.0f, 0.150f, 0.120f) });
    }

    for (const FDiegeticScreenSpec& Spec : Specs)
    {
        UWidgetComponent* WC = NewObject<UWidgetComponent>(Host, *FString::Printf(TEXT("DiegeticScreen_%s"), *Spec.ScreenId.ToString()));
        if (!WC) continue;
        WC->SetupAttachment(Root);
        WC->SetWorldLocation(Spec.Loc);
        WC->SetWorldRotation(Spec.Rot);
        WC->SetWorldScale3D(Spec.Scale);
        WC->SetWidgetSpace(EWidgetSpace::World);
        WC->SetGeometryMode(EWidgetGeometryMode::Plane);
        WC->SetDrawSize(FVector2D(512.f, 256.f));
        WC->SetDrawAtDesiredSize(false);
        WC->SetPivot(FVector2D(0.5f, 0.5f));
        WC->SetBlendMode(EWidgetBlendMode::Opaque);
        WC->SetBackgroundColor(FLinearColor(0.012f, 0.028f, 0.036f, 1.f));
        WC->SetManuallyRedraw(true);
        WC->SetRedrawTime(0.f);
        WC->SetTickWhenOffscreen(false);
        WC->SetCastShadow(false);
        WC->bAffectDistanceFieldLighting = false;
        WC->bAffectDynamicIndirectLighting = false;
        WC->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        WC->SetTwoSided(false);
        if (Spec.ScreenId == TEXT("HYD04"))
        {
            // Dim legacy 2D HYD/04 wallboard behind the v3.3 3D twin-cylinder manifold to reduce double-signage clutter
            WC->SetTintColorAndOpacity(FLinearColor(0.24f, 0.30f, 0.32f, 1.f));
        }
        WC->RegisterComponent();
        WC->SetSlateWidget(SAftertoneHUD::CreateDiegeticScreenWidget(Spec.ScreenId, Story));
        WC->RequestRedraw();
        DiegeticScreenComps.Add(WC);
    }
}

void AAftertoneClinicCharacter::UpdateDiegetic3DScreens(float DeltaSeconds)
{
    if (DiegeticScreenComps.Num() == 0) return;

    // Guarantee one crisp initial draw on Tick 1 across all screens so distant screens never render blank!
    if (!bDiegeticInitialRedrawDone)
    {
        bDiegeticInitialRedrawDone = true;
        for (const TWeakObjectPtr<UWidgetComponent>& WeakWC : DiegeticScreenComps)
        {
            if (UWidgetComponent* WC = WeakWC.Get())
            {
                WC->RequestRedraw();
            }
        }
        return;
    }

    // Strict 10 Hz manual redraw budget ONLY for screens within 600 cm of player!
    DiegeticRedrawAccum += DeltaSeconds;
    if (DiegeticRedrawAccum < 0.10f) return;
    DiegeticRedrawAccum = 0.f;

    const FVector PlayerLoc = GetActorLocation();
    constexpr float MaxDistSq = 600.f * 600.f;
    for (const TWeakObjectPtr<UWidgetComponent>& WeakWC : DiegeticScreenComps)
    {
        if (UWidgetComponent* WC = WeakWC.Get())
        {
            if (FVector::DistSquared(PlayerLoc, WC->GetComponentLocation()) <= MaxDistSq)
            {
                WC->RequestRedraw();
            }
        }
    }
}

void AAftertoneClinicCharacter::UpdatePhase2PropInspectLight(float DeltaSeconds)
{
    if (!IsInspectingProp() || !InspectPivot || !InspectKeyLight)
    {
        if (CurrentPaperTiltReveal > 0.001f)
        {
            CurrentPaperTiltReveal = 0.f;
            SetGameplayMpcScalar(TEXT("PaperTiltReveal"), 0.f);
        }
        return;
    }

    const FRotator CurRot = InspectPivot->GetRelativeRotation();
    const float AbsYaw = FMath::Abs(FMath::UnwindDegrees(CurRot.Yaw));
    const float AbsPitch = FMath::Abs(FMath::UnwindDegrees(CurRot.Pitch));

    float TargetReveal = 0.f;
    if ((ActiveInspectProp == EAftertoneInspectProp::MedicalChart || ActiveInspectProp == EAftertoneInspectProp::CargoManifest)
        && ChartSheetLiftAlpha > 0.5f)
    {
        // Grazing cold-light sweet spot around 16..52 deg oblique tilt!
        const float Oblique = FMath::Max(AbsYaw, AbsPitch);
        const float Sweet = 1.f - FMath::Clamp(FMath::Abs(Oblique - 32.f) / 26.f, 0.f, 1.f);
        TargetReveal = FMath::Clamp(0.20f + 0.80f * Sweet, 0.f, 1.f);
    }
    else if (ActiveInspectProp == EAftertoneInspectProp::OldPass && AbsYaw >= 100.f)
    {
        const float BackTilt = FMath::Max(FMath::Abs(180.f - AbsYaw), AbsPitch);
        const float Sweet = 1.f - FMath::Clamp(FMath::Abs(BackTilt - 28.f) / 26.f, 0.f, 1.f);
        TargetReveal = FMath::Clamp(0.22f + 0.78f * Sweet, 0.f, 1.f);
    }
    else if (ActiveInspectProp == EAftertoneInspectProp::CopperSeal)
    {
        // v3.3: Lock PaperTiltReveal directly to CopperRubProgress so dynamic charcoal graphite stays pinned at 0%..100%!
        TargetReveal = FMath::Clamp(CopperRubProgress, 0.f, 1.f);
    }

    CurrentPaperTiltReveal = FMath::FInterpTo(CurrentPaperTiltReveal, TargetReveal, FMath::Clamp(DeltaSeconds, 0.f, 0.05f), 8.f);
    SetGameplayMpcScalar(TEXT("PaperTiltReveal"), CurrentPaperTiltReveal);

    // Physical grazing light sweep & cold-cyan rim enhancement as player tilts document/copper seal!
    const float ShiftY = -22.f + FMath::Clamp(FMath::UnwindDegrees(CurRot.Yaw) * 0.30f, -14.f, 14.f);
    const float ShiftZ = 16.f + FMath::Clamp(FMath::UnwindDegrees(CurRot.Pitch) * 0.25f, -10.f, 10.f);
    InspectKeyLight->SetRelativeLocation(FVector(24.f, ShiftY, ShiftZ));
    InspectKeyLight->SetIntensity(FMath::Lerp(520.f, 940.f, CurrentPaperTiltReveal));
    const FLinearColor WarmBase(0.92f, 0.94f, 0.98f, 1.f);
    const FLinearColor ColdGrazing = (ActiveInspectProp == EAftertoneInspectProp::CopperSeal)
        ? FLinearColor(0.98f, 0.86f, 0.62f, 1.f)
        : FLinearColor(0.68f, 0.92f, 1.0f, 1.f);
    InspectKeyLight->SetLightColor(FMath::Lerp(WarmBase, ColdGrazing, CurrentPaperTiltReveal));
}

void AAftertoneClinicCharacter::ResetTransientPresentation()
{
    GetWorldTimerManager().ClearTimer(OpeningKnockTimer);
    GetWorldTimerManager().ClearTimer(IntroFilmFallbackTimer);
    GetWorldTimerManager().ClearTimer(EndingFilmFallbackTimer);
    GetWorldTimerManager().ClearTimer(CinemaOpenWatchdogTimer);
    GetWorldTimerManager().ClearTimer(ClinicAutoWakeTimer);
    GetWorldTimerManager().ClearTimer(ClinicWakeFallbackTimer);
    GetWorldTimerManager().ClearTimer(NurseryKnockResponseTimer);
    GetWorldTimerManager().ClearTimer(AcousticPingReplyTimer);
    for (FTimerHandle& H : CadenceTimers)
    {
        GetWorldTimerManager().ClearTimer(H);
    }
    CadenceTimers.Empty();

    if (IsInspectingProp())
    {
        ClosePropInspect();
    }
    bSettingsMenuOpen = false;
    PendingRebindAction = NAME_None;
    bZoomInspect = false;
    UnCrouch();
    if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
    {
        MoveComp->StopMovementImmediately();
    }
    if (UCapsuleComponent* Cap = GetCapsuleComponent())
    {
        Cap->SetCapsuleHalfHeight(85.f, false);
    }
    if (Eyes)
    {
        CurrentEyeHeight = 72.f;
        Eyes->SetRelativeLocation(FVector(0.f, 0.f, 72.f));
    }

    if (ActiveCenYaoPlayer)
    {
        ActiveCenYaoPlayer->Pause();
    }
    StopAndResetCinemaPlayback();

    ActiveFPAction = NAME_None;
    FPActionTimer = 0.f;
    CameraTrauma = 0.f;
    HeroSpeechTimer = 0.f;
    ActiveHeroSpeakerTag = NAME_None;
    CurrentVoiceEnvelope = 0.f;
    SmoothedVoiceEnvelope = 0.f;
    LampBeamTimer = 0.f;
    ChaoReplyTimer = 0.f;
    TapeSpinTimer = 0.f;
    DockAimTarget = NAME_None;
    WtWakeAudioLoggedMask = 0;
    FocusedActor.Reset();
    FocusedPrompt.Empty();
    FocusedCategory = EAftertoneFocusCategory::None;
    ActiveAcousticSourceId = NAME_None;
    AcousticLockTimer = 0.f;
    AcousticLockFlashTimer = 0.f;
    AcousticReading = FAftertoneAcousticReading();
    EmotionalBreathTimer = 0.f;
    CinemaLetterboxAlpha = 0.f;
    InspectDofAlpha = 0.f;
    ZoomDofAlpha = 0.f;
    PingReplySonarTimer = 0.f;
    bPingReplyIsLiving = false;
    PingReplyLabel.Empty();
    V33PwrArcTimer = 0.f;
    bLastVoiceprintOpen = false;
    bLastPressureOpen = false;
    bLastCircuitOpen = false;
    ContactFocusAlpha = 0.f;
    ConsoleFocusAlpha = 0.f;
    ConsoleLeanOffsetX = 0.f;
    FlashlightProxGain = 1.f;
    FlashlightPolitePitchDeg = 0.f;
    LiftPowerSurgeTimer = 0.f;
    if (Eyes)
    {
        Eyes->PostProcessBlendWeight = 0.f;
        FPostProcessSettings& PP = Eyes->PostProcessSettings;
        PP.bOverride_DepthOfFieldFocalDistance = false;
        PP.bOverride_DepthOfFieldFstop = false;
        PP.bOverride_DepthOfFieldSensorWidth = false;
        PP.bOverride_VignetteIntensity = false;
        PP.bOverride_ColorSaturation = false;
    }
    MoveAccelPitchDeg = 0.f;
    CrouchSettlePitchDeg = 0.f;
    DoorThresholdCooldown = 2.0f;
    AppliedCursorMode = -1;
    for (float& Spin : PumpValveSpinRemaining)
    {
        Spin = 0.f;
    }

    // Phase 1A/1B/1C: Strictly reset all transient hold, framing, acoustic ping & echo states on F9!
    HoldHud = FAftertoneHoldHudState();
    HoldTargetInteractId = NAME_None;
    HoldPendingDecisionId = NAME_None;
    HoldValveIdx = -1;
    HoldInputSource = 0;
    HoldOverTensionSec = 0.f;
    HoldSfxPulseTimer = 0.f;
    ValveLastVisualDeg = 0.f;
    WinchSnagStage = 0;
    bWinchInSnag = false;
    WinchCooldownSec = 0.f;
    bLastCircuitArmed = false;
    bLastDirectKnock = false;
    bLastDirectMorse = false;
    bLastTapeOpen = false;
    bLastSignalOrOrbitOpen = false;
    bSoftCameraAimActive = false;
    SoftCameraAimTimer = 0.f;
    AcousticPingTimer = 0.f;
    AcousticPingFeedback.Empty();
    EchoMemoryTimer = 0.f;
    EchoMemoryTitle.Empty();
    EchoMemoryQuote.Empty();
    // Phase 2 A1/A2/A4: Strictly reset all transient mist, vent grate, child roll-call & tilt reveal states on F9!
    SteamMistAlpha = 0.f;
    SteamMistHoldSec = 0.f;
    VentSteamPushCooldown = 0.f;
    VentWarnSfxCooldown[0] = 0.f;
    VentWarnSfxCooldown[1] = 0.f;
    bVentGrateFarewellPlayed = false;
    VentGrateGlowTimer = 0.f;
    FocusedNurseryChildIdx = -1;
    for (int32 k = 0; k < 6; ++k) KidSmileTimers[k] = 0.f;
    CurrentPaperTiltReveal = 0.f;
    SetGameplayMpcScalar(TEXT("SteamMistAlpha"), 0.f);
    SetGameplayMpcScalar(TEXT("PaperTiltReveal"), 0.f);
    ResetV31Transient();
    if (VentGrateGlowLight.IsValid())
    {
        VentGrateGlowLight->SetIntensity(0.f);
    }
    if (Eyes && Eyes->PostProcessSettings.WeightedBlendables.Array.IsValidIndex(SteamMistBlendableIdx))
    {
        Eyes->PostProcessSettings.WeightedBlendables.Array[SteamMistBlendableIdx].Weight = 0.f;
    }
    if (FPArmsHands)
    {
        FPArmsHands->SetPlayRate(1.f);
    }
    if (bLiangPumpsLocCached)
    {
        if (const int32* IdxPtr = M3CastTagToIndex.Find(TEXT("Cast_LiangQiu_Pumps")))
        {
            if (M3CastEntries.IsValidIndex(*IdxPtr) && M3CastEntries[*IdxPtr].Actor.IsValid())
            {
                M3CastEntries[*IdxPtr].Actor->SetActorLocation(LiangPumpsSavedLoc);
            }
        }
    }
    for (int32 k = 0; k < 2; ++k)
    {
        if (AActor* SA = SteamValveActors[k].Get())
        {
            SA->SetActorScale3D(FVector(1.f, 1.15f, 1.f));
        }
    }

    if (HudWidget.IsValid())
    {
        HudWidget->ClearTransientBanners();
    }
}

void AAftertoneClinicCharacter::SyncVentTunnelBodyState(bool bAllowTeleportToVent)
{
    const bool bInVent = bIsMedicalLowerLevel && Story && Story->IsInsideVentTunnel();
    if (bInVent)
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
        if (bAllowTeleportToVent)
        {
            const FVector Cur = GetActorLocation();
            const bool bAlreadyInVentBounds = (Cur.Z >= 380.f && Cur.X >= -470.f && Cur.X <= 165.f && FMath::Abs(Cur.Y) <= 70.f);
            if (!bAlreadyInVentBounds)
            {
                SetActorLocation(FVector(-455.f, 0.f, 438.f), false, nullptr, ETeleportType::TeleportPhysics);
                if (AController* Ctrl = GetController())
                {
                    Ctrl->SetControlRotation(FRotator(-3.f, 0.f, 0.f));
                }
            }
        }
    }
    else
    {
        if (UCapsuleComponent* Cap = GetCapsuleComponent())
        {
            if (Cap->GetUnscaledCapsuleHalfHeight() < 80.f)
            {
                Cap->SetCapsuleHalfHeight(85.f, false);
            }
        }
        if (Eyes && !bIsCrouched)
        {
            CurrentEyeHeight = 72.f;
            Eyes->SetRelativeLocation(FVector(0.f, 0.f, 72.f));
        }
    }
}

void AAftertoneClinicCharacter::ApplyRestoredWorldState(FName RestoredRoom)
{
    if (!Story) return;

    // Sync edge-detection caches BEFORE broadcasting restored state so load NEVER triggers false weld/lock SFX!
    bLastRouteWasEmpty = Story->GetRoute().IsNone();
    bLastDuplexWasFalse = !Story->HasFlag(TEXT("duplex"));

    // Restart looping world/spatial audio that may have been stopped by an ending sequence
    if (AmbientVentAudio.IsValid())
    {
        AmbientVentAudio->SetVolumeMultiplier(1.0f * GetEffectiveSfxGain());
        AmbientVentAudio->SetPitchMultiplier(1.0f);
        if (!AmbientVentAudio->IsPlaying()) AmbientVentAudio->Play();
    }
    if (bIsAct1Level && BuoyLoopAudio && BuoyLoopAudio->GetSound() && !BuoyLoopAudio->IsPlaying())
    {
        BuoyLoopAudio->Play();
    }
    if (bIsMedicalLowerLevel)
    {
        if (HydHissAudio && HydHissAudio->GetSound() && !HydHissAudio->IsPlaying()) HydHissAudio->Play();
        if (PipeLeftAudio && PipeLeftAudio->GetSound() && !PipeLeftAudio->IsPlaying()) PipeLeftAudio->Play();
        if (PipeRightAudio && PipeRightAudio->GetSound() && !PipeRightAudio->IsPlaying()) PipeRightAudio->Play();

        // Restore pumps emergency light & fog when rolling back before 'nursery' or 'well' recovery
        if (!Story->HasFlag(TEXT("nursery")))
        {
            bNurseryAtmosphereApplied = false;
            bWellRecoveryAtmosphereApplied = false;
            if (bSavedPumpsLightInit && PumpsOverheadLight.IsValid())
            {
                PumpsOverheadLight->SetUseTemperature(bPumpsLightInitUseTemp);
                PumpsOverheadLight->SetTemperature(PumpsLightInitTemp);
                PumpsOverheadLight->SetLightColor(PumpsLightInitColor);
                PumpsOverheadLight->SetIntensity(PumpsLightInitIntensity);
            }
            if (bSavedMedFogInit && MedicalFogComp.IsValid())
            {
                MedicalFogComp->SetFogDensity(MedFogInitDensity);
                MedicalFogComp->SetFogInscatteringColor(MedFogInitColor);
            }
        }
        RefreshM3CastVisibility();
    }
    else if (bIsRelayUpperLevel)
    {
        const bool bRaised = Story->HasFlag(TEXT("circuit"));
        bLastLiftPowered = bRaised;
        LiftPowerSurgeTimer = 0.f;
        if (LiftOverheadLight.IsValid() && bSavedLiftLightInit && LiftLightInitIntensity > 1.f)
        {
            if (bRaised)
            {
                LiftOverheadLight->SetUseTemperature(bLiftLightInitUseTemp);
                LiftOverheadLight->SetTemperature(LiftLightInitTemp);
                LiftOverheadLight->SetLightColor(LiftLightInitColor);
                LiftOverheadLight->SetIntensity(LiftLightInitIntensity * 1.12f);
            }
            else
            {
                LiftOverheadLight->SetUseTemperature(false);
                LiftOverheadLight->SetLightColor(FLinearColor(1.0f, 0.56f, 0.22f, 1.0f));
                LiftOverheadLight->SetIntensity(LiftLightInitIntensity * 0.38f);
            }
        }
        if (RelayLiftPlatformActor.IsValid())
        {
            RelayLiftPlatformActor->SetActorLocation(bRaised ? LiftPlatformRaisedLoc : (LiftPlatformRaisedLoc - FVector(0.f, 0.f, 220.f)));
        }
        if (RelayCopperSealActor.IsValid())
        {
            RelayCopperSealActor->SetActorLocation(bRaised ? CopperSealRaisedLoc : (CopperSealRaisedLoc - FVector(0.f, 0.f, 220.f)));
        }
    }
    else if (bIsClinicLevel)
    {
        const bool bAwakened = Story->HasFlag(TEXT("awakened"));
        if (bAwakened)
        {
            bWakeTriggered = true;
            bInSeatedIdle = true;
            if (ActiveCenYaoPlayer)
            {
                JumpMasterToRange(504, 624, true, false);
            }
        }
        else
        {
            bWakeTriggered = false;
            bInSeatedIdle = false;
            bMasterLoopingIdle = false;
            bPlayingSpeechFace = false;
            ActiveRangeStartFrame = 0;
            ActiveRangeEndFrame = 480;
            if (ActiveCenYaoPlayer)
            {
                ActiveCenYaoPlayer->SetPlaybackPosition(FMovieSceneSequencePlaybackParams(0.f, EUpdatePositionMethod::Jump));
                ActiveCenYaoPlayer->Play();
                ActiveCenYaoPlayer->Pause();
            }
            if (!Story->IsWalkthroughActive())
            {
                GetWorldTimerManager().SetTimer(ClinicAutoWakeTimer, this, &AAftertoneClinicCharacter::StartCenYaoAwakening, 1.2f, false);
            }
        }
    }

    if (bIsMedicalLowerLevel && Story)
    {
        // Snap HYD/04 visual liquid columns & analog needles cleanly on same-map F9 load (0 stale sweep!)
        const FAftertonePressureState& P = Story->GetPressureState();
        V33HydVisMainMPa = P.MainMPa;
        V33HydVisSubMPa = P.SubMPa;
        V33HydVisBypassMPa = P.BypassMPa;
    }

    SyncVentTunnelBodyState(true);
    RefreshRoomRadio(true);
    RefreshAllInteractables(false, true);
    UpdateCursorMode();
    if (HudWidget.IsValid())
    {
        HudWidget->RebuildDynamicSections();
    }
}

void AAftertoneClinicCharacter::RefreshRoomRadio(bool bForce)
{
    if (!RadioAudio || !Story) return;
    const FName Room = Story->GetCurrentRoom();
    const TCHAR* RadioPath = nullptr;
    if (bIsAct1Level)
    {
        RadioPath = (Room == TEXT("dock")) ? TEXT("/Game/Audio/Radio/radio_dock") : TEXT("/Game/Audio/Radio/radio_commons");
    }
    else if (bIsMedicalLowerLevel)
    {
        RadioPath = (Room == TEXT("cradle")) ? TEXT("/Game/Audio/M3/Radio/radio_cradle") : TEXT("/Game/Audio/M3/Radio/radio_garden");
    }
    else if (bIsRelayUpperLevel)
    {
        RadioPath = (Room == TEXT("antenna")) ? TEXT("/Game/Audio/M4/Radio/radio_antenna") : TEXT("/Game/Audio/M4/Radio/radio_lift");
    }
    else if (bIsClinicLevel)
    {
        RadioPath = TEXT("/Game/Audio/clinic_radio");
    }
    if (!RadioPath) return;

    if (USoundBase* Snd = GetCachedSound(RadioPath))
    {
        if (bForce || RadioAudio->GetSound() != Snd || !RadioAudio->IsPlaying())
        {
            if (RadioAudio->GetSound() != Snd)
            {
                RadioAudio->SetSound(Snd);
            }
            if (!RadioAudio->IsPlaying())
            {
                RadioAudio->Play();
            }
        }
    }
}

void AAftertoneClinicCharacter::HandleQuickSave()
{
    if (bTitleScreenActive || bIntroFilmPlaying || bSettingsMenuOpen || !Story || Story->IsEndingActive()) return;
    if (IsTravelLocked())
    {
        if (HudWidget.IsValid()) HudWidget->PushToast(TEXT("气闸泄压切图中，暂不可保存进度"));
        return;
    }
    const bool bPhysicallyInVent = bIsMedicalLowerLevel && (Story->IsInsideVentTunnel() || GetActorLocation().Z > 360.f);
    Story->SetInsideVentTunnel(bPhysicallyInVent);
    FString Err;
    if (Story->SaveToDisk(&Err))
    {
        if (HudWidget.IsValid())
        {
            HudWidget->RebuildDynamicSections();
            HudWidget->PushToast(TEXT("航行日志已保存（F5）"));
        }
    }
    else if (HudWidget.IsValid()) HudWidget->PushToast(ALOC(TEXT("保存失败：")) + ALOC(Err));
}

void AAftertoneClinicCharacter::HandleQuickLoad()
{
    if (bIntroFilmPlaying || bSettingsMenuOpen || !Story) return;
    if (IsTravelLocked())
    {
        if (HudWidget.IsValid()) HudWidget->PushToast(TEXT("气闸泄压切图中，请等待抵达后再读取存档"));
        return;
    }

    const FName CurrentMapPath = bIsAct1Level ? FName(TEXT("/Game/Maps/L_Act1_Wangchao"))
        : (bIsClinicLevel ? FName(TEXT("/Game/Maps/L_Clinic_Awakening"))
        : (bIsMedicalLowerLevel ? FName(TEXT("/Game/Maps/L_Medical_Lower"))
        : (bIsRelayUpperLevel ? FName(TEXT("/Game/Maps/L_Relay_Upper")) : NAME_None)));

    FString Err;
    FName SavedRoom = NAME_None;
    // Step 1: Parse & stage validated save snapshot into Story memory ONCE (eliminates cross-map/same-map disk TOCTOU!)
    if (!Story->StageCrossMapLoadFromDisk(CurrentMapPath, Story->GetCurrentRoom(), SavedRoom, &Err))
    {
        if (HudWidget.IsValid()) HudWidget->PushToast(ALOC(TEXT("读取失败：")) + ALOC(Err));
        return;
    }

    FName DestMap = NAME_None;
    FVector SpawnLoc = GetActorLocation();
    FRotator SpawnRot = FRotator::ZeroRotator;
    if (!ResolveRoomSpawn(SavedRoom, DestMap, SpawnLoc, SpawnRot))
    {
        Story->ClearStagedCrossMapLoad();
        if (HudWidget.IsValid()) HudWidget->PushToast(TEXT("读取失败：未知存档房间"));
        return;
    }

    const bool bSameMap = (DestMap == CurrentMapPath);

    if (!bSameMap)
    {
        // Cross-map F9: Snapshot stays staged in UAftertoneStorySubsystem across OpenLevel -> target BeginPlay commits purely from memory!
        bTitleScreenActive = false;
        bPauseMenuOpen = false;
        bJournalOpen = false;
        ResetTransientPresentation();
        RefreshAllInteractables(false, true);
        OnRequestTravel(DestMap);
        return;
    }

    // Same-map F9: Commit the already-validated in-memory snapshot atomically -> reset transient presentation -> teleport -> restore world & audio!
    if (Story->CommitStagedCrossMapLoad(SavedRoom, &Err, false))
    {
        bTitleScreenActive = false;
        bPauseMenuOpen = false;
        bJournalOpen = false;
        Story->MarkTitleScreenDismissed();
        ResetTransientPresentation();
        if (bIsMedicalLowerLevel && Story->IsInsideVentTunnel())
        {
            if (UCapsuleComponent* Cap = GetCapsuleComponent())
            {
                Cap->SetCapsuleHalfHeight(52.f, false);
            }
            SpawnLoc = FVector(-455.f, 0.f, 438.f);
            SpawnRot = FRotator(-3.f, 0.f, 0.f);
        }
        else if (UCapsuleComponent* Cap = GetCapsuleComponent())
        {
            if (Cap->GetUnscaledCapsuleHalfHeight() < 80.f)
            {
                Cap->SetCapsuleHalfHeight(85.f, false);
            }
        }
        SetActorLocation(SpawnLoc, false, nullptr, ETeleportType::TeleportPhysics);
        if (AController* Ctrl = GetController())
        {
            Ctrl->SetControlRotation(SpawnRot);
        }
        ApplyRestoredWorldState(SavedRoom);
        if (HudWidget.IsValid())
        {
            HudWidget->PushToast(TEXT("已读取上次保存的航行日志（F9）"));
        }
    }
    else
    {
        Story->ClearStagedCrossMapLoad();
        if (HudWidget.IsValid()) HudWidget->PushToast(ALOC(TEXT("读取失败：")) + ALOC(Err));
    }
}

void AAftertoneClinicCharacter::UpdateRoomTracking()
{
    if (!Story || IsTravelLocked() || bTitleScreenActive || bIntroFilmPlaying) return;
    const FVector P = GetActorLocation();

    if (bIsAct1Level)
    {
        const FName NewRoom = (P.X < -440.f) ? TEXT("dock") : ((P.Y > 460.f) ? TEXT("quarters") : TEXT("commons"));
        if (Story->GetCurrentRoom() != NewRoom)
        {
            Story->SetCurrentRoom(NewRoom);
            RefreshRoomRadio(false);
            TryTriggerAreaBanner(NewRoom);
        }
    }
    else if (bIsMedicalLowerLevel)
    {
        const FName NewRoom = (P.X < -100.f) ? TEXT("pumps") : ((P.X < 700.f) ? TEXT("garden") : TEXT("cradle"));
        if (Story->GetCurrentRoom() != NewRoom)
        {
            Story->SetCurrentRoom(NewRoom);
            RefreshRoomRadio(false);
            TryTriggerAreaBanner(NewRoom);
        }
    }
    else if (bIsRelayUpperLevel)
    {
        const FName NewRoom = (P.X < -100.f) ? TEXT("lift") : ((P.X < 700.f) ? TEXT("archive") : TEXT("antenna"));
        if (Story->GetCurrentRoom() != NewRoom)
        {
            Story->SetCurrentRoom(NewRoom);
            RefreshRoomRadio(false);
            TryTriggerAreaBanner(NewRoom);
        }
    }
}

void AAftertoneClinicCharacter::TryTriggerAreaBanner(FName RoomId)
{
    if (!Story || !HudWidget.IsValid() || RoomId.IsNone()) return;
    if (Story->IsWalkthroughActive() || bTitleScreenActive || bIntroFilmPlaying || bV23PreviewMode) return;
    if (RoomId == TEXT("dock") || Story->HasAnnouncedRoomBanner(RoomId)) return;

    Story->MarkRoomBannerAnnounced(RoomId);

    FString Title = UAftertoneStorySubsystem::GetRoomDisplayNameForId(RoomId);
    FString Subtitle = TEXT("ORBITAL STATION WANGCHAO // 420 KM LEO");
    if (RoomId == TEXT("commons")) { Title = TEXT("潮汐大厅"); Subtitle = TEXT("SECTOR RING-00 · 中央转运与主配电环廊"); }
    else if (RoomId == TEXT("quarters")) { Title = TEXT("轮班宿舍"); Subtitle = TEXT("SECTOR Q-04 · 乘员起居舱与应急工具柜"); }
    else if (RoomId == TEXT("clinic")) { Title = TEXT("低温诊疗室"); Subtitle = TEXT("SECTOR C-07 · 休眠生命维持舱"); }
    else if (RoomId == TEXT("pumps")) { Title = TEXT("潮汐泵房"); Subtitle = TEXT("SECTOR HYD-04 · 热控冷凝井与气液蓄能均压间"); }
    else if (RoomId == TEXT("garden")) { Title = TEXT("第七苗圃"); Subtitle = TEXT("SECTOR NUR-07 · 内环儿童保育与混气生保舱"); }
    else if (RoomId == TEXT("cradle")) { Title = TEXT("逃生艇坞"); Subtitle = TEXT("SECTOR BAY-09 · 返航撤离舱与外舷对接环"); }
    else if (RoomId == TEXT("lift")) { Title = TEXT("货运升降井"); Subtitle = TEXT("SECTOR PWR-06 · 48V 主母线与深井货台"); }
    else if (RoomId == TEXT("archive")) { Title = TEXT("声纹档案库"); Subtitle = TEXT("SECTOR ARC-03 · 模拟事故母盘与复录终端"); }
    else if (RoomId == TEXT("antenna")) { Title = TEXT("外环天线"); Subtitle = TEXT("SECTOR RF-17 · 270° 全景测向与轨道引航台"); }

    HudWidget->ShowAreaBanner(Title, Subtitle, 2.6f);
}

void AAftertoneClinicCharacter::UpdateM4RelayMachinery(float DeltaSeconds)
{
    if (!bIsRelayUpperLevel || !Story) return;

    // 1. Cargo Lift Platform & Copper Seal smoothly rise 220 cm from dark shaft pit upon circuit energize!
    const bool bRaised = Story->HasFlag(TEXT("circuit"));
    if (LiftOverheadLight.IsValid() && bSavedLiftLightInit && LiftLightInitIntensity > 1.f)
    {
        if (bRaised && !bLastLiftPowered)
        {
            bLastLiftPowered = true;
            LiftPowerSurgeTimer = 1.35f;
            AddCameraShake(0.24f);
        }
        else if (!bRaised && bLastLiftPowered)
        {
            bLastLiftPowered = false;
            LiftPowerSurgeTimer = 0.f;
        }

        const float T = GetWorld()->GetTimeSeconds();
        if (bRaised)
        {
            if (LiftPowerSurgeTimer > 0.f)
            {
                LiftPowerSurgeTimer = FMath::Max(0.f, LiftPowerSurgeTimer - DeltaSeconds);
                const float Prog = 1.0f - (LiftPowerSurgeTimer / 1.35f);
                const float SurgeFlick = (Prog < 0.55f)
                    ? (0.45f + 0.85f * FMath::Abs(FMath::Sin(Prog * 19.0f)))
                    : FMath::Lerp(1.38f, 1.12f, (Prog - 0.55f) / 0.45f);
                LiftOverheadLight->SetUseTemperature(bLiftLightInitUseTemp);
                LiftOverheadLight->SetTemperature(LiftLightInitTemp);
                LiftOverheadLight->SetLightColor(LiftLightInitColor);
                LiftOverheadLight->SetIntensity(LiftLightInitIntensity * SurgeFlick);
            }
            else
            {
                LiftOverheadLight->SetUseTemperature(bLiftLightInitUseTemp);
                LiftOverheadLight->SetTemperature(LiftLightInitTemp);
                LiftOverheadLight->SetLightColor(LiftLightInitColor);
                LiftOverheadLight->SetIntensity(LiftLightInitIntensity * 1.12f);
            }
        }
        else
        {
            const float StandbyFlick = 0.96f + 0.04f * FMath::Sin(T * 11.5f);
            LiftOverheadLight->SetUseTemperature(false);
            LiftOverheadLight->SetLightColor(FLinearColor(1.0f, 0.56f, 0.22f, 1.0f));
            LiftOverheadLight->SetIntensity(LiftLightInitIntensity * 0.38f * StandbyFlick);
        }
    }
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
            // v4.0 P0 fix: ONLY advance Chao Xun rendezvous on the B2 Ferry route ("ferry" flag).
            // B1 radio-only ("signal" without "ferry") keeps Chao Xun at distant orbital standby ChaoXunBaseLoc!
            // All 4 orbital stations + linear trajectories + Drift maintain >= 300 cm OBB clearance from OuterDishRotator (Yaw in [-65,+65]) & 270 deg glass!
            const bool bFerryRoute = Story->HasFlag(TEXT("ferry"));
            if (bFerryRoute)
            {
                Prog = Story->HasFlag(TEXT("signal"))
                    ? 1.0f
                    : FMath::Clamp(Story->GetOrbitDockState().ApproachProgress, 0.f, 1.f);
                const FVector CloseHoldLoc(3260.f, -1040.f, 210.f);
                TargetBase = FMath::Lerp(ChaoXunBaseLoc, CloseHoldLoc, Prog);
                const FName Aim = !DockAimTarget.IsNone() ? DockAimTarget : Story->GetSentMode();
                if (Story->HasFlag(TEXT("sent")) || Aim == TEXT("nurseryAim") || Aim == TEXT("wellAim"))
                {
                    if (Aim == TEXT("nurseryAim"))
                    {
                        TargetBase = FVector(3260.f, 980.f, 215.f);
                    }
                    else if (Aim == TEXT("wellAim"))
                    {
                        TargetBase = FVector(3260.f, -1240.f, 205.f);
                    }
                }
            }
            else
            {
                Prog = 0.f;
                TargetBase = ChaoXunBaseLoc;
            }
            ChaoXunCurrentLoc = FMath::VInterpTo(ChaoXunCurrentLoc, TargetBase, DeltaSeconds, 1.35f);
        }
        else
        {
            ChaoXunCurrentLoc = ChaoXunBaseLoc;
        }

        const FVector Drift(FMath::Sin(T * 0.25f) * 20.f, FMath::Cos(T * 0.18f) * 12.f, FMath::Sin(T * 0.34f) * 14.f);
        const FVector ShipWorldPos = ChaoXunCurrentLoc + Drift;
        ChaoXunShipActor->SetActorLocation(ShipWorldPos);

        // Move & shift Chao Xun exterior lights cleanly with the ship across all orbital holds!
        if (bIsRelayUpperLevel && ChaoXunDockNavLight.IsValid())
        {
            if (AActor* NavOwner = ChaoXunDockNavLight->GetOwner())
            {
                NavOwner->SetActorLocation(ShipWorldPos + FVector(-260.f, 180.f, 190.f));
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
                RepOwner->SetActorLocation(ShipWorldPos + FVector(-320.f, 150.f, 220.f));
            }
        }
        if (bIsRelayUpperLevel && ChaoXunGalleryRimActor.IsValid())
        {
            ChaoXunGalleryRimActor->SetActorLocation(ShipWorldPos + ChaoXunGalleryRimOffset);
        }
        if (bIsRelayUpperLevel && ChaoXunOrbitalKeyActor.IsValid())
        {
            ChaoXunOrbitalKeyActor->SetActorLocation(ShipWorldPos + ChaoXunOrbitalKeyOffset);
        }
        if (bIsRelayUpperLevel && ChaoXunEarthFillActor.IsValid())
        {
            ChaoXunEarthFillActor->SetActorLocation(ShipWorldPos + ChaoXunEarthFillOffset);
        }
    }

    const bool bManualShutterHeld = (Story && (
        (Story->IsMorseLampOpen() && Story->GetMorseLampState().bHoldingShutter)
        || (Story->IsLampOpen() && Story->GetLampState().bHoldingShutter)));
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

    // 2. Toggle & pulse high-pressure steam plumes (cached Niagara VFX with stale/count + 1Hz null rebind, legacy mesh fallback) & crimson alert lights on faulty valves 0 (NW) & 2 (SE)!
    const bool bPeriodicNiagaraRecheck = (T >= NextNiagaraRecheckTime);
    if (bPeriodicNiagaraRecheck)
    {
        NextNiagaraRecheckTime = T + 1.0f;
    }
    static const int32 LeakValveIdx[2] = { 0, 2 };
    const FVector PNow = GetActorLocation();
    if (ValveSteamPushCooldown > 0.f) ValveSteamPushCooldown = FMath::Max(0.f, ValveSteamPushCooldown - FMath::Clamp(DeltaSeconds, 0.f, 0.05f));
    for (int32 k = 0; k < 2; ++k)
    {
        const bool bLeaking = !Story->IsPumpValveFixed(LeakValveIdx[k]);
        bool bBurst = true, bWarn = false;
        if (bLeaking && !Story->IsWalkthroughActive())
        {
            GetPumpValveHazardPhase(k, T, bBurst, bWarn);
        }
        if (bLeaking && bWarn && !ValveWarnSfxPlayed[k] && !Story->IsWalkthroughActive())
        {
            ValveWarnSfxPlayed[k] = true;
            if (SteamValveActors[k].IsValid() && FVector::Dist(PNow, SteamValveActors[k]->GetActorLocation()) < 520.f)
            {
                PlayOneShotSfx(TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss"), 0.58f);
            }
        }
        else if (!bWarn)
        {
            ValveWarnSfxPlayed[k] = false;
        }

        if (AActor* SteamActor = SteamValveActors[k].Get())
        {
            UNiagaraComponent* NC = SteamValveNiagara[k].Get();
            const int32 CurCompCount = SteamActor->GetComponents().Num();
            if ((!NC && (SteamValveNiagara[k].IsStale() || bPeriodicNiagaraRecheck)) || CurCompCount != SteamValveCompCount[k])
            {
                NC = SteamActor->FindComponentByClass<UNiagaraComponent>();
                SteamValveNiagara[k] = NC;
                SteamValveCompCount[k] = CurCompCount;
            }
            const bool bShowPlume = bLeaking && (bBurst || bWarn || Story->IsWalkthroughActive());
            const float PhaseScale = (bBurst || Story->IsWalkthroughActive()) ? 1.0f : (bWarn ? 0.42f : 0.16f);
            if (NC)
            {
                SteamActor->SetActorHiddenInGame(false);
                if (bShowPlume && !NC->IsActive()) NC->Activate(true);
                else if (!bShowPlume && NC->IsActive()) NC->Deactivate();
                if (bLeaking && HoldHud.Kind == EAftertoneHoldKind::PumpValve && HoldValveIdx == LeakValveIdx[k])
                {
                    const float Narrow = FMath::Lerp(0.45f, 0.12f, FMath::Clamp(HoldHud.Progress, 0.f, 1.f));
                    SteamActor->SetActorScale3D(FVector(Narrow, 1.15f * Narrow, Narrow));
                }
                else
                {
                    SteamActor->SetActorScale3D(FVector(PhaseScale, 1.15f * PhaseScale, PhaseScale));
                }
            }
            else
            {
                SteamActor->SetActorHiddenInGame(!bShowPlume);
                if (bShowPlume)
                {
                    const float Narrow = (HoldHud.Kind == EAftertoneHoldKind::PumpValve && HoldValveIdx == LeakValveIdx[k])
                        ? FMath::Lerp(0.45f, 0.12f, FMath::Clamp(HoldHud.Progress, 0.f, 1.f))
                        : PhaseScale;
                    const float Billow = (1.0f + 0.14f * FMath::Sin(T * 11.5f + k * 1.9f)) * Narrow;
                    SteamActor->SetActorScale3D(FVector(Billow, 1.15f * Billow, Billow));
                }
            }

            // Close proximity burst hazard pushback + lens mist when player walks right into erupting valve jet
            if (bLeaking && bBurst && !Story->IsWalkthroughActive() && !bV23PreviewMode && !Story->IsInsideVentTunnel()
                && ValveSteamPushCooldown <= 0.f && FVector::Dist2D(PNow, SteamActor->GetActorLocation()) < 115.f && PNow.Z < 240.f)
            {
                ApplyPumpValveSteamBlast(k, SteamActor->GetActorLocation());
            }
        }
        if (ValveAlertLights[k].IsValid())
        {
            if (!bLeaking)
            {
                ValveAlertLights[k]->SetIntensity(0.f);
            }
            else if (bWarn)
            {
                const float Rapid = 0.35f + 0.65f * FMath::Abs(FMath::Sin(T * 18.f + k));
                ValveAlertLights[k]->SetLightColor(FLinearColor(1.0f, 0.45f, 0.08f, 1.f));
                ValveAlertLights[k]->SetIntensity(140.f * Rapid);
            }
            else if (bBurst)
            {
                const float Pulse = 0.65f + 0.35f * FMath::Sin(T * 7.5f + k * 2.1f);
                ValveAlertLights[k]->SetLightColor(FLinearColor(1.0f, 0.18f, 0.12f, 1.f));
                ValveAlertLights[k]->SetIntensity(68.f * Pulse);
            }
            else
            {
                // Safe 3.4s vent window: faint calm green-teal glow signaling safe crank window!
                ValveAlertLights[k]->SetLightColor(FLinearColor(0.24f, 0.90f, 0.68f, 1.f));
                ValveAlertLights[k]->SetIntensity(26.f);
            }
        }
    }

    // 3. Phase 2 A1: 3-Phase Vent Steam Jet Hazards (0.8s wall tremor + hiss + orange flash telegraph -> active blast with physical pushback & 2s lens mist!)
    const float DtClamped = FMath::Clamp(DeltaSeconds, 0.f, 0.05f);
    if (VentSteamPushCooldown > 0.f) VentSteamPushCooldown = FMath::Max(0.f, VentSteamPushCooldown - DtClamped);
    for (int32 j = 0; j < 2; ++j)
    {
        if (VentWarnSfxCooldown[j] > 0.f) VentWarnSfxCooldown[j] = FMath::Max(0.f, VentWarnSfxCooldown[j] - DtClamped);
    }
    if (SteamMistHoldSec > 0.f)
    {
        SteamMistHoldSec = FMath::Max(0.f, SteamMistHoldSec - DtClamped);
    }
    else if (SteamMistAlpha > 0.f)
    {
        SteamMistAlpha = FMath::Max(0.f, SteamMistAlpha - DtClamped / 1.65f);
    }
    SetGameplayMpcScalar(TEXT("SteamMistAlpha"), SteamMistAlpha);

    const bool bInVentNow = Story->IsInsideVentTunnel();
    const bool bAllowHazardPhysics = bInVentNow && !Story->IsWalkthroughActive() && !bV23PreviewMode;
    const FVector PlayerLoc = GetActorLocation();

    bool bJetWarnActive[2] = { false, false };
    for (int32 j = 0; j < 2; ++j)
    {
        if (AActor* JetActor = VentJetActors[j].Get())
        {
            // 4.6s cycle (staggered by 2.3s): 0..1.95s safe, 1.95..2.75s = 0.8s telegraph, 2.75..4.60s = active high-pressure blast!
            const float Phase = FMath::Fmod(T + j * 2.3f, 4.6f);
            const bool bTelegraph = (Phase >= 1.95f && Phase < 2.75f);
            const bool bJetOn = (Phase >= 2.75f);
            bJetWarnActive[j] = bTelegraph;

            UNiagaraComponent* NC = VentJetNiagara[j].Get();
            const int32 CurCompCount = JetActor->GetComponents().Num();
            if ((!NC && (VentJetNiagara[j].IsStale() || bPeriodicNiagaraRecheck)) || CurCompCount != VentJetCompCount[j])
            {
                NC = JetActor->FindComponentByClass<UNiagaraComponent>();
                VentJetNiagara[j] = NC;
                VentJetCompCount[j] = CurCompCount;
            }
            if (NC)
            {
                JetActor->SetActorHiddenInGame(false);
                if (bJetOn && !NC->IsActive()) NC->Activate(true);
                else if (!bJetOn && NC->IsActive()) NC->Deactivate();
            }
            else
            {
                JetActor->SetActorHiddenInGame(!bJetOn && !bTelegraph);
                if (bJetOn)
                {
                    const float Ramp = FMath::Clamp((Phase - 2.75f) / 0.22f, 0.25f, 1.0f);
                    const float Billow = 1.0f + 0.12f * FMath::Sin(T * 15.f + j);
                    JetActor->SetActorScale3D(FVector(0.85f * Ramp * Billow, 1.12f * Ramp, 0.85f * Ramp * Billow));
                }
                else if (bTelegraph)
                {
                    const float WarnFrac = FMath::Clamp((Phase - 1.95f) / 0.80f, 0.f, 1.f);
                    JetActor->SetActorScale3D(FVector(0.22f * WarnFrac, 0.28f * WarnFrac, 0.22f * WarnFrac));
                }
            }

            const FVector JetLoc = JetActor->GetActorLocation();
            const float DistX = FMath::Abs(PlayerLoc.X - JetLoc.X);
            if (bInVentNow && bTelegraph && DistX < 250.f)
            {
                AddCameraShake(0.045f * DtClamped * 12.f);
                if (VentWarnSfxCooldown[j] <= 0.f)
                {
                    VentWarnSfxCooldown[j] = 1.4f;
                    PlayOneShotSfx(TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss"), 0.50f);
                }
            }

            if (bAllowHazardPhysics && bJetOn && DistX < 48.f && FMath::Abs(PlayerLoc.Y) < 82.f && PlayerLoc.Z > 360.f && VentSteamPushCooldown <= 0.f)
            {
                VentSteamPushCooldown = 1.15f;
                const float PushDirX = (PlayerLoc.X <= JetLoc.X) ? -1.f : 1.f;
                LaunchCharacter(FVector(PushDirX * 320.f, 0.f, 18.f), true, false);
                AddActorWorldOffset(FVector(PushDirX * 26.f, 0.f, 0.f), true);
                AddCameraShake(0.42f);
                PlayOneShotSfx(TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss"), 0.95f);
                SteamMistAlpha = 1.0f;
                SteamMistHoldSec = 0.60f;
                SetGameplayMpcScalar(TEXT("SteamMistAlpha"), 1.0f);
                if (HudWidget.IsValid())
                {
                    HudWidget->PushToast(TEXT("高压蒸汽柱将你顶回！待橙灯急闪与嘶鸣停歇后再趁隙穿过"));
                }
            }
        }
    }

    // Vent emergency lights: normal slow pulse, rapid amber-orange strobe during 0.8s steam warning telegraph!
    const bool bAnyVentWarn = bJetWarnActive[0] || bJetWarnActive[1];
    for (int32 k = 0; k < VentLightComps.Num(); ++k)
    {
        if (UPointLightComponent* VL = VentLightComps[k].Get())
        {
            const bool bThisWarn = (VentLightComps.Num() >= 2) ? bJetWarnActive[k % 2] : bAnyVentWarn;
            if (bThisWarn)
            {
                const float Rapid = 0.45f + 0.55f * FMath::Abs(FMath::Sin(T * 18.f + k));
                VL->SetLightColor(FLinearColor(1.0f, 0.44f, 0.08f, 1.f));
                VL->SetIntensity(360.f * Rapid);
            }
            else
            {
                const float Flick = 0.68f + 0.32f * FMath::Sin(T * (3.2f + k * 0.7f) + k * 1.3f);
                VL->SetLightColor(FLinearColor(0.95f, 0.22f, 0.14f, 1.f));
                VL->SetIntensity(220.f * Flick);
            }
        }
    }

    // Phase 2 A1: Below-grate farewell knock from Liang Qiu down inside the Pumps Well when crawling across X=[-215..-105]!
    if (bInVentNow && !bVentGrateFarewellPlayed && PlayerLoc.X > -215.f && PlayerLoc.X < -105.f && PlayerLoc.Z > 360.f)
    {
        bVentGrateFarewellPlayed = true;
        VentGrateGlowTimer = 6.5f;
        OnPlayCadence(TEXT("SSSL"));
        if (!Story->IsWalkthroughActive())
        {
            OnAcousticEchoTriggered(
                TEXT("通风管格栅下方 · 检修井深处"),
                TEXT("（脚下格栅渗出一点暖黄应急灯微光，井底传来扳手轻敲管壁的三短一长：去吧，先救那六个小的，别回头。）"),
                TEXT(""));
        }
    }
    if (VentGrateGlowTimer > 0.f)
    {
        VentGrateGlowTimer = FMath::Max(0.f, VentGrateGlowTimer - DtClamped);
        if (VentGrateGlowLight.IsValid())
        {
            const float Fade = FMath::Clamp(VentGrateGlowTimer / 1.4f, 0.f, 1.f);
            const float Shimmer = 0.80f + 0.20f * FMath::Sin(T * 5.2f);
            VentGrateGlowLight->SetIntensity(220.f * Fade * Shimmer);
        }
    }
    else if (VentGrateGlowLight.IsValid())
    {
        VentGrateGlowLight->SetIntensity(0.f);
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
        if (const int32* FoundIdx = M3CastTagToIndex.Find(Tag))
        {
            if (M3CastEntries.IsValidIndex(*FoundIdx) && M3CastEntries[*FoundIdx].Actor.IsValid())
            {
                M3CastEntries[*FoundIdx].Actor->SetActorHiddenInGame(!bVisible);
                TArray<AActor*> Attached;
                M3CastEntries[*FoundIdx].Actor->GetAttachedActors(Attached);
                for (AActor* Child : Attached)
                {
                    if (Child) Child->SetActorHiddenInGame(!bVisible);
                }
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
    const bool bVoiceActive = (VoiceAudio && VoiceAudio->IsPlaying());
    if (!bVoiceActive)
    {
        CurrentVoiceEnvelope = 0.f;
    }
    SmoothedVoiceEnvelope = FMath::FInterpTo(SmoothedVoiceEnvelope, CurrentVoiceEnvelope, DeltaSeconds, 18.f);

    const FVector PlayerEyePos = Eyes ? Eyes->GetComponentLocation() : (GetActorLocation() + FVector(0.f, 0.f, 72.f));

    for (int32 Idx = 0; Idx < M3CastEntries.Num(); ++Idx)
    {
        FM3CastEntry& Entry = M3CastEntries[Idx];
        AActor* A = Entry.Actor.Get();
        if (!A || A->IsHidden()) continue;

        const bool bIsXiaoSui = Entry.bIsXiaoSui;
        const bool bIsLiang = Entry.bIsLiang;
        const bool bIsPodCast = Entry.bIsPodCast;

        // 1. Living procedural stance look-at toward player when nearby (< 460 cm), clamped gently around base yaw!
        // v4.0 C3: Respect seated/prop-anchored children (tagged "C3_SeatedLocked" or "C3_FloorGentle") so seated bodies never rotate into stools/toys!
        float ResidualYawDeg = 0.f;
        float ResidualPitchDeg = 0.f;
        const bool bSeatedLocked = A->ActorHasTag(TEXT("C3_SeatedLocked"));
        const bool bFloorGentle  = A->ActorHasTag(TEXT("C3_FloorGentle"));
        if (!bIsPodCast && !bSeatedLocked)
        {
            const float BaseYaw = Entry.BaseYaw;
            const FVector CharHeadPos = A->GetActorLocation() + FVector(0.f, 0.f, bIsLiang ? 152.f : (bFloorGentle ? 72.f : 112.f));
            const FVector ToPlayer = PlayerEyePos - CharHeadPos;
            const float Dist2D = ToPlayer.Size2D();
            float TargetYaw = BaseYaw;
            if (Dist2D > 40.f && Dist2D < 460.f)
            {
                const float LookYaw = ToPlayer.Rotation().Yaw;
                // MetaHuman actors face +Y (actor Yaw + 90 deg), whereas Kid skeletal meshes also orient facing +Y!
                const float FacingOffset = 90.f;
                const float DesiredActorYaw = LookYaw - FacingOffset;
                const float DeltaFromBase = FMath::FindDeltaAngleDegrees(BaseYaw, DesiredActorYaw);
                const float MaxBodyTurn = bIsLiang ? 28.f : (bFloorGentle ? 10.f : 30.f);
                if (FMath::Abs(DeltaFromBase) < 105.f)
                {
                    const float ClampedTurn = FMath::Clamp(DeltaFromBase, -MaxBodyTurn, MaxBodyTurn);
                    TargetYaw = BaseYaw + ClampedTurn;
                    ResidualYawDeg = FMath::Clamp(DeltaFromBase - ClampedTurn, -32.f, 32.f);
                    ResidualPitchDeg = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(ToPlayer.Z, Dist2D)), -22.f, 22.f);
                }
            }
            FRotator CurRot = A->GetActorRotation();
            CurRot.Yaw = FMath::FixedTurn(CurRot.Yaw, TargetYaw, DeltaSeconds * (bIsLiang ? 38.f : 36.f));
            A->SetActorRotation(CurRot);
        }

        USkeletalMeshComponent* Sk = Entry.FaceMesh.Get();
        if (!Sk)
        {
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
            Entry.FaceMesh = Sk;
        }
        if (!Sk) continue;

        // 2. Natural asynchronous blinking every ~3.5-5.0 seconds per character
        const int32 Seed = Idx + 1;
        const float Period = 3.5f + (Seed % 5) * 0.38f;
        const float Phase = FMath::Fmod(T + Seed * 1.13f, Period);
        float Blink = 0.f;
        if (Phase < 0.16f)
        {
            Blink = FMath::Sin((Phase / 0.16f) * PI);
        }

        const bool bSpeaking = (HeroSpeechTimer > 0.f && Entry.Tag == ActiveHeroSpeakerTag)
            && (bVoiceActive || (Story && Story->HasActiveDialogue()));
        const float EnvGain = bVoiceActive
            ? FMath::Clamp(SmoothedVoiceEnvelope * 2.8f, 0.08f, 1.0f)
            : (0.45f + 0.40f * FMath::Sin(T * 13.0f) * FMath::Cos(T * 5.7f));
        const float JawAmt = bSpeaking ? FMath::Clamp(EnvGain * 0.56f, 0.f, 0.62f) : 0.f;
        const float FunnelAmt = bSpeaking ? (FMath::Max(0.f, FMath::Sin(T * 7.8f)) * EnvGain * 0.42f) : 0.f;
        const float SpreadAmt = bSpeaking ? (FMath::Max(0.f, FMath::Cos(T * 9.1f)) * EnvGain * 0.36f) : 0.f;

        const bool bIsMetaHumanFace = bIsLiang || Sk->GetName().Contains(TEXT("Face"), ESearchCase::IgnoreCase);
        if (bIsMetaHumanFace)
        {
            // Authentic UE 5.8 MetaHuman FaceMesh morph targets!
            Sk->SetMorphTarget(TEXT("head_lod0_mesh__eye_blink_L"), Blink);
            Sk->SetMorphTarget(TEXT("head_lod0_mesh__eye_blink_R"), Blink);

            // Live eyeball gaze tracking toward player eyes!
            const float GazeR = FMath::Clamp(ResidualYawDeg / 30.f, 0.f, 0.85f);
            const float GazeL = FMath::Clamp(-ResidualYawDeg / 30.f, 0.f, 0.85f);
            const float GazeU = FMath::Clamp(ResidualPitchDeg / 22.f, 0.f, 0.70f);
            const float GazeD = FMath::Clamp(-ResidualPitchDeg / 22.f, 0.f, 0.70f);
            Sk->SetMorphTarget(TEXT("head_lod0_mesh__eye_lookRight_L"), GazeR);
            Sk->SetMorphTarget(TEXT("head_lod0_mesh__eye_lookRight_R"), GazeR);
            Sk->SetMorphTarget(TEXT("head_lod0_mesh__eye_lookLeft_L"), GazeL);
            Sk->SetMorphTarget(TEXT("head_lod0_mesh__eye_lookLeft_R"), GazeL);
            Sk->SetMorphTarget(TEXT("head_lod0_mesh__eye_lookUp_L"), GazeU);
            Sk->SetMorphTarget(TEXT("head_lod0_mesh__eye_lookUp_R"), GazeU);
            Sk->SetMorphTarget(TEXT("head_lod0_mesh__eye_lookDown_L"), GazeD);
            Sk->SetMorphTarget(TEXT("head_lod0_mesh__eye_lookDown_R"), GazeD);

            // Warm subtle reassuring expression + real-time voice-envelope lip-sync
            Sk->SetMorphTarget(TEXT("head_lod0_mesh__mouth_cornerPull_left"), 0.16f);
            Sk->SetMorphTarget(TEXT("head_lod0_mesh__mouth_cornerPull_right"), 0.16f);
            Sk->SetMorphTarget(TEXT("head_lod0_mesh__jaw_open"), JawAmt);
            Sk->SetMorphTarget(TEXT("head_lod0_mesh__mouth_funnel_UL"), FunnelAmt);
            Sk->SetMorphTarget(TEXT("head_lod0_mesh__mouth_funnel_UR"), FunnelAmt);
            Sk->SetMorphTarget(TEXT("head_lod0_mesh__mouth_funnel_DL"), FunnelAmt);
            Sk->SetMorphTarget(TEXT("head_lod0_mesh__mouth_funnel_DR"), FunnelAmt);
            Sk->SetMorphTarget(TEXT("head_lod0_mesh__mouth_stretch_left"), SpreadAmt);
            Sk->SetMorphTarget(TEXT("head_lod0_mesh__mouth_stretch_right"), SpreadAmt);
        }
        else
        {
            // v3.2 All 6 Nursery/Pod children: asynchronous micro-blink + double-blink + contextual worried vs relieved expression!
            const float DoubleBlinkPhase = FMath::Fmod(T + Seed * 2.41f, Period * 2.7f);
            float ChildBlink = Blink;
            if (DoubleBlinkPhase > 0.24f && DoubleBlinkPhase < 0.38f)
            {
                ChildBlink = FMath::Max(ChildBlink, FMath::Sin(((DoubleBlinkPhase - 0.24f) / 0.14f) * PI) * 0.92f);
            }
            Sk->SetMorphTarget(TEXT("AK_09_EyeBlinkLeft"), ChildBlink);
            Sk->SetMorphTarget(TEXT("AK_10_EyeBlinkRight"), ChildBlink);

            int32 SmileIdx = -1;
            if (Entry.Tag == TEXT("Cast_XiaoSui_Garden")) SmileIdx = 0;
            else if (Entry.Tag == TEXT("Cast_Kid_Outer1")) SmileIdx = 1;
            else if (Entry.Tag == TEXT("Cast_Kid_Outer2")) SmileIdx = 2;
            else if (Entry.Tag == TEXT("Cast_Kid_Inner1")) SmileIdx = 3;
            else if (Entry.Tag == TEXT("Cast_Kid_Inner2")) SmileIdx = 4;
            else if (Entry.Tag == TEXT("Cast_Kid_Inner3")) SmileIdx = 5;

            const bool bKidsRelieved = Story && (Story->HasFlag(TEXT("nursery")) || Story->HasFlag(TEXT("liangRescued")) || Story->HasFlag(TEXT("boarded")));
            float TargetSmile = 0.f;
            float TargetTense = 0.f;
            if (bKidsRelieved)
            {
                const float BreathWave = 0.04f * FMath::Sin(T * 1.1f + Seed * 0.9f);
                TargetSmile = bIsXiaoSui ? (0.28f + BreathWave) : (0.14f + (Seed % 3) * 0.04f + BreathWave);
            }
            else
            {
                // Subtle apprehensive/worried micro-expression before comfort & evacuation rescue
                TargetTense = bIsXiaoSui ? 0.18f : (0.12f + (Seed % 3) * 0.04f);
            }
            if (SmileIdx >= 0 && KidSmileTimers[SmileIdx] > 0.f)
            {
                KidSmileTimers[SmileIdx] = FMath::Max(0.f, KidSmileTimers[SmileIdx] - DeltaSeconds);
                const float Alpha = FMath::Clamp(KidSmileTimers[SmileIdx] / 0.8f, 0.f, 1.f);
                TargetSmile = FMath::Max(TargetSmile, 0.68f * Alpha);
                TargetTense = 0.f;
            }
            if (SmileIdx >= 0)
            {
                KidSmoothedSmile[SmileIdx] = FMath::FInterpTo(KidSmoothedSmile[SmileIdx], TargetSmile, DeltaSeconds, 4.5f);
                KidSmoothedTense[SmileIdx] = FMath::FInterpTo(KidSmoothedTense[SmileIdx], TargetTense, DeltaSeconds, 4.5f);
                Sk->SetMorphTarget(TEXT("AK_44_MouthSmileLeft"), KidSmoothedSmile[SmileIdx]);
                Sk->SetMorphTarget(TEXT("AK_45_MouthSmileRight"), KidSmoothedSmile[SmileIdx]);
                Sk->SetMorphTarget(TEXT("AK_38_MouthPucker"), bSpeaking ? 0.f : KidSmoothedTense[SmileIdx]);
            }
            Sk->SetMorphTarget(TEXT("AK_25_JawOpen"), JawAmt);
            Sk->SetMorphTarget(TEXT("AA_VI_10_aa"), JawAmt * 0.78f);
            Sk->SetMorphTarget(TEXT("AK_32_MouthFunnel"), FunnelAmt);
            Sk->SetMorphTarget(TEXT("AA_VI_11_E"), SpreadAmt);
        }
    }
}

void AAftertoneClinicCharacter::HandleVoiceEnvelope(const USoundWave* PlayingSoundWave, const float EnvelopeValue)
{
    CurrentVoiceEnvelope = FMath::Clamp(EnvelopeValue, 0.f, 1.f);
}

void AAftertoneClinicCharacter::InitFirstPersonRig()
{
    if (!FPArmsHands) return;

    USkeletalMesh* BodySk = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/MetaHumans/CenYao/Body/SKM_MHC_CenYao_BodyMesh.SKM_MHC_CenYao_BodyMesh"));
    USkeletalMesh* SleevesSk = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/V23/SK_V23_FPSleeves.SK_V23_FPSleeves"));
    UMaterialInterface* SkinMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/V23/M_V23_FP_SkinBare.M_V23_FP_SkinBare"));
    UStaticMesh* FlashSm = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/V23/SM_V23_Flashlight.SM_V23_Flashlight"));

    FPAnimIdle = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/V23/AS_V23_FP_Idle.AS_V23_FP_Idle"));
    FPAnimFlashlight = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/V23/AS_V23_FP_FlashlightIdle.AS_V23_FP_FlashlightIdle"));
    FPAnimInteractPress = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/V23/AS_V23_FP_InteractPress.AS_V23_FP_InteractPress"));
    FPAnimValveTurn = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/V23/AS_V23_FP_ValveTurn.AS_V23_FP_ValveTurn"));
    FPAnimEarpieceTap = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/V23/AS_V23_FP_EarpieceTap.AS_V23_FP_EarpieceTap"));

    MatFlashLensOn = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/V23/M_V23_FlashLens_On.M_V23_FlashLens_On"));
    MatFlashLensOff = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/V23/M_V23_FlashLens_Off.M_V23_FlashLens_Off"));

    if (BodySk)
    {
        FPArmsHands->SetSkeletalMesh(BodySk);
        FPArmsHands->SetForcedLOD(1); // Keep full LOD0 anatomical hands & fingernails at all times
        FPArmsHands->SetDisablePostProcessBlueprint(false); // Run Epic's live 220-bone ABP_Body_PostProcess RBF deformer!
        if (SkinMat)
        {
            FPArmsHands->SetMaterial(0, SkinMat);
        }
        // True 1.0x physical human scale! Sleek lower-foreground framing (+4.4cm forward, -5.2cm below eye line)
        // under 58-deg portrait FP lens so hands sit naturally in lower thirds without crowding crosshair!
        FPArmsHands->SetBoundsScale(4.0f);
        FPArmsHands->StreamingDistanceMultiplier = 10.0f;
        FPArmsHands->SetRelativeLocation(FVector(-4.0f, 0.f, -161.2f));
        FPArmsHands->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
        FPArmsHands->SetRelativeScale3D(FVector(1.0f));
        FPArmsHands->SetAnimationMode(EAnimationMode::AnimationSingleNode);
        if (FPAnimIdle)
        {
            FPArmsHands->PlayAnimation(FPAnimIdle, true);
            CurrentPlayingFPAnim = TEXT("idle");
        }
    }
    if (FPArmsSleeves && SleevesSk && BodySk)
    {
        FPArmsSleeves->SetSkeletalMesh(SleevesSk);
        FPArmsSleeves->SetLeaderPoseComponent(FPArmsHands);
        FPArmsSleeves->SetBoundsScale(4.0f);
        FPArmsSleeves->StreamingDistanceMultiplier = 10.0f;
        FPArmsSleeves->SetRelativeLocation(FVector::ZeroVector);
        FPArmsSleeves->SetRelativeRotation(FRotator::ZeroRotator);
        FPArmsSleeves->SetRelativeScale3D(FVector(1.0f));
    }
    if (FPFlashlightMesh && FlashSm && BodySk)
    {
        FPFlashlightMesh->SetStaticMesh(FlashSm);
        FPFlashlightMesh->SetBoundsScale(6.0f);
        // Mounted on `hand_l` using exact Blender->UE contact-verified relative transform (zero skeleton mutation!)
        FPFlashlightMesh->AttachToComponent(FPArmsHands, FAttachmentTransformRules::SnapToTargetNotIncludingScale, TEXT("hand_l"));
        FPFlashlightMesh->SetRelativeLocation(FVector(7.9871f, -3.0782f, -2.1303f));
        FPFlashlightMesh->SetRelativeRotation(FQuat(-0.743259f, 0.251927f, -0.169221f, -0.596208f));
        FPFlashlightMesh->SetRelativeScale3D(FVector(1.0f));
        FPFlashlightMesh->SetVisibility(bFlashlightOn);
    }
    RefreshFPDeviceMaterials();
}

void AAftertoneClinicCharacter::RefreshFPDeviceMaterials()
{
    if (FPFlashlightMesh)
    {
        const TArray<FName> Slots = FPFlashlightMesh->GetMaterialSlotNames();
        for (int32 i = 0; i < Slots.Num(); ++i)
        {
            if (Slots[i].ToString().ToLower().Contains(TEXT("lens")))
            {
                if (UMaterialInterface* M = bFlashlightOn ? MatFlashLensOn : MatFlashLensOff)
                {
                    FPFlashlightMesh->SetMaterial(i, M);
                }
                break;
            }
        }
    }
}

void AAftertoneClinicCharacter::PlayFPAction(FName ActionName, float DurationSec)
{
    ActiveFPAction = ActionName;
    FPActionTimer = DurationSec;
    if (!FPArmsHands) return;
    UAnimSequence* TargetAnim = nullptr;
    if (ActionName == TEXT("press")) TargetAnim = FPAnimInteractPress;
    else if (ActionName == TEXT("valve")) TargetAnim = FPAnimValveTurn;
    else if (ActionName == TEXT("earpiece")) TargetAnim = FPAnimEarpieceTap;
    if (TargetAnim)
    {
        FPArmsHands->SetPlayRate(1.f);
        FPArmsHands->PlayAnimation(TargetAnim, false);
        CurrentPlayingFPAnim = ActionName;
    }
}

void AAftertoneClinicCharacter::UpdateFirstPersonArms(float DeltaSeconds, float Speed2D, bool bFreeWalk)
{
    if (!FPArmsRoot || !FPArmsHands) return;

    // Hide hands cleanly during menus, pointer-consoles, 3D prop inspection, endings, or arrival epilogue screen
    // Keep FP hands VISIBLE during Pure 3D Direct Knocking, Direct Morse Lamp & 3D Physical Hold actions!
    const bool bShouldHide = IsSystemOverlayActive() || IsInspectingProp() || bJournalOpen || WtEndingArrivalMode
        || (Story && (Story->IsPointerConsoleOpen() || Story->IsEndingActive()));
    const float TargetHide = bShouldHide ? 1.f : 0.f;
    FPArmsHideAlpha = FMath::FInterpTo(FPArmsHideAlpha, TargetHide, DeltaSeconds, 10.f);

    // Phase 1B S2: Deterministic FPAnimValveTurn scrubbing during 3D Valve Crank & Winch Hoist!
    const bool bScrubValveAnim = !bV23PreviewMode && HoldHud.bHolding
        && (HoldHud.Kind == EAftertoneHoldKind::PumpValve || HoldHud.Kind == EAftertoneHoldKind::WinchHoist)
        && FPAnimValveTurn != nullptr;
    if (bScrubValveAnim)
    {
        if (CurrentPlayingFPAnim != TEXT("valve_scrub"))
        {
            FPArmsHands->PlayAnimation(FPAnimValveTurn, true);
            FPArmsHands->SetPlayRate(0.f);
            CurrentPlayingFPAnim = TEXT("valve_scrub");
        }
        const float AnimLen = FMath::Max(0.1f, FPAnimValveTurn->GetPlayLength());
        const float CyclePos = FMath::Fmod(HoldHud.Progress * (HoldHud.Kind == EAftertoneHoldKind::WinchHoist ? 3.5f : 1.0f), 1.0f) * AnimLen;
        FPArmsHands->SetPosition(CyclePos, false);
        ActiveFPAction = TEXT("valve_scrub");
        FPActionTimer = 0.08f;
    }

    // Advance one-shot interaction action timers BEFORE updating flashlight mesh visibility (eliminates 1-frame pop-in!)
    if (FPActionTimer > 0.f && !bV23PreviewMode && !bScrubValveAnim)
    {
        FPActionTimer = FMath::Max(0.f, FPActionTimer - DeltaSeconds);
        if (FPActionTimer <= 0.f)
        {
            ActiveFPAction = NAME_None;
            FPArmsHands->SetPlayRate(1.f);
        }
    }

    const bool bVisible = (FPArmsHideAlpha < 0.96f);
    FPArmsHands->SetVisibility(bVisible, true);
    if (FPFlashlightMesh)
    {
        FPFlashlightMesh->SetVisibility(bVisible && bFlashlightOn && ActiveFPAction.IsNone());
    }

    if (ActiveFPAction.IsNone() && !bV23PreviewMode)
    {
        const FName WantAnim = bFlashlightOn ? TEXT("flashlight") : TEXT("idle");
        if (CurrentPlayingFPAnim != WantAnim)
        {
            UAnimSequence* Anim = bFlashlightOn ? FPAnimFlashlight : FPAnimIdle;
            if (Anim)
            {
                FPArmsHands->SetPlayRate(1.f);
                FPArmsHands->PlayAnimation(Anim, true);
                CurrentPlayingFPAnim = WantAnim;
            }
        }
    }

    // Spring-damped turn sway + figure-8 walking swing + smooth hide drop (calibrated for true 1.0x world scale)
    FPSwayOffset = FMath::Vector2DInterpTo(FPSwayOffset, FVector2D::ZeroVector, DeltaSeconds, 9.0f);
    const float WalkBlend = bFreeWalk ? FMath::Clamp(Speed2D / 145.f, 0.f, 1.f) : 0.f;
    const float SwayBobY = WalkBlend * 0.85f * FMath::Cos(CameraBobPhase);
    const float SwayBobZ = WalkBlend * 0.72f * FMath::Sin(CameraBobPhase * 2.0f) + 0.24f * FMath::Sin(BreathPhase * 1.65f);
    const float HideDropZ = -36.0f * FPArmsHideAlpha;
    FPArmsRoot->SetRelativeLocation(FVector(0.f, SwayBobY + FPSwayOffset.X * 0.55f, SwayBobZ + HideDropZ + FPSwayOffset.Y * 0.45f));
    FPArmsRoot->SetRelativeRotation(FRotator(FPSwayOffset.Y * 0.8f - 12.f * FPArmsHideAlpha, FPSwayOffset.X * 1.1f, -StrafeRollDeg * 1.15f));

    // Smooth tactical worklight beam with ~120ms cold-start ramp + natural Alien:Isolation-style hand-turn lag!
    if (TacticalFlashlight && Eyes)
    {
        if (bFlashlightOn && bVisible)
        {
            FlashlightWarmupAlpha = FMath::Min(1.f, FlashlightWarmupAlpha + DeltaSeconds / 0.12f);
        }
        else
        {
            FlashlightWarmupAlpha = 0.f;
        }
        const float WarmCurve = FMath::SmoothStep(0.f, 1.f, FlashlightWarmupAlpha);
        // Real-time adaptive proximity auto-dimming & polite beam-dip: prevents close-range wall & character face blowout!
        float DesiredProxGain = 1.f;
        float DesiredPolitePitch = 0.f;
        if (bFlashlightOn && bVisible && GetWorld())
        {
            const FVector Start = Eyes->GetComponentLocation();
            const FVector Fwd = Eyes->GetForwardVector();
            const FVector End = Start + Fwd * 240.f;
            FCollisionQueryParams Params(SCENE_QUERY_STAT(AftertoneFlashProx), false, this);
            FHitResult Hit;
            if (GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params))
            {
                const AActor* HitActor = Hit.GetActor();
                const bool bHitChar = HitActor && (
                    HitActor->FindComponentByClass<USkeletalMeshComponent>() != nullptr
                    || HitActor->GetName().Contains(TEXT("Cast_"), ESearchCase::IgnoreCase)
                    || HitActor->GetName().Contains(TEXT("CenYao"), ESearchCase::IgnoreCase));
                if (bHitChar)
                {
                    const float TProx = FMath::Clamp((Hit.Distance - 125.f) / 145.f, 0.f, 1.f);
                    DesiredProxGain = FMath::Lerp(0.045f, 1.0f, TProx);
                    DesiredPolitePitch = FMath::Lerp(-14.f, 0.f, TProx);
                }
                else
                {
                    const float TProx = FMath::Clamp((Hit.Distance - 70.f) / 140.f, 0.f, 1.f);
                    DesiredProxGain = FMath::Lerp(0.28f, 1.0f, TProx);
                }
            }
            // Direct cone-proximity check against cached NO_COLLISION living cast (Liang Qiu, Xiao Sui, children)
            for (const FM3CastEntry& Entry : M3CastEntries)
            {
                const AActor* CastActor = Entry.Actor.Get();
                if (!CastActor || CastActor->IsHidden()) continue;
                const FVector HeadPos = CastActor->GetActorLocation() + FVector(0.f, 0.f, Entry.bIsLiang ? 132.f : 92.f);
                const FVector ToChar = HeadPos - Start;
                const float Dist = ToChar.Size();
                if (Dist > 1.f && Dist < 280.f)
                {
                    const float CosAng = FVector::DotProduct(Fwd, ToChar / Dist);
                    if (CosAng > 0.62f)
                    {
                        const float TChar = FMath::Clamp((Dist - 125.f) / 155.f, 0.f, 1.f);
                        const float CharGain = FMath::Lerp(0.045f, 1.0f, TChar);
                        const float CharPitch = FMath::Lerp(-14.f, 0.f, TChar);
                        if (CharGain < DesiredProxGain)
                        {
                            DesiredProxGain = CharGain;
                        }
                        if (CharPitch < DesiredPolitePitch)
                        {
                            DesiredPolitePitch = CharPitch;
                        }
                    }
                }
            }
        }
        FlashlightProxGain = FMath::FInterpTo(FlashlightProxGain, DesiredProxGain, DeltaSeconds, 12.f);
        FlashlightPolitePitchDeg = FMath::FInterpTo(FlashlightPolitePitchDeg, DesiredPolitePitch, DeltaSeconds, 10.f);
        if (bAppliedUvColor != bUvMode)
        {
            bAppliedUvColor = bUvMode;
            TacticalFlashlight->SetLightColor(bUvMode ? FLinearColor(0.34f, 0.14f, 1.0f) : FLinearColor(1.0f, 0.93f, 0.82f));
        }
        const float BaseLumens = bUvMode ? 1350.f : 1950.f;
        const float TargetLumens = (bFlashlightOn && bVisible) ? (BaseLumens * WarmCurve * FlashlightProxGain) : 0.f;
        const float CurLumens = TacticalFlashlight->Intensity;
        TacticalFlashlight->SetIntensity(FMath::FInterpTo(CurLumens, TargetLumens, DeltaSeconds, 24.f));
        FRotator DesiredFlashRot = Eyes->GetComponentRotation();
        DesiredFlashRot.Pitch += FlashlightPolitePitchDeg;
        FlashlightLagRot = FMath::RInterpTo(FlashlightLagRot, DesiredFlashRot, DeltaSeconds, 14.5f);
        TacticalFlashlight->SetWorldRotation(FlashlightLagRot);

        // v3.1: Drive MPC_V30_Gameplay UVLightPos / UVLightDir / UVLightActive every frame (0 when off/white -> 100% invisible decals!)
        if (GameplayMPC && GetWorld())
        {
            const bool bUvActiveNow = bFlashlightOn && bUvMode && bVisible;
            const FVector EPos = Eyes->GetComponentLocation();
            const FVector EDir = Eyes->GetForwardVector();
            UKismetMaterialLibrary::SetVectorParameterValue(GetWorld(), GameplayMPC, TEXT("UVLightPos"), FLinearColor(EPos.X, EPos.Y, EPos.Z, 1.f));
            UKismetMaterialLibrary::SetVectorParameterValue(GetWorld(), GameplayMPC, TEXT("UVLightDir"), FLinearColor(EDir.X, EDir.Y, EDir.Z, 0.f));
            UKismetMaterialLibrary::SetScalarParameterValue(GetWorld(), GameplayMPC, TEXT("UVLightActive"), bUvActiveNow ? 1.f : 0.f);
        }
    }
}

void AAftertoneClinicCharacter::AddCameraShake(float Trauma)
{
    CameraTrauma = FMath::Clamp(CameraTrauma + Trauma, 0.f, 1.f);
}

void AAftertoneClinicCharacter::PlaySurfaceFootstep(bool bInVent)
{
    const FName Room = Story ? Story->GetCurrentRoom() : NAME_None;
    const TCHAR* Prefix = TEXT("/Game/V23/Audio/sfx_step_grate_0");
    float BaseVol = 0.44f;
    if (bInVent)
    {
        Prefix = TEXT("/Game/V23/Audio/sfx_step_vent_0");
        BaseVol = 0.48f;
    }
    else if (Room == TEXT("garden") || Room == TEXT("quarters"))
    {
        Prefix = TEXT("/Game/V23/Audio/sfx_step_wood_0");
        BaseVol = 0.42f;
    }
    else if (Room == TEXT("pumps") || Room == TEXT("cradle"))
    {
        Prefix = TEXT("/Game/V23/Audio/sfx_step_wet_0");
        BaseVol = 0.46f;
    }
    if (bIsCrouched && !bInVent)
    {
        BaseVol *= 0.62f;
    }
    int32 Take = FMath::RandRange(1, 4);
    if (Take == LastFootstepIdx) Take = (Take % 4) + 1;
    LastFootstepIdx = Take;
    const FString Path = FString::Printf(TEXT("%s%d"), Prefix, Take);
    if (Story && Story->IsWalkthroughActive())
    {
        Story->LogWalkthroughAudio(*Path, BaseVol);
    }
    if (USoundBase* Sfx = GetCachedSound(Path))
    {
        const float Pitch = FMath::FRandRange(0.95f, 1.05f);
        SpawnTrackedSound2D(Sfx, BaseVol, Pitch, false);
    }
}

void AAftertoneClinicCharacter::UpdateTactileFootstepsAndShake(float DeltaSeconds, float Speed2D, bool bFreeWalk, bool bInVent)
{
    // 1. Trigger surface-aware footstep exactly at CameraBobPhase*2.0 trough (-1 crossing)
    if (bFreeWalk && Speed2D > 26.f)
    {
        const float CurSin = FMath::Sin(CameraBobPhase * 2.0f);
        if (PrevBobSin > -0.78f && CurSin <= -0.78f)
        {
            PlaySurfaceFootstep(bInVent);
        }
        PrevBobSin = CurSin;
    }
    else
    {
        PrevBobSin = 0.f;
    }

    // 2. Smooth Strafe Roll bank (+/-1.15 deg)
    const float TargetRoll = (bFreeWalk && Speed2D > 15.f) ? (StrafeInputAxis * 1.15f) : 0.f;
    StrafeRollDeg = FMath::FInterpTo(StrafeRollDeg, TargetRoll, DeltaSeconds, 9.5f);

    // 3. Subtle proximity machinery rumble near active steam leaks or ascending lift
    if (bIsMedicalLowerLevel && Story && Story->IsDepressurizeActive())
    {
        CameraTrauma = FMath::Max(CameraTrauma, 0.14f);
    }
    if (bIsRelayUpperLevel && Story && Story->HasFlag(TEXT("circuit")) && RelayLiftPlatformActor.IsValid())
    {
        if (!RelayLiftPlatformActor->GetActorLocation().Equals(LiftPlatformRaisedLoc, 2.f))
        {
            CameraTrauma = FMath::Max(CameraTrauma, 0.18f);
        }
    }

    CameraTrauma = FMath::Max(0.f, CameraTrauma - DeltaSeconds * 1.15f);
}

uint32 AAftertoneClinicCharacter::GetEffectivePsoPrecompilesRemaining() const
{
    const uint32 EngineRemaining = FShaderPipelineCache::NumPrecompilesRemaining();
    const uint32 SimRemaining = (PsoSimulatedRemaining > 0) ? static_cast<uint32>(PsoSimulatedRemaining) : 0u;
    return EngineRemaining + SimRemaining;
}

void AAftertoneClinicCharacter::SetPsoBatchModeSafe(bool bFast)
{
    const int32 Desired = bFast ? 0 : 1;
    if (PsoLastBatchMode == Desired) return;
    PsoLastBatchMode = Desired;
    FShaderPipelineCache::SetBatchMode(bFast ? FShaderPipelineCache::BatchMode::Fast : FShaderPipelineCache::BatchMode::Background);
}

void AAftertoneClinicCharacter::HandleApplicationActivationChanged(bool bIsActive)
{
    bAppWindowActive = bIsActive;
    UE_LOG(LogTemp, Display, TEXT("[Focus] ApplicationActivationChanged bIsActive=%d HoldActive=%d"),
        bIsActive ? 1 : 0, IsPhysicalHoldActive() ? 1 : 0);

    if (!bIsActive)
    {
        ResetTransientGamepadStates();
        // Cancel every active physical hold, console hold, key-rebind listener, zoom/crouch & mouse capture so Alt+Tab never sticks or auto-commits!
        if (IsPhysicalHoldActive())
        {
            CancelPhysicalHold(false);
        }
        if (Story)
        {
            Story->CancelActiveHoldInputs();
        }
        if (!PendingRebindAction.IsNone())
        {
            CancelListeningForKeyRebind();
        }
        bZoomInspect = false;
        StrafeInputAxis = 0.f;
        if (!(Story && Story->IsInsideVentTunnel()))
        {
            UnCrouch();
        }
        AppliedCursorMode = -1;
        if (FSlateApplication::IsInitialized())
        {
            FSlateApplication::Get().ReleaseAllPointerCapture();
        }
        if (APlayerController* PC = Cast<APlayerController>(GetController()))
        {
            PC->FlushPressedKeys();
        }
    }
    else
    {
        // Force fresh cursor/input mode re-application after Alt+Tab return so FPS mouse-look & UI pointer always recover cleanly.
        AppliedCursorMode = -1;
        UpdateCursorMode();
    }
    SyncCinemaPauseState(bCinemaPausedRequested || ShouldPauseCinemaPlayback());
}

void AAftertoneClinicCharacter::BeginDisplaySyncWatch(
    int32 PreMode, int32 PreX, int32 PreY, int32 TargetMode, int32 TargetX, int32 TargetY, bool bShowToast)
{
    bPendingDisplaySync = true;
    PendingDisplayPreMode = PreMode;
    PendingDisplayPreX = PreX;
    PendingDisplayPreY = PreY;
    PendingDisplayTargetMode = TargetMode;
    PendingDisplayTargetX = TargetX;
    PendingDisplayTargetY = TargetY;
    PendingDisplayLastMode = PreMode;
    PendingDisplayLastX = PreX;
    PendingDisplayLastY = PreY;
    PendingDisplayStableFrames = 0;
    PendingDisplaySyncElapsed = 0.f;
    bPendingDisplayShowToast = bShowToast;
}

void AAftertoneClinicCharacter::TickDisplaySyncWatch(float DeltaSeconds)
{
    if (!bPendingDisplaySync) return;
    PendingDisplaySyncElapsed += FMath::Clamp(DeltaSeconds, 0.001f, 0.1f);

    int32 CurMode = UserPrefs.WindowMode;
    int32 CurX = UserPrefs.ResolutionX;
    int32 CurY = UserPrefs.ResolutionY;
    FAftertoneUserSettingsStore::QueryActualViewportDisplay(CurMode, CurX, CurY);
    FAftertoneUserSettingsStore::ClampResolution(CurX, CurY);

    if (CurMode == PendingDisplayLastMode && CurX == PendingDisplayLastX && CurY == PendingDisplayLastY)
    {
        ++PendingDisplayStableFrames;
    }
    else
    {
        PendingDisplayLastMode = CurMode;
        PendingDisplayLastX = CurX;
        PendingDisplayLastY = CurY;
        PendingDisplayStableFrames = 1;
    }

    const bool bMatchesTarget = (CurMode == PendingDisplayTargetMode && CurX == PendingDisplayTargetX && CurY == PendingDisplayTargetY);
    const bool bChangedFromPre = (CurMode != PendingDisplayPreMode || CurX != PendingDisplayPreX || CurY != PendingDisplayPreY);
    const bool bStableTarget = (bMatchesTarget && PendingDisplayStableFrames >= 2);
    const bool bOsClampedSettle = (bChangedFromPre && PendingDisplayStableFrames >= 3 && PendingDisplaySyncElapsed >= 0.15f);
    const bool bTimedOut = (PendingDisplaySyncElapsed >= 1.5f);

    if (bStableTarget || bOsClampedSettle || bTimedOut)
    {
        bPendingDisplaySync = false;
        UserPrefs.WindowMode = FMath::Clamp(CurMode, 0, 2);
        UserPrefs.ResolutionX = CurX;
        UserPrefs.ResolutionY = CurY;
        FAftertoneUserSettingsStore::Save(UserPrefs);
        if (HudWidget.IsValid())
        {
            if (bPendingDisplayShowToast)
            {
                HudWidget->PushToast(FAftertoneLoc::Fmt(TEXT("显示设置已应用：%dx%d"), UserPrefs.ResolutionX, UserPrefs.ResolutionY));
            }
            if (bSettingsMenuOpen && SettingsActiveTab == 0)
            {
                HudWidget->RebuildDynamicSections();
            }
        }
        bPendingDisplayShowToast = false;
    }
}

void AAftertoneClinicCharacter::UpdateAirlockTransition(float DeltaSeconds)
{
    if (bAirlockTransitionOut)
    {
        SetPsoBatchModeSafe(true);
        AirlockFadeAlpha = FMath::Clamp(AirlockFadeAlpha + DeltaSeconds * 1.25f, 0.f, 1.f);
        if (AirlockFadeAlpha >= 0.99f && !PendingTravelMap.IsNone())
        {
            const FName Dest = PendingTravelMap;
            PendingTravelMap = NAME_None;
            bAirlockTransitionOut = false;
            bTravelCommitted = true;
            UGameplayStatics::OpenLevel(this, Dest);
        }
    }
    else if (bAirlockTransitionIn)
    {
        if (bPsoWarmupActive)
        {
            PsoWarmupElapsedSec += FMath::Clamp(DeltaSeconds, 0.001f, 0.1f);
            const uint32 Rem = GetEffectivePsoPrecompilesRemaining();
            if (Rem > 0 && PsoWarmupElapsedSec < PsoWarmupTimeoutSec)
            {
                SetPsoBatchModeSafe(true);
                AirlockFadeAlpha = 1.0f;
                PsoWarmupHintText = FAftertoneLoc::Fmt(TEXT("着色器管线预热中...（剩余 %u 项）"), Rem);
                return;
            }
            UE_LOG(LogTemp, Display, TEXT("[PSO] Warmup finished/timeout Rem=%u Elapsed=%.2fs Timeout=%.1fs"),
                Rem, PsoWarmupElapsedSec, PsoWarmupTimeoutSec);
            bPsoWarmupActive = false;
            PsoSimulatedRemaining = 0;
            PsoWarmupHintText.Empty();
            SetPsoBatchModeSafe(false);
        }
        if (LevelWarmupFramesRemaining > 0)
        {
            --LevelWarmupFramesRemaining;
            AirlockFadeAlpha = 1.0f;
            return;
        }
        SetPsoBatchModeSafe(false);
        AirlockFadeAlpha = FMath::Clamp(AirlockFadeAlpha - DeltaSeconds * 2.85f, 0.f, 1.f);
        if (AirlockFadeAlpha <= 0.01f)
        {
            AirlockFadeAlpha = 0.f;
            bAirlockTransitionIn = false;
            PsoWarmupHintText.Empty();
            if (Story)
            {
                TryTriggerAreaBanner(Story->GetCurrentRoom());
            }
        }
    }
}

EAftertoneFocusCategory AAftertoneClinicCharacter::ClassifyInteractable(const AAftertoneInteractableActor* Target, const UAftertoneStorySubsystem* InStory)
{
    if (!Target) return EAftertoneFocusCategory::None;
    const FName Id = Target->InteractId;
    if (Target->bIsDoor || Id == TEXT("vent_entry") || Id == TEXT("vent_exit") || Id == TEXT("nursery_gate"))
    {
        return EAftertoneFocusCategory::Airlock;
    }
    if (Id == TEXT("cen") || Id == TEXT("liang_pumps") || Id == TEXT("liang_garden") || Id == TEXT("xiaosui_garden"))
    {
        return EAftertoneFocusCategory::Talk;
    }
    if (Id == TEXT("spool") && InStory && InStory->HasFlag(TEXT("broadcast")) && InStory->HasFlag(TEXT("seal")))
    {
        return EAftertoneFocusCategory::Terminal;
    }
    if (Id == TEXT("beacon") || Id == TEXT("bearing") || Id == TEXT("buoy") || Id == TEXT("bus")
        || Id == TEXT("dish") || Id == TEXT("distributor") || Id == TEXT("diverter")
        || Id == TEXT("hydraulics") || Id == TEXT("knock") || Id == TEXT("lamp")
        || Id == TEXT("launch") || Id == TEXT("monitor") || Id == TEXT("reader")
        || Id == TEXT("relay_lamp") || Id == TEXT("winch") || Id == TEXT("window"))
    {
        return EAftertoneFocusCategory::Terminal;
    }
    return EAftertoneFocusCategory::Inspect;
}

void AAftertoneClinicCharacter::UpdateFocusRaycast()
{
    FocusedActor.Reset();
    FocusedPrompt.Empty();
    FocusedCategory = EAftertoneFocusCategory::None;
    FocusedNurseryChildIdx = -1;
    FocusedToyIdx = -1;
    if (!CanUseWorldInteraction() || IsPhysicalHoldActive() || bRadioTunerOpen || (Story && Story->IsDirect3DInteractiveConsoleOpen())) return;

    const FVector Start = Eyes->GetComponentLocation();
    const FVector Dir = Eyes->GetForwardVector();
    const FVector End = Start + Dir * 340.f;

    const bool bAllowNurseryRollCall = bIsMedicalLowerLevel && Story && !Story->IsWalkthroughActive()
        && Story->HasFlag(TEXT("resonance")) && !Story->HasFlag(TEXT("boarded"))
        && Story->HasFlag(TEXT("slingBag")) && !Story->HasFlag(TEXT("nursery"));

    FCollisionQueryParams Params(SCENE_QUERY_STAT(AftertoneFocus), false, this);
    TArray<FHitResult> Hits;
    for (int32 Attempt = 0; Attempt < 4; ++Attempt)
    {
        Hits.Reset();
        if (!GetWorld()->LineTraceMultiByChannel(Hits, Start, End, ECC_Visibility, Params))
        {
            break;
        }
        bool bRetryPenetrating = false;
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
                    // When 3D nursery roll-call is active, let looking at Xiao Sui route into 3D roll-call first!
                    if (bAllowNurseryRollCall && Target->InteractId == TEXT("xiaosui_garden"))
                    {
                        break;
                    }
                    FocusedActor = Target;
                    FocusedPrompt = Prompt;
                    FocusedCategory = ClassifyInteractable(Target, Story);
                    return;
                }
                break;
            }
            if (Hit.bStartPenetrating && Hit.GetActor())
            {
                // Ignore oversized enclosing architectural simple-collision hulls wrapping the camera so nearby interactables stay focusable!
                Params.AddIgnoredActor(Hit.GetActor());
                bRetryPenetrating = true;
                break;
            }
            // Hit solid non-interactable geometry (wall/tank/bulkhead) -> stop tracing behind solid walls
            if (Hit.bBlockingHit)
            {
                break;
            }
        }
        if (!bRetryPenetrating)
        {
            break;
        }
    }

    // Phase 2 A2: 3D in-world roll-call focus across all 6 visible nursery children (zero deformation / zero pathing!)
    if (bAllowNurseryRollCall)
    {
        static const FName KidTags[6] = {
            TEXT("Cast_XiaoSui_Garden"), TEXT("Cast_Kid_Outer1"), TEXT("Cast_Kid_Outer2"),
            TEXT("Cast_Kid_Inner1"), TEXT("Cast_Kid_Inner2"), TEXT("Cast_Kid_Inner3")
        };
        float BestScore = 0.90f;
        int32 BestKid = -1;
        for (int32 c = 0; c < 6; ++c)
        {
            const int32* IdxPtr = M3CastTagToIndex.Find(KidTags[c]);
            if (!IdxPtr || !M3CastEntries.IsValidIndex(*IdxPtr)) continue;
            AActor* KidActor = M3CastEntries[*IdxPtr].Actor.Get();
            if (!KidActor || KidActor->IsHidden()) continue;
            const FVector KidCenter = KidActor->GetActorLocation() + FVector(0.f, 0.f, 78.f);
            const FVector ToKid = KidCenter - Start;
            const float Dist = ToKid.Size();
            if (Dist < 30.f || Dist > 245.f) continue;
            const float Dot = FVector::DotProduct(Dir, ToKid / Dist);
            if (Dot > BestScore)
            {
                BestScore = Dot;
                BestKid = c;
            }
        }
        if (BestKid >= 0)
        {
            FocusedNurseryChildIdx = BestKid;
            FocusedCategory = EAftertoneFocusCategory::Talk;
            const int32 CurName = Story->GetDeductionFieldCallName(BestKid);
            if (BestKid == 0 && CurName == 0)
            {
                FocusedPrompt = TEXT("小穗 · 已点名（[E] 展开右侧气囊配重编组条）");
            }
            else if (CurName >= 0)
            {
                FocusedPrompt = FAftertoneLoc::Fmt(TEXT("唤名点名 · 当前名牌［%s］（[E] 切换姓名 · [Z] 拉近看衣帽）"),
                    *UAftertoneStorySubsystem::GetChildShortName(CurName));
            }
            else
            {
                FocusedPrompt = TEXT("靠近唤名点名 · 观察衣帽身高特征（[E] 唤名 · [Z] 拉近）");
            }
            return;
        }
    }

    if (bIsClinicLevel && (!Story || !Story->HasFlag(TEXT("boarded"))))
    {
        const FVector PodCenter(0.f, 0.f, 128.f);
        const FVector ToPod = PodCenter - Start;
        const float Dist = ToPod.Size();
        if (Dist < 310.f && FVector::DotProduct(Dir, ToPod / FMath::Max(1.f, Dist)) > 0.72f)
        {
            if (!bWakeTriggered)
            {
                FocusedPrompt = TEXT("靠近呼唤，唤醒冷眠舱中的岑遥");
                FocusedCategory = EAftertoneFocusCategory::Talk;
            }
            else if (bInSeatedIdle && Story)
            {
                FocusedPrompt = Story->HasFlag(TEXT("cen")) ? TEXT("与岑遥继续交谈") : TEXT("与苏醒的岑遥交谈");
                FocusedCategory = EAftertoneFocusCategory::Talk;
            }
            return;
        }
    }

    if (!(Story && Story->IsWalkthroughActive()))
    {
        TryFocusV31Toy(Start, Dir);
    }
}

void AAftertoneClinicCharacter::UpdateAcousticEarpiece(float DeltaSeconds)
{
    const bool bContact = Story && Story->GetEarpieceMode() == EAftertoneEarpieceMode::ContactMic;
    const float T = GetWorld()->GetTimeSeconds();
    if (AcousticLockFlashTimer > 0.f)
    {
        AcousticLockFlashTimer = FMath::Max(0.f, AcousticLockFlashTimer - DeltaSeconds);
    }

    float BestScore = 0.08f;
    float BestRawSig = 0.08f;
    float BestSteadyEnv = 0.f;
    float LeftPipeSig = 0.f;
    float RightPipeSig = 0.f;
    FName BestSourceId = NAME_None;
    FVector BestPos = FVector::ZeroVector;
    float BestFreq = 2.4f;
    bool BestDiscoverable = false;
    bool bHasBest = false;
    FString BestLabel;

    if (bContact && Eyes)
    {
        const FVector EyePos = Eyes->GetComponentLocation();
        const FVector EyeFwd = Eyes->GetForwardVector();

        auto SampleSource = [&](FName SrcId, const FVector& Pos, float Radius, float PulseVal, float FreqHz, bool bDiscoverable, const TCHAR* Label) -> float
        {
            const float Dist = FVector::Dist(EyePos, Pos);
            const float Prox = FMath::Clamp(1.f - (Dist - 70.f) / Radius, 0.f, 1.f);
            const float Align = FMath::Clamp(FVector::DotProduct(EyeFwd, (Pos - EyePos).GetSafeNormal()), 0.f, 1.f);
            // Separate steady geometric envelope (used for target stability & lock-on reachability across all 8 signatures)
            // from instantaneous rhythmic pulse (used for oscilloscope animation & audio volume).
            const float SteadyEnv = Prox * (0.45f + 0.55f * Align);
            const float Sig = SteadyEnv * PulseVal;
            const float StickyBonus = (SrcId == ActiveAcousticSourceId && !SrcId.IsNone() && SteadyEnv > 0.08f) ? 0.08f : 0.f;
            const float Score = SteadyEnv + StickyBonus;
            if (SteadyEnv > 0.08f && Score > BestScore)
            {
                BestScore = Score;
                BestSteadyEnv = SteadyEnv;
                BestRawSig = Sig;
                BestSourceId = SrcId;
                BestPos = Pos;
                BestFreq = FreqHz;
                BestDiscoverable = bDiscoverable;
                BestLabel = ALOC(Label);
                bHasBest = true;
            }
            return Sig;
        };

        if (bIsClinicLevel)
        {
            const float Heart = 0.55f + 0.45f * FMath::Pow(FMath::Max(0.f, FMath::Sin(T * 4.6f)), 6.f);
            SampleSource(TEXT("clinic_heart"), FVector(0.f, 0.f, 108.f), 280.f, Heart, 4.6f, true, bInSeatedIdle ? TEXT("舱体脉冲 · 复温稳定") : TEXT("低温心跳 · 44 BPM"));
            SampleSource(TEXT("clinic_pumps_door"), FVector(-115.f, -435.f, 125.f), 290.f, 0.50f + 0.50f * FMath::Abs(FMath::Sin(T * 2.1f)), 2.1f, false, TEXT("门后管壁 · 泵房回压震动"));
            SampleSource(TEXT("clinic_pump"), FVector(225.f, -205.f, 155.f), 230.f, 0.58f, 3.0f, false, TEXT("循环泵 · 太阳翼维持母线"));
        }
        else if (bIsAct1Level)
        {
            const FName CurRoute = Story ? Story->GetRoute() : NAME_None;
            const float Knock = 0.40f + 0.60f * FMath::Pow(FMath::Max(0.f, FMath::Sin(T * 3.4f)), 8.f);
            SampleSource(TEXT("dock_knock"), FVector(-440.f, 0.f, 125.f), 320.f, Knock, 3.4f, true, TEXT("气闸舱壁 · 三短一长敲击回响"));
            const float Heart = 0.50f + 0.50f * FMath::Pow(FMath::Max(0.f, FMath::Sin(T * 4.6f)), 6.f);
            SampleSource(TEXT("commons_heart"), FVector(434.f, -155.f, 125.f), 340.f,
                CurRoute == TEXT("relay") ? (Heart * 0.72f) : Heart, 4.6f, true,
                CurRoute == TEXT("relay") ? TEXT("A 路绿线 · 低温维持（仅余太阳翼微弱心跳）") : TEXT("A 路绿线 · 诊疗室低温微弱心跳"));
            const float Hum = 0.55f + 0.35f * FMath::Abs(FMath::Sin(T * 6.2f));
            SampleSource(TEXT("commons_cable"), FVector(434.f, 195.f, 125.f), 340.f,
                CurRoute == TEXT("medical") ? (Hum * 0.62f) : Hum, 6.2f, true,
                CurRoute == TEXT("medical") ? TEXT("B 路琥珀线 · 断电静默（升降制动锁死）") : TEXT("B 路琥珀线 · 升降井配重与碳化爬电嗡鸣"));
            SampleSource(TEXT("commons_window"), FVector(0.f, -345.f, 125.f), 280.f, 0.62f, 2.8f, false, TEXT("舷窗短波 · 潮汛号守听载波"));
            // Phase 1C S1: Spatial memory #9 (Quarters bedside rehearsal tape echo)
            const float BedTape = 0.48f + 0.36f * FMath::Sin(T * 4.1f);
            SampleSource(TEXT("quarters_bed"), FVector(-140.f, 620.f, 105.f), 320.f, BedTape, 4.1f, true, TEXT("宿舍床头 · 三年前数到五笑场的磁带残响"));
        }
        else if (bIsMedicalLowerLevel)
        {
            const bool bNurseryDone = Story && Story->HasFlag(TEXT("nursery"));
            const bool bLiangOut = Story && Story->HasFlag(TEXT("rescuedLiang"));
            const bool bResonanceDone = Story && Story->HasFlag(TEXT("resonance"));

            if (!bNurseryDone && !bLiangOut)
            {
                const float Wrench = 0.50f + 0.50f * FMath::Pow(FMath::Max(0.f, FMath::Sin(T * 3.1f)), 6.f);
                LeftPipeSig = SampleSource(TEXT("pumps_wrench"), FVector(-295.f, -305.f, 135.f), 340.f, Wrench, 3.1f, true, TEXT("左管 · 井底咳嗽与扳手轻敲"));
            }
            const float Taps = 0.45f + 0.55f * FMath::Abs(FMath::Sin(T * 5.2f));
            RightPipeSig = SampleSource(TEXT("garden_knock"), FVector(-225.f, -305.f, 135.f), 340.f, Taps, 5.2f, true, TEXT("右管 · 六根手指雨点般轻敲"));

            if (Story && !Story->IsPumpValveFixed(0))
            {
                const FVector V0Loc = (PumpValveActors.IsValidIndex(0) && PumpValveActors[0].IsValid())
                    ? PumpValveActors[0]->GetActorLocation()
                    : FVector(-775.f, 312.f, 134.f);
                SampleSource(TEXT("valve_0"), V0Loc, 440.f, 0.86f + 0.14f * FMath::Sin(T * 12.f), 11.5f, false, TEXT("北西手轮阀 V-01 · 高频临界尖啸（高压主漏口！长按 [E] 拧紧）"));
            }
            if (Story && !Story->AreAllPumpLeaksFixed())
            {
                const FVector V1Loc = (PumpValveActors.IsValidIndex(1) && PumpValveActors[1].IsValid())
                    ? PumpValveActors[1]->GetActorLocation()
                    : FVector(-775.f, -312.f, 134.f);
                SampleSource(TEXT("valve_1_benign"), V1Loc, 340.f, 0.34f + 0.12f * FMath::Sin(T * 3.8f), 3.8f, false, TEXT("南西手轮阀 V-02 · 普通低频冷凝排汽（密封完好，无需关断）"));
            }
            if (Story && !Story->IsPumpValveFixed(2))
            {
                const FVector V2Loc = (PumpValveActors.IsValidIndex(2) && PumpValveActors[2].IsValid())
                    ? PumpValveActors[2]->GetActorLocation()
                    : FVector(-150.f, -312.f, 134.f);
                SampleSource(TEXT("valve_2"), V2Loc, 440.f, 0.86f + 0.14f * FMath::Cos(T * 11.f), 10.8f, false, TEXT("南东手轮阀 V-03 · 高频临界尖啸（高压主漏口！长按 [E] 拧紧）"));
            }
            if (Story && Story->IsInsideVentTunnel())
            {
                const float BelowTap = 0.55f + 0.45f * FMath::Pow(FMath::Max(0.f, FMath::Sin(T * 3.4f)), 6.f);
                SampleSource(TEXT("pumps_wrench"), FVector(-160.f, 0.f, 380.f), 360.f, BelowTap, 3.4f, true, TEXT("通风管格栅下方 · 梁秋在检修井轻敲管壁"));
            }
            if (Story && Story->GetPressureState().bBypassLeakOpen && !Story->HasFlag(TEXT("pressure")))
            {
                SampleSource(TEXT("hyd_bypass"), FVector(-600.f, 295.f, 145.f), 320.f, 0.78f, 9.5f, false, TEXT("气液蓄能均压台旁通 · 氮气背压管路嘶嘶泄压"));
            }
            if (!bResonanceDone)
            {
                const float GateTap = 0.40f + 0.60f * FMath::Pow(FMath::Max(0.f, FMath::Sin(T * 3.8f)), 6.f);
                SampleSource(TEXT("garden_knock"), FVector(65.f, 0.f, 130.f), 320.f, GateTap, 3.8f, true, TEXT("苗圃隔门 · 门后三短一长轻敲回音"));
            }
            else
            {
                SampleSource(TEXT("garden_wall"), FVector(185.f, 315.f, 130.f), 320.f, 0.52f + 0.28f * FMath::Sin(T * 3.2f), 3.2f, true, TEXT("苗圃北墙 · 蜡笔白鲸与三年身高刻度残响"));
            }
            SampleSource(TEXT("cradle_porthole"), FVector(1180.f, -230.f, 135.f), 360.f, 0.50f + 0.30f * FMath::Sin(T * 2.4f), 2.4f, true, TEXT("艇坞南舷窗 · 潮汛号低频守听船体共振"));
        }
        else if (bIsRelayUpperLevel)
        {
            const bool bCircuitDone = Story && Story->HasFlag(TEXT("circuit"));
            if (!bCircuitDone)
            {
                const float Arc = 0.55f + 0.45f * FMath::Abs(FMath::Sin(T * 7.8f));
                SampleSource(TEXT("lift_circuit"), FVector(-620.f, 305.f, 145.f), 340.f, Arc, 7.8f, false, TEXT("PWR/06 配电柜 · 48V 过载跳闸警报嗡鸣"));
                const float FaultHum = 0.78f + 0.22f * FMath::Abs(FMath::Sin(T * 9.2f));
                SampleSource(TEXT("lift_c_fault"), FVector(-480.f, 295.f, 145.f), 380.f, FaultHum, 9.2f, false, TEXT("北墙 C 支路检修灯带 · 0.2 MΩ 盐雾碳化爬电嗡鸣（建议在 PWR/06 隔离 C 支路）"));
            }
            SampleSource(TEXT("lift_platform"), FVector(-480.f, -60.f, 110.f), 360.f, 0.52f + 0.32f * FMath::Sin(T * 2.8f), 2.8f, true, TEXT("升降井货台 · 00:17 铅铜盘齿轮咬合残响"));
            SampleSource(TEXT("archive_tape"), FVector(120.f, -245.f, 120.f), 300.f, 0.56f, 5.0f, true, TEXT("事故母盘机 · 模拟磁头与底噪震动"));
            SampleSource(TEXT("antenna_k07"), FVector(1040.f, 0.f, 125.f), 380.f, 0.66f + 0.24f * FMath::Sin(T * 4.4f), 4.4f, true, TEXT("外环阵列 · K07 远距载波锁相脉冲"));
        }
    }
    else
    {
        BestRawSig = 0.16f + 0.08f * FMath::Sin(T * 3.1f);
        BestLabel = TEXT("公开频段 · 静默守听");
    }

    AcousticMeterLevel = FMath::FInterpTo(AcousticMeterLevel, FMath::Clamp(BestRawSig, 0.04f, 1.f), DeltaSeconds, 8.f);
    ContactSignalLabel = BestLabel;

    // Populate live 60fps directional oscilloscope reading & steady-aim signature lock-on (zero OnStateChanged spam!)
    if (bContact && bHasBest && Eyes)
    {
        if (BestSourceId != ActiveAcousticSourceId)
        {
            ActiveAcousticSourceId = BestSourceId;
            AcousticLockTimer = 0.f;
        }
        const FVector LocalPos = Eyes->GetComponentTransform().InverseTransformPosition(BestPos);
        const FVector LocalDir = LocalPos.GetSafeNormal();
        const float RawBearing = FMath::RadiansToDegrees(FMath::Atan2(LocalDir.Y, LocalDir.X));
        const float HorizLen = FMath::Max(0.001f, FMath::Sqrt(LocalDir.X * LocalDir.X + LocalDir.Y * LocalDir.Y));
        const float RawElev = FMath::RadiansToDegrees(FMath::Atan2(LocalDir.Z, HorizLen));

        if (!AcousticReading.bHasDirection)
        {
            AcousticReading.BearingDeg = RawBearing;
            AcousticReading.ElevationDeg = RawElev;
        }
        else
        {
            const float DeltaB = FMath::FindDeltaAngleDegrees(AcousticReading.BearingDeg, RawBearing);
            AcousticReading.BearingDeg = FMath::UnwindDegrees(AcousticReading.BearingDeg + DeltaB * FMath::Clamp(DeltaSeconds * 11.f, 0.f, 1.f));
            AcousticReading.ElevationDeg = FMath::FInterpTo(AcousticReading.ElevationDeg, RawElev, DeltaSeconds, 10.f);
        }

        AcousticReading.SourceId = BestSourceId;
        AcousticReading.Label = BestLabel;
        AcousticReading.Strength = AcousticMeterLevel;
        AcousticReading.FrequencyHz = BestFreq;
        AcousticReading.bHasDirection = true;
        AcousticReading.bDiscoverable = BestDiscoverable;

        if (BestDiscoverable && Story && !Story->IsWalkthroughActive() && CanUseWorldInteraction())
        {
            const bool bInVoyage = Story->HasAcousticInCurrentVoyage(BestSourceId);
            const bool bInArchive = Story->HasAcousticInArchive(BestSourceId);
            if (!bInVoyage || !bInArchive)
            {
                // Lock-on uses steady geometric proximity+alignment envelope (>= 0.46 within ±24 deg) so pulsed knocks/heartbeats ALWAYS reach 1.30s!
                if (BestSteadyEnv >= 0.46f && FMath::Abs(RawBearing) <= 24.f)
                {
                    AcousticLockTimer = FMath::Min(1.30f, AcousticLockTimer + DeltaSeconds);
                    if (AcousticLockTimer >= 1.30f)
                    {
                        if (Story->DiscoverAcousticSignature(BestSourceId))
                        {
                            PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_duplex_lock"), 0.58f);
                            AcousticLockFlashTimer = 1.6f;
                        }
                        else
                        {
                            // Reset lock progress on persistence failure so retry requires an intentional re-hold instead of 60fps disk spam
                            AcousticLockTimer = 0.f;
                        }
                    }
                }
                else
                {
                    AcousticLockTimer = FMath::Max(0.f, AcousticLockTimer - DeltaSeconds * 0.55f);
                }
                AcousticReading.LockProgress = FMath::Clamp(AcousticLockTimer / 1.30f, 0.f, 1.f);
            }
            else
            {
                AcousticReading.LockProgress = 1.f;
            }
            AcousticReading.bLocked = Story->HasAcousticInCurrentVoyage(BestSourceId) && Story->HasAcousticInArchive(BestSourceId);
        }
        else
        {
            AcousticLockTimer = FMath::Max(0.f, AcousticLockTimer - DeltaSeconds * 1.2f);
            AcousticReading.LockProgress = 0.f;
            AcousticReading.bLocked = (!Story || !Story->IsWalkthroughActive())
                && BestDiscoverable && Story && Story->HasAcousticInArchive(BestSourceId);
        }
    }
    else
    {
        ActiveAcousticSourceId = NAME_None;
        AcousticLockTimer = FMath::Max(0.f, AcousticLockTimer - DeltaSeconds * 1.5f);
        AcousticReading.SourceId = NAME_None;
        AcousticReading.Label = BestLabel;
        AcousticReading.Strength = AcousticMeterLevel;
        AcousticReading.BearingDeg = 0.f;
        AcousticReading.ElevationDeg = 0.f;
        AcousticReading.FrequencyHz = bContact ? 2.0f : 1.6f;
        AcousticReading.LockProgress = 0.f;
        AcousticReading.bHasDirection = false;
        AcousticReading.bDiscoverable = false;
        AcousticReading.bLocked = false;
    }

    const float SfxGain = GetEffectiveSfxGain();
    if (bTitleScreenActive || bIntroFilmPlaying)
    {
        if (RadioAudio) RadioAudio->SetVolumeMultiplier(FMath::FInterpTo(RadioAudio->VolumeMultiplier, 0.f, DeltaSeconds, 8.f));
        if (BuoyLoopAudio) BuoyLoopAudio->SetVolumeMultiplier(FMath::FInterpTo(BuoyLoopAudio->VolumeMultiplier, 0.f, DeltaSeconds, 8.f));
        if (ContactHeartbeatAudio) ContactHeartbeatAudio->SetVolumeMultiplier(FMath::FInterpTo(ContactHeartbeatAudio->VolumeMultiplier, 0.f, DeltaSeconds, 8.f));
        if (AmbientVentAudio.IsValid())
        {
            AmbientVentAudio->SetVolumeMultiplier(FMath::FInterpTo(AmbientVentAudio->VolumeMultiplier, (bIntroFilmPlaying ? 0.04f : 0.35f) * SfxGain, DeltaSeconds, 5.f));
        }
        return;
    }

    // D3 Contact Mic target-focus ducking: further hush non-target ambience when homing in on a strong signal!
    const bool bStrongFocus = bContact && AcousticReading.Strength > 0.35f;
    if (RadioAudio && (!Story || !Story->IsEndingActive()))
    {
        const float TargetRadioVol = (bStrongFocus ? 0.008f : (bContact ? 0.015f : 0.14f)) * SfxGain;
        RadioAudio->SetVolumeMultiplier(FMath::FInterpTo(RadioAudio->VolumeMultiplier, TargetRadioVol, DeltaSeconds, 6.f));
    }
    if (ContactHeartbeatAudio)
    {
        const float TargetHbVol = ((bContact && !bIsMedicalLowerLevel) ? FMath::Clamp(BestRawSig * 0.92f, 0.08f, 0.92f) : 0.f) * SfxGain;
        ContactHeartbeatAudio->SetVolumeMultiplier(FMath::FInterpTo(ContactHeartbeatAudio->VolumeMultiplier, TargetHbVol, DeltaSeconds, 6.f));
    }
    if (AmbientVentAudio.IsValid() && (!Story || !Story->IsEndingActive()))
    {
        float TargetAmbVol = bStrongFocus ? 0.14f : (bContact ? 0.25f : 1.0f);
        float TargetPitch = 1.0f;
        if (Story)
        {
            if (Story->IsInsideVentTunnel())
            {
                TargetAmbVol *= 1.32f;
                TargetPitch = 1.15f;
            }
            else if (bIsAct1Level)
            {
                // D4 Flag-derived acoustic ambience shift in Act 1 Commons after choosing A-route vs B-route
                const FName R = Story->GetRoute();
                TargetPitch = (R == TEXT("medical")) ? 0.96f : ((R == TEXT("relay")) ? 1.06f : 1.0f);
                if (Story->GetCurrentRoom() == TEXT("quarters")) TargetAmbVol *= 0.52f;
            }
            else
            {
                const FName Room = Story->GetCurrentRoom();
                if (Room == TEXT("garden"))
                {
                    TargetAmbVol *= 0.50f;
                    TargetPitch = 0.98f;
                }
                else if (Room == TEXT("antenna") || Room == TEXT("cradle"))
                {
                    TargetAmbVol *= 0.62f;
                    TargetPitch = 0.88f;
                }
                else if (Room == TEXT("pumps") || Room == TEXT("lift"))
                {
                    TargetAmbVol *= 1.08f;
                    TargetPitch = 0.94f;
                }
            }
        }
        const bool bVoiceActiveNow = (VoiceAudio && VoiceAudio->IsPlaying()) || HeroSpeechTimer > 0.f || bPlayingSpeechFace;
        if (bVoiceActiveNow && !bContact) TargetAmbVol *= 0.68f;
        AmbientVentAudio->SetVolumeMultiplier(FMath::FInterpTo(AmbientVentAudio->VolumeMultiplier, TargetAmbVol * SfxGain, DeltaSeconds, 4.5f));
        AmbientVentAudio->SetPitchMultiplier(FMath::FInterpTo(AmbientVentAudio->PitchMultiplier, TargetPitch, DeltaSeconds, 2.8f));
    }
    if (BuoyLoopAudio && bIsAct1Level)
    {
        const bool bMuted = Story && (Story->GetDuplexState().bMuted || Story->HasFlag(TEXT("duplex")));
        BuoyLoopAudio->SetVolumeMultiplier(FMath::FInterpTo(BuoyLoopAudio->VolumeMultiplier, (bMuted ? 0.f : 0.32f) * SfxGain, DeltaSeconds, 8.f));
    }
    if (HydHissAudio && bIsMedicalLowerLevel)
    {
        const bool bLeaking = Story && (!Story->AreAllPumpLeaksFixed() || (Story->GetPressureState().bBypassLeakOpen && !Story->HasFlag(TEXT("pressure")))) && !Story->IsEndingActive();
        HydHissAudio->SetVolumeMultiplier(FMath::FInterpTo(HydHissAudio->VolumeMultiplier, (bLeaking ? 0.34f : 0.f) * SfxGain, DeltaSeconds, 8.f));
        const float MaxP = Story ? FMath::Max(Story->GetPressureState().MainMPa, Story->GetPressureState().SubMPa) : 8.0f;
        const float TargetHissPitch = FMath::Clamp(0.84f + MaxP * 0.048f, 0.80f, 1.32f);
        HydHissAudio->SetPitchMultiplier(FMath::FInterpTo(HydHissAudio->PitchMultiplier, TargetHissPitch, DeltaSeconds, 5.f));
    }
    if (PipeLeftAudio && bIsMedicalLowerLevel)
    {
        PipeLeftAudio->SetVolumeMultiplier(FMath::FInterpTo(PipeLeftAudio->VolumeMultiplier, (bContact ? FMath::Clamp(LeftPipeSig * 1.15f, 0.f, 0.95f) : 0.f) * SfxGain, DeltaSeconds, 7.f));
    }
    if (PipeRightAudio && bIsMedicalLowerLevel)
    {
        PipeRightAudio->SetVolumeMultiplier(FMath::FInterpTo(PipeRightAudio->VolumeMultiplier, (bContact ? FMath::Clamp(RightPipeSig * 1.15f, 0.f, 0.95f) : 0.f) * SfxGain, DeltaSeconds, 7.f));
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

    // Automatic respectful ducking under Contact Mic [Q], character speech & post-decision emotional breath (D3)
    if (EmotionalBreathTimer > 0.f)
    {
        EmotionalBreathTimer = FMath::Max(0.f, EmotionalBreathTimer - DeltaSeconds);
    }
    float TargetVol = BaseVol;
    if (Story && Story->GetEarpieceMode() == EAftertoneEarpieceMode::ContactMic)
    {
        TargetVol *= (AcousticReading.Strength > 0.35f) ? 0.14f : 0.22f;
    }
    const bool bVoiceSpeaking = (VoiceAudio && VoiceAudio->IsPlaying()) || HeroSpeechTimer > 0.f || bPlayingSpeechFace;
    if (bVoiceSpeaking)
    {
        TargetVol *= 0.34f;
    }
    if (EmotionalBreathTimer > 0.f)
    {
        TargetVol *= 0.14f;
    }

    const float BgmGain = GetEffectiveBgmGain();
    // Smooth crossfade when switching BGM theme
    if (!DesiredPath.IsEmpty() && DesiredPath != ActiveBgmPath)
    {
        if (bBgmPlaybackActive && CurrentBgmVol > 0.015f)
        {
            CurrentBgmVol = FMath::FInterpTo(CurrentBgmVol, 0.f, DeltaSeconds, 3.6f);
            BgmAudio->SetVolumeMultiplier(CurrentBgmVol * BgmGain);
            return;
        }
        if (BaseVol > 0.f)
        {
            if (USoundBase* NewBgm = GetCachedSound(DesiredPath))
            {
                BgmAudio->Stop();
                BgmAudio->SetSound(NewBgm);
                BgmAudio->SetVolumeMultiplier(0.001f * BgmGain);
                BgmAudio->Play();
                ActiveBgmPath = DesiredPath;
                CurrentBgmVol = 0.001f;
                bBgmPlaybackActive = true;
                bBgmDeviceObservedPlaying = BgmAudio->IsPlaying();
                if (Story && Story->IsWalkthroughActive())
                {
                    LastLoggedWalkthroughBgm = DesiredPath;
                    Story->LogWalkthroughAudio(DesiredPath, BaseVol);
                }
            }
        }
        return;
    }

    if (TargetVol > 0.005f && BgmAudio->GetSound())
    {
        const bool bDevPlaying = BgmAudio->IsPlaying();
        if (bDevPlaying)
        {
            bBgmDeviceObservedPlaying = true;
        }
        const bool bNeedLogicalStart = !bBgmPlaybackActive;
        const bool bNeedNaturalRestart = bBgmPlaybackActive && bBgmDeviceObservedPlaying && !bDevPlaying;
        if (bNeedLogicalStart || bNeedNaturalRestart)
        {
            CurrentBgmVol = FMath::Max(CurrentBgmVol, 0.001f);
            BgmAudio->SetVolumeMultiplier(CurrentBgmVol * BgmGain);
            BgmAudio->Play();
            bBgmPlaybackActive = true;
            bBgmDeviceObservedPlaying = BgmAudio->IsPlaying();
            if (Story && Story->IsWalkthroughActive() && !ActiveBgmPath.IsEmpty())
            {
                LastLoggedWalkthroughBgm = ActiveBgmPath;
                Story->LogWalkthroughAudio(ActiveBgmPath, BaseVol);
            }
        }
    }
    // Staggered attack (6.2) vs cinematic release (1.45) for smooth voice/music ducking!
    const float BgmInterpRate = (TargetVol < CurrentBgmVol) ? 6.2f : 1.45f;
    CurrentBgmVol = FMath::FInterpTo(CurrentBgmVol, TargetVol, DeltaSeconds, BgmInterpRate);
    BgmAudio->SetVolumeMultiplier(CurrentBgmVol * BgmGain);
    if (CurrentBgmVol < 0.004f && TargetVol <= 0.f && (bBgmPlaybackActive || BgmAudio->IsPlaying()))
    {
        if (BgmAudio->IsPlaying())
        {
            BgmAudio->Stop();
        }
        bBgmPlaybackActive = false;
        bBgmDeviceObservedPlaying = false;
        LastLoggedWalkthroughBgm.Empty();
    }
}

void AAftertoneClinicCharacter::RefreshAllInteractables(bool bPlayUnlockSfx, bool bSnapInstant)
{
    for (const TWeakObjectPtr<AAftertoneInteractableActor>& WeakIA : LevelInteractables)
    {
        if (AAftertoneInteractableActor* IA = WeakIA.Get())
        {
            IA->RefreshVisualState(Story, bPlayUnlockSfx, bSnapInstant);
        }
    }
}

void AAftertoneClinicCharacter::UpdateCursorMode()
{
    APlayerController* PC = Cast<APlayerController>(GetController());
    if (!PC) return;

    // Never lock or hide the user's macOS cursor during automated walkthrough recording!
    if (Story && Story->IsWalkthroughActive())
    {
        if (AppliedCursorMode == 2 && PC->bShowMouseCursor) return;
        AppliedCursorMode = 2;
        PC->bShowMouseCursor = true;
        FInputModeUIOnly Mode;
        Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
        PC->SetInputMode(Mode);
        return;
    }

    const bool bNeedPointer = IsSystemOverlayActive()
        || bJournalOpen
        || (Story && Story->IsPointerConsoleOpen())
        || (Story && Story->IsEndingActive())
        || (Story && Story->HasActiveDialogue() && Story->GetActiveDialogue().Choices.Num() > 0);
    if (bNeedPointer && !IsInspectingProp())
    {
        // Avoid redundant SetInputMode(GameAndUI) on OnStateChanged broadcasts so Slate mouse capture never drops mid-hold!
        if (AppliedCursorMode == 1 && PC->bShowMouseCursor) return;
        AppliedCursorMode = 1;
        PC->bShowMouseCursor = true;
        FInputModeGameAndUI Mode;
        Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
        Mode.SetHideCursorDuringCapture(false);
        PC->SetInputMode(Mode);
    }
    else
    {
        if (AppliedCursorMode == 0 && !PC->bShowMouseCursor) return;
        AppliedCursorMode = 0;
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
        || (Story && Story->IsPointerConsoleOpen())
        || (Story && Story->IsEndingActive())
        || (Story && Story->HasActiveDialogue() && Story->GetActiveDialogue().Choices.Num() > 0);
    if (bNeedPointer && !IsInspectingProp()) return;

    AppliedCursorMode = 0;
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
            AddCameraShake(0.22f);
            TriggerDistributorWingBlackout(Story->GetRoute());
        }
        if (bLastDuplexWasFalse && Story->HasFlag(TEXT("duplex")))
        {
            bLastDuplexWasFalse = false;
            PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_duplex_lock"), 0.85f);
        }
        // Phase 1A/1B: Auto-arm 3D 48V Breaker Throw & trigger soft camera framing for 3D / bottom consoles (disabled in walkthrough!)
        if (!Story->IsWalkthroughActive() && !bV23PreviewMode)
        {
            const bool bCurBreakerArmed = Story->IsCircuitBreakerArmed();
            if (bCurBreakerArmed && !bLastCircuitArmed)
            {
                BeginArmedPhysicalHold(EAftertoneHoldKind::LiftBreaker, TEXT("bus"), NAME_None, FVector(-490.f, -35.f, 125.f));
            }
            bLastCircuitArmed = bCurBreakerArmed;

            const bool bCurKnock = Story->IsDirect3DKnockActive();
            if (bCurKnock && !bLastDirectKnock)
            {
                BeginSoftCameraAim(FVector(65.f, 0.f, 132.f), 0.45f);
            }
            bLastDirectKnock = bCurKnock;

            const bool bCurMorse = Story->IsDirect3DMorseActive();
            if (bCurMorse && !bLastDirectMorse)
            {
                if (bIsRelayUpperLevel) BeginSoftCameraAim(FVector(2240.f, -720.f, 195.f), 0.45f);
                else if (bIsMedicalLowerLevel) BeginSoftCameraAim(FVector(1420.f, -380.f, 150.f), 0.45f);
            }
            bLastDirectMorse = bCurMorse;

            const bool bCurTape = Story->IsTapeEditOpen();
            if (bCurTape && !bLastTapeOpen)
            {
                BeginSoftCameraAim(FVector(120.f, -245.f, 125.f), 0.40f);
            }
            bLastTapeOpen = bCurTape;

            const bool bCurSigOrOrb = Story->IsSignalOpen() || Story->IsOrbitDockOpen();
            if (bCurSigOrOrb && !bLastSignalOrOrbitOpen)
            {
                BeginSoftCameraAim(FVector(1950.f, -220.f, 185.f), 0.42f);
            }
            bLastSignalOrOrbitOpen = bCurSigOrOrb;

            const bool bCurVp = Story->IsVoiceprintOpen();
            if (bCurVp && !bLastVoiceprintOpen)
            {
                BeginSoftCameraAim(FVector(235.f, 835.f, 96.f), 0.36f);
            }
            bLastVoiceprintOpen = bCurVp;

            const bool bCurPr = Story->IsPressureOpen();
            if (bCurPr && !bLastPressureOpen)
            {
                BeginSoftCameraAim(FVector(-600.f, 286.f, 148.f), 0.36f);
            }
            bLastPressureOpen = bCurPr;

            const bool bCurCir = Story->IsCircuitOpen();
            if (bCurCir && !bLastCircuitOpen)
            {
                BeginSoftCameraAim(FVector(-620.f, 266.f, 134.f), 0.36f);
            }
            bLastCircuitOpen = bCurCir;
        }
    }
    if (Story)
    {
        const int32 CurChoices = Story->HasActiveDialogue() ? Story->GetActiveDialogue().Choices.Num() : 0;
        if (CurChoices != LastDialogueChoiceCount)
        {
            SelectedDialogueChoiceIdx = 0;
            LastDialogueChoiceCount = CurChoices;
        }
        else if (CurChoices > 0)
        {
            SelectedDialogueChoiceIdx = FMath::Clamp(SelectedDialogueChoiceIdx, 0, CurChoices - 1);
        }
    }
    RefreshM3CastVisibility();
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
    RefreshAllInteractables(!bV23PreviewMode, bV23PreviewMode);
    UpdateCursorMode();
}

void AAftertoneClinicCharacter::OnStoryToast(const FString& Msg)
{
    if (HudWidget.IsValid()) HudWidget->PushToast(Msg);
}

USoundBase* AAftertoneClinicCharacter::GetCachedSound(const FString& AssetPath, bool bAllowCache)
{
    if (AssetPath.IsEmpty()) return nullptr;
    if (MissingSoundPaths.Contains(AssetPath)) return nullptr;

    const bool bCacheable = bAllowCache
        && !AssetPath.Contains(TEXT("/Voices/"), ESearchCase::IgnoreCase)
        && !AssetPath.Contains(TEXT("/Audio/Cinema/"), ESearchCase::IgnoreCase);

    if (bCacheable)
    {
        if (TObjectPtr<USoundBase>* Found = SoundCache.Find(AssetPath))
        {
            if (*Found) return Found->Get();
        }
    }

    USoundBase* Loaded = LoadObject<USoundBase>(nullptr, *AssetPath);
    if (!Loaded)
    {
        MissingSoundPaths.Add(AssetPath);
        return nullptr;
    }
    if (bCacheable)
    {
        SoundCache.Add(AssetPath, Loaded);
    }
    return Loaded;
}

void AAftertoneClinicCharacter::PrewarmCommonAudioCache()
{
    static const TCHAR* StepPrefixes[4] = {
        TEXT("/Game/V23/Audio/sfx_step_grate_0"),
        TEXT("/Game/V23/Audio/sfx_step_vent_0"),
        TEXT("/Game/V23/Audio/sfx_step_wood_0"),
        TEXT("/Game/V23/Audio/sfx_step_wet_0")
    };
    for (const TCHAR* Prefix : StepPrefixes)
    {
        for (int32 i = 1; i <= 4; ++i)
        {
            GetCachedSound(FString::Printf(TEXT("%s%d"), Prefix, i));
        }
    }

    static const TCHAR* CommonSfx[] = {
        TEXT("/Game/Audio/SFX/sfx_paper_flip"),
        TEXT("/Game/Audio/SFX/sfx_earpiece_mode"),
        TEXT("/Game/Audio/SFX/sfx_rec_click"),
        TEXT("/Game/Audio/SFX/sfx_fuse_weld"),
        TEXT("/Game/Audio/SFX/sfx_duplex_lock"),
        TEXT("/Game/Audio/SFX/sfx_knock_short"),
        TEXT("/Game/Audio/SFX/sfx_knock_long"),
        TEXT("/Game/V23/Audio/sfx_flashlight_on"),
        TEXT("/Game/V23/Audio/sfx_flashlight_off"),
        TEXT("/Game/V23/Audio/sfx_hand_rustle"),
        TEXT("/Game/V23/Audio/sfx_airlock_open"),
        TEXT("/Game/V23/Audio/sfx_airlock_seal")
    };
    for (const TCHAR* Path : CommonSfx)
    {
        GetCachedSound(Path);
    }
}

void AAftertoneClinicCharacter::PlayOneShotSfx(const TCHAR* AssetPath, float Volume)
{
    if (!AssetPath || !AssetPath[0]) return;
    if (Story && Story->IsWalkthroughActive())
    {
        Story->LogWalkthroughAudio(AssetPath, Volume);
    }
    const bool bIsVoice = (FCString::Stristr(AssetPath, TEXT("/Voices/")) != nullptr);
    if (USoundBase* Sfx = GetCachedSound(AssetPath, !bIsVoice))
    {
        // Route any /Voices/ cue through the single monophonic VoiceAudio channel so voices NEVER overlap!
        if (bIsVoice && VoiceAudio)
        {
            bCinemaVoiceActive = false;
            VoiceAudio->SetPaused(false);
            if (VoiceAudio->IsPlaying()) VoiceAudio->Stop();
            VoiceAudio->SetSound(Sfx);
            CurrentVoiceBaseVol = Volume;
            VoiceAudio->SetVolumeMultiplier(CurrentVoiceBaseVol * GetEffectiveVoiceGain());
            VoiceAudio->Play();
            return;
        }
        SpawnTrackedSound2D(Sfx, Volume, 1.0f, false);
    }
}

void AAftertoneClinicCharacter::UpdateCinematicCamera(float DeltaSeconds, float Speed2D, bool bFreeWalk, bool bInVent, bool bConsoleOpen, bool bWindowConsole)
{
    if (!Eyes) return;

    const float BaseWorldFov = bLockFovForABCapture ? 67.f : UserPrefs.WorldFovDeg;
    const float TargetFov = IsInspectingProp() ? 50.f
        : (bZoomInspect ? 31.f : ((bConsoleOpen && !bWindowConsole) ? 55.f : BaseWorldFov));
    Eyes->SetFieldOfView(FMath::FInterpTo(Eyes->FieldOfView, TargetFov, DeltaSeconds, 7.5f));

    // Aspect-safe 2.39:1 cinematic letterbox during staged Cen Yao awakening & brief post-decision emotional climax beats!
    const bool bInLivePlay = !IsSystemOverlayActive() && !bJournalOpen && !bConsoleOpen
        && !(Story && (Story->IsEndingActive() || Story->IsWalkthroughActive()));
    const bool bStagedAwakening = bIsClinicLevel && bWakeTriggered && !bInSeatedIdle && bInLivePlay;
    const bool bEmotionalBeat = (EmotionalBreathTimer > 0.35f) && bInLivePlay && !IsInspectingProp();
    const float TargetLetterbox = (bStagedAwakening || bEmotionalBeat) ? 1.f : 0.f;
    CinemaLetterboxAlpha = FMath::FInterpTo(CinemaLetterboxAlpha, TargetLetterbox, DeltaSeconds, (bStagedAwakening || bEmotionalBeat) ? 2.4f : 3.2f);

    // Restrained, selective post-process overrides (NEVER touch AutoExposure/Lumen/Bloom/CA/Grain; release cleanly when idle!)
    const float TargetInspectDof = IsInspectingProp() ? 1.0f : 0.0f;
    InspectDofAlpha = FMath::FInterpTo(InspectDofAlpha, TargetInspectDof, DeltaSeconds, 8.0f);

    const float TargetZoomDof = (bZoomInspect && !IsInspectingProp() && bFreeWalk && !bLockFovForABCapture) ? 1.0f : 0.0f;
    ZoomDofAlpha = FMath::FInterpTo(ZoomDofAlpha, TargetZoomDof, DeltaSeconds, 8.0f);
    if (bZoomInspect && !IsInspectingProp() && bFreeWalk && GetWorld())
    {
        const FVector Start = Eyes->GetComponentLocation();
        const FVector End = Start + Eyes->GetForwardVector() * 4000.f;
        FCollisionQueryParams Params(SCENE_QUERY_STAT(AftertoneZoomDof), false, this);
        FHitResult Hit;
        const float RawDist = GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params)
            ? FMath::Clamp(Hit.Distance, 60.f, 3800.f)
            : 1200.f;
        ZoomFocusDistCm = FMath::FInterpTo(ZoomFocusDistCm, RawDist, DeltaSeconds, 9.0f);
    }

    const bool bContactMode = (Story && Story->GetEarpieceMode() == EAftertoneEarpieceMode::ContactMic && bFreeWalk);
    ContactFocusAlpha = FMath::FInterpTo(ContactFocusAlpha, bContactMode ? 1.0f : 0.0f, DeltaSeconds, 5.5f);
    ConsoleFocusAlpha = FMath::FInterpTo(ConsoleFocusAlpha, (bConsoleOpen && !bWindowConsole) ? 1.0f : 0.0f, DeltaSeconds, 6.5f);

    const float VisualWeight = FMath::Max(FMath::Max3(InspectDofAlpha, ZoomDofAlpha, ContactFocusAlpha), ConsoleFocusAlpha);
    const bool bMistActive = (SteamMistAlpha > 0.005f && SteamMistBlendableIdx != INDEX_NONE);
    FPostProcessSettings& PP = Eyes->PostProcessSettings;
    if (PP.WeightedBlendables.Array.IsValidIndex(SteamMistBlendableIdx))
    {
        PP.WeightedBlendables.Array[SteamMistBlendableIdx].Weight = bMistActive ? 1.0f : 0.0f;
    }

    const float CombinedWeight = FMath::Max(VisualWeight, bMistActive ? 1.0f : 0.f);
    if (CombinedWeight <= 0.005f)
    {
        Eyes->PostProcessBlendWeight = 0.f;
        PP.bOverride_DepthOfFieldFocalDistance = false;
        PP.bOverride_DepthOfFieldFstop = false;
        PP.bOverride_DepthOfFieldSensorWidth = false;
        PP.bOverride_VignetteIntensity = false;
        PP.bOverride_ColorSaturation = false;
        return;
    }

    Eyes->PostProcessBlendWeight = FMath::Clamp(CombinedWeight, 0.f, 1.f);
    const bool bNeedDof = (InspectDofAlpha > 0.01f || ZoomDofAlpha > 0.01f || ConsoleFocusAlpha > 0.01f);
    PP.bOverride_DepthOfFieldFocalDistance = bNeedDof;
    PP.bOverride_DepthOfFieldFstop = bNeedDof;
    PP.bOverride_DepthOfFieldSensorWidth = bNeedDof;
    if (bNeedDof)
    {
        if (InspectDofAlpha >= ZoomDofAlpha && InspectDofAlpha >= ConsoleFocusAlpha)
        {
            const float PropFocusCm = InspectPivot ? FMath::Max(16.f, InspectPivot->GetRelativeLocation().X) : 32.f;
            PP.DepthOfFieldFocalDistance = PropFocusCm;
            PP.DepthOfFieldFstop = FMath::Lerp(16.f, 3.2f, InspectDofAlpha);
        }
        else if (ZoomDofAlpha >= ConsoleFocusAlpha)
        {
            PP.DepthOfFieldFocalDistance = ZoomFocusDistCm;
            PP.DepthOfFieldFstop = FMath::Lerp(16.f, 4.8f, ZoomDofAlpha);
        }
        else
        {
            // Diegetic optical lens focus onto physical 3D machine surface behind translucent visor!
            PP.DepthOfFieldFocalDistance = 115.f;
            PP.DepthOfFieldFstop = FMath::Lerp(16.f, 4.2f, ConsoleFocusAlpha);
        }
        PP.DepthOfFieldSensorWidth = 36.f;
    }

    PP.bOverride_VignetteIntensity = (VisualWeight > 0.005f);
    if (VisualWeight > 0.005f)
    {
        PP.VignetteIntensity = 0.30f + 0.18f * InspectDofAlpha + 0.10f * ZoomDofAlpha + 0.08f * ContactFocusAlpha + 0.14f * ConsoleFocusAlpha;
    }

    const bool bNeedSat = (ContactFocusAlpha > 0.01f);
    PP.bOverride_ColorSaturation = bNeedSat;
    if (bNeedSat)
    {
        const float Sat = FMath::Lerp(1.0f, 0.86f, ContactFocusAlpha);
        PP.ColorSaturation = FVector4(Sat, Sat, Sat, 1.0f);
    }
}

void AAftertoneClinicCharacter::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    // v4.0 C4: Gamepad + Steam Deck 3C, Virtual Cursor & Trigger Poll
    UpdateGamepadSystems(DeltaSeconds);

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
                    const bool bModal = bJournalOpen || (Story && (Story->IsPointerConsoleOpen() || Story->IsEndingActive()));
                    if (!bModal)
                    {
                        const float Sens = FMath::Clamp(UserPrefs.MouseSensitivity, 0.30f, 2.50f);
                        const float InvertSign = UserPrefs.bInvertY ? -1.f : 1.f;
                        AddControllerYawInput(KeyYaw * 38.f * Sens * DeltaSeconds);
                        AddControllerPitchInput(KeyPitch * 26.f * Sens * InvertSign * DeltaSeconds);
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

    const bool bConsoleOpen = Story && Story->IsPointerConsoleOpen();
    const bool bWindowConsole = Story && (Story->IsOrbitDockOpen() || Story->IsMorseLampOpen() || Story->IsLampOpen()
        || Story->IsSignalOpen() || Story->IsTapeEditOpen() || Story->IsPipeOpen() || Story->IsDeductionOpen() || Story->IsDirect3DKnockActive());
    const bool bWtActive = (Story && Story->IsWalkthroughActive());
    const bool bFreeWalk = !IsSystemOverlayActive() && !IsInspectingProp() && !bJournalOpen && !WtEndingArrivalMode
        && !bConsoleOpen && !HoldHud.bHolding && !(Story && (Story->IsEndingActive() || Story->IsBlockingDialogueActive() || Story->IsDirect3DInteractiveConsoleOpen()));

    // Phase 1A/1B/1C: Tick unified 3D physical hold machine, soft camera framing & spatial echo timers
    if (!bWtActive && !bV23PreviewMode)
    {
        if (AcousticPingTimer > 0.f) AcousticPingTimer = FMath::Max(0.f, AcousticPingTimer - DeltaSeconds);
        if (EchoMemoryTimer > 0.f) EchoMemoryTimer = FMath::Max(0.f, EchoMemoryTimer - DeltaSeconds);
        if (bSoftCameraAimActive)
        {
            SoftCameraAimTimer = FMath::Max(0.f, SoftCameraAimTimer - DeltaSeconds);
            if (AController* Ctrl = GetController())
            {
                const FRotator Cur = Ctrl->GetControlRotation();
                const FRotator Next = FMath::RInterpTo(Cur, SoftCameraGoalRot, DeltaSeconds, 7.5f);
                Ctrl->SetControlRotation(FRotator(FMath::Clamp(Next.Pitch, -55.f, 55.f), Next.Yaw, 0.f));
                if (SoftCameraAimTimer <= 0.f || Cur.Equals(SoftCameraGoalRot, 0.6f))
                {
                    bSoftCameraAimActive = false;
                }
            }
            else
            {
                bSoftCameraAimActive = false;
            }
        }
        UpdatePhysicalHoldSystem(DeltaSeconds);
    }

    BreathPhase += DeltaSeconds;
    const float Speed2D = bWtActive ? WtMoveSpeed2D : GetVelocity().Size2D();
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
        UpdateTactileFootstepsAndShake(DeltaSeconds, Speed2D, bFreeWalk, bInVent);
        const float TNow = GetWorld()->GetTimeSeconds();
        const float ShakeSq = CameraTrauma * CameraTrauma;
        const float ShakePitch = ShakeSq * 1.45f * FMath::Sin(TNow * 37.f);
        const float ShakeYaw = ShakeSq * 1.10f * FMath::Cos(TNow * 29.f);
        const float ShakeRoll = ShakeSq * 1.95f * FMath::Sin(TNow * 43.f + 0.8f);
        const float ShakeZ = ShakeSq * 0.85f * FMath::Cos(TNow * 51.f);

        const float TargetLeanX = (bConsoleOpen && !bWindowConsole && !bWtActive && !bV23PreviewMode) ? 9.5f : 0.f;
        ConsoleLeanOffsetX = FMath::FInterpTo(ConsoleLeanOffsetX, TargetLeanX, DeltaSeconds, 6.5f);
        Eyes->SetRelativeLocation(FVector(ConsoleLeanOffsetX, BobY, CurrentEyeHeight + BreathZ + BobZ + ShakeZ));
        if (bV23PreviewMode)
        {
            if (AController* Ctrl = GetController()) Ctrl->SetControlRotation(V23PreviewRot);
        }
        // D1 Subtle walk start/stop & crouch settle weight (restrained, disabled in preview/walkthrough)
        if (!bV23PreviewMode && !bWtActive)
        {
            const float Accel = (Speed2D - PrevSpeed2D) / FMath::Max(0.005f, DeltaSeconds);
            PrevSpeed2D = Speed2D;
            const float TargetAccelPitch = bFreeWalk ? FMath::Clamp(-Accel * 0.00045f, -0.26f, 0.26f) : 0.f;
            MoveAccelPitchDeg = FMath::FInterpTo(MoveAccelPitchDeg, TargetAccelPitch, DeltaSeconds, 8.5f);
            if (bIsCrouched != bWasCrouchedPrev)
            {
                CrouchSettlePitchDeg = bIsCrouched ? -0.55f : 0.35f;
                bWasCrouchedPrev = bIsCrouched;
            }
            CrouchSettlePitchDeg = FMath::FInterpTo(CrouchSettlePitchDeg, 0.f, DeltaSeconds, 7.5f);
        }
        else
        {
            PrevSpeed2D = Speed2D;
            MoveAccelPitchDeg = 0.f;
            CrouchSettlePitchDeg = 0.f;
        }
        FRotator CamRot = bV23PreviewMode ? V23PreviewRot : GetControlRotation();
        CamRot.Pitch += ShakePitch + MoveAccelPitchDeg + CrouchSettlePitchDeg;
        CamRot.Yaw += ShakeYaw;
        CamRot.Roll += StrafeRollDeg + ShakeRoll;
        Eyes->SetWorldRotation(CamRot);

        UpdateFirstPersonArms(DeltaSeconds, Speed2D, bFreeWalk);
        UpdateAirlockTransition(DeltaSeconds);
        if (bTravelCommitted)
        {
            if (Story && Story->IsWalkthroughActive())
            {
                TickWalkthrough(DeltaSeconds);
            }
            else
            {
                InteractiveTravelWatchdogSec += DeltaSeconds;
                if (InteractiveTravelWatchdogSec > 10.f)
                {
                    bTravelCommitted = false;
                    bAirlockTransitionOut = false;
                    AirlockFadeAlpha = 0.f;
                    InteractiveTravelWatchdogSec = 0.f;
                    if (Story)
                    {
                        Story->ClearStagedCrossMapLoad();
                        Story->ConsumePendingOriginRollbackRoom();
                        Story->ConsumePendingSpawnTag();
                    }
                    if (bIsClinicLevel && ActiveCenYaoPlayer)
                    {
                        if (bWakeTriggered && !bInSeatedIdle)
                        {
                            ActiveCenYaoPlayer->Play();
                            GetWorldTimerManager().SetTimer(ClinicWakeFallbackTimer, this, &AAftertoneClinicCharacter::EnterCenYaoSeatedIdle, 22.5f, false);
                        }
                        else if (!bWakeTriggered && Story && !Story->HasFlag(TEXT("awakened")) && !Story->IsWalkthroughActive())
                        {
                            GetWorldTimerManager().SetTimer(ClinicAutoWakeTimer, this, &AAftertoneClinicCharacter::StartCenYaoAwakening, 1.2f, false);
                        }
                    }
                    if (HudWidget.IsValid())
                    {
                        HudWidget->RebuildDynamicSections();
                        HudWidget->PushToast(TEXT("切图响应超时，已恢复当前舱室控制"));
                    }
                    UpdateCursorMode();
                }
            }
            return;
        }
        if (bAirlockTransitionOut)
        {
            // During airlock fade-out, pause old-world gameplay/story/sequence simulation so nothing writes back into pending travel!
            return;
        }

        UpdateCinematicCamera(DeltaSeconds, Speed2D, bFreeWalk, bInVent, bConsoleOpen, bWindowConsole);
    }

    if (bIsClinicLevel && bWakeTriggered && ActiveCenYaoPlayer)
    {
        const double CurSec = ActiveCenYaoPlayer->GetCurrentTime().AsSeconds();
        if (!bInSeatedIdle && Story && Story->IsWalkthroughActive())
        {
            // Lockstep 0.000s frame-exact wake audio logging directly from ActiveCenYaoPlayer clock!
            const int32 CurSeqFr = FMath::FloorToInt(CurSec * 24.0 + 0.01);
            auto CheckWakeLog = [&](int32 TriggerFr, uint8 Bit, const TCHAR* Asset)
            {
                if ((WtWakeAudioLoggedMask & Bit) == 0 && CurSeqFr >= TriggerFr)
                {
                    WtWakeAudioLoggedMask |= Bit;
                    Story->LogWalkthroughAudio(Asset, 0.95f);
                }
            };
            CheckWakeLog(0,   1 << 0, TEXT("/Game/Audio/wake_call"));
            CheckWakeLog(73,  1 << 1, TEXT("/Game/Audio/wake_grip"));
            CheckWakeLog(258, 1 << 2, TEXT("/Game/Audio/wake_rise"));
            CheckWakeLog(326, 1 << 3, TEXT("/Game/Audio/wake_breath"));
            CheckWakeLog(402, 1 << 4, TEXT("/Game/Audio/awake"));
        }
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
    if (IsAnyCinemaFilmPlaying())
    {
        SyncCinemaPauseState(bCinemaPausedRequested || ShouldPauseCinemaPlayback());
        if (bCinemaTracksStarted && !bCinemaPaused && EndingMediaPlayer && EndingMediaPlayer->IsPlaying())
        {
            const float MediaSec = static_cast<float>(EndingMediaPlayer->GetTime().GetTotalSeconds());
            if (MediaSec > 0.01f)
            {
                CinemaMonotonicSec = (FMath::Abs(MediaSec - CinemaMonotonicSec) < 1.5f)
                    ? MediaSec
                    : FMath::Max(CinemaMonotonicSec, MediaSec);
            }
            else
            {
                CinemaMonotonicSec += FMath::Clamp(DeltaSeconds, 0.f, 0.1f);
            }
        }
    }
    if (DoorThresholdCooldown > 0.f)
    {
        DoorThresholdCooldown = FMath::Max(0.f, DoorThresholdCooldown - DeltaSeconds);
    }
    if (DoorThresholdCooldown <= 0.f && Story && !Story->IsWalkthroughActive()
        && CanUseWorldInteraction() && !(Story->HasActiveDialogue() && Story->GetActiveDialogue().Choices.Num() > 0))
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

    // Dynamic A2 Depressurization vs A1 Stabilized Well Recovery Atmosphere (derived strictly from persisted flags -> F9-reversible!)
    if (bIsMedicalLowerLevel && Story && Story->HasFlag(TEXT("nursery")))
    {
        const float T = GetWorld()->GetTimeSeconds();
        const float Pulse = 0.62f + 0.38f * FMath::Sin(T * 3.8f);
        if (!bNurseryAtmosphereApplied)
        {
            bNurseryAtmosphereApplied = true;
            bWellRecoveryAtmosphereApplied = false;
            if (PumpsOverheadLight.IsValid())
            {
                PumpsOverheadLight->SetUseTemperature(false);
                PumpsOverheadLight->SetLightColor(FLinearColor(1.0f, 0.22f, 0.12f, 1.0f));
            }
            if (MedicalFogComp.IsValid())
            {
                MedicalFogComp->SetFogDensity(0.0092f);
                MedicalFogComp->SetFogInscatteringColor(FLinearColor(0.24f, 0.08f, 0.06f, 1.0f));
            }
        }
        if (PumpsOverheadLight.IsValid())
        {
            PumpsOverheadLight->SetIntensity(1750.f * Pulse);
        }
    }
    else if (bIsMedicalLowerLevel && Story && Story->HasFlag(TEXT("well")) && Story->HasFlag(TEXT("rescuedLiang")))
    {
        if (!bWellRecoveryAtmosphereApplied && PumpsOverheadLight.IsValid())
        {
            bWellRecoveryAtmosphereApplied = true;
            PumpsOverheadLight->SetUseTemperature(false);
            PumpsOverheadLight->SetLightColor(FLinearColor(0.76f, 0.96f, 1.0f, 1.0f));
            if (bSavedPumpsLightInit && PumpsLightInitIntensity > 1.f)
            {
                PumpsOverheadLight->SetIntensity(PumpsLightInitIntensity * 1.08f);
            }
        }
    }

    // Tick B2 CX-NAV orbital drift live at 60fps when open
    if (Story && Story->IsOrbitDockOpen())
    {
        Story->TickOrbitDock(DeltaSeconds);
    }

    // Viewport-stability polling after resolution/window-mode changes so async Win32/DX12 DWM resizes finish before persisting
    if (bPendingDisplaySync)
    {
        TickDisplaySyncWatch(DeltaSeconds);
    }

    UpdateFocusRaycast();
    UpdateDiegetic3DScreens(DeltaSeconds);
    UpdatePhase2PropInspectLight(DeltaSeconds);
    TickV31Systems(DeltaSeconds);
    TickV33WorldProps(DeltaSeconds);
    UpdateAcousticEarpiece(DeltaSeconds);
    UpdateAdaptiveBgm(DeltaSeconds);
    if (Story && Story->IsWalkthroughActive())
    {
        TickWalkthrough(DeltaSeconds);
    }
    if (bQAScenarioMode)
    {
        TickQAScenario(DeltaSeconds);
    }
    if (bV23PreviewMode && !V23PreviewShotPath.IsEmpty())
    {
        V23PreviewTimer += DeltaSeconds;
        if (!bV23PreviewShotTaken && V23PreviewTimer >= 2.6f)
        {
            bV23PreviewShotTaken = true;
            FScreenshotRequest::RequestScreenshot(V23PreviewShotPath, true, false);
        }
        else if (bV23PreviewShotTaken && V23PreviewTimer >= 3.4f)
        {
            FPlatformMisc::RequestExit(false);
        }
    }
}
