// P10 GameplayLint (showcase) - fills the Reading Hall's shelves and plays the recorded scans over them. Media only.

#pragma once

#include "GameFramework/Actor.h"
#include "GLShowcaseDirector.generated.h"

class APlayerController;
class UCameraComponent;
class UCanvas;
class UInstancedStaticMeshComponent;
class UMaterialInterface;
class UMaterialParameterCollection;
class UStaticMesh;
class UStaticMeshComponent;

/** One kind of object on the shelves, with the materials that can light up. */
USTRUCT()
struct FGLShelfMesh
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, Category = "Shelf")
	TObjectPtr<UStaticMesh> Mesh;

	/** One per material slot of the mesh. */
	UPROPERTY(EditAnywhere, Category = "Shelf")
	TArray<TObjectPtr<UMaterialInterface>> Materials;
};

/** One item on a shelf. It stands for one asset of the bench corpus and carries what the recorded reports say about it. */
USTRUCT()
struct FGLShelfItem
{
	GENERATED_BODY()

	/** Index into the director's Meshes. */
	UPROPERTY(EditAnywhere, Category = "Shelf")
	int32 MeshIndex = 0;

	UPROPERTY(EditAnywhere, Category = "Shelf")
	FTransform Transform;

	UPROPERTY(EditAnywhere, Category = "Shelf")
	FTransform CardTransform;

	UPROPERTY(EditAnywhere, Category = "Shelf")
	FString Asset;

	/** The stock validation run gave this asset a warning. */
	UPROPERTY(EditAnywhere, Category = "Shelf")
	bool bStock = false;

	/** Index into RuleNames of GameplayLint's finding on this asset, or -1. */
	UPROPERTY(EditAnywhere, Category = "Shelf")
	int32 Rule = -1;

	/** The finding's message, word for word from the report. */
	UPROPERTY(EditAnywhere, Category = "Shelf")
	FString Message;

	/** Index into RuleNames of the first new finding after the corpus's mutations, or -1. */
	UPROPERTY(EditAnywhere, Category = "Shelf")
	int32 VictimRule = -1;

	/** Cells of the two card textures (make_textures.py). */
	UPROPERTY(EditAnywhere, Category = "Shelf")
	int32 NameCell = 0;

	UPROPERTY(EditAnywhere, Category = "Shelf")
	int32 FindingCell = 0;
};

/**
 * The Showcase map holds exactly one. The rules themselves are editor code and are not in this module: the scans shown here
 * were run by the real commandlet on the bench corpus, and this actor replays their reports (which asset, which rule, which
 * message) as light. Tools/showcase/make_archive_data.py takes them out of the reports; nothing is decided here.
 *
 * Every item and card is an instance that carries its own result in per-instance custom data. A front (StockFront,
 * LintFront: an X position; VictimRadius: a distance from the ledger) is written to a material parameter collection, and the
 * materials light an instance when the front has passed it. So a whole scan costs five numbers per frame, nothing is updated
 * per item, and every frame depends only on the keyed values: a render can start anywhere and always shows the same.
 *
 * A Level Sequence keys the Interp properties. Command line, for a live take:
 *   -GLShowcaseLive          use this actor's camera, play the schedule and draw the status lines
 *   -GLShowcaseLint          the pass is the GameplayLint run (left out: the stock validation run)
 *   -GLShowcaseStart=SEC     seconds before the schedule starts (15): shaders and Lumen settle
 */
UCLASS()
class AGLShowcaseDirector : public AActor
{
	GENERATED_BODY()

public:
	AGLShowcaseDirector();

	//~ Begin AActor
	virtual void Tick(float DeltaSeconds) override;
	//~ End AActor

protected:
	//~ Begin AActor
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	//~ End AActor

	// --- Keyed by the Level Sequences ---
	/** The stock validation run has passed every item left of this X (cm). */
	UPROPERTY(EditAnywhere, Interp, Category = "Showcase")
	float StockFront = -100000.f;

