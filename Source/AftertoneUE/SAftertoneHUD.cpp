#include "SAftertoneHUD.h"
#include "AftertoneClinic.h"
#include "AftertoneStorySubsystem.h"
#include "Fonts/CompositeFont.h"
#include "MediaTexture.h"
#include "Misc/Paths.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBackgroundBlur.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SSpacer.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Widgets/SLeafWidget.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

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

        const FLinearColor Acc = AccentColorAttr.Get();
        const FLinearColor BorderCol(Acc.R, Acc.G, Acc.B, 0.28f);
        const FLinearColor TopBevel(0.84f, 0.96f, 0.98f, 0.14f);
        const FLinearColor BracketCol(Acc.R, Acc.G, Acc.B, 0.88f);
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

// P0 Precision Orbital Reticle: minimalist center dot + expanding segmented amber focus ring when aiming at interactables
class SOrbitalReticleWidget : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SOrbitalReticleWidget) {}
        SLATE_ATTRIBUTE(bool, IsFocused)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs)
    {
        IsFocusedAttr = InArgs._IsFocused;
        SetVisibility(EVisibility::HitTestInvisible);
    }

    virtual FVector2D ComputeDesiredSize(float) const override
    {
        return FVector2D(36.f, 36.f);
    }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
        FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
    {
        const FVector2D Sz = AllottedGeometry.GetLocalSize();
        const FVector2D C = Sz * 0.5f;
        const bool bFocused = IsFocusedAttr.Get(false);
        const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");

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

        if (bFocused)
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
        return LayerId;
    }

private:
    TAttribute<bool> IsFocusedAttr;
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
        return FVector2D(262.f, 78.f);
    }

    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
        FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
    {
        if (!CharacterPtr.IsValid()) return LayerId;
        const FAftertoneAcousticReading& R = CharacterPtr->GetAcousticReading();
        const FVector2D Sz = AllottedGeometry.GetLocalSize();
        const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");
        const double Now = FPlatformTime::Seconds();

        const float ScopeH = 48.f;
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

        // 2. Directional Bearing Compass Rail (-90 .. 0 .. +90 deg) with center ±24 deg sweet-spot bracket
        const float RailY = ScopeH + 6.f;
        const float RailH = 12.f;
        const float MidX = Sz.X * 0.5f;
        const float HalfW = (Sz.X - 16.f) * 0.5f;

        FSlateDrawElement::MakeBox(OutDrawElements, LayerId,
            AllottedGeometry.ToPaintGeometry(FVector2D(Sz.X, RailH), FSlateLayoutTransform(FVector2D(0.f, RailY))),
            White, ESlateDrawEffect::None, FLinearColor(0.015f, 0.032f, 0.040f, 0.88f));
        ++LayerId;

        const float SweetHalfW = HalfW * (24.f / 90.f);
        FSlateDrawElement::MakeBox(OutDrawElements, LayerId,
            AllottedGeometry.ToPaintGeometry(FVector2D(SweetHalfW * 2.f, RailH - 2.f), FSlateLayoutTransform(FVector2D(MidX - SweetHalfW, RailY + 1.f))),
            White, ESlateDrawEffect::None, FLinearColor(0.28f, 0.90f, 0.72f, 0.14f));
        FSlateDrawElement::MakeLines(OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
            { FVector2D(MidX, RailY), FVector2D(MidX, RailY + RailH) },
            ESlateDrawEffect::None, FLinearColor(0.50f, 0.88f, 0.84f, 0.50f), true, 1.0f);
        ++LayerId;

        if (R.bHasDirection)
        {
            const float NormB = FMath::Clamp(R.BearingDeg / 90.f, -1.f, 1.f);
            const float PipX = MidX + NormB * HalfW;
            const bool bCentered = FMath::Abs(R.BearingDeg) <= 24.f;
            const FLinearColor PipCol = bIsLocked
                ? FLinearColor(0.26f, 1.0f, 0.68f, 1.f)
                : (bCentered ? FLinearColor(0.98f, 0.82f, 0.30f, 1.f) : FLinearColor(0.96f, 0.56f, 0.22f, 0.95f));
            FSlateDrawElement::MakeBox(OutDrawElements, LayerId,
                AllottedGeometry.ToPaintGeometry(FVector2D(6.f, RailH - 2.f), FSlateLayoutTransform(FVector2D(PipX - 3.f, RailY + 1.f))),
                White, ESlateDrawEffect::None, PipCol);
            ++LayerId;
        }

        // 3. Signature Lock-On Progress Rail
        const float LockY = RailY + RailH + 4.f;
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
        return FVector2D(660.f, 224.f);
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
    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(760.f, 144.f); }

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
    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(620.f, 178.f); }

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
} // namespace

FSlateFontInfo SAftertoneHUD::MakeCJKFont(int32 Size) const
{
    static TSharedPtr<const FCompositeFont> CachedFont;
    if (!CachedFont.IsValid())
    {
        const FString PackagedCJK = FPaths::ConvertRelativePathToFull(FPaths::ProjectContentDir() / TEXT("Fonts/AftertoneCJK.ttf"));
        const FString EngineCJK = FPaths::EngineContentDir() / TEXT("Slate/Fonts/DroidSansFallback.ttf");
        const FString Path = FPaths::FileExists(PackagedCJK)
            ? PackagedCJK
            : (FPaths::FileExists(EngineCJK)
                ? EngineCJK
                : (FPaths::EngineContentDir() / TEXT("Slate/Fonts/Roboto-Regular.ttf")));
        CachedFont = MakeShared<FCompositeFont>(FName(TEXT("Regular")), Path, EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
    }
    return FSlateFontInfo(CachedFont, static_cast<float>(Size));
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
            .Text(FText::FromString(TEXT("待发")))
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
        Label += (Code[i] == TCHAR('L')) ? TEXT("长") : TEXT("短");
    }
    Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(6.f, 0.f, 0.f, 0.f))
    [
        SNew(STextBlock)
        .Font(MakeCJKFont(11))
        .ColorAndOpacity(FLinearColor(0.75f, 0.82f, 0.82f, 1.f))
        .Text(FText::FromString(Label))
    ];
    return Row;
}

