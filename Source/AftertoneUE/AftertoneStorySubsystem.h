#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "AftertoneStoryTypes.h"
#include "AftertoneStorySubsystem.generated.h"

DECLARE_MULTICAST_DELEGATE(FOnAftertoneStateChanged);
DECLARE_MULTICAST_DELEGATE_OneParam(FOnAftertoneToast, const FString& /*Message*/);
DECLARE_MULTICAST_DELEGATE_TwoParams(FOnAftertoneVoiceCue, const FString& /*VoiceAssetPath*/, const FString& /*FaceClipName*/);
DECLARE_MULTICAST_DELEGATE_OneParam(FOnAftertoneRequestInspect, EAftertoneInspectProp /*Prop*/);
DECLARE_MULTICAST_DELEGATE_OneParam(FOnAftertoneRequestTravel, FName /*TargetMapName*/);
DECLARE_MULTICAST_DELEGATE_OneParam(FOnAftertonePlayCadence, const FString& /*CadenceCode*/);
DECLARE_MULTICAST_DELEGATE_OneParam(FOnAftertonePlaySfx, const FString& /*SfxAssetPath*/);
DECLARE_MULTICAST_DELEGATE_TwoParams(FOnAftertoneLampFlash, bool /*bLongFlash*/, bool /*bReplyDoubleFlash*/);
DECLARE_MULTICAST_DELEGATE_OneParam(FOnAftertoneEndingStarted, const FAftertoneEndingReport& /*Ending*/);
DECLARE_MULTICAST_DELEGATE(FOnAftertoneTapeSpin);
DECLARE_MULTICAST_DELEGATE(FOnAftertoneStopVoice);
DECLARE_MULTICAST_DELEGATE_OneParam(FOnAftertoneValveTurned, int32 /*ValveIdx*/);
DECLARE_MULTICAST_DELEGATE_OneParam(FOnAftertoneVentTeleport, bool /*bEnteringVent*/);
DECLARE_MULTICAST_DELEGATE_OneParam(FOnAftertoneDockAimed, FName /*DockTarget*/);
DECLARE_MULTICAST_DELEGATE_OneParam(FOnAftertoneMajorDecision, FName /*DecisionId*/);
DECLARE_MULTICAST_DELEGATE_ThreeParams(FOnAftertoneAcousticEcho, const FString& /*Title*/, const FString& /*Quote*/, const FString& /*SfxPath*/);
DECLARE_MULTICAST_DELEGATE_OneParam(FOnAftertoneNurseryKnockBeat, int32 /*BeatCount*/);
DECLARE_MULTICAST_DELEGATE_OneParam(FOnAftertoneChildRollCallMatched, int32 /*ChildIdx*/);
DECLARE_MULTICAST_DELEGATE(FOnAftertoneCircuitOverloadTrip);
DECLARE_MULTICAST_DELEGATE_TwoParams(FOnAftertoneCircuitProbeLug, int32 /*LugIdx*/, bool /*bFaultArc*/);

UCLASS()
class UAftertoneStorySubsystem : public UGameInstanceSubsystem
{
    GENERATED_BODY()

public:
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;

    // Core story state
    FName GetCurrentRoom() const { return CurrentRoom; }
    void SetCurrentRoom(FName NewRoom);
    FString GetCurrentRoomDisplayName() const;
    FName GetRoute() const { return Route; }
    FName GetChannel() const { return Channel; }
    FName GetBoardedMode() const { return BoardedMode; }
    void SetBoardedMode(FName NewMode) { BoardedMode = NewMode; }
    FName GetSentMode() const { return SentMode; }
    bool HasFlag(FName Flag) const { return Flags.Contains(Flag); }
    void SetFlag(FName Flag);

    bool IsRecLampOn() const { return bRecLampOn; }
    void SetRecLampOn(bool bNewOn);
    bool ToggleRecLamp();

