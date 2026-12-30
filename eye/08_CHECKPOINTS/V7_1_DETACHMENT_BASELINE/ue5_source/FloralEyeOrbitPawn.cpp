#include "FloralEyeOrbitPawn.h"

#include "Camera/CameraComponent.h"
#include "Components/InputComponent.h"
#include "FloralEyeSculptureActor.h"
#include "HAL/FileManager.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

AFloralEyeOrbitPawn::AFloralEyeOrbitPawn()
{
	PrimaryActorTick.bCanEverTick = true;

	PivotRoot = CreateDefaultSubobject<USceneComponent>(TEXT("PivotRoot"));
	SetRootComponent(PivotRoot);

	SpringArm = CreateDefaultSubobject<USpringArmComponent>(TEXT("SpringArm"));
	SpringArm->SetupAttachment(PivotRoot);
	SpringArm->bDoCollisionTest = false;
	SpringArm->TargetArmLength = CurArm;
	SpringArm->bUsePawnControlRotation = false;
	SpringArm->bEnableCameraLag = false;

	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(SpringArm, USpringArmComponent::SocketName);
	Camera->FieldOfView = 40.0f;
	Camera->bUsePawnControlRotation = false;
}

void AFloralEyeOrbitPawn::BeginPlay()
{
	Super::BeginPlay();

	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		PC->bShowMouseCursor = true;
		PC->bEnableClickEvents = true;
		PC->bEnableTouchEvents = true;
	}

	SculptureActor = Cast<AFloralEyeSculptureActor>(
		UGameplayStatics::GetActorOfClass(GetWorld(), AFloralEyeSculptureActor::StaticClass())
	);

	// Initial cinematic framing facing the front (+X) of the eye + reflection glimpse
	SetActorLocation(CurFocus);
	SpringArm->SetRelativeRotation(FRotator(CurPitch, CurYaw, 0.0f));
	SpringArm->TargetArmLength = CurArm;

	if (FParse::Param(FCommandLine::Get(), TEXT("RunFloralValidation")))
	{
		RunFloralValidation();
	}
}

void AFloralEyeOrbitPawn::SetGoal(float Yaw, float Pitch, float Arm, const FVector& Focus, bool bStopAuto)
{
	GoalYaw = Yaw;
	GoalPitch = FMath::Clamp(Pitch, -82.0f, 82.0f);
	GoalArm = FMath::Clamp(Arm, 32.0f, 340.0f);
	GoalFocus = Focus;
	if (bStopAuto) { bAutoRotate = false; }
}

void AFloralEyeOrbitPawn::ResetCamera()
{
	SetGoal(180.0f, -10.0f, 205.0f, FVector(0.0f, 0.0f, 6.0f), false);
	bAutoRotate = true;
}

void AFloralEyeOrbitPawn::ToggleWind()
{
	if (SculptureActor.IsValid())
	{
		SculptureActor->SetWindEnabledSmooth(!SculptureActor->WindEnabled);
	}
}

void AFloralEyeOrbitPawn::ToggleAutoRotate()
{
	bAutoRotate = !bAutoRotate;
}

void AFloralEyeOrbitPawn::SetViewPreset(int32 PresetIndex)
{
	const FVector C(0.0f, 0.0f, 12.0f);
	switch (PresetIndex)
	{
	case 1: SetGoal(180.0f, -6.0f, 198.0f, C); break;                                  // Front
	case 2: SetGoal(142.0f, -14.0f, 186.0f, C); break;                                 // Three-Quarter
	case 3: SetGoal(90.0f, -4.0f, 188.0f, C); break;                                   // Left Side
	case 4: SetGoal(-90.0f, -4.0f, 188.0f, C); break;                                  // Right Side
	case 5: SetGoal(0.0f, -6.0f, 190.0f, C); break;                                    // Rear 360°
	case 6: SetGoal(155.0f, -38.0f, 196.0f, C); break;                                 // Elevated
	case 7: SetGoal(155.0f, 22.0f, 196.0f, FVector(0.0f, 0.0f, 6.0f)); break;          // Underside
	case 8: SetGoal(168.0f, -10.0f, 54.0f, FVector(4.0f, 28.0f, 24.0f)); break;        // Ruby Spider Lily Macro
	case 9: SetGoal(176.0f, -2.0f, 44.0f, FVector(4.0f, 22.0f, 11.0f)); break;         // White Rose Macro
	case 0: SetGoal(180.0f, 0.0f, 48.0f, FVector(3.0f, 0.0f, 12.0f)); break;           // Golden Iris Macro
	default: ResetCamera(); break;
	}
}

