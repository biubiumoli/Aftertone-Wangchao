# 《余响：望潮号 / AFTERTONE: WANGCHAO》Win64 云端 GPU 打包、PSO 预热采集与真机验收指南（v3.4）

> 当前状态说明：本仓库已完成 Win64 DX12/SM6 引擎配置、媒体插件与回退链路、MSVC 静态兼容性加固、Alt+Tab 焦点保护、高 DPI 与滚轮适配，以及全套 PowerShell 一键脚本。**上述脚本与 Win64 DX12 运行时目前属于“待 Win64 真机验证”状态**，尚未在真实 Windows GPU 机器上完成 MSVC 编译与 DX12 打包。本指南提供从租机到出包、PSO 烘焙、实机验收与商店上架前自检的完整低成本操作流。

## 一、云端 Windows GPU 选型与成本估算

UE 5.8 Win64 Shipping 打包包含完整 C++ 编译、DX12 SM6 着色器编译（Lumen、Virtual Shadow Maps、Substrate、HairStrands）以及 4 张关卡 Cook，对 CPU 线程数、内存和显存均有要求。单次出包并跑完 13 项自动化 QA、7 条通关路线和 PSO 预采集通常耗时 **2–3 小时**，按小时计费预算约为 **10–30 元人民币**。

| 推荐档位 | 典型云端 GPU / 机型 | 显存 / 内存 / 磁盘要求 | 适用场景 | 预估费用（2–3 小时） |
|---|---|---|---|---|
| 性价比首选 | NVIDIA RTX 4060 / RTX 3060 12GB（国内按时计费 Windows 云桌面或 GPU 云主机） | 12 GB+ VRAM / 32 GB RAM / 120 GB+ NVMe 空余 | 完整 Cook + 13 项 QA + 7 路线 PSO 采集 + Parsec 手测 | 约 10–18 元 |
| 稳定企业级 | NVIDIA L4 24GB 或 A10G 24GB（如 AWS `g5.xlarge`、腾讯云 `GN7`、阿里云 `gn7i`） | 24 GB VRAM / 32 GB+ RAM / 150 GB+ SSD | 首次全量着色器编译最快，显存余量极大 | 约 20–30 元 |
| 6–8 GB 下限验证机 | 本地或云端 RTX 3060 Laptop 6GB / RTX 4060 8GB | 6–8 GB VRAM / 16–32 GB RAM | 专门验证 `Medium` / `High` 档位下 `r.Streaming.LimitPoolSizeToVRAM=1` 的显存安全边界 | 仅按需短时租用（约 5–10 元） |

### 6–8 GB Win64 独显四档画质显存预算对照

`Config/Windows/WindowsEngine.ini` 已启用 `PoolSizeVRAMPercentage=70` 与 `r.Streaming.LimitPoolSizeToVRAM=1`，并与 `Source/AftertoneUE/AftertoneUserSettings.cpp` 中的 4 档画质预设联动。

| 画质预设 | Lumen GI / 反射 | TSR 渲染比例 | HairStrands 模式 | 纹理池目标 (`PoolSize`) | VSM 最大物理页 | 推荐 Win64 显卡档位 |
|---|---|---|---|---:|---:|---|
| 低 (`Low`) | 关闭（降级反射） | 75% | 发片 (`Cards`) | 1000 MB | 1024 | 4–6 GB 入门独显 / 核显 |
| 中 (`Medium`) | 开启 | 85% | 发片 (`Cards`) | 1800 MB | 1536 | 6 GB 独显（RTX 2060 / 3060 Laptop / GTX 1660 Ti） |
| 高 (`High`，默认推荐) | 开启 | 100% | 真实发丝 (`Strands`) | 2600 MB | 2560 | 8 GB 独显（RTX 3060 Ti / 3070 / 4060 / RX 6600 XT） |
| 影视 (`Cinematic`) | 开启 | 100% | 真实发丝 (`Strands`) | 3500 MB | 3584 | 12–16 GB+ 独显（RTX 3060 12G / 4070 / 4080） |

## 二、云端 Windows 环境准备与仓库同步

1. **操作系统**：Windows 10 22H2 或 Windows 11 23H2/24H2（64 位，须为标准版而非缺少 Media Feature Pack 的 Windows N/KN 版，以确保内置 WMF H.264 硬件解码可用）。
2. **开发工具**：
   - 安装 **Unreal Engine 5.8**（Epic Games Launcher 默认路径 `C:\Program Files\Epic Games\UE_5.8`，勾选核心引擎组件与 Windows 目标平台）。
   - 安装 **Visual Studio 2022**，勾选工作负载“使用 C++ 的桌面开发”，并确保包含 `MSVC v143 x64/x64 build tools`、`Windows 11 SDK (10.0.22621+)`、`.NET 8 SDK` 与 `Unreal Engine installer` 组件。