    EAftertoneEarpieceMode GetEarpieceMode() const { return EarpieceMode; }
    EAftertoneEarpieceMode ToggleEarpieceMode();

    bool IsPassTapePressed() const { return bPassTapePressed; }
    bool IsChartCarbonLifted() const { return bChartCarbonLifted; }
    bool IsManifestCarbonLifted() const { return bManifestCarbonLifted; }
    bool HasPlayedOpening() const { return bOpeningPlayed; }
    void MarkOpeningPlayed() { bOpeningPlayed = true; }

    FName ConsumePendingSpawnTag();
    void SetPendingSpawnTag(FName Tag) { PendingSpawnTag = Tag; }
    FName ConsumePendingRestoreRoom();
    void SetPendingRestoreRoom(FName RoomId) { PendingRestoreRoom = RoomId; }
    bool ConsumePendingCrossMapLoad();
    void SetPendingCrossMapLoad(bool bPending) { bPendingCrossMapLoad = bPending; }
    bool StageCrossMapLoadFromDisk(FName OriginMap, FName OriginRoom, FName& OutRoom, FString* OutError = nullptr);
    bool HasStagedCrossMapSave() const { return bHasStagedSaveSnapshot; }
    FName GetStagedCrossMapRoom() const { return bHasStagedSaveSnapshot ? StagedSaveSnapshot.Room : NAME_None; }
    FName GetStagedOriginMap() const { return StagedOriginMap; }
    FName GetStagedOriginRoom() const { return StagedOriginRoom; }
    bool CommitStagedCrossMapLoad(FName ExpectedRoom, FString* OutError = nullptr, bool bBroadcastAfterLoad = false);
    void ClearStagedCrossMapLoad();
    void SetPendingOriginRollbackRoom(FName RoomId) { PendingOriginRollbackRoom = RoomId; }
    FName ConsumePendingOriginRollbackRoom();
    void SetPendingStartupToast(const FString& Msg) { PendingStartupToast = Msg; }
    FString ConsumePendingStartupToast();
    bool IsKnownRoom(FName RoomId) const;
    bool ValidateSaveFileOnDisk(FName& OutRoom, FString* OutError = nullptr) const;
    void BroadcastRestoredState() { OnStateChanged.Broadcast(); }
    void ReconcileCorrectionCopy(bool bSilent = false);
    void CancelActiveHoldInputs();
    void RefreshLocalizedState();

    // Standalone level editor launch defaults
    void EnsureStandaloneClinicDefaults();
    void EnsureStandaloneMedicalDefaults();
    void EnsureStandaloneRelayDefaults();

    const TArray<FAftertoneJournalEntry>& GetJournal() const { return Journal; }
    const FAftertoneDialogueCard& GetActiveDialogue() const { return ActiveDialogue; }
    bool HasActiveDialogue() const { return ActiveDialogue.bActive; }
    bool IsBlockingDialogueActive() const { return ActiveDialogue.bActive && (!ActiveDialogue.bNonBlocking || ActiveDialogue.Choices.Num() > 0); }
    bool IsNonBlockingDialogueActive() const { return ActiveDialogue.bActive && ActiveDialogue.bNonBlocking && ActiveDialogue.Choices.Num() == 0; }

