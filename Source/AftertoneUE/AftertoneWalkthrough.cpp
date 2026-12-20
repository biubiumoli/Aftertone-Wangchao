#include "AftertoneClinic.h"
#include "AftertoneStorySubsystem.h"
#include "SAftertoneHUD.h"
#include "Camera/CameraComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GenericPlatform/GenericPlatformMisc.h"
#include "HAL/PlatformMisc.h"
#include "Kismet/KismetMathLibrary.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

namespace
{
struct FWtStep
{
    // Mode: "move", "wait", "act", "wait_cen_wake", "phase_travel"
    const TCHAR* Mode = nullptr;
    FVector TargetLoc = FVector::ZeroVector;
    FVector LookAt = FVector::ZeroVector;
    float DurationSec = 0.f;
    const TCHAR* Act = nullptr;
    const TCHAR* Arg = nullptr;
};

static bool IsValidWalkthroughId(FName Id)
{
    return Id == TEXT("allhands")
        || Id == TEXT("lifeline")
        || Id == TEXT("nursery")
        || Id == TEXT("public")
        || Id == TEXT("redacted")
        || Id == TEXT("ferrynursery")
        || Id == TEXT("ferrywell");
}

static FWtStep Move(float X, float Y, float Z, float LX, float LY, float LZ, float Dur)
{
    return { TEXT("move"), FVector(X, Y, Z), FVector(LX, LY, LZ), Dur, TEXT(""), TEXT("") };
}

static FWtStep Wait(float Dur)
{
    return { TEXT("wait"), FVector::ZeroVector, FVector::ZeroVector, Dur, TEXT(""), TEXT("") };
}

static FWtStep Act(const TCHAR* Action, const TCHAR* Arg = TEXT(""), float PauseAfter = 0.45f)
{
    return { TEXT("act"), FVector::ZeroVector, FVector::ZeroVector, PauseAfter, Action, Arg };
}

static FWtStep Travel(int32 NextPhase, const TCHAR* DoorId)
{
    return { TEXT("phase_travel"), FVector(static_cast<float>(NextPhase), 0.f, 0.f), FVector::ZeroVector, 0.25f, DoorId, TEXT("") };
}

static FWtStep AssertFlag(const TCHAR* FlagName)
{
    return { TEXT("assert_flag"), FVector::ZeroVector, FVector::ZeroVector, 0.f, FlagName, TEXT("") };
}

static FWtStep WaitTapeDone(bool bRedactChildren)
{
    return { TEXT("wait_tape_done"), FVector::ZeroVector, FVector::ZeroVector, 35.f, bRedactChildren ? TEXT("1") : TEXT("0"), TEXT("") };
}

static FWtStep WaitCenWake()
{
    return { TEXT("wait_cen_wake"), FVector::ZeroVector, FVector::ZeroVector, 24.0f, TEXT(""), TEXT("") };
}

static void AppendDuplexSolve(TArray<FWtStep>& S)
{
    S.Add(Act(TEXT("interact"), TEXT("buoy"), 1.0f));
    S.Add(Act(TEXT("duplex_mute"), TEXT(""), 0.7f));
    S.Add(Act(TEXT("duplex_call"), TEXT("SSSL"), 0.8f));
    S.Add(Act(TEXT("duplex_call"), TEXT("SLLS"), 0.8f));
    S.Add(Act(TEXT("duplex_verify"), TEXT(""), 3.6f));
    S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
}

// V2.0 A1: 3D Acoustic Steam Leak Hunt (Close 2 leaking 3D red handwheel valves in Pumps!)
static void AppendSteamValveHunt(TArray<FWtStep>& S)
{
    S.Add(Act(TEXT("flashlight_on"), TEXT(""), 0.55f)); // Raise [F] left-hand tactical worklight in dark Pumps!
    S.Add(Act(TEXT("toggle_earpiece"), TEXT(""), 0.75f)); // Switch to [Q] Contact Mic!
    S.Add(Move(-735, 190, 92, -775, 312, 134, 1.5f)); // Walk to NW leaking 3D Red Valve V-01
    S.Add(Act(TEXT("interact"), TEXT("valve_0"), 1.6f)); // Turn 360 deg & kill steam plume!
    S.Add(Move(-480, -80, 92, -150, -312, 134, 1.6f)); // Sweep across Pumps toward SE V-03
    S.Add(Move(-200, -185, 92, -150, -312, 134, 1.3f));
    S.Add(Act(TEXT("interact"), TEXT("valve_2"), 1.8f)); // Turn 360 deg & seal steam network!
    S.Add(Act(TEXT("toggle_earpiece"), TEXT(""), 0.60f)); // Back to Radio
}

// V2.0 A1: Boyle's Law Asymmetric Volume Equalization (20L / 60L / Bypass + N2 Booster = 320 MPa*L -> 4.00 MPa!)
static void AppendBoyleHydraulicsSolve(TArray<FWtStep>& S)
{
    S.Add(Move(-416, 175, 92, -416, 314, 158, 1.3f)); // Glance at North Wall Boyle's Law Plaque
    S.Add(Move(-600, 185, 92, -600, 316, 152, 1.2f));
    S.Add(Act(TEXT("interact"), TEXT("hydraulics"), 1.2f));
    S.Add(Act(TEXT("hyd_bypass"), TEXT(""), 0.90f));   // Close bypass leak valve
    S.Add(Act(TEXT("hyd_recover"), TEXT(""), 0.95f));  // Recover 40 MPa*L from bypass -> 200 MPa*L
    S.Add(Act(TEXT("hyd_n2"), TEXT(""), 1.00f));       // Inject N2 booster +120 MPa*L -> 320 MPa*L
    S.Add(Act(TEXT("hyd_equalize"), TEXT(""), 3.6f));  // Boyle Equalize: 320 / 80 = 4.00 MPa EXACT!
    S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
}

static void AppendResonanceSolve(TArray<FWtStep>& S)
{
    S.Add(Act(TEXT("interact"), TEXT("knock"), 0.9f));
    S.Add(Act(TEXT("res_ch1"), TEXT(""), 0.75f));
    S.Add(Act(TEXT("res_lock"), TEXT(""), 0.85f));
    S.Add(Act(TEXT("res_ch2"), TEXT(""), 0.75f));
    S.Add(Act(TEXT("res_lock"), TEXT(""), 0.85f));
    S.Add(Act(TEXT("res_knock"), TEXT("S"), 0.35f));
    S.Add(Act(TEXT("res_knock"), TEXT("S"), 0.35f));
    S.Add(Act(TEXT("res_knock"), TEXT("S"), 0.35f));
    S.Add(Act(TEXT("res_knock"), TEXT("L"), 2.8f));
    S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
}

// V2.0 A1: Obra-Dinn Visual Identification & 3-Group Sling Weight Balance (NUR-07)
static void AppendDeductionSolve(TArray<FWtStep>& S)
{
    S.Add(Move(175, 185, 92, 185, 330, 158, 1.3f)); // Read North Wall Nursery Roster & Weight Limit Plaque
    S.Add(Move(135, 35, 92, 340, 20, 108, 1.1f));   // Face all 6 clothed children + Liang Qiu
    S.Add(Act(TEXT("interact"), TEXT("xiaosui_garden"), 1.5f)); // Opens NUR-07 Deduction Ledger!
    S.Add(Act(TEXT("deduct_fill"), TEXT("0,3,5|0,2,2,1,1,0"), 1.6f)); // 3 visual IDs + BagA 37kg (XiaoSui+AZhao) / BagB 32kg (DouZi+XiaMi) / Walk 41kg (XiaoNan+YanYan)!
    S.Add(Act(TEXT("deduct_submit"), TEXT(""), 3.4f));
    S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
}

// V2.0 A2: 3D Upper Maintenance Vent Tunnel + ECLSS-07 Space Life-Support Gas Mixing + Real-Time Rhythm Knock!
static void AppendVentAndEclssSolve(TArray<FWtStep>& S)
{
    // Show blast-locked RED main door
    S.Add(Move(-135, 0, 92, -85, 0, 130, 1.2f));
    S.Add(Act(TEXT("interact"), TEXT("door_garden"), 2.0f));
    S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
    // Run to NE Yellow Emergency Vent Ladder Hatch & climb into 3D Vent Tunnel!
    S.Add(Act(TEXT("flashlight_on"), TEXT(""), 0.50f)); // Switch on [F] tactical worklight for dark vent crawl!
    S.Add(Move(-230, 165, 92, -126, 175, 125, 1.3f));
    S.Add(Act(TEXT("interact"), TEXT("vent_entry"), 1.1f)); // Teleports to (-455, 0, 438) crouched!
    // Crawl smoothly through 3D Upper Vent Tunnel past crimson lights & 2 periodic steam jet hazards!
    S.Add(Move(-315, 0, 438, 120, 0, 462, 1.8f));
    S.Add(Wait(0.7f));
    S.Add(Move(-155, 0, 438, 140, 0, 462, 1.9f));
    S.Add(Move(10, 0, 438, 152, 0, 456, 1.9f));
    S.Add(Move(105, 0, 438, 152, 0, 448, 1.2f));
    S.Add(Act(TEXT("interact"), TEXT("vent_exit"), 1.0f)); // Drops into Nursery Vestibule (-20, -45, 92)!
    // Inspect North Wall Life-Support Gas Spec Plaque, then solve ECLSS-07!
    S.Add(Move(-15, 28, 92, -15, 168, 152, 1.3f));
    S.Add(Move(-20, -135, 92, 50, -145, 148, 1.2f));
    S.Add(Act(TEXT("interact"), TEXT("knock"), 1.2f)); // Opens ECLSS-07!
    // O2: 55 -> 21 kPa; N2: 25 -> 80 kPa; LiOH Scrubber ON (CO2 3.2 -> 0.2 kPa) => 101.2 kPa, 20.8% O2, 0.20% CO2!
    S.Add(Act(TEXT("pipe_o2"), TEXT("-10"), 0.45f));
    S.Add(Act(TEXT("pipe_o2"), TEXT("-10"), 0.45f));
    S.Add(Act(TEXT("pipe_o2"), TEXT("-10"), 0.45f));
    S.Add(Act(TEXT("pipe_o2"), TEXT("-4"), 0.50f));
    S.Add(Act(TEXT("pipe_n2"), TEXT("15"), 0.45f));
    S.Add(Act(TEXT("pipe_n2"), TEXT("15"), 0.45f));
    S.Add(Act(TEXT("pipe_n2"), TEXT("15"), 0.45f));
    S.Add(Act(TEXT("pipe_n2"), TEXT("5"), 0.35f));
    S.Add(Act(TEXT("pipe_n2"), TEXT("5"), 0.35f));
    S.Add(Act(TEXT("pipe_scrub"), TEXT(""), 0.85f));
    S.Add(Act(TEXT("pipe_commit"), TEXT(""), 1.35f)); // Safe Breathing Window Locked -> Stage 2 Rhythm Knock!
    S.Add(Act(TEXT("pipe_knock"), TEXT("S"), 0.42f));
    S.Add(Act(TEXT("pipe_knock"), TEXT("S"), 0.42f));
    S.Add(Act(TEXT("pipe_knock"), TEXT("S"), 0.42f));
    S.Add(Act(TEXT("pipe_knock"), TEXT("L"), 3.2f));
    S.Add(AssertFlag(TEXT("resonance")));
    S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
}

// V2.0 B1: Ohm's Law 48V / 30A (1440W) Load Shedding + Megohmmeter Isolation (PWR/06)
static void AppendOhmCircuitSolve(TArray<FWtStep>& S)
{
    S.Add(Act(TEXT("flashlight_on"), TEXT(""), 0.50f)); // Raise [F] tactical worklight in dark Cargo Lift!
    S.Add(Move(-450, 175, 92, -450, 298, 152, 1.3f)); // Glance at Ohm's Law 48V / 30A Wall Plaque
    S.Add(Move(-620, 195, 92, -620, 316, 152, 1.2f));
    S.Add(Act(TEXT("interact"), TEXT("bus"), 1.0f));
    S.Add(Act(TEXT("cir_probe"), TEXT("0"), 0.60f));  // 14.6 MOhm OK
    S.Add(Act(TEXT("cir_probe"), TEXT("2"), 0.85f));  // 0.2 MOhm FAULT!
    S.Add(Act(TEXT("cir_iso"), TEXT(""), 0.90f));     // Isolate C leak -> 2016W / 42.0A overload!
    S.Add(Act(TEXT("cir_toggle"), TEXT("2"), 0.70f)); // Cut optional 384W -> 34.0A
    S.Add(Act(TEXT("cir_toggle"), TEXT("3"), 0.80f)); // Cut optional 432W -> 1200W / 25.0A <= 30.0A!
    S.Add(Act(TEXT("cir_energize"), TEXT(""), 2.6f)); // Lift Platform rises!
    S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
}

static void AppendSignalSolve(TArray<FWtStep>& S)
{
    S.Add(Act(TEXT("interact"), TEXT("bearing"), 1.0f));
    S.Add(Act(TEXT("sig_a"), TEXT(""), 0.75f));
    S.Add(Act(TEXT("sig_sample"), TEXT(""), 0.75f));
    S.Add(Act(TEXT("sig_b"), TEXT(""), 0.75f));
    S.Add(Act(TEXT("sig_sample"), TEXT(""), 0.75f));
    S.Add(Act(TEXT("sig_lock"), TEXT(""), 2.8f));
    S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
}

// V2.0 B1: Real-Time 16-Second Scrolling Tape Transport & Hold-to-Degauss (MAG/09)
static void AppendMag09Solve(TArray<FWtStep>& S, bool bRedactChildren)
{
    S.Add(Act(TEXT("interact"), TEXT("spool"), 1.2f));      // Opens MAG/09 (60s countdown!)
    S.Add(Act(TEXT("tape_start"), TEXT(""), 0.1f));         // Start 16s live scrolling transport!
    S.Add(WaitTapeDone(bRedactChildren));                   // Frame-rate independent playhead sync + hold-degauss on [4][5][6]!
    S.Add(Act(TEXT("tape_commit"), TEXT(""), 3.0f));
    S.Add(AssertFlag(TEXT("signed")));
    S.Add(AssertFlag(bRedactChildren ? TEXT("tapeRedacted") : TEXT("tapeFull")));
    S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
}

// V2.0 B2: Clear 270° Window Live 3D Morse Lamp + Kepler Orbital Mechanics Tower-Guidance + Live 3D Ship Approach!
static void AppendMorseAndKeplerSolve(TArray<FWtStep>& S)
{
    // 1. Inspect International Morse & Kepler Orbital Mechanics Plaque on West-South bulkhead
    S.Add(Move(860, -135, 92, 718, -220, 158, 1.4f));
    // 2. Walk right up to 3D Brass Window Signal Lamp facing UNOBSTRUCTED 270° glass & flashing 3D Chao Xun!
    S.Add(Move(1225, -130, 92, 2240, -720, 195, 1.6f));
    S.Add(Act(TEXT("interact"), TEXT("relay_lamp"), 1.2f)); // Bottom-docked semi-transparent MORSE-270 HUD!
    S.Add(Act(TEXT("morse_tap"), TEXT("S"), 0.55f));        // ·
    S.Add(Act(TEXT("morse_tap"), TEXT("L"), 0.78f));        // —
    S.Add(Act(TEXT("morse_tap"), TEXT("S"), 2.9f));         // · => Morse R! Chao Xun replies double white flash!
    S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
    // 3. Step to waist-high Low Pedestal Console looking right over it at 3D Chao Xun outside 270° glass!
    S.Add(Move(965, 25, 92, 2000, -450, 190, 1.4f));
    S.Add(Act(TEXT("interact"), TEXT("bearing"), 1.3f));    // Bottom-docked semi-transparent CX-NAV Kepler HUD!
    S.Add(Act(TEXT("orbit_retro"), TEXT(""), 0.90f));       // +6 -> +2 km
    S.Add(Act(TEXT("orbit_retro"), TEXT(""), 0.90f));       // +2 -> -2 km
    S.Add(Act(TEXT("orbit_retro"), TEXT(""), 4.25f));       // -2 -> -6 km (faster lower orbit catches +18° -> +1.6°, 3D ship flies closer!)
    S.Add(Act(TEXT("orbit_pro"), TEXT(""), 0.85f));         // -6 -> -2 km circularize
    S.Add(Act(TEXT("orbit_trim"), TEXT(""), 1.35f));        // RCS exact 0.0 km / 0.0° -> Nav light turns EMERALD GREEN!
    S.Add(Act(TEXT("orbit_lock"), TEXT(""), 3.0f));
    S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
}

static void BuildStepsForPhase(FName RouteId, int32 Phase, TArray<FWtStep>& S)
{
    // =========================================================================
    // ROUTE 1: allhands (A1 Full Flagship — 3D Steam Valve Hunt + Boyle + Obra-Dinn)
    // =========================================================================
    if (RouteId == TEXT("allhands"))
    {
        if (Phase == 0) // L_Act1_Wangchao: Dock -> Commons -> Medical A-Route
        {
            S.Add(Move(-860, 0, 92, -1630, 25, 178, 1.8f));
            S.Add(Move(-640, 105, 92, -640, 208, 118, 1.6f));
            S.Add(Act(TEXT("interact"), TEXT("cell"), 2.2f));
            S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
            S.Add(Act(TEXT("inspect_close"), TEXT(""), 0.15f)); // Ensure OldPass never lingers over COM/02!
            S.Add(Move(-640, -105, 92, -640, -215, 112, 1.5f));
            AppendDuplexSolve(S);
            S.Add(Move(-240, 0, 92, 128, -180, 150, 2.0f));
            S.Add(Move(0, -215, 92, 0, -450, 155, 1.5f));
            S.Add(Act(TEXT("interact"), TEXT("window"), 2.6f));
            S.Add(Act(TEXT("choice"), TEXT("officialChannel"), 3.0f));
            S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
            S.Add(Move(15, 20, 92, 128, 20, 148, 1.4f));
            S.Add(Act(TEXT("interact"), TEXT("distributor"), 2.0f));
            S.Add(Act(TEXT("choice"), TEXT("medical"), 2.6f));
            S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
            S.Add(Move(315, -155, 92, 434, -155, 130, 1.4f));
            S.Add(Travel(1, TEXT("door_clinic")));
        }
        else if (Phase == 1) // L_Clinic_Awakening: Cen Yao Real Awakening + Dialogue + Medical Chart
        {
            S.Add(Move(-88, 165, 88, 0, 12, 122, 1.1f));
            S.Add(Act(TEXT("cen_wake"), TEXT(""), 0.1f));
            S.Add(Move(-68, 142, 88, 0, 12, 126, 2.0f));
            S.Add(WaitCenWake());
            S.Add(Wait(4.8f));
            S.Add(Act(TEXT("choice"), TEXT("record"), 4.6f));
            S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
            S.Add(Move(95, -150, 88, 192, -172, 108, 1.5f));
            S.Add(Act(TEXT("inspect_chart"), TEXT(""), 1.3f));
            S.Add(Act(TEXT("inspect_action"), TEXT(""), 2.2f));
            S.Add(Act(TEXT("inspect_close"), TEXT(""), 0.4f));
            S.Add(Move(120, 310, 88, 120, 434, 135, 1.5f));
            S.Add(Travel(2, TEXT("door_commons")));
        }
        else if (Phase == 2) // L_Act1_Wangchao: Quarters -> Height Roster + Folding Sling Bag -> Clinic
        {
            S.Add(Move(0, 480, 92, 0, 740, 140, 1.5f));
            S.Add(Move(-120, 620, 92, -215, 620, 86, 1.2f));
            S.Add(Act(TEXT("interact"), TEXT("roster"), 1.6f));
            S.Add(Act(TEXT("inspect_close"), TEXT(""), 0.35f));
            S.Add(Move(-165, 835, 92, -165, 942, 118, 1.4f));
            S.Add(Act(TEXT("interact"), TEXT("kit"), 2.8f));
            S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
            S.Add(Move(0, 440, 92, 200, -100, 130, 1.4f));
            S.Add(Move(315, -155, 92, 434, -155, 130, 1.5f));
            S.Add(Travel(3, TEXT("door_clinic")));
        }
        else if (Phase == 3) // L_Clinic_Awakening -> Pumps
        {
            S.Add(Move(-165, 0, 88, -115, -350, 130, 1.1f));
            S.Add(Move(-115, -310, 88, -115, -434, 130, 1.1f));
            S.Add(Travel(4, TEXT("door_pumps")));
        }
        else if (Phase == 4) // L_Medical_Lower: 3D Steam Valve Hunt + Boyle HYD/04 + Diverter Well -> Clinic
        {
            AppendSteamValveHunt(S);
            AppendBoyleHydraulicsSolve(S);
            S.Add(Move(-300, 185, 92, -300, 316, 152, 1.3f));
            S.Add(Act(TEXT("interact"), TEXT("diverter"), 2.0f));
            S.Add(Act(TEXT("choice"), TEXT("well"), 3.5f));
            S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
            S.Add(Move(-760, 0, 92, -894, 0, 130, 1.3f));
            S.Add(Travel(5, TEXT("door_clinic_return")));
        }
        else if (Phase == 5) // L_Clinic_Awakening: Take Double-Lock Towline -> Back to Pumps
        {
            S.Add(Move(-193, 275, 88, -193, 384, 118, 1.4f));
            S.Add(Act(TEXT("inspect_towline"), TEXT(""), 2.2f));
            S.Add(Act(TEXT("inspect_close"), TEXT(""), 0.35f));
            S.Add(Move(-165, 0, 88, -115, -350, 130, 1.1f));
            S.Add(Move(-115, -310, 88, -115, -434, 130, 1.1f));
            S.Add(Travel(6, TEXT("door_pumps")));
        }
        else if (Phase == 6) // L_Medical_Lower: Winch Liang -> ACU/12 -> NUR-07 Obra-Dinn Deduction -> Pod Launch!
        {
            S.Add(Act(TEXT("flashlight_on"), TEXT(""), 0.45f));
            S.Add(Move(-480, 65, 92, -480, -90, 118, 1.4f));
            S.Add(Act(TEXT("interact"), TEXT("winch"), 3.4f));
            S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
            S.Add(Move(-325, 75, 92, -325, -45, 135, 1.2f));
            S.Add(Act(TEXT("interact"), TEXT("liang_pumps"), 3.0f));
            S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
            S.Add(Move(-100, 0, 92, 50, -60, 145, 1.2f));
            S.Add(Move(-20, -140, 92, 50, -145, 148, 1.1f));
            AppendResonanceSolve(S);
            S.Add(Act(TEXT("flashlight_off"), TEXT(""), 0.35f));
            S.Add(Move(65, 0, 92, 290, 40, 112, 1.0f));
            AppendDeductionSolve(S);
            S.Add(Move(700, 0, 92, 1260, 30, 120, 1.5f));
            S.Add(Move(1040, 0, 92, 1300, 30, 120, 1.3f));
            S.Add(Move(1190, 25, 92, 1260, 125, 152, 1.3f));
            S.Add(Act(TEXT("interact"), TEXT("launch"), 1.8f));
            S.Add(Act(TEXT("choice"), TEXT("depart"), 1.0f));
        }
        return;
    }

    // =========================================================================
    // ROUTE 2: lifeline (A-Route Divergence: Boyle HYD/04 + Liang + Outer 3 Kids)
    // =========================================================================
    if (RouteId == TEXT("lifeline"))
    {
        S.Add(Act(TEXT("flashlight_on"), TEXT(""), 0.50f));
        AppendBoyleHydraulicsSolve(S);
        S.Add(Move(-300, 185, 92, -300, 316, 152, 1.2f));
        S.Add(Act(TEXT("interact"), TEXT("diverter"), 1.8f));
        S.Add(Act(TEXT("choice"), TEXT("well"), 3.2f));
        S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
        S.Add(Move(-480, 65, 92, -480, -90, 118, 1.4f));
        S.Add(Act(TEXT("interact"), TEXT("winch"), 3.2f));
        S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
        S.Add(Move(-100, 0, 92, 50, -60, 145, 1.2f));
        S.Add(Move(-20, -140, 92, 50, -145, 148, 1.0f));
        AppendResonanceSolve(S);
        S.Add(Act(TEXT("flashlight_off"), TEXT(""), 0.35f));
        S.Add(Move(65, 0, 92, 290, 40, 112, 1.0f));
        S.Add(Move(112, 25, 92, 340, 20, 108, 1.2f));
        S.Add(Act(TEXT("interact"), TEXT("xiaosui_garden"), 2.4f));
        S.Add(Act(TEXT("choice"), TEXT("carry"), 3.2f));
        S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
        S.Add(Move(700, 0, 92, 1260, 30, 120, 1.4f));
        S.Add(Move(1040, 0, 92, 1300, 30, 120, 1.3f));
        S.Add(Move(1190, 25, 92, 1260, 125, 152, 1.2f));
        S.Add(Act(TEXT("interact"), TEXT("launch"), 1.8f));
        S.Add(Act(TEXT("choice"), TEXT("depart"), 1.0f));
        return;
    }

    // =========================================================================
    // ROUTE 3: nursery (A2 Flagship — 90s Depressurization + 3D Vent Tunnel + ECLSS-07 + Rhythm Knock!)
    // =========================================================================
    if (RouteId == TEXT("nursery"))
    {
        S.Add(Move(-300, 185, 92, -300, 316, 152, 1.4f));
        S.Add(Act(TEXT("interact"), TEXT("diverter"), 1.8f));
        S.Add(Act(TEXT("choice"), TEXT("nursery"), 4.6f)); // 90s Depressurization + Main Door Blast-Locked!
        S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
        AppendVentAndEclssSolve(S);
        S.Add(Act(TEXT("flashlight_off"), TEXT(""), 0.35f));
        S.Add(Move(65, 0, 92, 340, 20, 112, 1.0f));
        S.Add(Move(112, 25, 92, 340, 20, 108, 1.2f));
        S.Add(Act(TEXT("interact"), TEXT("xiaosui_garden"), 2.4f));
        S.Add(Act(TEXT("choice"), TEXT("rollcall"), 3.2f));
        S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
        S.Add(Move(700, 0, 92, 1260, 30, 120, 1.4f));
        S.Add(Move(1040, 0, 92, 1300, 30, 120, 1.3f));
        S.Add(Move(1190, 25, 92, 1260, 125, 152, 1.2f));
        S.Add(Act(TEXT("interact"), TEXT("launch"), 1.8f));
        S.Add(Act(TEXT("choice"), TEXT("depart"), 1.0f));
        return;
    }

    // =========================================================================
    // ROUTE 4: public (B1 Full Truth — Ohm's Law 48V/30A + 16s Live MAG/09 Intact + Public Broadcast)
    // =========================================================================
    if (RouteId == TEXT("public"))
    {
        if (Phase == 0)
        {
            S.Add(Move(15, 20, 92, 128, 20, 148, 1.5f));
            S.Add(Act(TEXT("interact"), TEXT("distributor"), 2.0f));
            S.Add(Act(TEXT("choice"), TEXT("relay"), 2.8f));
            S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
            S.Add(Move(315, 195, 92, 434, 195, 130, 1.5f));
            S.Add(Travel(1, TEXT("door_lift")));
        }
        else if (Phase == 1)
        {
            AppendOhmCircuitSolve(S);
            S.Add(Move(-560, 50, 92, -480, -60, 105, 2.4f));
            S.Add(Move(-100, 0, 92, 300, 150, 150, 1.3f));
            S.Add(Move(260, 180, 92, 300, 298, 152, 1.3f));
            S.Add(Act(TEXT("interact"), TEXT("reader"), 2.0f));
            S.Add(Act(TEXT("choice"), TEXT("broadcast"), 2.6f));
            S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
            S.Add(Move(-100, 0, 92, -480, -55, 110, 1.2f));
            S.Add(Move(-480, 55, 92, -480, -55, 102, 1.2f));
            S.Add(Act(TEXT("interact"), TEXT("seal"), 2.6f));
            S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
            S.Add(Move(-100, 0, 92, 120, -245, 125, 1.2f));
            S.Add(Move(120, -135, 92, 120, -245, 125, 1.2f));
            AppendMag09Solve(S, false);
            S.Add(Act(TEXT("flashlight_off"), TEXT(""), 0.35f));
            S.Add(Move(690, 0, 92, 1380, 0, 165, 1.5f));
            S.Add(Move(955, 0, 92, 1380, 0, 165, 1.2f));
            AppendSignalSolve(S);
            S.Add(Move(1200, 165, 92, 1290, 290, 132, 1.4f));
            S.Add(Act(TEXT("interact"), TEXT("dish"), 2.2f));
            S.Add(Act(TEXT("choice"), TEXT("public"), 3.2f));
            S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
            S.Add(Move(820, 265, 92, 820, 380, 130, 1.4f));
            S.Add(Travel(2, TEXT("door_cradle_relay")));
        }
        else if (Phase == 2)
        {
            S.Add(Move(1190, 25, 92, 1260, 125, 152, 1.8f));
            S.Add(Act(TEXT("interact"), TEXT("launch"), 1.8f));
            S.Add(Act(TEXT("choice"), TEXT("depart"), 1.0f));
        }
        return;
    }

    // =========================================================================
    // ROUTE 5: redacted (B1 Flagship — Ohm's Law 48V/30A + 16s Live MAG/09 Hold-to-Degauss!)
    // =========================================================================
    if (RouteId == TEXT("redacted"))
    {
        if (Phase == 0)
        {
            AppendOhmCircuitSolve(S);
            S.Add(Move(-560, 50, 92, -480, -60, 105, 2.3f));
            S.Add(Move(-100, 0, 92, 300, 150, 150, 1.2f));
            S.Add(Move(260, 180, 92, 300, 298, 152, 1.3f));
            S.Add(Act(TEXT("interact"), TEXT("reader"), 1.8f));
            S.Add(Act(TEXT("choice"), TEXT("broadcast"), 2.4f));
            S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
            S.Add(Move(-100, 0, 92, -480, -55, 110, 1.2f));
            S.Add(Move(-480, 55, 92, -480, -55, 102, 1.2f));
            S.Add(Act(TEXT("interact"), TEXT("seal"), 2.4f));
            S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
            S.Add(Move(-100, 0, 92, 120, -245, 125, 1.2f));
            S.Add(Move(120, -135, 92, 120, -245, 125, 1.2f));
            AppendMag09Solve(S, true);
            S.Add(Act(TEXT("flashlight_off"), TEXT(""), 0.35f));
            S.Add(Move(690, 0, 92, 1380, 0, 165, 1.4f));
            S.Add(Move(955, 0, 92, 1380, 0, 165, 1.2f));
            AppendSignalSolve(S);
            S.Add(Move(1200, 165, 92, 1290, 290, 132, 1.4f));
            S.Add(Act(TEXT("interact"), TEXT("dish"), 2.2f));
            S.Add(Act(TEXT("choice"), TEXT("redact"), 3.2f));
            S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
            S.Add(Move(820, 265, 92, 820, 380, 130, 1.4f));
            S.Add(Travel(1, TEXT("door_cradle_relay")));
        }
        else
        {
            S.Add(Move(1190, 25, 92, 1260, 125, 152, 1.8f));
            S.Add(Act(TEXT("interact"), TEXT("launch"), 1.8f));
            S.Add(Act(TEXT("choice"), TEXT("depart"), 1.0f));
        }
        return;
    }

    // =========================================================================
    // ROUTE 6 & 7: ferrynursery & ferrywell (B2 Flagship — Clear 270° Glass + Morse Lamp + Kepler Orbital Rendezvous + Live 3D Ship Docking!)
    // =========================================================================
    if (RouteId == TEXT("ferrynursery") || RouteId == TEXT("ferrywell"))
    {
        const bool bNursery = (RouteId == TEXT("ferrynursery"));
        if (Phase == 0)
        {
            S.Add(Act(TEXT("flashlight_on"), TEXT(""), 0.45f));
            S.Add(Move(260, 180, 92, 300, 298, 152, 1.4f));
            S.Add(Act(TEXT("interact"), TEXT("reader"), 1.8f));
            S.Add(Act(TEXT("choice"), TEXT("ferry"), 2.6f));
            S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
            S.Add(Move(480, -135, 92, 480, -245, 128, 1.4f));
            S.Add(Act(TEXT("interact"), TEXT("reel"), 2.8f));
            S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
            S.Add(Act(TEXT("flashlight_off"), TEXT(""), 0.35f));
            S.Add(Move(690, 0, 92, 1650, -320, 185, 1.5f)); // Enter unobstructed 270° Panoramic Glass Gallery!
            AppendMorseAndKeplerSolve(S);
            S.Add(Move(1200, -170, 92, 1290, -290, 132, 1.3f)); // Southeast Ferry Approach Beacon
            S.Add(Act(TEXT("interact"), TEXT("beacon"), 2.0f));
            S.Add(Act(TEXT("choice"), bNursery ? TEXT("nurseryAim") : TEXT("wellAim"), 1.8f));
            S.Add(Act(TEXT("dismiss"), TEXT(""), 0.35f));
            // Watch 3D emerald-lit Chao Xun visibly glide outside 270° glass to Port Nursery or Starboard Well!
            S.Add(Move(930, 35, 92, 1740, bNursery ? 190.f : -310.f, 185, 3.2f));
            S.Add(Move(820, 265, 92, 820, 380, 130, 1.4f));
            S.Add(Travel(1, TEXT("door_cradle_relay")));
        }
        else
        {
            S.Add(Move(1190, 25, 92, 1260, 125, 152, 1.8f));
            S.Add(Act(TEXT("interact"), TEXT("launch"), 1.8f));
            S.Add(Act(TEXT("choice"), TEXT("depart"), 1.0f));
        }
    }
}
} // namespace