void AFloralEyeOrbitPawn::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);

	PlayerInputComponent->BindKey(EKeys::R, IE_Pressed, this, &AFloralEyeOrbitPawn::ResetCamera);
	PlayerInputComponent->BindKey(EKeys::W, IE_Pressed, this, &AFloralEyeOrbitPawn::ToggleWind);
	PlayerInputComponent->BindKey(EKeys::SpaceBar, IE_Pressed, this, &AFloralEyeOrbitPawn::ToggleAutoRotate);

	// Direct preset delegates via lambdas
	auto BindPreset = [this, PlayerInputComponent](FKey Key, int32 Idx)
	{
		FInputKeyBinding B(FInputChord(Key), IE_Pressed);
		B.KeyDelegate.GetDelegateForManualSet().BindLambda([this, Idx]() { SetViewPreset(Idx); });
		PlayerInputComponent->KeyBindings.Add(MoveTemp(B));
	};
	BindPreset(EKeys::One, 1);
	BindPreset(EKeys::Two, 2);
	BindPreset(EKeys::Three, 3);
	BindPreset(EKeys::Four, 4);
	BindPreset(EKeys::Five, 5);
	BindPreset(EKeys::Six, 6);
	BindPreset(EKeys::Seven, 7);
	BindPreset(EKeys::Eight, 8);
	BindPreset(EKeys::Nine, 9);
	BindPreset(EKeys::Zero, 0);

	auto BindFullscreen = [this, PlayerInputComponent](FKey Key)
	{
		FInputKeyBinding B(FInputChord(Key), IE_Pressed);
		B.KeyDelegate.GetDelegateForManualSet().BindLambda([this]()
		{
			if (APlayerController* PC = Cast<APlayerController>(GetController()))
			{
				PC->ConsoleCommand(TEXT("fullscreen"));
			}
		});
		PlayerInputComponent->KeyBindings.Add(MoveTemp(B));
	};
	BindFullscreen(EKeys::F);
	BindFullscreen(EKeys::F11);
}

void AFloralEyeOrbitPawn::ApplyTouchPinch(float DeltaTime)
{
	APlayerController* PC = Cast<APlayerController>(GetController());
	if (!PC) { return; }

	float X0 = 0, Y0 = 0, X1 = 0, Y1 = 0;
	bool bT0 = false, bT1 = false;
	PC->GetInputTouchState(ETouchIndex::Touch1, X0, Y0, bT0);
	PC->GetInputTouchState(ETouchIndex::Touch2, X1, Y1, bT1);

	if (bT0 && bT1)
	{
		const float Dist = FVector2D::Distance(FVector2D(X0, Y0), FVector2D(X1, Y1));
		if (PrevPinchDist > 0.0f)
		{
			GoalArm = FMath::Clamp(GoalArm - (Dist - PrevPinchDist) * 0.45f, 32.0f, 340.0f);
			bAutoRotate = false;
		}
		PrevPinchDist = Dist;
	}
	else
	{
		PrevPinchDist = -1.0f;
	}
}

void AFloralEyeOrbitPawn::RunFloralValidation()
{
	Shots.Empty();
	const FVector C(0.0f, 0.0f, 12.0f);
	Shots.Add({ TEXT("01_Front_Cinematic.png"),      180.0f,  -4.0f, 198.0f, C, true, false, 3.5f });
	Shots.Add({ TEXT("02_15deg.png"),                165.0f,  -6.0f, 196.0f, C, true, false, 0.5f });
	Shots.Add({ TEXT("03_30deg.png"),                150.0f, -10.0f, 192.0f, C, true, false, 0.5f });
	Shots.Add({ TEXT("04_45deg.png"),                135.0f, -12.0f, 188.0f, C, true, false, 0.5f });
	Shots.Add({ TEXT("05_60deg.png"),                120.0f, -10.0f, 188.0f, C, true, false, 0.5f });
	Shots.Add({ TEXT("06_PureSide.png"),              90.0f,  -2.0f, 186.0f, C, true, false, 0.5f });
	Shots.Add({ TEXT("07_Rear.png"),                   0.0f,  -4.0f, 188.0f, C, true, false, 0.5f });
	Shots.Add({ TEXT("08_Elevated.png"),             152.0f, -38.0f, 196.0f, C, true, false, 0.5f });
	Shots.Add({ TEXT("09_Macro_RubyLily.png"),       166.0f, -10.0f,  58.0f, FVector(4.0f, 24.0f, 28.0f), true, false, 0.5f });
	Shots.Add({ TEXT("10_Macro_WhiteRose.png"),      178.0f,  -1.0f,  46.0f, FVector(6.0f, 22.0f, 11.0f), true, false, 0.5f });
	Shots.Add({ TEXT("11_Macro_GoldenIris.png"),     180.0f,   0.0f,  48.0f, FVector(8.0f,  0.0f, 12.0f), true, false, 0.5f });
	Shots.Add({ TEXT("12_Macro_PupilCornea.png"),    168.0f,  -2.0f,  34.0f, FVector(8.0f,  0.0f, 12.0f), true, false, 0.5f });
	Shots.Add({ TEXT("13_ReflectiveFloor.png"),      160.0f, -12.0f, 280.0f, FVector(0.0f, 0.0f, -14.0f), true, false, 0.8f });
	Shots.Add({ TEXT("14_CalmRest.png"),             180.0f,  -4.0f, 198.0f, C, false, true, 0.8f });
	Shots.Add({ TEXT("15_GentleBreeze.png"),         180.0f,  -4.0f, 198.0f, C, true, false, 1.8f });
	Shots.Add({ TEXT("16_StrongerGust.png"),         180.0f,  -4.0f, 198.0f, C, true, false, 1.2f });
	Shots.Add({ TEXT("17_UpperEyelid_CloseUp.png"),  178.0f,  -6.0f,  68.0f, FVector(6.0f,  0.0f, 28.0f), true, false, 0.5f });
	Shots.Add({ TEXT("18_LowerEyelid_CloseUp.png"),  178.0f,   6.0f,  68.0f, FVector(6.0f,  0.0f, -4.0f), true, false, 0.5f });

	bRunningValidation = true;
	bAutoRotate = false;
	ValStage = 0;
	ShotIndex = 0;
	FrameIndex = 0;
	StageTimer = 0.0f;
	bShotPending = false;
	FrameTimesMs.Empty();

	IFileManager::Get().MakeDirectory(*(FPaths::ProjectSavedDir() / TEXT("Validation/frames")), true);
	UE_LOG(LogTemp, Display, TEXT("FloralEye Validation started (%d shots + 120 live frames)."), Shots.Num());
}

