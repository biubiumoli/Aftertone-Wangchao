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

## 3. 内置中文字体（Apache License 2.0）

游戏成品包内嵌的中文字体文件 `AftertoneCJK.ttf` 来源为 Google 的 Droid Sans Fallback。

- Copyright: Digitized data copyright Google Corporation © 2006
- License: Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0)

## 4. 配音与环境背景音乐（本地生成）

游戏内中文配音采用开源文本转语音模型 Qwen3-TTS（Alibaba Cloud Qwen Team，Apache License 2.0）在本机以纯文本描述音色（VoiceDesign）合成，未使用任何真实自然人声音克隆样本。游戏内 5 首自适应场景背景音乐（`bgm_*.wav`）与交互拟音（SFX）均由本仓库 `Scripts/` 目录内的 Python 音频合成脚本在本地程序化生成。

## 5. 过场影像与概念封面（AI 辅助生成与非商业免费试玩声明）

预编译成品包内含的 8 条过场短片（`intro.mp4` 及 7 条归港结局影片）使用了 AI 视频生成工具（Google Flow / Veo）辅助制作并完成音画混音，未提交至本开源代码仓库。首页展示的概念宣传封面 `docs/screenshots/cover_key_art.jpg` 采用 AI 辅助绘制底图并结合本地排版制作，其余 `docs/screenshots/01_` 至 `05_` 均为 Unreal Engine 5.8 真实实机渲染截图。

上述 AI 辅助生成的过场短片与概念封面底图不适用 Apache-2.0 代码开源协议，仅用于本作免费非商业展示与试玩体验，禁止用于商业盈利、单独二次分发或剥离平台标识。

## 6. 免责声明

本作（含源码与预编译试玩客户端）按“现状（AS IS）”免费提供，不附带任何明示或暗示的担保。故事、人物、机构名称与近地轨道站「望潮号」均为虚构创作，与现实中的任何个人、团体或航运实体无关。