void AAftertoneClinicCharacter::FailWalkthrough(const FString& Reason)
{
    UE_LOG(LogTemp, Error, TEXT("[Walkthrough] FAILED: %s"), *Reason);
    if (Story)
    {
        Story->FlushWalkthroughMeta(TEXT("failed"), Reason);
    }
    FPlatformMisc::RequestExitWithStatus(false, 1);
}

void AAftertoneClinicCharacter::InitWalkthroughIfRequested()
{
    if (!Story || !Story->IsWalkthroughActive()) return;

    const FName WtIdCheck = Story->GetWalkthroughId();
    if (!IsValidWalkthroughId(WtIdCheck))
    {
        FailWalkthrough(FString::Printf(TEXT("Unknown WalkthroughId='%s'"), *WtIdCheck.ToString()));
        return;
    }

    bTitleScreenActive = false;
    bIntroFilmPlaying = false;
    bPauseMenuOpen = false;
    Story->MarkTitleScreenDismissed();
    Story->MarkOpeningPlayed();

    if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
    {
        MoveComp->StopMovementImmediately();
        MoveComp->GravityScale = 0.f;
        MoveComp->SetMovementMode(MOVE_None);
        MoveComp->SetComponentTickEnabled(false);
    }
    {
        FVector Cur = GetActorLocation();
        Cur.Z = bIsClinicLevel ? 88.f : 92.f;
        SetActorLocation(Cur, false, nullptr, ETeleportType::TeleportPhysics);
    }

    const FName WtId = Story->GetWalkthroughId();
    const int32 Phase = Story->GetWalkthroughPhase();

    if (bIsAct1Level && WtId == TEXT("public") && Phase == 0)
    {
        SetActorLocation(FVector(-120.f, 20.f, 92.f));
        if (AController* C = GetController()) C->SetControlRotation(FRotator(0.f, 0.f, 0.f));
        Story->SetCurrentRoom(TEXT("commons"));
    }
    else if (bIsAct1Level && WtId == TEXT("allhands") && Phase == 2)
    {
        SetActorLocation(FVector(120.f, 180.f, 92.f));
        if (AController* C = GetController()) C->SetControlRotation(FRotator(0.f, 90.f, 0.f));
        Story->SetCurrentRoom(TEXT("commons"));
    }
    else if (bIsClinicLevel && Phase == 3)
    {
        SetActorLocation(FVector(60.f, 180.f, 88.f));
        if (AController* C = GetController()) C->SetControlRotation(FRotator(0.f, -110.f, 0.f));
    }
    else if (bIsMedicalLowerLevel && (WtId == TEXT("lifeline") || WtId == TEXT("nursery")) && Phase == 0)
    {
        SetActorLocation(FVector(-760.f, 0.f, 92.f));
        if (AController* C = GetController()) C->SetControlRotation(FRotator(0.f, 0.f, 0.f));
        Story->SetCurrentRoom(TEXT("pumps"));
    }
    else if (bIsRelayUpperLevel && WtId == TEXT("redacted") && Phase == 0)
    {
        SetActorLocation(FVector(-760.f, 0.f, 92.f));
        if (AController* C = GetController()) C->SetControlRotation(FRotator(0.f, 0.f, 0.f));
        Story->SetCurrentRoom(TEXT("lift"));
    }
    else if (bIsRelayUpperLevel && (WtId == TEXT("ferrynursery") || WtId == TEXT("ferrywell")) && Phase == 0)
    {
        SetActorLocation(FVector(50.f, 0.f, 92.f));
        if (AController* C = GetController()) C->SetControlRotation(FRotator(0.f, 0.f, 0.f));
        Story->SetCurrentRoom(TEXT("archive"));
    }

    WtStepIdx = 0;
    WtStepElapsed = 0.f;
    WtStepStarted = false;
    WtEndingArrivalMode = false;
    WtArrivalFramesLeft = 0;
    WtMoveSpeed2D = 0.f;
    WtTravelWaitFrames = 0;
    Story->LogWalkthroughRoom(Story->GetCurrentRoom());
    RefreshAllInteractables(false);
    if (HudWidget.IsValid()) HudWidget->RebuildDynamicSections();
    UpdateCursorMode();
    UE_LOG(LogTemp, Display, TEXT("[Walkthrough] LevelReady id=%s phase=%d map=%s frame=%d"),
        *WtId.ToString(), Phase, *GetWorld()->GetMapName(), Story->GetWalkthroughFrameIndex());
}

