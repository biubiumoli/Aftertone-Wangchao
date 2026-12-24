#include "AftertonePlatformSubsystem.h"
#include "AftertoneLoc.h"
#include "AftertoneStorySubsystem.h"

#include "Dom/JsonObject.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformProcess.h"
#include "Misc/CommandLine.h"
#include "Misc/DateTime.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

#if PLATFORM_WINDOWS
#include "Windows/AllowWindowsPlatformTypes.h"
#include <windows.h>
#include "Windows/HideWindowsPlatformTypes.h"
#else
#include <cstdio>
#endif

#if AFTERTONE_ENABLE_STEAMWORKS
#include "Engine/GameInstance.h"
#include "TimerManager.h"
#include "OnlineSubsystem.h"
#include "OnlineSubsystemTypes.h"
#include "Interfaces/OnlineAchievementsInterface.h"
#include "Interfaces/OnlineIdentityInterface.h"
#endif

const TArray<FAftertoneAchievementDef>& UAftertonePlatformSubsystem::GetAchievementCatalog()
{
    static const TArray<FAftertoneAchievementDef> Catalog = {
        {
            TEXT("ACH_WAKE_CENYAO"),
            TEXT("醒来的人"),
            TEXT("在低温诊疗室冷休眠舱唤醒沉睡的岑遥。"),
            false
        },
        {
            TEXT("ACH_FIRST_SONAR_ECHO"),
            TEXT("三短一长"),
            TEXT("首次使用贴壁听诊器锁定舱壁后的空间声学残响。"),
            false
        },
        {
            TEXT("ACH_SINGLE_CELL_CHOICE"),
            TEXT("烧结抉择"),
            TEXT("在潮汐大厅主配电台完成单电芯分区供电抉择。"),
            false
        },
        {
            TEXT("ACH_COPPER_0017"),
            TEXT("机械齿痕 00:17"),
            TEXT("用石墨亲手拓印显影铜盘边缘的 00:17 独立签章。"),
            false
        },
        {
            TEXT("ACH_VOICEPRINT_SYNC"),
            TEXT("重复的换气声"),
            TEXT("在双盘磁带机完成广播与演习原带的声纹叠轨校准。"),
            false
        },
        {
            TEXT("ACH_HYD04_BALANCED"),
            TEXT("玻意耳均压"),
            TEXT("完成 HYD/04 氮气背压气液蓄能双缸 4.00 MPa 压差平衡。"),
            false
        },
        {
            TEXT("ACH_PWR06_ISOLATED"),
            TEXT("兆欧表断弧"),
            TEXT("用 500V 兆欧表隔离碳化闪络支路并恢复货梯供电。"),
            false
        },
        {
            TEXT("ACH_MAG09_UNREDACTED"),
            TEXT("原盘不删节"),
            TEXT("在 MAG/09 磁带机封装未删节的事故原盘。"),
            true
        },
        {
            TEXT("ACH_UV_FORENSICS_ALL"),
            TEXT("365 nm 全域勘验"),
            TEXT("使用 365 nm 紫外灯勘验全站全部 6 处隐形荧光暗记。"),
            false
        },
        {
            TEXT("ACH_CONTRADICTION_MASTER"),
            TEXT("00:17 矛盾闭环"),
            TEXT("在调查板完成全部 4 组关键矛盾连线推演。"),
            false
        },
        {
            TEXT("ACH_RADIO_ARCHIVIST"),
            TEXT("轨道短波捕手"),
            TEXT("调频收听全部 4 组东海近岸、货轮与苗圃短波信号。"),
            false
        },
        {
            TEXT("ACH_FIRST_ARRIVAL"),
            TEXT("望潮归港"),
            TEXT("首次完成航程并达成任意归港结局。"),
            false
        },
        {
            TEXT("ACH_TRUE_ALLHANDS"),
            TEXT("全员归航"),
            TEXT("达成真结局《全员归航》，将望潮号上的每一个人带回港口。"),
            true
        },
        {
            TEXT("ACH_FERRY_NURSERY"),
            TEXT("摆渡第七苗圃"),
            TEXT("达成苗圃护送结局《摆渡第七苗圃》。"),
            true
        },
        {
            TEXT("ACH_SEVEN_ECHOES_ALL"),
            TEXT("七道余响"),
            TEXT("跨周目集齐全部 7 个望潮号归港结局档案。"),
            false
        },
        {
            TEXT("ACH_NO_HINT_DETECTIVE"),
            TEXT("独立勘查员"),
            TEXT("全程未使用任何机台提示且完成充分取证并达成归港结局。"),
            false
        }
    };
    return Catalog;
}

