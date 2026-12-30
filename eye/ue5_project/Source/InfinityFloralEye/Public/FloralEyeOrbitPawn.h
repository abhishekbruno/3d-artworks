#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "FloralEyeOrbitPawn.generated.h"

class USpringArmComponent;
class UCameraComponent;
class AFloralEyeSculptureActor;

USTRUCT()
struct FValidationShot
{
	GENERATED_BODY()
	FString FileName;
	float Yaw = 0.0f;
	float Pitch = 0.0f;
	float Arm = 148.0f;
	FVector Focus = FVector(0.0f, 0.0f, 12.0f);
	bool bWindEnabled = true;
	bool bForceZeroWind = false;
	float SettleSeconds = 0.9f;
};

UCLASS()
class INFINITYFLORALEYE_API AFloralEyeOrbitPawn : public APawn
{
	GENERATED_BODY()

public:
	AFloralEyeOrbitPawn();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera")
	TObjectPtr<USceneComponent> PivotRoot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera")
	TObjectPtr<USpringArmComponent> SpringArm;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera")
	TObjectPtr<UCameraComponent> Camera;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Orbit")
	bool bAutoRotate = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Orbit")
	float AutoRotateSpeedDeg = 5.5f;

	UFUNCTION(BlueprintCallable, Exec, Category = "Orbit")
	void SetViewPreset(int32 PresetIndex);

	UFUNCTION(BlueprintCallable, Exec, Category = "Orbit")
	void ResetCamera();

	UFUNCTION(BlueprintCallable, Exec, Category = "Orbit")
	void ToggleWind();

	UFUNCTION(BlueprintCallable, Exec, Category = "Orbit")
	void ToggleAutoRotate();

	UFUNCTION(BlueprintCallable, Exec, Category = "Validation")
	void RunFloralValidation();

	UFUNCTION(BlueprintCallable, Exec, Category = "Validation")
	void RunV71DetachmentValidation();

private:
	void SetGoal(float Yaw, float Pitch, float Arm, const FVector& Focus, bool bStopAuto = true);
	void ApplyTouchPinch(float DeltaTime);
	void TickValidation(float DeltaTime);
	void TickV71Validation(float DeltaTime);
	void WriteTelemetryJson();
	void WriteV71TelemetryJson();

	// Smoothed orbit state
	float CurYaw = 180.0f;   // Looks from +X toward origin eye center
	float CurPitch = -10.0f;
	float CurArm = 205.0f;
	FVector CurFocus = FVector(0.0f, 0.0f, 6.0f);

	float GoalYaw = 180.0f;
	float GoalPitch = -10.0f;
	float GoalArm = 205.0f;
	FVector GoalFocus = FVector(0.0f, 0.0f, 6.0f);

	bool bDragging = false;
	FVector2D LastMousePos = FVector2D::ZeroVector;
	float PrevPinchDist = -1.0f;

	// Live validation & 90-frame recording state machine
	bool bRunningValidation = false;
	bool bRunningV71 = false;
	bool bV71StepEntered = false;
	int32 V71Step = 0;
	int32 V71Frame = 0;
	int32 ValStage = 0; // 0=still shots, 1=90-frame animation+orbit recording, 2=done
	int32 ShotIndex = 0;
	int32 FrameIndex = 0;
	float StageTimer = 0.0f;
	bool bShotPending = false;
	TArray<FValidationShot> Shots;
	TArray<float> FrameTimesMs;

	TWeakObjectPtr<AFloralEyeSculptureActor> SculptureActor;
};