    // All Industrial Puzzle Consoles & Ending State
    const FAftertoneDuplexState& GetDuplexState() const { return Duplex; }
    const FAftertoneVoiceprintState& GetVoiceprintState() const { return Voiceprint; }
    const FAftertonePressureState& GetPressureState() const { return Pressure; }
    const FAftertoneResonanceState& GetResonanceState() const { return Resonance; }
    const FAftertoneLampState& GetLampState() const { return Lamp; }
    const FAftertoneCircuitState& GetCircuitState() const { return Circuit; }
    const FAftertoneSignalState& GetSignalState() const { return Signal; }
    const FAftertonePipeState& GetPipeState() const { return Pipe; }
    const FAftertoneTapeEditState& GetTapeEditState() const { return TapeEdit; }
    const FAftertoneOrbitDockState& GetOrbitDockState() const { return OrbitDock; }
    const FAftertoneDeductionState& GetDeductionState() const { return Deduction; }
    const FAftertoneMorseLampState& GetMorseLampState() const { return MorseLamp; }
    const FAftertoneEndingReport& GetEndingReport() const { return Ending; }
    const TSet<FName>& GetUnlockedEndings() const { return UnlockedEndings; }
    const TSet<FName>& GetUnlockedAcoustics() const { return UnlockedAcoustics; }
    static const TArray<FAftertoneAcousticSignatureDef>& GetAcousticArchiveCatalog();
    bool HasAcousticInCurrentVoyage(FName SignatureId) const;
    bool HasAcousticInArchive(FName SignatureId) const { return UnlockedAcoustics.Contains(SignatureId); }
    bool DiscoverAcousticSignature(FName SignatureId);
    void ReplayAcousticEcho(FName SignatureId);
    int32 GetVoyageAcousticCount() const;
    bool HasAnnouncedRoomBanner(FName RoomId) const { return AnnouncedBannerRooms.Contains(RoomId); }
    void MarkRoomBannerAnnounced(FName RoomId) { if (!RoomId.IsNone()) AnnouncedBannerRooms.Add(RoomId); }

    bool IsDuplexOpen() const { return Duplex.bOpen; }
    bool IsVoiceprintOpen() const { return Voiceprint.bOpen; }
    bool IsPressureOpen() const { return Pressure.bOpen; }
    bool IsResonanceOpen() const { return Resonance.bOpen; }
    bool IsLampOpen() const { return Lamp.bOpen; }
    bool IsCircuitOpen() const { return Circuit.bOpen; }
    bool IsSignalOpen() const { return Signal.bOpen; }
    bool IsPipeOpen() const { return Pipe.bOpen; }
    bool IsTapeEditOpen() const { return TapeEdit.bOpen; }
    bool IsOrbitDockOpen() const { return OrbitDock.bOpen; }
    bool IsDeductionOpen() const { return Deduction.bOpen; }
    bool IsMorseLampOpen() const { return MorseLamp.bOpen; }
    bool IsDirect3DKnockActive() const { return (Resonance.bOpen && Resonance.bManualKnockStage && !Resonance.bSolved) || (Pipe.bOpen && Pipe.bGasSafeLocked && !Pipe.bSolved); }
    bool IsDirect3DMorseActive() const { return (MorseLamp.bOpen && !MorseLamp.bSolved) || (Lamp.bOpen && !Lamp.bSolved); }
    bool IsDirect3DInteractiveConsoleOpen() const { return IsDirect3DKnockActive() || IsDirect3DMorseActive(); }
    bool IsAnyConsoleOpen() const { return Duplex.bOpen || Voiceprint.bOpen || Pressure.bOpen || Resonance.bOpen || Lamp.bOpen || Circuit.bOpen || Signal.bOpen || Pipe.bOpen || TapeEdit.bOpen || OrbitDock.bOpen || Deduction.bOpen || MorseLamp.bOpen; }
    bool IsPointerConsoleOpen() const { return IsAnyConsoleOpen() && !IsDirect3DInteractiveConsoleOpen(); }
    bool IsCircuitBreakerArmed() const { return Circuit.bBreakerArmed && !HasFlag(TEXT("circuit")); }
    bool IsEndingActive() const { return Ending.bActive; }
    void CloseAllConsoles();

    // V2.0 Live 3D World States (Pump Steam Valves, A2 Depressurization Countdown & Vent Tunnel)
    bool IsPumpValveFixed(int32 ValveIdx) const { return (PumpLeaksFixedMask & (1 << ValveIdx)) != 0; }
    bool AreAllPumpLeaksFixed() const { return (PumpLeaksFixedMask & 0x5) == 0x5; }
    void InteractPumpValve(int32 ValveIdx);
    bool IsInsideVentTunnel() const { return bInsideVentTunnel; }
    void SetInsideVentTunnel(bool bInVent);
    bool IsDepressurizeActive() const { return bDepressurizeActive && !HasFlag(TEXT("resonance")); }
    float GetDepressurizeTimer() const { return DepressurizeTimer; }
    void TickV20RealtimeSystems(float DeltaSeconds);