const FAftertoneAchievementDef* UAftertonePlatformSubsystem::FindAchievementDef(FName AchievementId)
{
    if (AchievementId.IsNone()) return nullptr;
    for (const FAftertoneAchievementDef& Def : GetAchievementCatalog())
    {
        if (Def.Id == AchievementId)
        {
            return &Def;
        }
    }
    return nullptr;
}

int32 UAftertonePlatformSubsystem::GetTotalAchievementCount()
{
    return GetAchievementCatalog().Num();
}

void UAftertonePlatformSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    LedgerPathOverride.Empty();
    bSteamOnlineReady = false;
    bSteamQueryComplete = false;
    bSteamWriteInFlight = false;
#if AFTERTONE_ENABLE_STEAMWORKS
    bSteamQueryInFlight = false;
    SteamRetryAttempts = 0;
    ClearSteamRetryTimer();
#endif
    bSuppressRemotePush = false;
    bLedgerDirty = false;
    SteamSyncedIds.Empty();
    PendingSteamPushIds.Empty();
    LoadLedgerFromDisk();
    TryInitSteamBackend();
}

void UAftertonePlatformSubsystem::Deinitialize()
{
#if AFTERTONE_ENABLE_STEAMWORKS
    ClearSteamRetryTimer();
    bSteamQueryInFlight = false;
    SteamRetryAttempts = 0;
#endif
    FlushPendingLedgerSave();
    OnAchievementUnlocked.Clear();
    bSteamOnlineReady = false;
    bSteamQueryComplete = false;
    bSteamWriteInFlight = false;
    Super::Deinitialize();
}

bool UAftertonePlatformSubsystem::IsSteamworksCompiledIn()
{
#if AFTERTONE_ENABLE_STEAMWORKS
    return true;
#else
    return false;
#endif
}

bool UAftertonePlatformSubsystem::IsSteamBackendActive() const
{
    return bSteamOnlineReady;
}

FString UAftertonePlatformSubsystem::GetActiveBackendName() const
{
    return bSteamOnlineReady ? TEXT("Steamworks") : TEXT("LocalLedger");
}

FString UAftertonePlatformSubsystem::GetPlayerFacingStorageLabel() const
{
    return ALOC(bSteamOnlineReady ? TEXT("Steam 云成就同步") : TEXT("本地成就档案"));
}

bool UAftertonePlatformSubsystem::ShouldSuppressRemotePush() const
{
    if (bSuppressRemotePush || !LedgerPathOverride.IsEmpty())
    {
        return true;
    }
    const FString Cmd = FCommandLine::Get();
    if (Cmd.Contains(TEXT("-Walkthrough="), ESearchCase::IgnoreCase)
        || Cmd.Contains(TEXT("-QAScenario="), ESearchCase::IgnoreCase))
    {
        return true;
    }
    return false;
}

TArray<FString> UAftertonePlatformSubsystem::GetCloudSaveFiles()
{
    return {
        TEXT("aftertone_slot0.json"),
        TEXT("aftertone_endings.json"),
        TEXT("aftertone_acoustics.json"),
        TEXT("aftertone_achievements.json")
    };
}

