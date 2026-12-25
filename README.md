![《余响：望潮号 / AFTERTONE: WANGCHAO》概念主视觉封面](docs/screenshots/cover_key_art.jpg)

# 《余响：望潮号 / AFTERTONE: WANGCHAO》

《余响：望潮号》（AFTERTONE: WANGCHAO）是一款基于 Unreal Engine 5.8 制作的第一人称近地轨道声学调查与硬核物理解谜叙事游戏。你将在反复播报“全员撤离”的 420 公里近地轨道空站中醒来，通过听觉辨别假象、操作真实 3D 物理机关，并在资源捉襟见肘的孤站里作出无法撤回的抉择，走向 7 种不同的归港结局。支持**简体中文 / English 零重启实时热切换**与**完整手柄 / Steam Deck 游玩**。

## 故事背景与人物

420 公里高空的「望潮号」是一座老旧的近地轨道中继与补给站。港务台对外通报全站已完成撤离、搜救船随即掉头返航，只派你独自登站回收最后一只轨道信标。

你扮演望潮号从前的报务员**阿澄**。刚进气闸舱，无线电里循环回荡的那句“望潮号，全员撤离”，竟然是你自己当年录下的第七遍演习原声。而在死录循环停顿的瞬间，钢制舱壁深处传来清晰的三短一长敲击声。接通跟着你改变节拍的实况回线后，耳机里响起一个女孩克制却清楚的声音，让你去大厅找窗外货驳上的母亲。

这座本该空无一人的轨道站里，藏着被刻意遮蔽的 00:17 交接真相，也留着还没离开的人。

- **岑遥**：沉睡在低温诊疗室冷眠舱中的轮机工程师，苏醒后将第七苗圃里六个孩子的去向托付给你。
- **陆禾**：停在望潮号窗外轨道的货驳「潮汛号」船长，耳机里小女孩的母亲，正守在站外等待联络信号。
- **梁秋与老严**：留守在检修井与苗圃间的保育员梁秋，以及在回压管另一端敲击旧货规灯号的老严。
- **第七苗圃的六个孩子**：守在白鲸壁画前等待钢门打开的小穗、小南、晏晏、豆子、虾米与阿照。

## v4.0.0 核心特性总览

本作围绕“声学调查、真实物理、稀缺抉择”三条设计主线构建，全站包含 10 座互联舱室、4 条分歧路线、完整 48 kHz 普通话演技配音、5 首自适应场景配乐、8 条 24 fps 独立过场短片与 16 项双语成就。`v4.0.0` 在 `v3.4.0` 商业 UI 与 3D 实体机台基础上完成全面升级：

- **硬科幻科学性精修与零重启中英双语热切换**：修正 4 项工程与轨道物理硬伤（含 `CX-NAV` 250× 倍率顺时针交会与 LVLH 逻辑、`HYD/04` 气液双缸标定等）并补齐 3 项硬科幻背景档案；完整内置 **2,039 条中英规范词条**（`Content/Localization/en.json`），游戏内无需重启即可在简体中文与 English 间实时切换全界面、对白、工业机台、成就与过场字幕，向下兼容 `v3.4` 旧存档。
- **VoxCPM2 48 kHz 演技配音与纯净三轨 24 fps 过场**：升级全角色 48 kHz 高表现力配音与纯物理 Foley 拟音母带，并对冷眠室岑遥 8 句关键对白进行分句情绪锚点重录；全部 8 条过场短片重构为无硬字幕 24 fps 纯净画面 + 24 条三轨分流音频（人声 / 配乐 / 拟音，0.0000 s 音画零漂移）+ 实时动态双语字幕，支持暂停冻结与快跳过锁步销毁。
- **全船 15 名角色零穿模精修与岑遥影院级活体微表演**：全船 15 名角色完成 BVH 零穿模重调；6 名儿童全部换装 4K MetaHuman 雕塑手部、12 套定制指节姿态与 5 件叙事手持道具；冷眠室岑遥完成双臂双手零穿模落位、常驻 LOD0 消除下眼睑与下唇粉边、呼吸微摆与真实眼跳/眨眼微表演及汉语声韵音素口型驱动；上层中继站 `RF-17` 潮汛号 4 状态零穿模校准。
- **全手柄与 Steam Deck `1280×800` 原生支持、16 项双语成就与 Steamworks 骨架**：支持 Xbox / PlayStation / Steam Deck 全手柄游玩与动态键鼠/手柄图标即时切换，`1280×800` 掌机界面零重叠零越界；新增 16 项双语成就与本地原子账本 `aftertone_achievements.json`；默认版本 `AFTERTONE_ENABLE_STEAMWORKS=0` 零侵入离线运行，并完备提供 Steamworks 启用模板与 4 文件 Auto-Cloud 配置（`Config/Steam/`）。
- **声学侦探核心玩法与体验加固**：保留并精修双轨声纹叠合比对仪、全船 180° 隔墙敲击声呐、单电芯实体断电分歧、3D 双缸均压与兆欧表电弧、铜盘石墨拓印、通关航程分歧回溯、四页签商业级设置中心与 SIL OFL 开源防叠字字体；新增 FM 收音机调频弹窗全局互斥、通风管 `F5`/`F9` 存档状态一致与 `1280×720` / `150% DPI` 过场视口自适应。