    FString GetMissionText() const;
    FString GetCurrentObjective() const;
    FString BuildPeopleSummary() const;

    // Recording & interaction flow (All 10 Rooms)
    void RecordJournal(FName Id, const FString& Title, const FString& Text);
    void MarkCenYaoAwakened();
    void TriggerInteract(FName InteractId);
    void SelectChoice(FName ChoiceId);
    void CommitArmedDecision(FName ChoiceId);
    void DismissDialogue(bool bForceCloseChoices = false);

    // v3.1: UV 365nm forensic clues, 00:17 contradiction board, copper-seal rubbing & world toys (all persisted via Flags -> Save v5 untouched)
    bool DiscoverUvClue(FName ClueId);
    static FString GetUvClueTitle(FName ClueId);
    bool IsDeduceCardAvailable(FName CardId) const;
    FName TryDeducePair(FName CardA, FName CardB);
    int32 GetSolvedDeduceCount() const;
    void CommitCopperSealRubbing();
    void TriggerWorldToyNote(FName NoteId);
    void ShowFloatingNote(const FString& Speaker, const FString& Title, const FString& Body, float AutoDismissSec = 7.5f);

    // 1. COM/02 Buoy Duplex Console
    void OpenDuplexConsole();
    void CloseDuplexConsole();
    void DuplexToggleMute();
    void DuplexSendCall(const FString& Cadence);
    void DuplexListenLine(int32 LineIndex);
    void DuplexVerifyLine(int32 LineIndex);
    void DuplexHint();
    FString GetDuplexLineResponse(int32 LineIndex, const FString& Call) const;

    // 1B. v3.3 Dual-Track Voiceprint Overlay Aligner (Act 1 Quarters Tape vs Broadcast Breath)
    void OpenVoiceprintConsole();
    void CloseVoiceprintConsole();
    void VoiceprintSampleBroadcast();
    void VoiceprintSetOffset(float NewOffsetMs, bool bBroadcast = false);
    void VoiceprintShiftOffset(float DeltaMs, bool bBroadcast = false);
    void VoiceprintCommitMatch();
    float ComputeVoiceprintCoherence(float OffsetMs) const;

    // 2. HYD/04 Boyle's Law Asymmetric Volume & N2 Booster Equalization (Pumps - V2.0 + v3.3 UV Bypass)
    void OpenPressureConsole();
    void ClosePressureConsole();
    void PressureToggleBypassValve();
    void PressureDrainBypassTank();
    void PressureRecoverBypass();
    void PressureInjectN2();
    void PressureEqualizeBoyle();
    void PressureEngineerBypassSolve();
    void PressureTransfer(float DeltaMPa);
    void PressureReset();
    void PressureHint();

    // 3. ACU/12 Acoustic Coupler CRT + Manual SSSL Knock Console (Seventh Nursery)
    void OpenResonanceConsole();
    void CloseResonanceConsole();
    void ResonanceStepCycles(int32 Delta);
    void ResonanceStepPhase(int32 Delta);
    void ResonanceAudition(bool bReference);
    void ResonanceLockChannel();
    void ResonanceKnockPress(int32 InputSource = 0);
    void ResonanceKnockRelease(int32 InputSource = 0);
    void ResonanceTapKnock(bool bLong);
    void ResonanceClearKnock();
    void ResonanceHint();
    void GetResonanceTarget(int32 ChannelIdx, int32& OutCycles, int32& OutPhase) const;

