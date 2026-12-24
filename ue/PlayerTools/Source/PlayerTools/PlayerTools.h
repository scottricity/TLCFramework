#pragma once
#include "Kismet/BlueprintFunctionLibrary.h"
#include "PlayerTools.generated.h"
class USkeletalMesh;
class USkeleton;
class UPhysicsAsset;
class UMaterialInterface;
class UAnimBlueprint;

UCLASS()
class UPlayerTools : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	/** Stand-in for the game's skeleton: File holds its bones, Path is where the game has it. Only the path and the names end up in our pak. */
	UFUNCTION(BlueprintCallable, Category = "TLC")
	static USkeleton* BuildSkeleton(const FString& File, const FString& Path);
	/** Stand-in for the game's collision shapes of the player. */
	UFUNCTION(BlueprintCallable, Category = "TLC")
	static UPhysicsAsset* BuildPhysics(const FString& Path);
	/** Folder on disk with player.json and player.bin (tools/playermodel) -> SK_<name> in AssetFolder. One material per slot. Null if anything went wrong. */
	UFUNCTION(BlueprintCallable, Category = "TLC")
	static USkeletalMesh* BuildPlayer(const FString& Folder, const FString& AssetFolder, const TArray<UMaterialInterface*>& Materials, USkeleton* Skeleton, UPhysicsAsset* Physics);
	/** "jiggle" in player.json -> ABP_<name>_Jiggle in AssetFolder, the mesh's post-process blueprint: per part a Copy Bone (carrier onto its anchor) and a Spring Controller. Null if anything went wrong. */
	UFUNCTION(BlueprintCallable, Category = "TLC")
	static UAnimBlueprint* BuildJiggle(const FString& Folder, const FString& AssetFolder, USkeletalMesh* Mesh);
};
