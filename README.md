![《余响：望潮号 / AFTERTONE: WANGCHAO》概念主视觉封面](docs/screenshots/cover_key_art.jpg)

# 《余响：望潮号 / AFTERTONE: WANGCHAO》

《余响：望潮号》（AFTERTONE: WANGCHAO）是一款基于 Unreal Engine 5.8 制作的第一人称近地轨道声学调查与物理解谜叙事游戏。你将在反复播报“全员撤离”的 420 公里近地轨道空站中醒来，通过听觉辨别假象、操作真实物理机关，并在资源捉襟见肘的孤站里作出无法撤回的抉择，走向 7 种不同的归港结局。

## 故事背景与人物

420 公里高空的「望潮号」是一座老旧的近地轨道中继与补给站。港务台对外通报全站已完成撤离、搜救船随即掉头返航，只派你独自登站回收最后一只轨道信标。

你扮演望潮号从前的报务员**阿澄**。刚进气闸舱，无线电里循环回荡的那句“望潮号，全员撤离”，竟然是你自己当年录下的第七遍演习原声。而在死录循环停顿的瞬间，钢制舱壁深处传来清晰的三短一长敲击声。接通跟着你改变节拍的实况回线后，耳机里响起一个女孩克制却清楚的声音，让你去大厅找窗外货驳上的母亲。

这座本该空无一人的轨道站里，藏着被刻意遮蔽的 00:17 交接真相，也留着还没离开的人。

- **岑遥**：沉睡在低温诊疗室冷眠舱中的轮机工程师，苏醒后将第七苗圃里六个孩子的去向托付给你。
- **陆禾**：停在望潮号窗外轨道的货驳「潮汛号」船长，耳机里小女孩的母亲，正守在站外等待联络信号。
- **梁秋与老严**：留守在检修井与苗圃间的保育员梁秋，以及在回压管另一端敲击旧货规灯号的老严。
- **第七苗圃的六个孩子**：守在白鲸壁画前等待钢门打开的小穗、小南、晏晏、豆子、虾米与阿照。

## 游戏设计理念

本作围绕“声学调查、真实物理、稀缺抉择”三条设计主线构建，全站包含 10 座互联舱室、4 条完全不同的分歧路线、完整普通话配音、5 首随舱室与局势变化并自动闪避人声的场景配乐，以及 8 条独立过场短片。

- **把听觉做成真正的侦探工具**。玩家随时在公开无线电与接触式听诊耳机之间切换，借声音分辨循环广播的换气破绽、隔墙追踪高压蒸汽泄漏点、贴近钢板听取回压管敲击节拍，并用随身录音机记录证据。
- **用真实物理规律替代找钥匙开门**。站内所有核心关卡均建立在真实物理与工程模型之上，涵盖玻意耳等温气量守恒均压（HYD/04）、48V 直流母线欧姆减载（PWR/06）、航天生保安全混气窗口（ECLSS-07）、双基线无线电测向（RF/17）、实拍国际摩斯光信号应答，以及需要逆轨降高才能追上相位差的开普勒轨道交会（CX-NAV）。
- **没有两全其美的标准答案**。全站只剩一枚检修电芯、一罐高压储气与一条唯一出站载波。先去低温诊疗室救人还是先去货运升降井取证，把有限空气送给检修井还是第七苗圃，公开事故母盘时是否实时消磁抹去六个孩子的姓名，每一次选择都直接改变人物命运并永久计入跨周目结局图鉴。

## 实机画面一览（v3.1.0 沉浸式交互与电影级光照实拍）

![望潮号外环 270° 观景廊实机全景：三层 3D NASA 轨道地球、3D 倒角控制台与实拍磨损雷达碟和潮汛号](docs/screenshots/01_orbital_270_panorama.jpg)