void AAftertoneClinicCharacter::ExecuteWalkthroughAction(const FString& Action, const FString& Arg)
{
    if (!Story) return;

    if (Action == TEXT("interact"))
    {
        if (!Arg.StartsWith(TEXT("valve_")) && !Arg.StartsWith(TEXT("liang_")) && !Arg.StartsWith(TEXT("xiaosui_")))
        {
            PlayFPAction(TEXT("press"), 0.78f);
            PlayOneShotSfx(TEXT("/Game/V23/Audio/sfx_hand_rustle"), 0.40f);
        }
        if (Arg == TEXT("liang_pumps") || Arg == TEXT("liang_garden"))
        {
            ActiveHeroSpeakerTag = (Arg == TEXT("liang_pumps")) ? TEXT("Cast_LiangQiu_Pumps") : TEXT("Cast_LiangQiu_Garden");
            HeroSpeechTimer = 5.5f;
        }
        else if (Arg == TEXT("xiaosui_garden"))
        {
            ActiveHeroSpeakerTag = Story->HasFlag(TEXT("nursery")) ? TEXT("Cast_XiaoSui_Garden") : TEXT("Cast_LiangQiu_Garden");
            HeroSpeechTimer = 6.0f;
        }
        if (Arg == TEXT("cell") && !Story->HasFlag(TEXT("cell")))
        {
            PlayOneShotSfx(TEXT("/Game/Audio/SFX/sfx_cell_pull"), 0.85f);
        }
        Story->TriggerInteract(FName(*Arg));
    }
    else if (Action == TEXT("choice")) { Story->SelectChoice(FName(*Arg)); }
    else if (Action == TEXT("dismiss")) { Story->DismissDialogue(); }
    else if (Action == TEXT("toggle_earpiece")) { HandleToggleEarpiece(); }
    else if (Action == TEXT("toggle_flashlight")) { HandleToggleFlashlight(); }
    else if (Action == TEXT("flashlight_on")) { if (!bFlashlightOn) HandleToggleFlashlight(); }
    else if (Action == TEXT("flashlight_off")) { if (bFlashlightOn) HandleToggleFlashlight(); }
    else if (Action == TEXT("cen_wake"))
    {
        Story->LogWalkthroughAudio(TEXT("/Game/Audio/wake_call"), 0.95f);
        StartCenYaoAwakening();
    }
    else if (Action == TEXT("inspect_chart")) { OpenPropInspect(EAftertoneInspectProp::MedicalChart); }
    else if (Action == TEXT("inspect_towline")) { OpenPropInspect(EAftertoneInspectProp::Towline); }
    else if (Action == TEXT("inspect_action")) { HandleInspectAction(); }
    else if (Action == TEXT("inspect_close")) { ClosePropInspect(); }
    // --- Puzzle 1: COM/02 Buoy Duplex ---
    else if (Action == TEXT("duplex_mute")) { Story->DuplexToggleMute(); }
    else if (Action == TEXT("duplex_call")) { Story->DuplexSendCall(Arg); }
    else if (Action == TEXT("duplex_verify")) { Story->DuplexVerifyLine(Story->GetDuplexState().LiveLine); }
    // --- Puzzle 2: HYD/04 Boyle's Law Hydraulics ---
    else if (Action == TEXT("hyd_bypass")) { Story->PressureToggleBypassValve(); }
    else if (Action == TEXT("hyd_drain")) { Story->PressureDrainBypassTank(); }
    else if (Action == TEXT("hyd_recover")) { Story->PressureRecoverBypass(); }
    else if (Action == TEXT("hyd_n2")) { Story->PressureInjectN2(); }
    else if (Action == TEXT("hyd_equalize")) { Story->PressureEqualizeBoyle(); }
    else if (Action == TEXT("hyd_xfer")) { Story->PressureTransfer(FCString::Atof(*Arg)); }
    // --- Puzzle 3: ACU/12 Resonance ---
    else if (Action == TEXT("res_ch1")) { Story->ResonanceStepCycles(2); Story->ResonanceStepPhase(3); }
    else if (Action == TEXT("res_ch2")) { Story->ResonanceStepCycles(3); Story->ResonanceStepPhase(4); }
    else if (Action == TEXT("res_lock")) { Story->ResonanceLockChannel(); }
    else if (Action == TEXT("res_knock")) { Story->ResonanceTapKnock(Arg == TEXT("L")); }
    // --- Puzzle 4: PWR/06 Ohm's Law 48V / 30A Circuit ---
    else if (Action == TEXT("cir_probe")) { Story->CircuitProbeFeed(FCString::Atoi(*Arg)); }
    else if (Action == TEXT("cir_iso")) { Story->CircuitIsolateSelected(); }
    else if (Action == TEXT("cir_toggle")) { Story->CircuitToggleLoad(FCString::Atoi(*Arg)); }
    else if (Action == TEXT("cir_energize")) { Story->CircuitEnergize(); }
    // --- Puzzle 5: RF/17 Dual-Baseline Radar ---
    else if (Action == TEXT("sig_a"))
    {
        Story->SignalSelectStation(0);
        const int32 TargetA = FMath::RoundToInt(Story->GetContactBearing(0, 1));
        Story->SignalStepAngle(TargetA - Story->GetSignalState().AngleA);
    }
    else if (Action == TEXT("sig_b"))
    {
        Story->SignalSelectStation(1);
        const int32 TargetB = FMath::RoundToInt(Story->GetContactBearing(1, 1));
        Story->SignalStepAngle(TargetB - Story->GetSignalState().AngleB);
    }
    else if (Action == TEXT("sig_sample")) { Story->SignalSampleBearing(); }
    else if (Action == TEXT("sig_lock")) { Story->SignalSelectContact(1); Story->SignalVerifyUplink(); }
    // --- Puzzle 7: ECLSS-07 A2 Gas Mixing + Live Rhythm Knock ---
    else if (Action == TEXT("pipe_o2")) { Story->PipeAdjustO2(FCString::Atof(*Arg)); }
    else if (Action == TEXT("pipe_n2")) { Story->PipeAdjustN2(FCString::Atof(*Arg)); }
    else if (Action == TEXT("pipe_scrub")) { Story->PipeToggleScrubber(); }
    else if (Action == TEXT("pipe_commit")) { Story->PipeCommitPressurize(); }
    else if (Action == TEXT("pipe_knock")) { Story->PipeTapBeatDirect(Arg == TEXT("L")); }
    // --- Puzzle 8: MAG/09 B1 Real-Time 16s Scrolling Tape & Hold-to-Degauss ---
    else if (Action == TEXT("tape_start")) { Story->TapeEditStartTransport(); }
    else if (Action == TEXT("tape_degauss")) { Story->TapeEditSetDegaussHeld(Arg == TEXT("1")); }
    else if (Action == TEXT("tape_sel")) { Story->TapeEditSelectTrack(FCString::Atoi(*Arg)); }
    else if (Action == TEXT("tape_redact")) { Story->TapeEditToggleRedact(FCString::Atoi(*Arg)); }
    else if (Action == TEXT("tape_commit")) { Story->TapeEditCommit(); }
    // --- Puzzle 9: CX-NAV B2 Kepler Orbital Mechanics Rendezvous ---
    else if (Action == TEXT("orbit_retro")) { Story->OrbitDockRetrograde(); }
    else if (Action == TEXT("orbit_pro")) { Story->OrbitDockPrograde(); }
    else if (Action == TEXT("orbit_trim")) { Story->OrbitDockFineTrim(); }
    else if (Action == TEXT("orbit_lock")) { Story->OrbitDockConfirmLock(); }
    // --- Puzzle 10: NUR-07 A1 Obra-Dinn Visual ID & Weight Balance Deduction ---
    else if (Action == TEXT("deduct_fill"))
    {
        FString IdsStr, GrpsStr;
        if (Arg.Split(TEXT("|"), &IdsStr, &GrpsStr))
        {
            TArray<FString> IdToks, GrpToks;
            IdsStr.ParseIntoArray(IdToks, TEXT(","));
            GrpsStr.ParseIntoArray(GrpToks, TEXT(","));
            if (IdToks.Num() >= 3 && GrpToks.Num() >= 6)
            {
                TArray<int32> Groups;
                for (int32 i = 0; i < 6; ++i) Groups.Add(FCString::Atoi(*GrpToks[i]));
                Story->DeductionSetStateDirect(FCString::Atoi(*IdToks[0]), FCString::Atoi(*IdToks[1]), FCString::Atoi(*IdToks[2]), Groups);
            }
        }
    }
    else if (Action == TEXT("deduct_submit")) { Story->DeductionSubmitVerify(); }
    // --- Puzzle 11: MORSE-270 B2 Live 3D Window Brass Signal Lamp ---
    else if (Action == TEXT("morse_tap")) { Story->MorseLampTapDirect(Arg == TEXT("L")); }
}

