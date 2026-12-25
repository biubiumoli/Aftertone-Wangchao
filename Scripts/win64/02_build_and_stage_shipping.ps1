<#
.SYNOPSIS
    AFTERTONE: WANGCHAO (v4.0) — Win64 Shipping Build, Cook, Stage & Package Script.
.DESCRIPTION
    Runs preflight check, invokes UE 5.8 RunUAT.bat BuildCookRun for Win64 Shipping
    with pak + IoStore, audits staged fonts/movies/plugins, and writes a release ZIP
    with SHA-256 checksum.
#>
[CmdletBinding()]
param(
    [string]$UeRoot = "C:\Program Files\Epic Games\UE_5.8",
    [string]$ProjectRoot = "",
    [string]$ArchiveDir = "",
    [string]$Version = "4.0.0",
    [switch]$CleanCook,
    [switch]$SkipPreflight,
    [switch]$SkipZip,
    [bool]$UseIoStore = $true
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

if ([string]::IsNullOrWhiteSpace($ProjectRoot)) {
    $ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
} else {
    $ProjectRoot = (Resolve-Path $ProjectRoot).Path
}
if ([string]::IsNullOrWhiteSpace($ArchiveDir)) {
    $ArchiveDir = Join-Path $ProjectRoot "Saved\Releases\Win64_v$Version"
}

$UprojectPath = Join-Path $ProjectRoot "AftertoneUE.uproject"
$RunUat = Join-Path $UeRoot "Engine\Build\BatchFiles\RunUAT.bat"
$LogDir = Join-Path $ProjectRoot "Saved\Logs\Win64Build"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
New-Item -ItemType Directory -Force -Path $ArchiveDir | Out-Null

# 1. Preflight check
if (-not $SkipPreflight) {
    $PreflightScript = Join-Path $PSScriptRoot "01_preflight_check.ps1"
    Write-Host "[STEP 1/4] Running Win64 preflight check..." -ForegroundColor Cyan
    & $PreflightScript -UeRoot $UeRoot -ProjectRoot $ProjectRoot
    if ($LASTEXITCODE -ne 0) {
        throw "Preflight check failed with exit code $LASTEXITCODE. Fix reported [FAIL] items first."
    }
}

# 2. Check bundled PSO stable cache (.spc / .stablepc.csv*) presence (consumed by UE 5.8 Cook -> Content/PipelineCaches/Windows/*.stable.upipelinecache)
$PsoDir = Join-Path $ProjectRoot "Build\Windows\PipelineCaches"
$BundledPso = @(
    Get-ChildItem -Path $PsoDir -File -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -like "*.spc" -or $_.Name -like "*.stablepc.csv*" }
)
if ($BundledPso.Count -gt 0) {
    Write-Host ("[INFO] Found {0} bundled Win64 PSO source cache(s) (.spc/.stablepc.csv) under {1}" -f $BundledPso.Count, $PsoDir) -ForegroundColor Green
} else {
    Write-Host "[INFO] No bundled Win64 .spc PSO cache yet. After first build, run 03_run_win64_qa_and_pso.ps1 -CollectPSO then re-run this script." -ForegroundColor Yellow
}

# 3. RunUAT BuildCookRun (Note: intentionally omit -SkipCookingEditorContent due to UE 5.8 Landmass cook dependency)
$UatArgs = @(
    "BuildCookRun",
    "-project=$UprojectPath",
    "-noP4",
    "-platform=Win64",
    "-clientconfig=Shipping",
    "-serverconfig=Shipping",
    "-cook",
    "-build",
    "-stage",
    "-package",
    "-pak",
    "-compressed",
    "-nodebuginfo",
    "-unattended",
    "-utf8output",
    "-archive",
    "-archivedirectory=$ArchiveDir"
)
if ($UseIoStore) {
    $UatArgs += "-iostore"
}
if ($CleanCook) {
    $UatArgs += "-clean"
}

$Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$BuildLog = Join-Path $LogDir "win64_shipping_build_$Timestamp.log"

