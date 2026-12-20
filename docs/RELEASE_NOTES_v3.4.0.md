# 《余响：望潮号 / AFTERTONE: WANGCHAO》v3.4.0 版本发布说明

> 望潮号近地轨道站 · 420 KM ｜ 商业级四页签设置与 SIL OFL 防叠字 HUD · 双轨声纹叠合与全船隔墙声呐 · 3D 双缸均压、兆欧电弧与单电芯实体断电 · 通关分歧点直达 · Win64 DX12/SM6 云端构建脚手架就绪

## 一、v3.1.0 → v3.4.0 三阶段演进总览

本次 `v3.4.0` 正式合入 `v3.2`（工程抛光与商业 UI）、`v3.3`（核心玩法深度与 3D 实体交互）以及 `v3.4`（Win64 跨平台筹备与桌面稳健性）三大阶段的完整成果，并已通过 macOS Apple Silicon 全量 Development 回归（17/17 PASS，含 `allhands` 与 `public` 完整路线）与新鲜 Shipping 实机回归（15/15 `shipping=1` PASS，0 报错、0 VSM 页池溢出）。

### 阶段一（v3.2）：商业级设置中心、SIL OFL 字体与视觉闭环
- **四页签系统设置中心与真实 Shipping CVar 管线**：新增画面与显示（4 档画质预设、独占全屏 / 无边框窗口 / 窗口化、多分辨率预设与大号字幕）、独立四通道音频混音（总音量 / 背景音乐 / 角色配音 / 环境音效）、操控与视角（灵敏度、Y 轴反转、世界 FOV `75°–100°` 且第一人称手部锁定 `58°`）及全键位重绑；全部画质预设经 `IConsoleManager`（`ECVF_SetByGameOverride`）在 Shipping 二进制内真实生效，偏好独立持久化至 `Saved/Config/AftertoneUserPrefs.json` 且与存档彻底解耦。
- **SIL OFL 开源多字重字体与防叠字 HUD**：内嵌思源黑体（Source Han Sans SC Regular / Bold）与 JetBrains Mono，建立全局安全停靠与防叠字布局约束，在 `1280×720` 与 `1600×900` 下实现零越界、零重叠。
- **全船工业细节与角色视觉收敛**：完成回收气闸与轮班宿舍走廊金属磨损、紫外荧光贴花朝向校准，以及第七苗圃 6 名儿童独立骨架与服装材质收敛。

### 阶段二（v3.3）：声学侦探深化、3D 实体机台与多周目回溯
- **双轨声纹叠合比对仪**：轮班宿舍开盘磁带机接入持久交互式双轨声纹叠合仪，玩家在潮汐大厅无线电中实时采样广播换气破绽后，通过鼠标直接拖拽或滚轮/按键对齐双轨波形相干度。
- **全船隔墙敲击 180° 定向声呐**：在全船 4 张地图任意金属舱壁用 `[Q]` 敲击即可收到生还回敲或机械回声，实时在右上角 180° 接触式声呐雷达投射方向与距离。
- **单电芯实体断电分歧与 3D 物理机台升级**：
  - 潮汐大厅 `PWR-MAIN` 实体单电芯滑入槽位，未获供电一侧的舱室走廊与气闸门瞬间失电、转入暗红警报并点亮机械闭锁灯。
  - 潮汐泵房 `HYD/04` 升级为 3D 透明双缸液位视镜、暗哑黄铜模拟指针压力表与联锁绿灯，支持结合泵房 UV 线索触发旁通捷径。
  - 货运升降井 `PWR/06` 升级为 4 接线柱铜母排、兆欧表探针触测起弧（3D 蓝白电弧光影）与 3D 机械闸刀隔离操作。
  - 档案库 `00:17` 铅铜盘随往复摩擦拓印进度实时驱动 `PaperTiltReveal` 材质动态显影石墨齿痕。
- **探索回报与通关航程分歧回溯**：4 组矛盾连线 + `106.6 MHz` 轨道求救频率打通全证深层质询与通关金徽章；通关任意结局后在主标题与结局档案页永久解锁 3 个「航程回溯 · 分歧点直达」入口（单电芯抉择前 / 泵房均压前 / 档案库母盘前）；Save v5 向下兼容 v1–v5 旧存档并新增解谜中间进度恢复。

