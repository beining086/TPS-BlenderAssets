#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "RaspCombatRows.generated.h"

// Optional UE5 Data Table row definitions. Distances are centimeters.
// Time ranges are [StartSec, EndSec). Integer frame ranges include both ends.

USTRUCT(BlueprintType)
struct FRaspWindowRow : public FTableRowBase
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    FName Animation = NAME_None;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    int32 HitIndex = 0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    FName Effector = NAME_None;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    int32 FirstFrame = 0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    int32 LastFrame = 0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    float StartSec = 0.0f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    float EndSec = 0.0f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    int32 ProbeCount = 0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    int32 PeakFrame = 0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    FVector StartMinCm = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    FVector StartMaxCm = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    FVector RootMinCm = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    FVector RootMaxCm = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    float MaxDeltaCm = 0.0f;
};

USTRUCT(BlueprintType)
struct FRaspSampleRow : public FTableRowBase
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    FName WindowId = NAME_None;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    int32 Frame = 0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    int32 ProbeIndex = 0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    FName Probe = NAME_None;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    float RadiusCm = 0.0f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    FVector StartCenterCm = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Rasp")
    FVector RootCenterCm = FVector::ZeroVector;
};
