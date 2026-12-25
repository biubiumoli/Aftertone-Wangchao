# 《余响：望潮号 / AFTERTONE: WANGCHAO》Win64 云端 GPU 打包、PSO 预热采集与真机验收指南（v4.0）

> 当前状态说明：本仓库已完成 Win64 DX12/SM6 引擎配置、媒体插件与回退链路、MSVC 静态兼容性加固、Alt+Tab 焦点保护、高 DPI（含 720p / 150% DPI 短片自适应）与滚轮适配、完整手柄与 Steam Deck `1280×800` 支持、16 项双语成就及非侵入式 Steamworks / Auto-Cloud 骨架，以及全套 PowerShell 一键脚本。**上述脚本与 Win64 DX12 运行时目前属于“待 Win64 真机验证”状态**，尚未在真实 Windows GPU 机器上完成 MSVC 编译与 DX12 打包。本指南提供从租机到出包、PSO 烘焙、实机验收与商店上架前自检的完整低成本操作流。

## 一、云端 Windows GPU 选型与成本估算

UE 5.8 Win64 Shipping 打包包含完整 C++ 编译、DX12 SM6 着色器编译（Lumen、Virtual Shadow Maps、Substrate、HairStrands）以及 4 张关卡 Cook，对 CPU 线程数、内存和显存均有要求。单次出包并跑完 **19 项核心自动化 QA**、**7 条通关路线**和 PSO 预采集通常耗时 **2.5–3.5 小时**，按小时计费预算约为 **12–35 元人民币**。

| 推荐档位 | 典型云端 GPU / 机型 | 显存 / 内存 / 磁盘要求 | 适用场景 | 预估费用（2.5–3.5 小时） |
|---|---|---|---|---|
| 性价比首选 | NVIDIA RTX 4060 / RTX 3060 12GB（国内按时计费 Windows 云桌面或 GPU 云主机） | 12 GB+ VRAM / 32 GB RAM / 120 GB+ NVMe 空余 | 完整 Cook + 19 项 QA + 7 路线 PSO 采集 + Parsec 手测 | 约 12–22 元 |
| 稳定企业级 | NVIDIA L4 24GB 或 A10G 24GB（如 AWS `g5.xlarge`、腾讯云 `GN7`、阿里云 `gn7i`） | 24 GB VRAM / 32 GB+ RAM / 150 GB+ SSD | 首次全量着色器编译最快，显存余量极大 | 约 25–35 元 |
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
   - 切出 `main`（或 `v4.0.0` 标签）到无中文、无空格短路径，例如 `D:\AftertoneUE`。
   - 确认大体积与 NonUFS 资产目录完整同步：`Content/Movies/`（8 个纯净无硬字幕 24 fps H.264 视频轨 MP4）、`Content/Fonts/`（5 个开源字体白名单文件）、`Content/Localization/`（`en.json` 与 `cinema_subtitles.json`）、`Content/MetaHumans/`、`Content/Audio/`、`Content/Maps/`。

## 三、四步 PowerShell 自动化出包与 PSO 烘焙流程

打开 **PowerShell 5.1 / PowerShell 7**，进入项目根目录（例如 `cd D:\AftertoneUE`），按顺序执行下列脚本。若系统阻止本地脚本执行，可先运行 `Set-ExecutionPolicy -Scope Process Bypass`。

### 步骤 1：环境与资产预检

```powershell
.\Scripts\win64\01_preflight_check.ps1 -UeRoot "C:\Program Files\Epic Games\UE_5.8"
```

该脚本会逐项核验：
- `AftertoneUE.uproject` 是否已开启 `WmfMedia`、`ElectraPlayer`、`D3D12VideoDecodersElectra`（Win64），已禁用 `MovieRenderPipeline` 且其余 5 个编辑器插件均收口在 `TargetAllowList: ["Editor"]`。
- `Config/Windows/WindowsEngine.ini` 是否锁定 `DefaultGraphicsRHI_DX12` + `PCD3D_SM6` + `bAllowHighDPIInGameMode=True` + `NeedsShaderStableKeys=true`，且有效配置行不含 UE 5.8 已废弃的 CVar。
- UE 5.8、VS 2022 MSVC `Hostx64\x64\cl.exe`、Windows SDK、DX12 显卡与显存、`Content/Fonts/` 5 字体白名单、`Content/Movies/` 8 视频文件、`Content/Localization/` 2 份双语与字幕清单（`en.json`、`cinema_subtitles.json`）及至少 60 GB 空余磁盘。

### 步骤 2：首次打包 Win64 Shipping（IoStore + Pak）

```powershell
.\Scripts\win64\02_build_and_stage_shipping.ps1 `
    -UeRoot "C:\Program Files\Epic Games\UE_5.8" `
    -Version "4.0.0" `
    -SkipZip
