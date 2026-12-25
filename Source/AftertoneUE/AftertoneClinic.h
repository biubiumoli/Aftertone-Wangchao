#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "GameFramework/GameModeBase.h"
#include "AftertoneStoryTypes.h"
#include "AftertoneUserSettings.h"
#include "AftertoneClinic.generated.h"

class AAftertoneInteractableActor;
class ALevelSequenceActor;
class IInputProcessor;
class SAftertoneHUD;
class UAnimSequence;
class UAftertonePlatformSubsystem;
class UAftertoneStorySubsystem;
struct FAftertoneAchievementDef;
class UAudioComponent;
class UCameraComponent;
class ULevelSequencePlayer;
class UMaterialInterface;
class UMaterialParameterCollection;
class UMediaPlayer;
class UMediaSoundComponent;
class UMediaTexture;
class UNiagaraComponent;
class UExponentialHeightFogComponent;
class UPointLightComponent;
class URectLightComponent;
class USkeletalMeshComponent;
class USoundBase;
class USoundWave;
class USpotLightComponent;
class UStaticMeshComponent;
class UWidgetComponent;
class ULocalLightComponent;

UCLASS()
class AAftertoneGameMode : public AGameModeBase
{
    GENERATED_BODY()

public:
    AAftertoneGameMode();
};

UCLASS()
class AAftertoneClinicCharacter : public ACharacter
{
    GENERATED_BODY()

public:
    AAftertoneClinicCharacter();

    // HUD query API
    FString GetFocusedPrompt() const { return FocusedPrompt; }
    EAftertoneFocusCategory GetFocusedCategory() const { return FocusedCategory; }
    float GetAcousticMeterLevel() const { return AcousticMeterLevel; }
    FString GetContactSignalLabel() const { return ContactSignalLabel; }
    const FAftertoneAcousticReading& GetAcousticReading() const { return AcousticReading; }
    bool IsInspectingProp() const { return ActiveInspectProp != EAftertoneInspectProp::None; }
    bool IsJournalOpen() const { return bJournalOpen; }
    bool IsMinimalHud() const { return bMinimalHud; }
    bool IsPhotoCaptureMode() const { return bLockFovForABCapture; }
    float GetCinemaLetterboxAlpha() const { return CinemaLetterboxAlpha; }
    bool IsTitleScreenActive() const { return bTitleScreenActive; }
    bool IsIntroFilmPlaying() const { return bIntroFilmPlaying; }
    bool IsPauseMenuOpen() const { return bPauseMenuOpen; }
    bool IsSettingsMenuOpen() const { return bSettingsMenuOpen; }
    bool IsSystemOverlayActive() const { return bTitleScreenActive || bIntroFilmPlaying || bPauseMenuOpen || bSettingsMenuOpen; }
    bool IsTravelLocked() const { return bAirlockTransitionOut || bTravelCommitted || bAirlockTransitionIn; }
    bool CanSubmitDialogueInput() const;
    bool CanUseWorldInteraction() const;
    void SubmitChoiceFromUI(FName ChoiceId);
    void AddCameraShake(float Trauma);
    FString GetInspectTitle() const;
    FString GetInspectReadout() const;
    FString GetInspectHintBar() const;

    // Title Screen, Intro Film, Pause Menu & Ending Cinema Media API (used by SAftertoneHUD)
    UMediaTexture* GetEndingMediaTexture() const { return EndingMediaTexture; }
    bool IsAnyCinemaFilmPlaying() const;
    FString GetActiveCinemaFilmId() const { return ActiveCinemaFilmId; }
    float GetActiveCinemaPlaybackTimeSec() const;
    void SetCinemaDebugTimeOverride(float Sec) { CinemaDebugTimeOverrideSec = Sec; }
    void ClearCinemaDebugTimeOverride() { CinemaDebugTimeOverrideSec = -1.f; }
    float GetCinemaBgmEffectiveVolume() const;
    float GetCinemaSfxEffectiveVolume() const;
    float GetCinemaVoEffectiveVolume() const;
    int32 GetCinemaLoadedSplitTrackMask() const { return CinemaSplitTrackMask; }
    bool IsCinemaPaused() const { return bCinemaPaused; }
    void SetCinemaPaused(bool bPaused);
    bool AreCinemaSplitTracksBoundAndPlaying(const FString& ExpectedFilmId, FString& OutDetail) const;
    bool AreCinemaBackendsPaused(FString& OutDetail) const;
    bool AreAllCinemaAudioStopped(FString& OutDetail, bool bRequireVoiceIdle = false) const;
    void StartNewGameWithIntro();
    void StartNewGameSkipIntro();
    void ContinueSavedGameFromTitle();
    void SkipIntroFilm();
    void SkipEndingFilm();
    void ResumeFromPauseMenu();
    void QuickSaveFromUI() { HandleQuickSave(); }
    void QuickLoadFromUI() { HandleQuickLoad(); }
    void ReturnToTitleFromUI();
    void StartTimelineBranchFromUI(FName BranchId);
    void QuitGameFromUI();

    // 4-Tier Graphics Quality Preset API (0=Low, 1=Medium, 2=High, 3=Cinematic)
    int32 GetGraphicsQualityPreset() const;
    void SetGraphicsQualityPreset(int32 PresetIndex, bool bShowToast = true);