完整更新记录见 [docs/RELEASE_NOTES_v4.0.0.md](docs/RELEASE_NOTES_v4.0.0.md)。

## 实机画面一览（v4.0.0 Shipping 实机截取）

![潮汐大厅 PWR-MAIN：单检修电芯插入触发对侧失电与冷暖气闸门光影分歧](docs/screenshots/01_v40_distributor_blackout.jpg)

| 序章 24 fps 纯净无硬字幕过场 · 实时三轨音频与动态双语字幕 | 轮班宿舍 Q-04 · 双轨声纹叠合比对仪（实时拖拽对齐 + 3D 开盘磁带机） |
| --- | --- |
| ![无硬字幕过场与动态双语字幕](docs/screenshots/02_v40_cinema_bilingual_intro.jpg) | ![双轨声纹叠合比对](docs/screenshots/03_v40_voiceprint_aligner.jpg) |

| 潮汐泵房 HYD-04 · 3D 双缸波义耳均压液位管、黄铜压力表与绿灯联锁 | 货运升降井 PWR-06 · 500V 兆欧表触测蓝白电弧与 3D 机械刀闸 |
| --- | --- |
| ![HYD/04 3D 双缸均压](docs/screenshots/04_v40_hyd04_twin_cylinders.jpg) | ![PWR/06 兆欧表电弧与刀闸](docs/screenshots/05_v40_pwr06_flashover_arc.jpg) |

| 上层中继站 RF-17 · CX-NAV 轨道测向与零穿模窗外货驳「潮汛号」 | 回收气闸 AX-01 · 180° 隔墙敲击声呐与双语成就解锁提示 |
| --- | --- |
| ![RF-17 潮汛号与近地轨道地球](docs/screenshots/06_v40_rf17_chaoxun_orbit.jpg) | ![全船隔墙敲击 180 度声呐](docs/screenshots/07_v40_bulkhead_acoustic_echo.jpg) |

| 第七苗圃 NUR-07 · 6 名儿童 4K MetaHuman 换手与叙事手持道具群像 | 商业级四页签设置中心 · 实时中英双语热切换、四档画质与全手柄支持 |
| --- | --- |
| ![第七苗圃六名儿童群像](docs/screenshots/08_v40_nursery_kids_group.jpg) | ![商业级双语设置中心](docs/screenshots/09_v40_bilingual_settings_ui.jpg) |

![低温诊疗室 C-07：岑遥影院级活体微表演、零穿模姿态与常驻 LOD0 眼睑精修](docs/screenshots/10_v40_cryo_clinic_cenyao.jpg)

## 平台验证状态与下载说明

