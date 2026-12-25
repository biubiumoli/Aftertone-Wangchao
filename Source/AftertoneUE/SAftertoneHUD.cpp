#include "SAftertoneHUD.h"
#include "AftertoneLoc.h"
#include "AftertoneClinic.h"
#include "AftertonePlatformSubsystem.h"
#include "AftertoneStorySubsystem.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Fonts/CompositeFont.h"
#include "Fonts/SlateFontInfo.h"
#include "HAL/PlatformTime.h"
#include "Input/Events.h"
#include "InputCoreTypes.h"
#include "MediaTexture.h"
#include "Misc/Paths.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SSlider.h"
#include "Widgets/Layout/SBackgroundBlur.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SSpacer.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SLeafWidget.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"
#include "GenericPlatform/GenericApplication.h"
#include "Framework/Application/SlateApplication.h"

// =============================================================================
// v3.2 Unified HUD Design Tokens & Layout Invariants
// Single source of truth for palette, font weights (SIL OFL 1.1), safe margins,
// and global anti-overlap Z-layer docking rules across 1280x720 & 1920x1080.
// =============================================================================
namespace AftertoneHudTokens
{
    static const FLinearColor PanelBg        (0.016f, 0.036f, 0.046f, 0.72f);
    static const FLinearColor PanelBgDeep    (0.012f, 0.028f, 0.038f, 0.89f);
    static const FLinearColor PanelBgCard    (0.022f, 0.048f, 0.060f, 0.84f);
    static const FLinearColor PanelBgDiegetic(0.012f, 0.026f, 0.036f, 0.76f);
    static const FLinearColor AccentTeal     (0.36f,  0.86f,  0.84f,  1.00f);
    static const FLinearColor AccentAmber    (0.96f,  0.74f,  0.30f,  1.00f);
    static const FLinearColor AccentMint     (0.28f,  0.96f,  0.68f,  1.00f);
    static const FLinearColor AccentViolet   (0.70f,  0.50f,  1.00f,  1.00f);
    static const FLinearColor AccentDanger   (0.96f,  0.32f,  0.24f,  1.00f);

// v4.0 C4: Crisp luminous virtual pointer reticle when navigating pointer UI with Gamepad / Steam Deck Left Stick
class SGamepadVirtualCursorWidget : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SGamepadVirtualCursorWidget) {}
        SLATE_ARGUMENT(TWeakObjectPtr<AAftertoneClinicCharacter>, OwnerCharacter)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs)
    {
        CharacterPtr = InArgs._OwnerCharacter;
        SetVisibility(EVisibility::HitTestInvisible);
    }

    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D::ZeroVector; }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry,
        const FSlateRect& MyCullingRect, FSlateWindowElementList& OutDrawElements,
        int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
    {
        if (!CharacterPtr.IsValid() || !CharacterPtr->IsGamepadVirtualCursorVisible())
        {
            return LayerId;
        }
        const FVector2D Size = AllottedGeometry.GetLocalSize();
        if (Size.X <= 1.f || Size.Y <= 1.f) return LayerId;

        const FVector2D Norm = CharacterPtr->GetVirtualCursorNormPos();
        const FVector2D Center(Norm.X * Size.X, Norm.Y * Size.Y);
        const float OuterR = 11.f;
        const int32 Segs = 24;
        TArray<FVector2D> Ring;
        Ring.Reserve(Segs + 1);
        for (int32 i = 0; i <= Segs; ++i)
        {
            const float A = (float(i) / float(Segs)) * 2.f * PI;
            Ring.Add(Center + FVector2D(FMath::Cos(A) * OuterR, FMath::Sin(A) * OuterR));
        }
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId + 1, AllottedGeometry.ToPaintGeometry(),
            Ring, ESlateDrawEffect::None, FLinearColor(0.36f, 0.92f, 0.88f, 0.96f), true, 2.2f);

        // Inner warm gold dot & subtle cardinal ticks
        const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush("WhiteBrush");
        FSlateDrawElement::MakeBox(
            OutDrawElements,
            LayerId + 2,
            AllottedGeometry.ToPaintGeometry(FVector2D(5.f, 5.f), FSlateLayoutTransform(Center - FVector2D(2.5f, 2.5f))),
            WhiteBrush,
            ESlateDrawEffect::None,
            FLinearColor(0.98f, 0.78f, 0.30f, 1.f));
        return LayerId + 3;
    }

private:
    TWeakObjectPtr<AAftertoneClinicCharacter> CharacterPtr;
};
    static const FLinearColor TextPrimary    (0.94f,  0.96f,  0.95f,  1.00f);
    static const FLinearColor TextSecondary  (0.78f,  0.86f,  0.87f,  1.00f);
    static const FLinearColor TextMuted      (0.60f,  0.72f,  0.75f,  1.00f);
    static const FLinearColor BtnDefault     (0.08f,  0.14f,  0.17f,  0.96f);
    static const FLinearColor BtnActive      (0.14f,  0.46f,  0.40f,  1.00f);
    static const FLinearColor BtnSecondary   (0.12f,  0.22f,  0.26f,  0.96f);
    static const FLinearColor BtnDanger      (0.26f,  0.11f,  0.11f,  0.96f);

    static constexpr float SafeMarginX = 24.f;
    static constexpr float SafeMarginY = 20.f;
    static constexpr float TopLeftMaxWidth = 280.f;      // Outer <=308px (right<=332px) -> >=72px clearance to Top-Center at 1280x720!
    static constexpr float TopCenterEchoMaxWidth = 440.f;// Outer <=472px ([404..876] at 1280) -> >=55..120px clear of both corners!
}

namespace
{
// P0 Precision Aerospace Industrial Chrome Frame: 1px hairline border, top glass specular highlight,
// subtle inner vignette edge, and 4 glowing corner registration brackets (┌ ┐ └ ┘)
class SHudChromeFrame : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SHudChromeFrame)
        : _AccentColor(FLinearColor(0.36f, 0.84f, 0.82f, 1.f))
        , _BracketLen(11.f)
    {}
        SLATE_ATTRIBUTE(FLinearColor, AccentColor)
        SLATE_ARGUMENT(float, BracketLen)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs)
    {
        AccentColorAttr = InArgs._AccentColor;
        BracketLen = InArgs._BracketLen;
        SetVisibility(EVisibility::HitTestInvisible);
    }

    virtual FVector2D ComputeDesiredSize(float) const override
    {
        return FVector2D::ZeroVector;
    }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
        FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
    {
        const FVector2D Sz = AllottedGeometry.GetLocalSize();
        if (Sz.X < 8.f || Sz.Y < 8.f) return LayerId;

        const float StyleAlpha = InWidgetStyle.GetColorAndOpacityTint().A;
        if (StyleAlpha <= KINDA_SMALL_NUMBER) return LayerId;

        const FLinearColor Acc = AccentColorAttr.Get();
        const FLinearColor BorderCol(Acc.R, Acc.G, Acc.B, 0.28f * StyleAlpha);
        const FLinearColor TopBevel(0.84f, 0.96f, 0.98f, 0.14f * StyleAlpha);
        const FLinearColor BracketCol(Acc.R, Acc.G, Acc.B, 0.88f * StyleAlpha);
        const float L = FMath::Min(BracketLen, FMath::Min(Sz.X, Sz.Y) * 0.28f);

        // Outer crisp 1px perimeter hairline
        const TArray<FVector2D> Perimeter = {
            FVector2D(0.5f, 0.5f),
            FVector2D(Sz.X - 0.5f, 0.5f),
            FVector2D(Sz.X - 0.5f, Sz.Y - 0.5f),
            FVector2D(0.5f, Sz.Y - 0.5f),
            FVector2D(0.5f, 0.5f)
        };
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
            Perimeter, ESlateDrawEffect::None, BorderCol, true, 1.0f);

        // Subtle glass specular top rim highlight
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
            { FVector2D(L + 4.f, 1.5f), FVector2D(Sz.X - L - 4.f, 1.5f) },
            ESlateDrawEffect::None, TopBevel, true, 1.0f);
        ++LayerId;

        // 4 glowing aerospace corner brackets
        const TArray<FVector2D> TL = { FVector2D(1.f, L), FVector2D(1.f, 1.f), FVector2D(L, 1.f) };
        const TArray<FVector2D> TR = { FVector2D(Sz.X - L, 1.f), FVector2D(Sz.X - 1.f, 1.f), FVector2D(Sz.X - 1.f, L) };
        const TArray<FVector2D> BL = { FVector2D(1.f, Sz.Y - L), FVector2D(1.f, Sz.Y - 1.f), FVector2D(L, Sz.Y - 1.f) };
        const TArray<FVector2D> BR = { FVector2D(Sz.X - L, Sz.Y - 1.f), FVector2D(Sz.X - 1.f, Sz.Y - 1.f), FVector2D(Sz.X - 1.f, Sz.Y - L) };
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(), TL, ESlateDrawEffect::None, BracketCol, true, 1.8f);
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(), TR, ESlateDrawEffect::None, BracketCol, true, 1.8f);
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(), BL, ESlateDrawEffect::None, BracketCol, true, 1.8f);
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(), BR, ESlateDrawEffect::None, BracketCol, true, 1.8f);
        return LayerId + 1;
    }

private:
    TAttribute<FLinearColor> AccentColorAttr;
    float BracketLen = 11.f;
};

// P0 + Phase 1A/1B/1C Precision Orbital Reticle: center dot + expanding focus brackets +
// 3D physical hold tension arc + active [Q] ping ripple + Direct 3D Knock/Morse hold meter
class SOrbitalReticleWidget : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SOrbitalReticleWidget) {}
        SLATE_ATTRIBUTE(bool, IsFocused)
        SLATE_ARGUMENT(TWeakObjectPtr<AAftertoneClinicCharacter>, OwnerCharacter)
        SLATE_ARGUMENT(TWeakObjectPtr<UAftertoneStorySubsystem>, StorySubsystem)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs)
    {
        IsFocusedAttr = InArgs._IsFocused;
        CharacterPtr = InArgs._OwnerCharacter;
        StoryPtr = InArgs._StorySubsystem;
        SetVisibility(EVisibility::HitTestInvisible);
    }

    virtual FVector2D ComputeDesiredSize(float) const override
    {
        return FVector2D(76.f, 76.f);
    }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
        FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
    {
        const FVector2D Sz = AllottedGeometry.GetLocalSize();
        const FVector2D C = Sz * 0.5f;
        const bool bFocused = IsFocusedAttr.Get(false);
        const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");

        const bool bHoldingPhysical = CharacterPtr.IsValid() && CharacterPtr->IsPhysicalHoldActive();
        const float PingAlpha = CharacterPtr.IsValid() ? CharacterPtr->GetAcousticPingAlpha() : 0.f;

        // Expanding [Q] active wall-ping sonar ripple ring
        if (PingAlpha > 0.01f)
        {
            const float T = 1.f - PingAlpha;
            const float R = FMath::Lerp(8.f, 34.f, T);
            const FLinearColor RippleCol(0.32f, 0.96f, 0.84f, PingAlpha * 0.85f);
            TArray<FVector2D> Ring;
            for (int32 s = 0; s <= 28; ++s)
            {
                const float Ang = (static_cast<float>(s) / 28.f) * 2.f * PI;
                Ring.Add(C + FVector2D(FMath::Cos(Ang) * R, FMath::Sin(Ang) * R));
            }
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
                Ring, ESlateDrawEffect::None, RippleCol, true, 1.8f);
            ++LayerId;
        }

        const FLinearColor DotCol = bFocused
            ? FLinearColor(0.98f, 0.78f, 0.34f, 0.98f)
            : FLinearColor(0.90f, 0.96f, 0.96f, 0.72f);

        // Center micro-dot with dark halo for readability over bright windows
        FSlateDrawElement::MakeBox(
            OutDrawElements, LayerId,
            AllottedGeometry.ToPaintGeometry(FVector2D(6.f, 6.f), FSlateLayoutTransform(C - FVector2D(3.f, 3.f))),
            White, ESlateDrawEffect::None, FLinearColor(0.01f, 0.02f, 0.03f, 0.55f));
        ++LayerId;
        FSlateDrawElement::MakeBox(
            OutDrawElements, LayerId,
            AllottedGeometry.ToPaintGeometry(FVector2D(3.5f, 3.5f), FSlateLayoutTransform(C - FVector2D(1.75f, 1.75f))),
            White, ESlateDrawEffect::None, DotCol);
        ++LayerId;

        if (bFocused && !bHoldingPhysical)
        {
            const FLinearColor RingCol(0.96f, 0.76f, 0.32f, 0.88f);
            const float R = 12.5f;
            for (int32 q = 0; q < 4; ++q)
            {
                const float StartDeg = q * 90.f + 16.f;
                const float EndDeg = q * 90.f + 74.f;
                TArray<FVector2D> Arc;
                for (int32 s = 0; s <= 8; ++s)
                {
                    const float Ang = FMath::DegreesToRadians(FMath::Lerp(StartDeg, EndDeg, s / 8.f));
                    Arc.Add(C + FVector2D(FMath::Cos(Ang) * R, FMath::Sin(Ang) * R));
                }
                FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
                    Arc, ESlateDrawEffect::None, RingCol, true, 1.5f);
            }
            ++LayerId;
        }

        // Phase 1B S2: 3D Physical Hold Circular Progress & Tension Arc
        if (bHoldingPhysical && CharacterPtr.IsValid())
        {
            const FAftertoneHoldHudState& H = CharacterPtr->GetHoldHudState();
            const float R = 25.f;
            const FLinearColor TrackCol(0.18f, 0.34f, 0.38f, 0.45f);
            TArray<FVector2D> Track;
            for (int32 s = 0; s <= 36; ++s)
            {
                const float Ang = -PI * 0.5f + (static_cast<float>(s) / 36.f) * 2.f * PI;
                Track.Add(C + FVector2D(FMath::Cos(Ang) * R, FMath::Sin(Ang) * R));
            }
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
                Track, ESlateDrawEffect::None, TrackCol, true, 2.5f);
            ++LayerId;

            if (H.Progress > 0.005f)
            {
                const FLinearColor ArcCol = H.bOverTension
                    ? FLinearColor(1.0f, 0.24f, 0.18f, 1.f)
                    : ((H.Kind == EAftertoneHoldKind::DishBroadcast || H.Kind == EAftertoneHoldKind::DistributorFuse)
                        ? FLinearColor(0.98f, 0.72f, 0.24f, 1.f)
                        : FLinearColor(0.28f, 0.98f, 0.70f, 1.f));
                const int32 Steps = FMath::Max(4, FMath::RoundToInt(H.Progress * 36.f));
                TArray<FVector2D> Fill;
                for (int32 s = 0; s <= Steps; ++s)
                {
                    const float Frac = (static_cast<float>(s) / static_cast<float>(Steps)) * FMath::Clamp(H.Progress, 0.f, 1.f);
                    const float Ang = -PI * 0.5f + Frac * 2.f * PI;
                    Fill.Add(C + FVector2D(FMath::Cos(Ang) * R, FMath::Sin(Ang) * R));
                }
                FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
                    Fill, ESlateDrawEffect::None, ArcCol, true, 3.6f);
                ++LayerId;
            }

            // Stage notch ticks (3 torque notches for Valve, 12 port pips for Dish!)
            if (H.StageTotal == 3 || H.StageTotal == 12)
            {
                for (int32 t = 0; t < H.StageTotal; ++t)
                {
                    const float Ang = -PI * 0.5f + (static_cast<float>(t) / static_cast<float>(H.StageTotal)) * 2.f * PI;
                    const FVector2D P0 = C + FVector2D(FMath::Cos(Ang) * (R - 3.5f), FMath::Sin(Ang) * (R - 3.5f));
                    const FVector2D P1 = C + FVector2D(FMath::Cos(Ang) * (R + 3.5f), FMath::Sin(Ang) * (R + 3.5f));
                    const bool bLit = (t < H.StageIndex);
                    FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
                        { P0, P1 }, ESlateDrawEffect::None,
                        bLit ? FLinearColor(0.32f, 1.0f, 0.72f, 0.95f) : FLinearColor(0.75f, 0.85f, 0.86f, 0.55f), true, 1.6f);
                }
                ++LayerId;
            }

            // Winch tension bar directly below ring
            if (H.Kind == EAftertoneHoldKind::WinchHoist)
            {
                const float BarW = 54.f;
                const float BarY = C.Y + R + 7.f;
                FSlateDrawElement::MakeBox(OutDrawElements, LayerId,
                    AllottedGeometry.ToPaintGeometry(FVector2D(BarW, 5.f), FSlateLayoutTransform(FVector2D(C.X - BarW * 0.5f, BarY))),
                    White, ESlateDrawEffect::None, FLinearColor(0.02f, 0.04f, 0.05f, 0.85f));
                const FLinearColor TCol = H.bOverTension
                    ? FLinearColor(1.0f, 0.22f, 0.18f, 1.f)
                    : (H.Tension > 0.62f ? FLinearColor(0.98f, 0.74f, 0.22f, 1.f) : FLinearColor(0.28f, 0.98f, 0.72f, 1.f));
                FSlateDrawElement::MakeBox(OutDrawElements, LayerId + 1,
                    AllottedGeometry.ToPaintGeometry(FVector2D(BarW * FMath::Clamp(H.Tension, 0.f, 1.f), 5.f), FSlateLayoutTransform(FVector2D(C.X - BarW * 0.5f, BarY))),
                    White, ESlateDrawEffect::None, TCol);
                LayerId += 2;
            }
        }
        // Phase 1A S3: Pure 3D Direct Knock / Direct Morse live hold ring around reticle
        else if (StoryPtr.IsValid() && StoryPtr->IsDirect3DInteractiveConsoleOpen())
        {
            float HoldSec = 0.f;
            float Threshold = 0.32f;
            bool bHeld = false;
            if (StoryPtr->IsResonanceOpen() && StoryPtr->GetResonanceState().bManualKnockStage)
            {
                bHeld = StoryPtr->GetResonanceState().bKnockHolding;
                HoldSec = StoryPtr->GetResonanceState().KnockHoldSec;
                Threshold = 0.32f;
            }
            else if (StoryPtr->IsPipeOpen() && StoryPtr->GetPipeState().bGasSafeLocked)
            {
                bHeld = StoryPtr->GetPipeState().bKnockHolding;
                HoldSec = StoryPtr->GetPipeState().KnockHoldSec;
                Threshold = 0.32f;
            }
            else if (StoryPtr->IsMorseLampOpen())
            {
                bHeld = StoryPtr->GetMorseLampState().bHoldingShutter;
                HoldSec = StoryPtr->GetMorseLampState().HoldSec;
                Threshold = 0.35f;
            }
            else if (StoryPtr->IsLampOpen())
            {
                bHeld = StoryPtr->GetLampState().bHoldingShutter;
                HoldSec = StoryPtr->GetLampState().HoldSec;
                Threshold = 0.35f;
            }
            if (bHeld)
            {
                const float Frac = FMath::Clamp(HoldSec / (Threshold * 1.6f), 0.05f, 1.f);
                const bool bLong = (HoldSec >= Threshold);
                const float R = 21.f;
                const FLinearColor Col = bLong ? FLinearColor(0.98f, 0.76f, 0.26f, 1.f) : FLinearColor(0.30f, 0.98f, 0.76f, 1.f);
                const int32 Steps = FMath::Max(4, FMath::RoundToInt(Frac * 28.f));
                TArray<FVector2D> Arc;
                for (int32 s = 0; s <= Steps; ++s)
                {
                    const float Ang = -PI * 0.5f + (static_cast<float>(s) / static_cast<float>(Steps)) * Frac * 2.f * PI;
                    Arc.Add(C + FVector2D(FMath::Cos(Ang) * R, FMath::Sin(Ang) * R));
                }
                FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
                    Arc, ESlateDrawEffect::None, Col, true, 3.0f);
                ++LayerId;
            }
        }
        return LayerId;
    }

private:
    TAttribute<bool> IsFocusedAttr;
    TWeakObjectPtr<AAftertoneClinicCharacter> CharacterPtr;
    TWeakObjectPtr<UAftertoneStorySubsystem> StoryPtr;
};

// Phase D1: Aspect-safe 2.39:1 cinematic letterbox (strictly during staged Cen Yao awakening; ultrawide auto-yields 0px!)
class SCinemaLetterboxWidget : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SCinemaLetterboxWidget) {}
        SLATE_ARGUMENT(TWeakObjectPtr<AAftertoneClinicCharacter>, OwnerCharacter)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs)
    {
        CharacterPtr = InArgs._OwnerCharacter;
        SetVisibility(EVisibility::HitTestInvisible);
    }

    virtual FVector2D ComputeDesiredSize(float) const override
    {
        return FVector2D::ZeroVector;
    }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
        FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
    {
        if (!CharacterPtr.IsValid()) return LayerId;
        const float Alpha = FMath::Clamp(CharacterPtr->GetCinemaLetterboxAlpha(), 0.f, 1.f);
        if (Alpha <= 0.005f) return LayerId;

        const FVector2D Sz = AllottedGeometry.GetLocalSize();
        const float TargetH = Sz.X / 2.39f;
        const float BarH = FMath::Max(0.f, (Sz.Y - TargetH) * 0.5f) * Alpha;
        if (BarH < 1.f) return LayerId;

        const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");
        const FLinearColor BarCol(0.004f, 0.006f, 0.009f, 0.96f * Alpha);
        FSlateDrawElement::MakeBox(OutDrawElements, LayerId,
            AllottedGeometry.ToPaintGeometry(FVector2D(Sz.X, BarH), FSlateLayoutTransform(FVector2D(0.f, 0.f))),
            White, ESlateDrawEffect::None, BarCol);
        FSlateDrawElement::MakeBox(OutDrawElements, LayerId,
            AllottedGeometry.ToPaintGeometry(FVector2D(Sz.X, BarH), FSlateLayoutTransform(FVector2D(0.f, Sz.Y - BarH))),
            White, ESlateDrawEffect::None, BarCol);
        return LayerId + 1;
    }

private:
    TWeakObjectPtr<AAftertoneClinicCharacter> CharacterPtr;
};

// Phase D2a/D2b: Live 60fps Contact Mic Oscilloscope, Directional Bearing Compass & Lock-On Rail (zero OnStateChanged spam)
class SAcousticRadarWidget : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SAcousticRadarWidget) {}
        SLATE_ARGUMENT(TWeakObjectPtr<AAftertoneClinicCharacter>, OwnerCharacter)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs)
    {
        CharacterPtr = InArgs._OwnerCharacter;
        SetVisibility(EVisibility::HitTestInvisible);
    }

    virtual FVector2D ComputeDesiredSize(float) const override
    {
        return FVector2D(262.f, 126.f);
    }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
        FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
    {
        if (!CharacterPtr.IsValid()) return LayerId;
        const FAftertoneAcousticReading& R = CharacterPtr->GetAcousticReading();
        const float PingAlpha = CharacterPtr->GetAcousticPingAlpha();
        const FVector2D Sz = AllottedGeometry.GetLocalSize();
        const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");
        const double Now = FPlatformTime::Seconds();

        const float ScopeH = 44.f;
        const float MidY = ScopeH * 0.5f;

        // 1. Oscilloscope background & subtle aerospace phosphor grid
        FSlateDrawElement::MakeBox(OutDrawElements, LayerId,
            AllottedGeometry.ToPaintGeometry(FVector2D(Sz.X, ScopeH), FSlateLayoutTransform(FVector2D(0.f, 0.f))),
            White, ESlateDrawEffect::None, FLinearColor(0.012f, 0.028f, 0.034f, 0.92f));
        ++LayerId;

        const FLinearColor GridCol(0.24f, 0.52f, 0.54f, 0.16f);
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
            { FVector2D(2.f, MidY), FVector2D(Sz.X - 2.f, MidY) }, ESlateDrawEffect::None, GridCol, true, 1.0f);
        for (int32 gx = 1; gx < 6; ++gx)
        {
            const float X = Sz.X * (static_cast<float>(gx) / 6.f);
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
                { FVector2D(X, 2.f), FVector2D(X, ScopeH - 2.f) }, ESlateDrawEffect::None, GridCol, true, 1.0f);
        }
        ++LayerId;

        const bool bIsLocked = R.bLocked || R.LockProgress >= 0.98f;
        const FLinearColor WaveCol = bIsLocked
            ? FLinearColor(0.26f, 0.98f, 0.68f, 0.98f)
            : (R.bHasDirection ? FLinearColor(0.98f, 0.76f, 0.28f, 0.96f) : FLinearColor(0.34f, 0.80f, 0.82f, 0.80f));
        const FLinearColor GhostCol(WaveCol.R, WaveCol.G, WaveCol.B, 0.28f);

        const int32 Pts = 44;
        TArray<FVector2D> MainTrace;
        TArray<FVector2D> GhostTrace;
        MainTrace.Reserve(Pts + 1);
        GhostTrace.Reserve(Pts + 1);

        const float Amp = FMath::Clamp(R.Strength, 0.06f, 1.0f) * (ScopeH * 0.40f);
        const float Freq = FMath::Clamp(R.FrequencyHz, 1.8f, 12.f);
        const float PhaseT = static_cast<float>(Now * (3.5 + Freq * 0.65));

        for (int32 i = 0; i <= Pts; ++i)
        {
            const float U = static_cast<float>(i) / static_cast<float>(Pts);
            const float X = 4.f + U * (Sz.X - 8.f);
            const float Window = FMath::Sin(U * PI);
            const float Carrier = FMath::Sin(U * Freq * PI * 2.2f - PhaseT);
            const float Harmonic = 0.36f * FMath::Sin(U * Freq * PI * 5.1f + PhaseT * 1.4f);
            const float Y = MidY - Window * (Carrier + Harmonic) * Amp;
            const float YG = MidY - Window * FMath::Cos(U * Freq * PI * 1.9f - PhaseT * 0.8f) * (Amp * 0.65f);
            MainTrace.Add(FVector2D(X, FMath::Clamp(Y, 3.f, ScopeH - 3.f)));
            GhostTrace.Add(FVector2D(X, FMath::Clamp(YG, 3.f, ScopeH - 3.f)));
        }

        FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
            GhostTrace, ESlateDrawEffect::None, GhostCol, true, 1.1f);
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId + 1, AllottedGeometry.ToPaintGeometry(),
            MainTrace, ESlateDrawEffect::None, WaveCol, true, 1.9f);
        LayerId += 2;

        // 2. Phase 1C S1: True 180-deg Semi-Circular Polar Sonar Arc (-90 .. 0 .. +90 deg) + Active Wall Ping Wave!
        const float SonarTop = ScopeH + 6.f;
        const float SonarH = 64.f;
        const FVector2D Origin(Sz.X * 0.5f, SonarTop + SonarH - 4.f);
        const float MaxR = 54.f;

        FSlateDrawElement::MakeBox(OutDrawElements, LayerId,
            AllottedGeometry.ToPaintGeometry(FVector2D(Sz.X, SonarH), FSlateLayoutTransform(FVector2D(0.f, SonarTop))),
            White, ESlateDrawEffect::None, FLinearColor(0.012f, 0.026f, 0.035f, 0.88f));
        ++LayerId;

        auto DrawSemiArc = [&](float Rad, const FLinearColor& Col, float Thick)
        {
            TArray<FVector2D> Arc;
            for (int32 s = 0; s <= 28; ++s)
            {
                const float Ang = -PI + (static_cast<float>(s) / 28.f) * PI;
                Arc.Add(Origin + FVector2D(FMath::Cos(Ang) * Rad, FMath::Sin(Ang) * Rad));
            }
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(), Arc, ESlateDrawEffect::None, Col, true, Thick);
        };
        DrawSemiArc(MaxR, FLinearColor(0.24f, 0.62f, 0.64f, 0.32f), 1.1f);
        DrawSemiArc(MaxR * 0.66f, FLinearColor(0.24f, 0.62f, 0.64f, 0.22f), 1.0f);
        DrawSemiArc(MaxR * 0.33f, FLinearColor(0.24f, 0.62f, 0.64f, 0.18f), 1.0f);

        // Sweet-spot ±24 deg lock-on cone lines + center axis
        for (float Deg : { -24.f, 0.f, 24.f })
        {
            const float Rad = FMath::DegreesToRadians(-90.f + Deg);
            const FLinearColor LCol = (FMath::IsNearlyZero(Deg))
                ? FLinearColor(0.34f, 0.88f, 0.82f, 0.38f)
                : FLinearColor(0.28f, 0.92f, 0.72f, 0.24f);
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
                { Origin, Origin + FVector2D(FMath::Cos(Rad) * MaxR, FMath::Sin(Rad) * MaxR) }, ESlateDrawEffect::None, LCol, true, 1.0f);
        }
        ++LayerId;

        // Expanding active [Q] wall-ping sonar pulse arc
        if (PingAlpha > 0.01f)
        {
            const float PingR = FMath::Lerp(6.f, MaxR, 1.f - PingAlpha);
            DrawSemiArc(PingR, FLinearColor(0.32f, 1.0f, 0.82f, PingAlpha * 0.92f), 2.2f);
            ++LayerId;
        }

        // v3.3: Directional living/fault seismic reply pulse projected on 180-deg sonar arc!
        const float ReplyAlpha = CharacterPtr->GetPingReplySonarAlpha();
        if (ReplyAlpha > 0.01f)
        {
            const float ReplyDeg = FMath::Clamp(CharacterPtr->GetPingReplyBearingDeg(), -90.f, 90.f);
            const float ReplyRad = FMath::DegreesToRadians(-90.f + ReplyDeg);
            const bool bLiving = CharacterPtr->IsPingReplyLiving();
            const float WavePulse = 0.55f + 0.45f * FMath::Abs(FMath::Sin(static_cast<float>(Now * 7.5)));
            const FLinearColor RepCol = bLiving
                ? FLinearColor(0.24f, 1.0f, 0.72f, ReplyAlpha * WavePulse)
                : FLinearColor(1.0f, 0.34f, 0.20f, ReplyAlpha * WavePulse);
            const FVector2D RepEnd = Origin + FVector2D(FMath::Cos(ReplyRad) * (MaxR * 0.96f), FMath::Sin(ReplyRad) * (MaxR * 0.96f));
            // Bold directional seismic spike vector + concentric echo shockwave at bearing tip!
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
                { Origin, RepEnd }, ESlateDrawEffect::None, RepCol, true, 2.8f);
            const float SpikeW = 4.f + 5.f * WavePulse;
            FSlateDrawElement::MakeBox(OutDrawElements, LayerId + 1,
                AllottedGeometry.ToPaintGeometry(FVector2D(SpikeW, SpikeW), FSlateLayoutTransform(RepEnd - FVector2D(SpikeW * 0.5f, SpikeW * 0.5f))),
                White, ESlateDrawEffect::None, RepCol);
            const float RingR = FMath::Lerp(4.f, 16.f, FMath::Fmod(static_cast<float>(Now * 1.8), 1.0f));
            TArray<FVector2D> RingPts;
            for (int32 s = 0; s <= 16; ++s)
            {
                const float a = (static_cast<float>(s) / 16.f) * 2.f * PI;
                RingPts.Add(RepEnd + FVector2D(FMath::Cos(a) * RingR, FMath::Sin(a) * RingR));
            }
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId + 2, AllottedGeometry.ToPaintGeometry(),
                RingPts, ESlateDrawEffect::None, FLinearColor(RepCol.R, RepCol.G, RepCol.B, ReplyAlpha * 0.75f), true, 1.5f);
            LayerId += 3;
        }

        // Live directional target vector needle & glowing polar blip
        if (R.bHasDirection)
        {
            const float ClampedB = FMath::Clamp(R.BearingDeg, -90.f, 90.f);
            const float Rad = FMath::DegreesToRadians(-90.f + ClampedB);
            const float DistR = FMath::Lerp(MaxR * 0.92f, MaxR * 0.22f, FMath::Clamp(R.Strength, 0.f, 1.f));
            const FVector2D Blip = Origin + FVector2D(FMath::Cos(Rad) * DistR, FMath::Sin(Rad) * DistR);
            const bool bCentered = FMath::Abs(R.BearingDeg) <= 24.f;
            const FLinearColor PipCol = bIsLocked
                ? FLinearColor(0.26f, 1.0f, 0.68f, 1.f)
                : (bCentered ? FLinearColor(0.98f, 0.82f, 0.30f, 1.f) : FLinearColor(0.96f, 0.56f, 0.22f, 0.95f));

            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
                { Origin, Blip }, ESlateDrawEffect::None, FLinearColor(PipCol.R, PipCol.G, PipCol.B, 0.52f), true, 1.5f);
            FSlateDrawElement::MakeBox(OutDrawElements, LayerId + 1,
                AllottedGeometry.ToPaintGeometry(FVector2D(7.f, 7.f), FSlateLayoutTransform(Blip - FVector2D(3.5f, 3.5f))),
                White, ESlateDrawEffect::None, PipCol);
            LayerId += 2;
        }

        // 3. Signature Lock-On Progress Rail
        const float LockY = SonarTop + SonarH + 5.f;
        const float LockH = 5.f;
        FSlateDrawElement::MakeBox(OutDrawElements, LayerId,
            AllottedGeometry.ToPaintGeometry(FVector2D(Sz.X, LockH), FSlateLayoutTransform(FVector2D(0.f, LockY))),
            White, ESlateDrawEffect::None, FLinearColor(0.02f, 0.045f, 0.055f, 0.85f));
        if (R.bDiscoverable && (R.LockProgress > 0.01f || R.bLocked))
        {
            const float FillFrac = R.bLocked ? 1.f : FMath::Clamp(R.LockProgress, 0.f, 1.f);
            const FLinearColor FillCol = R.bLocked
                ? FLinearColor(0.26f, 0.98f, 0.68f, 0.95f)
                : FLinearColor(0.98f, 0.78f, 0.30f, 0.95f);
            FSlateDrawElement::MakeBox(OutDrawElements, LayerId + 1,
                AllottedGeometry.ToPaintGeometry(FVector2D(Sz.X * FillFrac, LockH), FSlateLayoutTransform(FVector2D(0.f, LockY))),
                White, ESlateDrawEffect::None, FillCol);
        }
        return LayerId + 2;
    }

private:
    TWeakObjectPtr<AAftertoneClinicCharacter> CharacterPtr;
};

// v3.3: Interactive Mouse-Draggable Dual-Track Voiceprint Overlay Aligner (Track A Broadcast vs Track B Rehearsal Tape)
class SVisualVoiceprintWidget : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SVisualVoiceprintWidget) {}
        SLATE_ARGUMENT(TWeakObjectPtr<UAftertoneStorySubsystem>, StorySubsystem)
        SLATE_ARGUMENT(TWeakObjectPtr<AAftertoneClinicCharacter>, Character)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs)
    {
        StoryPtr = InArgs._StorySubsystem;
        CharacterPtr = InArgs._Character;
    }

    virtual FVector2D ComputeDesiredSize(float) const override
    {
        return FVector2D(720.f, 112.f);
    }

    virtual FReply OnMouseButtonDown(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent) override
    {
        if (MouseEvent.GetEffectingButton() == EKeys::LeftMouseButton && StoryPtr.IsValid() && !StoryPtr->GetVoiceprintState().bSolved)
        {
            bDragging = true;
            // High-DPI safe local coordinate (immune to Windows/macOS DPI scaling mismatch!)
            DragStartLocalX = MyGeometry.AbsoluteToLocal(MouseEvent.GetScreenSpacePosition()).X;
            DragStartOffsetMs = StoryPtr->GetVoiceprintState().OffsetMs;
            return FReply::Handled().CaptureMouse(SharedThis(this));
        }
        return FReply::Unhandled();
    }

    virtual FReply OnMouseMove(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent) override
    {
        if (bDragging && StoryPtr.IsValid())
        {
            const float Width = FMath::Max(200.f, MyGeometry.GetLocalSize().X - 8.f);
            const float LocalX = MyGeometry.AbsoluteToLocal(MouseEvent.GetScreenSpacePosition()).X;
            const float DeltaPx = LocalX - DragStartLocalX;
            const float DeltaMs = (DeltaPx / Width) * 1200.f;
            StoryPtr->VoiceprintSetOffset(DragStartOffsetMs + DeltaMs);
            return FReply::Handled();
        }
        return FReply::Unhandled();
    }

    virtual FReply OnMouseButtonUp(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent) override
    {
        if (bDragging && MouseEvent.GetEffectingButton() == EKeys::LeftMouseButton)
        {
            bDragging = false;
            return FReply::Handled().ReleaseMouseCapture();
        }
        return FReply::Unhandled();
    }

    virtual void OnMouseCaptureLost(const FCaptureLostEvent& CaptureLostEvent) override
    {
        bDragging = false;
    }

    virtual FReply OnMouseWheel(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent) override
    {
        if (bDragging)
        {
            // Ignore wheel while mouse drag is active so DragStartOffsetMs baseline never drifts!
            return FReply::Handled();
        }
        if (StoryPtr.IsValid() && !StoryPtr->GetVoiceprintState().bSolved)
        {
            const float ClampedWheel = FMath::Clamp(MouseEvent.GetWheelDelta(), -2.0f, 2.0f);
            StoryPtr->VoiceprintShiftOffset(ClampedWheel * 18.f);
            if (CharacterPtr.IsValid())
            {
                CharacterPtr->NotifyVoiceprintWheelScrub();
            }
            return FReply::Handled();
        }
        return FReply::Unhandled();
    }

    static float EvalBreathWave(float T)
    {
        // Authentic 3-syllable broadcast cadence + characteristic sharp intake breath peak at T = 0.50!
        const float BreathEnv = FMath::Exp(-0.5f * FMath::Square((T - 0.50f) / 0.055f));
        const float Speech1 = 0.62f * FMath::Exp(-0.5f * FMath::Square((T - 0.22f) / 0.085f));
        const float Speech2 = 0.58f * FMath::Exp(-0.5f * FMath::Square((T - 0.78f) / 0.080f));
        const float Carrier = FMath::Sin(T * 58.f) + 0.42f * FMath::Sin(T * 127.f) + 0.25f * FMath::Cos(T * 29.f);
        return (BreathEnv * 1.15f + Speech1 + Speech2 + 0.07f) * Carrier * 0.55f;
    }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
        FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
    {
        const FVector2D Sz = AllottedGeometry.GetLocalSize();
        const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");
        const double Now = FPlatformTime::Seconds();

        const FAftertoneVoiceprintState VP = StoryPtr.IsValid() ? StoryPtr->GetVoiceprintState() : FAftertoneVoiceprintState();
        const bool bInPhase = FMath::Abs(VP.OffsetMs) <= 35.0f;
        const float ShiftU = VP.OffsetMs / 1200.0f; // -0.5..+0.5 horizontal shift

        // Dark phosphor oscilloscope backdrop
        FSlateDrawElement::MakeBox(OutDrawElements, LayerId,
            AllottedGeometry.ToPaintGeometry(Sz, FSlateLayoutTransform(FVector2D::ZeroVector)),
            White, ESlateDrawEffect::None, FLinearColor(0.010f, 0.022f, 0.028f, 0.94f));
        ++LayerId;

        const float MidY = Sz.Y * 0.50f;
        const FLinearColor GridCol(0.24f, 0.54f, 0.58f, 0.16f);
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
            { FVector2D(4.f, MidY), FVector2D(Sz.X - 4.f, MidY) }, ESlateDrawEffect::None, GridCol, true, 1.0f);
        for (int32 gx = 1; gx < 10; ++gx)
        {
            const float X = Sz.X * (static_cast<float>(gx) / 10.f);
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
                { FVector2D(X, 4.f), FVector2D(X, Sz.Y - 4.f) }, ESlateDrawEffect::None, GridCol, true, 1.0f);
        }

        // Golden target breath-cadence peak alignment gate at center X = 0.50
        const float CenterX = Sz.X * 0.50f;
        const float GateHalfW = Sz.X * (35.0f / 1200.0f);
        const FLinearColor GateCol = bInPhase
            ? FLinearColor(0.16f, 0.96f, 0.62f, 0.22f + 0.10f * FMath::Abs(FMath::Sin(static_cast<float>(Now * 6.0))))
            : FLinearColor(0.96f, 0.72f, 0.22f, 0.10f);
        FSlateDrawElement::MakeBox(OutDrawElements, LayerId,
            AllottedGeometry.ToPaintGeometry(FVector2D(GateHalfW * 2.f, Sz.Y - 8.f), FSlateLayoutTransform(FVector2D(CenterX - GateHalfW, 4.f))),
            White, ESlateDrawEffect::None, GateCol);
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId + 1, AllottedGeometry.ToPaintGeometry(),
            { FVector2D(CenterX, 2.f), FVector2D(CenterX, Sz.Y - 2.f) }, ESlateDrawEffect::None,
            bInPhase ? FLinearColor(0.24f, 1.0f, 0.72f, 0.90f) : FLinearColor(0.98f, 0.78f, 0.30f, 0.55f), true, 1.5f);
        LayerId += 2;

        const int32 N = 140;
        TArray<FVector2D> TrackA;
        TArray<FVector2D> TrackB;
        TrackA.Reserve(N + 1);
        TrackB.Reserve(N + 1);
        const float AmpY = Sz.Y * 0.39f;

        for (int32 i = 0; i <= N; ++i)
        {
            const float U = static_cast<float>(i) / static_cast<float>(N);
            const float X = 4.f + U * (Sz.X - 8.f);
            const float YA = MidY - EvalBreathWave(U) * AmpY;
            const float YB = MidY - EvalBreathWave(U - ShiftU) * AmpY;
            TrackA.Add(FVector2D(X, FMath::Clamp(YA, 5.f, Sz.Y - 5.f)));
            TrackB.Add(FVector2D(X, FMath::Clamp(YB, 5.f, Sz.Y - 5.f)));
        }

        // Track A (COM/02 broadcast reference): luminous cyan
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
            TrackA, ESlateDrawEffect::None, FLinearColor(0.24f, 0.86f, 0.98f, 0.85f), true, 2.0f);

        // Track B (Quarters rehearsal tape): warm amber when offset -> radiant emerald-white when aligned!
        const FLinearColor ColB = bInPhase
            ? FLinearColor(0.28f, 1.0f, 0.72f, 0.98f)
            : FLinearColor(0.98f, 0.64f, 0.20f, 0.92f);
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId + 1, AllottedGeometry.ToPaintGeometry(),
            TrackB, ESlateDrawEffect::None, ColB, true, bInPhase ? 2.8f : 2.1f);

        // Track B breath-peak cursor marker so player can literally grab & slide it onto center line!
        const float PeakBX = FMath::Clamp(4.f + (0.50f + ShiftU) * (Sz.X - 8.f), 8.f, Sz.X - 8.f);
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId + 2, AllottedGeometry.ToPaintGeometry(),
            { FVector2D(PeakBX, 8.f), FVector2D(PeakBX, Sz.Y - 8.f) }, ESlateDrawEffect::None, ColB, true, 1.8f);
        FSlateDrawElement::MakeBox(OutDrawElements, LayerId + 3,
            AllottedGeometry.ToPaintGeometry(FVector2D(10.f, 10.f), FSlateLayoutTransform(FVector2D(PeakBX - 5.f, 4.f))),
            White, ESlateDrawEffect::None, ColB);

        return LayerId + 4;
    }

private:
    TWeakObjectPtr<UAftertoneStorySubsystem> StoryPtr;
    TWeakObjectPtr<AAftertoneClinicCharacter> CharacterPtr;
    bool bDragging = false;
    float DragStartLocalX = 0.f;
    float DragStartOffsetMs = 0.f;
};

// Reusable Frosted Glass + Precision Chrome Frame wrapper (SBackgroundBlur + Deep Obsidian Tint + SHudChromeFrame)
TSharedRef<SWidget> WrapGlassPanel(
    TSharedRef<SWidget> InnerContent,
    const FLinearColor& FillColor,
    TAttribute<FLinearColor> AccentColor,
    const FMargin& ContentPadding,
    float BlurStrength = 7.0f,
    float BracketLen = 11.f)
{
    const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush("WhiteBrush");
    return SNew(SOverlay)
        + SOverlay::Slot()
        [
            SNew(SBackgroundBlur)
            .BlurStrength(BlurStrength)
            .bApplyAlphaToBlur(true)
            .Padding(FMargin(0.f))
        ]
        + SOverlay::Slot()
        [
            SNew(SBorder)
            .BorderImage(WhiteBrush)
            .BorderBackgroundColor(FillColor)
            .Padding(ContentPadding)
            [
                InnerContent
            ]
        ]
        + SOverlay::Slot()
        [
            SNew(SHudChromeFrame)
            .AccentColor(AccentColor)
            .BracketLen(BracketLen)
        ];
}

// Live 60fps retro green phosphor CRT oscilloscope widget for ACU/12 Resonance puzzle
class SResonanceScopeWidget : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SResonanceScopeWidget) {}
        SLATE_ARGUMENT(TWeakObjectPtr<UAftertoneStorySubsystem>, StorySubsystem)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs)
    {
        StoryPtr = InArgs._StorySubsystem;
    }

    virtual FVector2D ComputeDesiredSize(float) const override
    {
        return FVector2D(660.f, 196.f);
    }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
        FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
    {
        const FVector2D Sz = AllottedGeometry.GetLocalSize();
        const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");

        // Dark phosphor CRT background
        FSlateDrawElement::MakeBox(
            OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
            White, ESlateDrawEffect::None, FLinearColor(0.015f, 0.065f, 0.045f, 1.f));
        ++LayerId;

        // Grid lines
        const FLinearColor GridCol(0.08f, 0.28f, 0.18f, 0.55f);
        for (int32 gx = 1; gx < 10; ++gx)
        {
            const float X = Sz.X * (static_cast<float>(gx) / 10.f);
            TArray<FVector2D> Line = { FVector2D(X, 4.f), FVector2D(X, Sz.Y - 4.f) };
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(), Line, ESlateDrawEffect::None, GridCol, true, 1.f);
        }
        for (int32 gy = 1; gy < 4; ++gy)
        {
            const float Y = Sz.Y * (static_cast<float>(gy) / 4.f);
            TArray<FVector2D> Line = { FVector2D(4.f, Y), FVector2D(Sz.X - 4.f, Y) };
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(), Line, ESlateDrawEffect::None,
                (gy == 2) ? FLinearColor(0.16f, 0.48f, 0.32f, 0.8f) : GridCol, true, (gy == 2) ? 1.5f : 1.f);
        }
        ++LayerId;

        if (!StoryPtr.IsValid()) return LayerId;
        const FAftertoneResonanceState& R = StoryPtr->GetResonanceState();
        int32 TargetC = 4, TargetP = 3;
        StoryPtr->GetResonanceTarget(R.ChannelIndex, TargetC, TargetP);

        const float MidY = Sz.Y * 0.5f;
        const float Amp1 = Sz.Y * 0.30f;
        const float Amp2 = Sz.Y * 0.08f;
        const int32 Steps = 160;

        auto EvalY = [&](int32 i, int32 Cyc, int32 Ph) -> float
        {
            const float Frac = static_cast<float>(i) / static_cast<float>(Steps);
            const float Ang = 2.f * PI * (Frac * static_cast<float>(Cyc) + static_cast<float>(Ph) / 8.f);
            return MidY - Amp1 * FMath::Sin(Ang) - Amp2 * FMath::Sin(2.f * Ang + 0.45f);
        };

        // Reference dashed wave from inside Seventh Nursery (amber-cream dashed segments)
        const FLinearColor RefCol(0.95f, 0.80f, 0.42f, 0.88f);
        for (int32 i = 0; i < Steps; i += 4)
        {
            const int32 j = FMath::Min(i + 2, Steps);
            const float X0 = 12.f + (Sz.X - 24.f) * (static_cast<float>(i) / Steps);
            const float X1 = 12.f + (Sz.X - 24.f) * (static_cast<float>(j) / Steps);
            TArray<FVector2D> Seg = { FVector2D(X0, EvalY(i, TargetC, TargetP)), FVector2D(X1, EvalY(j, TargetC, TargetP)) };
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(), Seg, ESlateDrawEffect::None, RefCol, true, 2.2f);
        }
        ++LayerId;

        // Live local oscillator waveform (bright glowing green phosphor; turns golden-mint when matched!)
        const bool bMatched = (R.Cycles == TargetC && R.Phase == TargetP) || R.bManualKnockStage;
        const int32 DrawC = R.bManualKnockStage ? TargetC : R.Cycles;
        const int32 DrawP = R.bManualKnockStage ? TargetP : R.Phase;
        const FLinearColor LiveCol = bMatched ? FLinearColor(0.32f, 1.0f, 0.72f, 1.f) : FLinearColor(0.24f, 0.86f, 0.96f, 1.f);
        TArray<FVector2D> LivePts;
        LivePts.Reserve(Steps + 1);
        for (int32 i = 0; i <= Steps; ++i)
        {
            const float X = 12.f + (Sz.X - 24.f) * (static_cast<float>(i) / Steps);
            LivePts.Add(FVector2D(X, EvalY(i, DrawC, DrawP)));
        }
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(), LivePts, ESlateDrawEffect::None, LiveCol, true, 2.8f);
        return LayerId + 1;
    }

private:
    TWeakObjectPtr<UAftertoneStorySubsystem> StoryPtr;
};

// Live 60fps orbital dual-baseline radar plotter for RF/17 Direction Finder (M4 Antenna)
class SRelayRadarWidget : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SRelayRadarWidget) {}
        SLATE_ARGUMENT(TWeakObjectPtr<UAftertoneStorySubsystem>, StorySubsystem)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs)
    {
        StoryPtr = InArgs._StorySubsystem;
    }

    virtual FVector2D ComputeDesiredSize(float) const override
    {
        return FVector2D(640.f, 136.f);
    }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
        FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
    {
        const FVector2D Sz = AllottedGeometry.GetLocalSize();
        const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");

        auto ToPx = [&](float X480, float Y208) -> FVector2D
        {
            return FVector2D((X480 / 480.f) * Sz.X, (Y208 / 208.f) * Sz.Y);
        };

        // Deep orbital radar backdrop
        FSlateDrawElement::MakeBox(
            OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
            White, ESlateDrawEffect::None, FLinearColor(0.015f, 0.055f, 0.075f, 1.f));
        ++LayerId;

        // Subtle radar grid
        const FLinearColor GridCol(0.08f, 0.24f, 0.30f, 0.45f);
        for (int32 gx = 1; gx < 10; ++gx)
        {
            const float X = Sz.X * (static_cast<float>(gx) / 10.f);
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
                { FVector2D(X, 4.f), FVector2D(X, Sz.Y - 4.f) }, ESlateDrawEffect::None, GridCol, true, 1.f);
        }
        for (int32 gy = 1; gy < 5; ++gy)
        {
            const float Y = Sz.Y * (static_cast<float>(gy) / 5.f);
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
                { FVector2D(4.f, Y), FVector2D(Sz.X - 4.f, Y) }, ESlateDrawEffect::None, GridCol, true, 1.f);
        }
        ++LayerId;

        if (!StoryPtr.IsValid()) return LayerId;
        const FAftertoneSignalState& S = StoryPtr->GetSignalState();

        static const float ArrX[2] = { 78.f, 405.f };
        static const float ArrY[2] = { 178.f, 178.f };
        static const float CntX[3] = { 140.f, 243.f, 370.f };
        static const float CntY[3] = { 84.f, 58.f, 90.f };

        // Range arcs around both arrays
        for (int32 a = 0; a < 2; ++a)
        {
            for (float Rad : { 54.f, 112.f, 172.f })
            {
                TArray<FVector2D> Arc;
                for (int32 k = 0; k <= 24; ++k)
                {
                    const float Ang = -PI * 0.92f + PI * 0.84f * (static_cast<float>(k) / 24.f);
                    const float px = ArrX[a] + FMath::Cos(Ang) * Rad;
                    const float py = ArrY[a] + FMath::Sin(Ang) * Rad;
                    if (px >= 4.f && px <= 476.f && py >= 4.f && py <= 204.f)
                    {
                        Arc.Add(ToPx(px, py));
                    }
                }
                if (Arc.Num() >= 2)
                {
                    FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
                        Arc, ESlateDrawEffect::None, FLinearColor(0.10f, 0.30f, 0.36f, 0.45f), true, 1.f);
                }
            }
        }
        ++LayerId;

        auto DrawRay = [&](int32 StationIdx, int32 AngleDeg, const FLinearColor& Col, float Thick)
        {
            const float Rad = FMath::DegreesToRadians(static_cast<float>(AngleDeg));
            const float X0 = ArrX[StationIdx], Y0 = ArrY[StationIdx];
            const float X1 = FMath::Clamp(X0 + FMath::Sin(Rad) * 280.f, 4.f, 476.f);
            const float Y1 = FMath::Clamp(Y0 - FMath::Cos(Rad) * 280.f, 4.f, 204.f);
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
                { ToPx(X0, Y0), ToPx(X1, Y1) }, ESlateDrawEffect::None, Col, true, Thick);
        };

        // Logged sampling rays (bright emerald green!)
        if (S.bLoggedA) DrawRay(0, S.LoggedAngleA, FLinearColor(0.28f, 0.98f, 0.66f, 0.95f), 2.6f);
        if (S.bLoggedB) DrawRay(1, S.LoggedAngleB, FLinearColor(0.28f, 0.98f, 0.66f, 0.95f), 2.6f);

        // Live active station beam (amber-gold)
        const int32 ActiveAng = (S.ActiveStation == 0) ? S.AngleA : S.AngleB;
        DrawRay(S.ActiveStation, ActiveAng, FLinearColor(0.98f, 0.78f, 0.32f, 0.95f), 2.2f);
        ++LayerId;

        // Draw 3 contacts (K03, K07, K11) as crisp radar diamonds/squares
        for (int32 c = 0; c < 3; ++c)
        {
            const FVector2D P = ToPx(CntX[c], CntY[c]);
            const bool bSel = (S.SelectedContact == c);
            const float Half = bSel ? 9.f : 6.f;
            const FLinearColor Col = bSel ? FLinearColor(0.32f, 1.0f, 0.72f, 1.f) : FLinearColor(0.95f, 0.86f, 0.56f, 0.92f);
            FSlateDrawElement::MakeBox(
                OutDrawElements, LayerId,
                AllottedGeometry.ToPaintGeometry(FVector2D(Half * 2.f, Half * 2.f), FSlateLayoutTransform(P - FVector2D(Half, Half))),
                White, ESlateDrawEffect::None, Col);
        }

        // Draw Array A and Array B bases
        for (int32 a = 0; a < 2; ++a)
        {
            const FVector2D P = ToPx(ArrX[a], ArrY[a]);
            const bool bAct = (S.ActiveStation == a);
            const FLinearColor Col = bAct ? FLinearColor(0.38f, 0.94f, 1.0f, 1.f) : FLinearColor(0.42f, 0.58f, 0.64f, 0.9f);
            FSlateDrawElement::MakeBox(
                OutDrawElements, LayerId,
                AllottedGeometry.ToPaintGeometry(FVector2D(16.f, 12.f), FSlateLayoutTransform(P - FVector2D(8.f, 6.f))),
                White, ESlateDrawEffect::None, Col);
        }
        return LayerId + 1;
    }

private:
    TWeakObjectPtr<UAftertoneStorySubsystem> StoryPtr;
};

// Live 60fps 6-segment scrolling magnetic tape oscilloscope with LIVE PLAYHEAD for MAG/09 (B1 Exclusive - V2.0)
class STapeWaveformEditWidget : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(STapeWaveformEditWidget) {}
        SLATE_ARGUMENT(TWeakObjectPtr<UAftertoneStorySubsystem>, StorySubsystem)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs) { StoryPtr = InArgs._StorySubsystem; }
    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(760.f, 92.f); }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
        FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
    {
        const FVector2D Sz = AllottedGeometry.GetLocalSize();
        const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");

        FSlateDrawElement::MakeBox(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
            White, ESlateDrawEffect::None, FLinearColor(0.02f, 0.04f, 0.055f, 1.f));
        ++LayerId;

        if (!StoryPtr.IsValid()) return LayerId;
        const FAftertoneTapeEditState& T = StoryPtr->GetTapeEditState();
        const float SegW = Sz.X / 6.f;
        const float MidY = Sz.Y * 0.52f;
        const double Now = FPlatformTime::Seconds();

        for (int32 s = 0; s < 6; ++s)
        {
            const float X0 = s * SegW;
            const bool bSel = (T.SelectedTrack == s);
            const bool bRed = (T.RedactMask & (1 << s)) != 0;
            const bool bCore = (s < 3);

            FLinearColor SegBg = bSel ? FLinearColor(0.08f, 0.16f, 0.20f, 0.85f) : FLinearColor(0.03f, 0.06f, 0.08f, 0.65f);
            if (bCore && bRed) SegBg = FLinearColor(0.32f, 0.05f, 0.05f, 0.92f);
            else if (!bCore && bRed) SegBg = FLinearColor(0.05f, 0.16f, 0.22f, 0.88f);

            FSlateDrawElement::MakeBox(OutDrawElements, LayerId,
                AllottedGeometry.ToPaintGeometry(FVector2D(SegW - 4.f, Sz.Y - 8.f), FSlateLayoutTransform(FVector2D(X0 + 2.f, 4.f))),
                White, ESlateDrawEffect::None, SegBg);

            const int32 Pts = 36;
            TArray<FVector2D> Wave;
            Wave.Reserve(Pts + 1);
            for (int32 i = 0; i <= Pts; ++i)
            {
                const float U = static_cast<float>(i) / static_cast<float>(Pts);
                const float X = X0 + 6.f + (SegW - 12.f) * U;
                float Y = MidY;
                if (bRed)
                {
                    Y = MidY - 14.f * FMath::Sin(U * 16.f * PI + static_cast<float>(Now * 10.0));
                }
                else
                {
                    const float Env = FMath::Sin(U * PI) * (0.55f + 0.45f * FMath::Sin(U * (5.f + s * 2.3f) * PI + s * 1.1f));
                    const float High = FMath::Sin(U * (18.f + s * 5.f) * PI + static_cast<float>(Now * (T.bTransportPlaying ? 8.0 : 1.5)));
                    Y = MidY - Env * High * (Sz.Y * 0.34f);
                }
                Wave.Add(FVector2D(X, Y));
            }
            const FLinearColor WaveCol = (bCore && bRed)
                ? FLinearColor(0.98f, 0.28f, 0.22f, 1.f)
                : (bRed ? FLinearColor(0.32f, 0.88f, 0.98f, 0.98f)
                        : (bCore ? FLinearColor(0.96f, 0.78f, 0.32f, 1.f) : FLinearColor(0.34f, 0.98f, 0.68f, 1.f)));
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId + 1, AllottedGeometry.ToPaintGeometry(),
                Wave, ESlateDrawEffect::None, WaveCol, true, bSel ? 2.6f : 1.8f);
        }

        // Live scrolling magnetic tape playhead needle (0..16.0 seconds)!
        const float HeadX = FMath::Clamp(T.PlayheadSec / 16.0f, 0.f, 1.f) * Sz.X;
        const FLinearColor HeadCol = T.bDegaussHeld ? FLinearColor(0.32f, 0.96f, 1.0f, 1.f) : FLinearColor(1.0f, 0.32f, 0.22f, 0.95f);
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId + 2, AllottedGeometry.ToPaintGeometry(),
            { FVector2D(HeadX, 2.f), FVector2D(HeadX, Sz.Y - 2.f) }, ESlateDrawEffect::None, HeadCol, true, 3.2f);
        return LayerId + 3;
    }

private:
    TWeakObjectPtr<UAftertoneStorySubsystem> StoryPtr;
};

// Live 60fps True Kepler Dual-Orbit Mechanics Viewer for CX-NAV (B2 Ferry Exclusive - V2.0)
class SOrbitDockWidget : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SOrbitDockWidget) {}
        SLATE_ARGUMENT(TWeakObjectPtr<UAftertoneStorySubsystem>, StorySubsystem)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs) { StoryPtr = InArgs._StorySubsystem; }
    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(600.f, 124.f); }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
        FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
    {
        const FVector2D Sz = AllottedGeometry.GetLocalSize();
        const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");
        const FVector2D Center(Sz.X * 0.5f, Sz.Y * 0.52f);

        FSlateDrawElement::MakeBox(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
            White, ESlateDrawEffect::None, FLinearColor(0.01f, 0.03f, 0.05f, 0.72f));
        ++LayerId;

        auto DrawEllipse = [&](float RX, float RY, const FLinearColor& Col, float Thick)
        {
            TArray<FVector2D> Pts;
            for (int32 i = 0; i <= 48; ++i)
            {
                const float Ang = (static_cast<float>(i) / 48.f) * 2.f * PI;
                Pts.Add(Center + FVector2D(FMath::Cos(Ang) * RX, FMath::Sin(Ang) * RY));
            }
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(), Pts, ESlateDrawEffect::None, Col, true, Thick);
        };

        DrawEllipse(22.f, 22.f, FLinearColor(0.24f, 0.62f, 0.98f, 0.90f), 3.0f);
        const float BaseRX = 132.f;
        const float BaseRY = 52.f;
        DrawEllipse(BaseRX, BaseRY, FLinearColor(0.24f, 0.96f, 0.66f, 0.85f), 2.0f);

        if (!StoryPtr.IsValid()) return LayerId + 1;
        const FAftertoneOrbitDockState& D = StoryPtr->GetOrbitDockState();

        const float AltScale = FMath::Clamp(1.0f + D.RelAltitudeKm * 0.055f, 0.52f, 1.55f);
        const float ShipRX = BaseRX * AltScale;
        const float ShipRY = BaseRY * AltScale;
        const FLinearColor OrbitCol = D.bOrbitSynced
            ? FLinearColor(0.28f, 1.0f, 0.70f, 0.95f)
            : (D.RelAltitudeKm < -0.5f ? FLinearColor(0.32f, 0.88f, 1.0f, 0.90f) : FLinearColor(0.98f, 0.72f, 0.24f, 0.88f));
        DrawEllipse(ShipRX, ShipRY, OrbitCol, 2.2f);
        ++LayerId;

        const FVector2D StationPt = Center + FVector2D(BaseRX, 0.f);
        FSlateDrawElement::MakeBox(OutDrawElements, LayerId,
            AllottedGeometry.ToPaintGeometry(FVector2D(12.f, 12.f), FSlateLayoutTransform(StationPt - FVector2D(6.f, 6.f))),
            White, ESlateDrawEffect::None, FLinearColor(0.26f, 1.0f, 0.68f, 1.f));

        const float PhaseRad = FMath::DegreesToRadians(-D.PhaseDeg * 2.2f);
        const FVector2D ShipPt = Center + FVector2D(FMath::Cos(PhaseRad) * ShipRX, FMath::Sin(PhaseRad) * ShipRY);
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
            { StationPt, ShipPt }, ESlateDrawEffect::None, FLinearColor(0.95f, 0.95f, 0.95f, 0.35f), true, 1.2f);

        const float R = 9.f;
        TArray<FVector2D> Diamond = {
            ShipPt + FVector2D(0.f, -R), ShipPt + FVector2D(R, 0.f),
            ShipPt + FVector2D(0.f, R),  ShipPt + FVector2D(-R, 0.f),
            ShipPt + FVector2D(0.f, -R)
        };
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId + 1, AllottedGeometry.ToPaintGeometry(),
            Diamond, ESlateDrawEffect::None, OrbitCol, true, 3.0f);
        FSlateDrawElement::MakeBox(OutDrawElements, LayerId + 1,
            AllottedGeometry.ToPaintGeometry(FVector2D(7.f, 7.f), FSlateLayoutTransform(ShipPt - FVector2D(3.5f, 3.5f))),
            White, ESlateDrawEffect::None, OrbitCol);
        return LayerId + 2;
    }

private:
    TWeakObjectPtr<UAftertoneStorySubsystem> StoryPtr;
};

enum class EAftertoneFontRole : uint8
{
    BodyRegular = 0, // Source Han Sans SC Regular (SIL OFL 1.1)
    DisplayBold = 1, // Source Han Sans SC Bold (SIL OFL 1.1)
    MonoTelemetry = 2 // JetBrains Mono SemiBold (SIL OFL 1.1) + Source Han Sans SC CJK subfont
};

static FString ResolvePackagedFontPath(const TCHAR* RelName, const FString& FallbackPath)
{
    const FString Full = FPaths::ConvertRelativePathToFull(FPaths::ProjectContentDir() / TEXT("Fonts") / RelName);
    return FPaths::FileExists(Full) ? Full : FallbackPath;
}

static TSharedPtr<const FCompositeFont> GetOrCreateRoleCompositeFont(EAftertoneFontRole Role)
{
    static TSharedPtr<const FCompositeFont> CachedBody;
    static TSharedPtr<const FCompositeFont> CachedBold;
    static TSharedPtr<const FCompositeFont> CachedMono;

    auto EnsureFallback = []() -> FString
    {
        const FString LegacyCJK = FPaths::ConvertRelativePathToFull(FPaths::ProjectContentDir() / TEXT("Fonts/AftertoneCJK.ttf"));
        const FString EngineCJK = FPaths::EngineContentDir() / TEXT("Slate/Fonts/DroidSansFallback.ttf");
        if (FPaths::FileExists(LegacyCJK)) return LegacyCJK;
        if (FPaths::FileExists(EngineCJK)) return EngineCJK;
        return FPaths::EngineContentDir() / TEXT("Slate/Fonts/Roboto-Regular.ttf");
    };

    if (Role == EAftertoneFontRole::DisplayBold)
    {
        if (!CachedBold.IsValid())
        {
            const FString Fallback = EnsureFallback();
            const FString BoldPath = ResolvePackagedFontPath(TEXT("SourceHanSansSC-Bold.otf"), Fallback);
            TSharedRef<FCompositeFont> Comp = MakeShared<FCompositeFont>(FName(TEXT("Bold")), BoldPath, EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
            Comp->FallbackTypeface.Typeface.Fonts.Add(FTypefaceEntry(FName(TEXT("Fallback")), Fallback, EFontHinting::Default, EFontLoadingPolicy::LazyLoad));
            CachedBold = Comp;
        }
        return CachedBold;
    }

    if (Role == EAftertoneFontRole::MonoTelemetry)
    {
        if (!CachedMono.IsValid())
        {
            const FString Fallback = EnsureFallback();
            const FString CjkReg = ResolvePackagedFontPath(TEXT("SourceHanSansSC-Regular.otf"), Fallback);
            const FString MonoPath = ResolvePackagedFontPath(TEXT("JetBrainsMono-SemiBold.ttf"), CjkReg);
            TSharedRef<FCompositeFont> Comp = MakeShared<FCompositeFont>(FName(TEXT("Mono")), MonoPath, EFontHinting::Default, EFontLoadingPolicy::LazyLoad);

            // Map CJK / punctuation / geometric symbol ranges cleanly onto Source Han Sans SC Regular
            // so digits, frequencies, coordinates & [Keys] stay razor-sharp JetBrains Mono!
            FCompositeSubFont& CjkSub = Comp->SubTypefaces.AddDefaulted_GetRef();
            CjkSub.CharacterRanges.Add(FInt32Range::Inclusive(0x2000, 0x2BFF));
            CjkSub.CharacterRanges.Add(FInt32Range::Inclusive(0x2E80, 0x9FFF));
            CjkSub.CharacterRanges.Add(FInt32Range::Inclusive(0xF900, 0xFAFF));
            CjkSub.CharacterRanges.Add(FInt32Range::Inclusive(0xFF00, 0xFFEF));
            CjkSub.Typeface.Fonts.Add(FTypefaceEntry(FName(TEXT("Regular")), CjkReg, EFontHinting::Default, EFontLoadingPolicy::LazyLoad));

            Comp->FallbackTypeface.Typeface.Fonts.Add(FTypefaceEntry(FName(TEXT("Fallback")), Fallback, EFontHinting::Default, EFontLoadingPolicy::LazyLoad));
            CachedMono = Comp;
        }
        return CachedMono;
    }

    if (!CachedBody.IsValid())
    {
        const FString Fallback = EnsureFallback();
        const FString RegPath = ResolvePackagedFontPath(TEXT("SourceHanSansSC-Regular.otf"), Fallback);
        TSharedRef<FCompositeFont> Comp = MakeShared<FCompositeFont>(FName(TEXT("Regular")), RegPath, EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
        Comp->FallbackTypeface.Typeface.Fonts.Add(FTypefaceEntry(FName(TEXT("Fallback")), Fallback, EFontHinting::Default, EFontLoadingPolicy::LazyLoad));
        CachedBody = Comp;
    }
    return CachedBody;
}

static FSlateFontInfo MakeStaticCJKFont(int32 Size, EAftertoneFontRole Role = EAftertoneFontRole::BodyRegular)
{
    return FSlateFontInfo(GetOrCreateRoleCompositeFont(Role), static_cast<float>(Size));
}

static FSlateFontInfo MakeStaticSubtitleFont(int32 BaseSize, const TWeakObjectPtr<AAftertoneClinicCharacter>& WeakChar)
{
    const float Scale = WeakChar.IsValid() ? WeakChar->GetSubtitleFontScale() : 1.0f;
    const int32 Scaled = FMath::RoundToInt(static_cast<float>(BaseSize) * Scale);
    return MakeStaticCJKFont(FMath::Clamp(Scaled, BaseSize, BaseSize + 6), EAftertoneFontRole::BodyRegular);
}

// Phase 2 A3: Read-only 3D diegetic duplex carrier oscilloscope for COM/02 (L_Act1_Wangchao)
class SDiegeticCom02Widget : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SDiegeticCom02Widget) {}
        SLATE_ARGUMENT(TWeakObjectPtr<UAftertoneStorySubsystem>, StorySubsystem)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs) { StoryPtr = InArgs._StorySubsystem; }
    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(460.f, 150.f); }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
        FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
    {
        const FVector2D Sz = AllottedGeometry.GetLocalSize();
        const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");
        const double Now = FPlatformTime::Seconds();

        FSlateDrawElement::MakeBox(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
            White, ESlateDrawEffect::None, FLinearColor(0.012f, 0.036f, 0.044f, 1.f));
        ++LayerId;

        const bool bMuted = StoryPtr.IsValid() && StoryPtr->GetDuplexState().bMuted;
        const bool bSolved = StoryPtr.IsValid() && StoryPtr->HasFlag(TEXT("duplex"));
        const int32 Calls = StoryPtr.IsValid() ? StoryPtr->GetDuplexState().CallsSent.Num() : 0;

        // Subtle CRT grid
        const FLinearColor GridCol(0.12f, 0.34f, 0.36f, 0.35f);
        for (int32 gx = 1; gx < 8; ++gx)
        {
            const float X = Sz.X * (static_cast<float>(gx) / 8.f);
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
                { FVector2D(X, 4.f), FVector2D(X, Sz.Y - 4.f) }, ESlateDrawEffect::None, GridCol, true, 1.f);
        }
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
            { FVector2D(4.f, Sz.Y * 0.5f), FVector2D(Sz.X - 4.f, Sz.Y * 0.5f) }, ESlateDrawEffect::None, GridCol, true, 1.2f);
        ++LayerId;

        // Channel A (top half) & Channel B (bottom half) live carrier traces
        const int32 Pts = 64;
        for (int32 Ch = 0; Ch < 2; ++Ch)
        {
            const float MidY = Sz.Y * (Ch == 0 ? 0.28f : 0.72f);
            const FLinearColor Col = bSolved
                ? FLinearColor(0.28f, 0.98f, 0.68f, 1.f)
                : (!bMuted ? FLinearColor(0.98f, 0.32f, 0.24f, 0.92f)
                           : (Ch == 0 ? FLinearColor(0.34f, 0.90f, 0.96f, 0.96f) : FLinearColor(0.96f, 0.78f, 0.32f, 0.96f)));
            TArray<FVector2D> Wave;
            Wave.Reserve(Pts + 1);
            for (int32 i = 0; i <= Pts; ++i)
            {
                const float U = static_cast<float>(i) / static_cast<float>(Pts);
                const float X = 8.f + (Sz.X - 16.f) * U;
                const float Amp = !bMuted ? (Sz.Y * 0.14f) : ((Ch == 0 || Calls > 0) ? (Sz.Y * 0.16f) : (Sz.Y * 0.06f));
                const float Freq = (Ch == 0) ? 6.f : 9.f;
                const float Y = MidY - Amp * FMath::Sin(U * Freq * PI + static_cast<float>(Now * (Ch == 0 ? 4.2 : 5.6)))
                    * (0.65f + 0.35f * FMath::Sin(U * 3.f * PI + Ch));
                Wave.Add(FVector2D(X, Y));
            }
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(), Wave, ESlateDrawEffect::None, Col, true, 2.2f);
        }
        return LayerId + 1;
    }

private:
    TWeakObjectPtr<UAftertoneStorySubsystem> StoryPtr;
};

// Phase 2 A3: Read-only 3D diegetic 3-tank Boyle pressure gauge for HYD/04 (L_Medical_Lower)
class SDiegeticHyd04Widget : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SDiegeticHyd04Widget) {}
        SLATE_ARGUMENT(TWeakObjectPtr<UAftertoneStorySubsystem>, StorySubsystem)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs) { StoryPtr = InArgs._StorySubsystem; }
    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(460.f, 150.f); }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
        FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
    {
        const FVector2D Sz = AllottedGeometry.GetLocalSize();
        const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");

        FSlateDrawElement::MakeBox(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
            White, ESlateDrawEffect::None, FLinearColor(0.014f, 0.032f, 0.042f, 1.f));
        ++LayerId;

        const float MainMPa = StoryPtr.IsValid() ? StoryPtr->GetPressureState().MainMPa : 8.0f;
        const float SubMPa = StoryPtr.IsValid() ? StoryPtr->GetPressureState().SubMPa : 0.0f;
        const float BypMPa = StoryPtr.IsValid() ? StoryPtr->GetPressureState().BypassMPa : 2.0f;
        const bool bSolved = StoryPtr.IsValid() && StoryPtr->HasFlag(TEXT("pressure"));

        const float Vals[3] = { MainMPa, SubMPa, BypMPa };
        const float Maxes[3] = { 10.f, 10.f, 10.f };
        const FLinearColor Cols[3] = {
            bSolved ? FLinearColor(0.28f, 0.98f, 0.68f, 1.f) : FLinearColor(0.32f, 0.88f, 0.96f, 1.f),
            bSolved ? FLinearColor(0.28f, 0.98f, 0.68f, 1.f) : FLinearColor(0.96f, 0.74f, 0.24f, 1.f),
            FLinearColor(0.56f, 0.76f, 0.88f, 0.92f)
        };

        const float PadX = 28.f;
        const float Gap = 24.f;
        const float BarW = (Sz.X - PadX * 2.f - Gap * 2.f) / 3.f;
        const float TopY = 12.f;
        const float BarH = Sz.Y - 24.f;

        for (int32 i = 0; i < 3; ++i)
        {
            const float X = PadX + i * (BarW + Gap);
            FSlateDrawElement::MakeBox(OutDrawElements, LayerId,
                AllottedGeometry.ToPaintGeometry(FVector2D(BarW, BarH), FSlateLayoutTransform(FVector2D(X, TopY))),
                White, ESlateDrawEffect::None, FLinearColor(0.04f, 0.08f, 0.10f, 1.f));

            const float Frac = FMath::Clamp(Vals[i] / Maxes[i], 0.f, 1.f);
            const float FillH = Frac * (BarH - 6.f);
            FSlateDrawElement::MakeBox(OutDrawElements, LayerId + 1,
                AllottedGeometry.ToPaintGeometry(FVector2D(BarW - 8.f, FillH), FSlateLayoutTransform(FVector2D(X + 4.f, TopY + BarH - 3.f - FillH))),
                White, ESlateDrawEffect::None, Cols[i]);
        }
        // 4.0 MPa target horizon line across Main & Sub cylinders
        const float TargetY = TopY + BarH - 3.f - 0.40f * (BarH - 6.f);
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId + 2, AllottedGeometry.ToPaintGeometry(),
            { FVector2D(PadX - 6.f, TargetY), FVector2D(PadX + BarW * 2.f + Gap + 6.f, TargetY) },
            ESlateDrawEffect::None, FLinearColor(0.98f, 0.30f, 0.24f, 0.95f), true, 2.2f);
        return LayerId + 3;
    }

private:
    TWeakObjectPtr<UAftertoneStorySubsystem> StoryPtr;
};

// v3.1: Glowing cyan-gold contradiction board link overlay (SLeafWidget::OnPaint -> FSlateDrawElement::MakeLines)
class SDeduceLinkCanvas : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SDeduceLinkCanvas) {}
        SLATE_ARGUMENT(TWeakObjectPtr<UAftertoneStorySubsystem>, StorySubsystem)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs)
    {
        StoryPtr = InArgs._StorySubsystem;
        SetVisibility(EVisibility::HitTestInvisible);
    }

    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D::ZeroVector; }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
        FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
    {
        if (!StoryPtr.IsValid()) return LayerId;
        const FVector2D Sz = AllottedGeometry.GetLocalSize();
        if (Sz.X < 100.f || Sz.Y < 80.f) return LayerId;

        const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");
        // Left cards occupy [0..0.41*W], center link alley [0.41*W..0.59*W], Right cards occupy [0.59*W..1.0*W]
        const float LeftX = Sz.X * 0.41f;
        const float RightX = Sz.X * 0.59f;
        auto RowY = [&](int32 Row) -> float { return Sz.Y * ((static_cast<float>(Row) + 0.5f) / 4.0f); };

        struct FLinkDef { const TCHAR* Flag; int32 LRow; int32 RRow; FLinearColor Col; };
        static const FLinkDef Links[4] = {
            { TEXT("deduce_1"), 0, 1, FLinearColor(0.32f, 0.98f, 0.84f, 0.95f) },
            { TEXT("deduce_2"), 1, 0, FLinearColor(0.98f, 0.78f, 0.30f, 0.95f) },
            { TEXT("deduce_3"), 2, 3, FLinearColor(0.38f, 0.92f, 1.00f, 0.95f) },
            { TEXT("deduce_4"), 3, 2, FLinearColor(0.96f, 0.72f, 0.34f, 0.95f) },
        };

        for (int32 i = 0; i < 4; ++i)
        {
            if (!StoryPtr->HasFlag(FName(Links[i].Flag))) continue;
            const FVector2D P0(LeftX, RowY(Links[i].LRow));
            const FVector2D P1(RightX, RowY(Links[i].RRow));
            const FVector2D M0(FMath::Lerp(LeftX, RightX, 0.30f), P0.Y);
            const FVector2D M1(FMath::Lerp(LeftX, RightX, 0.70f), P1.Y);
            TArray<FVector2D> Curve;
            for (int32 s = 0; s <= 18; ++s)
            {
                const float T = static_cast<float>(s) / 18.f;
                const float U = 1.f - T;
                const FVector2D Pt = U*U*U*P0 + 3.f*U*U*T*M0 + 3.f*U*T*T*M1 + T*T*T*P1;
                Curve.Add(Pt);
            }
            const FLinearColor Glow(Links[i].Col.R, Links[i].Col.G, Links[i].Col.B, 0.30f);
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(), Curve, ESlateDrawEffect::None, Glow, true, 6.0f);
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId + 1, AllottedGeometry.ToPaintGeometry(), Curve, ESlateDrawEffect::None, Links[i].Col, true, 2.4f);
            FSlateDrawElement::MakeBox(OutDrawElements, LayerId + 2, AllottedGeometry.ToPaintGeometry(FVector2D(8.f, 8.f), FSlateLayoutTransform(P0 - FVector2D(4.f, 4.f))), White, ESlateDrawEffect::None, Links[i].Col);
            FSlateDrawElement::MakeBox(OutDrawElements, LayerId + 2, AllottedGeometry.ToPaintGeometry(FVector2D(8.f, 8.f), FSlateLayoutTransform(P1 - FVector2D(4.f, 4.f))), White, ESlateDrawEffect::None, Links[i].Col);
        }
        return LayerId + 3;
    }

private:
    TWeakObjectPtr<UAftertoneStorySubsystem> StoryPtr;
};

// v3.1: Analog orbital FM radio tuner scale (88.0 - 108.0 MHz)
class SRadioTunerDialWidget : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SRadioTunerDialWidget) {}
        SLATE_ARGUMENT(TWeakObjectPtr<AAftertoneClinicCharacter>, OwnerCharacter)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs)
    {
        CharacterPtr = InArgs._OwnerCharacter;
        SetVisibility(EVisibility::HitTestInvisible);
    }

    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(540.f, 42.f); }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
        FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
    {
        const FVector2D Sz = AllottedGeometry.GetLocalSize();
        const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");

        FSlateDrawElement::MakeBox(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
            White, ESlateDrawEffect::None, FLinearColor(0.014f, 0.030f, 0.038f, 0.96f));
        ++LayerId;

        const float Freq = CharacterPtr.IsValid() ? CharacterPtr->GetRadioFreqMHz() : 94.0f;
        const float Sig = CharacterPtr.IsValid() ? CharacterPtr->GetRadioSignal() : 0.f;

        // Frequency scale ticks (88..108 MHz, every 1 MHz)
        for (int32 m = 0; m <= 20; ++m)
        {
            const float X = 12.f + (Sz.X - 24.f) * (static_cast<float>(m) / 20.f);
            const bool bMajor = (m % 2 == 0);
            const float TopY = bMajor ? 8.f : 16.f;
            FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
                { FVector2D(X, TopY), FVector2D(X, Sz.Y - 8.f) }, ESlateDrawEffect::None,
                bMajor ? FLinearColor(0.36f, 0.74f, 0.76f, 0.55f) : FLinearColor(0.24f, 0.50f, 0.52f, 0.30f), true, 1.1f);
        }
        ++LayerId;

        // Subtle carrier pips at the 4 orbital frequencies
        TArray<float> Stations;
        AAftertoneClinicCharacter::GetRadioStationTable(Stations);
        for (float SF : Stations)
        {
            const float U = FMath::Clamp((SF - 88.0f) / 20.0f, 0.f, 1.f);
            const float X = 12.f + (Sz.X - 24.f) * U;
            FSlateDrawElement::MakeBox(OutDrawElements, LayerId,
                AllottedGeometry.ToPaintGeometry(FVector2D(5.f, 5.f), FSlateLayoutTransform(FVector2D(X - 2.5f, Sz.Y - 9.f))),
                White, ESlateDrawEffect::None, FLinearColor(0.96f, 0.78f, 0.30f, 0.45f));
        }
        ++LayerId;

        // Live analog needle
        const float NeedleU = FMath::Clamp((Freq - 88.0f) / 20.0f, 0.f, 1.f);
        const float NeedleX = 12.f + (Sz.X - 24.f) * NeedleU;
        const FLinearColor NeedleCol = (Sig >= 0.72f)
            ? FLinearColor(0.28f, 0.98f, 0.68f, 1.f)
            : FLinearColor(0.98f, 0.34f, 0.24f, 1.f);
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
            { FVector2D(NeedleX, 3.f), FVector2D(NeedleX, Sz.Y - 3.f) }, ESlateDrawEffect::None, NeedleCol, true, 2.8f);
        return LayerId + 1;
    }

private:
    TWeakObjectPtr<AAftertoneClinicCharacter> CharacterPtr;
};
} // namespace

FSlateFontInfo SAftertoneHUD::MakeCJKFont(int32 Size) const
{
    return MakeStaticCJKFont(Size, EAftertoneFontRole::BodyRegular);
}

FSlateFontInfo SAftertoneHUD::MakeDisplayFont(int32 Size) const
{
    return MakeStaticCJKFont(Size, EAftertoneFontRole::DisplayBold);
}

FSlateFontInfo SAftertoneHUD::MakeMonoFont(int32 Size) const
{
    return MakeStaticCJKFont(Size, EAftertoneFontRole::MonoTelemetry);
}

FSlateFontInfo SAftertoneHUD::MakeSubtitleFont(int32 BaseSize) const
{
    const float Scale = CharacterPtr.IsValid() ? CharacterPtr->GetSubtitleFontScale() : 1.0f;
    return MakeStaticCJKFont(FMath::RoundToInt(static_cast<float>(BaseSize) * Scale), EAftertoneFontRole::BodyRegular);
}

bool SAftertoneHUD::IsSettingsBodyPopulated() const
{
    return SettingsBodyBox.IsValid() && SettingsBodyBox->GetChildren() && SettingsBodyBox->GetChildren()->Num() > 0;
}

FAftertoneHudRectAuditResult SAftertoneHUD::AuditVisibleHudOverlaps() const
{
    FAftertoneHudRectAuditResult Res;
    struct FNamedRect
    {
        FString Name;
        FSlateRect Rect;
    };
    TArray<FNamedRect> ActiveRects;

    auto Collect = [&](const TCHAR* Name, const TSharedPtr<SWidget>& Widget)
    {
        if (!Widget.IsValid()) return;
        if (!Widget->GetVisibility().IsVisible()) return;
        const FSlateRect R = Widget->GetCachedGeometry().GetLayoutBoundingRect();
        const FVector2D Sz = R.GetSize();
        if (Sz.X > 1.f && Sz.Y > 1.f)
        {
            ActiveRects.Add({ Name, R });
        }
    };

    Collect(TEXT("TopLeft"), TopLeftCardWidget);
    Collect(TEXT("TopRight"), TopRightCardWidget);
    Collect(TEXT("BottomRight"), BottomRightCardWidget);
    Collect(TEXT("TopCenterEcho"), TopCenterEchoCardWidget);
    Collect(TEXT("TopCenterToast"), TopCenterToastCardWidget);
    Collect(TEXT("AchievementToast"), AchievementToastCardWidget);
    Collect(TEXT("BottomInspect"), BottomInspectCardWidget);
    Collect(TEXT("BottomEcho"), BottomEchoCardWidget);
    Collect(TEXT("Journal"), JournalCardWidget);
    Collect(TEXT("Voiceprint"), VoiceprintCardWidget);
    Collect(TEXT("Pressure"), PressureCardWidget);
    Collect(TEXT("Circuit"), CircuitCardWidget);

    // v3.3 / v4.0 C2: Audit Title, Ending Arrival & active Cinema Film (bPlayingFilm / bIntroFilmPlaying) rects!
    const bool bInTitle = CharacterPtr.IsValid() && CharacterPtr->IsTitleScreenActive();
    const bool bInIntroFilm = CharacterPtr.IsValid() && CharacterPtr->IsIntroFilmPlaying();
    const bool bInEndingFilm = StoryPtr.IsValid() && StoryPtr->IsEndingActive() && StoryPtr->GetEndingReport().bPlayingFilm;
    const bool bInEnding = StoryPtr.IsValid() && StoryPtr->IsEndingActive() && !StoryPtr->GetEndingReport().bPlayingFilm;
    TArray<FNamedRect> BranchStripContainers;
    auto CollectBranchStrip = [&](const TCHAR* StripName, const TSharedPtr<SWidget>& StripW, const TSharedPtr<SWidget> Btns[3], const TCHAR* Prefix)
    {
        if (StripW.IsValid() && StripW->GetVisibility().IsVisible())
        {
            const FSlateRect SR = StripW->GetCachedGeometry().GetLayoutBoundingRect();
            if (SR.GetSize().X > 1.f && SR.GetSize().Y > 1.f)
            {
                BranchStripContainers.Add({ StripName, SR });
            }
        }
        for (int32 bi = 0; bi < 3; ++bi)
        {
            const FString BName = FString::Printf(TEXT("%s%d"), Prefix, bi);
            Collect(*BName, Btns[bi]);
        }
    };
    if (bInTitle)
    {
        CollectBranchStrip(TEXT("TitleBranchStrip"), TitleBranchStripWidget, TitleBranchButtons, TEXT("TitleBranchBtn"));
    }
    if (CharacterPtr.IsValid() && CharacterPtr->IsSettingsMenuOpen() && SettingsBodyBox.IsValid() && SettingsBodyBox->GetVisibility().IsVisible())
    {
        const FSlateRect SetR = SettingsBodyBox->GetCachedGeometry().GetLayoutBoundingRect();
        if (SetR.GetSize().X > 1.f && SetR.GetSize().Y > 1.f)
        {
            BranchStripContainers.Add({ TEXT("SettingsCard"), SetR });
        }
    }
    if (bInEnding)
    {
        if (EndingArrivalCardWidget.IsValid() && EndingArrivalCardWidget->GetVisibility().IsVisible())
        {
            const FSlateRect AR = EndingArrivalCardWidget->GetCachedGeometry().GetLayoutBoundingRect();
            if (AR.GetSize().X > 1.f && AR.GetSize().Y > 1.f)
            {
                BranchStripContainers.Add({ TEXT("EndingArrivalCard"), AR });
            }
        }
        CollectBranchStrip(TEXT("EndingBranchStrip"), EndingBranchStripWidget, EndingBranchButtons, TEXT("EndingBranchBtn"));
    }
    if (bInIntroFilm || bInEndingFilm)
    {
        if (CinemaVideoBoxWidget.IsValid() && CinemaVideoBoxWidget->GetVisibility().IsVisible())
        {
            const FSlateRect VR = CinemaVideoBoxWidget->GetCachedGeometry().GetLayoutBoundingRect();
            if (VR.GetSize().X > 1.f && VR.GetSize().Y > 1.f)
            {
                BranchStripContainers.Add({ TEXT("CinemaVideoBox"), VR });
            }
        }
        if (CinemaTitleCardWidget.IsValid() && CinemaTitleCardWidget->GetVisibility().IsVisible())
        {
            const FSlateRect TR = CinemaTitleCardWidget->GetCachedGeometry().GetLayoutBoundingRect();
            if (TR.GetSize().X > 1.f && TR.GetSize().Y > 1.f)
            {
                BranchStripContainers.Add({ TEXT("CinemaTitleCard"), TR });
            }
            Collect(TEXT("CinemaTitleKicker"), CinemaTitleKickerWidget);
            Collect(TEXT("CinemaTitleMain"), CinemaTitleMainWidget);
            Collect(TEXT("CinemaTitleSub"), CinemaTitleSubWidget);
        }
        Collect(TEXT("CinemaSubtitle"), CinemaSubtitleCardWidget);
        Collect(TEXT("CinemaFooter"), CinemaFooterTextWidget);
        Collect(TEXT("CinemaSkipBtn"), CinemaSkipButtonWidget);
    }

    Res.CheckedCount = ActiveRects.Num() + BranchStripContainers.Num();
    Res.CheckedNames.Reserve(Res.CheckedCount);
    for (const FNamedRect& S : BranchStripContainers)
    {
        Res.CheckedNames.Add(S.Name);
    }
    for (const FNamedRect& N : ActiveRects)
    {
        Res.CheckedNames.Add(N.Name);
    }
    const FSlateRect RootRect = GetCachedGeometry().GetLayoutBoundingRect();
    const bool bHaveRootBounds = (RootRect.GetSize().X > 10.f && RootRect.GetSize().Y > 10.f);
    const float DpiScale = FMath::Max(1.f, GetCachedGeometry().GetAccumulatedLayoutTransform().GetScale());
    const float OobEps = 1.5f * DpiScale;
    const float OverlapEps = 0.5f * DpiScale;

    TArray<FString> Notes;
    for (const FNamedRect& S : BranchStripContainers)
    {
        if (bHaveRootBounds)
        {
            const FSlateRect& A = S.Rect;
            if (A.Left < RootRect.Left - OobEps || A.Top < RootRect.Top - OobEps
                || A.Right > RootRect.Right + OobEps || A.Bottom > RootRect.Bottom + OobEps)
            {
                ++Res.OutOfBoundsCount;
                Notes.Add(FString::Printf(TEXT("OOB:%s[%.0f,%.0f,%.0f,%.0f]"), *S.Name, A.Left, A.Top, A.Right, A.Bottom));
            }
        }
        // Verify CinemaVideoBox never overlaps external CinemaFooter or CinemaSkipBtn (720p / 150% DPI vertical safety!)
        if (S.Name == TEXT("CinemaVideoBox"))
        {
            const FSlateRect& A = S.Rect;
            for (const FNamedRect& N : ActiveRects)
            {
                if (N.Name != TEXT("CinemaFooter") && N.Name != TEXT("CinemaSkipBtn")) continue;
                const FSlateRect& B = N.Rect;
                const bool bOverlap = (A.Left < B.Right - OverlapEps && A.Right > B.Left + OverlapEps
                    && A.Top < B.Bottom - OverlapEps && A.Bottom > B.Top + OverlapEps);
                if (bOverlap)
                {
                    ++Res.OverlapCount;
                    Notes.Add(FString::Printf(TEXT("OVERLAP:%s[%.0f,%.0f,%.0f,%.0f]x%s[%.0f,%.0f,%.0f,%.0f]"),
                        *S.Name, A.Left, A.Top, A.Right, A.Bottom,
                        *N.Name, B.Left, B.Top, B.Right, B.Bottom));
                }
            }
        }
    }
    for (int32 i = 0; i < ActiveRects.Num(); ++i)
    {
        const FSlateRect& A = ActiveRects[i].Rect;
        if (bHaveRootBounds)
        {
            if (A.Left < RootRect.Left - OobEps || A.Top < RootRect.Top - OobEps
                || A.Right > RootRect.Right + OobEps || A.Bottom > RootRect.Bottom + OobEps)
            {
                ++Res.OutOfBoundsCount;
                Notes.Add(FString::Printf(TEXT("OOB:%s[%.0f,%.0f,%.0f,%.0f]"), *ActiveRects[i].Name, A.Left, A.Top, A.Right, A.Bottom));
            }
        }
        for (int32 j = i + 1; j < ActiveRects.Num(); ++j)
        {
            const FSlateRect& B = ActiveRects[j].Rect;
            const bool bOverlap = (A.Left < B.Right - OverlapEps && A.Right > B.Left + OverlapEps
                && A.Top < B.Bottom - OverlapEps && A.Bottom > B.Top + OverlapEps);
            if (bOverlap)
            {
                ++Res.OverlapCount;
                Notes.Add(FString::Printf(TEXT("OVERLAP:%s[%.0f,%.0f,%.0f,%.0f]x%s[%.0f,%.0f,%.0f,%.0f]"),
                    *ActiveRects[i].Name, A.Left, A.Top, A.Right, A.Bottom,
                    *ActiveRects[j].Name, B.Left, B.Top, B.Right, B.Bottom));
            }
        }
    }

    if (Notes.Num() == 0)
    {
        TArray<FString> Bounds;
        for (const FNamedRect& S : BranchStripContainers)
        {
            Bounds.Add(FString::Printf(TEXT("%s(%.0f,%.0f,%.0f,%.0f)"), *S.Name, S.Rect.Left, S.Rect.Top, S.Rect.Right, S.Rect.Bottom));
        }
        for (const FNamedRect& N : ActiveRects)
        {
            Bounds.Add(FString::Printf(TEXT("%s(%.0f,%.0f,%.0f,%.0f)"), *N.Name, N.Rect.Left, N.Rect.Top, N.Rect.Right, N.Rect.Bottom));
        }
        Res.Summary = FString::Join(Bounds, TEXT(";"));
    }
    else
    {
        Res.Summary = FString::Join(Notes, TEXT(";"));
    }
    return Res;
}

void SAftertoneHUD::InvalidateLocalizedPanels()
{
    bPipeStage1Built = false;
    bPipeStage2Built = false;
    bTapePanelBuilt = false;
    bMorsePanelBuilt = false;
    bVoiceprintPanelBuilt = false;
    if (PipeBodyBox.IsValid()) PipeBodyBox->ClearChildren();
    if (TapeEditBodyBox.IsValid()) TapeEditBodyBox->ClearChildren();
    if (MorseLampBodyBox.IsValid()) MorseLampBodyBox->ClearChildren();
    if (VoiceprintBodyBox.IsValid()) VoiceprintBodyBox->ClearChildren();
    ToastMessage.Empty();
    ToastTimer = 0.f;
    AchToastTitle.Empty();
    AchToastDesc.Empty();
    AchToastTimer = 0.f;
    AreaBannerTitle.Empty();
    AreaBannerSubtitle.Empty();
    AreaBannerTimer = 0.f;
    RebuildDynamicSections();
}

void SAftertoneHUD::AuditWidgetTreeForCjkLeaks(const TSharedRef<SWidget>& Root, FAftertoneCjkAuditResult& InOutResult, const FString& ScopeTag)
{
    TArray<TSharedRef<SWidget>> Stack;
    Stack.Add(Root);
    TArray<FString> Leaks;
    while (Stack.Num() > 0)
    {
        const TSharedRef<SWidget> Cur = Stack.Pop(EAllowShrinking::No);
        if (!Cur->GetVisibility().IsVisible())
        {
            continue;
        }
        ++InOutResult.CheckedWidgets;
        if (Cur->GetType() == FName(TEXT("STextBlock")))
        {
            const TSharedRef<STextBlock> TB = StaticCastSharedRef<STextBlock>(Cur);
            const FString Txt = TB->GetText().ToString();
            if (!Txt.IsEmpty() && FAftertoneLoc::ContainsCjk(Txt) && !FAftertoneLoc::IsAllowedCjkInEnglishMode(Txt))
            {
                ++InOutResult.LeakedCount;
                const FString Snippet = (Txt.Len() > 64) ? (Txt.Left(64) + TEXT("...")) : Txt;
                Leaks.Add(FString::Printf(TEXT("%s:[%s]"), *ScopeTag, *Snippet));
            }
        }
        FChildren* Children = Cur->GetChildren();
        if (Children)
        {
            const int32 Num = Children->Num();
            for (int32 i = 0; i < Num; ++i)
            {
                Stack.Add(Children->GetChildAt(i));
            }
        }
    }
    if (Leaks.Num() > 0)
    {
        if (!InOutResult.Summary.IsEmpty()) InOutResult.Summary += TEXT("; ");
        InOutResult.Summary += FString::Join(Leaks, TEXT("; "));
    }
}

FAftertoneCjkAuditResult SAftertoneHUD::AuditVisibleCjkLeaks() const
{
    FAftertoneCjkAuditResult Res;
    const TSharedRef<SWidget> SelfRef = ConstCastSharedRef<SWidget>(AsShared());
    AuditWidgetTreeForCjkLeaks(SelfRef, Res, TEXT("HUD"));
    if (Res.Summary.IsEmpty())
    {
        Res.Summary = TEXT("CLEAN");
    }
    return Res;
}

bool SAftertoneHUD::IsEchoBannerTopDocked() const
{
    const bool bCharBottom = CharacterPtr.IsValid()
        && (CharacterPtr->IsInspectingProp()
            || CharacterPtr->IsRadioTunerOpen()
            || CharacterPtr->IsPhysicalHoldActive()
            || CharacterPtr->IsJournalOpen());
    const bool bStoryBottom = StoryPtr.IsValid()
        && (StoryPtr->IsAnyConsoleOpen()
            || StoryPtr->IsBlockingDialogueActive()
            || StoryPtr->IsNonBlockingDialogueActive());
    return bCharBottom || bStoryBottom;
}

FReply SAftertoneHUD::OnKeyDown(const FGeometry& MyGeometry, const FKeyEvent& InKeyEvent)
{
    if (CharacterPtr.IsValid() && CharacterPtr->IsSettingsMenuOpen() && !CharacterPtr->GetPendingRebindAction().IsNone())
    {
        if (CharacterPtr->HandleSettingsRebindKeyPress(InKeyEvent.GetKey()))
        {
            return FReply::Handled();
        }
    }
    return SCompoundWidget::OnKeyDown(MyGeometry, InKeyEvent);
}

FReply SAftertoneHUD::OnMouseButtonDown(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent)
{
    if (CharacterPtr.IsValid() && CharacterPtr->IsSettingsMenuOpen() && !CharacterPtr->GetPendingRebindAction().IsNone())
    {
        const FKey Btn = MouseEvent.GetEffectingButton();
        if (Btn == EKeys::MiddleMouseButton || Btn == EKeys::ThumbMouseButton || Btn == EKeys::ThumbMouseButton2)
        {
            if (CharacterPtr->HandleSettingsRebindKeyPress(Btn))
            {
                return FReply::Handled();
            }
        }
    }
    return SCompoundWidget::OnMouseButtonDown(MyGeometry, MouseEvent);
}

TSharedRef<SWidget> SAftertoneHUD::CreateDiegeticScreenWidget(FName ScreenId, UAftertoneStorySubsystem* Story)
{
    const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush("WhiteBrush");
    TWeakObjectPtr<UAftertoneStorySubsystem> WeakStory = Story;

    const FLinearColor Accent = (ScreenId == TEXT("MAG09"))
        ? FLinearColor(0.96f, 0.76f, 0.28f, 1.f)
        : ((ScreenId == TEXT("ACU12")) ? FLinearColor(0.28f, 0.98f, 0.68f, 1.f) : FLinearColor(0.34f, 0.88f, 0.92f, 1.f));

    TSharedRef<SWidget> CenterBody = SNullWidget::NullWidget;
    FString HeaderTitle = TEXT("WANGCHAO // TELEMETRY");

    if (ScreenId == TEXT("COM02"))
    {
        HeaderTitle = TEXT("COM/02 // 信标回线校验 · 实时载波");
        CenterBody = SNew(SDiegeticCom02Widget).StorySubsystem(WeakStory);
    }
    else if (ScreenId == TEXT("HYD04"))
    {
        HeaderTitle = TEXT("HYD/04 // 气液蓄能均压台 · 4.0 MPa");
        CenterBody = SNew(SDiegeticHyd04Widget).StorySubsystem(WeakStory);
    }
    else if (ScreenId == TEXT("ACU12"))
    {
        HeaderTitle = TEXT("ACU/12 // 苗圃声纹耦合示波");
        CenterBody = SNew(SResonanceScopeWidget).StorySubsystem(WeakStory);
    }
    else if (ScreenId == TEXT("MAG09"))
    {
        HeaderTitle = TEXT("MAG/09 // 1 kHz 偏磁抹音覆录监测");
        CenterBody = SNew(STapeWaveformEditWidget).StorySubsystem(WeakStory);
    }
    else
    {
        HeaderTitle = TEXT("RF/17 · CX-NAV // 测向与 LVLH 交会");
        CenterBody = SNew(SOverlay)
            + SOverlay::Slot()
            [
                SNew(SBox)
                .Visibility_Lambda([WeakStory]()
                {
                    return (WeakStory.IsValid() && WeakStory->HasFlag(TEXT("chaoXun")))
                        ? EVisibility::Collapsed : EVisibility::Visible;
                })
                [ SNew(SRelayRadarWidget).StorySubsystem(WeakStory) ]
            ]
            + SOverlay::Slot()
            [
                SNew(SBox)
                .Visibility_Lambda([WeakStory]()
                {
                    return (WeakStory.IsValid() && WeakStory->HasFlag(TEXT("chaoXun")))
                        ? EVisibility::Visible : EVisibility::Collapsed;
                })
                [ SNew(SOrbitDockWidget).StorySubsystem(WeakStory) ]
            ];
    }

    return SNew(SBox)
        .WidthOverride(512.f)
        .HeightOverride(256.f)
        [
            SNew(SOverlay)
            + SOverlay::Slot()
            [
                SNew(SBorder)
                .BorderImage(WhiteBrush)
                .BorderBackgroundColor(FLinearColor(0.012f, 0.028f, 0.036f, 1.f))
                .Padding(FMargin(14.f, 10.f))
                [
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 6.f))
                    [
                        SNew(STextBlock)
                        .Font(MakeStaticCJKFont(15))
                        .ColorAndOpacity(Accent)
                        .Text_Lambda([HeaderTitle]() { return FText::FromString(ALOC(HeaderTitle)); })
                    ]
                    + SVerticalBox::Slot().FillHeight(1.f)
                    [
                        CenterBody
                    ]
                    + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 0.f))
                    [
                        SNew(STextBlock)
                        .Font(MakeStaticCJKFont(12))
                        .ColorAndOpacity(FLinearColor(0.84f, 0.92f, 0.90f, 1.f))
                        .Text_Lambda([WeakStory, ScreenId]()
                        {
                            if (!WeakStory.IsValid()) return FText::FromString(TEXT("LINK STANDBY"));
                            if (ScreenId == TEXT("COM02"))
                            {
                                if (WeakStory->HasFlag(TEXT("duplex"))) return FText::FromString(ALOC(TEXT("● 双线核验锁定 · 确认活人回声")));
                                const auto& D = WeakStory->GetDuplexState();
                                return FText::FromString(ALOC(D.bMuted ? TEXT("● 喇叭已静默 · 监听回线 A / B") : TEXT("⚠ 循环报零播报遮盖中")));
                            }
                            if (ScreenId == TEXT("HYD04"))
                            {
                                const auto& P = WeakStory->GetPressureState();
                                return FText::FromString(FAftertoneLoc::Fmt(TEXT("主缸 %.1f MPa ｜ 副缸 %.1f MPa ｜ 旁通 %.1f MPa"), P.MainMPa, P.SubMPa, P.BypassMPa));
                            }
                            if (ScreenId == TEXT("ACU12"))
                            {
                                if (WeakStory->HasFlag(TEXT("resonance"))) return FText::FromString(ALOC(TEXT("● 门禁声纹已解封 · 第七苗圃开放")));
                                const auto& R = WeakStory->GetResonanceState();
                                return FText::FromString(R.bManualKnockStage ? ALOC(TEXT("● 通道锁相完成 · 请直敲钢门「···━」")) : FAftertoneLoc::Fmt(TEXT("通道 %d/2 ｜ 周期 %d · 相位 %d"), R.ChannelIndex + 1, R.Cycles, R.Phase));
                            }
                            if (ScreenId == TEXT("MAG09"))
                            {
                                const auto& T = WeakStory->GetTapeEditState();
                                return FText::FromString(FAftertoneLoc::Fmt(TEXT("游标 %04.1f / 16.0 s ｜ %s"),
                                    T.PlayheadSec, *ALOC(T.bSolved ? TEXT("● 复录母盘已封装") : (T.bTransportPlaying ? TEXT("▶ 实机走带中") : TEXT("待命 · 00:17 磁头就绪")))));
                            }
                            if (WeakStory->HasFlag(TEXT("chaoXun")))
                            {
                                const auto& O = WeakStory->GetOrbitDockState();
                                return FText::FromString(FAftertoneLoc::IsEnglish()
                                    ? FString::Printf(TEXT("Δr %+.0f m | Δx %+.0f m | v %+.2f m/s (x250)"), O.GetRadialOffsetMeters(), O.GetAlongTrackMeters(), O.GetRelativeVelocityMps())
                                    : FString::Printf(TEXT("Δr %+.0f m ｜ Δx %+.0f m ｜ v %+.2f m/s（×250）"), O.GetRadialOffsetMeters(), O.GetAlongTrackMeters(), O.GetRelativeVelocityMps()));
                            }
                            const auto& S = WeakStory->GetSignalState();
                            return FText::FromString(FAftertoneLoc::Fmt(TEXT("阵列 A %+d° ｜ 阵列 B %+d° ｜ %s"),
                                S.AngleA, S.AngleB, *ALOC(S.bSolved ? TEXT("● K07 已锁定") : TEXT("双基线扫描中"))));
                        })
                    ]
                ]
            ]
            + SOverlay::Slot()
            [
                SNew(SHudChromeFrame).AccentColor(Accent).BracketLen(14.f)
            ]
        ];
}

TSharedRef<SWidget> SAftertoneHUD::BuildMorseStrip(const FString& Code, const FLinearColor& BarColor) const
{
    const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush("WhiteBrush");
    TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
    if (Code.IsEmpty())
    {
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center)
        [
            SNew(STextBlock)
            .Font(MakeCJKFont(12))
            .ColorAndOpacity(FLinearColor(0.50f, 0.56f, 0.58f, 1.f))
            .Text(FText::FromString(ALOC(TEXT("待发"))))
        ];
        return Row;
    }

    for (int32 i = 0; i < Code.Len(); ++i)
    {
        const bool bLong = (Code[i] == TCHAR('L'));
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 7.f, 0.f))
        [
            SNew(SBox).WidthOverride(bLong ? 34.f : 13.f).HeightOverride(12.f)
            [
                SNew(SImage).Image(WhiteBrush).ColorAndOpacity(BarColor)
            ]
        ];
    }
    FString Label;
    for (int32 i = 0; i < Code.Len(); ++i)
    {
        if (i > 0) Label += TEXT("·");
        Label += (Code[i] == TCHAR('L')) ? ALOC(TEXT("长")) : ALOC(TEXT("短"));
    }
    Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(6.f, 0.f, 0.f, 0.f))
    [
        SNew(STextBlock)
        .Font(MakeCJKFont(11))
        .ColorAndOpacity(FLinearColor(0.75f, 0.82f, 0.82f, 1.f))
        .Text(FText::FromString(ALOC(Label)))
    ];
    return Row;
}

void SAftertoneHUD::Construct(const FArguments& InArgs)
{
    CharacterPtr = InArgs._OwnerCharacter;
    StoryPtr = InArgs._StorySubsystem;

    const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush("WhiteBrush");

    const FLinearColor PanelBg = AftertoneHudTokens::PanelBg;
    const FLinearColor PanelBgDeep = AftertoneHudTokens::PanelBgDeep;
    const FLinearColor PanelBgDiegetic = AftertoneHudTokens::PanelBgDiegetic;
    const FLinearColor AccentTeal = AftertoneHudTokens::AccentTeal;
    const FLinearColor AccentAmber = AftertoneHudTokens::AccentAmber;
    const FLinearColor TextPrimary = AftertoneHudTokens::TextPrimary;
    const FLinearColor TextMuted = AftertoneHudTokens::TextMuted;

    ChildSlot
    [
        SNew(SOverlay)

        // 0. ASPECT-SAFE 2.39:1 CINEMATIC LETTERBOX (strictly during staged Clinic Cen Yao awakening; subtitles & overlays render cleanly on top!)
        + SOverlay::Slot()
        .HAlign(HAlign_Fill)
        .VAlign(VAlign_Fill)
        [
            SNew(SCinemaLetterboxWidget).OwnerCharacter(CharacterPtr)
        ]

        // 1B. TOP-CENTER: Live A2 Atmospheric Emergency Banner (no fake countdown timer!)
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Top)
        .Padding(FMargin(0.f, 108.f, 0.f, 0.f))
        [
            SNew(SBox)
            .Visibility_Lambda([this]()
            {
                return (StoryPtr.IsValid() && StoryPtr->IsDepressurizeActive())
                    ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
            })
            [
                WrapGlassPanel(
                    SNew(STextBlock)
                    .Font(MakeCJKFont(15))
                    .ColorAndOpacity(FLinearColor(1.0f, 0.88f, 0.56f, 1.f))
                    .Text_Lambda([this]()
                    {
                        if (!StoryPtr.IsValid()) return FText::GetEmpty();
                        const TCHAR* PhaseMsg = StoryPtr->IsInsideVentTunnel()
                            ? TEXT("正在上层 3D 维修通风管穿行，贴壁绕行蒸汽喷口")
                            : ((StoryPtr->GetCurrentRoom() == TEXT("garden"))
                                ? TEXT("已抵第七苗圃前厅，在 ECLSS-07 恢复安全呼吸窗并亲手敲门")
                                : TEXT("主门已防爆锁死，钻东北角上层通风管绕行前往苗圃"));
                        return FText::FromString(FAftertoneLoc::Fmt(TEXT("紧急警报 · 泵房主门防爆锁死   ｜   %s"), *ALOC(PhaseMsg)));
                    }),
                    FLinearColor(0.38f, 0.045f, 0.04f, 0.84f),
                    FLinearColor(1.0f, 0.32f, 0.22f, 1.f),
                    FMargin(22.f, 9.f),
                    6.0f,
                    9.f)
            ]
        ]

        // 1. TOP-LEFT: Minimalist Frosted Room & Live Objective Card (hidden cleanly in [H] Minimal HUD mode)
        + SOverlay::Slot()
        .HAlign(HAlign_Left)
        .VAlign(VAlign_Top)
        .Padding(FMargin(AftertoneHudTokens::SafeMarginX, AftertoneHudTokens::SafeMarginY))
        [
            SAssignNew(TopLeftCardWidget, SBox)
            .Visibility_Lambda([this]()
            {
                const bool bHide = CharacterPtr.IsValid()
                    && (CharacterPtr->IsTitleScreenActive() || CharacterPtr->IsIntroFilmPlaying()
                        || CharacterPtr->IsMinimalHud() || CharacterPtr->GetCinemaLetterboxAlpha() > 0.35f);
                return bHide ? EVisibility::Collapsed : EVisibility::HitTestInvisible;
            })
            [
                WrapGlassPanel(
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight()
                    [
                        SNew(STextBlock)
                        .Font(MakeDisplayFont(14))
                        .ColorAndOpacity(AccentTeal)
                        .Text_Lambda([this]()
                        {
                            return StoryPtr.IsValid()
                                ? FText::FromString(ALOC(TEXT("望潮号 // ")) + StoryPtr->GetCurrentRoomDisplayName())
                                : FText::FromString(ALOC(TEXT("望潮号 // 回收气闸 · AX-01")));
                        })
                    ]
                    + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 0.f))
                    [
                        SNew(SBox).MaxDesiredWidth(AftertoneHudTokens::TopLeftMaxWidth)
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(12))
                            .ColorAndOpacity(TextPrimary)
                            .AutoWrapText(true)
                            .Text_Lambda([this]()
                            {
                                return StoryPtr.IsValid()
                                    ? FText::FromString(StoryPtr->GetCurrentObjective())
                                    : FText::GetEmpty();
                            })
                        ]
                    ],
                    PanelBg, AccentTeal, FMargin(14.f, 9.f), 5.0f, 8.f)
            ]
        ]

        // 1C. BOTTOM-RIGHT: Ultra-clean Whisper Shortcut Bar (dynamically reflects custom keybinds!)
        + SOverlay::Slot()
        .HAlign(HAlign_Right)
        .VAlign(VAlign_Bottom)
        .Padding(FMargin(AftertoneHudTokens::SafeMarginX, AftertoneHudTokens::SafeMarginY))
        [
            SAssignNew(BottomRightCardWidget, SBox)
            .Visibility_Lambda([this]()
            {
                if (!CharacterPtr.IsValid()) return EVisibility::Collapsed;
                const bool bDialogue = StoryPtr.IsValid() && StoryPtr->IsBlockingDialogueActive();
                const bool bModal = StoryPtr.IsValid() && (StoryPtr->IsAnyConsoleOpen() || StoryPtr->IsEndingActive());
                const bool bFree = !CharacterPtr->IsSystemOverlayActive() && !CharacterPtr->IsInspectingProp()
                    && !CharacterPtr->IsJournalOpen() && !CharacterPtr->IsMinimalHud()
                    && !CharacterPtr->IsPhysicalHoldActive() && !CharacterPtr->IsRadioTunerOpen()
                    && CharacterPtr->GetCinemaLetterboxAlpha() <= 0.35f && !bDialogue && !bModal;
                return bFree ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
            })
            [
                WrapGlassPanel(
                    SNew(STextBlock)
                    .Font(MakeMonoFont(11))
                    .ColorAndOpacity(FLinearColor(0.76f, 0.86f, 0.88f, 0.90f))
                    .Text_Lambda([this]()
                    {
                        if (!CharacterPtr.IsValid())
                        {
                            return FText::FromString(ALOC(TEXT("[Q/右键] 拾音 · [F] 白光 · [V] UV · [R] 录音 · [G] 工牌 · [Tab] 调查板 · [Esc] 菜单")));
                        }
                        if (CharacterPtr->IsGamepadActive())
                        {
                            return FText::FromString(ALOC(TEXT("[A] 交互  [LB] 拾音  [X] 白光  [Y] UV  [RB] 录音  [View] 调查板  [Menu] 菜单")));
                        }
                        return FText::FromString(FAftertoneLoc::Fmt(TEXT("[%s/右键] 拾音  [%s] 白光  [%s] UV  [%s] 录音  [%s] 工牌  [%s] 调查板  [F5/F9] 存读  [Esc] 菜单"),
                            *CharacterPtr->GetActionKeyLabel(TEXT("Earpiece")),
                            *CharacterPtr->GetActionKeyLabel(TEXT("Flashlight")),
                            *CharacterPtr->GetActionKeyLabel(TEXT("UvLamp")),
                            *CharacterPtr->GetActionKeyLabel(TEXT("RecLamp")),
                            *CharacterPtr->GetActionKeyLabel(TEXT("PassInspect")),
                            *CharacterPtr->GetActionKeyLabel(TEXT("Journal"))));
                    }),
                    FLinearColor(0.014f, 0.030f, 0.040f, 0.62f),
                    FLinearColor(0.36f, 0.86f, 0.84f, 0.50f),
                    FMargin(13.f, 6.f),
                    4.0f,
                    7.f)
            ]
        ]

        // 2. TOP-RIGHT: Dual-Channel Earpiece Telemetry, Physical REC Lamp & 60fps Contact Mic Oscilloscope Radar
        + SOverlay::Slot()
        .HAlign(HAlign_Right)
        .VAlign(VAlign_Top)
        .Padding(FMargin(AftertoneHudTokens::SafeMarginX, AftertoneHudTokens::SafeMarginY))
        [
            SAssignNew(TopRightCardWidget, SBox)
            .Visibility_Lambda([this]()
            {
                if (!CharacterPtr.IsValid()) return EVisibility::Collapsed;
                if (CharacterPtr->IsTitleScreenActive() || CharacterPtr->IsIntroFilmPlaying()) return EVisibility::Collapsed;
                const bool bContact = StoryPtr.IsValid() && StoryPtr->GetEarpieceMode() == EAftertoneEarpieceMode::ContactMic;
                const bool bCinematicHide = CharacterPtr->IsMinimalHud() || CharacterPtr->GetCinemaLetterboxAlpha() > 0.35f;
                if (bCinematicHide && !bContact) return EVisibility::Collapsed;
                return EVisibility::HitTestInvisible;
            })
            [
                WrapGlassPanel(
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight()
                    [
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                        [
                            SNew(STextBlock)
                            .Font(MakeMonoFont(13))
                            .ColorAndOpacity_Lambda([this, AccentTeal, AccentAmber]()
                            {
                                const bool bContact = StoryPtr.IsValid() && StoryPtr->GetEarpieceMode() == EAftertoneEarpieceMode::ContactMic;
                                return FSlateColor(bContact ? AccentAmber : AccentTeal);
                            })
                            .Text_Lambda([this]()
                            {
                                const bool bContact = StoryPtr.IsValid() && StoryPtr->GetEarpieceMode() == EAftertoneEarpieceMode::ContactMic;
                                return FText::FromString(ALOC(bContact ? TEXT("CONTACT // 舱壁拾音") : TEXT("RADIO // 公开无线电")));
                            })
                        ]
                        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(14.f, 0.f, 0.f, 0.f)).VAlign(VAlign_Center)
                        [
                            SNew(STextBlock)
                            .Font(MakeMonoFont(12))
                            .ColorAndOpacity_Lambda([this]()
                            {
                                const bool bOn = StoryPtr.IsValid() && StoryPtr->IsRecLampOn();
                                if (!bOn) return FSlateColor(FLinearColor(0.45f, 0.50f, 0.52f, 1.f));
                                const float Glow = 0.65f + 0.35f * FMath::Sin(PulsePhase * 3.8f);
                                return FSlateColor(FLinearColor(0.98f, 0.22f * Glow, 0.18f * Glow, 1.f));
                            })
                            .Text_Lambda([this]()
                            {
                                const bool bOn = StoryPtr.IsValid() && StoryPtr->IsRecLampOn();
                                return FText::FromString(ALOC(bOn ? TEXT("● REC") : TEXT("○ OFF")));
                            })
                        ]
                        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(12.f, 0.f, 0.f, 0.f)).VAlign(VAlign_Center)
                        [
                            SNew(STextBlock)
                            .Font(MakeMonoFont(11))
                            .ColorAndOpacity_Lambda([this, AccentAmber]()
                            {
                                if (CharacterPtr.IsValid() && CharacterPtr->IsUvLampOn())
                                {
                                    return FSlateColor(FLinearColor(0.66f, 0.44f, 1.0f, 1.f));
                                }
                                const bool bLamp = CharacterPtr.IsValid() && CharacterPtr->IsFlashlightOn();
                                return FSlateColor(bLamp ? AccentAmber : FLinearColor(0.42f, 0.48f, 0.50f, 1.f));
                            })
                            .Text_Lambda([this]()
                            {
                                if (CharacterPtr.IsValid() && CharacterPtr->IsUvLampOn()) return FText::FromString(TEXT("◆ UV 365nm"));
                                const bool bLamp = CharacterPtr.IsValid() && CharacterPtr->IsFlashlightOn();
                                return FText::FromString(ALOC(bLamp ? TEXT("◆ 灯开") : TEXT("◇ 灯关")));
                            })
                        ]
                    ]
                    + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 7.f, 0.f, 0.f))
                    [
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 10.f, 0.f))
                        [
                            SNew(SBox).MaxDesiredWidth(175.f)
                            [
                                SNew(STextBlock)
                                .Font(MakeCJKFont(11))
                                .ColorAndOpacity(TextMuted)
                                .AutoWrapText(true)
                                .Text_Lambda([this]()
                                {
                                    if (!CharacterPtr.IsValid()) return FText::GetEmpty();
                                    const bool bContact = StoryPtr.IsValid() && StoryPtr->GetEarpieceMode() == EAftertoneEarpieceMode::ContactMic;
                                    if (!bContact) return FText::FromString(ALOC(TEXT("回线载波")));
                                    const FString Src = CharacterPtr->GetContactSignalLabel();
                                    return FText::FromString(ALOC(Src.IsEmpty() ? ALOC(TEXT("拾音表针")) : ALOC(Src)));
                                })
                            ]
                        ]
                        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
                        [
                            SNew(SBox).WidthOverride(155.f).HeightOverride(8.f)
                            [
                                SNew(SProgressBar)
                                .Percent_Lambda([this]()
                                {
                                    return CharacterPtr.IsValid() ? CharacterPtr->GetAcousticMeterLevel() : 0.08f;
                                })
                                .FillColorAndOpacity_Lambda([this, AccentTeal, AccentAmber]()
                                {
                                    const bool bContact = StoryPtr.IsValid() && StoryPtr->GetEarpieceMode() == EAftertoneEarpieceMode::ContactMic;
                                    return FSlateColor(bContact ? AccentAmber : AccentTeal);
                                })
                            ]
                        ]
                    ]
                    + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 7.f, 0.f, 0.f))
                    [
                        SNew(SVerticalBox)
                        .Visibility_Lambda([this]()
                        {
                            const bool bContact = StoryPtr.IsValid() && StoryPtr->GetEarpieceMode() == EAftertoneEarpieceMode::ContactMic;
                            return bContact ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
                        })
                        + SVerticalBox::Slot().AutoHeight()
                        [
                            SNew(SAcousticRadarWidget).OwnerCharacter(CharacterPtr)
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 0.f))
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(11))
                            .ColorAndOpacity_Lambda([this, AccentAmber]()
                            {
                                if (!CharacterPtr.IsValid()) return FSlateColor(FLinearColor(0.64f, 0.74f, 0.76f, 1.f));
                                const FAftertoneAcousticReading& R = CharacterPtr->GetAcousticReading();
                                if (R.bLocked) return FSlateColor(FLinearColor(0.28f, 0.98f, 0.68f, 1.f));
                                if (R.bDiscoverable && R.LockProgress > 0.05f) return FSlateColor(AccentAmber);
                                return FSlateColor(FLinearColor(0.68f, 0.78f, 0.80f, 1.f));
                            })
                            .Text_Lambda([this]()
                            {
                                if (!CharacterPtr.IsValid()) return FText::GetEmpty();
                                if (CharacterPtr->GetPingReplySonarAlpha() > 0.05f && !CharacterPtr->GetPingReplyLabel().IsEmpty())
                                {
                                    const float RDeg = CharacterPtr->GetPingReplyBearingDeg();
                                    const TCHAR* RSide = (FMath::Abs(RDeg) <= 10.f) ? TEXT("正前")
                                        : (RDeg < 0.f ? TEXT("左偏") : TEXT("右偏"));
                                    return FText::FromString(FAftertoneLoc::Fmt(TEXT("★ 回波定位：%s（%s %d°）"),
                                        *ALOC(CharacterPtr->GetPingReplyLabel()), *ALOC(RSide), FMath::RoundToInt(FMath::Abs(RDeg))));
                                }
                                const FAftertoneAcousticReading& R = CharacterPtr->GetAcousticReading();
                                if (!R.bHasDirection)
                                {
                                    return FText::FromString(ALOC(TEXT("[左键] 主动敲壁探测回声  ｜  扫视舱壁锁定微震声纹")));
                                }
                                const TCHAR* Side = (FMath::Abs(R.BearingDeg) <= 10.f) ? TEXT("正前")
                                    : (R.BearingDeg < 0.f ? TEXT("左偏") : TEXT("右偏"));
                                const int32 AbsDeg = FMath::RoundToInt(FMath::Abs(R.BearingDeg));
                                if (R.bDiscoverable)
                                {
                                    if (R.bLocked)
                                    {
                                        return FText::FromString(FAftertoneLoc::Fmt(TEXT("● 声纹已归档  ｜  方位 %s %d°"), *ALOC(Side), AbsDeg));
                                    }
                                    if (R.LockProgress > 0.05f)
                                    {
                                        return FText::FromString(FAftertoneLoc::Fmt(TEXT("◎ 声纹锁定中 %.0f%%  ｜  保持对准"), R.LockProgress * 100.f));
                                    }
                                    return FText::FromString(FAftertoneLoc::Fmt(TEXT("方位 %s %d°  ｜  靠近并对准中心框收录声纹"), *ALOC(Side), AbsDeg));
                                }
                                return FText::FromString(FAftertoneLoc::Fmt(TEXT("定向微震  ｜  方位 %s %d°  强度 %.0f%%"), *ALOC(Side), AbsDeg, R.Strength * 100.f));
                            })
                        ]
                    ],
                    PanelBg,
                    TAttribute<FLinearColor>::CreateLambda([this, AccentTeal, AccentAmber]()
                    {
                        const bool bContact = StoryPtr.IsValid() && StoryPtr->GetEarpieceMode() == EAftertoneEarpieceMode::ContactMic;
                        return bContact ? AccentAmber : AccentTeal;
                    }),
                    FMargin(15.f, 10.f),
                    5.0f,
                    9.f)
            ]
        ]

        // 3. TOP-CENTER UNIFIED ANTI-OVERLAP VERTICAL STACK:
        //    Hosts Top-Docked Spatial Acoustic Echo (Slot 8B-TOP), Opening Cold-Open Card, Transient Toast & Area Banner
        //    inside a SINGLE SVerticalBox so 122% Large Subtitles + multi-line Echo + Toast flow automatically with ZERO
        //    hardcoded vertical offsets, >=55px clear of Top-Left & Top-Right even at 1280x720, and clear of [Tab] Journal!
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Top)
        .Padding(TAttribute<FMargin>::CreateLambda([WeakChar = CharacterPtr]()
        {
            const bool bJournal = WeakChar.IsValid() && WeakChar->IsJournalOpen();
            return FMargin(0.f, bJournal ? 10.f : AftertoneHudTokens::SafeMarginY, 0.f, 0.f);
        }))
        [
            SNew(SVerticalBox)
            // 3A. Top-Docked Spatial Acoustic Echo (automatically docked here whenever any bottom panel occupies bottom band)
            + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 0.f))
            [
                SAssignNew(TopCenterEchoCardWidget, SBorder)
                .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
                .Padding(0.f)
                .Visibility_Lambda([this]()
                {
                    if (!CharacterPtr.IsValid() || !CharacterPtr->HasActiveEchoMemory()) return EVisibility::Collapsed;
                    if (CharacterPtr->IsSystemOverlayActive() || CharacterPtr->IsJournalOpen() || !IsEchoBannerTopDocked()) return EVisibility::Collapsed;
                    if (StoryPtr.IsValid() && StoryPtr->IsEndingActive()) return EVisibility::Collapsed;
                    return EVisibility::HitTestInvisible;
                })
                .ColorAndOpacity_Lambda([WeakChar = CharacterPtr]()
                {
                    const float A = WeakChar.IsValid() ? WeakChar->GetEchoMemoryAlpha() : 0.f;
                    return FLinearColor(1.f, 1.f, 1.f, A);
                })
                [
                    WrapGlassPanel(
                        SNew(SBox).MinDesiredWidth(320.f).MaxDesiredWidth(AftertoneHudTokens::TopCenterEchoMaxWidth)
                        [
                            SNew(SVerticalBox)
                            + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 2.f, 0.f, 0.f))
                            [
                                SNew(STextBlock)
                                .Font(MakeMonoFont(11))
                                .ColorAndOpacity(AccentAmber)
                                .AutoWrapText(true)
                                .WrapTextAt(AftertoneHudTokens::TopCenterEchoMaxWidth - 34.f)
                                .Text_Lambda([WeakChar = CharacterPtr]()
                                {
                                    return WeakChar.IsValid()
                                        ? FText::FromString(ALOC(TEXT("◎ 空间声学残响 // ")) + ALOC(WeakChar->GetEchoMemoryTitle()))
                                        : FText::GetEmpty();
                                })
                            ]
                            + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 5.f, 0.f, 0.f))
                            [
                                SNew(STextBlock)
                                .Font_Lambda([WeakChar = CharacterPtr]() { return MakeStaticSubtitleFont(13, WeakChar); })
                                .ColorAndOpacity(TextPrimary)
                                .AutoWrapText(true)
                                .WrapTextAt(AftertoneHudTokens::TopCenterEchoMaxWidth - 34.f)
                                .Text_Lambda([WeakChar = CharacterPtr]()
                                {
                                    return WeakChar.IsValid()
                                        ? FText::FromString(FAftertoneLoc::Fmt(TEXT("「%s」"), *ALOC(WeakChar->GetEchoMemoryQuote())))
                                        : FText::GetEmpty();
                                })
                            ]
                        ],
                        FLinearColor(0.016f, 0.036f, 0.046f, 0.88f), AccentAmber, FMargin(16.f, 13.f, 16.f, 10.f), 6.0f, 8.f)
                ]
            ]
            // 3B. Atmospheric Opening Cold-Open Card
            + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight().Padding(FMargin(0.f, 8.f, 0.f, 0.f))
            [
                SNew(SBox)
                .Visibility_Lambda([this]()
                {
                    if (OpeningTimer <= 0.f) return EVisibility::Collapsed;
                    if (CharacterPtr.IsValid() && CharacterPtr->IsJournalOpen()) return EVisibility::Collapsed;
                    return EVisibility::HitTestInvisible;
                })
                [
                    WrapGlassPanel(
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight()
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(22))
                            .ColorAndOpacity(AccentTeal)
                            .Text_Lambda([this]() { return FText::FromString(ALOC(OpeningLine1)); })
                        ]
                        + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 0.f))
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(14))
                            .ColorAndOpacity(AccentAmber)
                            .Text_Lambda([this]() { return FText::FromString(ALOC(OpeningLine2)); })
                        ],
                        FLinearColor(0.015f, 0.036f, 0.046f, 0.80f),
                        AccentTeal,
                        FMargin(32.f, 18.f),
                        8.0f,
                        13.f)
                ]
            ]
            // 3C. Transient Toast (flows automatically below Top-Docked Echo or sits compactly above [Tab] Journal!)
            + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight()
            .Padding(TAttribute<FMargin>::CreateLambda([WeakChar = CharacterPtr]()
            {
                const bool bJournal = WeakChar.IsValid() && WeakChar->IsJournalOpen();
                return FMargin(0.f, bJournal ? 0.f : 8.f, 0.f, 0.f);
            }))
            [
                SAssignNew(TopCenterToastCardWidget, SBox)
                .Visibility_Lambda([this]() { return ToastTimer > 0.f ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
                [
                    WrapGlassPanel(
                        SNew(SBox).MaxDesiredWidth(AftertoneHudTokens::TopCenterEchoMaxWidth)
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(13))
                            .ColorAndOpacity(AccentAmber)
                            .AutoWrapText(true)
                            .WrapTextAt(AftertoneHudTokens::TopCenterEchoMaxWidth - 34.f)
                            .Justification(ETextJustify::Center)
                            .Text_Lambda([this]() { return FText::FromString(ALOC(ToastMessage)); })
                        ],
                        FLinearColor(0.025f, 0.06f, 0.072f, 0.84f),
                        AccentAmber,
                        FMargin(16.f, 7.f),
                        5.5f,
                        8.f)
                ]
            ]
            + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight().Padding(FMargin(0.f, 8.f, 0.f, 0.f))
            [
                SAssignNew(AchievementToastCardWidget, SBox)
                .Visibility_Lambda([this]() { return AchToastTimer > 0.f ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
                [
                    WrapGlassPanel(
                        SNew(SBox).MaxDesiredWidth(460.f)
                        [
                            SNew(SVerticalBox)
                            + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
                            [
                                SNew(STextBlock)
                                .Font(MakeMonoFont(10))
                                .ColorAndOpacity(FLinearColor(0.98f, 0.82f, 0.34f, 1.f))
                                .Text_Lambda([]() { return FText::FromString(ALOC(TEXT("★ 成就解锁 // ACHIEVEMENT UNLOCKED"))); })
                            ]
                            + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 2.f, 0.f, 0.f))
                            [
                                SNew(STextBlock)
                                .Font(MakeDisplayFont(14))
                                .ColorAndOpacity(FLinearColor::White)
                                .Justification(ETextJustify::Center)
                                .Text_Lambda([this]() { return FText::FromString(ALOC(AchToastTitle)); })
                            ]
                            + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 2.f, 0.f, 0.f))
                            [
                                SNew(STextBlock)
                                .Font(MakeCJKFont(11))
                                .ColorAndOpacity(FLinearColor(0.84f, 0.90f, 0.90f, 0.95f))
                                .AutoWrapText(true)
                                .WrapTextAt(420.f)
                                .Justification(ETextJustify::Center)
                                .Text_Lambda([this]() { return FText::FromString(ALOC(AchToastDesc)); })
                            ]
                        ],
                        FLinearColor(0.055f, 0.048f, 0.018f, 0.92f),
                        FLinearColor(0.98f, 0.78f, 0.28f, 1.f),
                        FMargin(18.f, 8.f),
                        6.0f,
                        9.f)
                ]
            ]
            + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight().Padding(FMargin(0.f, 14.f, 0.f, 0.f))
            [
                SNew(SBorder)
                .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
                .Padding(0.f)
                .Visibility_Lambda([this]()
                {
                    if (AreaBannerTimer <= 0.f || OpeningTimer > 0.f || ToastTimer > 0.f || AchToastTimer > 0.f) return EVisibility::Collapsed;
                    if (StoryPtr.IsValid() && (StoryPtr->IsDepressurizeActive() || StoryPtr->IsAnyConsoleOpen() || StoryPtr->IsEndingActive())) return EVisibility::Collapsed;
                    if (CharacterPtr.IsValid() && (CharacterPtr->IsSystemOverlayActive() || CharacterPtr->IsJournalOpen())) return EVisibility::Collapsed;
                    return EVisibility::HitTestInvisible;
                })
                .ColorAndOpacity_Lambda([this]()
                {
                    const float Elapsed = AreaBannerDuration - AreaBannerTimer;
                    const float InAlpha = FMath::Clamp(Elapsed / 0.35f, 0.f, 1.f);
                    const float OutAlpha = FMath::Clamp(AreaBannerTimer / 0.65f, 0.f, 1.f);
                    return FLinearColor(1.f, 1.f, 1.f, FMath::Min(InAlpha, OutAlpha));
                })
                [
                    WrapGlassPanel(
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight()
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(24))
                            .ColorAndOpacity(TextPrimary)
                            .Text_Lambda([this]() { return FText::FromString(ALOC(AreaBannerTitle)); })
                        ]
                        + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 0.f))
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(12))
                            .ColorAndOpacity(AccentTeal)
                            .Text_Lambda([this]() { return FText::FromString(ALOC(AreaBannerSubtitle)); })
                        ],
                        FLinearColor(0.014f, 0.032f, 0.042f, 0.72f),
                        AccentTeal,
                        FMargin(34.f, 12.f),
                        6.0f,
                        10.f)
                ]
            ]
        ]

        // 4. CENTER: Precision Circular Reticle, 3D Hold Tension Micro-Strip, Pure 3D Direct Knock/Morse Strip & Active Wall Ping
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Center)
        [
            SNew(SVerticalBox)
            .Visibility_Lambda([this]()
            {
                if (!CharacterPtr.IsValid()) return EVisibility::Collapsed;
                const bool bHold = CharacterPtr->IsPhysicalHoldActive();
                const bool bDirect3D = StoryPtr.IsValid() && StoryPtr->IsDirect3DInteractiveConsoleOpen() && !StoryPtr->IsWalkthroughActive();
                const bool bDialogue = StoryPtr.IsValid() && StoryPtr->IsBlockingDialogueActive();
                const bool bModal = StoryPtr.IsValid() && (StoryPtr->IsPointerConsoleOpen() || StoryPtr->IsEndingActive());
                const bool bFreeLook = !CharacterPtr->IsSystemOverlayActive() && !CharacterPtr->IsInspectingProp()
                    && !CharacterPtr->IsJournalOpen() && !bDialogue && !bModal;
                if (!bFreeLook) return EVisibility::Collapsed;
                if (CharacterPtr->IsPhotoCaptureMode() && CharacterPtr->IsMinimalHud() && !bHold && !bDirect3D) return EVisibility::Collapsed;
                const bool bHideIdleReticle = CharacterPtr->IsMinimalHud() || CharacterPtr->GetCinemaLetterboxAlpha() > 0.35f;
                if (bHideIdleReticle && !bHold && !bDirect3D && CharacterPtr->GetFocusedPrompt().IsEmpty()) return EVisibility::Collapsed;
                return EVisibility::HitTestInvisible;
            })
            + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight()
            [
                SNew(SOrbitalReticleWidget)
                .OwnerCharacter(CharacterPtr)
                .StorySubsystem(StoryPtr)
                .IsFocused_Lambda([this]()
                {
                    return CharacterPtr.IsValid() && !CharacterPtr->GetFocusedPrompt().IsEmpty();
                })
            ]
            + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight().Padding(FMargin(0.f, 10.f, 0.f, 0.f))
            [
                SNew(SBox)
                .Visibility_Lambda([this]()
                {
                    const bool bHold = CharacterPtr.IsValid() && CharacterPtr->IsPhysicalHoldActive();
                    const bool bDirect3D = StoryPtr.IsValid() && StoryPtr->IsDirect3DInteractiveConsoleOpen() && !StoryPtr->IsWalkthroughActive();
                    return (!bHold && !bDirect3D && CharacterPtr.IsValid() && !CharacterPtr->GetFocusedPrompt().IsEmpty())
                        ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
                })
                [
                    WrapGlassPanel(
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 9.f, 0.f))
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(12))
                            .ColorAndOpacity_Lambda([this, AccentAmber, AccentTeal]()
                            {
                                const EAftertoneFocusCategory Cat = CharacterPtr.IsValid() ? CharacterPtr->GetFocusedCategory() : EAftertoneFocusCategory::Inspect;
                                switch (Cat)
                                {
                                case EAftertoneFocusCategory::Terminal: return FSlateColor(AccentAmber);
                                case EAftertoneFocusCategory::Airlock:  return FSlateColor(FLinearColor(0.36f, 0.88f, 1.0f, 1.f));
                                case EAftertoneFocusCategory::Talk:     return FSlateColor(FLinearColor(0.30f, 0.98f, 0.68f, 1.f));
                                default:                                return FSlateColor(AccentTeal);
                                }
                            })
                            .Text_Lambda([this]()
                            {
                                const EAftertoneFocusCategory Cat = CharacterPtr.IsValid() ? CharacterPtr->GetFocusedCategory() : EAftertoneFocusCategory::Inspect;
                                const FString KeyLbl = CharacterPtr.IsValid() ? CharacterPtr->GetActiveGlyphLabel(TEXT("Interact")) : TEXT("E");
                                switch (Cat)
                                {
                                case EAftertoneFocusCategory::Terminal: return FText::FromString(FAftertoneLoc::Fmt(TEXT("[%s · 终端]"), *KeyLbl));
                                case EAftertoneFocusCategory::Airlock:  return FText::FromString(FAftertoneLoc::Fmt(TEXT("[%s · 舱门]"), *KeyLbl));
                                case EAftertoneFocusCategory::Talk:     return FText::FromString(FAftertoneLoc::Fmt(TEXT("[%s · 对话]"), *KeyLbl));
                                default:                                return FText::FromString(FAftertoneLoc::Fmt(TEXT("[%s · 检视]"), *KeyLbl));
                                }
                            })
                        ]
                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(14))
                            .ColorAndOpacity(TextPrimary)
                            .Text_Lambda([this]()
                            {
                                return CharacterPtr.IsValid()
                                    ? FText::FromString(ALOC(CharacterPtr->GetFocusedPrompt()))
                                    : FText::GetEmpty();
                            })
                        ],
                        FLinearColor(0.016f, 0.036f, 0.046f, 0.78f),
                        TAttribute<FLinearColor>::CreateLambda([this, AccentAmber, AccentTeal]()
                        {
                            const EAftertoneFocusCategory Cat = CharacterPtr.IsValid() ? CharacterPtr->GetFocusedCategory() : EAftertoneFocusCategory::Inspect;
                            switch (Cat)
                            {
                            case EAftertoneFocusCategory::Terminal: return AccentAmber;
                            case EAftertoneFocusCategory::Airlock:  return FLinearColor(0.36f, 0.88f, 1.0f, 1.f);
                            case EAftertoneFocusCategory::Talk:     return FLinearColor(0.30f, 0.98f, 0.68f, 1.f);
                            default:                                return AccentTeal;
                            }
                        }),
                        FMargin(15.f, 7.f),
                        5.0f,
                        8.f)
                ]
            ]
            // 4B. Unified 3D Physical Hold / Tension Micro-Strip (Valves, Winch, 48V Breaker, Irreversible Switches)
            + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight().Padding(FMargin(0.f, 12.f, 0.f, 0.f))
            [
                SNew(SBox)
                .MaxDesiredWidth(520.f)
                .Visibility_Lambda([this]()
                {
                    return (CharacterPtr.IsValid() && CharacterPtr->IsPhysicalHoldActive())
                        ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
                })
                [
                    WrapGlassPanel(
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(15))
                            .ColorAndOpacity_Lambda([this, AccentAmber, AccentTeal]()
                            {
                                if (!CharacterPtr.IsValid()) return FSlateColor(AccentAmber);
                                const FAftertoneHoldHudState& H = CharacterPtr->GetHoldHudState();
                                if (H.bOverTension) return FSlateColor(FLinearColor(1.0f, 0.34f, 0.24f, 1.f));
                                return FSlateColor(H.bHolding ? AccentAmber : AccentTeal);
                            })
                            .Text_Lambda([this]()
                            {
                                if (!CharacterPtr.IsValid()) return FText::GetEmpty();
                                const FAftertoneHoldHudState& H = CharacterPtr->GetHoldHudState();
                                return FText::FromString(FAftertoneLoc::IsEnglish()
                                    ? FString::Printf(TEXT("%s (%.0f%%)"), *ALOC(H.ActionTitle), H.Progress * 100.f)
                                    : FString::Printf(TEXT("%s  （%.0f%%）"), *ALOC(H.ActionTitle), H.Progress * 100.f));
                            })
                        ]
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 4.f, 0.f, 0.f))
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(12))
                            .AutoWrapText(true)
                            .Justification(ETextJustify::Center)
                            .ColorAndOpacity_Lambda([this, TextPrimary]()
                            {
                                if (!CharacterPtr.IsValid()) return FSlateColor(TextPrimary);
                                return CharacterPtr->GetHoldHudState().bOverTension
                                    ? FSlateColor(FLinearColor(1.0f, 0.44f, 0.32f, 1.f))
                                    : FSlateColor(TextPrimary);
                            })
                            .Text_Lambda([this]()
                            {
                                if (!CharacterPtr.IsValid()) return FText::GetEmpty();
                                FString HintStr = ALOC(CharacterPtr->GetHoldHudState().StatusHint);
                                if (CharacterPtr->IsGamepadActive())
                                {
                                    const FString BoundInt = CharacterPtr->GetActionKeyLabel(TEXT("Interact"));
                                    HintStr.ReplaceInline(*FString::Printf(TEXT("[%s / 空格]"), *BoundInt), TEXT("[A]")); // i18n-skip
                                    HintStr.ReplaceInline(*FString::Printf(TEXT("[%s / Space]"), *BoundInt), TEXT("[A]"));
                                    HintStr.ReplaceInline(*FString::Printf(TEXT("[%s]"), *BoundInt), TEXT("[A]"));
                                    HintStr.ReplaceInline(TEXT("[E / 空格]"), TEXT("[A]")); // i18n-skip
                                    HintStr.ReplaceInline(TEXT("[E / Space]"), TEXT("[A]"));
                                    HintStr.ReplaceInline(TEXT("[E]"), TEXT("[A]"));
                                    HintStr.ReplaceInline(TEXT("[Esc]"), TEXT("[B]"));
                                }
                                return FText::FromString(HintStr);
                            })
                        ],
                        FLinearColor(0.015f, 0.032f, 0.044f, 0.78f),
                        TAttribute<FLinearColor>::CreateLambda([this, AccentAmber, AccentTeal]()
                        {
                            if (!CharacterPtr.IsValid()) return AccentAmber;
                            const FAftertoneHoldHudState& H = CharacterPtr->GetHoldHudState();
                            if (H.bOverTension) return FLinearColor(1.0f, 0.28f, 0.20f, 1.f);
                            return H.bHolding ? AccentAmber : AccentTeal;
                        }),
                        FMargin(18.f, 9.f),
                        5.5f,
                        9.f)
                ]
            ]
            // 4C. Pure 3D Direct Door-Knock & Brass Signal Lamp Minimal HUD Strip (Zero Modal / Zero Cursor!)
            + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight().Padding(FMargin(0.f, 14.f, 0.f, 0.f))
            [
                SNew(SBox)
                .MaxDesiredWidth(540.f)
                .Visibility_Lambda([this]()
                {
                    const bool bDirect3D = StoryPtr.IsValid() && StoryPtr->IsDirect3DInteractiveConsoleOpen() && !StoryPtr->IsWalkthroughActive();
                    return bDirect3D ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
                })
                [
                    WrapGlassPanel(
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(15))
                            .ColorAndOpacity_Lambda([this, AccentAmber, AccentTeal]()
                            {
                                const bool bKnock = StoryPtr.IsValid() && StoryPtr->IsDirect3DKnockActive();
                                return FSlateColor(bKnock ? AccentTeal : AccentAmber);
                            })
                            .Text_Lambda([this]()
                            {
                                if (!StoryPtr.IsValid()) return FText::GetEmpty();
                                if (StoryPtr->IsDirect3DKnockActive())
                                {
                                    return FText::FromString(ALOC(TEXT("第七苗圃钢门 · 实景手敲「三短一长」（·  ·  ·  ━）")));
                                }
                                if (StoryPtr->IsLampOpen())
                                {
                                    return FText::FromString(ALOC(TEXT("逃生艇坞舷侧信号灯 · 实景打摩斯「短 · 长 · 短」（·  ━  ·）")));
                                }
                                return FText::FromString(ALOC(TEXT("270° 落地窗黄铜信号灯 · 实景打摩斯「短 · 长 · 短」（·  ━  ·）")));
                            })
                        ]
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 5.f, 0.f, 0.f))
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(16))
                            .ColorAndOpacity(AccentAmber)
                            .Text_Lambda([this]()
                            {
                                if (!StoryPtr.IsValid()) return FText::GetEmpty();
                                FString Code;
                                int32 TotalSlots = 4;
                                float HoldSec = 0.f;
                                float Thresh = 0.32f;
                                bool bHolding = false;
                                if (StoryPtr->IsResonanceOpen() && StoryPtr->GetResonanceState().bManualKnockStage)
                                {
                                    const auto& R = StoryPtr->GetResonanceState();
                                    Code = R.KnockInput; HoldSec = R.KnockHoldSec; bHolding = R.bKnockHolding; TotalSlots = 4; Thresh = 0.32f;
                                }
                                else if (StoryPtr->IsPipeOpen() && StoryPtr->GetPipeState().bGasSafeLocked)
                                {
                                    const auto& P = StoryPtr->GetPipeState();
                                    Code = P.KnockSequence; HoldSec = P.KnockHoldSec; bHolding = P.bKnockHolding; TotalSlots = 4; Thresh = 0.32f;
                                }
                                else if (StoryPtr->IsMorseLampOpen())
                                {
                                    const auto& M = StoryPtr->GetMorseLampState();
                                    Code = M.InputCode; HoldSec = M.HoldSec; bHolding = M.bHoldingShutter; TotalSlots = 3; Thresh = 0.35f;
                                }
                                else if (StoryPtr->IsLampOpen())
                                {
                                    const auto& L = StoryPtr->GetLampState();
                                    Code = L.CodeInput; HoldSec = L.HoldSec; bHolding = L.bHoldingShutter; TotalSlots = 3; Thresh = 0.35f;
                                }
                                FString Out;
                                for (int32 i = 0; i < TotalSlots; ++i)
                                {
                                    if (i > 0) Out += TEXT("   ");
                                    if (i < Code.Len()) Out += (Code[i] == TEXT('L')) ? TEXT("━") : TEXT("●");
                                    else Out += TEXT("○");
                                }
                                if (bHolding)
                                {
                                    Out += FString::Printf(TEXT("     [%s %.2fs]"), *ALOC(HoldSec >= Thresh ? TEXT("长拍 ━") : TEXT("短拍 ●")), HoldSec);
                                }
                                return FText::FromString(ALOC(Out));
                            })
                        ]
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 5.f, 0.f, 0.f))
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(12))
                            .AutoWrapText(true)
                            .Justification(ETextJustify::Center)
                            .ColorAndOpacity(TextPrimary)
                            .Text_Lambda([this]()
                            {
                                if (!StoryPtr.IsValid()) return FText::GetEmpty();
                                if (StoryPtr->IsResonanceOpen() && StoryPtr->GetResonanceState().bManualKnockStage) return FText::FromString(ALOC(StoryPtr->GetResonanceState().StatusText));
                                if (StoryPtr->IsPipeOpen() && StoryPtr->GetPipeState().bGasSafeLocked) return FText::FromString(ALOC(StoryPtr->GetPipeState().StatusText));
                                if (StoryPtr->IsMorseLampOpen()) return FText::FromString(ALOC(StoryPtr->GetMorseLampState().StatusText));
                                if (StoryPtr->IsLampOpen()) return FText::FromString(ALOC(StoryPtr->GetLampState().StatusText));
                                return FText::GetEmpty();
                            })
                        ]
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 5.f, 0.f, 0.f))
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(11))
                            .ColorAndOpacity(TextMuted)
                            .Text_Lambda([this]()
                            {
                                const bool bKnock = StoryPtr.IsValid() && StoryPtr->IsDirect3DKnockActive();
                                const bool bPodLamp = StoryPtr.IsValid() && StoryPtr->IsLampOpen();
                                return FText::FromString(ALOC(bKnock
                                    ? TEXT("[按住 空格 / 左键] 落拍（短 <0.32s / 长 ≥0.32s）   ｜   [Esc] 离开钢门")
                                    : (bPodLamp
                                        ? TEXT("[按住 空格 / 左键] 打灯（短 <0.35s / 长 ≥0.35s）   ｜   [Esc] 离开舷窗")
                                        : TEXT("[按住 空格 / 左键] 打灯（短 <0.35s / 长 ≥0.35s）   ｜   [Esc] 离开落地窗"))));
                            })
                        ],
                        FLinearColor(0.014f, 0.030f, 0.042f, 0.68f),
                        TAttribute<FLinearColor>::CreateLambda([this, AccentAmber, AccentTeal]()
                        {
                            const bool bKnock = StoryPtr.IsValid() && StoryPtr->IsDirect3DKnockActive();
                            return bKnock ? AccentTeal : AccentAmber;
                        }),
                        FMargin(20.f, 10.f),
                        5.5f,
                        9.f)
                ]
            ]
            // 4D. Active [Q] Contact Mic Wall Ping Feedback Whisper
            + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight().Padding(FMargin(0.f, 10.f, 0.f, 0.f))
            [
                SNew(SBorder)
                .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
                .Padding(0.f)
                .Visibility_Lambda([this]()
                {
                    if (!CharacterPtr.IsValid()) return EVisibility::Collapsed;
                    const bool bDirect3D = StoryPtr.IsValid() && StoryPtr->IsDirect3DInteractiveConsoleOpen() && !StoryPtr->IsWalkthroughActive();
                    return (CharacterPtr->GetAcousticPingAlpha() > 0.02f && !CharacterPtr->IsPhysicalHoldActive() && !bDirect3D)
                        ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
                })
                .ColorAndOpacity_Lambda([this]()
                {
                    const float A = CharacterPtr.IsValid() ? FMath::Clamp(CharacterPtr->GetAcousticPingAlpha() * 1.4f, 0.f, 1.f) : 0.f;
                    return FLinearColor(1.f, 1.f, 1.f, A);
                })
                [
                    WrapGlassPanel(
                        SNew(STextBlock)
                        .Font(MakeCJKFont(12))
                        .ColorAndOpacity(AccentTeal)
                        .Text_Lambda([this]()
                        {
                            return CharacterPtr.IsValid()
                                ? FText::FromString(ALOC(CharacterPtr->GetAcousticPingFeedback()))
                                : FText::GetEmpty();
                        }),
                        FLinearColor(0.014f, 0.034f, 0.044f, 0.72f),
                        AccentTeal,
                        FMargin(14.f, 6.f),
                        4.0f,
                        7.f)
                ]
            ]
            // 4E. v3.1: 365nm UV Forensic Scan Progress Micro-Strip
            + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight().Padding(FMargin(0.f, 10.f, 0.f, 0.f))
            [
                SNew(SBox)
                .WidthOverride(420.f)
                .Visibility_Lambda([this]()
                {
                    return (CharacterPtr.IsValid() && CharacterPtr->IsUvLampOn() && CharacterPtr->GetUvScanProgress() > 0.02f)
                        ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
                })
                [
                    WrapGlassPanel(
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
                        [
                            SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(FLinearColor(0.76f, 0.58f, 1.0f, 1.f)).AutoWrapText(true).Justification(ETextJustify::Center)
                            .Text_Lambda([this]()
                            {
                                if (!CharacterPtr.IsValid()) return FText::GetEmpty();
                                const float Pct = CharacterPtr->GetUvScanProgress() * 100.f;
                                const FString Title = ALOC(CharacterPtr->GetUvScanTitle());
                                return FText::FromString(ALOC(Pct >= 99.5f
                                    ? FAftertoneLoc::Fmt(TEXT("✦ 365nm UV 译注 · %s"), *Title)
                                    : FAftertoneLoc::Fmt(TEXT("✦ 365nm 荧光取证中 %.0f%% · %s"), Pct, *Title)));
                            })
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 0.f))
                        [
                            SNew(SBox).HeightOverride(6.f)
                            [
                                SNew(SProgressBar)
                                .Percent_Lambda([this]() { return CharacterPtr.IsValid() ? CharacterPtr->GetUvScanProgress() : 0.f; })
                                .FillColorAndOpacity(FLinearColor(0.56f, 0.36f, 1.0f, 1.f))
                            ]
                        ],
                        FLinearColor(0.024f, 0.016f, 0.048f, 0.78f),
                        FLinearColor(0.62f, 0.40f, 1.0f, 1.f),
                        FMargin(14.f, 7.f),
                        4.5f,
                        7.f)
                ]
            ]
        ]

        // 5. CENTER: COM/02 Buoy Duplex Console Interactive Puzzle Overlay
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Center)
        .Padding(FMargin(40.f))
        [
            SNew(SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
            .Padding(0.f)
            .Visibility_Lambda([this]()
            {
                return (StoryPtr.IsValid() && StoryPtr->IsDuplexOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([this]() { return FLinearColor(1.f, 1.f, 1.f, ConsoleFadeAlpha); })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(760.f)[ SAssignNew(DuplexBodyBox, SVerticalBox) ],
                    PanelBgDiegetic, AccentTeal, FMargin(28.f, 22.f), 8.5f, 14.f)
            ]
        ]

        // 5A2. v3.3 BOTTOM-DOCKED: Dual-Track Voiceprint Overlay Aligner (keeps upper 65% clear for 3D tape deck reels!)
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Bottom)
        .Padding(FMargin(24.f, 0.f, 24.f, 18.f))
        [
            SAssignNew(VoiceprintCardWidget, SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
            .Padding(0.f)
            .Visibility_Lambda([StoryWeak = StoryPtr]()
            {
                return (StoryWeak.IsValid() && StoryWeak->IsVoiceprintOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([WeakSelf = TWeakPtr<const SAftertoneHUD>(StaticCastSharedRef<const SAftertoneHUD>(AsShared()))]()
            {
                const TSharedPtr<const SAftertoneHUD> Self = WeakSelf.Pin();
                return FLinearColor(1.f, 1.f, 1.f, Self.IsValid() ? Self->ConsoleFadeAlpha : 0.f);
            })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(880.f)[ SAssignNew(VoiceprintBodyBox, SVerticalBox) ],
                    PanelBgDiegetic, AccentTeal, FMargin(20.f, 14.f), 8.0f, 12.f)
            ]
        ]

        // 5B. v3.3 BOTTOM-DOCKED: HYD/04 Low-Occlusion Control Deck (upper 70% unobstructed for 3D twin cylinders & analog gauges!)
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Bottom)
        .Padding(FMargin(24.f, 0.f, 24.f, 18.f))
        [
            SAssignNew(PressureCardWidget, SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
            .Padding(0.f)
            .Visibility_Lambda([StoryWeak = StoryPtr]()
            {
                return (StoryWeak.IsValid() && StoryWeak->IsPressureOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([WeakSelf = TWeakPtr<const SAftertoneHUD>(StaticCastSharedRef<const SAftertoneHUD>(AsShared()))]()
            {
                const TSharedPtr<const SAftertoneHUD> Self = WeakSelf.Pin();
                return FLinearColor(1.f, 1.f, 1.f, Self.IsValid() ? Self->ConsoleFadeAlpha : 0.f);
            })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(920.f)[ SAssignNew(PressureBodyBox, SVerticalBox) ],
                    PanelBgDiegetic, AccentTeal, FMargin(20.f, 14.f), 8.0f, 12.f)
            ]
        ]

        // 5C. CENTER: ACU/12 Retro CRT Oscilloscope Overlay (Stage 2 transitions into Pure 3D Direct Door-Knock!)
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Center)
        .Padding(FMargin(40.f))
        [
            SNew(SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
            .Padding(0.f)
            .Visibility_Lambda([this]()
            {
                return (StoryPtr.IsValid() && StoryPtr->IsResonanceOpen()
                    && (!StoryPtr->GetResonanceState().bManualKnockStage || StoryPtr->IsWalkthroughActive()))
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([this]() { return FLinearColor(1.f, 1.f, 1.f, ConsoleFadeAlpha); })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(760.f)[ SAssignNew(ResonanceBodyBox, SVerticalBox) ],
                    PanelBgDiegetic, AccentTeal, FMargin(28.f, 22.f), 8.5f, 14.f)
            ]
        ]

        // 5D. CENTER: SIG/10 Brass Manual Signal Lamp Overlay (Walkthrough fallback only; live play uses Pure 3D Direct Lamp!)
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Center)
        .Padding(FMargin(40.f))
        [
            SNew(SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
            .Padding(0.f)
            .Visibility_Lambda([this]()
            {
                return (StoryPtr.IsValid() && StoryPtr->IsLampOpen() && StoryPtr->IsWalkthroughActive())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([this]() { return FLinearColor(1.f, 1.f, 1.f, ConsoleFadeAlpha); })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(700.f)[ SAssignNew(LampBodyBox, SVerticalBox) ],
                    PanelBgDiegetic, AccentAmber, FMargin(28.f, 22.f), 8.5f, 14.f)
            ]
        ]

        // 5E. v3.3 BOTTOM-DOCKED: PWR/06 Low-Occlusion Control Deck (upper 68% unobstructed for 3D copper busbar, probe & blue arc!)
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Bottom)
        .Padding(FMargin(24.f, 0.f, 24.f, 18.f))
        [
            SAssignNew(CircuitCardWidget, SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
            .Padding(0.f)
            .Visibility_Lambda([StoryWeak = StoryPtr]()
            {
                return (StoryWeak.IsValid() && StoryWeak->IsCircuitOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([WeakSelf = TWeakPtr<const SAftertoneHUD>(StaticCastSharedRef<const SAftertoneHUD>(AsShared()))]()
            {
                const TSharedPtr<const SAftertoneHUD> Self = WeakSelf.Pin();
                return FLinearColor(1.f, 1.f, 1.f, Self.IsValid() ? Self->ConsoleFadeAlpha : 0.f);
            })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(920.f)[ SAssignNew(CircuitBodyBox, SVerticalBox) ],
                    PanelBgDiegetic, AccentAmber, FMargin(20.f, 14.f), 8.0f, 12.f)
            ]
        ]

        // 5F. BOTTOM-DOCKED TRANSLUCENT STRIP: RF/17 Dual-Baseline Direction Finder (upper ~70% shows live 3D dish rotation!)
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Bottom)
        .Padding(FMargin(24.f, 0.f, 24.f, 18.f))
        [
            SNew(SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
            .Padding(0.f)
            .Visibility_Lambda([this]()
            {
                return (StoryPtr.IsValid() && StoryPtr->IsSignalOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([this]() { return FLinearColor(1.f, 1.f, 1.f, ConsoleFadeAlpha); })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(840.f)[ SAssignNew(SignalBodyBox, SVerticalBox) ],
                    FLinearColor(0.014f, 0.032f, 0.046f, 0.74f), AccentTeal, FMargin(20.f, 12.f), 6.0f, 11.f)
            ]
        ]

        // 5G. BOTTOM-DOCKED TRANSLUCENT STRIP: ECLSS-07 Gas Mixing (Stage 2 exits to Pure 3D Direct Door-Knock!)
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Bottom)
        .Padding(FMargin(24.f, 0.f, 24.f, 18.f))
        [
            SNew(SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
            .Padding(0.f)
            .Visibility_Lambda([this]()
            {
                return (StoryPtr.IsValid() && StoryPtr->IsPipeOpen()
                    && (!StoryPtr->GetPipeState().bGasSafeLocked || StoryPtr->IsWalkthroughActive()))
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([this]() { return FLinearColor(1.f, 1.f, 1.f, ConsoleFadeAlpha); })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(780.f)[ SAssignNew(PipeBodyBox, SVerticalBox) ],
                    FLinearColor(0.015f, 0.034f, 0.044f, 0.76f), AccentTeal, FMargin(22.f, 14.f), 6.0f, 11.f)
            ]
        ]

        // 5H. BOTTOM-DOCKED TRANSLUCENT STRIP: MAG/09 Master Tape Redaction (upper ~70% shows spinning 3D tape deck!)
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Bottom)
        .Padding(FMargin(24.f, 0.f, 24.f, 18.f))
        [
            SNew(SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
            .Padding(0.f)
            .Visibility_Lambda([this]()
            {
                return (StoryPtr.IsValid() && StoryPtr->IsTapeEditOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([this]() { return FLinearColor(1.f, 1.f, 1.f, ConsoleFadeAlpha); })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(880.f)[ SAssignNew(TapeEditBodyBox, SVerticalBox) ],
                    FLinearColor(0.016f, 0.032f, 0.044f, 0.76f), AccentAmber, FMargin(20.f, 12.f), 6.0f, 11.f)
            ]
        ]

        // 5I. BOTTOM-DOCKED SEMI-TRANSPARENT: CX-NAV Kepler Orbital Rendezvous HUD (leaves upper 270° panoramic glass 100% visible!)
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Bottom)
        .Padding(FMargin(24.f, 0.f, 24.f, 22.f))
        [
            SNew(SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
            .Padding(0.f)
            .Visibility_Lambda([this]()
            {
                return (StoryPtr.IsValid() && StoryPtr->IsOrbitDockOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([this]() { return FLinearColor(1.f, 1.f, 1.f, ConsoleFadeAlpha); })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(840.f)[ SAssignNew(OrbitDockBodyBox, SVerticalBox) ],
                    FLinearColor(0.015f, 0.036f, 0.052f, 0.76f), AccentTeal, FMargin(22.f, 14.f), 6.0f, 12.f)
            ]
        ]

        // 5J. RIGHT-DOCKED 35% COMPACT STRIP: NUR-07 Nursery 3D Roll-Call & Sling Weight Ledger (leaves left 65% open to see all 6 children!)
        + SOverlay::Slot()
        .HAlign(HAlign_Right)
        .VAlign(VAlign_Center)
        .Padding(FMargin(0.f, 20.f, 20.f, 20.f))
        [
            SNew(SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
            .Padding(0.f)
            .Visibility_Lambda([this]()
            {
                return (StoryPtr.IsValid() && StoryPtr->IsDeductionOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([this]() { return FLinearColor(1.f, 1.f, 1.f, ConsoleFadeAlpha); })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(460.f)[ SAssignNew(DeductionBodyBox, SVerticalBox) ],
                    FLinearColor(0.015f, 0.032f, 0.044f, 0.80f), AccentAmber, FMargin(16.f, 14.f), 6.0f, 10.f)
            ]
        ]

        // 5K. BOTTOM-DOCKED SEMI-TRANSPARENT: MORSE-270 Walkthrough Fallback (live play uses Pure 3D Direct Brass Lamp!)
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Bottom)
        .Padding(FMargin(24.f, 0.f, 24.f, 28.f))
        [
            SNew(SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
            .Padding(0.f)
            .Visibility_Lambda([this]()
            {
                return (StoryPtr.IsValid() && StoryPtr->IsMorseLampOpen() && StoryPtr->IsWalkthroughActive())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([this]() { return FLinearColor(1.f, 1.f, 1.f, ConsoleFadeAlpha); })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(760.f)[ SAssignNew(MorseLampBodyBox, SVerticalBox) ],
                    FLinearColor(0.016f, 0.036f, 0.048f, 0.76f), AccentAmber, FMargin(24.f, 16.f), 6.0f, 12.f)
            ]
        ]

        // 6. BOTTOM: 3D Prop Inspection Action Bar (pairs with shallow DOF background blur!)
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Bottom)
        .Padding(FMargin(32.f, 0.f, 32.f, 34.f))
        [
            SAssignNew(BottomInspectCardWidget, SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
            .Padding(0.f)
            .Visibility_Lambda([this]()
            {
                return (CharacterPtr.IsValid() && CharacterPtr->IsInspectingProp())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([this]() { return FLinearColor(1.f, 1.f, 1.f, InspectFadeAlpha); })
            [
                WrapGlassPanel(
                    SNew(SBox).MinDesiredWidth(640.f).MaxDesiredWidth(840.f)
                    [
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight()
                        [
                            SNew(STextBlock)
                            .Font(MakeDisplayFont(17))
                            .ColorAndOpacity(AccentAmber)
                            .Text_Lambda([WeakChar = CharacterPtr]()
                            {
                                return WeakChar.IsValid() ? FText::FromString(WeakChar->GetInspectTitle()) : FText::GetEmpty();
                            })
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 0.f))
                        [
                            SNew(STextBlock)
                            .Font_Lambda([WeakChar = CharacterPtr]() { return MakeStaticSubtitleFont(14, WeakChar); })
                            .ColorAndOpacity(TextPrimary)
                            .AutoWrapText(true)
                            .Text_Lambda([WeakChar = CharacterPtr]()
                            {
                                return WeakChar.IsValid() ? FText::FromString(WeakChar->GetInspectReadout()) : FText::GetEmpty();
                            })
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 8.f, 0.f, 0.f))
                        [
                            SNew(SHorizontalBox)
                            .Visibility_Lambda([this]()
                            {
                                return (CharacterPtr.IsValid() && CharacterPtr->IsCopperRubActive())
                                    ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
                            })
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 10.f, 0.f))
                            [
                                SNew(STextBlock).Font(MakeMonoFont(12)).ColorAndOpacity(AccentAmber)
                                .Text_Lambda([this]()
                                {
                                    const float P = CharacterPtr.IsValid() ? CharacterPtr->GetCopperRubProgress() * 100.f : 0.f;
                                    return FText::FromString(ALOC(P >= 99.5f
                                        ? TEXT("✓ 00:17 石墨拓印完成 (100%)")
                                        : FAftertoneLoc::Fmt(TEXT("石墨拓印进度 // %3.0f%%"), P)));
                                })
                            ]
                            + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
                            [
                                SNew(SBox).HeightOverride(10.f)
                                [
                                    SNew(SProgressBar)
                                    .Percent_Lambda([this]() { return CharacterPtr.IsValid() ? CharacterPtr->GetCopperRubProgress() : 0.f; })
                                    .FillColorAndOpacity_Lambda([this, AccentAmber, AccentTeal]()
                                    {
                                        const bool bDone = CharacterPtr.IsValid() && CharacterPtr->GetCopperRubProgress() >= 0.995f;
                                        return FSlateColor(bDone ? AftertoneHudTokens::AccentMint : AccentAmber);
                                    })
                                ]
                            ]
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 9.f, 0.f, 0.f))
                        [
                            SNew(STextBlock)
                            .Font(MakeMonoFont(11))
                            .ColorAndOpacity(AccentTeal)
                            .Text_Lambda([this]()
                            {
                                return CharacterPtr.IsValid() ? FText::FromString(CharacterPtr->GetInspectHintBar()) : FText::GetEmpty();
                            })
                        ]
                    ],
                    PanelBgDeep, AccentAmber, FMargin(24.f, 16.f), 7.5f, 12.f)
            ]
        ]

        // 6B. BOTTOM: v3.1 Analog Orbital FM Radio Tuner Strip (88.0 - 108.0 MHz; elevated cleanly above Slot 7B floating captions!)
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Bottom)
        .Padding(FMargin(28.f, 0.f, 28.f, 178.f))
        [
            SNew(SBox)
            .Visibility_Lambda([this]()
            {
                return (CharacterPtr.IsValid() && CharacterPtr->IsRadioTunerOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(600.f)
                    [
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight()
                        [
                            SNew(SHorizontalBox)
                            + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
                            [
                                SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(AccentAmber)
                                .Text_Lambda([this]()
                                {
                                    const float F = CharacterPtr.IsValid() ? CharacterPtr->GetRadioFreqMHz() : 94.0f;
                                    const int32 S = CharacterPtr.IsValid() ? FMath::RoundToInt(CharacterPtr->GetRadioSignal() * 100.f) : 0;
                                    return FText::FromString(FAftertoneLoc::Fmt(TEXT("老式调频机（东海过境溢波） // %.1f MHz   ｜   信号 %d%%"), F, S));
                                })
                            ]
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                            [
                                SNew(STextBlock).Font(MakeCJKFont(11)).ColorAndOpacity(TextMuted)
                                .Text_Lambda([]() { return FText::FromString(ALOC(TEXT("[A / D 或 滚轮] 精细调频   ｜   [Esc] 关闭"))); })
                            ]
                        ]
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 6.f, 0.f, 6.f))
                        [
                            SNew(SRadioTunerDialWidget).OwnerCharacter(CharacterPtr)
                        ]
                        + SVerticalBox::Slot().AutoHeight()
                        [
                            SNew(STextBlock).Font(MakeCJKFont(13)).AutoWrapText(true)
                            .ColorAndOpacity_Lambda([this, AccentTeal, TextMuted]()
                            {
                                const bool bLock = CharacterPtr.IsValid() && CharacterPtr->GetRadioSignal() >= 0.72f;
                                return FSlateColor(bLock ? AccentTeal : TextMuted);
                            })
                            .Text_Lambda([this]()
                            {
                                return CharacterPtr.IsValid() ? FText::FromString(ALOC(CharacterPtr->GetRadioCaption())) : FText::GetEmpty();
                            })
                        ]
                    ],
                    FLinearColor(0.015f, 0.032f, 0.042f, 0.84f), AccentAmber, FMargin(18.f, 12.f), 6.0f, 10.f)
            ]
        ]

        // 7. BOTTOM: Modal Cinema Subtitles & Dialogue Choice Panel
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Bottom)
        .Padding(FMargin(32.f, 0.f, 32.f, 30.f))
        [
            SNew(SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
            .Padding(0.f)
            .Visibility_Lambda([this]()
            {
                if (DialogueFadeAlpha <= 0.01f) return EVisibility::Collapsed;
                const bool bShow = StoryPtr.IsValid() && StoryPtr->IsBlockingDialogueActive()
                    && !StoryPtr->IsAnyConsoleOpen() && !StoryPtr->IsEndingActive()
                    && (!CharacterPtr.IsValid() || (!CharacterPtr->IsInspectingProp() && !CharacterPtr->IsJournalOpen() && !CharacterPtr->IsSystemOverlayActive()));
                return bShow ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([this]() { return FLinearColor(1.f, 1.f, 1.f, DialogueFadeAlpha); })
            [
                WrapGlassPanel(
                    SNew(SBox).MinDesiredWidth(720.f).MaxDesiredWidth(920.f)
                    [
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight()
                        [
                            SNew(SHorizontalBox)
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                            [
                                SNew(STextBlock)
                                .Font(MakeDisplayFont(16))
                                .ColorAndOpacity(AccentAmber)
                                .Text_Lambda([this]()
                                {
                                    return StoryPtr.IsValid() ? FText::FromString(ALOC(StoryPtr->GetActiveDialogue().Speaker)) : FText::GetEmpty();
                                })
                            ]
                            + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(14.f, 0.f, 0.f, 0.f)).VAlign(VAlign_Center)
                            [
                                SNew(STextBlock)
                                .Font(MakeMonoFont(13))
                                .ColorAndOpacity(AccentTeal)
                                .Text_Lambda([this]()
                                {
                                    return StoryPtr.IsValid() ? FText::FromString(TEXT("· ") + ALOC(StoryPtr->GetActiveDialogue().Title)) : FText::GetEmpty();
                                })
                            ]
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 10.f, 0.f, 0.f))
                        [
                            SNew(STextBlock)
                            .Font_Lambda([this]() { return MakeSubtitleFont(16); })
                            .ColorAndOpacity(TextPrimary)
                            .AutoWrapText(true)
                            .Text_Lambda([this]()
                            {
                                return StoryPtr.IsValid() ? FText::FromString(ALOC(StoryPtr->GetActiveDialogue().Body)) : FText::GetEmpty();
                            })
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 12.f, 0.f, 0.f))
                        [
                            SAssignNew(ChoicesBox, SVerticalBox)
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 8.f, 0.f, 0.f))
                        [
                            SNew(STextBlock)
                            .Visibility_Lambda([this]()
                            {
                                return (StoryPtr.IsValid() && StoryPtr->GetActiveDialogue().Choices.Num() == 0)
                                    ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
                            })
                            .Font(MakeCJKFont(12))
                            .ColorAndOpacity(TextMuted)
                            .Text_Lambda([this]()
                            {
                                const bool bPad = CharacterPtr.IsValid() && CharacterPtr->IsGamepadActive();
                                return FText::FromString(ALOC(bPad
                                    ? TEXT("按 [A / B] 收起字幕")
                                    : TEXT("按 [Space / E / Esc] 收起字幕")));
                            })
                        ]
                    ],
                    PanelBgDeep, AccentAmber, FMargin(26.f, 18.f), 7.5f, 12.f)
            ]
        ]

        // 7B. BOTTOM: Firewatch-Style Non-Blocking Walk-and-Listen Commentary Strip (Zero Movement/Look Lock!)
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Bottom)
        .Padding(FMargin(36.f, 0.f, 36.f, 48.f))
        [
            SNew(SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
            .Padding(0.f)
            .Visibility_Lambda([this]()
            {
                if (DialogueFadeAlpha <= 0.01f) return EVisibility::Collapsed;
                const bool bShow = StoryPtr.IsValid() && StoryPtr->IsNonBlockingDialogueActive()
                    && !StoryPtr->IsAnyConsoleOpen() && !StoryPtr->IsEndingActive()
                    && (!CharacterPtr.IsValid() || (!CharacterPtr->IsInspectingProp() && !CharacterPtr->IsJournalOpen()
                        && !CharacterPtr->IsSystemOverlayActive() && !CharacterPtr->IsPhysicalHoldActive()));
                return bShow ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([this]() { return FLinearColor(1.f, 1.f, 1.f, DialogueFadeAlpha); })
            [
                WrapGlassPanel(
                    SNew(SBox).MinDesiredWidth(580.f).MaxDesiredWidth(840.f)
                    [
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight()
                        [
                            SNew(SHorizontalBox)
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                            [
                                SNew(STextBlock)
                                .Font(MakeCJKFont(13))
                                .ColorAndOpacity(AccentTeal)
                                .Text_Lambda([this]()
                                {
                                    if (!StoryPtr.IsValid()) return FText::GetEmpty();
                                    const auto& D = StoryPtr->GetActiveDialogue();
                                    const FString Sp = ALOC(D.Speaker);
                                    const FString Ti = ALOC(D.Title);
                                    return FText::FromString(ALOC(Ti.IsEmpty() ? Sp : (Sp + TEXT(" · ") + Ti)));
                                })
                            ]
                            + SHorizontalBox::Slot().FillWidth(1.f) [ SNew(SSpacer) ]
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                            [
                                SNew(STextBlock)
                                .Font(MakeCJKFont(11))
                                .ColorAndOpacity(TextMuted)
                                .Text_Lambda([]() { return FText::FromString(ALOC(TEXT("边走边听 · [空格] 提前收起"))); })
                            ]
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 0.f))
                        [
                            SNew(STextBlock)
                            .Font_Lambda([WeakChar = CharacterPtr]() { return MakeStaticSubtitleFont(15, WeakChar); })
                            .ColorAndOpacity(TextPrimary)
                            .AutoWrapText(true)
                            .Text_Lambda([WeakStory = StoryPtr]()
                            {
                                return WeakStory.IsValid() ? FText::FromString(ALOC(WeakStory->GetActiveDialogue().Body)) : FText::GetEmpty();
                            })
                        ]
                    ],
                    FLinearColor(0.015f, 0.032f, 0.044f, 0.72f), AccentTeal, FMargin(20.f, 12.f), 5.5f, 10.f)
            ]
        ]

        // 8. FULL-CENTER: Tab 望潮号调查板 & 随身手记 (3-Section Case Board; leaves Top>=64px clear for compact Toast at 720p!)
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Center)
        .Padding(FMargin(60.f, 64.f, 60.f, 20.f))
        [
            SAssignNew(JournalCardWidget, SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
            .Padding(0.f)
            .Visibility_Lambda([this]()
            {
                return (CharacterPtr.IsValid() && CharacterPtr->IsJournalOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([this]() { return FLinearColor(1.f, 1.f, 1.f, JournalFadeAlpha); })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(860.f).MaxDesiredHeight(592.f)
                    [
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight()
                        [
                            SNew(SHorizontalBox)
                            + SHorizontalBox::Slot().FillWidth(1.f)
                            [
                                SNew(STextBlock)
                                .Font(MakeCJKFont(20))
                                .ColorAndOpacity(AccentTeal)
                                .Text_Lambda([]() { return FText::FromString(ALOC(TEXT("阿澄的调查板 // 望潮号航行核查与声纹档案"))); })
                            ]
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                            [
                                SNew(STextBlock)
                                .Font(MakeCJKFont(12))
                                .ColorAndOpacity(TextMuted)
                                .Text_Lambda([this]()
                                {
                                    if (CharacterPtr.IsValid() && CharacterPtr->IsGamepadActive())
                                    {
                                        return FText::FromString(ALOC(TEXT("[View / B] 关闭   [LB / RB] 切换页签")));
                                    }
                                    const FString JKey = CharacterPtr.IsValid() ? CharacterPtr->GetActionKeyLabel(TEXT("Journal")) : TEXT("Tab");
                                    return FText::FromString(FAftertoneLoc::Fmt(TEXT("[%s / Esc] 关闭   [F5] 保存   [F9] 读取"), *JKey));
                                })
                            ]
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 10.f, 0.f, 10.f))
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(13))
                            .ColorAndOpacity(AccentAmber)
                            .AutoWrapText(true)
                            .Text_Lambda([this]()
                            {
                                if (!StoryPtr.IsValid()) return FText::GetEmpty();
                                const FName R = StoryPtr->GetRoute();
                                const TCHAR* RouteStr = (R == TEXT("medical")) ? TEXT("A 路：低温诊疗室已供电（货运井离线）")
                                    : (R == TEXT("relay")) ? TEXT("B 路：货运升降井已供电（冷眠维持）")
                                    : TEXT("主配电台尚未烧结抉择");
                                const FName Ch = StoryPtr->GetChannel();
                                const TCHAR* ChStr = (Ch == TEXT("official")) ? TEXT("短波：已转接港务台实名撤回")
                                    : (Ch == TEXT("quiet")) ? TEXT("短波：船间私线（两只应急蓝瓶待收货）")
                                    : TEXT("短波：未定");
                                return FText::FromString(FAftertoneLoc::Fmt(TEXT("当前舱室：%s  ｜  %s  ｜  %s"),
                                    *StoryPtr->GetCurrentRoomDisplayName(), *ALOC(RouteStr), *ALOC(ChStr)));
                            })
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 12.f))
                        [
                            SNew(SHorizontalBox)
                            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 5.f, 0.f))
                            [
                                SNew(SButton)
                                .ButtonColorAndOpacity_Lambda([this]()
                                {
                                    return (ActiveJournalTab == 0)
                                        ? FSlateColor(FLinearColor(0.14f, 0.42f, 0.38f, 1.f))
                                        : FSlateColor(FLinearColor(0.07f, 0.12f, 0.15f, 0.95f));
                                })
                                .ContentPadding(FMargin(6.f, 7.f))
                                .OnClicked_Lambda([this]() { ActiveJournalTab = 0; RebuildDynamicSections(); return FReply::Handled(); })
                                [
                                    SNew(STextBlock).Font(MakeCJKFont(12)).Justification(ETextJustify::Center)
                                    .ColorAndOpacity_Lambda([this, TextMuted]() { return FSlateColor(ActiveJournalTab == 0 ? FLinearColor::White : TextMuted); })
                                    .Text_Lambda([]() { return FText::FromString(ALOC(TEXT("核查与物证"))); })
                                ]
                            ]
                            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 5.f, 0.f))
                            [
                                SNew(SButton)
                                .ButtonColorAndOpacity_Lambda([this]()
                                {
                                    return (ActiveJournalTab == 1)
                                        ? FSlateColor(FLinearColor(0.14f, 0.42f, 0.38f, 1.f))
                                        : FSlateColor(FLinearColor(0.07f, 0.12f, 0.15f, 0.95f));
                                })
                                .ContentPadding(FMargin(6.f, 7.f))
                                .OnClicked_Lambda([this]() { ActiveJournalTab = 1; RebuildDynamicSections(); return FReply::Handled(); })
                                [
                                    SNew(STextBlock).Font(MakeCJKFont(12)).Justification(ETextJustify::Center)
                                    .ColorAndOpacity_Lambda([this, TextMuted]() { return FSlateColor(ActiveJournalTab == 1 ? FLinearColor::White : TextMuted); })
                                    .Text_Lambda([this]()
                                    {
                                        const int32 C = StoryPtr.IsValid() ? StoryPtr->GetUnlockedAcoustics().Num() : 0;
                                        return FText::FromString(FAftertoneLoc::Fmt(TEXT("声纹册（%d / 12）"), C));
                                    })
                                ]
                            ]
                            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 5.f, 0.f))
                            [
                                SNew(SButton)
                                .ButtonColorAndOpacity_Lambda([this]()
                                {
                                    return (ActiveJournalTab == 2)
                                        ? FSlateColor(FLinearColor(0.14f, 0.42f, 0.38f, 1.f))
                                        : FSlateColor(FLinearColor(0.07f, 0.12f, 0.15f, 0.95f));
                                })
                                .ContentPadding(FMargin(6.f, 7.f))
                                .OnClicked_Lambda([this]() { ActiveJournalTab = 2; RebuildDynamicSections(); return FReply::Handled(); })
                                [
                                    SNew(STextBlock).Font(MakeCJKFont(12)).Justification(ETextJustify::Center)
                                    .ColorAndOpacity_Lambda([this, TextMuted]() { return FSlateColor(ActiveJournalTab == 2 ? FLinearColor::White : TextMuted); })
                                    .Text_Lambda([this]()
                                    {
                                        const int32 E = StoryPtr.IsValid() ? StoryPtr->GetUnlockedEndings().Num() : 0;
                                        return FText::FromString(FAftertoneLoc::Fmt(TEXT("归港档案（%d / 7）"), E));
                                    })
                                ]
                            ]
                            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 5.f, 0.f))
                            [
                                SNew(SButton)
                                .ButtonColorAndOpacity_Lambda([this]()
                                {
                                    return (ActiveJournalTab == 3)
                                        ? FSlateColor(FLinearColor(0.32f, 0.28f, 0.12f, 1.f))
                                        : FSlateColor(FLinearColor(0.07f, 0.12f, 0.15f, 0.95f));
                                })
                                .ContentPadding(FMargin(6.f, 7.f))
                                .OnClicked_Lambda([this]() { ActiveJournalTab = 3; SelectedDeduceCard = NAME_None; RebuildDynamicSections(); return FReply::Handled(); })
                                [
                                    SNew(STextBlock).Font(MakeCJKFont(12)).Justification(ETextJustify::Center)
                                    .ColorAndOpacity_Lambda([this, AccentAmber, TextMuted]() { return FSlateColor(ActiveJournalTab == 3 ? AccentAmber : TextMuted); })
                                    .Text_Lambda([this]()
                                    {
                                        const int32 D = StoryPtr.IsValid() ? StoryPtr->GetSolvedDeduceCount() : 0;
                                        return FText::FromString(FAftertoneLoc::Fmt(TEXT("矛盾连线（%d / 4）"), D));
                                    })
                                ]
                            ]
                            + SHorizontalBox::Slot().FillWidth(1.32f)
                            [
                                SNew(SButton)
                                .ButtonColorAndOpacity_Lambda([this]()
                                {
                                    return (ActiveJournalTab == 4)
                                        ? FSlateColor(FLinearColor(0.36f, 0.27f, 0.09f, 1.f))
                                        : FSlateColor(FLinearColor(0.07f, 0.12f, 0.15f, 0.95f));
                                })
                                .ContentPadding(FMargin(4.f, 7.f))
                                .OnClicked_Lambda([this]() { ActiveJournalTab = 4; RebuildDynamicSections(); return FReply::Handled(); })
                                [
                                    SNew(STextBlock).Font(MakeCJKFont(11)).Justification(ETextJustify::Center)
                                    .ColorAndOpacity_Lambda([this, AccentAmber, TextMuted]() { return FSlateColor(ActiveJournalTab == 4 ? AccentAmber : TextMuted); })
                                    .Text_Lambda([this]()
                                    {
                                        int32 U = 0;
                                        if (StoryPtr.IsValid())
                                        {
                                            if (UGameInstance* GI = StoryPtr->GetGameInstance())
                                            {
                                                if (UAftertonePlatformSubsystem* Plat = GI->GetSubsystem<UAftertonePlatformSubsystem>())
                                                {
                                                    U = Plat->GetUnlockedAchievementCount();
                                                }
                                            }
                                        }
                                        return FText::FromString(FAftertoneLoc::Fmt(TEXT("成就（%d / 16）"), U));
                                    })
                                ]
                            ]
                        ]
                        + SVerticalBox::Slot().FillHeight(1.f)
                        [
                            SNew(SScrollBox)
                            + SScrollBox::Slot()
                            [
                                SAssignNew(JournalEntriesBox, SVerticalBox)
                            ]
                        ]
                    ],
                    PanelBgDeep, AccentTeal, FMargin(28.f, 22.f), 9.0f, 14.f)
            ]
        ]

        // 8B-BOTTOM. FREE-EXPLORATION SPATIAL ACOUSTIC MEMORY ECHO CAPTION (strictly collapsed whenever any bottom HUD panel is active!)
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Bottom)
        .Padding(FMargin(48.f, 0.f, 48.f, 92.f))
        [
            SAssignNew(BottomEchoCardWidget, SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
            .Padding(0.f)
            .Visibility_Lambda([this]()
            {
                if (!CharacterPtr.IsValid() || !CharacterPtr->HasActiveEchoMemory()) return EVisibility::Collapsed;
                if (CharacterPtr->IsSystemOverlayActive() || IsEchoBannerTopDocked()) return EVisibility::Collapsed;
                if (StoryPtr.IsValid() && StoryPtr->IsEndingActive()) return EVisibility::Collapsed;
                return EVisibility::HitTestInvisible;
            })
            .ColorAndOpacity_Lambda([WeakChar = CharacterPtr]()
            {
                const float A = WeakChar.IsValid() ? WeakChar->GetEchoMemoryAlpha() : 0.f;
                return FLinearColor(1.f, 1.f, 1.f, A);
            })
            [
                WrapGlassPanel(
                    SNew(SBox).MinDesiredWidth(460.f).MaxDesiredWidth(680.f)
                    [
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight()
                        [
                            SNew(STextBlock)
                            .Font(MakeMonoFont(11))
                            .ColorAndOpacity(AccentAmber)
                            .AutoWrapText(true)
                            .WrapTextAt(640.f)
                            .Text_Lambda([WeakChar = CharacterPtr]()
                            {
                                return WeakChar.IsValid()
                                    ? FText::FromString(ALOC(TEXT("◎ 空间声学残响 // ")) + ALOC(WeakChar->GetEchoMemoryTitle()))
                                    : FText::GetEmpty();
                            })
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 0.f))
                        [
                            SNew(STextBlock)
                            .Font_Lambda([WeakChar = CharacterPtr]() { return MakeStaticSubtitleFont(14, WeakChar); })
                            .ColorAndOpacity(TextPrimary)
                            .AutoWrapText(true)
                            .WrapTextAt(640.f)
                            .Text_Lambda([WeakChar = CharacterPtr]()
                            {
                                return WeakChar.IsValid()
                                    ? FText::FromString(FAftertoneLoc::Fmt(TEXT("「%s」"), *ALOC(WeakChar->GetEchoMemoryQuote())))
                                    : FText::GetEmpty();
                            })
                        ]
                    ],
                    FLinearColor(0.018f, 0.040f, 0.050f, 0.84f), AccentAmber, FMargin(18.f, 10.f), 6.0f, 9.f)
            ]
        ]

        // 9. FULLSCREEN: Ending Cinema Player & East China Sea Recovery Port Arrival Report
        + SOverlay::Slot()
        .HAlign(HAlign_Fill)
        .VAlign(VAlign_Fill)
        [
            SNew(SBorder)
            .Visibility_Lambda([this]()
            {
                return (StoryPtr.IsValid() && StoryPtr->IsEndingActive())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .BorderImage(WhiteBrush)
            .BorderBackgroundColor(FLinearColor(0.01f, 0.02f, 0.025f, 0.98f))
            .HAlign(HAlign_Center)
            .VAlign(VAlign_Center)
            .Padding(FMargin(36.f, 24.f))
            [
                SAssignNew(EndingBodyBox, SVerticalBox)
            ]
        ]

        // 10. FULLSCREEN: Opening Prologue Film (Content/Movies/intro.mp4)
        + SOverlay::Slot()
        .HAlign(HAlign_Fill)
        .VAlign(VAlign_Fill)
        [
            SNew(SBorder)
            .Visibility_Lambda([this]()
            {
                return (CharacterPtr.IsValid() && CharacterPtr->IsIntroFilmPlaying())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .BorderImage(WhiteBrush)
            .BorderBackgroundColor(FLinearColor(0.005f, 0.008f, 0.012f, 0.99f))
            .HAlign(HAlign_Center)
            .VAlign(VAlign_Center)
            .Padding(FMargin(36.f, 24.f))
            [
                SAssignNew(IntroBodyBox, SVerticalBox)
            ]
        ]

        // 11. FULLSCREEN: Title Screen (《余响：望潮号 / AFTERTONE: WANGCHAO》) over live lit Orbital Dock
        + SOverlay::Slot()
        .HAlign(HAlign_Fill)
        .VAlign(VAlign_Fill)
        [
            SNew(SBorder)
            .Visibility_Lambda([this]()
            {
                return (CharacterPtr.IsValid() && CharacterPtr->IsTitleScreenActive() && !CharacterPtr->IsSettingsMenuOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .BorderImage(WhiteBrush)
            .BorderBackgroundColor(FLinearColor(0.012f, 0.028f, 0.036f, 0.84f))
            .HAlign(HAlign_Center)
            .VAlign(VAlign_Center)
            .Padding(FMargin(48.f, 36.f))
            [
                SAssignNew(TitleBodyBox, SVerticalBox)
            ]
        ]

        // 12. FULLSCREEN DIM + CENTER CARD: Pause / System Menu ([Esc])
        + SOverlay::Slot()
        .HAlign(HAlign_Fill)
        .VAlign(VAlign_Fill)
        [
            SNew(SBorder)
            .Visibility_Lambda([this]()
            {
                return (CharacterPtr.IsValid() && CharacterPtr->IsPauseMenuOpen() && !CharacterPtr->IsSettingsMenuOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .BorderImage(WhiteBrush)
            .BorderBackgroundColor(FLinearColor(0.01f, 0.02f, 0.025f, 0.76f))
            .HAlign(HAlign_Center)
            .VAlign(VAlign_Center)
            [
                SAssignNew(PauseBodyBox, SVerticalBox)
            ]
        ]

        // 12B. FULLSCREEN DIM + CENTER CONSOLE: v3.2 Commercial Settings Menu (accessible from BOTH Title Screen & Pause Menu!)
        + SOverlay::Slot()
        .HAlign(HAlign_Fill)
        .VAlign(VAlign_Fill)
        [
            SNew(SBorder)
            .Visibility_Lambda([this]()
            {
                return (CharacterPtr.IsValid() && CharacterPtr->IsSettingsMenuOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .BorderImage(WhiteBrush)
            .BorderBackgroundColor(FLinearColor(0.008f, 0.016f, 0.022f, 0.84f))
            .HAlign(HAlign_Center)
            .VAlign(VAlign_Center)
            .Padding(FMargin(24.f, 20.f))
            [
                SAssignNew(SettingsBodyBox, SVerticalBox)
            ]
        ]

        // 13. TOPMOST CURTAIN: Physical Airlock Cross-Level Transition Fade & Telemetry
        + SOverlay::Slot()
        .HAlign(HAlign_Fill)
        .VAlign(VAlign_Fill)
        [
            SNew(SBorder)
            .Visibility_Lambda([this]()
            {
                return (CharacterPtr.IsValid() && CharacterPtr->GetAirlockFadeAlpha() > 0.01f)
                    ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
            })
            .BorderImage(WhiteBrush)
            .BorderBackgroundColor_Lambda([this]()
            {
                const float A = CharacterPtr.IsValid() ? FMath::Clamp(CharacterPtr->GetAirlockFadeAlpha(), 0.f, 1.f) : 0.f;
                return FSlateColor(FLinearColor(0.008f, 0.015f, 0.020f, A));
            })
            .HAlign(HAlign_Center)
            .VAlign(VAlign_Center)
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
                [
                    SNew(STextBlock)
                    .Font(MakeCJKFont(13))
                    .ColorAndOpacity_Lambda([this, AccentTeal]()
                    {
                        const float A = CharacterPtr.IsValid() ? FMath::Clamp((CharacterPtr->GetAirlockFadeAlpha() - 0.25f) * 1.4f, 0.f, 1.f) : 0.f;
                        return FSlateColor(FLinearColor(AccentTeal.R, AccentTeal.G, AccentTeal.B, A));
                    })
                    .Text_Lambda([]() { return FText::FromString(ALOC(TEXT("AIRLOCK PRESSURE EQUALIZATION // 望潮号气闸舱转运"))); })
                ]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 10.f, 0.f, 0.f))
                [
                    SNew(STextBlock)
                    .Font(MakeCJKFont(20))
                    .ColorAndOpacity_Lambda([this, AccentAmber]()
                    {
                        const float A = CharacterPtr.IsValid() ? FMath::Clamp((CharacterPtr->GetAirlockFadeAlpha() - 0.25f) * 1.4f, 0.f, 1.f) : 0.f;
                        return FSlateColor(FLinearColor(AccentAmber.R, AccentAmber.G, AccentAmber.B, A));
                    })
                    .Text_Lambda([this]()
                    {
                        return CharacterPtr.IsValid() ? FText::FromString(ALOC(CharacterPtr->GetAirlockStatusText())) : FText::GetEmpty();
                    })
                ]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 8.f, 0.f, 0.f))
                [
                    SNew(STextBlock)
                    .Font(MakeMonoFont(12))
                    .Visibility_Lambda([this]()
                    {
                        return (CharacterPtr.IsValid() && !CharacterPtr->GetPsoWarmupHintText().IsEmpty())
                            ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
                    })
                    .ColorAndOpacity_Lambda([this, AccentTeal]()
                    {
                        const float A = CharacterPtr.IsValid() ? FMath::Clamp((CharacterPtr->GetAirlockFadeAlpha() - 0.25f) * 1.4f, 0.f, 1.f) : 0.f;
                        return FSlateColor(FLinearColor(AccentTeal.R, AccentTeal.G, AccentTeal.B, A * 0.90f));
                    })
                    .Text_Lambda([this]()
                    {
                        return CharacterPtr.IsValid() ? FText::FromString(ALOC(CharacterPtr->GetPsoWarmupHintText())) : FText::GetEmpty();
                    })
                ]
            ]
        ]
        // 13. TOPMOST: Gamepad / Steam Deck Virtual Cursor Reticle (strictly HitTestInvisible, visible only during Gamepad pointer mode!)
        + SOverlay::Slot()
        [
            SNew(AftertoneHudTokens::SGamepadVirtualCursorWidget).OwnerCharacter(CharacterPtr)
        ]
    ];

    RebuildDynamicSections();
}

void SAftertoneHUD::RebuildDynamicSections()
{
    if (!StoryPtr.IsValid()) return;

    RebuildDuplexPanel();
    RebuildVoiceprintPanel();
    RebuildPressurePanel();
    RebuildResonancePanel();
    RebuildLampPanel();
    RebuildCircuitPanel();
    RebuildSignalPanel();
    RebuildPipePanel();
    RebuildTapeEditPanel();
    RebuildOrbitDockPanel();
    RebuildDeductionPanel();
    RebuildMorseLampPanel();
    RebuildEndingOverlay();
    RebuildIntroFilmOverlay();
    RebuildTitleScreenOverlay();
    RebuildPauseMenuOverlay();
    RebuildSettingsOverlay();

    // Rebuild dialogue choices
    if (ChoicesBox.IsValid())
    {
        ChoicesBox->ClearChildren();
        const FAftertoneDialogueCard& Card = StoryPtr->GetActiveDialogue();
        const bool bPad = CharacterPtr.IsValid() && CharacterPtr->IsGamepadActive();
        const int32 SelIdx = CharacterPtr.IsValid() ? FMath::Clamp(CharacterPtr->GetSelectedDialogueChoiceIdx(), 0, FMath::Max(0, Card.Choices.Num() - 1)) : 0;
        for (int32 i = 0; i < Card.Choices.Num(); ++i)
        {
            const FAftertoneDialogueChoice Opt = Card.Choices[i];
            const bool bSelected = bPad && (i == SelIdx);
            const FString BadgeText = bPad
                ? (bSelected ? TEXT("A") : TEXT("·"))
                : Opt.HotkeyHint;
            ChoicesBox->AddSlot()
            .AutoHeight()
            .Padding(FMargin(0.f, 4.f))
            [
                SNew(SButton)
                .ButtonColorAndOpacity(bSelected
                    ? FLinearColor(0.24f, 0.34f, 0.18f, 0.98f)
                    : FLinearColor(0.10f, 0.22f, 0.24f, 0.95f))
                .OnClicked_Lambda([this, ChoiceId = Opt.Id]()
                {
                    if (CharacterPtr.IsValid())
                    {
                        CharacterPtr->SubmitChoiceFromUI(ChoiceId);
                    }
                    else if (StoryPtr.IsValid())
                    {
                        StoryPtr->SelectChoice(ChoiceId);
                    }
                    return FReply::Handled();
                })
                [
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight().Padding(FMargin(10.f, 6.f, 10.f, 2.f))
                    [
                        SNew(STextBlock)
                        .Font(MakeCJKFont(15))
                        .ColorAndOpacity(bSelected ? FLinearColor(1.0f, 0.92f, 0.56f, 1.f) : FLinearColor(0.95f, 0.85f, 0.50f, 1.f))
                        .AutoWrapText(true)
                        .Text(FText::FromString(FString::Printf(TEXT("[%s] %s"), *BadgeText, *ALOC(Opt.Label))))
                    ]
                    + SVerticalBox::Slot().AutoHeight().Padding(FMargin(10.f, 0.f, 10.f, 6.f))
                    [
                        SNew(STextBlock)
                        .Font(MakeCJKFont(12))
                        .ColorAndOpacity(FLinearColor(0.76f, 0.84f, 0.84f, 1.f))
                        .AutoWrapText(true)
                        .Text(FText::FromString(ALOC(Opt.Detail)))
                    ]
                ]
            ];
        }
        if (bPad && Card.Choices.Num() > 0)
        {
            ChoicesBox->AddSlot().AutoHeight().Padding(FMargin(2.f, 4.f, 2.f, 0.f))
            [
                SNew(STextBlock)
                .Font(MakeMonoFont(11))
                .ColorAndOpacity(FLinearColor(0.68f, 0.86f, 0.84f, 0.92f))
                .Text(FText::FromString(ALOC(TEXT("[D-Pad ↑↓] 切换选项  ·  [A] 确认选择"))))
            ];
        }
    }

    // Lazy-build 3-Section Investigation Case Board only while Journal [Tab] is open
    if (JournalEntriesBox.IsValid())
    {
        const bool bJournalOpen = CharacterPtr.IsValid() && CharacterPtr->IsJournalOpen();
        if (!bJournalOpen)
        {
            if (JournalEntriesBox->GetChildren()->Num() > 0)
            {
                JournalEntriesBox->ClearChildren();
            }
        }
        else
        {
            const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush("WhiteBrush");
            JournalEntriesBox->ClearChildren();

            if (ActiveJournalTab == 0)
            {
                // Compact Key Evidence Status Strip
                struct FEvItem { const TCHAR* Flag; const TCHAR* Label; };
                static const FEvItem EvidenceItems[6] = {
                    { TEXT("correctionCopy"), TEXT("00:17 蓝纸底联") },
                    { TEXT("seal"),           TEXT("00:17 铜盘签章") },
                    { TEXT("slingBag"),       TEXT("折叠气囊") },
                    { TEXT("line"),           TEXT("双锁牵引绳") },
                    { TEXT("roster"),         TEXT("六人身高册") },
                    { TEXT("tape"),           TEXT("演习原带") }
                };
                TSharedRef<SHorizontalBox> EvRow = SNew(SHorizontalBox);
                for (int32 k = 0; k < 6; ++k)
                {
                    const bool bGot = StoryPtr->HasFlag(FName(EvidenceItems[k].Flag));
                    EvRow->AddSlot().FillWidth(1.f).Padding(FMargin(k == 0 ? 0.f : 6.f, 0.f, 0.f, 0.f))
                    [
                        SNew(SBorder).BorderImage(WhiteBrush)
                        .BorderBackgroundColor(bGot ? FLinearColor(0.10f, 0.28f, 0.24f, 0.95f) : FLinearColor(0.05f, 0.08f, 0.09f, 0.85f))
                        .Padding(FMargin(6.f, 5.f))
                        [
                            SNew(STextBlock).Font(MakeCJKFont(11)).Justification(ETextJustify::Center).AutoWrapText(true)
                            .ColorAndOpacity(bGot ? FLinearColor(0.32f, 0.98f, 0.70f, 1.f) : FLinearColor(0.42f, 0.50f, 0.52f, 1.f))
                            .Text(FText::FromString(FString::Printf(TEXT("%s %s"), bGot ? TEXT("✓") : TEXT("○"), *ALOC(EvidenceItems[k].Label))))
                        ]
                    ];
                }
                JournalEntriesBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 12.f)) [ EvRow ];

                const TArray<FAftertoneJournalEntry>& Entries = StoryPtr->GetJournal();
                for (int32 i = Entries.Num() - 1; i >= 0; --i)
                {
                    const FAftertoneJournalEntry& E = Entries[i];
                    JournalEntriesBox->AddSlot()
                    .AutoHeight()
                    .Padding(FMargin(0.f, 0.f, 0.f, 10.f))
                    [
                        SNew(SBorder)
                        .BorderImage(WhiteBrush)
                        .BorderBackgroundColor(FLinearColor(0.06f, 0.11f, 0.12f, 0.90f))
                        .Padding(FMargin(14.f, 10.f))
                        [
                            SNew(SVerticalBox)
                            + SVerticalBox::Slot().AutoHeight()
                            [
                                SNew(STextBlock)
                                .Font(MakeCJKFont(15))
                                .ColorAndOpacity(FLinearColor(0.92f, 0.72f, 0.30f, 1.f))
                                .AutoWrapText(true)
                                .WrapTextAt(790.f)
                                .Text(FText::FromString(ALOC_COMP(E.Title)))
                            ]
                            + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 0.f))
                            [
                                SNew(STextBlock)
                                .Font(MakeCJKFont(13))
                                .ColorAndOpacity(FLinearColor(0.86f, 0.90f, 0.89f, 1.f))
                                .AutoWrapText(true)
                                .WrapTextAt(790.f)
                                .Text(FText::FromString(ALOC_COMP(E.Text)))
                            ]
                        ]
                    ];
                }
            }
            else if (ActiveJournalTab == 1)
            {
                // Tab 1: 12 Key Station Acoustic Spatial Memories & Echo Replay Archive
                const auto& Catalog = UAftertoneStorySubsystem::GetAcousticArchiveCatalog();
                const int32 ArchiveCount = StoryPtr->GetUnlockedAcoustics().Num();
                const int32 VoyageCount = StoryPtr->GetVoyageAcousticCount();
                JournalEntriesBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 12.f))
                [
                    SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.05f, 0.10f, 0.12f, 0.95f)).Padding(FMargin(14.f, 10.f))
                    [
                        SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor(0.36f, 0.88f, 0.80f, 1.f)).AutoWrapText(true)
                        .Text(FText::FromString(FAftertoneLoc::Fmt(TEXT("望潮号声纹残响档案库：跨周目累计收录 %d / 12（本航次收录 %d 处）。切至 [%s / 右键] 舱壁接触拾音，左键可敲击舱壁探测回声，靠近微震源并对准极坐标中心保持 1.3 秒即可触发空间残响并归档。"),
                            ArchiveCount, VoyageCount, CharacterPtr.IsValid() ? *CharacterPtr->GetActionKeyLabel(TEXT("Earpiece")) : TEXT("Q"))))
                    ]
                ];

                for (const FAftertoneAcousticSignatureDef& Def : Catalog)
                {
                    const bool bArchived = StoryPtr->HasAcousticInArchive(Def.Id);
                    const bool bThisRun = StoryPtr->HasAcousticInCurrentVoyage(Def.Id);
                    const FName SigId = Def.Id;
                    JournalEntriesBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 9.f))
                    [
                        SNew(SBorder).BorderImage(WhiteBrush)
                        .BorderBackgroundColor(bArchived ? FLinearColor(0.06f, 0.16f, 0.15f, 0.92f) : FLinearColor(0.045f, 0.075f, 0.088f, 0.88f))
                        .Padding(FMargin(14.f, 10.f))
                        [
                            SNew(SVerticalBox)
                            + SVerticalBox::Slot().AutoHeight()
                            [
                                SNew(SHorizontalBox)
                                + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
                                [
                                    SNew(STextBlock).Font(MakeCJKFont(15))
                                    .ColorAndOpacity(bArchived ? FLinearColor(0.30f, 0.98f, 0.68f, 1.f) : FLinearColor(0.55f, 0.64f, 0.66f, 1.f))
                                    .Text(FText::FromString(bArchived ? (TEXT("● ") + ALOC(Def.Title)) : ALOC(TEXT("○ 未收录声纹信号"))))
                                ]
                                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(8.f, 0.f))
                                [
                                    SNew(STextBlock).Font(MakeCJKFont(11))
                                    .ColorAndOpacity(bThisRun ? FLinearColor(0.96f, 0.78f, 0.34f, 1.f) : FLinearColor(0.58f, 0.68f, 0.70f, 1.f))
                                    .Text(FText::FromString(bThisRun ? (ALOC(TEXT("[本航次已录] ")) + ALOC(Def.SectorHint)) : ALOC(Def.SectorHint)))
                                ]
                                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                                [
                                    SNew(SBox)
                                    .Visibility(bArchived ? EVisibility::Visible : EVisibility::Collapsed)
                                    [
                                        SNew(SButton)
                                        .ButtonColorAndOpacity(FLinearColor(0.14f, 0.34f, 0.32f, 1.f))
                                        .ContentPadding(FMargin(10.f, 4.f))
                                        .OnClicked_Lambda([this, SigId]()
                                        {
                                            if (StoryPtr.IsValid()) StoryPtr->ReplayAcousticEcho(SigId);
                                            return FReply::Handled();
                                        })
                                        [
                                            SNew(STextBlock).Font(MakeCJKFont(11)).ColorAndOpacity(FLinearColor(0.98f, 0.84f, 0.42f, 1.f))
                                            .Text(FText::FromString(ALOC(TEXT("▶ 重听残响"))))
                                        ]
                                    ]
                                ]
                            ]
                            + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 0.f))
                            [
                                SNew(STextBlock).Font(MakeCJKFont(13)).AutoWrapText(true)
                                .ColorAndOpacity(bArchived ? FLinearColor(0.86f, 0.92f, 0.90f, 1.f) : FLinearColor(0.56f, 0.64f, 0.66f, 1.f))
                                .Text(FText::FromString(ALOC(bArchived
                                    ? Def.Description
                                    : TEXT("尚未在接触拾音模式锁定该扇区的核心结构微震，建议靠近扇区关键舱壁或管线仔细监听。"))))
                            ]
                            + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 5.f, 0.f, 0.f))
                            [
                                SNew(STextBlock).Font(MakeCJKFont(12)).AutoWrapText(true)
                                .Visibility((bArchived && !Def.EchoQuote.IsEmpty()) ? EVisibility::Visible : EVisibility::Collapsed)
                                .ColorAndOpacity(FLinearColor(0.96f, 0.82f, 0.46f, 0.95f))
                                .Text(FText::FromString(FAftertoneLoc::Fmt(TEXT("空间残响：「%s」"), *ALOC(Def.EchoQuote))))
                            ]
                        ]
                    ];
                }
            }
            else if (ActiveJournalTab == 2)
            {
                // Tab 2: 7-Ending Gallery with Post-First-Clear Non-Spoiler Directional Route Hints
                struct FEndHintDef { const TCHAR* Id; const TCHAR* Title; const TCHAR* RouteTag; const TCHAR* Hint; };
                static const FEndHintDef All7[7] = {
                    { TEXT("allhands"),     TEXT("八个签名"),           TEXT("A1 线 · 全员生还"), TEXT("分支指引：A 路唤醒岑遥并设法取得轮班宿舍折叠气囊，在泵房保住检修井、接出梁秋后再带走苗圃全部六个孩子。") },
                    { TEXT("lifeline"),     TEXT("手掌的温度"),         TEXT("A1 线 · 抉择"),     TEXT("分支指引：A 路在泵房优先保住检修井并拉起梁秋，未携带折叠气囊时在第七苗圃完成撤离编组。") },
                    { TEXT("nursery"),      TEXT("六把小椅子"),         TEXT("A2 线 · 紧急绕行"), TEXT("分支指引：A 路在泵房分流阀优先保住第七苗圃，钻入上层维修通风管突破失压封锁并在 ECLSS-07 救出全部六个孩子。") },
                    { TEXT("public"),       TEXT("一段不可撤回的录音"), TEXT("B1 线 · 公开原档"), TEXT("分支指引：B 路修复货运升降井并在档案库选择事故取证，备齐 00:17 铜盘签章后在外环发报完整原始母盘。") },
                    { TEXT("redacted"),     TEXT("不公开的姓名"),       TEXT("B1 线 · 护童脱敏"), TEXT("分支指引：B 路选择事故取证后，借助宿舍旧物或在 MAG/09 实时 1 kHz 偏磁抹音覆录保护儿童姓名，再发出验签广播。") },
                    { TEXT("ferrynursery"), TEXT("坐标里的春天"),       TEXT("B2 线 · 引航苗圃"), TEXT("分支指引：B 路将载波交给潮汛号完成轨道交会与灯号握手，最终将潮汛号引航贴靠左舷第七苗圃外轴气闸。") },
                    { TEXT("ferrywell"),    TEXT("黑水上方的灯"),       TEXT("B2 线 · 引航检修井"), TEXT("分支指引：B 路将载波交给潮汛号完成轨道交会与灯号握手，最终将潮汛号引航贴靠右舷检修井外舷接应梁秋与老严。") }
                };
                const TSet<FName>& Unlocked = StoryPtr->GetUnlockedEndings();
                const bool bShowHints = Unlocked.Num() >= 1;

                JournalEntriesBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 12.f))
                [
                    SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.05f, 0.10f, 0.12f, 0.95f)).Padding(FMargin(14.f, 10.f))
                    [
                        SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor(0.36f, 0.88f, 0.80f, 1.f)).AutoWrapText(true)
                        .Text(FText::FromString(ALOC(bShowHints
                            ? FAftertoneLoc::Fmt(TEXT("七重归港结局档案：已达成 %d / 7。已为你解锁其余未达成结局的方向性分支指引（不含结局剧透）。"), Unlocked.Num())
                            : TEXT("七重归港结局档案：已达成 0 / 7。为保护首周目沉浸体验，完成首次航次归港后将自动显示其余分支的方向性探索指引。"))))
                    ]
                ];

                for (int32 i = 0; i < 7; ++i)
                {
                    const bool bGot = Unlocked.Contains(FName(All7[i].Id));
                    JournalEntriesBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 9.f))
                    [
                        SNew(SBorder).BorderImage(WhiteBrush)
                        .BorderBackgroundColor(bGot ? FLinearColor(0.08f, 0.22f, 0.20f, 0.94f) : FLinearColor(0.045f, 0.075f, 0.088f, 0.88f))
                        .Padding(FMargin(14.f, 10.f))
                        [
                            SNew(SVerticalBox)
                            + SVerticalBox::Slot().AutoHeight()
                            [
                                SNew(SHorizontalBox)
                                + SHorizontalBox::Slot().FillWidth(1.f)
                                [
                                    SNew(STextBlock).Font(MakeCJKFont(15))
                                    .ColorAndOpacity(bGot ? FLinearColor(0.96f, 0.84f, 0.44f, 1.f) : FLinearColor(0.55f, 0.64f, 0.66f, 1.f))
                                    .Text(FText::FromString(bGot
                                        ? FAftertoneLoc::Fmt(TEXT("★ 归港档案 %02d // 《%s》"), i + 1, *ALOC(All7[i].Title))
                                        : FAftertoneLoc::Fmt(TEXT("○ 未解锁归港档案（%02d）"), i + 1)))
                                ]
                                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                                [
                                    SNew(STextBlock).Font(MakeCJKFont(11))
                                    .ColorAndOpacity(bGot ? FLinearColor(0.32f, 0.98f, 0.70f, 1.f) : FLinearColor(0.52f, 0.62f, 0.64f, 1.f))
                                    .Text(FText::FromString(ALOC((bGot || bShowHints) ? All7[i].RouteTag : TEXT("待探索"))))
                                ]
                            ]
                            + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 0.f))
                            [
                                SNew(STextBlock).Font(MakeCJKFont(13)).AutoWrapText(true)
                                .ColorAndOpacity(bGot ? FLinearColor(0.86f, 0.92f, 0.90f, 1.f) : FLinearColor(0.62f, 0.70f, 0.72f, 1.f))
                                .Text(FText::FromString(ALOC(bGot
                                    ? TEXT("该航次结局已永久记入东海回收港归港档案。")
                                    : (bShowHints ? All7[i].Hint : TEXT("顺着你在望潮号听见的回声与直觉做决定吧。")))))
                            ]
                        ]
                    ];
                }
            }
            else if (ActiveJournalTab == 3)
            {
                // Tab 3: v3.1 00:17 Contradiction Deduction Link Board (click two cards -> glowing MakeLines connection!)
                JournalEntriesBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 10.f))
                [
                    SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.05f, 0.10f, 0.12f, 0.95f)).Padding(FMargin(12.f, 8.f))
                    [
                        SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(FLinearColor(0.36f, 0.88f, 0.80f, 1.f)).AutoWrapText(true).WrapTextAt(790.f)
                        .Text(FText::FromString(FAftertoneLoc::Fmt(TEXT("00:17 矛盾推演连线（已破解 %d / 4）：依次点击左右两列中相互矛盾的物证卡即可连线推理，成立后会在与陆禾、岑遥、梁秋的对话中开放对应质询台词。"),
                            StoryPtr->GetSolvedDeduceCount())))
                    ]
                ];

                struct FCardDef { const TCHAR* Id; const TCHAR* Title; const TCHAR* Sub; const TCHAR* SolvedFlag; };
                static const FCardDef LeftCards[4] = {
                    { TEXT("c_duplex"),    TEXT("COM/02 活人回线"),      TEXT("回线确认舱内有活人即时应答"),    TEXT("deduce_1") },
                    { TEXT("c_board"),     TEXT("公告板空钉孔 / UV 戳记"), TEXT("货运组转乘单 +6 / 00:17"),       TEXT("deduce_2") },
                    { TEXT("c_nightlamp"), TEXT("病历夹 / 货单 · 温控六箱"),  TEXT("“温控货六箱”+ 夜灯 / 档案注记"),  TEXT("deduce_3") },
                    { TEXT("c_whale"),     TEXT("白鲸壁画 / 00:17 原盘印记"), TEXT("苗圃白鲸壁画或原盘护童印记"),      TEXT("deduce_4") },
                };
                static const FCardDef RightCards[4] = {
                    { TEXT("c_0017"),      TEXT("00:17 蓝纸底联 / 铜盘"),  TEXT("报零后第 17 分钟仍签收面罩"),    TEXT("deduce_2") },
                    { TEXT("c_tape"),      TEXT("宿舍演习原带 · 重复换气"), TEXT("“全员撤离”与三年前演习同音"),    TEXT("deduce_1") },
                    { TEXT("c_uvwhale"),   TEXT("UV 荧光线索 · 鲸肚子下"), TEXT("工具柜底荧光白鲸 / 左手印"),     TEXT("deduce_4") },
                    { TEXT("c_roster"),    TEXT("宿舍 · 六人身高声纹册"),  TEXT("三年间门框上逐年长高的六道线"),  TEXT("deduce_3") },
                };

                auto MakeCardBtn = [&](const FCardDef& Def) -> TSharedRef<SWidget>
                {
                    const FName CId(Def.Id);
                    const bool bAvail = StoryPtr->IsDeduceCardAvailable(CId);
                    const bool bSolved = StoryPtr->HasFlag(FName(Def.SolvedFlag));
                    const bool bSel = (SelectedDeduceCard == CId);
                    const FLinearColor Bg = bSel
                        ? FLinearColor(0.36f, 0.28f, 0.10f, 1.f)
                        : (bSolved ? FLinearColor(0.09f, 0.28f, 0.24f, 0.96f)
                            : (bAvail ? FLinearColor(0.08f, 0.15f, 0.18f, 0.95f) : FLinearColor(0.04f, 0.06f, 0.07f, 0.78f)));
                    return SNew(SBox).HeightOverride(74.f)
                    [
                        SNew(SButton)
                        .IsEnabled(bAvail)
                        .ButtonColorAndOpacity(Bg)
                        .ContentPadding(FMargin(10.f, 5.f))
                        .OnClicked_Lambda([this, CId]()
                        {
                            ClickDeduceCardFromQA(CId);
                            return FReply::Handled();
                        })
                        [
                            SNew(SVerticalBox)
                            + SVerticalBox::Slot().AutoHeight()
                            [
                                SNew(STextBlock).Font(MakeCJKFont(12)).AutoWrapText(true)
                                .ColorAndOpacity(bSel ? FLinearColor(1.0f, 0.86f, 0.34f, 1.f)
                                    : (bSolved ? FLinearColor(0.30f, 0.98f, 0.68f, 1.f)
                                    : (bAvail ? FLinearColor(0.92f, 0.95f, 0.94f, 1.f) : FLinearColor(0.45f, 0.52f, 0.54f, 1.f))))
                                .Text(FText::FromString(ALOC(bAvail
                                    ? FString::Printf(TEXT("%s %s"), bSolved ? TEXT("✓") : (bSel ? TEXT("▶") : TEXT("●")), *ALOC(Def.Title))
                                    : ALOC(TEXT("○ 未发现物证线索")))))
                            ]
                            + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 2.f, 0.f, 0.f))
                            [
                                SNew(STextBlock).Font(MakeCJKFont(11)).AutoWrapText(true)
                                .ColorAndOpacity(bAvail ? FLinearColor(0.72f, 0.82f, 0.82f, 1.f) : FLinearColor(0.40f, 0.46f, 0.48f, 1.f))
                                .Text(FText::FromString(ALOC(bAvail ? ALOC(Def.Sub) : ALOC(TEXT("在站内探索物证或使用 [V] UV 灯扫描后解锁")))))
                            ]
                        ]
                    ];
                };

                TSharedRef<SVerticalBox> LeftCol = SNew(SVerticalBox);
                TSharedRef<SVerticalBox> RightCol = SNew(SVerticalBox);
                for (int32 r = 0; r < 4; ++r)
                {
                    LeftCol->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f)) [ MakeCardBtn(LeftCards[r]) ];
                    RightCol->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f)) [ MakeCardBtn(RightCards[r]) ];
                }

                JournalEntriesBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 2.f, 0.f, 10.f))
                [
                    SNew(SBox).HeightOverride(332.f)
                    [
                        SNew(SOverlay)
                        + SOverlay::Slot()
                        [
                            SNew(SHorizontalBox)
                            + SHorizontalBox::Slot().FillWidth(0.41f) [ LeftCol ]
                            + SHorizontalBox::Slot().FillWidth(0.18f) [ SNew(SSpacer) ]
                            + SHorizontalBox::Slot().FillWidth(0.41f) [ RightCol ]
                        ]
                        + SOverlay::Slot()
                        [
                            SNew(SDeduceLinkCanvas).StorySubsystem(StoryPtr)
                        ]
                    ]
                ];

                struct FSolvedLine { const TCHAR* Flag; const TCHAR* Summary; };
                static const FSolvedLine Summaries[4] = {
                    { TEXT("deduce_1"), TEXT("✓ 矛盾一：COM/02 活人回线 × 演习原带重复换气 → 戳穿陆禾重播旧带（短波可质询）") },
                    { TEXT("deduce_2"), TEXT("✓ 矛盾二：公告板 +6 转乘单 × 00:17 蓝纸/铜盘 → 戳穿 17 分钟官方空白（短波可质询）") },
                    { TEXT("deduce_3"), TEXT("✓ 矛盾三：夜灯温控单 × 六人身高册 → 发现岑遥瞒天续氧三年（诊疗室可质询）") },
                    { TEXT("deduce_4"), TEXT("✓ 矛盾四：白鲸壁画 × 荧光线索 → 锁定折叠气囊在鲸肚子下面（泵房可质询梁秋）") },
                };
                for (int32 s = 0; s < 4; ++s)
                {
                    if (!StoryPtr->HasFlag(FName(Summaries[s].Flag))) continue;
                    JournalEntriesBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 2.f))
                    [
                        SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.06f, 0.16f, 0.14f, 0.90f)).Padding(FMargin(10.f, 5.f))
                        [
                            SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(FLinearColor(0.96f, 0.84f, 0.44f, 1.f)).AutoWrapText(true).WrapTextAt(790.f)
                            .Text(FText::FromString(ALOC(Summaries[s].Summary)))
                        ]
                    ];
                }
            }
            else if (ActiveJournalTab == 4)
            {
                // Tab 4: 16 Bilingual Achievements & Steamworks / Auto-Cloud Status Overview
                UAftertonePlatformSubsystem* Plat = StoryPtr->GetGameInstance()
                    ? StoryPtr->GetGameInstance()->GetSubsystem<UAftertonePlatformSubsystem>() : nullptr;
                const TArray<FAftertoneAchievementDef>& Catalog = UAftertonePlatformSubsystem::GetAchievementCatalog();
                const int32 UnlockedCount = Plat ? Plat->GetUnlockedAchievementCount() : 0;
                const FString StorageLabel = Plat ? Plat->GetPlayerFacingStorageLabel() : ALOC(TEXT("本地成就档案"));
                const int32 CloudFileCount = UAftertonePlatformSubsystem::GetCloudSaveFiles().Num();

                JournalEntriesBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 8.f))
                [
                    SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.07f, 0.12f, 0.15f, 0.92f)).Padding(FMargin(12.f, 7.f))
                    [
                        SNew(STextBlock).Font(MakeMonoFont(11)).ColorAndOpacity(FLinearColor(0.54f, 0.90f, 0.86f, 1.f))
                        .Text(FText::FromString(FAftertoneLoc::Fmt(TEXT("航程成就进度：%d / %d  ｜  存储模式：%s  ｜  云存档文件：%d 份"),
                            UnlockedCount, Catalog.Num(), *StorageLabel, CloudFileCount)))
                    ]
                ];

                for (int32 i = 0; i < Catalog.Num(); i += 2)
                {
                    TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
                    for (int32 c = 0; c < 2; ++c)
                    {
                        const int32 Idx = i + c;
                        if (!Catalog.IsValidIndex(Idx))
                        {
                            Row->AddSlot().FillWidth(1.f) [ SNew(SSpacer) ];
                            continue;
                        }
                        const FAftertoneAchievementDef& Def = Catalog[Idx];
                        const bool bUnlocked = Plat && Plat->IsAchievementUnlocked(Def.Id);
                        const bool bMaskSpoiler = (!bUnlocked && Def.bHidden);
                        const FString DisplayTitle = bMaskSpoiler
                            ? ALOC(TEXT("隐藏剧情成就"))
                            : ALOC(Def.CanonicalTitle);
                        const FString DisplayDesc = bMaskSpoiler
                            ? ALOC(TEXT("达成特定剧情分支条件后自动解锁并显示完整记录。"))
                            : ALOC(Def.CanonicalDescription);
                        const FString StatusBadge = bUnlocked
                            ? FString::Printf(TEXT("★ %s"), *Plat->GetUnlockedTimestampUtc(Def.Id).Left(10))
                            : ALOC(TEXT("未解锁"));

                        Row->AddSlot().FillWidth(1.f).Padding(FMargin(c == 0 ? 0.f : 6.f, 0.f, 0.f, 0.f))
                        [
                            SNew(SBorder).BorderImage(WhiteBrush)
                            .BorderBackgroundColor(bUnlocked
                                ? FLinearColor(0.11f, 0.10f, 0.04f, 0.95f)
                                : FLinearColor(0.05f, 0.08f, 0.10f, 0.88f))
                            .Padding(FMargin(11.f, 7.f))
                            [
                                SNew(SVerticalBox)
                                + SVerticalBox::Slot().AutoHeight()
                                [
                                    SNew(SHorizontalBox)
                                    + SHorizontalBox::Slot().FillWidth(1.f)
                                    [
                                        SNew(STextBlock).Font(MakeDisplayFont(13))
                                        .ColorAndOpacity(bUnlocked ? FLinearColor(0.98f, 0.82f, 0.34f, 1.f) : FLinearColor(0.58f, 0.66f, 0.70f, 1.f))
                                        .Text(FText::FromString(DisplayTitle))
                                    ]
                                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                                    [
                                        SNew(STextBlock).Font(MakeMonoFont(10))
                                        .ColorAndOpacity(bUnlocked ? FLinearColor(0.34f, 0.96f, 0.70f, 1.f) : FLinearColor(0.46f, 0.54f, 0.58f, 1.f))
                                        .Text(FText::FromString(StatusBadge))
                                    ]
                                ]
                                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 3.f, 0.f, 0.f))
                                [
                                    SNew(STextBlock).Font(MakeCJKFont(11))
                                    .ColorAndOpacity(bUnlocked ? FLinearColor(0.86f, 0.90f, 0.90f, 1.f) : FLinearColor(0.50f, 0.58f, 0.62f, 0.95f))
                                    .AutoWrapText(true).WrapTextAt(360.f)
                                    .Text(FText::FromString(DisplayDesc))
                                ]
                            ]
                        ];
                    }
                    JournalEntriesBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 6.f)) [ Row ];
                }
            }
        }
    }
}

void SAftertoneHUD::OpenJournalOnTab(int32 TabIdx)
{
    ActiveJournalTab = FMath::Clamp(TabIdx, 0, 4);
    SelectedDeduceCard = NAME_None;
    RebuildDynamicSections();
}

void SAftertoneHUD::StepJournalTab(int32 Delta)
{
    ActiveJournalTab = ((ActiveJournalTab + Delta) % 5 + 5) % 5;
    SelectedDeduceCard = NAME_None;
    RebuildDynamicSections();
}

bool SAftertoneHUD::GetSettingsTabButtonScreenCenter(int32 TabIdx, FVector2D& OutScreenPos) const
{
    if (TabIdx < 0 || TabIdx >= 4 || !SettingsTabButtons[TabIdx].IsValid()) return false;
    const FSlateRect R = SettingsTabButtons[TabIdx]->GetCachedGeometry().GetLayoutBoundingRect();
    const FVector2D Sz = R.GetSize();
    if (Sz.X <= 1.f || Sz.Y <= 1.f) return false;
    OutScreenPos = R.GetCenter();
    return true;
}

bool SAftertoneHUD::ClickDeduceCardFromQA(FName CardId)
{
    if (!StoryPtr.IsValid() || !StoryPtr->IsDeduceCardAvailable(CardId)) return false;
    if (SelectedDeduceCard.IsNone())
    {
        SelectedDeduceCard = CardId;
        RebuildDynamicSections();
        return true;
    }
    if (SelectedDeduceCard == CardId)
    {
        SelectedDeduceCard = NAME_None;
        RebuildDynamicSections();
        return true;
    }
    const FName Paired = StoryPtr->TryDeducePair(SelectedDeduceCard, CardId);
    SelectedDeduceCard = NAME_None;
    RebuildDynamicSections();
    return !Paired.IsNone();
}

TSharedRef<SWidget> SAftertoneHUD::BuildTankColumn(const FString& Label, float CurrentMPa, float MaxMPa, float TargetMPa, float VolumeL, float BoxWidth, const FLinearColor& FillColor) const
{
    const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush("WhiteBrush");
    const float Pad = 4.f;
    const float InnerH = 152.f;
    const float OuterH = InnerH + Pad * 2.f;
    const float Frac = FMath::Clamp(CurrentMPa / FMath::Max(1.f, MaxMPa), 0.f, 1.f);
    const float FillH = Frac * InnerH;
    const float TargetFrac = FMath::Clamp(TargetMPa / FMath::Max(1.f, MaxMPa), 0.f, 1.f);
    // Align target line center to the exact fill top height (InnerH * TargetFrac measured from inner floor)
    const float TargetBottomPad = FMath::Clamp(Pad + TargetFrac * InnerH - 1.5f, 2.f, OuterH - 5.f);
    const bool bAtTarget = FMath::Abs(CurrentMPa - TargetMPa) <= 0.15f;
    const float GasPV = CurrentMPa * VolumeL;
    const FLinearColor TargetLineColor = (TargetMPa <= 0.05f)
        ? FLinearColor(0.32f, 0.96f, 0.72f, 0.90f)
        : FLinearColor(0.98f, 0.30f, 0.24f, 0.95f);

    return SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 0.f, 0.f, 6.f))
        [
            SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(bAtTarget ? FLinearColor(0.32f, 0.96f, 0.72f, 1.f) : FLinearColor(0.90f, 0.92f, 0.92f, 1.f))
            .Text(FText::FromString(ALOC(Label)))
        ]
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
        [
            SNew(SBox).WidthOverride(BoxWidth).HeightOverride(OuterH)
            [
                SNew(SOverlay)
                + SOverlay::Slot()
                [
                    SNew(SImage).Image(WhiteBrush).ColorAndOpacity(FLinearColor(0.05f, 0.09f, 0.10f, 1.f))
                ]
                + SOverlay::Slot().VAlign(VAlign_Bottom).Padding(FMargin(Pad, 0.f, Pad, Pad + InnerH * 0.5f))
                [
                    SNew(SBox).HeightOverride(1.f)
                    [
                        SNew(SImage).Image(WhiteBrush).ColorAndOpacity(FLinearColor(0.24f, 0.34f, 0.36f, 0.45f))
                    ]
                ]
                + SOverlay::Slot().VAlign(VAlign_Bottom).Padding(FMargin(Pad, 0.f, Pad, Pad))
                [
                    SNew(SBox).HeightOverride(FillH)
                    [
                        SNew(SImage).Image(WhiteBrush).ColorAndOpacity(FillColor)
                    ]
                ]
                + SOverlay::Slot().VAlign(VAlign_Bottom).Padding(FMargin(2.f, 0.f, 2.f, TargetBottomPad))
                [
                    SNew(SBox).HeightOverride(3.f)
                    [
                        SNew(SImage).Image(WhiteBrush).ColorAndOpacity(TargetLineColor)
                    ]
                ]
            ]
        ]
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 6.f, 0.f, 0.f))
        [
            SNew(STextBlock).Font(MakeCJKFont(15))
            .ColorAndOpacity(bAtTarget ? FLinearColor(0.32f, 0.96f, 0.72f, 1.f) : FillColor)
            .Text(FText::FromString(FString::Printf(TEXT("%.2f / %.0f MPa"), CurrentMPa, MaxMPa)))
        ]
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
        [
            SNew(STextBlock).Font(MakeCJKFont(11)).ColorAndOpacity(FLinearColor(0.68f, 0.78f, 0.78f, 1.f))
            .Text(FText::FromString(FAftertoneLoc::Fmt(TEXT("气量 %.0f MPa·L · 目标 %.1f MPa"), GasPV, TargetMPa)))
        ];
}

void SAftertoneHUD::RebuildDuplexPanel()
{
    if (!DuplexBodyBox.IsValid() || !StoryPtr.IsValid()) return;
    const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush("WhiteBrush");
    DuplexBodyBox->ClearChildren();
    const FAftertoneDuplexState& D = StoryPtr->GetDuplexState();
    if (!D.bOpen) return;

    const FLinearColor Teal(0.36f, 0.84f, 0.80f, 1.f);
    const FLinearColor Amber(0.95f, 0.72f, 0.25f, 1.f);
    const FLinearColor Red(0.92f, 0.28f, 0.20f, 1.f);
    const FLinearColor PaperBg(0.05f, 0.10f, 0.11f, 0.96f);

    DuplexBodyBox->AddSlot().AutoHeight()
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f)
        [ SNew(STextBlock).Font(MakeCJKFont(19)).ColorAndOpacity(Teal).Text(FText::FromString(ALOC(TEXT("望潮号 // COM/02  信标回线校验台")))) ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->CloseDuplexConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("暂时离开 [Esc]")))) ]
        ]
    ];

    DuplexBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 8.f, 0.f, 12.f))
    [
        SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(D.bMuted ? Teal : Red)
        .Text(FText::FromString(ALOC(D.bMuted
            ? TEXT("监听喇叭状态：● 已断开回放（可独立收听 A / B 两条回线）")
            : TEXT("监听喇叭状态：● 正在循环播报“望潮号，全员撤离” —— 遮盖了真实回声"))))
    ];

    TSharedRef<SVerticalBox> TapeTable = SNew(SVerticalBox);
    TapeTable->AddSlot().AutoHeight().Padding(FMargin(10.f, 8.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f) [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("你发出的问讯")))) ]
        + SHorizontalBox::Slot().FillWidth(1.f) [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Teal).Text(FText::FromString(ALOC(TEXT("回线 A 纸带")))) ]
        + SHorizontalBox::Slot().FillWidth(1.f) [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Teal).Text(FText::FromString(ALOC(TEXT("回线 B 纸带")))) ]
    ];
    for (int32 r = 0; r < 2; ++r)
    {
        const FString Call = D.CallsSent.IsValidIndex(r) ? D.CallsSent[r] : FString();
        const FString RepA = Call.IsEmpty() ? FString() : StoryPtr->GetDuplexLineResponse(0, Call);
        const FString RepB = Call.IsEmpty() ? FString() : StoryPtr->GetDuplexLineResponse(1, Call);
        TapeTable->AddSlot().AutoHeight().Padding(FMargin(10.f, 10.f))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.f) [ BuildMorseStrip(Call, Amber) ]
            + SHorizontalBox::Slot().FillWidth(1.f) [ BuildMorseStrip(RepA, Teal) ]
            + SHorizontalBox::Slot().FillWidth(1.f) [ BuildMorseStrip(RepB, Teal) ]
        ];
    }
    DuplexBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 14.f))
    [ SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(PaperBg).Padding(FMargin(8.f)) [ TapeTable ] ];

    if (!D.bMuted)
    {
        DuplexBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.68f, 0.16f, 0.14f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->DuplexToggleMute(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("▶ 拨断红色开关：断开“全员撤离”回放监听")))) ]
        ];
    }
    else
    {
        DuplexBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
            [
                SNew(SButton).ButtonColorAndOpacity(D.CallsSent.Contains(TEXT("SLS")) ? FLinearColor(0.18f, 0.42f, 0.40f, 1.f) : FLinearColor(0.11f, 0.24f, 0.26f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->DuplexSendCall(TEXT("SLS")); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("敲击问讯 1：短 · 长 · 短")))) ]
            ]
            + SHorizontalBox::Slot().FillWidth(1.f)
            [
                SNew(SButton).ButtonColorAndOpacity(D.CallsSent.Contains(TEXT("LSS")) ? FLinearColor(0.18f, 0.42f, 0.40f, 1.f) : FLinearColor(0.11f, 0.24f, 0.26f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->DuplexSendCall(TEXT("LSS")); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("敲击问讯 2：长 · 短 · 短")))) ]
            ]
        ];
        if (D.CallsSent.Num() >= 1)
        {
            DuplexBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f))
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
                [
                    SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.10f, 0.16f, 0.18f, 1.f))
                    .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->DuplexListenLine(0); return FReply::Handled(); })
                    [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("试听回线 A 声音")))) ]
                ]
                + SHorizontalBox::Slot().FillWidth(1.f)
                [
                    SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.10f, 0.16f, 0.18f, 1.f))
                    .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->DuplexListenLine(1); return FReply::Handled(); })
                    [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("试听回线 B 声音")))) ]
                ]
            ];
        }
        if (D.CallsSent.Num() >= 2)
        {
            DuplexBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 8.f))
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
                [
                    SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.44f, 0.36f, 1.f))
                    .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->DuplexVerifyLine(0); return FReply::Handled(); })
                    [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("✓ 接通 A 路（这是活人回话）")))) ]
                ]
                + SHorizontalBox::Slot().FillWidth(1.f)
                [
                    SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.44f, 0.36f, 1.f))
                    .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->DuplexVerifyLine(1); return FReply::Handled(); })
                    [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("✓ 接通 B 路（这是活人回话）")))) ]
                ]
            ];
        }
    }
    DuplexBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 12.f, 0.f, 0.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(D.bWarn ? Red : FLinearColor(0.86f, 0.90f, 0.89f, 1.f)).AutoWrapText(true).Text(FText::FromString(ALOC(D.StatusText))) ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(12.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->DuplexHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("设备提示")))) ]
        ]
    ];
}

void SAftertoneHUD::RebuildVoiceprintPanel()
{
    if (!VoiceprintBodyBox.IsValid() || !StoryPtr.IsValid()) return;
    const FAftertoneVoiceprintState& VP = StoryPtr->GetVoiceprintState();
    if (!VP.bOpen)
    {
        if (bVoiceprintPanelBuilt)
        {
            VoiceprintBodyBox->ClearChildren();
            bVoiceprintPanelBuilt = false;
        }
        return;
    }

    // P0-1 fix: Build voiceprint aligner ONCE while open so SVisualVoiceprintWidget NEVER self-destructs mid-drag!
    if (bVoiceprintPanelBuilt)
    {
        return;
    }
    VoiceprintBodyBox->ClearChildren();
    bVoiceprintPanelBuilt = true;
    ++VoiceprintRebuildCount;

    const FLinearColor Teal(0.30f, 0.88f, 0.78f, 1.f);
    const FLinearColor Amber(0.95f, 0.72f, 0.24f, 1.f);
    const FLinearColor Green(0.28f, 0.98f, 0.68f, 1.f);
    const FLinearColor Red(0.95f, 0.30f, 0.22f, 1.f);
    const TWeakObjectPtr<UAftertoneStorySubsystem> StoryWeak = StoryPtr;

    VoiceprintBodyBox->AddSlot().AutoHeight()
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [
            SNew(STextBlock).Font(MakeDisplayFont(16))
            .ColorAndOpacity_Lambda([StoryWeak, Green, Teal]()
            {
                const bool bIn = StoryWeak.IsValid() && FMath::Abs(StoryWeak->GetVoiceprintState().OffsetMs) <= 35.0f;
                return FSlateColor(bIn ? Green : Teal);
            })
            .Text_Lambda([StoryWeak]()
            {
                if (!StoryWeak.IsValid()) return FText::GetEmpty();
                const FAftertoneVoiceprintState& S = StoryWeak->GetVoiceprintState();
                return FText::FromString(FAftertoneLoc::Fmt(TEXT("双轨声纹叠合比对   ｜   时差 %+.0f ms   ｜   相干 %.0f%%  %s"),
                    S.OffsetMs, S.MatchCoherence * 100.f,
                    *ALOC(S.bHasBroadcastSample ? TEXT("[已实录广播样本]") : TEXT("[参考母波]"))));
            })
        ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([StoryWeak]() { if (StoryWeak.IsValid()) StoryWeak->CloseVoiceprintConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("离开 [Esc]")))) ]
        ]
    ];

    VoiceprintBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 6.f))
    [
        SNew(SVisualVoiceprintWidget).StorySubsystem(StoryPtr).Character(CharacterPtr)
    ];

    VoiceprintBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 2.f, 0.f, 6.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(0.f, 0.f, 6.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.20f, 0.24f, 1.f))
            .OnClicked_Lambda([StoryWeak]() { if (StoryWeak.IsValid()) StoryWeak->VoiceprintShiftOffset(-45.f); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeMonoFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("◀◀ -45ms"))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(0.f, 0.f, 6.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.20f, 0.24f, 1.f))
            .OnClicked_Lambda([StoryWeak]() { if (StoryWeak.IsValid()) StoryWeak->VoiceprintShiftOffset(-12.f); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeMonoFont(12)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("◀ -12ms [A]"))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(0.f, 0.f, 6.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.20f, 0.24f, 1.f))
            .OnClicked_Lambda([StoryWeak]() { if (StoryWeak.IsValid()) StoryWeak->VoiceprintShiftOffset(12.f); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeMonoFont(12)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("+12ms [D] ▶"))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(0.f, 0.f, 10.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.20f, 0.24f, 1.f))
            .OnClicked_Lambda([StoryWeak]() { if (StoryWeak.IsValid()) StoryWeak->VoiceprintShiftOffset(45.f); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeMonoFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("+45ms ▶▶"))) ]
        ]
        + SHorizontalBox::Slot().FillWidth(1.f)
        [
            SNew(SButton)
            .ButtonColorAndOpacity_Lambda([StoryWeak]()
            {
                const bool bIn = StoryWeak.IsValid() && FMath::Abs(StoryWeak->GetVoiceprintState().OffsetMs) <= 35.0f;
                return FSlateColor(bIn ? FLinearColor(0.14f, 0.50f, 0.34f, 1.f) : FLinearColor(0.18f, 0.22f, 0.24f, 1.f));
            })
            .OnClicked_Lambda([StoryWeak]() { if (StoryWeak.IsValid()) StoryWeak->VoiceprintCommitMatch(); return FReply::Handled(); })
            [
                SNew(STextBlock).Font(MakeDisplayFont(13)).ColorAndOpacity(FLinearColor::White)
                .Text_Lambda([StoryWeak]()
                {
                    const bool bIn = StoryWeak.IsValid() && FMath::Abs(StoryWeak->GetVoiceprintState().OffsetMs) <= 35.0f;
                    return FText::FromString(ALOC(bIn ? TEXT("★ 锁定声纹重合 · 提取报时轨") : TEXT("拖动波形 / 滚轮 / [A·D] 对准绿区后锁定")));
                })
            ]
        ]
    ];

    VoiceprintBodyBox->AddSlot().AutoHeight()
    [
        SNew(STextBlock).Font(MakeCJKFont(12))
        .ColorAndOpacity_Lambda([StoryWeak, Red, Green]()
        {
            if (!StoryWeak.IsValid()) return FSlateColor(FLinearColor(0.84f, 0.90f, 0.90f, 1.f));
            const FAftertoneVoiceprintState& S = StoryWeak->GetVoiceprintState();
            const bool bIn = FMath::Abs(S.OffsetMs) <= 35.0f;
            return FSlateColor(S.bWarn ? Red : (bIn ? Green : FLinearColor(0.84f, 0.90f, 0.90f, 1.f)));
        })
        .AutoWrapText(true)
        .Text_Lambda([StoryWeak]()
        {
            return StoryWeak.IsValid() ? FText::FromString(ALOC(StoryWeak->GetVoiceprintState().StatusText)) : FText::GetEmpty();
        })
    ];
}

void SAftertoneHUD::RebuildPressurePanel()
{
    if (!PressureBodyBox.IsValid() || !StoryPtr.IsValid()) return;
    PressureBodyBox->ClearChildren();
    const FAftertonePressureState& P = StoryPtr->GetPressureState();
    if (!P.bOpen) return;

    const FLinearColor Teal(0.30f, 0.88f, 0.78f, 1.f);
    const FLinearColor Amber(0.95f, 0.68f, 0.24f, 1.f);
    const FLinearColor Blue(0.45f, 0.80f, 1.0f, 1.f);
    const FLinearColor Green(0.28f, 0.98f, 0.66f, 1.f);
    const FLinearColor Red(0.95f, 0.30f, 0.22f, 1.f);
    const TWeakObjectPtr<UAftertoneStorySubsystem> StoryWeak = StoryPtr;

    const float TotalPV = P.MainMPa * 20.0f + P.SubMPa * 60.0f;
    const bool bHasUvShortcut = StoryPtr->HasFlag(TEXT("uv_pumps"));

    // v3.3 Low-Occlusion Bottom Deck: upper 70% shows live 3D twin-cylinder sight-glasses, needles & green lock beacon!
    PressureBodyBox->AddSlot().AutoHeight()
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [
            SNew(STextBlock).Font(MakeDisplayFont(15)).ColorAndOpacity(Teal)
            .Text(FText::FromString(FAftertoneLoc::Fmt(TEXT("HYD/04 气液蓄能均压台（氮气背压驱动液压联锁） ｜ 主缸 %.2f · 副缸 %.2f · 旁通 %.2f MPa ｜ 气量 %.0f/320"),
                P.MainMPa, P.SubMPa, P.BypassMPa, TotalPV)))
        ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([StoryWeak]() { if (StoryWeak.IsValid()) StoryWeak->ClosePressureConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("离开 [Esc]")))) ]
        ]
    ];

    PressureBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 4.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 6.f, 0.f))
        [
            SNew(SButton)
            .ButtonColorAndOpacity(P.bBypassLeakOpen ? FLinearColor(0.68f, 0.18f, 0.14f, 1.f) : FLinearColor(0.14f, 0.36f, 0.30f, 1.f))
            .OnClicked_Lambda([StoryWeak]() { if (StoryWeak.IsValid()) StoryWeak->PressureToggleBypassValve(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(P.bBypassLeakOpen ? TEXT("① 关断旁通漏气阀") : TEXT("✓ 旁通已密封")))) ]
        ]
        + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 6.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.34f, 0.46f, 1.f))
            .OnClicked_Lambda([StoryWeak]() { if (StoryWeak.IsValid()) StoryWeak->PressureRecoverBypass(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Blue).Text(FText::FromString(ALOC(TEXT("② 抽回旁通余压")))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(0.f, 0.f, 6.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([StoryWeak]() { if (StoryWeak.IsValid()) StoryWeak->PressureDrainBypassTank(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("排空旁通")))) ]
        ]
        + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 6.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.32f, 0.50f, 1.f))
            .OnClicked_Lambda([StoryWeak]() { if (StoryWeak.IsValid()) StoryWeak->PressureInjectN2(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Blue).Text(FText::FromString(FAftertoneLoc::Fmt(TEXT("③ 注入 N2 瓶（余 %d）"), P.N2ChargesLeft))) ]
        ]
        + SHorizontalBox::Slot().FillWidth(1.38f)
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.48f, 0.34f, 1.f))
            .OnClicked_Lambda([StoryWeak]() { if (StoryWeak.IsValid()) StoryWeak->PressureEqualizeBoyle(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeDisplayFont(13)).Justification(ETextJustify::Center).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("▶ ④ 打开双缸均压连通阀")))) ]
        ]
    ];

    if (bHasUvShortcut)
    {
        PressureBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 4.f))
        [
            SNew(SButton)
            .ButtonColorAndOpacity(FLinearColor(0.28f, 0.16f, 0.52f, 1.f))
            .OnClicked_Lambda([StoryWeak]() { if (StoryWeak.IsValid()) StoryWeak->PressureEngineerBypassSolve(); return FReply::Handled(); })
            [
                SNew(STextBlock).Font(MakeDisplayFont(13)).ColorAndOpacity(Green)
                .Text(FText::FromString(ALOC(TEXT("★ [UV 暗记解锁] 按老严红阀 3.4s 间歇泄压窗直切稳压阀（一步锁死 4.00 MPa）"))))
            ]
        ];
    }

    const bool bNeedReset = (P.N2ChargesLeft <= 0 && TotalPV < 308.0f && P.BypassMPa <= 0.05f);
    PressureBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 0.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(P.bWarn ? Red : FLinearColor(0.88f, 0.92f, 0.90f, 1.f)).AutoWrapText(true).Text(FText::FromString(ALOC(P.StatusText))) ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(8.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.22f, 0.20f, 0.18f, 1.f))
            .OnClicked_Lambda([StoryWeak]() { if (StoryWeak.IsValid()) StoryWeak->PressureTransfer(-1.0f); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("微调泄压")))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(6.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(bNeedReset ? FLinearColor(0.62f, 0.24f, 0.14f, 1.f) : FLinearColor(0.20f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([StoryWeak]() { if (StoryWeak.IsValid()) StoryWeak->PressureReset(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(bNeedReset ? FLinearColor::White : Amber).Text(FText::FromString(ALOC(TEXT("↺ 重置")))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(6.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([StoryWeak]() { if (StoryWeak.IsValid()) StoryWeak->PressureHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("公式提示")))) ]
        ]
    ];
}

void SAftertoneHUD::RebuildResonancePanel()
{
    if (!ResonanceBodyBox.IsValid() || !StoryPtr.IsValid()) return;
    ResonanceBodyBox->ClearChildren();
    const FAftertoneResonanceState& R = StoryPtr->GetResonanceState();
    if (!R.bOpen) return;

    const FLinearColor Green(0.32f, 0.98f, 0.68f, 1.f);
    const FLinearColor Amber(0.95f, 0.78f, 0.36f, 1.f);
    const FLinearColor Red(0.95f, 0.32f, 0.24f, 1.f);

    ResonanceBodyBox->AddSlot().AutoHeight()
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f)
        [ SNew(STextBlock).Font(MakeCJKFont(19)).ColorAndOpacity(Green).Text(FText::FromString(ALOC(TEXT("第七苗圃 // ACU/12  隔门声纹耦合器")))) ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->CloseResonanceConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("暂时离开 [Esc]")))) ]
        ]
    ];

    ResonanceBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 8.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f)
        [
            SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Amber)
            .Text(FText::FromString(R.bManualKnockStage
                ? ALOC(TEXT("阶段 2 / 2：声道已锁定！请亲手敲出「三短一长」（· · · ━）确认身份"))
                : FAftertoneLoc::Fmt(TEXT("阶段 1 / 2 · 通道 %d / 2　｜　黄色虚线：门内声纹　　青绿实线：本机波形"), R.ChannelIndex + 1)))
        ]
    ];

    // Live retro green phosphor CRT oscilloscope
    ResonanceBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 4.f, 0.f, 12.f))
    [
        SNew(SResonanceScopeWidget).StorySubsystem(StoryPtr)
    ];

    if (!R.bManualKnockStage)
    {
        // Frequency & Phase tactile stepper dials
        ResonanceBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 10.f, 0.f))
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(FAftertoneLoc::Fmt(TEXT("频率：%d Hz（波峰 %d）"), R.Cycles * 25, R.Cycles))) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(0.f, 0.f, 6.f, 0.f))
            [
                SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.12f, 0.24f, 0.22f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->ResonanceStepCycles(-1); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Green).Text(FText::FromString(TEXT("  -25 Hz  "))) ]
            ]
            + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(0.f, 0.f, 24.f, 0.f))
            [
                SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.12f, 0.24f, 0.22f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->ResonanceStepCycles(1); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Green).Text(FText::FromString(TEXT("  +25 Hz  "))) ]
            ]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 10.f, 0.f))
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(FAftertoneLoc::Fmt(TEXT("相位：%d°"), R.Phase * 45))) ]
            + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(0.f, 0.f, 6.f, 0.f))
            [
                SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.12f, 0.24f, 0.22f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->ResonanceStepPhase(-1); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Green).Text(FText::FromString(TEXT("  -45°  "))) ]
            ]
            + SHorizontalBox::Slot().AutoWidth()
            [
                SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.12f, 0.24f, 0.22f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->ResonanceStepPhase(1); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Green).Text(FText::FromString(TEXT("  +45°  "))) ]
            ]
        ];

        ResonanceBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 8.f))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
            [
                SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.10f, 0.18f, 0.20f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->ResonanceAudition(true); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("试听门内接收声纹")))) ]
            ]
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
            [
                SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.10f, 0.18f, 0.20f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->ResonanceAudition(false); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("试听本机声纹")))) ]
            ]
            + SHorizontalBox::Slot().FillWidth(1.2f)
            [
                SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.12f, 0.44f, 0.32f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->ResonanceLockChannel(); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("✓ 锁定当前声道")))) ]
            ]
        ];
    }
    else
    {
        // Stage 2: Manual SSSL Door Knock
        ResonanceBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 14.f, 0.f))
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("已敲节拍（目标：短·短·短·长）：")))) ]
            + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
            [ BuildMorseStrip(R.KnockInput, Green) ]
        ];

        ResonanceBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 8.f))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
            [
                SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.42f, 0.34f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->ResonanceTapKnock(false); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("● 短敲一下（·）")))) ]
            ]
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
            [
                SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.18f, 0.36f, 0.44f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->ResonanceTapKnock(true); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("━ 长敲一下（━）")))) ]
            ]
            + SHorizontalBox::Slot().AutoWidth()
            [
                SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.22f, 0.22f, 0.24f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->ResonanceClearKnock(); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("清空重敲")))) ]
            ]
        ];
    }

    ResonanceBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 10.f, 0.f, 0.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(R.bWarn ? Red : FLinearColor(0.86f, 0.92f, 0.89f, 1.f)).AutoWrapText(true).Text(FText::FromString(ALOC(R.StatusText))) ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(12.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->ResonanceHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("设备提示")))) ]
        ]
    ];
}

void SAftertoneHUD::RebuildLampPanel()
{
    if (!LampBodyBox.IsValid() || !StoryPtr.IsValid()) return;
    const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush("WhiteBrush");
    LampBodyBox->ClearChildren();
    const FAftertoneLampState& L = StoryPtr->GetLampState();
    if (!L.bOpen) return;

    const FLinearColor Brass(0.96f, 0.78f, 0.34f, 1.f);
    const FLinearColor Teal(0.34f, 0.88f, 0.80f, 1.f);
    const FLinearColor Red(0.95f, 0.32f, 0.24f, 1.f);

    LampBodyBox->AddSlot().AutoHeight()
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f)
        [ SNew(STextBlock).Font(MakeCJKFont(19)).ColorAndOpacity(Brass).Text(FText::FromString(ALOC(TEXT("逃生艇坞 // SIG/10  舷侧黄铜手动信号灯")))) ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->CloseLampConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("暂时离开 [Esc]")))) ]
        ]
    ];

    LampBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 12.f))
    [
        SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.06f, 0.10f, 0.11f, 0.96f)).Padding(FMargin(16.f, 14.f))
        [
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 12.f))
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 16.f, 0.f))
                [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Teal).Text(FText::FromString(ALOC(TEXT("左手手套粉笔记号（老严收货码）：")))) ]
                + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
                [ BuildMorseStrip(TEXT("SLS"), Teal) ]
            ]
            + SVerticalBox::Slot().AutoHeight()
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 16.f, 0.f))
                [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Brass).Text(FText::FromString(ALOC(TEXT("当前已编排灯光节拍（3 拍）：")))) ]
                + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
                [ BuildMorseStrip(L.CodeInput, Brass) ]
            ]
        ]
    ];

    LampBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.22f, 0.30f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->LampAddBeat(false); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(Brass).Text(FText::FromString(ALOC(TEXT("● 短闪（·）")))) ]
        ]
        + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.28f, 0.24f, 0.14f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->LampAddBeat(true); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(Brass).Text(FText::FromString(ALOC(TEXT("━ 长闪（━）")))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.18f, 0.20f, 0.22f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->LampUndoBeat(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("退一拍")))) ]
        ]
    ];

    LampBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 10.f))
    [
        SNew(SButton)
        .ButtonColorAndOpacity((L.CodeInput.Len() == 3) ? FLinearColor(0.14f, 0.48f, 0.36f, 1.f) : FLinearColor(0.12f, 0.16f, 0.18f, 1.f))
        .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->LampTransmit(); return FReply::Handled(); })
        [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("▶ 合闸向窗外“潮汛号”发送收货灯号")))) ]
    ];

    LampBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 10.f, 0.f, 0.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(L.bWarn ? Red : FLinearColor(0.88f, 0.90f, 0.89f, 1.f)).AutoWrapText(true).Text(FText::FromString(ALOC(L.StatusText))) ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(12.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->LampHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Brass).Text(FText::FromString(ALOC(TEXT("灯光提示")))) ]
        ]
    ];
}

void SAftertoneHUD::RebuildCircuitPanel()
{
    if (!CircuitBodyBox.IsValid() || !StoryPtr.IsValid()) return;
    const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush("WhiteBrush");
    CircuitBodyBox->ClearChildren();
    const FAftertoneCircuitState& C = StoryPtr->GetCircuitState();
    if (!C.bOpen) return;

    const FLinearColor Amber(0.96f, 0.72f, 0.24f, 1.f);
    const FLinearColor Teal(0.32f, 0.88f, 0.80f, 1.f);
    const FLinearColor Red(0.95f, 0.30f, 0.22f, 1.f);
    const TWeakObjectPtr<UAftertoneStorySubsystem> StoryWeak = StoryPtr;

    // v3.3 Low-Occlusion Bottom Deck: upper 68% unobstructed for 3D copper busbar, knife switches, probe & blue arc!
    CircuitBodyBox->AddSlot().AutoHeight()
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 10.f, 0.f)).VAlign(VAlign_Center)
        [
            SNew(STextBlock).Font(MakeDisplayFont(15)).ColorAndOpacity(Amber)
            .Text(FText::FromString(ALOC(C.bFaultCut
                ? TEXT("PWR/06 · 阶段 2/2 48V 直流减载（I = P / 48V ≤ 30.0 A，点击断开上方 3D 刀闸）")
                : TEXT("PWR/06 · 阶段 1/2 500V 兆欧表触测（定位 <5.0 MΩ 碳化爬电击穿支路）"))))
        ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([StoryWeak]() { if (StoryWeak.IsValid()) StoryWeak->CloseCircuitConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("离开 [Esc]")))) ]
        ]
    ];

    if (!C.bFaultCut)
    {
        static const TCHAR* FeedNames[4] = { TEXT("A 制动线圈"), TEXT("B 升降伺服"), TEXT("C 检修灯带"), TEXT("D 冷却循环") };
        static const float FeedOhms[4] = { 14.6f, 12.8f, 0.2f, 16.1f };

        TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
        for (int32 i = 0; i < 4; ++i)
        {
            const bool bProbed = (C.ProbedMask & (1 << i)) != 0;
            const bool bSel = (C.SelectedFeed == i);
            const bool bBad = bProbed && (FeedOhms[i] < 5.0f);
            Row->AddSlot().FillWidth(1.f).Padding(FMargin(i == 0 ? 0.f : 6.f, 0.f, 0.f, 0.f))
            [
                SNew(SButton)
                .ButtonColorAndOpacity(bSel ? FLinearColor(0.24f, 0.36f, 0.38f, 1.f) : FLinearColor(0.08f, 0.14f, 0.16f, 1.f))
                .OnClicked_Lambda([StoryWeak, i]() { if (StoryWeak.IsValid()) StoryWeak->CircuitProbeFeed(i); return FReply::Handled(); })
                [
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center).Padding(FMargin(4.f, 4.f))
                    [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(FeedNames[i]))) ]
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(4.f, 4.f))
                    [
                        SNew(STextBlock).Font(MakeMonoFont(15))
                        .ColorAndOpacity(bBad ? Red : (bProbed ? Teal : FLinearColor(0.55f, 0.62f, 0.64f, 1.f)))
                        .Text(FText::FromString(ALOC(bProbed ? FString::Printf(TEXT("%.1f MΩ"), FeedOhms[i]) : TEXT("触测"))))
                    ]
                ]
            ];
        }
        CircuitBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 6.f)) [ Row ];

        CircuitBodyBox->AddSlot().AutoHeight()
        [
            SNew(SButton)
            .ButtonColorAndOpacity((C.SelectedFeed >= 0) ? FLinearColor(0.72f, 0.20f, 0.16f, 1.f) : FLinearColor(0.14f, 0.18f, 0.20f, 1.f))
            .OnClicked_Lambda([StoryWeak]() { if (StoryWeak.IsValid()) StoryWeak->CircuitIsolateSelected(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeDisplayFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("▶ 拉闸隔离所选故障支路")))) ]
        ];
    }
    else
    {
        const float Watts = StoryPtr->GetCircuitTotalWatts();
        const float Amps = StoryPtr->GetCircuitTotalAmps();
        const bool bOver = (Amps > 30.05f);

        CircuitBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 5.f, 0.f, 6.f))
        [
            SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.06f, 0.10f, 0.12f, 1.f)).Padding(FMargin(10.f, 6.f))
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 12.f, 0.f))
                [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(bOver ? Red : Teal).Text(FText::FromString(ALOC(TEXT("48V 总电流")))) ]
                + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
                [
                    SNew(SBox).HeightOverride(14.f)
                    [
                        SNew(SOverlay)
                        + SOverlay::Slot()
                        [
                            SNew(SProgressBar)
                            .Percent(FMath::Clamp(Amps / 42.0f, 0.f, 1.f))
                            .FillColorAndOpacity(bOver ? Red : Teal)
                        ]
                        + SOverlay::Slot()
                        [
                            SNew(SHorizontalBox)
                            + SHorizontalBox::Slot().FillWidth(30.f) [ SNew(SSpacer) ]
                            + SHorizontalBox::Slot().AutoWidth()
                            [
                                SNew(SBox).WidthOverride(3.f)
                                [ SNew(SImage).Image(WhiteBrush).ColorAndOpacity(FLinearColor(0.98f, 0.28f, 0.20f, 0.95f)) ]
                            ]
                            + SHorizontalBox::Slot().FillWidth(12.f) [ SNew(SSpacer) ]
                        ]
                    ]
                ]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(12.f, 0.f, 0.f, 0.f))
                [
                    SNew(STextBlock).Font(MakeMonoFont(13)).ColorAndOpacity(bOver ? Red : Teal)
                    .Text(FText::FromString(FString::Printf(TEXT("%.0f W → %.1f / 30.0 A %s"), Watts, Amps, *ALOC(bOver ? TEXT("[过载]") : TEXT("[安全]")))))
                ]
            ]
        ];

        static const TCHAR* LoadNames[4] = {
            TEXT("L-01 主电机 960W·20A"),
            TEXT("L-02 导轨锁 240W·5A"),
            TEXT("L-03 抽风机 384W·8A"),
            TEXT("L-04 除霜器 432W·9A")
        };
        TSharedRef<SHorizontalBox> LRow = SNew(SHorizontalBox);
        for (int32 i = 0; i < 4; ++i)
        {
            const bool bOn = C.BusAssign.IsValidIndex(i) && (C.BusAssign[i] != 0);
            LRow->AddSlot().FillWidth(1.f).Padding(FMargin(i == 0 ? 0.f : 6.f, 0.f, 0.f, 0.f))
            [
                SNew(SButton)
                .ButtonColorAndOpacity(bOn ? FLinearColor(0.14f, 0.34f, 0.32f, 1.f) : FLinearColor(0.14f, 0.14f, 0.16f, 1.f))
                .OnClicked_Lambda([StoryWeak, i]() { if (StoryWeak.IsValid()) StoryWeak->CircuitToggleLoad(i); return FReply::Handled(); })
                [
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(2.f, 3.f))
                    [ SNew(STextBlock).Font(MakeCJKFont(11)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(LoadNames[i]))) ]
                    + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(2.f, 1.f, 2.f, 3.f))
                    [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(bOn ? Teal : Amber).Text(FText::FromString(ALOC(bOn ? TEXT("● 合闸") : TEXT("○ 断开")))) ]
                ]
            ];
        }
        CircuitBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 2.f, 0.f, 6.f)) [ LRow ];

        CircuitBodyBox->AddSlot().AutoHeight()
        [
            SNew(SButton)
            .ButtonColorAndOpacity(!bOver ? FLinearColor(0.14f, 0.48f, 0.34f, 1.f) : FLinearColor(0.24f, 0.14f, 0.14f, 1.f))
            .OnClicked_Lambda([StoryWeak]()
            {
                if (StoryWeak.IsValid())
                {
                    if (StoryWeak->IsWalkthroughActive()) StoryWeak->CircuitEnergize();
                    else StoryWeak->CircuitArmPhysicalBreaker();
                }
                return FReply::Handled();
            })
            [ SNew(STextBlock).Font(MakeDisplayFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("▶ 减载校验通过 · 退回 3D 现场拉合 48V 实体主闸")))) ]
        ];
    }

    CircuitBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 0.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(C.bWarn ? Red : FLinearColor(0.88f, 0.90f, 0.89f, 1.f)).AutoWrapText(true).Text(FText::FromString(ALOC(C.StatusText))) ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(10.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([StoryWeak]() { if (StoryWeak.IsValid()) StoryWeak->CircuitHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("配电提示")))) ]
        ]
    ];
}

void SAftertoneHUD::RebuildSignalPanel()
{
    if (!SignalBodyBox.IsValid() || !StoryPtr.IsValid()) return;
    SignalBodyBox->ClearChildren();
    const FAftertoneSignalState& S = StoryPtr->GetSignalState();
    if (!S.bOpen) return;

    const FLinearColor Cyan(0.36f, 0.90f, 0.98f, 1.f);
    const FLinearColor Green(0.30f, 0.98f, 0.68f, 1.f);
    const FLinearColor Amber(0.96f, 0.76f, 0.28f, 1.f);
    const FLinearColor Red(0.95f, 0.30f, 0.22f, 1.f);

    const int32 CurAng = (S.ActiveStation == 0) ? S.AngleA : S.AngleB;
    const float CurPow = StoryPtr->GetSignalPower(S.ActiveStation, CurAng);
    const int32 Pct = FMath::RoundToInt(CurPow * 100.f);

    SignalBodyBox->AddSlot().AutoHeight()
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f)
        [ SNew(STextBlock).Font(MakeCJKFont(19)).ColorAndOpacity(Cyan).Text(FText::FromString(ALOC(TEXT("外环天线观景廊 // RF/17  双基线远距测向仪")))) ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->CloseSignalConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("暂时离开 [Esc]")))) ]
        ]
    ];

    SignalBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 6.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f)
        [
            SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Amber)
            .Text(FText::FromString(FAftertoneLoc::Fmt(TEXT("左回波 K03   ｜   中央回波 K07   ｜   右回波 K11     ［阵列 A：%s   阵列 B：%s］"),
                *(S.bLoggedA ? FAftertoneLoc::Fmt(TEXT("%+d° 已采"), S.LoggedAngleA) : ALOC(TEXT("待采样"))),
                *(S.bLoggedB ? FAftertoneLoc::Fmt(TEXT("%+d° 已采"), S.LoggedAngleB) : ALOC(TEXT("待采样"))))))
        ]
    ];

    // Live 60fps orbital dual-baseline radar plot
    SignalBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 2.f, 0.f, 10.f))
    [
        SNew(SRelayRadarWidget).StorySubsystem(StoryPtr)
    ];

    // Row 1: Array Switcher + Live Field Strength Meter
    SignalBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(0.f, 0.f, 8.f, 0.f))
        [
            SNew(SButton)
            .ButtonColorAndOpacity(S.ActiveStation == 0 ? FLinearColor(0.14f, 0.40f, 0.48f, 1.f) : FLinearColor(0.10f, 0.16f, 0.18f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->SignalSelectStation(0); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Cyan).Text(FText::FromString(ALOC(TEXT("左翼 · 阵列 A")))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(0.f, 0.f, 16.f, 0.f))
        [
            SNew(SButton)
            .ButtonColorAndOpacity(S.ActiveStation == 1 ? FLinearColor(0.14f, 0.40f, 0.48f, 1.f) : FLinearColor(0.10f, 0.16f, 0.18f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->SignalSelectStation(1); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Cyan).Text(FText::FromString(ALOC(TEXT("右翼 · 阵列 B")))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 10.f, 0.f))
        [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Pct >= 82 ? Green : Amber).Text(FText::FromString(FAftertoneLoc::Fmt(TEXT("方位 %+d°  场强 %d%%"), CurAng, Pct))) ]
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [
            SNew(SBox).HeightOverride(14.f)
            [ SNew(SProgressBar).Percent(CurPow).FillColorAndOpacity(Pct >= 82 ? Green : Amber) ]
        ]
    ];

    // Row 2: Coarse / Fine Antenna Steering Helm
    TSharedRef<SHorizontalBox> SteerRow = SNew(SHorizontalBox);
    struct FStepBtn { int32 Delta; const TCHAR* Txt; };
    static const FStepBtn Steps[6] = { {-10, TEXT("◀ -10°")}, {-2, TEXT("-2°")}, {-1, TEXT("-1°")}, {1, TEXT("+1°")}, {2, TEXT("+2°")}, {10, TEXT("+10° ▶")} };
    for (int32 i = 0; i < 6; ++i)
    {
        const int32 D = Steps[i].Delta;
        SteerRow->AddSlot().FillWidth(1.f).Padding(FMargin(i == 0 ? 0.f : 6.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.12f, 0.22f, 0.26f, 1.f))
            .OnClicked_Lambda([this, D]() { if (StoryPtr.IsValid()) StoryPtr->SignalStepAngle(D); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Cyan).Text(FText::FromString(ALOC(Steps[i].Txt))) ]
        ];
    }
    SignalBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f)) [ SteerRow ];

    // Row 3: Sample Bearing + Select Contact (K03 / K07 / K11) + Verify Uplink
    SignalBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.2f).Padding(FMargin(0.f, 0.f, 10.f, 0.f))
        [
            SNew(SButton)
            .ButtonColorAndOpacity(Pct >= 82 ? FLinearColor(0.16f, 0.44f, 0.34f, 1.f) : FLinearColor(0.12f, 0.18f, 0.20f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->SignalSampleBearing(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("◎ 记录当前方位（≥82%）")))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(0.f, 0.f, 6.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(S.SelectedContact == 0 ? FLinearColor(0.24f, 0.44f, 0.36f, 1.f) : FLinearColor(0.12f, 0.16f, 0.18f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->SignalSelectContact(0); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT(" K03 "))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(0.f, 0.f, 6.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(S.SelectedContact == 1 ? FLinearColor(0.24f, 0.44f, 0.36f, 1.f) : FLinearColor(0.12f, 0.16f, 0.18f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->SignalSelectContact(1); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT(" K07 "))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(0.f, 0.f, 10.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(S.SelectedContact == 2 ? FLinearColor(0.24f, 0.44f, 0.36f, 1.f) : FLinearColor(0.12f, 0.16f, 0.18f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->SignalSelectContact(2); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT(" K11 "))) ]
        ]
        + SHorizontalBox::Slot().FillWidth(1.1f)
        [
            SNew(SButton)
            .ButtonColorAndOpacity((S.bLoggedA && S.bLoggedB && S.SelectedContact >= 0) ? FLinearColor(0.16f, 0.50f, 0.38f, 1.f) : FLinearColor(0.14f, 0.18f, 0.20f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->SignalVerifyUplink(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("✓ 核验锁定信标")))) ]
        ]
    ];

    SignalBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 10.f, 0.f, 0.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(S.bWarn ? Red : FLinearColor(0.88f, 0.90f, 0.89f, 1.f)).AutoWrapText(true).Text(FText::FromString(ALOC(S.StatusText))) ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(12.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->SignalHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("测向提示")))) ]
        ]
    ];
}

void SAftertoneHUD::RebuildPipePanel()
{
    if (!PipeBodyBox.IsValid() || !StoryPtr.IsValid()) return;
    const FAftertonePipeState& P = StoryPtr->GetPipeState();
    if (!P.bOpen)
    {
        if (bPipeStage1Built || bPipeStage2Built || PipeBodyBox->GetChildren()->Num() > 0)
        {
            bPipeStage1Built = false;
            bPipeStage2Built = false;
            LastPipeKnockSeq.Empty();
            PipeMorseSlot.Reset();
            PipeBodyBox->ClearChildren();
        }
        return;
    }

    const FLinearColor Green(0.28f, 0.98f, 0.68f, 1.f);
    const FLinearColor Blue(0.46f, 0.80f, 1.0f, 1.f);
    const FLinearColor Amber(0.96f, 0.74f, 0.24f, 1.f);
    const FLinearColor Red(0.98f, 0.30f, 0.22f, 1.f);

    if (!P.bGasSafeLocked && bPipeStage1Built)
    {
        // Keep continuous press-and-hold gas valve widgets alive so Slate mouse capture never drops mid-bleed!
        return;
    }

    if (P.bGasSafeLocked && bPipeStage2Built)
    {
        // Keep hold button widget alive so Slate mouse capture never drops mid-press!
        if (PipeMorseSlot.IsValid() && LastPipeKnockSeq != P.KnockSequence)
        {
            PipeMorseSlot->SetContent(BuildMorseStrip(P.KnockSequence, Green));
            LastPipeKnockSeq = P.KnockSequence;
        }
        return;
    }

    const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush("WhiteBrush");
    bPipeStage1Built = false;
    bPipeStage2Built = false;
    LastPipeKnockSeq.Empty();
    PipeMorseSlot.Reset();
    PipeBodyBox->ClearChildren();

    PipeBodyBox->AddSlot().AutoHeight()
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(Green).Text(FText::FromString(ALOC(TEXT("第七苗圃 // ECLSS-07  航天混气生保阀组（长按连续调压）")))) ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->ClosePipeConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("暂时离开 [Esc]")))) ]
        ]
    ];

    if (!P.bGasSafeLocked)
    {
        bPipeStage1Built = true;
        PipeBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 8.f))
        [
            SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.04f, 0.08f, 0.10f, 0.90f)).Padding(FMargin(14.f, 9.f))
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 2.f))
                [
                    SNew(STextBlock).Font(MakeCJKFont(14))
                    .ColorAndOpacity_Lambda([this, Green, Red]()
                    {
                        const float Pct = StoryPtr.IsValid() ? StoryPtr->GetPipeO2Pct() : 0.f;
                        return FSlateColor((Pct >= 19.5f && Pct <= 23.5f) ? Green : Red);
                    })
                    .Text_Lambda([this]()
                    {
                        if (!StoryPtr.IsValid()) return FText::GetEmpty();
                        const auto& St = StoryPtr->GetPipeState();
                        const float Pct = StoryPtr->GetPipeO2Pct();
                        const TCHAR* Tag = (Pct > 23.5f) ? TEXT("［纯氧过高!］") : ((Pct < 19.5f) ? TEXT("［缺氧!］") : TEXT("［19.5–23.5% 安全窗 ✓］"));
                        return FText::FromString(FAftertoneLoc::Fmt(TEXT("氧气分压 O2：%.1f kPa（占比 %.1f%%）   %s"), St.O2kPa, Pct, *ALOC(Tag)));
                    })
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 2.f))
                [
                    SNew(STextBlock).Font(MakeCJKFont(14))
                    .ColorAndOpacity_Lambda([this, Green, Blue]()
                    {
                        const float T = StoryPtr.IsValid() ? StoryPtr->GetPipeTotalKPa() : 0.f;
                        return FSlateColor((T >= 95.f && T <= 105.f) ? Green : Blue);
                    })
                    .Text_Lambda([this]()
                    {
                        if (!StoryPtr.IsValid()) return FText::GetEmpty();
                        const auto& St = StoryPtr->GetPipeState();
                        const float T = StoryPtr->GetPipeTotalKPa();
                        return FText::FromString(FAftertoneLoc::Fmt(TEXT("氮气稀释 N2：%.1f kPa   ｜   总气压 %.1f kPa（目标 95–105 kPa）"), St.N2kPa, T));
                    })
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 2.f))
                [
                    SNew(STextBlock).Font(MakeCJKFont(14))
                    .ColorAndOpacity_Lambda([this, Green, Red]()
                    {
                        const float C = StoryPtr.IsValid() ? StoryPtr->GetPipeCO2Pct() : 5.f;
                        return FSlateColor((C < 0.5f) ? Green : Red);
                    })
                    .Text_Lambda([this]()
                    {
                        if (!StoryPtr.IsValid()) return FText::GetEmpty();
                        const auto& St = StoryPtr->GetPipeState();
                        const float C = StoryPtr->GetPipeCO2Pct();
                        return FText::FromString(FAftertoneLoc::Fmt(TEXT("二氧化碳 CO2：%.2f kPa（%.2f%%）  ｜  应急 LiOH 备用罐：%s"),
                            St.CO2kPa, C, *ALOC(St.bLiOHScrubberOn ? TEXT("已投入吸附 ✓") : TEXT("未投入［超标!］"))));
                    })
                ]
            ]
        ];

        // 4 Continuous Press-and-Hold Pneumatic Valves (no stepping click-math!)
        PipeBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 6.f, 0.f))
            [
                SNew(SButton)
                .ButtonColorAndOpacity_Lambda([this]()
                {
                    const bool bOn = StoryPtr.IsValid() && StoryPtr->GetPipeState().ActiveGasHoldValve == 1;
                    return bOn ? FSlateColor(FLinearColor(0.56f, 0.22f, 0.16f, 1.f)) : FSlateColor(FLinearColor(0.28f, 0.15f, 0.14f, 1.f));
                })
                .OnPressed_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeSetGasValveHold(1); })
                .OnReleased_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeSetGasValveHold(0); })
                [ SNew(STextBlock).Font(MakeCJKFont(13)).Justification(ETextJustify::Center).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("▼ 按住排氧 (O2 -)")))) ]
            ]
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 10.f, 0.f))
            [
                SNew(SButton)
                .ButtonColorAndOpacity_Lambda([this]()
                {
                    const bool bOn = StoryPtr.IsValid() && StoryPtr->GetPipeState().ActiveGasHoldValve == 2;
                    return bOn ? FSlateColor(FLinearColor(0.18f, 0.52f, 0.36f, 1.f)) : FSlateColor(FLinearColor(0.12f, 0.30f, 0.24f, 1.f));
                })
                .OnPressed_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeSetGasValveHold(2); })
                .OnReleased_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeSetGasValveHold(0); })
                [ SNew(STextBlock).Font(MakeCJKFont(13)).Justification(ETextJustify::Center).ColorAndOpacity(Green).Text(FText::FromString(ALOC(TEXT("▲ 按住补氧 (O2 +)")))) ]
            ]
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 6.f, 0.f))
            [
                SNew(SButton)
                .ButtonColorAndOpacity_Lambda([this]()
                {
                    const bool bOn = StoryPtr.IsValid() && StoryPtr->GetPipeState().ActiveGasHoldValve == 3;
                    return bOn ? FSlateColor(FLinearColor(0.18f, 0.44f, 0.64f, 1.f)) : FSlateColor(FLinearColor(0.14f, 0.28f, 0.42f, 1.f));
                })
                .OnPressed_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeSetGasValveHold(3); })
                .OnReleased_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeSetGasValveHold(0); })
                [ SNew(STextBlock).Font(MakeCJKFont(13)).Justification(ETextJustify::Center).ColorAndOpacity(Blue).Text(FText::FromString(ALOC(TEXT("▲ 按住充氮 (N2 +)")))) ]
            ]
            + SHorizontalBox::Slot().FillWidth(1.f)
            [
                SNew(SButton)
                .ButtonColorAndOpacity_Lambda([this]()
                {
                    const bool bOn = StoryPtr.IsValid() && StoryPtr->GetPipeState().ActiveGasHoldValve == 4;
                    return bOn ? FSlateColor(FLinearColor(0.18f, 0.36f, 0.50f, 1.f)) : FSlateColor(FLinearColor(0.12f, 0.22f, 0.32f, 1.f));
                })
                .OnPressed_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeSetGasValveHold(4); })
                .OnReleased_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeSetGasValveHold(0); })
                [ SNew(STextBlock).Font(MakeCJKFont(13)).Justification(ETextJustify::Center).ColorAndOpacity(Blue).Text(FText::FromString(ALOC(TEXT("▼ 按住排氮 (N2 -)")))) ]
            ]
        ];

        PipeBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
            [
                SNew(SButton)
                .ButtonColorAndOpacity_Lambda([this]()
                {
                    const bool bOn = StoryPtr.IsValid() && StoryPtr->GetPipeState().bLiOHScrubberOn;
                    return bOn ? FSlateColor(FLinearColor(0.14f, 0.42f, 0.32f, 1.f)) : FSlateColor(FLinearColor(0.34f, 0.22f, 0.12f, 1.f));
                })
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeToggleScrubber(); return FReply::Handled(); })
                [
                    SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White)
                    .Text_Lambda([this]()
                    {
                        const bool bOn = StoryPtr.IsValid() && StoryPtr->GetPipeState().bLiOHScrubberOn;
                        return FText::FromString(ALOC(bOn ? TEXT("✓ 应急 LiOH 一次性备用罐吸附中（主站分子筛离线）") : TEXT("投入密闭舱一次性应急 LiOH 吸附备用罐")));
                    })
                ]
            ]
            + SHorizontalBox::Slot().FillWidth(1.25f)
            [
                SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.48f, 0.34f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeCommitPressurize(); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("▶ 校验混气并前往苗圃钢门实景敲门")))) ]
            ]
        ];
    }
    else
    {
        // Stage 2: Stable Live Real-Time Hold-Duration Rhythm Door-Knock!
        bPipeStage2Built = true;
        LastPipeKnockSeq = P.KnockSequence;

        PipeBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 10.f, 0.f, 8.f))
        [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Amber).AutoWrapText(true).Text(FText::FromString(ALOC(TEXT("阶段 2 / 2 · 实拍手敲门禁暗号：按住下方按钮或按住 [空格] 敲出「三短一长」（短 <0.32s / 长 ≥0.32s）")))) ];

        PipeBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 10.f))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 14.f, 0.f))
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Green).Text(FText::FromString(ALOC(TEXT("已敲节拍：")))) ]
            + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
            [ SAssignNew(PipeMorseSlot, SBox) [ BuildMorseStrip(P.KnockSequence, Green) ] ]
        ];

        PipeBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 10.f))
        [
            SNew(SBox).HeightOverride(14.f)
            [
                SNew(SProgressBar)
                .Percent_Lambda([this]() { return StoryPtr.IsValid() ? FMath::Clamp(StoryPtr->GetPipeState().KnockHoldSec / 0.60f, 0.f, 1.f) : 0.f; })
                .FillColorAndOpacity_Lambda([this]() { return (StoryPtr.IsValid() && StoryPtr->GetPipeState().KnockHoldSec >= 0.32f) ? FLinearColor(0.96f, 0.74f, 0.24f, 1.f) : FLinearColor(0.28f, 0.98f, 0.68f, 1.f); })
            ]
        ];

        PipeBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(2.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
            [
                SNew(SButton)
                .ButtonColorAndOpacity_Lambda([this]()
                {
                    const bool bHeld = StoryPtr.IsValid() && StoryPtr->GetPipeState().bKnockHolding;
                    return bHeld ? FSlateColor(FLinearColor(0.22f, 0.58f, 0.44f, 1.f)) : FSlateColor(FLinearColor(0.14f, 0.44f, 0.36f, 1.f));
                })
                .OnPressed_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeKnockPress(2); })
                .OnReleased_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeKnockRelease(2); })
                [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("● 按住手敲钢门（松开落拍）")))) ]
            ]
            + SHorizontalBox::Slot().AutoWidth()
            [
                SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.22f, 0.22f, 0.24f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeClearKnock(); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("重敲")))) ]
            ]
        ];
    }

    PipeBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 10.f, 0.f, 0.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [
            SNew(STextBlock).Font(MakeCJKFont(13)).AutoWrapText(true)
            .ColorAndOpacity_Lambda([this, Red]()
            {
                return (StoryPtr.IsValid() && StoryPtr->GetPipeState().bWarn)
                    ? FSlateColor(Red) : FSlateColor(FLinearColor(0.88f, 0.90f, 0.89f, 1.f));
            })
            .Text_Lambda([this]()
            {
                return StoryPtr.IsValid() ? FText::FromString(ALOC(StoryPtr->GetPipeState().StatusText)) : FText::GetEmpty();
            })
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(12.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("生保参考")))) ]
        ]
    ];
}

void SAftertoneHUD::RebuildTapeEditPanel()
{
    if (!TapeEditBodyBox.IsValid() || !StoryPtr.IsValid()) return;
    const FAftertoneTapeEditState& T = StoryPtr->GetTapeEditState();
    if (!T.bOpen)
    {
        if (bTapePanelBuilt || TapeEditBodyBox->GetChildren()->Num() > 0)
        {
            bTapePanelBuilt = false;
            TapeEditBodyBox->ClearChildren();
        }
        return;
    }

    // Build once while open so mouse-hold capture on 1kHz degauss button NEVER drops during playback!
    if (bTapePanelBuilt) return;
    bTapePanelBuilt = true;
    TapeEditBodyBox->ClearChildren();

    const FLinearColor Amber(0.96f, 0.76f, 0.28f, 1.f);
    const FLinearColor Cyan(0.34f, 0.90f, 0.98f, 1.f);
    const FLinearColor Green(0.30f, 0.98f, 0.68f, 1.f);
    const FLinearColor Red(0.96f, 0.30f, 0.22f, 1.f);

    const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush("WhiteBrush");

    TapeEditBodyBox->AddSlot().AutoHeight()
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 12.f, 0.f)).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(Amber).AutoWrapText(true).Text(FText::FromString(ALOC(TEXT("声纹档案库 // MAG/09 · 16 秒实机走带与 1 kHz 偏磁抹音覆录台")))) ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->CloseTapeEditConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("离开 [Esc]")))) ]
        ]
    ];

    TapeEditBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 4.f))
    [
        SNew(STextBlock).Font(MakeCJKFont(13))
        .ColorAndOpacity_Lambda([this, Cyan, Green, Amber]()
        {
            if (!StoryPtr.IsValid()) return FSlateColor(Amber);
            const auto& St = StoryPtr->GetTapeEditState();
            if (St.bDegaussHeld) return FSlateColor(Cyan);
            return FSlateColor(St.bTransportPlaying ? Green : Amber);
        })
        .Text_Lambda([this]()
        {
            if (!StoryPtr.IsValid()) return FText::GetEmpty();
            const auto& St = StoryPtr->GetTapeEditState();
            const TCHAR* SpeedStr = St.bFastForward ? TEXT("2.0× 快进") : TEXT("1.0× 常速");
            const TCHAR* ModeStr = St.bDegaussHeld ? TEXT("● 1 kHz 偏磁抹音覆录中!")
                : (St.bTransportPlaying ? TEXT("▶ 实机走带监听中")
                : (St.bTransportFinished ? TEXT("✓ 走带完成，可核验封装") : TEXT("待机（无倒计时压力）")));
            return FText::FromString(FAftertoneLoc::Fmt(TEXT("走带游标：%04.1f / 16.0 s   ｜   倍速：%s   ｜   状态：%s"),
                St.PlayheadSec, *ALOC(SpeedStr), *ALOC(ModeStr)));
        })
    ];

    // Live scrolling transcript strip (synced with PlayheadSec)
    TapeEditBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 2.f, 0.f, 4.f))
    [
        SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.04f, 0.07f, 0.09f, 0.88f)).Padding(FMargin(10.f, 5.f))
        [
            SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(FLinearColor(0.88f, 0.94f, 0.92f, 1.f)).AutoWrapText(true)
            .Text_Lambda([this]()
            {
                if (!StoryPtr.IsValid()) return FText::GetEmpty();
                const FString& Line = StoryPtr->GetTapeEditState().LiveTranscript;
                return FText::FromString(ALOC(Line.IsEmpty()
                    ? TEXT("监听字幕：0.0–8.0s 为核心事故铁证（请保留原声）；8.0–16.0s 为六名儿童实名（护童脱敏请在此段按住 1 kHz 偏磁抹音覆录）")
                    : Line));
            })
        ]
    ];

    TapeEditBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 2.f, 0.f, 4.f))
    [
        SNew(STapeWaveformEditWidget).StorySubsystem(StoryPtr)
    ];

    // v3.1: Live 1kHz Degauss Head Thermal Load Gauge (warns & trips 1.2s cutout at 100%)
    TapeEditBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 5.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 10.f, 0.f))
        [
            SNew(STextBlock).Font(MakeCJKFont(12))
            .ColorAndOpacity_Lambda([this, Red, Amber, Cyan]()
            {
                if (!StoryPtr.IsValid()) return FSlateColor(Cyan);
                const auto& St = StoryPtr->GetTapeEditState();
                if (St.OverheatLockSec > 0.f || St.DegaussHeat >= 0.80f) return FSlateColor(Red);
                return FSlateColor(St.DegaussHeat >= 0.48f ? Amber : Cyan);
            })
            .Text_Lambda([this]()
            {
                if (!StoryPtr.IsValid()) return FText::GetEmpty();
                const auto& St = StoryPtr->GetTapeEditState();
                if (St.OverheatLockSec > 0.f)
                {
                    return FText::FromString(FAftertoneLoc::Fmt(TEXT("⚠ 高频偏磁振荡线圈热保护断电（%.1fs）"), St.OverheatLockSec));
                }
                return FText::FromString(FAftertoneLoc::Fmt(TEXT("高频偏磁振荡线圈温控：%3.0f%%"), St.DegaussHeat * 100.f));
            })
        ]
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [
            SNew(SBox).HeightOverride(9.f)
            [
                SNew(SProgressBar)
                .Percent_Lambda([this]() { return StoryPtr.IsValid() ? FMath::Clamp(StoryPtr->GetTapeEditState().DegaussHeat, 0.f, 1.f) : 0.f; })
                .FillColorAndOpacity_Lambda([this, Red, Amber, Cyan]()
                {
                    if (!StoryPtr.IsValid()) return FSlateColor(Cyan);
                    const auto& St = StoryPtr->GetTapeEditState();
                    if (St.OverheatLockSec > 0.f || St.DegaussHeat >= 0.80f) return FSlateColor(Red);
                    return FSlateColor(St.DegaussHeat >= 0.48f ? Amber : Cyan);
                })
            ]
        ]
    ];

    // Zero-Wait Transport + Hold-to-Degauss Bar (07.0s child-redaction start, retry, 2x fast-forward!)
    TapeEditBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 2.f, 0.f, 6.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.12f).Padding(FMargin(0.f, 0.f, 6.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.42f, 0.34f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->TapeEditStartRedactRun(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).Justification(ETextJustify::Center).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("▶ 护童 (7.0s起)")))) ]
        ]
        + SHorizontalBox::Slot().FillWidth(1.48f).Padding(FMargin(0.f, 0.f, 6.f, 0.f))
        [
            SNew(SButton)
            .ButtonColorAndOpacity_Lambda([this]()
            {
                const bool bHeld = StoryPtr.IsValid() && StoryPtr->GetTapeEditState().bDegaussHeld;
                return bHeld ? FSlateColor(FLinearColor(0.16f, 0.56f, 0.68f, 1.f)) : FSlateColor(FLinearColor(0.46f, 0.18f, 0.16f, 1.f));
            })
            .OnPressed_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->TapeEditSetDegaussHeld(true, 2); })
            .OnReleased_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->TapeEditSetDegaussHeld(false, 2); })
            [ SNew(STextBlock).Font(MakeCJKFont(13)).Justification(ETextJustify::Center).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("● 按住 1 kHz 偏磁抹音覆录 [空格]")))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(0.f, 0.f, 6.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.22f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->TapeEditRetryChildren(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("↺ 跳回 07.0s")))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(0.f, 0.f, 6.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.12f, 0.24f, 0.28f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->TapeEditStartTransport(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Cyan).Text(FText::FromString(ALOC(TEXT("▶ 全盘复听")))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton)
            .ButtonColorAndOpacity_Lambda([this]()
            {
                const bool bFF = StoryPtr.IsValid() && StoryPtr->GetTapeEditState().bFastForward;
                return bFF ? FSlateColor(FLinearColor(0.20f, 0.44f, 0.48f, 1.f)) : FSlateColor(FLinearColor(0.14f, 0.18f, 0.20f, 1.f));
            })
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->TapeEditToggleFastForward(); return FReply::Handled(); })
            [
                SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(FLinearColor::White)
                .Text_Lambda([this]()
                {
                    const bool bFF = StoryPtr.IsValid() && StoryPtr->GetTapeEditState().bFastForward;
                    return FText::FromString(ALOC(bFF ? TEXT("» 2× 快进中") : TEXT("» 2× 快进")));
                })
            ]
        ]
    ];

    static const TCHAR* Labels[6] = {
        TEXT("[1] 0.0-2.7s\n假报零"),
        TEXT("[2] 2.7-5.3s\n搜救掉头"),
        TEXT("[3] 5.3-8.0s\n铜盘齿痕"),
        TEXT("[4] 8.0-10.7s\n小穗·小南"),
        TEXT("[5] 10.7-13.3s\n晏晏·豆子"),
        TEXT("[6] 13.3-16.0s\n虾米·阿照"),
    };

    // Read-only magnetic track status pills (zero idle toggle bypass; real-time 1kHz head writes these!)
    TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
    for (int32 i = 0; i < 6; ++i)
    {
        const bool bCore = (i < 3);
        Row->AddSlot().FillWidth(1.f).Padding(FMargin(i == 0 ? 0.f : 5.f, 0.f, 0.f, 0.f))
        [
            SNew(SBorder)
            .BorderImage(WhiteBrush)
            .BorderBackgroundColor_Lambda([this, i, bCore]()
            {
                const bool bRed = StoryPtr.IsValid() && ((StoryPtr->GetTapeEditState().RedactMask & (1 << i)) != 0);
                if (bCore && bRed) return FSlateColor(FLinearColor(0.55f, 0.12f, 0.10f, 0.95f));
                return bRed ? FSlateColor(FLinearColor(0.12f, 0.34f, 0.42f, 0.92f)) : FSlateColor(FLinearColor(0.06f, 0.10f, 0.13f, 0.88f));
            })
            .Padding(FMargin(5.f, 4.f))
            [
                SNew(STextBlock).Font(MakeCJKFont(10)).Justification(ETextJustify::Center)
                .ColorAndOpacity_Lambda([this, i, bCore, Cyan, Amber, Green, Red]()
                {
                    const bool bRed = StoryPtr.IsValid() && ((StoryPtr->GetTapeEditState().RedactMask & (1 << i)) != 0);
                    if (bCore && bRed) return FSlateColor(Red);
                    return FSlateColor(bRed ? Cyan : (bCore ? Amber : Green));
                })
                .Text_Lambda([this, i]()
                {
                    const bool bRed = StoryPtr.IsValid() && ((StoryPtr->GetTapeEditState().RedactMask & (1 << i)) != 0);
                    return FText::FromString(FString::Printf(TEXT("%s\n%s"), *ALOC(Labels[i]), *ALOC(bRed ? TEXT("✓ 1kHz偏磁覆录") : TEXT("● 原声保留"))));
                })
            ]
        ];
    }
    TapeEditBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 2.f, 0.f, 6.f)) [ Row ];

    TapeEditBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 2.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.35f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
        [
            SNew(SButton)
            .IsEnabled_Lambda([this]()
            {
                if (!StoryPtr.IsValid()) return false;
                const auto& St = StoryPtr->GetTapeEditState();
                const bool bCoreOk = (St.RedactMask & 0x07) == 0;
                const int32 KidBits = (St.RedactMask >> 3) & 0x07;
                return !St.bTransportPlaying && St.bTransportFinished && bCoreOk && (KidBits == 0 || KidBits == 0x07);
            })
            .ButtonColorAndOpacity_Lambda([this]()
            {
                if (!StoryPtr.IsValid()) return FSlateColor(FLinearColor(0.18f, 0.20f, 0.22f, 1.f));
                const auto& St = StoryPtr->GetTapeEditState();
                const bool bCoreOk = (St.RedactMask & 0x07) == 0;
                const int32 KidBits = (St.RedactMask >> 3) & 0x07;
                const bool bReady = !St.bTransportPlaying && St.bTransportFinished && bCoreOk && (KidBits == 0 || KidBits == 0x07);
                return bReady ? FSlateColor(FLinearColor(0.14f, 0.50f, 0.36f, 1.f)) : FSlateColor(FLinearColor(0.18f, 0.20f, 0.22f, 1.f));
            })
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->TapeEditCommit(); return FReply::Handled(); })
            [
                SNew(STextBlock).Font(MakeCJKFont(14)).Justification(ETextJustify::Center).ColorAndOpacity(FLinearColor::White)
                .Text_Lambda([this]()
                {
                    if (!StoryPtr.IsValid()) return FText::GetEmpty();
                    const auto& St = StoryPtr->GetTapeEditState();
                    const bool bCoreOk = (St.RedactMask & 0x07) == 0;
                    const int32 KidBits = (St.RedactMask >> 3) & 0x07;
                    return FText::FromString(ALOC((KidBits == 0x07 && bCoreOk)
                        ? TEXT("▶ 校验 00:17 铁证 · 封装［脱敏护童复录带］")
                        : TEXT("▶ 校验 00:17 铁证 · 封装［当前复录带］")));
                })
            ]
        ]
        + SHorizontalBox::Slot().FillWidth(0.95f)
        [
            SNew(SButton)
            .IsEnabled_Lambda([this]() { return StoryPtr.IsValid() && !StoryPtr->GetTapeEditState().bTransportPlaying; })
            .ButtonColorAndOpacity(FLinearColor(0.24f, 0.26f, 0.14f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->TapeEditCommitIntactFast(); return FReply::Handled(); })
            [
                SNew(STextBlock).Font(MakeCJKFont(13)).Justification(ETextJustify::Center).ColorAndOpacity(Amber)
                .Text(FText::FromString(ALOC(TEXT("✓ 保留实名 · 直接封装完整原档"))))
            ]
        ]
    ];

    TapeEditBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 8.f, 0.f, 0.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [
            SNew(STextBlock).Font(MakeCJKFont(13)).AutoWrapText(true)
            .ColorAndOpacity_Lambda([this, Red]()
            {
                return (StoryPtr.IsValid() && StoryPtr->GetTapeEditState().bWarn)
                    ? FSlateColor(Red) : FSlateColor(FLinearColor(0.88f, 0.90f, 0.89f, 1.f));
            })
            .Text_Lambda([this]()
            {
                return StoryPtr.IsValid() ? FText::FromString(ALOC(StoryPtr->GetTapeEditState().StatusText)) : FText::GetEmpty();
            })
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(12.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->TapeEditHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("操作说明")))) ]
        ]
    ];
}

void SAftertoneHUD::RebuildOrbitDockPanel()
{
    if (!OrbitDockBodyBox.IsValid() || !StoryPtr.IsValid()) return;
    OrbitDockBodyBox->ClearChildren();
    const FAftertoneOrbitDockState& D = StoryPtr->GetOrbitDockState();
    if (!D.bOpen) return;

    const FLinearColor Cyan(0.36f, 0.90f, 0.98f, 1.f);
    const FLinearColor Green(0.30f, 0.98f, 0.68f, 1.f);
    const FLinearColor Amber(0.96f, 0.76f, 0.28f, 1.f);
    const FLinearColor Red(0.96f, 0.30f, 0.22f, 1.f);

    OrbitDockBodyBox->AddSlot().AutoHeight()
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 12.f, 0.f)).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(Cyan).AutoWrapText(true).WrapTextAt(710.f).Text(FText::FromString(ALOC(TEXT("塔台导引 // CX-NAV  近距 LVLH 轨道交会指挥台（观察上方 270° 窗外潮汛号）")))) ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->CloseOrbitDockConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("离开 [Esc]")))) ]
        ]
    ];

    OrbitDockBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f))
    [
        SNew(STextBlock).Font(MakeCJKFont(13)).AutoWrapText(true).WrapTextAt(790.f)
        .ColorAndOpacity_Lambda([this, Green, Amber]()
        {
            return (StoryPtr.IsValid() && StoryPtr->GetOrbitDockState().bOrbitSynced) ? FSlateColor(Green) : FSlateColor(Amber);
        })
        .Text_Lambda([this]()
        {
            if (!StoryPtr.IsValid()) return FText::GetEmpty();
            const auto& St = StoryPtr->GetOrbitDockState();
            return FText::FromString(FAftertoneLoc::Fmt(TEXT("LVLH 径向偏移 Δr：%+.0f m ｜ 沿轨相对距离 Δx：%+.0f m ｜ 相对速度：%+.2f m/s（×250 推演）｜ 逼近：%.0f%%"),
                St.GetRadialOffsetMeters(), St.GetAlongTrackMeters(), St.GetRelativeVelocityMps(), St.ApproachProgress * 100.f));
        })
    ];

    OrbitDockBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 2.f, 0.f, 8.f))
    [
        SNew(SOrbitDockWidget).StorySubsystem(StoryPtr)
    ];

    OrbitDockBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.05f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.12f, 0.30f, 0.42f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->OrbitDockRetrograde(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).Justification(ETextJustify::Center).ColorAndOpacity(Cyan).Text(FText::FromString(ALOC(TEXT("▼ 逆轨 (-400m 提速)")))) ]
        ]
        + SHorizontalBox::Slot().FillWidth(1.05f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.32f, 0.24f, 0.12f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->OrbitDockPrograde(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).Justification(ETextJustify::Center).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("▲ 顺轨 (+400m 减速)")))) ]
        ]
        + SHorizontalBox::Slot().FillWidth(0.95f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.32f, 0.30f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->OrbitDockFineTrim(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).Justification(ETextJustify::Center).ColorAndOpacity(Green).Text(FText::FromString(ALOC(TEXT("◎ RCS 圆化定轨")))) ]
        ]
        + SHorizontalBox::Slot().FillWidth(1.05f)
        [
            SNew(SButton)
            .ButtonColorAndOpacity_Lambda([this]()
            {
                const bool bSynced = StoryPtr.IsValid() && StoryPtr->GetOrbitDockState().bOrbitSynced;
                return bSynced ? FSlateColor(FLinearColor(0.14f, 0.50f, 0.36f, 1.f)) : FSlateColor(FLinearColor(0.14f, 0.18f, 0.20f, 1.f));
            })
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->OrbitDockConfirmLock(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).Justification(ETextJustify::Center).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("✓ 锁定靠泊轨道")))) ]
        ]
    ];

    OrbitDockBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 0.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [
            SNew(STextBlock).Font(MakeCJKFont(12)).AutoWrapText(true).WrapTextAt(680.f)
            .ColorAndOpacity_Lambda([this, Red]()
            {
                return (StoryPtr.IsValid() && StoryPtr->GetOrbitDockState().bWarn)
                    ? FSlateColor(Red) : FSlateColor(FLinearColor(0.88f, 0.90f, 0.89f, 1.f));
            })
            .Text_Lambda([this]()
            {
                return StoryPtr.IsValid() ? FText::FromString(ALOC(StoryPtr->GetOrbitDockState().StatusText)) : FText::GetEmpty();
            })
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(12.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->OrbitDockHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("轨道原理")))) ]
        ]
    ];
}

void SAftertoneHUD::RebuildDeductionPanel()
{
    if (!DeductionBodyBox.IsValid() || !StoryPtr.IsValid()) return;
    DeductionBodyBox->ClearChildren();
    const FAftertoneDeductionState& D = StoryPtr->GetDeductionState();
    if (!D.bOpen) return;

    const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush("WhiteBrush");
    const FLinearColor Amber(0.96f, 0.78f, 0.32f, 1.f);
    const FLinearColor Teal(0.32f, 0.92f, 0.82f, 1.f);
    const FLinearColor Green(0.30f, 0.98f, 0.68f, 1.f);
    const FLinearColor Red(0.96f, 0.30f, 0.22f, 1.f);

    static const TCHAR* KidNames[6] = { TEXT("小穗 24kg"), TEXT("小南 22kg"), TEXT("晏晏 19kg"), TEXT("豆子 17kg"), TEXT("虾米 15kg"), TEXT("阿照 13kg") };
    static const TCHAR* ShortNames[6] = { TEXT("小穗"), TEXT("小南"), TEXT("晏晏"), TEXT("豆子"), TEXT("虾米"), TEXT("阿照") };
    static const TCHAR* GrpNames[3] = { TEXT("气囊 A"), TEXT("气囊 B"), TEXT("牵手组") };

    DeductionBodyBox->AddSlot().AutoHeight()
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f)).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("NUR-07 · 苗圃配重编组")))) ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .ContentPadding(FMargin(8.f, 4.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->CloseDeductionConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(11)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("回房点名 [Esc]")))) ]
        ]
    ];

    DeductionBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 4.f))
    [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Teal).AutoWrapText(true).Text(FText::FromString(ALOC(TEXT("一、体征点名（走近孩子按 [E] 唤名自动同步，亦可点击切换）：")))) ];

    static const TCHAR* Prompts[3] = {
        TEXT("姜黄长袖 · 最高大姐头 128cm"),
        TEXT("草绿卫衣 + 砖红帽 115cm"),
        TEXT("蓝白条纹 + 偏左走 104cm")
    };
    static const int32 ExpectedAns[3] = { 0, 3, 5 };
    for (int32 q = 0; q < 3; ++q)
    {
        const int32 Ans = D.IdAnswers.IsValidIndex(q) ? FMath::Clamp(D.IdAnswers[q], 0, 5) : 0;
        const int32 ChildIdx = ExpectedAns[q];
        const bool bFieldTagged = (StoryPtr->GetDeductionFieldCallName(ChildIdx) == Ans);
        DeductionBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 2.f))
        [
            SNew(SButton)
            .ButtonColorAndOpacity(bFieldTagged ? FLinearColor(0.08f, 0.24f, 0.22f, 1.f) : FLinearColor(0.08f, 0.14f, 0.18f, 1.f))
            .ContentPadding(FMargin(8.f, 5.f))
            .OnClicked_Lambda([this, q]() { if (StoryPtr.IsValid()) StoryPtr->DeductionCycleId(q); return FReply::Handled(); })
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
                [ SNew(STextBlock).Font(MakeCJKFont(11)).ColorAndOpacity(FLinearColor(0.84f, 0.90f, 0.90f, 1.f)).AutoWrapText(true).Text(FText::FromString(ALOC(Prompts[q]))) ]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(bFieldTagged ? Green : Amber).Text(FText::FromString(FString::Printf(TEXT("▶ %s ⇄"), *ALOC(ShortNames[Ans])))) ]
            ]
        ];
    }

    const int32 W0 = StoryPtr->GetDeductionGroupWeight(0);
    const int32 W1 = StoryPtr->GetDeductionGroupWeight(1);
    const int32 W2 = StoryPtr->GetDeductionGroupWeight(2);
    DeductionBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 8.f, 0.f, 4.f))
    [
        SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.04f, 0.08f, 0.10f, 0.92f)).Padding(FMargin(8.f, 6.f))
        [
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()
            [ SNew(STextBlock).Font(MakeCJKFont(11)).ColorAndOpacity(Teal).AutoWrapText(true).Text(FText::FromString(ALOC(TEXT("二、三组限重 ≤45kg（内圈豆子/虾米/阿照须进气囊 A/B，阿照不独留）：")))) ]
            + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 0.f))
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1.f)
                [ SNew(STextBlock).Font(MakeCJKFont(12)).Justification(ETextJustify::Center).ColorAndOpacity(W0 <= 45 ? Green : Red).Text(FText::FromString(FAftertoneLoc::Fmt(TEXT("气囊A %d/45"), W0))) ]
                + SHorizontalBox::Slot().FillWidth(1.f)
                [ SNew(STextBlock).Font(MakeCJKFont(12)).Justification(ETextJustify::Center).ColorAndOpacity(W1 <= 45 ? Green : Red).Text(FText::FromString(FAftertoneLoc::Fmt(TEXT("气囊B %d/45"), W1))) ]
                + SHorizontalBox::Slot().FillWidth(1.f)
                [ SNew(STextBlock).Font(MakeCJKFont(12)).Justification(ETextJustify::Center).ColorAndOpacity(W2 <= 45 ? Green : Red).Text(FText::FromString(FAftertoneLoc::Fmt(TEXT("牵手 %d/45"), W2))) ]
            ]
        ]
    ];

    // Compact 2 rows x 3 cols grid (zero clipping at 420px width!)
    for (int32 r = 0; r < 2; ++r)
    {
        TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
        for (int32 c = 0; c < 3; ++c)
        {
            const int32 i = r * 3 + c;
            const int32 G = D.KidGroups.IsValidIndex(i) ? FMath::Clamp(D.KidGroups[i], 0, 2) : 0;
            const FLinearColor Col = (G == 0) ? FLinearColor(0.12f, 0.30f, 0.36f, 1.f) : ((G == 1) ? FLinearColor(0.28f, 0.24f, 0.12f, 1.f) : FLinearColor(0.14f, 0.32f, 0.22f, 1.f));
            Row->AddSlot().FillWidth(1.f).Padding(FMargin(c == 0 ? 0.f : 5.f, 0.f, 0.f, 0.f))
            [
                SNew(SButton).ButtonColorAndOpacity(Col)
                .ContentPadding(FMargin(4.f, 5.f))
                .OnClicked_Lambda([this, i]() { if (StoryPtr.IsValid()) StoryPtr->DeductionCycleKidGroup(i); return FReply::Handled(); })
                [
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
                    [ SNew(STextBlock).Font(MakeCJKFont(11)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(KidNames[i]))) ]
                    + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 2.f, 0.f, 0.f))
                    [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(FString::Printf(TEXT("%s%s"), (i >= 3) ? TEXT("★") : TEXT(""), *ALOC(GrpNames[G])))) ]
                ]
            ];
        }
        DeductionBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 3.f)) [ Row ];
    }

    DeductionBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 8.f, 0.f, 4.f))
    [
        SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.48f, 0.36f, 1.f))
        .ContentPadding(FMargin(8.f, 7.f))
        .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->DeductionSubmitVerify(); return FReply::Handled(); })
        [ SNew(STextBlock).Font(MakeCJKFont(13)).Justification(ETextJustify::Center).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("▶ 整批核验 · 护送六名儿童撤离")))) ]
    ];

    DeductionBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 0.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(11)).ColorAndOpacity(D.bWarn ? Red : FLinearColor(0.86f, 0.90f, 0.89f, 1.f)).AutoWrapText(true).Text(FText::FromString(ALOC(D.StatusText))) ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(8.f, 0.f, 0.f, 0.f)).VAlign(VAlign_Center)
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .ContentPadding(FMargin(6.f, 4.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->DeductionHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(11)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("提示")))) ]
        ]
    ];
}

void SAftertoneHUD::RebuildMorseLampPanel()
{
    if (!MorseLampBodyBox.IsValid() || !StoryPtr.IsValid()) return;
    const FAftertoneMorseLampState& M = StoryPtr->GetMorseLampState();
    if (!M.bOpen)
    {
        if (bMorsePanelBuilt || MorseLampBodyBox->GetChildren()->Num() > 0)
        {
            bMorsePanelBuilt = false;
            LastMorseInputCode.Empty();
            MorseLampStripSlot.Reset();
            MorseLampBodyBox->ClearChildren();
        }
        return;
    }

    const FLinearColor Brass(0.96f, 0.78f, 0.34f, 1.f);
    const FLinearColor Green(0.30f, 0.98f, 0.68f, 1.f);
    const FLinearColor Red(0.96f, 0.30f, 0.22f, 1.f);

    if (bMorsePanelBuilt)
    {
        // Keep hold-to-flash button widget alive so Slate mouse capture never drops mid-flash!
        if (MorseLampStripSlot.IsValid() && LastMorseInputCode != M.InputCode)
        {
            MorseLampStripSlot->SetContent(BuildMorseStrip(M.InputCode, Brass));
            LastMorseInputCode = M.InputCode;
        }
        return;
    }

    bMorsePanelBuilt = true;
    LastMorseInputCode = M.InputCode;
    MorseLampStripSlot.Reset();
    MorseLampBodyBox->ClearChildren();

    MorseLampBodyBox->AddSlot().AutoHeight()
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 12.f, 0.f)).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(Brass).AutoWrapText(true).Text(FText::FromString(ALOC(TEXT("270° 落地窗 // 黄铜光信号灯 · 亲手向窗外潮汛号打摩斯应答")))) ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->CloseMorseLampConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("离开 [Esc]")))) ]
        ]
    ];

    MorseLampBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 14.f, 0.f))
        [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Green).Text(FText::FromString(ALOC(TEXT("已发灯码（3 拍）：")))) ]
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [ SAssignNew(MorseLampStripSlot, SBox) [ BuildMorseStrip(M.InputCode, Brass) ] ]
    ];

    MorseLampBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 2.f, 0.f, 8.f))
    [
        SNew(SBox).HeightOverride(12.f)
        [
            SNew(SProgressBar)
            .Percent_Lambda([this]() { return StoryPtr.IsValid() ? FMath::Clamp(StoryPtr->GetMorseLampState().HoldSec / 0.65f, 0.f, 1.f) : 0.f; })
            .FillColorAndOpacity_Lambda([this]() { return (StoryPtr.IsValid() && StoryPtr->GetMorseLampState().HoldSec >= 0.35f) ? FLinearColor(0.98f, 0.78f, 0.28f, 1.f) : FLinearColor(0.32f, 0.96f, 0.88f, 1.f); })
        ]
    ];

    MorseLampBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(2.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
        [
            SNew(SButton)
            .ButtonColorAndOpacity_Lambda([this]()
            {
                const bool bHeld = StoryPtr.IsValid() && StoryPtr->GetMorseLampState().bHoldingShutter;
                return bHeld ? FSlateColor(FLinearColor(0.54f, 0.42f, 0.16f, 1.f)) : FSlateColor(FLinearColor(0.34f, 0.28f, 0.12f, 1.f));
            })
            .OnPressed_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->MorseLampPress(2); })
            .OnReleased_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->MorseLampRelease(2); })
            [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(Brass).Text(FText::FromString(ALOC(TEXT("● 按住打灯或按住 [空格]（短闪 <0.35s / 长闪 ≥0.35s）")))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.22f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->MorseLampClear(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("清空")))) ]
        ]
    ];

    MorseLampBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 0.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [
            SNew(STextBlock).Font(MakeCJKFont(12)).AutoWrapText(true)
            .ColorAndOpacity_Lambda([this, Red]()
            {
                return (StoryPtr.IsValid() && StoryPtr->GetMorseLampState().bWarn)
                    ? FSlateColor(Red) : FSlateColor(FLinearColor(0.88f, 0.90f, 0.89f, 1.f));
            })
            .Text_Lambda([this]()
            {
                return StoryPtr.IsValid() ? FText::FromString(ALOC(StoryPtr->GetMorseLampState().StatusText)) : FText::GetEmpty();
            })
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(12.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->MorseLampHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Brass).Text(FText::FromString(ALOC(TEXT("摩斯参考")))) ]
        ]
    ];
}

TSharedRef<SWidget> SAftertoneHUD::BuildEndingsGalleryStrip() const
{
    const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush("WhiteBrush");
    struct FEndDef { const TCHAR* Id; const TCHAR* Title; };
    static const FEndDef All7[7] = {
        { TEXT("allhands"), TEXT("八个签名") },
        { TEXT("lifeline"), TEXT("手掌的温度") },
        { TEXT("nursery"), TEXT("六把小椅子") },
        { TEXT("public"), TEXT("一段不可撤回的录音") },
        { TEXT("redacted"), TEXT("不公开的姓名") },
        { TEXT("ferrynursery"), TEXT("坐标里的春天") },
        { TEXT("ferrywell"), TEXT("黑水上方的灯") }
    };
    const TSet<FName> Unlocked = StoryPtr.IsValid() ? StoryPtr->GetUnlockedEndings() : TSet<FName>();
    int32 Count = 0;
    for (const FEndDef& D : All7) if (Unlocked.Contains(FName(D.Id))) ++Count;

    TSharedRef<SHorizontalBox> Row1 = SNew(SHorizontalBox);
    TSharedRef<SHorizontalBox> Row2 = SNew(SHorizontalBox);
    for (int32 i = 0; i < 7; ++i)
    {
        const bool bGot = Unlocked.Contains(FName(All7[i].Id));
        TSharedRef<SHorizontalBox>& TargetRow = (i < 3) ? Row1 : Row2;
        TargetRow->AddSlot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 6.f, 0.f))
        [
            SNew(SBorder).BorderImage(WhiteBrush)
            .BorderBackgroundColor(bGot ? FLinearColor(0.10f, 0.28f, 0.24f, 1.f) : FLinearColor(0.05f, 0.08f, 0.09f, 1.f))
            .Padding(FMargin(8.f, 5.f))
            [
                SNew(STextBlock).Font(MakeCJKFont(FAftertoneLoc::IsEnglish() ? 10 : 11)).AutoWrapText(true).WrapTextAt(185.f)
                .ColorAndOpacity(bGot ? FLinearColor(0.96f, 0.84f, 0.44f, 1.f) : FLinearColor(0.45f, 0.52f, 0.54f, 1.f))
                .Text(FText::FromString(bGot ? FString::Printf(TEXT("★ %s"), *ALOC(All7[i].Title)) : FAftertoneLoc::Fmt(TEXT("○ 未解锁（%02d）"), i + 1)))
            ]
        ];
    }

    return SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.05f, 0.09f, 0.11f, 0.96f)).Padding(FMargin(14.f, 10.f))
    [
        SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 6.f))
        [
            SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(FLinearColor(0.36f, 0.88f, 0.80f, 1.f))
            .Text(FText::FromString(FAftertoneLoc::Fmt(TEXT("七重归港结局档案收集进度： %d / 7 （跨周目永久保存）"), Count)))
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 5.f)) [ Row1 ]
        + SVerticalBox::Slot().AutoHeight() [ Row2 ]
    ];
}

FVector2D SAftertoneHUD::ComputeAdaptiveCinemaBoxSize(bool bForEndingFilm) const
{
    FVector2D LogicSize = GetCachedGeometry().GetLocalSize();
    if ((LogicSize.X < 100.f || LogicSize.Y < 100.f) && GEngine && GEngine->GameViewport)
    {
        FVector2D PixSize(1280.f, 720.f);
        GEngine->GameViewport->GetViewportSize(PixSize);
        const float DpiScale = FMath::Max(1.f, GEngine->GameViewport->GetDPIScale());
        if (PixSize.X >= 320.f && PixSize.Y >= 240.f)
        {
            LogicSize = PixSize / DpiScale;
        }
    }
    if (LogicSize.X < 100.f || LogicSize.Y < 100.f)
    {
        LogicSize = FVector2D(1280.f, 720.f);
    }

    // Reserve outer border padding (48px) + footer caption/epilogue + skip button + safety margin
    // so 1280x720 and 1920x1080 @ 150% DPI (1280x720 logical) stay strictly 0 OOB / 0 overlap,
    // while >= 1600x900 cleanly maintains 1024x576!
    const float ReserveH = bForEndingFilm ? 234.f : 156.f;
    const float MaxH = (LogicSize.Y < 840.f && !bForEndingFilm) ? 540.f : 576.f;
    const float AvailH = FMath::Clamp(LogicSize.Y - ReserveH, 360.f, MaxH);
    const float AvailW = FMath::Clamp(LogicSize.X - 96.f, 640.f, 1024.f);
    const float H = FMath::FloorToFloat(FMath::Min(AvailH, AvailW * 9.f / 16.f));
    const float W = FMath::RoundToFloat(H * 16.f / 9.f);
    return FVector2D(W, H);
}

TSharedRef<SWidget> SAftertoneHUD::BuildCinemaViewportWidget(float Width, float Height)
{
    const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush("WhiteBrush");
    const float SubWrapWidth = FMath::Max(520.f, Width - 120.f);

    // P1-6: Guard EN cinema subtitles & title cards against raw CJK fallback if any translation key is ever missing.
    auto ResolveCinemaTextSafe = [](const FString& ZhKey) -> FString
    {
        if (ZhKey.IsEmpty()) return FString();
        const FString Localized = ALOC(ZhKey);
        if (FAftertoneLoc::IsEnglish() && FAftertoneLoc::ContainsCjk(Localized) && !FAftertoneLoc::IsAllowedCjkInEnglishMode(Localized))
        {
            UE_LOG(LogTemp, Error, TEXT("[AftertoneLoc] Missing EN cinema translation for key '%s'; suppressing raw CJK fallback."), *ZhKey.Left(64));
            return FString();
        }
        return Localized;
    };

    return SAssignNew(CinemaVideoBoxWidget, SBox).WidthOverride(Width).HeightOverride(Height)
    [
        SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor::Black).Padding(FMargin(2.f))
        [
            SNew(SOverlay)
            + SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Fill)
            [
                SNew(SImage).Image(&EndingVideoBrush)
            ]
            // Live Bilingual Cinema Title Card (rendered cleanly over dark end-plate with zero hardcoded language bake!)
            + SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Fill)
            [
                SAssignNew(CinemaTitleCardWidget, SBorder)
                .BorderImage(WhiteBrush)
                .BorderBackgroundColor_Lambda([this]()
                {
                    if (!CharacterPtr.IsValid()) return FLinearColor(0.f, 0.f, 0.f, 0.f);
                    FAftertoneCinemaTitleCard TC;
                    float Alpha = 0.f;
                    if (FAftertoneLoc::GetActiveCinemaTitleCard(CharacterPtr->GetActiveCinemaFilmId(), CharacterPtr->GetActiveCinemaPlaybackTimeSec(), TC, Alpha))
                    {
                        return FLinearColor(0.015f, 0.032f, 0.045f, 0.92f * Alpha);
                    }
                    return FLinearColor(0.f, 0.f, 0.f, 0.f);
                })
                .Visibility_Lambda([this]()
                {
                    if (!CharacterPtr.IsValid()) return EVisibility::Collapsed;
                    FAftertoneCinemaTitleCard TC;
                    float Alpha = 0.f;
                    return (FAftertoneLoc::GetActiveCinemaTitleCard(CharacterPtr->GetActiveCinemaFilmId(), CharacterPtr->GetActiveCinemaPlaybackTimeSec(), TC, Alpha) && Alpha > 0.02f)
                        ? EVisibility::Visible : EVisibility::Collapsed;
                })
                .HAlign(HAlign_Center)
                .VAlign(VAlign_Center)
                .Padding(FMargin(48.f, 24.f))
                [
                    SNew(SBox).WidthOverride(SubWrapWidth)
                    [
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Fill).Padding(FMargin(0.f, 0.f, 0.f, 14.f))
                        [
                            SAssignNew(CinemaTitleKickerWidget, STextBlock)
                            .Font(MakeDisplayFont(15))
                            .ColorAndOpacity_Lambda([this]()
                            {
                                FAftertoneCinemaTitleCard TC;
                                float Alpha = 1.f;
                                if (CharacterPtr.IsValid())
                                {
                                    FAftertoneLoc::GetActiveCinemaTitleCard(CharacterPtr->GetActiveCinemaFilmId(), CharacterPtr->GetActiveCinemaPlaybackTimeSec(), TC, Alpha);
                                }
                                return FSlateColor(FLinearColor(0.45f, 0.88f, 0.84f, Alpha));
                            })
                            .Justification(ETextJustify::Center)
                            .AutoWrapText(true)
                            .WrapTextAt(SubWrapWidth)
                            .Text_Lambda([this, ResolveCinemaTextSafe]()
                            {
                                if (!CharacterPtr.IsValid()) return FText::GetEmpty();
                                FAftertoneCinemaTitleCard TC;
                                float Alpha = 0.f;
                                if (FAftertoneLoc::GetActiveCinemaTitleCard(CharacterPtr->GetActiveCinemaFilmId(), CharacterPtr->GetActiveCinemaPlaybackTimeSec(), TC, Alpha))
                                {
                                    return FText::FromString(ResolveCinemaTextSafe(TC.Kicker));
                                }
                                return FText::GetEmpty();
                            })
                        ]
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 0.f, 0.f, 18.f))
                        [
                            SNew(SBox).WidthOverride(260.f).HeightOverride(2.f)
                            [
                                SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.30f, 0.78f, 0.75f, 0.85f))
                            ]
                        ]
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Fill).Padding(FMargin(0.f, 0.f, 0.f, 16.f))
                        [
                            SAssignNew(CinemaTitleMainWidget, STextBlock)
                            .Font_Lambda([this]() { return MakeCJKFont(FAftertoneLoc::IsEnglish() ? 32 : 38); })
                            .ColorAndOpacity_Lambda([this]()
                            {
                                FAftertoneCinemaTitleCard TC;
                                float Alpha = 1.f;
                                if (CharacterPtr.IsValid())
                                {
                                    FAftertoneLoc::GetActiveCinemaTitleCard(CharacterPtr->GetActiveCinemaFilmId(), CharacterPtr->GetActiveCinemaPlaybackTimeSec(), TC, Alpha);
                                }
                                return FSlateColor(FLinearColor(0.96f, 0.97f, 0.96f, Alpha));
                            })
                            .Justification(ETextJustify::Center)
                            .AutoWrapText(true)
                            .WrapTextAt(SubWrapWidth)
                            .Text_Lambda([this, ResolveCinemaTextSafe]()
                            {
                                if (!CharacterPtr.IsValid()) return FText::GetEmpty();
                                FAftertoneCinemaTitleCard TC;
                                float Alpha = 0.f;
                                if (FAftertoneLoc::GetActiveCinemaTitleCard(CharacterPtr->GetActiveCinemaFilmId(), CharacterPtr->GetActiveCinemaPlaybackTimeSec(), TC, Alpha))
                                {
                                    return FText::FromString(ResolveCinemaTextSafe(TC.MainTitle));
                                }
                                return FText::GetEmpty();
                            })
                        ]
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Fill)
                        [
                            SAssignNew(CinemaTitleSubWidget, STextBlock)
                            .Font_Lambda([this]() { return MakeSubtitleFont(16); })
                            .ColorAndOpacity_Lambda([this]()
                            {
                                FAftertoneCinemaTitleCard TC;
                                float Alpha = 1.f;
                                if (CharacterPtr.IsValid())
                                {
                                    FAftertoneLoc::GetActiveCinemaTitleCard(CharacterPtr->GetActiveCinemaFilmId(), CharacterPtr->GetActiveCinemaPlaybackTimeSec(), TC, Alpha);
                                }
                                return FSlateColor(FLinearColor(0.93f, 0.77f, 0.40f, Alpha));
                            })
                            .Justification(ETextJustify::Center)
                            .AutoWrapText(true)
                            .WrapTextAt(SubWrapWidth)
                            .Text_Lambda([this, ResolveCinemaTextSafe]()
                            {
                                if (!CharacterPtr.IsValid()) return FText::GetEmpty();
                                FAftertoneCinemaTitleCard TC;
                                float Alpha = 0.f;
                                if (FAftertoneLoc::GetActiveCinemaTitleCard(CharacterPtr->GetActiveCinemaFilmId(), CharacterPtr->GetActiveCinemaPlaybackTimeSec(), TC, Alpha))
                                {
                                    return FText::FromString(ResolveCinemaTextSafe(TC.Subtitle));
                                }
                                return FText::GetEmpty();
                            })
                        ]
                    ]
                ]
            ]
            // Live Bilingual Cinema Subtitles (synced to MediaPlayer->GetTime() + monotonic fallback; scales live with SubtitleScale!)
            + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(FMargin(32.f, 0.f, 32.f, 20.f))
            [
                SAssignNew(CinemaSubtitleCardWidget, SBorder)
                .BorderImage(WhiteBrush)
                .BorderBackgroundColor(FLinearColor(0.015f, 0.030f, 0.045f, 0.82f))
                .Padding(FMargin(22.f, 10.f))
                .Visibility_Lambda([this, ResolveCinemaTextSafe]()
                {
                    if (!CharacterPtr.IsValid()) return EVisibility::Collapsed;
                    FAftertoneCinemaSubtitleCue Cue;
                    if (!FAftertoneLoc::GetActiveCinemaSubtitle(CharacterPtr->GetActiveCinemaFilmId(), CharacterPtr->GetActiveCinemaPlaybackTimeSec(), Cue))
                    {
                        return EVisibility::Collapsed;
                    }
                    return ResolveCinemaTextSafe(Cue.Text).IsEmpty() ? EVisibility::Collapsed : EVisibility::Visible;
                })
                [
                    SNew(STextBlock)
                    .Font_Lambda([this]() { return MakeSubtitleFont(17); })
                    .ColorAndOpacity_Lambda([this]()
                    {
                        if (!CharacterPtr.IsValid()) return FSlateColor(FLinearColor(0.96f, 0.97f, 0.95f, 1.f));
                        FAftertoneCinemaSubtitleCue Cue;
                        if (FAftertoneLoc::GetActiveCinemaSubtitle(CharacterPtr->GetActiveCinemaFilmId(), CharacterPtr->GetActiveCinemaPlaybackTimeSec(), Cue))
                        {
                            if (Cue.Style == TEXT("radio")) return FSlateColor(FLinearColor(0.55f, 0.92f, 0.89f, 1.f));
                            if (Cue.Style == TEXT("voice")) return FSlateColor(FLinearColor(0.99f, 0.89f, 0.68f, 1.f));
                        }
                        return FSlateColor(FLinearColor(0.96f, 0.97f, 0.95f, 1.f));
                    })
                    .ShadowOffset(FVector2D(1.f, 2.f))
                    .ShadowColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.90f))
                    .Justification(ETextJustify::Center)
                    .AutoWrapText(true)
                    .WrapTextAt(SubWrapWidth - 40.f)
                    .Text_Lambda([this, ResolveCinemaTextSafe]()
                    {
                        if (!CharacterPtr.IsValid()) return FText::GetEmpty();
                        FAftertoneCinemaSubtitleCue Cue;
                        if (FAftertoneLoc::GetActiveCinemaSubtitle(CharacterPtr->GetActiveCinemaFilmId(), CharacterPtr->GetActiveCinemaPlaybackTimeSec(), Cue))
                        {
                            return FText::FromString(ResolveCinemaTextSafe(Cue.Text));
                        }
                        return FText::GetEmpty();
                    })
                ]
            ]
        ]
    ];
}

void SAftertoneHUD::RebuildEndingOverlay()
{
    if (!EndingBodyBox.IsValid() || !StoryPtr.IsValid()) return;
    const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush("WhiteBrush");
    EndingBodyBox->ClearChildren();
    const FAftertoneEndingReport& E = StoryPtr->GetEndingReport();
    if (!E.bActive) return;

    const FLinearColor Teal(0.36f, 0.88f, 0.80f, 1.f);
    const FLinearColor Amber(0.96f, 0.78f, 0.36f, 1.f);
    const FLinearColor TextPrimary(0.93f, 0.95f, 0.93f, 1.f);
    const FLinearColor TextMuted(0.68f, 0.76f, 0.76f, 1.f);

    if (E.bPlayingFilm)
    {
        if (CharacterPtr.IsValid() && CharacterPtr->GetEndingMediaTexture())
        {
            EndingVideoBrush.DrawAs = ESlateBrushDrawType::Image;
            EndingVideoBrush.ImageSize = FVector2D(1920.f, 1080.f);
            EndingVideoBrush.SetResourceObject(CharacterPtr->GetEndingMediaTexture());
        }

        const FVector2D BoxSz = ComputeAdaptiveCinemaBoxSize(true);
        const bool bCompact = (BoxSz.Y < 540.f);
        EndingBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center)
        [
            BuildCinemaViewportWidget(BoxSz.X, BoxSz.Y)
        ];

        EndingBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, bCompact ? 10.f : 14.f, 0.f, 0.f))
        [
            SNew(SBox).WidthOverride(BoxSz.X)
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
                [
                    SAssignNew(CinemaFooterTextWidget, SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
                    [ SNew(STextBlock).Font(MakeCJKFont(bCompact ? 19 : 22)).ColorAndOpacity(Amber).Text(FText::FromString(FAftertoneLoc::Fmt(TEXT("归港结局 // 《%s》"), *ALOC(E.Title)))) ]
                    + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, bCompact ? 5.f : 8.f, 0.f, bCompact ? 6.f : 10.f))
                    [ SNew(STextBlock).Font(MakeCJKFont(bCompact ? 13 : 15)).ColorAndOpacity(TextPrimary).AutoWrapText(true).WrapTextAt(FMath::Max(520.f, BoxSz.X - 48.f)).Text(FText::FromString(ALOC(E.EpilogueText))) ]
                ]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right)
                [
                    SAssignNew(CinemaSkipButtonWidget, SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.24f, 0.26f, 1.f))
                    .OnClicked_Lambda([this]()
                    {
                        if (CharacterPtr.IsValid()) CharacterPtr->SkipEndingFilm();
                        return FReply::Handled();
                    })
                    [
                        SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Teal)
                        .Text_Lambda([this]()
                        {
                            const bool bPad = CharacterPtr.IsValid() && CharacterPtr->IsGamepadActive();
                            return FText::FromString(ALOC(bPad
                                ? TEXT("跳过短片 → 查看东海回收港抵达档案 [A / Menu]")
                                : TEXT("跳过短片 → 查看东海回收港抵达档案 [Space]")));
                        })
                    ]
                ]
            ]
        ];
        return;
    }

    // Full Arrival Report Card (compact vertical padding ensures 0 OOB at both 1280x720 and 1600x900!)
    EndingBranchStripWidget.Reset();
    EndingArrivalCardWidget.Reset();
    for (int32 i = 0; i < 3; ++i) EndingBranchButtons[i].Reset();
    EndingBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center)
    [
        SAssignNew(EndingArrivalCardWidget, SBox).WidthOverride(900.f)
        [
            SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.04f, 0.08f, 0.09f, 0.96f)).Padding(FMargin(28.f, 18.f))
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()
                [
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 12.f, 0.f))
                    [
                        SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Teal).AutoWrapText(true).WrapTextAt(470.f)
                        .Text(FText::FromString(ALOC(TEXT("航行抵达档案 · ")) + ALOC(E.ArrivalTime)))
                    ]
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                    [
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(0.f, 0.f, 8.f, 0.f))
                        [
                            SNew(SBorder)
                            .Visibility(E.bFullEvidenceVerified ? EVisibility::Visible : EVisibility::Collapsed)
                            .BorderImage(WhiteBrush)
                            .BorderBackgroundColor(FLinearColor(0.32f, 0.22f, 0.06f, 1.f))
                            .Padding(FMargin(12.f, 6.f))
                            [
                                SNew(STextBlock).Font(MakeDisplayFont(14)).ColorAndOpacity(FLinearColor(1.0f, 0.84f, 0.30f, 1.f))
                                .Text(FText::FromString(ALOC(TEXT("★ 全证核验"))))
                            ]
                        ]
                        + SHorizontalBox::Slot().AutoWidth()
                        [
                            SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.10f, 0.26f, 0.24f, 1.f)).Padding(FMargin(14.f, 6.f))
                            [
                                SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(Teal)
                                .Text(FText::FromString(FAftertoneLoc::Fmt(TEXT("实到交接：%d 人"), E.RecoveredCount)))
                            ]
                        ]
                    ]
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 0.f))
                [
                    SNew(STextBlock).Font(MakeCJKFont(FAftertoneLoc::IsEnglish() ? 24 : 28)).ColorAndOpacity(Amber).AutoWrapText(true).WrapTextAt(820.f)
                    .Text(FText::FromString(FAftertoneLoc::Fmt(TEXT("《%s》"), *ALOC(E.Title))))
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 8.f, 0.f, 8.f))
                [
                    SNew(SBox).MaxDesiredHeight(248.f)
                    [
                        SNew(SScrollBox)
                        + SScrollBox::Slot().Padding(FMargin(0.f, 0.f, 0.f, 8.f))
                        [
                            SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(TextPrimary).AutoWrapText(true).WrapTextAt(810.f)
                            .Text(FText::FromString(ALOC(E.EpilogueText)))
                        ]
                        + SScrollBox::Slot().Padding(FMargin(0.f, 4.f))
                        [
                            SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.06f, 0.12f, 0.13f, 1.f)).Padding(FMargin(14.f, 10.f))
                            [
                                SNew(SVerticalBox)
                                + SVerticalBox::Slot().AutoHeight()
                                [
                                    SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Amber).AutoWrapText(true).WrapTextAt(780.f)
                                    .Text(FText::FromString(FAftertoneLoc::Fmt(TEXT("抵港名册：岑遥 [%s]   ｜   梁秋 [%s]   ｜   儿童 [%d / 6 名]   ｜   井上层轮机员 [%d / 2 名]"),
                                        *ALOC(E.bHasCen ? TEXT("已抵港") : TEXT("未抵港")),
                                        *ALOC(E.bHasLiang ? TEXT("已抵港") : TEXT("未抵港")),
                                        E.ChildrenCount, E.EngineersCount)))
                                ]
                                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 0.f))
                                [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(TextPrimary).AutoWrapText(true).WrapTextAt(780.f).Text(FText::FromString(ALOC(E.ArrivalInfo) + TEXT(" ") + ALOC(E.ArrivalAction))) ]
                                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 0.f))
                                [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(TextMuted).AutoWrapText(true).WrapTextAt(780.f).Text(FText::FromString(ALOC(TEXT("待续记：")) + ALOC(E.MissingSummary))) ]
                            ]
                        ]
                        + SScrollBox::Slot().Padding(FMargin(0.f, 4.f, 0.f, 3.f))
                        [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Teal).AutoWrapText(true).WrapTextAt(810.f).Text(FText::FromString(ALOC(TEXT("证据状态：")) + ALOC(E.EvidenceSummary))) ]
                        + SScrollBox::Slot().Padding(FMargin(0.f, 2.f, 0.f, 4.f))
                        [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Amber).AutoWrapText(true).WrapTextAt(810.f).Text(FText::FromString(ALOC(E.ChannelAftermath))) ]
                    ]
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 8.f))
                [ BuildEndingsGalleryStrip() ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 10.f))
                [ BuildTimelineBranchStrip(true) ]
                + SVerticalBox::Slot().AutoHeight()
                [
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 12.f, 0.f))
                    [
                        SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.42f, 0.36f, 1.f))
                        .OnClicked_Lambda([this]()
                        {
                            if (StoryPtr.IsValid()) StoryPtr->StartNewVoyageFromEnding();
                            return FReply::Handled();
                        })
                        [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("▶ 开启新航次（重新登站）")))) ]
                    ]
                    + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 12.f, 0.f))
                    [
                        SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.18f, 0.24f, 0.28f, 1.f))
                        .OnClicked_Lambda([this]()
                        {
                            if (CharacterPtr.IsValid()) CharacterPtr->QuickLoadFromUI();
                            return FReply::Handled();
                        })
                        [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("↺ 读取存档 [F9]（重选抉择）")))) ]
                    ]
                    + SHorizontalBox::Slot().AutoWidth()
                    [
                        SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.18f, 0.20f, 1.f))
                        .OnClicked_Lambda([this]()
                        {
                            if (CharacterPtr.IsValid()) CharacterPtr->ReturnToTitleFromUI();
                            return FReply::Handled();
                        })
                        [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(TextPrimary).Text(FText::FromString(ALOC(TEXT("« 返回主标题")))) ]
                    ]
                ]
            ]
        ]
    ];
}

void SAftertoneHUD::RebuildIntroFilmOverlay()
{
    if (!IntroBodyBox.IsValid()) return;
    IntroBodyBox->ClearChildren();
    if (!CharacterPtr.IsValid() || !CharacterPtr->IsIntroFilmPlaying()) return;

    const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush("WhiteBrush");
    const FLinearColor Teal(0.36f, 0.88f, 0.80f, 1.f);
    const FLinearColor Amber(0.96f, 0.78f, 0.36f, 1.f);
    const FLinearColor TextMuted(0.68f, 0.76f, 0.76f, 1.f);

    if (CharacterPtr->GetEndingMediaTexture())
    {
        EndingVideoBrush.DrawAs = ESlateBrushDrawType::Image;
        EndingVideoBrush.ImageSize = FVector2D(1920.f, 1080.f);
        EndingVideoBrush.SetResourceObject(CharacterPtr->GetEndingMediaTexture());
    }

    const FVector2D BoxSz = ComputeAdaptiveCinemaBoxSize(false);
    const bool bCompact = (BoxSz.Y < 560.f);
    IntroBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center)
    [
        BuildCinemaViewportWidget(BoxSz.X, BoxSz.Y)
    ];

    IntroBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, bCompact ? 12.f : 16.f, 0.f, 0.f))
    [
        SNew(SBox).WidthOverride(BoxSz.X)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 16.f, 0.f))
            [
                SAssignNew(CinemaFooterTextWidget, STextBlock).Font(MakeCJKFont(FAftertoneLoc::IsEnglish() ? 13 : (bCompact ? 14 : 15))).ColorAndOpacity(TextMuted)
                .AutoWrapText(true)
                .Text(FText::FromString(ALOC(TEXT("《余响：望潮号》 · 序幕：望潮号近地轨道封存回收工单"))))
            ]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
            [
                SAssignNew(CinemaSkipButtonWidget, SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.24f, 0.26f, 1.f))
                .OnClicked_Lambda([this]()
                {
                    if (CharacterPtr.IsValid()) CharacterPtr->SkipIntroFilm();
                    return FReply::Handled();
                })
                [
                    SNew(STextBlock).Font(MakeCJKFont(FAftertoneLoc::IsEnglish() ? 13 : 14)).ColorAndOpacity(Amber)
                    .Text_Lambda([this]()
                    {
                        const bool bPad = CharacterPtr.IsValid() && CharacterPtr->IsGamepadActive();
                        return FText::FromString(ALOC(bPad
                            ? TEXT("跳过序幕 → 登舱望潮号气闸 [A / Menu]")
                            : TEXT("跳过序幕 → 登舱望潮号气闸 [Space / Esc]")));
                    })
                ]
            ]
        ]
    ];
}

void SAftertoneHUD::RebuildTitleScreenOverlay()
{
    if (!TitleBodyBox.IsValid()) return;
    TitleBodyBox->ClearChildren();
    TitleBranchStripWidget.Reset();
    for (int32 i = 0; i < 3; ++i) TitleBranchButtons[i].Reset();
    if (!CharacterPtr.IsValid() || !CharacterPtr->IsTitleScreenActive()) return;

    const FLinearColor Teal(0.36f, 0.88f, 0.80f, 1.f);
    const FLinearColor Amber(0.96f, 0.78f, 0.36f, 1.f);
    const FLinearColor TextPrimary(0.93f, 0.95f, 0.93f, 1.f);
    const FLinearColor TextMuted(0.66f, 0.74f, 0.74f, 1.f);

    const bool bHasSave = StoryPtr.IsValid() && StoryPtr->HasSaveFileOnDisk();
    const FString SaveSummary = StoryPtr.IsValid() ? StoryPtr->GetSaveSummaryText() : ALOC(TEXT("尚无快速存档"));

    TitleBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center)
    [
        SNew(SBox).WidthOverride(860.f)
        [
            WrapGlassPanel(
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()
                [
                    SNew(STextBlock).Font(MakeMonoFont(12)).ColorAndOpacity(Teal)
                    .Text(FText::FromString(TEXT("ORBITAL STATION WANGCHAO // 420 KM LEO · 29.4°N 125.2°E")))
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 8.f, 0.f, 2.f))
                [
                    SNew(STextBlock).Font(MakeDisplayFont(38)).ColorAndOpacity(TextPrimary)
                    .Text(FText::FromString(ALOC(TEXT("余响：望潮号"))))
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 6.f))
                [
                    SNew(STextBlock).Font(MakeMonoFont(16)).ColorAndOpacity(Teal)
                    .Visibility(FAftertoneLoc::IsEnglish() ? EVisibility::Collapsed : EVisibility::Visible)
                    .Text(FText::FromString(TEXT("AFTERTONE : WANGCHAO")))
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 2.f, 0.f, 10.f))
                [
                    SNew(STextBlock).Font(MakeDisplayFont(14)).ColorAndOpacity(Amber)
                    .Text(FText::FromString(ALOC(TEXT("近地轨道封存站 · 第一人称声学调查与物理解谜叙事 · v4.0"))))
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 12.f))
                [
                    SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(TextMuted).AutoWrapText(true)
                    .Text(FText::FromString(ALOC(TEXT("“望潮号，全员撤离。”—— 三年前的报零广播仍在循环，七天前港务局签发了封存令。你独自靠泊近地轨道气闸，却听见舱壁后传来三短一长的轻敲。戴好双声道耳机，在唯一一枚主保险片烧结之前，决定把电送往哪一端。"))))
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 8.f))
                [
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 12.f, 0.f))
                    [
                        SNew(SButton)
                        .ButtonColorAndOpacity(FLinearColor(0.14f, 0.44f, 0.38f, 1.f))
                        .ContentPadding(FMargin(18.f, 14.f))
                        .OnClicked_Lambda([this]()
                        {
                            if (CharacterPtr.IsValid()) CharacterPtr->StartNewGameWithIntro();
                            return FReply::Handled();
                        })
                        [
                            SNew(SVerticalBox)
                            + SVerticalBox::Slot().AutoHeight()
                            [ SNew(STextBlock).Font(MakeCJKFont(18)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("▶ 开始新航次（播放序幕短片）")))) ]
                            + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 3.f, 0.f, 0.f))
                            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(FLinearColor(0.80f, 0.96f, 0.92f, 1.f)).AutoWrapText(true).Text(FText::FromString(ALOC(TEXT("完整体验 38 秒 1080p 有声电影序幕与望潮号全十舱室流程")))) ]
                        ]
                    ]
                    + SHorizontalBox::Slot().FillWidth(1.f)
                    [
                        SNew(SButton)
                        .IsEnabled(bHasSave)
                        .ButtonColorAndOpacity(bHasSave ? FLinearColor(0.16f, 0.28f, 0.32f, 1.f) : FLinearColor(0.08f, 0.11f, 0.12f, 0.75f))
                        .ContentPadding(FMargin(18.f, 14.f))
                        .OnClicked_Lambda([this]()
                        {
                            if (CharacterPtr.IsValid()) CharacterPtr->ContinueSavedGameFromTitle();
                            return FReply::Handled();
                        })
                        [
                            SNew(SVerticalBox)
                            + SVerticalBox::Slot().AutoHeight()
                            [ SNew(STextBlock).Font(MakeCJKFont(18)).ColorAndOpacity(bHasSave ? Amber : TextMuted).Text(FText::FromString(ALOC(TEXT("↺ 继续上次进度")))) ]
                            + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 3.f, 0.f, 0.f))
                            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(TextMuted).AutoWrapText(true).Text(FText::FromString(ALOC(SaveSummary))) ]
                        ]
                    ]
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 16.f))
                [
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 10.f, 0.f))
                    [
                        SNew(SButton)
                        .ButtonColorAndOpacity(AftertoneHudTokens::BtnSecondary)
                        .ContentPadding(FMargin(14.f, 10.f))
                        .OnClicked_Lambda([this]()
                        {
                            if (CharacterPtr.IsValid()) CharacterPtr->StartNewGameSkipIntro();
                            return FReply::Handled();
                        })
                        [ SNew(STextBlock).Font(MakeDisplayFont(13)).ColorAndOpacity(Teal).Text(FText::FromString(ALOC(TEXT("» 直接登舱气闸（跳过序幕）")))) ]
                    ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(0.f, 0.f, 10.f, 0.f))
                    [
                        SNew(SButton)
                        .ButtonColorAndOpacity(FLinearColor(0.14f, 0.24f, 0.30f, 1.f))
                        .ContentPadding(FMargin(18.f, 10.f))
                        .OnClicked_Lambda([this]()
                        {
                            if (CharacterPtr.IsValid()) CharacterPtr->OpenSettingsMenu(0);
                            return FReply::Handled();
                        })
                        [ SNew(STextBlock).Font(MakeDisplayFont(13)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("◆ 系统设置（画面 · 音频 · 操控 · 键位）")))) ]
                    ]
                    + SHorizontalBox::Slot().AutoWidth()
                    [
                        SNew(SButton)
                        .ButtonColorAndOpacity(AftertoneHudTokens::BtnDanger)
                        .ContentPadding(FMargin(18.f, 10.f))
                        .OnClicked_Lambda([this]()
                        {
                            if (CharacterPtr.IsValid()) CharacterPtr->QuitGameFromUI();
                            return FReply::Handled();
                        })
                        [ SNew(STextBlock).Font(MakeDisplayFont(13)).ColorAndOpacity(TextPrimary).Text(FText::FromString(ALOC(TEXT("✕ 退出")))) ]
                    ]
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 10.f))
                [ BuildGraphicsQualityBar() ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 8.f))
                [ BuildEndingsGalleryStrip() ]
                + SVerticalBox::Slot().AutoHeight()
                [ BuildTimelineBranchStrip(false) ],
                FLinearColor(0.014f, 0.032f, 0.042f, 0.84f), Teal, FMargin(36.f, 18.f), 10.f, 16.f)
        ]
    ];
}

TSharedRef<SWidget> SAftertoneHUD::BuildTimelineBranchStrip(bool bForEnding)
{
    if (!StoryPtr.IsValid() || StoryPtr->GetUnlockedEndings().Num() <= 0)
    {
        return SNew(SBox).Visibility(EVisibility::Collapsed);
    }

    const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush("WhiteBrush");
    const FLinearColor Teal(0.36f, 0.88f, 0.80f, 1.f);
    const FLinearColor Amber(0.96f, 0.78f, 0.36f, 1.f);
    const TWeakObjectPtr<AAftertoneClinicCharacter> WeakChar = CharacterPtr;

    struct FBranchBtnDef { const TCHAR* Id; const TCHAR* Title; const TCHAR* Sub; };
    static const FBranchBtnDef Branches[3] = {
        { TEXT("branch_act1_cell"), TEXT("潮汐大厅 · 单电芯抉择前"), TEXT("公开/私线 · A 路医疗 / B 路升降井") },
        { TEXT("branch_m3_hyd"),    TEXT("潮汐泵房 · 均压与分流阀前"), TEXT("A1 井底梁秋 / A2 苗圃（结局 1–3）") },
        { TEXT("branch_m4_mag09"),  TEXT("档案库 · MAG/09 母盘前"), TEXT("B1 公开脱敏 / B2 引航（结局 4–7）") },
    };

    TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
    for (int32 i = 0; i < 3; ++i)
    {
        const FName BId(Branches[i].Id);
        TSharedRef<SWidget> Btn = SNew(SButton)
            .ButtonColorAndOpacity(FLinearColor(0.10f, 0.22f, 0.26f, 1.f))
            .ContentPadding(FMargin(10.f, 6.f))
            .OnClicked_Lambda([WeakChar, BId]()
            {
                if (WeakChar.IsValid()) WeakChar->StartTimelineBranchFromUI(BId);
                return FReply::Handled();
            })
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()
                [ SNew(STextBlock).Font(MakeDisplayFont(12)).ColorAndOpacity(Amber).AutoWrapText(true).WrapTextAt(240.f).Text(FText::FromString(ALOC(Branches[i].Title))) ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 2.f, 0.f, 0.f))
                [ SNew(STextBlock).Font(MakeCJKFont(11)).ColorAndOpacity(FLinearColor(0.76f, 0.84f, 0.84f, 1.f)).AutoWrapText(true).WrapTextAt(240.f).Text(FText::FromString(ALOC(Branches[i].Sub))) ]
            ];
        if (bForEnding) EndingBranchButtons[i] = Btn;
        else TitleBranchButtons[i] = Btn;
        Row->AddSlot().FillWidth(1.f).Padding(FMargin(i == 0 ? 0.f : 8.f, 0.f, 0.f, 0.f))
        [
            Btn
        ];
    }

    TSharedRef<SWidget> Strip = SNew(SBorder)
        .BorderImage(WhiteBrush)
        .BorderBackgroundColor(FLinearColor(0.035f, 0.075f, 0.088f, 0.92f))
        .Padding(FMargin(12.f, 7.f))
        [
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 5.f))
            [
                SNew(STextBlock).Font(MakeDisplayFont(12)).ColorAndOpacity(Teal)
                .Text(FText::FromString(ALOC(TEXT("★ 航程回溯 · 分歧点直达（通关任意结局永久解锁，跳过前序直达关键分支）"))))
            ]
            + SVerticalBox::Slot().AutoHeight()
            [ Row ]
        ];
    if (bForEnding) EndingBranchStripWidget = Strip;
    else TitleBranchStripWidget = Strip;
    return Strip;
}

TSharedRef<SWidget> SAftertoneHUD::BuildGraphicsQualityBar()
{
    const FLinearColor Teal = AftertoneHudTokens::AccentTeal;
    const FLinearColor Amber = AftertoneHudTokens::AccentAmber;
    const FLinearColor TextMuted = AftertoneHudTokens::TextMuted;

    const int32 CurPreset = CharacterPtr.IsValid() ? CharacterPtr->GetGraphicsQualityPreset() : 2;
    static const TCHAR* Names[4] = { TEXT("低 · 流畅"), TEXT("中 · 均衡"), TEXT("高 · 推荐"), TEXT("影视 · 极致") };
    static const TCHAR* Hints[4] = {
        TEXT("关闭 Lumen · 75% TSR · 1000MB 显存池 · 发片模式"),
        TEXT("平衡 Lumen · 85% TSR · 1800MB 显存池 · 1536 VSM 页"),
        TEXT("全动态 Lumen · 100% 缩放 · 2600MB 显存池 · 真发丝"),
        TEXT("影视级 Lumen · 100% 缩放 · 3500MB 显存池 · 3584 VSM 页")
    };

    const TWeakObjectPtr<AAftertoneClinicCharacter> WeakChar = CharacterPtr;
    TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
    for (int32 i = 0; i < 4; ++i)
    {
        const bool bActive = (CurPreset == i);
        Row->AddSlot().FillWidth(1.f).Padding(FMargin(i == 0 ? 0.f : 6.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton)
            .ButtonColorAndOpacity(bActive ? AftertoneHudTokens::BtnActive : AftertoneHudTokens::BtnDefault)
            .ContentPadding(FMargin(6.f, 7.f))
            .OnClicked_Lambda([WeakChar, i]()
            {
                if (WeakChar.IsValid()) WeakChar->SetGraphicsQualityPreset(i, true);
                return FReply::Handled();
            })
            [
                SNew(STextBlock)
                .Font(bActive ? MakeDisplayFont(12) : MakeCJKFont(12))
                .Justification(ETextJustify::Center)
                .ColorAndOpacity(bActive ? FLinearColor::White : TextMuted)
                .Text(FText::FromString(ALOC(Names[i])))
            ]
        ];
    }

    return SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 6.f))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth()
            [ SNew(STextBlock).Font(MakeMonoFont(11)).ColorAndOpacity(Teal).Text(FText::FromString(ALOC(TEXT("画质预设 // ")))) ]
            + SHorizontalBox::Slot().FillWidth(1.f)
            [
                SNew(STextBlock)
                .Font(MakeMonoFont(11))
                .ColorAndOpacity(Amber)
                .AutoWrapText(true)
                .Text(FText::FromString(ALOC(Hints[FMath::Clamp(CurPreset, 0, 3)])))
            ]
        ]
        + SVerticalBox::Slot().AutoHeight()
        [ Row ];
}

void SAftertoneHUD::RebuildPauseMenuOverlay()
{
    if (!PauseBodyBox.IsValid()) return;
    PauseBodyBox->ClearChildren();
    if (!CharacterPtr.IsValid() || !CharacterPtr->IsPauseMenuOpen()) return;

    const FLinearColor Teal = AftertoneHudTokens::AccentTeal;
    const FLinearColor Amber = AftertoneHudTokens::AccentAmber;
    const FLinearColor TextPrimary = AftertoneHudTokens::TextPrimary;
    const FLinearColor TextMuted = AftertoneHudTokens::TextMuted;

    const FString CurRoom = StoryPtr.IsValid() ? StoryPtr->GetCurrentRoomDisplayName() : ALOC(TEXT("望潮号"));
    const bool bHasSave = StoryPtr.IsValid() && StoryPtr->HasSaveFileOnDisk();

    PauseBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center)
    [
        SNew(SBox).WidthOverride(560.f)
        [
            WrapGlassPanel(
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()
                [ SNew(STextBlock).Font(MakeMonoFont(12)).ColorAndOpacity(Teal).Text(FText::FromString(TEXT("WANGCHAO // SYSTEM PAUSE"))) ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 16.f))
                [ SNew(STextBlock).Font(MakeDisplayFont(21)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("当前舱室：")) + CurRoom)) ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 8.f))
                [
                    SNew(SButton).ButtonColorAndOpacity(AftertoneHudTokens::BtnActive).ContentPadding(FMargin(16.f, 11.f))
                    .OnClicked_Lambda([this]() { if (CharacterPtr.IsValid()) CharacterPtr->ResumeFromPauseMenu(); return FReply::Handled(); })
                    [ SNew(STextBlock).Font(MakeDisplayFont(15)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(ALOC(TEXT("▶ 继续航行 [Esc]")))) ]
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 8.f))
                [
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
                    [
                        SNew(SButton).ButtonColorAndOpacity(AftertoneHudTokens::BtnSecondary).ContentPadding(FMargin(14.f, 10.f))
                        .OnClicked_Lambda([this]() { if (CharacterPtr.IsValid()) { CharacterPtr->QuickSaveFromUI(); CharacterPtr->ResumeFromPauseMenu(); } return FReply::Handled(); })
                        [ SNew(STextBlock).Font(MakeDisplayFont(13)).ColorAndOpacity(Teal).Justification(ETextJustify::Center).Text(FText::FromString(ALOC(TEXT("● 快速保存 [F5]")))) ]
                    ]
                    + SHorizontalBox::Slot().FillWidth(1.f)
                    [
                        SNew(SButton).IsEnabled(bHasSave)
                        .ButtonColorAndOpacity(bHasSave ? AftertoneHudTokens::BtnSecondary : FLinearColor(0.07f, 0.09f, 0.10f, 0.72f))
                        .ContentPadding(FMargin(14.f, 10.f))
                        .OnClicked_Lambda([this]() { if (CharacterPtr.IsValid()) CharacterPtr->QuickLoadFromUI(); return FReply::Handled(); })
                        [ SNew(STextBlock).Font(MakeDisplayFont(13)).ColorAndOpacity(bHasSave ? Amber : TextMuted).Justification(ETextJustify::Center).Text(FText::FromString(ALOC(TEXT("↺ 读取存档 [F9]")))) ]
                    ]
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 12.f))
                [
                    SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.24f, 0.30f, 1.f)).ContentPadding(FMargin(16.f, 11.f))
                    .OnClicked_Lambda([this]() { if (CharacterPtr.IsValid()) CharacterPtr->OpenSettingsMenu(0); return FReply::Handled(); })
                    [ SNew(STextBlock).Font(MakeDisplayFont(14)).ColorAndOpacity(Amber).Text(FText::FromString(ALOC(TEXT("◆ 系统设置（画面 · 显示 · 音频 · 操控 · 键位）")))) ]
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 12.f))
                [ BuildGraphicsQualityBar() ]
                + SVerticalBox::Slot().AutoHeight()
                [
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
                    [
                        SNew(SButton).ButtonColorAndOpacity(AftertoneHudTokens::BtnDefault).ContentPadding(FMargin(14.f, 10.f))
                        .OnClicked_Lambda([this]() { if (CharacterPtr.IsValid()) CharacterPtr->ReturnToTitleFromUI(); return FReply::Handled(); })
                        [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(TextPrimary).Justification(ETextJustify::Center).Text(FText::FromString(ALOC(TEXT("« 返回主标题")))) ]
                    ]
                    + SHorizontalBox::Slot().FillWidth(1.f)
                    [
                        SNew(SButton).ButtonColorAndOpacity(AftertoneHudTokens::BtnDanger).ContentPadding(FMargin(14.f, 10.f))
                        .OnClicked_Lambda([this]() { if (CharacterPtr.IsValid()) CharacterPtr->QuitGameFromUI(); return FReply::Handled(); })
                        [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(TextPrimary).Justification(ETextJustify::Center).Text(FText::FromString(ALOC(TEXT("✕ 退出游戏")))) ]
                    ]
                ],
                AftertoneHudTokens::PanelBgDeep, Teal, FMargin(28.f, 22.f), 10.f, 14.f)
        ]
    ];
}

void SAftertoneHUD::RebuildSettingsOverlay()
{
    if (!SettingsBodyBox.IsValid()) return;
    SettingsBodyBox->ClearChildren();
    if (!CharacterPtr.IsValid() || !CharacterPtr->IsSettingsMenuOpen()) return;
    ++SettingsRebuildCount;

    const TWeakObjectPtr<AAftertoneClinicCharacter> WeakChar = CharacterPtr;
    const TWeakPtr<SAftertoneHUD> WeakSelf = StaticCastSharedRef<SAftertoneHUD>(AsShared());

    const FAftertoneUserPrefs& P = CharacterPtr->GetUserPrefs();
    const int32 ActiveTab = CharacterPtr->GetSettingsActiveTab();
    const FLinearColor Teal = AftertoneHudTokens::AccentTeal;
    const FLinearColor Amber = AftertoneHudTokens::AccentAmber;
    const FLinearColor Mint = AftertoneHudTokens::AccentMint;
    const FLinearColor TextPrimary = AftertoneHudTokens::TextPrimary;
    const FLinearColor TextMuted = AftertoneHudTokens::TextMuted;

    // Tab strip (4 commercial categories)
    static const TCHAR* TabLabels[4] = {
        TEXT("01 画面与显示"),
        TEXT("02 音频混音"),
        TEXT("03 操控与视角"),
        TEXT("04 键位绑定")
    };
    TSharedRef<SHorizontalBox> TabsRow = SNew(SHorizontalBox);
    for (int32 t = 0; t < 4; ++t)
    {
        SettingsTabButtons[t].Reset();
        const bool bSel = (ActiveTab == t);
        TabsRow->AddSlot().FillWidth(1.f).Padding(FMargin(t == 0 ? 0.f : 6.f, 0.f, 0.f, 0.f))
        [
            SAssignNew(SettingsTabButtons[t], SButton)
            .ButtonColorAndOpacity(bSel ? AftertoneHudTokens::BtnActive : AftertoneHudTokens::BtnDefault)
            .ContentPadding(FMargin(8.f, 8.f))
            .OnClicked_Lambda([WeakChar, t]()
            {
                if (WeakChar.IsValid()) WeakChar->SetSettingsActiveTab(t);
                return FReply::Handled();
            })
            [
                SNew(STextBlock)
                .Font(bSel ? MakeDisplayFont(13) : MakeCJKFont(13))
                .Justification(ETextJustify::Center)
                .ColorAndOpacity(bSel ? FLinearColor::White : TextMuted)
                .Text(FText::FromString(ALOC(TabLabels[t])))
            ]
        ];
    }

    TSharedRef<SVerticalBox> TabBody = SNew(SVerticalBox);

    auto AddSliderRow = [&](const FString& Label, TFunction<FString()> GetValueText, TFunction<float()> GetNormVal,
        TFunction<void(float, bool)> OnNormChanged, TFunction<void(int32)> OnStep)
    {
        TabBody->AddSlot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 10.f))
        [
            SNew(SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
            .BorderBackgroundColor(AftertoneHudTokens::PanelBgCard)
            .Padding(FMargin(14.f, 9.f))
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                [
                    SNew(SBox).WidthOverride(254.f)
                    [ SNew(STextBlock).Font(MakeDisplayFont(13)).ColorAndOpacity(TextPrimary).Text(FText::FromString(ALOC(Label))) ]
                ]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 6.f, 0.f))
                [
                    SNew(SButton).ButtonColorAndOpacity(AftertoneHudTokens::BtnDefault).ContentPadding(FMargin(8.f, 2.f))
                    .OnClicked_Lambda([OnStep]() { OnStep(-1); return FReply::Handled(); })
                    [ SNew(STextBlock).Font(MakeMonoFont(13)).ColorAndOpacity(Teal).Text(FText::FromString(TEXT("−"))) ]
                ]
                + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center).Padding(FMargin(4.f, 0.f))
                [
                    SNew(SSlider)
                    .Value_Lambda([WeakSelf, GetNormVal]()
                    {
                        return WeakSelf.IsValid() ? FMath::Clamp(GetNormVal(), 0.f, 1.f) : 0.f;
                    })
                    .SliderBarColor(FLinearColor(0.18f, 0.34f, 0.38f, 1.f))
                    .SliderHandleColor(Amber)
                    .OnValueChanged_Lambda([WeakSelf, OnNormChanged](float V)
                    {
                        if (WeakSelf.IsValid()) OnNormChanged(V, false);
                    })
                    .OnMouseCaptureEnd_Lambda([WeakSelf, WeakChar]()
                    {
                        if (WeakSelf.IsValid() && WeakChar.IsValid()) WeakChar->SaveUserPrefsToDisk();
                    })
                ]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(6.f, 0.f, 10.f, 0.f))
                [
                    SNew(SButton).ButtonColorAndOpacity(AftertoneHudTokens::BtnDefault).ContentPadding(FMargin(8.f, 2.f))
                    .OnClicked_Lambda([OnStep]() { OnStep(+1); return FReply::Handled(); })
                    [ SNew(STextBlock).Font(MakeMonoFont(13)).ColorAndOpacity(Teal).Text(FText::FromString(TEXT("+"))) ]
                ]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                [
                    SNew(SBox).WidthOverride(74.f)
                    [
                        SNew(STextBlock)
                        .Font(MakeMonoFont(13))
                        .Justification(ETextJustify::Right)
                        .ColorAndOpacity(Amber)
                        .Text_Lambda([WeakSelf, GetValueText]()
                        {
                            return WeakSelf.IsValid() ? FText::FromString(ALOC(GetValueText())) : FText::GetEmpty();
                        })
                    ]
                ]
            ]
        ];
    };

    if (ActiveTab == 0)
    {
        // TAB 0: Graphics Preset + Display Mode + Resolution + Subtitle Size
        TabBody->AddSlot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 12.f))
        [ BuildGraphicsQualityBar() ];

        // Display Mode (synced to real active viewport!)
        static const TCHAR* WinModes[3] = { TEXT("独占全屏"), TEXT("无边框窗口"), TEXT("窗口化") };
        TSharedRef<SHorizontalBox> ModeRow = SNew(SHorizontalBox);
        for (int32 m = 0; m < 3; ++m)
        {
            const bool bSel = (P.WindowMode == m);
            ModeRow->AddSlot().FillWidth(1.f).Padding(FMargin(m == 0 ? 0.f : 6.f, 0.f, 0.f, 0.f))
            [
                SNew(SButton)
                .ButtonColorAndOpacity(bSel ? AftertoneHudTokens::BtnActive : AftertoneHudTokens::BtnDefault)
                .ContentPadding(FMargin(8.f, 7.f))
                .OnClicked_Lambda([WeakChar, m, ResX = P.ResolutionX, ResY = P.ResolutionY]()
                {
                    if (WeakChar.IsValid()) WeakChar->SetDisplayConfig(m, ResX, ResY, true);
                    return FReply::Handled();
                })
                [
                    SNew(STextBlock).Font(bSel ? MakeDisplayFont(12) : MakeCJKFont(12))
                    .Justification(ETextJustify::Center).ColorAndOpacity(bSel ? FLinearColor::White : TextMuted)
                    .Text(FText::FromString(ALOC(WinModes[m])))
                ]
            ];
        }
        TabBody->AddSlot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 10.f))
        [
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 5.f))
            [ SNew(STextBlock).Font(MakeMonoFont(11)).ColorAndOpacity(Teal).Text(FText::FromString(ALOC(TEXT("显示模式")))) ]
            + SVerticalBox::Slot().AutoHeight() [ ModeRow ]
        ];

        // Resolution presets (common 16:9 + deduplicated Native desktop; reflects real confirmed active viewport resolution!)
        FDisplayMetrics Metrics;
        FDisplayMetrics::RebuildDisplayMetrics(Metrics);
        int32 NativeW = Metrics.PrimaryDisplayWidth;
        int32 NativeH = Metrics.PrimaryDisplayHeight;
        FAftertoneUserSettingsStore::ClampResolution(NativeW, NativeH);
        struct FResOpt { int32 W = 1920; int32 H = 1080; FString Label; };
        TArray<FResOpt> ResList = {
            { 1280, 720,  TEXT("1280×720") },
            { 1600, 900,  TEXT("1600×900") },
            { 1920, 1080, TEXT("1920×1080") },
            { 2560, 1440, TEXT("2560×1440") },
        };
        bool bNativeMatchesPreset = false;
        for (FResOpt& Opt : ResList)
        {
            if (Opt.W == NativeW && Opt.H == NativeH)
            {
                Opt.Label += ALOC(TEXT(" (原生)"));
                bNativeMatchesPreset = true;
                break;
            }
        }
        if (!bNativeMatchesPreset)
        {
            ResList.Add({ NativeW, NativeH, ALOC(TEXT("原生桌面")) });
        }
        TSharedRef<SHorizontalBox> ResRow = SNew(SHorizontalBox);
        for (int32 r = 0; r < ResList.Num(); ++r)
        {
            const bool bSel = (P.ResolutionX == ResList[r].W && P.ResolutionY == ResList[r].H);
            ResRow->AddSlot().FillWidth(1.f).Padding(FMargin(r == 0 ? 0.f : 5.f, 0.f, 0.f, 0.f))
            [
                SNew(SButton)
                .ButtonColorAndOpacity(bSel ? AftertoneHudTokens::BtnActive : AftertoneHudTokens::BtnDefault)
                .ContentPadding(FMargin(4.f, 7.f))
                .OnClicked_Lambda([WeakChar, Mode = P.WindowMode, W = ResList[r].W, H = ResList[r].H]()
                {
                    if (WeakChar.IsValid()) WeakChar->SetDisplayConfig(Mode, W, H, true);
                    return FReply::Handled();
                })
                [
                    SNew(STextBlock).Font(MakeMonoFont(11))
                    .Justification(ETextJustify::Center).ColorAndOpacity(bSel ? FLinearColor::White : TextMuted)
                    .Text(FText::FromString(ResList[r].Label))
                ]
            ];
        }
        TabBody->AddSlot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 12.f))
        [
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 5.f))
            [
                SNew(STextBlock).Font(MakeMonoFont(11)).ColorAndOpacity(Teal)
                .Text(FText::FromString(FAftertoneLoc::Fmt(TEXT("分辨率预设（当前实机：%dx%d · 原生桌面：%dx%d）"), P.ResolutionX, P.ResolutionY, NativeW, NativeH)))
            ]
            + SVerticalBox::Slot().AutoHeight() [ ResRow ]
        ];

        // Subtitle font size toggle + Live Language selector side by side (zero extra vertical height at 1280x720!)
        TSharedRef<SHorizontalBox> SubRow = SNew(SHorizontalBox);
        for (int32 s = 0; s < 2; ++s)
        {
            const bool bSel = (P.SubtitleSizeMode == s);
            SubRow->AddSlot().FillWidth(1.f).Padding(FMargin(s == 0 ? 0.f : 6.f, 0.f, 0.f, 0.f))
            [
                SNew(SButton)
                .ButtonColorAndOpacity(bSel ? AftertoneHudTokens::BtnActive : AftertoneHudTokens::BtnDefault)
                .ContentPadding(FMargin(8.f, 7.f))
                .OnClicked_Lambda([WeakChar, s]()
                {
                    if (WeakChar.IsValid()) WeakChar->SetSubtitleSizeMode(s);
                    return FReply::Handled();
                })
                [
                    SNew(STextBlock).Font(bSel ? MakeDisplayFont(12) : MakeCJKFont(12))
                    .Justification(ETextJustify::Center).ColorAndOpacity(bSel ? FLinearColor::White : TextMuted)
                    .Text(FText::FromString(ALOC(s == 0 ? ALOC(TEXT("标准字幕 (100%)")) : ALOC(TEXT("大号字幕 (122%)")))))
                ]
            ];
        }

        const bool bIsEn = FAftertoneLoc::IsEnglish();
        TSharedRef<SHorizontalBox> LangRow = SNew(SHorizontalBox);
        LangRow->AddSlot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 6.f, 0.f))
        [
            SNew(SButton)
            .ButtonColorAndOpacity(!bIsEn ? AftertoneHudTokens::BtnActive : AftertoneHudTokens::BtnDefault)
            .ContentPadding(FMargin(8.f, 7.f))
            .OnClicked_Lambda([WeakChar]()
            {
                if (WeakChar.IsValid()) WeakChar->SetLanguage(TEXT("zh-CN"), true);
                return FReply::Handled();
            })
            [
                SNew(STextBlock).Font(!bIsEn ? MakeDisplayFont(12) : MakeCJKFont(12))
                .Justification(ETextJustify::Center).ColorAndOpacity(!bIsEn ? FLinearColor::White : TextMuted)
                .Text(FText::FromString(TEXT("简体中文")))
            ]
        ];
        LangRow->AddSlot().FillWidth(1.f)
        [
            SNew(SButton)
            .ButtonColorAndOpacity(bIsEn ? AftertoneHudTokens::BtnActive : AftertoneHudTokens::BtnDefault)
            .ContentPadding(FMargin(8.f, 7.f))
            .OnClicked_Lambda([WeakChar]()
            {
                if (WeakChar.IsValid()) WeakChar->SetLanguage(TEXT("en"), true);
                return FReply::Handled();
            })
            [
                SNew(STextBlock).Font(bIsEn ? MakeDisplayFont(12) : MakeCJKFont(12))
                .Justification(ETextJustify::Center).ColorAndOpacity(bIsEn ? FLinearColor::White : TextMuted)
                .Text(FText::FromString(TEXT("English")))
            ]
        ];

        TabBody->AddSlot().AutoHeight()
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.05f).Padding(FMargin(0.f, 0.f, 12.f, 0.f))
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 5.f))
                [ SNew(STextBlock).Font(MakeMonoFont(11)).ColorAndOpacity(Teal).Text(FText::FromString(ALOC(TEXT("字幕与声学残响字号")))) ]
                + SVerticalBox::Slot().AutoHeight() [ SubRow ]
            ]
            + SHorizontalBox::Slot().FillWidth(0.95f)
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 5.f))
                [ SNew(STextBlock).Font(MakeMonoFont(11)).ColorAndOpacity(Teal).Text(FText::FromString(TEXT("语言 / Language"))) ]
                + SVerticalBox::Slot().AutoHeight() [ LangRow ]
            ]
        ];
    }
    else if (ActiveTab == 1)
    {
        // TAB 1: 4-Channel Independent Audio Mixer (Master, BGM, Voice, SFX) — reactive sliders (zero rebuild mid-drag!)
        AddSliderRow(
            TEXT("主音量 · MASTER"),
            [WeakChar]() { return FString::Printf(TEXT("%3d%%"), FMath::RoundToInt((WeakChar.IsValid() ? WeakChar->GetUserPrefs().MasterVolume : 1.f) * 100.f)); },
            [WeakChar]() { return WeakChar.IsValid() ? WeakChar->GetUserPrefs().MasterVolume : 1.f; },
            [WeakChar](float V, bool bSave) { if (WeakChar.IsValid()) WeakChar->SetAudioVolumeChannel(0, V, bSave); },
            [WeakChar](int32 D) { if (WeakChar.IsValid()) WeakChar->SetAudioVolumeChannel(0, WeakChar->GetUserPrefs().MasterVolume + D * 0.05f, true); });

        AddSliderRow(
            TEXT("背景配乐 · BGM"),
            [WeakChar]() { return FString::Printf(TEXT("%3d%%"), FMath::RoundToInt((WeakChar.IsValid() ? WeakChar->GetUserPrefs().BgmVolume : 1.f) * 100.f)); },
            [WeakChar]() { return WeakChar.IsValid() ? WeakChar->GetUserPrefs().BgmVolume : 1.f; },
            [WeakChar](float V, bool bSave) { if (WeakChar.IsValid()) WeakChar->SetAudioVolumeChannel(1, V, bSave); },
            [WeakChar](int32 D) { if (WeakChar.IsValid()) WeakChar->SetAudioVolumeChannel(1, WeakChar->GetUserPrefs().BgmVolume + D * 0.05f, true); });

        AddSliderRow(
            TEXT("人物语音与广播 · VOICE"),
            [WeakChar]() { return FString::Printf(TEXT("%3d%%"), FMath::RoundToInt((WeakChar.IsValid() ? WeakChar->GetUserPrefs().VoiceVolume : 1.f) * 100.f)); },
            [WeakChar]() { return WeakChar.IsValid() ? WeakChar->GetUserPrefs().VoiceVolume : 1.f; },
            [WeakChar](float V, bool bSave) { if (WeakChar.IsValid()) WeakChar->SetAudioVolumeChannel(2, V, bSave); },
            [WeakChar](int32 D) { if (WeakChar.IsValid()) WeakChar->SetAudioVolumeChannel(2, WeakChar->GetUserPrefs().VoiceVolume + D * 0.05f, true); });

        AddSliderRow(
            TEXT("环境与交互音效 · SFX"),
            [WeakChar]() { return FString::Printf(TEXT("%3d%%"), FMath::RoundToInt((WeakChar.IsValid() ? WeakChar->GetUserPrefs().SfxVolume : 1.f) * 100.f)); },
            [WeakChar]() { return WeakChar.IsValid() ? WeakChar->GetUserPrefs().SfxVolume : 1.f; },
            [WeakChar](float V, bool bSave) { if (WeakChar.IsValid()) WeakChar->SetAudioVolumeChannel(3, V, bSave); },
            [WeakChar](int32 D) { if (WeakChar.IsValid()) WeakChar->SetAudioVolumeChannel(3, WeakChar->GetUserPrefs().SfxVolume + D * 0.05f, true); });

        TabBody->AddSlot().AutoHeight().Padding(FMargin(2.f, 4.f, 2.f, 0.f))
        [
            SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(TextMuted).AutoWrapText(true).WrapTextAt(750.f)
            .Text(FText::FromString(ALOC(TEXT("四通道独立实时生效，与游戏进度存档独立保存。覆盖场景配乐、角色语音、调频收音机、听诊器拾音与环境/脚步音效（注：过场影片混音归属语音通道）。"))))
        ];
    }
    else if (ActiveTab == 2)
    {
        // TAB 2: Controls & Camera (Mouse & Gamepad Sensitivity, Invert Y, World FOV 75..100 preserving FP 58 deg)
        AddSliderRow(
            TEXT("鼠标 / 触控板灵敏度"),
            [WeakChar]() { return FString::Printf(TEXT("%.2fx"), WeakChar.IsValid() ? WeakChar->GetUserPrefs().MouseSensitivity : 1.f); },
            [WeakChar]() { return ((WeakChar.IsValid() ? WeakChar->GetUserPrefs().MouseSensitivity : 1.f) - 0.30f) / (2.50f - 0.30f); },
            [WeakChar](float V, bool bSave) { if (WeakChar.IsValid()) WeakChar->SetMouseSensitivity(0.30f + V * 2.20f, bSave); },
            [WeakChar](int32 D) { if (WeakChar.IsValid()) WeakChar->SetMouseSensitivity(WeakChar->GetUserPrefs().MouseSensitivity + D * 0.10f, true); });

        AddSliderRow(
            TEXT("手柄摇杆灵敏度 · GAMEPAD"),
            [WeakChar]() { return FString::Printf(TEXT("%.2fx"), WeakChar.IsValid() ? WeakChar->GetUserPrefs().GamepadSensitivity : 1.f); },
            [WeakChar]() { return ((WeakChar.IsValid() ? WeakChar->GetUserPrefs().GamepadSensitivity : 1.f) - 0.30f) / (2.50f - 0.30f); },
            [WeakChar](float V, bool bSave) { if (WeakChar.IsValid()) WeakChar->SetGamepadSensitivity(0.30f + V * 2.20f, bSave); },
            [WeakChar](int32 D) { if (WeakChar.IsValid()) WeakChar->SetGamepadSensitivity(WeakChar->GetUserPrefs().GamepadSensitivity + D * 0.10f, true); });

        AddSliderRow(
            TEXT("世界视野角度 · FOV"),
            [WeakChar]() { return FString::Printf(TEXT("%3.0f°"), WeakChar.IsValid() ? WeakChar->GetUserPrefs().WorldFovDeg : 82.f); },
            [WeakChar]() { return ((WeakChar.IsValid() ? WeakChar->GetUserPrefs().WorldFovDeg : 82.f) - 75.0f) / (100.0f - 75.0f); },
            [WeakChar](float V, bool bSave) { if (WeakChar.IsValid()) WeakChar->SetWorldFovDeg(75.0f + V * 25.0f, bSave); },
            [WeakChar](int32 D) { if (WeakChar.IsValid()) WeakChar->SetWorldFovDeg(WeakChar->GetUserPrefs().WorldFovDeg + D * 2.0f, true); });

        // Invert Y toggle
        TabBody->AddSlot().AutoHeight().Padding(FMargin(0.f, 2.f, 0.f, 10.f))
        [
            SNew(SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
            .BorderBackgroundColor(AftertoneHudTokens::PanelBgCard)
            .Padding(FMargin(14.f, 10.f))
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
                [
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight()
                    [ SNew(STextBlock).Font(MakeDisplayFont(13)).ColorAndOpacity(TextPrimary).Text(FText::FromString(ALOC(TEXT("垂直视角反转 · INVERT Y")))) ]
                    + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 2.f, 0.f, 0.f))
                    [ SNew(STextBlock).Font(MakeCJKFont(11)).ColorAndOpacity(TextMuted).Text(FText::FromString(ALOC(TEXT("上下移动鼠标 / 触控板时反转抬头与低头方向")))) ]
                ]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(8.f, 0.f, 6.f, 0.f))
                [
                    SNew(SButton)
                    .ButtonColorAndOpacity(!P.bInvertY ? AftertoneHudTokens::BtnActive : AftertoneHudTokens::BtnDefault)
                    .ContentPadding(FMargin(16.f, 7.f))
                    .OnClicked_Lambda([WeakChar]() { if (WeakChar.IsValid()) WeakChar->SetInvertY(false); return FReply::Handled(); })
                    [ SNew(STextBlock).Font(MakeDisplayFont(12)).ColorAndOpacity(!P.bInvertY ? FLinearColor::White : TextMuted).Text(FText::FromString(ALOC(TEXT("关闭 · 正常")))) ]
                ]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                [
                    SNew(SButton)
                    .ButtonColorAndOpacity(P.bInvertY ? AftertoneHudTokens::BtnActive : AftertoneHudTokens::BtnDefault)
                    .ContentPadding(FMargin(16.f, 7.f))
                    .OnClicked_Lambda([WeakChar]() { if (WeakChar.IsValid()) WeakChar->SetInvertY(true); return FReply::Handled(); })
                    [ SNew(STextBlock).Font(MakeDisplayFont(12)).ColorAndOpacity(P.bInvertY ? FLinearColor::White : TextMuted).Text(FText::FromString(ALOC(TEXT("开启 · 反转")))) ]
                ]
            ]
        ];

        TabBody->AddSlot().AutoHeight().Padding(FMargin(2.f, 2.f, 2.f, 0.f))
        [
            SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Mint).AutoWrapText(true).WrapTextAt(750.f)
            .Text(FText::FromString(ALOC(TEXT("视角光学保护：第一人称手部焦距独立锁定，调整视野角度（75°–100°）不会拉伸手臂或手电筒。"))))
        ];
    }
    else
    {
        // TAB 3: Keybinds Viewer & Custom Rebinding (2-column grid, 10 actions)
        const TArray<FAftertoneKeybindEntry>& Defs = FAftertoneUserSettingsStore::GetAllKeybindDefs();
        const FName Listening = CharacterPtr->GetPendingRebindAction();

        for (int32 i = 0; i < Defs.Num(); i += 2)
        {
            TSharedRef<SHorizontalBox> PairRow = SNew(SHorizontalBox);
            for (int32 c = 0; c < 2; ++c)
            {
                const int32 Idx = i + c;
                if (!Defs.IsValidIndex(Idx))
                {
                    PairRow->AddSlot().FillWidth(1.f) [ SNew(SSpacer) ];
                    continue;
                }
                const FAftertoneKeybindEntry& Def = Defs[Idx];
                const bool bListeningThis = (Listening == Def.ActionId);
                const FString KeyLabel = bListeningThis
                    ? ALOC(TEXT("请按新键..."))
                    : FString::Printf(TEXT("[ %s ]"), *P.GetActionKeyShortLabel(Def.ActionId));

                PairRow->AddSlot().FillWidth(1.f).Padding(FMargin(c == 0 ? 0.f : 8.f, 0.f, 0.f, 0.f))
                [
                    SNew(SBorder)
                    .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                    .BorderBackgroundColor(bListeningThis ? FLinearColor(0.16f, 0.14f, 0.05f, 0.96f) : AftertoneHudTokens::PanelBgCard)
                    .Padding(FMargin(12.f, 6.f))
                    [
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
                        [
                            SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(TextPrimary).AutoWrapText(true)
                            .Text(FText::FromString(FAftertoneUserSettingsStore::GetKeybindDisplayLabel(Def)))
                        ]
                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                        [
                            SNew(SButton)
                            .ButtonColorAndOpacity(bListeningThis ? FLinearColor(0.56f, 0.36f, 0.08f, 1.f) : AftertoneHudTokens::BtnSecondary)
                            .ContentPadding(FMargin(10.f, 4.f))
                            .OnClicked_Lambda([WeakSelf, WeakChar, ActId = Def.ActionId]()
                            {
                                if (WeakChar.IsValid()) WeakChar->BeginListeningForKeyRebind(ActId);
                                if (TSharedPtr<SAftertoneHUD> Self = WeakSelf.Pin())
                                {
                                    if (FSlateApplication::IsInitialized())
                                    {
                                        FSlateApplication::Get().SetKeyboardFocus(Self.ToSharedRef());
                                    }
                                }
                                return FReply::Handled();
                            })
                            [
                                SNew(STextBlock).Font(MakeMonoFont(12))
                                .ColorAndOpacity(bListeningThis ? FLinearColor::White : Amber)
                                .Text(FText::FromString(KeyLabel))
                            ]
                        ]
                    ]
                ];
            }
            TabBody->AddSlot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 6.f)) [ PairRow ];
        }

        TabBody->AddSlot().AutoHeight().Padding(FMargin(0.f, 2.f, 0.f, 4.f))
        [
            SNew(SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
            .BorderBackgroundColor(FLinearColor(0.03f, 0.08f, 0.10f, 0.92f))
            .Padding(FMargin(11.f, 6.f))
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()
                [
                    SNew(STextBlock).Font(MakeMonoFont(10)).ColorAndOpacity(Teal)
                    .Text(FText::FromString(ALOC(TEXT("手柄 / STEAM DECK 布局（插入手柄自动切换按钮提示）"))))
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 2.f, 0.f, 0.f))
                [
                    SNew(STextBlock).Font(MakeCJKFont(11)).ColorAndOpacity(TextPrimary).AutoWrapText(true).WrapTextAt(745.f)
                    .Text(FText::FromString(ALOC(TEXT("左摇杆 移动/虚拟光标 · 右摇杆 视角 · A 交互/确认/长按 · B 返回/下蹲 · X 白光 · Y UV · LB/RB 拾音/录音/切页 · LT/RT 推镜/操作 · D-Pad 选对话/调频 · View 调查板 · Menu 菜单 · L3 工牌 · R3 极简HUD"))))
                ]
            ]
        ];

        TabBody->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 0.f))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
            [
                SNew(STextBlock).Font(MakeCJKFont(11)).ColorAndOpacity(TextMuted).AutoWrapText(true).WrapTextAt(600.f)
                .Text(FText::FromString(ALOC(Listening.IsNone()
                    ? TEXT("固定键：WASD 移动 · 方向键辅助视角 · 右键切换听诊耳机 · 滚轮/A·D 调频 · F5/F9 存读 · 冲突键自动互换")
                    : TEXT("正在监听按键：请按下任意非保留键或鼠标辅助键完成改键，或按 [Esc] 取消。"))))
            ]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(10.f, 0.f, 0.f, 0.f))
            [
                SNew(SButton).ButtonColorAndOpacity(AftertoneHudTokens::BtnDefault).ContentPadding(FMargin(12.f, 5.f))
                .OnClicked_Lambda([WeakChar]() { if (WeakChar.IsValid()) WeakChar->ResetKeyBindingsToDefaults(); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Teal).Text(FText::FromString(ALOC(TEXT("恢复默认键位")))) ]
            ]
        ];
    }

    SettingsBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center)
    [
        SNew(SBox).WidthOverride(820.f)
        [
            WrapGlassPanel(
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()
                [
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
                    [
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight()
                        [ SNew(STextBlock).Font(MakeMonoFont(11)).ColorAndOpacity(Teal).Text(FText::FromString(ALOC(TEXT("望潮号 // 系统配置")))) ]
                        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 2.f, 0.f, 0.f))
                        [ SNew(STextBlock).Font(MakeDisplayFont(20)).ColorAndOpacity(TextPrimary).Text(FText::FromString(ALOC(TEXT("系统设置中心")))) ]
                    ]
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                    [
                        SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(TextMuted)
                        .Text(FText::FromString(ALOC(TEXT("本地配置自动持久化"))))
                    ]
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 12.f, 0.f, 14.f))
                [ TabsRow ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 14.f))
                [
                    SNew(SBox).MinDesiredHeight(265.f)
                    [ TabBody ]
                ]
                + SVerticalBox::Slot().AutoHeight()
                [
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth()
                    [
                        SNew(SButton).ButtonColorAndOpacity(AftertoneHudTokens::BtnDefault).ContentPadding(FMargin(16.f, 9.f))
                        .OnClicked_Lambda([WeakChar]() { if (WeakChar.IsValid()) WeakChar->ResetAllUserPrefsToDefaults(); return FReply::Handled(); })
                        [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(TextMuted).Text(FText::FromString(ALOC(TEXT("↺ 恢复全部默认")))) ]
                    ]
                    + SHorizontalBox::Slot().FillWidth(1.f) [ SNew(SSpacer) ]
                    + SHorizontalBox::Slot().AutoWidth()
                    [
                        SNew(SButton).ButtonColorAndOpacity(AftertoneHudTokens::BtnActive).ContentPadding(FMargin(24.f, 9.f))
                        .OnClicked_Lambda([WeakChar]() { if (WeakChar.IsValid()) WeakChar->CloseSettingsMenu(); return FReply::Handled(); })
                        [
                            SNew(STextBlock).Font(MakeDisplayFont(14)).ColorAndOpacity(FLinearColor::White)
                            .Text_Lambda([WeakChar]()
                            {
                                const bool bPad = WeakChar.IsValid() && WeakChar->IsGamepadActive();
                                return FText::FromString(ALOC(bPad ? TEXT("✓ 保存并返回 [B]") : TEXT("✓ 保存并返回 [Esc]")));
                            })
                        ]
                    ]
                ],
                AftertoneHudTokens::PanelBgDeep, Teal, FMargin(26.f, 20.f), 10.f, 14.f)
        ]
    ];
}

void SAftertoneHUD::PushToast(const FString& Message)
{
    ToastMessage = Message;
    ToastTimer = 4.0f;
}

void SAftertoneHUD::PushAchievementToast(const FString& Title, const FString& Desc)
{
    AchToastTitle = Title;
    AchToastDesc = Desc;
    AchToastTimer = 5.0f;
}

void SAftertoneHUD::ShowOpeningTitleCard(const FString& Line1, const FString& Line2, float DurationSec)
{
    OpeningLine1 = Line1;
    OpeningLine2 = Line2;
    OpeningTimer = DurationSec;
}

void SAftertoneHUD::ShowAreaBanner(const FString& Title, const FString& Subtitle, float DurationSec)
{
    AreaBannerTitle = Title;
    AreaBannerSubtitle = Subtitle;
    AreaBannerDuration = FMath::Max(1.2f, DurationSec);
    AreaBannerTimer = AreaBannerDuration;
}

void SAftertoneHUD::ClearTransientBanners()
{
    ToastMessage.Empty();
    ToastTimer = 0.f;
    OpeningLine1.Empty();
    OpeningLine2.Empty();
    OpeningTimer = 0.f;
    AreaBannerTitle.Empty();
    AreaBannerSubtitle.Empty();
    AreaBannerTimer = 0.f;
    AchToastTitle.Empty();
    AchToastDesc.Empty();
    AchToastTimer = 0.f;
    ConsoleFadeAlpha = 0.f;
    DialogueFadeAlpha = 0.f;
    InspectFadeAlpha = 0.f;
    JournalFadeAlpha = 0.f;
}

void SAftertoneHUD::Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime)
{
    SCompoundWidget::Tick(AllottedGeometry, InCurrentTime, InDeltaTime);
    PulsePhase += InDeltaTime;
    if (ToastTimer > 0.f) ToastTimer = FMath::Max(0.f, ToastTimer - InDeltaTime);
    if (AchToastTimer > 0.f) AchToastTimer = FMath::Max(0.f, AchToastTimer - InDeltaTime);
    if (OpeningTimer > 0.f) OpeningTimer = FMath::Max(0.f, OpeningTimer - InDeltaTime);
    if (AreaBannerTimer > 0.f) AreaBannerTimer = FMath::Max(0.f, AreaBannerTimer - InDeltaTime);

    const float Dt = FMath::Min(InDeltaTime, 0.05f);
    const bool bConsole = StoryPtr.IsValid() && StoryPtr->IsAnyConsoleOpen();
    const bool bDialogue = CharacterPtr.IsValid()
        ? CharacterPtr->CanSubmitDialogueInput()
        : (StoryPtr.IsValid() && StoryPtr->HasActiveDialogue() && !bConsole && !StoryPtr->IsEndingActive());
    const bool bInspect = CharacterPtr.IsValid() && CharacterPtr->IsInspectingProp();
    const bool bJournal = CharacterPtr.IsValid() && CharacterPtr->IsJournalOpen();

    ConsoleFadeAlpha = bConsole ? FMath::Min(1.f, ConsoleFadeAlpha + Dt * 7.5f) : 0.f;
    DialogueFadeAlpha = bDialogue ? FMath::Min(1.f, DialogueFadeAlpha + Dt * 8.0f) : 0.f;
    InspectFadeAlpha = bInspect ? FMath::Min(1.f, InspectFadeAlpha + Dt * 7.5f) : 0.f;
    JournalFadeAlpha = bJournal ? FMath::Min(1.f, JournalFadeAlpha + Dt * 8.0f) : 0.f;

    // Keep Intro/Ending cinema frames locked to live logical viewport dimensions (720p / 150% DPI / window resize)
    const FVector2D CurLocalSize = AllottedGeometry.GetLocalSize();
    if (CurLocalSize.X > 100.f && CurLocalSize.Y > 100.f && (CurLocalSize - LastCinemaViewportLocalSize).SizeSquared() > 16.f)
    {
        LastCinemaViewportLocalSize = CurLocalSize;
        if (CharacterPtr.IsValid() && CharacterPtr->IsIntroFilmPlaying())
        {
            RebuildIntroFilmOverlay();
        }
        if (StoryPtr.IsValid() && StoryPtr->IsEndingActive() && StoryPtr->GetEndingReport().bPlayingFilm)
        {
            RebuildEndingOverlay();
        }
    }
}
