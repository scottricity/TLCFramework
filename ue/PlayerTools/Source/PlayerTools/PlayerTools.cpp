#include "PlayerTools.h"
#include "AnimGraphNode_ComponentToLocalSpace.h"
#include "AnimGraphNode_CopyBone.h"
#include "AnimGraphNode_LinkedInputPose.h"
#include "AnimGraphNode_LocalToComponentSpace.h"
#include "AnimGraphNode_Root.h"
#include "AnimGraphNode_SpringBone.h"
#include "AnimationGraphSchema.h"
#include "Animation/AnimBlueprint.h"
#include "Animation/AnimInstance.h"
#include "Animation/Skeleton.h"
#include "EdGraphSchema_K2.h"
#include "Factories/AnimBlueprintFactory.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "BoneWeights.h"
#include "Dom/JsonObject.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkeletalMeshSocket.h"
#include "Materials/MaterialInterface.h"
#include "MeshDescription.h"
#include "Misc/FileHelper.h"
#include "Modules/ModuleManager.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "ReferenceSkeleton.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "SkeletalMeshAttributes.h"
#include "StaticToSkeletalMeshConverter.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, PlayerTools)
DEFINE_LOG_CATEGORY_STATIC(LogPlayerTools, Log, All);
#define FAIL(Text, ...) { UE_LOG(LogPlayerTools, Error, TEXT("TLC " Text), ##__VA_ARGS__); return nullptr; }

namespace
{
	using FObj = TSharedPtr<FJsonObject>;
	TArray<double> Numbers(const FObj& O, const TCHAR* Key)
	{
		TArray<double> R;
		for (const TSharedPtr<FJsonValue>& V : O->GetArrayField(Key)) { R.Add(V->AsNumber()); }
		return R;
	}
	bool ReadJson(const FString& File, FObj& J)
	{
		FString Text;
		return FFileHelper::LoadFileToString(Text, *File) && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), J) && J.IsValid();
	}
	/** bones are listed parents first */
	void ReadBones(const FObj& J, FReferenceSkeleton& Ref, const USkeleton* Owner)
	{
		FReferenceSkeletonModifier Mod(Ref, Owner);
		for (const TSharedPtr<FJsonValue>& V : J->GetArrayField(TEXT("bones")))
		{
			const FObj B = V->AsObject();
			const TArray<double> Q = Numbers(B, TEXT("rot")), L = Numbers(B, TEXT("loc"));
			const FString Bone = B->GetStringField(TEXT("name"));
			Mod.Add(FMeshBoneInfo(FName(*Bone), Bone, int32(B->GetNumberField(TEXT("parent")))), FTransform(FQuat(Q[0], Q[1], Q[2], Q[3]).GetNormalized(), FVector(L[0], L[1], L[2])));
		}
	}
	template <typename T> T* NewAsset(const FString& Path)
	{
		UPackage* Package = CreatePackage(*Path);
		T* R = NewObject<T>(Package, *FPackageName::GetShortName(Path), RF_Public | RF_Standalone);
		FAssetRegistryModule::AssetCreated(R);
		Package->MarkPackageDirty();
		return R;
	}
}

USkeleton* UPlayerTools::BuildSkeleton(const FString& File, const FString& Path)
{
	FObj J;
	if (!ReadJson(File, J)) FAIL("cannot read %s", *File);
	USkeleton* Skeleton = NewAsset<USkeleton>(Path);
	// a skeleton takes its bones over from a mesh, so there is one for a moment
	USkeletalMesh* Mesh = NewObject<USkeletalMesh>(GetTransientPackage());
	FReferenceSkeleton Ref;
	ReadBones(J, Ref, nullptr);
	Mesh->SetRefSkeleton(Ref);
	if (!Skeleton->MergeAllBonesToBoneTree(Mesh) || Skeleton->GetReferenceSkeleton().GetNum() != Ref.GetNum()) FAIL("the skeleton did not take the bones");
	return Skeleton;
}

UPhysicsAsset* UPlayerTools::BuildPhysics(const FString& Path) { return NewAsset<UPhysicsAsset>(Path); }

