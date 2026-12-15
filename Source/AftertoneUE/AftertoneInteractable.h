#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "AftertoneInteractable.generated.h"

class UBoxComponent;
class UPointLightComponent;
class UStaticMeshComponent;
class UMaterialInstanceDynamic;
class UAftertoneStorySubsystem;
class USoundBase;

UCLASS()
class AAftertoneInteractableActor : public AActor
{
    GENERATED_BODY()

public:
    AAftertoneInteractableActor();

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Aftertone")
    USceneComponent* Root = nullptr;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Aftertone")
    UStaticMeshComponent* PrimaryMesh = nullptr;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Aftertone")
    UStaticMeshComponent* SecondaryMesh = nullptr;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Aftertone")
    UBoxComponent* FocusVolume = nullptr;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Aftertone")
    UPointLightComponent* StatusLight = nullptr;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aftertone")
    FName InteractId = NAME_None;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aftertone")
    FString DisplayName;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aftertone")
    float InteractDistanceCm = 320.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aftertone")
    float AcousticSignature = 0.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aftertone")
    bool bIsDoor = false;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aftertone")
    bool bSlideOpenWhenUnlocked = false;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aftertone")
    FVector SlideOpenLocalOffset = FVector(138.f, 0.f, 0.f);

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aftertone")
    FName UnlockRequiredFlag = NAME_None;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aftertone")
    FName UnlockRequiredFlagAlt = NAME_None;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aftertone")
    FName UnlockRequiredRoute = NAME_None;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aftertone")
    FName ShowOnlyWhenFlagSet = NAME_None;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aftertone")
    FName HidePrimaryWhenFlagSet = NAME_None;

    FString GetDynamicPrompt(const UAftertoneStorySubsystem* Story) const;
    void RefreshVisualState(const UAftertoneStorySubsystem* Story, bool bPlayUnlockSfx = false, bool bSnapInstant = false);

protected:
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;

private:
    bool bWasUnlocked = false;
    bool bDoorSlideTargetOpen = false;
    bool bPlayedSlideHiss = false;
    float DoorUnlockDelaySec = 0.f;
    float StatusLightPulseTimer = 0.f;
    float BaseStatusLightIntensity = 180.f;
    FVector PrimaryClosedRelLoc = FVector::ZeroVector;
    UPROPERTY(Transient)
    UMaterialInstanceDynamic* DynamicLedMat = nullptr;
    UPROPERTY(Transient)
    TObjectPtr<USoundBase> CachedUnlockSfx;
    UPROPERTY(Transient)
    TObjectPtr<USoundBase> CachedSlideHissSfx;
};
