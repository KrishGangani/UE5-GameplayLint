// P10 GameplayLint (showcase) - AGLShowcaseDirector.

#include "GLShowcaseDirector.h"

#include "Camera/CameraComponent.h"
#include "CanvasItem.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Debug/DebugDrawService.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "UObject/ConstructorHelpers.h"

#include UE_INLINE_GENERATED_CPP_BY_NAME(GLShowcaseDirector)

DEFINE_LOG_CATEGORY_STATIC(LogGLShowcase, Log, All);

namespace GLShowcase
{
	constexpr float Off = -100000.f;              // a front that has passed nothing
	constexpr int32 DustCount = 3500;
	constexpr int32 TickerLines = 5;              // newest findings listed in the live view
	const FLinearColor StockColor(1.f, 0.62f, 0.1f);

	// Per-instance custom data, read by the materials of ue_build_scene.py (GLOW). Keep the two in step.
	constexpr int32 NumCustomData = 8;            // X, distance to the ledger, stock, rule, victim rule, name cell, finding cell, random
}

AGLShowcaseDirector::AGLShowcaseDirector()
{
	PrimaryActorTick.bCanEverTick = true;
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	RootComponent = Camera;
	Camera->SetFieldOfView(68.f);

	Sheet = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Sheet"));
	Sheet->SetupAttachment(RootComponent);
	Sheet->SetUsingAbsoluteLocation(true);
	Sheet->SetUsingAbsoluteRotation(true);
	Sheet->SetUsingAbsoluteScale(true);
	Sheet->SetStaticMesh(ConstructorHelpers::FObjectFinder<UStaticMesh>(TEXT("/Engine/BasicShapes/Plane.Plane")).Object);
	Sheet->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Sheet->SetCastShadow(false);
	Sheet->bAffectDistanceFieldLighting = false;
}

UInstancedStaticMeshComponent* AGLShowcaseDirector::AddInstances(UStaticMesh* Mesh, int32 NumCustomData)
{
	UInstancedStaticMeshComponent* Instances = NewObject<UInstancedStaticMeshComponent>(this);
	Instances->SetupAttachment(RootComponent);
	Instances->SetUsingAbsoluteLocation(true);      // instance transforms are world transforms, wherever the camera goes
	Instances->SetUsingAbsoluteRotation(true);
	Instances->SetUsingAbsoluteScale(true);
	Instances->SetStaticMesh(Mesh);
	Instances->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Instances->SetCanEverAffectNavigation(false);
	Instances->SetNumCustomDataFloats(NumCustomData);
	return Instances;
}

void AGLShowcaseDirector::BeginPlay()
{
	Super::BeginPlay();
	BuildShelves();
	ScatterDust();
	Sheet->SetMaterial(0, SheetMaterial);
	// The engine's plane is 100 cm and faces +Z: turned upright it spans the hall's width and height.
	Sheet->SetWorldRotation(FRotator(90.f, 0.f, 0.f));
	Sheet->SetWorldScale3D(FVector(HallExtent.Z * 2.f / 100.f, HallExtent.Y * 2.f / 100.f, 1.f));

	const TCHAR* CommandLine = FCommandLine::Get();
	bLive = FParse::Param(CommandLine, TEXT("GLShowcaseLive"));
	if (bLive)
	{
		float StartDelay = 15.f;
		FParse::Value(CommandLine, TEXT("GLShowcaseStart="), StartDelay);
		bLintRun = FParse::Param(CommandLine, TEXT("GLShowcaseLint"));
		LiveTime = -StartDelay;
		const int32 NumKeys = FMath::Min3(LiveTimes.Num(), LiveLocations.Num(), LiveTargets.Num());
		for (int32 Key = 0; Key < NumKeys; ++Key)
		{
			LocationPath.Points[LocationPath.AddPoint(LiveTimes[Key], LiveLocations[Key])].InterpMode = CIM_CurveAutoClamped;
			TargetPath.Points[TargetPath.AddPoint(LiveTimes[Key], LiveTargets[Key])].InterpMode = CIM_CurveAutoClamped;
		}
		LocationPath.AutoSetTangents();
		TargetPath.AutoSetTangents();
		DrawHandle = UDebugDrawService::Register(TEXT("Game"), FDebugDrawDelegate::CreateUObject(this, &AGLShowcaseDirector::DrawStatus));
	}
	WriteParameters();
	UE_LOG(LogGLShowcase, Display, TEXT("Hall ready: %d items"), Items.Num());   // capture_gameplay.py waits for this line
}

void AGLShowcaseDirector::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (DrawHandle.IsValid())
	{
		UDebugDrawService::Unregister(DrawHandle);
	}
	Super::EndPlay(EndPlayReason);
}