void SAftertoneHUD::Construct(const FArguments& InArgs)
{
    CharacterPtr = InArgs._OwnerCharacter;
    StoryPtr = InArgs._StorySubsystem;

    const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush("WhiteBrush");

    const FLinearColor PanelBg(0.018f, 0.038f, 0.048f, 0.68f);
    const FLinearColor PanelBgDeep(0.014f, 0.030f, 0.040f, 0.86f);
    const FLinearColor PanelBgDiegetic(0.012f, 0.026f, 0.036f, 0.74f);
    const FLinearColor AccentTeal(0.36f, 0.84f, 0.82f, 1.f);
    const FLinearColor AccentAmber(0.95f, 0.72f, 0.28f, 1.f);
    const FLinearColor TextPrimary(0.93f, 0.95f, 0.94f, 1.f);
    const FLinearColor TextMuted(0.64f, 0.74f, 0.76f, 1.f);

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

        // 1B. TOP-CENTER: Live A2 Depressurization Emergency Countdown Banner (positioned cleanly below Top-Left HUD!)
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
                            ? TEXT("正在上层 3D 维修通风管穿行，避开蒸汽喷口！")
                            : ((StoryPtr->GetCurrentRoom() == TEXT("garden"))
                                ? TEXT("已抵第七苗圃前厅，速在 ECLSS-07 恢复安全呼吸窗！")
                                : TEXT("主门已防爆锁死，速钻东北角通风管绕行！"));
                        return FText::FromString(FString::Printf(TEXT("失压应急倒计时：%04.1f 秒   ｜   %s"),
                            StoryPtr->GetDepressurizeTimer(), PhaseMsg));
                    }),
                    FLinearColor(0.38f, 0.045f, 0.04f, 0.88f),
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
        .Padding(FMargin(26.f, 22.f))
        [
            SNew(SBox)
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
                        .Font(MakeCJKFont(15))
                        .ColorAndOpacity(AccentTeal)
                        .Text_Lambda([this]()
                        {
                            return StoryPtr.IsValid()
                                ? FText::FromString(TEXT("望潮号 // ") + StoryPtr->GetCurrentRoomDisplayName())
                                : FText::FromString(TEXT("望潮号 // 回收气闸 · AX-01"));
                        })
                    ]
                    + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 5.f, 0.f, 0.f))
                    [
                        SNew(SBox).MaxDesiredWidth(460.f)
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(13))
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
                    PanelBg, AccentTeal, FMargin(16.f, 11.f), 5.0f, 9.f)
            ]
        ]

        // 1C. BOTTOM-RIGHT: Ultra-clean Whisper Shortcut Bar (only shown in free exploration)
        + SOverlay::Slot()
        .HAlign(HAlign_Right)
        .VAlign(VAlign_Bottom)
        .Padding(FMargin(24.f, 20.f))
        [
            SNew(SBox)
            .Visibility_Lambda([this]()
            {
                if (!CharacterPtr.IsValid()) return EVisibility::Collapsed;
                const bool bDialogue = StoryPtr.IsValid() && StoryPtr->HasActiveDialogue();
                const bool bModal = StoryPtr.IsValid() && (StoryPtr->IsAnyConsoleOpen() || StoryPtr->IsEndingActive());
                const bool bFree = !CharacterPtr->IsSystemOverlayActive() && !CharacterPtr->IsInspectingProp()
                    && !CharacterPtr->IsJournalOpen() && !CharacterPtr->IsMinimalHud()
                    && CharacterPtr->GetCinemaLetterboxAlpha() <= 0.35f && !bDialogue && !bModal;
                return bFree ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
            })
            [
                WrapGlassPanel(
                    SNew(STextBlock)
                    .Font(MakeCJKFont(11))
                    .ColorAndOpacity(FLinearColor(0.72f, 0.82f, 0.84f, 0.88f))
                    .Text(FText::FromString(TEXT("[Q/右键] 耳机   [F] 工作灯   [R] 录音   [G] 工牌   [Tab] 调查板   [H] 极简   [F5/F9] 存读   [Esc] 菜单"))),
                    FLinearColor(0.015f, 0.032f, 0.042f, 0.56f),
                    FLinearColor(0.36f, 0.84f, 0.82f, 0.55f),
                    FMargin(13.f, 6.f),
                    4.0f,
                    7.f)
            ]
        ]

        // 2. TOP-RIGHT: Dual-Channel Earpiece Telemetry, Physical REC Lamp & 60fps Contact Mic Oscilloscope Radar
        + SOverlay::Slot()
        .HAlign(HAlign_Right)
        .VAlign(VAlign_Top)
        .Padding(FMargin(26.f, 22.f))
        [
            SNew(SBox)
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
                            .Font(MakeCJKFont(14))
                            .ColorAndOpacity_Lambda([this, AccentTeal, AccentAmber]()
                            {
                                const bool bContact = StoryPtr.IsValid() && StoryPtr->GetEarpieceMode() == EAftertoneEarpieceMode::ContactMic;
                                return FSlateColor(bContact ? AccentAmber : AccentTeal);
                            })
                            .Text_Lambda([this]()
                            {
                                const bool bContact = StoryPtr.IsValid() && StoryPtr->GetEarpieceMode() == EAftertoneEarpieceMode::ContactMic;
                                return FText::FromString(bContact ? TEXT("CONTACT // 舱壁接触拾音") : TEXT("RADIO // 公开无线电"));
                            })
                        ]
                        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(16.f, 0.f, 0.f, 0.f)).VAlign(VAlign_Center)
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(13))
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
                                return FText::FromString(bOn ? TEXT("● REC") : TEXT("○ OFF"));
                            })
                        ]
                        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(14.f, 0.f, 0.f, 0.f)).VAlign(VAlign_Center)
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(12))
                            .ColorAndOpacity_Lambda([this, AccentAmber]()
                            {
                                const bool bLamp = CharacterPtr.IsValid() && CharacterPtr->IsFlashlightOn();
                                return FSlateColor(bLamp ? AccentAmber : FLinearColor(0.42f, 0.48f, 0.50f, 1.f));
                            })
                            .Text_Lambda([this]()
                            {
                                const bool bLamp = CharacterPtr.IsValid() && CharacterPtr->IsFlashlightOn();
                                return FText::FromString(bLamp ? TEXT("◆ 灯开") : TEXT("◇ 灯关"));
                            })
                        ]
                    ]
                    + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 7.f, 0.f, 0.f))
                    [
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 10.f, 0.f))
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(11))
                            .ColorAndOpacity(TextMuted)
                            .Text_Lambda([this]()
                            {
                                if (!CharacterPtr.IsValid()) return FText::GetEmpty();
                                const bool bContact = StoryPtr.IsValid() && StoryPtr->GetEarpieceMode() == EAftertoneEarpieceMode::ContactMic;
                                if (!bContact) return FText::FromString(TEXT("回线载波"));
                                const FString Src = CharacterPtr->GetContactSignalLabel();
                                return FText::FromString(Src.IsEmpty() ? TEXT("拾音表针") : Src);
                            })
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
                                const FAftertoneAcousticReading& R = CharacterPtr->GetAcousticReading();
                                if (!R.bHasDirection)
                                {
                                    return FText::FromString(TEXT("扫视舱壁或管线以捕捉定向微震源"));
                                }
                                const TCHAR* Side = (FMath::Abs(R.BearingDeg) <= 10.f) ? TEXT("正前")
                                    : (R.BearingDeg < 0.f ? TEXT("左偏") : TEXT("右偏"));
                                const int32 AbsDeg = FMath::RoundToInt(FMath::Abs(R.BearingDeg));
                                if (R.bDiscoverable)
                                {
                                    if (R.bLocked)
                                    {
                                        return FText::FromString(FString::Printf(TEXT("● 声纹已归档  ｜  方位 %s %d°"), Side, AbsDeg));
                                    }
                                    if (R.LockProgress > 0.05f)
                                    {
                                        return FText::FromString(FString::Printf(TEXT("◎ 声纹锁定中 %.0f%%  ｜  保持对准"), R.LockProgress * 100.f));
                                    }
                                    return FText::FromString(FString::Printf(TEXT("方位 %s %d°  ｜  靠近并对准中心框收录声纹"), Side, AbsDeg));
                                }
                                return FText::FromString(FString::Printf(TEXT("定向微震  ｜  方位 %s %d°  强度 %.0f%%"), Side, AbsDeg, R.Strength * 100.f));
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

        // 3. TOP-CENTER: Atmospheric Opening Cold-Open Card & Transient Toast
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Top)
        .Padding(FMargin(0.f, 104.f, 0.f, 0.f))
        [
            SNew(SVerticalBox)
            + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight()
            [
                SNew(SBox)
                .Visibility_Lambda([this]() { return OpeningTimer > 0.f ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
                [
                    WrapGlassPanel(
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight()
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(22))
                            .ColorAndOpacity(AccentTeal)
                            .Text_Lambda([this]() { return FText::FromString(OpeningLine1); })
                        ]
                        + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 0.f))
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(14))
                            .ColorAndOpacity(AccentAmber)
                            .Text_Lambda([this]() { return FText::FromString(OpeningLine2); })
                        ],
                        FLinearColor(0.015f, 0.036f, 0.046f, 0.80f),
                        AccentTeal,
                        FMargin(32.f, 18.f),
                        8.0f,
                        13.f)
                ]
            ]
            + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight().Padding(FMargin(0.f, 10.f, 0.f, 0.f))
            [
                SNew(SBox)
                .Visibility_Lambda([this]() { return ToastTimer > 0.f ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
                [
                    WrapGlassPanel(
                        SNew(STextBlock)
                        .Font(MakeCJKFont(14))
                        .ColorAndOpacity(AccentAmber)
                        .Text_Lambda([this]() { return FText::FromString(ToastMessage); }),
                        FLinearColor(0.025f, 0.06f, 0.072f, 0.82f),
                        AccentAmber,
                        FMargin(20.f, 9.f),
                        5.5f,
                        8.f)
                ]
            ]
            + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight().Padding(FMargin(0.f, 14.f, 0.f, 0.f))
            [
                SNew(SBorder)
                .BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
                .Padding(0.f)
                .Visibility_Lambda([this]()
                {
                    if (AreaBannerTimer <= 0.f || OpeningTimer > 0.f || ToastTimer > 0.f) return EVisibility::Collapsed;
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
                            .Text_Lambda([this]() { return FText::FromString(AreaBannerTitle); })
                        ]
                        + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 0.f))
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(12))
                            .ColorAndOpacity(AccentTeal)
                            .Text_Lambda([this]() { return FText::FromString(AreaBannerSubtitle); })
                        ],
                        FLinearColor(0.014f, 0.032f, 0.042f, 0.72f),
                        AccentTeal,
                        FMargin(34.f, 12.f),
                        6.0f,
                        10.f)
                ]
            ]
        ]

        // 4. CENTER: Precision Circular Reticle & Categorized World Prompt Badge
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Center)
        [
            SNew(SVerticalBox)
            .Visibility_Lambda([this]()
            {
                if (!CharacterPtr.IsValid()) return EVisibility::Collapsed;
                const bool bDialogue = StoryPtr.IsValid() && StoryPtr->HasActiveDialogue();
                const bool bModal = StoryPtr.IsValid() && (StoryPtr->IsAnyConsoleOpen() || StoryPtr->IsEndingActive());
                const bool bFreeLook = !CharacterPtr->IsSystemOverlayActive() && !CharacterPtr->IsInspectingProp()
                    && !CharacterPtr->IsJournalOpen() && !bDialogue && !bModal;
                if (!bFreeLook) return EVisibility::Collapsed;
                const bool bHideIdleReticle = CharacterPtr->IsMinimalHud() || CharacterPtr->GetCinemaLetterboxAlpha() > 0.35f;
                if (bHideIdleReticle && CharacterPtr->GetFocusedPrompt().IsEmpty()) return EVisibility::Collapsed;
                return EVisibility::HitTestInvisible;
            })
            + SVerticalBox::Slot().HAlign(HAlign_Center).AutoHeight()
            [
                SNew(SOrbitalReticleWidget)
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
                    return (CharacterPtr.IsValid() && !CharacterPtr->GetFocusedPrompt().IsEmpty())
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
                                switch (Cat)
                                {
                                case EAftertoneFocusCategory::Terminal: return FText::FromString(TEXT("[E · 终端]"));
                                case EAftertoneFocusCategory::Airlock:  return FText::FromString(TEXT("[E · 舱门]"));
                                case EAftertoneFocusCategory::Talk:     return FText::FromString(TEXT("[E · 对话]"));
                                default:                                return FText::FromString(TEXT("[E · 检视]"));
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
                                    ? FText::FromString(CharacterPtr->GetFocusedPrompt())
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

        // 5B. CENTER: HYD/04 Scheme B Dual-Cylinder Hydraulic Console Overlay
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
                return (StoryPtr.IsValid() && StoryPtr->IsPressureOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([this]() { return FLinearColor(1.f, 1.f, 1.f, ConsoleFadeAlpha); })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(840.f)[ SAssignNew(PressureBodyBox, SVerticalBox) ],
                    PanelBgDiegetic, AccentTeal, FMargin(28.f, 22.f), 8.5f, 14.f)
            ]
        ]

        // 5C. CENTER: ACU/12 Retro CRT Oscilloscope & Manual Knock Console Overlay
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
                return (StoryPtr.IsValid() && StoryPtr->IsResonanceOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([this]() { return FLinearColor(1.f, 1.f, 1.f, ConsoleFadeAlpha); })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(760.f)[ SAssignNew(ResonanceBodyBox, SVerticalBox) ],
                    PanelBgDiegetic, AccentTeal, FMargin(28.f, 22.f), 8.5f, 14.f)
            ]
        ]

        // 5D. CENTER: SIG/10 Brass Manual Signal Lamp Console Overlay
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
                return (StoryPtr.IsValid() && StoryPtr->IsLampOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([this]() { return FLinearColor(1.f, 1.f, 1.f, ConsoleFadeAlpha); })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(700.f)[ SAssignNew(LampBodyBox, SVerticalBox) ],
                    PanelBgDiegetic, AccentAmber, FMargin(28.f, 22.f), 8.5f, 14.f)
            ]
        ]

        // 5E. CENTER: PWR/06 Cargo Lift High-Voltage Breaker Console Overlay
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
                return (StoryPtr.IsValid() && StoryPtr->IsCircuitOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([this]() { return FLinearColor(1.f, 1.f, 1.f, ConsoleFadeAlpha); })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(840.f)[ SAssignNew(CircuitBodyBox, SVerticalBox) ],
                    PanelBgDiegetic, AccentAmber, FMargin(28.f, 22.f), 8.5f, 14.f)
            ]
        ]

        // 5F. CENTER: RF/17 Outer-Ring Dual-Baseline Direction Finder Console Overlay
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
                return (StoryPtr.IsValid() && StoryPtr->IsSignalOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([this]() { return FLinearColor(1.f, 1.f, 1.f, ConsoleFadeAlpha); })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(840.f)[ SAssignNew(SignalBodyBox, SVerticalBox) ],
                    PanelBgDiegetic, AccentTeal, FMargin(28.f, 22.f), 8.5f, 14.f)
            ]
        ]

        // 5G. CENTER: ECLSS-07 Nursery Emergency Gas-Mix Overlay (A2 Exclusive)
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
                return (StoryPtr.IsValid() && StoryPtr->IsPipeOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([this]() { return FLinearColor(1.f, 1.f, 1.f, ConsoleFadeAlpha); })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(760.f)[ SAssignNew(PipeBodyBox, SVerticalBox) ],
                    PanelBgDiegetic, AccentTeal, FMargin(28.f, 22.f), 8.5f, 14.f)
            ]
        ]

        // 5H. CENTER: MAG/09 Master Tape 6-Segment Waveform Redaction Overlay (B1 Exclusive)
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
                return (StoryPtr.IsValid() && StoryPtr->IsTapeEditOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .ColorAndOpacity_Lambda([this]() { return FLinearColor(1.f, 1.f, 1.f, ConsoleFadeAlpha); })
            [
                WrapGlassPanel(
                    SNew(SBox).WidthOverride(840.f)[ SAssignNew(TapeEditBodyBox, SVerticalBox) ],
                    PanelBgDiegetic, AccentAmber, FMargin(28.f, 22.f), 8.5f, 14.f)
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

        // 5J. CENTER: NUR-07 Nursery Visual ID & Sling Weight Deduction Ledger (A1 Exclusive)
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Center)
        .Padding(FMargin(32.f))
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
                    SNew(SBox).WidthOverride(860.f)[ SAssignNew(DeductionBodyBox, SVerticalBox) ],
                    PanelBgDeep, AccentAmber, FMargin(26.f, 20.f), 8.5f, 14.f)
            ]
        ]

        // 5K. BOTTOM-DOCKED SEMI-TRANSPARENT: MORSE-270 Live 3D Window Brass Signal Lamp HUD (B2 Exclusive)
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
                return (StoryPtr.IsValid() && StoryPtr->IsMorseLampOpen())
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
            SNew(SBorder)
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
                            .Font(MakeCJKFont(17))
                            .ColorAndOpacity(AccentAmber)
                            .Text_Lambda([this]()
                            {
                                return CharacterPtr.IsValid() ? FText::FromString(CharacterPtr->GetInspectTitle()) : FText::GetEmpty();
                            })
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 0.f))
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(14))
                            .ColorAndOpacity(TextPrimary)
                            .AutoWrapText(true)
                            .Text_Lambda([this]()
                            {
                                return CharacterPtr.IsValid() ? FText::FromString(CharacterPtr->GetInspectReadout()) : FText::GetEmpty();
                            })
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 10.f, 0.f, 0.f))
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(12))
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

        // 7. BOTTOM: Cinema Subtitles & Dialogue Choice Panel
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
                const bool bShow = StoryPtr.IsValid() && StoryPtr->HasActiveDialogue()
                    && !StoryPtr->IsAnyConsoleOpen() && !StoryPtr->IsEndingActive()
                    && (!CharacterPtr.IsValid() || (!CharacterPtr->IsInspectingProp() && !CharacterPtr->IsJournalOpen()));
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
                                .Font(MakeCJKFont(16))
                                .ColorAndOpacity(AccentAmber)
                                .Text_Lambda([this]()
                                {
                                    return StoryPtr.IsValid() ? FText::FromString(StoryPtr->GetActiveDialogue().Speaker) : FText::GetEmpty();
                                })
                            ]
                            + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(14.f, 0.f, 0.f, 0.f)).VAlign(VAlign_Center)
                            [
                                SNew(STextBlock)
                                .Font(MakeCJKFont(14))
                                .ColorAndOpacity(AccentTeal)
                                .Text_Lambda([this]()
                                {
                                    return StoryPtr.IsValid() ? FText::FromString(TEXT("· ") + StoryPtr->GetActiveDialogue().Title) : FText::GetEmpty();
                                })
                            ]
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 10.f, 0.f, 0.f))
                        [
                            SNew(STextBlock)
                            .Font(MakeCJKFont(16))
                            .ColorAndOpacity(TextPrimary)
                            .AutoWrapText(true)
                            .Text_Lambda([this]()
                            {
                                return StoryPtr.IsValid() ? FText::FromString(StoryPtr->GetActiveDialogue().Body) : FText::GetEmpty();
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
                            .Text(FText::FromString(TEXT("按 [Space / E / Esc] 收起字幕")))
                        ]
                    ],
                    PanelBgDeep, AccentAmber, FMargin(26.f, 18.f), 7.5f, 12.f)
            ]
        ]

        // 8. FULL-CENTER: Tab 望潮号调查板 & 随身手记 (3-Section Case Board)
        + SOverlay::Slot()
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Center)
        .Padding(FMargin(60.f))
        [
            SNew(SBorder)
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
                    SNew(SBox).WidthOverride(860.f).MaxDesiredHeight(610.f)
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
                                .Text(FText::FromString(TEXT("阿澄的调查板 // 望潮号航行核查与声纹档案")))
                            ]
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                            [
                                SNew(STextBlock)
                                .Font(MakeCJKFont(12))
                                .ColorAndOpacity(TextMuted)
                                .Text(FText::FromString(TEXT("[Tab / Esc] 关闭   [F5] 保存   [F9] 读取")))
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
                                return FText::FromString(FString::Printf(TEXT("当前舱室：%s  ｜  %s  ｜  %s"),
                                    *StoryPtr->GetCurrentRoomDisplayName(), RouteStr, ChStr));
                            })
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 12.f))
                        [
                            SNew(SHorizontalBox)
                            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
                            [
                                SNew(SButton)
                                .ButtonColorAndOpacity_Lambda([this]()
                                {
                                    return (ActiveJournalTab == 0)
                                        ? FSlateColor(FLinearColor(0.14f, 0.42f, 0.38f, 1.f))
                                        : FSlateColor(FLinearColor(0.07f, 0.12f, 0.15f, 0.95f));
                                })
                                .ContentPadding(FMargin(12.f, 8.f))
                                .OnClicked_Lambda([this]() { ActiveJournalTab = 0; RebuildDynamicSections(); return FReply::Handled(); })
                                [
                                    SNew(STextBlock).Font(MakeCJKFont(14)).Justification(ETextJustify::Center)
                                    .ColorAndOpacity_Lambda([this, TextMuted]() { return FSlateColor(ActiveJournalTab == 0 ? FLinearColor::White : TextMuted); })
                                    .Text(FText::FromString(TEXT("航行核查记与关键物证")))
                                ]
                            ]
                            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
                            [
                                SNew(SButton)
                                .ButtonColorAndOpacity_Lambda([this]()
                                {
                                    return (ActiveJournalTab == 1)
                                        ? FSlateColor(FLinearColor(0.14f, 0.42f, 0.38f, 1.f))
                                        : FSlateColor(FLinearColor(0.07f, 0.12f, 0.15f, 0.95f));
                                })
                                .ContentPadding(FMargin(12.f, 8.f))
                                .OnClicked_Lambda([this]() { ActiveJournalTab = 1; RebuildDynamicSections(); return FReply::Handled(); })
                                [
                                    SNew(STextBlock).Font(MakeCJKFont(14)).Justification(ETextJustify::Center)
                                    .ColorAndOpacity_Lambda([this, TextMuted]() { return FSlateColor(ActiveJournalTab == 1 ? FLinearColor::White : TextMuted); })
                                    .Text_Lambda([this]()
                                    {
                                        const int32 C = StoryPtr.IsValid() ? StoryPtr->GetUnlockedAcoustics().Num() : 0;
                                        return FText::FromString(FString::Printf(TEXT("声纹收录册（%d / 8）"), C));
                                    })
                                ]
                            ]
                            + SHorizontalBox::Slot().FillWidth(1.f)
                            [
                                SNew(SButton)
                                .ButtonColorAndOpacity_Lambda([this]()
                                {
                                    return (ActiveJournalTab == 2)
                                        ? FSlateColor(FLinearColor(0.14f, 0.42f, 0.38f, 1.f))
                                        : FSlateColor(FLinearColor(0.07f, 0.12f, 0.15f, 0.95f));
                                })
                                .ContentPadding(FMargin(12.f, 8.f))
                                .OnClicked_Lambda([this]() { ActiveJournalTab = 2; RebuildDynamicSections(); return FReply::Handled(); })
                                [
                                    SNew(STextBlock).Font(MakeCJKFont(14)).Justification(ETextJustify::Center)
                                    .ColorAndOpacity_Lambda([this, TextMuted]() { return FSlateColor(ActiveJournalTab == 2 ? FLinearColor::White : TextMuted); })
                                    .Text_Lambda([this]()
                                    {
                                        const int32 E = StoryPtr.IsValid() ? StoryPtr->GetUnlockedEndings().Num() : 0;
                                        return FText::FromString(FString::Printf(TEXT("七重归港档案（%d / 7）"), E));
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
                return (CharacterPtr.IsValid() && CharacterPtr->IsTitleScreenActive())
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
                return (CharacterPtr.IsValid() && CharacterPtr->IsPauseMenuOpen())
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })
            .BorderImage(WhiteBrush)
            .BorderBackgroundColor(FLinearColor(0.01f, 0.02f, 0.025f, 0.74f))
            .HAlign(HAlign_Center)
            .VAlign(VAlign_Center)
            [
                SAssignNew(PauseBodyBox, SVerticalBox)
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
                    .Text(FText::FromString(TEXT("AIRLOCK PRESSURE EQUALIZATION // 望潮号气闸舱转运")))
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
                        return CharacterPtr.IsValid() ? FText::FromString(CharacterPtr->GetAirlockStatusText()) : FText::GetEmpty();
                    })
                ]
            ]
        ]
    ];

    RebuildDynamicSections();
}