Write-Host "[STEP 2/4] Launching RunUAT.bat BuildCookRun (Win64 Shipping)..." -ForegroundColor Cyan
Write-Host ("  Command: `"{0}`" {1}" -f $RunUat, ($UatArgs -join " "))
Write-Host ("  Log    : {0}" -f $BuildLog)

$Stopwatch = [System.Diagnostics.Stopwatch]::StartNew()
# PowerShell 5.1 treats native stderr lines as terminating errors when $ErrorActionPreference="Stop" + 2>&1;
# temporarily switch to Continue around RunUAT.bat and rely strictly on $LASTEXITCODE.
$PrevEap = $ErrorActionPreference
try {
    $ErrorActionPreference = "Continue"
    & $RunUat @UatArgs 2>&1 | Tee-Object -FilePath $BuildLog
    $UatExit = $LASTEXITCODE
} finally {
    $ErrorActionPreference = $PrevEap
}
$Stopwatch.Stop()

if ($UatExit -ne 0) {
    throw "RunUAT BuildCookRun failed (exit=$UatExit) after $([math]::Round($Stopwatch.Elapsed.TotalMinutes, 1)) min. Inspect: $BuildLog"
}
Write-Host ("[PASS] BuildCookRun succeeded in {0:N1} min" -f $Stopwatch.Elapsed.TotalMinutes) -ForegroundColor Green

# 4. Post-stage verification (binaries, fonts whitelist, movies, editor plugin exclusion)
Write-Host "[STEP 3/4] Auditing staged Win64 Shipping package..." -ForegroundColor Cyan
$WindowsRoot = Join-Path $ArchiveDir "Windows"
$BootstrapExe = Join-Path $WindowsRoot "AftertoneUE.exe"
$ShippingExe = Join-Path $WindowsRoot "AftertoneUE\Binaries\Win64\AftertoneUE-Win64-Shipping.exe"

if (-not (Test-Path $BootstrapExe) -or -not (Test-Path $ShippingExe)) {
    throw "Missing staged Win64 executables under $WindowsRoot"
}

# Audit staged Fonts whitelist
$StagedFontsDir = Join-Path $WindowsRoot "AftertoneUE\Content\Fonts"
$ExpectedFonts = @(
    "AftertoneCJK.ttf",
    "JetBrainsMono-Regular.ttf",
    "JetBrainsMono-SemiBold.ttf",
    "SourceHanSansSC-Bold.otf",
    "SourceHanSansSC-Regular.otf"
)
if (-not (Test-Path $StagedFontsDir)) {
    throw "Staged Fonts directory missing: $StagedFontsDir"
}
$StagedFonts = @(Get-ChildItem -Path $StagedFontsDir -File | Select-Object -ExpandProperty Name | Sort-Object)
$MissingFonts = @($ExpectedFonts | Where-Object { $StagedFonts -notcontains $_ })
$ExtraFonts = @($StagedFonts | Where-Object { $ExpectedFonts -notcontains $_ })
if ($MissingFonts.Count -gt 0 -or $ExtraFonts.Count -gt 0) {
    throw ("Staged Fonts whitelist mismatch! Missing=[" + ($MissingFonts -join ",") + "] Extra=[" + ($ExtraFonts -join ",") + "]")
}
Write-Host "[PASS] Staged Fonts whitelist verified (5/5 exact match)" -ForegroundColor Green

# Audit staged Movies
$StagedMoviesDir = Join-Path $WindowsRoot "AftertoneUE\Content\Movies"
$ExpectedMovies = @(
    "intro.mp4", "allhands.mp4", "ferrynursery.mp4", "ferrywell.mp4",
    "lifeline.mp4", "nursery.mp4", "public.mp4", "redacted.mp4"
)
$MissingMovies = @($ExpectedMovies | Where-Object { -not (Test-Path (Join-Path $StagedMoviesDir $_)) })
if ($MissingMovies.Count -gt 0) {
    throw ("Missing staged MP4 files: " + ($MissingMovies -join ", "))
}
Write-Host "[PASS] Staged Movies verified (8/8 MP4 files present)" -ForegroundColor Green

# Audit staged Localization files (v4.0 bilingual i18n + dynamic cinema subtitles)
$StagedLocDir = Join-Path $WindowsRoot "AftertoneUE\Content\Localization"
$ExpectedLoc = @("en.json", "cinema_subtitles.json")
$MissingLoc = @($ExpectedLoc | Where-Object { -not (Test-Path (Join-Path $StagedLocDir $_)) })
if ($MissingLoc.Count -gt 0) {
    throw ("Missing staged Localization files: " + ($MissingLoc -join ", "))
}
Write-Host "[PASS] Staged Localization verified (2/2 JSON manifests present)" -ForegroundColor Green

# Audit staged manifest for excluded editor plugins
$StagedManifest = Join-Path $ProjectRoot "Saved\StagedBuilds\Windows\Manifest_UFSFiles_Win64.txt"
if (Test-Path $StagedManifest) {
    $ManifestText = Get-Content -Path $StagedManifest -Raw -Encoding UTF8
    if ($null -eq $ManifestText) { $ManifestText = "" }
    $DisallowedPatterns = @("MetaHuman.uplugin", "GeometryScripting.uplugin", "MovieRenderPipeline.uplugin", "Fab.uplugin")
    $FoundDisallowed = @($DisallowedPatterns | Where-Object { $ManifestText.Contains($_) })
    if ($FoundDisallowed.Count -gt 0) {
        Write-Host ("[WARN] Staged manifest still references editor plugin descriptor(s): " + ($FoundDisallowed -join ", ")) -ForegroundColor Yellow
    } else {
        Write-Host "[PASS] Staged manifest confirms editor-only plugins excluded" -ForegroundColor Green
    }
}

$TotalBytes = (Get-ChildItem -Path $WindowsRoot -Recurse -File | Measure-Object -Property Length -Sum).Sum
$TotalGB = [math]::Round($TotalBytes / 1GB, 2)
Write-Host ("[INFO] Staged Win64 Shipping footprint: {0} GB ({1})" -f $TotalGB, $WindowsRoot) -ForegroundColor Cyan

# 5. Create Release ZIP (ZIP64-safe for >2 GB UE Shipping packages!) + SHA-256 checksum
if (-not $SkipZip) {
    Write-Host "[STEP 4/4] Archiving Win64 Shipping release ZIP (ZIP64-capable)..." -ForegroundColor Cyan
    $ZipName = "Aftertone_v${Version}_Win64_Shipping.zip"
    $ZipPath = Join-Path $ArchiveDir $ZipName
    if (Test-Path $ZipPath) {
        Remove-Item -Path $ZipPath -Force
    }
    $TarCmd = Get-Command "tar.exe" -ErrorAction SilentlyContinue
    $SevenZipCmd = Get-Command "7z.exe" -ErrorAction SilentlyContinue
    if ($null -ne $TarCmd) {
        # Windows 10/11 built-in bsdtar supports ZIP64 (>2 GB single .ucas/.pak entries)
        & $TarCmd.Source -a -c -f $ZipPath -C $WindowsRoot .
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path $ZipPath)) {
            throw "tar.exe ZIP64 archive failed with exit code $LASTEXITCODE"
        }
    } elseif ($null -ne $SevenZipCmd) {
        # 7-Zip natively supports ZIP64 archives >2 GB
        & $SevenZipCmd.Source a -tzip -mx=5 $ZipPath (Join-Path $WindowsRoot "*") | Out-Null
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path $ZipPath)) {
            throw "7z.exe ZIP64 archive failed with exit code $LASTEXITCODE"
        }
    } else {
        throw "Neither tar.exe (Windows 10/11 built-in) nor 7z.exe was found on PATH. Do not use Compress-Archive for >2 GB UE Shipping packages; install 7-Zip or ensure System32\tar.exe is available."
    }
    $Hash = (Get-FileHash -Path $ZipPath -Algorithm SHA256).Hash
    $ShaPath = "$ZipPath.sha256"
    "$Hash  $ZipName" | Set-Content -Path $ShaPath -Encoding ASCII
    $ZipGB = [math]::Round((Get-Item $ZipPath).Length / 1GB, 2)
    Write-Host ("[PASS] Release archive ready: {0} ({1} GB)" -f $ZipPath, $ZipGB) -ForegroundColor Green
    Write-Host ("[PASS] SHA-256: {0}" -f $Hash) -ForegroundColor Green
} else {
    Write-Host "[STEP 4/4] Skipped ZIP archive (-SkipZip)." -ForegroundColor Yellow
}

Write-Host "====================================================================="
Write-Host " Win64 Shipping Build & Stage COMPLETE."
Write-Host " Next step: .\Scripts\win64\03_run_win64_qa_and_pso.ps1 -ShippingExe `"$ShippingExe`" -CollectPSO"
Write-Host "====================================================================="
exit 0