    // v3.2 Commercial Settings Menu & Persisted User Preferences API (decoupled from Save v5!)
    void OpenSettingsMenu(int32 TabIdx = 0);
    void CloseSettingsMenu();
    int32 GetSettingsActiveTab() const { return SettingsActiveTab; }
    void SetSettingsActiveTab(int32 TabIdx);
    const FAftertoneUserPrefs& GetUserPrefs() const { return UserPrefs; }
    void SetMouseSensitivity(float Val, bool bSaveNow = true);
    void SetGamepadSensitivity(float Val, bool bSaveNow = true);
    void SetInvertY(bool bInvert);
    void SetWorldFovDeg(float Deg, bool bSaveNow = true);
    void SetAudioVolumeChannel(int32 ChannelIdx, float Val, bool bSaveNow = true); // 0=Master, 1=BGM, 2=Voice, 3=SFX
    void SaveUserPrefsToDisk();
    void SetDisplayConfig(int32 WindowModeIdx, int32 ResX, int32 ResY, bool bApplyNow = true);
    void SyncDisplayPrefsFromActiveViewport();
    void ApplyGraphicsQualityPresetInternal(int32 PresetIndex, bool bPersist);
    void SetSubtitleSizeMode(int32 ModeIdx);
    void SetLanguage(const FString& InLangCode, bool bPersist = true);
    FString GetLanguageCode() const { return UserPrefs.Language; }
    bool SetCustomActionKey(FName ActionId, FKey NewKey);
    void ResetAllUserPrefsToDefaults();
    void ResetKeyBindingsToDefaults();
    FString GetActionKeyLabel(FName ActionId) const { return UserPrefs.GetActionKeyShortLabel(ActionId); }
    FString GetActiveGlyphLabel(FName ActionId) const;
    EAftertoneInputDevice GetActiveInputDevice() const { return ActiveInputDevice; }
    bool IsGamepadActive() const { return ActiveInputDevice == EAftertoneInputDevice::Gamepad; }
    void SetActiveInputDevice(EAftertoneInputDevice NewDevice);
    int32 GetSelectedDialogueChoiceIdx() const { return SelectedDialogueChoiceIdx; }
    void StepSelectedDialogueChoice(int32 Delta);
    bool SubmitSelectedDialogueChoice();
    bool IsGamepadVirtualCursorVisible() const;
    FVector2D GetVirtualCursorNormPos() const { return VirtualCursorNormPos; }
    FVector2D GetLastVirtualCursorScreenPos() const { return LastVirtualCursorScreenPos; }
    bool IsSuppressingMouseDeviceSwitch() const { return bSuppressMouseDeviceSwitch; }
    void ResetTransientGamepadStates();
    void SetVirtualCursorNormPos(const FVector2D& NormPos, bool bSyncSlate = true);
    bool DispatchVirtualCursorClick(bool bPressed);
    void QAInjectGamepadStick(const FVector2D& LeftStick, const FVector2D& RightStick);
    void QAClearGamepadStickOverride();
    FName GetPendingRebindAction() const { return PendingRebindAction; }
    void BeginListeningForKeyRebind(FName ActionId);
    void CancelListeningForKeyRebind();
    bool HandleSettingsRebindKeyPress(const FKey& PressedKey);
    void ApplyAudioVolumesNow();
    void ReloadUserPrefsFromDisk();
    float GetSubtitleFontScale() const { return UserPrefs.GetSubtitleFontScale(); }
    float GetEffectiveBgmGain() const { return UserPrefs.GetEffectiveBgmGain(); }
    float GetEffectiveVoiceGain() const { return UserPrefs.GetEffectiveVoiceGain(); }
    float GetEffectiveSfxGain() const { return UserPrefs.GetEffectiveSfxGain(); }

    // v2.3.0 Tactical Worklight & Physical Airlock Transition HUD API
    bool IsFlashlightOn() const { return bFlashlightOn; }
    float GetAirlockFadeAlpha() const { return AirlockFadeAlpha; }
    FString GetAirlockStatusText() const { return AirlockStatusText; }
    FString GetPsoWarmupHintText() const { return PsoWarmupHintText; }
    void NotifyVoiceprintWheelScrub();

    // Phase 1A/1B/1C Direct 3D Modes, Physical Hold & Spatial Acoustic Memory HUD API
    const FAftertoneHoldHudState& GetHoldHudState() const { return HoldHud; }
    bool IsPhysicalHoldActive() const { return HoldHud.Kind != EAftertoneHoldKind::None && (HoldHud.bArmed || HoldHud.bHolding); }
    float GetAcousticPingAlpha() const { return FMath::Clamp(AcousticPingTimer / 1.05f, 0.f, 1.f); }
    FString GetAcousticPingFeedback() const { return (AcousticPingTimer > 0.f) ? AcousticPingFeedback : FString(); }
    float GetPingReplySonarAlpha() const { return FMath::Clamp(PingReplySonarTimer / 3.2f, 0.f, 1.f); }
    float GetPingReplyBearingDeg() const;
    bool IsPingReplyLiving() const { return bPingReplyIsLiving; }
    FString GetPingReplyLabel() const { return (PingReplySonarTimer > 0.f) ? PingReplyLabel : FString(); }
    float GetEchoMemoryAlpha() const { return (EchoMemoryTimer > 0.f) ? FMath::Clamp(FMath::Min(EchoMemoryTimer, 5.5f - EchoMemoryTimer + 0.85f) / 0.65f, 0.f, 1.f) : 0.f; }
    bool HasActiveEchoMemory() const { return EchoMemoryTimer > 0.f && !EchoMemoryQuote.IsEmpty(); }
    FString GetEchoMemoryTitle() const { return EchoMemoryTitle; }
    FString GetEchoMemoryQuote() const { return EchoMemoryQuote; }

    // v3.1 HUD query API: UV 365nm lamp, copper-seal rubbing & orbital FM radio tuner
    bool IsUvLampOn() const { return bFlashlightOn && bUvMode; }
    float GetUvScanProgress() const { return FMath::Clamp(UvScanTimer / 0.55f, 0.f, 1.f); }
    FString GetUvScanTitle() const { return UvScanTitle; }
    bool IsCopperRubActive() const { return ActiveInspectProp == EAftertoneInspectProp::CopperSeal; }
    float GetCopperRubProgress() const { return CopperRubProgress; }
    bool IsRadioTunerOpen() const { return bRadioTunerOpen; }
    float GetRadioFreqMHz() const { return RadioFreqMHz; }
    float GetRadioSignal() const { return RadioSignal; }
    FString GetRadioCaption() const { return RadioCaption; }
    static void GetRadioStationTable(TArray<float>& OutFreqs);

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void SetupPlayerInputComponent(UInputComponent* Input) override;

private:
    // Movement & camera
    void Forward(float Value);
    void Strafe(float Value);
    void TurnInput(float Value);
    void LookInput(float Value);
    void Lower();
    void Rise() { UnCrouch(); }
    void InspectOn();
    void InspectOff() { bZoomInspect = false; }

    // Interaction & tactile systems
    void HandlePrimaryInteract();
    void HandlePrimaryInteractReleased();
    void HandleLeftMouseReleased();
    void HandleToggleEarpiece();
    void HandleToggleFlashlight();
    void HandleToggleRecLamp();
    void HandleTogglePassInspect();
    void HandleToggleJournal();
    void HandleToggleMinimalHud();
    void HandleEscapePressed();
    void HandleSpacePressed();
    void HandleSpaceReleased();
    void HandleCancelOrBack();
    void BeginDockGameplayAfterTitle();
    void FinishIntroFilm();
    void HandleChoiceIndex(int32 Index);
    void HandleChoice1() { HandleChoiceIndex(0); }
    void HandleChoice2() { HandleChoiceIndex(1); }
    void HandleChoice3() { HandleChoiceIndex(2); }
    void HandleChoice4() { HandleChoiceIndex(3); }
    void HandleChoice5() { HandleChoiceIndex(4); }
    void HandleChoice6() { HandleChoiceIndex(5); }
    void HandleInspectAction();
    void HandleQuickSave();
    void HandleQuickLoad();
    void HandleDynamicKeyPressed(FKey Key);
    void HandleDynamicKeyReleased(FKey Key);
    void HandleGamepadButtonPressed(const FKey& Key);
    void HandleGamepadButtonReleased(const FKey& Key);
    void UpdateGamepadSystems(float DeltaSeconds);
    bool IsPointerUiOpenForGamepad() const;
    bool ResolveVirtualCursorScreenPos(FVector2D& OutScreenPos) const;
    void OnPlatformAchievementUnlocked(const FAftertoneAchievementDef& Def);