void SAftertoneHUD::RebuildDynamicSections()
{
    if (!StoryPtr.IsValid()) return;

    RebuildDuplexPanel();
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

    // Rebuild dialogue choices
    if (ChoicesBox.IsValid())
    {
        ChoicesBox->ClearChildren();
        const FAftertoneDialogueCard& Card = StoryPtr->GetActiveDialogue();
        for (int32 i = 0; i < Card.Choices.Num(); ++i)
        {
            const FAftertoneDialogueChoice Opt = Card.Choices[i];
            ChoicesBox->AddSlot()
            .AutoHeight()
            .Padding(FMargin(0.f, 4.f))
            [
                SNew(SButton)
                .ButtonColorAndOpacity(FLinearColor(0.10f, 0.22f, 0.24f, 0.95f))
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
                        .ColorAndOpacity(FLinearColor(0.95f, 0.85f, 0.50f, 1.f))
                        .Text(FText::FromString(FString::Printf(TEXT("[%s] %s"), *Opt.HotkeyHint, *Opt.Label)))
                    ]
                    + SVerticalBox::Slot().AutoHeight().Padding(FMargin(10.f, 0.f, 10.f, 6.f))
                    [
                        SNew(STextBlock)
                        .Font(MakeCJKFont(12))
                        .ColorAndOpacity(FLinearColor(0.76f, 0.84f, 0.84f, 1.f))
                        .AutoWrapText(true)
                        .Text(FText::FromString(Opt.Detail))
                    ]
                ]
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
                            SNew(STextBlock).Font(MakeCJKFont(11)).Justification(ETextJustify::Center)
                            .ColorAndOpacity(bGot ? FLinearColor(0.32f, 0.98f, 0.70f, 1.f) : FLinearColor(0.42f, 0.50f, 0.52f, 1.f))
                            .Text(FText::FromString(FString::Printf(TEXT("%s %s"), bGot ? TEXT("✓") : TEXT("○"), EvidenceItems[k].Label)))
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
                                .Text(FText::FromString(E.Title))
                            ]
                            + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 0.f))
                            [
                                SNew(STextBlock)
                                .Font(MakeCJKFont(13))
                                .ColorAndOpacity(FLinearColor(0.86f, 0.90f, 0.89f, 1.f))
                                .AutoWrapText(true)
                                .Text(FText::FromString(E.Text))
                            ]
                        ]
                    ];
                }
            }
            else if (ActiveJournalTab == 1)
            {
                // Tab 1: 8 Key Station Acoustic Signatures Archive
                const auto& Catalog = UAftertoneStorySubsystem::GetAcousticArchiveCatalog();
                const int32 ArchiveCount = StoryPtr->GetUnlockedAcoustics().Num();
                const int32 VoyageCount = StoryPtr->GetVoyageAcousticCount();
                JournalEntriesBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 12.f))
                [
                    SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.05f, 0.10f, 0.12f, 0.95f)).Padding(FMargin(14.f, 10.f))
                    [
                        SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor(0.36f, 0.88f, 0.80f, 1.f)).AutoWrapText(true)
                        .Text(FText::FromString(FString::Printf(
                            TEXT("望潮号声纹档案库：跨周目累计收录 %d / 8（本航次收录 %d 处）。切换 [Q / 右键] 进入舱壁接触拾音，靠近微震源并对准示波中心框保持 1.3 秒即可锁定归档。"),
                            ArchiveCount, VoyageCount)))
                    ]
                ];

                for (const FAftertoneAcousticSignatureDef& Def : Catalog)
                {
                    const bool bArchived = StoryPtr->HasAcousticInArchive(Def.Id);
                    const bool bThisRun = StoryPtr->HasAcousticInCurrentVoyage(Def.Id);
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
                                + SHorizontalBox::Slot().FillWidth(1.f)
                                [
                                    SNew(STextBlock).Font(MakeCJKFont(15))
                                    .ColorAndOpacity(bArchived ? FLinearColor(0.30f, 0.98f, 0.68f, 1.f) : FLinearColor(0.55f, 0.64f, 0.66f, 1.f))
                                    .Text(FText::FromString(bArchived ? (TEXT("● ") + Def.Title) : TEXT("○ 未收录声纹信号")))
                                ]
                                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                                [
                                    SNew(STextBlock).Font(MakeCJKFont(11))
                                    .ColorAndOpacity(bThisRun ? FLinearColor(0.96f, 0.78f, 0.34f, 1.f) : FLinearColor(0.58f, 0.68f, 0.70f, 1.f))
                                    .Text(FText::FromString(bThisRun ? (TEXT("[本航次已录] ") + Def.SectorHint) : Def.SectorHint))
                                ]
                            ]
                            + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 0.f))
                            [
                                SNew(STextBlock).Font(MakeCJKFont(13)).AutoWrapText(true)
                                .ColorAndOpacity(bArchived ? FLinearColor(0.86f, 0.92f, 0.90f, 1.f) : FLinearColor(0.56f, 0.64f, 0.66f, 1.f))
                                .Text(FText::FromString(bArchived
                                    ? Def.Description
                                    : TEXT("尚未在接触拾音模式锁定该扇区的核心结构微震，建议靠近扇区关键舱壁或管线仔细监听。")))
                            ]
                        ]
                    ];
                }
            }
            else
            {
                // Tab 2: 7-Ending Gallery with Post-First-Clear Non-Spoiler Directional Route Hints
                struct FEndHintDef { const TCHAR* Id; const TCHAR* Title; const TCHAR* RouteTag; const TCHAR* Hint; };
                static const FEndHintDef All7[7] = {
                    { TEXT("allhands"),     TEXT("八个签名"),           TEXT("A1 线 · 全员生还"), TEXT("分支指引：A 路唤醒岑遥并设法取得轮班宿舍折叠气囊，在泵房保住检修井、接出梁秋后再带走苗圃全部六个孩子。") },
                    { TEXT("lifeline"),     TEXT("手掌的温度"),         TEXT("A1 线 · 抉择"),     TEXT("分支指引：A 路在泵房优先保住检修井并拉起梁秋，未携带折叠气囊时在第七苗圃完成撤离编组。") },
                    { TEXT("nursery"),      TEXT("六把小椅子"),         TEXT("A2 线 · 紧急绕行"), TEXT("分支指引：A 路在泵房分流阀优先保住第七苗圃，钻入上层维修通风管突破失压封锁并在 ECLSS-07 救出全部六个孩子。") },
                    { TEXT("public"),       TEXT("一段不可撤回的录音"), TEXT("B1 线 · 公开原档"), TEXT("分支指引：B 路修复货运升降井并在档案库选择事故取证，备齐 00:17 铜盘签章后在外环发报完整原始母盘。") },
                    { TEXT("redacted"),     TEXT("不公开的姓名"),       TEXT("B1 线 · 护童脱敏"), TEXT("分支指引：B 路选择事故取证后，借助宿舍旧物或在 MAG/09 实时 1kHz 覆写保护儿童姓名，再发出验签广播。") },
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
                        .Text(FText::FromString(bShowHints
                            ? FString::Printf(TEXT("七重归港结局档案：已达成 %d / 7。已为你解锁其余未达成结局的方向性分支指引（不含结局剧透）。"), Unlocked.Num())
                            : TEXT("七重归港结局档案：已达成 0 / 7。为保护首周目沉浸体验，完成首次航次归港后将自动显示其余分支的方向性探索指引。")))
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
                                        ? FString::Printf(TEXT("★ 归港档案 %02d // 《%s》"), i + 1, All7[i].Title)
                                        : FString::Printf(TEXT("○ 未解锁归港档案（%02d）"), i + 1)))
                                ]
                                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                                [
                                    SNew(STextBlock).Font(MakeCJKFont(11))
                                    .ColorAndOpacity(bGot ? FLinearColor(0.32f, 0.98f, 0.70f, 1.f) : FLinearColor(0.52f, 0.62f, 0.64f, 1.f))
                                    .Text(FText::FromString((bGot || bShowHints) ? All7[i].RouteTag : TEXT("待探索")))
                                ]
                            ]
                            + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 0.f))
                            [
                                SNew(STextBlock).Font(MakeCJKFont(13)).AutoWrapText(true)
                                .ColorAndOpacity(bGot ? FLinearColor(0.86f, 0.92f, 0.90f, 1.f) : FLinearColor(0.62f, 0.70f, 0.72f, 1.f))
                                .Text(FText::FromString(bGot
                                    ? TEXT("该航次结局已永久记入东海回收港归港档案。")
                                    : (bShowHints ? All7[i].Hint : TEXT("顺着你在望潮号听见的回声与直觉做决定吧。"))))
                            ]
                        ]
                    ];
                }
            }
        }
    }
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
            .Text(FText::FromString(Label))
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
            .Text(FText::FromString(FString::Printf(TEXT("气量 %.0f MPa·L · 目标 %.1f MPa"), GasPV, TargetMPa)))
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
        [ SNew(STextBlock).Font(MakeCJKFont(19)).ColorAndOpacity(Teal).Text(FText::FromString(TEXT("望潮号 // COM/02  信标回线校验台"))) ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->CloseDuplexConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("暂时离开 [Esc]"))) ]
        ]
    ];

    DuplexBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 8.f, 0.f, 12.f))
    [
        SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(D.bMuted ? Teal : Red)
        .Text(FText::FromString(D.bMuted
            ? TEXT("监听喇叭状态：● 已断开回放（可独立收听 A / B 两条回线）")
            : TEXT("监听喇叭状态：● 正在循环播报“望潮号，全员撤离” —— 遮盖了真实回声")))
    ];

    TSharedRef<SVerticalBox> TapeTable = SNew(SVerticalBox);
    TapeTable->AddSlot().AutoHeight().Padding(FMargin(10.f, 8.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f) [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("你发出的问讯"))) ]
        + SHorizontalBox::Slot().FillWidth(1.f) [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Teal).Text(FText::FromString(TEXT("回线 A 纸带"))) ]
        + SHorizontalBox::Slot().FillWidth(1.f) [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Teal).Text(FText::FromString(TEXT("回线 B 纸带"))) ]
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
            [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("▶ 拨断红色开关：断开“全员撤离”回放监听"))) ]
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
                [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("敲击问讯 1：短 · 长 · 短"))) ]
            ]
            + SHorizontalBox::Slot().FillWidth(1.f)
            [
                SNew(SButton).ButtonColorAndOpacity(D.CallsSent.Contains(TEXT("LSS")) ? FLinearColor(0.18f, 0.42f, 0.40f, 1.f) : FLinearColor(0.11f, 0.24f, 0.26f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->DuplexSendCall(TEXT("LSS")); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("敲击问讯 2：长 · 短 · 短"))) ]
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
                    [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("试听回线 A 声音"))) ]
                ]
                + SHorizontalBox::Slot().FillWidth(1.f)
                [
                    SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.10f, 0.16f, 0.18f, 1.f))
                    .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->DuplexListenLine(1); return FReply::Handled(); })
                    [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("试听回线 B 声音"))) ]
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
                    [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("✓ 接通 A 路（这是活人回话）"))) ]
                ]
                + SHorizontalBox::Slot().FillWidth(1.f)
                [
                    SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.44f, 0.36f, 1.f))
                    .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->DuplexVerifyLine(1); return FReply::Handled(); })
                    [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("✓ 接通 B 路（这是活人回话）"))) ]
                ]
            ];
        }
    }
    DuplexBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 12.f, 0.f, 0.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(D.bWarn ? Red : FLinearColor(0.86f, 0.90f, 0.89f, 1.f)).AutoWrapText(true).Text(FText::FromString(D.StatusText)) ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(12.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->DuplexHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("设备提示"))) ]
        ]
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
    const FLinearColor Red(0.95f, 0.30f, 0.22f, 1.f);

    const float TotalPV = P.MainMPa * 20.0f + P.SubMPa * 60.0f;

    PressureBodyBox->AddSlot().AutoHeight()
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f)
        [ SNew(STextBlock).Font(MakeCJKFont(18)).ColorAndOpacity(Teal).Text(FText::FromString(TEXT("潮汐泵房 // HYD/04  玻意耳非对称容积均压台"))) ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->ClosePressureConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("暂时离开 [Esc]"))) ]
        ]
    ];

    PressureBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 8.f, 0.f, 10.f))
    [
        SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(P.bBypassLeakOpen ? Red : Amber)
        .Text(FText::FromString(FString::Printf(TEXT("等温气量遥测：P_A·20 + P_B·60 = %.0f MPa·L   ｜   连通预测压 %.2f MPa   ｜   N2 辅助瓶剩余：%d"),
            TotalPV, TotalPV / 80.0f, P.N2ChargesLeft)))
    ];

    PressureBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 14.f))
    [
        // Exact 1 : 3 : 1 inner fill widths (82px : 246px : 82px) & unified 0..8 MPa vertical scale -> colored area = exact gas mass P*V!
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().HAlign(HAlign_Center).Padding(FMargin(8.f, 0.f, 16.f, 0.f))
        [ BuildTankColumn(TEXT("主缸 A (20 L)"), P.MainMPa, 8.0f, 4.0f, 20.0f, 90.f, Amber) ]
        + SHorizontalBox::Slot().FillWidth(1.f).HAlign(HAlign_Center).Padding(FMargin(8.f, 0.f, 8.f, 0.f))
        [ BuildTankColumn(TEXT("副缸 B (60 L · 3倍容积)"), P.SubMPa, 8.0f, 4.0f, 60.0f, 254.f, Teal) ]
        + SHorizontalBox::Slot().AutoWidth().HAlign(HAlign_Center).Padding(FMargin(16.f, 0.f, 8.f, 0.f))
        [ BuildTankColumn(TEXT("旁通罐 (20 L)"), P.BypassMPa, 8.0f, 0.0f, 20.0f, 90.f, Red) ]
    ];

    PressureBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
        [
            SNew(SButton)
            .ButtonColorAndOpacity(P.bBypassLeakOpen ? FLinearColor(0.68f, 0.18f, 0.14f, 1.f) : FLinearColor(0.14f, 0.36f, 0.30f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PressureToggleBypassValve(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(P.bBypassLeakOpen ? TEXT("关断旁通漏气阀") : TEXT("✓ 旁通支路已密封"))) ]
        ]
        + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.34f, 0.46f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PressureRecoverBypass(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Blue).Text(FText::FromString(TEXT("压气泵抽回旁通余压 → 副缸 B"))) ]
        ]
        + SHorizontalBox::Slot().FillWidth(1.f)
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PressureDrainBypassTank(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("直接排空旁通罐"))) ]
        ]
    ];

    PressureBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 8.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.2f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.32f, 0.50f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PressureInjectN2(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Blue).Text(FText::FromString(FString::Printf(TEXT("注入 N2 辅助储瓶（余 %d）"), P.N2ChargesLeft))) ]
        ]
        + SHorizontalBox::Slot().FillWidth(1.3f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.46f, 0.34f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PressureEqualizeBoyle(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("▶ 打开双缸等温连通平衡阀"))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.22f, 0.20f, 0.18f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PressureTransfer(-1.0f); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("微调泄压"))) ]
        ]
    ];

    const bool bNeedReset = (P.N2ChargesLeft <= 0 && TotalPV < 308.0f && P.BypassMPa <= 0.05f);
    PressureBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 8.f, 0.f, 0.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(P.bWarn ? Red : FLinearColor(0.88f, 0.92f, 0.90f, 1.f)).AutoWrapText(true).Text(FText::FromString(P.StatusText)) ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(10.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(bNeedReset ? FLinearColor(0.62f, 0.24f, 0.14f, 1.f) : FLinearColor(0.20f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PressureReset(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(bNeedReset ? FLinearColor::White : Amber).Text(FText::FromString(TEXT("↺ 重置均压台"))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(8.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PressureHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("公式参考"))) ]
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
        [ SNew(STextBlock).Font(MakeCJKFont(19)).ColorAndOpacity(Green).Text(FText::FromString(TEXT("第七苗圃 // ACU/12  隔门声纹耦合器"))) ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->CloseResonanceConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("暂时离开 [Esc]"))) ]
        ]
    ];

    ResonanceBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 8.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f)
        [
            SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Amber)
            .Text(FText::FromString(R.bManualKnockStage
                ? TEXT("阶段 2 / 2：声道已锁定！请亲手敲出「三短一长」（· · · ━）确认身份")
                : FString::Printf(TEXT("阶段 1 / 2 · 通道 %d / 2　｜　黄色虚线：门内声纹　　青绿实线：本机波形"), R.ChannelIndex + 1)))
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
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(FString::Printf(TEXT("频率：%d Hz（波峰 %d）"), R.Cycles * 25, R.Cycles))) ]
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
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(FString::Printf(TEXT("相位：%d°"), R.Phase * 45))) ]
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
                [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("试听门内接收声纹"))) ]
            ]
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
            [
                SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.10f, 0.18f, 0.20f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->ResonanceAudition(false); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("试听本机声纹"))) ]
            ]
            + SHorizontalBox::Slot().FillWidth(1.2f)
            [
                SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.12f, 0.44f, 0.32f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->ResonanceLockChannel(); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("✓ 锁定当前声道"))) ]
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
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("已敲节拍（目标：短·短·短·长）："))) ]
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
                [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("● 短敲一下（·）"))) ]
            ]
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
            [
                SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.18f, 0.36f, 0.44f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->ResonanceTapKnock(true); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("━ 长敲一下（━）"))) ]
            ]
            + SHorizontalBox::Slot().AutoWidth()
            [
                SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.22f, 0.22f, 0.24f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->ResonanceClearKnock(); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("清空重敲"))) ]
            ]
        ];
    }

    ResonanceBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 10.f, 0.f, 0.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(R.bWarn ? Red : FLinearColor(0.86f, 0.92f, 0.89f, 1.f)).AutoWrapText(true).Text(FText::FromString(R.StatusText)) ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(12.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->ResonanceHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("设备提示"))) ]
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
        [ SNew(STextBlock).Font(MakeCJKFont(19)).ColorAndOpacity(Brass).Text(FText::FromString(TEXT("逃生艇坞 // SIG/10  舷侧黄铜手动信号灯"))) ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->CloseLampConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("暂时离开 [Esc]"))) ]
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
                [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Teal).Text(FText::FromString(TEXT("左手手套粉笔记号（老严收货码）："))) ]
                + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
                [ BuildMorseStrip(TEXT("SLS"), Teal) ]
            ]
            + SVerticalBox::Slot().AutoHeight()
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 16.f, 0.f))
                [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Brass).Text(FText::FromString(TEXT("当前已编排灯光节拍（3 拍）："))) ]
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
            [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(Brass).Text(FText::FromString(TEXT("● 短闪（·）"))) ]
        ]
        + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.28f, 0.24f, 0.14f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->LampAddBeat(true); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(Brass).Text(FText::FromString(TEXT("━ 长闪（━）"))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.18f, 0.20f, 0.22f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->LampUndoBeat(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("退一拍"))) ]
        ]
    ];

    LampBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 10.f))
    [
        SNew(SButton)
        .ButtonColorAndOpacity((L.CodeInput.Len() == 3) ? FLinearColor(0.14f, 0.48f, 0.36f, 1.f) : FLinearColor(0.12f, 0.16f, 0.18f, 1.f))
        .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->LampTransmit(); return FReply::Handled(); })
        [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("▶ 合闸向窗外“潮汛号”发送收货灯号"))) ]
    ];

    LampBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 10.f, 0.f, 0.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(L.bWarn ? Red : FLinearColor(0.88f, 0.90f, 0.89f, 1.f)).AutoWrapText(true).Text(FText::FromString(L.StatusText)) ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(12.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->LampHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Brass).Text(FText::FromString(TEXT("灯光提示"))) ]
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

    CircuitBodyBox->AddSlot().AutoHeight()
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 12.f, 0.f)).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(18)).ColorAndOpacity(Amber).AutoWrapText(true).Text(FText::FromString(TEXT("货运升降井 // PWR/06  48V 直流母线与继电保护柜"))) ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->CloseCircuitConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("暂时离开 [Esc]"))) ]
        ]
    ];

    if (!C.bFaultCut)
    {
        CircuitBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 8.f, 0.f, 12.f))
        [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Teal).Text(FText::FromString(TEXT("阶段 1 / 2 · 绝缘阻值排查（合格阈值 ≥ 5.0 MΩ）：逐一点击支路测量，隔离漏电支路"))) ];

        static const TCHAR* FeedNames[4] = { TEXT("A 制动线圈"), TEXT("B 升降伺服"), TEXT("C 检修灯带"), TEXT("D 冷却循环") };
        static const float FeedOhms[4] = { 14.6f, 12.8f, 0.2f, 16.1f };

        TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
        for (int32 i = 0; i < 4; ++i)
        {
            const bool bProbed = (C.ProbedMask & (1 << i)) != 0;
            const bool bSel = (C.SelectedFeed == i);
            const bool bBad = bProbed && (FeedOhms[i] < 5.0f);
            Row->AddSlot().FillWidth(1.f).Padding(FMargin(i == 0 ? 0.f : 8.f, 0.f, 0.f, 0.f))
            [
                SNew(SButton)
                .ButtonColorAndOpacity(bSel ? FLinearColor(0.24f, 0.36f, 0.38f, 1.f) : FLinearColor(0.08f, 0.14f, 0.16f, 1.f))
                .OnClicked_Lambda([this, i]() { if (StoryPtr.IsValid()) StoryPtr->CircuitProbeFeed(i); return FReply::Handled(); })
                [
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(4.f, 8.f))
                    [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(FeedNames[i])) ]
                    + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(4.f, 6.f))
                    [
                        SNew(STextBlock).Font(MakeCJKFont(20))
                        .ColorAndOpacity(bBad ? Red : (bProbed ? Teal : FLinearColor(0.55f, 0.62f, 0.64f, 1.f)))
                        .Text(FText::FromString(bProbed ? FString::Printf(TEXT("%.1f MΩ"), FeedOhms[i]) : TEXT("— MΩ")))
                    ]
                    + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(4.f, 4.f, 4.f, 8.f))
                    [
                        SNew(STextBlock).Font(MakeCJKFont(12))
                        .ColorAndOpacity(bBad ? Red : (bProbed ? Teal : FLinearColor(0.62f, 0.70f, 0.72f, 1.f)))
                        .Text(FText::FromString(bBad ? TEXT("严重漏电！") : (bProbed ? TEXT("绝缘正常") : TEXT("点击测量"))))
                    ]
                ]
            ];
        }
        CircuitBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 14.f)) [ Row ];

        CircuitBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f))
        [
            SNew(SButton)
            .ButtonColorAndOpacity((C.SelectedFeed >= 0) ? FLinearColor(0.72f, 0.20f, 0.16f, 1.f) : FLinearColor(0.14f, 0.18f, 0.20f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->CircuitIsolateSelected(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("▶ 拉闸隔离所选故障支路"))) ]
        ];
    }
    else
    {
        const float Watts = StoryPtr->GetCircuitTotalWatts();
        const float Amps = StoryPtr->GetCircuitTotalAmps();
        const bool bOver = (Amps > 30.05f);

        CircuitBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 8.f, 0.f, 10.f))
        [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Teal).Text(FText::FromString(TEXT("阶段 2 / 2 · 48V 直流母线功率减载（直流功率公式 I = P / 48V，断路器上限 30.0 A = 1440 W）"))) ];

        CircuitBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 12.f))
        [
            SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.06f, 0.10f, 0.12f, 1.f)).Padding(FMargin(14.f, 10.f))
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 16.f, 0.f))
                [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(bOver ? Red : Teal).Text(FText::FromString(TEXT("48V 总电流表"))) ]
                + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
                [
                    SNew(SBox).HeightOverride(18.f)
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
                            // 30.0 A / 42.0 A breaker trip threshold line (71.4%)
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
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(16.f, 0.f, 0.f, 0.f))
                [
                    SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(bOver ? Red : Teal)
                    .Text(FText::FromString(FString::Printf(TEXT("%.0f W → %.1f / 30.0 A  %s"), Watts, Amps, bOver ? TEXT("［过载跳闸］") : TEXT("［安全］"))))
                ]
            ]
        ];

        static const TCHAR* LoadNames[4] = {
            TEXT("L-01 货梯主电机\n960 W（20 A）"),
            TEXT("L-02 轨道锁紧\n240 W（5 A）"),
            TEXT("L-03 深井抽风机\n384 W（8 A）"),
            TEXT("L-04 冷库除霜器\n432 W（9 A）")
        };
        TSharedRef<SHorizontalBox> LRow = SNew(SHorizontalBox);
        for (int32 i = 0; i < 4; ++i)
        {
            const bool bOn = C.BusAssign.IsValidIndex(i) && (C.BusAssign[i] != 0);
            LRow->AddSlot().FillWidth(1.f).Padding(FMargin(i == 0 ? 0.f : 8.f, 0.f, 0.f, 0.f))
            [
                SNew(SButton)
                .ButtonColorAndOpacity(bOn ? FLinearColor(0.14f, 0.34f, 0.32f, 1.f) : FLinearColor(0.14f, 0.14f, 0.16f, 1.f))
                .OnClicked_Lambda([this, i]() { if (StoryPtr.IsValid()) StoryPtr->CircuitToggleLoad(i); return FReply::Handled(); })
                [
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(4.f, 6.f))
                    [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(LoadNames[i])) ]
                    + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(4.f, 2.f, 4.f, 6.f))
                    [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(bOn ? Teal : Amber).Text(FText::FromString(bOn ? TEXT("● 合闸供电") : TEXT("○ 已断电减载"))) ]
                ]
            ];
        }
        CircuitBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 12.f)) [ LRow ];

        CircuitBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f))
        [
            SNew(SButton)
            .ButtonColorAndOpacity(!bOver ? FLinearColor(0.14f, 0.48f, 0.34f, 1.f) : FLinearColor(0.24f, 0.14f, 0.14f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->CircuitEnergize(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("▶ 合上 48V 主断路器 · 起升封存货台"))) ]
        ];
    }

    CircuitBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 12.f, 0.f, 0.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(C.bWarn ? Red : FLinearColor(0.88f, 0.90f, 0.89f, 1.f)).AutoWrapText(true).Text(FText::FromString(C.StatusText)) ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(12.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->CircuitHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("配电提示"))) ]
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
        [ SNew(STextBlock).Font(MakeCJKFont(19)).ColorAndOpacity(Cyan).Text(FText::FromString(TEXT("外环天线观景廊 // RF/17  双基线远距测向仪"))) ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->CloseSignalConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("暂时离开 [Esc]"))) ]
        ]
    ];

    SignalBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 6.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f)
        [
            SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Amber)
            .Text(FText::FromString(FString::Printf(TEXT("左回波 K03   ｜   中央回波 K07   ｜   右回波 K11     ［阵列 A：%s   阵列 B：%s］"),
                S.bLoggedA ? *FString::Printf(TEXT("%+d° 已采"), S.LoggedAngleA) : TEXT("待采样"),
                S.bLoggedB ? *FString::Printf(TEXT("%+d° 已采"), S.LoggedAngleB) : TEXT("待采样"))))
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
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Cyan).Text(FText::FromString(TEXT("左翼 · 阵列 A"))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(0.f, 0.f, 16.f, 0.f))
        [
            SNew(SButton)
            .ButtonColorAndOpacity(S.ActiveStation == 1 ? FLinearColor(0.14f, 0.40f, 0.48f, 1.f) : FLinearColor(0.10f, 0.16f, 0.18f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->SignalSelectStation(1); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Cyan).Text(FText::FromString(TEXT("右翼 · 阵列 B"))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 10.f, 0.f))
        [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Pct >= 82 ? Green : Amber).Text(FText::FromString(FString::Printf(TEXT("方位 %+d°  场强 %d%%"), CurAng, Pct))) ]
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
            [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Cyan).Text(FText::FromString(Steps[i].Txt)) ]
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
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("◎ 记录当前方位（≥82%）"))) ]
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
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("✓ 核验锁定信标"))) ]
        ]
    ];

    SignalBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 10.f, 0.f, 0.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(S.bWarn ? Red : FLinearColor(0.88f, 0.90f, 0.89f, 1.f)).AutoWrapText(true).Text(FText::FromString(S.StatusText)) ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(12.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->SignalHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("测向提示"))) ]
        ]
    ];
}