#if AFTERTONE_ENABLE_STEAMWORKS
void UAftertonePlatformSubsystem::ClearSteamRetryTimer()
{
    if (UGameInstance* GI = GetGameInstance())
    {
        GI->GetTimerManager().ClearTimer(SteamRetryTimerHandle);
    }
}

void UAftertonePlatformSubsystem::ScheduleSteamRetry()
{
    if (ShouldSuppressRemotePush() || bSteamQueryInFlight || bSteamWriteInFlight)
    {
        return;
    }
    if (SteamRetryAttempts >= MaxSteamRetryAttempts)
    {
        UE_LOG(LogTemp, Warning, TEXT("[AftertonePlatform] Steam retry budget exhausted (%d/%d); staying on LocalLedger."), SteamRetryAttempts, MaxSteamRetryAttempts);
        return;
    }
    UGameInstance* GI = GetGameInstance();
    if (!GI) return;
    FTimerManager& TM = GI->GetTimerManager();
    if (TM.IsTimerActive(SteamRetryTimerHandle))
    {
        return; // Single-flight guard: only one retry timer in flight at any time
    }
    static constexpr float BackoffSec[MaxSteamRetryAttempts] = { 3.f, 10.f, 30.f, 30.f, 30.f };
    const float Delay = BackoffSec[FMath::Clamp(SteamRetryAttempts, 0, MaxSteamRetryAttempts - 1)];
    ++SteamRetryAttempts;
    UE_LOG(LogTemp, Display, TEXT("[AftertonePlatform] Scheduling Steam retry %d/%d in %.0fs."), SteamRetryAttempts, MaxSteamRetryAttempts, Delay);
    TM.SetTimer(SteamRetryTimerHandle, this, &UAftertonePlatformSubsystem::HandleSteamRetryTimer, Delay, false);
}

void UAftertonePlatformSubsystem::HandleSteamRetryTimer()
{
    if (ShouldSuppressRemotePush() || bSteamQueryInFlight || bSteamWriteInFlight)
    {
        return;
    }
    if (!bSteamOnlineReady || !bSteamQueryComplete)
    {
        TryInitSteamBackend();
    }
    else if (PendingSteamPushIds.Num() > 0)
    {
        SyncPendingAchievementsToSteam();
    }
}
#endif

