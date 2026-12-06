# 《余响 / AFTERTONE》

> 望潮号近地轨道站 · 420 KM ｜ “望潮号，全员撤离。”随后，舱壁里响起三短一长。

《余响 / AFTERTONE》是一款基于 Unreal Engine 5.8 制作的第一人称近地轨道声学调查与物理解谜叙事游戏。玩家在“全员撤离”广播反复循环的空站中醒来，手持接触式听诊耳机、老式录音机与旧工牌，穿行于 10 座互联舱室，在 4 条分歧路线中操作真实物理机关并作出不可逆的抉择，最终走向 7 种不同的归港结局。

![潮汐泵房与玻意耳均压台](docs/screenshots/01_pumps_valves_boyle.jpg)

## 游戏内容

全站包含 10 座近地轨道舱室与 4 条独立主线，覆盖回收气闸、潮汐大厅、轮班宿舍、低温诊疗室 C-07、潮汐泵房、上层 3D 维修通风管、第七苗圃、逃生艇坞，以及货运升降井、声纹档案库与 270° 外环天线观景廊。游戏配有完整普通话配音、5 首随舱室与局势切换并自动闪避人声的场景配乐、8 条过场短片，支持跨周目结局图鉴收集与 F5 / F9 随时存读档。

各分支的核心实机机关如下。

- **潮汐泵房（A 路公共段）**。切换接触式听诊耳机定位并拧紧两只喷汽红轮阀，随后在 HYD/04 均压台依据玻意耳定律配平 20 L 主缸与 60 L 副缸。
- **A1 线（救梁秋）**。返回诊疗室取双锁牵引绳并通过绞盘救人，在 ACU/12 示波器上完成双声道调频耦合，最后于第七苗圃通过 NUR-07 体征辨认与每组不超过 45 kg 的气囊编组带走全部六名儿童。
- **A2 线（保苗圃）**。在 90 秒失压倒计时内钻入上层 3D 维修通风管躲避周期喷发的高压蒸汽，并在 ECLSS-07 生保台调配航天安全混气窗与手敲暗号。
- **B1 线（公开母盘）**。在 PWR/06 高压配电柜用兆欧表隔离漏电支路，按 48V / 30A 额定负荷减载起升封存货台，随后在 NAGRA-LIVE 16 秒实机走带中决定是否消磁童声姓名，再于 RF/17 双基线测向仪上锁定真实载波。
- **B2 线（引航潮汛号）**。在 270° 落地玻璃前亲手操作黄铜光信号灯向窗外货驳发送国际摩斯码 R，再于 CX-NAV 指挥台下达逆轨降高与圆化定轨脉冲，观察窗外 3D 货驳「潮汛号」完成开普勒轨道交会并靠泊指定舷口。

## 实机画面一览

| 90 秒失压 · 上层 3D 维修通风管（A2 线） | 第七苗圃 · NUR-07 体征辨认与限重编组（A1 线） |
| --- | --- |
| ![A2 3D 通风管](docs/screenshots/02_a2_vent_tunnel.jpg) | ![A1 NUR-07 编组](docs/screenshots/03_a1_nursery_deduction.jpg) |

| 货运升降井 · PWR/06 48V 欧姆减载（B1 线） | 声纹档案库 · NAGRA-LIVE 16 秒实时消磁（B1 线） |
| --- | --- |
| ![B1 欧姆配电柜](docs/screenshots/04_b1_ohm_breaker.jpg) | ![B1 实机走带消磁](docs/screenshots/05_b1_nagra_live_degauss.jpg) |

| 270° 外环观景廊 · CX-NAV 开普勒轨道交会（窗外实时 3D 货驳潮汛号，B2 线） |
| --- |
| ![B2 270度落地窗与潮汛号](docs/screenshots/06_b2_270_panorama_chaoxun.jpg) |

## 下载与游玩（macOS Apple Silicon）

当前版本面向 Apple Silicon Mac（M1 / M2 / M3 / M4 / M5）提供预编译成品包，需 macOS 14.0 或更高系统，暂未提供 Intel Mac 与 Windows 预编译版本。