void SAftertoneHUD::RebuildPipePanel()
{
    if (!PipeBodyBox.IsValid() || !StoryPtr.IsValid()) return;
    const FAftertonePipeState& P = StoryPtr->GetPipeState();
    if (!P.bOpen)
    {
        if (bPipeStage2Built || PipeBodyBox->GetChildren()->Num() > 0)
        {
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
    bPipeStage2Built = false;
    LastPipeKnockSeq.Empty();
    PipeMorseSlot.Reset();
    PipeBodyBox->ClearChildren();

    const float Tot = StoryPtr->GetPipeTotalKPa();
    const float O2Pct = StoryPtr->GetPipeO2Pct();
    const float CO2Pct = StoryPtr->GetPipeCO2Pct();

    PipeBodyBox->AddSlot().AutoHeight()
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f)
        [ SNew(STextBlock).Font(MakeCJKFont(18)).ColorAndOpacity(Green).Text(FText::FromString(TEXT("第七苗圃 // ECLSS-07  航天混气生保与实时节拍门禁台"))) ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->ClosePipeConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("暂时离开 [Esc]"))) ]
        ]
    ];

    if (!P.bGasSafeLocked)
    {
        PipeBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 8.f, 0.f, 10.f))
        [
            SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.05f, 0.08f, 0.10f, 1.f)).Padding(FMargin(16.f, 12.f))
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 3.f))
                [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity((O2Pct >= 19.5f && O2Pct <= 23.5f) ? Green : Red)
                  .Text(FText::FromString(FString::Printf(TEXT("氧气分压 O2：%.0f kPa（占比 %.1f%%）   %s"), P.O2kPa, O2Pct, O2Pct > 23.5f ? TEXT("［纯氧爆燃/中毒警告!］") : (O2Pct < 19.5f ? TEXT("［缺氧］") : TEXT("［安全窗 ✓］"))))) ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 3.f))
                [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(Blue)
                  .Text(FText::FromString(FString::Printf(TEXT("氮气稀释 N2：%.0f kPa（总气压 %.1f kPa，常压目标 95–105 kPa）"), P.N2kPa, Tot))) ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 3.f))
                [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(CO2Pct < 0.5f ? Green : Red)
                  .Text(FText::FromString(FString::Printf(TEXT("二氧化碳 CO2：%.1f kPa（占比 %.2f%%）  LiOH 滤芯：%s"), P.CO2kPa, CO2Pct, P.bLiOHScrubberOn ? TEXT("已投入吸附 ✓") : TEXT("未投入［超标!］")))) ]
            ]
        ];

        PipeBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 6.f, 0.f))
            [ SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.28f, 0.16f, 0.14f, 1.f)).OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeAdjustO2(-10.f); return FReply::Handled(); }) [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("O2 -10 kPa"))) ] ]
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 6.f, 0.f))
            [ SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.18f, 0.24f, 0.24f, 1.f)).OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeAdjustO2(-4.f); return FReply::Handled(); }) [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("O2 -4 kPa"))) ] ]
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 12.f, 0.f))
            [ SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.34f, 0.26f, 1.f)).OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeAdjustO2(5.f); return FReply::Handled(); }) [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Green).Text(FText::FromString(TEXT("O2 +5 kPa"))) ] ]
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 6.f, 0.f))
            [ SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.24f, 0.36f, 1.f)).OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeAdjustN2(-10.f); return FReply::Handled(); }) [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Blue).Text(FText::FromString(TEXT("N2 -10 kPa"))) ] ]
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 6.f, 0.f))
            [ SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.15f, 0.28f, 0.42f, 1.f)).OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeAdjustN2(5.f); return FReply::Handled(); }) [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Blue).Text(FText::FromString(TEXT("N2 +5 kPa"))) ] ]
            + SHorizontalBox::Slot().FillWidth(1.f)
            [ SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.32f, 0.48f, 1.f)).OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeAdjustN2(15.f); return FReply::Handled(); }) [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Blue).Text(FText::FromString(TEXT("N2 +15 kPa"))) ] ]
        ];

        PipeBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 8.f))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
            [
                SNew(SButton).ButtonColorAndOpacity(P.bLiOHScrubberOn ? FLinearColor(0.14f, 0.42f, 0.32f, 1.f) : FLinearColor(0.34f, 0.22f, 0.12f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeToggleScrubber(); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(P.bLiOHScrubberOn ? TEXT("✓ LiOH 二氧化碳滤芯工作中") : TEXT("投入氢氧化锂 (LiOH) CO2 吸附滤芯"))) ]
            ]
            + SHorizontalBox::Slot().FillWidth(1.2f)
            [
                SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.48f, 0.34f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeCommitPressurize(); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("▶ 校验混气并供入第七苗圃"))) ]
            ]
        ];
    }
    else
    {
        // Stage 2: Stable Live Real-Time Hold-Duration Rhythm Door-Knock!
        bPipeStage2Built = true;
        LastPipeKnockSeq = P.KnockSequence;

        PipeBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 10.f, 0.f, 8.f))
        [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Amber).AutoWrapText(true).Text(FText::FromString(TEXT("阶段 2 / 2 · 实拍手敲门禁暗号：按住下方按钮或按住 [空格] 敲出「三短一长」（短 <0.32s / 长 ≥0.32s）"))) ];

        PipeBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 10.f))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 14.f, 0.f))
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Green).Text(FText::FromString(TEXT("已敲节拍："))) ]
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
                [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("● 按住手敲钢门（松开落拍）"))) ]
            ]
            + SHorizontalBox::Slot().AutoWidth()
            [
                SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.22f, 0.22f, 0.24f, 1.f))
                .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeClearKnock(); return FReply::Handled(); })
                [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("重敲"))) ]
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
                return StoryPtr.IsValid() ? FText::FromString(StoryPtr->GetPipeState().StatusText) : FText::GetEmpty();
            })
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(12.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->PipeHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("生保参考"))) ]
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

    TapeEditBodyBox->AddSlot().AutoHeight()
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 12.f, 0.f)).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(Amber).AutoWrapText(true).Text(FText::FromString(TEXT("声纹档案库 // MAG/09 · 16 秒复录与 1kHz 覆写台"))) ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->CloseTapeEditConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("暂时离开 [Esc]"))) ]
        ]
    ];

    TapeEditBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 4.f))
    [
        SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Red)
        .Text_Lambda([this]()
        {
            if (!StoryPtr.IsValid()) return FText::GetEmpty();
            const auto& St = StoryPtr->GetTapeEditState();
            return FText::FromString(FString::Printf(
                TEXT("覆写倒计时：%04.1f s   ｜   走带游标：%04.1f / 16.0 s   ｜   状态：%s"),
                St.LockdownTimerSec, St.PlayheadSec,
                St.bDegaussHeld ? TEXT("● 1kHz 消磁注入中!") : (St.bTransportPlaying ? TEXT("▶ 高速走带监听中") : TEXT("待机"))));
        })
    ];

    TapeEditBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 4.f, 0.f, 8.f))
    [
        SNew(STapeWaveformEditWidget).StorySubsystem(StoryPtr)
    ];

    // Real-time Transport + Hold-to-Degauss Bar (live attributes; widget persists across state broadcasts)
    TapeEditBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 10.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.1f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.42f, 0.32f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->TapeEditStartTransport(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("▶ 启动 16 秒实机走带"))) ]
        ]
        + SHorizontalBox::Slot().FillWidth(1.5f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
        [
            SNew(SButton)
            .ButtonColorAndOpacity_Lambda([this]()
            {
                const bool bHeld = StoryPtr.IsValid() && StoryPtr->GetTapeEditState().bDegaussHeld;
                return bHeld ? FSlateColor(FLinearColor(0.16f, 0.56f, 0.68f, 1.f)) : FSlateColor(FLinearColor(0.46f, 0.18f, 0.16f, 1.f));
            })
            .OnPressed_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->TapeEditSetDegaussHeld(true, 2); })
            .OnReleased_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->TapeEditSetDegaussHeld(false, 2); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("● 按住 1kHz 实时消磁覆写（松开恢复原声）"))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.22f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->TapeEditRewind(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("↺ 倒带重录"))) ]
        ]
    ];

    static const TCHAR* Labels[6] = {
        TEXT("[1] 0.0-2.7s\n00:00 假报零"),
        TEXT("[2] 2.7-5.3s\n00:02 搜救掉头"),
        TEXT("[3] 5.3-8.0s\n00:17 铜盘齿痕"),
        TEXT("[4] 8.0-10.7s\n小穗·小南"),
        TEXT("[5] 10.7-13.3s\n晏晏·豆子"),
        TEXT("[6] 13.3-16.0s\n虾米·阿照"),
    };

    TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
    for (int32 i = 0; i < 6; ++i)
    {
        const bool bCore = (i < 3);
        Row->AddSlot().FillWidth(1.f).Padding(FMargin(i == 0 ? 0.f : 5.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton)
            .ButtonColorAndOpacity_Lambda([this, i, bCore]()
            {
                const bool bRed = StoryPtr.IsValid() && ((StoryPtr->GetTapeEditState().RedactMask & (1 << i)) != 0);
                if (bCore && bRed) return FSlateColor(FLinearColor(0.55f, 0.12f, 0.10f, 1.f));
                return bRed ? FSlateColor(FLinearColor(0.12f, 0.34f, 0.42f, 1.f)) : FSlateColor(FLinearColor(0.08f, 0.13f, 0.16f, 1.f));
            })
            .OnClicked_Lambda([this, i]() { if (StoryPtr.IsValid()) StoryPtr->TapeEditToggleRedact(i); return FReply::Handled(); })
            [
                SNew(STextBlock).Font(MakeCJKFont(11))
                .ColorAndOpacity_Lambda([this, i, bCore, Cyan, Amber, Green]()
                {
                    const bool bRed = StoryPtr.IsValid() && ((StoryPtr->GetTapeEditState().RedactMask & (1 << i)) != 0);
                    return FSlateColor(bRed ? Cyan : (bCore ? Amber : Green));
                })
                .Text_Lambda([this, i]()
                {
                    const bool bRed = StoryPtr.IsValid() && ((StoryPtr->GetTapeEditState().RedactMask & (1 << i)) != 0);
                    return FText::FromString(FString::Printf(TEXT("%s\n%s"), Labels[i], bRed ? TEXT("✓ 1kHz消磁") : TEXT("原声")));
                })
            ]
        ];
    }
    TapeEditBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 2.f, 0.f, 10.f)) [ Row ];

    TapeEditBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f))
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
            SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(FLinearColor::White)
            .Text_Lambda([this]()
            {
                if (!StoryPtr.IsValid()) return FText::GetEmpty();
                const auto& St = StoryPtr->GetTapeEditState();
                const bool bCoreOk = (St.RedactMask & 0x07) == 0;
                const int32 KidBits = (St.RedactMask >> 3) & 0x07;
                return FText::FromString((KidBits == 0x07 && bCoreOk)
                    ? TEXT("▶ 校验 00:17 铁证并封装［脱敏护童广播复录带］")
                    : TEXT("▶ 校验 00:17 铁证并封装［完整实名广播复录带］"));
            })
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
                return StoryPtr.IsValid() ? FText::FromString(StoryPtr->GetTapeEditState().StatusText) : FText::GetEmpty();
            })
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(12.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->TapeEditHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("操作说明"))) ]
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
        [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(Cyan).AutoWrapText(true).Text(FText::FromString(TEXT("塔台导引 // CX-NAV  开普勒轨道交会指挥台（观察上方 270° 窗外潮汛号）"))) ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->CloseOrbitDockConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("离开 [Esc]"))) ]
        ]
    ];

    OrbitDockBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f))
    [
        SNew(STextBlock).Font(MakeCJKFont(13))
        .ColorAndOpacity_Lambda([this, Green, Amber]()
        {
            return (StoryPtr.IsValid() && StoryPtr->GetOrbitDockState().bOrbitSynced) ? FSlateColor(Green) : FSlateColor(Amber);
        })
        .Text_Lambda([this]()
        {
            if (!StoryPtr.IsValid()) return FText::GetEmpty();
            const auto& St = StoryPtr->GetOrbitDockState();
            return FText::FromString(FString::Printf(
                TEXT("近距相对轨高 Δh：%+.0f m（负=低轨提速 / 正=高轨变慢）  ｜  视距偏角：%+.1f°  ｜  窗外逼近度：%.0f%%"),
                St.RelAltitudeKm * 100.f, St.PhaseDeg, St.ApproachProgress * 100.f));
        })
    ];

    OrbitDockBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 2.f, 0.f, 8.f))
    [
        SNew(SOrbitDockWidget).StorySubsystem(StoryPtr)
    ];

    OrbitDockBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.1f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.12f, 0.30f, 0.42f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->OrbitDockRetrograde(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Cyan).Text(FText::FromString(TEXT("▼ 逆轨降高 (-400m 提速)"))) ]
        ]
        + SHorizontalBox::Slot().FillWidth(1.1f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.32f, 0.24f, 0.12f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->OrbitDockPrograde(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("▲ 顺轨抬高 (+400m 减速)"))) ]
        ]
        + SHorizontalBox::Slot().FillWidth(0.95f).Padding(FMargin(0.f, 0.f, 8.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.32f, 0.30f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->OrbitDockFineTrim(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Green).Text(FText::FromString(TEXT("◎ RCS 圆化定轨"))) ]
        ]
        + SHorizontalBox::Slot().FillWidth(0.95f)
        [
            SNew(SButton)
            .ButtonColorAndOpacity_Lambda([this]()
            {
                const bool bSynced = StoryPtr.IsValid() && StoryPtr->GetOrbitDockState().bOrbitSynced;
                return bSynced ? FSlateColor(FLinearColor(0.14f, 0.50f, 0.36f, 1.f)) : FSlateColor(FLinearColor(0.14f, 0.18f, 0.20f, 1.f));
            })
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->OrbitDockConfirmLock(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("✓ 锁定靠泊轨道"))) ]
        ]
    ];

    OrbitDockBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 0.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [
            SNew(STextBlock).Font(MakeCJKFont(12)).AutoWrapText(true)
            .ColorAndOpacity_Lambda([this, Red]()
            {
                return (StoryPtr.IsValid() && StoryPtr->GetOrbitDockState().bWarn)
                    ? FSlateColor(Red) : FSlateColor(FLinearColor(0.88f, 0.90f, 0.89f, 1.f));
            })
            .Text_Lambda([this]()
            {
                return StoryPtr.IsValid() ? FText::FromString(StoryPtr->GetOrbitDockState().StatusText) : FText::GetEmpty();
            })
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(12.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->OrbitDockHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("轨道原理"))) ]
        ]
    ];
}