    // 4. SIG/10 Brass Manual Signal Lamp Console (Escape Pod Bay - Pure 3D Direct Morse + Legacy API)
    void OpenLampConsole();
    void CloseLampConsole();
    void LampShutterPress(int32 InputSource = 0);
    void LampShutterRelease(int32 InputSource = 0);
    void LampAddBeat(bool bLong);
    void LampUndoBeat();
    void LampTransmit();
    void LampHint();

    // 5. PWR/06 48V / 30A Ohm's Law & Megohmmeter Load-Shedding Console (M4 Lift - V2.0 + Phase 1B 3D Breaker Throw)
    void OpenCircuitConsole();
    void CloseCircuitConsole();
    void CircuitProbeFeed(int32 FeedIndex);
    void CircuitIsolateSelected();
    void CircuitToggleLoad(int32 LoadIndex);
    void CircuitArmPhysicalBreaker();
    void CircuitEnergizePhysical();
    void CircuitEnergize();
    void CircuitHint();
    int32 GetCircuitBusLoad(int32 BusIndex) const;
    float GetCircuitTotalWatts() const;
    float GetCircuitTotalAmps() const;

    // 6. RF/17 Outer-Ring Dual-Baseline Direction Finder Console (Outer Antenna)
    void OpenSignalConsole();
    void CloseSignalConsole();
    void SignalSelectStation(int32 StationIndex);
    void SignalStepAngle(int32 DeltaDeg);
    void SignalSampleBearing();
    void SignalSelectContact(int32 ContactIndex);
    void SignalVerifyUplink();
    void SignalHint();
    float GetSignalPower(int32 StationIndex, int32 AngleDeg) const;
    float GetContactBearing(int32 StationIndex, int32 ContactIndex) const;
    int32 GetMatchedContact(int32 StationIndex, int32 AngleDeg) const;
    float GetActiveDishYawDeg() const;

    // 7. ECLSS-07 A2 Space Life-Support Gas Mixing (Continuous Hold Valves + Legacy API) + Pure 3D Rhythm Door-Knock
    void OpenPipeConsole();
    void ClosePipeConsole();
    void PipeAdjustO2(float DeltaKPa);
    void PipeAdjustN2(float DeltaKPa);
    void PipeSetGasValveHold(int32 ValveType); // 0=None, 1=O2-, 2=O2+, 3=N2+, 4=N2-
    void PipeToggleScrubber();
    void PipeCommitPressurize();
    void PipeKnockPress(int32 InputSource = 0);
    void PipeKnockRelease(int32 InputSource = 0);
    void PipeTapBeatDirect(bool bLong);
    void PipeClearKnock();
    void PipeHint();
    float GetPipeTotalKPa() const { return Pipe.O2kPa + Pipe.N2kPa + Pipe.CO2kPa; }
    float GetPipeO2Pct() const { const float T = FMath::Max(1.f, GetPipeTotalKPa()); return (Pipe.O2kPa / T) * 100.f; }
    float GetPipeCO2Pct() const { const float T = FMath::Max(1.f, GetPipeTotalKPa()); return (Pipe.CO2kPa / T) * 100.f; }

    // 8. MAG/09 B1 Real-Time 16-Second Scrolling Tape Redaction & Hold-to-Degauss (Zero-Wait Phase 1A)
    void OpenTapeEditConsole();
    void CloseTapeEditConsole();
    void TapeEditStartTransport();
    void TapeEditStartRedactRun();
    void TapeEditRetryChildren();
    void TapeEditToggleFastForward();
    void TapeEditCommitIntactFast();
    void TapeEditRewind();
    void TapeEditSetDegaussHeld(bool bHeld, int32 InputSource = 0);
    void TapeEditSelectTrack(int32 TrackIdx);
    void TapeEditToggleRedact(int32 TrackIdx);
    void TapeEditCommit();
    void TapeEditHint();

