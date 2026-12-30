#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "FloralEyeSculptureActor.generated.h"

class UHierarchicalInstancedStaticMeshComponent;
class UStaticMeshComponent;
class UStaticMesh;
class UMaterialParameterCollection;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class UNiagaraSystem;
class UNiagaraComponent;

UENUM(BlueprintType)
enum class EFlowerDetachState : uint8
{
	Attached   UMETA(DisplayName = "Attached"),
	Releasing  UMETA(DisplayName = "Releasing"),
	Detached   UMETA(DisplayName = "Detached"),
	Drifting   UMETA(DisplayName = "Drifting"),
	Dissolving UMETA(DisplayName = "Dissolving"),
	Inactive   UMETA(DisplayName = "Inactive")
};

USTRUCT()
struct FDetachCandidate
{
	GENERATED_BODY()
	FString Proto;
	FString Layer;
	FString SizeClass;
	int32 HismInstanceIndex = -1;
	FTransform RestLocalTransform = FTransform::Identity;
	bool bActiveDetached = false;
	float Priority = 0.0f;
};

USTRUCT()
struct FDetachedFlowerSlot
{
	GENERATED_BODY()

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> MeshComp = nullptr;

	UPROPERTY()
	TObjectPtr<UNiagaraComponent> NiagaraComp = nullptr;

	UPROPERTY()
	TArray<TObjectPtr<UMaterialInstanceDynamic>> MIDs;

	EFlowerDetachState State = EFlowerDetachState::Inactive;
	int32 CandidateIndex = -1;
	bool bIsPetal = false;
	FString ProtoName;
	FTransform RestLocal = FTransform::Identity;

	// Local sculpture space (UE cm: X forward, Y horiz, Z up)
	FVector Pos = FVector::ZeroVector;
	FVector Vel = FVector::ZeroVector;
	FQuat Rot = FQuat::Identity;
	FQuat RestRot = FQuat::Identity;
	FVector AngCurRad = FVector::ZeroVector;
	FVector AngVelRad = FVector::ZeroVector;

	FVector BezierP0 = FVector::ZeroVector;
	FVector BezierP1 = FVector::ZeroVector;
	FVector BezierP2 = FVector::ZeroVector;
	FVector BezierP3 = FVector::ZeroVector;

	float StateTime = 0.0f;
	float TotalTime = 0.0f;
	float ReleaseDur = 0.65f;
	float FullVisDur = 2.2f;
	float ParticleStart = 1.95f;
	float ParticleDur = 1.6f;
	float DissolveDur = 2.6f;
	float MassKg = 0.011f;
	float DragCoeff = 1.45f;
	float GravityScale = 0.22f;
	float OutwardImpulseCm = 5.5f;
	float DissolveAmount = 0.0f;
	float MoteSpawnAccum = 0.0f;
	int32 MotesSpawned = 0;
};

USTRUCT()
struct FDissolutionMote
{
	GENERATED_BODY()
	bool bAlive = false;
	FVector Pos = FVector::ZeroVector;
	FVector Vel = FVector::ZeroVector;
	float Age = 0.0f;
	float Life = 2.0f;
	float BaseScale = 0.004f;
};

UCLASS(BlueprintType, Blueprintable)
class INFINITYFLORALEYE_API AFloralEyeSculptureActor : public AActor
{
	GENERATED_BODY()

public:
	AFloralEyeSculptureActor();

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;

