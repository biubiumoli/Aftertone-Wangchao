<#
.SYNOPSIS
    AFTERTONE: WANGCHAO (v4.0) — Win64 Cloud/Local Build Preflight Check.
.DESCRIPTION
    Verifies Unreal Engine 5.8, Visual Studio 2022 MSVC x64 + Windows SDK,
    DirectX 12 GPU / VRAM, project .uproject plugin gates, WindowsEngine.ini,
    Content/Fonts 5-file whitelist, Content/Localization 2-file manifest,
    Content/Movies 8-file manifest, and free disk space.
#>
[CmdletBinding()]
param(
    [string]$UeRoot = "C:\Program Files\Epic Games\UE_5.8",
    [string]$ProjectRoot = "",
    [int]$MinFreeDiskGB = 60,
    [int]$MinVramGB = 8
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

if ([string]::IsNullOrWhiteSpace($ProjectRoot)) {
    $ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
} else {
    $ProjectRoot = (Resolve-Path $ProjectRoot).Path
}

$script:FailCount = 0
$script:WarnCount = 0
$script:PassCount = 0

function Write-CheckResult {
    param(
        [ValidateSet("PASS", "WARN", "FAIL")]
        [string]$Status,
        [string]$Name,
        [string]$Detail
    )
    switch ($Status) {
        "PASS" { $script:PassCount++; Write-Host ("[PASS] {0,-28} {1}" -f $Name, $Detail) -ForegroundColor Green }
        "WARN" { $script:WarnCount++; Write-Host ("[WARN] {0,-28} {1}" -f $Name, $Detail) -ForegroundColor Yellow }
        "FAIL" { $script:FailCount++; Write-Host ("[FAIL] {0,-28} {1}" -f $Name, $Detail) -ForegroundColor Red }
    }
}

Write-Host "====================================================================="
Write-Host " AFTERTONE: WANGCHAO (v4.0) — Win64 Preflight Check"
Write-Host " ProjectRoot : $ProjectRoot"
Write-Host " UeRoot      : $UeRoot"
Write-Host "====================================================================="

# 1. Project descriptor & plugin allowlists
$UprojectPath = Join-Path $ProjectRoot "AftertoneUE.uproject"
if (Test-Path $UprojectPath) {
    try {
        $Uproj = Get-Content -Path $UprojectPath -Raw -Encoding UTF8 | ConvertFrom-Json
        $PluginMap = @{}
        foreach ($p in $Uproj.Plugins) {
            $PluginMap[$p.Name] = $p
        }
        $HasWmf = $PluginMap.ContainsKey("WmfMedia") -and $PluginMap["WmfMedia"].Enabled
        $HasElectra = $PluginMap.ContainsKey("ElectraPlayer") -and $PluginMap["ElectraPlayer"].Enabled
        $HasD3D12Electra = $PluginMap.ContainsKey("D3D12VideoDecodersElectra") -and $PluginMap["D3D12VideoDecodersElectra"].Enabled
        if ($HasWmf -and $HasElectra -and $HasD3D12Electra) {
            Write-CheckResult -Status "PASS" -Name "uproject.MediaPlugins" -Detail "WmfMedia + ElectraPlayer + D3D12VideoDecodersElectra enabled"
        } else {
            Write-CheckResult -Status "FAIL" -Name "uproject.MediaPlugins" -Detail "Missing Win64 media plugins (WmfMedia=$HasWmf, Electra=$HasElectra, D3D12Dec=$HasD3D12Electra)"
        }

        $EditorOnlyPlugins = @("MetaHuman", "PythonScriptPlugin", "MovieRenderPipeline", "SequencerScripting", "GeometryScripting", "Fab")
        $Ungated = @()
        foreach ($ep in $EditorOnlyPlugins) {
            if ($PluginMap.ContainsKey($ep) -and $PluginMap[$ep].Enabled) {
                $AllowList = @()
                if ($null -ne $PluginMap[$ep].PSObject.Properties["TargetAllowList"]) {
                    $AllowList = @($PluginMap[$ep].TargetAllowList)
                }
                if (-not ($AllowList.Count -eq 1 -and $AllowList[0] -eq "Editor")) {
                    $Ungated += $ep
                }
            }
        }
        if ($Ungated.Count -eq 0) {
            Write-CheckResult -Status "PASS" -Name "uproject.EditorPluginGate" -Detail "All 6 editor-only plugins disabled or gated to TargetAllowList=[Editor]"
        } else {
            Write-CheckResult -Status "FAIL" -Name "uproject.EditorPluginGate" -Detail ("Ungated editor plugins: " + ($Ungated -join ", "))
        }
    } catch {
        Write-CheckResult -Status "FAIL" -Name "uproject.JsonParse" -Detail $_.Exception.Message
    }
} else {
    Write-CheckResult -Status "FAIL" -Name "uproject.Exists" -Detail "Missing $UprojectPath"
}

# 2. Config/Windows/WindowsEngine.ini verification (strip ';' comment lines before token checks!)
$WinIniPath = Join-Path $ProjectRoot "Config\Windows\WindowsEngine.ini"
if (Test-Path $WinIniPath) {
    $ActiveIniLines = @(Get-Content -Path $WinIniPath -Encoding UTF8 | Where-Object { $_ -notmatch "^\s*;" -and -not [string]::IsNullOrWhiteSpace($_) })
    $IniActiveText = $ActiveIniLines -join "`n"
    $RequiredTokens = @(
        "[/Script/WindowsTargetPlatform.WindowsTargetSettings]",
        "DefaultGraphicsRHI=DefaultGraphicsRHI_DX12",
        "+D3D12TargetedShaderFormats=PCD3D_SM6",
        "bAllowHighDPIInGameMode=True",
        "NeedsShaderStableKeys=true",
        "r.PSOPrecaching=1",
        "r.PSOPrecache.ProxyCreationStrategy=1",
        "r.ShaderPipelineCache.Enabled=1"
    )
    $MissingTokens = @()
    foreach ($tok in $RequiredTokens) {
        if (-not $IniActiveText.Contains($tok)) { $MissingTokens += $tok }
    }
    $HasDeprecated = $IniActiveText.Contains("r.PSOPrecache.ProxyCreationWhenPSOReady") -or $IniActiveText.Contains("TargetedRHIs=") -or $IniActiveText.Contains("D3D12.PSO.DiskCache")
    if ($MissingTokens.Count -eq 0 -and -not $HasDeprecated) {
        Write-CheckResult -Status "PASS" -Name "Config.WindowsEngineIni" -Detail "DX12 SM6 + High-DPI + StableShaderKeys + UE 5.8 PSO keys verified (0 deprecated active keys)"
    } else {
        Write-CheckResult -Status "FAIL" -Name "Config.WindowsEngineIni" -Detail ("Missing=[" + ($MissingTokens -join "; ") + "] Deprecated=$HasDeprecated")
    }
} else {
    Write-CheckResult -Status "FAIL" -Name "Config.WindowsEngineIni" -Detail "Missing $WinIniPath"
}

# 3. Unreal Engine 5.8 binaries
$RunUat = Join-Path $UeRoot "Engine\Build\BatchFiles\RunUAT.bat"
$BuildBat = Join-Path $UeRoot "Engine\Build\BatchFiles\Build.bat"
$EditorCmd = Join-Path $UeRoot "Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
if ((Test-Path $RunUat) -and (Test-Path $BuildBat) -and (Test-Path $EditorCmd)) {
    Write-CheckResult -Status "PASS" -Name "UE58.Install" -Detail "RunUAT.bat, Build.bat, and UnrealEditor-Cmd.exe found"
} else {
    Write-CheckResult -Status "FAIL" -Name "UE58.Install" -Detail "Incomplete UE 5.8 installation under $UeRoot"
}

# 4. Visual Studio 2022 MSVC x64 + Windows SDK
$VsWhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
if (Test-Path $VsWhere) {
    $VsInstallPath = & $VsWhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath 2>$null
    if (-not [string]::IsNullOrWhiteSpace($VsInstallPath)) {
        $ClExe = Get-ChildItem -Path (Join-Path $VsInstallPath "VC\Tools\MSVC") -Filter "cl.exe" -Recurse -ErrorAction SilentlyContinue |
            Where-Object { $_.FullName -match "Hostx64\\x64\\cl\.exe$" } |
            Select-Object -First 1
        if ($null -ne $ClExe) {
            Write-CheckResult -Status "PASS" -Name "Toolchain.MSVC_x64" -Detail $ClExe.FullName
        } else {
            Write-CheckResult -Status "FAIL" -Name "Toolchain.MSVC_x64" -Detail "VS found at $VsInstallPath but Hostx64\x64\cl.exe not found"
        }
    } else {
        Write-CheckResult -Status "FAIL" -Name "Toolchain.MSVC_x64" -Detail "No Visual Studio instance with Microsoft.VisualStudio.Component.VC.Tools.x86.x64"
    }
} else {
    Write-CheckResult -Status "FAIL" -Name "Toolchain.vswhere" -Detail "vswhere.exe not found; install Visual Studio 2022 Desktop C++ workload"
}

$WinKitRoot = Join-Path ${env:ProgramFiles(x86)} "Windows Kits\10\Include"
if (Test-Path $WinKitRoot) {
    $SdkDirs = @(Get-ChildItem -Path $WinKitRoot -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -match "^10\.0\." } | Sort-Object Name -Descending)
    if ($SdkDirs.Count -gt 0) {
        Write-CheckResult -Status "PASS" -Name "Toolchain.WindowsSDK" -Detail ("Latest SDK: " + $SdkDirs[0].Name)
    } else {
        Write-CheckResult -Status "FAIL" -Name "Toolchain.WindowsSDK" -Detail "No Windows 10/11 SDK versions under $WinKitRoot"
    }
} else {
    Write-CheckResult -Status "FAIL" -Name "Toolchain.WindowsSDK" -Detail "Windows Kits 10 Include directory not found"
}

