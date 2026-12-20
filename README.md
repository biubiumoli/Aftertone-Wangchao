![《余响：望潮号 / AFTERTONE: WANGCHAO》概念主视觉封面](docs/screenshots/cover_key_art.jpg)

# 《余响：望潮号 / AFTERTONE: WANGCHAO》

《余响：望潮号》（AFTERTONE: WANGCHAO）是一款基于 Unreal Engine 5.8 制作的第一人称近地轨道声学调查与物理解谜叙事游戏。你将在反复播报“全员撤离”的 420 公里近地轨道空站中醒来，通过听觉辨别假象、操作真实 3D 物理机关，并在资源捉襟见肘的孤站里作出无法撤回的抉择，走向 7 种不同的归港结局。

## 故事背景与人物

420 公里高空的「望潮号」是一座老旧的近地轨道中继与补给站。港务台对外通报全站已完成撤离、搜救船随即掉头返航，只派你独自登站回收最后一只轨道信标。

你扮演望潮号从前的报务员**阿澄**。刚进气闸舱，无线电里循环回荡的那句“望潮号，全员撤离”，竟然是你自己当年录下的第七遍演习原声。而在死录循环停顿的瞬间，钢制舱壁深处传来清晰的三短一长敲击声。接通跟着你改变节拍的实况回线后，耳机里响起一个女孩克制却清楚的声音，让你去大厅找窗外货驳上的母亲。

这座本该空无一人的轨道站里，藏着被刻意遮蔽的 00:17 交接真相，也留着还没离开的人。

- **岑遥**：沉睡在低温诊疗室冷眠舱中的轮机工程师，苏醒后将第七苗圃里六个孩子的去向托付给你。
- **陆禾**：停在望潮号窗外轨道的货驳「潮汛号」船长，耳机里小女孩的母亲，正守在站外等待联络信号。
- **梁秋与老严**：留守在检修井与苗圃间的保育员梁秋，以及在回压管另一端敲击旧货规灯号的老严。
- **第七苗圃的六个孩子**：守在白鲸壁画前等待钢门打开的小穗、小南、晏晏、豆子、虾米与阿照。

## v3.4.0 核心新特性（v3.1.0 → v3.4.0 三阶段升级）

本作围绕“声学调查、真实物理、稀缺抉择”三条设计主线构建，全站包含 10 座互联舱室、4 条分歧路线、完整普通话配音、5 首自适应场景配乐以及 8 条独立过场短片。本次 `v3.4.0` 完整合入三阶段深度打磨成果：

- **商业级四页签设置中心与 Shipping 实效画质管线（v3.2）**：新增画面与显示、四通道音频混音（总音量 / 音乐 / 配音 / 音效）、操控与视角（灵敏度 / 反转 Y / 世界 FOV `75°–100°`，第一人称手部锁定 `58°`）及全键位自由重绑；4 档画质预设（低 / 中 / 高 / 影视）统一通过 `IConsoleManager` 驱动，在 Shipping 包内真实生效并自动持久化至 `Saved/Config/AftertoneUserPrefs.json`。
- **SIL OFL 开源多字重字体与防叠字 HUD 架构（v3.2）**：全面内置思源黑体（Source Han Sans SC Regular / Bold）与 JetBrains Mono，建立全局 HUD 区域停靠与防遮挡机制，彻底消除 1280×720 与 1600×900 下的文本重叠，并完成全船走廊工业磨损、倒角舱门与苗圃 6 名儿童独立骨架微调。
- **声学侦探与 3D 实体机台全面实操化（v3.3）**：
  - **双轨声纹叠合比对仪**：在宿舍开盘磁带机前实时采样广播换气声，支持鼠标直接拖拽与滚轮微调对齐双轨声纹相干度。
  - **全船舱壁隔墙敲击 180° 声呐**：在全船 4 张地图任意金属舱壁用 `[Q]` 敲击并接收定向生还回波与机械异常回声。
  - **单电芯实体断电分歧**：潮汐大厅 `PWR-MAIN` 插入唯一一枚检修电芯后，实体电芯滑入槽位，未通电一侧瞬间失电转暗红警报并锁死。
  - **3D 双缸均压、兆欧表起弧与铜盘石墨拓印**：潮汐泵房 `HYD/04` 实体透明液位管与黄铜模拟指针表盘；货运升降井 `PWR/06` 四接线柱铜母排、兆欧表探针触测蓝白电弧与 3D 物理闸刀；档案库 `00:17` 铅铜盘随拓印进度动态显影石墨齿痕。
  - **全证深层质询与通关航程回溯**：收齐 4 组矛盾连线并调谐 `106.6 MHz` 轨道求救频率后解锁终局全证质询与金徽章；通关任意结局永久解锁「航程回溯 · 分歧点直达」，一键跳转 3 处关键岔路口补齐 7 重结局。
