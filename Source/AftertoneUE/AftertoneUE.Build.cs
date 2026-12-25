using System;
using System.Linq;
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
            "RenderCore",
            "ApplicationCore",
            "AudioMixer",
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

        // v4.0 C4: Strictly opt-in Steamworks SDK / OnlineSubsystem bridge (default OFF = 0).
        // Default macOS / itch.io / offline QA builds NEVER link Steamworks or require a Steam client!
        bool bEnableSteamworks =
            string.Equals(Environment.GetEnvironmentVariable("AFTERTONE_ENABLE_STEAMWORKS"), "1", StringComparison.OrdinalIgnoreCase)
            || Target.GlobalDefinitions.Contains("AFTERTONE_ENABLE_STEAMWORKS=1");

        if (bEnableSteamworks)
        {
            PublicDefinitions.Add("AFTERTONE_ENABLE_STEAMWORKS=1");
            PrivateDependencyModuleNames.AddRange(new[]
            {
                "OnlineSubsystem",
                "OnlineSubsystemUtils"
            });
        }
        else
        {
            PublicDefinitions.Add("AFTERTONE_ENABLE_STEAMWORKS=0");
        }
    }
}