void SAftertoneHUD::RebuildDeductionPanel()
{
    if (!DeductionBodyBox.IsValid() || !StoryPtr.IsValid()) return;
    DeductionBodyBox->ClearChildren();
    const FAftertoneDeductionState& D = StoryPtr->GetDeductionState();
    if (!D.bOpen) return;

    const FLinearColor Amber(0.96f, 0.78f, 0.32f, 1.f);
    const FLinearColor Teal(0.32f, 0.92f, 0.82f, 1.f);
    const FLinearColor Green(0.30f, 0.98f, 0.68f, 1.f);
    const FLinearColor Red(0.96f, 0.30f, 0.22f, 1.f);

    static const TCHAR* KidNames[6] = { TEXT("小穗 (24kg)"), TEXT("小南 (22kg)"), TEXT("晏晏 (19kg)"), TEXT("豆子 (17kg)"), TEXT("虾米 (15kg)"), TEXT("阿照 (13kg)") };
    static const TCHAR* ShortNames[6] = { TEXT("小穗"), TEXT("小南"), TEXT("晏晏"), TEXT("豆子"), TEXT("虾米"), TEXT("阿照") };
    static const TCHAR* GrpNames[3] = { TEXT("气囊 A"), TEXT("气囊 B"), TEXT("牵手组") };

    DeductionBodyBox->AddSlot().AutoHeight()
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 12.f, 0.f)).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(Amber).AutoWrapText(true).Text(FText::FromString(TEXT("第七苗圃 // NUR-07  儿童体征辨认与折叠气囊限重编组（整批核验）"))) ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->CloseDeductionConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("回房间观察 [Esc]"))) ]
        ]
    ];

    DeductionBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 8.f, 0.f, 6.f))
    [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Teal).AutoWrapText(true).Text(FText::FromString(TEXT("一、现场外观核对（点击人名切换；请实地观察孩子衣帽与北墙体征卡）："))) ];

    static const TCHAR* Prompts[3] = {
        TEXT("姜黄长袖、最高大姐头 (128cm)"),
        TEXT("草绿卫衣 + 砖红毛线帽 (115cm)"),
        TEXT("蓝白条纹 + 深蓝帽、走路偏左 (104cm)")
    };
    TSharedRef<SHorizontalBox> IdRow = SNew(SHorizontalBox);
    for (int32 q = 0; q < 3; ++q)
    {
        const int32 Ans = D.IdAnswers.IsValidIndex(q) ? FMath::Clamp(D.IdAnswers[q], 0, 5) : 0;
        IdRow->AddSlot().FillWidth(1.f).Padding(FMargin(q == 0 ? 0.f : 8.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.09f, 0.16f, 0.19f, 1.f))
            .OnClicked_Lambda([this, q]() { if (StoryPtr.IsValid()) StoryPtr->DeductionCycleId(q); return FReply::Handled(); })
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(4.f, 4.f))
                [ SNew(STextBlock).Font(MakeCJKFont(11)).ColorAndOpacity(FLinearColor(0.80f, 0.86f, 0.86f, 1.f)).AutoWrapText(true).Text(FText::FromString(Prompts[q])) ]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(4.f, 4.f))
                [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(Amber).Text(FText::FromString(FString::Printf(TEXT("▶ %s  ⇄"), ShortNames[Ans]))) ]
            ]
        ];
    }
    DeductionBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 2.f, 0.f, 10.f)) [ IdRow ];

    const int32 W0 = StoryPtr->GetDeductionGroupWeight(0);
    const int32 W1 = StoryPtr->GetDeductionGroupWeight(1);
    const int32 W2 = StoryPtr->GetDeductionGroupWeight(2);
    DeductionBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 6.f))
    [
        SNew(STextBlock).Font(MakeCJKFont(13)).AutoWrapText(true).ColorAndOpacity((W0 <= 45 && W1 <= 45 && W2 <= 45) ? Green : Red)
        .Text(FText::FromString(FString::Printf(TEXT("二、三组限重编组（每组 ≤ 45 kg，内圈三人须进气囊 A/B 且阿照不可独留）：  气囊 A %d/45kg  ｜  气囊 B %d/45kg  ｜  牵手组 %d/45kg"), W0, W1, W2)))
    ];

    TSharedRef<SHorizontalBox> GrpRow = SNew(SHorizontalBox);
    for (int32 i = 0; i < 6; ++i)
    {
        const int32 G = D.KidGroups.IsValidIndex(i) ? FMath::Clamp(D.KidGroups[i], 0, 2) : 0;
        const FLinearColor Col = (G == 0) ? FLinearColor(0.12f, 0.30f, 0.36f, 1.f) : ((G == 1) ? FLinearColor(0.28f, 0.24f, 0.12f, 1.f) : FLinearColor(0.14f, 0.32f, 0.22f, 1.f));
        GrpRow->AddSlot().FillWidth(1.f).Padding(FMargin(i == 0 ? 0.f : 5.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(Col)
            .OnClicked_Lambda([this, i]() { if (StoryPtr.IsValid()) StoryPtr->DeductionCycleKidGroup(i); return FReply::Handled(); })
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(2.f, 4.f))
                [ SNew(STextBlock).Font(MakeCJKFont(11)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(KidNames[i])) ]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(2.f, 2.f, 2.f, 4.f))
                [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Amber).Text(FText::FromString(GrpNames[G])) ]
            ]
        ];
    }
    DeductionBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 2.f, 0.f, 12.f)) [ GrpRow ];

    DeductionBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 4.f))
    [
        SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.48f, 0.36f, 1.f))
        .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->DeductionSubmitVerify(); return FReply::Handled(); })
        [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("▶ 提交整批核验 · 铺开折叠气囊护送六名儿童撤离"))) ]
    ];

    DeductionBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 8.f, 0.f, 0.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
        [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(D.bWarn ? Red : FLinearColor(0.88f, 0.90f, 0.89f, 1.f)).AutoWrapText(true).Text(FText::FromString(D.StatusText)) ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(12.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->DeductionHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("核查方法"))) ]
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
        [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(Brass).AutoWrapText(true).Text(FText::FromString(TEXT("270° 落地窗 // 黄铜光信号灯 · 亲手向窗外潮汛号打摩斯应答"))) ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.20f, 0.24f, 0.25f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->CloseMorseLampConsole(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("离开 [Esc]"))) ]
        ]
    ];

    MorseLampBodyBox->AddSlot().AutoHeight().Padding(FMargin(0.f, 6.f))
    [
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 14.f, 0.f))
        [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Green).Text(FText::FromString(TEXT("已发灯码（3 拍）："))) ]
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
            [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(Brass).Text(FText::FromString(TEXT("● 按住打灯或按住 [空格]（短闪 <0.35s / 长闪 ≥0.35s）"))) ]
        ]
        + SHorizontalBox::Slot().AutoWidth()
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.22f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->MorseLampClear(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("清空"))) ]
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
                return StoryPtr.IsValid() ? FText::FromString(StoryPtr->GetMorseLampState().StatusText) : FText::GetEmpty();
            })
        ]
        + SHorizontalBox::Slot().AutoWidth().Padding(FMargin(12.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.16f, 0.22f, 0.24f, 1.f))
            .OnClicked_Lambda([this]() { if (StoryPtr.IsValid()) StoryPtr->MorseLampHint(); return FReply::Handled(); })
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Brass).Text(FText::FromString(TEXT("摩斯参考"))) ]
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
                SNew(STextBlock).Font(MakeCJKFont(11))
                .ColorAndOpacity(bGot ? FLinearColor(0.96f, 0.84f, 0.44f, 1.f) : FLinearColor(0.45f, 0.52f, 0.54f, 1.f))
                .Text(FText::FromString(bGot ? FString::Printf(TEXT("★ %s"), All7[i].Title) : FString::Printf(TEXT("○ 未解锁（%02d）"), i + 1)))
            ]
        ];
    }

    return SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.05f, 0.09f, 0.11f, 0.96f)).Padding(FMargin(14.f, 10.f))
    [
        SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 6.f))
        [
            SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(FLinearColor(0.36f, 0.88f, 0.80f, 1.f))
            .Text(FText::FromString(FString::Printf(TEXT("七重归港结局档案收集进度： %d / 7 （跨周目永久保存）"), Count)))
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 5.f)) [ Row1 ]
        + SVerticalBox::Slot().AutoHeight() [ Row2 ]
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

        EndingBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center)
        [
            SNew(SBox).WidthOverride(1120.f).HeightOverride(630.f)
            [
                SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor::Black).Padding(FMargin(2.f))
                [
                    SNew(SImage).Image(&EndingVideoBrush)
                ]
            ]
        ];

        EndingBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 18.f, 0.f, 0.f))
        [
            SNew(SBox).WidthOverride(960.f)
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
                [ SNew(STextBlock).Font(MakeCJKFont(24)).ColorAndOpacity(Amber).Text(FText::FromString(FString::Printf(TEXT("归港结局 // 《%s》"), *E.Title))) ]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 10.f, 0.f, 14.f))
                [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(TextPrimary).AutoWrapText(true).Text(FText::FromString(E.EpilogueText)) ]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right)
                [
                    SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.24f, 0.26f, 1.f))
                    .OnClicked_Lambda([this]()
                    {
                        if (CharacterPtr.IsValid()) CharacterPtr->SkipEndingFilm();
                        return FReply::Handled();
                    })
                    [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Teal).Text(FText::FromString(TEXT("跳过短片 → 查看东海回收港抵达档案 [Space]"))) ]
                ]
            ]
        ];
        return;
    }

    // Full Arrival Report Card
    EndingBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center)
    [
        SNew(SBox).WidthOverride(900.f)
        [
            SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.04f, 0.08f, 0.09f, 0.96f)).Padding(FMargin(32.f, 26.f))
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()
                [
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().FillWidth(1.f)
                    [
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight()
                        [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Teal).Text(FText::FromString(TEXT("东海回收港 // 航行抵达档案 · ") + E.ArrivalTime)) ]
                        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 6.f, 0.f, 0.f))
                        [ SNew(STextBlock).Font(MakeCJKFont(28)).ColorAndOpacity(Amber).Text(FText::FromString(FString::Printf(TEXT("《%s》"), *E.Title))) ]
                    ]
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                    [
                        SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.10f, 0.26f, 0.24f, 1.f)).Padding(FMargin(18.f, 10.f))
                        [
                            SNew(STextBlock).Font(MakeCJKFont(20)).ColorAndOpacity(Teal)
                            .Text(FText::FromString(FString::Printf(TEXT("实到交接：%d 人"), E.RecoveredCount)))
                        ]
                    ]
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 16.f, 0.f, 12.f))
                [
                    SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(TextPrimary).AutoWrapText(true)
                    .Text(FText::FromString(E.EpilogueText))
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 6.f))
                [
                    SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor(0.06f, 0.12f, 0.13f, 1.f)).Padding(FMargin(16.f, 12.f))
                    [
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight()
                        [
                            SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Amber)
                            .Text(FText::FromString(FString::Printf(TEXT("抵港名册：岑遥 [%s]   ｜   梁秋 [%s]   ｜   儿童 [%d / 6 名]   ｜   井上层轮机员 [%d / 2 名]"),
                                E.bHasCen ? TEXT("已抵港") : TEXT("未抵港"),
                                E.bHasLiang ? TEXT("已抵港") : TEXT("未抵港"),
                                E.ChildrenCount, E.EngineersCount)))
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 8.f, 0.f, 0.f))
                        [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(TextPrimary).AutoWrapText(true).Text(FText::FromString(E.ArrivalInfo + TEXT(" ") + E.ArrivalAction)) ]
                        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 8.f, 0.f, 0.f))
                        [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(TextMuted).AutoWrapText(true).Text(FText::FromString(TEXT("待续记：") + E.MissingSummary)) ]
                    ]
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 10.f, 0.f, 4.f))
                [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Teal).AutoWrapText(true).Text(FText::FromString(TEXT("证据状态：") + E.EvidenceSummary)) ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 14.f))
                [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Amber).AutoWrapText(true).Text(FText::FromString(E.ChannelAftermath)) ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 16.f))
                [ BuildEndingsGalleryStrip() ]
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
                        [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("▶ 开启新航次（重新登站）"))) ]
                    ]
                    + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 12.f, 0.f))
                    [
                        SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.18f, 0.24f, 0.28f, 1.f))
                        .OnClicked_Lambda([this]()
                        {
                            if (CharacterPtr.IsValid()) CharacterPtr->QuickLoadFromUI();
                            return FReply::Handled();
                        })
                        [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("↺ 读取存档 [F9]（重选抉择）"))) ]
                    ]
                    + SHorizontalBox::Slot().AutoWidth()
                    [
                        SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.18f, 0.20f, 1.f))
                        .OnClicked_Lambda([this]()
                        {
                            if (CharacterPtr.IsValid()) CharacterPtr->ReturnToTitleFromUI();
                            return FReply::Handled();
                        })
                        [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(TextPrimary).Text(FText::FromString(TEXT("« 返回主标题"))) ]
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

    IntroBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center)
    [
        SNew(SBox).WidthOverride(1120.f).HeightOverride(630.f)
        [
            SNew(SBorder).BorderImage(WhiteBrush).BorderBackgroundColor(FLinearColor::Black).Padding(FMargin(2.f))
            [
                SNew(SImage).Image(&EndingVideoBrush)
            ]
        ]
    ];

    IntroBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(FMargin(0.f, 16.f, 0.f, 0.f))
    [
        SNew(SBox).WidthOverride(1120.f)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
            [
                SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(TextMuted)
                .Text(FText::FromString(TEXT("《余响：望潮号》 · 序幕：望潮号近地轨道封存回收工单")))
            ]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
            [
                SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.24f, 0.26f, 1.f))
                .OnClicked_Lambda([this]()
                {
                    if (CharacterPtr.IsValid()) CharacterPtr->SkipIntroFilm();
                    return FReply::Handled();
                })
                [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("跳过序幕 → 登舱望潮号气闸 [Space / Esc]"))) ]
            ]
        ]
    ];
}