    // 9. CX-NAV B2 Kepler Orbital Mechanics Rendezvous (Retrograde/Prograde + Live 3D Ship Approach) (V2.0)
    void OpenOrbitDockConsole();
    void CloseOrbitDockConsole();
    void TickOrbitDock(float DeltaSeconds);
    void OrbitDockRetrograde();
    void OrbitDockPrograde();
    void OrbitDockFineTrim();
    void OrbitDockConfirmLock();
    void OrbitDockHint();

    // 10. NUR-07 A1 Obra-Dinn-Style Nursery Identification, 3D Roll-Call & Sling Weight Balance Deduction (V2.0 + Phase 2 A2)
    void OpenDeductionConsole();
    void CloseDeductionConsole();
    void DeductionCallChildIn3D(int32 ChildIdx);
    int32 GetDeductionFieldCallName(int32 ChildIdx) const;
    static FString GetChildShortName(int32 NameIdx);
    void DeductionCycleId(int32 QuestionIdx);
    void DeductionCycleKidGroup(int32 KidIdx);
    void DeductionSetStateDirect(int32 Q0, int32 Q1, int32 Q2, const TArray<int32>& Groups);
    void DeductionSubmitVerify();
    void DeductionHint();
    int32 GetDeductionGroupWeight(int32 GroupIdx) const;

    // 11. MORSE-270 B2 Live 3D Window Brass Signal Lamp Handshake (V2.0)
    void OpenMorseLampConsole();
    void CloseMorseLampConsole();
    void MorseLampPress(int32 InputSource = 0);
    void MorseLampRelease(int32 InputSource = 0);
    void MorseLampTapDirect(bool bLong);
    void MorseLampClear();
    void MorseLampHint();

    // Ending film, arrival report & cross-run 7-ending collection gallery + v3.3 Timeline Branch Select
    void FinishEndingFilm();
    void StartNewVoyageFromEnding();
    void RequestReturnToTitleScreen();
    bool HasFullEvidenceConfrontationUnlocked() const;
    bool JumpToTimelineBranch(FName BranchId);
    FName ConsumePendingBranchJump();
    void UnlockEndingInMemoryForQA(FName EndingId);

    // Title screen session flow & save inspection
    bool HasDismissedTitleScreen() const { return bTitleScreenDismissed; }
    void MarkTitleScreenDismissed() { bTitleScreenDismissed = true; }
    bool HasSaveFileOnDisk() const;
    FString GetSaveSummaryText() const;
    static FString GetRoomDisplayNameForId(FName RoomId);

    // 3D prop inspect callbacks
    void OnPassTapePressed();
    void OnChartCarbonLifted();
    void OnManifestCarbonLifted();
    void OnTowlineInspected();
    void OnRosterInspected();

    // Persistence (Saved/SaveGames/aftertone_slot0.json + aftertone_endings.json)
    bool SaveToDisk(FString* OutError = nullptr) const;
    FString GetResolvedSaveFilePath() const { return GetSaveFilePath(); }
    bool LoadFromDisk(FString* OutError = nullptr, bool bBroadcastAfterLoad = true, FName ExpectedRoom = NAME_None);
    void ResetNewVoyage();

    // v4.0 C4: Platform achievement trigger bridge (UAftertonePlatformSubsystem)
    bool UnlockPlatformAchievement(FName AchievementId);
    void SyncPlatformAchievements();

    // Automated CLI Walkthrough Director state (only active when launched with -Walkthrough=<id>)
    bool IsWalkthroughActive() const { return !WalkthroughId.IsNone(); }
    FName GetWalkthroughId() const { return WalkthroughId; }
    FString GetWalkthroughOutDir() const { return WalkthroughOutDir; }
    int32 GetWalkthroughPhase() const { return WalkthroughPhase; }
    void SetWalkthroughPhase(int32 NewPhase) { WalkthroughPhase = NewPhase; }
    int32 ConsumeWalkthroughFrameIndex() { return WalkthroughFrameIndex++; }
    int32 GetWalkthroughFrameIndex() const { return WalkthroughFrameIndex; }
    int32 GetWalkthroughEndingCutFrame() const { return WalkthroughEndingCutFrame; }
    void MarkWalkthroughEndingCut(const FString& MovieName);
    void LogWalkthroughAudio(const FString& AssetPath, float Gain = 0.9f);
    void LogWalkthroughRoom(FName RoomId);
    void FlushWalkthroughMeta(const FString& StatusOverride = TEXT("running"), const FString& FailureReason = TEXT("")) const;
    void PrepareWalkthroughBranchState(FName BranchId);

