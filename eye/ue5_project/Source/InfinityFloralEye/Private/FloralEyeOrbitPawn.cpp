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

	if (FParse::Param(FCommandLine::Get(), TEXT("RunV71DetachmentValidation")))
	{
		RunV71DetachmentValidation();
	}
	else if (FParse::Param(FCommandLine::Get(), TEXT("RunFloralValidation")))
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
	if (SculptureActor.IsValid()) { SculptureActor->ResetAllDetachments(); }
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

	{
		FInputKeyBinding BT(FInputChord(EKeys::T), IE_Pressed);
		BT.KeyDelegate.GetDelegateForManualSet().BindLambda([this]() {
			if (SculptureActor.IsValid()) { SculptureActor->TriggerDetachmentEvent(false); }
		});
		PlayerInputComponent->KeyBindings.Add(MoveTemp(BT));
	}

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

void AFloralEyeOrbitPawn::RunV71DetachmentValidation()
{
	bRunningV71 = true;
	bRunningValidation = false;
	bV71StepEntered = false;
	bAutoRotate = false;
	V71Step = 0;
	V71Frame = 0;
	StageTimer = 0.0f;
	bShotPending = false;
	FrameTimesMs.Empty();

	IFileManager::Get().MakeDirectory(*(FPaths::ProjectSavedDir() / TEXT("ValidationV71/frames")), true);
	if (SculptureActor.IsValid())
	{
		SculptureActor->SetAutoDetachScheduler(false);
		SculptureActor->ResetAllDetachments();
		SculptureActor->SetWindGustOverride(0.42f, 0.30f);
		SculptureActor->SetWindEnabledSmooth(true);
	}
	UE_LOG(LogTemp, Display, TEXT("V7.1 Detachment live validation started (12 states + 6 angles + 180 frames)."));
}

void AFloralEyeOrbitPawn::WriteV71TelemetryJson()
{
	float SumMs = 0.0f;
	for (float Ms : FrameTimesMs) { SumMs += Ms; }
	const float AvgMs = FrameTimesMs.Num() > 0 ? SumMs / FrameTimesMs.Num() : 0.0f;
	const float AvgFps = AvgMs > 0.001f ? 1000.0f / AvgMs : 0.0f;
	AFloralEyeSculptureActor* S = SculptureActor.Get();
	const FString OutStr = FString::Printf(
		TEXT("{\n  \"avgFrameMs\": %.2f,\n  \"avgFps\": %.2f,\n  \"recordedSamples\": %d,\n  \"totalFlowerInstances\": %d,\n  \"totalDetachmentEvents\": %d,\n  \"peakSimultaneousDetached\": %d,\n  \"minEyeEllipsoidRatio\": %.3f,\n  \"minFloorClearanceCm\": %.2f,\n  \"maxFrameJumpCm\": %.3f,\n  \"resetRestoredAll\": %s,\n  \"framesCaptured\": %d\n}\n"),
		AvgMs, AvgFps, FrameTimesMs.Num(),
		S ? S->TotalFlowerInstances : 0,
		S ? S->TotalDetachmentEvents : 0,
		S ? S->PeakSimultaneousDetached : 0,
		S ? S->MinEyeEllipsoidRatio : 0.0f,
		S ? S->MinFloorClearanceCm : 0.0f,
		S ? S->MaxFrameJumpCm : 0.0f,
		(S && S->VerifyResetMatchesRest()) ? TEXT("true") : TEXT("false"),
		V71Frame
	);
	const FString Path = FPaths::ProjectSavedDir() / TEXT("ValidationV71/ue5_v71_telemetry.json");
	FFileHelper::SaveStringToFile(OutStr, *Path);
	UE_LOG(LogTemp, Display, TEXT("V7.1 Telemetry saved: %s (avg %.1f FPS)"), *Path, AvgFps);
}