void AGLShowcaseDirector::BuildShelves()
{
	TArray<UInstancedStaticMeshComponent*> Shelves;
	for (const FGLShelfMesh& Kind : Meshes)
	{
		UInstancedStaticMeshComponent* Instances = AddInstances(Kind.Mesh, GLShowcase::NumCustomData);
		for (int32 Slot = 0; Slot < Kind.Materials.Num(); ++Slot)
		{
			Instances->SetMaterial(Slot, Kind.Materials[Slot]);
		}
		Shelves.Add(Instances);
	}
	UInstancedStaticMeshComponent* Cards = AddInstances(CardMesh, GLShowcase::NumCustomData);
	Cards->SetMaterial(0, CardMaterial);
	Cards->SetCastShadow(false);
	Cards->bAffectDistanceFieldLighting = false;

	FRandomStream Stream(1207);                       // the same seed every time: every take shows the same hall
	for (int32 Index = 0; Index < Items.Num(); ++Index)
	{
		const FGLShelfItem& Item = Items[Index];
		if (!Shelves.IsValidIndex(Item.MeshIndex))
		{
			continue;
		}
		const FVector Location = Item.CardTransform.GetLocation();
		const float Data[GLShowcase::NumCustomData] = {
			static_cast<float>(Location.X), static_cast<float>(FVector::Dist(Location, LedgerLocation)), Item.bStock ? 1.f : 0.f,
			static_cast<float>(Item.Rule), static_cast<float>(Item.VictimRule), static_cast<float>(Item.NameCell),
			static_cast<float>(Item.FindingCell), Stream.FRand() };
		Shelves[Item.MeshIndex]->SetCustomData(Shelves[Item.MeshIndex]->AddInstance(Item.Transform, /*bWorldSpace*/ true), Data);
		Cards->SetCustomData(Cards->AddInstance(Item.CardTransform, /*bWorldSpace*/ true), Data);
		PassOrder.Add(Index);
	}
	PassOrder.Sort([this](int32 A, int32 B)
	{
		return Items[A].CardTransform.GetLocation().X < Items[B].CardTransform.GetLocation().X;
	});
	for (UInstancedStaticMeshComponent* Instances : Shelves)
	{
		Instances->RegisterComponent();
	}
	Cards->RegisterComponent();
}

void AGLShowcaseDirector::ScatterDust()
{
	// Lit specks of dust: they show only where the sun passes. The vertex shader lets them drift, so nothing moves on the CPU.
	UInstancedStaticMeshComponent* Dust = AddInstances(Sheet->GetStaticMesh(), 1);
	Dust->SetMaterial(0, DustMaterial);
	Dust->SetCastShadow(false);
	Dust->bAffectDistanceFieldLighting = false;
	Dust->SetBoundsScale(1.2f);
	FRandomStream Stream(77);
	for (int32 Index = 0; Index < GLShowcase::DustCount; ++Index)
	{
		const FVector Location(Stream.FRandRange(-1.f, 1.f) * HallExtent.X, Stream.FRandRange(-0.9f, 0.9f) * HallExtent.Y, Stream.FRandRange(20.f, 720.f));
		const FRotator Rotation(Stream.FRandRange(0.f, 360.f), Stream.FRandRange(0.f, 360.f), 0.f);
		const float Size = Stream.FRandRange(0.12f, 0.34f) / 100.f;      // the plane is 100 cm: specks of 1 to 3 mm
		const float Data[1] = { Stream.FRand() };
		Dust->SetCustomData(Dust->AddInstance(FTransform(Rotation, Location, FVector(Size)), /*bWorldSpace*/ true), Data);
	}
	Dust->RegisterComponent();
}

void AGLShowcaseDirector::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bLive)
	{
		LiveTime += DeltaSeconds;
		UpdateLive();
	}
	WriteParameters();
}

void AGLShowcaseDirector::WriteParameters()
{
	const bool bLint = LintFront > GLShowcase::Off / 2.f;
	const float SweepX = bLint ? LintFront : StockFront;
	Sheet->SetWorldLocation(FVector(SweepX, 0.f, HallExtent.Z));
	Sheet->SetVisibility(SweepStrength > 0.f && FMath::Abs(SweepX) < HallExtent.X);
	if (UMaterialParameterCollectionInstance* Collection = Parameters ? GetWorld()->GetParameterCollectionInstance(Parameters) : nullptr)
	{
		Collection->SetScalarParameterValue(TEXT("StockFront"), StockFront);
		Collection->SetScalarParameterValue(TEXT("LintFront"), LintFront);
		Collection->SetScalarParameterValue(TEXT("VictimRadius"), VictimRadius);
		Collection->SetScalarParameterValue(TEXT("SweepX"), SweepX);
		Collection->SetScalarParameterValue(TEXT("SweepStrength"), SweepStrength);
		Collection->SetScalarParameterValue(TEXT("SweepLint"), bLint ? 1.f : 0.f);
	}
}

