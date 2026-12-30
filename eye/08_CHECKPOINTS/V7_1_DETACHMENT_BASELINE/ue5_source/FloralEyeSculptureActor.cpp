#include "FloralEyeSculptureActor.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

AFloralEyeSculptureActor::AFloralEyeSculptureActor()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = true;

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	SetRootComponent(RootScene);

	auto MakeCoreComp = [this](const TCHAR* Name, bool bShadow) -> UStaticMeshComponent*
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(RootScene);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetMobility(EComponentMobility::Movable);
		C->bCastDynamicShadow = bShadow;
		return C;
	};

	// V5 Optical Eye & Sculpted 3D Eyelid Cushion Architecture
	ScleraIvoryBedComp = MakeCoreComp(TEXT("ScleraIvoryBed"), true);
	UpperEyelidCushionComp = MakeCoreComp(TEXT("UpperEyelidCushion"), true);
	LowerEyelidCushionComp = MakeCoreComp(TEXT("LowerEyelidCushion"), true);
	PupilRecessedBowlComp = MakeCoreComp(TEXT("PupilRecessedBowl"), true);
	LimbalOrganicRootsComp = MakeCoreComp(TEXT("LimbalOrganicRoots"), true);
	CorneaDomeComp = MakeCoreComp(TEXT("CorneaDome"), false);
	LowerTearMeniscusComp = MakeCoreComp(TEXT("LowerTearMeniscus"), false);
	EyelashesComp = MakeCoreComp(TEXT("Eyelashes"), true);
	RearCalyxComp = MakeCoreComp(TEXT("RearCalyx"), true);

	auto MakeAtmoHISM = [this](const TCHAR* Name) -> UHierarchicalInstancedStaticMeshComponent*
	{
		UHierarchicalInstancedStaticMeshComponent* H = CreateDefaultSubobject<UHierarchicalInstancedStaticMeshComponent>(Name);
		H->SetupAttachment(RootScene);
		H->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		H->SetCastShadow(false);
		H->SetMobility(EComponentMobility::Movable);
		H->bReceivesDecals = false;
		H->bAffectDistanceFieldLighting = false;
		H->bAffectDynamicIndirectLighting = false;
		return H;
	};

	ParticlesHISM = MakeAtmoHISM(TEXT("SubtleParticlesHISM"));
}

void AFloralEyeSculptureActor::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	if (ScleraIvoryBedMesh) { ScleraIvoryBedComp->SetStaticMesh(ScleraIvoryBedMesh); }
	if (UpperEyelidCushionMesh) { UpperEyelidCushionComp->SetStaticMesh(UpperEyelidCushionMesh); }
	if (LowerEyelidCushionMesh) { LowerEyelidCushionComp->SetStaticMesh(LowerEyelidCushionMesh); }
	if (PupilRecessedBowlMesh) { PupilRecessedBowlComp->SetStaticMesh(PupilRecessedBowlMesh); }
	if (LimbalOrganicRootsMesh) { LimbalOrganicRootsComp->SetStaticMesh(LimbalOrganicRootsMesh); }
	if (CorneaDomeMesh) { CorneaDomeComp->SetStaticMesh(CorneaDomeMesh); }
	if (LowerTearMeniscusMesh) { LowerTearMeniscusComp->SetStaticMesh(LowerTearMeniscusMesh); }
	if (EyelashesMesh) { EyelashesComp->SetStaticMesh(EyelashesMesh); }
	if (RearCalyxMesh) { RearCalyxComp->SetStaticMesh(RearCalyxMesh); }
}

void AFloralEyeSculptureActor::BeginPlay()
{
	Super::BeginPlay();
	DirCur = WindDirection.GetSafeNormal();
	if (DirCur.IsNearlyZero()) { DirCur = FVector2D(0.86f, 0.36f); }
	StrengthCur = WindEnabled ? WindStrength : 0.0f;
	PushWindToMPC();
}

void AFloralEyeSculptureActor::ForceZeroWindState()
{
	WindEnabled = false;
	StrengthCur = 0.0f;
	StrengthVel = 0.0f;
	GustCur = 0.0f;
	GustVel = 0.0f;
	StamenLagCur = 0.0f;
	StamenLagVel = 0.0f;
	CurrentSmoothedStrength = 0.0f;
	CurrentSmoothedGust = 0.0f;
	PushWindToMPC();
}

void AFloralEyeSculptureActor::SetWindEnabledSmooth(bool bEnabled)
{
	WindEnabled = bEnabled;
}

void AFloralEyeSculptureActor::SetWindGustOverride(float StrengthVal, float GustVal)
{
	WindEnabled = StrengthVal > 0.001f || GustVal > 0.001f;
	WindStrength = FMath::Clamp(StrengthVal, 0.0f, 2.0f);
	GustIntensity = FMath::Clamp(GustVal, 0.0f, 2.0f);
}