void AFloralEyeOrbitPawn::TickV71Validation(float DeltaTime)
{
	FrameTimesMs.Add(DeltaTime * 1000.0f);
	StageTimer += DeltaTime;
	const FString ValDir = FPaths::ProjectSavedDir() / TEXT("ValidationV71");
	const FVector EyeC(0.0f, 0.0f, 12.0f);
	auto Aim = [this](float Yaw, float Pitch, float Arm, const FVector& Foc)
	{
		CurYaw = GoalYaw = Yaw; CurPitch = GoalPitch = Pitch; CurArm = GoalArm = Arm; CurFocus = GoalFocus = Foc;
		SetActorLocation(CurFocus);
		SpringArm->SetRelativeRotation(FRotator(CurPitch, CurYaw, 0.0f));
		SpringArm->TargetArmLength = CurArm;
	};
	auto Shot = [&](const TCHAR* Name, float WaitSec)
	{
		if (StageTimer >= WaitSec && !bShotPending)
		{
			FScreenshotRequest::RequestScreenshot(ValDir / Name, false, false);
			bShotPending = true; StageTimer = 0.0f;
		}
		else if (bShotPending && StageTimer >= 0.25f)
		{
			bShotPending = false; bV71StepEntered = false; V71Step++; StageTimer = 0.0f;
		}
	};

	AFloralEyeSculptureActor* S = SculptureActor.Get();
	switch (V71Step)
	{
	case 0: // 01_Rest (wait 4.5s warmup for shaders/PSOs)
		Aim(176.0f, -4.0f, 224.0f, EyeC);
		if (S && !bV71StepEntered) { bV71StepEntered = true; S->ForceZeroWindState(); }
		Shot(TEXT("01_Rest.png"), 4.5f);
		break;
	case 1: // 02_GentleWind
		if (S && !bV71StepEntered) { bV71StepEntered = true; S->SetWindGustOverride(0.40f, 0.28f); S->SetWindEnabledSmooth(true); }
		Shot(TEXT("02_GentleWind.png"), 1.0f);
		break;
	case 2: // 03_OuterBend + trigger Event 1
		if (S && !bV71StepEntered) { bV71StepEntered = true; S->SetWindGustOverride(0.75f, 0.55f); S->TriggerDetachmentEvent(false, 0); }
		Shot(TEXT("03_OuterBend.png"), 0.25f);
		break;
	case 3: // 04_ReleaseStart close-up
		Aim(160.0f, -8.0f, 82.0f, S ? S->GetLatestDetachedWorldPos() : EyeC);
		Shot(TEXT("04_ReleaseStart.png"), 0.45f);
		break;
	case 4: // 05_FullSeparation
		Aim(168.0f, -6.0f, 92.0f, S ? S->GetLatestDetachedWorldPos() : EyeC);
		Shot(TEXT("05_FullSeparation.png"), 0.85f);
		break;
	case 5: // Trigger Event 2 (medium lily + rare 3D petal) & capture 06_CurvedDrift
		if (S && !bV71StepEntered) { bV71StepEntered = true; S->TriggerDetachmentEvent(false, 1); S->TriggerDetachmentEvent(true, 1); }
		Aim(174.0f, -4.0f, 232.0f, FVector(0.0f, 8.0f, 12.0f));
		Shot(TEXT("06_CurvedDrift.png"), 1.4f);
		break;
	case 6: // 07_NaturalRotation close-up
		Aim(156.0f, -10.0f, 92.0f, S ? S->GetLatestDetachedWorldPos() : EyeC);
		Shot(TEXT("07_NaturalRotation.png"), 0.55f);
		break;
	case 7: // 08_PetalSecondary close-up
		Aim(172.0f, -6.0f, 130.0f, FVector(0.0f, -20.0f, 22.0f));
		Shot(TEXT("08_PetalSecondary.png"), 0.4f);
		break;
	case 8: // Trigger Event 3 (floor reflection arc) & capture 09_SparseParticles
		if (S && !bV71StepEntered) { bV71StepEntered = true; S->TriggerDetachmentEvent(false, 2); }
		Aim(176.0f, -4.0f, 240.0f, FVector(0.0f, 6.0f, 10.0f));
		Shot(TEXT("09_SparseParticles.png"), 1.6f);
		break;
	case 9: // 10_Dissolving
		Aim(176.0f, -4.0f, 240.0f, FVector(0.0f, 8.0f, 10.0f));
		Shot(TEXT("10_Dissolving.png"), 1.8f);
		break;
	case 10: // 11_MultiFlower
		Aim(174.0f, -6.0f, 248.0f, FVector(0.0f, 4.0f, 8.0f));
		Shot(TEXT("11_MultiFlower.png"), 0.5f);
		break;
	case 11: // 6 required angles during active detachment
		Aim(180.0f, -4.0f, 224.0f, EyeC); Shot(TEXT("angle_front.png"), 0.25f); break;
	case 12:
		Aim(138.0f, -12.0f, 220.0f, EyeC); Shot(TEXT("angle_three_quarter.png"), 0.25f); break;
	case 13:
		Aim(90.0f, -2.0f, 220.0f, EyeC); Shot(TEXT("angle_pure_side.png"), 0.25f); break;
	case 14:
		Aim(0.0f, -4.0f, 220.0f, EyeC); Shot(TEXT("angle_rear.png"), 0.25f); break;
	case 15:
		if (S && !bV71StepEntered) { bV71StepEntered = true; S->TriggerDetachmentEvent(false, 1); }
		Aim(162.0f, -8.0f, 82.0f, S ? S->GetLatestDetachedWorldPos() : EyeC); Shot(TEXT("angle_closeup.png"), 0.75f); break;
	case 16:
		Aim(160.0f, -11.0f, 290.0f, FVector(0.0f, 0.0f, -12.0f)); Shot(TEXT("angle_floor.png"), 0.35f); break;
	case 17: // Record 180 continuous real-time frames (7.5 s @ 24 FPS)
		Aim(172.0f + 18.0f * FMath::Sin(static_cast<float>(V71Frame) / 179.0f * UE_PI), -6.0f, 238.0f, FVector(0.0f, 4.0f, 10.0f));
		if (V71Frame == 20 && S && StageTimer <= DeltaTime * 1.5f) { S->TriggerDetachmentEvent(false, 0); }
		if (V71Frame == 55 && S && StageTimer <= DeltaTime * 1.5f) { S->TriggerDetachmentEvent(true, 1); }
		if (StageTimer >= 0.045f)
		{
			FScreenshotRequest::RequestScreenshot(ValDir / FString::Printf(TEXT("frames/frame_%04d.png"), V71Frame), false, false);
			V71Frame++;
			StageTimer = 0.0f;
			if (V71Frame >= 180) { bV71StepEntered = false; V71Step++; }
		}
		break;
	case 18: // 12_ReversibleReset guaranteed execution!
		if (S && !bV71StepEntered) { bV71StepEntered = true; S->ResetAllDetachments(); S->ForceZeroWindState(); }
		Aim(176.0f, -4.0f, 224.0f, EyeC);
		Shot(TEXT("12_ReversibleReset.png"), 0.7f);
		break;
	default:
		WriteV71TelemetryJson();
		bRunningV71 = false;
		UKismetSystemLibrary::QuitGame(GetWorld(), Cast<APlayerController>(GetController()), EQuitPreference::Quit, true);
		break;
	}
}

void AFloralEyeOrbitPawn::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	if (bRunningV71)
	{
		TickV71Validation(DeltaTime);
		return;
	}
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
