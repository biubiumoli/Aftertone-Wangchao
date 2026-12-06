using UnrealBuildTool;

public class AftertoneUETarget : TargetRules
{
    public AftertoneUETarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Game;
        DefaultBuildSettings = BuildSettingsVersion.Latest;
        IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
        ExtraModuleNames.Add("AftertoneUE");
    }
}