template <typename T>
static void StepCriticallyDamped(T& Value, T& Velocity, T Target, float Omega, float Zeta, float Dt)
{
	const T F = static_cast<T>(Omega * Omega);
	const T D = static_cast<T>(2.0f * Zeta * Omega);
	const T Accel = (Target - Value) * F - Velocity * D;
	Velocity += Accel * static_cast<T>(Dt);
	Value += Velocity * static_cast<T>(Dt);
}

void AFloralEyeSculptureActor::UpdateCoherentWind(float DeltaTime)
{
	const float Dt = FMath::Clamp(DeltaTime, 0.0f, 0.05f);
	const float Speed = FMath::Max(0.05f, AnimationSpeed);
	const float Zeta = FMath::Clamp(1.12f * MotionDamping, 0.65f, 3.0f);

	if (WindEnabled)
	{
		WindTime += static_cast<double>(Dt * Speed);
	}

	// Slow organic direction drift (never abrupt jumps or jitter)
	FVector2D BaseDir = WindDirection.GetSafeNormal();
	if (BaseDir.IsNearlyZero()) { BaseDir = FVector2D(0.86f, 0.36f); }
	const float DriftAngle = 0.22f * FMath::Sin(static_cast<float>(WindTime * 0.10)) +
		0.10f * FMath::Sin(static_cast<float>(WindTime * 0.041 + 1.3));
	const float Ca = FMath::Cos(DriftAngle);
	const float Sa = FMath::Sin(DriftAngle);
	const FVector2D TargetDir(BaseDir.X * Ca - BaseDir.Y * Sa, BaseDir.X * Sa + BaseDir.Y * Ca);

	StepCriticallyDamped(DirCur.X, DirVel.X, TargetDir.X, 1.35f, Zeta, Dt);
	StepCriticallyDamped(DirCur.Y, DirVel.Y, TargetDir.Y, 1.35f, Zeta, Dt);

	// Smooth low-frequency gust envelope combining two incommensurate swells
	const float GustFreq = FMath::Max(0.02f, GustFrequency);
	const float SwellA = 0.5f + 0.5f * FMath::Sin(static_cast<float>(WindTime * GustFreq * UE_TWO_PI));
	const float SwellB = 0.5f + 0.5f * FMath::Sin(static_cast<float>(WindTime * GustFreq * 0.618f * UE_TWO_PI + 1.9));
	const float TargetGust = WindEnabled ? (GustIntensity * FMath::Pow(SwellA * 0.65f + SwellB * 0.35f, 2.0f)) : 0.0f;
	const float TargetStrength = WindEnabled ? WindStrength : 0.0f;

	StepCriticallyDamped(StrengthCur, StrengthVel, TargetStrength, 1.55f, Zeta, Dt);
	StepCriticallyDamped(GustCur, GustVel, TargetGust, 1.25f, Zeta, Dt);

	// Continuous spatial breeze propagation phase
	const float FlowSpeed = 0.58f + 1.05f * (StrengthCur + GustCur);
	if (WindEnabled || StrengthCur > 0.001f)
	{
		TravelPhase += static_cast<double>(Dt * Speed * FlowSpeed);
	}

	// Delayed secondary spring-damper state specifically for slender stamens & anthers (~0.95 Hz trailing response)
	const float StamenTarget = WindEnabled ? (0.58f * GustCur + 0.42f * StrengthCur * (0.5f + 0.5f * FMath::Sin(static_cast<float>(WindTime * 0.95f * UE_TWO_PI + 0.7f)))) : 0.0f;
	StepCriticallyDamped(StamenLagCur, StamenLagVel, StamenTarget, 2.15f, Zeta * 1.15f, Dt);

	CurrentSmoothedStrength = FMath::Max(0.0f, StrengthCur);
	CurrentSmoothedGust = FMath::Max(0.0f, GustCur);
}

void AFloralEyeSculptureActor::UpdateAnatomicalMicroMotion(float DeltaTime)
{
	MicroTime += static_cast<double>(FMath::Clamp(DeltaTime, 0.0f, 0.05f));

	// Smooth, irregular 2-4% pupil dilation (never mechanical pulsing!)
	if (PupilRecessedBowlComp)
	{
		const float P1 = FMath::Sin(static_cast<float>(MicroTime * 0.37));
		const float P2 = FMath::Sin(static_cast<float>(MicroTime * 0.19 + 2.1));
		const float P3 = FMath::Sin(static_cast<float>(MicroTime * 0.071 + 4.4));
		const float Dilation = 1.0f + 0.026f * (0.50f * P1 + 0.32f * P2 + 0.18f * P3);
		PupilRecessedBowlComp->SetRelativeScale3D(FVector(1.0f, Dilation, Dilation));
	}

	// Extremely subtle whole-eye living micro-drift (±0.35° max, preserves silhouette!)
	const float MicroYaw = 0.32f * FMath::Sin(static_cast<float>(MicroTime * 0.21 + 0.6));
	const float MicroPitch = 0.22f * FMath::Sin(static_cast<float>(MicroTime * 0.15 + 1.8));
	SetActorRotation(FRotator(MicroPitch, MicroYaw, 0.0f));
}