USkeletalMesh* UPlayerTools::BuildPlayer(const FString& Folder, const FString& AssetFolder, const TArray<UMaterialInterface*>& Materials, USkeleton* Skeleton, UPhysicsAsset* Physics)
{
	FObj J;
	TArray<uint8> Bin;
	if (!ReadJson(Folder / TEXT("player.json"), J) || !FFileHelper::LoadFileToArray(Bin, *(Folder / TEXT("player.bin")))) FAIL("cannot read player.json and player.bin in %s", *Folder);
	const int32 NV = int32(J->GetNumberField(TEXT("points"))), NT = int32(J->GetNumberField(TEXT("triangles")));
	if (Bin.Num() != (NV * 19 + NT * 19) * 4) FAIL("player.bin has %d bytes, expected %d", Bin.Num(), (NV * 19 + NT * 19) * 4);
	if (!Skeleton || !Physics) FAIL("no skeleton or collision shapes given");
	const float* Pos = reinterpret_cast<const float*>(Bin.GetData());
	const int32* Joint = reinterpret_cast<const int32*>(Pos + 3 * NV);
	const float* Weight = reinterpret_cast<const float*>(Joint + 8 * NV);
	const int32* Corner = reinterpret_cast<const int32*>(Weight + 8 * NV);
	const float* Normal = reinterpret_cast<const float*>(Corner + 3 * NT);
	const float* UV = Normal + 9 * NT;
	const int32* Slot = reinterpret_cast<const int32*>(UV + 6 * NT);

	FReferenceSkeleton Ref;
	ReadBones(J, Ref, nullptr);
	TArray<FSkeletalMaterial> Slots;
	for (const TSharedPtr<FJsonValue>& V : J->GetArrayField(TEXT("slots")))
	{
		const FName Name(*V->AsString());
		if (!Materials.IsValidIndex(Slots.Num()) || !Materials[Slots.Num()]) FAIL("no material for slot %s", *Name.ToString());
		Slots.Add(FSkeletalMaterial(Materials[Slots.Num()], Name, Name));
	}

	FMeshDescription MD;
	FSkeletalMeshAttributes A(MD);
	A.Register();
	A.GetVertexInstanceUVs().SetNumChannels(3);
	MD.ReserveNewVertices(NV);
	MD.ReserveNewVertexInstances(3 * NT);
	MD.ReserveNewTriangles(NT);
	TVertexAttributesRef<FVector3f> Position = A.GetVertexPositions();
	FSkinWeightsVertexAttributesRef Skin = A.GetVertexSkinWeights();
	for (int32 I = 0; I < NV; ++I)
	{
		const FVertexID V = MD.CreateVertex();
		Position[V] = FVector3f(Pos[3 * I], Pos[3 * I + 1], Pos[3 * I + 2]);
		TArray<UE::AnimationCore::FBoneWeight> W;
		for (int32 K = 8 * I; K < 8 * I + 8; ++K)
		{
			if (Weight[K] <= 0) { continue; }
			if (Joint[K] < 0 || Joint[K] >= Ref.GetNum()) FAIL("point %d is on bone %d, which does not exist", I, Joint[K]);
			W.Emplace(FBoneIndexType(Joint[K]), Weight[K]);
		}
		Skin.Set(V, UE::AnimationCore::FBoneWeights::Create(W));
	}
	TMap<int32, FPolygonGroupID> Groups;
	TVertexInstanceAttributesRef<FVector3f> Normals = A.GetVertexInstanceNormals();
	TVertexInstanceAttributesRef<FVector2f> UVs = A.GetVertexInstanceUVs();
	for (int32 T = 0; T < NT; ++T)
	{
		if (!Slots.IsValidIndex(Slot[T])) FAIL("triangle %d uses slot %d, which does not exist", T, Slot[T]);
		FPolygonGroupID* Group = Groups.Find(Slot[T]);
		if (!Group)
		{
			Group = &Groups.Add(Slot[T], MD.CreatePolygonGroup());
			A.GetPolygonGroupMaterialSlotNames()[*Group] = Slots[Slot[T]].MaterialSlotName;
		}
		if (Corner[3 * T] == Corner[3 * T + 1] || Corner[3 * T] == Corner[3 * T + 2] || Corner[3 * T + 1] == Corner[3 * T + 2]) { continue; }
		TArray<FVertexInstanceID, TInlineAllocator<3>> Tri;
		for (int32 C = 3 * T; C < 3 * T + 3; ++C)
		{
			if (Corner[C] < 0 || Corner[C] >= NV) FAIL("triangle %d uses point %d, which does not exist", T, Corner[C]);
			const FVertexInstanceID I = MD.CreateVertexInstance(FVertexID(Corner[C]));
			Normals[I] = FVector3f(Normal[3 * C], Normal[3 * C + 1], Normal[3 * C + 2]);
			// the game's paint material reads its pattern through the third UV channel; all three are the same here
			for (int32 Ch = 0; Ch < 3; ++Ch) { UVs.Set(I, Ch, FVector2f(UV[2 * C], UV[2 * C + 1])); }
			Tri.Add(I);
		}
		MD.CreateTriangle(*Group, Tri);
	}

	USkeletalMesh* Mesh = NewAsset<USkeletalMesh>(AssetFolder / (TEXT("SK_") + J->GetStringField(TEXT("name"))));
	FStaticToSkeletalMeshConverter::FInitializationParams Params;
	Params.Materials = Slots;
	const FMeshDescription* Parts[] = { &MD };
	if (!FStaticToSkeletalMeshConverter::InitializeSkeletalMeshFromMeshDescriptions(Mesh, Parts, Ref, Params)) FAIL("no mesh was made");
	Mesh->SetSkeleton(Skeleton);
	Mesh->SetPhysicsAsset(Physics);
	for (const TSharedPtr<FJsonValue>& V : J->GetArrayField(TEXT("sockets")))
	{
		const FObj S = V->AsObject();
		const TArray<double> L = Numbers(S, TEXT("location")), R = Numbers(S, TEXT("rotation"));
		USkeletalMeshSocket* Socket = NewObject<USkeletalMeshSocket>(Mesh);
		Socket->SocketName = FName(*S->GetStringField(TEXT("name")));
		Socket->BoneName = FName(*S->GetStringField(TEXT("bone")));
		Socket->RelativeLocation = FVector(L[0], L[1], L[2]);
		Socket->RelativeRotation = FRotator(R[0], R[1], R[2]);
		Mesh->GetMeshOnlySocketList().Add(Socket);
	}
	const FSkeletalMeshLODModel& Model = Mesh->GetImportedModel()->LODModels[0];
	int32 Tris = 0;
	for (const FSkelMeshSection& S : Model.Sections) { Tris += S.NumTriangles; }
	UE_LOG(LogPlayerTools, Display, TEXT("TLC %s: %d sections, %d triangles, %d points, %d slots, %d bones"), *Mesh->GetName(), Model.Sections.Num(), Tris, Model.NumVertices, Mesh->GetMaterials().Num(), Mesh->GetRefSkeleton().GetNum());
	Mesh->MarkPackageDirty();
	return Mesh;
}