void AFloralEyeOrbitPawn::WriteTelemetryJson()
{
	float SumMs = 0.0f;
	for (float Ms : FrameTimesMs) { SumMs += Ms; }
	const float AvgMs = FrameTimesMs.Num() > 0 ? SumMs / FrameTimesMs.Num() : 0.0f;
	const float AvgFps = AvgMs > 0.001f ? 1000.0f / AvgMs : 0.0f;

	const int32 FlowerCnt = SculptureActor.IsValid() ? SculptureActor->TotalFlowerInstances : 0;
	const int32 PartCnt = SculptureActor.IsValid() ? SculptureActor->TotalParticleInstances : 0;

	const FString OutStr = FString::Printf(
		TEXT("{\n  \"avgFrameMs\": %.2f,\n  \"avgFps\": %.2f,\n  \"recordedSamples\": %d,\n  \"totalFlowerInstances\": %d,\n  \"totalParticleInstances\": %d,\n  \"shotsCaptured\": %d,\n  \"animationFramesCaptured\": %d\n}\n"),
		AvgMs, AvgFps, FrameTimesMs.Num(), FlowerCnt, PartCnt, Shots.Num(), FrameIndex
	);
	const FString Path = FPaths::ProjectSavedDir() / TEXT("Validation/ue5_validation_telemetry.json");
	FFileHelper::SaveStringToFile(OutStr, *Path);
	UE_LOG(LogTemp, Display, TEXT("FloralEye Telemetry saved: %s (avg %.1f FPS)"), *Path, AvgFps);
}

