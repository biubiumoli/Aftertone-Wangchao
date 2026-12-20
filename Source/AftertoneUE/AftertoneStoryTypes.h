#pragma once

#include "CoreMinimal.h"
#include "AftertoneStoryTypes.generated.h"

UENUM(BlueprintType)
enum class EAftertoneInputDevice : uint8
{
    KeyboardMouse UMETA(DisplayName = "KeyboardMouse"),
    Gamepad UMETA(DisplayName = "Gamepad")
};

UENUM(BlueprintType)
enum class EAftertoneEarpieceMode : uint8
{
    Radio UMETA(DisplayName = "Radio"),
    ContactMic UMETA(DisplayName = "ContactMic")
};

UENUM(BlueprintType)
enum class EAftertoneInspectProp : uint8
{
    None UMETA(DisplayName = "None"),
    OldPass UMETA(DisplayName = "OldPass"),
    MedicalChart UMETA(DisplayName = "MedicalChart"),
    Towline UMETA(DisplayName = "Towline"),
    HeightRoster UMETA(DisplayName = "HeightRoster"),
    CargoManifest UMETA(DisplayName = "CargoManifest"),
    CopperSeal UMETA(DisplayName = "CopperSeal")
};

USTRUCT(BlueprintType)
struct FAftertoneDialogueChoice
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    FName Id = NAME_None;

    UPROPERTY(BlueprintReadOnly)
    FString Label;

    UPROPERTY(BlueprintReadOnly)
    FString Detail;

    UPROPERTY(BlueprintReadOnly)
    FString HotkeyHint;
};

USTRUCT(BlueprintType)
struct FAftertoneDialogueCard
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    bool bActive = false;

    UPROPERTY(BlueprintReadOnly)
    FString Speaker;

    UPROPERTY(BlueprintReadOnly)
    FString Title;

    UPROPERTY(BlueprintReadOnly)
    FString Body;

    UPROPERTY(BlueprintReadOnly)
    FString VoiceAssetPath;

    UPROPERTY(BlueprintReadOnly)
    FString FaceClipName;

    UPROPERTY(BlueprintReadOnly)
    bool bWaitingForRecLampToggle = false;

    // Phase 1C S4: Firewatch-style non-blocking floating commentary (keeps WASD + camera + [Q]/[F] free!)
    UPROPERTY(BlueprintReadOnly)
    bool bNonBlocking = false;

    UPROPERTY(BlueprintReadOnly)
    float AutoDismissSec = 0.f;

    UPROPERTY(BlueprintReadOnly)
    TArray<FAftertoneDialogueChoice> Choices;
};

USTRUCT(BlueprintType)
struct FAftertoneJournalEntry
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    FName Id = NAME_None;

    UPROPERTY(BlueprintReadOnly)
    FString Title;

    UPROPERTY(BlueprintReadOnly)
    FString Text;

    UPROPERTY(BlueprintReadOnly)
    FName RoomId = TEXT("dock");
};

// COM/02 Buoy Duplex Console puzzle (Act 1 Dock)
USTRUCT(BlueprintType)
struct FAftertoneDuplexState
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    bool bOpen = false;

    UPROPERTY(BlueprintReadOnly)
    bool bMuted = false;

    UPROPERTY(BlueprintReadOnly)
    int32 LiveLine = 1;

    UPROPERTY(BlueprintReadOnly)
    TArray<FString> CallsSent;

    UPROPERTY(BlueprintReadOnly)
    FString StatusText;

    UPROPERTY(BlueprintReadOnly)
    bool bWarn = false;

    UPROPERTY(BlueprintReadOnly)
    bool bSolved = false;
};

// v3.3: Act 1 Quarters Dual-Track Voiceprint Overlay Aligner (Rehearsal Tape vs COM/02 Broadcast)
USTRUCT(BlueprintType)
struct FAftertoneVoiceprintState
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    bool bOpen = false;

    UPROPERTY(BlueprintReadOnly)
    bool bSolved = false;

    UPROPERTY(BlueprintReadOnly)
    bool bHasBroadcastSample = false;

    // Track B rehearsal tape offset relative to Track A broadcast (-600..+600 ms; target lock = 0 +- 35 ms)
    UPROPERTY(BlueprintReadOnly)
    float OffsetMs = -420.0f;

    UPROPERTY(BlueprintReadOnly)
    float MatchCoherence = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    FString StatusText;

    UPROPERTY(BlueprintReadOnly)
    bool bWarn = false;
};