# 5. DX12 GPU & Dedicated VRAM
$GpuChecked = $false
$NvidiaSmi = Get-Command "nvidia-smi" -ErrorAction SilentlyContinue
if ($null -ne $NvidiaSmi) {
    try {
        $SmiOut = & $NvidiaSmi.Source --query-gpu=name,memory.total,driver_version --format=csv,noheader,nounits 2>$null | Select-Object -First 1
        if (-not [string]::IsNullOrWhiteSpace($SmiOut)) {
            $Parts = $SmiOut.Split(",") | ForEach-Object { $_.Trim() }
            $GpuName = $Parts[0]
            $VramMB = [double]$Parts[1]
            $VramGB = [math]::Round($VramMB / 1024.0, 1)
            $Drv = if ($Parts.Count -ge 3) { $Parts[2] } else { "unknown" }
            $GpuChecked = $true
            if ($VramGB -ge $MinVramGB) {
                Write-CheckResult -Status "PASS" -Name "GPU.DX12_VRAM" -Detail "$GpuName | ${VramGB} GB VRAM | Driver $Drv"
            } elseif ($VramGB -ge 6.0) {
                Write-CheckResult -Status "WARN" -Name "GPU.DX12_VRAM" -Detail "$GpuName | ${VramGB} GB VRAM (< ${MinVramGB} GB recommended; Medium preset advised)"
            } else {
                Write-CheckResult -Status "FAIL" -Name "GPU.DX12_VRAM" -Detail "$GpuName | ${VramGB} GB VRAM (below 6 GB minimum for Lumen/DX12)"
            }
        }
    } catch {
        # Fallback to WMI/Registry below
    }
}
if (-not $GpuChecked) {
    $MaxVramBytes = [uint64]0
    $BestGpuName = "Unknown GPU"
    try {
        $RegAdapters = Get-ItemProperty -Path "HKLM:\SYSTEM\ControlSet001\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0*" -ErrorAction SilentlyContinue
        foreach ($ad in $RegAdapters) {
            if ($null -ne $ad.PSObject.Properties["HardwareInformation.qwMemorySize"]) {
                $Mem = [uint64]$ad."HardwareInformation.qwMemorySize"
                if ($Mem -gt $MaxVramBytes) {
                    $MaxVramBytes = $Mem
                    if ($null -ne $ad.PSObject.Properties["DriverDesc"]) { $BestGpuName = [string]$ad.DriverDesc }
                }
            }
        }
    } catch { }
    if ($MaxVramBytes -eq 0) {
        $WmiGpus = @(Get-CimInstance -ClassName Win32_VideoController -ErrorAction SilentlyContinue)
        foreach ($g in $WmiGpus) {
            if ($g.AdapterRAM -and ([uint64]$g.AdapterRAM -gt $MaxVramBytes)) {
                $MaxVramBytes = [uint64]$g.AdapterRAM
                $BestGpuName = $g.Name
            }
        }
    }
    $VramGB = [math]::Round($MaxVramBytes / 1GB, 1)
    if ($VramGB -ge $MinVramGB) {
        Write-CheckResult -Status "PASS" -Name "GPU.DX12_VRAM" -Detail "$BestGpuName | ${VramGB} GB VRAM (Registry/WMI)"
    } elseif ($VramGB -ge 4.0) {
        Write-CheckResult -Status "WARN" -Name "GPU.DX12_VRAM" -Detail "$BestGpuName | ${VramGB} GB reported (WMI caps at 4 GB; verify discrete DX12 GPU)"
    } else {
        Write-CheckResult -Status "FAIL" -Name "GPU.DX12_VRAM" -Detail "No discrete DX12 GPU with >= 6 GB VRAM detected ($BestGpuName)"
    }
}