void UAftertonePlatformSubsystem::TryInitSteamBackend()
{
#if AFTERTONE_ENABLE_STEAMWORKS
    if (bSteamQueryInFlight || bSteamWriteInFlight)
    {
        return;
    }
    // Never call SteamAPI_RestartAppIfNecessary(); gracefully fall back to LocalLedger if Steam client is offline.
    IOnlineSubsystem* OSS = IOnlineSubsystem::Get(STEAM_SUBSYSTEM);
    if (OSS && OSS->GetAchievementsInterface().IsValid() && OSS->GetIdentityInterface().IsValid())
    {
        const FUniqueNetIdPtr UserId = OSS->GetIdentityInterface()->GetUniquePlayerId(0);
        if (UserId.IsValid())
        {
            bSteamOnlineReady = true;
            bSteamQueryInFlight = true;
            UE_LOG(LogTemp, Display, TEXT("[AftertonePlatform] Steamworks OnlineSubsystem active (user=%s); querying remote achievements."), *UserId->ToDebugString());

            // Async query remote state before any backfill writes (required by UE FOnlineAchievementsSteam!)
            TWeakObjectPtr<UAftertonePlatformSubsystem> WeakSelf(this);
            OSS->GetAchievementsInterface()->QueryAchievements(
                *UserId,
                FOnQueryAchievementsCompleteDelegate::CreateLambda([WeakSelf](const FUniqueNetId& PlayerId, const bool bSuccess)
                {
                    if (!WeakSelf.IsValid()) return;
                    UAftertonePlatformSubsystem* Self = WeakSelf.Get();
                    Self->bSteamQueryInFlight = false;
                    Self->bSteamQueryComplete = bSuccess;
                    if (!bSuccess)
                    {
                        UE_LOG(LogTemp, Warning, TEXT("[AftertonePlatform] Steam QueryAchievements failed; keeping local ledger & scheduling backoff retry."));
                        Self->ScheduleSteamRetry();
                        return;
                    }
                    Self->SteamRetryAttempts = 0;
                    Self->ClearSteamRetryTimer();

                    IOnlineSubsystem* CurOSS = IOnlineSubsystem::Get(STEAM_SUBSYSTEM);
                    if (CurOSS && CurOSS->GetAchievementsInterface().IsValid())
                    {
                        TArray<FOnlineAchievement> RemoteAchs;
                        if (CurOSS->GetAchievementsInterface()->GetCachedAchievements(PlayerId, RemoteAchs) == EOnlineCachedResult::Success)
                        {
                            bool bMergedFromRemote = false;
                            for (const FOnlineAchievement& RA : RemoteAchs)
                            {
                                const FName Aid(*RA.Id);
                                if (RA.Progress >= 100.0 && FindAchievementDef(Aid))
                                {
                                    Self->SteamSyncedIds.Add(Aid);
                                    if (!Self->UnlockedTimestampsUtc.Contains(Aid))
                                    {
                                        Self->UnlockedTimestampsUtc.Add(Aid, FDateTime::UtcNow().ToIso8601());
                                        bMergedFromRemote = true;
                                    }
                                }
                            }
                            if (bMergedFromRemote && Self->ShouldPersistToDisk())
                            {
                                Self->SaveLedgerToDisk();
                            }
                        }
                    }

                    // Queue any locally unlocked achievements missing on Steam for backfill sync (guarded by ShouldSuppressRemotePush!)
                    if (!Self->ShouldSuppressRemotePush())
                    {
                        for (const TPair<FName, FString>& Pair : Self->UnlockedTimestampsUtc)
                        {
                            if (!Self->SteamSyncedIds.Contains(Pair.Key))
                            {
                                Self->PendingSteamPushIds.Add(Pair.Key);
                            }
                        }
                        Self->SyncPendingAchievementsToSteam();
                    }
                }));
            return;
        }
    }
    UE_LOG(LogTemp, Display, TEXT("[AftertonePlatform] Steamworks compiled in but Steam session unavailable; using LocalLedger fallback and scheduling retry."));
    ScheduleSteamRetry();
#else
    bSteamOnlineReady = false;
#endif
}

void UAftertonePlatformSubsystem::SyncPendingAchievementsToSteam()
{
#if AFTERTONE_ENABLE_STEAMWORKS
    if (ShouldSuppressRemotePush())
    {
        return;
    }
    if (!bSteamOnlineReady || !bSteamQueryComplete)
    {
        if (PendingSteamPushIds.Num() > 0)
        {
            ScheduleSteamRetry();
        }
        return;
    }
    if (bSteamWriteInFlight || PendingSteamPushIds.Num() == 0)
    {
        return;
    }

    IOnlineSubsystem* OSS = IOnlineSubsystem::Get(STEAM_SUBSYSTEM);
    if (!OSS) { ScheduleSteamRetry(); return; }
    IOnlineIdentityPtr Identity = OSS->GetIdentityInterface();
    IOnlineAchievementsPtr Achievements = OSS->GetAchievementsInterface();
    if (!Identity.IsValid() || !Achievements.IsValid()) { ScheduleSteamRetry(); return; }
    const FUniqueNetIdPtr UserId = Identity->GetUniquePlayerId(0);
    if (!UserId.IsValid()) { ScheduleSteamRetry(); return; }

    TArray<FName> BatchIds = PendingSteamPushIds.Array();
    FOnlineAchievementsWriteRef WriteObj = MakeShared<FOnlineAchievementsWrite>();
    for (const FName& Aid : BatchIds)
    {
        WriteObj->SetFloatStat(Aid, 100.0f);
    }

    bSteamWriteInFlight = true;
    TWeakObjectPtr<UAftertonePlatformSubsystem> WeakSelf(this);
    Achievements->WriteAchievements(
        *UserId,
        WriteObj,
        FOnAchievementsWrittenDelegate::CreateLambda([WeakSelf, BatchIds](const FUniqueNetId&, bool bWasSuccessful)
        {
            if (!WeakSelf.IsValid()) return;
            UAftertonePlatformSubsystem* Self = WeakSelf.Get();
            Self->bSteamWriteInFlight = false;
            if (bWasSuccessful)
            {
                Self->SteamRetryAttempts = 0;
                Self->ClearSteamRetryTimer();
                for (const FName& Aid : BatchIds)
                {
                    Self->SteamSyncedIds.Add(Aid);
                    Self->PendingSteamPushIds.Remove(Aid);
                }
                if (Self->PendingSteamPushIds.Num() > 0 && !Self->ShouldSuppressRemotePush())
                {
                    Self->SyncPendingAchievementsToSteam();
                }
            }
            else
            {
                UE_LOG(LogTemp, Warning, TEXT("[AftertonePlatform] Steam WriteAchievements failed for %d pending achievements; scheduling backoff retry."), BatchIds.Num());
                Self->ScheduleSteamRetry();
            }
        }));
#endif
}