	/** The GameplayLint run has passed every item left of this X (cm). */
	UPROPERTY(EditAnywhere, Interp, Category = "Showcase")
	float LintFront = -100000.f;

	/** The incremental run with dependents: items nearer to the ledger than this show their new finding (cm). */
	UPROPERTY(EditAnywhere, Interp, Category = "Showcase")
	float VictimRadius = 0.f;

	/** Strength of the light sheet that marks where a front is (0: none). */
	UPROPERTY(EditAnywhere, Interp, Category = "Showcase")
	float SweepStrength = 0.f;

	// --- Set by the scene script ---
	UPROPERTY(EditAnywhere, Category = "Showcase|Shelves")
	TArray<FGLShelfMesh> Meshes;

	UPROPERTY(EditAnywhere, Category = "Showcase|Shelves")
	TArray<FGLShelfItem> Items;

	UPROPERTY(EditAnywhere, Category = "Showcase|Shelves")
	TArray<FString> RuleNames;

	UPROPERTY(EditAnywhere, Category = "Showcase|Shelves")
	TArray<FLinearColor> RuleColors;

	UPROPERTY(EditAnywhere, Category = "Showcase|Art")
	TObjectPtr<UStaticMesh> CardMesh;

	UPROPERTY(EditAnywhere, Category = "Showcase|Art")
	TObjectPtr<UMaterialInterface> CardMaterial;

	UPROPERTY(EditAnywhere, Category = "Showcase|Art")
	TObjectPtr<UMaterialInterface> SheetMaterial;

	UPROPERTY(EditAnywhere, Category = "Showcase|Art")
	TObjectPtr<UMaterialInterface> DustMaterial;

	/** Holds StockFront, LintFront, VictimRadius, SweepX, SweepStrength and SweepLint for every material. */
	UPROPERTY(EditAnywhere, Category = "Showcase|Art")
	TObjectPtr<UMaterialParameterCollection> Parameters;

	/** Where the open ledger lies: the centre of the incremental view's circle. */
	UPROPERTY(EditAnywhere, Category = "Showcase|Art")
	FVector LedgerLocation = FVector::ZeroVector;

	/** Half the size of the hall's inside, for the light sheet and the dust. */
	UPROPERTY(EditAnywhere, Category = "Showcase|Art")
	FVector HallExtent = FVector(1800.f, 520.f, 560.f);

	/** The live camera's path: seconds since the schedule's start, places and points looked at. */
	UPROPERTY(EditAnywhere, Category = "Showcase|Live")
	TArray<float> LiveTimes;

	UPROPERTY(EditAnywhere, Category = "Showcase|Live")
	TArray<FVector> LiveLocations;

	UPROPERTY(EditAnywhere, Category = "Showcase|Live")
	TArray<FVector> LiveTargets;

	/** Start and end of the pass in the live schedule (s). */
	UPROPERTY(EditAnywhere, Category = "Showcase|Live")
	FVector2D LivePass = FVector2D(2.0, 19.0);

private:
	void BuildShelves();
	void ScatterDust();
	void WriteParameters();
	void UpdateLive();
	void DrawStatus(UCanvas* Canvas, APlayerController* PlayerController);
	UInstancedStaticMeshComponent* AddInstances(UStaticMesh* Mesh, int32 NumCustomData);

	UPROPERTY(VisibleAnywhere, Category = "Showcase")
	TObjectPtr<UCameraComponent> Camera;

	UPROPERTY(VisibleAnywhere, Category = "Showcase")
	TObjectPtr<UStaticMeshComponent> Sheet;

	/** Item indices sorted by X: the order in which a front passes them. */
	TArray<int32> PassOrder;

	FInterpCurveVector LocationPath;
	FInterpCurveVector TargetPath;
	FDelegateHandle DrawHandle;
	double LiveTime = 0.0;
	bool bLive = false;
	bool bLintRun = false;
	bool bPassLogged = false;
};
