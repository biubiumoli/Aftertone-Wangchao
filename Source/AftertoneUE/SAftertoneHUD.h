#pragma once

#include "CoreMinimal.h"
#include "Styling/SlateBrush.h"
#include "Widgets/SCompoundWidget.h"
#include "AftertoneStoryTypes.h"

class AAftertoneClinicCharacter;
class UAftertoneStorySubsystem;

struct FAftertoneHudRectAuditResult
{
    int32 CheckedCount = 0;
    int32 OverlapCount = 0;
    int32 OutOfBoundsCount = 0;
    TArray<FString> CheckedNames;
    FString Summary;
};

struct FAftertoneCjkAuditResult
{
    int32 CheckedWidgets = 0;
    int32 LeakedCount = 0;
    FString Summary;
};

class SAftertoneHUD : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SAftertoneHUD) {}
        SLATE_ARGUMENT(TWeakObjectPtr<AAftertoneClinicCharacter>, OwnerCharacter)
        SLATE_ARGUMENT(TWeakObjectPtr<UAftertoneStorySubsystem>, StorySubsystem)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs);
    void RebuildDynamicSections();
    void InvalidateLocalizedPanels();
    void PushToast(const FString& Message);
    void PushAchievementToast(const FString& Title, const FString& Desc);
    bool IsAchievementToastVisible() const { return AchToastTimer > 0.f; }
    void ShowOpeningTitleCard(const FString& Line1, const FString& Line2, float DurationSec = 6.5f);
    void ShowAreaBanner(const FString& Title, const FString& Subtitle, float DurationSec = 2.6f);
    void ClearTransientBanners();
    void OpenJournalOnTab(int32 TabIdx);
    void StepJournalTab(int32 Delta);
    int32 GetActiveJournalTab() const { return ActiveJournalTab; }
    bool GetSettingsTabButtonScreenCenter(int32 TabIdx, FVector2D& OutScreenPos) const;
    bool ClickDeduceCardFromQA(FName CardId);
    bool IsEchoBannerTopDocked() const;
    int32 GetSettingsRebuildCount() const { return SettingsRebuildCount; }
    int32 GetVoiceprintRebuildCount() const { return VoiceprintRebuildCount; }
    bool IsSettingsBodyPopulated() const;
    FAftertoneHudRectAuditResult AuditVisibleHudOverlaps() const;
    FAftertoneCjkAuditResult AuditVisibleCjkLeaks() const;
    static void AuditWidgetTreeForCjkLeaks(const TSharedRef<SWidget>& Root, FAftertoneCjkAuditResult& InOutResult, const FString& ScopeTag);

    // Phase 2 A3: Read-only 512x256 Slate telemetry panels rendered onto 3D machine UWidgetComponents
    static TSharedRef<SWidget> CreateDiegeticScreenWidget(FName ScreenId, UAftertoneStorySubsystem* Story);

    virtual void Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime) override;
    virtual bool SupportsKeyboardFocus() const override { return true; }
    virtual FReply OnKeyDown(const FGeometry& MyGeometry, const FKeyEvent& InKeyEvent) override;
    virtual FReply OnMouseButtonDown(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent) override;

