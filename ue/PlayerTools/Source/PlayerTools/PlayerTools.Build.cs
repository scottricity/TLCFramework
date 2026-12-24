using UnrealBuildTool;
public class PlayerTools : ModuleRules
{
	public PlayerTools(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "Json", "UnrealEd", "PhysicsCore", "MeshDescription", "StaticMeshDescription", "SkeletalMeshDescription", "SkeletalMeshUtilitiesCommon", "AnimationCore", "AssetRegistry", "AnimGraph", "AnimGraphRuntime", "BlueprintGraph", "Kismet" });
	}
}