	// ---- 10 Exposed Coherent Spatial Wind Controls ----
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Botanical Wind")
	bool WindEnabled = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Botanical Wind")
	FVector2D WindDirection = FVector2D(0.86f, 0.36f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Botanical Wind", meta = (ClampMin = "0.0", ClampMax = "2.0"))
	float WindStrength = 0.30f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Botanical Wind", meta = (ClampMin = "0.0", ClampMax = "2.0"))
	float GustIntensity = 0.24f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Botanical Wind", meta = (ClampMin = "0.02", ClampMax = "1.0"))
	float GustFrequency = 0.083f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Botanical Wind", meta = (ClampMin = "0.0", ClampMax = "3.0"))
	float FlowerSwayAmount = 0.78f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Botanical Wind", meta = (ClampMin = "0.0", ClampMax = "3.0"))
	float PetalFlexAmount = 0.42f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Botanical Wind", meta = (ClampMin = "0.0", ClampMax = "3.0"))
	float StamenFlexAmount = 0.75f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Botanical Wind", meta = (ClampMin = "0.2", ClampMax = "3.0"))
	float MotionDamping = 1.25f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Botanical Wind", meta = (ClampMin = "0.1", ClampMax = "3.0"))
	float AnimationSpeed = 1.0f;

	// ---- V7.1 Detachment & Dissolution Controls ----
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Botanical Detachment")
	bool DetachmentEnabled = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Botanical Detachment")
	float EventIntervalMin = 5.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Botanical Detachment")
	float EventIntervalMax = 11.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Botanical Detachment")
	int32 MaxSimultaneousDetached = 6;

	// ---- Assets (V7 + V7.1) ----
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sculpture Assets")
	TObjectPtr<UMaterialParameterCollection> WindMPC;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sculpture Assets")
	TMap<FString, TObjectPtr<UStaticMesh>> PrototypeMeshes;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sculpture Assets")
	TObjectPtr<UStaticMesh> DetachedPetalMesh;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sculpture Assets")
	TObjectPtr<UMaterialInterface> DetachedDissolveMaterial;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sculpture Assets")
	TObjectPtr<UNiagaraSystem> DissolutionNiagaraSystem;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sculpture Assets")
	TObjectPtr<UMaterialInterface> DissolutionMoteMaterial;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sculpture Assets")
	TObjectPtr<UStaticMesh> ScleraIvoryBedMesh;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sculpture Assets")
	TObjectPtr<UStaticMesh> UpperEyelidCushionMesh;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sculpture Assets")
	TObjectPtr<UStaticMesh> LowerEyelidCushionMesh;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sculpture Assets")
	TObjectPtr<UStaticMesh> PupilRecessedBowlMesh;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sculpture Assets")
	TObjectPtr<UStaticMesh> LimbalOrganicRootsMesh;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sculpture Assets")
	TObjectPtr<UStaticMesh> CorneaDomeMesh;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sculpture Assets")
	TObjectPtr<UStaticMesh> LowerTearMeniscusMesh;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sculpture Assets")
	TObjectPtr<UStaticMesh> EyelashesMesh;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sculpture Assets")
	TObjectPtr<UStaticMesh> RearCalyxMesh;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Atmosphere")
	TObjectPtr<UStaticMesh> ParticleMesh;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Atmosphere")
	TObjectPtr<UMaterialInterface> ParticleMaterial;

	// ---- Diagnostics ----
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Sculpture Diagnostics")
	int32 TotalFlowerInstances = 0;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Sculpture Diagnostics")
	int32 TotalParticleInstances = 0;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Sculpture Diagnostics")
	int32 ActiveDetachedCount = 0;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Sculpture Diagnostics")
	int32 TotalDetachmentEvents = 0;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Sculpture Diagnostics")
	int32 PeakSimultaneousDetached = 0;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Sculpture Diagnostics")
	float MinEyeEllipsoidRatio = 99.0f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Sculpture Diagnostics")
	float MinFloorClearanceCm = 999.0f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Sculpture Diagnostics")
	float MaxFrameJumpCm = 0.0f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Sculpture Diagnostics")
	float CurrentSmoothedStrength = 0.0f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Sculpture Diagnostics")
	float CurrentSmoothedGust = 0.0f;

	// ---- Core Optical & Structural Components ----
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<USceneComponent> RootScene;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> ScleraIvoryBedComp;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> UpperEyelidCushionComp;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> LowerEyelidCushionComp;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> PupilRecessedBowlComp;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> LimbalOrganicRootsComp;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> CorneaDomeComp;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> LowerTearMeniscusComp;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> EyelashesComp;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> RearCalyxComp;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UHierarchicalInstancedStaticMeshComponent> ParticlesHISM;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UHierarchicalInstancedStaticMeshComponent> DissolutionMotesHISM;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TMap<FString, TObjectPtr<UHierarchicalInstancedStaticMeshComponent>> FlowerHISMs;

	UFUNCTION(CallInEditor, BlueprintCallable, Category = "Sculpture Actions")
	bool RebuildSculptureFromManifest();

	UFUNCTION(CallInEditor, BlueprintCallable, Category = "Sculpture Actions")
	void RebuildSubtleParticles();

	UFUNCTION(BlueprintCallable, Category = "Botanical Wind")
	void ForceZeroWindState();

	UFUNCTION(BlueprintCallable, Category = "Botanical Wind")
	void SetWindEnabledSmooth(bool bEnabled);

	UFUNCTION(BlueprintCallable, Category = "Botanical Wind")
	void SetWindGustOverride(float StrengthVal, float GustVal);

	UFUNCTION(BlueprintCallable, Category = "Botanical Detachment")
	bool TriggerDetachmentEvent(bool bIncludePetal = false, int32 StyleHint = -1);

	UFUNCTION(BlueprintCallable, Category = "Botanical Detachment")
	void ResetAllDetachments();

	UFUNCTION(BlueprintCallable, Category = "Botanical Detachment")
	void SetAutoDetachScheduler(bool bEnabled);

	UFUNCTION(BlueprintCallable, Category = "Botanical Detachment")
	FVector GetLatestDetachedWorldPos() const;

	UFUNCTION(BlueprintCallable, Category = "Botanical Detachment")
	bool VerifyResetMatchesRest() const;

private:
	void UpdateCoherentWind(float DeltaTime);
	void UpdateAnatomicalMicroMotion(float DeltaTime);
	void PushWindToMPC();
	void InitDetachmentPool();
	void TickDetachmentSystem(float DeltaTime);
	void SpawnDissolutionMote(const FVector& OriginLocal, const FVector& BaseVel);
	FVector SampleSharedWindVelocityCm(const FVector& LocalPosCm) const;
	FVector PushOutsideEyeEllipsoidCm(const FVector& LocalPosCm, float& OutRatio) const;

	// Wind states
	double WindTime = 0.0;
	double TravelPhase = 0.0;
	double MicroTime = 0.0;
	float StrengthCur = 0.0f;
	float StrengthVel = 0.0f;
	float GustCur = 0.0f;
	float GustVel = 0.0f;
	float StamenLagCur = 0.0f;
	float StamenLagVel = 0.0f;
	FVector2D DirCur = FVector2D(0.86f, 0.36f);
	FVector2D DirVel = FVector2D::ZeroVector;

	// V7.1 pooled detachment state machine
	static constexpr int32 PoolSize = 8;
	static constexpr int32 MaxMotes = 72;
	UPROPERTY()
	TArray<FDetachedFlowerSlot> DetachedPool;
	UPROPERTY()
	TArray<FDetachCandidate> DetachCandidates;
	TArray<FDissolutionMote> ActiveMotes;
	float EventCooldown = 3.2f;
	int32 CandidateCursor = 0;
	FRandomStream DetachRng;
	FVector LastDetachedLocalPos = FVector(0.0f, 32.0f, 20.0f);
};