private:
    FSlateFontInfo MakeCJKFont(int32 Size) const;
    FSlateFontInfo MakeDisplayFont(int32 Size) const;
    FSlateFontInfo MakeMonoFont(int32 Size) const;
    FSlateFontInfo MakeSubtitleFont(int32 BaseSize) const;
    TSharedRef<SWidget> BuildMorseStrip(const FString& Code, const FLinearColor& BarColor) const;
    TSharedRef<SWidget> BuildTankColumn(const FString& Label, float CurrentMPa, float MaxMPa, float TargetMPa, float VolumeL, float BoxWidth, const FLinearColor& FillColor) const;
    TSharedRef<SWidget> BuildEndingsGalleryStrip() const;
    TSharedRef<SWidget> BuildTimelineBranchStrip(bool bForEnding);

    void RebuildDuplexPanel();
    void RebuildVoiceprintPanel();
    void RebuildPressurePanel();
    void RebuildResonancePanel();
    void RebuildLampPanel();
    void RebuildCircuitPanel();
    void RebuildSignalPanel();
    void RebuildPipePanel();
    void RebuildTapeEditPanel();
    void RebuildOrbitDockPanel();
    void RebuildDeductionPanel();
    void RebuildMorseLampPanel();
    void RebuildEndingOverlay();
    void RebuildIntroFilmOverlay();
    void RebuildTitleScreenOverlay();
    void RebuildPauseMenuOverlay();
    void RebuildSettingsOverlay();
    TSharedRef<SWidget> BuildGraphicsQualityBar();
    FVector2D ComputeAdaptiveCinemaBoxSize(bool bForEndingFilm) const;
    TSharedRef<SWidget> BuildCinemaViewportWidget(float Width, float Height);

    TWeakObjectPtr<AAftertoneClinicCharacter> CharacterPtr;
    TWeakObjectPtr<UAftertoneStorySubsystem> StoryPtr;

    TSharedPtr<class SVerticalBox> ChoicesBox;
    TSharedPtr<class SVerticalBox> JournalEntriesBox;
    TSharedPtr<class SVerticalBox> DuplexBodyBox;
    TSharedPtr<class SVerticalBox> VoiceprintBodyBox;
    TSharedPtr<class SVerticalBox> PressureBodyBox;
    TSharedPtr<class SVerticalBox> ResonanceBodyBox;
    TSharedPtr<class SVerticalBox> LampBodyBox;
    TSharedPtr<class SVerticalBox> CircuitBodyBox;
    TSharedPtr<class SVerticalBox> SignalBodyBox;
    TSharedPtr<class SVerticalBox> PipeBodyBox;
    TSharedPtr<class SVerticalBox> TapeEditBodyBox;
    TSharedPtr<class SVerticalBox> OrbitDockBodyBox;
    TSharedPtr<class SVerticalBox> DeductionBodyBox;
    TSharedPtr<class SVerticalBox> MorseLampBodyBox;
    TSharedPtr<class SVerticalBox> EndingBodyBox;
    TSharedPtr<class SVerticalBox> IntroBodyBox;
    TSharedPtr<class SVerticalBox> TitleBodyBox;
    TSharedPtr<class SVerticalBox> PauseBodyBox;
    TSharedPtr<class SVerticalBox> SettingsBodyBox;
    TSharedPtr<class SBox> PipeMorseSlot;
    TSharedPtr<class SBox> MorseLampStripSlot;

    // Live HUD panel handles for real 2D Slate bounding-box anti-overlap auditing
    TSharedPtr<SWidget> TopLeftCardWidget;
    TSharedPtr<SWidget> TopRightCardWidget;
    TSharedPtr<SWidget> BottomRightCardWidget;
    TSharedPtr<SWidget> TopCenterEchoCardWidget;
    TSharedPtr<SWidget> TopCenterToastCardWidget;
    TSharedPtr<SWidget> AchievementToastCardWidget;
    TSharedPtr<SWidget> BottomInspectCardWidget;
    TSharedPtr<SWidget> BottomEchoCardWidget;
    TSharedPtr<SWidget> JournalCardWidget;
    TSharedPtr<SWidget> VoiceprintCardWidget;
    TSharedPtr<SWidget> PressureCardWidget;
    TSharedPtr<SWidget> CircuitCardWidget;
    TSharedPtr<SWidget> TitleBranchStripWidget;
    TSharedPtr<SWidget> TitleBranchButtons[3];
    TSharedPtr<SWidget> EndingBranchStripWidget;
    TSharedPtr<SWidget> EndingBranchButtons[3];
    TSharedPtr<SWidget> EndingArrivalCardWidget;
    TSharedPtr<SWidget> CinemaVideoBoxWidget;
    TSharedPtr<SWidget> CinemaSubtitleCardWidget;
    TSharedPtr<SWidget> CinemaTitleCardWidget;
    TSharedPtr<SWidget> CinemaTitleKickerWidget;
    TSharedPtr<SWidget> CinemaTitleMainWidget;
    TSharedPtr<SWidget> CinemaTitleSubWidget;
    TSharedPtr<SWidget> CinemaFooterTextWidget;
    TSharedPtr<SWidget> CinemaSkipButtonWidget;
    TSharedPtr<SWidget> SettingsTabButtons[4];

    FSlateBrush EndingVideoBrush;

    bool bPipeStage1Built = false;
    bool bPipeStage2Built = false;
    bool bTapePanelBuilt = false;
    bool bMorsePanelBuilt = false;
    bool bVoiceprintPanelBuilt = false;
    FString LastPipeKnockSeq;
    FString LastMorseInputCode;
    int32 SettingsRebuildCount = 0;
    int32 VoiceprintRebuildCount = 0;

    FString ToastMessage;
    float ToastTimer = 0.f;
    FString AchToastTitle;
    FString AchToastDesc;
    float AchToastTimer = 0.f;
    FString OpeningLine1;
    FString OpeningLine2;
    float OpeningTimer = 0.f;
    FString AreaBannerTitle;
    FString AreaBannerSubtitle;
    float AreaBannerTimer = 0.f;
    float AreaBannerDuration = 2.6f;
    float PulsePhase = 0.f;
    int32 ActiveJournalTab = 0; // 0=Voyage Log, 1=Acoustic Archive (12), 2=7-Ending Gallery, 3=00:17 Contradiction Board
    FName SelectedDeduceCard = NAME_None;

    // P0 Smooth HUD panel reveal alphas (0..1)
    float ConsoleFadeAlpha = 0.f;
    float DialogueFadeAlpha = 0.f;
    float InspectFadeAlpha = 0.f;
    float JournalFadeAlpha = 0.f;
    FVector2D LastCinemaViewportLocalSize = FVector2D::ZeroVector;
};