// HYD/04 Hydropneumatic Accumulator (N2 Back-Pressure Interlock) — Boyle's Law Equalization Console (M3 Pumps)
USTRUCT(BlueprintType)
struct FAftertonePressureState
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    bool bOpen = false;

    UPROPERTY(BlueprintReadOnly)
    bool bSolved = false;

    UPROPERTY(BlueprintReadOnly)
    bool bBypassLeakOpen = true;

    // V_A = 20 L, V_B = 60 L, Bypass = 20 L (initially 2.0 MPa = 40 MPa*L recoverable!)
    // Total required gas mass for 4.0 MPa across (20+60)=80 L is 320 MPa*L!
    UPROPERTY(BlueprintReadOnly)
    float MainMPa = 8.0f;

    UPROPERTY(BlueprintReadOnly)
    float SubMPa = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    float BypassMPa = 2.0f;

    UPROPERTY(BlueprintReadOnly)
    int32 N2ChargesLeft = 2;

    UPROPERTY(BlueprintReadOnly)
    FString StatusText;

    UPROPERTY(BlueprintReadOnly)
    bool bWarn = false;
};

// ACU/12 Acoustic Coupler CRT + Manual SSSL Knock Console (M3 Seventh Nursery)
USTRUCT(BlueprintType)
struct FAftertoneResonanceState
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    bool bOpen = false;

    UPROPERTY(BlueprintReadOnly)
    bool bSolved = false;

    // 0 = Ch1 (target cycles=4, phase=3), 1 = Ch2 (target cycles=6, phase=5)
    UPROPERTY(BlueprintReadOnly)
    int32 ChannelIndex = 0;

    UPROPERTY(BlueprintReadOnly)
    int32 Cycles = 2;

    UPROPERTY(BlueprintReadOnly)
    int32 Phase = 0;

    // Stage 2: Pure 3D Direct Door-Knock reply ("SSSL") with live hold timing & 3-beat progression
    UPROPERTY(BlueprintReadOnly)
    bool bManualKnockStage = false;

    UPROPERTY(BlueprintReadOnly)
    bool bKnockHolding = false;

    UPROPERTY(BlueprintReadOnly)
    float KnockHoldSec = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    int32 KnockStageHint = 0;

    UPROPERTY(BlueprintReadOnly)
    FString KnockInput;

    UPROPERTY(BlueprintReadOnly)
    FString StatusText;

    UPROPERTY(BlueprintReadOnly)
    bool bWarn = false;
};

// SIG/10 Brass Manual Signal Lamp Console (M3 Escape Pod Bay)
USTRUCT(BlueprintType)
struct FAftertoneLampState
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    bool bOpen = false;

    UPROPERTY(BlueprintReadOnly)
    bool bSolved = false;

    UPROPERTY(BlueprintReadOnly)
    bool bHoldingShutter = false;

    UPROPERTY(BlueprintReadOnly)
    float HoldSec = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    FString CodeInput;

    UPROPERTY(BlueprintReadOnly)
    FString StatusText;

    UPROPERTY(BlueprintReadOnly)
    bool bWarn = false;
};

// PWR/06 Cargo Lift 48V / 30A Ohm's Law & Megohmmeter Load-Shedding Console (M4 Lift - V2.0)
USTRUCT(BlueprintType)
struct FAftertoneCircuitState
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    bool bOpen = false;

    UPROPERTY(BlueprintReadOnly)
    bool bSolved = false;

    UPROPERTY(BlueprintReadOnly)
    bool bFaultCut = false;

    // Phase 1B S2: Load balanced in UI -> closed console & armed physical 1.5s 3D 48V main breaker throw!
    UPROPERTY(BlueprintReadOnly)
    bool bBreakerArmed = false;

    UPROPERTY(BlueprintReadOnly)
    int32 SelectedFeed = -1;

    UPROPERTY(BlueprintReadOnly)
    int32 ProbedMask = 0;

    // V2.0: 48V DC Bus (Max 30.0 A = 1440 W). 4 loads: 1 = ON, 0 = OFF
    // [0]=L-01 Lift Motor 960W(20A, req), [1]=L-02 Rail Lock 240W(5A, req), [2]=L-03 Shaft Fan 384W(8A), [3]=L-04 Defrost 432W(9A)
    UPROPERTY(BlueprintReadOnly)
    TArray<int32> BusAssign;

    UPROPERTY(BlueprintReadOnly)
    FString StatusText;

    UPROPERTY(BlueprintReadOnly)
    bool bWarn = false;

    FAftertoneCircuitState()
    {
        // All 4 loads start ON = 2016W / 48V = 42.0A (Overload > 30.0A!)
        BusAssign = { 1, 1, 1, 1 };
    }
};