    // Phase 1A/1B/1C Unified 3D Hold State Machine, Soft Camera Framing & Active Acoustic Ping
    void BeginArmedPhysicalHold(EAftertoneHoldKind Kind, FName TargetId, FName DecisionId, const FVector& AimTarget);
    void CancelPhysicalHold(bool bShowCancelToast);
    void UpdatePhysicalHoldSystem(float DeltaSeconds);
    void CommitCompletedPhysicalHold();
    void BeginSoftCameraAim(const FVector& WorldTarget, float DurationSec = 0.42f);
    void TriggerContactMicWallPing();
    void OnAcousticEchoTriggered(const FString& Title, const FString& Quote, const FString& SfxPath);
    void OnNurseryKnockBeat(int32 BeatCount);
    void OnChildRollCallMatched(int32 ChildIdx);

    // Phase 2 A1/A2/A3/A4: Vent Steam Mist MPC, 3D Diegetic Screens, Nursery 3D Roll-Call & Grazing Cold-Light Inspect
    void InitPhase2VisualAndScreenSystems();
    void UpdateDiegetic3DScreens(float DeltaSeconds);
    void UpdatePhase2PropInspectLight(float DeltaSeconds);
    void SetGameplayMpcScalar(FName ParamName, float Value);

    // v3.1: UV forensics, pumps valve 7.7s burst windows, PWR/06 arc blackout, copper rubbing, world toys & FM radio (AftertoneV31Systems.cpp)
    void InitV31WorldSystems();
    void TickV31Systems(float DeltaSeconds);
    void ResetV31Transient();
    void HandleToggleUvLamp();
    void HandleMouseWheelUp();
    void HandleMouseWheelDown();
    void OnCircuitOverloadTrip();
    void UpdateUvForensics(float DeltaSeconds);
    void UpdateLiftBlackout(float DeltaSeconds);
    void UpdateV31Toys(float DeltaSeconds);
    bool TryFocusV31Toy(const FVector& EyeStart, const FVector& EyeDir);
    void InteractV31Toy(int32 ToyIdx);
    void OpenRadioTuner(int32 ToyIdx);
    void CloseRadioTuner();
    void TuneRadio(float DeltaMHz);
    void ApplyCopperRubDelta(float Amount);
    bool GetPumpValveHazardPhase(int32 SteamIdx, float TimeSec, bool& bOutBurst, bool& bOutWarn) const;
    void ApplyPumpValveSteamBlast(int32 SteamIdx, const FVector& SteamLoc);

    // v3.3: 3D Tactile Props (Act1 Single-Cell Blackout, Quarters Reels, HYD/04 Twin Cylinders, PWR/06 Probe+Arc, Directional Sonar)
    void InitV33WorldProps();
    void TickV33WorldProps(float DeltaSeconds);
    void TriggerDistributorWingBlackout(FName ChosenRoute);
    void OnCircuitProbeLug(int32 LugIdx, bool bFaultArc);
    void EmitDirectionalPingReply(const FVector& SourceWorldLoc, const FString& Label, bool bLivingVoice);

    // v3.1 QA-only runtime scenario driver (-QAScenario=<name> -QAShot=<path>; fully inert otherwise) (AftertoneQAScenario.cpp)
    void InitQAScenarioIfRequested();
    void TickQAScenario(float DeltaSeconds);
    void QAPass(const FString& Detail);
    void QAFail(const FString& Reason);
    void QATakeShot(const FString& Suffix);
    void QAFinish();
    bool QATeleportFacing(const FVector& Target, float StandDist, float FloorZ = 92.f);
    void QAInjectTurn(float Value);
    int32 QAFindToy(int32 Kind) const;
    int32 QAFindToyByTag(FName Tag) const;
    int32 QAFindUvSpot(FName ClueId) const;
    void QARecordEvent(const TCHAR* EventName);
    void QASetCameraRot(const FRotator& Rot);

    // 3D prop inspection stage
    void OpenPropInspect(EAftertoneInspectProp Prop);
    void ClosePropInspect();
    void RefreshPropInspectVisuals();

    // Automated CLI Walkthrough Director (implemented in AftertoneWalkthrough.cpp; inactive during normal play)
    void InitWalkthroughIfRequested();
    void TickWalkthrough(float DeltaSeconds);
    void ExecuteWalkthroughAction(const FString& Action, const FString& Arg);
    void FailWalkthrough(const FString& Reason);

    // Sequencer & Cen Yao single persistent Master Sequence controller
    void StartCenYaoAwakening();
    void EnterCenYaoSeatedIdle();
    void PlayCenYaoVoiceAndLipSync(const FString& VoiceAssetPath, const FString& FaceClipName);
    void JumpMasterToRange(int32 StartFrame, int32 EndFrame, bool bLoopRange, bool bIsSpeech);

    // Cross-level travel, cadence audio, SFX, lamp flash & ending cinema
    void OnRequestTravel(FName TargetMapName);
    void OnPlayCadence(const FString& CadenceCode);
    void OnPlayStorySfx(const FString& SfxAssetPath);
    void OnLampFlash(bool bLongFlash, bool bReplyDoubleFlash);
    void OnEndingStarted(const FAftertoneEndingReport& Report);
    void OnTapeSpin();
    void HandleStopVoice();
    void HandleValveTurned(int32 ValveIdx);
    void HandleVentTeleport(bool bEnteringVent);
    void HandleDockAimed(FName TargetMode);
    void HandleMajorDecision(FName DecisionId);

    UFUNCTION()
    void HandleCinemaMediaOpened(FString OpenedUrl);

    UFUNCTION()
    void HandleCinemaMediaOpenFailed(FString FailedUrl);

    UFUNCTION()
    void HandleCinemaMediaEndReached();

    void HandleEndingMediaEnded();

