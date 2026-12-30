using UnrealBuildTool;

public class InfinityFloralEyeTarget : TargetRules
{
	public InfinityFloralEyeTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("InfinityFloralEye");
	}
}