void UAftertonePlatformSubsystem::TryPushSteamAchievement(FName AchievementId)
{
#if AFTERTONE_ENABLE_STEAMWORKS
    if (AchievementId.IsNone() || ShouldSuppressRemotePush() || SteamSyncedIds.Contains(AchievementId))
    {
        return;
    }
    PendingSteamPushIds.Add(AchievementId);
    SyncPendingAchievementsToSteam();
#else
    (void)AchievementId;
#endif
}

FString UAftertonePlatformSubsystem::GetDefaultLedgerFilePath()
{
    return FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("SaveGames/aftertone_achievements.json"));
}

FString UAftertonePlatformSubsystem::GetActiveLedgerFilePath() const
{
    return LedgerPathOverride.IsEmpty() ? GetDefaultLedgerFilePath() : LedgerPathOverride;
}

void UAftertonePlatformSubsystem::SetLedgerPathOverride(const FString& InPath)
{
    LedgerPathOverride = InPath;
}

void UAftertonePlatformSubsystem::ClearLedgerPathOverride()
{
    LedgerPathOverride.Empty();
}

void UAftertonePlatformSubsystem::ResetAllInMemoryForQA()
{
    UnlockedTimestampsUtc.Empty();
    PendingSteamPushIds.Empty();
    bLedgerDirty = false;
}

bool UAftertonePlatformSubsystem::ShouldPersistToDisk() const
{
    if (!LedgerPathOverride.IsEmpty())
    {
        return true;
    }
    const FString Cmd = FCommandLine::Get();
    if (Cmd.Contains(TEXT("-Walkthrough="), ESearchCase::IgnoreCase)
        || Cmd.Contains(TEXT("-QAScenario="), ESearchCase::IgnoreCase))
    {
        return false;
    }
    return true;
}

bool UAftertonePlatformSubsystem::AtomicReplaceFile(const FString& TmpPath, const FString& TargetPath)
{
#if PLATFORM_WINDOWS
    return ::MoveFileExW(*TmpPath, *TargetPath, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH) != 0;
#else
    const FTCHARToUTF8 TmpUtf8(*TmpPath);
    const FTCHARToUTF8 DstUtf8(*TargetPath);
    return std::rename(TmpUtf8.Get(), DstUtf8.Get()) == 0;
#endif
}

