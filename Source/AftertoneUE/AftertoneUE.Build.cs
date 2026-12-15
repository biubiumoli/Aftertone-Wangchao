using UnrealBuildTool;

public class AftertoneUE : ModuleRules
{
    public AftertoneUE(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[]
        {
            "Core",
            "CoreUObject",
            "Engine",
            "InputCore",
            "MovieScene",
            "LevelSequence",
            "Slate",
            "SlateCore",
            "UMG",
            "MediaAssets",
            "MediaUtils",
            "Json",
            "JsonUtilities",
            "Niagara"
        });
    }
}