// RF/17 Outer-Ring Dual-Baseline Direction Finder Console (M4 Antenna - mirrors puzzles.js 'signal')
USTRUCT(BlueprintType)
struct FAftertoneSignalState
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    bool bOpen = false;

    UPROPERTY(BlueprintReadOnly)
    bool bSolved = false;

    UPROPERTY(BlueprintReadOnly)
    int32 ActiveStation = 0;

    UPROPERTY(BlueprintReadOnly)
    int32 AngleA = 0;

    UPROPERTY(BlueprintReadOnly)
    int32 AngleB = 0;

    UPROPERTY(BlueprintReadOnly)
    bool bLoggedA = false;

    UPROPERTY(BlueprintReadOnly)
    bool bLoggedB = false;

    UPROPERTY(BlueprintReadOnly)
    int32 LoggedAngleA = 0;

    UPROPERTY(BlueprintReadOnly)
    int32 LoggedAngleB = 0;

    // 0=K03, 1=K07 (real), 2=K11
    UPROPERTY(BlueprintReadOnly)
    int32 SelectedContact = -1;

    UPROPERTY(BlueprintReadOnly)
    FString StatusText;

    UPROPERTY(BlueprintReadOnly)
    bool bWarn = false;
};

// ECLSS-07 // A2 Nursery Space Life-Support Gas Mixing (O2/N2/CO2) + Live Real-Time Rhythm Door-Knock (V2.0)
USTRUCT(BlueprintType)
struct FAftertonePipeState
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    bool bOpen = false;

    UPROPERTY(BlueprintReadOnly)
    bool bSolved = false;

    UPROPERTY(BlueprintReadOnly)
    bool bWarn = false;

    // Partial pressures (kPa): starts dangerous hyperoxic + high CO2!
    UPROPERTY(BlueprintReadOnly)
    float O2kPa = 55.0f;

    UPROPERTY(BlueprintReadOnly)
    float N2kPa = 25.0f;

    UPROPERTY(BlueprintReadOnly)
    float CO2kPa = 3.2f;

    UPROPERTY(BlueprintReadOnly)
    bool bLiOHScrubberOn = false;

    UPROPERTY(BlueprintReadOnly)
    bool bGasSafeLocked = false;

    // Phase 1A S3: Continuous press-and-hold gas valve state (0=None, 1=O2-, 2=O2+, 3=N2+, 4=N2-)
    UPROPERTY(BlueprintReadOnly)
    int32 ActiveGasHoldValve = 0;

    // Stage 2: Pure 3D Direct Rhythm Door-Knock ("SSSL" measured by actual hold duration <0.32s vs >=0.32s!)
    UPROPERTY(BlueprintReadOnly)
    bool bKnockHolding = false;

    UPROPERTY(BlueprintReadOnly)
    float KnockHoldSec = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    int32 KnockStageHint = 0;

    UPROPERTY(BlueprintReadOnly)
    FString KnockSequence;

    UPROPERTY(BlueprintReadOnly)
    FString StatusText;
};