| v3.1.0 · `[V]` 365 nm UV 紫外荧光勘察（白光隐形、紫光显影 00:17 戳记） | v3.1.0 · 潮汐泵房 7.7 s 高压喷汽安全窗与第一人称手部蓄力拧阀 |
| --- | --- |
| ![365nm UV 紫外荧光勘察](docs/screenshots/12_v31_uv_forensics.jpg) | ![泵房手部拧阀实操](docs/screenshots/13_v31_steam_valve_hand.jpg) |

| v3.1.0 · `MAG/09` 1 kHz 消磁头真实温控过热与 1.2 s 断电保护 | v3.1.0 · `[Tab]` 调查板「00:17 矛盾推演连线」贝塞尔发光连线 |
| --- | --- |
| ![MAG/09 消磁头温控过热](docs/screenshots/14_v31_mag09_thermal.jpg) | ![调查板矛盾推演连线](docs/screenshots/15_v31_deduce_board.jpg) |

| UE 5.8 原生 58° 第一人称左手战术工作灯与干爽真皮/平缝工装袖 | 第一人称右手 3/4 拧动阀门实机动作与 MetaHuman RBF 肌肉矫正 |
| --- | --- |
| ![第一人称左手战术工作灯](docs/screenshots/09_v23_fp_flashlight.jpg) | ![第一人称右手拧动阀门](docs/screenshots/10_v23_fp_valve_hand.jpg) |

| 第七苗圃 NPC 活体视线追踪、自然眨眼与语音口型同步 | 声纹档案室 MAG/09 · 倒角百叶控制台、连续贝塞尔线束与满载母带书架 |
| --- | --- |
| ![第七苗圃活体视线与口型同步](docs/screenshots/11_v23_npc_living_lookat.jpg) | ![声纹档案室实机画面](docs/screenshots/08_archive_tapedecks.jpg) |

| 潮汐泵房 · 3D 铆接压力罐、倒角控制台与丝印铸铁信息板 | A2 线 · 红橙体积湍流蒸汽与实拍波纹铁皮维修通风管 |
| --- | --- |
| ![潮汐泵房实机画面](docs/screenshots/02_pumps_boilers_plaques.jpg) | ![上层 3D 通风管实机画面](docs/screenshots/05_a2_vent_tunnel.jpg) |

| 潮汐大厅 · 全景舷窗外 3D NASA 地球、潮汛号与铆接配电柜 | 实时毛玻璃航天 HUD · COM/02 双工声学控制台与 3D 锻造工牌 |
| --- | --- |
| ![潮汐大厅实机画面](docs/screenshots/04_commons_3d_earth.jpg) | ![毛玻璃控制台实机画面](docs/screenshots/07_com02_frosted_hud.jpg) |

## 下载与游玩（v3.1.0 · macOS Apple Silicon）

当前预编译正式版仅支持 Apple Silicon Mac（M1 / M2 / M3 / M4 / M5），要求 macOS 14.0 或更高系统，解压后约占用 2.9 GB 磁盘空间，暂未提供 Intel Mac 与 Windows 预编译版本。