void AGLShowcaseDirector::UpdateLive()
{
	APlayerController* PlayerController = GetWorld()->GetFirstPlayerController();
	if (PlayerController && PlayerController->GetViewTarget() != this)
	{
		PlayerController->SetViewTarget(this);
	}
	const float Time = static_cast<float>(LiveTime);
	const FVector Location = LocationPath.Eval(Time, FVector::ZeroVector);
	SetActorLocationAndRotation(Location, (TargetPath.Eval(Time, FVector::ForwardVector) - Location).Rotation());

	const double Alpha = (Time - LivePass.X) / (LivePass.Y - LivePass.X);
	const float Front = Alpha < 0.0 ? GLShowcase::Off : static_cast<float>(FMath::Lerp(-HallExtent.X - 20.0, HallExtent.X + 20.0, FMath::Min(Alpha, 1.0)));
	(bLintRun ? LintFront : StockFront) = Front;
	// Fades in and out over half a second, so the sheet never appears or disappears in one frame.
	SweepStrength = static_cast<float>(FMath::Clamp(FMath::Min(Time - LivePass.X, LivePass.Y - Time) / 0.5, 0.0, 1.0));
	if (!bPassLogged && Alpha >= 0.0)
	{
		bPassLogged = true;
		UE_LOG(LogGLShowcase, Display, TEXT("Live: %s pass"), bLintRun ? TEXT("GameplayLint") : TEXT("stock"));   // capture_gameplay.py reads the time of this line
	}
}

void AGLShowcaseDirector::DrawStatus(UCanvas* Canvas, APlayerController* PlayerController)
{
	// The debug canvas belongs to no world; the player controller tells which world is being drawn.
	if (!Canvas || (PlayerController && PlayerController->GetWorld() != GetWorld()))
	{
		return;
	}
	const float Scale = Canvas->ClipY / 1080.f;
	const auto DrawLine = [Canvas, Scale](float X, float Y, const FString& Text, const FLinearColor& Color, float Size)
	{
		FCanvasTextItem Item(FVector2D(X, Y) * Scale, FText::FromString(Text), GEngine->GetLargeFont(), Color);
		Item.Scale = FVector2D(Size * Scale);
		Item.EnableShadow(FLinearColor(0.f, 0.f, 0.f, 0.8f));
		Canvas->DrawItem(Item);
	};
	FCanvasTileItem Panel(FVector2D(36.f, 758.f) * Scale, FVector2D(900.f, 286.f) * Scale, FLinearColor(0.f, 0.f, 0.f, 0.62f));
	Panel.BlendMode = SE_BLEND_Translucent;
	Canvas->DrawItem(Panel);

	const bool bLint = bLintRun;
	const float Front = bLint ? LintFront : StockFront;
	int32 Passed = 0;
	TArray<int32> Flagged;
	for (const int32 Index : PassOrder)
	{
		if (Items[Index].CardTransform.GetLocation().X > Front)
		{
			break;
		}
		++Passed;
		if (bLint ? Items[Index].Rule >= 0 : Items[Index].bStock)
		{
			Flagged.Add(Index);
		}
	}
	const FLinearColor White(0.95f, 0.95f, 0.95f);
	const FLinearColor Grey(0.75f, 0.75f, 0.75f);
	DrawLine(60.f, 776.f, bLint ? TEXT("GAMEPLAYLINT: SIX RULES") : TEXT("STOCK DATA VALIDATION"), bLint ? FLinearColor(0.45f, 1.f, 0.85f) : GLShowcase::StockColor, 1.7f);
	DrawLine(60.f, 824.f, FString::Printf(TEXT("%d of %d assets passed, %d flagged"), Passed, Items.Num(), Flagged.Num()), White, 1.4f);
	for (int32 Line = 0; Line < GLShowcase::TickerLines && Line < Flagged.Num(); ++Line)
	{
		const FGLShelfItem& Item = Items[Flagged[Flagged.Num() - 1 - Line]];
		const float Y = 868.f + 26.f * Line;
		const FLinearColor Color = bLint && RuleColors.IsValidIndex(Item.Rule) ? FMath::Lerp(RuleColors[Item.Rule], FLinearColor::White, 0.45f) : GLShowcase::StockColor;
		DrawLine(60.f, Y, bLint && RuleNames.IsValidIndex(Item.Rule) ? RuleNames[Item.Rule] : FString(TEXT("Load warning")), Color, 1.05f);
		DrawLine(300.f, Y, Item.Asset, White, 1.05f);
		DrawLine(400.f, Y, Item.Message.Len() > 82 ? Item.Message.Left(80) + TEXT("...") : Item.Message, Grey, 1.05f);
	}
	DrawLine(60.f, 1010.f, TEXT("Replay of a recorded bench report (N = 1,000 assets), slowed down to be seen. Not a timing."), Grey, 1.0f);
}