1. 前往本仓库的 Releases 页面下载 v2.0.1 的两份分卷文件 `Aftertone_v2.0.1_macOS_arm64.dmg.part.aa`（1.46 GiB）与 `Aftertone_v2.0.1_macOS_arm64.dmg.part.ab`（746 MiB）。完整镜像约 2.19 GiB，受限于 GitHub Releases 单文件 2 GiB 上限而拆分为两卷。
2. 在下载目录打开终端，合并为完整镜像。

```bash
cat Aftertone_v2.0.1_macOS_arm64.dmg.part.* > Aftertone_v2.0.1_macOS_arm64.dmg
```

3. 双击 `Aftertone_v2.0.1_macOS_arm64.dmg`，将里面的 `Aftertone.app`（系统显示名「余响 AFTERTONE」）拖入 Applications 文件夹。
4. 因个人免费开源作品未使用付费 Apple Developer 账号公证，首次双击若系统提示无法验证开发者或文件已损坏，请在终端执行一次以下命令解除隔离属性，随后即可直接双击进入游戏。

```bash
xattr -cr /Applications/Aftertone.app
```

镜像内同时附带离线版《全路线通关手册》与第三方许可声明。

## 基础键位与通关手册

| 按键 | 功能 |
| --- | --- |
| W / A / S / D | 移动 |
| 鼠标 / 触控板 / 方向键 ← → ↑ ↓ | 转动视角（检视物件时旋转物件） |
| E | 交互或推进对话 |
| Q / 鼠标右键 | 切换公开无线电与接触式听诊耳机 |
| R / G | 开关录音红灯 / 举起检视旧工牌 |
| C / Z | 蹲下 / 拉近镜头 |
| Tab | 打开随身手记 |
| F5 / F9 | 快速保存 / 快速读取存档 |
| Esc | 关闭当前控制台或打开暂停菜单 |

需要查阅解谜步骤或集齐全部 7 个结局，可阅读完整的中文攻略 [**《余响 / AFTERTONE》全路线与 7 结局通关手册**](docs/WALKTHROUGH_CN.md)。

## 开源仓库结构与构建说明

本仓库公开完整的游戏 C++ 逻辑、Slate 工业界面、物理机关系统、工程配置，以及 Blender 建模、UE 自动化装配与音频合成脚本。受 Epic 协议与 AI 视频分发边界约束，仓库不包含 MetaHuman 原始资产与过场视频文件，具体说明见 [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)。

```text
AftertoneUE.uproject        UE 5.8 工程清单
Source/AftertoneUE/         全部 C++ 游戏源码（角色、叙事子系统、物理机关、Slate HUD、自适应 BGM）
Config/                     渲染、输入（含 macOS 触控板兼容配置）与打包设置
Scripts/                    Blender 场景/道具建模、贴图/铭牌生成、Qwen3-TTS 配音、BGM 合成与 UE 自动化装配脚本
Build/Mac/Resources/        macOS Info.plist 模板与定制应用图标 Asset Catalog
docs/                       玩家通关手册与实机展示图
```

开发者如需从源码编译，可安装 Unreal Engine 5.8 与对应版本的 Xcode（macOS）或 Visual Studio 2022（Windows），打开 `AftertoneUE.uproject` 后即可编译 `Source/AftertoneUE/` 模块进行阅读或二次开发。源码与配置不依赖 macOS 专属 API，具备移植至 Windows 的代码基础，但在编辑器内运行完整带角色的关卡时需自行导入或替换角色资产。

## 许可协议与合规声明

本仓库原创源码、配置、脚本与文档采用 Apache License 2.0 协议开源，完整条款见 [LICENSE](LICENSE)。预编译成品包内含 Unreal Engine 5.8 与 MetaHuman 运行时组件、Google Droid Sans Fallback（Apache-2.0）中文字体、本地 Qwen3-TTS（Apache-2.0）合成配音及 AI 辅助生成的过场短片，详细授权边界与非商业试玩声明见 [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)。