- **itch.io 官方主页（v3.1.0 最新版，推荐直下）**：前往 [**biubiugamehit.itch.io/aftertone-wangchao**](https://biubiugamehit.itch.io/aftertone-wangchao) 免费下载完整客户端（Build `#2727292`，约 2.5 GB，免注册直下，亦支持通过 itch 客户端一键安装与增量更新）。
- **百度网盘国内单文件直连（v3.1.0 最新版，永久有效）**：[**Aftertone_v3.1.0_macOS_arm64.dmg**](https://pan.baidu.com/s/1YJ9Nt0AlP12wBa4tDvB0Lw)（提取码 `9syj`，约 2.6 GB，完整镜像 SHA-256 `20e64940647f9a5afca23081bc93169c9eb2a818587ea9ba04b95fe1ea3908c5`）。
- **GitHub Releases 官方最新版（v3.1.0，分卷直下 + 1080p 演示视频）**：前往 [**`v3.1.0` Release**](https://github.com/biubiumoli/Aftertone-Wangchao/releases/tag/v3.1.0) 下载完整 `.dmg` 分卷（`partaa` + `partab`，共约 2.6 GB）及 1080p 新机制实机体验演示视频；完整镜像 `Aftertone_v3.1.0_macOS_arm64.dmg` SHA-256 为 `20e64940647f9a5afca23081bc93169c9eb2a818587ea9ba04b95fe1ea3908c5`。在终端合并分卷并校验：

```bash
cat Aftertone_v3.1.0_macOS_arm64.dmg.part* > Aftertone_v3.1.0_macOS_arm64.dmg
shasum -a 256 -c SHA256SUMS.txt
```
- **版本分支与历史镜像留档**：
  - `v3.1.0` 代码与脚本对应 [`release/v3.1.0`](https://github.com/biubiumoli/Aftertone-Wangchao/tree/release/v3.1.0) 分支与 [`v3.1.0` Release](https://github.com/biubiumoli/Aftertone-Wangchao/releases/tag/v3.1.0)（完整 `.dmg` SHA-256 `20e64940647f9a5afca23081bc93169c9eb2a818587ea9ba04b95fe1ea3908c5`，约 2.6 GB）。
  - `v2.3.2` 代码与脚本对应 [`release/v2.3.2`](https://github.com/biubiumoli/Aftertone-Wangchao/tree/release/v2.3.2) 分支与 [`v2.3.2` Release](https://github.com/biubiumoli/Aftertone-Wangchao/releases/tag/v2.3.2)（本地 `.dmg` 镜像 SHA-256 `af3a310e4a2e070a7ae73338e6e5187db4047d32500aa3c18ef990d7d6b0682f`，约 2.5 GB）。
  - `v2.3.1` 代码与脚本对应 [`release/v2.3.1`](https://github.com/biubiumoli/Aftertone-Wangchao/tree/release/v2.3.1) 分支与 [`v2.3.1` Release](https://github.com/biubiumoli/Aftertone-Wangchao/releases/tag/v2.3.1)（本地 `.dmg` 镜像 SHA-256 `bf6abe0d2f57f7c55935d7dafad33eb7ecdcc65acedc066254e00da245a9b33f`，约 2.5 GB）。
  - `v2.3.0` 代码与脚本对应 [`release/v2.3.0`](https://github.com/biubiumoli/Aftertone-Wangchao/tree/release/v2.3.0) 分支与 [`v2.3.0` Release](https://github.com/biubiumoli/Aftertone-Wangchao/releases/tag/v2.3.0)（本地 `.dmg` 镜像 SHA-256 `dc2e756847bffddda0466e739b9cf30aa4dd45d70d25aa9b8c06b9e2e54fc772`，约 2.5 GB）。
  - `v2.2.0` 代码与脚本对应 [`release/v2.2.0`](https://github.com/biubiumoli/Aftertone-Wangchao/tree/release/v2.2.0) 分支与 [`v2.2.0` Release](https://github.com/biubiumoli/Aftertone-Wangchao/releases/tag/v2.2.0)（本地 `.dmg` 镜像 SHA-256 `deb59f194265dba1217f223ec1e68fbc9b1ba6aa59021f694e10a2e4bf4af61a`，2.47 GiB）。
  - `v2.1.0` 代码与文档保留在 [`release/v2.1.0`](https://github.com/biubiumoli/Aftertone-Wangchao/tree/release/v2.1.0) 分支（国内百度网盘 `v2.1.0` 留档镜像 [**Aftertone_v2.1.0_macOS_arm64.dmg**](https://pan.baidu.com/s/1pqmfvM74IAUSnX8n7ZNQOQ)，提取码 `q5w4`，SHA-256 `b0e82908ff16c8ab455d1c446a6682bc017d97723f6b191cd01673f5b592cace`）。
  - `v2.0.1` 代码与文档保留在 [`release/v2.0.1`](https://github.com/biubiumoli/Aftertone-Wangchao/tree/release/v2.0.1) 分支（Google Drive 旧版 `v2.0.1` 镜像 [`Aftertone_v2.0.1_macOS_arm64.dmg`](https://drive.google.com/file/d/1vPvDvmHmjrnfjxrbIeLtKGbrO7m6koh4/view?usp=sharing)）。

1. 解压 zip 包或双击挂载 `.dmg` 镜像，将里面的 `Aftertone.app`（系统显示名「余响：望潮号」）拖入 Applications 文件夹。
2. 因个人免费开源作品未使用付费 Apple Developer 账号公证，首次双击若提示无法验证开发者或文件已损坏，请在终端执行一次以下命令解除隔离属性，随后直接双击即可进入游戏。

```bash
xattr -cr /Applications/Aftertone.app
```

安装包内同时附带离线版《全路线通关手册》与第三方许可声明。

## 基础键位与全路线通关手册

| 按键 | 功能 |
| --- | --- |
| W / A / S / D | 移动 |
| 鼠标 / 触控板 / 方向键 ← → ↑ ↓ | 转动视角（检视物件时旋转物件） |
| E | 交互、推进对话或长按蓄力操作阀门 / 绞盘 / 断路器 |
| Q / 鼠标右键 | 切换公开无线电与接触式听诊耳机（含 180° 声学雷达） |
| F | 开关左手白光战术工作灯（HUD 同步显示 `◆ 灯开 / ◇ 灯关`） |
| V | 开关 365 nm UV 紫外荧光勘察灯（扫出全船 6 处隐形荧光线索） |
| R / G | 开关录音红灯 / 举起检视旧工牌 |
| H | 切换极简纯净 HUD 模式 |
| C / Z | 蹲下 / 拉近镜头 |
| Tab | 打开四页调查板（核查物证 / 声纹册 / 归港档案 / 矛盾连线） |
| F5 / F9 | 快速保存 / 快速读取存档 |
| Esc | 关闭当前控制台或打开暂停 / 四档画质预设菜单 |

遇到解谜瓶颈或希望收齐全部 7 重结局，可查阅完整中文攻略 [**《余响：望潮号》全路线与 7 结局通关手册**](docs/WALKTHROUGH_CN.md)。

## 开源仓库结构与构建说明

本仓库公开全部游戏 C++ 逻辑、Slate 工业界面、物理机关系统、工程配置，以及 Blender 建模、UE 自动化装配与音频合成脚本。受 Epic 协议与 AI 影像分发边界约束，仓库不包含 MetaHuman 原始资产与过场视频文件，详见 [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)。

```text
AftertoneUE.uproject        UE 5.8 工程清单
Source/AftertoneUE/         全部 C++ 游戏源码（角色、叙事子系统、物理机关、Slate HUD、自适应 BGM）
Config/                     渲染、输入（含 macOS 触控板兼容配置）与打包设置
Scripts/                    Blender 场景/道具建模、贴图/铭牌生成、Qwen3-TTS 配音、BGM 合成与 UE 自动化装配脚本
Build/Mac/Resources/        macOS Info.plist 模板与定制应用图标 Asset Catalog
docs/                       玩家通关手册与实机展示图
```

开发者如需从源码编译，可安装 Unreal Engine 5.8 与对应版本的 Xcode（macOS）或 Visual Studio 2022（Windows），打开 `AftertoneUE.uproject` 后即可编译 `Source/AftertoneUE/` 模块进行阅读或二次开发。源码与配置未依赖 macOS 专属 API，具备移植至 Windows 的代码基础，但在编辑器内运行完整带角色的关卡时需自行导入或替换角色资产。

## 许可协议与合规声明

本仓库原创源码、配置、脚本与文档采用 Apache License 2.0 协议开源，完整条款见 [LICENSE](LICENSE)。概念封面图、预编译成品包内的 Unreal Engine 5.8 与 MetaHuman 运行时组件、Poly Haven（CC0 1.0）实拍 PBR 与 3D 模型、NASA Visible Earth（公有领域）地球纹理、Google Droid Sans Fallback（Apache-2.0）中文字体、本地 Qwen3-TTS（Apache-2.0）合成配音以及 AI 辅助生成的过场短片，详细授权边界与非商业试玩声明见 [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)。