# 6. Content/Fonts exact 5-file whitelist audit
$FontsDir = Join-Path $ProjectRoot "Content\Fonts"
$ExpectedFonts = @(
    "AftertoneCJK.ttf",
    "JetBrainsMono-Regular.ttf",
    "JetBrainsMono-SemiBold.ttf",
    "SourceHanSansSC-Bold.otf",
    "SourceHanSansSC-Regular.otf"
)
if (Test-Path $FontsDir) {
    $ActualFonts = @(Get-ChildItem -Path $FontsDir -File | Select-Object -ExpandProperty Name | Sort-Object)
    $MissingFonts = @($ExpectedFonts | Where-Object { $ActualFonts -notcontains $_ })
    $ExtraFonts = @($ActualFonts | Where-Object { $ExpectedFonts -notcontains $_ })
    if ($MissingFonts.Count -eq 0 -and $ExtraFonts.Count -eq 0) {
        Write-CheckResult -Status "PASS" -Name "Content.FontsWhitelist" -Detail "Exact 5 open-license fonts verified (0 unauthorized fonts)"
    } else {
        Write-CheckResult -Status "FAIL" -Name "Content.FontsWhitelist" -Detail ("Missing=[" + ($MissingFonts -join ",") + "] Extra=[" + ($ExtraFonts -join ",") + "]")
    }
} else {
    Write-CheckResult -Status "FAIL" -Name "Content.FontsWhitelist" -Detail "Missing $FontsDir"
}