// MAG/09 // B1 Live 16-Second Real-Time Scrolling Tape Transport & Hold-to-Degauss Redaction (V2.0)
USTRUCT(BlueprintType)
struct FAftertoneTapeEditState
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    bool bOpen = false;

    UPROPERTY(BlueprintReadOnly)
    bool bSolved = false;

    UPROPERTY(BlueprintReadOnly)
    bool bWarn = false;

    UPROPERTY(BlueprintReadOnly)
    int32 SelectedTrack = 0;

    // Bitmask bits 0..5: 1 = 1 kHz bias-erase overdubbed, 0 = original preserved
    // [0..2] = core evidence (0.0..8.0s), [3..5] = children names (8.0..16.0s)
    UPROPERTY(BlueprintReadOnly)
    int32 RedactMask = 0;

    UPROPERTY(BlueprintReadOnly)
    bool bTransportPlaying = false;

    UPROPERTY(BlueprintReadOnly)
    bool bTransportFinished = false;

    UPROPERTY(BlueprintReadOnly)
    bool bDegaussHeld = false;

    UPROPERTY(BlueprintReadOnly)
    bool bFastForward = false;

    UPROPERTY(BlueprintReadOnly)
    bool bRedactFocusRun = false;

    UPROPERTY(BlueprintReadOnly)
    float PlayheadSec = 0.0f; // 0.0 .. 16.0 seconds

    UPROPERTY(BlueprintReadOnly)
    float LockdownTimerSec = 60.0f; // Legacy save/field compatibility only (no arcade countdown)

    // v3.1 / v4.0: High-frequency bias-erase oscillator coil thermal load (0..1, ~5.0s to saturate, cools ~35%/s) & 1.2s thermal-protection cutout
    UPROPERTY(BlueprintReadOnly)
    float DegaussHeat = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    float OverheatLockSec = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    FString LiveTranscript;

    UPROPERTY(BlueprintReadOnly)
    FString StatusText;
};

// CX-NAV // B2 Close-Range LVLH Rendezvous Corridor (Radial Lower -> Along-Track Catch-Up -> RCS Circularize & Dock)
USTRUCT(BlueprintType)
struct FAftertoneOrbitDockState
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    bool bOpen = false;

    UPROPERTY(BlueprintReadOnly)
    bool bSolved = false;

    UPROPERTY(BlueprintReadOnly)
    bool bWarn = false;

    // Close-range LVLH state (420 km LEO, n = 0.00113 rad/s, explicit x250 orbital time-warp):
    // - RelAltitudeKm * 100 = radial offset DeltaR in meters (starts +600 m higher -> slower secular rate, drifts further back)
    // - PhaseDeg * (1200/18) = along-track relative range DeltaX in meters (starts +1200 m / 1.20 km)
    // - CW closing velocity v_rel = -1.5 * n * DeltaR; exact integration: d(DeltaX)/dt = -v_rel * TimeWarpScale (x250)
    // - RCS circularization requires BOTH |DeltaR| <= 250 m AND |DeltaX| <= 430 m capture corridor before braking into +/-25 m & <0.20 m/s!
    static constexpr float OrbitalMeanMotionRadPerSec = 0.00113f;
    static constexpr float MetersPerPhaseDeg = 1200.0f / 18.0f;
    static constexpr float TimeWarpScale = 250.0f;
    static constexpr float RcsMaxRadialMeters = 250.0f;
    static constexpr float RcsMaxAlongTrackMeters = 430.0f;
    static constexpr float GateMaxRadialMeters = 25.0f;
    static constexpr float GateMaxAlongTrackMeters = 25.0f;
    static constexpr float GateMaxVelocityMps = 0.20f;

    UPROPERTY(BlueprintReadOnly)
    float RelAltitudeKm = 6.0f;

    UPROPERTY(BlueprintReadOnly)
    float PhaseDeg = 18.0f;

    UPROPERTY(BlueprintReadOnly)
    float ApproachProgress = 0.0f; // 0.0 (far) -> 1.0 (right outside 270 deg glass!)

    UPROPERTY(BlueprintReadOnly)
    bool bMorseDone = false;

    UPROPERTY(BlueprintReadOnly)
    bool bOrbitSynced = false;

    UPROPERTY(BlueprintReadOnly)
    FString StatusText;

    float GetRadialOffsetMeters() const { return RelAltitudeKm * 100.0f; }
    float GetAlongTrackMeters() const { return PhaseDeg * MetersPerPhaseDeg; }
    float GetRelativeVelocityMps() const { return -1.5f * OrbitalMeanMotionRadPerSec * GetRadialOffsetMeters(); }
    bool IsInRcsCaptureCorridor() const
    {
        return FMath::Abs(GetRadialOffsetMeters()) <= RcsMaxRadialMeters
            && FMath::Abs(GetAlongTrackMeters()) <= RcsMaxAlongTrackMeters;
    }
    bool IsInDockingGate() const
    {
        return FMath::Abs(GetRadialOffsetMeters()) <= GateMaxRadialMeters
            && FMath::Abs(GetAlongTrackMeters()) <= GateMaxAlongTrackMeters
            && FMath::Abs(GetRelativeVelocityMps()) < GateMaxVelocityMps;
    }
};