void SAftertoneHUD::RebuildTitleScreenOverlay()
{
    if (!TitleBodyBox.IsValid()) return;
    TitleBodyBox->ClearChildren();
    if (!CharacterPtr.IsValid() || !CharacterPtr->IsTitleScreenActive()) return;

    const FLinearColor Teal(0.36f, 0.88f, 0.80f, 1.f);
    const FLinearColor Amber(0.96f, 0.78f, 0.36f, 1.f);
    const FLinearColor TextPrimary(0.93f, 0.95f, 0.93f, 1.f);
    const FLinearColor TextMuted(0.66f, 0.74f, 0.74f, 1.f);

    const bool bHasSave = StoryPtr.IsValid() && StoryPtr->HasSaveFileOnDisk();
    const FString SaveSummary = StoryPtr.IsValid() ? StoryPtr->GetSaveSummaryText() : TEXT("尚无快速存档");

    TitleBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center)
    [
        SNew(SBox).WidthOverride(860.f)
        [
            WrapGlassPanel(
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()
                [
                    SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Teal)
                    .Text(FText::FromString(TEXT("ORBITAL STATION WANGCHAO // 420 KM LEO · 29.4°N 125.2°E")))
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 10.f, 0.f, 2.f))
                [
                    SNew(STextBlock).Font(MakeCJKFont(40)).ColorAndOpacity(TextPrimary)
                    .Text(FText::FromString(TEXT("余响：望潮号")))
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 8.f))
                [
                    SNew(STextBlock).Font(MakeCJKFont(18)).ColorAndOpacity(Teal)
                    .Text(FText::FromString(TEXT("AFTERTONE : WANGCHAO")))
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 2.f, 0.f, 20.f))
                [
                    SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(Amber)
                    .Text(FText::FromString(TEXT("近地轨道封存站 · 第一人称声学调查与物理解谜叙事 · v2.3.3")))
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 22.f))
                [
                    SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(TextMuted).AutoWrapText(true)
                    .Text(FText::FromString(TEXT("“望潮号，全员撤离。”—— 三年前的报零广播仍在循环，七天前港务局签发了封存令。你独自靠泊近地轨道气闸，却听见舱壁后传来三短一长的轻敲。戴好双声道耳机，在唯一一枚主保险片烧结之前，决定把电送往哪一端。")))
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 12.f))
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
                            [ SNew(STextBlock).Font(MakeCJKFont(18)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("▶ 开始新航次（播放序幕短片）"))) ]
                            + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 3.f, 0.f, 0.f))
                            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(FLinearColor(0.80f, 0.96f, 0.92f, 1.f)).Text(FText::FromString(TEXT("完整体验 38 秒 1080p 有声电影序幕与望潮号全十舱室流程"))) ]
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
                            [ SNew(STextBlock).Font(MakeCJKFont(18)).ColorAndOpacity(bHasSave ? Amber : TextMuted).Text(FText::FromString(TEXT("↺ 继续上次进度"))) ]
                            + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 3.f, 0.f, 0.f))
                            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(TextMuted).Text(FText::FromString(SaveSummary)) ]
                        ]
                    ]
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 20.f))
                [
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().FillWidth(1.f).Padding(FMargin(0.f, 0.f, 12.f, 0.f))
                    [
                        SNew(SButton)
                        .ButtonColorAndOpacity(FLinearColor(0.10f, 0.18f, 0.21f, 1.f))
                        .ContentPadding(FMargin(16.f, 10.f))
                        .OnClicked_Lambda([this]()
                        {
                            if (CharacterPtr.IsValid()) CharacterPtr->StartNewGameSkipIntro();
                            return FReply::Handled();
                        })
                        [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(Teal).Text(FText::FromString(TEXT("» 直接登舱望潮号气闸（跳过序幕短片）"))) ]
                    ]
                    + SHorizontalBox::Slot().AutoWidth()
                    [
                        SNew(SButton)
                        .ButtonColorAndOpacity(FLinearColor(0.24f, 0.12f, 0.12f, 1.f))
                        .ContentPadding(FMargin(22.f, 10.f))
                        .OnClicked_Lambda([this]()
                        {
                            if (CharacterPtr.IsValid()) CharacterPtr->QuitGameFromUI();
                            return FReply::Handled();
                        })
                        [ SNew(STextBlock).Font(MakeCJKFont(14)).ColorAndOpacity(TextPrimary).Text(FText::FromString(TEXT("✕ 退出游戏"))) ]
                    ]
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 16.f))
                [ BuildGraphicsQualityBar() ]
                + SVerticalBox::Slot().AutoHeight()
                [ BuildEndingsGalleryStrip() ],
                FLinearColor(0.014f, 0.032f, 0.042f, 0.84f), Teal, FMargin(40.f, 34.f), 10.f, 16.f)
        ]
    ];
}

