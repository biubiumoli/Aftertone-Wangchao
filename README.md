# 《余响 / AFTERTONE》

> 望潮号近地轨道站 · 420 KM ｜ “望潮号，全员撤离。”——随后，舱壁里响起三短一长。

《余响 / AFTERTONE》是一款使用 **Unreal Engine 5.8** 制作的第一人称近地轨道声学调查与硬核物理解谜叙事游戏。你在“全员撤离”广播反复循环的空站中醒来，手持接触式听诊耳机、老式录音机与旧工牌，穿过 10 座互联舱室，在 4 条完全不同的分歧路线中面对真实物理机关与不可逆抉择，走向 **7 重归港结局**。

![潮汐泵房与玻意耳均压台](docs/screenshots/01_pumps_valves_boyle.jpg)

## 游戏特色

- **10 座近地轨道舱室与 4 条独立主分支**：从回收气闸、潮汐大厅、轮班宿舍、低温诊疗室 C-07、潮汐泵房、上层 3D 维修通风管、第七苗圃、逃生艇坞，到货运升降井、声纹档案库与 270° 外环天线观景廊。
- **硬核物理与实机交互机关**：
  - **潮汐泵房（A 路）**：佩戴接触式听诊耳机现场定位并拧紧喷汽红轮阀；在 `HYD/04` 依玻意耳定律（`P₁V₁ + P₂V₂ = P_f(V₁+V₂)`）配平 20 L 主缸与 60 L 副缸。
  - **A1 线（救梁秋）**：回诊疗室取双锁牵引绳绞盘救人、用 `ACU/12` CRT 示波器调频耦合，并在第七苗圃通过 `NUR-07` 实地外观辨认与 ≤ 45 kg 折叠气囊限重编组带走全部六名儿童。
  - **A2 线（保苗圃）**：触发 90 秒失压倒计时，钻入上层 3D 维修通风管躲避周期高压蒸汽，再在 `ECLSS-07` 调配航天安全混气窗（O₂ / N₂ / LiOH 吸附 CO₂）并按真实长短节拍敲门。
  - **B1 线（公开母盘）**：在 `PWR/06` 用兆欧表隔离漏电支路并按 48V / 30A 欧姆定律减载升起封存货台，在 `NAGRA-LIVE` 16 秒实机走带中实时按住 1kHz 消磁决定是否保护童声姓名，再操作 `RF/17` 双基线测向锁定真载波。
  - **B2 线（引航潮汛号）**：站在 270° 无遮挡全景落地玻璃前，亲手操作黄铜光信号灯向窗外货驳打国际摩斯码 `R`，随后在 `CX-NAV` 下达逆轨降高与圆化定轨脉冲，亲眼看着窗外 3D 货驳「潮汛号」完成开普勒轨道交会并贴靠指定舷口。
- **7 重归港结局与 8 条独立过场短片**：完整普通话配音、5 首随舱室与危机自动切换并智能压低闪避的场景 BGM、跨周目结局图鉴收集与 `F5` / `F9` 随时存读档。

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

> **运行要求**：Apple Silicon Mac（M1 / M2 / M3 / M4 / M5），macOS 14.0 或更高版本。当前暂未提供 Intel Mac 与 Windows 预编译包。

1. 前往本仓库的 **Releases** 页面下载 `v2.0.1` 的两个分卷文件：`Aftertone_v2.0.1_macOS_arm64.dmg.part.aa`（1.46 GiB）与 `Aftertone_v2.0.1_macOS_arm64.dmg.part.ab`（746 MiB）。（因 GitHub Releases 单文件上限为 2 GiB，完整镜像为 2.19 GiB。）
2. 在下载目录打开终端，执行一行命令合并为完整 `.dmg` 镜像并校验完整性：

```bash
cat Aftertone_v2.0.1_macOS_arm64.dmg.part.* > Aftertone_v2.0.1_macOS_arm64.dmg
```

3. 双击 `Aftertone_v2.0.1_macOS_arm64.dmg`，将里面的 `Aftertone.app`（显示名 `余响 AFTERTONE`）拖入 `Applications` 文件夹。
4. **首次打开解除 macOS 隔离提示（重要）**：因个人免费作品未使用付费 Apple Developer 账号公证，首次双击若系统提示“无法验证开发者”或“文件已损坏”，请在终端执行一次：

```bash
xattr -cr /Applications/Aftertone.app
```

随后直接双击 `Aftertone.app` 即可进入游戏。镜像内同时随附离线版《全路线通关手册》与第三方许可说明。

## 基础键位与全路线通关手册

| 按键 | 功能 |
| --- | --- |
| `W / A / S / D` | 移动 |
| 鼠标 / 触控板 / 方向键 `← → ↑ ↓` | 转动视角（检视物件时旋转物件） |
| `E` | 交互 / 推进对话 |
| `Q` / 鼠标右键 | 切换「公开无线电」与「接触式听诊耳机」 |
| `R` / `G` | 开关录音红灯 / 举起检视旧工牌 |
| `C` / `Z` | 蹲下 / 拉近镜头 |
| `Tab` | 打开随身手记 |
| `F5` / `F9` | 快速保存 / 快速读取存档 |
| `Esc` | 关闭控制台 / 打开暂停菜单 |

卡关或想收齐全部 7 个结局？请查阅完整中文攻略：[**《余响 / AFTERTONE》全路线与 7 结局通关手册**](docs/WALKTHROUGH_CN.md)。

## 开源仓库结构与构建说明

本仓库公开了完整的游戏 C++ 逻辑、Slate 工业界面、物理机关系统、配置文件以及 Blender / UE Python / 音频合成管线，**不包含**受 Epic 协议约束的 MetaHuman 原始资产与 AI 过场视频文件（详见 [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)）。

```text
AftertoneUE.uproject        UE 5.8 工程清单
Source/AftertoneUE/         全部 C++ 游戏源码（角色、叙事子系统、物理机关、Slate HUD、自适应 BGM）
Config/                     渲染、输入（含 macOS 触控板兼容配置）与打包设置
Scripts/                    Blender 场景/道具建模、贴图/铭牌生成、Qwen3-TTS 配音、BGM 合成与 UE 自动化装配脚本
Build/Mac/Resources/        macOS Info.plist 模板与定制应用图标 Asset Catalog
docs/                       玩家通关手册与实机展示图
```

### 面向开发者的源码编译

1. 安装 **Unreal Engine 5.8** 与对应版本的 Xcode（macOS）或 Visual Studio 2022（Windows）。
2. 克隆本仓库后，可用 UE 5.8 打开 `AftertoneUE.uproject` 编译 `Source/AftertoneUE/` 模块学习或二次开发全部解谜、剧情与 Slate UI 架构。
3. 本仓库 `Source/` 与 `Config/` 不含 macOS 专属 API，具备直接移植至 Windows 的代码基础；如需在编辑器中运行完整带角色的关卡，需自行在 UE 5.8 中导入或替换角色资产。

## 许可协议与合规声明

- 本仓库原创源码、配置、脚本与文档采用 **Apache License 2.0** 协议开源，详见 [LICENSE](LICENSE)。
- 预编译成品包内含 Unreal Engine 5.8 / MetaHuman 运行时组件、Google `Droid Sans Fallback`（Apache-2.0）字体、本地 `Qwen3-TTS`（Apache-2.0）配音以及 AI 辅助生成的过场短片，详细授权边界与非商业试玩声明见 [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)。
