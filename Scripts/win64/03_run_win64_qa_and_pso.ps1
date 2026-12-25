<#
.SYNOPSIS
    AFTERTONE: WANGCHAO (v4.0) — Win64 Shipping Automated QA, Walkthrough & PSO Collection Suite.
.DESCRIPTION
    Sequentially runs all 19 core -QAScenario= regression scenarios (13 v3.4 + 6 v4.0 scenarios,
    plus optional 5 extended scenarios) and all 7 -Walkthrough= ending paths on the Win64 Shipping
    executable. With -CollectPSO, passes -logpso to every run, harvests DX12 .rec.upipelinecache
    files, and invokes ShaderPipelineCacheTools to expand stable bundled PSO caches under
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
    [switch]$RequireLog,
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
        (Join-Path $ProjectRoot "Saved\Releases\Win64_v4.0.0\Windows\AftertoneUE\Binaries\Win64\AftertoneUE-Win64-Shipping.exe"),
        (Join-Path $ProjectRoot "Saved\Releases\Win64_v3.4.0\Windows\AftertoneUE\Binaries\Win64\AftertoneUE-Win64-Shipping.exe")
    )
    foreach ($c in $Candidates) {
        if (Test-Path $c) { $ShippingExe = $c; break }
    }
}
if ([string]::IsNullOrWhiteSpace($ShippingExe) -or -not (Test-Path $ShippingExe)) {
    throw "Win64 Shipping executable not found. Pass -ShippingExe explicitly or run 02_build_and_stage_shipping.ps1 first."
}

