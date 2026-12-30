#include "FloralEyeSculptureActor.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

AFloralEyeSculptureActor::AFloralEyeSculptureActor()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = true;
	DetachRng.Initialize(71042);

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
	DissolutionMotesHISM = MakeAtmoHISM(TEXT("DissolutionMotesHISM"));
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
	InitDetachmentPool();
}

void AFloralEyeSculptureActor::InitDetachmentPool()
{
	for (FDetachedFlowerSlot& S : DetachedPool)
	{
		if (S.MeshComp) { S.MeshComp->DestroyComponent(); }
		if (S.NiagaraComp) { S.NiagaraComp->DestroyComponent(); }
	}
	DetachedPool.Empty();
	DetachedPool.SetNum(PoolSize);

	for (int32 i = 0; i < PoolSize; ++i)
	{
		FDetachedFlowerSlot& S = DetachedPool[i];
		S.MeshComp = NewObject<UStaticMeshComponent>(this, *FString::Printf(TEXT("DetachedFlower_%d"), i));
		S.MeshComp->RegisterComponent();
		S.MeshComp->AttachToComponent(RootScene, FAttachmentTransformRules::KeepRelativeTransform);
		S.MeshComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		S.MeshComp->SetMobility(EComponentMobility::Movable);
		S.MeshComp->bCastDynamicShadow = true;
		S.MeshComp->SetVisibility(false, true);

		if (DissolutionNiagaraSystem)
		{
			S.NiagaraComp = NewObject<UNiagaraComponent>(this, *FString::Printf(TEXT("DetachedNiagara_%d"), i));
			S.NiagaraComp->RegisterComponent();
			S.NiagaraComp->AttachToComponent(S.MeshComp, FAttachmentTransformRules::KeepRelativeTransform);
			S.NiagaraComp->SetAutoActivate(false);
			S.NiagaraComp->SetAsset(DissolutionNiagaraSystem);
		}
		S.State = EFlowerDetachState::Inactive;
	}

	ActiveMotes.Empty();
	ActiveMotes.SetNum(MaxMotes);
	if (DissolutionMotesHISM)
	{
		DissolutionMotesHISM->ClearInstances();
		if (ParticleMesh) { DissolutionMotesHISM->SetStaticMesh(ParticleMesh); }
		if (DissolutionMoteMaterial) { DissolutionMotesHISM->SetMaterial(0, DissolutionMoteMaterial); }
		TArray<FTransform> ZeroXfs;
		ZeroXfs.Reserve(MaxMotes);
		for (int32 i = 0; i < MaxMotes; ++i)
		{
			ZeroXfs.Add(FTransform(FQuat::Identity, FVector(0.0f, 0.0f, -200.0f), FVector::ZeroVector));
		}
		DissolutionMotesHISM->AddInstances(ZeroXfs, false, false);
	}

	ActiveDetachedCount = 0;
	TotalDetachmentEvents = 0;
	PeakSimultaneousDetached = 0;
	MinEyeEllipsoidRatio = 99.0f;
	MinFloorClearanceCm = 999.0f;
	MaxFrameJumpCm = 0.0f;
	EventCooldown = 2.8f;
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

void AFloralEyeSculptureActor::SetAutoDetachScheduler(bool bEnabled)
{
	DetachmentEnabled = bEnabled;
}

FVector AFloralEyeSculptureActor::GetLatestDetachedWorldPos() const
{
	FVector BestPos = LastDetachedLocalPos;
	float BestTime = -1.0f;
	for (const FDetachedFlowerSlot& S : DetachedPool)
	{
		if (S.State != EFlowerDetachState::Inactive && S.TotalTime >= BestTime)
		{
			BestTime = S.TotalTime;
			BestPos = S.Pos;
		}
	}
	return GetActorTransform().TransformPosition(BestPos);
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

	if (WindEnabled) { WindTime += static_cast<double>(Dt * Speed); }

	FVector2D BaseDir = WindDirection.GetSafeNormal();
	if (BaseDir.IsNearlyZero()) { BaseDir = FVector2D(0.86f, 0.36f); }
	const float DriftAngle = 0.22f * FMath::Sin(static_cast<float>(WindTime * 0.10)) +
		0.10f * FMath::Sin(static_cast<float>(WindTime * 0.041 + 1.3));
	const float Ca = FMath::Cos(DriftAngle);
	const float Sa = FMath::Sin(DriftAngle);
	const FVector2D TargetDir(BaseDir.X * Ca - BaseDir.Y * Sa, BaseDir.X * Sa + BaseDir.Y * Ca);

	StepCriticallyDamped(DirCur.X, DirVel.X, TargetDir.X, 1.35f, Zeta, Dt);
	StepCriticallyDamped(DirCur.Y, DirVel.Y, TargetDir.Y, 1.35f, Zeta, Dt);

	const float GustFreq = FMath::Max(0.02f, GustFrequency);
	const float SwellA = 0.5f + 0.5f * FMath::Sin(static_cast<float>(WindTime * GustFreq * UE_TWO_PI));
	const float SwellB = 0.5f + 0.5f * FMath::Sin(static_cast<float>(WindTime * GustFreq * 0.618f * UE_TWO_PI + 1.9));
	const float TargetGust = WindEnabled ? (GustIntensity * FMath::Pow(SwellA * 0.65f + SwellB * 0.35f, 2.0f)) : 0.0f;
	const float TargetStrength = WindEnabled ? WindStrength : 0.0f;

	StepCriticallyDamped(StrengthCur, StrengthVel, TargetStrength, 1.55f, Zeta, Dt);
	StepCriticallyDamped(GustCur, GustVel, TargetGust, 1.25f, Zeta, Dt);

	const float FlowSpeed = 0.58f + 1.05f * (StrengthCur + GustCur);
	if (WindEnabled || StrengthCur > 0.001f) { TravelPhase += static_cast<double>(Dt * Speed * FlowSpeed); }

	const float StamenTarget = WindEnabled ? (0.58f * GustCur + 0.42f * StrengthCur * (0.5f + 0.5f * FMath::Sin(static_cast<float>(WindTime * 0.95f * UE_TWO_PI + 0.7f)))) : 0.0f;
	StepCriticallyDamped(StamenLagCur, StamenLagVel, StamenTarget, 2.15f, Zeta * 1.15f, Dt);

	CurrentSmoothedStrength = FMath::Max(0.0f, StrengthCur);
	CurrentSmoothedGust = FMath::Max(0.0f, GustCur);
}

FVector AFloralEyeSculptureActor::SampleSharedWindVelocityCm(const FVector& LocalPosCm) const
{
	// Shared wind field matching wind_field.py (UE5 cm: X forward, Y horiz, Z up)
	const FVector2D NDir = DirCur.GetSafeNormal();
	const FVector Dir3(-0.14f, NDir.X, NDir.Y);
	const FVector DNorm = Dir3.GetSafeNormal();

	const float Proj = FVector::DotProduct(LocalPosCm * 0.01f, DNorm);
	const float Wt = static_cast<float>(WindTime);
	const float Wave = 0.65f * FMath::Sin(3.1f * Proj - Wt * 1.10f) +
		0.35f * FMath::Sin(1.74f * Proj - Wt * 0.75f + LocalPosCm.Z * 0.02f + 1.3f);

	const float BaseCmS = 8.5f * (0.65f + 0.95f * CurrentSmoothedStrength);
	const float GustCmS = 6.8f * CurrentSmoothedGust * (0.75f + 0.25f * FMath::Cos(Proj * 1.8f - Wt * 0.6f));
	const float TurbAmp = BaseCmS * 0.08f;

	const FVector Turb(
		FMath::Cos(LocalPosCm.Y * 0.023f - LocalPosCm.Z * 0.019f + Wt * 0.41f),
		FMath::Sin(LocalPosCm.Z * 0.032f + Wt * 0.55f + LocalPosCm.X * 0.017f),
		FMath::Sin(LocalPosCm.Y * 0.027f + Wt * 0.48f + 1.1f)
	);
	return DNorm * (BaseCmS * (0.82f + 0.22f * Wave) + GustCmS) + Turb * TurbAmp;
}

FVector AFloralEyeSculptureActor::PushOutsideEyeEllipsoidCm(const FVector& LocalPosCm, float& OutRatio) const
{
	// Eye exclusion ellipsoid protecting pupil, iris & white rose sclera (UE5 cm: X forward, Y horiz, Z up)
	const FVector Center(0.0f, -2.0f, 0.0f);
	const FVector Radii(17.5f, 36.5f, 18.5f);
	const FVector Rel((LocalPosCm.X - Center.X) / Radii.X, (LocalPosCm.Y - Center.Y) / Radii.Y, (LocalPosCm.Z - Center.Z) / Radii.Z);
	OutRatio = Rel.Size();
	if (OutRatio < 1.0f && OutRatio > 0.001f)
	{
		return Center + (Rel / OutRatio) * Radii * 1.015f;
	}
	return LocalPosCm;
}

void AFloralEyeSculptureActor::SpawnDissolutionMote(const FVector& OriginLocal, const FVector& BaseVel)
{
	for (FDissolutionMote& M : ActiveMotes)
	{
		if (!M.bAlive)
		{
			M.bAlive = true;
			const float Ang = DetachRng.FRandRange(0.0f, UE_TWO_PI);
			const float Rad = DetachRng.FRandRange(1.2f, 3.2f);
			M.Pos = OriginLocal + FVector(DetachRng.FRandRange(-0.8f, 0.8f), FMath::Cos(Ang) * Rad, FMath::Sin(Ang) * Rad);
			M.Vel = BaseVel * 0.55f + FVector(DetachRng.FRandRange(-1.2f, 1.2f), DetachRng.FRandRange(-1.2f, 1.2f), DetachRng.FRandRange(0.6f, 2.2f));
			M.Age = 0.0f;
			M.Life = DetachRng.FRandRange(1.6f, 2.6f);
			M.BaseScale = DetachRng.FRandRange(0.0032f, 0.0056f); // tiny 1.6–2.8 mm mote!
			return;
		}
	}
}

bool AFloralEyeSculptureActor::TriggerDetachmentEvent(bool bIncludePetal, int32 StyleHint)
{
	if (ActiveDetachedCount >= MaxSimultaneousDetached) { return false; }

	int32 SlotIdx = INDEX_NONE;
	for (int32 i = 0; i < DetachedPool.Num(); ++i)
	{
		if (DetachedPool[i].State == EFlowerDetachState::Inactive)
		{
			SlotIdx = i;
			break;
		}
	}
	if (SlotIdx == INDEX_NONE) { return false; }

	FDetachedFlowerSlot& S = DetachedPool[SlotIdx];
	S.MIDs.Empty();
	S.StateTime = 0.0f;
	S.TotalTime = 0.0f;
	S.DissolveAmount = 0.0f;
	S.MoteSpawnAccum = 0.0f;
	S.MotesSpawned = 0;
	S.bIsPetal = bIncludePetal && (DetachedPetalMesh != nullptr);

	if (S.bIsPetal)
	{
		S.CandidateIndex = INDEX_NONE;
		S.ProtoName = TEXT("SM_Ruby_DetachedPetal");
		S.RestLocal = FTransform(FQuat(FRotator(10.0f, 35.0f, -12.0f)), FVector(3.5f, -30.0f, 19.0f), FVector(1.05f));
		S.MeshComp->SetStaticMesh(DetachedPetalMesh);
		S.MassKg = 0.0038f;
		S.DragCoeff = 1.95f;
		S.GravityScale = 0.16f;
		S.OutwardImpulseCm = 4.8f;
	}
	else
	{
		if (DetachCandidates.Num() == 0) { return false; }
		int32 Picked = INDEX_NONE;
		for (int32 Attempt = 0; Attempt < DetachCandidates.Num(); ++Attempt)
		{
			const int32 Idx = (CandidateCursor + Attempt) % DetachCandidates.Num();
			FDetachCandidate& C = DetachCandidates[Idx];
			if (C.bActiveDetached) { continue; }
			// Maintain >= 14 cm spacing from active detachment origins (preserve silhouette!)
			bool bTooClose = false;
			for (const FDetachedFlowerSlot& Other : DetachedPool)
			{
				if (Other.State != EFlowerDetachState::Inactive && FVector::Dist2D(FVector(C.RestLocalTransform.GetLocation().Y, C.RestLocalTransform.GetLocation().Z, 0.0f), FVector(Other.RestLocal.GetLocation().Y, Other.RestLocal.GetLocation().Z, 0.0f)) < 14.0f)
				{
					bTooClose = true;
					break;
				}
			}
			if (!bTooClose)
			{
				Picked = Idx;
				CandidateCursor = (Idx + 1) % DetachCandidates.Num();
				break;
			}
		}
		if (Picked == INDEX_NONE) { return false; }

		FDetachCandidate& C = DetachCandidates[Picked];
		C.bActiveDetached = true;
		S.CandidateIndex = Picked;
		S.ProtoName = C.Proto;
		S.RestLocal = C.RestLocalTransform;

		TObjectPtr<UStaticMesh>* MeshPtr = PrototypeMeshes.Find(C.Proto);
		if (!MeshPtr || !(*MeshPtr)) { C.bActiveDetached = false; return false; }
		S.MeshComp->SetStaticMesh(*MeshPtr);

		// Hide exact source HISM instance cleanly (0.0 cm handoff pop!)
		if (TObjectPtr<UHierarchicalInstancedStaticMeshComponent>* HismPtr = FlowerHISMs.Find(C.Proto))
		{
			if (*HismPtr && C.HismInstanceIndex >= 0)
			{
				FTransform HiddenXf = C.RestLocalTransform;
				HiddenXf.SetScale3D(FVector::ZeroVector);
				(*HismPtr)->UpdateInstanceTransform(C.HismInstanceIndex, HiddenXf, false, true, true);
			}
		}
		S.MassKg = (C.SizeClass == TEXT("hero")) ? 0.0145f : ((C.SizeClass == TEXT("medium")) ? 0.0110f : 0.0085f);
		S.DragCoeff = (C.SizeClass == TEXT("hero")) ? 1.32f : 1.52f;
		S.GravityScale = 0.22f;
		S.OutwardImpulseCm = DetachRng.FRandRange(8.5f, 11.5f);
	}

	// Create per-slot dynamic material instances using dedicated BLEND_Masked dissolve material (keeps 911 attached opaque!)
	const int32 NumMats = S.MeshComp->GetNumMaterials();
	for (int32 m = 0; m < NumMats; ++m)
	{
		UMaterialInterface* BaseMat = S.MeshComp->GetMaterial(m);
		UMaterialInterface* UseMat = (DetachedDissolveMaterial && m < 4) ? DetachedDissolveMaterial.Get() : BaseMat;
		if (UseMat)
		{
			UMaterialInstanceDynamic* MID = S.MeshComp->CreateDynamicMaterialInstance(m, UseMat);
			if (MID)
			{
				MID->SetScalarParameterValue(TEXT("DissolveAmount"), 0.0f);
				MID->SetVectorParameterValue(TEXT("FlightVelAndFlex"), FLinearColor(0.0f, 0.0f, 0.0f, 0.0f));
				S.MIDs.Add(MID);
			}
		}
	}

	S.Pos = S.RestLocal.GetLocation();
	S.Rot = S.RestLocal.GetRotation();
	S.RestRot = S.Rot;
	S.Vel = FVector::ZeroVector;
	S.AngCurRad = FVector::ZeroVector;
	S.AngVelRad = FVector(
		FMath::DegreesToRadians(DetachRng.FRandRange(3.0f, 8.5f) * (DetachRng.FRand() > 0.5f ? 1.0f : -1.0f)),
		FMath::DegreesToRadians(DetachRng.FRandRange(4.0f, 9.5f) * (DetachRng.FRand() > 0.5f ? 1.0f : -1.0f)),
		FMath::DegreesToRadians(DetachRng.FRandRange(2.5f, 7.0f) * (DetachRng.FRand() > 0.5f ? 1.0f : -1.0f))
	);

	// 3 widened cubic Bézier drift categories so flowers clear outer stamens cleanly!
	const int32 Style = (StyleHint >= 0) ? (StyleHint % 3) : (TotalDetachmentEvents % 3);
	const float SideSign = (S.Pos.Y >= 0.0f) ? 1.0f : -1.0f;
	S.BezierP0 = S.Pos;
	if (Style == 0) // Gentle upward
	{
		S.BezierP1 = S.Pos + FVector(4.0f, SideSign * 9.0f, 10.0f);
		S.BezierP2 = S.Pos + FVector(-4.0f, SideSign * 28.0f, 24.0f);
		S.BezierP3 = S.Pos + FVector(-16.0f, SideSign * 54.0f, 36.0f);
	}
	else if (Style == 1) // Lateral atmospheric drift
	{
		S.BezierP1 = S.Pos + FVector(5.0f, SideSign * 11.0f, 4.0f);
		S.BezierP2 = S.Pos + FVector(2.0f, SideSign * 32.0f, 10.0f);
		S.BezierP3 = S.Pos + FVector(-12.0f, SideSign * 58.0f, 8.0f);
	}
	else // Depth / reflective floor arc
	{
		const float ZSign = (S.Pos.Z < 0.0f) ? -1.0f : 1.0f;
		S.BezierP1 = S.Pos + FVector(8.0f, SideSign * 8.0f, ZSign * 4.0f);
		S.BezierP2 = S.Pos + FVector(18.0f, SideSign * 22.0f, ZSign * 6.0f);
		S.BezierP3 = S.Pos + FVector(28.0f, SideSign * 44.0f, ZSign * 8.0f);
	}

	S.ReleaseDur = 0.65f;
	S.FullVisDur = DetachRng.FRandRange(1.9f, 2.5f);
	S.ParticleStart = S.FullVisDur - 0.15f;
	S.ParticleDur = DetachRng.FRandRange(1.2f, 1.8f);
	S.DissolveDur = DetachRng.FRandRange(2.4f, 3.2f);
	S.State = EFlowerDetachState::Releasing;

	S.MeshComp->SetRelativeTransform(S.RestLocal);
	S.MeshComp->SetVisibility(true, true);

	LastDetachedLocalPos = S.Pos;
	TotalDetachmentEvents++;
	ActiveDetachedCount++;
	PeakSimultaneousDetached = FMath::Max(PeakSimultaneousDetached, ActiveDetachedCount);
	UE_LOG(LogTemp, Display, TEXT("V7.1 Detach triggered: slot=%d proto=%s petal=%d style=%d active=%d"),
		SlotIdx, *S.ProtoName, S.bIsPetal ? 1 : 0, Style, ActiveDetachedCount);
	return true;
}

void AFloralEyeSculptureActor::ResetAllDetachments()
{
	for (FDetachedFlowerSlot& S : DetachedPool)
	{
		if (S.CandidateIndex >= 0 && S.CandidateIndex < DetachCandidates.Num())
		{
			FDetachCandidate& C = DetachCandidates[S.CandidateIndex];
			if (TObjectPtr<UHierarchicalInstancedStaticMeshComponent>* HismPtr = FlowerHISMs.Find(C.Proto))
			{
				if (*HismPtr && C.HismInstanceIndex >= 0)
				{
					(*HismPtr)->UpdateInstanceTransform(C.HismInstanceIndex, C.RestLocalTransform, false, true, true);
				}
			}
			C.bActiveDetached = false;
		}
		if (S.MeshComp)
		{
			S.MeshComp->SetVisibility(false, true);
			S.MeshComp->SetRelativeTransform(S.RestLocal);
		}
		if (S.NiagaraComp) { S.NiagaraComp->DeactivateImmediate(); }
		for (UMaterialInstanceDynamic* MID : S.MIDs)
		{
			if (MID)
			{
				MID->SetScalarParameterValue(TEXT("DissolveAmount"), 0.0f);
				MID->SetVectorParameterValue(TEXT("FlightVelAndFlex"), FLinearColor(0.0f, 0.0f, 0.0f, 0.0f));
			}
		}
		S.MIDs.Empty();
		S.State = EFlowerDetachState::Inactive;
		S.CandidateIndex = INDEX_NONE;
		S.DissolveAmount = 0.0f;
	}

	if (DissolutionMotesHISM)
	{
		for (int32 i = 0; i < ActiveMotes.Num(); ++i)
		{
			ActiveMotes[i].bAlive = false;
			DissolutionMotesHISM->UpdateInstanceTransform(i, FTransform(FQuat::Identity, FVector(0.0f, 0.0f, -200.0f), FVector::ZeroVector), false, i == ActiveMotes.Num() - 1, true);
		}
	}

	ActiveDetachedCount = 0;
	EventCooldown = 4.0f;
	UE_LOG(LogTemp, Display, TEXT("V7.1 ResetAllDetachments: all %d flowers restored to V7 rest transforms."), TotalFlowerInstances);
}

bool AFloralEyeSculptureActor::VerifyResetMatchesRest() const
{
	if (ActiveDetachedCount != 0) { return false; }
	for (const FDetachCandidate& C : DetachCandidates)
	{
		if (C.bActiveDetached) { return false; }
	}
	return true;
}

static FVector EvalCubicBezier(const FVector& P0, const FVector& P1, const FVector& P2, const FVector& P3, float U)
{
	U = FMath::Clamp(U, 0.0f, 1.0f);
	const float M = 1.0f - U;
	return (M * M * M) * P0 + 3.0f * (M * M) * U * P1 + 3.0f * M * (U * U) * P2 + (U * U * U) * P3;
}

void AFloralEyeSculptureActor::TickDetachmentSystem(float DeltaTime)
{
	const float Dt = FMath::Clamp(DeltaTime, 0.0f, 0.04f);

	// Occasional scheduled detachment events during calm breathing intervals
	if (DetachmentEnabled && ActiveDetachedCount < MaxSimultaneousDetached)
	{
		EventCooldown -= Dt;
		if (EventCooldown <= 0.0f)
		{
			TriggerDetachmentEvent(DetachRng.FRand() < 0.25f);
			EventCooldown = DetachRng.FRandRange(EventIntervalMin, EventIntervalMax);
		}
	}

	const float K0 = 18.0f;
	const float Zeta = 0.85f;
	int32 LiveCount = 0;

	for (FDetachedFlowerSlot& S : DetachedPool)
	{
		if (S.State == EFlowerDetachState::Inactive) { continue; }
		const FVector PrevPos = S.Pos;
		S.StateTime += Dt;
		S.TotalTime += Dt;

		const FVector WVel = SampleSharedWindVelocityCm(S.Pos);
		const FVector OutDir = (S.BezierP1 - S.BezierP0).GetSafeNormal();
		const float TotalFlightDur = FMath::Max(1.0f, S.FullVisDur + S.DissolveDur);

		if (S.State == EFlowerDetachState::Releasing)
		{
			const float Prog = FMath::Clamp(S.TotalTime / S.ReleaseDur, 0.0f, 1.0f);
			const float Keff = K0 * FMath::Square(1.0f - Prog);
			const float Ceff = 2.0f * Zeta * FMath::Sqrt(K0 * S.MassKg);
			const FVector Pull = OutDir * (S.OutwardImpulseCm * S.MassKg * 12.0f * FMath::Pow(Prog, 1.4f)) + WVel * (S.MassKg * 0.25f);
			const FVector Spring = -Keff * (S.Pos - S.BezierP0) - Ceff * S.Vel;
			S.Vel += ((Spring + Pull) / S.MassKg) * Dt;
			S.Vel = S.Vel.GetClampedToMaxSize(15.0f);
			S.Pos += S.Vel * Dt;
			FVector Disp = S.Pos - S.BezierP0;
			if (Disp.Size() > 1.5f) { S.Pos = S.BezierP0 + Disp.GetSafeNormal() * 1.5f; }
			S.AngCurRad = S.AngVelRad * (0.12f * Prog * Prog);

			if (S.TotalTime >= S.ReleaseDur)
			{
				if (S.Vel.Size() < S.OutwardImpulseCm * 0.5f) { S.Vel = OutDir * S.OutwardImpulseCm; }
				S.State = EFlowerDetachState::Detached;
				S.StateTime = 0.0f;
			}
		}
		else
		{
			const float FlightT = S.TotalTime - S.ReleaseDur;
			const FVector VRel = S.Vel - WVel;
			const float RelSpd = VRel.Size();
			// Aerodynamic drag + scaled gravity (-Z in UE5) + smooth cubic Bézier steering
			const FVector FDrag = -0.0022f * S.DragCoeff * RelSpd * VRel - 0.026f * VRel;
			const FVector FGrav(0.0f, 0.0f, -S.MassKg * 981.0f * S.GravityScale * 0.012f);
			const FVector Target = EvalCubicBezier(S.BezierP0, S.BezierP1, S.BezierP2, S.BezierP3, FlightT / TotalFlightDur);
			const FVector FBez = (Target - S.Pos) * (S.MassKg * 2.15f);
			S.Vel += ((FDrag + FGrav + FBez) / S.MassKg) * Dt;
			S.Vel = S.Vel.GetClampedToMaxSize(16.0f);
			S.Pos += S.Vel * Dt;

			// Eye ellipsoid & reflective floor (local Z >= -42 cm, world >= -30 cm above floor Z=-34 cm)
			float EyeRatio = 99.0f;
			S.Pos = PushOutsideEyeEllipsoidCm(S.Pos, EyeRatio);
			MinEyeEllipsoidRatio = FMath::Min(MinEyeEllipsoidRatio, EyeRatio);
			if (S.Pos.Z < -42.0f) { S.Pos.Z = -42.0f; S.Vel.Z = FMath::Max(0.0f, -S.Vel.Z * 0.15f); }
			MinFloorClearanceCm = FMath::Min(MinFloorClearanceCm, S.Pos.Z + 46.0f);

			S.AngCurRad = S.AngCurRad * FMath::Exp(-0.22f * Dt) + S.AngVelRad * (0.22f * Dt);

			if (S.State == EFlowerDetachState::Detached && S.StateTime >= 0.35f)
			{
				S.State = EFlowerDetachState::Drifting;
				S.StateTime = 0.0f;
			}
			else if (S.State == EFlowerDetachState::Drifting && FlightT >= S.FullVisDur)
			{
				S.State = EFlowerDetachState::Dissolving;
				S.StateTime = 0.0f;
				if (S.NiagaraComp) { S.NiagaraComp->Activate(true); }
			}

			// Emit sparse tiny motes during dissolution stage (max 8–10 per flower!)
			if (FlightT >= S.ParticleStart && FlightT <= S.ParticleStart + S.ParticleDur && S.MotesSpawned < 10)
			{
				S.MoteSpawnAccum += Dt;
				if (S.MoteSpawnAccum >= 0.16f)
				{
					S.MoteSpawnAccum = 0.0f;
					SpawnDissolutionMote(S.Pos, S.Vel);
					S.MotesSpawned++;
				}
			}

			if (S.State == EFlowerDetachState::Dissolving)
			{
				const float Du = FMath::Clamp(S.StateTime / S.DissolveDur, 0.0f, 1.0f);
				S.DissolveAmount = Du * Du * (3.0f - 2.0f * Du);
				if (Du >= 1.0f)
				{
					// Cycle finished -> restore source instance cleanly & return slot to pool!
					if (S.CandidateIndex >= 0 && S.CandidateIndex < DetachCandidates.Num())
					{
						FDetachCandidate& C = DetachCandidates[S.CandidateIndex];
						if (TObjectPtr<UHierarchicalInstancedStaticMeshComponent>* HismPtr = FlowerHISMs.Find(C.Proto))
						{
							if (*HismPtr && C.HismInstanceIndex >= 0)
							{
								(*HismPtr)->UpdateInstanceTransform(C.HismInstanceIndex, C.RestLocalTransform, false, true, true);
							}
						}
						C.bActiveDetached = false;
					}
					S.MeshComp->SetVisibility(false, true);
					if (S.NiagaraComp) { S.NiagaraComp->DeactivateImmediate(); }
					S.State = EFlowerDetachState::Inactive;
					S.CandidateIndex = INDEX_NONE;
					continue;
				}
			}
		}

		MaxFrameJumpCm = FMath::Max(MaxFrameJumpCm, FVector::Dist(S.Pos, PrevPos));
		S.Rot = (S.RestRot * FQuat(FRotator(
			FMath::RadiansToDegrees(S.AngCurRad.Y),
			FMath::RadiansToDegrees(S.AngCurRad.Z),
			FMath::RadiansToDegrees(S.AngCurRad.X)
		))).GetNormalized();

		S.MeshComp->SetRelativeLocationAndRotation(S.Pos, S.Rot);
		S.MeshComp->SetRelativeScale3D(S.RestLocal.GetScale3D());
		for (UMaterialInstanceDynamic* MID : S.MIDs)
		{
			if (MID)
			{
				MID->SetScalarParameterValue(TEXT("DissolveAmount"), S.DissolveAmount);
				MID->SetVectorParameterValue(TEXT("FlightVelAndFlex"), FLinearColor(S.Vel.X * 0.02f, S.Vel.Y * 0.02f, S.Vel.Z * 0.02f, 1.0f));
			}
		}
		LastDetachedLocalPos = S.Pos;
		LiveCount++;
	}
	ActiveDetachedCount = LiveCount;

	// Update pooled tiny dissolution motes in the exact same shared wind field
	if (DissolutionMotesHISM)
	{
		bool bAnyDirty = false;
		for (int32 i = 0; i < ActiveMotes.Num(); ++i)
		{
			FDissolutionMote& M = ActiveMotes[i];
			if (!M.bAlive) { continue; }
			M.Age += Dt;
			if (M.Age >= M.Life)
			{
				M.bAlive = false;
				DissolutionMotesHISM->UpdateInstanceTransform(i, FTransform(FQuat::Identity, FVector(0.0f, 0.0f, -200.0f), FVector::ZeroVector), false, false, true);
				bAnyDirty = true;
				continue;
			}
			const FVector W = SampleSharedWindVelocityCm(M.Pos);
			M.Vel = M.Vel * 0.94f + W * 0.06f;
			M.Pos += M.Vel * Dt;
			const float Env = FMath::Pow(FMath::Sin(FMath::Clamp(M.Age / M.Life, 0.0f, 1.0f) * UE_PI), 0.7f);
			DissolutionMotesHISM->UpdateInstanceTransform(i, FTransform(FQuat::Identity, M.Pos, FVector(M.BaseScale * Env)), false, false, true);
			bAnyDirty = true;
		}
		if (bAnyDirty) { DissolutionMotesHISM->MarkRenderStateDirty(); }
	}
}

void AFloralEyeSculptureActor::UpdateAnatomicalMicroMotion(float DeltaTime)
{
	MicroTime += static_cast<double>(FMath::Clamp(DeltaTime, 0.0f, 0.05f));

	if (PupilRecessedBowlComp)
	{
		const float P1 = FMath::Sin(static_cast<float>(MicroTime * 0.37));
		const float P2 = FMath::Sin(static_cast<float>(MicroTime * 0.19 + 2.1));
		const float P3 = FMath::Sin(static_cast<float>(MicroTime * 0.071 + 4.4));
		const float Dilation = 1.0f + 0.026f * (0.50f * P1 + 0.32f * P2 + 0.18f * P3);
		PupilRecessedBowlComp->SetRelativeScale3D(FVector(1.0f, Dilation, Dilation));
	}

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
	Inst->SetVectorParameterValue(TEXT("WindDirAndStrength"), FLinearColor(NDir.X, NDir.Y, 0.0f, CurrentSmoothedStrength));
	Inst->SetVectorParameterValue(TEXT("WindPhaseAndGust"), FLinearColor(static_cast<float>(FMath::Fmod(TravelPhase, 628.3185)), CurrentSmoothedGust, StamenLagCur, static_cast<float>(FMath::Fmod(WindTime, 628.3185))));
	Inst->SetVectorParameterValue(TEXT("FlexMultipliers"), FLinearColor(FlowerSwayAmount, PetalFlexAmount, StamenFlexAmount, WindEnabled ? 1.0f : 0.0f));
	const FVector Origin = GetActorLocation();
	Inst->SetVectorParameterValue(TEXT("WindOriginAndScale"), FLinearColor(Origin.Y, Origin.Z, Origin.X, 0.020f));
}

void AFloralEyeSculptureActor::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	UpdateCoherentWind(DeltaTime);
	UpdateAnatomicalMicroMotion(DeltaTime);
	PushWindToMPC();
	TickDetachmentSystem(DeltaTime);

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
	DetachCandidates.Empty();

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

	struct FEntry { FTransform Xf; FString Layer; FString SizeClass; };
	TMap<FString, TArray<FEntry>> Grouped;
	for (const TSharedPtr<FJsonValue>& Val : *InstArr)
	{
		const TSharedPtr<FJsonObject> Obj = Val->AsObject();
		if (!Obj.IsValid()) { continue; }
		const FString Proto = Obj->GetStringField(TEXT("proto"));
		const FString Layer = Obj->GetStringField(TEXT("layer"));
		const FString SizeClass = Obj->HasField(TEXT("sizeClass")) ? Obj->GetStringField(TEXT("sizeClass")) : TEXT("supporting");
		const TArray<TSharedPtr<FJsonValue>>& LocA = Obj->GetArrayField(TEXT("location"));
		const TArray<TSharedPtr<FJsonValue>>& QuatA = Obj->GetArrayField(TEXT("quat"));
		const float Sc = static_cast<float>(Obj->GetNumberField(TEXT("scale")));
		if (LocA.Num() < 3 || QuatA.Num() < 4) { continue; }
		const FVector Loc(LocA[0]->AsNumber(), LocA[1]->AsNumber(), LocA[2]->AsNumber());
		const FQuat Q(QuatA[0]->AsNumber(), QuatA[1]->AsNumber(), QuatA[2]->AsNumber(), QuatA[3]->AsNumber());
		Grouped.FindOrAdd(Proto).Add({ FTransform(Q.GetNormalized(), Loc, FVector(Sc)), Layer, SizeClass });
	}

	TotalFlowerInstances = 0;
	for (const auto& Pair : Grouped)
	{
		const FString& ProtoName = Pair.Key;
		TObjectPtr<UStaticMesh>* MeshPtr = PrototypeMeshes.Find(ProtoName);
		if (!MeshPtr || !(*MeshPtr)) { continue; }

		TArray<FTransform> Xfs;
		Xfs.Reserve(Pair.Value.Num());
		for (int32 i = 0; i < Pair.Value.Num(); ++i)
		{
			const FEntry& E = Pair.Value[i];
			Xfs.Add(E.Xf);

			// Strict zone filter: outer EYELIDS_* only (NEVER roses, iris, pupil, cornea!)
			const bool bAllowedLayer = (E.Layer == TEXT("EYELIDS_SupportClusters") || E.Layer == TEXT("EYELIDS_MediumLilies") || E.Layer == TEXT("EYELIDS_HeroLilies"));
			if (bAllowedLayer)
			{
				const FVector L = E.Xf.GetLocation();
				const float Nx = (L.Y + 2.0f) / 36.0f;
				const float Nz = L.Z / 16.5f;
				if ((Nx * Nx + Nz * Nz) >= 1.05f)
				{
					FDetachCandidate Cand;
					Cand.Proto = ProtoName;
					Cand.Layer = E.Layer;
					Cand.SizeClass = E.SizeClass;
					Cand.HismInstanceIndex = i;
					Cand.RestLocalTransform = E.Xf;
					Cand.Priority = (E.Layer == TEXT("EYELIDS_SupportClusters")) ? 3.0f : ((E.Layer == TEXT("EYELIDS_MediumLilies")) ? 2.0f : 0.5f);
					DetachCandidates.Add(Cand);
				}
			}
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
		HISM->AddInstances(Xfs, false, false);
		HISM->BuildTreeIfOutdated(false, false);

		FlowerHISMs.Add(ProtoName, HISM);
		TotalFlowerInstances += Xfs.Num();
	}

	DetachCandidates.Sort([](const FDetachCandidate& A, const FDetachCandidate& B) { return A.Priority > B.Priority; });
	RebuildSubtleParticles();
	UE_LOG(LogTemp, Display, TEXT("FloralEye V7.1: Rebuilt %d HISM instances (%d prototypes, %d outer detach candidates) + %d distant stars."),
		TotalFlowerInstances, FlowerHISMs.Num(), DetachCandidates.Num(), TotalParticleInstances);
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
			if (FVector2D(Y, Z - 12.0f).Size() < 155.0f || FVector(X, Y, Z).Size() < 480.0f) { continue; }
			const float Sc = Rng.FRandRange(0.0045f, 0.012f);
			Transforms.Add(FTransform(FQuat::Identity, FVector(X, Y, Z), FVector(Sc)));
		}
		ParticlesHISM->AddInstances(Transforms, false, false);
		TotalParticleInstances = Transforms.Num();
	}
}
