using UnrealBuildTool;

public class InfinityFloralEye : ModuleRules
{
	public InfinityFloralEye(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

		PublicDependencyModuleNames.AddRange(new string[]
		{
			"Core",
			"CoreUObject",
			"Engine",
			"InputCore",
			"Json",
			"JsonUtilities",
			"RenderCore",
			"RHI",
			"Niagara"
		});
	}
}