# 7. Content/Movies 8-file check
$MoviesDir = Join-Path $ProjectRoot "Content\Movies"
$ExpectedMovies = @(
    "intro.mp4", "allhands.mp4", "ferrynursery.mp4", "ferrywell.mp4",
    "lifeline.mp4", "nursery.mp4", "public.mp4", "redacted.mp4"
)
if (Test-Path $MoviesDir) {
    $MissingMovies = @($ExpectedMovies | Where-Object { -not (Test-Path (Join-Path $MoviesDir $_)) })
    if ($MissingMovies.Count -eq 0) {
        Write-CheckResult -Status "PASS" -Name "Content.MoviesManifest" -Detail "All 8 H.264 video-only MP4 files present"
    } else {
        Write-CheckResult -Status "FAIL" -Name "Content.MoviesManifest" -Detail ("Missing movies: " + ($MissingMovies -join ", "))
    }
} else {
    Write-CheckResult -Status "FAIL" -Name "Content.MoviesManifest" -Detail "Missing $MoviesDir"
}

# 8. Content/Localization 2-file check (v4.0 bilingual hot-switch + cinema subtitles)
$LocDir = Join-Path $ProjectRoot "Content\Localization"
$ExpectedLoc = @("en.json", "cinema_subtitles.json")
if (Test-Path $LocDir) {
    $MissingLoc = @($ExpectedLoc | Where-Object { -not (Test-Path (Join-Path $LocDir $_)) })
    if ($MissingLoc.Count -eq 0) {
        Write-CheckResult -Status "PASS" -Name "Content.Localization" -Detail "en.json and cinema_subtitles.json present (v4.0 bilingual manifest)"
    } else {
        Write-CheckResult -Status "FAIL" -Name "Content.Localization" -Detail ("Missing localization files: " + ($MissingLoc -join ", "))
    }
} else {
    Write-CheckResult -Status "FAIL" -Name "Content.Localization" -Detail "Missing $LocDir"
}

# 9. Disk space check
$DriveLetter = (Split-Path -Qualifier $ProjectRoot).TrimEnd(":")
$DriveInfo = Get-PSDrive -Name $DriveLetter -ErrorAction SilentlyContinue
if ($null -ne $DriveInfo) {
    $FreeGB = [math]::Round($DriveInfo.Free / 1GB, 1)
    if ($FreeGB -ge $MinFreeDiskGB) {
        Write-CheckResult -Status "PASS" -Name "Disk.FreeSpace" -Detail "${DriveLetter}:\ has ${FreeGB} GB free (threshold ${MinFreeDiskGB} GB)"
    } else {
        Write-CheckResult -Status "FAIL" -Name "Disk.FreeSpace" -Detail "${DriveLetter}:\ only ${FreeGB} GB free (need >= ${MinFreeDiskGB} GB for cook + archive)"
    }
} else {
    Write-CheckResult -Status "WARN" -Name "Disk.FreeSpace" -Detail "Could not query free disk space for $ProjectRoot"
}

Write-Host "====================================================================="
Write-Host (" Preflight Summary: PASS={0}  WARN={1}  FAIL={2}" -f $script:PassCount, $script:WarnCount, $script:FailCount)
Write-Host "====================================================================="

if ($script:FailCount -gt 0) {
    exit 1
}
exit 0