3. **同步项目仓库**：
   - 切出 `feat/v34-win-crossplatform-prep`（或后续合入的发布分支）到无中文、无空格短路径，例如 `D:\AftertoneUE`。
   - 确认大体积资产目录完整同步：`Content/Movies/`（8 个 H.264 Main L4.0 视频轨 MP4）、`Content/Fonts/`（5 个开源字体白名单文件）、`Content/MetaHumans/`、`Content/Audio/`、`Content/Maps/`。

## 三、三步 PowerShell 自动化出包与 PSO 烘焙流程

打开 **PowerShell 5.1 / PowerShell 7**，进入项目根目录（例如 `cd D:\AftertoneUE`），按顺序执行下列 3 个脚本。若系统阻止本地脚本执行，可先运行 `Set-ExecutionPolicy -Scope Process Bypass`。

### 步骤 1：环境与资产预检

```powershell
.\Scripts\win64\01_preflight_check.ps1 -UeRoot "C:\Program Files\Epic Games\UE_5.8"
```

该脚本会逐项核验：
- `AftertoneUE.uproject` 是否已开启 `WmfMedia`、`ElectraPlayer`、`D3D12VideoDecodersElectra`（Win64），已禁用 `MovieRenderPipeline` 且其余 5 个编辑器插件均收口在 `TargetAllowList: ["Editor"]`。
- `Config/Windows/WindowsEngine.ini` 是否锁定 `DefaultGraphicsRHI_DX12` + `PCD3D_SM6` + `bAllowHighDPIInGameMode=True` + `NeedsShaderStableKeys=true`，且有效配置行不含 UE 5.8 已废弃的 CVar。
- UE 5.8、VS 2022 MSVC `Hostx64\x64\cl.exe`、Windows SDK、DX12 显卡与显存、`Content/Fonts/` 5 字体白名单、`Content/Movies/` 8 视频文件及至少 60 GB 空余磁盘。

### 步骤 2：首次打包 Win64 Shipping（IoStore + Pak）

```powershell
.\Scripts\win64\02_build_and_stage_shipping.ps1 `
    -UeRoot "C:\Program Files\Epic Games\UE_5.8" `
    -Version "3.4.0" `
    -SkipZip
```

脚本会调用 `RunUAT.bat BuildCookRun -platform=Win64 -clientconfig=Shipping -build -cook -stage -package -pak -iostore -compressed -nodebuginfo`（按 UE 5.8 `Landmass` 依赖规范不传 `-SkipCookingEditorContent`），并在完成后自动核验可执行文件、5 字体白名单、8 个 MP4 与编辑器插件剥离情况。

### 步骤 3：全量 Win64 QA（13 场景 + 7 路线）并采集 DX12 PSO 缓存

```powershell
.\Scripts\win64\03_run_win64_qa_and_pso.ps1 `
    -UeRoot "C:\Program Files\Epic Games\UE_5.8" `
    -ShippingExe ".\Saved\Releases\Win64_v3.4.0\Windows\AftertoneUE\Binaries\Win64\AftertoneUE-Win64-Shipping.exe" `
    -CollectPSO
```

脚本会严格串行（每次仅 1 个 UE 进程）跑完 13 项核心 `-QAScenario=`（含 `v34_focus_and_winprep`）及全部 7 条 `-Walkthrough=` 路线，自动附带 `-logpso` 录制全部 DX12 管线状态，并在跑完后结合 `Saved\Cooked\Windows\AftertoneUE\Metadata\PipelineCaches\*.shk` 通过 `ShaderPipelineCacheTools expand` 生成 `Build\Windows\PipelineCaches\AftertoneUE_PCD3D_SM6.spc`。所有日志与汇总报告保存在 `Saved\Win64QA\Run_<timestamp>\win64_qa_summary.md`（通关路线逐帧 PNG 在校验 `walkthrough_meta.json` 通过后默认自动清理以节省云端磁盘，如需保留可附加 `-KeepWalkthroughFrames`）。

### 步骤 4：二次烘焙最终发布包（含 PSO 缓存与 SHA-256）

在步骤 3 确认 `20/20 PASS` 且生成了 `Build\Windows\PipelineCaches\AftertoneUE_PCD3D_SM6.spc` 后，重新执行一次出包脚本（去掉 `-SkipZip`），UE 5.8 Cook 会自动将 `.spc` 与 `.shk` 编译为 `Content\PipelineCaches\Windows\AftertoneUE_PCD3D_SM6.stable.upipelinecache` 并打包进最终发行 ZIP（采用 Windows 内置 `tar.exe` 或 `7z.exe` 支持 ZIP64，绝不回退存在 2 GB 上限的 `Compress-Archive`）：