- **Win64 跨平台预备、Alt+Tab 焦点保护与高 DPI 稳健性（v3.4）**：补齐 `WmfMedia -> ElectraPlayer` 过场影片双引擎回退与单音轨保护、`FShaderPipelineCache` 管线预热守护、`Alt+Tab` 失焦安全取消物理按住与复焦恢复光标、高刷屏帧率无关输入、高 DPI 缩放适配，以及面向云端 Windows GPU 机器的一键预检 / 打包 / PSO 烘焙 / QA 自动化脚本（`Scripts/win64/` 与 [docs/WINDOWS_CLOUD_BUILD_GUIDE.md](docs/WINDOWS_CLOUD_BUILD_GUIDE.md)）。

## 实机画面一览（v3.4.0 实机截取）

![潮汐大厅 PWR-MAIN：单检修电芯插入触发对侧失电与冷暖气闸门光影分歧](docs/screenshots/01_v34_distributor_blackout.jpg)

| 轮班宿舍 Q-04 · 双轨声纹叠合比对仪（实时拖拽对齐 + 3D 开盘磁带机） | 潮汐泵房 HYD-04 · 3D 双缸波义耳均压液位管、黄铜压力表与绿灯联锁 |
| --- | --- |
| ![双轨声纹叠合比对](docs/screenshots/02_v34_voiceprint_aligner.jpg) | ![HYD/04 3D 双缸均压](docs/screenshots/03_v34_hyd04_twin_cylinders.jpg) |

| 货运升降井 PWR-06 · 48V 铜母排、兆欧表触测蓝白电弧与 3D 刀闸 | 潮汐泵房高压喷汽 · 7.7 s 周期泄压窗与物理手轮阀门交互 |
| --- | --- |
| ![PWR/06 兆欧表电弧与刀闸](docs/screenshots/04_v34_pwr06_megohmmeter_arc.jpg) | ![潮汐泵房高压喷汽阀](docs/screenshots/05_v34_pumps_steam_valve.jpg) |

| 回收气闸 AX-01 · 第一人称敲击舱壁与 180° 定向接触式拾音声呐 | `[V]` 365 nm 紫外勘察灯 · 显影隐藏货运组转乘单「+6 / 00:17」 |
| --- | --- |
| ![全船隔墙敲击 180 度声呐](docs/screenshots/06_v34_wall_knock_sonar.jpg) | ![365nm UV 荧光戳记](docs/screenshots/07_v34_uv_forensics_stamp.jpg) |

| 第七苗圃 NUR-07 · 紫外光显影儿童星图「六个人一起走」 | 商业级系统设置中心 · 四档画质预设、分辨率、四通道混音与键位重绑 |
| --- | --- |
| ![苗圃儿童星图 UV 线索](docs/screenshots/08_v34_uv_nursery_stars.jpg) | ![商业级四页签设置中心](docs/screenshots/09_v34_settings_center.jpg) |

![低温诊疗室 C-07：4K MetaHuman 岑遥冷眠苏醒与舷窗外近地轨道地球](docs/screenshots/10_v34_cryo_clinic_cenyao.jpg)

## 下载与游玩（v3.4.0 · macOS Apple Silicon）

当前预编译正式版支持 **Apple Silicon Mac（M1 / M2 / M3 / M4 / M5）**，要求 **macOS 14.0 或更高系统**，解压后约占用 3.0 GB 磁盘空间。Windows 64 位 DX12 / SM6 跨平台配置与云端 GPU 打包脚本已随本版合入 `main`，待后续在真实 Windows GPU 机器上完成实机验证后发布独立 Win64 预编译包。