bool UAftertonePlatformSubsystem::LoadLedgerFromDisk()
{
    UnlockedTimestampsUtc.Empty();
    bLedgerDirty = false;
    const FString Path = GetActiveLedgerFilePath();
    FString Raw;
    if (!FFileHelper::LoadFileToString(Raw, *Path))
    {
        return false;
    }

    TSharedPtr<FJsonObject> Root;
    const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Raw);
    if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
    {
        UE_LOG(LogTemp, Warning, TEXT("[AftertonePlatform] Malformed achievement ledger JSON at %s"), *Path);
        return false;
    }

    const TSharedPtr<FJsonObject>* UnlockedObj = nullptr;
    if (Root->TryGetObjectField(TEXT("unlocked"), UnlockedObj) && UnlockedObj && UnlockedObj->IsValid())
    {
        for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : (*UnlockedObj)->Values)
        {
            const FName AchId(*Pair.Key);
            if (!FindAchievementDef(AchId))
            {
                continue;
            }
            FString Ts;
            if (Pair.Value.IsValid() && Pair.Value->TryGetString(Ts) && !Ts.TrimStartAndEnd().IsEmpty())
            {
                UnlockedTimestampsUtc.Add(AchId, Ts);
            }
            else
            {
                UnlockedTimestampsUtc.Add(AchId, TEXT("unlocked"));
            }
        }
    }
    return true;
}