    void OpenCinemaMovieWithFallback(const FString& MoviePath, const FString& FilmId, float PlaybackFallbackSec, bool bIsIntro);
    void StopAndResetCinemaPlayback();
    bool ShouldPauseCinemaPlayback() const;
    void SyncCinemaPauseState(bool bShouldPause, bool bForceApply = false);
    void HandleCinemaOpenWatchdogTimeout(uint32 ExpectedSeq);
    void HandleApplicationActivationChanged(bool bIsActive);
    uint32 GetEffectivePsoPrecompilesRemaining() const;
    void SetPsoBatchModeSafe(bool bFast);
    void BeginDisplaySyncWatch(int32 PreMode, int32 PreX, int32 PreY, int32 TargetMode, int32 TargetX, int32 TargetY, bool bShowToast);
    void TickDisplaySyncWatch(float DeltaSeconds);

    UFUNCTION()
    void HandleVoiceEnvelope(const USoundWave* PlayingSoundWave, const float EnvelopeValue);

    // v2.3.0 First-Person Arms, Worklight, Tactile Footsteps, Camera Shake & Airlock Transitions
    void InitFirstPersonRig();
    void PlayFPAction(FName ActionName, float DurationSec);
    void UpdateFirstPersonArms(float DeltaSeconds, float Speed2D, bool bFreeWalk);
    void UpdateTactileFootstepsAndShake(float DeltaSeconds, float Speed2D, bool bFreeWalk, bool bInVent);
    void UpdateAirlockTransition(float DeltaSeconds);
    void PlaySurfaceFootstep(bool bInVent);
    void RefreshFPDeviceMaterials();

    void TriggerOpeningHullKnock();
    void UpdateRoomTracking();
    void UpdateChaoXunHover(float DeltaSeconds);
    void UpdateM3LivingCast(float DeltaSeconds);
    void UpdateM4RelayMachinery(float DeltaSeconds);
    void UpdateV20WorldEffects(float DeltaSeconds);
    void RefreshM3CastVisibility();

    // World audio, focus & unified restore helpers
    static bool ResolveRoomSpawn(FName RoomId, FName& OutMapPath, FVector& OutLoc, FRotator& OutRot);
    void ResetTransientPresentation();
    void ApplyRestoredWorldState(FName RestoredRoom);
    void SyncVentTunnelBodyState(bool bAllowTeleportToVent);
    void RefreshRoomRadio(bool bForce = false);
    void UpdateFocusRaycast();
    static EAftertoneFocusCategory ClassifyInteractable(const AAftertoneInteractableActor* Target, const UAftertoneStorySubsystem* InStory);
    void UpdateAcousticEarpiece(float DeltaSeconds);
    void UpdateAdaptiveBgm(float DeltaSeconds);
    void UpdateCinematicCamera(float DeltaSeconds, float Speed2D, bool bFreeWalk, bool bInVent, bool bConsoleOpen, bool bWindowConsole);
    void TryTriggerAreaBanner(FName RoomId);
    void RefreshAllInteractables(bool bPlayUnlockSfx, bool bSnapInstant = false);
    void UpdateCursorMode();
    void ReassertGameViewportCapture();
    void OnStoryStateChanged();
    void OnStoryToast(const FString& Msg);
    USoundBase* GetCachedSound(const FString& AssetPath, bool bAllowCache = true);
    void PrewarmCommonAudioCache();
    void PlayOneShotSfx(const TCHAR* AssetPath, float Volume = 0.85f);

    UPROPERTY(VisibleAnywhere)
    UCameraComponent* Eyes = nullptr;

    UPROPERTY(VisibleAnywhere)
    USceneComponent* FPArmsRoot = nullptr;

    UPROPERTY(VisibleAnywhere)
    USkeletalMeshComponent* FPArmsHands = nullptr;

    UPROPERTY(VisibleAnywhere)
    USkeletalMeshComponent* FPArmsSleeves = nullptr;

    UPROPERTY(VisibleAnywhere)
    UStaticMeshComponent* FPFlashlightMesh = nullptr;

    UPROPERTY(VisibleAnywhere)
    USpotLightComponent* TacticalFlashlight = nullptr;

    UPROPERTY(VisibleAnywhere)
    UPointLightComponent* FPRimFillLight = nullptr;

    UPROPERTY(VisibleAnywhere)
    USceneComponent* InspectPivot = nullptr;

    UPROPERTY(VisibleAnywhere)
    UStaticMeshComponent* InspectMainMesh = nullptr;

    UPROPERTY(VisibleAnywhere)
    UStaticMeshComponent* InspectSubMesh = nullptr;

    UPROPERTY(VisibleAnywhere)
    UPointLightComponent* InspectKeyLight = nullptr;

    UPROPERTY(VisibleAnywhere)
    UAudioComponent* RadioAudio = nullptr;

    UPROPERTY(VisibleAnywhere)
    UAudioComponent* ContactHeartbeatAudio = nullptr;

    UPROPERTY(VisibleAnywhere)
    UAudioComponent* BuoyLoopAudio = nullptr;

    UPROPERTY(VisibleAnywhere)
    UAudioComponent* VoiceAudio = nullptr;

    UPROPERTY(VisibleAnywhere)
    UAudioComponent* BgmAudio = nullptr;

    // v4.0 C2: Independent cinema score (BGM) & cinema Foley/effects (SFX) tracks synced with VoiceAudio (VO)
    UPROPERTY(VisibleAnywhere)
    UAudioComponent* CinemaBgmAudio = nullptr;

    UPROPERTY(VisibleAnywhere)
    UAudioComponent* CinemaSfxAudio = nullptr;

    // M3 spatial industrial & acoustic contact audio
    UPROPERTY(VisibleAnywhere)
    UAudioComponent* HydHissAudio = nullptr;

    UPROPERTY(VisibleAnywhere)
    UAudioComponent* PipeLeftAudio = nullptr;

    UPROPERTY(VisibleAnywhere)
    UAudioComponent* PipeRightAudio = nullptr;

    // M3 Native Ending Film Player (UE 5.8 MediaAssets / VideoToolbox)
    UPROPERTY(VisibleAnywhere)
    UMediaSoundComponent* EndingMediaSound = nullptr;

    UPROPERTY(Transient)
    UMediaPlayer* EndingMediaPlayer = nullptr;

    UPROPERTY(Transient)
    UMediaTexture* EndingMediaTexture = nullptr;

    UPROPERTY(Transient)
    ULevelSequencePlayer* ActiveCenYaoPlayer = nullptr;

    UPROPERTY(Transient)
    ALevelSequenceActor* ActiveCenYaoActor = nullptr;