void AFloralEyeOrbitPawn::TickValidation(float DeltaTime)
{
	FrameTimesMs.Add(DeltaTime * 1000.0f);
	const FString ValDir = FPaths::ProjectSavedDir() / TEXT("Validation");

	if (ValStage == 0)
	{
		if (ShotIndex >= Shots.Num())
		{
			ValStage = 1;
			FrameIndex = 0;
			StageTimer = 0.0f;
			if (SculptureActor.IsValid()) { SculptureActor->SetWindEnabledSmooth(true); }
			return;
		}

		const FValidationShot& S = Shots[ShotIndex];
		CurYaw = GoalYaw = S.Yaw;
		CurPitch = GoalPitch = S.Pitch;
		CurArm = GoalArm = S.Arm;
		CurFocus = GoalFocus = S.Focus;
		SetActorLocation(CurFocus);
		SpringArm->SetRelativeRotation(FRotator(CurPitch, CurYaw, 0.0f));
		SpringArm->TargetArmLength = CurArm;

		if (SculptureActor.IsValid())
		{
			if (S.bForceZeroWind) { SculptureActor->ForceZeroWindState(); }
			else if (S.FileName == TEXT("16_StrongerGust.png")) { SculptureActor->SetWindGustOverride(0.95f, 0.72f); }
			else { SculptureActor->SetWindGustOverride(0.36f, 0.28f); SculptureActor->SetWindEnabledSmooth(S.bWindEnabled); }
		}

		StageTimer += DeltaTime;
		if (StageTimer >= S.SettleSeconds && !bShotPending)
		{
			const FString OutPng = ValDir / S.FileName;
			FScreenshotRequest::RequestScreenshot(OutPng, false, false);
			bShotPending = true;
			StageTimer = 0.0f;
		}
		else if (bShotPending && StageTimer >= 0.35f)
		{
			bShotPending = false;
			ShotIndex++;
			StageTimer = 0.0f;
		}
	}
	else if (ValStage == 1)
	{
		// Record 120 real-time animation frames (0-59 stationary travelling wind wave + 60-119 360° cinematic sweep)
		if (FrameIndex >= 120)
		{
			ValStage = 2;
			WriteTelemetryJson();
			if (FParse::Param(FCommandLine::Get(), TEXT("RunFloralValidation")))
			{
				UKismetSystemLibrary::QuitGame(GetWorld(), Cast<APlayerController>(GetController()), EQuitPreference::Quit, true);
			}
			bRunningValidation = false;
			return;
		}

		if (FrameIndex < 60)
		{
			const float Wt = static_cast<float>(FrameIndex) / 59.0f;
			CurYaw = GoalYaw = 172.0f + 16.0f * FMath::Sin(Wt * UE_PI);
			CurPitch = GoalPitch = -5.0f;
			CurArm = GoalArm = 198.0f;
		}
		else
		{
			const float T = static_cast<float>(FrameIndex - 60) / 59.0f;
			CurYaw = GoalYaw = 180.0f - T * 360.0f;
			CurPitch = GoalPitch = -12.0f + 10.0f * FMath::Sin(T * UE_TWO_PI);
			CurArm = GoalArm = 212.0f + 18.0f * FMath::Sin(T * UE_TWO_PI * 0.5f);
		}
		CurFocus = GoalFocus = FVector(0.0f, 0.0f, 6.0f);
		SetActorLocation(CurFocus);
		SpringArm->SetRelativeRotation(FRotator(CurPitch, CurYaw, 0.0f));
		SpringArm->TargetArmLength = CurArm;

		StageTimer += DeltaTime;
		if (StageTimer >= 0.06f)
		{
			const FString FramePng = ValDir / FString::Printf(TEXT("frames/frame_%04d.png"), FrameIndex);
			FScreenshotRequest::RequestScreenshot(FramePng, false, false);
			FrameIndex++;
			StageTimer = 0.0f;
		}
	}
}

void AFloralEyeOrbitPawn::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	if (bRunningValidation)
	{
		TickValidation(DeltaTime);
		return;
	}

	const float Dt = FMath::Clamp(DeltaTime, 0.0f, 0.05f);
	APlayerController* PC = Cast<APlayerController>(GetController());

	if (PC)
	{
		// Mouse drag rotation
		if (PC->IsInputKeyDown(EKeys::LeftMouseButton))
		{
			float MX = 0.0f, MY = 0.0f;
			if (PC->GetMousePosition(MX, MY))
			{
				if (!bDragging)
				{
					bDragging = true;
					LastMousePos = FVector2D(MX, MY);
				}
				else
				{
					const FVector2D Delta = FVector2D(MX, MY) - LastMousePos;
					LastMousePos = FVector2D(MX, MY);
					if (Delta.SizeSquared() > 0.01f)
					{
						GoalYaw += Delta.X * 0.28f;
						GoalPitch = FMath::Clamp(GoalPitch - Delta.Y * 0.24f, -82.0f, 82.0f);
						bAutoRotate = false;
					}
				}
			}
		}
		else
		{
			bDragging = false;
		}

		// Scroll wheel zoom
		if (PC->WasInputKeyJustPressed(EKeys::MouseScrollUp))
		{
			GoalArm = FMath::Clamp(GoalArm * 0.88f, 32.0f, 340.0f);
			bAutoRotate = false;
		}
		if (PC->WasInputKeyJustPressed(EKeys::MouseScrollDown))
		{
			GoalArm = FMath::Clamp(GoalArm * 1.13f, 32.0f, 340.0f);
			bAutoRotate = false;
		}

		ApplyTouchPinch(Dt);
	}

	if (bAutoRotate)
	{
		GoalYaw -= AutoRotateSpeedDeg * Dt;
	}

	// Smooth exponential camera damping
	const float K = 1.0f - FMath::Exp(-7.5f * Dt);
	CurYaw = FMath::Lerp(CurYaw, GoalYaw, K);
	CurPitch = FMath::Lerp(CurPitch, GoalPitch, K);
	CurArm = FMath::Lerp(CurArm, GoalArm, K);
	CurFocus = FMath::Lerp(CurFocus, GoalFocus, K);

	SetActorLocation(CurFocus);
	SpringArm->SetRelativeRotation(FRotator(CurPitch, CurYaw, 0.0f));
	SpringArm->TargetArmLength = CurArm;
}