TSharedRef<SWidget> SAftertoneHUD::BuildGraphicsQualityBar()
{
    const FLinearColor Teal(0.36f, 0.88f, 0.80f, 1.f);
    const FLinearColor Amber(0.96f, 0.78f, 0.36f, 1.f);
    const FLinearColor TextPrimary(0.93f, 0.95f, 0.93f, 1.f);
    const FLinearColor TextMuted(0.66f, 0.74f, 0.74f, 1.f);

    const int32 CurPreset = CharacterPtr.IsValid() ? CharacterPtr->GetGraphicsQualityPreset() : 2;
    static const TCHAR* Names[4] = { TEXT("低 · 流畅"), TEXT("中 · 均衡"), TEXT("高 · 推荐"), TEXT("影视 · 极致") };
    static const TCHAR* Hints[4] = {
        TEXT("关闭 Lumen 全局光照与反射 · 适配轻薄本高帧率"),
        TEXT("平衡级 Lumen 动态光照 · 85% TSR 超分辨率"),
        TEXT("全动态 Lumen 光照与虚拟阴影 · Apple Silicon 推荐"),
        TEXT("影视级 Lumen 终聚与精细接触阴影 · 旗舰画质")
    };

    TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
    for (int32 i = 0; i < 4; ++i)
    {
        const bool bActive = (CurPreset == i);
        Row->AddSlot().FillWidth(1.f).Padding(FMargin(i == 0 ? 0.f : 6.f, 0.f, 0.f, 0.f))
        [
            SNew(SButton)
            .ButtonColorAndOpacity(bActive ? FLinearColor(0.14f, 0.44f, 0.38f, 1.f) : FLinearColor(0.08f, 0.13f, 0.16f, 0.95f))
            .ContentPadding(FMargin(8.f, 7.f))
            .OnClicked_Lambda([this, i]()
            {
                if (CharacterPtr.IsValid()) CharacterPtr->SetGraphicsQualityPreset(i, true);
                return FReply::Handled();
            })
            [
                SNew(STextBlock)
                .Font(MakeCJKFont(13))
                .Justification(ETextJustify::Center)
                .ColorAndOpacity(bActive ? FLinearColor::White : TextMuted)
                .Text(FText::FromString(Names[i]))
            ]
        ];
    }

    return SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 6.f))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth()
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Teal).Text(FText::FromString(TEXT("画面预设 // "))) ]
            + SHorizontalBox::Slot().FillWidth(1.f)
            [ SNew(STextBlock).Font(MakeCJKFont(12)).ColorAndOpacity(Amber).Text(FText::FromString(Hints[FMath::Clamp(CurPreset, 0, 3)])) ]
        ]
        + SVerticalBox::Slot().AutoHeight()
        [ Row ];
}