bool UAftertonePlatformSubsystem::SaveLedgerToDisk()
{
    TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
    Root->SetNumberField(TEXT("schemaVersion"), 1);
    Root->SetStringField(TEXT("backend"), GetActiveBackendName());

    TSharedRef<FJsonObject> UnlockedObj = MakeShared<FJsonObject>();
    for (const FAftertoneAchievementDef& Def : GetAchievementCatalog())
    {
        if (const FString* Ts = UnlockedTimestampsUtc.Find(Def.Id))
        {
            UnlockedObj->SetStringField(Def.Id.ToString(), *Ts);
        }
    }
    Root->SetObjectField(TEXT("unlocked"), UnlockedObj);

    FString OutJson;
    const TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutJson);
    if (!FJsonSerializer::Serialize(Root, Writer))
    {
        bLedgerDirty = true;
        return false;
    }

    const FString Path = GetActiveLedgerFilePath();
    const FString Dir = FPaths::GetPath(Path);
    IFileManager::Get().MakeDirectory(*Dir, true);

    const FString TmpPath = FString::Printf(TEXT("%s.%u.tmp"), *Path, FPlatformProcess::GetCurrentProcessId());
    if (!FFileHelper::SaveStringToFile(OutJson, *TmpPath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
    {
        bLedgerDirty = true;
        return false;
    }
    if (!AtomicReplaceFile(TmpPath, Path))
    {
        IFileManager::Get().Delete(*TmpPath, false, true);
        bLedgerDirty = true;
        return false;
    }
    bLedgerDirty = false;
    return true;
}

bool UAftertonePlatformSubsystem::FlushPendingLedgerSave()
{
    if (!bLedgerDirty || !ShouldPersistToDisk())
    {
        return !bLedgerDirty;
    }
    return SaveLedgerToDisk();
}

bool UAftertonePlatformSubsystem::UnlockAchievement(FName AchievementId)
{
    const FAftertoneAchievementDef* Def = FindAchievementDef(AchievementId);
    if (!Def)
    {
        return false;
    }
    if (UnlockedTimestampsUtc.Contains(AchievementId))
    {
        // Retry dirty save or pending Steam push silently without ever re-emitting a Toast!
        FlushPendingLedgerSave();
        TryPushSteamAchievement(AchievementId);
        return false;
    }

    const FString NowUtc = FDateTime::UtcNow().ToIso8601();
    UnlockedTimestampsUtc.Add(AchievementId, NowUtc);

    if (ShouldPersistToDisk())
    {
        if (!SaveLedgerToDisk())
        {
            UE_LOG(LogTemp, Warning, TEXT("[AftertonePlatform] Failed to persist achievement ledger for %s; marked dirty for retry."), *AchievementId.ToString());
        }
    }

    TryPushSteamAchievement(AchievementId);
    UE_LOG(LogTemp, Display, TEXT("[Achievement] UNLOCKED id=%s unlocked=%d/%d backend=%s"),
        *AchievementId.ToString(), UnlockedTimestampsUtc.Num(), GetTotalAchievementCount(), *GetActiveBackendName());
    OnAchievementUnlocked.Broadcast(*Def);
    return true;
}

bool UAftertonePlatformSubsystem::IsAchievementUnlocked(FName AchievementId) const
{
    return UnlockedTimestampsUtc.Contains(AchievementId);
}

FString UAftertonePlatformSubsystem::GetUnlockedTimestampUtc(FName AchievementId) const
{
    if (const FString* Found = UnlockedTimestampsUtc.Find(AchievementId))
    {
        return *Found;
    }
    return FString();
}

void UAftertonePlatformSubsystem::SyncFromStoryProgress(const UAftertoneStorySubsystem* Story)
{
    FlushPendingLedgerSave();
    SyncPendingAchievementsToSteam();
    if (!Story) return;

    // Backfill all deterministic achievements when loading legacy Save v5 slots or cross-run archives
    if (Story->HasFlag(TEXT("awakened")))
    {
        UnlockAchievement(TEXT("ACH_WAKE_CENYAO"));
    }
    if (Story->GetUnlockedAcoustics().Num() >= 1 || Story->GetVoyageAcousticCount() >= 1)
    {
        UnlockAchievement(TEXT("ACH_FIRST_SONAR_ECHO"));
    }
    if (!Story->GetRoute().IsNone())
    {
        UnlockAchievement(TEXT("ACH_SINGLE_CELL_CHOICE"));
    }
    if (Story->HasFlag(TEXT("seal")))
    {
        UnlockAchievement(TEXT("ACH_COPPER_0017"));
    }
    if (Story->HasFlag(TEXT("voiceprint_matched")) || Story->HasFlag(TEXT("tape")))
    {
        UnlockAchievement(TEXT("ACH_VOICEPRINT_SYNC"));
    }
    if (Story->HasFlag(TEXT("pressure")))
    {
        UnlockAchievement(TEXT("ACH_HYD04_BALANCED"));
    }
    if (Story->HasFlag(TEXT("circuit")))
    {
        UnlockAchievement(TEXT("ACH_PWR06_ISOLATED"));
    }
    if (Story->HasFlag(TEXT("tapeFull")))
    {
        UnlockAchievement(TEXT("ACH_MAG09_UNREDACTED"));
    }
    if (Story->HasFlag(TEXT("uv_board")) && Story->HasFlag(TEXT("uv_whale")) && Story->HasFlag(TEXT("uv_clinic"))
        && Story->HasFlag(TEXT("uv_pumps")) && Story->HasFlag(TEXT("uv_nursery")) && Story->HasFlag(TEXT("uv_archive")))
    {
        UnlockAchievement(TEXT("ACH_UV_FORENSICS_ALL"));
    }
    if (Story->GetSolvedDeduceCount() >= 4)
    {
        UnlockAchievement(TEXT("ACH_CONTRADICTION_MASTER"));
    }
    if (Story->HasFlag(TEXT("toy_radio_914")) && Story->HasFlag(TEXT("toy_radio_968"))
        && Story->HasFlag(TEXT("toy_radio_1012")) && Story->HasFlag(TEXT("toy_radio_1066")))
    {
        UnlockAchievement(TEXT("ACH_RADIO_ARCHIVIST"));
    }
    if (Story->GetUnlockedEndings().Num() >= 1)
    {
        UnlockAchievement(TEXT("ACH_FIRST_ARRIVAL"));
    }
    if (Story->GetUnlockedEndings().Contains(TEXT("allhands")))
    {
        UnlockAchievement(TEXT("ACH_TRUE_ALLHANDS"));
    }
    if (Story->GetUnlockedEndings().Contains(TEXT("ferrynursery")))
    {
        UnlockAchievement(TEXT("ACH_FERRY_NURSERY"));
    }
    if (Story->GetUnlockedEndings().Num() >= 7)
    {
        UnlockAchievement(TEXT("ACH_SEVEN_ECHOES_ALL"));
    }
}