    FOnAftertoneStateChanged OnStateChanged;
    FOnAftertoneToast OnToast;
    FOnAftertoneVoiceCue OnVoiceCue;
    FOnAftertoneRequestInspect OnRequestInspect;
    FOnAftertoneRequestTravel OnRequestTravel;
    FOnAftertonePlayCadence OnPlayCadence;
    FOnAftertonePlaySfx OnPlaySfx;
    FOnAftertoneLampFlash OnLampFlash;
    FOnAftertoneEndingStarted OnEndingStarted;
    FOnAftertoneTapeSpin OnTapeSpin;
    FOnAftertoneStopVoice OnStopVoice;
    FOnAftertoneValveTurned OnValveTurned;
    FOnAftertoneVentTeleport OnVentTeleport;
    FOnAftertoneDockAimed OnDockAimed;
    FOnAftertoneMajorDecision OnMajorDecision;
    FOnAftertoneAcousticEcho OnAcousticEcho;
    FOnAftertoneNurseryKnockBeat OnNurseryKnockBeat;
    FOnAftertoneChildRollCallMatched OnChildRollCallMatched;
    FOnAftertoneCircuitOverloadTrip OnCircuitOverloadTrip;
    FOnAftertoneCircuitProbeLug OnCircuitProbeLug;

private:
    void ExecuteChoiceLogic(FName ChoiceId);
    void ShowCard(const FAftertoneDialogueCard& Card);
    void NotifyToast(const FString& Message);
    void CheckPressureSolved();
    void ResetTransientPuzzleStates();
    FAftertoneEndingReport ComputeEndingReport() const;
    void LoadUnlockedEndings();
    bool SaveUnlockedEndings() const;
    void LoadUnlockedAcoustics();
    bool SaveUnlockedAcoustics() const;
    FString GetSaveFilePath() const;
    FString GetEndingsFilePath() const;
    FString GetAcousticsFilePath() const;

    struct FParsedAftertoneSave
    {
        FName Room = NAME_None;
        FName Route = NAME_None;
        FName Channel = NAME_None;
        FName BoardedMode = NAME_None;
        FName SentMode = NAME_None;
        bool bRecLampOn = true;
        EAftertoneEarpieceMode EarpieceMode = EAftertoneEarpieceMode::Radio;
        bool bPassTapePressed = false;
        bool bChartCarbonLifted = false;
        bool bManifestCarbonLifted = false;
        bool bOpeningPlayed = false;
        TSet<FName> Flags;
        TArray<FAftertoneJournalEntry> Journal;
        bool bHasValveMask = false;
        int32 ValveMask = 0;
        bool bHasDepress = false;
        bool bDepressActive = false;
        bool bHasDepressTimer = false;
        double DepressTimer = 90.0;
        bool bHasInsideVentTunnel = false;
        bool bInsideVentTunnel = false;

        // v3.3 strictly optional in-progress puzzle state fields (100% backward compatible with v1..v5 saves)
        bool bHasVoiceprintOffset = false;
        float VoiceprintOffsetMs = -420.0f;

        bool bHasHydState = false;
        bool bHydBypassLeakOpen = true;
        float HydMainMPa = 8.0f;
        float HydSubMPa = 0.0f;
        float HydBypassMPa = 2.0f;
        int32 HydN2ChargesLeft = 2;

