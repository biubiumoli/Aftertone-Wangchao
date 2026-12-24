#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "AftertonePlatformSubsystem.generated.h"

class UAftertoneStorySubsystem;

struct FAftertoneAchievementDef
{
    FName Id = NAME_None;
    const TCHAR* CanonicalTitle = nullptr;
    const TCHAR* CanonicalDescription = nullptr;
    bool bHidden = false;
};

DECLARE_MULTICAST_DELEGATE_OneParam(FOnAftertoneAchievementUnlocked, const FAftertoneAchievementDef& /*Def*/);

UCLASS()
class UAftertonePlatformSubsystem : public UGameInstanceSubsystem
{
    GENERATED_BODY()

public:
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;

    static const TArray<FAftertoneAchievementDef>& GetAchievementCatalog();
    static const FAftertoneAchievementDef* FindAchievementDef(FName AchievementId);
    static int32 GetTotalAchievementCount();

    bool UnlockAchievement(FName AchievementId);
    bool IsAchievementUnlocked(FName AchievementId) const;
    FString GetUnlockedTimestampUtc(FName AchievementId) const;
    int32 GetUnlockedAchievementCount() const { return UnlockedTimestampsUtc.Num(); }

    void SyncFromStoryProgress(const UAftertoneStorySubsystem* Story);

    // Independent true-atomic persistence (Saved/SaveGames/aftertone_achievements.json)
    static FString GetDefaultLedgerFilePath();
    FString GetActiveLedgerFilePath() const;
    void SetLedgerPathOverride(const FString& InPath);
    void ClearLedgerPathOverride();
    bool HasLedgerPathOverride() const { return !LedgerPathOverride.IsEmpty(); }
    bool LoadLedgerFromDisk();
    bool SaveLedgerToDisk();
    bool FlushPendingLedgerSave();
    bool IsLedgerDirty() const { return bLedgerDirty; }
    void ResetAllInMemoryForQA();

    // Steamworks / Auto-Cloud contract (safe offline fallback when AFTERTONE_ENABLE_STEAMWORKS == 0)
    static bool IsSteamworksCompiledIn();
    bool IsSteamBackendActive() const;
    FString GetActiveBackendName() const;
    FString GetPlayerFacingStorageLabel() const;
    void SetSuppressRemotePush(bool bSuppress) { bSuppressRemotePush = bSuppress; }
    bool ShouldSuppressRemotePush() const;
    void SyncPendingAchievementsToSteam();
    static TArray<FString> GetCloudSaveFiles();

    FOnAftertoneAchievementUnlocked OnAchievementUnlocked;

private:
    void TryInitSteamBackend();
    void TryPushSteamAchievement(FName AchievementId);
#if AFTERTONE_ENABLE_STEAMWORKS
    void ScheduleSteamRetry();
    void ClearSteamRetryTimer();
    void HandleSteamRetryTimer();
#endif
    bool ShouldPersistToDisk() const;
    static bool AtomicReplaceFile(const FString& TmpPath, const FString& TargetPath);

    TMap<FName, FString> UnlockedTimestampsUtc;
    FString LedgerPathOverride;
    bool bSteamOnlineReady = false;
    bool bSteamQueryComplete = false;
    bool bSteamWriteInFlight = false;
#if AFTERTONE_ENABLE_STEAMWORKS
    bool bSteamQueryInFlight = false;
    int32 SteamRetryAttempts = 0;
    FTimerHandle SteamRetryTimerHandle;
    static constexpr int32 MaxSteamRetryAttempts = 5;
#endif
    bool bSuppressRemotePush = false;
    bool bLedgerDirty = false;
    TSet<FName> SteamSyncedIds;
    TSet<FName> PendingSteamPushIds;
};
