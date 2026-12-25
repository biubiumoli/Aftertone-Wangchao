# 第三方组件、授权边界与免责声明 / Third-Party Licenses & Notices

《余响：望潮号》（AFTERTONE: WANGCHAO）的开源代码仓库与公开发布的独立试玩安装包（Release Build）遵循严格的资产与协议隔离原则，现将涉及的所有第三方组件与分发边界说明如下。

## 1. 本仓库原创内容（Apache License 2.0）

本 GitHub 仓库中包含的以下原创内容采用 Apache License 2.0 协议开源，完整条款见 [LICENSE](LICENSE)。

- 全部 C++ 游戏源码，位于 `Source/` 目录
- 项目配置文件，位于 `Config/` 目录
- Blender 建模、纹理、音频合成与 Unreal Engine 自动化构建脚本，位于 `Scripts/` 目录与 `run_m1.sh`
- 项目文档、实机截图与玩家通关手册，位于 `README.md` 与 `docs/` 目录
- 定制 macOS 应用图标，位于 `Build/Mac/Resources/` 目录

## 2. Unreal Engine 5.8 与 Epic MetaHuman（成品包专有运行时组件）

本作使用 Epic Games Unreal Engine 5.8 与 MetaHuman 技术构建。依据 Unreal Engine End User License Agreement (EULA) 与 MetaHuman Content License，本公开 Git 仓库不包含任何 Unreal Engine 引擎源码，也不包含任何未打包的 MetaHuman 原始 `.uasset` 角色、材质、发丝或骨架动画文件。

通过 GitHub Releases 或其他渠道免费分发的预编译 macOS 客户端 `Aftertone.app` 系遵循 Unreal Engine EULA 发布的免费非商业游戏成品，仅供终端玩家下载游玩，不授予对打包资产进行解包、提取、逆向或二次分发的任何权利。

Unreal® is a trademark or registered trademark of Epic Games, Inc. in the United States of America and elsewhere.

## 3. 开源实拍 PBR 材质、3D 模型与卫星地球纹理（CC0 / 公有领域）

自 `v2.1.0` 起，预编译成品包内包含的 2K 真实摄影扫描 PBR 贴图与高精度工业/生活 3D 模型（共 7 套 PBR 材质组、12 套 3D 模型）来自开源资产平台 **Poly Haven**，均采用 **CC0 1.0 Universal（公有领域奉献）** 许可协议；窗外三层 3D 轨道地球所使用的卫星地表、旋涡云层与高光掩码纹理来自 **NASA Visible Earth（Blue Marble: Next Generation）**，属于美国国家航空航天局（NASA）公有领域影像素材。上述二进制纹理与模型资产存放于 `.gitignore` 忽略目录，未提交至本源码仓库，可由 `Scripts/26_cc0_photoreal_overhaul.py` 自动化装配。

## 4. 内置开源字体（SIL OFL 1.1 / Apache License 2.0）

自 `v3.2` 起，游戏成品包内嵌三层商用安全开源字体，严格不打包任何操作系统私有字体：

1. **思源黑体简体中文 / Source Han Sans SC**（`SourceHanSansSC-Regular.otf`、`SourceHanSansSC-Bold.otf`）：
   - Copyright: © 2014–2021 Adobe (https://github.com/adobe-fonts/source-han-sans)
   - License: SIL Open Font License 1.1 (https://openfontlicense.org/)
2. **JetBrains Mono**（`JetBrainsMono-Regular.ttf`、`JetBrainsMono-SemiBold.ttf`，用于工业遥测数字、频率与代码标签）：
   - Copyright: © 2020 The JetBrains Mono Project Authors (https://github.com/JetBrains/JetBrainsMono)
   - License: SIL Open Font License 1.1 (https://openfontlicense.org/)
3. **Droid Sans Fallback**（`AftertoneCJK.ttf`，保留作兼容兜底字形）：
   - Copyright: Digitized data copyright Google Corporation © 2006
   - License: Apache License, Version 2.0 (https://www.apache.org/licenses/LICENSE-2.0)

## 5. 配音与环境背景音乐（本地生成）

游戏内中文配音采用开源语音模型 **Qwen3-TTS**（Alibaba Cloud Qwen Team，Apache License 2.0）与 **VoxCPM2**（OpenBMB / ModelBest，Apache License 2.0）在本机完成 48 kHz 音色设计（VoiceDesign）与分句情绪演技合成，未使用任何真实自然人声音克隆样本。游戏内 5 首自适应场景背景音乐（`bgm_*.wav`）、24 条三轨过场分流音轨与全部物理拟音（Foley SFX）均由本仓库 `Scripts/` 目录内的 Python 音频合成与母带脚本在本地程序化生成。

## 6. 过场影像与概念封面（AI 辅助生成与非商业免费试玩声明）

预编译成品包内含的 8 条过场短片（`intro.mp4` 及 7 条归港结局影片）使用了 AI 视频生成工具（Google Flow / Veo）辅助制作并完成音画混音，未提交至本开源代码仓库。首页展示的概念宣传封面 `docs/screenshots/cover_key_art.jpg` 采用 AI 辅助绘制底图并结合本地排版制作，其余 `docs/screenshots/01_` 至 `10_` 均为 Unreal Engine 5.8 真实实机渲染截图。

上述 AI 辅助生成的过场短片与概念封面底图不适用 Apache-2.0 代码开源协议，仅用于本作免费非商业展示与试玩体验，禁止用于商业盈利、单独二次分发或剥离平台标识。

## 7. 免责声明

本作（含源码与预编译试玩客户端）按“现状（AS IS）”免费提供，不附带任何明示或暗示的担保。故事、人物、机构名称与近地轨道站「望潮号」均为虚构创作，与现实中的任何个人、团体或航运实体无关。