    UPROPERTY(Transient)
    UAftertoneStorySubsystem* Story = nullptr;

    UPROPERTY(Transient)
    TWeakObjectPtr<AAftertoneInteractableActor> FocusedActor;

    UPROPERTY(Transient)
    TWeakObjectPtr<UAudioComponent> AmbientVentAudio;

    UPROPERTY(Transient)
    TWeakObjectPtr<AActor> ChaoXunShipActor;

    UPROPERTY(Transient)
    TWeakObjectPtr<UPointLightComponent> SignalLampBeamLight;

    UPROPERTY(Transient)
    TWeakObjectPtr<UPointLightComponent> ChaoXunReplyLight;

    // Cached M3 dynamic emergency atmosphere lights/fog (A2 Nursery depressurization branch!)
    UPROPERTY(Transient)
    TWeakObjectPtr<URectLightComponent> PumpsOverheadLight;

    UPROPERTY(Transient)
    TWeakObjectPtr<UExponentialHeightFogComponent> MedicalFogComp;

    bool bSavedPumpsLightInit = false;
    FLinearColor PumpsLightInitColor = FLinearColor::White;
    bool bPumpsLightInitUseTemp = false;
    float PumpsLightInitTemp = 6500.f;
    float PumpsLightInitIntensity = 0.f;
    bool bSavedMedFogInit = false;
    float MedFogInitDensity = 0.002f;
    FLinearColor MedFogInitColor = FLinearColor::Black;
    bool bNurseryAtmosphereApplied = false;

    // Cached M4 animated Relay machinery (moving Lift Platform, rotating Outer Dish, spinning Tape Reels)
    UPROPERTY(Transient)
    TWeakObjectPtr<AActor> RelayLiftPlatformActor;

    UPROPERTY(Transient)
    TWeakObjectPtr<AActor> RelayCopperSealActor;

    UPROPERTY(Transient)
    TWeakObjectPtr<AActor> OuterDishRotatorActor;

    UPROPERTY(Transient)
    TWeakObjectPtr<AActor> TapeReelLeftActor;

    UPROPERTY(Transient)
    TWeakObjectPtr<AActor> TapeReelRightActor;

    FVector LiftPlatformRaisedLoc = FVector::ZeroVector;
    FVector CopperSealRaisedLoc = FVector::ZeroVector;

    // Cached M4 dynamic 48V Lift Shaft overhead power-up lighting (standby -> surge -> steady!)
    UPROPERTY(Transient)
    TWeakObjectPtr<URectLightComponent> LiftOverheadLight;
    bool bSavedLiftLightInit = false;
    FLinearColor LiftLightInitColor = FLinearColor::White;
    bool bLiftLightInitUseTemp = false;
    float LiftLightInitTemp = 4500.f;
    float LiftLightInitIntensity = 0.f;
    bool bLastLiftPowered = false;
    float LiftPowerSurgeTimer = 0.f;
    float ConsoleFocusAlpha = 0.f;
    float ConsoleLeanOffsetX = 0.f;
    float FlashlightProxGain = 1.f;
    float FlashlightPolitePitchDeg = 0.f;

    // Cached M3 living skeletal actors (Liang Qiu, Xiao Sui, 6 children, Cen Yao pod)
    struct FM3CastEntry
    {
        FName Tag = NAME_None;
        TWeakObjectPtr<AActor> Actor;
        TWeakObjectPtr<USkeletalMeshComponent> FaceMesh;
        float BaseYaw = 0.f;
        bool bIsLiang = false;
        bool bIsXiaoSui = false;
        bool bIsPodCast = false;
    };
    TArray<FM3CastEntry> M3CastEntries;
    TMap<FName, int32> M3CastTagToIndex;

    // Cached level interactables (eliminates per-state-change TActorIterator scans)
    TArray<TWeakObjectPtr<AAftertoneInteractableActor>> LevelInteractables;

    // Cached SFX/BGM/Radio sound assets (skips long /Voices/ & /Audio/Cinema/ streams)
    UPROPERTY(Transient)
    TMap<FString, TObjectPtr<USoundBase>> SoundCache;
    TSet<FString> MissingSoundPaths;

    // Cached V2.0 interactive 3D world props (Steam Valves, Vent Tunnel Hazards, Live Chao Xun Nav Light)
    TArray<TWeakObjectPtr<AActor>> PumpValveActors;
    TArray<float> PumpValveSpinRemaining;
    TWeakObjectPtr<AActor> SteamValveActors[2];
    TWeakObjectPtr<UNiagaraComponent> SteamValveNiagara[2];
    int32 SteamValveCompCount[2] = { -1, -1 };
    TWeakObjectPtr<UPointLightComponent> ValveAlertLights[2];
    TWeakObjectPtr<AActor> VentJetActors[2];
    TWeakObjectPtr<UNiagaraComponent> VentJetNiagara[2];
    int32 VentJetCompCount[2] = { -1, -1 };
    float NextNiagaraRecheckTime = 0.f;
    TArray<TWeakObjectPtr<UPointLightComponent>> VentLightComps;
    TWeakObjectPtr<UPointLightComponent> ChaoXunDockNavLight;
    TWeakObjectPtr<AActor> ChaoXunGalleryRimActor;
    TWeakObjectPtr<AActor> ChaoXunOrbitalKeyActor;
    TWeakObjectPtr<AActor> ChaoXunEarthFillActor;
    FVector ChaoXunGalleryRimOffset = FVector(-300.f, 400.f, 385.f);
    FVector ChaoXunOrbitalKeyOffset = FVector(-430.f, 500.f, 445.f);
    FVector ChaoXunEarthFillOffset = FVector(340.f, -400.f, -595.f);

    FVector ChaoXunBaseLoc = FVector::ZeroVector;
    FVector ChaoXunCurrentLoc = FVector::ZeroVector;
    FName DockAimTarget = NAME_None;

    TSharedPtr<SAftertoneHUD> HudWidget;
    TSharedPtr<SWidget> HudViewportContainer;

    FString FocusedPrompt;
    EAftertoneFocusCategory FocusedCategory = EAftertoneFocusCategory::None;
    FString ContactSignalLabel;
    FAftertoneAcousticReading AcousticReading;
    FName ActiveAcousticSourceId = NAME_None;
    float AcousticLockTimer = 0.f;
    float AcousticLockFlashTimer = 0.f;
    UPROPERTY(Transient)
    TObjectPtr<USoundBase> PreloadedCinemaBgmWav = nullptr;