void SAftertoneHUD::RebuildPauseMenuOverlay()
{
    if (!PauseBodyBox.IsValid()) return;
    PauseBodyBox->ClearChildren();
    if (!CharacterPtr.IsValid() || !CharacterPtr->IsPauseMenuOpen()) return;

    const FLinearColor Teal(0.36f, 0.88f, 0.80f, 1.f);
    const FLinearColor Amber(0.96f, 0.78f, 0.36f, 1.f);
    const FLinearColor TextPrimary(0.93f, 0.95f, 0.93f, 1.f);
    const FLinearColor TextMuted(0.66f, 0.74f, 0.74f, 1.f);

    const FString CurRoom = StoryPtr.IsValid() ? StoryPtr->GetCurrentRoomDisplayName() : TEXT("望潮号");
    const bool bHasSave = StoryPtr.IsValid() && StoryPtr->HasSaveFileOnDisk();

    PauseBodyBox->AddSlot().AutoHeight().HAlign(HAlign_Center)
    [
        SNew(SBox).WidthOverride(480.f)
        [
            WrapGlassPanel(
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()
                [ SNew(STextBlock).Font(MakeCJKFont(13)).ColorAndOpacity(Teal).Text(FText::FromString(TEXT("望潮号 // 系统暂停菜单"))) ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 18.f))
                [ SNew(STextBlock).Font(MakeCJKFont(22)).ColorAndOpacity(Amber).Text(FText::FromString(TEXT("当前舱室：") + CurRoom)) ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 10.f))
                [
                    SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.14f, 0.44f, 0.38f, 1.f)).ContentPadding(FMargin(16.f, 12.f))
                    .OnClicked_Lambda([this]() { if (CharacterPtr.IsValid()) CharacterPtr->ResumeFromPauseMenu(); return FReply::Handled(); })
                    [ SNew(STextBlock).Font(MakeCJKFont(16)).ColorAndOpacity(FLinearColor::White).Text(FText::FromString(TEXT("▶ 继续航行 [Esc]"))) ]
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 10.f))
                [
                    SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.12f, 0.24f, 0.28f, 1.f)).ContentPadding(FMargin(16.f, 11.f))
                    .OnClicked_Lambda([this]() { if (CharacterPtr.IsValid()) { CharacterPtr->QuickSaveFromUI(); CharacterPtr->ResumeFromPauseMenu(); } return FReply::Handled(); })
                    [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(Teal).Text(FText::FromString(TEXT("● 快速保存进度 [F5]"))) ]
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 10.f))
                [
                    SNew(SButton).IsEnabled(bHasSave)
                    .ButtonColorAndOpacity(bHasSave ? FLinearColor(0.14f, 0.22f, 0.26f, 1.f) : FLinearColor(0.08f, 0.10f, 0.11f, 0.7f))
                    .ContentPadding(FMargin(16.f, 11.f))
                    .OnClicked_Lambda([this]() { if (CharacterPtr.IsValid()) CharacterPtr->QuickLoadFromUI(); return FReply::Handled(); })
                    [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(bHasSave ? Amber : TextMuted).Text(FText::FromString(TEXT("↺ 读取上次存档 [F9]"))) ]
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 4.f, 0.f, 14.f))
                [ BuildGraphicsQualityBar() ]
                + SVerticalBox::Slot().AutoHeight().Padding(FMargin(0.f, 0.f, 0.f, 10.f))
                [
                    SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.12f, 0.16f, 0.18f, 1.f)).ContentPadding(FMargin(16.f, 11.f))
                    .OnClicked_Lambda([this]() { if (CharacterPtr.IsValid()) CharacterPtr->ReturnToTitleFromUI(); return FReply::Handled(); })
                    [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(TextPrimary).Text(FText::FromString(TEXT("« 返回主标题界面"))) ]
                ]
                + SVerticalBox::Slot().AutoHeight()
                [
                    SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.24f, 0.12f, 0.12f, 1.f)).ContentPadding(FMargin(16.f, 11.f))
                    .OnClicked_Lambda([this]() { if (CharacterPtr.IsValid()) CharacterPtr->QuitGameFromUI(); return FReply::Handled(); })
                    [ SNew(STextBlock).Font(MakeCJKFont(15)).ColorAndOpacity(TextPrimary).Text(FText::FromString(TEXT("✕ 退出游戏"))) ]
                ],
                FLinearColor(0.016f, 0.034f, 0.044f, 0.88f), Teal, FMargin(32.f, 26.f), 10.f, 14.f)
        ]
    ];
}

void SAftertoneHUD::PushToast(const FString& Message)
{
    ToastMessage = Message;
    ToastTimer = 4.0f;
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
}
