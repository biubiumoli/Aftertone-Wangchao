# 《余响：望潮号 / AFTERTONE: WANGCHAO》v2.3.1（第一人称手部受光防过曝修复与 1080p 录制管线优化）

> 望潮号近地轨道站 · 420 KM ｜ 第一人称手部 Lighting Channel 物理受光隔离 · 交互手势工作灯防穿帮 · 1080p 实机通关录制与无损混音升级

## 本次 v2.3.1 更新内容

- **彻底修复第一人称手部高光过曝（Lighting Channel 物理隔离）**：将第一人称手部、工装袖筒与工作灯网格划归独立 Channel 1，仅接收实时 Lumen 房间环境反射光与 Channel 1 柔光塑形主灯；`[F]` 战术工作灯聚光（3800 lm，15° / 34° 光锥）限定仅照亮 Channel 0 世界场景。无论玩家站在泵房高照度工业灯正下方、贴墙转向，还是穿行失压红警通风管，手背与指节均能保持自然层次与真皮纹理，不再出现高光溢白。
- **单次手势期间左手电筒防穿帮**：在播放点按控制台（`press`）、拧动阀门（`valve`）与轻触耳机（`earpiece`）等单次手部动作时自动隐藏左手工作灯网格，动作结束后平滑恢复握持状态，避免开手姿态下的悬空穿帮。
- **1080p 实机通关录制与音频合流升级**：在自动通关演示模式中启用 `v2.3` 第一人称手臂、暗区 `[F]` 工作灯开关编排、右手交互动作与表面材质脚步/气闸拟音记录；`Scripts/master_walkthrough_videos.py` 升级默认输出为 `1920×1080` 24fps（CRF 18 + 统一时间基无缝拼接），支持 `/Game/V23/Audio/` 音效解析与 `Content/Movies` + `RawAssets/CinemaAudio` 无损过场音画合流。
- **包含完整 v2.3.0 升级内容**：保留 UE 5.8 原生 58° 第一人称手臂与 MetaHuman RBF 实时矫正、`SSP_skin_unified` 次表面干爽真皮、`[F]` 战术工作灯、21 条 48 kHz 表面材质脚步声、物理气闸跨图转场以及全站 NPC 活体视线追踪与口型同步。

## 下载直链（macOS Apple Silicon 免费单文件完整包）

因成品客户端安装包约 2.5 GB（超过 GitHub Releases 单文件 2 GiB 上限），正式试玩客户端通过以下直下入口免费分发：

- **itch.io 官方发布页（v2.3.1 最新版，推荐）**：https://biubiugamehit.itch.io/aftertone-wangchao （Build `#2647278`，约 2.5 GB，免注册直下，支持 itch 客户端 66.6 MiB 增量热更新）
- **本地 `.dmg` 镜像校验（`Aftertone_v2.3.1_macOS_arm64.dmg`）**：SHA-256 `bf6abe0d2f57f7c55935d7dafad33eb7ecdcc65acedc066254e00da245a9b33f`（约 2.5 GB）

## 运行环境要求与首次启动说明

本版本为 Apple Silicon 原生 arm64 Shipping 构建，支持 M1 / M2 / M3 / M4 / M5 系列 Mac，要求 macOS 14.0（Sonoma）或更高版本，解压后约占用 2.8 GB 磁盘空间。当前版本暂未提供 Intel Mac 与 Windows 预编译包。

1. 从上述入口下载安装包，解压 zip 或双击挂载 `.dmg`，将里面的 `Aftertone.app`（系统显示名「余响：望潮号」）拖入 Applications 文件夹。
2. 个人免费开源作品未使用付费 Apple Developer 账号公证，首次打开如遇“无法验证开发者”或“文件已损坏”提示，请在终端执行一次以下命令解除隔离属性，随后直接双击启动。

```bash
xattr -cr /Applications/Aftertone.app
```

安装包内附带离线版中文通关手册 `全路线通关手册_WALKTHROUGH_CN.md` 与第三方许可声明，也可直接在线阅读本仓库的 [**全路线与 7 结局通关手册**](https://github.com/biubiumoli/Aftertone-Wangchao/blob/main/docs/WALKTHROUGH_CN.md)。

## 许可与合规声明

本仓库原创源码、配置、脚本与文档采用 Apache License 2.0 协议开源。预编译成品包内含 Unreal Engine 5.8 与 MetaHuman 运行时组件、Poly Haven（CC0 1.0）实拍材质与 3D 模型、NASA Visible Earth（公有领域）地球卫星纹理、Google Droid Sans Fallback（Apache-2.0）中文字体、本地 Qwen3-TTS（Apache-2.0）合成配音以及 AI 辅助生成的过场短片，详见 [THIRD_PARTY_LICENSES.md](https://github.com/biubiumoli/Aftertone-Wangchao/blob/main/THIRD_PARTY_LICENSES.md)。