void AAftertoneClinicCharacter::TickWalkthrough(float DeltaSeconds)
{
    if (!Story || !Story->IsWalkthroughActive()) return;

    const FName WtId = Story->GetWalkthroughId();
    if (!IsValidWalkthroughId(WtId))
    {
        FailWalkthrough(FString::Printf(TEXT("Invalid WalkthroughId='%s' in TickWalkthrough"), *WtId.ToString()));
        return;
    }

    if (WtEndingArrivalMode)
    {
        const int32 FrameIdx = Story->ConsumeWalkthroughFrameIndex();
        const FString FramePath = FPaths::Combine(
            Story->GetWalkthroughOutDir(),
            FString::Printf(TEXT("frame_%06d.png"), FrameIdx));
        FScreenshotRequest::RequestScreenshot(FramePath, /*bInShowUI=*/true, /*bAddFilenameSuffix=*/false);

        WtMoveSpeed2D = 0.f;
        --WtArrivalFramesLeft;
        if (WtArrivalFramesLeft <= 0)
        {
            const FName ActualEnding = Story->GetEndingReport().EndingId;
            if (ActualEnding != WtId)
            {
                FailWalkthrough(FString::Printf(TEXT("EndingId mismatch expected=%s actual=%s"), *WtId.ToString(), *ActualEnding.ToString()));
            }
            else
            {
                Story->FlushWalkthroughMeta(TEXT("completed"));
                UE_LOG(LogTemp, Display, TEXT("[Walkthrough] COMPLETED id=%s frames=%d"), *WtId.ToString(), Story->GetWalkthroughFrameIndex());
                FPlatformMisc::RequestExit(false);
            }
        }
        return;
    }

    if (bTravelCommitted)
    {
        ++WtTravelWaitFrames;
        if (WtTravelWaitFrames > 120)
        {
            FailWalkthrough(FString::Printf(TEXT("Level transition timeout id=%s phase=%d"), *WtId.ToString(), Story->GetWalkthroughPhase()));
        }
        return;
    }

    TArray<FWtStep> Steps;
    BuildStepsForPhase(WtId, Story->GetWalkthroughPhase(), Steps);
    if (!Steps.IsValidIndex(WtStepIdx))
    {
        FailWalkthrough(FString::Printf(TEXT("Steps exhausted without ending or level travel id=%s phase=%d idx=%d"),
            *WtId.ToString(), Story->GetWalkthroughPhase(), WtStepIdx));
        return;
    }

    const int32 FrameIdx = Story->ConsumeWalkthroughFrameIndex();
    const FString FramePath = FPaths::Combine(
        Story->GetWalkthroughOutDir(),
        FString::Printf(TEXT("frame_%06d.png"), FrameIdx));
    FScreenshotRequest::RequestScreenshot(FramePath, /*bInShowUI=*/true, /*bAddFilenameSuffix=*/false);

    const FWtStep& Step = Steps[WtStepIdx];
    const FString Mode(Step.Mode);

    if (Mode == TEXT("move"))
    {
        if (!WtStepStarted)
        {
            WtStepStarted = true;
            WtStepElapsed = 0.f;
            WtStartLoc = GetActorLocation();
            WtStartRot = GetController() ? GetController()->GetControlRotation() : GetActorRotation();
            WtStartRot.Roll = 0.f;
        }
        WtStepElapsed += DeltaSeconds;
        const float RawT = FMath::Clamp(WtStepElapsed / FMath::Max(0.05f, Step.DurationSec), 0.f, 1.f);
        const float Alpha = RawT * RawT * (3.f - 2.f * RawT);
        const FVector PrevLoc = GetActorLocation();
        const FVector CurLoc = FMath::Lerp(WtStartLoc, Step.TargetLoc, Alpha);
        SetActorLocation(CurLoc, false, nullptr, ETeleportType::TeleportPhysics);
        WtMoveSpeed2D = FMath::Clamp(FVector::Dist2D(PrevLoc, CurLoc) / FMath::Max(DeltaSeconds, 0.001f), 0.f, 220.f);

        const float EyeZ = Eyes ? Eyes->GetRelativeLocation().Z : 72.f;
        const FVector EyePos = CurLoc + FVector(0.f, 0.f, EyeZ);
        FRotator GoalRot = UKismetMathLibrary::FindLookAtRotation(EyePos, Step.LookAt);
        GoalRot.Roll = 0.f;
        const FQuat Q = FQuat::Slerp(WtStartRot.Quaternion(), GoalRot.Quaternion(), Alpha);
        const FRotator R = Q.Rotator();
        if (AController* Ctrl = GetController())
        {
            Ctrl->SetControlRotation(FRotator(FMath::Clamp(R.Pitch, -55.f, 55.f), R.Yaw, 0.f));
        }

        if (RawT >= 1.f)
        {
            ++WtStepIdx;
            WtStepStarted = false;
            WtStepElapsed = 0.f;
            WtMoveSpeed2D = 0.f;
        }
        return;
    }

    WtMoveSpeed2D = 0.f;

    if (Mode == TEXT("wait"))
    {
        WtStepElapsed += DeltaSeconds;
        if (WtStepElapsed >= Step.DurationSec)
        {
            ++WtStepIdx;
            WtStepElapsed = 0.f;
        }
        return;
    }

    if (Mode == TEXT("wait_cen_wake"))
    {
        const int32 PrevFr = FMath::FloorToInt(WtStepElapsed * 24.f);
        WtStepElapsed += DeltaSeconds;
        const int32 CurFr = FMath::FloorToInt(WtStepElapsed * 24.f);
        auto CheckLog = [&](int32 OffsetFr, const TCHAR* Asset)
        {
            if (PrevFr < OffsetFr && CurFr >= OffsetFr)
            {
                Story->LogWalkthroughAudio(Asset, 0.95f);
            }
        };
        CheckLog(73, TEXT("/Game/Audio/wake_grip"));
        CheckLog(273, TEXT("/Game/Audio/wake_rise"));
        CheckLog(333, TEXT("/Game/Audio/wake_breath"));
        CheckLog(402, TEXT("/Game/Audio/awake"));

        if (bInSeatedIdle || WtStepElapsed >= Step.DurationSec)
        {
            if (!bInSeatedIdle) EnterCenYaoSeatedIdle();
            ++WtStepIdx;
            WtStepElapsed = 0.f;
        }
        return;
    }

    if (Mode == TEXT("act"))
    {
        if (!WtStepStarted)
        {
            WtStepStarted = true;
            WtStepElapsed = 0.f;
            ExecuteWalkthroughAction(Step.Act, Step.Arg);
            Story->FlushWalkthroughMeta();
        }
        WtStepElapsed += DeltaSeconds;
        if (WtStepElapsed >= Step.DurationSec)
        {
            ++WtStepIdx;
            WtStepStarted = false;
            WtStepElapsed = 0.f;
        }
        return;
    }

    if (Mode == TEXT("assert_flag"))
    {
        const FName ReqFlag(Step.Act);
        if (!Story->HasFlag(ReqFlag))
        {
            FailWalkthrough(FString::Printf(TEXT("Milestone assertion failed: missing flag '%s' id=%s phase=%d"),
                *ReqFlag.ToString(), *WtId.ToString(), Story->GetWalkthroughPhase()));
            return;
        }
        ++WtStepIdx;
        WtStepElapsed = 0.f;
        WtStepStarted = false;
        return;
    }

    if (Mode == TEXT("wait_tape_done"))
    {
        const bool bRedact = (FCString::Strcmp(Step.Act, TEXT("1")) == 0);
        const FAftertoneTapeEditState& T = Story->GetTapeEditState();
        if (bRedact && T.bTransportPlaying && T.PlayheadSec >= 8.05f && !T.bDegaussHeld)
        {
            Story->TapeEditSetDegaussHeld(true, 1);
        }
        // Match Story->TickInteractiveConsoles clamped Dt (0.05s) so slow PNG-capture frames never outpace PlayheadSec!
        WtStepElapsed += FMath::Min(DeltaSeconds, 0.05f);
        if (T.bTransportFinished)
        {
            if (T.bDegaussHeld) Story->TapeEditSetDegaussHeld(false, 1);
            ++WtStepIdx;
            WtStepElapsed = 0.f;
            WtStepStarted = false;
        }
        else if (WtStepElapsed >= Step.DurationSec)
        {
            FailWalkthrough(FString::Printf(TEXT("MAG/09 transport timed out at playhead=%.2fs"), T.PlayheadSec));
        }
        return;
    }

    if (Mode == TEXT("phase_travel"))
    {
        const int32 NextPhase = FMath::RoundToInt(Step.TargetLoc.X);
        Story->LogWalkthroughAudio(TEXT("/Game/V23/Audio/sfx_airlock_seal"), 0.72f);
        const int32 PrevPhase = Story->GetWalkthroughPhase();
        Story->SetWalkthroughPhase(NextPhase);
        Story->FlushWalkthroughMeta();
        ++WtStepIdx;
        Story->TriggerInteract(FName(Step.Act));
        if (!bTravelCommitted)
        {
            Story->SetWalkthroughPhase(PrevPhase);
            FailWalkthrough(FString::Printf(TEXT("phase_travel door='%s' did not trigger OpenLevel id=%s phase=%d"),
                Step.Act, *WtId.ToString(), PrevPhase));
        }
        return;
    }
}
