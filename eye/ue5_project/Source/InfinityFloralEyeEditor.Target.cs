using UnrealBuildTool;

public class InfinityFloralEyeEditorTarget : TargetRules
{
	public InfinityFloralEyeEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("InfinityFloralEye");
	}
}