```

脚本会调用 `RunUAT.bat BuildCookRun -platform=Win64 -clientconfig=Shipping -build -cook -stage -package -pak -iostore -compressed -nodebuginfo`（按 UE 5.8 `Landmass` 依赖规范不传 `-SkipCookingEditorContent`），并在完成后自动核验可执行文件、5 字体白名单、8 个 MP4、2 份本地化 JSON 及编辑器插件剥离情况。

### 步骤 3：全量 Win64 QA（19 项核心场景 + 7 路线）并采集 DX12 PSO 缓存

```powershell
.\Scripts\win64\03_run_win64_qa_and_pso.ps1 `
    -UeRoot "C:\Program Files\Epic Games\UE_5.8" `
    -ShippingExe ".\Saved\Releases\Win64_v4.0.0\Windows\AftertoneUE\Binaries\Win64\AftertoneUE-Win64-Shipping.exe" `
    -CollectPSO
```

脚本会严格串行（每次仅 1 个 UE 进程）跑完 **19 项核心 `-QAScenario=`**（13 项 `v3.4` 基础回归 + 6 项 `v4.0` 新增专项）及全部 **7 条 `-Walkthrough=`** 路线（合计 26 项）：

- 新增 6 项 `v4.0` 核心专项：`v40_i18n_en_audit`（双语与旧存档回归）、`v40_c2_audio_cinema_audit`（脚本自动标记 `NeedsAudio = $true`，省略 `-NoSound` 以真实验证三轨实音 `UAudioComponent::IsPlaying()` 与双语字幕）、`v40_c3_character_hero_audit`（15 角色零穿模与 MetaHuman 手部回归）、`v40_c4_gamepad_steam_audit`（手柄、Steam Deck `1280×800` 与 16 项成就账本）、`v40_fix_rf17_and_lipsync`（`RF-17` 潮汛号 4 状态间隙与岑遥活体表演口型）、`v40_stitch_3fixes_audit`（自动以 `1280×720` 运行，核验 FM 收音机互斥、通风管 `F5`/`F9` 存档同步与 720p 短片框零越界）。
- 附加 `-CollectPSO` 后会自动为每轮传入 `-logpso` 录制全部 DX12 管线状态，并在跑完后结合 `Saved\Cooked\Windows\AftertoneUE\Metadata\PipelineCaches\*.shk` 通过 `ShaderPipelineCacheTools expand` 生成 `Build\Windows\PipelineCaches\AftertoneUE_PCD3D_SM6.spc`。所有日志与汇总报告保存在 `Saved\Win64QA\Run_<timestamp>\win64_qa_summary.md`（通关路线逐帧 PNG 在校验 `walkthrough_meta.json` 通过后默认自动清理以节省云端磁盘，如需保留可附加 `-KeepWalkthroughFrames`）。

### 步骤 4：二次烘焙最终发布包（含 PSO 缓存与 SHA-256）

在步骤 3 确认 `26/26 PASS` 且生成了 `Build\Windows\PipelineCaches\AftertoneUE_PCD3D_SM6.spc` 后，重新执行一次出包脚本（去掉 `-SkipZip`），UE 5.8 Cook 会自动将 `.spc` 与 `.shk` 编译为 `Content\PipelineCaches\Windows\AftertoneUE_PCD3D_SM6.stable.upipelinecache` 并打包进最终发行 ZIP（采用 Windows 内置 `tar.exe` 或 `7z.exe` 支持 ZIP64，绝不回退存在 2 GB 上限的 `Compress-Archive`）：

```powershell
.\Scripts\win64\02_build_and_stage_shipping.ps1 `
    -UeRoot "C:\Program Files\Epic Games\UE_5.8" `
    -Version "4.0.0"
```

最终产物位于 `Saved\Releases\Win64_v4.0.0\Aftertone_v4.0.0_Win64_Shipping.zip` 及对应的 `.sha256` 校验文件。若需构建 Steam Depot 启用版（激活 Steamworks SDK），请按 [Config/Steam/STEAM_RELEASE_CHECKLIST.md](../Config/Steam/STEAM_RELEASE_CHECKLIST.md) 合并 `SteamEngine.ini.template` 并设置环境变量 `AFTERTONE_ENABLE_STEAMWORKS=1`。

## 四、Parsec / Moonlight 真机交互手测清单

自动化 QA 全部通过后，建议通过 Parsec 或 Moonlight 远程接入该 Windows 机器，花 15–20 分钟完成以下真机体验核对。