- **itch.io 官方主页（v3.4.0 最新版，推荐直下）**：前往 [**biubiugamehit.itch.io/aftertone-wangchao**](https://biubiugamehit.itch.io/aftertone-wangchao) 免费下载完整客户端（Build `#2786764`，免注册直下，支持 itch 客户端 122 MiB 增量热更新）。
- **GitHub Releases 官方最新版（v3.4.0，1.5 GiB 分卷直下）**：前往 [**`v3.4.0` Release**](https://github.com/biubiumoli/Aftertone-Wangchao/releases/tag/v3.4.0) 下载完整 `.dmg` 分卷（`partaa` + `partab`，共 2.55 GiB）与 `SHA256SUMS.txt`；完整镜像 `Aftertone_v3.4.0_macOS_arm64.dmg` SHA-256 为 `762b826275fecfd0c5a49bde4cb2e76da43a1facf114fa568a6376a4cc084006`。在终端合并分卷并校验：

```bash
cat Aftertone_v3.4.0_macOS_arm64.dmg.part* > Aftertone_v3.4.0_macOS_arm64.dmg
shasum -a 256 -c SHA256SUMS.txt
```

- **版本分支与历史镜像留档**：
  - `v3.4.0`（当前最新）：对应 `main` 分支与 [`v3.4.0` Release](https://github.com/biubiumoli/Aftertone-Wangchao/releases/tag/v3.4.0)（完整 `.dmg` SHA-256 `762b826275fecfd0c5a49bde4cb2e76da43a1facf114fa568a6376a4cc084006`，2.55 GiB；详见 [docs/RELEASE_NOTES_v3.4.0.md](docs/RELEASE_NOTES_v3.4.0.md)）。
  - `v3.1.0`：对应 [`release/v3.1.0`](https://github.com/biubiumoli/Aftertone-Wangchao/tree/release/v3.1.0) 分支与 [`v3.1.0` Release](https://github.com/biubiumoli/Aftertone-Wangchao/releases/tag/v3.1.0)（含百度网盘 `v3.1.0` 历史归档镜像，完整 `.dmg` SHA-256 `20e64940647f9a5afca23081bc93169c9eb2a818587ea9ba04b95fe1ea3908c5`）。
  - `v2.3.2` / `v2.3.1` / `v2.3.0` / `v2.2.0` / `v2.1.0` / `v2.0.1`：均完整保留于对应 `release/v*` 分支与历史 GitHub Releases。

安装步骤：

1. 解压 zip 包或双击挂载 `.dmg` 镜像，将里面的 `Aftertone.app`（系统显示名「余响：望潮号」）拖入 `Applications` 文件夹。
2. 因个人免费开源作品未使用付费 Apple Developer 账号公证，首次双击若提示无法验证开发者或文件已损坏，请在终端执行一次以下命令解除隔离属性，随后直接双击即可进入游戏。

```bash
xattr -cr /Applications/Aftertone.app
```

安装包内同时附带离线版《全路线通关手册》与第三方许可声明。

## 基础键位与全路线通关手册

所有常用功能键均可在游戏内「系统设置中心 → 04 键位绑定」自由重绑：

| 默认按键 | 功能 |
| --- | --- |
| W / A / S / D | 移动（声纹比对 / 铜盘拓印 / 收音机界面微调） |
| 鼠标 / 触控板 / 滚轮 | 转动视角、检视物件旋转、声纹拖拽与调频微调 |
| E | 交互、推进对话或长按蓄力操作阀门 / 绞盘 / 断路器 |
| Q / 鼠标右键 | 切换公开无线电与接触式听诊耳机（含敲击舱壁 180° 声呐） |
| F / V | 开关左手白光战术工作灯 / 365 nm UV 紫外勘察灯 |
| R / G | 开关录音笔采样 / 举起检视旧工牌 |
| H | 切换极简纯净 HUD 模式 |
| C / Z | 下蹲 / 专注推镜观察 |
| Tab | 打开四页调查板（核查物证 / 声纹册 / 归港档案 / 矛盾连线） |
| F5 / F9 | 快速保存 / 快速读取存档（Save v5） |
| Esc | 关闭当前控制台或打开暂停 / 系统设置中心 |

遇到解谜瓶颈或希望收齐全部 7 重结局与全证金徽章，可查阅完整中文攻略 [**《余响：望潮号》全路线与 7 结局通关手册**](docs/WALKTHROUGH_CN.md)。

## 开源仓库结构与跨平台构建说明

本仓库公开全部游戏 C++ 逻辑、Slate 工业界面、物理机关系统、工程配置、Win64 云端构建脚手架，以及 Blender 建模、UE 自动化装配与音频合成脚本。受 Epic 协议与 AI 影像分发边界约束，仓库不包含 MetaHuman 原始资产与过场视频文件，详见 [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)。

```text
AftertoneUE.uproject             UE 5.8 工程与跨平台插件清单
Source/AftertoneUE/              全部 C++ 游戏源码（角色、叙事子系统、设置持久化、物理机关、Slate HUD、自适应 BGM）
Config/                          跨平台渲染、输入与 Win64 DX12/SM6 + PSO 配置（Config/Windows/WindowsEngine.ini）
Scripts/                         Blender 建模、材质贴图、音频合成、UE 自动化装配与 Win64 云端出包/PSO/QA 脚本（Scripts/win64/）
Build/Mac/Resources/             macOS Info.plist 模板与定制应用图标 Asset Catalog
docs/                            玩家通关手册、版本发布说明、Win64 云端构建指南与 v3.4.0 实机展示图
```

开发者可在 macOS（Xcode + UE 5.8）或 Windows（Visual Studio 2022 + UE 5.8，参考 [docs/WINDOWS_CLOUD_BUILD_GUIDE.md](docs/WINDOWS_CLOUD_BUILD_GUIDE.md)）打开 `AftertoneUE.uproject` 编译 `Source/AftertoneUE/` 模块；运行完整带角色关卡时需自行导入或替换角色与媒体资产。

## 许可协议与合规声明

本仓库原创源码、配置、脚本与文档采用 Apache License 2.0 协议开源，完整条款见 [LICENSE](LICENSE)。预编译成品包内嵌 SIL OFL 1.1 开源字体（Source Han Sans SC、JetBrains Mono）、Google Droid Sans Fallback（Apache-2.0）、Poly Haven（CC0 1.0）实拍 PBR 与 3D 模型、NASA Visible Earth（公有领域）地球纹理、Unreal Engine 5.8 与 MetaHuman 运行时组件、本地 Qwen3-TTS（Apache-2.0）合成配音以及 AI 辅助生成的过场短片，详细授权边界与非商业试玩声明见 [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)。