### 阶段三（v3.4）：跨平台稳健性与 Win64 云端打包预备
- **媒体双引擎回退与单音轨保护**：按平台收口 `AvfMedia`（Mac）、`WmfMedia` 与 `D3D12VideoDecodersElectra`（Win64）并保留 `ElectraPlayer` 跨平台兜底；过场播放补齐打开看门狗、快跳过竞态防护与 `SelectTrack(Audio, INDEX_NONE)` 静音隔离，禁用/隔离编辑器插件以净化 Shipping 打包体积。
- **Alt+Tab 焦点保护、PSO 预热守护与高 DPI / 高刷适配**：订阅 `OnApplicationActivationStateChanged` 在失焦时安全取消物理按住、控制台长按、键位重绑监听与鼠标捕获并在复焦后恢复光标；接入 `FShaderPipelineCache` 管线预热幕布提示（仅在剩余项 > 0 时显示，12s 超时兜底）；修复高刷屏 FM 收音机与铜盘拓印的帧率依赖，补齐浮层滚轮门禁、5K/超宽屏分辨率夹紧与视口稳定性同步。
- **Win64 云端 GPU 一键脚手架**：新增 `Config/Windows/WindowsEngine.ini`（DX12 + SM6、Per-Monitor DPI、PSO 预编译键）、`Scripts/win64/01..03_*.ps1`（预检、ZIP64 打包、13 场景 + 7 路线 QA 与 `.shk -> .spc` PSO 采集）与 [docs/WINDOWS_CLOUD_BUILD_GUIDE.md](WINDOWS_CLOUD_BUILD_GUIDE.md)。

## 二、当前发版边界与平台说明

- **本次预编译成品包为 Apple Silicon macOS（`arm64`）原生版**：支持 M1 / M2 / M3 / M4 / M5，要求 macOS 14.0（Sonoma）或更高版本，解压后占用约 3.0 GB；已完成 `.dmg` 挂载后包内 `Aftertone.app` 实机冒烟验收（SIL OFL 字体、`v3.4` 主标题、设置中心与 `v34_focus_and_winprep` 全通过，零崩溃）。
- **Windows 64 位版本说明**：Win64 DX12 / SM6 配置、MSVC 静态兼容与云端构建脚本均已随本版合入 `main`，但**尚未在真实 Windows GPU 机器上完成 MSVC 编译与 DX12 真机打包验收**，暂不附带 Win64 预编译包，计划在后续内容打磨完成后统一租用云端 Windows GPU 出包发版。

## 三、下载方式与校验信息

- **itch.io 官方页面（推荐直下与增量更新）**：https://biubiugamehit.itch.io/aftertone-wangchao （`mac-arm64` 通道，Build `#2786764`，支持 itch 客户端增量热更新）
- **GitHub Releases 分卷直下**：https://github.com/biubiumoli/Aftertone-Wangchao/releases/tag/v3.4.0 （受单文件 2 GB 限制拆分为 `partaa` + `partab` 两卷，共 2.55 GiB）

在终端合并 GitHub 分卷并核对完整校验和：

```bash
cat Aftertone_v3.4.0_macOS_arm64.dmg.part* > Aftertone_v3.4.0_macOS_arm64.dmg
shasum -a 256 -c SHA256SUMS.txt
```

校验值（`SHA256SUMS.txt`）：

- `Aftertone_v3.4.0_macOS_arm64.dmg`（2.55 GiB / `2,735,458,345` 字节）：`762b826275fecfd0c5a49bde4cb2e76da43a1facf114fa568a6376a4cc084006`
- `Aftertone_v3.4.0_macOS_arm64.dmg.partaa`（1.5 GiB）：`4f3512565fefb6dcf5159c5dcf5a84e413cdfc5f1e0fd6f78c15a9ad9edf5203`
- `Aftertone_v3.4.0_macOS_arm64.dmg.partab`（1.1 GiB）：`08c8838b1d85a47971edba0c987f342d54bbf6fd7588bd56d5d9b1329af29171`

## 四、首次启动说明

个人免费开源作品未使用付费 Apple Developer 账号公证，首次双击若系统提示“无法验证开发者”或“文件已损坏”，请在终端执行一次以下命令解除隔离属性，随后直接双击启动：

```bash
xattr -cr /Applications/Aftertone.app
```

## 五、许可与合规声明

本仓库原创源码、配置、脚本与文档采用 Apache License 2.0 协议开源。预编译成品包内含 Unreal Engine 5.8 与 MetaHuman 运行时组件、SIL OFL 1.1 开源字体（思源黑体、JetBrains Mono）、Google Droid Sans Fallback（Apache-2.0）、Poly Haven（CC0 1.0）实拍 PBR 与 3D 模型、NASA Visible Earth（公有领域）卫星纹理、本地 Qwen3-TTS（Apache-2.0）合成配音以及 AI 辅助生成的过场短片，详见 [THIRD_PARTY_LICENSES.md](../THIRD_PARTY_LICENSES.md)。