    UPROPERTY(Transient)
    TObjectPtr<USoundBase> PreloadedCinemaSfxWav = nullptr;

    UPROPERTY(Transient)
    TObjectPtr<USoundBase> PreloadedCinemaVoWav = nullptr;

    UPROPERTY(Transient)
    TObjectPtr<USoundBase> PreloadedCinemaCombinedWav = nullptr;

    FString PendingCinemaAudioPath;
    FString PendingCinemaFilmId;
    FString ActiveCinemaFilmId;
    float CinemaMonotonicSec = 0.f;
    float CinemaDebugTimeOverrideSec = -1.f;
    bool bCinemaTracksStarted = false;
    bool bCinemaTracksPendingStart = false;
    bool bCinemaUseSplitTracks = false;
    bool bCinemaVoiceActive = false;
    bool bCinemaPaused = false;
    bool bCinemaPausedRequested = false;
    uint32 CinemaSessionSeq = 0;
    uint32 ActiveCinemaOpenSeq = 0;
    int32 CinemaSplitTrackMask = 0; // bit0=bgm, bit1=sfx, bit2=vo
    FString ActiveBgmPath;
    FString LastLoggedWalkthroughBgm;
    bool bBgmPlaybackActive = false;
    bool bBgmDeviceObservedPlaying = false;
    float CurrentBgmVol = 0.f;
    float EmotionalBreathTimer = 0.f;
    float AcousticMeterLevel = 0.08f;

    bool bIsClinicLevel = false;
    bool bIsAct1Level = false;
    bool bIsMedicalLowerLevel = false;
    bool bIsRelayUpperLevel = false;
    bool bZoomInspect = false;
    bool bWakeTriggered = false;
    bool bInSeatedIdle = false;
    bool bMasterLoopingIdle = false;
    bool bPlayingSpeechFace = false;
    int32 ActiveRangeStartFrame = 0;
    int32 ActiveRangeEndFrame = 480;
    uint8 WtWakeAudioLoggedMask = 0;
    bool bJournalOpen = false;
    bool bMinimalHud = false;
    bool bTitleScreenActive = false;
    bool bIntroFilmPlaying = false;
    bool bPauseMenuOpen = false;
    bool bLastRouteWasEmpty = true;
    bool bLastDuplexWasFalse = true;
    int32 AppliedCursorMode = -1; // -1=Unset, 0=GameOnly, 1=GameAndUI, 2=WalkthroughUIOnly

    float LampBeamTimer = 0.f;
    float ChaoReplyTimer = 0.f;
    float HeroSpeechTimer = 0.f;
    float TapeSpinTimer = 0.f;
    FName ActiveHeroSpeakerTag = NAME_None;

    FTimerHandle OpeningKnockTimer;
    FTimerHandle IntroFilmFallbackTimer;
    FTimerHandle EndingFilmFallbackTimer;
    FTimerHandle CinemaOpenWatchdogTimer;
    FTimerHandle ClinicAutoWakeTimer;
    FTimerHandle ClinicWakeFallbackTimer;
    FTimerHandle NurseryKnockResponseTimer;
    FTimerHandle AcousticPingReplyTimer;
    TArray<FTimerHandle> CadenceTimers;

    // Phase 1A/1B/1C Unified 3D Physical Hold, Soft Camera Framing & Spatial Acoustic Memory State (strictly transient!)
    FAftertoneHoldHudState HoldHud;
    FName HoldTargetInteractId = NAME_None;
    FName HoldPendingDecisionId = NAME_None;
    int32 HoldValveIdx = -1;
    int32 HoldInputSource = 0; // 1=E, 2=Space
    float HoldOverTensionSec = 0.f;
    float HoldSfxPulseTimer = 0.f;
    float ValveLastVisualDeg = 0.f;
    int32 WinchSnagStage = 0;
    bool bWinchInSnag = false;
    float WinchCooldownSec = 0.f;
    FVector LiangPumpsSavedLoc = FVector::ZeroVector;
    bool bLiangPumpsLocCached = false;
    bool bLastCircuitArmed = false;
    bool bLastDirectKnock = false;
    bool bLastDirectMorse = false;
    bool bLastTapeOpen = false;
    bool bLastSignalOrOrbitOpen = false;

    bool bSoftCameraAimActive = false;
    FRotator SoftCameraGoalRot = FRotator::ZeroRotator;
    float SoftCameraAimTimer = 0.f;

    float AcousticPingTimer = 0.f;
    FString AcousticPingFeedback;
    float EchoMemoryTimer = 0.f;
    FString EchoMemoryTitle;
    FString EchoMemoryQuote;

    // Phase 2 A1/A2/A3/A4 transient gameplay state (all reset cleanly in ResetTransientPresentation!)
    UPROPERTY(Transient)
    UMaterialParameterCollection* GameplayMPC = nullptr;

    UPROPERTY(Transient)
    UMaterialInterface* SteamMistPPMaterial = nullptr;

    int32 SteamMistBlendableIdx = INDEX_NONE;
    float SteamMistAlpha = 0.f;
    float SteamMistHoldSec = 0.f;
    float VentSteamPushCooldown = 0.f;
    float VentWarnSfxCooldown[2] = { 0.f, 0.f };
    bool bVentGrateFarewellPlayed = false;
    float VentGrateGlowTimer = 0.f;
    TWeakObjectPtr<AActor> Phase2HelperActor;
    TWeakObjectPtr<UPointLightComponent> VentGrateGlowLight;
    TArray<TWeakObjectPtr<UWidgetComponent>> DiegeticScreenComps;
    float DiegeticRedrawAccum = 0.f;
    bool bDiegeticInitialRedrawDone = false;
    int32 FocusedNurseryChildIdx = -1;
    float KidSmileTimers[6] = { 0.f, 0.f, 0.f, 0.f, 0.f, 0.f };
    float CurrentPaperTiltReveal = 0.f;