        bool bHasPwrState = false;
        bool bPwrFaultCut = false;
        bool bPwrBreakerArmed = false;
        int32 PwrSelectedFeed = -1;
        int32 PwrProbedMask = 0;
        TArray<int32> PwrBusAssign;
    };
    bool ParseSaveFileOnDisk(FParsedAftertoneSave& Out, FString* OutError = nullptr) const;
    void CommitParsedSaveSnapshot(const FParsedAftertoneSave& Parsed, bool bBroadcastAfterLoad);

    FName CurrentRoom = TEXT("dock");
    FName Route = NAME_None;
    FName Channel = NAME_None;
    FName BoardedMode = NAME_None;
    FName SentMode = NAME_None; // "public", "redact", "nurseryAim", "wellAim"
    FName PendingSpawnTag = NAME_None;
    FName PendingRestoreRoom = NAME_None;
    FName PendingOriginRollbackRoom = NAME_None;
    FName PendingBranchJumpId = NAME_None;
    FString PendingStartupToast;
    bool bPendingCrossMapLoad = false;
    bool bHasStagedSaveSnapshot = false;
    FParsedAftertoneSave StagedSaveSnapshot;
    FName StagedOriginMap = NAME_None;
    FName StagedOriginRoom = NAME_None;
    int32 PipeHoldSource = 0;      // 0=None, 1=Keyboard, 2=Mouse
    int32 ResonanceHoldSource = 0; // 0=None, 1=Keyboard, 2=Mouse
    int32 LampHoldSource = 0;      // 0=None, 1=Keyboard, 2=Mouse
    int32 MorseHoldSource = 0;     // 0=None, 1=Keyboard, 2=Mouse
    int32 TapeDegaussSource = 0;   // 0=None, 1=Keyboard, 2=Mouse
    float PipeGasSfxCooldown = 0.f;
    float NonBlockingDialogueTimer = 0.f;
    TSet<FName> Flags;
    TSet<FName> VisitedRooms;
    TSet<FName> AnnouncedBannerRooms;
    TSet<FName> UnlockedEndings;
    TSet<FName> UnlockedAcoustics;
    TArray<FAftertoneJournalEntry> Journal;
    FAftertoneDialogueCard ActiveDialogue;

    FAftertoneDuplexState Duplex;
    FAftertoneVoiceprintState Voiceprint;
    FAftertonePressureState Pressure;
    FAftertoneResonanceState Resonance;
    FAftertoneLampState Lamp;
    FAftertoneCircuitState Circuit;
    FAftertoneSignalState Signal;
    FAftertonePipeState Pipe;
    FAftertoneTapeEditState TapeEdit;
    FAftertoneOrbitDockState OrbitDock;
    FAftertoneDeductionState Deduction;
    FAftertoneMorseLampState MorseLamp;
    FAftertoneEndingReport Ending;

    int32 PumpLeaksFixedMask = 0; // bit 0 = valve_0 (NW), bit 2 = valve_2 (SE)
    bool bInsideVentTunnel = false;
    bool bDepressurizeActive = false;
    float DepressurizeTimer = 90.0f;

    bool bRecLampOn = true;
    EAftertoneEarpieceMode EarpieceMode = EAftertoneEarpieceMode::Radio;
    bool bPassTapePressed = false;
    bool bChartCarbonLifted = false;
    bool bManifestCarbonLifted = false;
    bool bOpeningPlayed = false;
    bool bTitleScreenDismissed = false;

    // CLI Walkthrough Director persistent fields (survive OpenLevel)
    FName WalkthroughId = NAME_None;
    FString WalkthroughOutDir;
    int32 WalkthroughPhase = 0;
    int32 WalkthroughFrameIndex = 0;
    int32 WalkthroughEndingCutFrame = -1;
    FString WalkthroughEndingMovie;
    TArray<FString> WalkthroughAudioJsonLines;
    TArray<FString> WalkthroughRoomJsonLines;
};