// NUR-07 // A1 Obra-Dinn-Style Seventh Nursery Environmental Identification & Sling Weight Deduction (V2.0)
USTRUCT(BlueprintType)
struct FAftertoneDeductionState
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    bool bOpen = false;

    UPROPERTY(BlueprintReadOnly)
    bool bSolved = false;

    UPROPERTY(BlueprintReadOnly)
    bool bWarn = false;

    // 3 visual ID questions (observed directly on the 6 clothed 3D children + wall roster!)
    // [0]: Mustard raglan tallest leader (answer=0 XiaoSui), [1]: Green + terracotta beanie (answer=3 DouZi), [2]: Striped + left-leaning shortest (answer=5 AZhao)
    UPROPERTY(BlueprintReadOnly)
    TArray<int32> IdAnswers;

    // 6 children group assignment: 0 = Sling A (<=45kg), 1 = Sling B (<=45kg), 2 = Walk with Liang/Cheng (<=45kg)
    // Weights: [0]XiaoSui=24, [1]XiaoNan=22, [2]YanYan=19, [3]DouZi=17, [4]XiaMi=15, [5]AZhao=13 (Total=110kg)
    UPROPERTY(BlueprintReadOnly)
    TArray<int32> KidGroups;

    // Phase 2 A2: 3D in-world roll-call name tags for the 6 nursery children (-1=uncalled, 0..5=assigned child name)
    UPROPERTY(BlueprintReadOnly)
    TArray<int32> FieldCallNames;

    UPROPERTY(BlueprintReadOnly)
    FString StatusText;

    FAftertoneDeductionState()
    {
        IdAnswers = { 1, 0, 2 }; // Scrambled initial guesses
        KidGroups = { 0, 0, 0, 1, 1, 2 }; // Initial invalid (Sling A = 65kg overload, AZhao alone!)
        FieldCallNames = { -1, -1, -1, -1, -1, -1 };
    }
};

// MORSE-270 // B2 Live 3D Window Brass Signal Lamp Morse Handshake (V2.0)
USTRUCT(BlueprintType)
struct FAftertoneMorseLampState
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    bool bOpen = false;

    UPROPERTY(BlueprintReadOnly)
    bool bSolved = false;

    UPROPERTY(BlueprintReadOnly)
    bool bWarn = false;

    UPROPERTY(BlueprintReadOnly)
    bool bHoldingShutter = false;

    UPROPERTY(BlueprintReadOnly)
    float HoldSec = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    FString InputCode; // Target: "SLS" (R: · — ·)

    UPROPERTY(BlueprintReadOnly)
    FString StatusText;
};

// Voyage Arrival Report & Ending Film Data (M3 Medical 3 Endings + M4 extensible)
USTRUCT(BlueprintType)
struct FAftertoneEndingReport
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    bool bActive = false;

    UPROPERTY(BlueprintReadOnly)
    bool bPlayingFilm = false;

    UPROPERTY(BlueprintReadOnly)
    FName EndingId = NAME_None;

    UPROPERTY(BlueprintReadOnly)
    FString Title;

    // Canonical Chinese fields preserved for Save v5 Journal cross-language round-trip
    FString CanonicalTitle;
    FString CanonicalPeopleSummary;

    UPROPERTY(BlueprintReadOnly)
    FString EpilogueText;

    UPROPERTY(BlueprintReadOnly)
    FString PeopleSummary;

    UPROPERTY(BlueprintReadOnly)
    FString ArrivalTime;

    UPROPERTY(BlueprintReadOnly)
    int32 RecoveredCount = 0;

    UPROPERTY(BlueprintReadOnly)
    bool bHasCen = false;

    UPROPERTY(BlueprintReadOnly)
    bool bHasLiang = false;

    UPROPERTY(BlueprintReadOnly)
    int32 ChildrenCount = 0;

    UPROPERTY(BlueprintReadOnly)
    int32 EngineersCount = 0;

    UPROPERTY(BlueprintReadOnly)
    FString ArrivalInfo;

    UPROPERTY(BlueprintReadOnly)
    FString ArrivalAction;

    UPROPERTY(BlueprintReadOnly)
    FString MissingSummary;

    UPROPERTY(BlueprintReadOnly)
    FString EvidenceSummary;

    UPROPERTY(BlueprintReadOnly)
    FString ChannelAftermath;

    UPROPERTY(BlueprintReadOnly)
    FString MovieFileName;

    // v3.3: Runtime-computed full-evidence badge (106.6 MHz FM + 4/4 Deductions; zero Save v5 impact)
    UPROPERTY(BlueprintReadOnly)
    bool bFullEvidenceVerified = false;
};