void AFloralEyeSculptureActor::PushWindToMPC()
{
	if (!WindMPC || !GetWorld()) { return; }
	UMaterialParameterCollectionInstance* Inst = GetWorld()->GetParameterCollectionInstance(WindMPC);
	if (!Inst) { return; }

	const FVector2D NDir = DirCur.GetSafeNormal();
	Inst->SetVectorParameterValue(TEXT("WindDirAndStrength"),
		FLinearColor(NDir.X, NDir.Y, 0.0f, CurrentSmoothedStrength));
	Inst->SetVectorParameterValue(TEXT("WindPhaseAndGust"),
		FLinearColor(static_cast<float>(FMath::Fmod(TravelPhase, 628.3185)), CurrentSmoothedGust, StamenLagCur, static_cast<float>(FMath::Fmod(WindTime, 628.3185))));
	Inst->SetVectorParameterValue(TEXT("FlexMultipliers"),
		FLinearColor(FlowerSwayAmount, PetalFlexAmount, StamenFlexAmount, WindEnabled ? 1.0f : 0.0f));
	const FVector Origin = GetActorLocation();
	Inst->SetVectorParameterValue(TEXT("WindOriginAndScale"),
		FLinearColor(Origin.Y, Origin.Z, Origin.X, 0.020f));
}

void AFloralEyeSculptureActor::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	UpdateCoherentWind(DeltaTime);
	UpdateAnatomicalMicroMotion(DeltaTime);
	PushWindToMPC();

	// Extremely subtle slow drift for distant stars only (zero floating petals/confetti!)
	if (ParticlesHISM && ParticlesHISM->GetInstanceCount() > 0)
	{
		ParticlesHISM->SetRelativeRotation(FRotator(0.0f, static_cast<float>(WindTime * 0.14), 0.0f));
	}
}