- **macOS Apple Silicon（`arm64`）Shipping 正式版（已全量实机验证）**：支持 **Apple Silicon Mac（M1 / M2 / M3 / M4 / M5）**，要求 **macOS 14.0 或更高系统**，解压后约占用 3.2 GB 磁盘空间。`v4.0.0` 已完成本地 Shipping 打包、代码签名校验（`codesign --verify --deep --strict`）、镜像校验（`hdiutil verify`）及 `.dmg` 挂载后包内 `Aftertone.app` 多场景真机冒烟回归，本地封板镜像已就绪，公开分发渠道待正式上线后同步链接。
- **Windows 64 位（`Win64` DX12 / SM6，待云端实机编译与 DX12 PSO 验收）**：完整 DX12 / SM6 引擎配置、MSVC 静态兼容、19 项核心 QA + 7 路线自动化打包与 PSO 烘焙脚本（`Scripts/win64/`）及操作指南（[docs/WINDOWS_CLOUD_BUILD_GUIDE.md](docs/WINDOWS_CLOUD_BUILD_GUIDE.md)）已随 `v4.0.0` 合入 `main`，待在真实 Windows GPU 机器上完成实机编译、DX12 PSO 采集与手测后发布独立 Win64 预编译包。
- **公开历史版本与官方主页**：
  - **itch.io 官方主页**：[**biubiugamehit.itch.io/aftertone-wangchao**](https://biubiugamehit.itch.io/aftertone-wangchao)（当前公开最新预编译版为 `v3.4.0` Build `#2786764`，`v4.0.0` 将于公开发布确认后推送更新）。
  - **GitHub Releases 历史版本**：`v3.4.0`（[docs/RELEASE_NOTES_v3.4.0.md](docs/RELEASE_NOTES_v3.4.0.md)）、`v3.1.0`（含百度网盘 `v3.1.0` 归档镜像）及 `v2.3.2`–`v2.0.1` 均完整保留于对应分支与 Releases 页面。

macOS 安装步骤：

1. 双击挂载 `.dmg` 镜像，将里面的 `Aftertone.app`（系统显示名「余响：望潮号」）拖入 `Applications` 文件夹。
2. 因个人免费开源作品未使用付费 Apple Developer 账号公证，首次双击若提示无法验证开发者或文件已损坏，请在终端执行一次以下命令解除隔离属性，随后直接双击即可进入游戏。

```bash
xattr -cr /Applications/Aftertone.app
```

安装包内同时附带离线版中英文《全路线通关手册》与第三方许可声明。

## 基础键位、手柄操作与双语通关手册

所有键盘按键与手柄灵敏度均可在游戏内「系统设置中心 → 操控与视角 / 键位绑定」自由调整，界面图标会在键鼠与手柄之间自动热切换：

| 键鼠默认按键 | 手柄 / Steam Deck 映射 | 功能 |
| --- | --- | --- |
| W / A / S / D | 左摇杆 (`L-Stick`) | 移动、面板虚拟游标控制 |
| 鼠标 / 触控板 / 滚轮 | 右摇杆 (`R-Stick`) / `LT` `RT` | 转动视角、检视物件旋转、声纹微调与铜盘拓印 |
| E | `A` | 交互、推进对话、长按蓄力操作机关、确认选项或跳过过场 |
| Q / 鼠标右键 | `LB` | 切换公开无线电与接触式听诊耳机（含敲击舱壁 180° 声呐） |
| F / V | `X` / `Y` | 开关左手白光战术工作灯 / 365 nm UV 紫外勘察灯 |
| R / G | `RB` / `L3` | 开关录音笔采样 / 举起检视旧工牌 |
| H / C / Z | `R3` / `B` / `LT` | 切换极简纯净 HUD / 下蹲（或返回关闭面板）/ 专注推镜 |
| 方向键 / 滚轮 | 十字键 (`D-Pad`) | 对话选项切换、FM 收音机调频与滑块步进微调 |
| Tab | `View`（视图键） | 打开五页调查板（核查物证 / 声纹册 / 归港档案 / 矛盾连线 / 成就） |
| F5 / F9 | — | 快速保存 / 快速读取存档（Save v5，向下兼容 `v3.4` 旧档） |
| Esc | `Menu`（菜单键）/ `B` | 逐层关闭控制台 / FM 调频或打开暂停与双语设置中心 |

遇到解谜瓶颈或希望收齐全部 7 重结局、16 项成就与全证金徽章，可查阅完整双语攻略：
- 中文攻略：[**《余响：望潮号》全路线与 7 结局通关手册**](docs/WALKTHROUGH_CN.md)
- English Guide: [**AFTERTONE: WANGCHAO Complete Walkthrough & 7 Endings Guide**](docs/WALKTHROUGH_EN.md)

## 开源仓库结构与跨平台构建说明

本仓库公开全部游戏 C++ 逻辑、Slate 工业界面、中英双语本地化与动态字幕清单、物理机关系统、工程配置、Steamworks / Auto-Cloud 模板、Win64 云端构建脚手架，以及 Blender 建模、UE 自动化装配与音频合成脚本。受 Epic 协议与 AI 影像分发边界约束，仓库不包含 MetaHuman 原始资产与过场视频文件，详见 [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)。

```text
AftertoneUE.uproject             UE 5.8 工程与跨平台插件清单
Source/AftertoneUE/              全部 C++ 游戏源码（角色、叙事子系统、双语本地化、成就、手柄、物理机关、Slate HUD）
Content/Localization/            中英 2,039 词条词库（en.json）与 8 条过场动态双语字幕（cinema_subtitles.json）
Config/                          跨平台渲染、输入、Win64 DX12/SM6 + PSO 与 Steamworks/Auto-Cloud 模板（Config/Steam/）
Scripts/                         Blender 建模、48 kHz 配音母带、UE 装配、双语校验与 Win64 云端出包/PSO/QA 脚本（Scripts/win64/）
Build/Mac/Resources/             macOS Info.plist 模板、沙盒权限与定制应用图标 Asset Catalog
docs/                            中英双语通关手册、各版本发布说明、Win64 云端构建指南与 v4.0.0 实机展示图
```

开发者可在 macOS（Xcode + UE 5.8）或 Windows（Visual Studio 2022 + UE 5.8，参考 [docs/WINDOWS_CLOUD_BUILD_GUIDE.md](docs/WINDOWS_CLOUD_BUILD_GUIDE.md)）打开 `AftertoneUE.uproject` 编译 `Source/AftertoneUE/` 模块；运行完整带角色关卡时需自行导入或替换角色与媒体资产。

## 许可协议与合规声明

本仓库原创源码、配置、脚本、本地化词库与文档采用 Apache License 2.0 协议开源，完整条款见 [LICENSE](LICENSE)。预编译成品包内嵌 SIL OFL 1.1 开源字体（Source Han Sans SC、JetBrains Mono）、Google Droid Sans Fallback（Apache-2.0）、Poly Haven（CC0 1.0）实拍 PBR 与 3D 模型、NASA Visible Earth（公有领域）地球纹理、Unreal Engine 5.8 与 MetaHuman 运行时组件、本地 Qwen3-TTS（Apache-2.0）与 VoxCPM2（Apache-2.0）合成配音以及 AI 辅助生成的过场短片，详细授权边界与非商业试玩声明见 [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)。