// Phase D: Semantic focus badge categories (native CJK aerospace labels, zero Emoji dependence)
UENUM(BlueprintType)
enum class EAftertoneFocusCategory : uint8
{
    None UMETA(DisplayName = "None"),
    Inspect UMETA(DisplayName = "Inspect"),
    Terminal UMETA(DisplayName = "Terminal"),
    Airlock UMETA(DisplayName = "Airlock"),
    Talk UMETA(DisplayName = "Talk")
};

// Phase D2a/D2b: Live 60fps directional Contact Mic telemetry & signature lock-on state
USTRUCT(BlueprintType)
struct FAftertoneAcousticReading
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    FName SourceId = NAME_None;

    UPROPERTY(BlueprintReadOnly)
    FString Label;

    UPROPERTY(BlueprintReadOnly)
    float Strength = 0.08f;

    UPROPERTY(BlueprintReadOnly)
    float BearingDeg = 0.f;

    UPROPERTY(BlueprintReadOnly)
    float ElevationDeg = 0.f;

    UPROPERTY(BlueprintReadOnly)
    float FrequencyHz = 2.4f;

    UPROPERTY(BlueprintReadOnly)
    float LockProgress = 0.f;

    UPROPERTY(BlueprintReadOnly)
    bool bHasDirection = false;

    UPROPERTY(BlueprintReadOnly)
    bool bDiscoverable = false;

    UPROPERTY(BlueprintReadOnly)
    bool bLocked = false;
};

// Phase 1C S1: Static catalog metadata for the 12 station acoustic spatial memories
USTRUCT(BlueprintType)
struct FAftertoneAcousticSignatureDef
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    FName Id = NAME_None;

    UPROPERTY(BlueprintReadOnly)
    FName RoomId = NAME_None;

    UPROPERTY(BlueprintReadOnly)
    FString Title;

    UPROPERTY(BlueprintReadOnly)
    FString SectorHint;

    UPROPERTY(BlueprintReadOnly)
    FString Description;

    UPROPERTY(BlueprintReadOnly)
    FString EchoQuote;

    UPROPERTY(BlueprintReadOnly)
    FString EchoSfxPath;
};

// Phase 1B S2: Unified 3D physical hold-to-act & tension HUD state (zero OnStateChanged spam)
UENUM(BlueprintType)
enum class EAftertoneHoldKind : uint8
{
    None UMETA(DisplayName = "None"),
    PumpValve UMETA(DisplayName = "PumpValve"),
    WinchHoist UMETA(DisplayName = "WinchHoist"),
    LiftBreaker UMETA(DisplayName = "LiftBreaker"),
    DistributorFuse UMETA(DisplayName = "DistributorFuse"),
    DiverterLever UMETA(DisplayName = "DiverterLever"),
    BeaconLever UMETA(DisplayName = "BeaconLever"),
    DishBroadcast UMETA(DisplayName = "DishBroadcast")
};

USTRUCT(BlueprintType)
struct FAftertoneHoldHudState
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    EAftertoneHoldKind Kind = EAftertoneHoldKind::None;

    UPROPERTY(BlueprintReadOnly)
    bool bArmed = false;

    UPROPERTY(BlueprintReadOnly)
    bool bHolding = false;

    UPROPERTY(BlueprintReadOnly)
    float Progress = 0.f;

    UPROPERTY(BlueprintReadOnly)
    float Tension = 0.f;

    UPROPERTY(BlueprintReadOnly)
    bool bOverTension = false;

    UPROPERTY(BlueprintReadOnly)
    int32 StageIndex = 0;

    UPROPERTY(BlueprintReadOnly)
    int32 StageTotal = 0;

    UPROPERTY(BlueprintReadOnly)
    FString ActionTitle;

    UPROPERTY(BlueprintReadOnly)
    FString StatusHint;
};
