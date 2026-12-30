#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "FloralEyeSculptureActor.generated.h"

class UHierarchicalInstancedStaticMeshComponent;
class UStaticMeshComponent;
class UStaticMesh;
class UMaterialParameterCollection;
class UMaterialInterface;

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

	// Smoothly integrated critically damped spring-damper wind states (12 s coherent cycle!)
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

	// ---- Assets (V5 Living 360° Botanical Eyeball) ----
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sculpture Assets")
	TObjectPtr<UMaterialParameterCollection> WindMPC;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sculpture Assets")
	TMap<FString, TObjectPtr<UStaticMesh>> PrototypeMeshes;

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

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Sculpture Diagnostics")
	int32 TotalFlowerInstances = 0;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Sculpture Diagnostics")
	int32 TotalParticleInstances = 0;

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

private:
	void UpdateCoherentWind(float DeltaTime);
	void UpdateAnatomicalMicroMotion(float DeltaTime);
	void PushWindToMPC();

	// Smoothly integrated critically damped spring-damper wind states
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
};
