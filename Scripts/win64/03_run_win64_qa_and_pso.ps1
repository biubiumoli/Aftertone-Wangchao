<#
.SYNOPSIS
    AFTERTONE: WANGCHAO (v3.4) — Win64 Shipping Automated QA, Walkthrough & PSO Collection Suite.
.DESCRIPTION
    Sequentially runs all 13 core -QAScenario= regression scenarios (plus optional 5 extended
    scenarios) and all 7 -Walkthrough= ending paths on the Win64 Shipping executable.
    With -CollectPSO, passes -logpso to every run, harvests DX12 .rec.upipelinecache files,
    and invokes ShaderPipelineCacheTools to expand stable bundled PSO caches under
    Build\Windows\PipelineCaches\.
#>
[CmdletBinding()]
param(
    [string]$ShippingExe = "",
    [string]$ProjectRoot = "",
    [string]$UeRoot = "C:\Program Files\Epic Games\UE_5.8",
    [string]$OutDir = "",
    [switch]$CollectPSO,
    [switch]$IncludeExtended,
    [switch]$SkipWalkthroughs,
    [switch]$KeepWalkthroughFrames,
    [int]$TimeoutSec = 150
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

if ([string]::IsNullOrWhiteSpace($ProjectRoot)) {
    $ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
} else {
    $ProjectRoot = (Resolve-Path $ProjectRoot).Path
}

if ([string]::IsNullOrWhiteSpace($ShippingExe)) {
    $Candidates = @(
        (Join-Path $ProjectRoot "Saved\StagedBuilds\Windows\AftertoneUE\Binaries\Win64\AftertoneUE-Win64-Shipping.exe"),
        (Join-Path $ProjectRoot "Saved\Releases\Win64_v3.4.0\Windows\AftertoneUE\Binaries\Win64\AftertoneUE-Win64-Shipping.exe")
    )
    foreach ($c in $Candidates) {
        if (Test-Path $c) { $ShippingExe = $c; break }
    }
}
if ([string]::IsNullOrWhiteSpace($ShippingExe) -or -not (Test-Path $ShippingExe)) {
    throw "Win64 Shipping executable not found. Pass -ShippingExe explicitly or run 02_build_and_stage_shipping.ps1 first."
}

if ([string]::IsNullOrWhiteSpace($OutDir)) {
    $Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $OutDir = Join-Path $ProjectRoot "Saved\Win64QA\Run_$Stamp"
}
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$ShotsDir = Join-Path $OutDir "Shots"
$LogsDir = Join-Path $OutDir "Logs"
New-Item -ItemType Directory -Force -Path $ShotsDir | Out-Null
New-Item -ItemType Directory -Force -Path $LogsDir | Out-Null

$CoreScenarios = @(
    @{ Name = "uv_board";                Map = "/Game/Maps/L_Act1_Wangchao" },
    @{ Name = "valve_steam_mist";        Map = "/Game/Maps/L_Medical_Lower" },
    @{ Name = "breaker_blackout";        Map = "/Game/Maps/L_Relay_Upper" },
    @{ Name = "mag09_overheat";          Map = "/Game/Maps/L_Relay_Upper" },
    @{ Name = "copper_rub";              Map = "/Game/Maps/L_Relay_Upper" },
    @{ Name = "v32_settings_cvar";       Map = "/Game/Maps/L_Act1_Wangchao" },
    @{ Name = "v32_hud_anti_overlap";    Map = "/Game/Maps/L_Act1_Wangchao" },
    @{ Name = "v33_voiceprint_align";    Map = "/Game/Maps/L_Act1_Wangchao" },
    @{ Name = "v33_wall_knock_sonar";    Map = "/Game/Maps/L_Act1_Wangchao" },
    @{ Name = "v33_cell_blackout";       Map = "/Game/Maps/L_Act1_Wangchao" },
    @{ Name = "v33_hyd04_3d";            Map = "/Game/Maps/L_Medical_Lower" },
    @{ Name = "v33_pwr06_probe_arc";     Map = "/Game/Maps/L_Relay_Upper" },
    @{ Name = "v34_focus_and_winprep";   Map = "/Game/Maps/L_Act1_Wangchao" }
)

$ExtendedScenarios = @(
    @{ Name = "tab_deduce_link";                    Map = "/Game/Maps/L_Act1_Wangchao" },
    @{ Name = "toys_showcase";                      Map = "/Game/Maps/L_Act1_Wangchao" },
    @{ Name = "v33_copper_graphite_0_50_100";       Map = "/Game/Maps/L_Relay_Upper" },
    @{ Name = "v33_exploration_payoff_and_branches";Map = "/Game/Maps/L_Act1_Wangchao" },
    @{ Name = "v33_branch_jump_travel";             Map = "/Game/Maps/L_Act1_Wangchao" }
)

$ScenariosToRun = @($CoreScenarios)
if ($IncludeExtended) {
    $ScenariosToRun += $ExtendedScenarios
}

$Walkthroughs = @("allhands", "public", "redacted", "lifeline", "nursery", "ferrywell", "ferrynursery")

function Invoke-SerializedUeRun {
    param(
        [string]$Label,
        [string]$MapPath,
        [string[]]$ExtraArgs,
        [string]$LogFile,
        [string]$ExpectedPassToken,
        [string]$QaTxtPath = "",
        [string]$WtMetaJsonPath = "",
        [int]$RunTimeoutSec
    )
    if (-not [string]::IsNullOrWhiteSpace($QaTxtPath) -and (Test-Path $QaTxtPath)) {
        Remove-Item -Path $QaTxtPath -Force
    }
    if (-not [string]::IsNullOrWhiteSpace($WtMetaJsonPath) -and (Test-Path $WtMetaJsonPath)) {
        Remove-Item -Path $WtMetaJsonPath -Force
    }

    $ArgList = @(
        $MapPath,
        "-ResX=1600",
        "-ResY=900",
        "-Windowed",
        "-d3d12",
        "-unattended",
        "-nosplash",
        "-NoSound",
        "-AbsLog=`"$LogFile`""
    ) + $ExtraArgs

    if ($CollectPSO) {
        $ArgList += "-logpso"
    }

    $Sw = [System.Diagnostics.Stopwatch]::StartNew()
    $Proc = Start-Process -FilePath $ShippingExe -ArgumentList $ArgList -PassThru -NoNewWindow
    # Access .Handle BEFORE WaitForExit so PowerShell 5.1 reliably populates .ExitCode after exit!
    $null = $Proc.Handle
    $Exited = $Proc.WaitForExit($RunTimeoutSec * 1000)
    $Sw.Stop()

    $TimedOut = -not $Exited
    if ($TimedOut) {
        try { Stop-Process -Id $Proc.Id -Force -ErrorAction SilentlyContinue } catch { }
    } else {
        $Proc.WaitForExit()
        $Proc.Refresh()
    }

    # UE Shipping compiles out UE_LOG by default; check Shipping-safe .qa.txt and walkthrough_meta.json alongside -AbsLog!
    $LogText = if (Test-Path $LogFile) { Get-Content -Path $LogFile -Raw -Encoding UTF8 } else { "" }
    if ($null -eq $LogText) { $LogText = "" }
    $QaText = if (-not [string]::IsNullOrWhiteSpace($QaTxtPath) -and (Test-Path $QaTxtPath)) {
        Get-Content -Path $QaTxtPath -Raw -Encoding UTF8
    } else { "" }
    if ($null -eq $QaText) { $QaText = "" }
    $CombinedText = "$QaText`n$LogText"

    $HasPass = $CombinedText.Contains($ExpectedPassToken)
    $WtMetaFailed = $false
    if (-not [string]::IsNullOrWhiteSpace($WtMetaJsonPath) -and (Test-Path $WtMetaJsonPath)) {
        try {
            $WtMeta = Get-Content -Path $WtMetaJsonPath -Raw -Encoding UTF8 | ConvertFrom-Json
            if ($WtMeta.status -eq "completed" -and [int]$WtMeta.total_frames -gt 0) {
                $HasPass = $true
            } elseif ($WtMeta.status -eq "failed") {
                $WtMetaFailed = $true
            }
        } catch { }
    }

    $HasFail = $CombinedText.Contains("[QA_FAIL]") -or $CombinedText.Contains("[Walkthrough] FAILED:") -or $WtMetaFailed
    $HasCrash = $LogText.Contains("Fatal error:") -or $LogText.Contains("Assertion failed:") -or $LogText.Contains("Ensure condition failed:")
    $HasVsmOverflow = ($LogText -match "Virtual Shadow Map.*overflow") -or ($LogText -match "VSM.*page pool.*overflow")
    $ExitCode = if ($TimedOut) { -1 } else { $Proc.ExitCode }

    $Ok = (-not $TimedOut) -and ($ExitCode -eq 0) -and $HasPass -and (-not $HasFail) -and (-not $HasCrash) -and (-not $HasVsmOverflow)

    $Reason = ""
    if (-not $Ok) {
        $Parts = @()
        if ($TimedOut) { $Parts += "TIMEOUT(${RunTimeoutSec}s)" }
        if ($ExitCode -ne 0) { $Parts += "EXIT=$ExitCode" }
        if (-not $HasPass) { $Parts += "MISSING_$ExpectedPassToken" }
        if ($HasFail) { $Parts += "FAIL_TOKEN" }
        if ($HasCrash) { $Parts += "CRASH_OR_ENSURE" }
        if ($HasVsmOverflow) { $Parts += "VSM_OVERFLOW" }
        $Reason = $Parts -join "|"
    }

    $StatusTag = if ($Ok) { "PASS" } else { "FAIL" }
    $Color = if ($Ok) { "Green" } else { "Red" }
    Write-Host ("[{0}] {1,-38} ({2,5:N1}s) {3}" -f $StatusTag, $Label, $Sw.Elapsed.TotalSeconds, $Reason) -ForegroundColor $Color

    return [PSCustomObject]@{
        Label          = $Label
        Passed         = $Ok
        ExitCode       = $ExitCode
        DurationSec    = [math]::Round($Sw.Elapsed.TotalSeconds, 1)
        HasVsmOverflow = $HasVsmOverflow
        Reason         = $Reason
        LogFile        = $LogFile
    }
}

Write-Host "====================================================================="
Write-Host " AFTERTONE: WANGCHAO (v3.4) — Win64 Shipping QA & PSO Runner"
Write-Host " Executable  : $ShippingExe"
Write-Host " Output Dir  : $OutDir"
Write-Host " Collect PSO : $CollectPSO"
Write-Host "====================================================================="

$Results = New-Object System.Collections.Generic.List[object]

# 1. Run QA Scenarios sequentially (strictly 1 UE process at a time)
Write-Host ("`n--- Running {0} Win64 Shipping QA Scenarios ---" -f $ScenariosToRun.Count) -ForegroundColor Cyan
foreach ($sc in $ScenariosToRun) {
    $Name = $sc.Name
    $ShotPath = Join-Path $ShotsDir "${Name}.png"
    $LogPath = Join-Path $LogsDir "qa_${Name}.log"
    $Res = Invoke-SerializedUeRun `
        -Label "QA:$Name" `
        -MapPath $sc.Map `
        -ExtraArgs @("-QAScenario=$Name", "-QAShot=`"$ShotPath`"") `
        -LogFile $LogPath `
        -ExpectedPassToken "[QA_PASS] scenario=$Name shipping=1" `
        -QaTxtPath "$ShotPath.qa.txt" `
        -RunTimeoutSec $TimeoutSec
    $Results.Add($Res)
}

# 2. Run all 7 Walkthroughs sequentially
if (-not $SkipWalkthroughs) {
    Write-Host ("`n--- Running {0} Win64 Shipping Walkthroughs ---" -f $Walkthroughs.Count) -ForegroundColor Cyan
    foreach ($wt in $Walkthroughs) {
        $WtOutDir = Join-Path $OutDir "Walkthroughs\$wt"
        New-Item -ItemType Directory -Force -Path $WtOutDir | Out-Null
        $LogPath = Join-Path $LogsDir "wt_${wt}.log"
        $Res = Invoke-SerializedUeRun `
            -Label "WT:$wt" `
            -MapPath "/Game/Maps/L_Act1_Wangchao" `
            -ExtraArgs @("-Walkthrough=$wt", "-WalkthroughOut=`"$WtOutDir`"") `
            -LogFile $LogPath `
            -ExpectedPassToken "[Walkthrough] COMPLETED id=$wt" `
            -WtMetaJsonPath (Join-Path $WtOutDir "walkthrough_meta.json") `
            -RunTimeoutSec ([math]::Max($TimeoutSec, 240))
        $Results.Add($Res)
        if ($Res.Passed -and -not $KeepWalkthroughFrames) {
            # Purge heavy per-frame walkthrough PNGs (~1-2 GB each) after validating walkthrough_meta.json so cloud NVMe stays lean
            Get-ChildItem -Path $WtOutDir -Filter "frame_*.png" -File -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue
        }
    }
}

# 3. Collect and optionally expand DX12 PSO caches
$CollectedPsoCount = 0
$ExpandedPsoPath = ""
if ($CollectPSO) {
    Write-Host "`n--- Harvesting DX12 PSO Caches (.rec.upipelinecache) ---" -ForegroundColor Cyan
    $PsoDestRoot = Join-Path $ProjectRoot "Build\Windows\PipelineCaches"
    $PsoCollectedDir = Join-Path $PsoDestRoot "Collected"
    New-Item -ItemType Directory -Force -Path $PsoCollectedDir | Out-Null

    $ExeDir = Split-Path -Parent $ShippingExe
    $StagedProjectSaved = Join-Path (Resolve-Path (Join-Path $ExeDir "..\..")).Path "Saved"
    $LocalAppSaved = Join-Path $env:LOCALAPPDATA "AftertoneUE\Saved"

    $SearchRoots = @($StagedProjectSaved, $LocalAppSaved) | Where-Object { Test-Path $_ }
    $FoundRecs = New-Object System.Collections.Generic.List[string]
    foreach ($sr in $SearchRoots) {
        $Files = Get-ChildItem -Path $sr -Filter "*.rec.upipelinecache" -Recurse -ErrorAction SilentlyContinue
        foreach ($f in $Files) {
            $TargetName = "{0}_{1}" -f (Get-Date -Format "yyyyMMdd_HHmmss"), $f.Name
            Copy-Item -Path $f.FullName -Destination (Join-Path $PsoCollectedDir $TargetName) -Force
            $FoundRecs.Add($f.FullName)
        }
    }
    $CollectedPsoCount = $FoundRecs.Count
    Write-Host ("[INFO] Collected {0} .rec.upipelinecache file(s) into {1}" -f $CollectedPsoCount, $PsoCollectedDir) -ForegroundColor Green

    # Expand into Build\Windows\PipelineCaches\AftertoneUE_PCD3D_SM6.spc (UE 5.8 ShaderPipelineCacheToolsCommandlet.cpp:1112 requires .spc!)
    # UE 5.8 ShaderLibraryCooking.cpp:590 writes *.shk to Saved\Cooked\Windows\AftertoneUE\Metadata\PipelineCaches when NeedsShaderStableKeys=true.
    $EditorCmd = Join-Path $UeRoot "Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
    $CookMetaRoot = Join-Path $ProjectRoot "Saved\Cooked\Windows\AftertoneUE\Metadata"
    $ShkDir = Join-Path $CookMetaRoot "PipelineCaches"
    $ShkFiles = @(Get-ChildItem -Path $ShkDir -Filter "*.shk" -ErrorAction SilentlyContinue)
    if ($ShkFiles.Count -eq 0 -and (Test-Path $CookMetaRoot)) {
        $ShkFiles = @(Get-ChildItem -Path $CookMetaRoot -Filter "*.shk" -Recurse -ErrorAction SilentlyContinue)
        if ($ShkFiles.Count -gt 0) {
            $ShkDir = $ShkFiles[0].DirectoryName
        }
    }
    if ($CollectedPsoCount -gt 0 -and (Test-Path $EditorCmd) -and $ShkFiles.Count -gt 0) {
        $SpcOut = Join-Path $PsoDestRoot "AftertoneUE_PCD3D_SM6.spc"
        $ExpandArgs = @(
            (Join-Path $ProjectRoot "AftertoneUE.uproject"),
            "-run=ShaderPipelineCacheTools",
            "expand",
            (Join-Path $PsoCollectedDir "*.rec.upipelinecache"),
            (Join-Path $ShkDir "*.shk"),
            $SpcOut
        )
        Write-Host "[INFO] Running ShaderPipelineCacheTools expand -> $SpcOut ..." -ForegroundColor Cyan
        $PrevEap = $ErrorActionPreference
        try {
            $ErrorActionPreference = "Continue"
            & $EditorCmd @ExpandArgs
            $ExpandExit = $LASTEXITCODE
        } finally {
            $ErrorActionPreference = $PrevEap
        }
        if ($ExpandExit -eq 0 -and (Test-Path $SpcOut)) {
            $ExpandedPsoPath = $SpcOut
            Write-Host ("[PASS] Expanded bundled DX12 PSO stable cache (.spc): {0}" -f $SpcOut) -ForegroundColor Green
            Write-Host "[INFO] Re-run 02_build_and_stage_shipping.ps1 so UE 5.8 Cook compiles .spc + .shk into staged Content\PipelineCaches\Windows\AftertoneUE_PCD3D_SM6.stable.upipelinecache." -ForegroundColor Yellow
        } else {
            Write-Host "[WARN] ShaderPipelineCacheTools expand exited with $ExpandExit; raw .rec.upipelinecache files remain in $PsoCollectedDir" -ForegroundColor Yellow
        }
    } else {
        Write-Host "[INFO] Raw .rec.upipelinecache files saved; ensure NeedsShaderStableKeys=true and Cooked *.shk exist under Saved\Cooked\Windows\AftertoneUE\Metadata\PipelineCaches." -ForegroundColor Yellow
    }
}

# 4. Write Summary JSON & Markdown
$PassTotal = @($Results | Where-Object { $_.Passed }).Count
$FailTotal = @($Results | Where-Object { -not $_.Passed }).Count

$SummaryObj = [PSCustomObject]@{
    Timestamp         = (Get-Date -Format "o")
    ShippingExe       = $ShippingExe
    TotalRuns         = $Results.Count
    Passed            = $PassTotal
    Failed            = $FailTotal
    CollectPSO        = [bool]$CollectPSO
    CollectedPsoCount = $CollectedPsoCount
    ExpandedPsoPath   = $ExpandedPsoPath
    Runs              = $Results
}
$JsonOut = Join-Path $OutDir "win64_qa_summary.json"
$SummaryObj | ConvertTo-Json -Depth 5 | Set-Content -Path $JsonOut -Encoding UTF8

$MdLines = @(
    "# Win64 Shipping QA & PSO Summary",
    "",
    "- Executable: ``$ShippingExe``",
    "- Result: **$PassTotal / $($Results.Count) PASS** (Failed: $FailTotal)",
    "- PSO Collected: $CollectedPsoCount | Expanded: ``$ExpandedPsoPath``",
    "",
    "| Run | Status | Duration (s) | VSM Overflow | Reason |",
    "|---|---|---:|---|---|"
)
foreach ($r in $Results) {
    $St = if ($r.Passed) { "PASS" } else { "FAIL" }
    $MdLines += "| $($r.Label) | $St | $($r.DurationSec) | $($r.HasVsmOverflow) | $($r.Reason) |"
}
$MdOut = Join-Path $OutDir "win64_qa_summary.md"
$MdLines -join "`r`n" | Set-Content -Path $MdOut -Encoding UTF8

Write-Host "`n====================================================================="
Write-Host (" Win64 QA Summary: {0}/{1} PASS | Failed={2}" -f $PassTotal, $Results.Count, $FailTotal)
Write-Host (" Reports: {0} , {1}" -f $JsonOut, $MdOut)
Write-Host "====================================================================="

if ($FailTotal -gt 0) {
    exit 1
}
exit 0