1. **首次启动与 PSO 预热表现**：清空 `%LOCALAPPDATA%\AftertoneUE\Saved\` 后冷启动，确认过渡幕布在有剩余编译项时显示“着色器管线预热中...”，数秒内平稳进入主标题且无死锁；首轮转动视角、开启手电筒、进入医疗下层蒸汽泵房时无明显 100 ms+ 卡顿尖峰。
2. **三轨过场视频与动态双语字幕核对**：播放 `intro.mp4` 及至少 1 条结局影片（如 `allhands.mp4`），确认 `WmfMedia` 画面流畅、纯净无硬字幕且动态双语字幕与人声/配乐/拟音三轨严丝合缝；测试中途按 `Esc` 暂停再恢复及快跳过，确认音频、字幕时钟与视频同步锁步、无残留声音。
3. **中英双语零重启热切换与手柄热切换**：在系统设置内实时切换「简体中文 / English」，确认 HUD、对话、调查板、成就页与过场字幕即时刷新且无残余混字；接入 Xbox / DualSense 或 Steam Input 手柄，确认键位图标即时切换为 `[A]` / `[LB]` / `[View]` 等手柄提示，且 `1280×800` 分辨率下全界面无重叠越界。
4. **Alt+Tab 焦点切换、FM 互斥与物理按住安全取消**：在潮汐泵房按住 `[E]` 拧动主蒸汽阀、拖动声纹滑块或打开 FM 收音机调频界面时，测试 `Esc` / 手柄 `B` 干净退层且无残余白噪，并连续 `Alt+Tab` 切到桌面再切回游戏，确认按住动作已安全取消且光标锁定状态自动恢复。
5. **Windows 125% / 150% / 200% 高 DPI 缩放与 720p 短片自适应**：在 Windows 显示设置中将系统缩放分别切到 `125%` 和 `150%`，实测主标题、片头/片尾短片播放框、暂停/设置菜单、声纹面板鼠标拖动偏移量、HYD/04 与 PWR/06 按钮命中区均无漂移、无截断、无重叠。
6. **Windows 机械段落滚轮手感与显示模式持久化**：使用带刻度滚轮鼠标测试 FM 收音机调频（每格 ±0.4 MHz，按住 Shift 微调 ±0.2 MHz）与声纹对比波形微调（每格 ±18 ms）；依次切换全屏 / 无边框窗口 / 窗口模式及多档分辨率，确认重启后 `%LOCALAPPDATA%\AftertoneUE\Saved\Config\AftertoneUserPrefs.json` 准确还原。

## 五、Steam Depot / itch.io 上架前检查项

- **归档清洁度**：确认发布包根目录仅含 `AftertoneUE.exe`、`Engine/`、`AftertoneUE/`，无 `Saved/Logs/`、`Saved/SaveGames/`、`*.pdb`（调试符号单独归档留作崩溃栈反查，不打进玩家安装包）。
- **字体、双语清单与媒体版权合规**：再次核对 `AftertoneUE/Content/Fonts/` 仅有 5 个白名单开源字体、`AftertoneUE/Content/Localization/` 包含 `en.json` 与 `cinema_subtitles.json`，无任何 macOS 或 Windows 系统商用字体混入。
- **Redistributable 依赖**：Steamworks 后台勾选 **Visual C++ 2022 Redistributable (x64)** 与 **DirectX June 2010 / DX12 Runtime**（Windows 10/11 原生自带 DX12，但仍建议保留 VC++ 2022 x64 公共依赖项）。
- **杀毒软件与 SmartScreen 提示**：未购买 EV 代码签名证书前，itch.io 独立分发包首次运行可能触发 Windows Defender SmartScreen 未知发布者提示；建议随发布页附上 `.sha256` 校验码并在上线 Steam 时走 Steamworks Depot 官方签名链路。
- **跨平台存档与本地配置说明（4 份 Auto-Cloud 文件）**：
  - **需配置 Steam Cloud Auto-Cloud 跨端同步的 4 份独立进度文件**（Windows 默认目录 `%LOCALAPPDATA%\AftertoneUE\Saved\SaveGames\`，均为 UTF-8 JSON，与 `Config/Steam/STEAM_RELEASE_CHECKLIST.md` 一一对应）：
    1. `aftertone_slot0.json`：主航程存档（Save v5，向下兼容 `v3.4` 旧档）
    2. `aftertone_endings.json`：跨周目 7 重归港结局档案
    3. `aftertone_acoustics.json`：跨周目 12 声纹图鉴记录
    4. `aftertone_achievements.json`：独立 16 项双语成就本地原子账本（Schema v1）
  - **建议按本机独立保存的图形与偏好文件**（不建议跨设备同步分辨率、画质档位与灵敏度）：`%LOCALAPPDATA%\AftertoneUE\Saved\Config\AftertoneUserPrefs.json`。