```powershell
.\Scripts\win64\02_build_and_stage_shipping.ps1 `
    -UeRoot "C:\Program Files\Epic Games\UE_5.8" `
    -Version "3.4.0"
```

最终产物位于 `Saved\Releases\Win64_v3.4.0\Aftertone_v3.4.0_Win64_Shipping.zip` 及对应的 `.sha256` 校验文件。

## 四、Parsec / Moonlight 真机交互手测清单

自动化 QA 全部通过后，建议通过 Parsec 或 Moonlight 远程接入该 Windows 机器，花 15–20 分钟完成以下真机体验核对。

1. **首次启动与 PSO 预热表现**：清空 `%LOCALAPPDATA%\AftertoneUE\Saved\` 后冷启动，确认过渡幕布在有剩余编译项时显示“着色器管线预热中...”，数秒内平稳进入主标题且无死锁；首轮转动视角、开启手电筒、进入医疗下层蒸汽泵房时无明显 100ms+ 卡顿尖峰。
2. **过场视频双引擎与单音轨核对**：播放 `intro.mp4` 及至少 1 条结局影片（如 `allhands.mp4`），确认 `WmfMedia` 画面流畅、仅有 WAV 配音而无双轨回声；可临时通过命令行测试无编解码回退或按 `Space`/`Esc` 跳过过场，确认不会卡死黑屏。
3. **Alt+Tab 焦点切换与物理按住安全取消**：在潮汐泵房按住 `[E]` 拧动主蒸汽阀，或拖动声纹波形对齐滑块时，连续 `Alt+Tab` 切到桌面再切回游戏，确认按住动作已被安全取消、不会卡死按键状态，且鼠标锁定/光标显示状态自动恢复。
4. **Windows 125% / 150% / 200% 高 DPI 缩放**：在 Windows 显示设置中将系统缩放分别切到 `125%` 和 `150%`，实测主标题、暂停/设置菜单、声纹面板鼠标拖动偏移量、HYD/04 与 PWR/06 按钮命中区均无漂移、无截断、无重叠。
5. **Windows 机械段落滚轮手感**：使用普通带刻度滚轮鼠标，测试 FM 收音机调频（每格 ±0.4 MHz，按住 Shift 微调 ±0.2 MHz）与声纹对比波形微调（每格 ±18 ms），确认响应线性且不会单格飞出有效区间。
6. **显示模式与热切分辨率**：在设置菜单内依次切换全屏 / 无边框窗口 / 窗口模式以及 `1280×720` / `1600×900` / `1920×1080`，确认无画面偏移，重启后 `%LOCALAPPDATA%\AftertoneUE\Saved\Config\AftertoneUserPrefs.json` 准确还原。

## 五、Steam Depot / itch.io 上架前检查项

- **归档清洁度**：确认发布包根目录仅含 `AftertoneUE.exe`、`Engine/`、`AftertoneUE/`，无 `Saved/Logs/`、`Saved/SaveGames/`、`*.pdb`（调试符号单独归档留作崩溃栈反查，不打进玩家安装包）。
- **字体与媒体版权合规**：再次核对 `AftertoneUE/Content/Fonts/` 仅有 5 个白名单开源字体，无任何 macOS 或 Windows 系统商用字体混入。
- **Redistributable 依赖**：Steamworks 后台勾选 **Visual C++ 2022 Redistributable (x64)** 与 **DirectX June 2010 / DX12 Runtime**（Windows 10/11 原生自带 DX12，但仍建议保留 VC++ 2022 x64 公共依赖项）。
- **杀毒软件与 SmartScreen 提示**：未购买 EV 代码签名证书前，itch.io 独立分发包首次运行可能触发 Windows Defender SmartScreen 未知发布者提示；建议随发布页附上 `.sha256` 校验码并在上线 Steam 时走 Steamworks Depot 官方签名链路。
- **跨平台存档与本地配置说明**：
  - **需配置 Steam Cloud Auto-Cloud 跨端同步的进度文件**（Windows 默认目录 `%LOCALAPPDATA%\AftertoneUE\Saved\SaveGames\`，均为 UTF-8 JSON）：主存档 `aftertone_slot0.json`（Save v5）、跨周目七重结局档案 `aftertone_endings.json`、跨周目十二声纹图鉴 `aftertone_acoustics.json`。
  - **建议按本机独立保存的图形与偏好文件**（不建议跨设备同步分辨率与画质档位）：`%LOCALAPPDATA%\AftertoneUE\Saved\Config\AftertoneUserPrefs.json`。
