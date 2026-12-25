#include "AftertoneStorySubsystem.h"
#include "AftertoneLoc.h"
#include "AftertonePlatformSubsystem.h"
#include "Engine/GameInstance.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformFileManager.h"
#include "HAL/PlatformProcess.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

void UAftertoneStorySubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    Collection.InitializeDependency<UAftertonePlatformSubsystem>();

    // Parse -Walkthrough BEFORE loading persistent user archives so automated walkthrough runs are 100% isolated & deterministic!
    FString WtName;
    if (FParse::Value(FCommandLine::Get(), TEXT("-Walkthrough="), WtName) && !WtName.IsEmpty())
    {
        WalkthroughId = FName(*WtName.TrimStartAndEnd());
        FString CustomOut;
        if (FParse::Value(FCommandLine::Get(), TEXT("-WalkthroughOut="), CustomOut) && !CustomOut.IsEmpty())
        {
            WalkthroughOutDir = CustomOut.TrimStartAndEnd();
        }
        else
        {
            WalkthroughOutDir = FPaths::ConvertRelativePathToFull(
                FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Walkthroughs"), WalkthroughId.ToString()));
        }
        // UE 5.8 LaunchEngineLoop strips CLI -FPS= under #if !UE_BUILD_SHIPPING, leaving -UseFixedTimeStep
        // at 30fps (0.80x slow-motion vs 24fps audio!). Enforce exact 24.000fps lockstep in Shipping too!
        FApp::SetUseFixedTimeStep(true);
        FApp::SetFixedDeltaTime(1.0 / 24.0);
        IFileManager::Get().MakeDirectory(*WalkthroughOutDir, true);
        UE_LOG(LogTemp, Display, TEXT("[Walkthrough] Active=%s OutDir=%s"), *WalkthroughId.ToString(), *WalkthroughOutDir);
        UnlockedEndings.Empty();
        UnlockedAcoustics.Empty();
        ResetNewVoyage();
        PrepareWalkthroughBranchState(WalkthroughId);
        return;
    }

    LoadUnlockedEndings();
    LoadUnlockedAcoustics();
    ResetNewVoyage();
    SyncPlatformAchievements();
}

bool UAftertoneStorySubsystem::UnlockPlatformAchievement(FName AchievementId)
{
    if (UGameInstance* GI = GetGameInstance())
    {
        if (UAftertonePlatformSubsystem* Plat = GI->GetSubsystem<UAftertonePlatformSubsystem>())
        {
            return Plat->UnlockAchievement(AchievementId);
        }
    }
    return false;
}

void UAftertoneStorySubsystem::SyncPlatformAchievements()
{
    if (UGameInstance* GI = GetGameInstance())
    {
        if (UAftertonePlatformSubsystem* Plat = GI->GetSubsystem<UAftertonePlatformSubsystem>())
        {
            Plat->SyncFromStoryProgress(this);
        }
    }
}

void UAftertoneStorySubsystem::ResetNewVoyage()
{
    CurrentRoom = TEXT("dock");
    Route = NAME_None;
    Channel = NAME_None;
    BoardedMode = NAME_None;
    SentMode = NAME_None;
    PendingSpawnTag = NAME_None;
    PendingRestoreRoom = NAME_None;
    PendingBranchJumpId = NAME_None;
    Flags.Empty();
    VisitedRooms.Empty();
    AnnouncedBannerRooms.Empty();
    Journal.Empty();
    ActiveDialogue = FAftertoneDialogueCard();
    ResetTransientPuzzleStates();
    Ending = FAftertoneEndingReport();
    PumpLeaksFixedMask = 0;
    bInsideVentTunnel = false;
    bDepressurizeActive = false;
    DepressurizeTimer = 90.0f;

    bRecLampOn = true;
    EarpieceMode = EAftertoneEarpieceMode::Radio;
    bPassTapePressed = false;
    bChartCarbonLifted = false;
    bManifestCarbonLifted = false;
    bOpeningPlayed = false;

    VisitedRooms.Add(TEXT("dock"));
    RecordJournal(
        TEXT("arrival"),
        TEXT("舱壁上的敲击"),
        TEXT("港务台让你到望潮号取回轨道信标。全员撤离的播报刚停，舱壁里面就响了三短一长。你是阿澄，望潮号从前的报务员。这次登站，要查清谁还留在里面，设法把人接回地面。"));

    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::EnsureStandaloneClinicDefaults()
{
    if (Route.IsNone())
    {
        Route = TEXT("medical");
        Flags.Add(TEXT("cell"));
        VisitedRooms.Add(TEXT("dock"));
        VisitedRooms.Add(TEXT("commons"));
        VisitedRooms.Add(TEXT("clinic"));
        RecordJournal(
            TEXT("power"),
            TEXT("电芯交给活人"),
            TEXT("已为低温诊疗室 C-07 供电。冷眠舱温度开始回升，一串间隔很长的心跳从回线里传来。有人还活着。"));
    }
    CurrentRoom = TEXT("clinic");
    VisitedRooms.Add(TEXT("clinic"));
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::EnsureStandaloneMedicalDefaults()
{
    if (Route.IsNone())
    {
        Route = TEXT("medical");
        Flags.Add(TEXT("cell"));
        Flags.Add(TEXT("awakened"));
        Flags.Add(TEXT("cen"));
        Flags.Add(TEXT("promise"));
        bRecLampOn = false;
        VisitedRooms.Add(TEXT("dock"));
        VisitedRooms.Add(TEXT("commons"));
        VisitedRooms.Add(TEXT("clinic"));
        RecordJournal(
            TEXT("power"),
            TEXT("电芯交给活人"),
            TEXT("已为低温诊疗室 C-07 供电，唤醒了轮机工程师岑遥。"));
        RecordJournal(
            TEXT("promise"),
            TEXT("你关掉了录音灯"),
            TEXT("岑遥把六个孩子的去向托付给你：他们在第七苗圃，需经潮汐泵房通行。"));
    }
    if (CurrentRoom != TEXT("pumps") && CurrentRoom != TEXT("garden") && CurrentRoom != TEXT("cradle"))
    {
        CurrentRoom = TEXT("pumps");
    }
    VisitedRooms.Add(CurrentRoom);
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::EnsureStandaloneRelayDefaults()
{
    if (Route.IsNone())
    {
        Route = TEXT("relay");
        Flags.Add(TEXT("cell"));
        VisitedRooms.Add(TEXT("dock"));
        VisitedRooms.Add(TEXT("commons"));
        RecordJournal(
            TEXT("power"),
            TEXT("一条通往站外的路"),
            TEXT("最后一块电芯已焊在货运升降井制动器上。冷眠者保持低温，声纹档案库与外环天线成为唯一出路。"));
    }
    if (CurrentRoom != TEXT("lift") && CurrentRoom != TEXT("archive") && CurrentRoom != TEXT("antenna"))
    {
        CurrentRoom = TEXT("lift");
    }
    VisitedRooms.Add(CurrentRoom);
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::ResetTransientPuzzleStates()
{
    Duplex = FAftertoneDuplexState();
    Duplex.LiveLine = IsWalkthroughActive() ? 1 : (FMath::RandBool() ? 1 : 0);
    Voiceprint = FAftertoneVoiceprintState();
    Pressure = FAftertonePressureState();
    Resonance = FAftertoneResonanceState();
    Lamp = FAftertoneLampState();
    Circuit = FAftertoneCircuitState();
    Signal = FAftertoneSignalState();
    Pipe = FAftertonePipeState();
    TapeEdit = FAftertoneTapeEditState();
    OrbitDock = FAftertoneOrbitDockState();
    Deduction = FAftertoneDeductionState();
    MorseLamp = FAftertoneMorseLampState();
    PipeHoldSource = 0;
    ResonanceHoldSource = 0;
    LampHoldSource = 0;
    MorseHoldSource = 0;
    TapeDegaussSource = 0;
    PipeGasSfxCooldown = 0.f;
    NonBlockingDialogueTimer = 0.f;
}

void UAftertoneStorySubsystem::CancelActiveHoldInputs()
{
    bool bChanged = false;
    if (Pipe.bKnockHolding || PipeHoldSource != 0 || Pipe.ActiveGasHoldValve != 0)
    {
        Pipe.bKnockHolding = false;
        Pipe.KnockHoldSec = 0.0f;
        Pipe.ActiveGasHoldValve = 0;
        PipeHoldSource = 0;
        bChanged = true;
    }
    if (Resonance.bKnockHolding || ResonanceHoldSource != 0)
    {
        Resonance.bKnockHolding = false;
        Resonance.KnockHoldSec = 0.0f;
        ResonanceHoldSource = 0;
        bChanged = true;
    }
    if (Lamp.bHoldingShutter || LampHoldSource != 0)
    {
        Lamp.bHoldingShutter = false;
        Lamp.HoldSec = 0.0f;
        LampHoldSource = 0;
        bChanged = true;
    }
    if (MorseLamp.bHoldingShutter || MorseHoldSource != 0)
    {
        MorseLamp.bHoldingShutter = false;
        MorseLamp.HoldSec = 0.0f;
        MorseHoldSource = 0;
        bChanged = true;
    }
    if (TapeEdit.bDegaussHeld || TapeDegaussSource != 0)
    {
        TapeEdit.bDegaussHeld = false;
        TapeDegaussSource = 0;
        bChanged = true;
    }
    if (bChanged)
    {
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::CloseAllConsoles()
{
    bool bChanged = false;
    if (Duplex.bOpen) { Duplex.bOpen = false; bChanged = true; }
    if (Voiceprint.bOpen) { Voiceprint.bOpen = false; bChanged = true; }
    if (Pressure.bOpen) { Pressure.bOpen = false; bChanged = true; }
    if (Resonance.bOpen || Resonance.bKnockHolding) { Resonance.bOpen = false; Resonance.bKnockHolding = false; Resonance.KnockHoldSec = 0.0f; ResonanceHoldSource = 0; bChanged = true; }
    if (Lamp.bOpen || Lamp.bHoldingShutter) { Lamp.bOpen = false; Lamp.bHoldingShutter = false; Lamp.HoldSec = 0.0f; LampHoldSource = 0; bChanged = true; }
    if (Circuit.bOpen) { Circuit.bOpen = false; bChanged = true; }
    if (Signal.bOpen) { Signal.bOpen = false; bChanged = true; }
    if (Pipe.bOpen || Pipe.bKnockHolding || Pipe.ActiveGasHoldValve != 0) { Pipe.bOpen = false; Pipe.bKnockHolding = false; Pipe.KnockHoldSec = 0.0f; Pipe.ActiveGasHoldValve = 0; PipeHoldSource = 0; bChanged = true; }
    if (TapeEdit.bOpen || TapeEdit.bTransportPlaying || TapeEdit.bDegaussHeld) { TapeEdit.bOpen = false; TapeEdit.bTransportPlaying = false; TapeEdit.bDegaussHeld = false; TapeEdit.bFastForward = false; TapeDegaussSource = 0; bChanged = true; }
    if (OrbitDock.bOpen) { OrbitDock.bOpen = false; bChanged = true; }
    if (Deduction.bOpen) { Deduction.bOpen = false; bChanged = true; }
    if (MorseLamp.bOpen || MorseLamp.bHoldingShutter) { MorseLamp.bOpen = false; MorseLamp.bHoldingShutter = false; MorseLamp.HoldSec = 0.0f; MorseHoldSource = 0; bChanged = true; }
    if (bChanged)
    {
        OnStopVoice.Broadcast();
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::RefreshLocalizedState()
{
    if (Ending.bActive)
    {
        const bool bWasPlayingFilm = Ending.bPlayingFilm;
        Ending = ComputeEndingReport();
        Ending.bActive = true;
        Ending.bPlayingFilm = bWasPlayingFilm;
    }
    if (Duplex.bOpen) Duplex.StatusText = ALOC(TEXT("先点击「静音循环播报」压低假报零干扰，再发出不同拍型，找出真正跟着你改口的活人回线。"));
    if (Voiceprint.bOpen) Voiceprint.StatusText = Voiceprint.bHasBroadcastSample
        ? ALOC(TEXT("已录下大厅广播换气样本！拖动下方时间轴或使用微调按钮，将演习原带波形与广播换气峰精准叠合。"))
        : ALOC(TEXT("请先点击「采集广播换气样本」锁定 00:00 港务报零波峰，再对齐两轨声纹。"));
    if (Pressure.bOpen) Pressure.StatusText = ALOC(TEXT("管网已密封。请结合北墙气液蓄能玻意耳定律铭牌（氮气背压驱动液压液柱，V_A=20L, V_B=60L, 旁通=20L），使双缸齐平于 4.0 MPa 且旁通归零。"));
    if (Resonance.bOpen) Resonance.StatusText = Resonance.bManualKnockStage
        ? ALOC(TEXT("通道锁相完成！面对苗圃钢门按住 [空格 / 左键] 敲出「三短一长」（<0.32s 短 / ≥0.32s 长）。"))
        : ALOC(TEXT("调节频率与相位，让明亮的绿色实线与门内传来的虚线声纹完全重合，再点击「锁定当前声道」。"));
    if (Lamp.bOpen) Lamp.StatusText = ALOC(TEXT("面对舷窗外潮汛号，按住 [空格 / 左键] 打出收货灯号「· — ·」（短闪 <0.35s / 长闪 ≥0.35s）"));
    if (Circuit.bOpen) Circuit.StatusText = Circuit.bFaultCut
        ? ALOC(TEXT("碳化击穿支路已隔离！结合右侧 48V 直流功率铭牌（I = P / 48V，上限 30 A），断开非必要负载后合闸。"))
        : ALOC(TEXT("升降机合闸即跳！用 500 V 直流兆欧表摇测四条支路对地绝缘（安全门槛 ≥ 5.0 MΩ），定位并隔离碳化爬电击穿支路。"));
    if (Signal.bOpen) Signal.StatusText = ALOC(TEXT("切换阵列 A / B 转动外环天线，在两个基线位置记录最大回波方位角，交叉锁定真实载波 K07。"));
    if (Pipe.bOpen) Pipe.StatusText = Pipe.bGasSafeLocked
        ? ALOC(TEXT("呼吸混气已稳定！请按住下方［手敲隔门］键按真实长短节奏敲出「三短一长」（<0.32s 短 / ≥0.32s 长）！"))
        : ALOC(TEXT("警告：主站再生式分子筛离线，应急富氧罐急灌致苗圃前厅纯氧过浓且 CO2 超标！请对照北墙生保规范，用 N2 稀释 O2 并投入密闭舱一次性应急 LiOH 吸附备用罐！"));
    if (TapeEdit.bOpen) TapeEdit.StatusText = ALOC(TEXT("想隐去孩子真名请点「▶ 护童脱敏（07.0s 起）」并在童声响起时亲手按住 [空格] 进行 1 kHz 偏磁抹音覆录（高频偏磁振荡线圈连按 5 秒触发热保护）；想公开原档可随时直通封装或 2× 复听。"));
    if (OrbitDock.bOpen) OrbitDock.StatusText = ALOC(TEXT("潮汛号已切入 420 km 近距 LVLH 交会走廊：当前径向偏移 Δr = +600 m、沿轨相对距离 Δx = +1200 m（1.20 km）。先发逆轨微调降高加速追近，临近时顺轨回升并用 RCS 制动锁入 ±25 m / < 0.2 m/s 靠泊门！"));
    if (Deduction.bOpen) Deduction.StatusText = ALOC(TEXT("核查方法：观察房间里 6 个孩子的衣帽颜色与身高，再对照北墙限重卡；须将内圈三人（豆子、虾米、阿照）全部放入气囊 A / B，每组 ≤ 45 kg 且阿照需有同伴陪同。"));
    if (MorseLamp.bOpen) MorseLamp.StatusText = ALOC(TEXT("窗外“潮汛号”正在闪灯等待确认！对照西侧壁板国际摩斯码表，按住遮光手柄向窗外亲手打出「收到 / 应答」字母码（短闪 <0.35s / 长闪 ≥0.35s）！"));
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::SetCurrentRoom(FName NewRoom)
{
    if (NewRoom.IsNone() || CurrentRoom == NewRoom)
    {
        return;
    }
    CurrentRoom = NewRoom;
    VisitedRooms.Add(NewRoom);
    OnStateChanged.Broadcast();
}

FName UAftertoneStorySubsystem::ConsumePendingSpawnTag()
{
    const FName Out = PendingSpawnTag;
    PendingSpawnTag = NAME_None;
    return Out;
}

FName UAftertoneStorySubsystem::ConsumePendingRestoreRoom()
{
    const FName Out = PendingRestoreRoom;
    PendingRestoreRoom = NAME_None;
    return Out;
}

bool UAftertoneStorySubsystem::ConsumePendingCrossMapLoad()
{
    const bool bOut = bPendingCrossMapLoad;
    bPendingCrossMapLoad = false;
    return bOut;
}

FName UAftertoneStorySubsystem::ConsumePendingOriginRollbackRoom()
{
    const FName Out = PendingOriginRollbackRoom;
    PendingOriginRollbackRoom = NAME_None;
    return Out;
}

FString UAftertoneStorySubsystem::ConsumePendingStartupToast()
{
    const FString Out = PendingStartupToast;
    PendingStartupToast.Empty();
    return Out;
}

void UAftertoneStorySubsystem::ClearStagedCrossMapLoad()
{
    bPendingCrossMapLoad = false;
    PendingRestoreRoom = NAME_None;
    bHasStagedSaveSnapshot = false;
    StagedSaveSnapshot = FParsedAftertoneSave();
    StagedOriginMap = NAME_None;
    StagedOriginRoom = NAME_None;
}

bool UAftertoneStorySubsystem::IsKnownRoom(FName RoomId) const
{
    return RoomId == TEXT("dock")
        || RoomId == TEXT("commons")
        || RoomId == TEXT("quarters")
        || RoomId == TEXT("clinic")
        || RoomId == TEXT("pumps")
        || RoomId == TEXT("garden")
        || RoomId == TEXT("cradle")
        || RoomId == TEXT("lift")
        || RoomId == TEXT("archive")
        || RoomId == TEXT("antenna");
}

void UAftertoneStorySubsystem::ReconcileCorrectionCopy(bool bSilent)
{
    if (Channel != TEXT("official") || HasFlag(TEXT("correctionCopy")))
    {
        return;
    }
    if (!bChartCarbonLifted && !bManifestCarbonLifted)
    {
        return;
    }

    const bool bFromManifest = bManifestCarbonLifted && (!bChartCarbonLifted || Route == TEXT("relay"));
    const FString JTitle = bFromManifest ? TEXT("升降井交接底联（00:17）") : TEXT("诊疗室交接底联（00:17）");
    const FString JText = bFromManifest
        ? TEXT("站时 00:17，梁秋左手还在签收六份儿童呼吸面罩。这份货运载重票蓝色底联可与陆禾的实名撤回一并带去艇坞联签，立刻派出复搜艇！")
        : TEXT("站时 00:17，梁秋左手签收六份儿童应急呼吸面罩的蓝色底联已就绪，可与陆禾的实名撤回一并提交港务台启动复搜艇。");

    if (bSilent)
    {
        Flags.Add(TEXT("correctionCopy"));
        bool bExists = false;
        for (const FAftertoneJournalEntry& Entry : Journal)
        {
            if (Entry.Id == TEXT("correctionCopy"))
            {
                bExists = true;
                break;
            }
        }
        if (!bExists)
        {
            FAftertoneJournalEntry NewEntry;
            NewEntry.Id = TEXT("correctionCopy");
            NewEntry.Title = JTitle;
            NewEntry.Text = JText;
            NewEntry.RoomId = CurrentRoom;
            Journal.Add(NewEntry);
        }
    }
    else
    {
        SetFlag(TEXT("correctionCopy"));
        RecordJournal(TEXT("correctionCopy"), JTitle, JText);
        NotifyToast(TEXT("已关联 00:17 蓝色交接底联！带去逃生艇坞即可联签复搜单"));
    }
}

FString UAftertoneStorySubsystem::GetRoomDisplayNameForId(FName RoomId)
{
    auto ResolveRaw = [&]() -> FString
    {
        if (RoomId == TEXT("dock")) return TEXT("回收气闸 · AX-01");
        if (RoomId == TEXT("commons")) return TEXT("潮汐大厅 · RING-00");
        if (RoomId == TEXT("quarters")) return TEXT("轮班宿舍 · Q-04");
        if (RoomId == TEXT("clinic")) return TEXT("低温诊疗室 · C-07");
        if (RoomId == TEXT("pumps")) return TEXT("潮汐泵房 · HYD-04");
        if (RoomId == TEXT("garden")) return TEXT("第七苗圃 · NUR-07");
        if (RoomId == TEXT("lift")) return TEXT("货运升降井 · PWR-06");
        if (RoomId == TEXT("archive")) return TEXT("声纹档案库 · ARC-03");
        if (RoomId == TEXT("antenna")) return TEXT("外环天线 · RF-17");
        if (RoomId == TEXT("cradle")) return TEXT("逃生艇坞 · BAY-09");
        return RoomId.ToString();
    };
    return ALOC(ResolveRaw());
}

FString UAftertoneStorySubsystem::GetCurrentRoomDisplayName() const
{
    return GetRoomDisplayNameForId(CurrentRoom);
}

void UAftertoneStorySubsystem::SetFlag(FName Flag)
{
    if (!Flags.Contains(Flag))
    {
        Flags.Add(Flag);
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::SetRecLampOn(bool bNewOn)
{
    if (bRecLampOn == bNewOn)
    {
        return;
    }
    bRecLampOn = bNewOn;

    if (!bRecLampOn && ActiveDialogue.bActive && ActiveDialogue.bWaitingForRecLampToggle)
    {
        SelectChoice(TEXT("promise"));
        return;
    }

    NotifyToast(bRecLampOn ? TEXT("耳机录音红灯：已开启 [REC]") : TEXT("耳机录音红灯：已熄灭 [OFF]"));
    OnStateChanged.Broadcast();
}

bool UAftertoneStorySubsystem::ToggleRecLamp()
{
    SetRecLampOn(!bRecLampOn);
    return bRecLampOn;
}

EAftertoneEarpieceMode UAftertoneStorySubsystem::ToggleEarpieceMode()
{
    EarpieceMode = (EarpieceMode == EAftertoneEarpieceMode::Radio)
        ? EAftertoneEarpieceMode::ContactMic
        : EAftertoneEarpieceMode::Radio;
    NotifyToast(EarpieceMode == EAftertoneEarpieceMode::ContactMic
        ? TEXT("切换至：舱壁接触拾音（贴近舱门或线缆监听内部微震）")
        : TEXT("切换至：公开无线电通道"));
    OnStateChanged.Broadcast();
    return EarpieceMode;
}

FString UAftertoneStorySubsystem::GetMissionText() const
{
    return ALOC(TEXT("查清谁还留在望潮号，设法把人接回地面。"));
}

FString UAftertoneStorySubsystem::GetCurrentObjective() const
{
    auto ResolveRaw = [&]() -> FString
    {
    if (Ending.bActive)
    {
        return TEXT("航次已抵达东海回收港。");
    }
    if (!HasFlag(TEXT("cell")))
    {
        return HasFlag(TEXT("duplex"))
            ? TEXT("回线里有个女孩要你去大厅找她母亲陆禾。先取出检修电芯解锁气闸内门。")
            : TEXT("广播仍在循环报零，舱壁却在敲响。可先在信标回线台校验谁在回话，再取出检修电芯进站。");
    }
    if (Route.IsNone())
    {
        if (CurrentRoom == TEXT("dock"))
        {
            return TEXT("电芯已取下，气闸内门已滑开。向东穿过门框进入潮汐大厅。");
        }
        if (HasFlag(TEXT("duplex")) && Channel.IsNone())
        {
            return TEXT("女孩让你问问窗外“潮汛号”的陆禾。靠近全景舷窗边的短波台接通她，配电台也在同一层。");
        }
        return TEXT("一枚电芯只能点亮一条支路。可先看大厅疏散板、北侧轮班宿舍与窗边短波，再操作配电台抉择。");
    }
    if (CurrentRoom == TEXT("pumps") && Channel == TEXT("quiet") && !HasFlag(TEXT("deliveryCode")))
    {
        return TEXT("检修井上层老严在回压管敲击！贴近南侧双管获取潮汛号收货灯号，同时可操作北墙 HYD/04 气液蓄能均压台。");
    }
    if (CurrentRoom == TEXT("cradle") && Channel == TEXT("official") && !HasFlag(TEXT("countersigned")))
    {
        if (HasFlag(TEXT("correctionCopy")))
        {
            return TEXT("已持有 00:17 蓝纸底联！在乘员核对单签下“阿澄”联签复搜单，随后操作离港终端。");
        }
        if (Route == TEXT("medical") && HasFlag(TEXT("nursery")))
        {
            return TEXT("泵房主隔门已防爆焊死无法折返诊疗室取底联，请直接操作东侧 POD-04 终端确认离港。");
        }
        return (Route == TEXT("relay"))
            ? TEXT("港务更正单尚缺 00:17 交接底联（在货运升降井载重票夹），可原路回去取证或直接离港。")
            : TEXT("港务更正单尚缺 00:17 交接底联（在诊疗室病历夹），可原路回去取证或直接离港。");
    }
    if (CurrentRoom == TEXT("cradle") && Channel == TEXT("quiet") && !HasFlag(TEXT("lampReply")))
    {
        if (HasFlag(TEXT("deliveryCode")))
        {
            return TEXT("手套已抄好收货灯号（短·长·短）！在南舷窗操作 SIG/10 信号灯给潮汛号打灯，或直接离港。");
        }
        if (Route == TEXT("medical") && HasFlag(TEXT("nursery")))
        {
            return TEXT("泵房主隔门已防爆焊死无法折返泵房听取收货灯号，请直接操作东侧 POD-04 终端确认离港。");
        }
        return (Route == TEXT("relay"))
            ? TEXT("潮汛号外舷转运臂挂载着两只蓝气瓶在窗外等灯号。可回声纹档案库翻看引航卷带盒底旧饭票取灯号，或直接离港。")
            : TEXT("潮汛号外舷转运臂挂载着两只蓝气瓶在窗外等灯号。可回泵房南侧回压管向老严问灯号，或直接离港。");
    }
    if (Route == TEXT("medical"))
    {
        if (!HasFlag(TEXT("cen")))
        {
            if (CurrentRoom != TEXT("clinic"))
            {
                return TEXT("绿色线缆已为低温诊疗室供电。前往大厅东南侧绿灯气密门，进入诊疗室唤醒岑遥。");
            }
            return HasFlag(TEXT("awakened"))
                ? TEXT("岑遥已坐起。走近与她交谈，决定是否按 [R] 熄灭耳机红灯。")
                : TEXT("冷眠舱正在复温。走近舱边按 [E] 唤醒岑遥，或按 [Q] 切接触拾音听舱内微弱心跳。");
        }
        if (CurrentRoom == TEXT("clinic") && Channel == TEXT("official") && !HasFlag(TEXT("correctionCopy")))
        {
            return TEXT("陆禾已实名撤回报零。检视工作台病历夹揭开蓝纸底联，取得 00:17 交接压痕，再进泵房。");
        }
        if (!HasFlag(TEXT("pressure")))
        {
            if (CurrentRoom == TEXT("clinic"))
            {
                return TEXT("泵房气密门已亮起绿灯。穿过南侧气密门进入潮汐泵房，先排查蒸汽漏阀再均压。");
            }
            if (!AreAllPumpLeaksFixed())
            {
                return TEXT("泵房高压管道正在喷汽失压！切 [Q] 听诊耳机巡检 4 只红色手轮阀，亲手拧死 2 只嘶嘶漏气阀！");
            }
            return TEXT("漏汽已封堵！查阅北墙玻意耳容积铭牌，在 HYD/04 气液蓄能均压台借助 N2 辅助瓶把 20L/60L 双缸配平至 4.0 MPa。");
        }
        if (!HasFlag(TEXT("well")) && !HasFlag(TEXT("nursery")))
        {
            return TEXT("双缸压差已稳，分流阀解锁！贴近南侧双管监听两侧回响，决定把唯一一罐空气送给检修井还是第七苗圃。");
        }
        if (HasFlag(TEXT("well")) && !HasFlag(TEXT("line")))
        {
            return (CurrentRoom == TEXT("clinic"))
                ? TEXT("梁秋在泵井里手指使不上劲！打开黄把手救生柜取出双锁牵引绳，带回泵房绞盘。")
                : TEXT("井口已恢复保压，但裸钢缆拉不上梁秋。穿过西侧气密门回诊疗室救生柜取双锁牵引绳！");
        }
        if (HasFlag(TEXT("well")) && !HasFlag(TEXT("rescuedLiang")))
        {
            return (CurrentRoom == TEXT("pumps"))
                ? TEXT("双锁牵引绳已到手！走到检修井口操作绞盘，亲手把保育员梁秋拉上来。")
                : TEXT("已取出双锁牵引绳，返回潮汐泵房操作井口绞盘接出梁秋。");
        }
        if (!HasFlag(TEXT("resonance")))
        {
            if (HasFlag(TEXT("nursery")))
            {
                if (bInsideVentTunnel)
                {
                    return TEXT("正在上层维修通风管廊中潜行！看准周期性蒸汽喷口间隙通过，听井底回响并从东端天窗落入苗圃前厅。");
                }
                return (CurrentRoom == TEXT("garden"))
                    ? TEXT("查阅墙面航天生保规范表，在 ECLSS-07 调出安全呼吸混气（O2/N2/CO2），再亲手按节奏敲出三短一长！")
                    : TEXT("泵房失压倒计时启动，主隔门已防爆锁死！跑向东北角黄色检修梯口钻入上层通风管绕进第七苗圃！");
            }
            return (CurrentRoom == TEXT("garden"))
                ? TEXT("操作声纹耦合器对齐两路波形，再手动回敲「三短一长」（· · · ━），让门后的孩子开门。")
                : TEXT("通往第七苗圃的东侧气密门已滑开。进入苗圃前厅，用声纹耦合器联系隔门后的孩子。");
        }
        if (!HasFlag(TEXT("boarded")))
        {
            if (HasFlag(TEXT("pattern")) && !HasFlag(TEXT("slingBag")))
            {
                return TEXT("按白鲸壁画线索：沿诊疗室→大厅折返轮班宿舍打开工具柜取折叠气囊，或在苗圃先带外圈三人撤离。");
            }
            if (HasFlag(TEXT("record")) && HasFlag(TEXT("chart")) && !HasFlag(TEXT("slingBag")) && CurrentRoom == TEXT("quarters"))
            {
                return TEXT("用岑遥的留声签名打开宿舍工具柜取出折叠气囊，即可回苗圃接出全部六个孩子。");
            }
            return TEXT("苗圃内门已经打开！走向小穗与孩子们（或与梁秋商量），清点人数安排转移至逃生艇坞。");
        }
        return TEXT("撤离队已抵达逃生艇坞！穿过东侧气密门检查乘员核对单，在 POD-04 终端确认离港。");
    }

    // Relay Branch objectives (lift -> archive -> antenna -> cradle)
    if (CurrentRoom == TEXT("lift") && Channel == TEXT("official") && !HasFlag(TEXT("correctionCopy")))
    {
        return TEXT("升降井书桌上的载重票留着 00:17 蓝纸交接底联！可先举起揭页取证，并修复北墙 PWR/06 配电柜。");
    }
    if (CurrentRoom == TEXT("archive") && Channel == TEXT("quiet") && !HasFlag(TEXT("deliveryCode")))
    {
        return TEXT("档案库南侧的引航卷带粘着旧收货灯号！查看卷带，并在北墙档案终端选择出站信道。");
    }
    if (!HasFlag(TEXT("circuit")))
    {
        return (CurrentRoom == TEXT("lift"))
            ? TEXT("查阅墙面 48V/30A 直流功率铭牌：在 PWR/06 用 500V 兆欧表隔离碳化爬电支路并减载，令总电流 ≤ 30A 合闸！")
            : TEXT("琥珀色电缆已解锁东北侧货运升降井。前往升降井修复 48V 直流主母线，升起井下封存货台。");
    }
    if (!HasFlag(TEXT("broadcast")) && !HasFlag(TEXT("ferry")))
    {
        return (CurrentRoom == TEXT("archive"))
            ? TEXT("可先听南侧事故母盘与引航卷带，再操作北墙 ARC-03 档案终端，决定唯一一次出站信道的用途。")
            : TEXT("货台已轰鸣升起！穿过东侧滑开的气密门进入声纹档案库，选择唯一一次出站信道的用途。");
    }
    if (HasFlag(TEXT("broadcast")) && !HasFlag(TEXT("seal")))
    {
        return TEXT("港务台需要第二只独立的钟！返回西侧货运升降井，从升起的封存货台拓取 00:17 铜盘机械签章。");
    }
    if (HasFlag(TEXT("broadcast")) && !HasFlag(TEXT("signed")))
    {
        return TEXT("已拓取 00:17 机械签章！在声纹档案库南侧 MAG/09 偏磁抹音覆录台校验核心铁证并决定是否用 1 kHz 脱敏童声真名。");
    }
    if (HasFlag(TEXT("ferry")) && !HasFlag(TEXT("transponder")))
    {
        return TEXT("前往声纹档案库东南侧引航卷带台，把“认船的歌”握手音写入潮汛号临时进场应答。");
    }
    if (!HasFlag(TEXT("signal")))
    {
        if (HasFlag(TEXT("ferry")))
        {
            if (CurrentRoom != TEXT("antenna"))
            {
                return TEXT("外环 270° 观景廊已解锁！前往观景廊透过落地窗用黄铜信号灯与潮汛号对答，再进行轨道交会导引。");
            }
            if (!HasFlag(TEXT("morse_ok")))
            {
                return TEXT("窗外潮汛号正在闪灯！对照西侧国际摩斯码表，操作窗边黄铜光信号灯亲手打出应答码 R（· — ·）！");
            }
            return TEXT("操作窗前 CX-NAV 近距 LVLH 轨道交会台：先逆向降高加速追近沿轨距离，再顺轨回升并用 RCS 制动圆化锁入 ±25 m 靠泊门！");
        }
        return (CurrentRoom == TEXT("antenna"))
            ? TEXT("操作观景廊中央 RF/17 双站测向仪：转动阵列 A 与 B 找到共同交会的真实回波 K07！")
            : TEXT("通往外环天线 270° 观景廊的气密门已滑开！前往观景廊完成双站测向，锁定真实载波。");
    }
    if (!HasFlag(TEXT("sent")))
    {
        if (HasFlag(TEXT("broadcast")))
        {
            return (HasFlag(TEXT("tapeRedacted")) || (HasFlag(TEXT("roster")) && HasFlag(TEXT("tape"))))
                ? TEXT("载波已锁定！操作东北侧发报碟，发送已封装的脱敏护童复录带或只读源母盘。")
                : TEXT("载波已锁定！操作东北侧发报碟向十二座回收港发送母盘（或折返轮班宿舍取身高册与演习原带以匿名保护孩子）。");
        }
        return TEXT("潮汛号已在窗外亮起绿灯航迹！操作东南侧引航信标，决定把货驳引向第七苗圃还是检修井。");
    }
    return (CurrentRoom == TEXT("cradle"))
        ? TEXT("外环上行已完成！在逃生艇坞核对联签或打信号灯，最后操作东侧 POD-04 离港终端返航。")
        : TEXT("外环任务已完成！穿过观景廊北侧亮起绿灯的气密门进入逃生艇坞，准备独自驾驶逃生艇返航。");
    };
    return ALOC(ResolveRaw());
}

FString UAftertoneStorySubsystem::BuildPeopleSummary() const
{
    auto ResolveRaw = [&]() -> FString
    {
    if (Route == TEXT("medical"))
    {
        if (HasFlag(TEXT("nursery")))
        {
            return TEXT("本艇乘员：岑遥（轮机工程师）与六名苗圃儿童（小穗、小南、晏晏、豆子、虾米、阿照）。检修井失压，保育员梁秋未能随艇离开。");
        }
        if (BoardedMode == TEXT("six"))
        {
            return TEXT("本艇乘员：岑遥、保育员梁秋与全部六名儿童（共八人齐装登艇，无一人落下）。");
        }
        return TEXT("本艇乘员：岑遥、保育员梁秋与外圈三名儿童（共五人登艇；苗圃内圈三名儿童留在保压隔舱等待下一班搜救）。");
    }
    if (SentMode == TEXT("nurseryAim"))
    {
        return TEXT("本艇乘员：报务员阿澄独自返航。窗外货驳“潮汛号”正在苗圃外轴亮起绿灯，逐一接走全部六名儿童。");
    }
    if (SentMode == TEXT("wellAim"))
    {
        return TEXT("本艇乘员：报务员阿澄独自返航。货驳“潮汛号”已把缆绳送入检修井，接出梁秋与两名受困轮机员。");
    }
    if (SentMode == TEXT("redact"))
    {
        return TEXT("本艇乘员：报务员阿澄独自带回校验副本返航。脱敏事故时间线已传遍十二港，六个孩子的坐标已交封闭救援频道。");
    }
    return TEXT("本艇乘员：报务员阿澄独自带回校验副本返航。完整署名事故母盘已传遍十二座近岸回收港与测控站，第二艘搜救艇即将出发。");
    };
    return ALOC(ResolveRaw());
}

void UAftertoneStorySubsystem::RecordJournal(FName Id, const FString& Title, const FString& Text)
{
    for (const FAftertoneJournalEntry& Entry : Journal)
    {
        if (Entry.Id == Id)
        {
            return;
        }
    }
    FAftertoneJournalEntry NewEntry;
    NewEntry.Id = Id;
    NewEntry.Title = Title;
    NewEntry.Text = Text;
    NewEntry.RoomId = CurrentRoom;
    Journal.Add(NewEntry);
    NotifyToast(FAftertoneLoc::Fmt(TEXT("手记已入账：%s"), *ALOC_COMP(Title)));
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::MarkCenYaoAwakened()
{
    const bool bFirstTime = !HasFlag(TEXT("awakened"));
    SetFlag(TEXT("awakened"));
    UnlockPlatformAchievement(TEXT("ACH_WAKE_CENYAO"));
    if (bFirstTime && !HasFlag(TEXT("cen")))
    {
        TriggerInteract(TEXT("cen"));
    }
}

void UAftertoneStorySubsystem::ShowCard(const FAftertoneDialogueCard& Card)
{
    OnStopVoice.Broadcast();
    ActiveDialogue = Card;
    ActiveDialogue.bActive = true;
    if (ActiveDialogue.bNonBlocking && ActiveDialogue.Choices.Num() == 0)
    {
        NonBlockingDialogueTimer = (ActiveDialogue.AutoDismissSec > 0.f) ? ActiveDialogue.AutoDismissSec : 7.5f;
    }
    else
    {
        NonBlockingDialogueTimer = 0.f;
    }
    OnStateChanged.Broadcast();
    if (!Card.VoiceAssetPath.IsEmpty())
    {
        OnVoiceCue.Broadcast(Card.VoiceAssetPath, Card.FaceClipName);
    }
}

void UAftertoneStorySubsystem::DismissDialogue(bool bForceCloseChoices)
{
    if (ActiveDialogue.bActive && (bForceCloseChoices || ActiveDialogue.Choices.Num() == 0))
    {
        OnStopVoice.Broadcast();
        ActiveDialogue = FAftertoneDialogueCard();
        NonBlockingDialogueTimer = 0.f;
        OnStateChanged.Broadcast();
    }
}

// ============================================================================
// COM/02 BUOY DUPLEX CONSOLE PUZZLE (mirrors puzzles.js 'duplex')
// ============================================================================
FString UAftertoneStorySubsystem::GetDuplexLineResponse(int32 LineIndex, const FString& Call) const
{
    // Live line mimics whatever cadence you tap; dead tape loop always replays SSL
    return (LineIndex == Duplex.LiveLine) ? Call : TEXT("SSL");
}

void UAftertoneStorySubsystem::OpenDuplexConsole()
{
    if (HasFlag(TEXT("duplex")))
    {
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("信标回线 · COM/02");
        Card.Title = TEXT("两张嘴");
        Card.Body = TEXT("一边还在用你的声音报“全员撤离”。另一边有个女孩会跟着你改节拍。去潮汐大厅的全景舷窗边，用短波台找她母亲陆禾。");
        ShowCard(Card);
        return;
    }
    ActiveDialogue = FAftertoneDialogueCard();
    Duplex.bOpen = true;
    Duplex.bWarn = false;
    Duplex.StatusText = Duplex.bMuted
        ? TEXT("回放监听已断开。依次敲出两种不同节奏，再对比 A / B 两条纸带，接通跟着你改拍的那一路。")
        : TEXT("监听喇叭正贴着拾音器循环你当年的演习带。请先拨断红色消音开关，停止回放监听。");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::CloseDuplexConsole()
{
    if (Duplex.bOpen)
    {
        Duplex.bOpen = false;
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::DuplexToggleMute()
{
    if (!Duplex.bOpen || Duplex.bSolved) return;
    Duplex.bMuted = true;
    Duplex.bWarn = false;
    Duplex.StatusText = TEXT("监听回放已切断！现在先后敲出「短·长·短」与「长·短·短」两组问讯，观察哪条纸带会照着你改节奏。");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::DuplexSendCall(const FString& Cadence)
{
    if (!Duplex.bOpen || Duplex.bSolved || !Duplex.bMuted) return;
    Duplex.CallsSent.Remove(Cadence);
    Duplex.CallsSent.Add(Cadence);
    Duplex.bWarn = false;
    OnPlayCadence.Broadcast(Cadence);
    const FString Name = (Cadence == TEXT("SLS")) ? ALOC(TEXT("短、长、短")) : ALOC(TEXT("长、短、短"));
    Duplex.StatusText = (Duplex.CallsSent.Num() >= 2)
        ? FAftertoneLoc::Fmt(TEXT("已发出%s。两行纸带都打印出来了：逐行比对 A / B 回线，点击接通跟着你改拍的那一路。"), *Name)
        : FAftertoneLoc::Fmt(TEXT("已发出%s。请再敲另一种节奏，看看是哪一路跟着你改口。"), *Name);
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::DuplexListenLine(int32 LineIndex)
{
    if (!Duplex.bOpen || Duplex.CallsSent.Num() == 0) return;
    const FString LastCall = Duplex.CallsSent.Last();
    const FString Reply = GetDuplexLineResponse(LineIndex, LastCall);
    OnPlayCadence.Broadcast(Reply);
    const TCHAR* LineName = (LineIndex == 0) ? TEXT("回线 A") : TEXT("回线 B");
    const FString ReplyWords = (Reply == TEXT("SLS")) ? ALOC(TEXT("短、长、短"))
        : (Reply == TEXT("LSS")) ? ALOC(TEXT("长、短、短")) : ALOC(TEXT("短、短、长"));
    Duplex.bWarn = false;
    Duplex.StatusText = FAftertoneLoc::Fmt(TEXT("正在试听 %s：%s。"), *ALOC(LineName), *ReplyWords);
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::DuplexVerifyLine(int32 LineIndex)
{
    if (!Duplex.bOpen || Duplex.bSolved || Duplex.CallsSent.Num() < 2) return;
    if (LineIndex == Duplex.LiveLine)
    {
        Duplex.bSolved = true;
        Duplex.bOpen = false;
        SetFlag(TEXT("duplex"));
        SetFlag(TEXT("buoy"));
        RecordJournal(
            TEXT("duplex"),
            TEXT("会改口的第三下"),
            TEXT("广播反复报零。停掉回放后，另一路能照着你临时改的节奏回答。对方要你到潮汐大厅，用短波找“潮汛号”的陆禾。"));

        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("信标缓存 · 实况回线");
        Card.Title = TEXT("第七次录制");
        Card.Body = TEXT("“望潮号，全员撤离。”你自己当年录的第七遍，又播了一次。刚才跟着你改节奏的那一路却没有断。耳机里响起一个女孩轻却清楚的声音：“他们说是我妈按的。你到大厅问她，别说是我让你问的。”");
        Card.VoiceAssetPath = TEXT("/Game/Audio/Voices/buoy");
        ShowCard(Card);
        NotifyToast(TEXT("实况回线已锁定 · 大厅短波已就绪"));
    }
    else
    {
        Duplex.bWarn = true;
        Duplex.StatusText = TEXT("这一路两次回的都是同一串固定回波（短、短、长）。看另一条跟着你改拍的纸带！");
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::DuplexHint()
{
    if (!Duplex.bOpen) return;
    SetFlag(TEXT("used_console_hint"));
    Duplex.bWarn = false;
    if (!Duplex.bMuted)
    {
        Duplex.StatusText = TEXT("提示：先点击上方「断开回放监听」，关掉循环播报的喇叭。");
    }
    else if (Duplex.CallsSent.Num() < 2)
    {
        Duplex.StatusText = TEXT("提示：分别点击「敲 短·长·短」和「敲 长·短·短」，纸带会留下两行对比记录。");
    }
    else
    {
        const TCHAR* Answer = (Duplex.LiveLine == 0) ? TEXT("A") : TEXT("B");
        Duplex.StatusText = FAftertoneLoc::Fmt(TEXT("提示：逐行比较纸带，只有回线 %s 两次都完全照着你的节奏回了话。"), Answer);
    }
    OnStateChanged.Broadcast();
}

// ============================================================================
// V2.0 REALTIME 3D WORLD SYSTEMS (3D PUMP VALVES, VENT TUNNEL, LIVE TIMERS)
// ============================================================================
void UAftertoneStorySubsystem::InteractPumpValve(int32 ValveIdx)
{
    if (ValveIdx < 0 || ValveIdx > 3) return;
    const bool bIsFaulty = (ValveIdx == 0 || ValveIdx == 2);
    if (!bIsFaulty)
    {
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_valve"));
        NotifyToast(FAftertoneLoc::Fmt(TEXT("V-0%d 管壁听诊静默，密封完好（无需关断）"), ValveIdx + 1));
        return;
    }
    if (IsPumpValveFixed(ValveIdx))
    {
        NotifyToast(FAftertoneLoc::Fmt(TEXT("V-0%d 故障蒸汽阀已拧紧封死"), ValveIdx + 1));
        return;
    }
    PumpLeaksFixedMask |= (1 << ValveIdx);
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_valve"));
    OnValveTurned.Broadcast(ValveIdx);
    if (AreAllPumpLeaksFixed())
    {
        SetFlag(TEXT("valves_sealed"));
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_unlock"));
        RecordJournal(TEXT("valves_sealed"), TEXT("泵房蒸汽漏口已封堵"), TEXT("通过接触式听诊在潮汐泵房定位并亲手关闭了北西 V-01 与南东 V-03 两只高压漏气红轮阀，管路恢复保压条件。"));
        NotifyToast(TEXT("两处高压蒸汽漏口已全部封死！现在可以操作北墙 HYD/04 气液蓄能均压台"));
    }
    else
    {
        NotifyToast(FAftertoneLoc::Fmt(TEXT("已亲手拧紧漏气阀 V-0%d！请继续用 [Q] 听诊寻找另一处嘶嘶喷汽的红轮阀"), ValveIdx + 1));
    }
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::SetInsideVentTunnel(bool bInVent)
{
    if (bInsideVentTunnel != bInVent)
    {
        bInsideVentTunnel = bInVent;
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::TickV20RealtimeSystems(float DeltaSeconds)
{
    const float Dt = FMath::Clamp(DeltaSeconds, 0.0f, 0.05f);

    // 0. Phase 1C S4: Firewatch-style non-blocking floating commentary auto-dismiss (inactive in walkthroughs)
    if (!IsWalkthroughActive() && ActiveDialogue.bActive && ActiveDialogue.bNonBlocking && ActiveDialogue.Choices.Num() == 0 && NonBlockingDialogueTimer > 0.f)
    {
        NonBlockingDialogueTimer = FMath::Max(0.f, NonBlockingDialogueTimer - Dt);
        if (NonBlockingDialogueTimer <= 0.f)
        {
            ActiveDialogue = FAftertoneDialogueCard();
            OnStateChanged.Broadcast();
        }
    }

    // 1. Phase 1A S3: Keep A2 bDepressurizeActive strictly for atmospheric crimson lights + crisis BGM (fake 90s arcade reset countdown removed!)

    // 2. Phase 1A S3: ECLSS-07 Stage 1 continuous hold-to-bleed/fill gas valves (zero Slate rebuild spam!)
    if (Pipe.bOpen && !Pipe.bSolved && !Pipe.bGasSafeLocked && Pipe.ActiveGasHoldValve != 0)
    {
        if (Pipe.ActiveGasHoldValve == 1)
        {
            Pipe.O2kPa = FMath::Clamp(Pipe.O2kPa - 16.0f * Dt, 5.0f, 80.0f);
        }
        else if (Pipe.ActiveGasHoldValve == 2)
        {
            Pipe.O2kPa = FMath::Clamp(Pipe.O2kPa + 12.0f * Dt, 5.0f, 80.0f);
        }
        else if (Pipe.ActiveGasHoldValve == 3)
        {
            Pipe.N2kPa = FMath::Clamp(Pipe.N2kPa + 20.0f * Dt, 10.0f, 100.0f);
        }
        else if (Pipe.ActiveGasHoldValve == 4)
        {
            Pipe.N2kPa = FMath::Clamp(Pipe.N2kPa - 16.0f * Dt, 10.0f, 100.0f);
        }
        Pipe.bWarn = false;
        Pipe.StatusText = FAftertoneLoc::Fmt(TEXT("连续气阀调节中 → 总压 %.1f kPa（目标 95–105） ｜ O2 %.1f%%（目标 19.5–23.5%%） ｜ CO2 %.2f%%"),
            GetPipeTotalKPa(), GetPipeO2Pct(), GetPipeCO2Pct());
        PipeGasSfxCooldown -= Dt;
        if (PipeGasSfxCooldown <= 0.f)
        {
            PipeGasSfxCooldown = 0.28f;
            OnPlaySfx.Broadcast((Pipe.ActiveGasHoldValve == 1 || Pipe.ActiveGasHoldValve == 4)
                ? TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss")
                : TEXT("/Game/Audio/M3/SFX/sfx_hyd_flow"));
        }
    }
    else
    {
        PipeGasSfxCooldown = 0.f;
    }

    // 3. Direct 3D Door-Knock & Brass Signal Lamp hold timers (ACU/12, ECLSS-07, MORSE-270, SIG/10)
    if (Pipe.bOpen && Pipe.bGasSafeLocked && Pipe.bKnockHolding)
    {
        Pipe.KnockHoldSec += Dt;
    }
    if (Resonance.bOpen && Resonance.bManualKnockStage && Resonance.bKnockHolding)
    {
        Resonance.KnockHoldSec += Dt;
    }
    if (MorseLamp.bOpen && MorseLamp.bHoldingShutter)
    {
        MorseLamp.HoldSec += Dt;
    }
    if (Lamp.bOpen && Lamp.bHoldingShutter)
    {
        Lamp.HoldSec += Dt;
    }

    // 4. B1 MAG/09 Live 16-Second Scrolling Tape Playhead (fake 60s lockdown countdown removed; 2x fast-forward & live transcript!)
    // v3.1: 1kHz degauss head thermal load & 1.2s thermal-protection cutout (interactive play only; walkthrough stays deterministic)
    if (TapeEdit.bOpen && !TapeEdit.bSolved && !IsWalkthroughActive())
    {
        if (TapeEdit.OverheatLockSec > 0.f)
        {
            TapeEdit.OverheatLockSec = FMath::Max(0.f, TapeEdit.OverheatLockSec - Dt);
        }
        if (TapeEdit.bDegaussHeld)
        {
            TapeEdit.DegaussHeat = FMath::Min(1.f, TapeEdit.DegaussHeat + Dt / 5.0f);
            if (TapeEdit.DegaussHeat >= 1.f)
            {
                TapeEdit.bDegaussHeld = false;
                TapeDegaussSource = 0;
                TapeEdit.OverheatLockSec = 1.2f;
                TapeEdit.bWarn = true;
                TapeEdit.StatusText = TEXT("高频偏磁振荡线圈过热！热保护断电 1.2 秒——请在 [4][5][6] 童声段内短促点射、间歇散热，不要一直死按。");
                OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_breaker_trip"));
                OnStateChanged.Broadcast();
            }
        }
        else if (TapeEdit.DegaussHeat > 0.f)
        {
            TapeEdit.DegaussHeat = FMath::Max(0.f, TapeEdit.DegaussHeat - 0.35f * Dt);
        }
    }

    if (TapeEdit.bOpen && !TapeEdit.bSolved && TapeEdit.bTransportPlaying)
    {
        static const TCHAR* SegTranscripts[6] = {
            TEXT("[1] 00:00 港务假报零：“望潮号，全员撤离。”（重复换气底噪——核心铁证，切勿抹音）"),
            TEXT("[2] 00:02 搜救艇掉头：“收到报零，搜救艇即刻转向返航。”（核心铁证，切勿抹音）"),
            TEXT("[3] 00:17 铜盘独立齿痕：未接站网的机械钟咬在零点十七分（核心铁证，切勿抹音）"),
            TEXT("[4] 00:17 童声报数（上）：“我是小穗，旁边是小南，外面怎么没人说话……”（按住 [空格] 1 kHz 偏磁抹音护童）"),
            TEXT("[5] 00:18 童声报数（中）：“晏晏和豆子都在，我们数到五，怎么还不开门……”（按住 [空格] 1 kHz 偏磁抹音护童）"),
            TEXT("[6] 00:18 童声报数（下）：“虾米别哭，阿照鞋带我帮他系好了——那我们是什么？”（按住 [空格] 1 kHz 偏磁抹音护童）"),
        };

        const float SpeedMul = (TapeEdit.bFastForward && !IsWalkthroughActive()) ? 2.0f : 1.0f;
        const float PrevSec = TapeEdit.PlayheadSec;
        TapeEdit.PlayheadSec = FMath::Min(16.0f, TapeEdit.PlayheadSec + Dt * SpeedMul);
        const int32 Seg = FMath::Clamp(FMath::FloorToInt(TapeEdit.PlayheadSec / 2.666f), 0, 5);
        const int32 PrevSeg = FMath::Clamp(FMath::FloorToInt(PrevSec / 2.666f), 0, 5);
        TapeEdit.SelectedTrack = Seg;
        TapeEdit.LiveTranscript = SegTranscripts[Seg];

        if (Seg != PrevSeg)
        {
            OnTapeSpin.Broadcast();
            if (Seg == 0 && !IsWalkthroughActive())
            {
                OnPlaySfx.Broadcast(TEXT("/Game/Audio/Voices/buoy"));
            }
            else if (Seg < 3)
            {
                OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_osc_tone_ref"));
            }
            else
            {
                OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_pipe_child_taps"));
            }
        }

        if (TapeEdit.bDegaussHeld)
        {
            if ((TapeEdit.RedactMask & (1 << Seg)) == 0)
            {
                TapeEdit.RedactMask |= (1 << Seg);
                OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_osc_tone_own"));
                if (Seg < 3)
                {
                    TapeEdit.bWarn = true;
                    TapeEdit.StatusText = FAftertoneLoc::Fmt(TEXT("警报！刚在核心铁证段 [%d] 按下了偏磁抹音键，证据链已受损！请点击「↺ 跳回 07.0s」或「倒带重录」！"), Seg + 1);
                }
                else
                {
                    TapeEdit.bWarn = false;
                    TapeEdit.StatusText = FAftertoneLoc::Fmt(TEXT("1 kHz 偏磁抹音覆录命中！已替孩子隐去音轨 [%d] 真名！"), Seg + 1);
                }
                OnStateChanged.Broadcast();
            }
        }

        if (TapeEdit.PlayheadSec >= 16.0f)
        {
            TapeEdit.bTransportPlaying = false;
            TapeEdit.bTransportFinished = true;
            TapeEdit.bDegaussHeld = false;
            TapeEdit.bFastForward = false;
            TapeDegaussSource = 0;
            const bool bCoreOk = (TapeEdit.RedactMask & 0x07) == 0;
            const int32 KidBits = (TapeEdit.RedactMask >> 3) & 0x07;
            if (!bCoreOk)
            {
                TapeEdit.bWarn = true;
                TapeEdit.StatusText = TEXT("走带结束，但核心铁证 [1]-[3] 遭到误抹音！请点击「↺ 跳回 07.0s」恢复铁证并重新护童。");
            }
            else if (KidBits == 0x07)
            {
                TapeEdit.bWarn = false;
                TapeEdit.StatusText = TEXT("走带完成！三段核心铁证 100% 完好，全部三段童声真名已实机 1 kHz 偏磁抹音覆录脱敏——可封装［脱敏护童母盘］！");
            }
            else if (KidBits == 0)
            {
                TapeEdit.bWarn = false;
                TapeEdit.StatusText = TEXT("走带完成！六段原始录音一字未删——可封装［完整实名母盘］，或点击「护童脱敏（07.0s 起）」隐去孩子姓名。");
            }
            else
            {
                TapeEdit.bWarn = true;
                TapeEdit.StatusText = TEXT("走带完成，但漏覆录了部分童声段！点击「↺ 跳回 07.0s」即可直接从童声前 1 秒重试，无需重听前段。");
            }
            OnStateChanged.Broadcast();
        }
    }
}

// ============================================================================
// v3.3 DUAL-TRACK VOICEPRINT OVERLAY ALIGNER (ACT 1 QUARTERS TAPE vs BROADCAST)
// ============================================================================
float UAftertoneStorySubsystem::ComputeVoiceprintCoherence(float OffsetMs) const
{
    const float AbsMs = FMath::Abs(OffsetMs);
    const float MainPeak = FMath::Exp(-0.5f * FMath::Square(AbsMs / 82.0f));
    const float Sidelobe = 0.22f * FMath::Exp(-0.5f * FMath::Square((AbsMs - 260.0f) / 48.0f));
    return FMath::Clamp(MainPeak + Sidelobe, 0.0f, 1.0f);
}

void UAftertoneStorySubsystem::VoiceprintSampleBroadcast()
{
    const bool bFirst = !HasFlag(TEXT("broadcast_sample"));
    SetFlag(TEXT("broadcast_sample"));
    Voiceprint.bHasBroadcastSample = true;
    if (bFirst)
    {
        RecordJournal(
            TEXT("broadcast_sample"),
            TEXT("已采样：全员撤离广播换气波形"),
            TEXT("用 [R] 录制了气闸与大厅循环播报《望潮号，全员撤离》中的固定换气尾音。前往轮班宿舍床头磁带机 [E]，将演习原带声纹与之叠合比对。"));
        NotifyToast(TEXT("已录下《全员撤离》广播换气声纹样本！前往轮班宿舍床头磁带机 [E] 进行双轨叠合比对"));
    }
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::OpenVoiceprintConsole()
{
    ActiveDialogue = FAftertoneDialogueCard();
    CloseAllConsoles();
    Voiceprint.bOpen = true;
    Voiceprint.bHasBroadcastSample = HasFlag(TEXT("broadcast_sample"));
    Voiceprint.bSolved = HasFlag(TEXT("voiceprint_matched")) || HasFlag(TEXT("tape"));
    if (Voiceprint.bSolved)
    {
        Voiceprint.OffsetMs = 0.0f;
    }
    Voiceprint.MatchCoherence = ComputeVoiceprintCoherence(Voiceprint.OffsetMs);
    Voiceprint.bWarn = false;
    Voiceprint.StatusText = Voiceprint.bHasBroadcastSample
        ? TEXT("已载入 [R] 实录的广播换气样本（上轨）。拖动下方波形、滚动滚轮或按 [A/D] 滑动宿舍原带（下轨），将两处换气波峰叠合至重合（偏差 ≤ ±35 ms）！")
        : TEXT("上轨为 COM/02 报零循环参考波，下轨为宿舍床头演习原带（在气闸/大厅按 [R] 亦可实录换气样本）。拖动波形、滚轮或按 [A/D] 将双轨叠合锁死！");
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_tape_reel"));
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::CloseVoiceprintConsole()
{
    if (Voiceprint.bOpen)
    {
        Voiceprint.bOpen = false;
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::VoiceprintSetOffset(float NewOffsetMs, bool bBroadcast)
{
    if (!Voiceprint.bOpen || Voiceprint.bSolved) return;
    Voiceprint.OffsetMs = FMath::Clamp(NewOffsetMs, -600.0f, 600.0f);
    Voiceprint.MatchCoherence = ComputeVoiceprintCoherence(Voiceprint.OffsetMs);
    const float AbsMs = FMath::Abs(Voiceprint.OffsetMs);
    Voiceprint.bWarn = false;
    if (AbsMs <= 35.0f)
    {
        Voiceprint.StatusText = FAftertoneLoc::Fmt(TEXT("★ 双轨换气声纹高度共振（偏差 %+.0f ms，相干度 %.0f%%）——点击「锁定声纹重合」封存独立报时轨！"),
            Voiceprint.OffsetMs, Voiceprint.MatchCoherence * 100.0f);
    }
    else if (AbsMs <= 120.0f)
    {
        Voiceprint.StatusText = FAftertoneLoc::Fmt(TEXT("已接近换气波峰！当前偏差 %+.0f ms（相干度 %.0f%%），微调 %s 令双轨绿线完全重叠。"),
            Voiceprint.OffsetMs, Voiceprint.MatchCoherence * 100.0f,
            *ALOC((Voiceprint.OffsetMs < 0.f) ? TEXT("向右 [D / +]") : TEXT("向左 [A / -]")));
    }
    else
    {
        Voiceprint.StatusText = FAftertoneLoc::Fmt(TEXT("双轨相位错开（偏差 %+.0f ms，相干度 %.0f%%）——尝试将下轨 %s 滑动对准上轨换气峰。"),
            Voiceprint.OffsetMs, Voiceprint.MatchCoherence * 100.0f,
            *ALOC((Voiceprint.OffsetMs < 0.f) ? TEXT("向右 [D / +]") : TEXT("向左 [A / -]")));
    }
    // P0-1 fix: reactive Slate bindings update every tick without destroying SVisualVoiceprintWidget mid-drag!
    if (bBroadcast)
    {
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::VoiceprintShiftOffset(float DeltaMs, bool bBroadcast)
{
    VoiceprintSetOffset(Voiceprint.OffsetMs + DeltaMs, bBroadcast);
}

void UAftertoneStorySubsystem::VoiceprintCommitMatch()
{
    if (!Voiceprint.bOpen) return;
    const float AbsMs = FMath::Abs(Voiceprint.OffsetMs);
    if (AbsMs > 35.0f)
    {
        Voiceprint.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/SFX/sfx_rec_click"));
        Voiceprint.StatusText = FAftertoneLoc::Fmt(TEXT("声纹尚未重合（当前偏差 %+.0f ms，须收敛至 ±35 ms 内）！请继续微调 %s 对齐换气峰。"),
            Voiceprint.OffsetMs, *ALOC((Voiceprint.OffsetMs < 0.f) ? TEXT("向右 [D]") : TEXT("向左 [A]")));
        OnStateChanged.Broadcast();
        return;
    }

    Voiceprint.OffsetMs = 0.0f;
    Voiceprint.MatchCoherence = 1.0f;
    Voiceprint.bSolved = true;
    Voiceprint.bOpen = false;
    Voiceprint.bWarn = false;
    SetFlag(TEXT("voiceprint_matched"));
    SetFlag(TEXT("tape"));
    UnlockPlatformAchievement(TEXT("ACH_VOICEPRINT_SYNC"));
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/SFX/sfx_duplex_lock"));
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_tape_reel"));
    RecordJournal(
        TEXT("tape"),
        TEXT("双轨声纹叠合铁证 · 演习原带"),
        TEXT("将宿舍床头演习原带与全员撤离循环广播精确叠合后，换气尾音与底噪波峰 100% 重合——报零广播实为三年前旧演习带重播！你已提取其中的独立报时轨。"));

    FAftertoneDialogueCard Card;
    Card.Speaker = TEXT("声纹叠合锁定 · 100% 匹配");
    Card.Title = TEXT("不完美的东西才好认");
    Card.Body = TEXT("双轨波形合二为一的瞬间，卷轴沙沙声里跳出同一口换气。一个小女孩数到五先笑出声，年轻的你说：“这遍不算。”远处岑遥笑着答：“留着吧，不完美的东西才好认。”你彻底锁定了报零重播的铁证，并把独立报时轨收入耳机。");
    Card.bNonBlocking = !IsWalkthroughActive();
    Card.AutoDismissSec = 9.0f;
    ShowCard(Card);
}

// ============================================================================
// HYD/04 BOYLE'S LAW ASYMMETRIC VOLUME & N2 BOOSTER EQUALIZATION (M3 PUMPS - V2.0)
// ============================================================================
void UAftertoneStorySubsystem::OpenPressureConsole()
{
    if (HasFlag(TEXT("pressure")))
    {
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("气液蓄能均压台 · HYD/04");
        Card.Title = TEXT("双缸齐平 · 液压联锁已解除");
        Card.Body = TEXT("主缸 (20 L) 与副缸 (60 L) 氮气背压蓄能器稳定齐平于 4.0 MPa 红线，旁通回流罐已归零。右侧储气分流阀的液压联锁保持开启状态。");
        ShowCard(Card);
        return;
    }
    if (!AreAllPumpLeaksFixed())
    {
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss"));
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("气液蓄能均压台 · 管网失压闭锁");
        Card.Title = TEXT("泵房蒸汽管路正在漏气！");
        Card.Body = TEXT("主干管道发出尖锐泄压啸叫，气液蓄能均压台无法建立有效氮气背压。先按 [Q] 切换接触式听诊耳机，在潮汐泵房巡检四只红色手轮阀，听音找出并亲手拧死两处正在喷汽的故障阀，再回来做双缸均压。");
        ShowCard(Card);
        NotifyToast(TEXT("请先在泵房现场用 [Q] 听诊定位并关闭 2 只喷汽红轮阀！"));
        return;
    }
    ActiveDialogue = FAftertoneDialogueCard();
    CloseAllConsoles();
    Pressure.bOpen = true;
    Pressure.bWarn = false;
    Pressure.StatusText = TEXT("管网已密封。请结合北墙气液蓄能玻意耳定律铭牌（氮气背压驱动液压液柱，V_A=20L, V_B=60L, 旁通=20L），使双缸齐平于 4.0 MPa 且旁通归零。");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::ClosePressureConsole()
{
    if (Pressure.bOpen)
    {
        Pressure.bOpen = false;
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::PressureToggleBypassValve()
{
    if (!Pressure.bOpen || Pressure.bSolved) return;
    Pressure.bBypassLeakOpen = !Pressure.bBypassLeakOpen;
    Pressure.bWarn = false;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_valve"));
    Pressure.StatusText = Pressure.bBypassLeakOpen
        ? TEXT("旁通支路已敞开，管路高压将持续泄入旁通罐。")
        : TEXT("旁通漏气支路已关严。你可以启动压气回收泵将旁通罐残留的 2.0 MPa×20L（40 MPa·L）气量抽入副缸，或直接排空。");
    CheckPressureSolved();
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::PressureDrainBypassTank()
{
    if (!Pressure.bOpen || Pressure.bSolved) return;
    if (Pressure.bBypassLeakOpen)
    {
        Pressure.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss"));
        Pressure.StatusText = TEXT("旁通阀未关闭，高压持续倒灌，无法排空！");
        OnStateChanged.Broadcast();
        return;
    }
    Pressure.BypassMPa = 0.0f;
    Pressure.bWarn = false;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_flow"));
    Pressure.StatusText = TEXT("旁通回流罐已直接排空（0.0 MPa，放弃了 40 MPa·L 余压）。当前总气量 = P_A·20 + P_B·60。");
    CheckPressureSolved();
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::PressureRecoverBypass()
{
    if (!Pressure.bOpen || Pressure.bSolved) return;
    if (Pressure.bBypassLeakOpen)
    {
        Pressure.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss"));
        Pressure.StatusText = TEXT("无法回收！请先关断旁通漏气支路。");
        OnStateChanged.Broadcast();
        return;
    }
    if (Pressure.BypassMPa <= 0.05f)
    {
        Pressure.StatusText = TEXT("旁通罐已无余压可回收（0.0 MPa）。");
        OnStateChanged.Broadcast();
        return;
    }
    // Conservation of P*V: 2.0 MPa * 20 L = 40 MPa*L -> into 60 L Sub tank = +0.667 MPa!
    const float GasMass = Pressure.BypassMPa * 20.0f;
    Pressure.SubMPa = FMath::Clamp(Pressure.SubMPa + GasMass / 60.0f, 0.0f, 8.0f);
    Pressure.BypassMPa = 0.0f;
    Pressure.bWarn = false;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_flow"));
    const float TotalPV = Pressure.MainMPa * 20.0f + Pressure.SubMPa * 60.0f;
    Pressure.StatusText = FAftertoneLoc::Fmt(TEXT("压气回收泵已将旁通 40 MPa·L 余压抽入副缸 B（现 %.2f MPa）！当前总气量 P·V = %.0f MPa·L（目标 4.0×80 = 320 MPa·L）。"),
        Pressure.SubMPa, TotalPV);
    CheckPressureSolved();
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::PressureInjectN2()
{
    if (!Pressure.bOpen || Pressure.bSolved) return;
    if (Pressure.bBypassLeakOpen)
    {
        Pressure.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss"));
        Pressure.StatusText = TEXT("旁通漏气阀仍未关闭，氮气冲入后立刻泄光！请先关断旁通阀。");
        OnStateChanged.Broadcast();
        return;
    }
    if (Pressure.N2ChargesLeft <= 0)
    {
        Pressure.bWarn = true;
        Pressure.StatusText = TEXT("N2 辅助瓶已用完。若总气量低于 320 MPa·L，请点击下方「重置均压台」重新配平。");
        OnStateChanged.Broadcast();
        return;
    }
    --Pressure.N2ChargesLeft;
    // Standard N2 injection: +120 MPa*L (+2.0 MPa into 60 L Sub B) — if only 40 MPa*L short (player drained bypass), auto-meter clean +40 MPa*L top-up!
    const float CurPV = Pressure.MainMPa * 20.0f + Pressure.SubMPa * 60.0f;
    const float AddPV = (CurPV >= 265.0f && CurPV <= 295.0f) ? 40.0f : 120.0f;
    Pressure.SubMPa = FMath::Clamp(Pressure.SubMPa + AddPV / 60.0f, 0.0f, 8.0f);
    Pressure.bWarn = false;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_flow"));
    const float NewPV = Pressure.MainMPa * 20.0f + Pressure.SubMPa * 60.0f;
    Pressure.StatusText = FAftertoneLoc::Fmt(TEXT("N2 辅助瓶向副缸 B 注入 +%.0f MPa·L！当前总气量 P·V = %.0f / 320 MPa·L（剩余 %d 瓶）。"),
        AddPV, NewPV, Pressure.N2ChargesLeft);
    CheckPressureSolved();
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::PressureEqualizeBoyle()
{
    if (!Pressure.bOpen || Pressure.bSolved) return;
    if (Pressure.bBypassLeakOpen || Pressure.BypassMPa > 0.05f)
    {
        Pressure.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss"));
        Pressure.StatusText = TEXT("旁通回路未隔离归零，打开连通阀将导致失压！请先处理旁通支路。");
        OnStateChanged.Broadcast();
        return;
    }
    const float TotalPV = Pressure.MainMPa * 20.0f + Pressure.SubMPa * 60.0f;
    const float Peq = FMath::RoundToFloat((TotalPV / 80.0f) * 100.0f) / 100.0f;
    Pressure.MainMPa = Peq;
    Pressure.SubMPa = Peq;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_flow"));
    if (FMath::Abs(Peq - 4.0f) <= 0.15f)
    {
        Pressure.bWarn = false;
        CheckPressureSolved();
    }
    else if (Peq < 3.85f)
    {
        Pressure.bWarn = true;
        Pressure.StatusText = (Pressure.N2ChargesLeft > 0)
            ? FAftertoneLoc::Fmt(TEXT("玻意耳定律结果：总气量 %.0f MPa·L 平摊进 80 L 后双缸仅 %.2f MPa（低于 4.00 MPa 解锁线）！需向副缸补入氮气。"), TotalPV, Peq)
            : FAftertoneLoc::Fmt(TEXT("双缸仅 %.2f MPa 且 N2 储瓶已耗尽！请点击右下角「重置均压台」恢复初始气量与储瓶重来。"), Peq);
    }
    else
    {
        Pressure.bWarn = true;
        Pressure.StatusText = FAftertoneLoc::Fmt(TEXT("双缸过压至 %.2f MPa（高于 4.00 MPa 红线）！请点击下方「微调泄压」卸除多余压力。"), Peq);
    }
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::PressureEngineerBypassSolve()
{
    if (!Pressure.bOpen || Pressure.bSolved) return;
    if (!HasFlag(TEXT("uv_pumps")))
    {
        Pressure.bWarn = true;
        Pressure.StatusText = TEXT("未找到老严的稳压暗记——用 365nm UV 紫外灯 [V] 照射泵房红阀上方可发现荧光粉笔间歇泄压窗参数。");
        OnStateChanged.Broadcast();
        return;
    }
    Pressure.bBypassLeakOpen = false;
    Pressure.BypassMPa = 0.0f;
    Pressure.MainMPa = 4.0f;
    Pressure.SubMPa = 4.0f;
    Pressure.bWarn = false;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_flow"));
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/SFX/sfx_duplex_lock"));
    NotifyToast(TEXT("★ UV 暗记生效：按老严红阀粉笔 3.4s 间歇泄压窗直切旁通稳压阀，双缸一步锁死 4.00 MPa！"));
    CheckPressureSolved();
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::PressureTransfer(float DeltaMPa)
{
    if (!Pressure.bOpen || Pressure.bSolved) return;
    if (Pressure.bBypassLeakOpen)
    {
        Pressure.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss"));
        Pressure.StatusText = TEXT("旁通漏气支路未关闭！");
        OnStateChanged.Broadcast();
        return;
    }
    // Fine trim (+/- 40 MPa*L on 60L Sub tank) so player can NEVER soft-lock even after mistakes!
    Pressure.SubMPa = FMath::Clamp(Pressure.SubMPa + (DeltaMPa > 0.f ? (40.0f / 60.0f) : (-40.0f / 60.0f)), 0.0f, 8.0f);
    Pressure.bWarn = false;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_flow"));
    const float TotalPV = Pressure.MainMPa * 20.0f + Pressure.SubMPa * 60.0f;
    Pressure.StatusText = FAftertoneLoc::Fmt(TEXT("副缸微调完成：当前总气量 P·V = %.0f MPa·L（预测连通均衡压 %.2f MPa）。"), TotalPV, TotalPV / 80.0f);
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::CheckPressureSolved()
{
    if (Pressure.bSolved) return;
    if (!Pressure.bBypassLeakOpen && Pressure.BypassMPa <= 0.05f &&
        FMath::Abs(Pressure.MainMPa - 4.0f) <= 0.15f && FMath::Abs(Pressure.SubMPa - 4.0f) <= 0.15f)
    {
        Pressure.bSolved = true;
        Pressure.bOpen = false;
        SetFlag(TEXT("pressure"));
        UnlockPlatformAchievement(TEXT("ACH_HYD04_BALANCED"));
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_unlock"));
        RecordJournal(
            TEXT("pressure"),
            TEXT("气液蓄能均压台解锁"),
            TEXT("先封堵泵房两处漏汽红轮阀，再回收旁通氮气余压并借助 N2 辅助瓶补齐 320 MPa·L 总气量，使 20L 主缸与 60L 副缸氮气背压蓄能器齐平于 4.00 MPa，驱动右侧储气分流阀液压联锁解除。"));

        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("岑遥");
        Card.Title = TEXT("最后一罐空气");
        Card.Body = TEXT("雾从玻璃后面退开，双缸绿灯同时亮起。耳机里传来岑遥发紧的声音：“左管通井底，右管通孩子们睡觉的地方。保压灯亮一次，只够打开一边。”");
        Card.VoiceAssetPath = TEXT("/Game/Audio/M3/Voices/last");
        ShowCard(Card);
        NotifyToast(TEXT("气液蓄能均压完成 · 储气分流阀液压联锁解除！"));
    }
}

void UAftertoneStorySubsystem::PressureReset()
{
    if (!Pressure.bOpen || Pressure.bSolved) return;
    Pressure.bBypassLeakOpen = true;
    Pressure.MainMPa = 8.0f;
    Pressure.SubMPa = 0.0f;
    Pressure.BypassMPa = 2.0f;
    Pressure.N2ChargesLeft = 2;
    Pressure.bWarn = false;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_valve"));
    Pressure.StatusText = TEXT("均压台已重置至初始状态（主缸 8.0 MPa / 副缸 0.0 MPa / 旁通 2.0 MPa / N2 辅助瓶 2 瓶）。");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::PressureHint()
{
    if (!Pressure.bOpen) return;
    SetFlag(TEXT("used_console_hint"));
    Pressure.bWarn = false;
    Pressure.StatusText = TEXT("物理原理参考：HYD/04 为氮气背压驱动液压联锁的气液蓄能均压台，目标 P_final = 4.00 MPa，气腔总容积 V_A + V_B = 80 L，因此总气量 P·V 须达 320 MPa·L（160 + 40 + 120）。");
    OnStateChanged.Broadcast();
}

// ============================================================================
// ACU/12 ACOUSTIC COUPLER CRT + MANUAL SSSL KNOCK CONSOLE (M3 SEVENTH NURSERY)
// ============================================================================
void UAftertoneStorySubsystem::GetResonanceTarget(int32 ChannelIdx, int32& OutCycles, int32& OutPhase) const
{
    if (ChannelIdx == 0)
    {
        OutCycles = 4; // 100 Hz
        OutPhase = 3;  // 135 deg
    }
    else
    {
        OutCycles = 6; // 150 Hz
        OutPhase = 5;  // 225 deg
    }
}

void UAftertoneStorySubsystem::OpenResonanceConsole()
{
    if (HasFlag(TEXT("resonance")))
    {
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("小穗");
        Card.Title = TEXT("先敲后开");
        Card.Body = TEXT("“我们每次进门都敲这个。大人总是只问里面有没有人，其实我们也想知道，外面是谁。”");
        ShowCard(Card);
        return;
    }
    ActiveDialogue = FAftertoneDialogueCard();
    CloseAllConsoles();
    Resonance.bOpen = true;
    Resonance.bWarn = false;
    Resonance.StatusText = Resonance.bManualKnockStage
        ? TEXT("声道已清晰！门后的孩子在等你的暗号——请按下方敲击键亲手打出「三短一长」（· · · ━）。")
        : TEXT("调节频率与相位，让明亮的绿色实线与门内传来的虚线声纹完全重合，再点击「锁定当前声道」。");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::CloseResonanceConsole()
{
    if (Resonance.bOpen)
    {
        Resonance.bOpen = false;
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::ResonanceStepCycles(int32 Delta)
{
    if (!Resonance.bOpen || Resonance.bSolved || Resonance.bManualKnockStage) return;
    Resonance.Cycles = FMath::Clamp(Resonance.Cycles + Delta, 2, 8);
    Resonance.bWarn = false;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_osc_tone_own"));
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::ResonanceStepPhase(int32 Delta)
{
    if (!Resonance.bOpen || Resonance.bSolved || Resonance.bManualKnockStage) return;
    Resonance.Phase = (Resonance.Phase + Delta + 8) % 8;
    Resonance.bWarn = false;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_osc_tone_own"));
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::ResonanceAudition(bool bReference)
{
    if (!Resonance.bOpen) return;
    OnPlaySfx.Broadcast(bReference ? TEXT("/Game/Audio/M3/SFX/sfx_osc_tone_ref") : TEXT("/Game/Audio/M3/SFX/sfx_osc_tone_own"));
    int32 TC = 4, TP = 3;
    GetResonanceTarget(Resonance.ChannelIndex, TC, TP);
    Resonance.StatusText = bReference
        ? FAftertoneLoc::Fmt(TEXT("试听门内接收声纹：目标波峰约 %d Hz，相位偏移 %d°。"), TC * 25, TP * 45)
        : FAftertoneLoc::Fmt(TEXT("试听本机输出声纹：当前 %d Hz，相位 %d°。"), Resonance.Cycles * 25, Resonance.Phase * 45);
    Resonance.bWarn = false;
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::ResonanceLockChannel()
{
    if (!Resonance.bOpen || Resonance.bSolved || Resonance.bManualKnockStage) return;
    int32 TC = 4, TP = 3;
    GetResonanceTarget(Resonance.ChannelIndex, TC, TP);
    if (Resonance.Cycles == TC && Resonance.Phase == TP)
    {
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/SFX/sfx_duplex_lock"));
        if (Resonance.ChannelIndex == 0)
        {
            Resonance.ChannelIndex = 1;
            Resonance.Cycles = 3;
            Resonance.Phase = 1;
            Resonance.bWarn = false;
            Resonance.StatusText = TEXT("通道 1 已锁定！现在对齐通道 2 的高频谐波，消除钢板最后的差频杂音。");
        }
        else
        {
            Resonance.bManualKnockStage = true;
            Resonance.bKnockHolding = false;
            Resonance.KnockHoldSec = 0.0f;
            Resonance.KnockStageHint = 0;
            Resonance.KnockInput.Empty();
            Resonance.bWarn = false;
            Resonance.StatusText = TEXT("声道已清晰！面对苗圃钢门按住 [空格 / 左键] 亲手敲出「三短一长」（短 <0.32s / 长 ≥0.32s）");
            if (!IsWalkthroughActive())
            {
                NotifyToast(TEXT("双向声道已锁定！现在直接面对苗圃钢门按住 [空格 / 左键] 敲出「三短一长」"));
            }
        }
    }
    else
    {
        Resonance.bWarn = true;
        Resonance.StatusText = (Resonance.Cycles != TC)
            ? TEXT("波峰数量还没对上（频率差频过大）。先调频率让实线与虚线的波峰一样多！")
            : TEXT("波峰数对了，但波形左右错位。微调相位让绿线与虚线完全重合！");
    }
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::ResonanceKnockPress(int32 InputSource)
{
    if (!Resonance.bOpen || Resonance.bSolved || !Resonance.bManualKnockStage) return;
    if (Resonance.bKnockHolding && InputSource != 0 && ResonanceHoldSource != 0 && ResonanceHoldSource != InputSource) return;
    ResonanceHoldSource = InputSource;
    Resonance.bKnockHolding = true;
    Resonance.KnockHoldSec = 0.0f;
}

void UAftertoneStorySubsystem::ResonanceKnockRelease(int32 InputSource)
{
    if (!Resonance.bOpen || Resonance.bSolved || !Resonance.bManualKnockStage || !Resonance.bKnockHolding) return;
    if (InputSource != 0 && ResonanceHoldSource != 0 && ResonanceHoldSource != InputSource) return;
    const bool bLong = (Resonance.KnockHoldSec >= 0.32f);
    Resonance.bKnockHolding = false;
    Resonance.KnockHoldSec = 0.0f;
    ResonanceHoldSource = 0;
    ResonanceTapKnock(bLong);
}

void UAftertoneStorySubsystem::ResonanceTapKnock(bool bLong)
{
    if (!Resonance.bOpen || Resonance.bSolved || !Resonance.bManualKnockStage) return;
    if (Resonance.KnockInput.Len() >= 4)
    {
        Resonance.KnockInput.Empty();
    }
    Resonance.KnockInput += bLong ? TEXT("L") : TEXT("S");
    OnPlaySfx.Broadcast(bLong ? TEXT("/Game/Audio/SFX/sfx_knock_long") : TEXT("/Game/Audio/SFX/sfx_knock_short"));

    if (Resonance.KnockInput.Len() == 4)
    {
        if (Resonance.KnockInput == TEXT("SSSL"))
        {
            Resonance.bSolved = true;
            Resonance.bOpen = false;
            Resonance.bKnockHolding = false;
            Resonance.KnockStageHint = 4;
            OnNurseryKnockBeat.Broadcast(4);
            SetFlag(TEXT("resonance"));
            OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_nursery_unlatch"));
            RecordJournal(
                TEXT("resonance"),
                TEXT("听见墙后的手"),
                TEXT("对齐声纹耦合器后，你亲手敲出「三短一长」。门闩从里面缓缓拉开，第七苗圃的孩子们出现在门后。"));

            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("第七苗圃 · 门后有人");
            Card.Title = TEXT("门闩从里面打开了");
            Card.Body = TEXT("一短，两短，第三下门后响起细碎跑近的小脚步与屏息，最后一声长敲落下，门内轻轻回敲了一下——门闩“咔哒”滑开，领头女孩小穗正站在白鲸壁画前望着你。");
            Card.bNonBlocking = !IsWalkthroughActive();
            Card.AutoDismissSec = 8.0f;
            ShowCard(Card);
            NotifyToast(TEXT("门后回敲了一声，“咔哒”拉栓！苗圃内门已滑开"));
        }
        else
        {
            Resonance.bWarn = true;
            Resonance.KnockStageHint = 0;
            Resonance.StatusText = TEXT("节拍不对，门后退回安静。请按「短 · 短 · 短 · 长」重新敲门（<0.32s 短 / ≥0.32s 长）。");
            Resonance.KnockInput.Empty();
        }
    }
    else
    {
        Resonance.bWarn = false;
        if (Resonance.KnockInput == TEXT("S"))
        {
            Resonance.KnockStageHint = 1;
            Resonance.StatusText = TEXT("第一短落下……门后一片安静，连通风管都像屏住了气。");
            OnNurseryKnockBeat.Broadcast(1);
        }
        else if (Resonance.KnockInput == TEXT("SS"))
        {
            Resonance.KnockStageHint = 2;
            Resonance.StatusText = TEXT("两短……门缝下似乎有极轻的动静靠了过来。");
            OnNurseryKnockBeat.Broadcast(2);
        }
        else if (Resonance.KnockInput == TEXT("SSS"))
        {
            Resonance.KnockStageHint = 3;
            Resonance.StatusText = TEXT("三短！门后响起细碎跑近的小脚步与屏息声——按住敲下最后一声长敲！");
            OnNurseryKnockBeat.Broadcast(3);
        }
        else
        {
            Resonance.KnockStageHint = 0;
            Resonance.StatusText = FAftertoneLoc::Fmt(TEXT("已敲 %d / 4 拍……（暗号：短 · 短 · 短 · 长）"), Resonance.KnockInput.Len());
        }
    }
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::ResonanceClearKnock()
{
    if (!Resonance.bOpen) return;
    Resonance.KnockInput.Empty();
    Resonance.bWarn = false;
    Resonance.StatusText = TEXT("已清空节拍，请按顺序敲击「短 · 短 · 短 · 长」。");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::ResonanceHint()
{
    if (!Resonance.bOpen) return;
    SetFlag(TEXT("used_console_hint"));
    Resonance.bWarn = false;
    if (Resonance.bManualKnockStage)
    {
        Resonance.StatusText = TEXT("提示：依次点三下「短敲 ·」，最后点一下「长敲 ━」（· · · ━）。");
    }
    else
    {
        int32 TC = 4, TP = 3;
        GetResonanceTarget(Resonance.ChannelIndex, TC, TP);
        Resonance.StatusText = FAftertoneLoc::Fmt(TEXT("提示：当前通道目标为 %d Hz（波峰 %d）、相位 %d°。调好后点「锁定声道」。"),
            TC * 25, TC, TP * 45);
    }
    OnStateChanged.Broadcast();
}

// ============================================================================
// SIG/10 BRASS MANUAL SIGNAL LAMP CONSOLE (M3 ESCAPE POD BAY)
// ============================================================================
void UAftertoneStorySubsystem::OpenLampConsole()
{
    if (HasFlag(TEXT("lampReply")))
    {
        const bool bToNursery = (SentMode == TEXT("wellAim"));
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("舷侧信号灯 · SIG/10");
        Card.Title = TEXT("两声短闪");
        Card.Body = bToNursery
            ? TEXT("对船的灯已经熄了。潮汛号收回外舷机械转运臂，两只应急呼吸蓝瓶已经沿磁吸索道稳稳送进第七苗圃外舷的接驳舱口。你左手手套背上，那一点一横一点还擦不掉。")
            : TEXT("对船的灯已经熄了。潮汛号收回外舷机械转运臂，两只应急呼吸蓝瓶已经沿磁吸索道稳稳送进检修井外轴上层的接驳舱口。你左手手套背上，那一点一横一点还擦不掉。");
        ShowCard(Card);
        return;
    }
    ActiveDialogue = FAftertoneDialogueCard();
    CloseAllConsoles();
    Lamp.bOpen = true;
    Lamp.bWarn = false;
    Lamp.bHoldingShutter = false;
    Lamp.HoldSec = 0.0f;
    Lamp.CodeInput.Empty();
    Lamp.StatusText = TEXT("面对舷窗外潮汛号，按住 [空格 / 左键] 打出收货灯号「· — ·」（短闪 <0.35s / 长闪 ≥0.35s）");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::CloseLampConsole()
{
    if (Lamp.bOpen)
    {
        Lamp.bOpen = false;
        Lamp.bHoldingShutter = false;
        Lamp.HoldSec = 0.0f;
        LampHoldSource = 0;
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::LampShutterPress(int32 InputSource)
{
    if (!Lamp.bOpen || Lamp.bSolved) return;
    if (Lamp.bHoldingShutter && InputSource != 0 && LampHoldSource != 0 && LampHoldSource != InputSource) return;
    LampHoldSource = InputSource;
    Lamp.bHoldingShutter = true;
    Lamp.HoldSec = 0.0f;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_lamp_shutter"));
}

void UAftertoneStorySubsystem::LampShutterRelease(int32 InputSource)
{
    if (!Lamp.bOpen || Lamp.bSolved || !Lamp.bHoldingShutter) return;
    if (InputSource != 0 && LampHoldSource != 0 && LampHoldSource != InputSource) return;
    const bool bLong = (Lamp.HoldSec >= 0.35f);
    Lamp.bHoldingShutter = false;
    Lamp.HoldSec = 0.0f;
    LampHoldSource = 0;
    if (Lamp.CodeInput.Len() >= 3) Lamp.CodeInput.Empty();
    Lamp.CodeInput += bLong ? TEXT("L") : TEXT("S");
    Lamp.bWarn = false;
    OnLampFlash.Broadcast(bLong, false);
    if (Lamp.CodeInput.Len() == 3)
    {
        LampTransmit();
        return;
    }
    Lamp.StatusText = FAftertoneLoc::Fmt(TEXT("已闪 %d / 3 拍（%s）——继续打出手套记号「短 · 长 · 短」"),
        Lamp.CodeInput.Len(), *ALOC(bLong ? TEXT("长闪 —") : TEXT("短闪 ·")));
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::LampAddBeat(bool bLong)
{
    if (!Lamp.bOpen || Lamp.bSolved || Lamp.CodeInput.Len() >= 3) return;
    Lamp.CodeInput += bLong ? TEXT("L") : TEXT("S");
    Lamp.bWarn = false;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_lamp_shutter"));
    OnLampFlash.Broadcast(bLong, false);
    Lamp.StatusText = FAftertoneLoc::Fmt(TEXT("已编排 %d / 3 拍。满三拍后点击「合闸向潮汛号发送」。"), Lamp.CodeInput.Len());
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::LampUndoBeat()
{
    if (!Lamp.bOpen || Lamp.bSolved || Lamp.CodeInput.IsEmpty()) return;
    Lamp.CodeInput.LeftChopInline(1);
    Lamp.bWarn = false;
    Lamp.StatusText = TEXT("已退回一拍。请对照手套记号「短 · 长 · 短」继续输入。");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::LampTransmit()
{
    if (!Lamp.bOpen || Lamp.bSolved || Lamp.CodeInput.Len() != 3) return;
    if (Lamp.CodeInput == TEXT("SLS"))
    {
        Lamp.bSolved = true;
        Lamp.bOpen = false;
        SetFlag(TEXT("lamp"));
        SetFlag(TEXT("lampReply"));
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_lamp_reply"));
        OnLampFlash.Broadcast(true, true);
        const bool bToNursery = (SentMode == TEXT("wellAim"));
        RecordJournal(
            TEXT("lampReply"),
            TEXT("对面亮了两下"),
            bToNursery
                ? TEXT("你用黄铜信号灯打出短、长、短。两秒后潮汛号尾舱回闪两下短白光，沿磁吸转运臂将两只蓝气瓶送进第七苗圃外舷接驳舱口。尚未返地的人今夜多了一份活命的空气。")
                : TEXT("你用黄铜信号灯打出短、长、短。两秒后潮汛号尾舱回闪两下短白光，沿磁吸转运臂将两只蓝气瓶送进检修井外轴上层接驳舱口。尚未返地的人今夜多了一份活命的空气。"));

        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("潮汛号 · 陆禾");
        Card.Title = TEXT("对面亮了两下");
        Card.Body = bToNursery
            ? TEXT("三拍白光刺破舷窗外的真空。两秒后，远处潮汛号尾舱短短回闪了两下，外舷机械转运臂稳稳推过那对蓝气瓶。过了一会儿，第七苗圃外舷的接驳锁开关落到了底。短波里陆禾只轻声问了一句：“够到明早么？”")
            : TEXT("三拍白光刺破舷窗外的真空。两秒后，远处潮汛号尾舱短短回闪了两下，外舷机械转运臂稳稳推过那对蓝气瓶。过了一会儿，检修井外轴上层的接驳锁开关落到了底。短波里陆禾只轻声问了一句：“够到明早么？”");
        ShowCard(Card);
        NotifyToast(bToNursery
            ? TEXT("潮汛号已回灯放货！应急蓝气瓶送达第七苗圃外舷")
            : TEXT("潮汛号已回灯放货！应急蓝气瓶送达检修井外轴上层"));
    }
    else
    {
        Lamp.bWarn = true;
        Lamp.StatusText = TEXT("对船没有回灯！老严与轨港旧交接规程约定的收货灯号是「短 · 长 · 短」（· — ·）。请退回重打。");
        Lamp.CodeInput.Empty();
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::LampHint()
{
    if (!Lamp.bOpen) return;
    SetFlag(TEXT("used_console_hint"));
    Lamp.bWarn = false;
    Lamp.StatusText = TEXT("提示：依次点击「短闪 ·」→「长闪 ━」→「短闪 ·」，再点「合闸向潮汛号发送」。");
    OnStateChanged.Broadcast();
}

// ============================================================================
// ============================================================================
// PWR/06 48V / 30A OHM'S LAW & MEGOHMMETER LOAD-SHEDDING CONSOLE (M4 LIFT - V2.0)
// ============================================================================
void UAftertoneStorySubsystem::OpenCircuitConsole()
{
    if (HasFlag(TEXT("circuit")))
    {
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("升降机配电柜 · PWR/06");
        Card.Title = TEXT("48V 直流母线稳定运行");
        Card.Body = TEXT("漏电的检修灯带已彻底隔离，非必要高功耗支路已减载断开（总电流 25.0 A ≤ 30.0 A）。井下封存货台已升至甲板平层。");
        ShowCard(Card);
        return;
    }
    ActiveDialogue = FAftertoneDialogueCard();
    CloseAllConsoles();
    Circuit.bOpen = true;
    Circuit.bWarn = false;
    Circuit.StatusText = Circuit.bFaultCut
        ? TEXT("碳化击穿支路已隔离！结合右侧 48V 直流功率铭牌（I = P / 48V，上限 30 A），断开非必要负载后合闸。")
        : TEXT("升降机合闸即跳！用 500 V 直流兆欧表摇测四条支路对地绝缘（安全门槛 ≥ 5.0 MΩ），定位并隔离碳化爬电击穿支路。");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::CloseCircuitConsole()
{
    if (Circuit.bOpen)
    {
        Circuit.bOpen = false;
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::CircuitProbeFeed(int32 FeedIndex)
{
    if (!Circuit.bOpen || Circuit.bSolved || Circuit.bFaultCut || FeedIndex < 0 || FeedIndex > 3) return;
    static const TCHAR* Names[4] = { TEXT("A 制动线圈"), TEXT("B 升降伺服"), TEXT("C 检修灯带"), TEXT("D 冷却循环") };
    static const float Ohms[4] = { 14.6f, 12.8f, 0.2f, 16.1f };
    Circuit.SelectedFeed = FeedIndex;
    Circuit.ProbedMask |= (1 << FeedIndex);
    Circuit.bWarn = (Ohms[FeedIndex] < 5.0f);
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"));
    OnCircuitProbeLug.Broadcast(FeedIndex, Ohms[FeedIndex] < 5.0f);
    Circuit.StatusText = (Ohms[FeedIndex] < 5.0f)
        ? FAftertoneLoc::Fmt(TEXT("500V 兆欧表高压测试闪络起弧！%s 因潮湿盐雾碳化爬电，对地绝缘跌至 %.1f MΩ（< 5.0 MΩ 安全门槛），高压击穿碳化缝隙！"), *ALOC(Names[FeedIndex]), Ohms[FeedIndex])
        : FAftertoneLoc::Fmt(TEXT("500V 兆欧表读数：%s 对地绝缘 %.1f MΩ（≥ 5.0 MΩ，绝缘合格）。"), *ALOC(Names[FeedIndex]), Ohms[FeedIndex]);
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::CircuitIsolateSelected()
{
    if (!Circuit.bOpen || Circuit.bSolved || Circuit.bFaultCut || Circuit.SelectedFeed < 0) return;
    if (Circuit.SelectedFeed == 2)
    {
        Circuit.bFaultCut = true;
        Circuit.bWarn = false;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_breaker_trip"));
        Circuit.StatusText = TEXT("C 支路（0.2 MΩ 盐雾碳化爬电）已拉闸隔离！当前 48V 直流母线全载 2016 W（42.0 A > 30 A 跳闸线），请按功率表断掉非必要设备。");
    }
    else
    {
        Circuit.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"));
        Circuit.StatusText = TEXT("该支路绝缘合格，保护联锁拒绝断开！请排查绝缘异常支路。");
    }
    OnStateChanged.Broadcast();
}

float UAftertoneStorySubsystem::GetCircuitTotalWatts() const
{
    static const float Watts[4] = { 960.f, 240.f, 384.f, 432.f };
    float Sum = 0.f;
    for (int32 i = 0; i < 4; ++i)
    {
        if (Circuit.BusAssign.IsValidIndex(i) && Circuit.BusAssign[i] != 0) Sum += Watts[i];
    }
    return Sum;
}

float UAftertoneStorySubsystem::GetCircuitTotalAmps() const
{
    return GetCircuitTotalWatts() / 48.0f;
}

int32 UAftertoneStorySubsystem::GetCircuitBusLoad(int32 BusIndex) const
{
    return FMath::RoundToInt(GetCircuitTotalAmps());
}

void UAftertoneStorySubsystem::CircuitToggleLoad(int32 LoadIndex)
{
    if (!Circuit.bOpen || Circuit.bSolved || !Circuit.bFaultCut || LoadIndex < 0 || LoadIndex > 3) return;
    if (Circuit.BusAssign.Num() < 4) Circuit.BusAssign = { 1, 1, 1, 1 };
    Circuit.BusAssign[LoadIndex] = 1 - Circuit.BusAssign[LoadIndex];
    Circuit.bWarn = (GetCircuitTotalAmps() > 30.0f);
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_breaker_trip"));
    Circuit.StatusText = FAftertoneLoc::Fmt(TEXT("48V 直流母线实时负荷：%.0f W → 电流 I = %.1f A（断路器上限 30.0 A）。"),
        GetCircuitTotalWatts(), GetCircuitTotalAmps());
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::CircuitArmPhysicalBreaker()
{
    if (!Circuit.bOpen || Circuit.bSolved || !Circuit.bFaultCut) return;
    const float Amps = GetCircuitTotalAmps();
    const bool bMotorOn = Circuit.BusAssign.IsValidIndex(0) && Circuit.BusAssign[0] != 0;
    const bool bLockOn = Circuit.BusAssign.IsValidIndex(1) && Circuit.BusAssign[1] != 0;
    if (Amps > 30.05f)
    {
        Circuit.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_breaker_trip"));
        Circuit.StatusText = FAftertoneLoc::Fmt(TEXT("合闸过载跳闸！当前 %.1f A 超过 30.0 A 限额（1440 W），请按 I = P / 48V 断开非必要大功率负载！"), Amps);
        if (!IsWalkthroughActive())
        {
            // v3.1: Real arc-flash overload trip -> close console so the 1.5s lift blackout & red emergency light are fully visible!
            Circuit.bOpen = false;
            NotifyToast(FAftertoneLoc::Fmt(TEXT("48V 直流过流分断跳闸（%.1f A > 30.0 A）！升降井主照明断电——应急红光亮起后重开 PWR/06 减载"), Amps));
            OnCircuitOverloadTrip.Broadcast();
        }
        OnStateChanged.Broadcast();
        return;
    }
    if (!bMotorOn || !bLockOn)
    {
        Circuit.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"));
        Circuit.StatusText = TEXT("货台未动！升降任务必须同时保持「L-01 货梯主电机 (960W)」与「L-02 轨道锁紧 (240W)」通电！");
        OnStateChanged.Broadcast();
        return;
    }

    Circuit.bBreakerArmed = true;
    Circuit.bOpen = false;
    Circuit.bWarn = false;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"));
    NotifyToast(TEXT("48V 减载校验通过（25.0 A ≤ 30.0 A）！面对配电柜主闸长按 [E / 空格] 1.5s 拉合起升货台！"));
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::CircuitEnergizePhysical()
{
    if (Circuit.bSolved || !Circuit.bFaultCut || !Circuit.bBreakerArmed) return;
    Circuit.bOpen = true; // Temporarily pass CircuitEnergize guard
    CircuitEnergize();
}

void UAftertoneStorySubsystem::CircuitEnergize()
{
    if (!Circuit.bOpen || Circuit.bSolved || !Circuit.bFaultCut) return;
    const float Amps = GetCircuitTotalAmps();
    const bool bMotorOn = Circuit.BusAssign.IsValidIndex(0) && Circuit.BusAssign[0] != 0;
    const bool bLockOn = Circuit.BusAssign.IsValidIndex(1) && Circuit.BusAssign[1] != 0;
    if (Amps > 30.05f)
    {
        Circuit.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_breaker_trip"));
        Circuit.StatusText = FAftertoneLoc::Fmt(TEXT("合闸过载跳闸！当前 %.1f A 超过 30.0 A 限额（1440 W），请按 I = P / 48V 断开非必要大功率负载！"), Amps);
        OnStateChanged.Broadcast();
        return;
    }
    if (!bMotorOn || !bLockOn)
    {
        Circuit.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"));
        Circuit.StatusText = TEXT("货台未动！升降任务必须同时保持「L-01 货梯主电机 (960W)」与「L-02 轨道锁紧 (240W)」通电！");
        OnStateChanged.Broadcast();
        return;
    }

    Circuit.bSolved = true;
    Circuit.bOpen = false;
    Circuit.bBreakerArmed = false;
    SetFlag(TEXT("circuit"));
    UnlockPlatformAchievement(TEXT("ACH_PWR06_ISOLATED"));
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_breaker_main"));
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_lift_ascend"));
    RecordJournal(
        TEXT("circuit"),
        TEXT("48V 货运母线排故复电"),
        TEXT("用 500 V 直流兆欧表查出 C 支路因潮湿盐雾与碳化爬电击穿、对地绝缘跌至 0.2 MΩ 并拉闸隔离，随后按直流功率公式 I = P / 48V 减载至 25.0 A（1200 W ≤ 1440 W）稳定合闸。封存货台携 00:17 铜盘从井下轰鸣升起。"));

    FAftertoneDialogueCard Card;
    Card.Speaker = TEXT("货运升降机 · 封存层抵达");
    Card.Title = TEXT("齿轮留下的时间");
    Card.Body = TEXT("48V 主闸沉沉咬合，电流稳停 25.0 A！重型货台伴着配重链轰鸣缓缓升到与甲板齐平。档案箱前露出一枚黄铜签章盘，最深的一道齿痕咬在站时 00:17。东侧声纹档案库气密门同时滑开。");
    Card.bNonBlocking = !IsWalkthroughActive();
    Card.AutoDismissSec = 8.0f;
    ShowCard(Card);
    NotifyToast(TEXT("升降井 48V 母线复电！封存货台已升至甲板，档案库门滑开"));
}

void UAftertoneStorySubsystem::CircuitHint()
{
    if (!Circuit.bOpen) return;
    SetFlag(TEXT("used_console_hint"));
    Circuit.bWarn = false;
    Circuit.StatusText = TEXT("电气规范参考：阶段 1 用 500 V 兆欧表查出 < 5.0 MΩ 碳化爬电击穿支路并隔离；阶段 2 按 48 V 直流母线 I = P / 48 V 减载至 ≤ 30 A（1440 W）。");
    OnStateChanged.Broadcast();
}

// ============================================================================
// RF/17 OUTER-RING DUAL-BASELINE DIRECTION FINDER (M4 ANTENNA - mirrors puzzles.js)
// ============================================================================
float UAftertoneStorySubsystem::GetContactBearing(int32 StationIndex, int32 ContactIndex) const
{
    static const float ArrayX[2] = { 78.f, 405.f };
    static const float ArrayY[2] = { 178.f, 178.f };
    static const float ContX[3] = { 140.f, 243.f, 370.f };
    static const float ContY[3] = { 84.f, 58.f, 90.f };
    const int32 S = FMath::Clamp(StationIndex, 0, 1);
    const int32 C = FMath::Clamp(ContactIndex, 0, 2);
    return FMath::RadiansToDegrees(FMath::Atan2(ContX[C] - ArrayX[S], ArrayY[S] - ContY[C]));
}

float UAftertoneStorySubsystem::GetSignalPower(int32 StationIndex, int32 AngleDeg) const
{
    const int32 S = FMath::Clamp(StationIndex, 0, 1);
    const int32 C0 = (S == 0) ? 0 : 1;
    const int32 C1 = (S == 0) ? 1 : 2;
    const float D0 = (GetContactBearing(S, C0) - static_cast<float>(AngleDeg)) / 6.25f;
    const float D1 = (GetContactBearing(S, C1) - static_cast<float>(AngleDeg)) / 6.25f;
    return FMath::Max(FMath::Exp(-D0 * D0), FMath::Exp(-D1 * D1));
}

int32 UAftertoneStorySubsystem::GetMatchedContact(int32 StationIndex, int32 AngleDeg) const
{
    for (int32 c = 0; c < 3; ++c)
    {
        if (FMath::Abs(GetContactBearing(StationIndex, c) - static_cast<float>(AngleDeg)) <= 3.5f)
        {
            return c;
        }
    }
    return -1;
}

float UAftertoneStorySubsystem::GetActiveDishYawDeg() const
{
    return static_cast<float>(Signal.ActiveStation == 0 ? Signal.AngleA : Signal.AngleB);
}

void UAftertoneStorySubsystem::OpenSignalConsole()
{
    if (HasFlag(TEXT("broadcast")) && !HasFlag(TEXT("signed")))
    {
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("外环测向仪 · RF/17");
        Card.Title = TEXT("尚未封装校验母盘");
        Card.Body = TEXT("先在声纹档案库完成 00:17 铜盘合验与 MAG/09 16 秒实机走带封装，再来外环锁定真实载波 K07。");
        ShowCard(Card);
        return;
    }
    if (HasFlag(TEXT("signal")))
    {
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("外环测向仪 · RF/17");
        Card.Title = TEXT("真实载波 K07 已锁定");
        Card.Body = HasFlag(TEXT("broadcast"))
            ? TEXT("双站方位线稳稳交会于真实回波 K07。东北侧高增益下行发报碟已就绪，等待发送事故母盘。")
            : TEXT("双站方位线已锁定窗外货驳潮汛号真载波 K07。前往东南侧引航信标台指定靠泊舷口。");
        ShowCard(Card);
        return;
    }
    ActiveDialogue = FAftertoneDialogueCard();
    CloseAllConsoles();
    Signal.bOpen = true;
    Signal.bWarn = false;
    Signal.StatusText = TEXT("三个回波（K03 / K07 / K11）中混杂着两处镜像！分别转动阵列 A 与阵列 B（窗外天线同步偏转），场强 ≥ 82% 时采样记录，找出两条采样线共同交会的真信标。");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::CloseSignalConsole()
{
    if (Signal.bOpen)
    {
        Signal.bOpen = false;
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::SignalSelectStation(int32 StationIndex)
{
    if (!Signal.bOpen || Signal.bSolved) return;
    Signal.ActiveStation = FMath::Clamp(StationIndex, 0, 1);
    Signal.bWarn = false;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"));
    Signal.StatusText = (Signal.ActiveStation == 0)
        ? TEXT("已切换至左翼阵列 A（试着向右正角度扫描寻找高场强回波）。")
        : TEXT("已切换至右翼阵列 B（试着向左负角度扫描寻找共同交会回波）。");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::SignalStepAngle(int32 DeltaDeg)
{
    if (!Signal.bOpen || Signal.bSolved) return;
    int32& Ang = (Signal.ActiveStation == 0) ? Signal.AngleA : Signal.AngleB;
    Ang = FMath::Clamp(Ang + DeltaDeg, -75, 75);
    Signal.bWarn = false;
    const int32 Pct = FMath::RoundToInt(GetSignalPower(Signal.ActiveStation, Ang) * 100.f);
    Signal.StatusText = FAftertoneLoc::Fmt(TEXT("阵列 %s 当前方位 %+d°　｜　载波场强 %d%%%s"),
        Signal.ActiveStation == 0 ? TEXT("A") : TEXT("B"), Ang, Pct,
        *ALOC(Pct >= 82 ? TEXT("（已达采样阈值！可点「记录方位」）") : TEXT("（继续微调寻找峰值）")));
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::SignalSampleBearing()
{
    if (!Signal.bOpen || Signal.bSolved) return;
    const int32 S = Signal.ActiveStation;
    const int32 Ang = (S == 0) ? Signal.AngleA : Signal.AngleB;
    const float Pow = GetSignalPower(S, Ang);
    if (Pow >= 0.82f)
    {
        if (S == 0) { Signal.bLoggedA = true; Signal.LoggedAngleA = Ang; }
        else { Signal.bLoggedB = true; Signal.LoggedAngleB = Ang; }
        Signal.bWarn = false;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_rf_sample"));
        const bool bBoth = Signal.bLoggedA && Signal.bLoggedB;
        Signal.StatusText = bBoth
            ? FAftertoneLoc::Fmt(TEXT("双站均已采样（A: %+d° / B: %+d°）！观察雷达上两条绿色射线相交的编号，点选它后核验锁定。"), Signal.LoggedAngleA, Signal.LoggedAngleB)
            : FAftertoneLoc::Fmt(TEXT("阵列 %s 已记录方位 %+d°！现在切换到另一座阵列扫描采样。"), S == 0 ? TEXT("A") : TEXT("B"), Ang);
    }
    else
    {
        Signal.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"));
        Signal.StatusText = FAftertoneLoc::Fmt(TEXT("场强仅 %d%%（不足 82%%）！缓慢转动舵轮留意场强峰值再采样。"), FMath::RoundToInt(Pow * 100.f));
    }
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::SignalSelectContact(int32 ContactIndex)
{
    if (!Signal.bOpen || Signal.bSolved || ContactIndex < 0 || ContactIndex > 2) return;
    Signal.SelectedContact = ContactIndex;
    Signal.bWarn = false;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"));
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::SignalVerifyUplink()
{
    if (!Signal.bOpen || Signal.bSolved) return;
    if (!Signal.bLoggedA || !Signal.bLoggedB || Signal.SelectedContact < 0)
    {
        Signal.bWarn = true;
        Signal.StatusText = TEXT("请先完成阵列 A 与阵列 B 两侧采样，并选中交会点编号（K03 / K07 / K11）。");
        OnStateChanged.Broadcast();
        return;
    }
    const int32 MA = GetMatchedContact(0, Signal.LoggedAngleA);
    const int32 MB = GetMatchedContact(1, Signal.LoggedAngleB);
    if (Signal.SelectedContact == 1 && MA == 1 && MB == 1)
    {
        Signal.bSolved = true;
        Signal.bOpen = false;
        SetFlag(TEXT("signal"));
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_rf_lock"));
        RecordJournal(
            TEXT("signal"),
            TEXT("找到活着的载波（K07）"),
            TEXT("双基线测向射线在真实回波 K07 完美交会，剔除了 K03 与 K11 两处太阳翼及外环桁架多径反射假回波，外环天线已锁相。"));

        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("外环接收阵列 · 远端已锁定");
        Card.Title = TEXT("真实载波 K07");
        Card.Body = HasFlag(TEXT("broadcast"))
            ? TEXT("地面接收站同时回传了十二组清晰的绿色应答码！窗外巨型抛物面天线已稳稳对准东海回收港测控链方向。操作东北侧高增益发报碟，决定由谁来听见这盘母带。")
            : TEXT("窗外真空中，货驳“潮汛号”亮起一串清澈的绿灯，短波信道随即回传了一声低频电子汽笛提示音！陆禾只剩一次轨道靠泊窗口——操作东南侧引航信标，替她指定进场舷口。");
        ShowCard(Card);
        NotifyToast(TEXT("K07 真载波已锁定！请前往发报碟或引航信标执行最后上行"));
    }
    else
    {
        Signal.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_breaker_trip"));
        Signal.StatusText = TEXT("两条采样射线并未共同交会于该回波（某侧点到了太阳翼与桁架多径反射假回波）！重新扫描让 A、B 两条绿线都指向同一个真信标。");
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::SignalHint()
{
    if (!Signal.bOpen) return;
    SetFlag(TEXT("used_console_hint"));
    Signal.bWarn = false;
    const int32 TargetAng = FMath::RoundToInt(GetContactBearing(Signal.ActiveStation, 1));
    Signal.StatusText = FAftertoneLoc::Fmt(TEXT("提示：K03 和 K11 都是单站镜像，只有 K07 两站都能听见！把当前阵列 %s 转到约 %+d° 采样，再切另一座阵列对准 K07。"),
        Signal.ActiveStation == 0 ? TEXT("A") : TEXT("B"), TargetAng);
    OnStateChanged.Broadcast();
}

// ============================================================================
// 7. ECLSS-07 // A2 SPACE LIFE-SUPPORT GAS MIXING + REAL-TIME RHYTHM KNOCK (V2.0)
// ============================================================================
void UAftertoneStorySubsystem::OpenPipeConsole()
{
    if (HasFlag(TEXT("resonance")))
    {
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("第七苗圃生保混气台 · ECLSS-07");
        Card.Title = TEXT("呼吸窗安全 · 内门已解锁");
        Card.Body = TEXT("氧气 21% / 氮气稀释 / CO2 吸附均处于安全呼吸窗，门后小穗已凭「三短一长」实拍暗号拉开门栓。");
        ShowCard(Card);
        return;
    }
    ActiveDialogue = FAftertoneDialogueCard();
    CloseAllConsoles();
    Pipe.bOpen = true;
    Pipe.bWarn = false;
    Pipe.bKnockHolding = false;
    Pipe.KnockHoldSec = 0.0f;
    Pipe.StatusText = Pipe.bGasSafeLocked
        ? TEXT("呼吸混气已稳定！请按住下方［手敲隔门］键按真实长短节奏敲出「三短一长」（<0.32s 短 / ≥0.32s 长）！")
        : TEXT("警告：主站再生式分子筛离线，应急富氧罐急灌致苗圃前厅纯氧过浓且 CO2 超标！请对照北墙生保规范，用 N2 稀释 O2 并投入密闭舱一次性应急 LiOH 吸附备用罐！");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::ClosePipeConsole()
{
    if (Pipe.bOpen)
    {
        Pipe.bOpen = false;
        Pipe.bKnockHolding = false;
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::PipeAdjustO2(float DeltaKPa)
{
    if (!Pipe.bOpen || Pipe.bSolved || Pipe.bGasSafeLocked) return;
    Pipe.O2kPa = FMath::Clamp(Pipe.O2kPa + DeltaKPa, 5.0f, 80.0f);
    Pipe.bWarn = false;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_valve"));
    Pipe.StatusText = FAftertoneLoc::Fmt(TEXT("O2 分压调至 %.0f kPa → 当前总压 %.1f kPa | O2 %.1f%% | CO2 %.2f%%。"),
        Pipe.O2kPa, GetPipeTotalKPa(), GetPipeO2Pct(), GetPipeCO2Pct());
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::PipeAdjustN2(float DeltaKPa)
{
    if (!Pipe.bOpen || Pipe.bSolved || Pipe.bGasSafeLocked) return;
    Pipe.N2kPa = FMath::Clamp(Pipe.N2kPa + DeltaKPa, 10.0f, 100.0f);
    Pipe.bWarn = false;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_valve"));
    Pipe.StatusText = FAftertoneLoc::Fmt(TEXT("N2 缓冲调至 %.0f kPa → 当前总压 %.1f kPa | O2 %.1f%% | CO2 %.2f%%。"),
        Pipe.N2kPa, GetPipeTotalKPa(), GetPipeO2Pct(), GetPipeCO2Pct());
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::PipeSetGasValveHold(int32 ValveType)
{
    if (!Pipe.bOpen || Pipe.bSolved || Pipe.bGasSafeLocked)
    {
        Pipe.ActiveGasHoldValve = 0;
        return;
    }
    const int32 Clamped = FMath::Clamp(ValveType, 0, 4);
    if (Pipe.ActiveGasHoldValve != Clamped)
    {
        Pipe.ActiveGasHoldValve = Clamped;
        if (Clamped != 0)
        {
            OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_valve"));
            PipeGasSfxCooldown = 0.14f;
        }
    }
}

void UAftertoneStorySubsystem::PipeToggleScrubber()
{
    if (!Pipe.bOpen || Pipe.bSolved || Pipe.bGasSafeLocked) return;
    Pipe.bLiOHScrubberOn = !Pipe.bLiOHScrubberOn;
    Pipe.CO2kPa = Pipe.bLiOHScrubberOn ? 0.2f : 3.2f;
    Pipe.bWarn = false;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_flow"));
    Pipe.StatusText = Pipe.bLiOHScrubberOn
        ? TEXT("已投入密闭舱一次性应急 LiOH 吸附备用罐（主站三年常规靠再生式分子筛，封舱救急用 LiOH）！CO2 迅速降至 0.2 kPa 安全线以下！")
        : TEXT("应急 LiOH 吸附备用罐已断开，CO2 浓度回升至危险区！");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::PipeCommitPressurize()
{
    if (!Pipe.bOpen || Pipe.bSolved || Pipe.bGasSafeLocked) return;
    const float Tot = GetPipeTotalKPa();
    const float O2Pct = GetPipeO2Pct();
    const float CO2Pct = GetPipeCO2Pct();

    if (O2Pct > 23.5f)
    {
        Pipe.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss"));
        Pipe.StatusText = FAftertoneLoc::Fmt(TEXT("拒绝供气！当前 O2 高达 %.1f%%（纯氧过浓引发儿童氧中毒与电火花爆燃！须下调 O2 并用 N2 稀释）。"), O2Pct);
        OnStateChanged.Broadcast();
        return;
    }
    if (O2Pct < 19.5f)
    {
        Pipe.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss"));
        Pipe.StatusText = FAftertoneLoc::Fmt(TEXT("拒绝供气！当前 O2 仅 %.1f%%（低于 19.5%% 缺氧红线！）。"), O2Pct);
        OnStateChanged.Broadcast();
        return;
    }
    if (CO2Pct >= 0.5f)
    {
        Pipe.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss"));
        Pipe.StatusText = FAftertoneLoc::Fmt(TEXT("拒绝供气！CO2 浓度 %.2f%% 超过 0.5%% 航天舱安全暴露警戒上限，请投入应急 LiOH 备用罐！"), CO2Pct);
        OnStateChanged.Broadcast();
        return;
    }
    if (Tot < 95.0f || Tot > 105.0f)
    {
        Pipe.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_hiss"));
        Pipe.StatusText = FAftertoneLoc::Fmt(TEXT("总压 %.1f kPa 未处于 95–105 kPa（1 标准大气压）解锁窗口，气密锁拒绝放行！"), Tot);
        OnStateChanged.Broadcast();
        return;
    }

    Pipe.bGasSafeLocked = true;
    Pipe.ActiveGasHoldValve = 0;
    Pipe.bWarn = false;
    Pipe.KnockStageHint = 0;
    Pipe.KnockSequence.Empty();
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_unlock"));
    Pipe.StatusText = FAftertoneLoc::Fmt(TEXT("呼吸窗稳定（%.1f kPa | O2 %.1f%%）！直接面对苗圃钢门按住 [空格 / 左键] 敲出「三短一长」"), Tot, O2Pct);
    if (!IsWalkthroughActive())
    {
        NotifyToast(TEXT("呼吸窗已稳定！现在面对苗圃钢门按住 [空格 / 左键] 亲手敲出「三短一长」"));
    }
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::PipeKnockPress(int32 InputSource)
{
    if (!Pipe.bOpen || Pipe.bSolved || !Pipe.bGasSafeLocked) return;
    if (Pipe.bKnockHolding && InputSource != 0 && PipeHoldSource != 0 && PipeHoldSource != InputSource) return;
    PipeHoldSource = InputSource;
    Pipe.bKnockHolding = true;
    Pipe.KnockHoldSec = 0.0f;
}

void UAftertoneStorySubsystem::PipeKnockRelease(int32 InputSource)
{
    if (!Pipe.bOpen || Pipe.bSolved || !Pipe.bGasSafeLocked || !Pipe.bKnockHolding) return;
    if (InputSource != 0 && PipeHoldSource != 0 && PipeHoldSource != InputSource) return;
    const bool bLong = (Pipe.KnockHoldSec >= 0.32f);
    Pipe.bKnockHolding = false;
    Pipe.KnockHoldSec = 0.0f;
    PipeHoldSource = 0;
    PipeTapBeatDirect(bLong);
}

void UAftertoneStorySubsystem::PipeTapBeatDirect(bool bLong)
{
    if (!Pipe.bOpen || Pipe.bSolved || !Pipe.bGasSafeLocked) return;
    if (Pipe.KnockSequence.Len() >= 4) Pipe.KnockSequence.Empty();
    Pipe.KnockSequence.Append(bLong ? TEXT("L") : TEXT("S"));
    OnPlaySfx.Broadcast(bLong ? TEXT("/Game/Audio/SFX/sfx_knock_long") : TEXT("/Game/Audio/SFX/sfx_knock_short"));

    if (Pipe.KnockSequence == TEXT("SSSL"))
    {
        Pipe.bSolved = true;
        Pipe.bOpen = false;
        Pipe.bKnockHolding = false;
        Pipe.KnockStageHint = 4;
        bDepressurizeActive = false;
        OnNurseryKnockBeat.Broadcast(4);
        SetFlag(TEXT("resonance"));
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_nursery_unlatch"));
        RecordJournal(
            TEXT("eclss_a2"),
            TEXT("安全呼吸窗与手敲暗号"),
            TEXT("爬越上层维修通风管绕过封锁主门后，在 ECLSS-07 配出 21% O2 / N2 缓冲并投入密闭舱一次性应急 LiOH 吸附备用罐（主站常年靠再生式分子筛循环），手敲三短一长让小穗亲手拉开了苗圃门栓。"));

        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("第七苗圃 · 内隔门解锁");
        Card.Title = TEXT("绿灯亮了，六个孩子都在");
        Card.Body = TEXT("清爽的常压混气涌入苗圃，应急红警戛然而止！最后一声长敲刚落，门内轻轻回敲了一下，接着“咔哒”拉栓——九岁的小穗站在白线后，身后整整齐齐站着五个小的。");
        Card.bNonBlocking = !IsWalkthroughActive();
        Card.AutoDismissSec = 8.0f;
        ShowCard(Card);
        NotifyToast(TEXT("呼吸窗稳定且暗号通过！第七苗圃内隔门已滑开"));
        return;
    }
    if (Pipe.KnockSequence.Len() >= 4)
    {
        Pipe.bWarn = true;
        Pipe.KnockStageHint = 0;
        Pipe.StatusText = TEXT("门后退回安静——节奏不是「三短一长」（短按 <0.32s / 长按 ≥0.32s）！请重新敲门。");
        Pipe.KnockSequence.Empty();
    }
    else
    {
        Pipe.bWarn = false;
        if (Pipe.KnockSequence == TEXT("S"))
        {
            Pipe.KnockStageHint = 1;
            Pipe.StatusText = TEXT("第一短落下……门后一片安静，只听见混气平稳流入。");
            OnNurseryKnockBeat.Broadcast(1);
        }
        else if (Pipe.KnockSequence == TEXT("SS"))
        {
            Pipe.KnockStageHint = 2;
            Pipe.StatusText = TEXT("两短……门后有极轻的布鞋声挪近门边。");
            OnNurseryKnockBeat.Broadcast(2);
        }
        else if (Pipe.KnockSequence == TEXT("SSS"))
        {
            Pipe.KnockStageHint = 3;
            Pipe.StatusText = TEXT("三短！门后响起细碎跑近的小脚步与屏息声——长按敲下最后一拍！");
            OnNurseryKnockBeat.Broadcast(3);
        }
        else
        {
            Pipe.KnockStageHint = 0;
            Pipe.StatusText = FAftertoneLoc::Fmt(TEXT("已敲击 %d / 4 拍（最新：%s）。继续敲完「三短一长」。"),
                Pipe.KnockSequence.Len(), *ALOC(bLong ? TEXT("长敲 —") : TEXT("短敲 ·")));
        }
    }
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::PipeClearKnock()
{
    if (!Pipe.bOpen) return;
    Pipe.KnockSequence.Empty();
    Pipe.bWarn = false;
    Pipe.StatusText = TEXT("已重置敲门节拍，请重新手敲「三短一长」。");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::PipeHint()
{
    if (!Pipe.bOpen) return;
    SetFlag(TEXT("used_console_hint"));
    Pipe.bWarn = false;
    Pipe.StatusText = Pipe.bGasSafeLocked
        ? TEXT("暗号参考：轻点三下（每次短于 0.32 秒），最后按住超过 0.32 秒松开。")
        : TEXT("生保规范参考：总压 95–105 kPa，O2 占比 19.5%–23.5%（约 20–23 kPa），CO2 < 0.5%（封舱断电时投入一次性应急 LiOH 备用罐）。");
    OnStateChanged.Broadcast();
}

// ============================================================================
// 8. MAG/09 // B1 REAL-TIME 16s SCROLLING TAPE TRANSPORT & HOLD-TO-DEGAUSS (V2.0)
// ============================================================================
void UAftertoneStorySubsystem::OpenTapeEditConsole()
{
    if (HasFlag(TEXT("signed")))
    {
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("MAG/09 · 封装母盘已就绪");
        Card.Title = HasFlag(TEXT("tapeRedacted")) ? TEXT("脱敏护童母盘已锁定") : TEXT("完整实名母盘已锁定");
        Card.Body = HasFlag(TEXT("tapeRedacted"))
            ? TEXT("00:00 假报零与 00:17 铜盘时间铁证已完整保留，六名儿童的实名求救段已实机注入 1 kHz 偏磁抹音覆录脱敏。前往外环天线观景廊发报。")
            : TEXT("00:00 假报零、00:17 铜盘时间与全部六名儿童原声均已校验闭合。前往外环天线观景廊发报。");
        ShowCard(Card);
        return;
    }
    ActiveDialogue = FAftertoneDialogueCard();
    CloseAllConsoles();
    TapeEdit.bOpen = true;
    TapeEdit.bWarn = false;
    TapeEdit.bTransportPlaying = false;
    TapeEdit.bTransportFinished = false;
    TapeEdit.bDegaussHeld = false;
    TapeEdit.bFastForward = false;
    TapeEdit.bRedactFocusRun = false;
    TapeEdit.PlayheadSec = 0.0f;
    TapeEdit.LiveTranscript = TEXT("待机就绪：源母盘处于只读保护。可从 07.0s 启动护童脱敏复录，或直接校验封装完整原盘。");
    TapeEdit.StatusText = TEXT("想隐去孩子真名请点「▶ 护童脱敏（07.0s 起）」并在童声响起时亲手按住 [空格] 进行 1 kHz 偏磁抹音覆录（高频偏磁振荡线圈连按 5 秒触发热保护）；想公开原档可随时直通封装或 2× 复听。");
    OnTapeSpin.Broadcast();
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_tape_reel"));
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::CloseTapeEditConsole()
{
    if (TapeEdit.bOpen)
    {
        TapeEdit.bOpen = false;
        TapeEdit.bTransportPlaying = false;
        TapeEdit.bDegaussHeld = false;
        TapeEdit.bFastForward = false;
        TapeDegaussSource = 0;
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::TapeEditStartTransport()
{
    if (!TapeEdit.bOpen || TapeEdit.bSolved) return;
    TapeEdit.bTransportPlaying = true;
    TapeEdit.bTransportFinished = false;
    TapeEdit.bRedactFocusRun = false;
    TapeEdit.bFastForward = false;
    TapeEdit.PlayheadSec = 0.0f;
    TapeEdit.RedactMask = 0;
    TapeEdit.bWarn = false;
    TapeEdit.LiveTranscript = TEXT("[1] 00:00 港务假报零：“望潮号，全员撤离。”（核心铁证，切勿抹音）");
    OnTapeSpin.Broadcast();
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_tape_reel"));
    TapeEdit.StatusText = TEXT("全盘走带中（可切 2× 快进；0.0–8.0s 铁证切勿抹音，8.0–16.0s 按住 [空格] 进行 1 kHz 偏磁抹音覆录）。");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::TapeEditStartRedactRun()
{
    if (!TapeEdit.bOpen || TapeEdit.bSolved) return;
    TapeEdit.bTransportPlaying = true;
    TapeEdit.bTransportFinished = false;
    TapeEdit.bRedactFocusRun = true;
    TapeEdit.bFastForward = false;
    TapeEdit.PlayheadSec = 7.0f; // 1.0s breath before child voices start at 8.0s!
    TapeEdit.RedactMask = 0;     // Keep core evidence [1..3] 100% intact!
    TapeEdit.bWarn = false;
    TapeEdit.LiveTranscript = TEXT("[3→4] 00:17 铜盘铁证校验完好 —— 1 秒后童声报数开始，准备按住 [空格] 进行 1 kHz 偏磁抹音覆录！");
    OnTapeSpin.Broadcast();
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_tape_reel"));
    TapeEdit.StatusText = TEXT("已直达 07.0s 童声窗口前！等游标跨过 8.0s 绿线立刻按住 [空格] 实机偏磁抹音覆录 [4][5][6]，保护六个孩子的名字。");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::TapeEditRetryChildren()
{
    if (!TapeEdit.bOpen || TapeEdit.bSolved) return;
    TapeEdit.bTransportPlaying = true;
    TapeEdit.bTransportFinished = false;
    TapeEdit.bDegaussHeld = false;
    TapeEdit.bFastForward = false;
    TapeEdit.bRedactFocusRun = true;
    TapeDegaussSource = 0;
    TapeEdit.PlayheadSec = 7.0f;
    TapeEdit.RedactMask = 0;
    TapeEdit.bWarn = false;
    TapeEdit.LiveTranscript = TEXT("已退回 07.0s（核心铁证 [1]-[3] 完整恢复）—— 准备在 8.0s 后按住 [空格] 护童偏磁覆录！");
    OnTapeSpin.Broadcast();
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_tape_reel"));
    TapeEdit.StatusText = TEXT("已快速退回 07.0s 重试童声窗口，无需重听前段。");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::TapeEditToggleFastForward()
{
    if (!TapeEdit.bOpen || TapeEdit.bSolved) return;
    TapeEdit.bFastForward = !TapeEdit.bFastForward;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/SFX/sfx_rec_click"));
    TapeEdit.StatusText = TapeEdit.bFastForward
        ? TEXT("走带倍速：2× 快进复听中（想精细偏磁抹音建议切回 1×）")
        : TEXT("走带倍速：已恢复 1× 标准实机走带速度");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::TapeEditCommitIntactFast()
{
    if (!TapeEdit.bOpen || TapeEdit.bSolved) return;
    TapeEdit.bTransportPlaying = false;
    TapeEdit.bTransportFinished = true;
    TapeEdit.bDegaussHeld = false;
    TapeEdit.bFastForward = false;
    TapeDegaussSource = 0;
    TapeEdit.RedactMask = 0;
    TapeEdit.PlayheadSec = 16.0f;
    TapeEditCommit();
}

void UAftertoneStorySubsystem::TapeEditRewind()
{
    if (!TapeEdit.bOpen || TapeEdit.bSolved) return;
    TapeEdit.bTransportPlaying = false;
    TapeEdit.bTransportFinished = false;
    TapeEdit.bDegaussHeld = false;
    TapeEdit.bFastForward = false;
    TapeDegaussSource = 0;
    TapeEdit.PlayheadSec = 0.0f;
    TapeEdit.RedactMask = 0;
    TapeEdit.bWarn = false;
    TapeEdit.LiveTranscript = TEXT("已倒回 00:00 起点（源母盘只读保护完好）。");
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_tape_reel"));
    TapeEdit.StatusText = TEXT("广播复录带已倒回起点。可点「▶ 护童脱敏（07.0s 起）」或「直接封装完整原档」。");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::TapeEditSetDegaussHeld(bool bHeld, int32 InputSource)
{
    if (!TapeEdit.bOpen || TapeEdit.bSolved) return;
    if (bHeld && TapeEdit.OverheatLockSec > 0.f && !IsWalkthroughActive())
    {
        TapeEdit.bWarn = true;
        TapeEdit.StatusText = FAftertoneLoc::Fmt(TEXT("高频偏磁振荡线圈热保护断电中（剩余 %.1f s）——正在冷却"), TapeEdit.OverheatLockSec);
        OnStateChanged.Broadcast();
        return;
    }
    if (bHeld)
    {
        if (TapeEdit.bDegaussHeld && InputSource != 0 && TapeDegaussSource != 0 && TapeDegaussSource != InputSource) return;
        TapeDegaussSource = InputSource;
    }
    else
    {
        if (InputSource != 0 && TapeDegaussSource != 0 && TapeDegaussSource != InputSource) return;
        TapeDegaussSource = 0;
    }
    TapeEdit.bDegaussHeld = bHeld;
    if (bHeld && TapeEdit.bTransportPlaying)
    {
        const int32 Seg = FMath::Clamp(FMath::FloorToInt(TapeEdit.PlayheadSec / 2.666f), 0, 5);
        TapeEdit.RedactMask |= (1 << Seg);
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_osc_tone_own"));
        if (Seg < 3)
        {
            TapeEdit.bWarn = true;
            TapeEdit.StatusText = FAftertoneLoc::Fmt(TEXT("警报！误抹音了核心铁证轨 [%d]！点击「倒带重录」恢复！"), Seg + 1);
        }
        else
        {
            TapeEdit.bWarn = false;
            TapeEdit.StatusText = FAftertoneLoc::Fmt(TEXT("1 kHz 偏磁抹音覆录中 → 已保护音轨 [%d] 童声真名！"), Seg + 1);
        }
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::TapeEditSelectTrack(int32 TrackIdx)
{
    if (!TapeEdit.bOpen || TapeEdit.bSolved || TrackIdx < 0 || TrackIdx >= 6) return;
    TapeEdit.SelectedTrack = TrackIdx;
    TapeEdit.bWarn = false;
    OnTapeSpin.Broadcast();
    OnPlaySfx.Broadcast(TrackIdx < 3 ? TEXT("/Game/Audio/M3/SFX/sfx_osc_tone_ref") : TEXT("/Game/Audio/M4/SFX/sfx_tape_reel"));
    static const TCHAR* Previews[6] = {
        TEXT("试听 [1] 00:00 港务假报零：“望潮号，全员撤离。”（换气声重复，核心铁证）"),
        TEXT("试听 [2] 00:02 搜救艇掉头：“收到报零，搜救艇即刻转向返航。”（核心铁证）"),
        TEXT("试听 [3] 00:17 铜盘机械齿痕：独立机械钟压印，证明求救晚了 17 分钟（核心铁证）"),
        TEXT("试听 [4] 00:17 童声报数（上）：“我是小穗，旁边是小南，我们还在第七苗圃……”（含真名）"),
        TEXT("试听 [5] 00:18 童声报数（中）：“晏晏和豆子也在，外面怎么没人回答……”（含真名）"),
        TEXT("试听 [6] 00:18 童声报数（下）：“虾米别哭，阿照鞋带我帮他系好了……”（含真名）"),
    };
    TapeEdit.StatusText = Previews[TrackIdx];
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::TapeEditToggleRedact(int32 TrackIdx)
{
    if (!TapeEdit.bOpen || TapeEdit.bSolved || TrackIdx < 0 || TrackIdx >= 6) return;
    TapeEdit.SelectedTrack = TrackIdx;
    TapeEdit.RedactMask ^= (1 << TrackIdx);
    const bool bRedacted = (TapeEdit.RedactMask & (1 << TrackIdx)) != 0;
    OnTapeSpin.Broadcast();
    OnPlaySfx.Broadcast(bRedacted ? TEXT("/Game/Audio/M3/SFX/sfx_osc_tone_own") : TEXT("/Game/Audio/SFX/sfx_rec_click"));
    if (TrackIdx < 3 && bRedacted)
    {
        TapeEdit.bWarn = true;
        TapeEdit.StatusText = TEXT("警报：你抹音了核心时间线铁证轨！公开后会被咬成伪造剪辑，请恢复 [1][2][3]！");
    }
    else
    {
        TapeEdit.bWarn = false;
        TapeEdit.StatusText = bRedacted
            ? FAftertoneLoc::Fmt(TEXT("音轨 [%d] 已覆录为 1 kHz 偏磁抹音保护音。"), TrackIdx + 1)
            : FAftertoneLoc::Fmt(TEXT("音轨 [%d] 已恢复原始磁性录音轨。"), TrackIdx + 1);
    }
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::TapeEditCommit()
{
    if (!TapeEdit.bOpen || TapeEdit.bSolved) return;
    if (TapeEdit.bTransportPlaying)
    {
        TapeEdit.bWarn = true;
        TapeEdit.StatusText = TEXT("磁带仍在走带！请等待 16 秒走带完成后再封装广播副本。");
        OnStateChanged.Broadcast();
        return;
    }
    if (!TapeEdit.bTransportFinished)
    {
        TapeEdit.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"));
        TapeEdit.StatusText = TEXT("尚未完成 16 秒实机走带校验！请先点击「▶ 启动 16 秒实机走带」核验 00:17 铁证后再封装。");
        OnStateChanged.Broadcast();
        return;
    }
    const bool bCoreErased = (TapeEdit.RedactMask & 0x07) != 0;
    if (bCoreErased)
    {
        TapeEdit.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_breaker_trip"));
        TapeEdit.StatusText = TEXT("校验失败！[1][2][3] 核心铁证轨受损，请倒带重录并避开前 8.0 秒！");
        OnStateChanged.Broadcast();
        return;
    }
    const int32 KidBits = (TapeEdit.RedactMask >> 3) & 0x07;
    if (KidBits != 0 && KidBits != 0x07)
    {
        TapeEdit.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"));
        TapeEdit.StatusText = TEXT("脱敏不完整！仅抹去部分孩子姓名仍会暴露其余人——须将 [4][5][6] 全部保留或全部 1 kHz 偏磁覆录脱敏！");
        OnStateChanged.Broadcast();
        return;
    }

    TapeEdit.bSolved = true;
    TapeEdit.bOpen = false;
    SetFlag(TEXT("signed"));
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/SFX/sfx_duplex_lock"));
    if (KidBits == 0x07)
    {
        SetFlag(TEXT("tapeRedacted"));
        RecordJournal(
            TEXT("signed"),
            TEXT("实机走带脱敏护童复录带封装完成"),
            TEXT("在 MAG/09 实机复录走带中保护了前 8.0 秒核心铁证，并精准按住 1 kHz 偏磁抹音覆录键脱敏后三段童声真名（只读源母盘仍完好封存）。东侧外环天线观景廊已解锁。"));
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("MAG/09 · 脱敏复录带封装完成");
        Card.Title = TEXT("留下铁证，藏起六个名字");
        Card.Body = TEXT("双盘磁带稳稳刹停，高频偏磁振荡线圈指示灯回绿。00:00 假报零与 00:17 机械齿痕完好无损，广播副本中的三段童声姓名已覆录为干净的 1 kHz 遮蔽音，源母盘原件亦保持只读留存。东侧外环天线观景廊气密门已滑开。");
        ShowCard(Card);
        NotifyToast(TEXT("脱敏护童复录带已封装！外环天线观景廊已滑开"));
    }
    else
    {
        SetFlag(TEXT("tapeFull"));
        UnlockPlatformAchievement(TEXT("ACH_MAG09_UNREDACTED"));
        RecordJournal(
            TEXT("signed"),
            TEXT("完整事故母盘与 00:17 签章闭合"),
            TEXT("在 MAG/09 实机校验闭合了全部六段原始录音与 00:17 独立铜盘时间签章。东侧外环天线观景廊已解锁。"));
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("MAG/09 · 完整原盘闭合");
        Card.Title = TEXT("两段录音共用一只改不了的钟");
        Card.Body = TEXT("开盘磁带稳稳刹停，00:00 假报零、00:17 机械铜盘齿痕与六名孩子的原声一字未删、完整闭合。东侧通往外环天线观景廊的气密门已滑开。");
        ShowCard(Card);
        NotifyToast(TEXT("完整证据链已闭合！外环天线观景廊已滑开"));
    }
}

void UAftertoneStorySubsystem::TapeEditHint()
{
    if (!TapeEdit.bOpen) return;
    SetFlag(TEXT("used_console_hint"));
    TapeEdit.bWarn = false;
    TapeEdit.StatusText = TEXT("操作说明：点击「启动走带」看游标从 0s 滚向 16s；0–8.0s 核心铁证切勿抹音，8.0–16.0s 按住 1 kHz 偏磁抹音覆录键（连按 5 秒触发偏磁线圈热保护）保护孩子真名。");
    OnStateChanged.Broadcast();
}

// ============================================================================
// 9. CX-NAV // B2 REAL KEPLER ORBITAL MECHANICS RENDEZVOUS (V2.0)
// ============================================================================
void UAftertoneStorySubsystem::OpenOrbitDockConsole()
{
    if (HasFlag(TEXT("signal")))
    {
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("CX-NAV · 潮汛号轨道已同步");
        Card.Title = TEXT("绿灯近在 270° 窗外");
        Card.Body = TEXT("货驳“潮汛号”已完成近距 LVLH 降高追近与 RCS 制动圆化，正稳稳悬停在 270° 玻璃窗外。前往东南侧引航信标台指定左舷苗圃或右舷检修井靠泊！");
        ShowCard(Card);
        return;
    }
    if (!HasFlag(TEXT("morse_ok")))
    {
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("CX-NAV · 需先视觉确认船长在位");
        Card.Title = TEXT("窗外潮汛号正在闪灯等待应答");
        Card.Body = TEXT("请先走向 270° 东南落地窗旁的黄铜光信号灯，对照西侧壁板国际摩斯码表，向窗外闪灯的潮汛号亲手回闪应答码「R（· — ·）」，陆禾确认在位后才会执行你的轨道点火指令！");
        ShowCard(Card);
        NotifyToast(TEXT("先操作窗边黄铜信号灯回闪 R（· — ·）与潮汛号视觉握手！"));
        return;
    }
    ActiveDialogue = FAftertoneDialogueCard();
    CloseAllConsoles();
    OrbitDock.bOpen = true;
    OrbitDock.bWarn = false;
    OrbitDock.bMorseDone = true;
    OrbitDock.RelAltitudeKm = 6.0f;
    OrbitDock.PhaseDeg = 18.0f;
    OrbitDock.ApproachProgress = 0.0f;
    OrbitDock.bOrbitSynced = false;
    OrbitDock.StatusText = TEXT("潮汛号已切入 420 km 近距 LVLH 交会走廊：当前径向偏移 Δr = +600 m、沿轨相对距离 Δx = +1200 m（1.20 km）。先发逆轨微调降高加速追近，临近时顺轨回升并用 RCS 制动锁入 ±25 m / < 0.2 m/s 靠泊门！");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::CloseOrbitDockConsole()
{
    if (OrbitDock.bOpen)
    {
        OrbitDock.bOpen = false;
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::TickOrbitDock(float DeltaSeconds)
{
    if (!OrbitDock.bOpen || OrbitDock.bSolved) return;
    const float Dt = FMath::Clamp(DeltaSeconds, 0.0f, 0.05f);

    // Exact Clohessy-Wiltshire secular along-track integration driven by the exact displayed v_rel and explicit x250 time-warp:
    // d(DeltaX)/dt = -v_rel * TimeWarpScale  (positive v_rel = closing toward DeltaX = 0)
    const float DeltaXRateMps = -OrbitDock.GetRelativeVelocityMps() * FAftertoneOrbitDockState::TimeWarpScale;
    const float NewDeltaX = FMath::Clamp(
        OrbitDock.GetAlongTrackMeters() + DeltaXRateMps * Dt,
        -35.0f * FAftertoneOrbitDockState::MetersPerPhaseDeg,
        45.0f * FAftertoneOrbitDockState::MetersPerPhaseDeg);
    OrbitDock.PhaseDeg = NewDeltaX / FAftertoneOrbitDockState::MetersPerPhaseDeg;

    const float AltErr = FMath::Abs(OrbitDock.RelAltitudeKm);
    const float PhaseErr = FMath::Abs(OrbitDock.PhaseDeg);
    const float TargetProg = FMath::Clamp(1.0f - (PhaseErr / 24.0f) * 0.65f - (AltErr / 10.0f) * 0.35f, 0.0f, 1.0f);
    OrbitDock.ApproachProgress = FMath::FInterpTo(OrbitDock.ApproachProgress, TargetProg, Dt, 3.0f);
    OrbitDock.bOrbitSynced = OrbitDock.IsInDockingGate();
}

void UAftertoneStorySubsystem::OrbitDockRetrograde()
{
    if (!OrbitDock.bOpen || OrbitDock.bSolved) return;
    OrbitDock.RelAltitudeKm = FMath::Clamp(OrbitDock.RelAltitudeKm - 4.0f, -8.0f, 12.0f);
    OrbitDock.bOrbitSynced = OrbitDock.IsInDockingGate();
    OrbitDock.bWarn = false;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_valve"));
    if (OrbitDock.RelAltitudeKm < -0.5f)
    {
        OrbitDock.StatusText = FAftertoneLoc::Fmt(TEXT("逆轨微调降高已执行！径向偏移 Δr = %.0f m，LVLH 相对追近速度 %+.2f m/s，沿轨距离正快速收拢！"),
            OrbitDock.GetRadialOffsetMeters(), OrbitDock.GetRelativeVelocityMps());
    }
    else
    {
        OrbitDock.StatusText = FAftertoneLoc::Fmt(TEXT("逆轨减速降高完成：径向偏移降至 %+.0f m（须降至负值低轨 Δr < 0 m 才能加速追近沿轨距离）。"),
            OrbitDock.GetRadialOffsetMeters());
    }
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::OrbitDockPrograde()
{
    if (!OrbitDock.bOpen || OrbitDock.bSolved) return;
    OrbitDock.RelAltitudeKm = FMath::Clamp(OrbitDock.RelAltitudeKm + 4.0f, -8.0f, 12.0f);
    OrbitDock.bOrbitSynced = OrbitDock.IsInDockingGate();
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_flow"));
    if (OrbitDock.RelAltitudeKm > 3.0f && OrbitDock.PhaseDeg > 6.0f)
    {
        OrbitDock.bWarn = true;
        OrbitDock.StatusText = FAftertoneLoc::Fmt(TEXT("反直觉轨道警告！顺轨加速反而将潮汛号抬高至 Δr = %+.0f m 更慢外轨（相对速度 %+.2f m/s），沿轨距离正在拉大！"),
            OrbitDock.GetRadialOffsetMeters(), OrbitDock.GetRelativeVelocityMps());
    }
    else if (OrbitDock.IsInRcsCaptureCorridor())
    {
        OrbitDock.bWarn = false;
        OrbitDock.StatusText = FAftertoneLoc::Fmt(TEXT("已进入 RCS 末段捕获走廊（Δr = %+.0f m, Δx = %+.0f m）！立即点击「◎ RCS 圆化定轨」制动锁入 ±25 m / < 0.2 m/s 靠泊门！"),
            OrbitDock.GetRadialOffsetMeters(), OrbitDock.GetAlongTrackMeters());
    }
    else
    {
        OrbitDock.bWarn = false;
        OrbitDock.StatusText = FAftertoneLoc::Fmt(TEXT("顺轨加速抬高完成：径向偏移 %+.0f m，沿轨距离 %+.0f m，相对速度 %+.2f m/s。"),
            OrbitDock.GetRadialOffsetMeters(), OrbitDock.GetAlongTrackMeters(), OrbitDock.GetRelativeVelocityMps());
    }
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::OrbitDockFineTrim()
{
    if (!OrbitDock.bOpen || OrbitDock.bSolved) return;
    if (FMath::Abs(OrbitDock.GetRadialOffsetMeters()) > FAftertoneOrbitDockState::RcsMaxRadialMeters)
    {
        OrbitDock.bWarn = true;
        OrbitDock.bOrbitSynced = OrbitDock.IsInDockingGate();
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"));
        OrbitDock.StatusText = FAftertoneLoc::Fmt(TEXT("当前径向偏移过大（Δr = %+.0f m），RCS 末段无法直接消去！请先用顺/逆轨将径向收拢至 ±250 m 捕获走廊内。"),
            OrbitDock.GetRadialOffsetMeters());
        OnStateChanged.Broadcast();
        return;
    }
    if (FMath::Abs(OrbitDock.GetAlongTrackMeters()) > FAftertoneOrbitDockState::RcsMaxAlongTrackMeters)
    {
        OrbitDock.bWarn = true;
        OrbitDock.bOrbitSynced = OrbitDock.IsInDockingGate();
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"));
        OrbitDock.StatusText = FAftertoneLoc::Fmt(TEXT("当前沿轨相对距离过大（%+.0f m），RCS 末段制动够不到！请先借低轨追近至 ±430 m 捕获走廊内。"),
            OrbitDock.GetAlongTrackMeters());
        OnStateChanged.Broadcast();
        return;
    }
    OrbitDock.RelAltitudeKm = 0.0f;
    OrbitDock.PhaseDeg = 0.0f;
    OrbitDock.ApproachProgress = 1.0f;
    OrbitDock.bOrbitSynced = OrbitDock.IsInDockingGate();
    OrbitDock.bWarn = false;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_beacon_horn"));
    OnLampFlash.Broadcast(true, true);
    OrbitDock.StatusText = TEXT("RCS 制动圆化定轨完成！Δr = 0 m、Δx = 0 m（±25 m 门内）、相对速度 0.00 m/s（< 0.2 m/s），点击「锁定靠泊轨道」！ ");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::OrbitDockConfirmLock()
{
    if (!OrbitDock.bOpen || OrbitDock.bSolved) return;
    // Live gate recomputation — never trust a stale previous-frame boolean!
    const bool bInWindow = OrbitDock.IsInDockingGate();
    OrbitDock.bOrbitSynced = bInWindow;
    if (!bInWindow)
    {
        OrbitDock.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"));
        OrbitDock.StatusText = FAftertoneLoc::Fmt(TEXT("交会尚未进入靠泊门（Δr = %+.0f m, Δx = %+.0f m, v = %+.2f m/s）！须先降高追近沿轨距离，再顺轨回升并用 RCS 制动圆化。"),
            OrbitDock.GetRadialOffsetMeters(), OrbitDock.GetAlongTrackMeters(), OrbitDock.GetRelativeVelocityMps());
        OnStateChanged.Broadcast();
        return;
    }
    OrbitDock.bSolved = true;
    OrbitDock.bOpen = false;
    OrbitDock.RelAltitudeKm = 0.0f;
    OrbitDock.PhaseDeg = 0.0f;
    OrbitDock.ApproachProgress = 1.0f;
    SetFlag(TEXT("signal"));
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_rf_lock"));
    RecordJournal(
        TEXT("signal"),
        TEXT("LVLH 近距交会靠泊锁定"),
        TEXT("在 420 km 轨道近距 LVLH 交会走廊内，先发逆轨脉冲令潮汛号径向降高加速追近 1.2 km 相对距离，再顺轨回升并以 RCS 制动圆化锁入 ±25 m / < 0.2 m/s 靠泊门，窗外船灯转绿。"));

    FAftertoneDialogueCard Card;
    Card.Speaker = TEXT("CX-NAV · 潮汛号已贴近窗外");
    Card.Title = TEXT("绿灯就在 270° 玻璃外");
    Card.Body = TEXT("270° 落地玻璃外，原本遥远的货驳“潮汛号”沿着你的逆轨/顺轨指令稳稳滑近，船体姿态灯由琥珀转为翠绿。陆禾在短波里喊道：“位置太漂亮了！快去东南侧引航信标告诉我——靠左舷苗圃，还是靠右舷检修井？”");
    ShowCard(Card);
    NotifyToast(TEXT("潮汛号已实景切入近轨！前往东南侧引航信标指定靠泊舷口"));
}

void UAftertoneStorySubsystem::OrbitDockHint()
{
    if (!OrbitDock.bOpen) return;
    SetFlag(TEXT("used_console_hint"));
    OrbitDock.bWarn = false;
    OrbitDock.StatusText = TEXT("LVLH 近距交会参考：低轨跑得快、高轨跑得慢。先点逆轨将径向偏移 Δr 降至负值（如 -600 m）加速追近沿轨距离 Δx，进入 ±430 m 走廊后点顺轨回升并执行 RCS 圆化锁入 ±25 m / < 0.2 m/s 靠泊门。");
    OnStateChanged.Broadcast();
}

// ============================================================================
// 10. NUR-07 // A1 OBRA-DINN NURSERY VISUAL ID & SLING WEIGHT DEDUCTION (V2.0)
// ============================================================================
void UAftertoneStorySubsystem::OpenDeductionConsole()
{
    if (HasFlag(TEXT("boarded")))
    {
        return;
    }
    ActiveDialogue = FAftertoneDialogueCard();
    CloseAllConsoles();
    Deduction.bOpen = true;
    Deduction.bWarn = false;
    Deduction.StatusText = TEXT("结合现场 6 名儿童的衣着身高特征与墙面体征限重卡，核对身份并完成编组：气囊 A / B 各限重 ≤ 45 kg 且须容纳全部 3 名内圈儿童（豆子、虾米、阿照），阿照不可独留；牵手组仅限外圈儿童。");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::CloseDeductionConsole()
{
    if (Deduction.bOpen)
    {
        Deduction.bOpen = false;
        OnStateChanged.Broadcast();
    }
}

FString UAftertoneStorySubsystem::GetChildShortName(int32 NameIdx)
{
    static const TCHAR* Names[6] = { TEXT("小穗"), TEXT("小南"), TEXT("晏晏"), TEXT("豆子"), TEXT("虾米"), TEXT("阿照") };
    return ALOC((NameIdx >= 0 && NameIdx < 6) ? Names[NameIdx] : TEXT("未点名"));
}

int32 UAftertoneStorySubsystem::GetDeductionFieldCallName(int32 ChildIdx) const
{
    return Deduction.FieldCallNames.IsValidIndex(ChildIdx) ? Deduction.FieldCallNames[ChildIdx] : -1;
}

void UAftertoneStorySubsystem::DeductionCallChildIn3D(int32 ChildIdx)
{
    if (Deduction.bSolved || HasFlag(TEXT("boarded")) || ChildIdx < 0 || ChildIdx >= 6) return;
    if (Deduction.FieldCallNames.Num() < 6) Deduction.FieldCallNames = { -1, -1, -1, -1, -1, -1 };
    if (Deduction.IdAnswers.Num() < 3) Deduction.IdAnswers = { 1, 0, 2 };

    const int32 NextName = (Deduction.FieldCallNames[ChildIdx] + 1) % 6;
    Deduction.FieldCallNames[ChildIdx] = NextName;

    // Sync the 3 key visual identification answers directly from 3D roll-call!
    if (ChildIdx == 0) Deduction.IdAnswers[0] = NextName;
    else if (ChildIdx == 3) Deduction.IdAnswers[1] = NextName;
    else if (ChildIdx == 5) Deduction.IdAnswers[2] = NextName;
    Deduction.bWarn = false;

    if (NextName == ChildIdx)
    {
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/SFX/sfx_duplex_lock"));
        OnChildRollCallMatched.Broadcast(ChildIdx);
        if (ChildIdx == 0)
        {
            NotifyToast(TEXT("小穗抬头轻声应了一句：“到。大姐头在这儿，六个都在。”（再按 [E] 可展开右侧气囊配重条）"));
        }
        else if (ChildIdx == 3)
        {
            NotifyToast(TEXT("豆子扶正砖红毛线帽，小声答：“到！”（已同步登记体征卡）"));
        }
        else if (ChildIdx == 5)
        {
            NotifyToast(TEXT("阿照攥紧蓝白袖口，轻轻点点头：“到。”（已同步登记体征卡）"));
        }
        else
        {
            NotifyToast(FAftertoneLoc::Fmt(TEXT("%s眨眨眼轻声答道：“到！”"), *GetChildShortName(NextName)));
        }
    }
    else
    {
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/SFX/sfx_paper_flip"));
        NotifyToast(FAftertoneLoc::Fmt(TEXT("你轻唤了一声“%s”——孩子摇了摇头，继续按 [E] 核对衣帽特征"), *GetChildShortName(NextName)));
    }
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::DeductionCycleId(int32 QuestionIdx)
{
    if (!Deduction.bOpen || Deduction.bSolved || QuestionIdx < 0 || QuestionIdx >= 3) return;
    if (Deduction.IdAnswers.Num() < 3) Deduction.IdAnswers = { 1, 0, 2 };
    if (Deduction.FieldCallNames.Num() < 6) Deduction.FieldCallNames = { -1, -1, -1, -1, -1, -1 };
    Deduction.IdAnswers[QuestionIdx] = (Deduction.IdAnswers[QuestionIdx] + 1) % 6;
    if (QuestionIdx == 0) Deduction.FieldCallNames[0] = Deduction.IdAnswers[0];
    else if (QuestionIdx == 1) Deduction.FieldCallNames[3] = Deduction.IdAnswers[1];
    else if (QuestionIdx == 2) Deduction.FieldCallNames[5] = Deduction.IdAnswers[2];
    Deduction.bWarn = false;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/SFX/sfx_paper_flip"));
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::DeductionCycleKidGroup(int32 KidIdx)
{
    if (!Deduction.bOpen || Deduction.bSolved || KidIdx < 0 || KidIdx >= 6) return;
    if (Deduction.KidGroups.Num() < 6) Deduction.KidGroups = { 0, 0, 0, 1, 1, 2 };
    Deduction.KidGroups[KidIdx] = (Deduction.KidGroups[KidIdx] + 1) % 3;
    Deduction.bWarn = false;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/SFX/sfx_rec_click"));
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::DeductionSetStateDirect(int32 Q0, int32 Q1, int32 Q2, const TArray<int32>& Groups)
{
    Deduction.IdAnswers = { Q0, Q1, Q2 };
    if (Deduction.FieldCallNames.Num() < 6) Deduction.FieldCallNames = { -1, -1, -1, -1, -1, -1 };
    Deduction.FieldCallNames[0] = Q0;
    Deduction.FieldCallNames[3] = Q1;
    Deduction.FieldCallNames[5] = Q2;
    if (Groups.Num() == 6) Deduction.KidGroups = Groups;
    Deduction.bWarn = false;
    OnStateChanged.Broadcast();
}

int32 UAftertoneStorySubsystem::GetDeductionGroupWeight(int32 GroupIdx) const
{
    static const int32 Weights[6] = { 24, 22, 19, 17, 15, 13 };
    int32 Sum = 0;
    for (int32 i = 0; i < 6; ++i)
    {
        if (Deduction.KidGroups.IsValidIndex(i) && Deduction.KidGroups[i] == GroupIdx)
        {
            Sum += Weights[i];
        }
    }
    return Sum;
}

void UAftertoneStorySubsystem::DeductionSubmitVerify()
{
    if (!Deduction.bOpen || Deduction.bSolved) return;
    if (Deduction.IdAnswers.Num() < 3 || Deduction.KidGroups.Num() < 6) return;

    int32 IdErrors = 0;
    if (Deduction.IdAnswers[0] != 0) ++IdErrors;
    if (Deduction.IdAnswers[1] != 3) ++IdErrors;
    if (Deduction.IdAnswers[2] != 5) ++IdErrors;

    const int32 W0 = GetDeductionGroupWeight(0);
    const int32 W1 = GetDeductionGroupWeight(1);
    const int32 W2 = GetDeductionGroupWeight(2);
    const bool bWeightOk = (W0 <= 45 && W1 <= 45 && W2 <= 45);

    // Inner-ring children [3]=DouZi, [4]=XiaMi, [5]=AZhao are behind half-vacuum bulkhead -> MUST be in pressurized bags (0 or 1)!
    const bool bInnerProtected = (Deduction.KidGroups[3] != 2 && Deduction.KidGroups[4] != 2 && Deduction.KidGroups[5] != 2);

    const int32 AZhaoGrp = Deduction.KidGroups[5];
    int32 SameGrpCount = 0;
    for (int32 i = 0; i < 6; ++i)
    {
        if (Deduction.KidGroups[i] == AZhaoGrp) ++SameGrpCount;
    }
    const bool bCompanionOk = (SameGrpCount >= 2);

    if (IdErrors > 0 || !bWeightOk || !bInnerProtected || !bCompanionOk)
    {
        Deduction.bWarn = true;
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"));
        FString Diag = ALOC(TEXT("整批核验未通过："));
        if (IdErrors > 0) Diag += FAftertoneLoc::Fmt(TEXT("有 %d 项现场外观身份辨认不符；"), IdErrors);
        if (!bWeightOk) Diag += FAftertoneLoc::Fmt(TEXT("编组超重（气囊A %dkg / 气囊B %dkg / 牵手组 %dkg，上限均 45kg）；"), W0, W1, W2);
        if (!bInnerProtected) Diag += ALOC(TEXT("内圈儿童（豆子/虾米/阿照）位于半真空隔舱，必须编入气囊 A 或气囊 B，不能直接编入牵手组；"));
        if (!bCompanionOk) Diag += ALOC(TEXT("最小的阿照被单独编组，怕黑不肯进气囊！"));
        Deduction.StatusText = Diag;
        OnStateChanged.Broadcast();
        return;
    }

    Deduction.bSolved = true;
    Deduction.bOpen = false;
    BoardedMode = TEXT("six");
    SetFlag(TEXT("boarded"));
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/SFX/sfx_duplex_lock"));
    RecordJournal(
        TEXT("boarded"),
        TEXT("六名儿童完成配重编组全员撤离"),
        TEXT("实地核对六名儿童衣着体征并按 ≤ 45 kg 限重编成三组安全转运，八人齐装抵达逃生艇坞。"));

    FAftertoneDialogueCard Card;
    Card.Speaker = TEXT("梁秋 · 全员核验通过");
    Card.Title = TEXT("把鲸放进水里，八人齐装");
    Card.Body = TEXT("两具折叠气囊沿地上白线稳稳鼓起，每一组都没超 45 公斤，阿照紧紧攥着姐姐的手一点没哭。最后一只小鞋踏上逃生艇甲板时，小穗从头清清楚楚数到了六。东侧逃生艇坞气密门已滑开！");
    ShowCard(Card);
    NotifyToast(TEXT("整批核验通过！全部六名儿童与梁秋已安全移至逃生艇坞"));
}

void UAftertoneStorySubsystem::DeductionHint()
{
    if (!Deduction.bOpen) return;
    SetFlag(TEXT("used_console_hint"));
    Deduction.bWarn = false;
    Deduction.StatusText = TEXT("核查方法：观察房间里 6 个孩子的衣帽颜色与身高，再对照北墙限重卡；须将内圈三人（豆子、虾米、阿照）全部放入气囊 A / B，每组 ≤ 45 kg 且阿照需有同伴陪同。");
    OnStateChanged.Broadcast();
}

// ============================================================================
// v3.1: UV 365nm FORENSICS, 00:17 CONTRADICTION BOARD, COPPER-SEAL RUBBING & WORLD TOYS (all persisted in Flags)
// ============================================================================
void UAftertoneStorySubsystem::ShowFloatingNote(const FString& Speaker, const FString& Title, const FString& Body, float AutoDismissSec)
{
    FAftertoneDialogueCard Card;
    Card.Speaker = Speaker;
    Card.Title = Title;
    Card.Body = Body;
    Card.bNonBlocking = !IsWalkthroughActive();
    Card.AutoDismissSec = AutoDismissSec;
    ShowCard(Card);
}

FString UAftertoneStorySubsystem::GetUvClueTitle(FName ClueId)
{
    auto ResolveRaw = [&]() -> FString
    {
        if (ClueId == TEXT("uv_board")) return TEXT("荧光戳记 · 货运组转乘单 +6 / 00:17");
        if (ClueId == TEXT("uv_whale")) return TEXT("荧光蜡笔小白鲸 · 鲸肚子下面");
        if (ClueId == TEXT("uv_clinic")) return TEXT("荧光冷却液左手印 · 三短一长");
        if (ClueId == TEXT("uv_pumps")) return TEXT("荧光粉笔记号 · V-01 / V-03 间歇泄压窗 3.4s");
        if (ClueId == TEXT("uv_nursery")) return TEXT("荧光童画星图 · 六个人一起走");
        if (ClueId == TEXT("uv_archive")) return TEXT("荧光防伪印记 · 00:17 原盘拆封");
        return TEXT("荧光痕迹");
    };
    return ALOC(ResolveRaw());
}

bool UAftertoneStorySubsystem::DiscoverUvClue(FName ClueId)
{
    if (ClueId.IsNone() || HasFlag(ClueId)) return false;
    FString Text;
    if (ClueId == TEXT("uv_board")) Text = TEXT("UV 灯下，大厅公告板空钉孔旁浮出货运组的荧光戳记：转乘单 +6，时间 00:17。原件被人从这里撕走了。");
    else if (ClueId == TEXT("uv_whale")) Text = TEXT("宿舍工具柜底部与地面上，孩子用荧光蜡笔画了一条小白鲸和箭头：“鲸肚子下面 · 折叠气囊”。");
    else if (ClueId == TEXT("uv_clinic")) Text = TEXT("救生柜侧壁残留一枚荧光冷却液左手印，旁边写着“7号苗圃 · 三短一长 · 左手握不住裸缆”。是梁秋留下的。");
    else if (ClueId == TEXT("uv_pumps")) Text = TEXT("红阀上方的荧光粉笔记号：“V-01 / V-03 间歇泄压窗 3.4s”。老严留给后来者的拧阀节奏：等嘶鸣降调再上手。");
    else if (ClueId == TEXT("uv_nursery")) Text = TEXT("第七苗圃黑板边缘藏着一幅荧光星图，六颗星连成一条线，下面歪歪扭扭写着“六个人一起走”。");
    else if (ClueId == TEXT("uv_archive")) Text = TEXT("MAG/09 桌侧壁的荧光防伪印记：“00:17 原盘拆封 · 08.0s 童声保护界”。有人早就标好了从哪一秒开始保护孩子的名字。");
    else return false;

    SetFlag(ClueId);
    const FString CanonicalTitle = [&]() -> FString
    {
        if (ClueId == TEXT("uv_board")) return TEXT("荧光戳记 · 货运组转乘单 +6 / 00:17");
        if (ClueId == TEXT("uv_whale")) return TEXT("荧光蜡笔小白鲸 · 鲸肚子下面");
        if (ClueId == TEXT("uv_clinic")) return TEXT("荧光冷却液左手印 · 三短一长");
        if (ClueId == TEXT("uv_pumps")) return TEXT("荧光粉笔记号 · V-01 / V-03 间歇泄压窗 3.4s");
        if (ClueId == TEXT("uv_nursery")) return TEXT("荧光童画星图 · 六个人一起走");
        if (ClueId == TEXT("uv_archive")) return TEXT("荧光防伪印记 · 00:17 原盘拆封");
        return TEXT("荧光痕迹");
    }();
    RecordJournal(ClueId, FString::Printf(TEXT("UV 取证 // %s"), *CanonicalTitle), Text);
    if (HasFlag(TEXT("uv_board")) && HasFlag(TEXT("uv_whale")) && HasFlag(TEXT("uv_clinic"))
        && HasFlag(TEXT("uv_pumps")) && HasFlag(TEXT("uv_nursery")) && HasFlag(TEXT("uv_archive")))
    {
        UnlockPlatformAchievement(TEXT("ACH_UV_FORENSICS_ALL"));
    }
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/SFX/sfx_duplex_lock"));
    NotifyToast(FAftertoneLoc::Fmt(TEXT("✦ 365nm 荧光取证：%s（已记入调查板）"), *ALOC(CanonicalTitle)));
    OnStateChanged.Broadcast();
    return true;
}

bool UAftertoneStorySubsystem::IsDeduceCardAvailable(FName CardId) const
{
    if (CardId == TEXT("c_duplex")) return HasFlag(TEXT("duplex"));
    if (CardId == TEXT("c_tape")) return HasFlag(TEXT("tape"));
    if (CardId == TEXT("c_board")) return HasFlag(TEXT("uv_board")) || HasFlag(TEXT("board"));
    if (CardId == TEXT("c_0017")) return HasFlag(TEXT("correctionCopy")) || HasFlag(TEXT("seal")) || bChartCarbonLifted || bManifestCarbonLifted;
    if (CardId == TEXT("c_nightlamp")) return HasFlag(TEXT("chart")) || HasFlag(TEXT("manifest")) || bManifestCarbonLifted || HasFlag(TEXT("toy_note_archive_cabinet"));
    if (CardId == TEXT("c_roster")) return HasFlag(TEXT("roster"));
    if (CardId == TEXT("c_whale")) return HasFlag(TEXT("pattern")) || HasFlag(TEXT("mural_seen")) || HasFlag(TEXT("uv_nursery")) || HasFlag(TEXT("uv_archive")) || HasFlag(TEXT("seal"));
    if (CardId == TEXT("c_uvwhale")) return HasFlag(TEXT("uv_whale")) || HasFlag(TEXT("uv_clinic"));
    return false;
}

int32 UAftertoneStorySubsystem::GetSolvedDeduceCount() const
{
    int32 N = 0;
    if (HasFlag(TEXT("deduce_1"))) ++N;
    if (HasFlag(TEXT("deduce_2"))) ++N;
    if (HasFlag(TEXT("deduce_3"))) ++N;
    if (HasFlag(TEXT("deduce_4"))) ++N;
    return N;
}

FName UAftertoneStorySubsystem::TryDeducePair(FName CardA, FName CardB)
{
    if (CardA.IsNone() || CardB.IsNone() || CardA == CardB) return NAME_None;
    if (!IsDeduceCardAvailable(CardA) || !IsDeduceCardAvailable(CardB)) return NAME_None;

    auto IsPair = [&](const TCHAR* X, const TCHAR* Y)
    {
        return (CardA == FName(X) && CardB == FName(Y)) || (CardA == FName(Y) && CardB == FName(X));
    };

    FName DeduceId = NAME_None;
    FString Title;
    FString Text;
    if (IsPair(TEXT("c_duplex"), TEXT("c_tape")))
    {
        DeduceId = TEXT("deduce_1");
        Title = TEXT("矛盾一 · 报零是重播的旧带");
        Text = TEXT("COM/02 双线核验证明舱内活人一直在回应，而“全员撤离”广播里那口重复的换气声，和宿舍演习原带完全一致——报零不是现场录的，是有人重播了旧带。");
    }
    else if (IsPair(TEXT("c_board"), TEXT("c_0017")))
    {
        DeduceId = TEXT("deduce_2");
        Title = TEXT("矛盾二 · 官方空白的 17 分钟");
        Text = TEXT("公告板空钉孔旁的转乘单 +6 与 00:17 蓝纸底联（或铜盘齿痕）指向同一时刻：报零后第 17 分钟仍有人在向苗圃送面罩，官方日志却是空白。");
    }
    else if (IsPair(TEXT("c_nightlamp"), TEXT("c_roster")))
    {
        DeduceId = TEXT("deduce_3");
        Title = TEXT("矛盾三 · 岑遥瞒下的三年续氧");
        Text = TEXT("病历夹上“温控货六箱 + 夜灯一盏”的批注，与宿舍六人身高册逐年长高的刻度对得上：岑遥把六个孩子登记成货物，瞒着港务续了三年生活氧。");
    }
    else if (IsPair(TEXT("c_whale"), TEXT("c_uvwhale")))
    {
        DeduceId = TEXT("deduce_4");
        Title = TEXT("矛盾四 · 折叠气囊在鲸肚子下");
        Text = TEXT("苗圃北墙的白鲸壁画与荧光线索指向同一个暗号：“鲸肚子下面”——轮班宿舍工具柜最底层，就是折叠气囊的藏处。");
    }

    if (DeduceId.IsNone())
    {
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"));
        NotifyToast(TEXT("这两条线索之间推不出矛盾——换一组试试"));
        return NAME_None;
    }
    if (HasFlag(DeduceId))
    {
        NotifyToast(FAftertoneLoc::Fmt(TEXT("已连线：%s"), *ALOC(Title)));
        return DeduceId;
    }
    SetFlag(DeduceId);
    RecordJournal(DeduceId, Title, Text);
    if (GetSolvedDeduceCount() >= 4)
    {
        UnlockPlatformAchievement(TEXT("ACH_CONTRADICTION_MASTER"));
    }
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/SFX/sfx_duplex_lock"));
    NotifyToast(FAftertoneLoc::Fmt(TEXT("✦ 矛盾连线成立：%s（对话中已解锁对应质询）"), *ALOC(Title)));
    OnStateChanged.Broadcast();
    return DeduceId;
}

void UAftertoneStorySubsystem::CommitCopperSealRubbing()
{
    if (HasFlag(TEXT("seal"))) return;
    SetFlag(TEXT("seal"));
    UnlockPlatformAchievement(TEXT("ACH_COPPER_0017"));
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_copper_rub"));
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/SFX/sfx_duplex_lock"));
    RecordJournal(
        TEXT("seal"),
        TEXT("独立机械签章（铜盘 00:17）"),
        TEXT("你用石墨亲手拓下铅铜盘边缘的整圈齿痕，最后一道咬在站时 00:17。齿轮没接入站网，公司无法把母盘污蔑为事后剪辑。"));
    NotifyToast(TEXT("00:17 铜盘拓印完成！独立机械签章已封存为铁证"));
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::TriggerWorldToyNote(FName NoteId)
{
    FString Speaker;
    FString Title;
    FString Body;
    bool bJournal = true;
    if (NoteId == TEXT("note_dock_locker")) { Speaker = TEXT("气闸储物柜 · 内侧纸条"); Title = TEXT("替班表背面"); Body = TEXT("“阿澄，如果你回来了，先听舱壁。外面的广播不一定是真的。——岑”"); }
    else if (NoteId == TEXT("note_quarters_drawer")) { Speaker = TEXT("宿舍抽屉 · 折角便签"); Title = TEXT("第 36 次换电池"); Body = TEXT("“夜灯电池第 36 次更换。阿照说灯亮着就不怕。下个月的还在货运单上。——梁”"); }
    else if (NoteId == TEXT("note_clinic_cabinet")) { Speaker = TEXT("诊疗柜 · 药品清点卡"); Title = TEXT("面罩 6 / 6"); Body = TEXT("“儿童应急面罩 6 / 6 已转运第七苗圃，00:17 签收。港务签收栏：空。”"); }
    else if (NoteId == TEXT("note_archive_cabinet")) { Speaker = TEXT("档案柜 · 封条背面"); Title = TEXT("原盘只有一份"); Body = TEXT("“原盘不许重录。真的东西只能有一份，要护的名字从第八秒开始。——港务档案员"); }
    else if (NoteId == TEXT("radio_914")) { Speaker = TEXT("91.4 MHz · 东海近岸溢波"); Title = TEXT("船员老式调频机 · 过境窗口"); Body = TEXT("船员私带的老式调频机，每逢过境东海上空便能蹭收可穿透电离层的近岸港口民用调频溢波（88–108 MHz）——“……东海回收港，东北风四到五级，近地轨道过境窗口 00:12 至 00:21，请各转运站留意补给舱调度……”"); }
    else if (NoteId == TEXT("radio_968")) { Speaker = TEXT("96.8 MHz · 货轮靠泊通话"); Title = TEXT("左舷灯常亮"); Body = TEXT("“潮汛号呼叫望潮号，左舷灯常亮，重复，左舷灯常亮——我们不走。”"); }
    else if (NoteId == TEXT("radio_1012")) { Speaker = TEXT("101.2 MHz · 苗圃哼唱"); Title = TEXT("跑调的鲸鱼歌"); Body = TEXT("（沙沙底噪里，几个孩子跑调地哼着鲸鱼歌，数到五时有人笑场，梁秋在旁边轻声说“再来一遍”。）"); }
    else if (NoteId == TEXT("radio_1066")) { Speaker = TEXT("106.6 MHz · 私改民频中继"); Title = TEXT("00:17 残缺求救 · 请不要报零"); Body = TEXT("（站内工程师私改民频应急残缺中继）“……这里是第七苗圃……六个……请不要报零……”（信号在第 17 分钟断裂）"); }
    else if (NoteId == TEXT("mist_nursery")) { Speaker = TEXT("小穗"); Title = TEXT("叶子在喝水"); Body = TEXT("“哇，叶子在喝水！梁老师说植物也会怕渴，就像我们怕黑一样。你再按一下嘛！”"); bJournal = false; }
    else if (NoteId == TEXT("plaque_boyle")) { Speaker = TEXT("技术铭牌 · HYD/04"); Title = TEXT("气液蓄能均压台（氮气背压驱动液压联锁）"); Body = TEXT("等温玻意耳定律 P1·V1 + P2·V2 = P_f·(V1 + V2)。主缸 V_A = 20 L（初压 8.0 MPa = 160 MPa·L），副缸 V_B = 60 L，旁通罐 20 L（2.0 MPa = 40 MPa·L）。闭旁通→抽回余压（+40）→注 N2 瓶（+120）→ 总气量 320 MPa·L / 80 L = 4.00 MPa 解除液压联锁。"); bJournal = false; }
    else if (NoteId == TEXT("plaque_eclss")) { Speaker = TEXT("技术铭牌 · ECLSS-07"); Title = TEXT("航天生保呼吸混气规范"); Body = TEXT("安全呼吸窗：总压 95–105 kPa（约 1 atm），O2 占比 19.5%–23.5%（约 20–23 kPa），CO2 < 0.5%。主站常年依赖再生式分子筛循环；封舱断电应急时投入一次性 LiOH 吸附备用罐。"); bJournal = false; }
    else if (NoteId == TEXT("plaque_nursery")) { Speaker = TEXT("技术铭牌 · NUR-07"); Title = TEXT("苗圃儿童撤离限重与分组规范"); Body = TEXT("气囊 A / 气囊 B / 牵手步行三组各自限重 ≤ 45 kg（总重 110 kg：小穗 24、小南 22、晏晏 19、豆子 17、虾米 15、阿照 13）。内圈三人（豆子、虾米、阿照）须入气囊且阿照怕黑绝不可独留。"); bJournal = false; }
    else if (NoteId == TEXT("plaque_ohm")) { Speaker = TEXT("技术铭牌 · PWR/06"); Title = TEXT("48V 直流母线与 500V 兆欧表绝缘规范"); Body = TEXT("阶段 1：500 V 直流兆欧表摇测 A/B/C/D 四路对地绝缘（合格线 ≥ 5.0 MΩ），隔离因潮湿盐雾碳化爬电击穿的 0.2 MΩ 支路。阶段 2：48 V DC 母线断路器上限 30.0 A（1440 W），保留 L-01 货梯主电机 (960W) 与 L-02 导轨锁 (240W) 合计 25.0 A 合闸。"); bJournal = false; }
    else if (NoteId == TEXT("plaque_orbital")) { Speaker = TEXT("技术铭牌 · CX-NAV & 摩斯灯号"); Title = TEXT("国际摩斯 R 码与 LVLH 近距交会规范"); Body = TEXT("视觉握手：国际摩斯码 R = 「· — ·」（短·长·短）。420 km LVLH 近距交会走廊：初始径向偏移 Δr = +600 m、沿轨距离 Δx = +1200 m（1.20 km）。逆轨降高（Δr < 0 m）加速追近，进入 ±430 m 后顺轨回升并用 RCS 制动圆化锁入 ±25 m / < 0.2 m/s 靠泊门。"); bJournal = false; }
    else return;

    const FName ToyFlag(*FString::Printf(TEXT("toy_%s"), *NoteId.ToString()));
    const bool bFirst = !HasFlag(ToyFlag);
    if (bFirst)
    {
        SetFlag(ToyFlag);
        if (bJournal)
        {
            RecordJournal(ToyFlag, FString::Printf(TEXT("%s // %s"), *Speaker, *Title), Body);
        }
        if (HasFlag(TEXT("toy_radio_914")) && HasFlag(TEXT("toy_radio_968"))
            && HasFlag(TEXT("toy_radio_1012")) && HasFlag(TEXT("toy_radio_1066")))
        {
            UnlockPlatformAchievement(TEXT("ACH_RADIO_ARCHIVIST"));
        }
    }
    ShowFloatingNote(Speaker, Title, Body, 7.5f);
    if (bFirst && bJournal)
    {
        OnStateChanged.Broadcast();
    }
}

// ============================================================================
// 11. MORSE-270 // B2 LIVE 3D WINDOW BRASS SIGNAL LAMP HANDSHAKE (V2.0)
// ============================================================================
void UAftertoneStorySubsystem::OpenMorseLampConsole()
{
    if (HasFlag(TEXT("morse_ok")))
    {
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("270° 舷窗黄铜信号灯");
        Card.Title = TEXT("视觉握手已完成");
        Card.Body = TEXT("窗外“潮汛号”已经回闪两道白光确认陆禾在位。现在去中央矮式导引台操作 CX-NAV 近距 LVLH 轨道交会！");
        ShowCard(Card);
        return;
    }
    ActiveDialogue = FAftertoneDialogueCard();
    CloseAllConsoles();
    MorseLamp.bOpen = true;
    MorseLamp.bWarn = false;
    MorseLamp.bHoldingShutter = false;
    MorseLamp.HoldSec = 0.0f;
    MorseLamp.InputCode.Empty();
    MorseLamp.StatusText = TEXT("窗外“潮汛号”正在闪灯等待确认！对照西侧壁板国际摩斯码表，按住遮光手柄向窗外亲手打出「收到 / 应答」字母码（短闪 <0.35s / 长闪 ≥0.35s）！");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::CloseMorseLampConsole()
{
    if (MorseLamp.bOpen)
    {
        MorseLamp.bOpen = false;
        MorseLamp.bHoldingShutter = false;
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::MorseLampPress(int32 InputSource)
{
    if (!MorseLamp.bOpen || MorseLamp.bSolved) return;
    if (MorseLamp.bHoldingShutter && InputSource != 0 && MorseHoldSource != 0 && MorseHoldSource != InputSource) return;
    MorseHoldSource = InputSource;
    MorseLamp.bHoldingShutter = true;
    MorseLamp.HoldSec = 0.0f;
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_lamp_shutter"));
}

void UAftertoneStorySubsystem::MorseLampRelease(int32 InputSource)
{
    if (!MorseLamp.bOpen || MorseLamp.bSolved || !MorseLamp.bHoldingShutter) return;
    if (InputSource != 0 && MorseHoldSource != 0 && MorseHoldSource != InputSource) return;
    const bool bLong = (MorseLamp.HoldSec >= 0.35f);
    MorseLamp.bHoldingShutter = false;
    MorseLamp.HoldSec = 0.0f;
    MorseHoldSource = 0;
    MorseLampTapDirect(bLong);
}

void UAftertoneStorySubsystem::MorseLampTapDirect(bool bLong)
{
    if (!MorseLamp.bOpen || MorseLamp.bSolved) return;
    if (MorseLamp.InputCode.Len() >= 3) MorseLamp.InputCode.Empty();
    MorseLamp.InputCode.Append(bLong ? TEXT("L") : TEXT("S"));
    OnLampFlash.Broadcast(bLong, false);
    OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_lamp_shutter"));

    if (MorseLamp.InputCode == TEXT("SLS"))
    {
        MorseLamp.bSolved = true;
        MorseLamp.bOpen = false;
        OrbitDock.bMorseDone = true;
        SetFlag(TEXT("morse_ok"));
        OnLampFlash.Broadcast(true, true);
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_lamp_reply"));
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_beacon_horn"));
        RecordJournal(TEXT("morse_ok"), TEXT("270° 落地窗光信号应答"), TEXT("亲手操纵舷窗黄铜灯打出国际摩斯码 R（· — ·），窗外货驳潮汛号立即连闪两道白光确认陆禾就位。"));

        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("潮汛号 · 陆禾（视觉回闪）");
        Card.Title = TEXT("看见你的灯了！报轨道脉冲");
        Card.Body = TEXT("270° 漆黑太空里，潮汛号船头瞬间回闪两道耀眼白光！陆禾的声音在耳机里清清楚楚响起：“看见你的 R 码了，阿澄！我现在在你们上方外轨跑得慢，快去中央 CX-NAV 导引台给我发降轨脉冲！”");
        ShowCard(Card);
        NotifyToast(TEXT("摩斯光信号应答成功！前往中央 CX-NAV 轨道导引台指挥潮汛号靠泊"));
        return;
    }

    if (MorseLamp.InputCode.Len() >= 3)
    {
        MorseLamp.bWarn = true;
        MorseLamp.StatusText = TEXT("潮汛号未识别该灯码！请核对西侧壁板国际摩斯码表中「R（收到/应答）」的长短组合后重打。");
        MorseLamp.InputCode.Empty();
    }
    else
    {
        MorseLamp.bWarn = false;
        MorseLamp.StatusText = FAftertoneLoc::Fmt(TEXT("已发 %d / 3 拍（%s）。继续打出完整国际摩斯应答码。"),
            MorseLamp.InputCode.Len(), *ALOC(bLong ? TEXT("长闪 —") : TEXT("短闪 ·")));
    }
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::MorseLampClear()
{
    if (!MorseLamp.bOpen) return;
    MorseLamp.InputCode.Empty();
    MorseLamp.bWarn = false;
    MorseLamp.StatusText = TEXT("已清空灯码，请重新向窗外打灯。");
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::MorseLampHint()
{
    if (!MorseLamp.bOpen) return;
    SetFlag(TEXT("used_console_hint"));
    MorseLamp.bWarn = false;
    MorseLamp.StatusText = TEXT("摩斯码参考：西侧壁板「R（收到 / 应答）」为「短 ·  长 —  短 ·」（轻点、长按 ≥0.35s、轻点）。");
    OnStateChanged.Broadcast();
}
// ============================================================================
FAftertoneEndingReport UAftertoneStorySubsystem::ComputeEndingReport() const
{
    FAftertoneEndingReport R;
    R.bActive = true;
    R.bPlayingFilm = true;
    R.ArrivalTime = TEXT("着陆当日清晨 · 东海回收港");

    const bool bMedical = (Route == TEXT("medical"));
    if (bMedical)
    {
        if (HasFlag(TEXT("nursery")))
        {
            R.EndingId = TEXT("nursery");
            R.Title = TEXT("六把小椅子");
            R.EpilogueText = TEXT("六把折椅一字排开。最后一个孩子把空餐盒摆在扶手上，说梁老师教过她，在门口留一盏灯。你把艇尾灯一直开到进港。");
            R.PeopleSummary = TEXT("岑遥与六名儿童登艇。泵井失压，梁秋未能离开。");
            R.bHasCen = true; R.bHasLiang = false; R.ChildrenCount = 6; R.EngineersCount = 0;
            R.ArrivalInfo = TEXT("岑遥领着六个孩子报到。广播分了七份热饭，小穗走到桌尾，又要了一只空餐盒。");
            R.ArrivalAction = TEXT("她把梁秋的名字一笔一画写在餐盒盖上。“她来了要找我们。”值班员给她留了门边的椅子。");
            R.MissingSummary = TEXT("保育员梁秋未能随艇离站。检修井外轴上层独立气密隔舱内的两名轮机员亦暂未返地。");
            R.MovieFileName = TEXT("nursery.mp4");
        }
        else if (BoardedMode == TEXT("six"))
        {
            R.EndingId = TEXT("allhands");
            R.Title = TEXT("八个签名");
            R.EpilogueText = TEXT("梁秋最后一个跨过气密线。她刚要写“八人到齐”，最矮的孩子把笔拿走，在名单上写了自己的名字。八个人写了八种歪斜的字。");
            R.PeopleSummary = TEXT("岑遥、梁秋和六名儿童全部登艇。");
            R.bHasCen = true; R.bHasLiang = true; R.ChildrenCount = 6; R.EngineersCount = 0;
            R.ArrivalInfo = TEXT("梁秋带六个孩子越过检伤线，岑遥最后签了工程岗的交接簿。回收站点齐八个人。");
            R.ArrivalAction = TEXT("小穗把压皱的乘员单铺在长凳上。最小的孩子指着自己的签名问：“这个也带回来了？”");
            R.MissingSummary = TEXT("苗圃六人和梁秋均已点到。检修井外轴上层隔舱的两名轮机员因内侧舱门卡死，待地面复搜艇外舱接应。");
            R.MovieFileName = TEXT("allhands.mp4");
        }
        else
        {
            R.EndingId = TEXT("lifeline");
            R.Title = TEXT("手掌的温度");
            R.EpilogueText = TEXT("离站时，梁秋和三个孩子挤在同一条毯子里。她把四只手逐一印在舷窗上，又在边上呵出三团白雾。直到对接完毕，都没人擦。");
            R.PeopleSummary = TEXT("岑遥、梁秋、三名儿童登艇。其余三名儿童留在隔舱等待下一轮搜救。");
            R.bHasCen = true; R.bHasLiang = true; R.ChildrenCount = 3; R.EngineersCount = 0;
            R.ArrivalInfo = TEXT("岑遥先下艇，回身接过三个孩子。梁秋把同一条毯子一直裹到回收港的检伤线。");
            R.ArrivalAction = TEXT("梁秋把手贴在着陆舱舷窗外。隔着玻璃，正好对上她在轨道上留下的那个手印。");
            R.MissingSummary = TEXT("苗圃内圈的三名儿童仍在等待。检修井外轴上层的两名轮机员尚无返地记录。");
            R.MovieFileName = TEXT("lifeline.mp4");
        }
        R.EvidenceSummary = HasFlag(TEXT("record"))
            ? TEXT("岑遥的署名证词随艇留存，原始事故母盘仍在站内。")
            : TEXT("你依约熄灭了录音红灯。孩子的身份没有进入公开频道，事故母盘仍在站内。");
    }
    else
    {
        // Relay Branch 4 Endings: public, redacted, ferrynursery, ferrywell
        if (SentMode == TEXT("redact"))
        {
            R.EndingId = TEXT("redacted");
            R.Title = TEXT("不公开的姓名");
            R.EpilogueText = TEXT("事故时间线传遍港口，六个名字被安静地抹去了。三周后，一幅蜡笔鲸鱼寄进电台。信封上只有六种颜色的指印。");
            R.PeopleSummary = TEXT("六名儿童的坐标交给封闭救援频道。三周后收到苗圃寄来的平安信。");
            R.bHasCen = false; R.bHasLiang = false; R.ChildrenCount = 0; R.EngineersCount = 0;
            R.ArrivalInfo = TEXT("阿澄独自交件。三周后，电台收到画着白鲸的平安信，信上有六种颜色的指印，没有寄件地址。");
            R.ArrivalAction = TEXT("阿澄把坐标封进信封，亲手交给救援席。大厅的公用收音机播完了整段事故记录，里面没有一个孩子的名字。");
            R.MissingSummary = TEXT("着陆当日，六名儿童、梁秋、冷眠中的岑遥与井上层两名轮机员均无抵港签收。来信没有交代大人们的去向。");
            R.EvidenceSummary = TEXT("独立铜盘验签与报时轨已公开传遍十二港，六名未成年儿童的声纹与姓名受到完整保护。");
            R.MovieFileName = TEXT("redacted.mp4");
        }
        else if (SentMode == TEXT("nurseryAim"))
        {
            R.EndingId = TEXT("ferrynursery");
            R.Title = TEXT("坐标里的春天");
            R.ArrivalTime = TEXT("着陆当日上午 · 东海回收港");
            R.EpilogueText = TEXT("货驳“潮汛”在苗圃舷窗外亮起绿灯。一个接一个，小小的影子穿过软梯。调查庭从未收到母带，你的耳机里留下六次清清楚楚的报数。");
            R.PeopleSummary = TEXT("潮汛号接走六名儿童。医疗与检修甲板等待后续搜救。");
            R.bHasCen = false; R.bHasLiang = false; R.ChildrenCount = 6; R.EngineersCount = 0;
            R.ArrivalInfo = TEXT("潮汛号在轨道接驳点把六名儿童交给返地班艇。阿澄等到舱门打开，听小穗从头又报了一次数。");
            R.ArrivalAction = TEXT("小穗把货驳上的报数带递给值班员。第六声后面还录着陆禾的一声笑。她伸手挡了一下：“这段别擦。”");
            R.MissingSummary = TEXT("保育员梁秋与井上层两名轮机员仍待搜救，岑遥留在低温诊疗室维持休眠。");
            R.EvidenceSummary = TEXT("外环天线功率用于引航潮汛号，原始事故母盘仍封存在站内。");
            R.MovieFileName = TEXT("ferrynursery.mp4");
        }
        else if (SentMode == TEXT("wellAim"))
        {
            R.EndingId = TEXT("ferrywell");
            R.Title = TEXT("黑水上方的灯");
            R.ArrivalTime = TEXT("着陆当日上午 · 东海回收港");
            R.EpilogueText = TEXT("潮汛号把缆绳送进检修井。第一个上船的人弯腰拧干工装，第二个问孩子们在哪儿。第三个人接过话筒，把苗圃坐标慢慢念了两遍。");
            R.PeopleSummary = TEXT("梁秋与两名受困轮机员登上潮汛号。苗圃坐标已交给下一班船。");
            R.bHasCen = false; R.bHasLiang = true; R.ChildrenCount = 0; R.EngineersCount = 2;
            R.ArrivalInfo = TEXT("潮汛号把梁秋和两名轮机员交给返地班艇。三人走进回收港，鞋底还沾着检修井的密封胶。");
            R.ArrivalAction = TEXT("老严把吊索摊开，要把绳结一个个解掉。梁秋按住最后一个：“留着。等孩子们回来，我还要考他们。”");
            R.MissingSummary = TEXT("苗圃六名儿童的位置已交下一班搜救船，尚未接回。岑遥仍在低温诊疗室冷眠。");
            R.EvidenceSummary = TEXT("外环天线功率用于引航潮汛号，原始事故母盘仍封存在站内。");
            R.MovieFileName = TEXT("ferrywell.mp4");
        }
        else
        {
            R.EndingId = TEXT("public");
            R.Title = TEXT("一段不可撤回的录音");
            R.EpilogueText = TEXT("署名母盘送达了十二座近岸回收港与测控站。第二天清晨，回收码头一大半扩音器在放同一段静默。你曾念过的“全员撤离”，终于被人完整听见。");
            R.PeopleSummary = TEXT("港务署确认六名儿童与梁秋的存在，派出第二艘搜救艇。人员仍待接回。");
            R.bHasCen = false; R.bHasLiang = false; R.ChildrenCount = 0; R.EngineersCount = 0;
            R.ArrivalInfo = TEXT("阿澄独自进港交出校验副本。地面确认了六名儿童与梁秋的位置，第二艘搜救艇已经出发。");
            R.ArrivalAction = TEXT("回收港电台响起旧日那句“全员撤离”。阿澄把录音机倒回十七分钟后，按住播放键，让值班员听完孩子的那句话。");
            R.MissingSummary = TEXT("六名儿童和梁秋仍待接回。岑遥仍在低温舱，检修井外轴上层两名轮机员的返地交接时间待补。");
            R.EvidenceSummary = TEXT("完整事故母盘与 00:17 独立机械签章已公开传遍十二港，六名儿童的声纹也进入了公开记录。");
            R.MovieFileName = TEXT("public.mp4");
        }
    }

    R.RecoveredCount = (R.bHasCen ? 1 : 0) + (R.bHasLiang ? 1 : 0) + R.ChildrenCount + R.EngineersCount;

    // Channel aftermath (Lu He / Port Authority)
    if (Channel == TEXT("official"))
    {
        R.ChannelAftermath = HasFlag(TEXT("countersigned"))
            ? TEXT("【港务复搜令已发出】两份签名都到了。港务台把 00:17 蓝纸底联与更正单附进复搜船航令。陆禾停飞候询，阿澄以原报务员身份一起作证。")
            : TEXT("【更正单待补签】陆禾实名撤回了报零，但更正单缺少阿澄在艇坞的联签，这份单独的复搜申请仍停在值班台。");
    }
    else if (Channel == TEXT("quiet"))
    {
        R.ChannelAftermath = HasFlag(TEXT("lampReply"))
            ? ((SentMode == TEXT("wellAim"))
                ? TEXT("【潮汛号蓝气瓶送达苗圃】检修井三人已被货驳接走，两只备用应急呼吸气瓶另送到了仍在等船的第七苗圃。")
                : TEXT("【潮汛号蓝气瓶已送达】检修井上层的两名轮机员收到了潮汛号送去的应急呼吸气瓶，能稳稳撑到下一班搜救船。"))
            : TEXT("【未打出收货灯号】陆禾等到航灯熄灭，甲板上那两只应急备用气瓶一直封着，最后被带回了货驳。");
    }
    else
    {
        R.ChannelAftermath = TEXT("港务台将阿澄的航行手记收入值班簿。望潮号外那艘慢吞吞的货驳，再也没有在公开频段发过声。");
    }
    R.CanonicalTitle = R.Title;
    R.CanonicalPeopleSummary = R.PeopleSummary;
    R.ArrivalTime = ALOC(R.ArrivalTime);
    R.Title = ALOC(R.Title);
    R.EpilogueText = ALOC(R.EpilogueText);
    R.PeopleSummary = ALOC(R.PeopleSummary);
    R.ArrivalInfo = ALOC(R.ArrivalInfo);
    R.ArrivalAction = ALOC(R.ArrivalAction);
    R.MissingSummary = ALOC(R.MissingSummary);
    R.EvidenceSummary = ALOC(R.EvidenceSummary);
    R.ChannelAftermath = ALOC(R.ChannelAftermath);
    R.bFullEvidenceVerified = HasFullEvidenceConfrontationUnlocked();
    if (R.bFullEvidenceVerified)
    {
        R.EvidenceSummary += ALOC(TEXT(" ★ 全证核验：已同步截获 106.6 MHz 残缺求救波并完成全部 4/4 项 00:17 矛盾交叉核验，港务调查庭将全套铁证列为最高优先级。"));
    }
    return R;
}

FString UAftertoneStorySubsystem::GetEndingsFilePath() const
{
    return FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("SaveGames"), TEXT("aftertone_endings.json"));
}

void UAftertoneStorySubsystem::LoadUnlockedEndings()
{
    UnlockedEndings.Empty();
    FString JsonStr;
    if (!FFileHelper::LoadFileToString(JsonStr, *GetEndingsFilePath())) return;
    TSharedPtr<FJsonObject> Root;
    TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonStr);
    if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid()) return;
    const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
    if (Root->TryGetArrayField(TEXT("endings"), Arr))
    {
        for (const TSharedPtr<FJsonValue>& V : *Arr)
        {
            UnlockedEndings.Add(FName(*V->AsString()));
        }
    }
}

bool UAftertoneStorySubsystem::SaveUnlockedEndings() const
{
    TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
    TArray<TSharedPtr<FJsonValue>> Arr;
    for (const FName& Id : UnlockedEndings)
    {
        Arr.Add(MakeShared<FJsonValueString>(Id.ToString()));
    }
    Root->SetArrayField(TEXT("endings"), Arr);
    FString OutStr;
    TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutStr);
    if (!FJsonSerializer::Serialize(Root, Writer))
    {
        UE_LOG(LogTemp, Warning, TEXT("[Aftertone] Failed to serialize aftertone_endings.json"));
        return false;
    }

    const FString Path = GetEndingsFilePath();
    const FString TmpPath = FString::Printf(TEXT("%s.%u.tmp"), *Path, FPlatformProcess::GetCurrentProcessId());
    IFileManager::Get().MakeDirectory(*FPaths::GetPath(Path), true);
    if (!FFileHelper::SaveStringToFile(OutStr, *TmpPath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
    {
        UE_LOG(LogTemp, Warning, TEXT("[Aftertone] Failed to write temp endings file: %s"), *TmpPath);
        return false;
    }
    if (!IFileManager::Get().Move(*Path, *TmpPath, /*bReplace=*/true, /*bEvenIfReadOnly=*/true, /*bAttributes=*/false, /*bDoNotRetryOrError=*/false))
    {
        IFileManager::Get().Delete(*TmpPath, false, true, true);
        UE_LOG(LogTemp, Warning, TEXT("[Aftertone] Failed to atomically replace endings file: %s"), *Path);
        return false;
    }
    return true;
}

FString UAftertoneStorySubsystem::GetAcousticsFilePath() const
{
    return FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("SaveGames"), TEXT("aftertone_acoustics.json"));
}

const TArray<FAftertoneAcousticSignatureDef>& UAftertoneStorySubsystem::GetAcousticArchiveCatalog()
{
    static const TArray<FAftertoneAcousticSignatureDef> Catalog = []()
    {
        TArray<FAftertoneAcousticSignatureDef> Out;
        auto Add = [&](const TCHAR* Id, const TCHAR* RoomId, const TCHAR* Title, const TCHAR* SectorHint, const TCHAR* Desc, const TCHAR* Quote, const TCHAR* Sfx)
        {
            FAftertoneAcousticSignatureDef D;
            D.Id = FName(Id);
            D.RoomId = FName(RoomId);
            D.Title = Title;
            D.SectorHint = SectorHint;
            D.Description = Desc;
            D.EchoQuote = Quote;
            D.EchoSfxPath = Sfx;
            Out.Add(MoveTemp(D));
        };
        Add(TEXT("dock_knock"), TEXT("dock"),
            TEXT("气闸舱壁 · 三短一长敲击回响"),
            TEXT("回收气闸 AX-01 · 东侧主舱壁"),
            TEXT("靠泊后穿过钢壁传来的稳定节律敲击（三短一长），打破了循环三年的报零广播，证明望潮号内仍有活人。"),
            TEXT("“三短一长……记住，只给敲这个的人开门。”—— 钢壁里回荡着很小的指节敲击声。"),
            TEXT("/Game/Audio/SFX/sfx_hull_knock_sssl"));
        Add(TEXT("commons_heart"), TEXT("commons"),
            TEXT("A 路绿线 · 诊疗室 44 BPM 低温心跳"),
            TEXT("潮汐大厅 RING-00 · 东南诊疗室气密门"),
            TEXT("透过隔墙传来的微弱生物脉动。即使主母线断电，低温诊疗室的太阳翼维持回路仍在艰难保住舱内生命体征。"),
            TEXT("“循环泵别停……把夜灯也留给他们，怕黑。”—— 极慢的心跳隔着钢门轻轻撞击耳膜。"),
            TEXT("/Game/Audio/SFX/sfx_contact_heartbeat"));
        Add(TEXT("commons_cable"), TEXT("commons"),
            TEXT("B 路琥珀线 · 升降井配重与碳化爬电嗡鸣"),
            TEXT("潮汐大厅 RING-00 · 东北货运升降井门"),
            TEXT("货运井裸钢缆与 48V 母线故障产生的低频共振，指向望潮号上层通往声纹档案库与外环天线的唯一链路。"),
            TEXT("“C 支路灯带磨破皮了，先断那一路，别把货台烧死。”—— 48V 电流在隔墙里低沉嘶鸣。"),
            TEXT("/Game/Audio/M4/SFX/sfx_ohm_probe"));
        Add(TEXT("quarters_bed"), TEXT("quarters"),
            TEXT("轮班宿舍床头 · 演习带笑场残响"),
            TEXT("轮班宿舍 Q-04 · 旧磁带与床位合同"),
            TEXT("三年前演习录音残留在床头共振里的片段：一个小女孩数到五自己先笑出声，年轻的岑遥坚持要把这段不完美留下来。"),
            TEXT("“一、二、三、四、五——哈哈！”“这遍不算。”“留着吧，不完美的东西才好认。”"),
            TEXT("/Game/Audio/M4/SFX/sfx_tape_reel"));
        Add(TEXT("clinic_heart"), TEXT("clinic"),
            TEXT("C-07 冷眠舱 · 复温循环泵与脉搏"),
            TEXT("低温诊疗室 C-07 · 中央冷眠舱"),
            TEXT("岑遥的复温脉搏与循环泵叠合出的平稳谐波。她把最后一点维持功率留到最后一刻，只为守住那份被改写的名单。"),
            TEXT("“货单上写六箱温控货，批注栏添一盏夜灯……阿澄，末班到港叫我接你。”"),
            TEXT("/Game/Audio/Voices/confide"));
        Add(TEXT("pumps_wrench"), TEXT("pumps"),
            TEXT("潮汐泵房左管 · 井底咳嗽与扳手轻敲"),
            TEXT("潮汐泵房 HYD-04 · 南侧左回压拾音管"),
            TEXT("检修井深处保育员梁秋压低的咳嗽与扳手敲击回声。即使被困在冰冷冷凝积水井底，她仍在用敲击替楼上的孩子指路。"),
            TEXT("“咳……下边太凉，左手使不上劲。先看右管，孩子们还在上面敲门呢。”"),
            TEXT("/Game/Audio/M3/SFX/sfx_pipe_cough_wrench"));
        Add(TEXT("garden_knock"), TEXT("garden"),
            TEXT("第七苗圃隔门 · 六双小手的雨点轻敲"),
            TEXT("潮汐泵房右回压管 / 第七苗圃 NUR-07 隔门"),
            TEXT("隔着防爆气密门传来的细碎雨点敲击与“三短一长”暗号。六个孩子彼此靠拢，记住了梁秋教给他们的每一拍节奏。"),
            TEXT("“小南别抢拍，阿照把鞋踩稳——三短一长，别给陌生人开门。”"),
            TEXT("/Game/Audio/M3/SFX/sfx_pipe_child_taps"));
        Add(TEXT("garden_wall"), TEXT("garden"),
            TEXT("第七苗圃身高墙 · 蜡笔白鲸与三年刻度"),
            TEXT("第七苗圃 NUR-07 · 北墙黑板与身高刻度"),
            TEXT("三年里每长高一厘米就在墙边添上的蜡笔细响，和孩子们把折叠转运气囊画成会呼吸的白鲸时的低语。"),
            TEXT("“梁老师说，等画到鲸鱼尾巴那么高，大船就会顺着白线把我们接回家。”"),
            TEXT("/Game/Audio/M3/SFX/sfx_nursery_unlatch"));
        Add(TEXT("lift_platform"), TEXT("lift"),
            TEXT("货运升降井货台 · 00:17 铜盘咬合残响"),
            TEXT("货运升降井 PWR-06 · 深井封存货台"),
            TEXT("升降机停在站时 00:17 时黄铜签章盘压出最后一道齿痕的金属咬合声——它没接站网，成了谁也改不了的第二只钟。"),
            TEXT("“咔嗒——零点十七分。六副儿童呼吸面罩，梁秋左手签收，送往第七苗圃。”"),
            TEXT("/Game/Audio/M4/SFX/sfx_copper_rub"));
        Add(TEXT("archive_tape"), TEXT("archive"),
            TEXT("声纹档案库 · 事故母盘磁头底噪"),
            TEXT("声纹档案库 ARC-03 · 事故母盘复录机"),
            TEXT("只读事故母盘卷轴低转时泛出的 1kHz 基准底噪，里头藏着 00:17 铜盘签章与报零广播后的真实呼救记录。"),
            TEXT("“望潮号，全员撤离。”——十七分钟后，磁带深处很轻地问了一句：“那我们是什么？”"),
            TEXT("/Game/Audio/Voices/buoy"));
        Add(TEXT("antenna_k07"), TEXT("antenna"),
            TEXT("外环阵列 · K07 远距载波锁相脉冲"),
            TEXT("外环天线 RF-17 · 270° 落地玻璃外环阵列"),
            TEXT("穿透太阳翼桁架多径回波的稳定定向载波，把望潮号被遗忘三年的微弱回响重新接回东海十二座近岸回收港。"),
            TEXT("“东海十二港下行链路锁相——这里不是空站，望潮号上还有人活着。”"),
            TEXT("/Game/Audio/M4/SFX/sfx_rf_lock"));
        Add(TEXT("cradle_porthole"), TEXT("cradle"),
            TEXT("逃生艇坞南舷窗 · 潮汛号低频守听共振"),
            TEXT("逃生艇坞 BAY-09 · 南舷窗外轴船体"),
            TEXT("隔着真空微微耦合进艇坞骨架的货驳推进器低频共振。三年来潮汛号一直在外轨盘旋，等一盏认船的灯。"),
            TEXT("“我女儿管进站握手音叫认船的歌……阿澄，这次只要有人接住，我就不走。”"),
            TEXT("/Game/Audio/M4/SFX/sfx_beacon_horn"));
        return Out;
    }();
    return Catalog;
}

bool UAftertoneStorySubsystem::HasAcousticInCurrentVoyage(FName SignatureId) const
{
    if (SignatureId.IsNone()) return false;
    return Flags.Contains(FName(*(TEXT("echo_") + SignatureId.ToString())));
}

int32 UAftertoneStorySubsystem::GetVoyageAcousticCount() const
{
    int32 Count = 0;
    for (const FAftertoneAcousticSignatureDef& Def : GetAcousticArchiveCatalog())
    {
        if (HasAcousticInCurrentVoyage(Def.Id))
        {
            ++Count;
        }
    }
    return Count;
}

void UAftertoneStorySubsystem::LoadUnlockedAcoustics()
{
    UnlockedAcoustics.Empty();
    FString JsonStr;
    if (!FFileHelper::LoadFileToString(JsonStr, *GetAcousticsFilePath())) return;
    TSharedPtr<FJsonObject> Root;
    TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonStr);
    if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid()) return;
    const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
    if (Root->TryGetArrayField(TEXT("acoustics"), Arr))
    {
        for (const TSharedPtr<FJsonValue>& V : *Arr)
        {
            if (V.IsValid() && V->Type == EJson::String)
            {
                const FName SigId(*V->AsString());
                if (!SigId.IsNone())
                {
                    UnlockedAcoustics.Add(SigId);
                }
            }
        }
    }
}

bool UAftertoneStorySubsystem::SaveUnlockedAcoustics() const
{
    TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
    TArray<TSharedPtr<FJsonValue>> Arr;
    for (const FName& Id : UnlockedAcoustics)
    {
        Arr.Add(MakeShared<FJsonValueString>(Id.ToString()));
    }
    Root->SetArrayField(TEXT("acoustics"), Arr);
    FString OutStr;
    TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutStr);
    if (!FJsonSerializer::Serialize(Root, Writer))
    {
        UE_LOG(LogTemp, Warning, TEXT("[Aftertone] Failed to serialize aftertone_acoustics.json"));
        return false;
    }

    const FString Path = GetAcousticsFilePath();
    const FString TmpPath = FString::Printf(TEXT("%s.%u.tmp"), *Path, FPlatformProcess::GetCurrentProcessId());
    IFileManager::Get().MakeDirectory(*FPaths::GetPath(Path), true);
    if (!FFileHelper::SaveStringToFile(OutStr, *TmpPath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
    {
        UE_LOG(LogTemp, Warning, TEXT("[Aftertone] Failed to write temp acoustics file: %s"), *TmpPath);
        return false;
    }
    if (!IFileManager::Get().Move(*Path, *TmpPath, /*bReplace=*/true, /*bEvenIfReadOnly=*/true, /*bAttributes=*/false, /*bDoNotRetryOrError=*/false))
    {
        IFileManager::Get().Delete(*TmpPath, false, true, true);
        UE_LOG(LogTemp, Warning, TEXT("[Aftertone] Failed to atomically replace acoustics file: %s"), *Path);
        return false;
    }
    return true;
}

bool UAftertoneStorySubsystem::DiscoverAcousticSignature(FName SignatureId)
{
    if (SignatureId.IsNone() || IsWalkthroughActive()) return false;

    const FAftertoneAcousticSignatureDef* FoundDef = nullptr;
    for (const FAftertoneAcousticSignatureDef& Def : GetAcousticArchiveCatalog())
    {
        if (Def.Id == SignatureId)
        {
            FoundDef = &Def;
            break;
        }
    }
    if (!FoundDef) return false;

    const FName VoyageFlag(*(TEXT("echo_") + SignatureId.ToString()));
    const bool bNewInVoyage = !Flags.Contains(VoyageFlag);
    const bool bNewInArchive = !UnlockedAcoustics.Contains(SignatureId);
    if (!bNewInVoyage && !bNewInArchive) return false;

    if (bNewInVoyage)
    {
        Flags.Add(VoyageFlag);
        RecordJournal(VoyageFlag, TEXT("声纹收录 · ") + FoundDef->Title, FoundDef->Description);
    }
    UnlockPlatformAchievement(TEXT("ACH_FIRST_SONAR_ECHO"));

    bool bArchiveSaved = true;
    if (bNewInArchive)
    {
        const bool bIsQARun = FString(FCommandLine::Get()).Contains(TEXT("-QAScenario="), ESearchCase::IgnoreCase);
        UnlockedAcoustics.Add(SignatureId);
        if (!bIsQARun && !SaveUnlockedAcoustics())
        {
            UnlockedAcoustics.Remove(SignatureId);
            bArchiveSaved = false;
        }
    }

    if (!bArchiveSaved)
    {
        NotifyToast(TEXT("声纹永久归档写入失败，可稍后重新对准锁定"));
        OnStateChanged.Broadcast();
        return false;
    }

    NotifyToast(FAftertoneLoc::Fmt(TEXT("空间声纹残响已收录 [%d/12]：%s"), UnlockedAcoustics.Num(), *ALOC(FoundDef->Title)));
    // Broadcast canonical Chinese so live hot-switching immediately re-translates any active echo banner
    OnAcousticEcho.Broadcast(FoundDef->Title, FoundDef->EchoQuote, FoundDef->EchoSfxPath);
    OnStateChanged.Broadcast();
    return true;
}

void UAftertoneStorySubsystem::ReplayAcousticEcho(FName SignatureId)
{
    if (SignatureId.IsNone()) return;
    for (const FAftertoneAcousticSignatureDef& Def : GetAcousticArchiveCatalog())
    {
        if (Def.Id == SignatureId)
        {
            OnAcousticEcho.Broadcast(Def.Title, Def.EchoQuote, Def.EchoSfxPath);
            return;
        }
    }
}

void UAftertoneStorySubsystem::FinishEndingFilm()
{
    if (Ending.bActive && Ending.bPlayingFilm)
    {
        Ending.bPlayingFilm = false;
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::StartNewVoyageFromEnding()
{
    ResetNewVoyage();
    bTitleScreenDismissed = true;
    OnRequestTravel.Broadcast(TEXT("/Game/Maps/L_Act1_Wangchao"));
}

void UAftertoneStorySubsystem::RequestReturnToTitleScreen()
{
    bTitleScreenDismissed = false;
    Ending = FAftertoneEndingReport();
    ActiveDialogue = FAftertoneDialogueCard();
    CloseAllConsoles();
    PendingSpawnTag = NAME_None;
    PendingRestoreRoom = NAME_None;
    PendingBranchJumpId = NAME_None;
    OnRequestTravel.Broadcast(TEXT("/Game/Maps/L_Act1_Wangchao"));
}

bool UAftertoneStorySubsystem::HasFullEvidenceConfrontationUnlocked() const
{
    return HasFlag(TEXT("toy_radio_1066")) && GetSolvedDeduceCount() >= 4;
}

FName UAftertoneStorySubsystem::ConsumePendingBranchJump()
{
    const FName Out = PendingBranchJumpId;
    PendingBranchJumpId = NAME_None;
    return Out;
}

void UAftertoneStorySubsystem::UnlockEndingInMemoryForQA(FName EndingId)
{
    if (!EndingId.IsNone())
    {
        UnlockedEndings.Add(EndingId);
        OnStateChanged.Broadcast();
    }
}

bool UAftertoneStorySubsystem::JumpToTimelineBranch(FName BranchId)
{
    if (UnlockedEndings.Num() < 1)
    {
        return false;
    }
    if (BranchId != TEXT("branch_act1_cell")
        && BranchId != TEXT("branch_m3_hyd")
        && BranchId != TEXT("branch_m4_mag09"))
    {
        return false;
    }

    ResetNewVoyage();
    bTitleScreenDismissed = true;
    bOpeningPlayed = true;
    PendingBranchJumpId = BranchId;

    if (BranchId == TEXT("branch_act1_cell"))
    {
        // Divergence 1: Act 1 Commons right before single Maintenance Cell A/B fork!
        // Keep Channel = NAME_None (and no shortwave flag) so BOTH Public (official) & Private (quiet / Chao Xun) paths remain 100% reachable!
        Route = NAME_None;
        Channel = NAME_None;
        Flags.Append({ TEXT("cell"), TEXT("duplex"), TEXT("buoy"), TEXT("tape"), TEXT("voiceprint_matched"), TEXT("roster") });
        Duplex.bSolved = true;
        Voiceprint.bSolved = true;
        Voiceprint.OffsetMs = 0.0f;
        Voiceprint.MatchCoherence = 1.0f;
        VisitedRooms.Append({ TEXT("dock"), TEXT("commons"), TEXT("quarters") });
        CurrentRoom = TEXT("commons");
        PendingStartupToast = TEXT("航程回溯：潮汐大厅 · 单电芯抉择前（可先在南侧全景窗自由选公开线/私线，再于主配电台抉择 A/B 路）");
        RecordJournal(TEXT("cell"), TEXT("唯一一块维护电芯"), TEXT("已完成 COM/02 回线核验与宿舍声纹叠合，站在潮汐大厅可自由决定短波公开/私线去向及 A/B 供电分歧。"));
        OnRequestTravel.Broadcast(TEXT("/Game/Maps/L_Act1_Wangchao"));
        return true;
    }
    if (BranchId == TEXT("branch_m3_hyd"))
    {
        // Divergence 2: M3 Tidal Pumps right before HYD/04 Boyle Equalization & Diverter A1/A2 fork (Endings 1/2/3)!
        Route = TEXT("medical");
        Channel = TEXT("official");
        bChartCarbonLifted = true; // Keep 3D chart carbon state strictly consistent with chart + correctionCopy!
        Flags.Append({ TEXT("cell"), TEXT("duplex"), TEXT("buoy"), TEXT("tape"), TEXT("voiceprint_matched"), TEXT("roster"), TEXT("shortwave"), TEXT("awakened"), TEXT("cen"), TEXT("promise"), TEXT("line"), TEXT("chart"), TEXT("correctionCopy"), TEXT("valves_sealed") });
        Duplex.bSolved = true;
        Voiceprint.bSolved = true;
        Voiceprint.OffsetMs = 0.0f;
        Voiceprint.MatchCoherence = 1.0f;
        PumpLeaksFixedMask = 0x5;
        bRecLampOn = false;
        VisitedRooms.Append({ TEXT("dock"), TEXT("commons"), TEXT("quarters"), TEXT("clinic"), TEXT("pumps") });
        CurrentRoom = TEXT("pumps");
        PendingStartupToast = TEXT("航程回溯：潮汐泵房 · HYD/04 均压与分流阀抉择前（支持 A1/A2 结局 1–3；如需私线气瓶请从第一幕分歧点切入）");
        RecordJournal(TEXT("power"), TEXT("电芯交给活人"), TEXT("已唤醒低温诊疗室岑遥、揭开病历夹 00:17 底联并封死泵房两处漏汽手轮阀，面对 HYD/04 均压台与分流阀抉择。"));
        OnRequestTravel.Broadcast(TEXT("/Game/Maps/L_Medical_Lower"));
        return true;
    }
    // Divergence 3: M4 Voice Archive right before MAG/09 Master Tape & Channel B1/B2 fork (Endings 4/5/6/7)!
    Route = TEXT("relay");
    Channel = TEXT("official");
    Flags.Append({ TEXT("cell"), TEXT("duplex"), TEXT("buoy"), TEXT("tape"), TEXT("voiceprint_matched"), TEXT("roster"), TEXT("shortwave"), TEXT("circuit"), TEXT("seal") });
    Duplex.bSolved = true;
    Voiceprint.bSolved = true;
    Voiceprint.OffsetMs = 0.0f;
    Voiceprint.MatchCoherence = 1.0f;
    Circuit.bSolved = true;
    Circuit.bFaultCut = true;
    Circuit.bBreakerArmed = true;
    Circuit.BusAssign = { 1, 1, 0, 0 };
    VisitedRooms.Append({ TEXT("dock"), TEXT("commons"), TEXT("quarters"), TEXT("lift"), TEXT("archive") });
    CurrentRoom = TEXT("archive");
    PendingStartupToast = TEXT("航程回溯：声纹档案库 · MAG/09 母盘与出站信道抉择前（支持 B1/B2 结局 4–7；升降井已复电、铜盘已拓印）");
    RecordJournal(TEXT("circuit"), TEXT("重接货运母线"), TEXT("已完成 PWR/06 48V 减载合闸并拓印 00:17 铅铜盘，站在声纹档案库终端前决定最后一次长发射去向。"));
    OnRequestTravel.Broadcast(TEXT("/Game/Maps/L_Relay_Upper"));
    return true;
}

bool UAftertoneStorySubsystem::HasSaveFileOnDisk() const
{
    return FPaths::FileExists(GetSaveFilePath());
}

FString UAftertoneStorySubsystem::GetSaveSummaryText() const
{
    const FString Path = GetSaveFilePath();
    FString JsonStr;
    if (!FFileHelper::LoadFileToString(JsonStr, *Path))
    {
        return ALOC(TEXT("尚无快速存档（探索中按 F5 保存）"));
    }
    TSharedPtr<FJsonObject> Root;
    TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonStr);
    if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
    {
        return ALOC(TEXT("检测到航行存档"));
    }
    FString SavedRoom, SavedRoute;
    Root->TryGetStringField(TEXT("room"), SavedRoom);
    Root->TryGetStringField(TEXT("route"), SavedRoute);
    const FString RoomLabel = GetRoomDisplayNameForId(FName(*SavedRoom));
    const TCHAR* RouteLabel = (SavedRoute == TEXT("medical")) ? TEXT("A 路 · 医疗支线")
        : ((SavedRoute == TEXT("relay")) ? TEXT("B 路 · 中继站支线") : TEXT("望潮号初段"));
    return FAftertoneLoc::Fmt(TEXT("上次记录：%s（%s）"), *RoomLabel, *ALOC(RouteLabel));
}

// ============================================================================
// ACT 1 + CLINIC INTERACTABLES
// ============================================================================
void UAftertoneStorySubsystem::TriggerInteract(FName InteractId)
{
    // --- DOCK (Airlock) ---
    if (InteractId == TEXT("cell"))
    {
        if (HasFlag(TEXT("cell")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("回收艇 · 空插槽");
            Card.Title = TEXT("父亲留下的字");
            Card.Body = TEXT("插槽边贴着父亲当年修船时留下的一句话：“拿走最后一块电池的人，记得回来接人。”");
            ShowCard(Card);
            return;
        }
        SetFlag(TEXT("cell"));
        RecordJournal(
            TEXT("cell"),
            TEXT("一块检修电芯"),
            TEXT("电芯已经拔出，足以启动一条甲板回路。站内配电台位于潮汐大厅，气闸内门已解锁滑开。"));

        if (!bPassTapePressed)
        {
            NotifyToast(TEXT("拔出电芯时旧工牌挂绳被快拆扣绊住——翻面压平卷起的胶带"));
            OnRequestInspect.Broadcast(EAftertoneInspectProp::OldPass);
        }
        else
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("随身物品");
            Card.Title = TEXT("检修电芯已取出");
            Card.Body = TEXT("电芯从对接座滑出，艇上表盘暗下去，气闸内门绿灯亮起并向侧方滑开。信标靠着自己的独立电池又播了一遍“全员撤离”。");
            ShowCard(Card);
        }
        return;
    }

    if (InteractId == TEXT("buoy"))
    {
        OpenDuplexConsole();
        return;
    }

    if (InteractId == TEXT("locker"))
    {
        RecordJournal(
            TEXT("reboost"),
            TEXT("同一张检修标签"),
            TEXT("隔离区外缘的无人姿控系统上周刚按自动星历完成了最近一次定期近地抬轨（420 km），站内旋转离心环因此三年未曾衰减坠毁、仍在维持模拟重力。紧挨着的最后一栏是七天前签发的港务封存回收工单，取件人签着阿澄的名字。"));
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("旧物柜 · 检修标签");
        Card.Title = TEXT("一张借出的工牌");
        Card.Body = TEXT("柜门上的检修标签还在更新：隔离区外无人姿控上周刚自动签收了最近一次定期抬轨记录，下一栏填着今天这趟封存回收工单。你低头看了一眼胸前借调报务员的旧工牌，随时可以按 [G] 举起细看。");
        Card.bNonBlocking = !IsWalkthroughActive();
        Card.AutoDismissSec = 7.5f;
        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("door_dock_in"))
    {
        if (!HasFlag(TEXT("cell")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("气闸内门");
            Card.Title = TEXT("联锁闭锁");
            Card.Body = TEXT("气闸内门需要拔出检修电芯解除停泊联锁。取下电芯后可直接步入潮汐大厅。");
            Card.bNonBlocking = !IsWalkthroughActive();
            Card.AutoDismissSec = 5.5f;
            ShowCard(Card);
        }
        return;
    }

    // --- COMMONS (Tide Hall) ---
    if (InteractId == TEXT("board"))
    {
        RecordJournal(
            TEXT("stores"),
            TEXT("三十六个月的领用格"),
            TEXT("大厅货运组物资袋背面印着“应急干粮七吨”。梁秋按月划掉三十六格，最后三格旁注着“再生分子筛滤芯清洗再用”。主站三年靠太阳翼与再生式分子筛维持空气循环和冷眠，一次性应急 LiOH 吸附罐只留在密闭舱救急。"));
        SetFlag(TEXT("board"));
        RecordJournal(
            TEXT("board"),
            TEXT("疏散名单用的是哪张表"),
            TEXT("碎片击穿外侧散热回路，站长下令撤离。港务逐舱核对的是有效床位表，签着“零人待撤”；旁边钉孔标着“货运组另交转乘单”，钉子上什么也没有。"));
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("港务缓存 · 公告板");
        Card.Title = TEXT("零人待撤与空钉孔");
        Card.Body = TEXT("撤离令钉在名单上方，港务按有效床位逐舱核人，表尾盖着“零人待撤”。右侧留着一枚空钉孔，标签写着“货运组另交转乘单”。板下压着旧物资袋，七吨干粮的三十六个领用格已全部划满。");
        Card.bNonBlocking = !IsWalkthroughActive();
        Card.AutoDismissSec = 8.5f;
        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("window"))
    {
        if (HasFlag(TEXT("duplex")) && Channel.IsNone())
        {
            RecordJournal(
                TEXT("luContact"),
                TEXT("她这次才敢认"),
                TEXT("陆禾三年前未能靠站，隔离期外环上行损坏，一直不知谁活了下来。直到回收艇进近，她才把“潮汛号”驶入短波距离，听见女儿跟着阿澄换拍。"));
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("潮汛号 · 陆禾");
            Card.Title = TEXT("谁按下了重播");
            Card.Body = TEXT("窗外“潮汛号”绿灯微闪。陆禾听见女儿跟着你换拍，终于开了麦：“我按的。港里要带走没床位的孩子，我女儿也在里头。我放了你的演习带，想拖到自己靠站。我没想到，搜救船听见报零，真就掉头了。阿澄，这些话，你要我当着谁的面再说一遍？”");
            Card.VoiceAssetPath = TEXT("/Game/Audio/Voices/lu_confession");

            FAftertoneDialogueChoice C1;
            C1.Id = TEXT("officialChannel");
            C1.Label = TEXT("把线路接给港务台");
            C1.Detail = TEXT("让陆禾实名撤回报零。港务台需要一份当晚站内交接底联（诊疗室病历夹或货运升降井载重票各存一份）才肯派复搜艇。");
            C1.HotkeyHint = TEXT("1");
            Card.Choices.Add(C1);

            FAftertoneDialogueChoice C2;
            C2.Id = TEXT("quietChannel");
            C2.Label = TEXT("留在船间私线");
            C2.Detail = TEXT("让潮汛号外舷转运臂备好两只应急蓝气瓶送给仍在等待的人（需取得收货灯号）。");
            C2.HotkeyHint = TEXT("2");
            Card.Choices.Add(C2);

            FAftertoneDialogueChoice C3;
            C3.Id = TEXT("laterChannel");
            C3.Label = TEXT("先放下话筒");
            C3.Detail = TEXT("保留两条选项，稍后随时可回窗边决定。");
            C3.HotkeyHint = TEXT("3");
            Card.Choices.Add(C3);

            ShowCard(Card);
            return;
        }

        if (!Channel.IsNone())
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("潮汛号 · 陆禾短波");
            if (Channel == TEXT("official"))
            {
                Card.Title = TEXT("公开线还开着");
                Card.Body = HasFlag(TEXT("correctionCopy"))
                    ? TEXT("你已经拿到 00:17 交接底联。听筒里，陆禾一个字一个字重念着自己的名字，港务台留好了你的联签格。")
                    : ((Route == TEXT("relay"))
                        ? TEXT("陆禾正在港务频道等候。记得从货运升降井书桌上的载重票揭下 00:17 交接底联。")
                        : TEXT("陆禾正在港务频道等候。记得从低温诊疗室病历夹（或货运升降井载重票）揭下 00:17 交接底联。"));
            }
            else
            {
                Card.Title = TEXT("外舷臂上的两只蓝瓶");
                Card.Body = TEXT("窗外货驳机械转运臂上绑着旧帆布转运袋，装着两只应急呼吸蓝瓶。陆禾说：“没确认收货灯号就往外推气瓶太冒险，你得先帮我讨到旧灯号。”");
            }
            if (!IsWalkthroughActive())
            {
                int32 KeyNum = 1;
                if (HasFlag(TEXT("roster")) || HasFlag(TEXT("tape")))
                {
                    FAftertoneDialogueChoice Ev;
                    Ev.Id = TEXT("show_luhe_evidence");
                    Ev.Label = HasFlag(TEXT("shown_luhe_evidence"))
                        ? TEXT("［已出示］重提宿舍身高册与小穗笑场原带")
                        : TEXT("［物证/声纹］告诉陆禾小穗长高了，回放宿舍演习原带");
                    Ev.Detail = TEXT("让守在船外的母亲听见女儿三年前数到五笑场的声音。");
                    Ev.HotkeyHint = FString::FromInt(KeyNum++);
                    Card.Choices.Add(Ev);
                }
                if (HasAcousticInCurrentVoyage(TEXT("dock_knock")) || HasAcousticInCurrentVoyage(TEXT("garden_knock")))
                {
                    FAftertoneDialogueChoice Ec;
                    Ec.Id = TEXT("show_luhe_echo");
                    Ec.Label = HasFlag(TEXT("shown_luhe_echo"))
                        ? TEXT("［已回放］再次接通三短一长舱壁声纹")
                        : TEXT("［声纹回放］把收录到的三短一长敲击接进短波");
                    Ec.Detail = TEXT("让陆禾亲耳确认孩子仍记着她与梁秋教的暗号。");
                    Ec.HotkeyHint = FString::FromInt(KeyNum++);
                    Card.Choices.Add(Ec);
                }
                if (HasFlag(TEXT("deduce_1")))
                {
                    FAftertoneDialogueChoice Aq;
                    Aq.Id = TEXT("ask_luhe_replay");
                    Aq.Label = TEXT("［矛盾质询］活人回线和重复换气在同一条带上——报零是你重播的旧演习带");
                    Aq.Detail = TEXT("用 COM/02 双线核验与宿舍原带的换气底噪直接对质。");
                    Aq.HotkeyHint = FString::FromInt(KeyNum++);
                    Card.Choices.Add(Aq);
                }
                if (HasFlag(TEXT("deduce_2")))
                {
                    FAftertoneDialogueChoice Aq;
                    Aq.Id = TEXT("ask_luhe_gap");
                    Aq.Label = TEXT("［矛盾质询］公告板 +6 转乘单和 00:17 底联——港务记录为什么空了 17 分钟");
                    Aq.Detail = TEXT("追问报零之后那 17 分钟里谁签了字、谁撕了单。");
                    Aq.HotkeyHint = FString::FromInt(KeyNum++);
                    Card.Choices.Add(Aq);
                }
                if (HasFullEvidenceConfrontationUnlocked())
                {
                    FAftertoneDialogueChoice Fe;
                    Fe.Id = TEXT("confront_full_evidence");
                    Fe.Label = HasFlag(TEXT("full_evidence_confronted"))
                        ? TEXT("★ ［已质询 · 全证核验］重放 106.6 MHz 残缺求救与 00:17 全链铁证")
                        : TEXT("★ ［全证深层质询］将 106.6 MHz 求救频段与四项 00:17 矛盾全链摊给陆禾");
                    Fe.Detail = TEXT("已集齐 106.6 MHz 加密频段与 4/4 调查板矛盾推演，触发终极深层对质。");
                    Fe.HotkeyHint = FString::FromInt(KeyNum++);
                    Card.Choices.Add(Fe);
                }
                if (Card.Choices.Num() > 0)
                {
                    FAftertoneDialogueChoice CloseOpt;
                    CloseOpt.Id = TEXT("close_talk");
                    CloseOpt.Label = TEXT("放下短波话筒");
                    CloseOpt.Detail = TEXT("继续站内探索。");
                    CloseOpt.HotkeyHint = FString::FromInt(KeyNum++);
                    Card.Choices.Add(CloseOpt);
                }
                else
                {
                    Card.bNonBlocking = true;
                    Card.AutoDismissSec = 7.5f;
                }
            }
            ShowCard(Card);
            return;
        }

        SetFlag(TEXT("shortwave"));
        RecordJournal(
            TEXT("shortwave"),
            TEXT("守听的潮汛号"),
            TEXT("窗外慢吞吞悬停着货驳“潮汛号”。频道里一个女人急得声音发颤，让你先关掉报零喇叭，从短波台可直接联测气闸信标。"));
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("大厅短波 · 有人在听");
        Card.Title = TEXT("先关掉报零喇叭");
        Card.Body = TEXT("舷窗外，地球蓝白晨昏线正从“潮汛号”灰白船身下掠过。一个女人急得声音发颤：“先把报零的喇叭关上。我想听清底下是谁。”短波台可以直接联测泊舱信标的两条回线。");

        FAftertoneDialogueChoice C1;
        C1.Id = TEXT("patchBuoy");
        C1.Label = TEXT("接入信标，立刻做一次回话试验");
        C1.Detail = TEXT("打开 COM/02 信标回线校验台，找出跟着你改拍的活人线路。");
        C1.HotkeyHint = TEXT("1");
        Card.Choices.Add(C1);

        FAftertoneDialogueChoice C2;
        C2.Id = TEXT("leaveWave");
        C2.Label = TEXT("先做眼前的事");
        C2.Detail = TEXT("短波频道会一直为你守听。");
        C2.HotkeyHint = TEXT("2");
        Card.Choices.Add(C2);

        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("distributor"))
    {
        if (!Route.IsNone())
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("主配电台 · PWR-MAIN");
            Card.Title = TEXT("电芯已永久烧结");
            Card.Body = (Route == TEXT("medical"))
                ? TEXT("绿色线缆正源源不断给东南侧低温诊疗室供电。另一边的货运升降井静悄悄的。现在拔出电芯会中断岑遥的生命维持。")
                : TEXT("电芯触点已经焊死在货运升降制动器上。诊疗室的维持功率只够让冷眠者继续沉睡。");
            ShowCard(Card);
            return;
        }

        FString ExtraHint = !HasFlag(TEXT("duplex"))
            ? ALOC(TEXT("窗边短波台还连着信标——你可以先松手，查清是谁在用你的声音报零。"))
            : (Channel.IsNone() ? ALOC(TEXT("信标回线里的女孩让你去窗边问问她母亲陆禾，短波频道正亮着绿灯。")) : ALOC(TEXT("陆禾仍在那条短波回线上等你。")));

        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("主配电台 · 最后一块电芯");
        Card.Title = TEXT("单保险片抉择（不可逆）");
        Card.Body = ALOC(TEXT("左侧绿色线缆通往低温诊疗室，读数显示“岑遥，工程师，仍可唤醒”。右侧琥珀线缆通往货运升降井，尽头存着事故母盘与外环天线钥匙。两侧共用一枚熔断保险片，通电瞬间就会烧结。")) + TEXT(" ") + ExtraHint;

        FAftertoneDialogueChoice C1;
        C1.Id = TEXT("medical");
        C1.Label = TEXT("接入 A 路 · 复温低温诊疗室岑遥");
        C1.Detail = TEXT("货运升降井将永久离线。你将立刻解锁东南侧气密门，进入诊疗室唤醒岑遥并经泵房营救孩子。");
        C1.HotkeyHint = TEXT("1");
        Card.Choices.Add(C1);

        FAftertoneDialogueChoice C2;
        C2.Id = TEXT("relay");
        C2.Label = TEXT("接入 B 路 · 启动货运升降井");
        C2.Detail = TEXT("岑遥将继续低温休眠。你将解锁东北侧升降井，经声纹档案库与外环天线寻求外界援手。");
        C2.HotkeyHint = TEXT("2");
        Card.Choices.Add(C2);

        FAftertoneDialogueChoice C3;
        C3.Id = TEXT("laterPower");
        C3.Label = TEXT("暂不插电，再查查看");
        C3.Detail = TEXT("先去听完短波、翻看轮班宿舍或切接触拾音听两条电缆后的动静。");
        C3.HotkeyHint = TEXT("3");
        Card.Choices.Add(C3);

        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("door_clinic"))
    {
        if (Route == TEXT("medical"))
        {
            NotifyToast(TEXT("正在穿过气密隔舱，前往低温诊疗室 C-07……"));
            OnRequestTravel.Broadcast(TEXT("/Game/Maps/L_Clinic_Awakening"));
        }
        else
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("气密内门 · 低温诊疗室 C-07");
            Card.Title = Route.IsNone() ? TEXT("等待供电解锁") : TEXT("主回路已离线");
            Card.Body = Route.IsNone()
                ? TEXT("贴近门缝切 [Q] 接触拾音，能隐约听见门后极其缓慢的心跳脉冲。前往大厅中央配电台插入电芯选择 A 路，即可复温并打开这道门。")
                : TEXT("最后一块电芯已经焊死在货运升降井支路。诊疗室仅靠独立维持回路让冷眠者继续沉睡。");
            ShowCard(Card);
        }
        return;
    }

    if (InteractId == TEXT("door_lift"))
    {
        if (Route == TEXT("relay"))
        {
            SetPendingSpawnTag(TEXT("from_commons"));
            NotifyToast(TEXT("正在穿过气密隔舱，前往货运升降井 PWR-06……"));
            OnRequestTravel.Broadcast(TEXT("/Game/Maps/L_Relay_Upper"));
            return;
        }
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("气密内门 · 货运升降井 PWR-06");
        Card.Title = Route.IsNone() ? TEXT("制动闭锁") : TEXT("升降井永久离线");
        Card.Body = Route.IsNone()
            ? TEXT("门后传来低沉的电缆短路嗡鸣。若在中央配电台选择 B 路，即可为升降井供电。")
            : TEXT("你把唯一一块电芯交给了低温诊疗室里的活人。货运升降井的门灯彻底熄灭。");
        ShowCard(Card);
        return;
    }

    // --- QUARTERS (Shift Dormitory) ---
    if (InteractId == TEXT("roster"))
    {
        OnRequestInspect.Broadcast(EAftertoneInspectProp::HeightRoster);
        return;
    }

    if (InteractId == TEXT("tape"))
    {
        if (!IsWalkthroughActive() && !HasFlag(TEXT("tape")))
        {
            OpenVoiceprintConsole();
            return;
        }
        SetFlag(TEXT("tape"));
        RecordJournal(
            TEXT("tape"),
            TEXT("源录音的留白"),
            TEXT("宿舍床头的演习原带保留着阿澄报时的独立声轨。配合身高册，将来可在公开事故母盘时剥去六名儿童身份、只留铁证时刻。"));
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("床头磁带 · 阿澄，别重录");
        Card.Title = TEXT("不完美的东西才好认");
        Card.Body = TEXT("卷轴沙沙转动。一个小女孩数到五，自己先笑得数不下去。年轻的你说：“这遍不算。”远处传来岑遥带笑的回答：“留着吧，不完美的东西才好认。”你把带盒附带的独立报时声轨复制进了耳机。");
        Card.bNonBlocking = !IsWalkthroughActive();
        Card.AutoDismissSec = 8.0f;
        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("kit"))
    {
        if (HasFlag(TEXT("slingBag")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("宿舍工具柜");
            Card.Title = TEXT("两只空挂钩");
            Card.Body = TEXT("衣帽钩上只剩一些白色泡棉。那两具补过好几回的折叠转运气囊已经收进你的救生包。");
            ShowCard(Card);
            return;
        }
        if (HasFlag(TEXT("pattern")))
        {
            SetFlag(TEXT("slingBag"));
            RecordJournal(
                TEXT("slingBag"),
                TEXT("鲸腹里的气囊"),
                TEXT("按第七苗圃的白鲸壁画线索，你从轮班宿舍工具柜底衬板找到了两具折叠转运气囊，可在半真空状态下把内圈三个孩子一并带出！"));
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("宿舍工具柜 · 折叠气囊");
            Card.Title = TEXT("会呼吸的白鲸");
            Card.Body = TEXT("你拨开工具柜最下面的衬板。一大一小两具折叠气囊静静折在一起，孩子还把泄压阀帽画成了鲸鱼的眼睛。重量刚好能由一个人背回第七苗圃。");
            ShowCard(Card);
            return;
        }
        if (HasFlag(TEXT("record")) && HasFlag(TEXT("chart")))
        {
            SetFlag(TEXT("slingBag"));
            RecordJournal(
                TEXT("slingBag"),
                TEXT("一笔没人报销的气囊"),
                TEXT("病历夹的物资联和岑遥的留声签名对上了！你提前从轮班宿舍工具柜领出了两具折叠转运气囊，哪怕泵房失压也能把内圈三个孩子一并带出。"));
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("宿舍工具柜 · 工号对上了");
            Card.Title = TEXT("可以公用");
            Card.Body = TEXT("柜锁听完你耳机里岑遥的留声签名，清脆地弹开。两具折叠气囊塞在防凝露检修工装底下，都补过不止一回。标签上的“个人购入”被人用笔勾掉，旁边添了四个小字：“可以公用。”你把它们稳稳背了起来。");
            ShowCard(Card);
            return;
        }
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("宿舍工具柜");
        Card.Title = TEXT("声纹机械锁闭锁");
        Card.Body = TEXT("工具柜挂着工程师声纹锁，里面隐约透出隔热工装与折叠气囊的轮廓。需要岑遥的留声签名（配合诊疗室病历物资联），或苗圃鲸图线索才能打开。");
        ShowCard(Card);
        return;
    }

    // --- CLINIC C-07 (M1.5) ---
    if (InteractId == TEXT("cen"))
    {
        if (!HasFlag(TEXT("cen")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("岑遥");
            Card.Title = TEXT("她认出了你的声音");
            Card.Body = TEXT("岑遥看见你胸前的旧挂绳，手指朝卷起的胶带动了动。她的声音还很轻：“这么多年了，你还带着？”你把工牌转过来，让她看清那个“你”字。她抬起眼。“阿澄？真是你。孩子们呢？这里还有六个孩子。名单上找不着他们……是我把他们写成了六箱货。你耳机上的红灯，你在录？”");
            Card.VoiceAssetPath = TEXT("/Game/Audio/Voices/meet");
            Card.FaceClipName = TEXT("meet");
            Card.bWaitingForRecLampToggle = true;

            FAftertoneDialogueChoice C1;
            C1.Id = TEXT("promise");
            C1.Label = TEXT("关掉录音红灯，先带路");
            C1.Detail = TEXT("承诺在救援中保护孩子的身份（也可直接按 [R] 熄灭红灯）");
            C1.HotkeyHint = TEXT("1 / R");
            Card.Choices.Add(C1);

            FAftertoneDialogueChoice C2;
            C2.Id = TEXT("record");
            C2.Label = TEXT("保持亮灯，请她留下署名证词");
            C2.Detail = TEXT("岑遥承担改名单的责任，并留下可回宿舍签领折叠气囊的留声签名");
            C2.HotkeyHint = TEXT("2");
            Card.Choices.Add(C2);

            ShowCard(Card);
            return;
        }

        FAftertoneDialogueCard Follow;
        Follow.Speaker = TEXT("岑遥");
        if (HasFlag(TEXT("rescuedLiang")))
        {
            Follow.Title = TEXT("梁秋的鞋");
            Follow.Body = TEXT("“她爬出井口时先问我鞋在不在。那双鞋是孩子们凑钱买的。我们得把买鞋的人也带回去。”");
            Follow.VoiceAssetPath = TEXT("/Game/Audio/Voices/shoes");
            Follow.FaceClipName = TEXT("shoes");
        }
        else if (HasFlag(TEXT("well")) && !HasFlag(TEXT("line")))
        {
            Follow.Title = TEXT("牵引绳");
            Follow.Body = TEXT("岑遥刚接通泵房工程听诊监测，神色一紧：“七天前封存自动降压启动，梁秋肯定是下井排障才被渗出的冷凝冷却液困住。救生柜，黄把手，拿双锁那根——她在冰水里待久了，手指使不上劲。”");
            Follow.VoiceAssetPath = TEXT("/Game/Audio/Voices/line");
            Follow.FaceClipName = TEXT("line");
        }
        else if (HasFlag(TEXT("record")))
        {
            Follow.Title = TEXT("留声证词");
            Follow.Body = TEXT("“你留着那份证词。轮到我说话时，别让他们把我也剪掉。宿舍工具柜里的折叠气囊认我的留声签名，先去病历夹核对物资联吧。”");
            Follow.VoiceAssetPath = TEXT("/Game/Audio/Voices/testimony");
            Follow.FaceClipName = TEXT("testimony");
        }
        else
        {
            Follow.Title = TEXT("半块面包");
            Follow.Body = TEXT("“梁秋总把面包掰开，说中间这块才好吃。孩子们学会以后，我就再没吃过完整一片。从那边泵房气密门能去第七苗圃。”");
            Follow.VoiceAssetPath = TEXT("/Game/Audio/Voices/confide");
            Follow.FaceClipName = TEXT("confide");
        }
        // Phase 1C S4: Present physical evidence / acoustic echoes to Cen Yao right in 3D Clinic!
        if (!IsWalkthroughActive())
        {
            int32 KeyNum = 1;
            if (bPassTapePressed)
            {
                FAftertoneDialogueChoice C;
                C.Id = TEXT("show_cen_pass");
                C.Label = HasFlag(TEXT("shown_cen_pass"))
                    ? TEXT("［已出示］再次举起压平胶带的旧工牌")
                    : TEXT("［出示物证］向岑遥举起压平胶带的旧工牌（“末班到港，叫我接你”）");
                C.Detail = TEXT("让她看清胶带下露出的那个“你”字。");
                C.HotkeyHint = FString::FromInt(KeyNum++);
                Follow.Choices.Add(C);
            }
            if (HasFlag(TEXT("chart")) || HasFlag(TEXT("correctionCopy")))
            {
                FAftertoneDialogueChoice C;
                C.Id = TEXT("show_cen_chart");
                C.Label = HasFlag(TEXT("shown_cen_chart"))
                    ? TEXT("［已出示］重看 00:17 蓝纸底联上的笔迹")
                    : TEXT("［出示物证］向岑遥出示 00:17 蓝纸底联（梁秋左手签收痕）");
                C.Detail = TEXT("询问底联最后一笔为什么那么轻，了解梁秋的旧伤。");
                C.HotkeyHint = FString::FromInt(KeyNum++);
                Follow.Choices.Add(C);
            }
            if (HasAcousticInCurrentVoyage(TEXT("dock_knock")) || HasAcousticInCurrentVoyage(TEXT("commons_cable")) || HasAcousticInCurrentVoyage(TEXT("clinic_heart")))
            {
                FAftertoneDialogueChoice C;
                C.Id = TEXT("show_cen_echo");
                C.Label = HasFlag(TEXT("shown_cen_echo"))
                    ? TEXT("［已回放］再次向岑遥回放站内声纹残响")
                    : TEXT("［回放声纹］给岑遥听你用接触拾音录到的船体微震");
                C.Detail = TEXT("了解这三年望潮号如何靠太阳翼和蓄电池守住生命维持。");
                C.HotkeyHint = FString::FromInt(KeyNum++);
                Follow.Choices.Add(C);
            }
            if (HasFlag(TEXT("deduce_3")))
            {
                FAftertoneDialogueChoice C;
                C.Id = TEXT("ask_cen_oxygen");
                C.Label = TEXT("［矛盾质询］夜灯温控单和六人身高册——这三年是你在瞒着续氧");
                C.Detail = TEXT("把“温控货六箱”与门框上长高的六道身高线摊在岑遥面前。");
                C.HotkeyHint = FString::FromInt(KeyNum++);
                Follow.Choices.Add(C);
            }
            if (HasFullEvidenceConfrontationUnlocked())
            {
                FAftertoneDialogueChoice Fe;
                Fe.Id = TEXT("confront_full_evidence");
                Fe.Label = HasFlag(TEXT("full_evidence_confronted"))
                    ? TEXT("★ ［已质询 · 全证核验］与岑遥重核 106.6 MHz 与 00:17 全链")
                    : TEXT("★ ［全证深层质询］接通 106.6 MHz 频段与四项 00:17 矛盾铁证");
                Fe.Detail = TEXT("106.6 MHz 残缺求救 + 4/4 调查板矛盾推演解锁的深层终局质询。");
                Fe.HotkeyHint = FString::FromInt(KeyNum++);
                Follow.Choices.Add(Fe);
            }
            if (Follow.Choices.Num() > 0)
            {
                FAftertoneDialogueChoice CloseOpt;
                CloseOpt.Id = TEXT("close_talk");
                CloseOpt.Label = TEXT("点点头，先去检查舱室");
                CloseOpt.Detail = TEXT("结束交谈，随时可回来与岑遥说话。");
                CloseOpt.HotkeyHint = FString::FromInt(KeyNum++);
                Follow.Choices.Add(CloseOpt);
            }
        }
        ShowCard(Follow);
        return;
    }

    if (InteractId == TEXT("monitor"))
    {
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("低温遥测台 · C-07");
        Card.Title = HasFlag(TEXT("awakened")) ? TEXT("复温稳定") : TEXT("低温维持中");
        Card.Body = HasFlag(TEXT("awakened"))
            ? TEXT("舱内温度已回升至 21.4℃，体征曲线平稳。遥测显示太阳翼、旋转离心环与主站再生式分子筛三年来独自撑着冷眠与净水循环，加上近三年太阳活动处于极小平静期、苗圃外侧水箱夹层挡住了大部分辐射，站内辐射剂量始终安全；七天前封存令触发远程降压自检，才引出泵房冷凝回路渗漏。")
            : TEXT("高耗能回路处于手动断开状态。心率监护条每隔 1.4 秒跳起一次微弱脉冲——切换 [Q] 接触拾音模式可清晰听见舱壁传导的心跳。");
        Card.bNonBlocking = !IsWalkthroughActive();
        Card.AutoDismissSec = 8.0f;
        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("door_commons"))
    {
        SetPendingSpawnTag(TEXT("from_clinic"));
        NotifyToast(TEXT("正在穿过气密隔舱，返回潮汐大厅……"));
        OnRequestTravel.Broadcast(TEXT("/Game/Maps/L_Act1_Wangchao"));
        return;
    }

    if (InteractId == TEXT("door_pumps"))
    {
        if (!HasFlag(TEXT("cen")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("气密内门 · 潮汐泵房");
            Card.Title = TEXT("门锁联动闭锁");
            Card.Body = TEXT("指示灯亮着琥珀红。门后隐约传来低沉的水流回压声——切到 [Q] 接触拾音模式贴近门缝可监听管壁震动。先唤醒冷眠舱里的岑遥确认前方路线。");
            ShowCard(Card);
            return;
        }
        SetPendingSpawnTag(TEXT("from_clinic"));
        NotifyToast(TEXT("正在穿过气密隔舱，进入潮汐泵房 HYD-04……"));
        OnRequestTravel.Broadcast(TEXT("/Game/Maps/L_Medical_Lower"));
        return;
    }

    // --- M3: PUMPS (潮汐泵房) ---
    if (InteractId == TEXT("valve_0") || InteractId == TEXT("valve_1") || InteractId == TEXT("valve_2") || InteractId == TEXT("valve_3"))
    {
        InteractPumpValve(FCString::Atoi(*InteractId.ToString().Right(1)));
        return;
    }

    if (InteractId == TEXT("vent_entry"))
    {
        if (!HasFlag(TEXT("nursery")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("上层维修通风管盖板");
            Card.Title = TEXT("常规通道畅通");
            Card.Body = TEXT("这是一条狭窄的上方应急管道，仅在泵房主气密门因失压防爆锁死时启用。");
            ShowCard(Card);
            return;
        }
        SetInsideVentTunnel(true);
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_hyd_valve"));
        OnVentTeleport.Broadcast(true);
        NotifyToast(TEXT("已钻入上层 3D 维修通风管廊！注意前方两处周期喷汽口，低姿穿行前往东端天窗！"));
        return;
    }

    if (InteractId == TEXT("vent_exit"))
    {
        SetInsideVentTunnel(false);
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_nursery_unlatch"));
        OnVentTeleport.Broadcast(false);
        NotifyToast(TEXT("已从通风天窗落入第七苗圃前厅！立即操作 ECLSS-07 混气生保台解除失压危机！"));
        return;
    }

    if (InteractId == TEXT("door_clinic_return"))
    {
        SetPendingSpawnTag(TEXT("from_pumps"));
        NotifyToast(TEXT("正在穿过气密隔舱，返回低温诊疗室 C-07……"));
        OnRequestTravel.Broadcast(TEXT("/Game/Maps/L_Clinic_Awakening"));
        return;
    }

    if (InteractId == TEXT("hydraulics"))
    {
        OpenPressureConsole();
        return;
    }

    if (InteractId == TEXT("gauge"))
    {
        if (Channel == TEXT("quiet") && !HasFlag(TEXT("deliveryCode")))
        {
            SetFlag(TEXT("deliveryCode"));
            OnPlayCadence.Broadcast(TEXT("SLS"));
            RecordJournal(
                TEXT("deliveryCode"),
                TEXT("帆布袋的收货灯号（短·长·短）"),
                TEXT("检修井外轴上层独立隔舱的老钳工老严顺着回压管敲出了轨港旧收货码：短、长、短（· — ·）。他们所在的外轴舱门已因管路变形卡死，只能待外舷潮汛号或复搜艇接应。你把灯号划在左手手套背上，到逃生艇坞打给潮汛号。"));
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("外轴上层隔舱 · 老严");
            Card.Title = TEXT("灯先亮，手再伸");
            Card.Body = TEXT("“下边内井是梁老师，我们俩被卡在外轴上层独立气密隔舱，内门变形打不开，站里绞盘够不到我们，别管咱俩！”管口那边清清楚楚敲出短、长、短（· — ·）。“以前轨港交接就这么打灯。先认灯，再开接驳锁。”你低头在左手手套背上划了一点、一横、一点。");
            ShowCard(Card);
            NotifyToast(TEXT("已记住收货灯号：短·长·短（· — ·）"));
            return;
        }
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("泵房双路拾音管");
        Card.Title = TEXT("左管与右管");
        if (HasFlag(TEXT("nursery")))
        {
            Card.Body = TEXT("右管传来六个孩子错落平稳的呼吸。左管已经安静得像一口深不见底的枯井，再也听不见那阵咳嗽。");
        }
        else if (HasFlag(TEXT("well")))
        {
            Card.Body = HasFlag(TEXT("rescuedLiang"))
                ? TEXT("左管空荡荡地回响着水滴声，梁秋已经上来了。右管那头轻轻的敲击只剩外圈三下，另外三下藏到了半真空内圈更深处。")
                : TEXT("左管里传来成年人压抑的咳嗽与深呼吸，梁秋还在井底等你放下牵引绳。右管的六声敲击变轻了，有三声藏到了更深处。");
        }
        else
        {
            Card.Body = TEXT("你把耳朵贴近左管，听见成年人的咳嗽和一把扳手慢慢敲击井壁。再听右管——很轻，六根小手指像下雨一样，轮流点在钢板上。切换 [Q] 接触拾音可分辨两边管壁的实时微震。");
        }
        Card.bNonBlocking = !IsWalkthroughActive();
        Card.AutoDismissSec = 8.0f;
        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("diverter"))
    {
        if (!HasFlag(TEXT("pressure")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("岑遥");
            Card.Title = TEXT("分流阀锁定");
            Card.Body = TEXT("“慢点。两边的压力还没平。你现在开，最后这点气也跑了。”先去左侧北墙操作 HYD/04 气液蓄能均压台，关断旁通漏气阀并配平双缸氮气背压。");
            Card.VoiceAssetPath = TEXT("/Game/Audio/M3/Voices/lock");
            ShowCard(Card);
            return;
        }
        if (HasFlag(TEXT("well")) || HasFlag(TEXT("nursery")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("储气分流阀");
            Card.Title = TEXT("铅封已落下");
            Card.Body = HasFlag(TEXT("well"))
                ? TEXT("左路（检修内井）已保压锁定。苗圃内圈气密隔舱进入低压闭锁，内圈三个孩子需靠便携折叠气囊才能转运。")
                : TEXT("右路（第七苗圃）获得全部应急供气，但泵房侧失压触发主隔门防爆焊死，须经东北角上层维修通风管绕行前往苗圃；检修内井气柱已排空，梁秋主动切断了回流。");
            ShowCard(Card);
            return;
        }

        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("泵房储气分流阀 · 最后一罐空气");
        Card.Title = TEXT("空气往哪边走（不可逆）");
        Card.Body = TEXT("黄色气罐写着“开舱转运专用”。井底的保育员梁秋还醒着——保住检修井，就能去诊疗室取牵引绳亲手用绞盘接她上来，但苗圃内圈的三个孩子会失去直接撤离所需的气压；直接给第七苗圃送气，六个孩子都能立刻出来，井底的梁秋却再也上不来了。");

        FAftertoneDialogueChoice C1;
        C1.Id = TEXT("well");
        C1.Label = TEXT("扳向左路 · 给检修井送气（救梁秋）");
        C1.Detail = TEXT("回诊疗室救生柜取双锁牵引绳，用井口绞盘亲手接出梁秋；苗圃内圈将失压（可用折叠气囊破局）。");
        C1.HotkeyHint = TEXT("1");
        Card.Choices.Add(C1);

        FAftertoneDialogueChoice C2;
        C2.Id = TEXT("nursery");
        C2.Label = TEXT("扳向右路 · 给第七苗圃送气（稳住六个铺位）");
        C2.Detail = TEXT("泵房主门将失压防爆锁死，须在 90 秒内经上层维修通风管绕行进入第七苗圃并配平生保混气；梁秋将被留在站内。");
        C2.HotkeyHint = TEXT("2");
        Card.Choices.Add(C2);

        FAftertoneDialogueChoice C3;
        C3.Id = TEXT("laterDiverter");
        C3.Label = TEXT("先松手，再去听听左右两根管子");
        C3.Detail = TEXT("暂不落铅封，切 [Q] 接触拾音听清两侧动静后再决定。");
        C3.HotkeyHint = TEXT("3");
        Card.Choices.Add(C3);

        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("winch"))
    {
        if (!HasFlag(TEXT("well")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("检修井口绞盘");
            Card.Title = TEXT("井底尚未保压");
            Card.Body = TEXT("井下漆黑湿冷（热控冷凝液渗积成井底黑水），吊篮制动锁死。须先在 HYD/04 平衡双缸储气并在分流阀向检修内井送气，才能启动井口绞盘打捞梁秋。");
            ShowCard(Card);
            return;
        }
        if (HasFlag(TEXT("rescuedLiang")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("梁秋");
            Card.Title = TEXT("没有人松手");
            Card.Body = TEXT("梁秋拧着湿透的袖口，看着井口仍悬着的双锁牵引绳：“不是第一次有人把绳扔给我。这是第一次，我睁开眼，看见另一头真的有人。”");
            ShowCard(Card);
            return;
        }
        if (!HasFlag(TEXT("line")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("井口绞盘 · 钢缆够不到她");
            Card.Title = TEXT("需要双锁牵引绳");
            Card.Body = TEXT("卷筒只剩带刺的裸钢缆，梁秋在冰冷的冷凝积水里泡久了左手使不上劲，抓不住裸钢缆。穿过西侧气密门回低温诊疗室 C-07，打开黄把手救生柜取出双锁牵引绳！");
            Card.VoiceAssetPath = TEXT("/Game/Audio/M3/Voices/line");
            ShowCard(Card);
            return;
        }

        SetFlag(TEXT("rescuedLiang"));
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_winch_hoist"));
        RecordJournal(
            TEXT("rescuedLiang"),
            TEXT("绞盘另一头"),
            TEXT("你在岑遥的远程遥测配合下挂上双锁牵引绳，把浑身湿透的保育员梁秋从冷凝液渗积的内井接了出来（外轴上层两名轮机员被变形内门隔在外舱，待地面复搜艇外舷接应）。东侧通往第七苗圃的气密门已解锁，她说墙上的白鲸画着只有孩子知道的逃生法子。"));
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("梁秋");
        Card.Title = TEXT("另一头有人");
        Card.Body = TEXT("你合上起升挡。绞盘钢缆紧绷着把吊篮拉上甲板，井下的滴水声随之靠近。浑身微湿的梁秋跨出护栏，先下意识喊了句“我兜里还有饼干”，低头才想起浸过水，苦笑了一下：“算了，别跟他们说。我们去第七苗圃，问问孩子们，墙上那条白鲸还在不在。”");
        ShowCard(Card);
        NotifyToast(TEXT("梁秋已救出！通往第七苗圃的东侧气密门已滑开"));
        return;
    }

    if (InteractId == TEXT("liang_pumps"))
    {
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("梁秋");
        Card.Title = TEXT("先去看孩子们");
        Card.Body = TEXT("梁秋低头确认脚上那双微湿的布鞋还在，朝东侧亮起绿灯的门点点头：“鞋子没事，孩子们凑钱给我买的。快走吧，第七苗圃的门得先敲三短一长，他们才敢从里面开。”");
        if (!IsWalkthroughActive())
        {
            int32 KeyNum = 1;
            if (HasFlag(TEXT("line")))
            {
                FAftertoneDialogueChoice C;
                C.Id = TEXT("show_liang_line");
                C.Label = HasFlag(TEXT("shown_liang_line"))
                    ? TEXT("［已出示］重提双锁牵引绳上的姓名条")
                    : TEXT("［出示物证］指着牵引绳姓名条（“梁秋，教幼儿打结用”）");
                C.Detail = TEXT("问起这条绳子当年是谁跟着学的打结。");
                C.HotkeyHint = FString::FromInt(KeyNum++);
                Card.Choices.Add(C);
            }
            if (HasFlag(TEXT("roster")))
            {
                FAftertoneDialogueChoice C;
                C.Id = TEXT("show_liang_roster");
                C.Label = HasFlag(TEXT("shown_liang_roster"))
                    ? TEXT("［已出示］再核对一遍六个孩子的体征与习性")
                    : TEXT("［出示物证］向梁秋出示轮班宿舍六人身高册（72cm 铅笔线）");
                C.Detail = TEXT("听她讲每个孩子的穿衣习惯与脾气，提前认清苗圃六人。");
                C.HotkeyHint = FString::FromInt(KeyNum++);
                Card.Choices.Add(C);
            }
            if (!Channel.IsNone())
            {
                FAftertoneDialogueChoice C;
                C.Id = TEXT("show_liang_luhe");
                C.Label = HasFlag(TEXT("shown_liang_luhe"))
                    ? TEXT("［已转述］再谈窗外潮汛号上的陆禾")
                    : TEXT("［转述短波］告诉梁秋窗外潮汛号的陆禾承认按下了重播");
                C.Detail = TEXT("听梁秋谈起三年前那晚小穗母亲的无奈。");
                C.HotkeyHint = FString::FromInt(KeyNum++);
                Card.Choices.Add(C);
            }
            if (HasFlag(TEXT("deduce_4")))
            {
                FAftertoneDialogueChoice C;
                C.Id = TEXT("ask_liang_sling");
                C.Label = TEXT("［矛盾质询］白鲸壁画和荧光鲸箭头——折叠气囊就藏在鲸肚子下面");
                C.Detail = TEXT("让梁秋亲口确认孩子们藏气囊的暗号。");
                C.HotkeyHint = FString::FromInt(KeyNum++);
                Card.Choices.Add(C);
            }
            if (HasFullEvidenceConfrontationUnlocked())
            {
                FAftertoneDialogueChoice Fe;
                Fe.Id = TEXT("confront_full_evidence");
                Fe.Label = HasFlag(TEXT("full_evidence_confronted"))
                    ? TEXT("★ ［已质询 · 全证核验］与梁秋复核 106.6 MHz 求救频段")
                    : TEXT("★ ［全证深层质询］向梁秋播放 106.6 MHz 苗圃残缺求救与 4/4 全证链");
                Fe.Detail = TEXT("106.6 MHz 残缺求救 + 4/4 调查板矛盾推演解锁的深层终局质询。");
                Fe.HotkeyHint = FString::FromInt(KeyNum++);
                Card.Choices.Add(Fe);
            }
            if (Card.Choices.Num() > 0)
            {
                FAftertoneDialogueChoice CloseOpt;
                CloseOpt.Id = TEXT("close_talk");
                CloseOpt.Label = TEXT("先去第七苗圃");
                CloseOpt.Detail = TEXT("穿过东侧气密门去找孩子们。");
                CloseOpt.HotkeyHint = FString::FromInt(KeyNum++);
                Card.Choices.Add(CloseOpt);
            }
            else
            {
                Card.bNonBlocking = true;
                Card.AutoDismissSec = 7.5f;
            }
        }
        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("door_garden"))
    {
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("气密内门 · 第七苗圃");
        if (HasFlag(TEXT("nursery")))
        {
            Card.Title = TEXT("失压防爆门已机械锁死");
            Card.Body = TEXT("泵房失压警报已将主气密隔门紧急锁死，无法从此处通行！请立刻转身跑向泵房东北角黄色梯口，钻入上层 3D 维修通风管绕行落入第七苗圃前厅！");
        }
        else
        {
            Card.Title = TEXT("通道闭锁");
            Card.Body = TEXT("需先在潮汐泵房完成双缸均压，并向检修井保压救出梁秋（或向苗圃保压绕行通风管），才能进入第七苗圃。");
        }
        ShowCard(Card);
        return;
    }

    // --- M3: GARDEN (第七苗圃) ---
    if (InteractId == TEXT("knock"))
    {
        if (HasFlag(TEXT("nursery")))
        {
            OpenPipeConsole();
        }
        else
        {
            OpenResonanceConsole();
        }
        return;
    }

    if (InteractId == TEXT("nursery_gate"))
    {
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("苗圃内隔门");
        Card.Title = HasFlag(TEXT("nursery")) ? TEXT("生保混气未达安全呼吸窗") : TEXT("门闩从里面反锁");
        Card.Body = HasFlag(TEXT("nursery"))
            ? TEXT("苗圃当前纯氧过浓且 CO2 超标，门锁处于安全自保闭锁。先操作门旁 ECLSS-07 航天生保混气台配出 21% O2 / N2 缓冲并投入一次性应急 LiOH 吸附备用罐，再按真实长短节奏手敲「三短一长」。")
            : TEXT("厚钢门隔绝了人声，门后隐约传来轻轻的脚步声。先操作门旁墙上的 ACU/12 声纹耦合器对齐声道，并亲手回敲「三短一长」。");
        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("postcard"))
    {
        SetFlag(TEXT("mural_seen"));
        RecordJournal(
            TEXT("growth"),
            TEXT("三年后的刻度"),
            TEXT("苗圃门边六列蜡笔身高线每年长高一截，顶上那道够得到壁画的尾鳍。梁秋在旁边写着“满三年”。门后是一小畦青菜，两枚轮机员的轮值签夹在育苗灯旁。"));
        if (HasFlag(TEXT("rescuedLiang")))
        {
            SetFlag(TEXT("pattern"));
            RecordJournal(
                TEXT("pattern"),
                TEXT("会呼吸的白鲸"),
                TEXT("梁秋指着白鲸壁画揭开了秘密：轮班宿舍工具柜底衬板下藏着两具折叠转运气囊！带回苗圃就能在半真空下把内圈另外三名儿童全部接出来。"));
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("梁秋 · 苗圃白鲸壁画");
            Card.Title = TEXT("鲸会把人带上来");
            Card.Body = TEXT("黑墙上游着一头白鲸，肚子里是六扇彩色舷窗，六个蜡笔小人躲在里面。梁秋把手压在褪色的尾鳍上：“我们教过他们失压怎么办。沿着泵房→诊疗室→大厅折返轮班宿舍，拨开工具柜最底下的衬板——那只白鲸真的会呼吸。”");
            Card.bNonBlocking = !IsWalkthroughActive();
            Card.AutoDismissSec = 9.0f;
            ShowCard(Card);
            NotifyToast(TEXT("已获知白鲸线索！可折返轮班宿舍取折叠气囊救全员"));
            return;
        }
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("第七苗圃 · 白鲸壁画");
        Card.Title = TEXT("星星底下的鲸");
        Card.Body = TEXT("深蓝黑板墙上游着一头巨大的白鲸，六个孩子用六种颜色的蜡笔画了六扇圆圆的舷窗。它张开嘴的时候，肚子里是个温暖的带窗房间。右侧墙边密密麻麻刻着六个孩子三年的身高线。");
        Card.bNonBlocking = !IsWalkthroughActive();
        Card.AutoDismissSec = 8.0f;
        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("xiaosui_garden") || InteractId == TEXT("liang_garden") || InteractId == TEXT("bunks"))
    {
        if (!HasFlag(TEXT("resonance")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("苗圃内隔门");
            Card.Title = TEXT("尚未解锁内隔门");
            Card.Body = HasFlag(TEXT("nursery"))
                ? TEXT("请先在 ECLSS-07 航天生保混气台配齐安全呼吸窗，并亲手敲出「三短一长」打开苗圃内门。")
                : TEXT("请先在 ACU/12 声纹耦合器对齐两路声道，并亲手敲出「三短一长」打开苗圃内门。");
            ShowCard(Card);
            return;
        }
        if (HasFlag(TEXT("boarded")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("第七苗圃 · 避难铺位");
            Card.Title = TEXT("已经报过数了");
            Card.Body = (BoardedMode == TEXT("three"))
                ? TEXT("外圈三份着陆背带已经空了。内圈半真空隔舱的定位灯还在平稳闪烁，你已经留下了精确的搜救坐标。向东前往逃生艇坞离港。")
                : TEXT("六张小铺位都空了，小被子叠得方方正正，安全带扣回原处，整齐得像刚开学。孩子们和岑遥都已在东侧逃生艇坞等候。");
            ShowCard(Card);
            return;
        }

        if (HasFlag(TEXT("nursery")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("小穗");
            Card.Title = TEXT("那我算第几个？");
            Card.Body = FString(TEXT("苗圃气压稳稳托住了六张铺位。九岁的小穗让五个小的先挨个报完数，轮到自己，她却抬起清亮的眼睛直盯着你耳边那盏录音灯问：“刚才这只喇叭说，最后一个人已经走了。那我算第几个？”"))
                + (HasFlag(TEXT("promise"))
                    ? TEXT("你摘下耳机，让她看那盏已经熄灭的红灯。小穗轻轻吐了口气，这才认真报出：“六。”")
                    : TEXT("岑遥走过来，把录音停在自己签名的那一格。小穗凑近话筒，只轻轻报了一个数：“六。”"));

            FAftertoneDialogueChoice C1;
            C1.Id = TEXT("rollcall");
            C1.Label = TEXT("确认六名孩子到齐，护送前往逃生艇坞");
            C1.Detail = TEXT("小穗牵着走路微微偏左的阿照走在最后，解锁东侧逃生艇坞气密门。");
            C1.HotkeyHint = TEXT("1");
            Card.Choices.Add(C1);
            if (!IsWalkthroughActive())
            {
                int32 KeyNum = 2;
                if (HasFlag(TEXT("tape")))
                {
                    FAftertoneDialogueChoice Ev;
                    Ev.Id = TEXT("show_xiaosui_tape");
                    Ev.Label = HasFlag(TEXT("shown_xiaosui_tape"))
                        ? TEXT("［已回放］再给小穗听一遍三年前的笑场原带")
                        : TEXT("［回放物证］给小穗放宿舍演习原带（数到五笑场那段）");
                    Ev.Detail = TEXT("让她听听三年前自己的声音，确认大人并没有把她们抹掉。");
                    Ev.HotkeyHint = FString::FromInt(KeyNum++);
                    Card.Choices.Add(Ev);
                }
                else
                {
                    FAftertoneDialogueChoice Ev;
                    Ev.Id = TEXT("show_xiaosui_reclamp");
                    Ev.Label = bRecLampOn
                        ? TEXT("［回应］指着耳机红灯向小穗保证只记证词不泄姓名")
                        : TEXT("［出示耳机］摘下熄灭红灯的耳机递给小穗看");
                    Ev.Detail = TEXT("回应她关于“那我算第几个”的追问。");
                    Ev.HotkeyHint = FString::FromInt(KeyNum++);
                    Card.Choices.Add(Ev);
                }
            }
            ShowCard(Card);
            return;
        }

        if (HasFlag(TEXT("slingBag")))
        {
            OpenDeductionConsole();
            return;
        }

        // Well rescued Liang, but no slingBag yet -> dramatic choice!
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("梁秋");
        Card.Title = TEXT("玻璃两侧");
        Card.Body = TEXT("外圈的三个孩子（小穗、小南、晏晏）可以直接撤出去，可内圈半真空隔舱还有三个最小的孩子，没有便携气囊强行开门会立刻失压。梁秋回头看向北墙上那头白鲸，声音很稳：“你有权先带走能走的三人，但请你先看一眼他们画的东西。”");

        FAftertoneDialogueChoice C1;
        C1.Id = TEXT("search");
        C1.Label = TEXT("留下来查白鲸壁画，回去找转运气囊");
        C1.Detail = TEXT("查看北墙白鲸壁画后可折返轮班宿舍取出折叠气囊，把六个孩子全部带回去。");
        C1.HotkeyHint = TEXT("1");
        Card.Choices.Add(C1);

        FAftertoneDialogueChoice C2;
        C2.Id = TEXT("carry");
        C2.Label = TEXT("先带外圈三名孩子与梁秋立刻撤离");
        C2.Detail = TEXT("留下内圈三名孩子的精确坐标等待下轮搜救，立即解锁逃生艇坞。");
        C2.HotkeyHint = TEXT("2");
        Card.Choices.Add(C2);

        if (!IsWalkthroughActive() && HasFlag(TEXT("tape")))
        {
            FAftertoneDialogueChoice Ev;
            Ev.Id = TEXT("show_xiaosui_tape");
            Ev.Label = TEXT("［回放物证］先给小穗听宿舍演习原带里的笑声");
            Ev.Detail = TEXT("安抚紧张的孩子们，不消耗撤离选择。");
            Ev.HotkeyHint = TEXT("3");
            Card.Choices.Add(Ev);
        }

        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("door_cradle"))
    {
        if (Route == TEXT("relay"))
        {
            SetPendingSpawnTag(TEXT("from_cradle"));
            NotifyToast(TEXT("正在穿过气密隔舱，返回外环天线观景廊……"));
            OnRequestTravel.Broadcast(TEXT("/Game/Maps/L_Relay_Upper"));
            return;
        }
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("气密内门 · 逃生艇坞");
        Card.Title = TEXT("尚未完成苗圃撤离");
        Card.Body = TEXT("先在第七苗圃与小穗和梁秋完成人员清点与转移，通往逃生艇坞的东侧气密门才会滑开。");
        ShowCard(Card);
        return;
    }

    // --- M4: RELAY BRANCH (LIFT / ARCHIVE / ANTENNA) ---
    if (InteractId == TEXT("door_commons_return"))
    {
        SetPendingSpawnTag(TEXT("from_lift"));
        NotifyToast(TEXT("正在穿过气密隔舱，返回潮汐大厅……"));
        OnRequestTravel.Broadcast(TEXT("/Game/Maps/L_Act1_Wangchao"));
        return;
    }

    if (InteractId == TEXT("bus"))
    {
        OpenCircuitConsole();
        return;
    }

    if (InteractId == TEXT("manifest"))
    {
        OnRequestInspect.Broadcast(EAftertoneInspectProp::CargoManifest);
        return;
    }

    if (InteractId == TEXT("seal"))
    {
        if (!HasFlag(TEXT("circuit")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("货运升降井 · 深井封存层");
            Card.Title = TEXT("货台卡在井下");
            Card.Body = TEXT("货台与机械铜盘仍沉在井底两米深处。先修复北墙 PWR/06 配电柜升起货台，再拓取独立时间签章。");
            ShowCard(Card);
            return;
        }
        if (!IsWalkthroughActive())
        {
            // v3.1: Hands-on 3D copper seal inspection + physical graphite rubbing (flag sealed only once rubbing reaches 100%)
            OnRequestInspect.Broadcast(EAftertoneInspectProp::CopperSeal);
            return;
        }
        if (!HasFlag(TEXT("seal")))
        {
            SetFlag(TEXT("seal"));
            OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_copper_rub"));
            RecordJournal(
                TEXT("seal"),
                TEXT("独立机械签章（铜盘 00:17）"),
                TEXT("升降机每次往返都在铅铜盘边缘压下一道机械齿痕，事故当晚最后一道咬在站时 00:17。齿轮没接入站网，公司无法把母盘污蔑为事后剪辑。"));
        }
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("证物 · 铜盘机械签章");
        Card.Title = TEXT("齿轮留下的时间（00:17）");
        Card.Body = HasFlag(TEXT("broadcast"))
            ? TEXT("你仔细拓下铜盘边缘 00:17 的齿痕。齿轮从未接入站内网络，它一直记得自己真实的时间。带着这份拓片回声纹档案库，与事故母盘合验闭合证据链！")
            : TEXT("货台边缘的铜盘压着一道深深的机械齿痕，停在站时 00:17。它独立记录了当晚最后一趟货的时刻——若在声纹档案库选择公开取证，这份拓片就是铁证的第二只钟。");
        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("door_archive"))
    {
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("气密内门 · 声纹档案库");
        Card.Title = TEXT("供电未接入");
        Card.Body = TEXT("先在北墙 PWR/06 配电柜用 500V 兆欧表查出并隔离 0.2 MΩ 碳化爬电支路，再按 48V / 30A 直流功率公式减载合闸，升起封存货台即可解锁声纹档案库。");
        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("reader"))
    {
        if (HasFlag(TEXT("broadcast")) || HasFlag(TEXT("ferry")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("出站信道 · 载波已分配");
            Card.Title = HasFlag(TEXT("broadcast")) ? TEXT("信道锁定：公开事故取证") : TEXT("信道锁定：货驳潮汛号引航");
            Card.Body = HasFlag(TEXT("broadcast"))
                ? TEXT("外环剩余电容已锁定用于向十二座港口公开事故母盘。确保已从升降井拓取 00:17 铜盘签章，并在南侧母盘机合验闭合后，前往外环天线观景廊。")
                : TEXT("外环剩余电容已分配给陆禾的货驳潮汛号。在东南侧引航卷带录制“认船的歌”生成进场应答后，即可前往外环天线观景廊。");
            ShowCard(Card);
            return;
        }
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("声纹档案终端 · ARC-03");
        Card.Title = TEXT("最后一次长发射（不可逆）");
        Card.Body = TEXT("剩余外环天线电容只够一次长发射。你可以把事故母盘向十二座港口公开，证明撤离广播在疏散前 17 分钟就被提前循环；也可以把信道伪装成货运引航，让陆禾的潮汛号立刻靠站救人。");

        FAftertoneDialogueChoice C1;
        C1.Id = TEXT("broadcast");
        C1.Label = TEXT("分配信道 A · 建立公开事故取证链");
        C1.Detail = TEXT("回升降井取 00:17 机械签章并与母盘合验，经外环发报碟公诸十二座港口（可凭宿舍旧物脱敏保护孩子姓名）。");
        C1.HotkeyHint = TEXT("1");
        Card.Choices.Add(C1);

        FAftertoneDialogueChoice C2;
        C2.Id = TEXT("ferry");
        C2.Label = TEXT("分配信道 B · 为“潮汛号”伪装货运引航");
        C2.Detail = TEXT("放弃远程公开取证，在引航卷带录制进场应答，用最后载波领着陆禾的货驳立刻靠站接人。");
        C2.HotkeyHint = TEXT("2");
        Card.Choices.Add(C2);

        FAftertoneDialogueChoice C3;
        C3.Id = TEXT("laterReader");
        C3.Label = TEXT("暂不分配，先听完事故母盘与引航卷带");
        C3.Detail = TEXT("可先听南侧两台磁带机再做最终决定。");
        C3.HotkeyHint = TEXT("3");
        Card.Choices.Add(C3);

        if (!IsWalkthroughActive() && HasFullEvidenceConfrontationUnlocked())
        {
            FAftertoneDialogueChoice Fe;
            Fe.Id = TEXT("confront_full_evidence");
            Fe.Label = TEXT("★ ［全证深层质询］向 ARC-03 写入 106.6 MHz 与 4/4 矛盾核验摘要");
            Fe.Detail = TEXT("已集齐 106.6 MHz 残缺求救与全部四项 00:17 矛盾推演，将完整交叉铁证并入出站校验包。");
            Fe.HotkeyHint = TEXT("4");
            Card.Choices.Add(Fe);
        }

        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("spool"))
    {
        OnTapeSpin.Broadcast();
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_tape_reel"));
        RecordJournal(
            TEXT("turnback"),
            TEXT("掉头的那艘船"),
            TEXT("轨道碎片警报后，搜救艇答复已接收报零并转向返航。十七分钟后，另一条回线上还有孩子在说话。"));

        if (HasFlag(TEXT("broadcast")) && HasFlag(TEXT("seal")))
        {
            OpenTapeEditConsole();
            return;
        }
        if (!HasFlag(TEXT("heardMaster")))
        {
            SetFlag(TEXT("heardMaster"));
            RecordJournal(
                TEXT("heardMaster"),
                TEXT("提前十七分钟的广播"),
                TEXT("事故母盘显示“全员撤离”比现场儿童求救足足早了十七分钟，来自阿澄早年一盘带换气声的演习样带。"));
        }
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("事故母盘 · 第十七分钟");
        Card.Title = TEXT("那我们是什么？");
        Card.Body = TEXT("两只铝制磁带盘缓缓转起。你的声音念着“望潮号，全员撤离”——换气、底噪，紧接着又是完全同一口换气。搜救艇回答：“收到，返航。”十七分钟后，另一条声道里一个很小的孩子轻声问：“那我们是什么？”");
        Card.VoiceAssetPath = TEXT("/Game/Audio/Voices/buoy");
        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("reel"))
    {
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_tape_reel"));
        const bool bFreshCode = (Channel == TEXT("quiet") && !HasFlag(TEXT("deliveryCode")));
        if (bFreshCode)
        {
            SetFlag(TEXT("deliveryCode"));
            OnPlayCadence.Broadcast(TEXT("SLS"));
            RecordJournal(
                TEXT("deliveryCode"),
                TEXT("帆布袋的收货灯号（短·长·短）"),
                TEXT("引航卷带盒底的旧饭票写着轨港旧交接规程：短、长、短（· — ·）代表接驳锁就绪、可以推送气瓶。你把它抄在了手套背上，到逃生艇坞打给潮汛号。"));
        }
        if (!HasFlag(TEXT("ferry")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("货运引航卷带");
            Card.Title = bFreshCode ? TEXT("一横两头带点（· — ·）") : TEXT("登船握手音");
            Card.Body = bFreshCode
                ? TEXT("带盒底粘着一张泛黄饭票，背面画着两只接碗的手和轨港旧交接规程：短、长、短（· — ·），接驳袋可以推送。你把这组三拍抄在左手手套上。卷带上还录着历次进港的握手音。")
                : TEXT("磁带上没有写任何人的姓名，只有历次货船进港时的电子握手音。只要在北墙档案终端选择为潮汛号引航，就能把这组节奏复制到外环天线，让被隔离的船也能靠站。");
            ShowCard(Card);
            return;
        }
        if (!HasFlag(TEXT("transponder")))
        {
            SetFlag(TEXT("transponder"));
            OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_beacon_horn"));
            RecordJournal(
                TEXT("transponder"),
                TEXT("货运引航应答（认船的歌）"),
                TEXT("已从引航卷带制作潮汛号临时进场应答信标，东侧通往外环天线观景廊的气密门已解锁。"));
            NotifyToast(TEXT("已生成潮汛号进场应答！东侧外环天线观景廊已滑开"));
        }
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("潮汛号 · 陆禾");
        Card.Title = TEXT("认船的歌");
        Card.Body = ALOC(TEXT("你把卷带里的握手音通过短波复制给潮汛号。陆禾逐音低声复诵，到末尾嗓子发哑：“我女儿小穗以前把这种声音叫认船的歌。”东侧通往外环天线观景廊的登舷灯亮起绿光。"))
            + (bFreshCode ? (TEXT(" ") + ALOC(TEXT("盒底饭票上还抄到了老码头收货灯号：短、长、短（· — ·）。"))) : FString());
        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("door_antenna"))
    {
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("气密内门 · 外环天线观景廊");
        Card.Title = TEXT("出站准备未就绪");
        Card.Body = TEXT("先在声纹档案终端选择信道，并完成「铜盘签章＋母盘合验」或「引航卷带生成应答」，外环观景廊气密门才会滑开。");
        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("relay_lamp"))
    {
        if (!HasFlag(TEXT("ferry")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("270° 舷窗黄铜信号灯");
            Card.Title = TEXT("未启用潮汛号引航信道");
            Card.Body = TEXT("一盏对准窗外深空的重型黄铜遮光灯。当你在声纹档案库选择为陆禾的「潮汛号」引航时，需在此透过玻璃亲手打摩斯光码确认船长在位。");
            ShowCard(Card);
            return;
        }
        OpenMorseLampConsole();
        return;
    }

    if (InteractId == TEXT("bearing"))
    {
        if (HasFlag(TEXT("ferry")))
        {
            OpenOrbitDockConsole();
        }
        else
        {
            OpenSignalConsole();
        }
        return;
    }

    if (InteractId == TEXT("dish"))
    {
        if (!HasFlag(TEXT("broadcast")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("高增益下行发报碟");
            Card.Title = TEXT("信道已分配给货驳引航");
            Card.Body = TEXT("最后一次天线电容已锁定至东南侧潮汛号引航信标。前往东南侧信标台指挥潮汛号靠泊。");
            ShowCard(Card);
            return;
        }
        if (HasFlag(TEXT("sent")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("下行确认 · 十二次回执");
            Card.Title = TEXT("证据已送达近岸港口");
            Card.Body = TEXT("十二座近岸港口的绿色校验回执依次亮起。观景廊北侧通往逃生艇坞的气密门已经解锁，可以前往离港。");
            ShowCard(Card);
            return;
        }
        if (!HasFlag(TEXT("signed")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("外环发报碟 · 未封装母盘");
            Card.Title = TEXT("尚无校验封装带");
            Card.Body = TEXT("请先在声纹档案库 MAG/09 完成 16 秒实机走带与母盘封装，再回来发报。");
            ShowCard(Card);
            return;
        }
        if (!HasFlag(TEXT("signal")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("外环发报碟 · 载波漂移");
            Card.Title = TEXT("指向尚未锁定");
            Card.Body = TEXT("外环天线指向还未对齐真实载波。先操作观景廊中央 RF/17 双站测向仪锁定 K07，再回来发送母盘。");
            ShowCard(Card);
            return;
        }

        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("外环发报碟 · 谁能听见他们");
        Card.Title = TEXT("选择发报内容（决定最终结局）");
        const bool bCanRedact = HasFlag(TEXT("tapeRedacted")) || (HasFlag(TEXT("roster")) && HasFlag(TEXT("tape")));
        if (HasFlag(TEXT("tapeRedacted")))
        {
            Card.Body = TEXT("十二座地面回收港接收器依次点亮。你在 MAG/09 封装的脱敏复录带已精准抹去六个孩子真名、完整保留 00:17 铁证；而只读源母盘原件也仍保存在带库中。现在由你决定向外界发送哪一份。");

            FAftertoneDialogueChoice C1;
            C1.Id = TEXT("redact");
            C1.Label = TEXT("发送脱敏护童复录带 · 隐去六个孩子姓名，公开铁证时间线");
            C1.Detail = TEXT("发送已封装的 1 kHz 偏磁抹音脱敏副本保护孩子隐私，真实坐标送交封闭救援频道！（解锁结局《不公开的姓名》）");
            C1.HotkeyHint = TEXT("1");
            Card.Choices.Add(C1);

            FAftertoneDialogueChoice C2;
            C2.Id = TEXT("public");
            C2.Label = TEXT("改发只读源母盘完整原件 · 一字不删发往十二座回收港");
            C2.Detail = TEXT("放弃脱敏副本，直接转发未删节只读源母盘，六名儿童的声纹与姓名也将进入公开记录。（解锁结局《一段不可撤回的录音》）");
            C2.HotkeyHint = TEXT("2");
            Card.Choices.Add(C2);
        }
        else if (bCanRedact)
        {
            Card.Body = TEXT("十二座地面接收器依次点亮。母盘里还留着孩子们拉长了尾音的真名。你同时持有轮班宿舍的「身高册」与「演习原带」，可在此精准抽掉六个姓名并保住完整铁证时间线，或直接公开原件。");

            FAftertoneDialogueChoice C1;
            C1.Id = TEXT("redact");
            C1.Label = TEXT("脱敏发送 · 隐去六个孩子名字，公开铁证时间线");
            C1.Detail = TEXT("借助身高册与独立报时轨保护孩子隐私，坐标送交封闭救援频道！（解锁结局《不公开的姓名》）");
            C1.HotkeyHint = TEXT("1");
            Card.Choices.Add(C1);

            FAftertoneDialogueChoice C2;
            C2.Id = TEXT("public");
            C2.Label = TEXT("公开完整母盘 · 一字不删发往十二座回收港");
            C2.Detail = TEXT("全部回收港立即收到未删节原件，六名儿童的声纹与姓名也将进入公开记录。（解锁结局《一段不可撤回的录音》）");
            C2.HotkeyHint = TEXT("2");
            Card.Choices.Add(C2);
        }
        else
        {
            Card.Body = TEXT("十二座地面接收器依次点亮。你在 MAG/09 封装的是未删节完整母盘，里面留着孩子们拉长了尾音的真名。若想在不破坏铁证的前提下隐去孩子姓名，可折返轮班宿舍取「身高册」与「演习原带」作为精确脱敏依据。");

            FAftertoneDialogueChoice C1;
            C1.Id = TEXT("public");
            C1.Label = TEXT("公开完整母盘 · 发往十二座回收港");
            C1.Detail = TEXT("所有回收港立即收到未删节原件，六名儿童的声纹也会进入公开记录。（解锁结局《一段不可撤回的录音》）");
            C1.HotkeyHint = TEXT("1");
            Card.Choices.Add(C1);

            FAftertoneDialogueChoice C2;
            C2.Id = TEXT("seek");
            C2.Label = TEXT("暂缓发报 · 回站内轮班宿舍寻找脱敏旧物");
            C2.Detail = TEXT("发射窗口为你保留！沿档案库→升降井→大厅回轮班宿舍取「身高册」与「演习原带」即可解锁匿名脱敏。");
            C2.HotkeyHint = TEXT("2");
            Card.Choices.Add(C2);
        }
        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("beacon"))
    {
        if (!HasFlag(TEXT("ferry")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("货运引航信标");
            Card.Title = TEXT("信道已分配给事故取证");
            Card.Body = TEXT("最后一次天线电容已锁定至东北侧下行发报碟。前往东北侧发报碟向地面公开母盘。");
            ShowCard(Card);
            return;
        }
        if (HasFlag(TEXT("sent")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("潮汛号 · 收到");
            Card.Title = TEXT("这一班我们接");
            Card.Body = TEXT("窗外货驳“潮汛号”已经调整姿态朝指定舷口滑去。“已经看见你点的引航灯了。阿澄，你回自己逃生艇上去，这一班我们接。”北侧通往逃生艇坞的气密门已解锁。");
            ShowCard(Card);
            return;
        }
        if (!HasFlag(TEXT("transponder")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("引航信标 · 缺少进场应答");
            Card.Title = TEXT("尚未录制潮汛号握手音");
            Card.Body = TEXT("请先在声纹档案库东南侧引航卷带录制“认船的歌”生成潮汛号临时进场应答。");
            ShowCard(Card);
            return;
        }
        if (!HasFlag(TEXT("signal")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("引航信标 · 需要轨道同步");
            Card.Title = TEXT("货驳尚未进入对接窗口");
            Card.Body = HasFlag(TEXT("morse_ok"))
                ? TEXT("先在观景廊中央操作 CX-NAV 近距 LVLH 轨道交会台将潮汛号导引至 ±25 m / < 0.2 m/s 靠泊门，陆禾才能安全贴靠指定舷口。")
                : TEXT("先在窗边用黄铜光信号灯打出 R（· — ·）确认陆禾在位，再操作中央 CX-NAV 近距 LVLH 轨道交会台同步靠泊。");
            ShowCard(Card);
            return;
        }

        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("潮汛号 · 陆禾");
        Card.Title = TEXT("左舷还是右舷（决定最终结局）");
        Card.Body = TEXT("窗外 270° 星空下，潮汛号的绿灯越来越亮，陆禾的声音透过短波传来：“苗圃在外轴，我能把门对到六个孩子的铺位——我女儿小穗也在里面。检修井在另一头，那里梁老师和两名轮机员的呼吸器已经报警。我飞过其中一个，轨道就会带我离开另一个。”她停了三秒，把最后一句交给你。");

        FAftertoneDialogueChoice C1;
        C1.Id = TEXT("nurseryAim");
        C1.Label = TEXT("点亮左舷引航灯 · 把潮汛号引向第七苗圃");
        C1.Detail = TEXT("直接接走全部六名儿童（含小穗）；检修井三人等待下一班救援。（解锁结局《坐标里的春天》）");
        C1.HotkeyHint = TEXT("1");
        Card.Choices.Add(C1);

        FAftertoneDialogueChoice C2;
        C2.Id = TEXT("wellAim");
        C2.Label = TEXT("点亮右舷引航灯 · 把潮汛号引向检修井");
        C2.Detail = TEXT("直接接走梁秋与老严等两名轮机员，并将苗圃精确坐标交下一班船。（解锁结局《黑水上方的灯》）");
        C2.HotkeyHint = TEXT("2");
        Card.Choices.Add(C2);

        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("door_cradle_relay"))
    {
        if (!HasFlag(TEXT("sent")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("气密内门 · 逃生艇坞");
            Card.Title = TEXT("外环任务尚未完成");
            Card.Body = HasFlag(TEXT("ferry"))
                ? TEXT("先在外环观景廊完成窗边摩斯应答、CX-NAV 近距 LVLH 交会与引航靠泊指定，这道通往逃生艇坞的气密门就会转绿解锁。")
                : TEXT("先在外环天线观景廊完成 RF/17 双站测向与母盘最终发报，这道通往逃生艇坞的气密门就会转绿解锁。");
            ShowCard(Card);
            return;
        }
        SetPendingSpawnTag(TEXT("from_antenna"));
        NotifyToast(TEXT("正在穿过外环通道，前往逃生艇坞 BAY-09……"));
        OnRequestTravel.Broadcast(TEXT("/Game/Maps/L_Medical_Lower"));
        return;
    }

    // --- M3: CRADLE (逃生艇坞) ---
    if (InteractId == TEXT("seats"))
    {
        if (Channel == TEXT("official") && HasFlag(TEXT("correctionCopy")) && !HasFlag(TEXT("countersigned")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("乘员核对单 · 第二个签名");
            Card.Title = TEXT("港务复搜更正单");
            Card.Body = BuildPeopleSummary() + TEXT(" ") + ALOC(TEXT("压在底下的港务台复搜更正单上，第一栏已经签着陆禾的名字，旁边那格还空着。你把 00:17 蓝纸底联压在桌上，连当年“全员撤离”那口换气声也一起认领下来，港务台才有两名在场人作保立刻派复搜船。"));

            FAftertoneDialogueChoice C1;
            C1.Id = TEXT("countersign");
            C1.Label = TEXT("落笔签下「阿澄」· 要求港务台立刻派出复搜船");
            C1.Detail = TEXT("提交 00:17 蓝纸底联与联签单。你和陆禾都将留下接受港务问询。");
            C1.HotkeyHint = TEXT("1");
            Card.Choices.Add(C1);

            FAftertoneDialogueChoice C2;
            C2.Id = TEXT("holdCorrection");
            C2.Label = TEXT("先把笔留在原处，稍后再签");
            C2.Detail = TEXT("暂缓联签，仍可随时回来签字或直接离港。");
            C2.HotkeyHint = TEXT("2");
            Card.Choices.Add(C2);

            ShowCard(Card);
            return;
        }
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("逃生艇乘员舱 · 核对单");
        Card.Title = HasFlag(TEXT("countersigned")) ? TEXT("复搜联签已送出") : TEXT("谁坐在这里");
        Card.Body = BuildPeopleSummary() + TEXT(" ")
            + (HasFlag(TEXT("countersigned")) ? ALOC(TEXT("港务复搜更正单已附着陆禾与阿澄的联签发出。")) : ALOC(TEXT("所有着陆背带均已扣紧，可随时前往东侧 POD-04 终端确认离港。")));
        Card.bNonBlocking = !IsWalkthroughActive();
        Card.AutoDismissSec = 7.5f;
        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("porthole"))
    {
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("艇坞南舷窗");
        Card.Title = TEXT("退潮");
        Card.Body = (Route == TEXT("medical"))
            ? TEXT("从这扇宽舷窗望出去，望潮号的外环骨架并不比你的手掌宽多少。下方 420 公里处，白色的云带正沿着蔚蓝东海缓慢旋转。第七苗圃的灯一盏一盏熄下去，每灭一盏，就有一只小鞋踩上了逃生艇坞的甲板。")
            : TEXT("从这扇宽舷窗能看见你刚刚走过的 270° 外环天线观景廊。最后一盏工作灯闪了三下，隔着真空，远处另一盏灯也轻轻回闪了三下。");
        Card.bNonBlocking = !IsWalkthroughActive();
        Card.AutoDismissSec = 8.5f;
        ShowCard(Card);
        return;
    }

    if (InteractId == TEXT("lamp"))
    {
        if (Channel != TEXT("quiet"))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("舷侧信号灯 · SIG/10");
            Card.Title = TEXT("未启用私船接货频道");
            Card.Body = TEXT("一盏厚重的黄铜遮光信号灯对准窗外深空。只有在大厅短波台选择了“留在船间私线”，让陆禾的潮汛号吊送应急蓝气瓶时，才需要用它打收货灯号。");
            ShowCard(Card);
            return;
        }
        if (!HasFlag(TEXT("deliveryCode")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("舷侧信号灯 · 等的是哪一种灯");
            Card.Title = TEXT("缺少收货灯号");
            if (Route == TEXT("medical") && HasFlag(TEXT("nursery")))
            {
                Card.Body = TEXT("隔着厚舷窗，你看得见潮汛号外舷转运臂上绑着两只蓝色应急呼吸瓶。但泵房主隔门已因失压防爆焊死、通风管仅能单向落入苗圃，已无法折返泵房听取老严的收货灯号，只能直接操作 POD-04 离港。");
            }
            else if (Route == TEXT("relay"))
            {
                Card.Body = TEXT("隔着厚舷窗，你看得见潮汛号外舷转运臂上绑着旧帆布转运袋，里面装着两只蓝色应急呼吸瓶。收货码还没拿到——回声纹档案库翻看引航卷带盒底的旧饭票，抄下轨港三拍收货灯号！");
            }
            else
            {
                Card.Body = TEXT("隔着厚舷窗，你看得见潮汛号外舷转运臂上绑着旧帆布转运袋，里面装着两只蓝色应急呼吸瓶。收货码还没拿到——回潮汐泵房南侧贴近回压管，听外轴上层老严敲出的三拍旧灯号！");
            }
            ShowCard(Card);
            return;
        }
        OpenLampConsole();
        return;
    }

    if (InteractId == TEXT("launch"))
    {
        if (Route == TEXT("medical") && !HasFlag(TEXT("boarded")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("逃生艇 POD-04 · 撤离未就绪");
            Card.Title = TEXT("尚未完成第七苗圃撤离清点");
            Card.Body = TEXT("请先在第七苗圃完成生保解锁与人员清点登艇，再启动逃生艇离港程序。");
            ShowCard(Card);
            return;
        }
        if (Route == TEXT("relay") && !HasFlag(TEXT("sent")))
        {
            FAftertoneDialogueCard Card;
            Card.Speaker = TEXT("逃生艇 POD-04 · 外环任务未完成");
            Card.Title = TEXT("尚未完成外环发报或引航");
            Card.Body = TEXT("请先在外环天线观景廊完成最终发报或潮汛号靠泊引航，再启动逃生艇离港程序。");
            ShowCard(Card);
            return;
        }
        FAftertoneDialogueCard Card;
        Card.Speaker = TEXT("逃生艇 POD-04 · 最后一次清点");
        Card.Title = TEXT("确认离港程序");
        Card.Body = BuildPeopleSummary() + TEXT(" ") + ALOC(TEXT("封闭气密舱门脱离望潮号后，本航次即告结束，进入归港短片与东海回收港抵达档案。"));

        FAftertoneDialogueChoice C1;
        C1.Id = TEXT("depart");
        C1.Label = TEXT("封闭舱门 · 确认脱离望潮号返航");
        C1.Detail = TEXT("播放本路线归港短片，并查看东海回收港最终抵达点名与余波。");
        C1.HotkeyHint = TEXT("1");
        Card.Choices.Add(C1);

        FAftertoneDialogueChoice C2;
        C2.Id = TEXT("stay");
        C2.Label = TEXT("再留一会儿（保持舱门开放）");
        C2.Detail = TEXT("乘员在艇坞安静等候，你可以检查舷侧信号灯、联签单或返回已开放舱室。");
        C2.HotkeyHint = TEXT("2");
        Card.Choices.Add(C2);

        ShowCard(Card);
        return;
    }
}

void UAftertoneStorySubsystem::SelectChoice(FName ChoiceId)
{
    if (!ActiveDialogue.bActive)
    {
        return;
    }

    bool bValid = false;
    for (const FAftertoneDialogueChoice& Opt : ActiveDialogue.Choices)
    {
        if (Opt.Id == ChoiceId)
        {
            bValid = true;
            break;
        }
    }
    if (!bValid) return;

    ExecuteChoiceLogic(ChoiceId);
}

void UAftertoneStorySubsystem::CommitArmedDecision(FName ChoiceId)
{
    if (ChoiceId.IsNone()) return;
    ExecuteChoiceLogic(ChoiceId);
}

void UAftertoneStorySubsystem::ExecuteChoiceLogic(FName ChoiceId)
{
    if (ChoiceId == TEXT("close_talk"))
    {
        DismissDialogue(true);
        return;
    }
    if (ChoiceId == TEXT("confront_full_evidence"))
    {
        SetFlag(TEXT("full_evidence_confronted"));
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/SFX/sfx_duplex_lock"));
        RecordJournal(
            TEXT("full_evidence_confronted"),
            TEXT("★ 全证深层质询 · 00:17 完整闭环"),
            TEXT("你结合 106.6 MHz 残缺求救波与四项 00:17 矛盾推演，完整还原了三年前报零重播、十七分钟物资缺口、温控名义续氧与折叠气囊密藏的全部链条。"));
        FAftertoneDialogueCard Reply;
        if (CurrentRoom == TEXT("clinic"))
        {
            Reply.Speaker = TEXT("岑遥 · 全证核验回响");
            Reply.Title = TEXT("这十七分钟终于接上了");
            Reply.Body = TEXT("岑遥听完 106.6 MHz 那句“请不要报零”，指尖发凉却长长舒了口气：“阿澄，你把四块断掉的证词全拼齐了——连我自己都没敢把 00:17 蓝纸、身高册和广播换气声摆在同一张桌上。现在无论哪艘船接我们回港，都没人能再说望潮号是一座空站。”");
            Reply.VoiceAssetPath = TEXT("/Game/Audio/Voices/testimony");
            Reply.FaceClipName = TEXT("testimony");
        }
        else if (CurrentRoom == TEXT("pumps") || CurrentRoom == TEXT("garden"))
        {
            Reply.Speaker = TEXT("梁秋 · 全证核验回响");
            Reply.Title = TEXT("那句求救没掉进真空里");
            Reply.Body = TEXT("梁秋听见收音机 106.6 MHz 里自己当年颤抖的声音，眼圈一下子红了：“那晚 00:17 发完最后一句，无线电就哑了。我还以为那句话永远漂在轨道外面，原来你一格一格把频率拧出来了，还把四个人的谎话全对上了账。”");
            Reply.VoiceAssetPath = TEXT("/Game/Audio/M3/Voices/shoes");
        }
        else if (CurrentRoom == TEXT("archive"))
        {
            Reply.Speaker = TEXT("ARC-03 档案校验台 · ★ 全证核验写入");
            Reply.Title = TEXT("00:17 交叉证据包已封装");
            Reply.Body = TEXT("终端指示灯转为澄明金色。106.6 MHz 苗圃残缺求救波、COM/02 换气声纹叠合记录、+6 转乘暗戳、蓝纸底联、温控单与白鲸壁画坐标已全部写入校验头——抵达回收港后，本航次将授予「★ 全证核验」封存章。");
        }
        else
        {
            Reply.Speaker = TEXT("潮汛号短波 · 陆禾沉默良久");
            Reply.Title = TEXT("我按下的重播，藏不住十七分钟");
            Reply.Body = TEXT("听筒里只剩轨道白噪和陆禾压低的抽气声。过了很久她才开口：“106.6 MHz 那声‘不要报零’……是我切进公开频段前删掉的最后三秒。阿澄，你把四笔旧账全查清了。等回港那天，我跟你一起坐在调查席上，一字不漏地认。”");
        }
        Reply.bNonBlocking = true;
        Reply.AutoDismissSec = 10.5f;
        ShowCard(Reply);
        return;
    }
    // --- Phase 1C S4: NPC Evidence & Acoustic Echo Presentation Reactions ---
    if (ChoiceId == TEXT("show_cen_pass"))
    {
        SetFlag(TEXT("shown_cen_pass"));
        RecordJournal(TEXT("shown_cen_pass"), TEXT("岑遥看见了那个“你”字"), TEXT("你在诊疗室把压平胶带的旧工牌举到岑遥面前。她轻声承认：“那天以为再没人会来接班，才把‘临时’贴掉，只留了最后一个‘你’。”"));
        FAftertoneDialogueCard Reply;
        Reply.Speaker = TEXT("岑遥");
        Reply.Title = TEXT("末班到港，叫我接你");
        Reply.Body = TEXT("岑遥的指尖轻轻碰过压平的胶带边缘，眼角微微松下来：“那天以为再没人会来接班，才顺手把‘临时’盖掉。阿澄，这三年我睡在冷眠舱里，每次循环泵响，都当成是回收艇靠泊的撞锁声。”");
        Reply.VoiceAssetPath = TEXT("/Game/Audio/Voices/confide");
        Reply.FaceClipName = TEXT("confide");
        Reply.bNonBlocking = true;
        Reply.AutoDismissSec = 9.0f;
        ShowCard(Reply);
        return;
    }
    if (ChoiceId == TEXT("show_cen_chart"))
    {
        SetFlag(TEXT("shown_cen_chart"));
        RecordJournal(TEXT("shown_cen_chart"), TEXT("梁秋微颤的左手笔迹"), TEXT("岑遥认出 00:17 蓝纸底联上梁秋左手签名的轻笔，提醒你她左手旧伤在冷水中根本握不住裸钢缆，救她时务必去黄把手救生柜取双锁牵引绳。"));
        FAftertoneDialogueCard Reply;
        Reply.Speaker = TEXT("岑遥");
        Reply.Title = TEXT("最后一笔太轻了");
        Reply.Body = TEXT("岑遥盯着蓝纸压痕里那道极轻的收笔，神色一紧：“这是梁秋用左手签的。她三年前护着孩子挡砸下来的药箱伤了左手虎口，一沾冷水就握不住裸钢缆——如果她在井下，黄把手救生柜里那根缠了防滑带的双锁牵引绳一定要带给她。”");
        Reply.VoiceAssetPath = TEXT("/Game/Audio/Voices/line");
        Reply.FaceClipName = TEXT("line");
        Reply.bNonBlocking = true;
        Reply.AutoDismissSec = 9.5f;
        ShowCard(Reply);
        return;
    }
    if (ChoiceId == TEXT("show_cen_echo"))
    {
        SetFlag(TEXT("shown_cen_echo"));
        FAftertoneDialogueCard Reply;
        Reply.Speaker = TEXT("岑遥");
        Reply.Title = TEXT("三年的低频回响");
        Reply.Body = TEXT("岑遥侧耳听完耳机里传出的船体共振，轻轻叹气：“太阳翼和离心环撑了三十六个月。每次轨控自动抬轨，整条走廊都会那样哼一声——梁秋就趁那时候带孩子们在墙上画一道新身高线，告诉他们船还在往前走。”");
        Reply.VoiceAssetPath = TEXT("/Game/Audio/Voices/testimony");
        Reply.FaceClipName = TEXT("testimony");
        Reply.bNonBlocking = true;
        Reply.AutoDismissSec = 9.0f;
        ShowCard(Reply);
        return;
    }
    if (ChoiceId == TEXT("show_liang_line"))
    {
        SetFlag(TEXT("shown_liang_line"));
        FAftertoneDialogueCard Reply;
        Reply.Speaker = TEXT("梁秋");
        Reply.Title = TEXT("阿照总松开的鞋带");
        Reply.Body = TEXT("梁秋看着绳扣上自己写的字，忍不住笑了：“那是给孩子们练打结用的。最小的阿照总把鞋带系成死扣，走两步又偏着往左晃。这回靠着这根绳子爬上来，算那六个小家伙隔着墙拉了我一把。”");
        Reply.VoiceAssetPath = TEXT("/Game/Audio/M3/Voices/shoes");
        Reply.bNonBlocking = true;
        Reply.AutoDismissSec = 8.5f;
        ShowCard(Reply);
        return;
    }
    if (ChoiceId == TEXT("show_liang_roster"))
    {
        SetFlag(TEXT("shown_liang_roster"));
        RecordJournal(TEXT("shown_liang_roster"), TEXT("梁秋亲口点名六人习性"), TEXT("梁秋指着身高册逐一叮嘱：穿姜黄长袖最高的是大姐头小穗，草绿卫衣配砖红毛线帽的是内圈的豆子，蓝白条纹配深蓝帽、走路偏左最小的是阿照——他怕黑，绝不能单独进气囊。"));
        FAftertoneDialogueCard Reply;
        Reply.Speaker = TEXT("梁秋");
        Reply.Title = TEXT("门框上的六个孩子");
        Reply.Body = TEXT("“七十二厘米那道是阿照刚来时画的，现在穿着蓝白条纹配深蓝帽，走路还有点偏左，最怕一个人待在黑里。小穗最高，穿着姜黄长袖替我管着队伍；豆子爱戴那顶砖红毛线帽配草绿卫衣，藏在内圈呢。好在这三年赶上太阳活动极小平静期，苗圃外侧又紧贴着双层饮用水箱夹层挡辐射，六个孩子一直平平安安的。”");
        Reply.VoiceAssetPath = TEXT("/Game/Audio/M3/Voices/nursery");
        Reply.bNonBlocking = true;
        Reply.AutoDismissSec = 10.0f;
        ShowCard(Reply);
        return;
    }
    if (ChoiceId == TEXT("show_liang_luhe"))
    {
        SetFlag(TEXT("shown_liang_luhe"));
        FAftertoneDialogueCard Reply;
        Reply.Speaker = TEXT("梁秋");
        Reply.Title = TEXT("她也是想接孩子回家");
        Reply.Body = TEXT("梁秋沉默了两秒，把湿袖口往上挽了挽：“别怪小穗她妈。那晚港务说没床位的孩子要分开转去临时收容点，陆禾急疯了才放了你的旧演习带想拖两小时……她没想到外面听见报零真就掉头了。能听见她还在窗外等，小穗一定高兴坏了。”");
        Reply.bNonBlocking = true;
        Reply.AutoDismissSec = 9.5f;
        ShowCard(Reply);
        return;
    }
    if (ChoiceId == TEXT("show_xiaosui_tape"))
    {
        SetFlag(TEXT("shown_xiaosui_tape"));
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_tape_reel"));
        FAftertoneDialogueCard Reply;
        Reply.Speaker = TEXT("小穗");
        Reply.Title = TEXT("原来你也留着没擦掉");
        Reply.Body = TEXT("耳机里响起三年前一个脆生生数到五就笑场的小声音。小穗愣了一下，紧绷的肩膀慢慢垂下来，眼圈微微发红：“那时候我才六岁……梁老师说大人们总爱把不对的地方重录。原来你也留着没擦掉。”");
        Reply.bNonBlocking = true;
        Reply.AutoDismissSec = 8.5f;
        ShowCard(Reply);
        return;
    }
    if (ChoiceId == TEXT("show_xiaosui_reclamp"))
    {
        SetFlag(TEXT("shown_xiaosui_reclamp"));
        FAftertoneDialogueCard Reply;
        Reply.Speaker = TEXT("小穗");
        Reply.Title = TEXT("第六个");
        Reply.Body = bRecLampOn
            ? TEXT("你指了指耳机上亮着的红灯，认真告诉她只留下大人的署名责任、不把六个名字交给外面。小穗看了你两秒，轻轻点头：“好。那我算第六个。走吧，阿照拉着我呢。”")
            : TEXT("你摘下耳机递到她手心里，那盏小红灯干干净净地暗着。小穗长长吐出一口气，回头牵住阿照的小手：“我知道了，你和梁老师一样，不会把我们写成六箱货。”");
        Reply.bNonBlocking = true;
        Reply.AutoDismissSec = 8.5f;
        ShowCard(Reply);
        return;
    }
    if (ChoiceId == TEXT("show_luhe_evidence"))
    {
        SetFlag(TEXT("shown_luhe_evidence"));
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_tape_reel"));
        FAftertoneDialogueCard Reply;
        Reply.Speaker = TEXT("潮汛号 · 陆禾");
        Reply.Title = TEXT("数到五就笑");
        Reply.Body = TEXT("短波那头传来一阵压低的抽气，过了三秒陆禾哑着嗓子笑了一声：“小穗小时候每次数数到五就自己笑场……身高册上都长到一百二十八厘米了？阿澄，求你把她们带出来，剩下的账我进港自己认。”");
        Reply.bNonBlocking = true;
        Reply.AutoDismissSec = 9.0f;
        ShowCard(Reply);
        return;
    }
    if (ChoiceId == TEXT("show_luhe_echo"))
    {
        SetFlag(TEXT("shown_luhe_echo"));
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/SFX/sfx_hull_knock_sssl"));
        FAftertoneDialogueCard Reply;
        Reply.Speaker = TEXT("潮汛号 · 陆禾");
        Reply.Title = TEXT("三短一长");
        Reply.Body = TEXT("听筒里清清楚楚传过三短一长的金属回响。陆禾的呼吸一下子稳了下来：“她们还记着梁老师教的拍子……阿澄，潮汛号的外舷灯一直亮着，不管你走哪条路，我都在窗外看着你。”");
        Reply.bNonBlocking = true;
        Reply.AutoDismissSec = 8.5f;
        ShowCard(Reply);
        return;
    }
    // --- v3.1: Sharp contradiction cross-examination lines unlocked by the [Tab] 00:17 deduction board ---
    if (ChoiceId == TEXT("ask_luhe_replay"))
    {
        SetFlag(TEXT("asked_luhe_replay"));
        ShowFloatingNote(TEXT("潮汛号 · 陆禾"), TEXT("那盘带是我按的"),
            TEXT("短波那头沉默了很久。“……对。活人回线一直在响，是我把你三年前录的演习报零接进了公共频道。我只想拖两个小时，等床位批下来——我没想到搜救艇听见就掉头了。那口重复的换气声，是你的。”"), 10.0f);
        return;
    }
    if (ChoiceId == TEXT("ask_luhe_gap"))
    {
        SetFlag(TEXT("asked_luhe_gap"));
        ShowFloatingNote(TEXT("潮汛号 · 陆禾"), TEXT("空白的十七分钟"),
            TEXT("“报零之后港务台关了录音。货运组在 00:17 还签了六份儿童面罩的转乘单，第二天就被人从公告板上擕走了。官方日志里那十七分钟是空的——可铜盘和蓝纸不会忘。”"), 10.0f);
        return;
    }
    if (ChoiceId == TEXT("ask_cen_oxygen"))
    {
        SetFlag(TEXT("asked_cen_oxygen"));
        ShowFloatingNote(TEXT("岑遥"), TEXT("温控货六箱"),
            TEXT("岑遥把病历夹轻轻合上：“家属床位被撤之后，只有货物还能领生活氧。我就把六个孩子登记成‘温控货六箱’，每月从货运续一次氧。夜灯那一栏是给阿照的……门框上长高的六道线，就是这三年我瞒下来的证据。”"), 10.5f);
        return;
    }
    if (ChoiceId == TEXT("ask_liang_sling"))
    {
        SetFlag(TEXT("asked_liang_sling"));
        ShowFloatingNote(TEXT("梁秋"), TEXT("鲸肚子下面"),
            TEXT("梁秋愈然笑了一下：“那是孩子们藏宝贝的暗号。宿舍工具柜最底下一层，压着小穗贴的白鲸贴纸，两具折叠气囊就在鲸肚子下面。去拿吧，内圈那三个小的就靠它了。”"), 10.0f);
        return;
    }

    if (ChoiceId == TEXT("patchBuoy"))
    {
        ActiveDialogue = FAftertoneDialogueCard();
        OpenDuplexConsole();
        return;
    }
    if (ChoiceId == TEXT("leaveWave") || ChoiceId == TEXT("laterChannel") || ChoiceId == TEXT("laterPower") ||
        ChoiceId == TEXT("laterDiverter") || ChoiceId == TEXT("holdCorrection") || ChoiceId == TEXT("stay") ||
        ChoiceId == TEXT("laterReader"))
    {
        ActiveDialogue = FAftertoneDialogueCard();
        NotifyToast(TEXT("已暂缓抉择，可随时回来决定"));
        OnStateChanged.Broadcast();
        return;
    }
    if (ChoiceId == TEXT("officialChannel") || ChoiceId == TEXT("quietChannel"))
    {
        const bool bOfficial = (ChoiceId == TEXT("officialChannel"));
        Channel = bOfficial ? TEXT("official") : TEXT("quiet");
        RecordJournal(
            ChoiceId,
            bOfficial ? TEXT("让陆禾实名更正") : TEXT("把应急气瓶交给私船"),
            bOfficial
                ? TEXT("陆禾在港务台面前实名撤回了假报零。诊疗室病历夹与货运升降井载重票各存有一份当晚 00:17 的交接底联，带着任意一份回艇坞联签即可派复搜艇。")
                : TEXT("陆禾把货驳外舷转运臂上的两只应急呼吸蓝瓶备妥锁定，等你拿到轨港旧收货灯号就立刻沿磁吸索道推给仍在等待的人。"));

        if (bOfficial)
        {
            ReconcileCorrectionCopy(false);
        }

        FAftertoneDialogueCard Reply;
        if (bOfficial)
        {
            Reply.Speaker = TEXT("港务台 · 值班员");
            Reply.Title = TEXT("别挂电话");
            Reply.Body = TEXT("耳机里多了一个人。值班员听陆禾说完，椅子响了一下。“别挂。我把船叫醒。你们找一张当晚还在舱内交货的底联，医疗、货运两边各存了一份。离港时在乘员单上签字，我才能下令出航。”");
            Reply.VoiceAssetPath = TEXT("/Game/Audio/Voices/port_witness");
        }
        else
        {
            Reply.Speaker = TEXT("潮汛号 · 陆禾");
            Reply.Title = TEXT("两只蓝瓶");
            Reply.Body = TEXT("窗外货驳外舷转运臂伸出并锁定两只标着“应急呼吸”的蓝瓶。“行。我的备用气够装两瓶。上回我让人走了。这回有人接住这两瓶，我才走。你替我讨个收货灯号，艇坞那头看得见我。”");
            Reply.VoiceAssetPath = TEXT("/Game/Audio/Voices/lu_cargo");
        }
        ShowCard(Reply);
        return;
    }
    if (ChoiceId == TEXT("medical") || ChoiceId == TEXT("relay"))
    {
        Route = ChoiceId;
        UnlockPlatformAchievement(TEXT("ACH_SINGLE_CELL_CHOICE"));
        const bool bMed = (ChoiceId == TEXT("medical"));
        RecordJournal(
            TEXT("power"),
            bMed ? TEXT("电芯交给活人") : TEXT("一条通往站外的路"),
            bMed
                ? TEXT("已为低温诊疗室 C-07 供电。岑遥可唤醒，货运升降井永久离线。")
                : TEXT("电芯焊死在货运升降井回路。冷眠者保持休眠，声纹档案库与外环天线成为唯一出路。"));

        FAftertoneDialogueCard Reply;
        Reply.Speaker = bMed ? TEXT("诊疗室回线 · A 路") : TEXT("货运回线 · B 路");
        Reply.Title = bMed ? TEXT("复温已开始") : TEXT("升降机已解锁");
        Reply.Body = bMed
            ? TEXT("电芯咬住触点，保险片闪出一道亮白弧光后永久烧结。绿色线缆顺着甲板亮起，东南侧低温诊疗室门锁弹开——一串间隔很长的心跳从回线里传来。有人还活着。")
            : TEXT("电芯触点烧结成一块亮白的锡。东北侧货运升降井门灯转绿，井下传来重锤松脱的金属回声。诊疗室的维持功率只够让冷眠者继续沉睡。");
        ShowCard(Reply);
        OnMajorDecision.Broadcast(ChoiceId);
        NotifyToast(bMed ? TEXT("低温诊疗室气密门已解锁！") : TEXT("货运升降井气密门已解锁！"));
        return;
    }
    if (ChoiceId == TEXT("promise"))
    {
        bRecLampOn = false;
        SetFlag(TEXT("promise"));
        SetFlag(TEXT("cen"));
        RecordJournal(
            TEXT("promise"),
            TEXT("你关掉了录音灯"),
            TEXT("岑遥把六个孩子的去向托付给你，你亲手熄灭耳机红灯，答应在救援中守住他们的身份。"));

        FAftertoneDialogueCard Reply;
        Reply.Speaker = TEXT("岑遥");
        Reply.Title = TEXT("红灯熄灭");
        Reply.Body = TEXT("“灭了……谢谢。他们在第七苗圃。从泵房走。看见地上的白线，别踩啊。小穗画的，她说那是河。”");
        Reply.VoiceAssetPath = TEXT("/Game/Audio/Voices/promise");
        Reply.FaceClipName = TEXT("promise");
        ShowCard(Reply);
        OnMajorDecision.Broadcast(ChoiceId);
        NotifyToast(TEXT("泵房气密门锁已解除"));
        return;
    }
    if (ChoiceId == TEXT("record"))
    {
        bRecLampOn = true;
        SetFlag(TEXT("record"));
        SetFlag(TEXT("cen"));
        RecordJournal(
            TEXT("record"),
            TEXT("工程师的署名证词"),
            TEXT("岑遥自愿留下署名证词承担改名单的责任，同时留下可用于回宿舍签领折叠气囊的留声签名。"));

        FAftertoneDialogueCard Reply;
        Reply.Speaker = TEXT("岑遥");
        Reply.Title = TEXT("岑遥的署名");
        Reply.Body = TEXT("“开着吧。我叫岑遥，望潮号的轮机工程师。名单是我改的。要签字，找我。孩子的名字，别录。走，泵房那边能过去。”");
        Reply.VoiceAssetPath = TEXT("/Game/Audio/Voices/record");
        Reply.FaceClipName = TEXT("record");
        ShowCard(Reply);
        OnMajorDecision.Broadcast(ChoiceId);
        NotifyToast(TEXT("泵房气密门锁已解除"));
        return;
    }
    if (ChoiceId == TEXT("well") || ChoiceId == TEXT("nursery"))
    {
        const bool bWell = (ChoiceId == TEXT("well"));
        SetFlag(ChoiceId);
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_diverter_vent"));
        RecordJournal(
            ChoiceId,
            bWell ? TEXT("保住检修井") : TEXT("给第七苗圃保压"),
            bWell
                ? TEXT("内井口恢复保压。梁秋需要低温诊疗室黄把手救生柜里的双锁牵引绳；苗圃内圈将暂时失去转运气压。")
                : TEXT("应急富氧全量切往第七苗圃，但泵房侧失压触发主隔门防爆焊死，须钻入东北角上层维修通风管绕行苗圃；检修内井气柱排空，梁秋切断了回流。"));

        FAftertoneDialogueCard Reply;
        Reply.Speaker = TEXT("梁秋");
        if (bWell)
        {
            Reply.Title = TEXT("我拿不到扣子");
            Reply.Body = TEXT("高压气流冲入井道，管道深处传来一声长长的吸气。“我还能撑住。别顺缆绳滑下来。”耳机里岑遥提醒你回低温诊疗室——黄把手救生柜里挂着那根给梁秋准备的双锁牵引绳。");
            Reply.VoiceAssetPath = TEXT("/Game/Audio/M3/Voices/well");
        }
        else
        {
            bDepressurizeActive = true;
            DepressurizeTimer = 90.0f;
            Reply.Title = TEXT("主门失压锁死 · 走上层通风管！");
            Reply.Body = TEXT("压力轰鸣着涌向东侧第七苗圃，泵房警报红灯骤亮、主隔门防爆焊死！拾音器里梁秋的声音轻却极稳：“一共是六个。最小的那个，走路会往左偏。主门封死了，东北角梯口能钻进上层通风管绕过去——快走！”");
            Reply.VoiceAssetPath = TEXT("/Game/Audio/M3/Voices/nursery");
        }
        ShowCard(Reply);
        OnMajorDecision.Broadcast(ChoiceId);
        NotifyToast(bWell ? TEXT("井口已保压！回诊疗室救生柜取双锁牵引绳") : TEXT("泵房主门已失压防爆锁死！跑向东北角黄色梯口钻入上层维修通风管！"));
        return;
    }
    if (ChoiceId == TEXT("search"))
    {
        FAftertoneDialogueCard Reply;
        Reply.Speaker = TEXT("梁秋");
        Reply.Title = TEXT("墙上的鲸");
        Reply.Body = TEXT("“他们给鲸画过一条能钻过去的路。要是还没有擦掉，你就去看看北墙上那幅白鲸壁画。”");
        ShowCard(Reply);
        return;
    }
    if (ChoiceId == TEXT("carry") || ChoiceId == TEXT("sling") || ChoiceId == TEXT("rollcall"))
    {
        const bool bThree = (ChoiceId == TEXT("carry"));
        BoardedMode = bThree ? TEXT("three") : TEXT("six");
        SetFlag(TEXT("boarded"));
        RecordJournal(
            TEXT("boarded"),
            bThree ? TEXT("外圈三人已接出") : TEXT("六名儿童已全部接出"),
            bThree
                ? TEXT("你和梁秋先接出了外圈三名儿童，在半真空内圈留下了其余三名孩子的精确搜救坐标。")
                : TEXT("六个孩子全部安全移至逃生艇坞，岑遥在艇舱内陪同，通往逃生艇坞的气密门已滑开。"));

        FAftertoneDialogueCard Reply;
        Reply.Speaker = TEXT("逃生艇坞通讯");
        Reply.Title = TEXT("撤离队已抵达");
        Reply.Body = bThree
            ? TEXT("梁秋把小穗的手交给沿诊疗室维修廊道先一步赶来接应的岑遥，自己最后一次回头，记下内圈亮着微灯的三个铺位。东侧通往逃生艇坞的门已经滑开。")
            : TEXT("最后一只小鞋踩上软梯的时候，你听见小穗从头轻轻数了一遍。这一次，清清楚楚数到了六。先一步从维修廊道赶往艇坞的岑遥在舱口亮起了绿灯，东侧气密门已经滑开。");
        ShowCard(Reply);
        NotifyToast(TEXT("撤离队已移至逃生艇坞！穿过东侧绿灯门执行离港"));
        return;
    }
    if (ChoiceId == TEXT("countersign"))
    {
        SetFlag(TEXT("countersigned"));
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/SFX/sfx_paper_flip"));
        RecordJournal(
            TEXT("countersigned"),
            TEXT("两个人签了字"),
            TEXT("00:17 蓝纸交接底联和联签更正单已经送达港务台，复搜船获准立刻出航。阿澄与陆禾都成了港务调查的在场人。"));
        FAftertoneDialogueCard Reply;
        Reply.Speaker = TEXT("港务台 · 复搜令");
        Reply.Title = TEXT("复搜船出航");
        Reply.Body = TEXT("你把 00:17 蓝纸底联与联签单推入光学扫描发报槽。过了三秒，地面东海回收港一个刚被叫醒、嗓子发哑的值班员逐字念出复搜艇编号与升空窗口。短波里陆禾轻轻叹了口气：“阿澄，刚才那句话，等进港后让我自己再说一遍。”");
        ShowCard(Reply);
        NotifyToast(TEXT("联签完成！港务台已下令派出复搜船"));
        return;
    }
    if (ChoiceId == TEXT("broadcast") || ChoiceId == TEXT("ferry"))
    {
        const bool bBroad = (ChoiceId == TEXT("broadcast"));
        SetFlag(ChoiceId);
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M4/SFX/sfx_breaker_trip"));
        RecordJournal(
            ChoiceId,
            bBroad ? TEXT("选择事故取证") : TEXT("选择货驳引航"),
            bBroad
                ? TEXT("你将外环最后一次载波锁定用于事故公开取证。先回西侧货运升降井拓取 00:17 铜盘机械签章，再回来与事故母盘合验。")
                : TEXT("你将外环最后一次载波交给陆禾的潮汛号。前往档案库东南侧引航卷带，录制“认船的歌”生成进场应答。"));

        FAftertoneDialogueCard Reply;
        if (bBroad)
        {
            Reply.Speaker = TEXT("声纹档案终端 · 证据需要第二只钟");
            Reply.Title = TEXT("公开取证链已建立");
            Reply.Body = TEXT("港务台值班员在静默里问：“如何证明你的报时没有被事后剪辑？”你想起刚才升起的升降机货台边缘那枚黄铜齿轮签章盘。返回西侧货运升降井拓取 00:17 机械签章，再回档案库与母盘合并。");
        }
        else
        {
            Reply.Speaker = TEXT("潮汛号 · 陆禾");
            Reply.Title = TEXT("帮我进场");
            Reply.Body = TEXT("“把档案库那卷引航卷带给我听一次就行，我记得进站的握手速度。”东南侧桌面上的引航卷带正缠在铝制卷轴上。");
        }
        ShowCard(Reply);
        OnMajorDecision.Broadcast(ChoiceId);
        return;
    }
    if (ChoiceId == TEXT("seek"))
    {
        FAftertoneDialogueCard Reply;
        Reply.Speaker = TEXT("独立报时 · 寻找两件旧物");
        Reply.Title = TEXT("脱敏依据在轮班宿舍");
        Reply.Body = TEXT("要精准抽掉六个孩子的姓名而不破坏铁证时序，需要轮班宿舍书桌上的「六个孩子身高册」和床头的「演习原带」。发射窗口会为你保留，沿档案库→升降井→潮汐大厅即可原路折返。");
        ShowCard(Reply);
        return;
    }
    if (ChoiceId == TEXT("public") || ChoiceId == TEXT("redact") || ChoiceId == TEXT("nurseryAim") || ChoiceId == TEXT("wellAim"))
    {
        SentMode = ChoiceId;
        SetFlag(TEXT("sent"));
        const bool bIsUplink = (ChoiceId == TEXT("public") || ChoiceId == TEXT("redact"));
        OnPlaySfx.Broadcast(bIsUplink ? TEXT("/Game/Audio/M4/SFX/sfx_uplink_transmit") : TEXT("/Game/Audio/M4/SFX/sfx_beacon_horn"));

        FString JTitle, JText, Body;
        if (ChoiceId == TEXT("public"))
        {
            JTitle = TEXT("公开原始母盘");
            JText = TEXT("十二座近岸港口确认收到未删节事故母盘原件与 00:17 铜盘签章。");
            Body = TEXT("高增益发报碟轰鸣发射！第一座近岸回收港念出完整校验码，接着是第二座、第三座……连回收码头开着窗的小食堂收音机都在听。没有人能再删掉这盘录音。穿过北侧亮起绿灯的气密门前往逃生艇坞。");
        }
        else if (ChoiceId == TEXT("redact"))
        {
            JTitle = TEXT("匿名证据已发出");
            JText = TEXT("十二座近岸回收港确认原始验签铁证有效，六名儿童的姓名与声纹已完整匿名保护。");
            Body = HasFlag(TEXT("tapeRedacted"))
                ? TEXT("你发出在 MAG/09 实机复录并 1 kHz 偏磁抹音覆录脱敏的广播副本，六个孩子的名字被干净藏起，00:17 铜盘铁证完整无缺。港务台回传的验签是干净的绿色。有人只在封闭救援频道里极轻地说了一句：“我知道该去哪里接他们了。”穿过北侧绿灯门前往逃生艇坞。")
                : TEXT("你用身高册和独立报时轨精准抽掉六个名字，把机械时钟填进留白。港务台回传的验签是干净的绿色。有人只在封闭救援频道里极轻地说了一句：“我知道该去哪里接他们了。”穿过北侧绿灯门前往逃生艇坞。");
        }
        else if (ChoiceId == TEXT("nurseryAim"))
        {
            OnDockAimed.Broadcast(ChoiceId);
            JTitle = TEXT("货驳潮汛号实景贴靠左舷苗圃");
            JText = TEXT("引航信标已引导潮汛号锁定左舷苗圃外轴气闸，立刻接出全部六名儿童。");
            Body = TEXT("270° 落地玻璃外，绿灯大亮的货驳“潮汛号”缓缓转向，平稳滑向望潮号左舷第七苗圃外轴气闸！短波里陆禾声音发颤却极稳：“听见了，对接环咬合——我马上接小穗他们出来。”");
        }
        else
        {
            OnDockAimed.Broadcast(ChoiceId);
            JTitle = TEXT("货驳潮汛号实景贴靠右舷检修井");
            JText = TEXT("引航信标已引导潮汛号锁定右舷检修井外舷，立刻接出梁秋与老严等两名轮机员。");
            Body = TEXT("270° 落地玻璃外，货驳“潮汛号”点燃姿态喷口滑向右舷下方检修井，三道亮白探照灯瞬间照亮井壁！陆禾深吸一口气：“对接到位，告诉梁老师和老严抬起头！”");
        }
        RecordJournal(TEXT("sent"), JTitle, JText);

        FAftertoneDialogueCard Reply;
        Reply.Speaker = bIsUplink ? TEXT("港务接收台 · 上行完成") : TEXT("潮汛号 · 陆禾");
        Reply.Title = JTitle;
        Reply.Body = Body;
        ShowCard(Reply);
        OnMajorDecision.Broadcast(ChoiceId);
        NotifyToast(TEXT("外环发射完成！北侧通往逃生艇坞的气密门已解锁"));
        return;
    }
    if (ChoiceId == TEXT("depart"))
    {
        ActiveDialogue = FAftertoneDialogueCard();
        CloseAllConsoles();
        Ending = ComputeEndingReport();
        bool bEndingsSaveFailed = false;
        const bool bIsQARun = FString(FCommandLine::Get()).Contains(TEXT("-QAScenario="), ESearchCase::IgnoreCase);
        if (!IsWalkthroughActive() && !bIsQARun)
        {
            const bool bWasPresent = UnlockedEndings.Contains(Ending.EndingId);
            UnlockedEndings.Add(Ending.EndingId);
            if (!SaveUnlockedEndings())
            {
                if (!bWasPresent)
                {
                    UnlockedEndings.Remove(Ending.EndingId);
                }
                bEndingsSaveFailed = true;
            }
        }
        OnPlaySfx.Broadcast(TEXT("/Game/Audio/M3/SFX/sfx_pod_launch"));
        RecordJournal(TEXT("ending"), Ending.CanonicalTitle, Ending.CanonicalPeopleSummary);
        UnlockPlatformAchievement(TEXT("ACH_FIRST_ARRIVAL"));
        if (Ending.EndingId == TEXT("allhands"))
        {
            UnlockPlatformAchievement(TEXT("ACH_TRUE_ALLHANDS"));
        }
        else if (Ending.EndingId == TEXT("ferrynursery"))
        {
            UnlockPlatformAchievement(TEXT("ACH_FERRY_NURSERY"));
        }
        if (UnlockedEndings.Num() >= 7)
        {
            UnlockPlatformAchievement(TEXT("ACH_SEVEN_ECHOES_ALL"));
        }
        if (!HasFlag(TEXT("used_console_hint"))
            && (Journal.Num() >= 8 || GetSolvedDeduceCount() >= 2 || GetVoyageAcousticCount() >= 3 || Ending.EndingId == TEXT("allhands")))
        {
            UnlockPlatformAchievement(TEXT("ACH_NO_HINT_DETECTIVE"));
        }
        if (bEndingsSaveFailed)
        {
            NotifyToast(TEXT("提示：结局永久档案写入磁盘失败"));
        }
        OnStateChanged.Broadcast();
        OnEndingStarted.Broadcast(Ending);
        return;
    }
}

void UAftertoneStorySubsystem::OnManifestCarbonLifted()
{
    bManifestCarbonLifted = true;
    SetFlag(TEXT("manifest"));
    if (Channel == TEXT("official"))
    {
        ReconcileCorrectionCopy(false);
    }
    else
    {
        RecordJournal(
            TEXT("manifest"),
            TEXT("一张没有并进去的载重票"),
            TEXT("旧票写“温控货六箱，须供氧”，撤离当晚货运组紧急划改成“临时转乘六人”，港务合册骑缝章栏却是空白。下方蓝色底联留着梁秋 00:17 的左手签收压痕。"));
    }
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::OnPassTapePressed()
{
    bPassTapePressed = true;
    SetFlag(TEXT("pass"));
    RecordJournal(
        TEXT("pass"),
        TEXT("挂绳上的字"),
        TEXT("工牌背面印着东海回收港至望潮号的轮班路线。岑遥用胶带盖住了“临时”二字，压平卷角后露出末尾那个“你”字：“末班到港，叫我接你”。"));
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::OnChartCarbonLifted()
{
    bChartCarbonLifted = true;
    SetFlag(TEXT("chart"));
    RecordJournal(
        TEXT("oxygenOrder"),
        TEXT("货单上也有供氧栏"),
        TEXT("苗圃床位注销后，生活供氧随即停配。岑遥以“温控货六箱”从货运回路续领六份氧，并拨去一盏夜灯，理由只写“怕黑”。"));
    if (Channel == TEXT("official"))
    {
        ReconcileCorrectionCopy(false);
    }
    else
    {
        RecordJournal(
            TEXT("chart"),
            TEXT("00:17 的蓝色压痕底联"),
            TEXT("报零广播后十七分钟（站时 00:17），梁秋用左手签收了六份儿童呼吸面罩，底联加盖“六人转乘”却无港务签收。物资栏另列两具折叠气囊，存于轮班宿舍工具柜，须工程师留声签领。"));
    }
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::OnTowlineInspected()
{
    if (HasFlag(TEXT("well")) && !HasFlag(TEXT("line")))
    {
        SetFlag(TEXT("line"));
        RecordJournal(
            TEXT("line"),
            TEXT("双锁牵引绳（已取走）"),
            TEXT("你从低温诊疗室黄把手救生柜取出了双锁牵引绳。第二枚黄铜锁爪缠着黑色防滑带，适配梁秋左手旧伤单手扣合——立即带回潮汐泵房操作井口绞盘！"));
        NotifyToast(TEXT("已取出双锁牵引绳！返回潮汐泵房操作井口绞盘救梁秋"));
    }
    else
    {
        RecordJournal(
            TEXT("cabinet"),
            TEXT("双锁牵引绳与姓名条"),
            TEXT("救生柜黄把手后挂着一根每隔一米打结的牵引绳，姓名条写着“梁秋，教幼儿打结用”。第二枚黄铜锁爪缠着防滑带，适配她左手旧伤单手扣合。"));
    }
    OnStateChanged.Broadcast();
}

void UAftertoneStorySubsystem::OnRosterInspected()
{
    SetFlag(TEXT("roster"));
    RecordJournal(
        TEXT("roster"),
        TEXT("门框上的六个名字"),
        TEXT("一张家属床位撤销通知被拿来量身高。梁秋写着六行：小穗、小南、晏晏、豆子、虾米、阿照，记有父母工号与报数声纹，最早的铅笔线只有七十二厘米高。"));
    OnStateChanged.Broadcast();
}

FString UAftertoneStorySubsystem::GetSaveFilePath() const
{
    if (FString(FCommandLine::Get()).Contains(TEXT("-QAScenario="), ESearchCase::IgnoreCase))
    {
        return FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("SaveGames"),
            FString::Printf(TEXT("aftertone_qa_%u.json"), FPlatformProcess::GetCurrentProcessId()));
    }
    return FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("SaveGames"), TEXT("aftertone_slot0.json"));
}

bool UAftertoneStorySubsystem::SaveToDisk(FString* OutError) const
{
    TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
    Root->SetNumberField(TEXT("version"), 5);
    Root->SetStringField(TEXT("room"), CurrentRoom.ToString());
    Root->SetStringField(TEXT("route"), Route.ToString());
    Root->SetStringField(TEXT("channel"), Channel.ToString());
    Root->SetStringField(TEXT("boardedMode"), BoardedMode.ToString());
    Root->SetStringField(TEXT("sentMode"), SentMode.ToString());
    Root->SetBoolField(TEXT("recLampOn"), bRecLampOn);
    Root->SetStringField(TEXT("earpieceMode"), EarpieceMode == EAftertoneEarpieceMode::ContactMic ? TEXT("contact") : TEXT("radio"));
    Root->SetBoolField(TEXT("passTapePressed"), bPassTapePressed);
    Root->SetBoolField(TEXT("chartCarbonLifted"), bChartCarbonLifted);
    Root->SetBoolField(TEXT("manifestCarbonLifted"), bManifestCarbonLifted);
    Root->SetBoolField(TEXT("openingPlayed"), bOpeningPlayed);
    Root->SetNumberField(TEXT("pumpLeaksFixedMask"), PumpLeaksFixedMask);
    Root->SetBoolField(TEXT("depressurizeActive"), bDepressurizeActive);
    Root->SetNumberField(TEXT("depressurizeTimer"), DepressurizeTimer);
    Root->SetBoolField(TEXT("insideVentTunnel"), bInsideVentTunnel);

    // v3.3 strictly optional in-progress puzzle state fields (Save v5 schema stays 100% backward compatible!)
    Root->SetNumberField(TEXT("voiceprintOffsetMs"), Voiceprint.OffsetMs);
    Root->SetBoolField(TEXT("hydBypassLeakOpen"), Pressure.bBypassLeakOpen);
    Root->SetNumberField(TEXT("hydMainMpa"), Pressure.MainMPa);
    Root->SetNumberField(TEXT("hydSubMpa"), Pressure.SubMPa);
    Root->SetNumberField(TEXT("hydBypassMpa"), Pressure.BypassMPa);
    Root->SetNumberField(TEXT("hydN2ChargesLeft"), Pressure.N2ChargesLeft);
    Root->SetBoolField(TEXT("pwrFaultCut"), Circuit.bFaultCut);
    Root->SetBoolField(TEXT("pwrBreakerArmed"), Circuit.bBreakerArmed);
    Root->SetNumberField(TEXT("pwrSelectedFeed"), Circuit.SelectedFeed);
    Root->SetNumberField(TEXT("pwrProbedMask"), Circuit.ProbedMask);
    {
        TArray<TSharedPtr<FJsonValue>> BusArr;
        for (int32 i = 0; i < 4; ++i)
        {
            const int32 V = Circuit.BusAssign.IsValidIndex(i) ? (Circuit.BusAssign[i] != 0 ? 1 : 0) : 1;
            BusArr.Add(MakeShared<FJsonValueNumber>(V));
        }
        Root->SetArrayField(TEXT("pwrBusAssign"), BusArr);
    }

    TArray<TSharedPtr<FJsonValue>> FlagArr;
    for (const FName& F : Flags)
    {
        FlagArr.Add(MakeShared<FJsonValueString>(F.ToString()));
    }
    Root->SetArrayField(TEXT("flags"), FlagArr);

    TArray<TSharedPtr<FJsonValue>> LogArr;
    for (const FAftertoneJournalEntry& E : Journal)
    {
        TSharedRef<FJsonObject> Obj = MakeShared<FJsonObject>();
        Obj->SetStringField(TEXT("id"), E.Id.ToString());
        Obj->SetStringField(TEXT("title"), E.Title);
        Obj->SetStringField(TEXT("text"), E.Text);
        Obj->SetStringField(TEXT("room"), E.RoomId.ToString());
        LogArr.Add(MakeShared<FJsonValueObject>(Obj));
    }
    Root->SetArrayField(TEXT("log"), LogArr);

    FString OutStr;
    TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutStr);
    if (!FJsonSerializer::Serialize(Root, Writer))
    {
        if (OutError) *OutError = TEXT("JSON 序列化失败");
        return false;
    }

    const FString Path = GetSaveFilePath();
    const FString TmpPath = FString::Printf(TEXT("%s.%u.tmp"), *Path, FPlatformProcess::GetCurrentProcessId());
    IFileManager::Get().MakeDirectory(*FPaths::GetPath(Path), true);
    if (!FFileHelper::SaveStringToFile(OutStr, *TmpPath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
    {
        if (OutError) *OutError = TEXT("无法写入临时存档文件");
        return false;
    }
    if (!IFileManager::Get().Move(*Path, *TmpPath, /*bReplace=*/true, /*bEvenIfReadOnly=*/true, /*bAttributes=*/false, /*bDoNotRetryOrError=*/false))
    {
        IFileManager::Get().Delete(*TmpPath, false, true, true);
        if (OutError) *OutError = TEXT("无法原子替换存档文件");
        return false;
    }
    return true;
}

namespace
{
static FString SanitizeLegacyJournalText(const FString& InStr)
{
    return InStr.Replace(TEXT("轨道浮标"), TEXT("轨道信标"))
                .Replace(TEXT("通讯浮标"), TEXT("通讯信标"))
                .Replace(TEXT("浮标"), TEXT("信标"));
}
} // namespace

bool UAftertoneStorySubsystem::ParseSaveFileOnDisk(FParsedAftertoneSave& Out, FString* OutError) const
{
    const FString Path = GetSaveFilePath();
    FString JsonStr;
    if (!FFileHelper::LoadFileToString(JsonStr, *Path))
    {
        if (OutError) *OutError = TEXT("尚未找到存档文件");
        return false;
    }

    TSharedPtr<FJsonObject> Root;
    TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonStr);
    if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
    {
        if (OutError) *OutError = TEXT("存档解析失败");
        return false;
    }

    double Ver = 0.0;
    if (!Root->TryGetNumberField(TEXT("version"), Ver) || Ver < 1.0 || Ver > 5.0 || FMath::Abs(Ver - FMath::RoundToDouble(Ver)) > 0.001)
    {
        if (OutError) *OutError = TEXT("存档版本号无效或不受支持");
        return false;
    }
    const bool bStrictV5 = (FMath::RoundToInt(Ver) >= 5);

    FString RoomStr;
    if (!Root->TryGetStringField(TEXT("room"), RoomStr) || RoomStr.IsEmpty())
    {
        if (OutError) *OutError = TEXT("存档缺少房间信息");
        return false;
    }
    Out.Room = FName(*RoomStr);
    if (!IsKnownRoom(Out.Room))
    {
        if (OutError) *OutError = FAftertoneLoc::Fmt(TEXT("存档房间无效：%s"), *RoomStr);
        return false;
    }

    FString RouteStr, ChannelStr, SavedBoarded, SavedSent, EarpieceStr;
    if (Root->HasField(TEXT("route")) && !Root->TryGetStringField(TEXT("route"), RouteStr))
    {
        if (OutError) *OutError = TEXT("存档 route 字段类型损坏");
        return false;
    }
    if (Root->HasField(TEXT("channel")) && !Root->TryGetStringField(TEXT("channel"), ChannelStr))
    {
        if (OutError) *OutError = TEXT("存档 channel 字段类型损坏");
        return false;
    }
    if (Root->HasField(TEXT("boardedMode")) && !Root->TryGetStringField(TEXT("boardedMode"), SavedBoarded))
    {
        if (OutError) *OutError = TEXT("存档 boardedMode 字段类型损坏");
        return false;
    }
    if (Root->HasField(TEXT("sentMode")) && !Root->TryGetStringField(TEXT("sentMode"), SavedSent))
    {
        if (OutError) *OutError = TEXT("存档 sentMode 字段类型损坏");
        return false;
    }
    if (Root->HasField(TEXT("earpieceMode")) && !Root->TryGetStringField(TEXT("earpieceMode"), EarpieceStr))
    {
        if (OutError) *OutError = TEXT("存档 earpieceMode 字段类型损坏");
        return false;
    }

    Out.Route = RouteStr.IsEmpty() ? NAME_None : FName(*RouteStr);
    if (!Out.Route.IsNone() && Out.Route != TEXT("medical") && Out.Route != TEXT("relay"))
    {
        if (OutError) *OutError = FAftertoneLoc::Fmt(TEXT("存档路线无效：%s"), *RouteStr);
        return false;
    }
    Out.Channel = ChannelStr.IsEmpty() ? NAME_None : FName(*ChannelStr);
    if (!Out.Channel.IsNone() && Out.Channel != TEXT("official") && Out.Channel != TEXT("quiet"))
    {
        if (OutError) *OutError = FAftertoneLoc::Fmt(TEXT("存档频道无效：%s"), *ChannelStr);
        return false;
    }
    Out.BoardedMode = SavedBoarded.IsEmpty() ? NAME_None : FName(*SavedBoarded);
    if (!Out.BoardedMode.IsNone() && Out.BoardedMode != TEXT("three") && Out.BoardedMode != TEXT("six"))
    {
        if (OutError) *OutError = FAftertoneLoc::Fmt(TEXT("存档撤离模式无效：%s"), *SavedBoarded);
        return false;
    }
    Out.SentMode = SavedSent.IsEmpty() ? NAME_None : FName(*SavedSent);
    if (!Out.SentMode.IsNone() && Out.SentMode != TEXT("public") && Out.SentMode != TEXT("redact")
        && Out.SentMode != TEXT("nurseryAim") && Out.SentMode != TEXT("wellAim"))
    {
        if (OutError) *OutError = FAftertoneLoc::Fmt(TEXT("存档发送模式无效：%s"), *SavedSent);
        return false;
    }
    if (!EarpieceStr.IsEmpty() && EarpieceStr != TEXT("radio") && EarpieceStr != TEXT("contact"))
    {
        if (OutError) *OutError = FAftertoneLoc::Fmt(TEXT("存档耳机模式无效：%s"), *EarpieceStr);
        return false;
    }
    Out.EarpieceMode = (EarpieceStr == TEXT("contact")) ? EAftertoneEarpieceMode::ContactMic : EAftertoneEarpieceMode::Radio;

    if (bStrictV5)
    {
        if (!Root->TryGetBoolField(TEXT("recLampOn"), Out.bRecLampOn)
            || !Root->TryGetBoolField(TEXT("passTapePressed"), Out.bPassTapePressed)
            || !Root->TryGetBoolField(TEXT("chartCarbonLifted"), Out.bChartCarbonLifted)
            || !Root->TryGetBoolField(TEXT("openingPlayed"), Out.bOpeningPlayed))
        {
            if (OutError) *OutError = TEXT("存档缺少必需状态字段或类型损坏");
            return false;
        }
        if (Root->HasField(TEXT("manifestCarbonLifted")) && !Root->TryGetBoolField(TEXT("manifestCarbonLifted"), Out.bManifestCarbonLifted))
        {
            if (OutError) *OutError = TEXT("存档 manifestCarbonLifted 类型损坏");
            return false;
        }
    }
    else
    {
        Root->TryGetBoolField(TEXT("recLampOn"), Out.bRecLampOn);
        Root->TryGetBoolField(TEXT("passTapePressed"), Out.bPassTapePressed);
        Root->TryGetBoolField(TEXT("chartCarbonLifted"), Out.bChartCarbonLifted);
        Root->TryGetBoolField(TEXT("manifestCarbonLifted"), Out.bManifestCarbonLifted);
        Root->TryGetBoolField(TEXT("openingPlayed"), Out.bOpeningPlayed);
    }

    const TArray<TSharedPtr<FJsonValue>>* FlagArr = nullptr;
    if (bStrictV5 || Root->HasField(TEXT("flags")))
    {
        if (!Root->TryGetArrayField(TEXT("flags"), FlagArr))
        {
            if (OutError) *OutError = TEXT("存档 flags 数组缺失或损坏");
            return false;
        }
        for (const TSharedPtr<FJsonValue>& V : *FlagArr)
        {
            FString FStr;
            if (!V.IsValid() || !V->TryGetString(FStr) || FStr.IsEmpty())
            {
                if (OutError) *OutError = TEXT("存档 flags 元素损坏");
                return false;
            }
            Out.Flags.Add(FName(*FStr));
        }
    }

    const TArray<TSharedPtr<FJsonValue>>* LogArr = nullptr;
    if (bStrictV5 || Root->HasField(TEXT("log")))
    {
        if (!Root->TryGetArrayField(TEXT("log"), LogArr))
        {
            if (OutError) *OutError = TEXT("存档 log 数组缺失或损坏");
            return false;
        }
        for (const TSharedPtr<FJsonValue>& V : *LogArr)
        {
            const TSharedPtr<FJsonObject> Obj = V.IsValid() ? V->AsObject() : nullptr;
            if (!Obj.IsValid())
            {
                if (OutError) *OutError = TEXT("存档 log 条目损坏");
                return false;
            }
            FString IdStr, TitleStr, TextStr, EntryRoomStr;
            if (!Obj->TryGetStringField(TEXT("id"), IdStr)
                || !Obj->TryGetStringField(TEXT("title"), TitleStr)
                || !Obj->TryGetStringField(TEXT("text"), TextStr))
            {
                if (OutError) *OutError = TEXT("存档 log 条目缺少必需文本字段");
                return false;
            }
            Obj->TryGetStringField(TEXT("room"), EntryRoomStr);
            FAftertoneJournalEntry E;
            E.Id = IdStr.IsEmpty() ? NAME_None : FName(*IdStr);
            E.Title = SanitizeLegacyJournalText(TitleStr);
            E.Text = SanitizeLegacyJournalText(TextStr);
            E.RoomId = EntryRoomStr.IsEmpty() ? Out.Room : FName(*EntryRoomStr);
            Out.Journal.Add(E);
        }
    }

    if (Root->HasField(TEXT("pumpLeaksFixedMask")))
    {
        if (!Root->TryGetNumberField(TEXT("pumpLeaksFixedMask"), Out.ValveMask))
        {
            if (OutError) *OutError = TEXT("存档 pumpLeaksFixedMask 类型损坏");
            return false;
        }
        Out.bHasValveMask = true;
    }
    if (Root->HasField(TEXT("depressurizeActive")))
    {
        if (!Root->TryGetBoolField(TEXT("depressurizeActive"), Out.bDepressActive))
        {
            if (OutError) *OutError = TEXT("存档 depressurizeActive 类型损坏");
            return false;
        }
        Out.bHasDepress = true;
    }
    if (Root->HasField(TEXT("depressurizeTimer")))
    {
        if (!Root->TryGetNumberField(TEXT("depressurizeTimer"), Out.DepressTimer))
        {
            if (OutError) *OutError = TEXT("存档 depressurizeTimer 类型损坏");
            return false;
        }
        Out.bHasDepressTimer = true;
    }
    // v4.0 strictly optional vent tunnel state (missing in legacy v1..v5 saves -> defaults cleanly to false)
    if (Root->HasField(TEXT("insideVentTunnel")))
    {
        if (!Root->TryGetBoolField(TEXT("insideVentTunnel"), Out.bInsideVentTunnel))
        {
            if (OutError) *OutError = TEXT("存档缺少必需状态字段或类型损坏");
            return false;
        }
        Out.bHasInsideVentTunnel = true;
    }

    // Strictly optional v3.3 in-progress puzzle states (missing in legacy v1..v5 saves -> fallback cleanly!)
    if (Root->HasField(TEXT("voiceprintOffsetMs")))
    {
        double VpOff = -420.0;
        if (!Root->TryGetNumberField(TEXT("voiceprintOffsetMs"), VpOff))
        {
            if (OutError) *OutError = TEXT("存档 voiceprintOffsetMs 类型损坏");
            return false;
        }
        Out.VoiceprintOffsetMs = FMath::Clamp(static_cast<float>(VpOff), -600.0f, 600.0f);
        Out.bHasVoiceprintOffset = true;
    }

    if (Root->HasField(TEXT("hydMainMpa")) || Root->HasField(TEXT("hydSubMpa"))
        || Root->HasField(TEXT("hydBypassMpa")) || Root->HasField(TEXT("hydBypassLeakOpen"))
        || Root->HasField(TEXT("hydN2ChargesLeft")))
    {
        double M = 8.0, S = 0.0, B = 2.0;
        int32 N2 = 2;
        bool bLeak = true;
        if (Root->HasField(TEXT("hydMainMpa")) && !Root->TryGetNumberField(TEXT("hydMainMpa"), M))
        {
            if (OutError) *OutError = TEXT("存档 hydMainMpa 类型损坏");
            return false;
        }
        if (Root->HasField(TEXT("hydSubMpa")) && !Root->TryGetNumberField(TEXT("hydSubMpa"), S))
        {
            if (OutError) *OutError = TEXT("存档 hydSubMpa 类型损坏");
            return false;
        }
        if (Root->HasField(TEXT("hydBypassMpa")) && !Root->TryGetNumberField(TEXT("hydBypassMpa"), B))
        {
            if (OutError) *OutError = TEXT("存档 hydBypassMpa 类型损坏");
            return false;
        }
        if (Root->HasField(TEXT("hydBypassLeakOpen")) && !Root->TryGetBoolField(TEXT("hydBypassLeakOpen"), bLeak))
        {
            if (OutError) *OutError = TEXT("存档 hydBypassLeakOpen 类型损坏");
            return false;
        }
        if (Root->HasField(TEXT("hydN2ChargesLeft")) && !Root->TryGetNumberField(TEXT("hydN2ChargesLeft"), N2))
        {
            if (OutError) *OutError = TEXT("存档 hydN2ChargesLeft 类型损坏");
            return false;
        }
        Out.bHasHydState = true;
        Out.bHydBypassLeakOpen = bLeak;
        Out.HydMainMPa = FMath::Clamp(static_cast<float>(M), 0.0f, 10.0f);
        Out.HydSubMPa = FMath::Clamp(static_cast<float>(S), 0.0f, 10.0f);
        Out.HydBypassMPa = FMath::Clamp(static_cast<float>(B), 0.0f, 10.0f);
        Out.HydN2ChargesLeft = FMath::Clamp(N2, 0, 2);
    }

    if (Root->HasField(TEXT("pwrFaultCut")) || Root->HasField(TEXT("pwrBusAssign"))
        || Root->HasField(TEXT("pwrSelectedFeed")) || Root->HasField(TEXT("pwrProbedMask"))
        || Root->HasField(TEXT("pwrBreakerArmed")))
    {
        bool bCut = false, bArmed = false;
        int32 Sel = -1, Mask = 0;
        if (Root->HasField(TEXT("pwrFaultCut")) && !Root->TryGetBoolField(TEXT("pwrFaultCut"), bCut))
        {
            if (OutError) *OutError = TEXT("存档 pwrFaultCut 类型损坏");
            return false;
        }
        if (Root->HasField(TEXT("pwrBreakerArmed")) && !Root->TryGetBoolField(TEXT("pwrBreakerArmed"), bArmed))
        {
            if (OutError) *OutError = TEXT("存档 pwrBreakerArmed 类型损坏");
            return false;
        }
        if (Root->HasField(TEXT("pwrSelectedFeed")) && !Root->TryGetNumberField(TEXT("pwrSelectedFeed"), Sel))
        {
            if (OutError) *OutError = TEXT("存档 pwrSelectedFeed 类型损坏");
            return false;
        }
        if (Root->HasField(TEXT("pwrProbedMask")) && !Root->TryGetNumberField(TEXT("pwrProbedMask"), Mask))
        {
            if (OutError) *OutError = TEXT("存档 pwrProbedMask 类型损坏");
            return false;
        }
        Out.PwrBusAssign = { 1, 1, 1, 1 };
        if (Root->HasField(TEXT("pwrBusAssign")))
        {
            const TArray<TSharedPtr<FJsonValue>>* BusArr = nullptr;
            if (!Root->TryGetArrayField(TEXT("pwrBusAssign"), BusArr) || BusArr->Num() < 4)
            {
                if (OutError) *OutError = TEXT("存档 pwrBusAssign 数组损坏");
                return false;
            }
            for (int32 i = 0; i < 4; ++i)
            {
                double Val = 1.0;
                if (!(*BusArr)[i].IsValid() || !(*BusArr)[i]->TryGetNumber(Val))
                {
                    if (OutError) *OutError = TEXT("存档 pwrBusAssign 元素类型损坏");
                    return false;
                }
                Out.PwrBusAssign[i] = (FMath::RoundToInt(Val) != 0) ? 1 : 0;
            }
        }
        Out.bHasPwrState = true;
        Out.bPwrFaultCut = bCut;
        Out.bPwrBreakerArmed = bArmed;
        Out.PwrSelectedFeed = FMath::Clamp(Sel, -1, 3);
        Out.PwrProbedMask = FMath::Clamp(Mask, 0, 15);
    }
    return true;
}

bool UAftertoneStorySubsystem::ValidateSaveFileOnDisk(FName& OutRoom, FString* OutError) const
{
    FParsedAftertoneSave Parsed;
    if (!ParseSaveFileOnDisk(Parsed, OutError))
    {
        return false;
    }
    OutRoom = Parsed.Room;
    return true;
}

bool UAftertoneStorySubsystem::StageCrossMapLoadFromDisk(FName OriginMap, FName OriginRoom, FName& OutRoom, FString* OutError)
{
    FParsedAftertoneSave Parsed;
    if (!ParseSaveFileOnDisk(Parsed, OutError))
    {
        return false;
    }
    StagedSaveSnapshot = MoveTemp(Parsed);
    bHasStagedSaveSnapshot = true;
    bPendingCrossMapLoad = true;
    PendingRestoreRoom = StagedSaveSnapshot.Room;
    StagedOriginMap = OriginMap;
    StagedOriginRoom = OriginRoom;
    OutRoom = StagedSaveSnapshot.Room;
    return true;
}

bool UAftertoneStorySubsystem::CommitStagedCrossMapLoad(FName ExpectedRoom, FString* OutError, bool bBroadcastAfterLoad)
{
    if (!bHasStagedSaveSnapshot)
    {
        if (OutError) *OutError = TEXT("未找到已缓存的跨图存档快照");
        return false;
    }
    if (!ExpectedRoom.IsNone() && StagedSaveSnapshot.Room != ExpectedRoom)
    {
        if (OutError) *OutError = TEXT("目标舱室与缓存存档快照不匹配");
        return false;
    }
    const FParsedAftertoneSave Snapshot = MoveTemp(StagedSaveSnapshot);
    ClearStagedCrossMapLoad();
    CommitParsedSaveSnapshot(Snapshot, bBroadcastAfterLoad);
    return true;
}

bool UAftertoneStorySubsystem::LoadFromDisk(FString* OutError, bool bBroadcastAfterLoad, FName ExpectedRoom)
{
    FParsedAftertoneSave Parsed;
    if (!ParseSaveFileOnDisk(Parsed, OutError))
    {
        return false;
    }
    if (!ExpectedRoom.IsNone() && Parsed.Room != ExpectedRoom)
    {
        if (OutError) *OutError = TEXT("存档目标舱室在读档期间已变化，与当前关卡不匹配");
        return false;
    }
    ClearStagedCrossMapLoad();
    CommitParsedSaveSnapshot(Parsed, bBroadcastAfterLoad);
    return true;
}

void UAftertoneStorySubsystem::CommitParsedSaveSnapshot(const FParsedAftertoneSave& Parsed, bool bBroadcastAfterLoad)
{
    // Commit cleanly with ZERO intermediate broadcasts (all 11 puzzle structs fully default-reconstructed!)
    PendingSpawnTag = NAME_None;
    PendingRestoreRoom = NAME_None;
    PendingBranchJumpId = NAME_None;
    bPendingCrossMapLoad = false;
    ActiveDialogue = FAftertoneDialogueCard();
    Ending = FAftertoneEndingReport();
    ResetTransientPuzzleStates();

    CurrentRoom = Parsed.Room;
    Route = Parsed.Route;
    Channel = Parsed.Channel;
    BoardedMode = Parsed.BoardedMode;
    SentMode = Parsed.SentMode;
    bRecLampOn = Parsed.bRecLampOn;
    EarpieceMode = Parsed.EarpieceMode;
    bPassTapePressed = Parsed.bPassTapePressed;
    bChartCarbonLifted = Parsed.bChartCarbonLifted;
    bManifestCarbonLifted = Parsed.bManifestCarbonLifted;
    bOpeningPlayed = Parsed.bOpeningPlayed;

    Flags = Parsed.Flags;
    Journal = Parsed.Journal;
    VisitedRooms.Empty();
    VisitedRooms.Add(CurrentRoom);
    for (const FAftertoneJournalEntry& E : Journal)
    {
        if (!E.RoomId.IsNone()) VisitedRooms.Add(E.RoomId);
    }
    AnnouncedBannerRooms = VisitedRooms;

    PumpLeaksFixedMask = Parsed.bHasValveMask ? Parsed.ValveMask : (HasFlag(TEXT("valves_sealed")) ? 0x5 : 0);
    bDepressurizeActive = Parsed.bHasDepress ? Parsed.bDepressActive : (HasFlag(TEXT("nursery")) && !HasFlag(TEXT("resonance")));
    DepressurizeTimer = Parsed.bHasDepressTimer
        ? FMath::Clamp(static_cast<float>(Parsed.DepressTimer), 10.f, 90.f)
        : 90.0f;
    const bool bMedicalRoom = (CurrentRoom == TEXT("pumps") || CurrentRoom == TEXT("garden") || CurrentRoom == TEXT("cradle"));
    bInsideVentTunnel = (Parsed.bHasInsideVentTunnel && Parsed.bInsideVentTunnel && bMedicalRoom);

    // Silent idempotent flag reconciliation & derived puzzle completion states
    ReconcileCorrectionCopy(true);

    Duplex.bSolved = HasFlag(TEXT("duplex"));
    Voiceprint.bHasBroadcastSample = HasFlag(TEXT("broadcast_sample"));
    Voiceprint.bSolved = HasFlag(TEXT("voiceprint_matched")) || HasFlag(TEXT("tape"));
    if (Voiceprint.bSolved)
    {
        Voiceprint.OffsetMs = 0.0f;
        Voiceprint.MatchCoherence = 1.0f;
    }
    else if (Parsed.bHasVoiceprintOffset)
    {
        Voiceprint.OffsetMs = Parsed.VoiceprintOffsetMs;
        Voiceprint.MatchCoherence = ComputeVoiceprintCoherence(Voiceprint.OffsetMs);
    }
    Pressure.bSolved = HasFlag(TEXT("pressure"));
    if (Pressure.bSolved)
    {
        Pressure.bBypassLeakOpen = false;
        Pressure.MainMPa = 4.0f;
        Pressure.SubMPa = 4.0f;
        Pressure.BypassMPa = 0.0f;
        Pressure.bWarn = false;
    }
    else if (Parsed.bHasHydState)
    {
        Pressure.bBypassLeakOpen = Parsed.bHydBypassLeakOpen;
        Pressure.MainMPa = Parsed.HydMainMPa;
        Pressure.SubMPa = Parsed.HydSubMPa;
        Pressure.BypassMPa = Parsed.HydBypassMPa;
        Pressure.N2ChargesLeft = Parsed.HydN2ChargesLeft;
        Pressure.bWarn = false;
    }
    Resonance.bSolved = HasFlag(TEXT("resonance"));
    Lamp.bSolved = HasFlag(TEXT("lampReply"));
    Circuit.bSolved = HasFlag(TEXT("circuit"));
    if (Circuit.bSolved)
    {
        Circuit.bFaultCut = true;
        Circuit.bBreakerArmed = true;
        Circuit.BusAssign = { 1, 1, 0, 0 };
        Circuit.bWarn = false;
    }
    else if (Parsed.bHasPwrState)
    {
        Circuit.bFaultCut = Parsed.bPwrFaultCut;
        Circuit.bBreakerArmed = Parsed.bPwrBreakerArmed;
        Circuit.SelectedFeed = Parsed.PwrSelectedFeed;
        Circuit.ProbedMask = Parsed.PwrProbedMask;
        if (Parsed.PwrBusAssign.Num() == 4)
        {
            Circuit.BusAssign = Parsed.PwrBusAssign;
        }
        Circuit.bWarn = false;
    }
    Signal.bSolved = HasFlag(TEXT("signal"));
    Pipe.bSolved = HasFlag(TEXT("resonance"));
    TapeEdit.bSolved = HasFlag(TEXT("signed"));
    OrbitDock.bSolved = HasFlag(TEXT("signal"));
    OrbitDock.bMorseDone = HasFlag(TEXT("morse_ok"));
    OrbitDock.bOrbitSynced = HasFlag(TEXT("signal"));
    if (OrbitDock.bSolved)
    {
        OrbitDock.RelAltitudeKm = 0.0f;
        OrbitDock.PhaseDeg = 0.0f;
        OrbitDock.ApproachProgress = 1.0f;
    }
    Deduction.bSolved = HasFlag(TEXT("boarded"));
    MorseLamp.bSolved = HasFlag(TEXT("morse_ok"));
    SyncPlatformAchievements();

    if (bBroadcastAfterLoad)
    {
        OnStateChanged.Broadcast();
    }
}

void UAftertoneStorySubsystem::NotifyToast(const FString& Message)
{
    OnToast.Broadcast(ALOC(Message));
}

void UAftertoneStorySubsystem::MarkWalkthroughEndingCut(const FString& MovieName)
{
    WalkthroughEndingCutFrame = WalkthroughFrameIndex;
    WalkthroughEndingMovie = MovieName;
    FlushWalkthroughMeta();
}

void UAftertoneStorySubsystem::LogWalkthroughAudio(const FString& AssetPath, float Gain)
{
    if (!IsWalkthroughActive() || AssetPath.IsEmpty()) return;
    const FString Esc = AssetPath.Replace(TEXT("\\"), TEXT("\\\\")).Replace(TEXT("\""), TEXT("\\\""));
    WalkthroughAudioJsonLines.Add(
        FString::Printf(TEXT("    {\"frame\": %d, \"asset\": \"%s\", \"gain\": %.3f}"),
            WalkthroughFrameIndex, *Esc, Gain));
}

void UAftertoneStorySubsystem::LogWalkthroughRoom(FName RoomId)
{
    if (!IsWalkthroughActive() || RoomId.IsNone()) return;
    WalkthroughRoomJsonLines.Add(
        FString::Printf(TEXT("    {\"frame\": %d, \"room\": \"%s\"}"),
            WalkthroughFrameIndex, *RoomId.ToString()));
}

void UAftertoneStorySubsystem::FlushWalkthroughMeta(const FString& StatusOverride, const FString& FailureReason) const
{
    if (!IsWalkthroughActive() || WalkthroughOutDir.IsEmpty()) return;
    const FString EscReason = FailureReason.Replace(TEXT("\\"), TEXT("\\\\")).Replace(TEXT("\""), TEXT("\\\""));
    FString Json = TEXT("{\n");
    Json += FString::Printf(TEXT("  \"id\": \"%s\",\n"), *WalkthroughId.ToString());
    Json += FString::Printf(TEXT("  \"status\": \"%s\",\n"), *StatusOverride);
    if (!EscReason.IsEmpty())
    {
        Json += FString::Printf(TEXT("  \"failure_reason\": \"%s\",\n"), *EscReason);
    }
    Json += FString::Printf(TEXT("  \"fps\": 24,\n"));
    Json += FString::Printf(TEXT("  \"total_frames\": %d,\n"), WalkthroughFrameIndex);
    Json += FString::Printf(TEXT("  \"ending_cut_frame\": %d,\n"), WalkthroughEndingCutFrame);
    Json += FString::Printf(TEXT("  \"ending_movie\": \"%s\",\n"), *WalkthroughEndingMovie);
    Json += TEXT("  \"rooms\": [\n");
    Json += FString::Join(WalkthroughRoomJsonLines, TEXT(",\n"));
    Json += TEXT("\n  ],\n  \"audio_events\": [\n");
    Json += FString::Join(WalkthroughAudioJsonLines, TEXT(",\n"));
    Json += TEXT("\n  ]\n}\n");
    FFileHelper::SaveStringToFile(Json, *FPaths::Combine(WalkthroughOutDir, TEXT("walkthrough_meta.json")));
}

void UAftertoneStorySubsystem::PrepareWalkthroughBranchState(FName BranchId)
{
    // Full start-to-finish runs ("allhands" and "public") begin cleanly from Act 1!
    // Divergence branch runs seed the authentic upstream choices so each video focuses on its unique branch & ending.
    bTitleScreenDismissed = true;
    bOpeningPlayed = true;

    if (BranchId == TEXT("allhands"))
    {
        // Full Act 1 -> Clinic (Cen Yao wake!) -> Quarters -> Pumps -> Clinic -> Pumps -> Nursery -> Cradle -> All Hands!
        Duplex.LiveLine = 1;
        return;
    }
    if (BranchId == TEXT("lifeline"))
    {
        // Divergence in M3 Pumps: A-route already awakened Cen Yao (promise, NO sling bag), pump valves sealed -> Boyle HYD/04 -> Diverter well -> rescue Liang -> 3 kids!
        Route = TEXT("medical");
        Channel = TEXT("quiet");
        Flags.Append({ TEXT("cell"), TEXT("duplex"), TEXT("buoy"), TEXT("awakened"), TEXT("cen"), TEXT("promise"), TEXT("line"), TEXT("valves_sealed") });
        PumpLeaksFixedMask = 0x5;
        bRecLampOn = false;
        VisitedRooms.Append({ TEXT("dock"), TEXT("commons"), TEXT("clinic"), TEXT("pumps") });
        CurrentRoom = TEXT("pumps");
        RecordJournal(TEXT("power"), TEXT("电芯交给活人"), TEXT("已为低温诊疗室 C-07 供电并唤醒岑遥，准备经潮汐泵房营救第七苗圃。"));
        return;
    }
    if (BranchId == TEXT("nursery"))
    {
        Route = TEXT("medical");
        Channel = TEXT("official");
        Flags.Append({ TEXT("cell"), TEXT("duplex"), TEXT("buoy"), TEXT("awakened"), TEXT("cen"), TEXT("promise"), TEXT("chart"), TEXT("correctionCopy"), TEXT("valves_sealed"), TEXT("pressure") });
        PumpLeaksFixedMask = 0x5;
        Pressure.bSolved = true;
        bRecLampOn = false;
        VisitedRooms.Append({ TEXT("dock"), TEXT("commons"), TEXT("clinic"), TEXT("pumps") });
        CurrentRoom = TEXT("pumps");
        RecordJournal(TEXT("power"), TEXT("电芯交给活人"), TEXT("已唤醒岑遥并完成泵房均压，面对储气分流阀的生死抉择。"));
        return;
    }
    if (BranchId == TEXT("public"))
    {
        // Full B-route from Act 1 Commons Distributor -> Cargo Lift (PWR/06 + 00:17 Copper Seal) -> Voice Archive -> 270 deg Outer Antenna -> Public Broadcast!
        Flags.Append({ TEXT("cell"), TEXT("duplex"), TEXT("buoy") });
        Duplex.bSolved = true;
        Channel = TEXT("official");
        VisitedRooms.Append({ TEXT("dock"), TEXT("commons") });
        CurrentRoom = TEXT("commons");
        return;
    }
    if (BranchId == TEXT("redacted"))
    {
        Route = TEXT("relay");
        Channel = TEXT("official");
        Flags.Append({ TEXT("cell"), TEXT("duplex"), TEXT("buoy"), TEXT("roster"), TEXT("tape") });
        VisitedRooms.Append({ TEXT("dock"), TEXT("commons"), TEXT("quarters"), TEXT("lift") });
        CurrentRoom = TEXT("lift");
        PendingSpawnTag = TEXT("to_lift");
        RecordJournal(TEXT("power"), TEXT("一条通往站外的路"), TEXT("已向货运升降井供电，准备按直流功率公式修复 48V 直流母线。"));
        return;
    }
    if (BranchId == TEXT("ferrynursery") || BranchId == TEXT("ferrywell"))
    {
        // Divergence in M4 Archive/Antenna: B-route with circuit solved -> Ferry handshake reel -> Outer Antenna beacon!
        Route = TEXT("relay");
        Channel = TEXT("quiet");
        Flags.Append({ TEXT("cell"), TEXT("duplex"), TEXT("buoy"), TEXT("circuit") });
        Circuit.bSolved = true;
        VisitedRooms.Append({ TEXT("dock"), TEXT("commons"), TEXT("lift"), TEXT("archive") });
        CurrentRoom = TEXT("archive");
        PendingSpawnTag = TEXT("to_archive");
        RecordJournal(TEXT("circuit"), TEXT("重接货运母线"), TEXT("升降井已复电，前往声纹档案库为窗外货驳潮汛号录制引航握手歌。"));
        return;
    }
}