bool AFloralEyeSculptureActor::RebuildSculptureFromManifest()
{
	const FString ManifestPath = FPaths::ProjectContentDir() / TEXT("Data/floral_eye_instances_ue5.json");
	FString JsonStr;
	if (!FFileHelper::LoadFileToString(JsonStr, *ManifestPath))
	{
		UE_LOG(LogTemp, Error, TEXT("FloralEye: Failed to read manifest %s"), *ManifestPath);
		return false;
	}

	TSharedPtr<FJsonObject> RootObj;
	TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonStr);
	if (!FJsonSerializer::Deserialize(Reader, RootObj) || !RootObj.IsValid())
	{
		UE_LOG(LogTemp, Error, TEXT("FloralEye: Failed to parse manifest JSON."));
		return false;
	}

	for (auto& Pair : FlowerHISMs)
	{
		if (Pair.Value)
		{
			Pair.Value->ClearInstances();
			Pair.Value->DestroyComponent();
		}
	}
	FlowerHISMs.Empty();

	if (ScleraIvoryBedMesh) { ScleraIvoryBedComp->SetStaticMesh(ScleraIvoryBedMesh); }
	if (UpperEyelidCushionMesh) { UpperEyelidCushionComp->SetStaticMesh(UpperEyelidCushionMesh); }
	if (LowerEyelidCushionMesh) { LowerEyelidCushionComp->SetStaticMesh(LowerEyelidCushionMesh); }
	if (PupilRecessedBowlMesh) { PupilRecessedBowlComp->SetStaticMesh(PupilRecessedBowlMesh); }
	if (LimbalOrganicRootsMesh) { LimbalOrganicRootsComp->SetStaticMesh(LimbalOrganicRootsMesh); }
	if (CorneaDomeMesh) { CorneaDomeComp->SetStaticMesh(CorneaDomeMesh); }
	if (LowerTearMeniscusMesh) { LowerTearMeniscusComp->SetStaticMesh(LowerTearMeniscusMesh); }
	if (EyelashesMesh) { EyelashesComp->SetStaticMesh(EyelashesMesh); }
	if (RearCalyxMesh) { RearCalyxComp->SetStaticMesh(RearCalyxMesh); }

	const TArray<TSharedPtr<FJsonValue>>* InstArr = nullptr;
	if (!RootObj->TryGetArrayField(TEXT("instances"), InstArr) || !InstArr)
	{
		UE_LOG(LogTemp, Error, TEXT("FloralEye: Missing 'instances' array."));
		return false;
	}

	TMap<FString, TArray<FTransform>> Grouped;
	for (const TSharedPtr<FJsonValue>& Val : *InstArr)
	{
		const TSharedPtr<FJsonObject> Obj = Val->AsObject();
		if (!Obj.IsValid()) { continue; }
		const FString Proto = Obj->GetStringField(TEXT("proto"));
		const TArray<TSharedPtr<FJsonValue>>& LocA = Obj->GetArrayField(TEXT("location"));
		const TArray<TSharedPtr<FJsonValue>>& QuatA = Obj->GetArrayField(TEXT("quat"));
		const float Sc = static_cast<float>(Obj->GetNumberField(TEXT("scale")));
		if (LocA.Num() < 3 || QuatA.Num() < 4) { continue; }
		const FVector Loc(LocA[0]->AsNumber(), LocA[1]->AsNumber(), LocA[2]->AsNumber());
		const FQuat Q(QuatA[0]->AsNumber(), QuatA[1]->AsNumber(), QuatA[2]->AsNumber(), QuatA[3]->AsNumber());
		Grouped.FindOrAdd(Proto).Add(FTransform(Q.GetNormalized(), Loc, FVector(Sc)));
	}

	TotalFlowerInstances = 0;
	for (const auto& Pair : Grouped)
	{
		const FString& ProtoName = Pair.Key;
		TObjectPtr<UStaticMesh>* MeshPtr = PrototypeMeshes.Find(ProtoName);
		if (!MeshPtr || !(*MeshPtr))
		{
			UE_LOG(LogTemp, Warning, TEXT("FloralEye: Missing prototype mesh asset for %s"), *ProtoName);
			continue;
		}
		UHierarchicalInstancedStaticMeshComponent* HISM = NewObject<UHierarchicalInstancedStaticMeshComponent>(this, *FString::Printf(TEXT("HISM_%s"), *ProtoName));
		HISM->RegisterComponent();
		HISM->AttachToComponent(RootScene, FAttachmentTransformRules::KeepRelativeTransform);
		HISM->SetStaticMesh(*MeshPtr);
		HISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		HISM->SetMobility(EComponentMobility::Movable);
		HISM->bCastDynamicShadow = true;
		HISM->bReceivesDecals = false;
		HISM->BoundsScale = 1.18f;
		HISM->AddInstances(Pair.Value, false, false);
		HISM->BuildTreeIfOutdated(false, false);

		FlowerHISMs.Add(ProtoName, HISM);
		TotalFlowerInstances += Pair.Value.Num();
	}

	RebuildSubtleParticles();
	UE_LOG(LogTemp, Display, TEXT("FloralEye V6: Rebuilt %d HISM flower instances across %d prototypes + %d distant stars."),
		TotalFlowerInstances, FlowerHISMs.Num(), TotalParticleInstances);
	return TotalFlowerInstances > 0;
}

void AFloralEyeSculptureActor::RebuildSubtleParticles()
{
	if (ParticlesHISM)
	{
		ParticlesHISM->ClearInstances();
		if (ParticleMesh) { ParticlesHISM->SetStaticMesh(ParticleMesh); }
		if (ParticleMaterial) { ParticlesHISM->SetMaterial(0, ParticleMaterial); }

		FRandomStream Rng(60917);
		TArray<FTransform> Transforms;
		Transforms.Reserve(145);
		for (int32 i = 0; i < 145; ++i)
		{
			const float Angle = Rng.FRandRange(0.0f, UE_TWO_PI);
			const float Elev = Rng.FRandRange(-0.48f, 0.56f);
			const float Dist = Rng.FRandRange(520.0f, 1280.0f);
			const float X = -FMath::Cos(Elev) * FMath::Abs(FMath::Cos(Angle)) * Dist * 0.92f + Rng.FRandRange(-80.0f, 110.0f);
			const float Y = FMath::Cos(Elev) * FMath::Sin(Angle) * Dist;
			const float Z = FMath::Sin(Elev) * Dist * 0.72f + 10.0f;
			// Strictly keep sparse particles clear of central eye cone & pupil!
			if (FVector2D(Y, Z - 12.0f).Size() < 155.0f || FVector(X, Y, Z).Size() < 480.0f) { continue; }
			const float Sc = Rng.FRandRange(0.0045f, 0.012f);
			Transforms.Add(FTransform(FQuat::Identity, FVector(X, Y, Z), FVector(Sc)));
		}
		ParticlesHISM->AddInstances(Transforms, false, false);
		TotalParticleInstances = Transforms.Num();
	}
}
