# 《余响：望潮号 / AFTERTONE: WANGCHAO》v2.3.2（近地轨道设定术语统一修订版）

> 望潮号近地轨道站 · 420 KM ｜ 全链路“轨道信标 / 通讯信标”航天设定修订 · 3D 控制台贴图重绘 · 开场短片配音与字幕同步重制

## 本次 v2.3.2 更新内容

- **近地轨道航天术语全链路修订（“浮标” → “信标”）**：修正早期沿用水面海事词汇的设定瑕疵，将游戏内文本、对话字幕、目标提示、手记条目、COM/02 控制台界面、README 与全路线通关手册中的“轨道浮标 / 通讯浮标 / COM/02 浮标回线校验台”全部统一修订为更符合近地轨道航天语境的“轨道信标 / 通讯信标 / COM/02 信标回线校验台”。内部存档标记与资产键名保持不变，旧版本存档 100% 向后兼容。
- **3 张 3D 场景实机贴图重绘回导**：同步重绘并更新气闸储物柜工单贴图（`T_Dock_LockerTag`）、COM/02 示波器顶栏（`T_Prop_BuoyCRT`）与机身检定签（`T_Prop_BuoyLabel`），确保玩家走近细看 3D 机身铭牌与工单时全文一致。
- **开场短片 `intro.mp4` 与配音音轨同步重制**：核查全部游戏内配音与 8 支过场电影后，确认仅开场短片第 1 句台词包含“通讯浮标”。本版本已使用原版同种子本地 Qwen3-TTS 模型重录该句（“工单只让我独自靠泊，拆回通讯信标。”），并重新合成 `intro.mp4` 字幕与 `cinema_intro.wav` 音轨，保持音色统一与零延迟同步。
- **完整继承 v2.3.0 / v2.3.1 升级内容**：包含 UE 5.8 原生 58° 第一人称手臂与 MetaHuman RBF 实时矫正、Lighting Channel 手部防过曝隔离、`[F]` 战术工作灯、21 条 48 kHz 表面材质感知脚步拟音、物理气闸转场与全站 NPC 活体表现。

## 下载直链（macOS Apple Silicon 免费单文件完整包）

因成品客户端安装包约 2.5 GB（超过 GitHub Releases 单文件 2 GiB 上限），正式试玩客户端通过以下直下入口免费分发：

- **itch.io 官方发布页（v2.3.2 最新版，推荐）**：https://biubiugamehit.itch.io/aftertone-wangchao （Build `#2652470`，约 2.5 GB，免注册直下，支持 itch 客户端 98.9 MiB 增量热更新）
- **本地 `.dmg` 镜像校验（`Aftertone_v2.3.2_macOS_arm64.dmg`）**：SHA-256 `af3a310e4a2e070a7ae73338e6e5187db4047d32500aa3c18ef990d7d6b0682f`（约 2.5 GB）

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