    // v3.1 transient world state (all reset cleanly in ResetTransientPresentation -> ResetV31Transient)
    struct FV31UvSpot
    {
        FName ClueId = NAME_None;
        FVector Loc = FVector::ZeroVector;
    };
    struct FV31Toy
    {
        FName Tag = NAME_None;
        int32 Kind = -1; // 0=Lamp, 1=Door, 2=Radio, 3=Mist
        TWeakObjectPtr<AActor> Actor;
        FRotator BaseRot = FRotator::ZeroRotator;
        float DoorAlpha = 0.f;
        float DoorTarget = 0.f;
        bool bLampOn = true;
        TArray<TWeakObjectPtr<ULocalLightComponent>> Lights;
        FName NoteId = NAME_None;
    };
    bool bUvMode = false;
    bool bAppliedUvColor = false;
    float UvScanTimer = 0.f;
    int32 UvScanSpotIdx = -1;
    FString UvScanTitle;
    TArray<FV31UvSpot> UvSpots;
    TArray<FV31Toy> V31Toys;
    int32 FocusedToyIdx = -1;
    float ValveSteamPushCooldown = 0.f;
    bool ValveWarnSfxPlayed[2] = { false, false };
    float LiftArcFlashTimer = 0.f;
    float LiftBlackoutTimer = 0.f;
    float LiftEmergencyTimer = 0.f;
    TArray<TWeakObjectPtr<ULocalLightComponent>> LiftBlackoutLights;
    TArray<bool> LiftBlackoutWasVisible;
    bool bLiftLightsCut = false;
    TWeakObjectPtr<UPointLightComponent> LiftArcLight;
    TWeakObjectPtr<UPointLightComponent> LiftEmergencyLight;
    TWeakObjectPtr<UPointLightComponent> MistGlowLight;
    float MistGlowTimer = 0.f;
    float CopperRubProgress = 0.f;
    float CopperRubSfxCooldown = 0.f;
    bool bRadioTunerOpen = false;
    int32 RadioToyIdx = -1;
    float RadioFreqMHz = 94.0f;
    float RadioSignal = 0.f;
    int32 RadioLockedStation = -1;
    FString RadioCaption;
    TWeakObjectPtr<UAudioComponent> RadioStaticAudio;
    TWeakObjectPtr<UAudioComponent> RadioStationAudio;
    int32 RadioStationAudioIdx = -1;

    void SpawnTrackedSound2D(USoundBase* Sound, float BaseVol, float Pitch = 1.0f, bool bIsVoiceChannel = false);
    struct FTrackedSoundEntry
    {
        TWeakObjectPtr<UAudioComponent> Comp;
        float BaseVol = 1.0f;
        bool bVoice = false;
    };
    TArray<FTrackedSoundEntry> ActiveTrackedSfx;

    // v3.1 QA scenario driver state (inert unless -QAScenario=<name>)
    bool bQAScenarioMode = false;
    bool bQAInjectingInput = false;
    FString QAScenarioName;
    FString QAShotPath;
    FString QARecordDir;
    int32 QARecordFrame = 0;
    FRotator QABaseRot = FRotator::ZeroRotator;
    int32 QAStage = 0;
    float QAStageTimer = 0.f;
    float QATotalTimer = 0.f;
    float QAExitTimer = -1.f;
    bool bQAFailed = false;
    int32 QAAux = 0;
    float QAAuxF = 0.f;
    float QAAuxF2 = 0.f;

    float DoorThresholdCooldown = 0.f;

    // Per-level CLI walkthrough timeline state
    int32 WtStepIdx = 0;
    float WtStepElapsed = 0.f;
    bool WtStepStarted = false;
    bool WtEndingArrivalMode = false;
    int32 WtArrivalFramesLeft = 0;
    FVector WtStartLoc = FVector::ZeroVector;
    FRotator WtStartRot = FRotator::ZeroRotator;
    float WtMoveSpeed2D = 0.f;
    int32 WtTravelWaitFrames = 0;

    EAftertoneInspectProp ActiveInspectProp = EAftertoneInspectProp::None;
    FRotator InspectTargetRot = FRotator::ZeroRotator;
    float ChartSheetLiftAlpha = 0.f;

    // P0 + Phase D Cinematic camera feel, restrained DOF & aspect-safe letterbox state
    float CurrentEyeHeight = 72.f;
    float CameraBobPhase = 0.f;
    float BreathPhase = 0.f;
    float InspectDofAlpha = 0.f;
    float ZoomDofAlpha = 0.f;
    float ZoomFocusDistCm = 360.f;
    float ContactFocusAlpha = 0.f;
    float CinemaLetterboxAlpha = 0.f;
    float FlashlightWarmupAlpha = 0.f;
    float PrevSpeed2D = 0.f;
    float MoveAccelPitchDeg = 0.f;
    bool bWasCrouchedPrev = false;
    float CrouchSettlePitchDeg = 0.f;
    bool bWellRecoveryAtmosphereApplied = false;

    // v2.3.0 First-person arms, worklight, tactile footsteps, shake, airlock & live voice envelope state
    UPROPERTY(Transient)
    UAnimSequence* FPAnimIdle = nullptr;

    UPROPERTY(Transient)
    UAnimSequence* FPAnimFlashlight = nullptr;

    UPROPERTY(Transient)
    UAnimSequence* FPAnimInteractPress = nullptr;

    UPROPERTY(Transient)
    UAnimSequence* FPAnimValveTurn = nullptr;

    UPROPERTY(Transient)
    UAnimSequence* FPAnimEarpieceTap = nullptr;

    UPROPERTY(Transient)
    UMaterialInterface* MatFlashLensOn = nullptr;

    UPROPERTY(Transient)
    UMaterialInterface* MatFlashLensOff = nullptr;

    bool bFlashlightOn = false;
    FName ActiveFPAction = NAME_None;
    FName CurrentPlayingFPAnim = NAME_None;
    float FPActionTimer = 0.f;
    float FPArmsHideAlpha = 0.f;
    FVector2D FPSwayOffset = FVector2D::ZeroVector;
    FRotator FlashlightLagRot = FRotator::ZeroRotator;

    float StrafeInputAxis = 0.f;
    float StrafeRollDeg = 0.f;
    float CameraTrauma = 0.f;
    float PrevBobSin = 0.f;
    int32 LastFootstepIdx = -1;

    bool bAirlockTransitionOut = false;
    bool bTravelCommitted = false;
    bool bAirlockTransitionIn = false;
    float AirlockFadeAlpha = 0.f;
    float InteractiveTravelWatchdogSec = 0.f;
    FName PendingTravelMap = NAME_None;
    FString AirlockStatusText;

    float CurrentVoiceEnvelope = 0.f;
    float SmoothedVoiceEnvelope = 0.f;
    bool bV23PreviewMode = false;
    FString V23PreviewShotPath;
    FRotator V23PreviewRot = FRotator::ZeroRotator;
    float V23PreviewTimer = 0.f;
    bool bV23PreviewShotTaken = false;