namespace
{
	UEdGraphPin* PosePin(UEdGraphNode* Node, EEdGraphPinDirection Direction)
	{
		for (UEdGraphPin* P : Node->Pins)
		{
			if (P->Direction == Direction && UAnimationGraphSchema::IsPosePin(P->PinType)) { return P; }
		}
		return nullptr;
	}
	template <typename T> T* AddNode(UEdGraph* Graph, int32 X, TFunctionRef<void(T*)> Set)
	{
		FGraphNodeCreator<T> Creator(*Graph);
		T* Node = Creator.CreateNode();
		Set(Node);
		Node->NodePosX = X;
		Node->NodePosY = 0;
		Creator.Finalize();
		return Node;
	}
}

UAnimBlueprint* UPlayerTools::BuildJiggle(const FString& Folder, const FString& AssetFolder, USkeletalMesh* Mesh)
{
	FObj J;
	if (!ReadJson(Folder / TEXT("player.json"), J)) FAIL("cannot read player.json in %s", *Folder);
	const TArray<TSharedPtr<FJsonValue>>* Parts = nullptr;
	if (!J->TryGetArrayField(TEXT("jiggle"), Parts) || Parts->Num() == 0) FAIL("player.json has no \"jiggle\"");
	if (!Mesh || !Mesh->GetSkeleton()) FAIL("no mesh, or a mesh without skeleton");
	const FReferenceSkeleton& Ref = Mesh->GetRefSkeleton();

	const FString Path = AssetFolder / (TEXT("ABP_") + J->GetStringField(TEXT("name")) + TEXT("_Jiggle"));
	UPackage* Package = CreatePackage(*Path);
	UAnimBlueprintFactory* Factory = NewObject<UAnimBlueprintFactory>();
	Factory->BlueprintType = BPTYPE_Normal;
	Factory->ParentClass = UAnimInstance::StaticClass();
	Factory->TargetSkeleton = Mesh->GetSkeleton();
	UAnimBlueprint* BP = Cast<UAnimBlueprint>(Factory->FactoryCreateNew(UAnimBlueprint::StaticClass(), Package, *FPackageName::GetShortName(Path), RF_Public | RF_Standalone | RF_Transactional, nullptr, GWarn));
	if (!BP) FAIL("the animation blueprint was not made");
	FAssetRegistryModule::AssetCreated(BP);

	UEdGraph* Graph = nullptr;
	for (UEdGraph* G : BP->FunctionGraphs)
	{
		if (G && G->GetFName() == UEdGraphSchema_K2::GN_AnimGraph) { Graph = G; }
	}
	if (!Graph) FAIL("the blueprint has no AnimGraph");
	UAnimGraphNode_Root* Root = nullptr;
	for (UEdGraphNode* N : Graph->Nodes)
	{
		if (UAnimGraphNode_Root* R = Cast<UAnimGraphNode_Root>(N)) { Root = R; }
	}
	if (!Root) FAIL("the AnimGraph has no output node");

	// Input Pose -> component space -> (Copy Bone, Spring Controller) per part -> local space -> Output Pose
	int32 X = Root->NodePosX - 400 * (2 * Parts->Num() + 3);
	UEdGraphNode* Last = AddNode<UAnimGraphNode_LinkedInputPose>(Graph, X, [](UAnimGraphNode_LinkedInputPose*) {});
	bool bLinked = true;
	auto Link = [&](UEdGraphNode* Next)
	{
		UEdGraphPin* Out = PosePin(Last, EGPD_Output);
		UEdGraphPin* In = PosePin(Next, EGPD_Input);
		bLinked &= Out && In && Graph->GetSchema()->TryCreateConnection(Out, In);
		Last = Next;
	};
	Link(AddNode<UAnimGraphNode_LocalToComponentSpace>(Graph, X += 400, [](UAnimGraphNode_LocalToComponentSpace*) {}));
	for (const TSharedPtr<FJsonValue>& V : *Parts)
	{
		const FObj P = V->AsObject();
		const FName Bone(*P->GetStringField(TEXT("bone"))), Anchor(*P->GetStringField(TEXT("anchor")));
		if (Ref.FindBoneIndex(Bone) == INDEX_NONE || Ref.FindBoneIndex(Anchor) == INDEX_NONE) FAIL("jiggle: %s or %s is not a bone of the mesh", *Bone.ToString(), *Anchor.ToString());
		Link(AddNode<UAnimGraphNode_CopyBone>(Graph, X += 400, [&](UAnimGraphNode_CopyBone* N)
		{
			N->Node.SourceBone.BoneName = Anchor;
			N->Node.TargetBone.BoneName = Bone;
			N->Node.bCopyTranslation = true;
			N->Node.bCopyRotation = true;
			N->Node.bCopyScale = false;
			N->Node.ControlSpace = BCS_ComponentSpace;
		}));
		Link(AddNode<UAnimGraphNode_SpringBone>(Graph, X += 400, [&](UAnimGraphNode_SpringBone* N)
		{
			N->Node.SpringBone.BoneName = Bone;
			N->Node.bLimitDisplacement = true;
			N->Node.MaxDisplacement = P->GetNumberField(TEXT("reach"));
			N->Node.SpringStiffness = P->GetNumberField(TEXT("stiffness"));
			N->Node.SpringDamping = P->GetNumberField(TEXT("damping"));
			N->Node.bTranslateX = N->Node.bTranslateY = N->Node.bTranslateZ = true;
			N->Node.bRotateX = N->Node.bRotateY = N->Node.bRotateZ = false;
		}));
	}
	Link(AddNode<UAnimGraphNode_ComponentToLocalSpace>(Graph, X += 400, [](UAnimGraphNode_ComponentToLocalSpace*) {}));
	Link(Root);
	if (!bLinked) FAIL("the blueprint's nodes did not connect");

	FKismetEditorUtilities::CompileBlueprint(BP);
	if (BP->Status == BS_Error || !BP->GeneratedClass) FAIL("the animation blueprint did not compile");
	Mesh->SetPostProcessAnimBlueprint(TSubclassOf<UAnimInstance>(BP->GeneratedClass.Get()));
	Mesh->MarkPackageDirty();
	Package->MarkPackageDirty();
	UE_LOG(LogPlayerTools, Display, TEXT("TLC %s: %d springs, post-process blueprint of %s"), *BP->GetName(), Parts->Num(), *Mesh->GetName());
	return BP;
}