$RunId = Get-Date -Format "yyyyMMdd_HHmmss"
$RunStartUtc = [DateTime]::UtcNow
if ([string]::IsNullOrWhiteSpace($OutDir)) {
    $OutDir = Join-Path $ProjectRoot "Saved\Win64QA\Run_$RunId"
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
    @{ Name = "v34_focus_and_winprep";   Map = "/Game/Maps/L_Act1_Wangchao" },
    @{ Name = "v40_i18n_en_audit";          Map = "/Game/Maps/L_Act1_Wangchao" },
    @{ Name = "v40_c2_audio_cinema_audit";  Map = "/Game/Maps/L_Act1_Wangchao"; NeedsAudio = $true },
    @{ Name = "v40_c3_character_hero_audit";Map = "/Game/Maps/L_Act1_Wangchao" },
    @{ Name = "v40_c4_gamepad_steam_audit"; Map = "/Game/Maps/L_Act1_Wangchao" },
    @{ Name = "v40_fix_rf17_and_lipsync";   Map = "/Game/Maps/L_Act1_Wangchao" },
    @{ Name = "v40_stitch_3fixes_audit";    Map = "/Game/Maps/L_Act1_Wangchao"; ResX = 1280; ResY = 720 }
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
        [int]$RunTimeoutSec,
        [int]$RunResX = 1600,
        [int]$RunResY = 900,
        [bool]$UseNoSound = $true
    )
    if (Test-Path $LogFile) {
        Remove-Item -Path $LogFile -Force
    }
    if (-not [string]::IsNullOrWhiteSpace($QaTxtPath) -and (Test-Path $QaTxtPath)) {
        Remove-Item -Path $QaTxtPath -Force
    }
    if (-not [string]::IsNullOrWhiteSpace($WtMetaJsonPath) -and (Test-Path $WtMetaJsonPath)) {
        Remove-Item -Path $WtMetaJsonPath -Force
    }

    $ArgList = @(
        $MapPath,
        "-ResX=$RunResX",
        "-ResY=$RunResY",
        "-Windowed",
        "-d3d12",
        "-unattended",
        "-nosplash"
    )
    if ($UseNoSound) {
        $ArgList += "-NoSound"
    }
    $ArgList += "-AbsLog=`"$LogFile`""
    $ArgList += $ExtraArgs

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

    # UE Shipping compiles out UE_LOG by default; distinguish explicitly between log_present=true vs skipped_no_shipping_log!
    $LogPresent = (Test-Path $LogFile) -and ((Get-Item $LogFile).Length -gt 0)
    $LogText = if ($LogPresent) { Get-Content -Path $LogFile -Raw -Encoding UTF8 } else { "" }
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
    $HasCrash = $LogPresent -and ($LogText.Contains("Fatal error:") -or $LogText.Contains("Assertion failed:") -or $LogText.Contains("Ensure condition failed:"))
    $HasVsmOverflow = $LogPresent -and (($LogText -match "Virtual Shadow Map.*overflow") -or ($LogText -match "VSM.*page pool.*overflow"))
    $MissingRequiredLog = [bool]$RequireLog -and (-not $LogPresent)
    $VsmChecked = if (-not $LogPresent) { "skipped_no_shipping_log" } elseif ($HasVsmOverflow) { "failed_overflow" } else { "checked_clean" }
    $EnsureChecked = if (-not $LogPresent) { "skipped_no_shipping_log" } elseif ($HasCrash) { "failed_crash_or_ensure" } else { "checked_clean" }
    $ExitCode = if ($TimedOut) { -1 } else { $Proc.ExitCode }

    $Ok = (-not $TimedOut) -and ($ExitCode -eq 0) -and $HasPass -and (-not $HasFail) -and (-not $HasCrash) -and (-not $HasVsmOverflow) -and (-not $MissingRequiredLog)

    $Reason = ""
    if (-not $Ok) {
        $Parts = @()
        if ($TimedOut) { $Parts += "TIMEOUT(${RunTimeoutSec}s)" }
        if ($ExitCode -ne 0) { $Parts += "EXIT=$ExitCode" }
        if (-not $HasPass) { $Parts += "MISSING_$ExpectedPassToken" }
        if ($HasFail) { $Parts += "FAIL_TOKEN" }
        if ($MissingRequiredLog) { $Parts += "MISSING_REQUIRED_LOG" }
        if ($HasCrash) { $Parts += "CRASH_OR_ENSURE" }
        if ($HasVsmOverflow) { $Parts += "VSM_OVERFLOW" }
        $Reason = $Parts -join "|"
    }

    $StatusTag = if ($Ok) { "PASS" } else { "FAIL" }
    $Color = if ($Ok) { "Green" } else { "Red" }
    Write-Host ("[{0}] {1,-38} ({2,5:N1}s) log={3} vsm={4} {5}" -f $StatusTag, $Label, $Sw.Elapsed.TotalSeconds, $LogPresent, $VsmChecked, $Reason) -ForegroundColor $Color

    return [PSCustomObject]@{
        Label          = $Label
        Passed         = $Ok
        ExitCode       = $ExitCode
        DurationSec    = [math]::Round($Sw.Elapsed.TotalSeconds, 1)
        log_present    = $LogPresent
        vsm_checked    = $VsmChecked
        ensure_checked = $EnsureChecked
        Reason         = $Reason
        LogFile        = $LogFile
    }
}

Write-Host "====================================================================="
Write-Host " AFTERTONE: WANGCHAO (v4.0) — Win64 Shipping QA & PSO Runner"
Write-Host " Executable  : $ShippingExe"
Write-Host " Output Dir  : $OutDir"
Write-Host " Collect PSO : $CollectPSO"
Write-Host "====================================================================="

$Results = New-Object System.Collections.Generic.List[object]

# 1. Run QA Scenarios sequentially (strictly 1 UE process at a time)
Write-Host ("`n--- Running {0} Win64 Shipping QA Scenarios ---" -f $ScenariosToRun.Count) -ForegroundColor Cyan
foreach ($sc in $ScenariosToRun) {
    $Name = $sc.Name
    $RunResX = if ($sc.ContainsKey("ResX")) { [int]$sc.ResX } else { 1600 }
    $RunResY = if ($sc.ContainsKey("ResY")) { [int]$sc.ResY } else { 900 }
    $UseNoSound = if ($sc.ContainsKey("NeedsAudio") -and [bool]$sc.NeedsAudio) { $false } else { $true }
    $ShotPath = Join-Path $ShotsDir "${Name}.png"
    $LogPath = Join-Path $LogsDir "qa_${Name}.log"
    $Res = Invoke-SerializedUeRun `
        -Label "QA:$Name" `
        -MapPath $sc.Map `
        -ExtraArgs @("-QAScenario=$Name", "-QAShot=`"$ShotPath`"") `
        -LogFile $LogPath `
        -ExpectedPassToken "[QA_PASS] scenario=$Name shipping=1" `
        -QaTxtPath "$ShotPath.qa.txt" `
        -RunTimeoutSec $TimeoutSec `
        -RunResX $RunResX `
        -RunResY $RunResY `
        -UseNoSound $UseNoSound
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

# 3. Collect and strictly expand DX12 PSO caches produced by THIS run only
$CollectedPsoCount = 0
$ExpandedPsoPath = ""
$PsoPipelineFailed = $false
$PsoFailReason = ""
if ($CollectPSO) {
    Write-Host "`n--- Harvesting Fresh DX12 PSO Caches (.rec.upipelinecache) for Run $RunId ---" -ForegroundColor Cyan
    $PsoDestRoot = Join-Path $ProjectRoot "Build\Windows\PipelineCaches"
    $PsoCollectedDir = Join-Path $PsoDestRoot "Collected_$RunId"
    if (Test-Path $PsoCollectedDir) {
        Remove-Item -Path $PsoCollectedDir -Recurse -Force
    }
    New-Item -ItemType Directory -Force -Path $PsoCollectedDir | Out-Null

    $ExeDir = Split-Path -Parent $ShippingExe
    $StagedProjectSaved = Join-Path (Resolve-Path (Join-Path $ExeDir "..\..")).Path "Saved"
    $LocalAppSaved = Join-Path $env:LOCALAPPDATA "AftertoneUE\Saved"

    $SearchRoots = @($StagedProjectSaved, $LocalAppSaved) | Where-Object { Test-Path $_ }
    $FoundRecs = New-Object System.Collections.Generic.List[string]
    $RecIdx = 0
    foreach ($sr in $SearchRoots) {
        # Strictly filter to recordings generated during THIS invocation (>= $RunStartUtc) to prevent stale historical PSO reuse
        $Files = @(
            Get-ChildItem -Path $sr -Filter "*.rec.upipelinecache" -Recurse -File -ErrorAction SilentlyContinue |
            Where-Object { $_.LastWriteTimeUtc -ge $RunStartUtc -and $_.Length -gt 0 }
        )
        foreach ($f in $Files) {
            $RecIdx++
            $TargetName = "{0:D3}_{1}" -f $RecIdx, $f.Name
            Copy-Item -Path $f.FullName -Destination (Join-Path $PsoCollectedDir $TargetName) -Force
            $FoundRecs.Add($f.FullName)
        }
    }
    $CollectedPsoCount = $FoundRecs.Count
    if ($CollectedPsoCount -eq 0) {
        $PsoPipelineFailed = $true
        $PsoFailReason = "no_fresh_rec_upipelinecache_collected"
        Write-Host ("[FAIL] -CollectPSO enabled but 0 fresh .rec.upipelinecache files were written since {0:o}" -f $RunStartUtc) -ForegroundColor Red
    } else {
        Write-Host ("[INFO] Collected {0} fresh .rec.upipelinecache file(s) into {1}" -f $CollectedPsoCount, $PsoCollectedDir) -ForegroundColor Green

        # Expand into Build\Windows\PipelineCaches\AftertoneUE_PCD3D_SM6.spc (UE 5.8 ShaderPipelineCacheToolsCommandlet.cpp:1112 requires .spc!)
        # UE 5.8 ShaderLibraryCooking.cpp:590 writes *.shk to Saved\Cooked\Windows\AftertoneUE\Metadata\PipelineCaches when NeedsShaderStableKeys=true.
        $EditorCmd = Join-Path $UeRoot "Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
        $CookMetaRoot = Join-Path $ProjectRoot "Saved\Cooked\Windows\AftertoneUE\Metadata"
        $ShkDir = Join-Path $CookMetaRoot "PipelineCaches"
        $ShkFiles = @(Get-ChildItem -Path $ShkDir -Filter "*.shk" -File -ErrorAction SilentlyContinue)
        if ($ShkFiles.Count -eq 0 -and (Test-Path $CookMetaRoot)) {
            $ShkFiles = @(Get-ChildItem -Path $CookMetaRoot -Filter "*.shk" -Recurse -File -ErrorAction SilentlyContinue)
            if ($ShkFiles.Count -gt 0) {
                $ShkDir = $ShkFiles[0].DirectoryName
            }
        }
        if (-not (Test-Path $EditorCmd)) {
            $PsoPipelineFailed = $true
            $PsoFailReason = "missing_UnrealEditor_Cmd_exe"
            Write-Host ("[FAIL] Missing UnrealEditor-Cmd.exe at {0}; cannot expand PSO cache." -f $EditorCmd) -ForegroundColor Red
        } elseif ($ShkFiles.Count -eq 0) {
            $PsoPipelineFailed = $true
            $PsoFailReason = "missing_cooked_shk_files"
            Write-Host "[FAIL] No cooked *.shk stable shader key files found under Saved\Cooked\Windows\AftertoneUE\Metadata\PipelineCaches; verify NeedsShaderStableKeys=true and re-cook." -ForegroundColor Red
        } else {
            $SpcOut = Join-Path $PsoDestRoot "AftertoneUE_PCD3D_SM6.spc"
            if (Test-Path $SpcOut) {
                Remove-Item -Path $SpcOut -Force
            }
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
            if ($ExpandExit -eq 0 -and (Test-Path $SpcOut) -and ((Get-Item $SpcOut).Length -gt 0)) {
                $ExpandedPsoPath = $SpcOut
                Write-Host ("[PASS] Expanded bundled DX12 PSO stable cache (.spc): {0} ({1} bytes)" -f $SpcOut, (Get-Item $SpcOut).Length) -ForegroundColor Green
                Write-Host "[INFO] Re-run 02_build_and_stage_shipping.ps1 so UE 5.8 Cook compiles .spc + .shk into staged Content\PipelineCaches\Windows\AftertoneUE_PCD3D_SM6.stable.upipelinecache." -ForegroundColor Yellow
            } else {
                $PsoPipelineFailed = $true
                $PsoFailReason = "expand_failed_exit_$ExpandExit"
                Write-Host ("[FAIL] ShaderPipelineCacheTools expand failed (exit={0}) or produced empty {1}" -f $ExpandExit, $SpcOut) -ForegroundColor Red
            }
        }
    }
}

# 4. Write Summary JSON & Markdown
$PassTotal = @($Results | Where-Object { $_.Passed }).Count
$FailTotal = @($Results | Where-Object { -not $_.Passed }).Count
$PsoStatus = if (-not $CollectPSO) { "not_requested" } elseif ($PsoPipelineFailed) { "failed:$PsoFailReason" } else { "passed" }

$SummaryObj = [PSCustomObject]@{
    Timestamp         = (Get-Date -Format "o")
    RunId             = $RunId
    ShippingExe       = $ShippingExe
    TotalRuns         = $Results.Count
    Passed            = $PassTotal
    Failed            = $FailTotal
    RequireLog        = [bool]$RequireLog
    CollectPSO        = [bool]$CollectPSO
    PsoStatus         = $PsoStatus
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
    "- PSO Pipeline: **$PsoStatus** (Fresh Collected: $CollectedPsoCount | Expanded: ``$ExpandedPsoPath``)",
    "",
    "| Run | Status | Duration (s) | Log Present | VSM Check | Ensure Check | Reason |",
    "|---|---|---:|---|---|---|---|"
)
foreach ($r in $Results) {
    $St = if ($r.Passed) { "PASS" } else { "FAIL" }
    $MdLines += "| $($r.Label) | $St | $($r.DurationSec) | $($r.log_present) | $($r.vsm_checked) | $($r.ensure_checked) | $($r.Reason) |"
}
$MdOut = Join-Path $OutDir "win64_qa_summary.md"
$MdLines -join "`r`n" | Set-Content -Path $MdOut -Encoding UTF8

Write-Host "`n====================================================================="
Write-Host (" Win64 QA Summary: {0}/{1} PASS | Failed={2} | PSO={3}" -f $PassTotal, $Results.Count, $FailTotal, $PsoStatus)
Write-Host (" Reports: {0} , {1}" -f $JsonOut, $MdOut)
Write-Host "====================================================================="

if ($FailTotal -gt 0 -or $PsoPipelineFailed) {
    exit 1
}
exit 0