    // v3.2 User Settings, 4-Channel Audio & Level Warmup state (strictly decoupled from Save v5!)
    FAftertoneUserPrefs UserPrefs;
    bool bSettingsMenuOpen = false;
    int32 SettingsActiveTab = 0; // 0=Display/Graphics, 1=Audio, 2=Controls/Camera, 3=Keybinds
    bool bPendingDisplaySync = false;
    int32 PendingDisplayPreMode = 1;
    int32 PendingDisplayPreX = 1600;
    int32 PendingDisplayPreY = 900;
    int32 PendingDisplayTargetMode = 1;
    int32 PendingDisplayTargetX = 1600;
    int32 PendingDisplayTargetY = 900;
    int32 PendingDisplayLastMode = 1;
    int32 PendingDisplayLastX = 1600;
    int32 PendingDisplayLastY = 900;
    int32 PendingDisplayStableFrames = 0;
    float PendingDisplaySyncElapsed = 0.f;
    bool bPendingDisplayShowToast = false;
    FName PendingRebindAction = NAME_None;
    float CurrentVoiceBaseVol = 1.0f;
    float CurrentCinemaBgmBaseVol = 1.0f;
    float CurrentCinemaSfxBaseVol = 1.0f;
    float CurrentRadioStaticBaseVol = 0.f;
    float CurrentRadioStationBaseVol = 0.f;
    int32 LevelWarmupFramesRemaining = 0;
    bool bLockFovForABCapture = false;
    float KidSmoothedSmile[6] = { 0.f, 0.f, 0.f, 0.f, 0.f, 0.f };
    float KidSmoothedTense[6] = { 0.f, 0.f, 0.f, 0.f, 0.f, 0.f };

    // v3.4 Win64 Cross-Platform Media Fallback, Alt+Tab Focus & PSO Precompile Warmup Guard state
    FDelegateHandle AppActivationDelegateHandle;
    bool bAppWindowActive = true;
    FString ActiveCinemaMoviePath;
    bool bTriedCinemaElectraFallback = false;
    bool bPsoWarmupActive = false;
    float PsoWarmupElapsedSec = 0.f;
    float PsoWarmupTimeoutSec = 12.0f;
    int32 PsoSimulatedRemaining = 0;
    int32 PsoLastBatchMode = -1; // -1=Unset, 0=Fast, 1=Background
    FString PsoWarmupHintText;

    // v3.3 Phase 2 Runtime 3D Tactile Props & Directional Sonar Reply state
    bool bLastVoiceprintOpen = false;
    bool bLastPressureOpen = false;
    bool bLastCircuitOpen = false;
    FVector ActivePingReplyWorldLoc = FVector::ZeroVector;
    float PingReplySonarTimer = 0.f;
    bool bPingReplyIsLiving = false;
    bool bLastWallPingHitSurface = false;
    FString PingReplyLabel;
    float VoiceprintScrubSfxCooldown = 0.f;

    TWeakObjectPtr<AActor> V33DistCellActor;
    TWeakObjectPtr<AActor> V33DistLockBeaconClinic;
    TWeakObjectPtr<AActor> V33DistLockBeaconLift;
    TWeakObjectPtr<ULocalLightComponent> V33DistLockLightClinic;
    TWeakObjectPtr<ULocalLightComponent> V33DistLockLightLift;
    TWeakObjectPtr<USpotLightComponent> V33ClinicPathSpot;
    TWeakObjectPtr<USpotLightComponent> V33LiftPathSpot;
    float V33ClinicSpotBaseLum = 3800.f;
    float V33LiftSpotBaseLum = 3800.f;
    float V33BlackoutAnimTimer = -1.f;
    FName V33BlackoutChosenRoute = NAME_None;
    TWeakObjectPtr<AActor> V33TapeReelL;
    TWeakObjectPtr<AActor> V33TapeReelR;

    TWeakObjectPtr<AActor> V33HydFluidMain;
    TWeakObjectPtr<AActor> V33HydFluidSub;
    TWeakObjectPtr<AActor> V33HydFluidBypass;
    TWeakObjectPtr<AActor> V33HydNeedleMain;
    TWeakObjectPtr<AActor> V33HydNeedleSub;
    TWeakObjectPtr<AActor> V33HydLockBeacon;
    TWeakObjectPtr<ULocalLightComponent> V33HydLockLight;
    UPROPERTY(Transient)
    UMaterialInterface* V33MatBeaconGreen = nullptr;
    UPROPERTY(Transient)
    UMaterialInterface* V33MatBeaconOff = nullptr;
    UPROPERTY(Transient)
    UMaterialInterface* V33MatFluidGreen = nullptr;
    UPROPERTY(Transient)
    UMaterialInterface* V33MatFluidCyan = nullptr;
    UPROPERTY(Transient)
    UMaterialInterface* V33MatPropCyanGlow = nullptr;
    float V33HydVisMainMPa = 8.f;
    float V33HydVisSubMPa = 0.f;
    float V33HydVisBypassMPa = 2.f;
    bool bV33HydGreenApplied = false;

    TWeakObjectPtr<AActor> V33PwrKnives[4];
    float V33PwrKnifeAngles[4] = { 0.f, 0.f, 0.f, 0.f };
    TWeakObjectPtr<AActor> V33PwrProbe;
    TWeakObjectPtr<AActor> V33PwrProbeNeedle;
    TWeakObjectPtr<AActor> V33PwrArcSpark;
    TWeakObjectPtr<ULocalLightComponent> V33PwrArcLight;
    float V33PwrProbeX = -586.f;
    float V33PwrNeedleDeg = 42.f;
    float V33PwrArcTimer = 0.f;

    // v4.0 C4: Gamepad + Steam Deck 3C, Virtual Cursor, D-Pad Dialogue Selection & Platform Subsystem
    UPROPERTY(Transient)
    UAftertonePlatformSubsystem* PlatformSub = nullptr;
    EAftertoneInputDevice ActiveInputDevice = EAftertoneInputDevice::KeyboardMouse;
    int32 SelectedDialogueChoiceIdx = 0;
    int32 LastDialogueChoiceCount = 0;
    FVector2D VirtualCursorNormPos = FVector2D(0.5f, 0.5f);
    FVector2D LastVirtualCursorScreenPos = FVector2D::ZeroVector;
    bool bVirtualCursorLeftDown = false;
    bool bGamepadLTDown = false;
    bool bGamepadRTDown = false;
    bool bRequireLTNeutral = false;
    bool bRequireRTNeutral = false;
    bool bWasPointerUiForGamepad = false;
    bool bSuppressMouseDeviceSwitch = false;
    TSharedPtr<IInputProcessor> SlateInputDeviceMonitor;
    bool bQAOverrideGamepadSticks = false;
    FVector2D QAGamepadLeftStick = FVector2D::ZeroVector;
    FVector2D QAGamepadRightStick = FVector2D::ZeroVector;
};
